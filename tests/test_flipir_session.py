"""Regression tests for the passive bridge. No HAIR installation or hardware needed."""

import asyncio
import json
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from test_irdb import capture, fixture, nec
from test_runtime import EntryState, runtime

bridge = runtime.flipir


def hub(name):
    entry = NS(
        title=name, entry_id=name, domain="tapo_ir", state=EntryState.LOADED, disabled_by=None
    )
    entry.runtime_data = c = NS(config_entry=entry)
    c.ir_receiver = rx = NS(entity_id="infrared." + name, available=True, coordinator=c)
    return rx


class FlipIRTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.index = fixture(tmp.name)
        self.conn = Mock()
        self.messages = []
        self.conn.send_event.side_effect = lambda _, payload: self.messages.append(payload)
        self.hass = NS(
            config=NS(components={"hair"}, path=lambda *_: self.index),
            loop=asyncio.get_running_loop(),
            bus=Mock(),
            async_create_background_task=lambda coro, *a, **kw: asyncio.create_task(coro),
            async_add_executor_job=asyncio.to_thread,
        )
        self.session = bridge.FlipIRSession(self.hass, self.conn, 1)
        self.addCleanup(self.session.close)
        self.rx = hub("lab")

    def event(self, *, user=None, **overrides):
        data = {
            "device_id": "remote",
            "signal_id": "key",
            "receiver_entity_id": self.rx.entity_id,
            **overrides,
        }
        return NS(data=data, context=NS(user_id=user))

    def press(self, number, *, receiver=None, device="remote"):
        rx = receiver or self.rx
        self.session._on_frame(rx, capture(nec(number)))
        self.session._on_detection(
            self.event(device_id=device, receiver_entity_id=rx.entity_id, signal_id=str(number))
        )

    async def finish(self):
        if self.session.worker:
            await asyncio.wait_for(self.session.worker, 2)
        return self.messages[-1]

    async def test_requires_hair_and_a_fresh_frame_from_that_receiver(self):
        self.session._on_detection(self.event())
        self.hass.config.components.clear()
        self.press(1)
        self.hass.config.components.add("hair")
        self.assertFalse(self.session.pending)
        self.session._on_frame(self.rx, capture(nec(1)))
        for fields in (
            {"user": "user"},
            {"receiver_entity_id": "infrared.foreign"},
            {"medium": "rf"},
            {"device_fingerprint": "hair-mirror"},
            {"receiver_entity_id": None},
            {"device_id": ""},
            {"signal_id": None},
            {"device_id": []},
            {"receiver_entity_id": []},
        ):
            self.session._on_detection(self.event(**fields))
        self.assertIsNone(self.session.worker)
        self.assertFalse(self.session.groups)
        self.session._on_detection(self.event())
        self.session._on_detection(self.event(device_id="replayed"))
        result = await self.finish()
        self.assertEqual(len(self.messages), 1)
        self.assertEqual(result["presses"], 1)
        self.assertEqual(len(self.session.groups), 1)
        self.assertEqual(result["catalog"]["device_id"], "remote")
        self.assertEqual(result["catalog"]["signals"][0]["id"], "key")
        for field in ("pulse", "pwm", "code", "pronto", "raw_timings"):
            self.assertNotIn('"' + field + '"', json.dumps(self.messages))

    async def test_disabled_unavailable_or_replaced_receiver_is_ignored(self):
        for change in ("disabled", "unloaded", "unavailable", "replaced", "renamed"):
            rx = hub("lab")
            self.session._on_frame(rx, capture(nec(1)))
            entry = rx.coordinator.config_entry
            if change == "disabled":
                entry.disabled_by = "user"
            elif change == "unloaded":
                entry.state = EntryState.SETUP_RETRY
            elif change == "unavailable":
                rx.available = False
            elif change == "replaced":
                rx.coordinator.ir_receiver = hub("lab")
            else:
                rx.entity_id = "infrared.renamed"
            self.session._on_detection(self.event())
        self.assertFalse(self.session.groups)
        self.assertIsNone(self.session.worker)

    async def test_group_by_hub_and_remote_and_deduplicate(self):
        self.press(1)
        self.assertEqual((await self.finish())["result"]["leaders"], 3)
        self.press(2, receiver=hub("upstairs"))
        self.assertEqual((await self.finish())["result"]["distinct"], 1)
        self.press(2, device="second")
        self.assertEqual((await self.finish())["result"]["distinct"], 1)
        self.press(2)
        self.assertEqual((await self.finish())["result"]["leaders"], 2)
        self.press(1)
        repeated = await self.finish()
        self.assertEqual(repeated["presses"], 3)
        self.assertEqual(repeated["result"]["distinct"], 2)
        self.press(3)
        result = await self.finish()
        self.assertEqual(len(self.session.groups), 3)
        self.assertEqual(result["result"]["leaders"], 1)
        self.assertEqual(result["result"]["candidates"][0]["labels"], ["Up", "Menu", "Guide"])

    async def test_late_work_cannot_replace_a_newer_match(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def delayed(func, *args):
            started.set()
            await release.wait()
            return func(*args)

        self.hass.async_add_executor_job = delayed
        self.press(1)
        await asyncio.wait_for(started.wait(), 1)
        self.press(2)
        self.press(3)
        release.set()
        self.assertEqual((await self.finish())["result"]["leaders"], 1)
        self.assertEqual(len(self.messages), 1)

    async def test_close_during_work_clears_timers_and_cannot_send(self):
        block = asyncio.Event()
        self.hass.async_add_executor_job = lambda *args: block.wait()
        self.press(1)
        await asyncio.sleep(0)
        task = self.session.worker
        self.session._on_frame(self.rx, capture(nec(2)))
        pending = self.session.pending[self.rx.entity_id][2]
        expiry = self.session.current.expires
        self.session.close()
        self.assertTrue(expiry.cancelled() and pending.cancelled())
        self.assertFalse(self.session.groups or self.session.pending)
        self.assertIsNone(self.session.current)
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.hass.bus.async_listen.return_value.assert_called_once()
        self.assertFalse(self.messages)

    async def test_unpaired_and_idle_expiry(self):
        with patch.object(bridge, "PAIR_SECONDS", 0):
            self.session._on_frame(self.rx, capture(nec(1)))
            self.session._on_detection(self.event())
            self.assertFalse(self.session.groups)
        with patch.object(bridge, "IDLE_SECONDS", 0.1):
            self.press(2)
            await self.finish()
            await asyncio.sleep(0.15)
        self.assertEqual(self.messages[-1], {"state": "cleared"})
        self.assertFalse(self.session.groups)
        self.assertIsNone(self.session.current)

    async def test_only_own_install_retries_and_never_downloads_implicitly(self):
        with patch.object(bridge.irdb, "status", return_value={"ready": False}):
            self.press(1)
            self.assertEqual((await self.finish())["state"], "setup")
        self.session._on_install(Mock())
        self.assertIsNone(self.session.worker)
        self.session._on_install(self.conn)
        self.assertEqual((await self.finish())["result"]["leaders"], 3)
        with patch.object(bridge.irdb, "identify", side_effect=OSError):
            self.press(2)
            self.assertEqual((await self.finish())["state"], "error")
        self.press(3)
        self.assertEqual((await self.finish())["result"]["leaders"], 1)

    async def test_bounds_and_eviction(self):
        with (
            patch.object(bridge, "MAX_REMOTES", 2),
            patch.object(bridge.irdb, "MAX_OBSERVATIONS", 2),
        ):
            for name in ("old", "middle", "new"):
                self.press(1, device=name)
            self.press(2, device="new")
            self.press(3, device="new")
            result = await self.finish()
            self.assertTrue(result["trimmed"])
            self.assertEqual(len(self.session.groups), 2)
            self.assertEqual(list(self.session.current.samples), ["2", "3"])
            self.press(2, device="old")
            self.assertEqual((await self.finish())["result"]["distinct"], 1)
