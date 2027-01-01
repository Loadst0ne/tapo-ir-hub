"""Read-only waveform retrieval regressions; no HA or device network access."""

import asyncio
import importlib
import sys
import types
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "tapo_ir"
package = types.ModuleType("tapo_ir_test")
package.__path__ = [str(ROOT)]
sys.modules["tapo_ir_test"] = package
module = importlib.import_module("tapo_ir_test.key_data")
Error = importlib.import_module("tapo_ir_test.errors").TapoIrConnectionError


class FakeApi:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    async def async_query_child(self, device, method, params):
        assert method == "getKeyListInfo", "Only explicit read RPC is allowed"
        assert params["need_pulse"] is True
        self.calls.append((device, params["start_index"]))
        value = self.pages[min(len(self.calls) - 1, len(self.pages) - 1)]
        if isinstance(value, Exception):
            raise value
        if value == "wait":
            await asyncio.sleep(30)
        return deepcopy(value)


def key(name, pulse="opaque-waveform"):
    return {"name": name, "id": -1, "pwm": 26, "pulse": pulse, "display_name": "QnV0dG9u"}


class RetrievalTests(unittest.IsolatedAsyncioTestCase):
    def remote(self):
        return {
            "device_id": "remote",
            "key_sum": 2,
            "key_list": [{"name": "one", "id": -1, "icon": "custom"}],
        }

    async def test_complete_pagination_and_native_cache_is_not_mutated(self):
        api = FakeApi(
            [{"key_sum": 2, "key_list": [key("one")]}, {"key_sum": 2, "key_list": [key("two")]}]
        )
        before = self.remote()
        original = deepcopy(before)
        out = await module.async_with_key_data(api, before)
        self.assertEqual(api.calls, [("remote", 0), ("remote", 1)])
        self.assertEqual(before, original)
        self.assertEqual(out["key_list"][0]["pulse"], "opaque-waveform")
        self.assertEqual(out["key_list"][0]["icon"], "custom")
        self.assertEqual(len(out["key_list"]), 2)

    async def test_cache_and_required_readback_bypass(self):
        api = FakeApi(
            [
                {"key_sum": 1, "key_list": [key("one", "original")]},
                {"key_sum": 1, "key_list": [key("one", "changed")]},
            ]
        )
        a = await module.async_with_key_data(api, self.remote())
        a["key_list"][0]["pulse"] = "edited-in-client"
        cached = await module.async_with_key_data(api, self.remote())
        self.assertEqual(cached["key_list"][0]["pulse"], "original")
        fresh = await module.async_with_key_data(api, self.remote(), required=True)
        self.assertEqual(fresh["key_list"][0]["pulse"], "changed")
        self.assertEqual(len(api.calls), 2)

    async def test_inventory_change_invalidates(self):
        api = FakeApi([{"key_sum": 1, "key_list": [key("one")]}])
        await module.async_with_key_data(api, self.remote())
        changed = self.remote()
        changed["key_list"][0]["display_name"] = "changed-label"
        await module.async_with_key_data(api, changed)
        self.assertEqual(len(api.calls), 2)

    async def test_repeated_page_falls_back_but_verification_fails_closed(self):
        api = FakeApi(
            [{"key_sum": 2, "key_list": [key("one")]}, {"key_sum": 2, "key_list": [key("one")]}]
        )
        self.assertEqual(await module.async_with_key_data(api, self.remote()), self.remote())
        self.assertEqual(api.key_code_diagnostics["failures"], 1)
        with self.assertRaises(Error):
            await module.async_with_key_data(api, self.remote(), required=True)

    async def test_changed_total_is_not_cached_as_complete(self):
        api = FakeApi(
            [{"key_sum": 2, "key_list": [key("one")]}, {"key_sum": 3, "key_list": [key("two")]}]
        )
        with self.assertRaises(Error):
            await module.async_with_key_data(api, self.remote(), required=True)

    async def test_empty_incomplete_page_rejected(self):
        api = FakeApi([{"key_sum": 2, "key_list": []}])
        with self.assertRaises(Error):
            await module.async_with_key_data(api, self.remote(), required=True)

    async def test_malformed_and_excessive_counts_rejected(self):
        for count in (True, -1, module.MAX_KEY_COUNT + 1, None):
            api = FakeApi([{"key_sum": count, "key_list": []}])
            with self.assertRaises(Error):
                await module.async_with_key_data(api, self.remote(), required=True)

    async def test_invalid_pulse_rejected(self):
        api = FakeApi([{"key_sum": 1, "key_list": [key("one", [1, 2])]}])
        with self.assertRaises(Error):
            await module.async_with_key_data(api, self.remote(), required=True)

    async def test_invalid_carrier_with_waveform_rejected(self):
        for period in (0, -1, True, None):
            value = key("one")
            value["pwm"] = period
            api = FakeApi([{"key_sum": 1, "key_list": [value]}])
            with self.assertRaises(Error):
                await module.async_with_key_data(api, self.remote(), required=True)

    async def test_empty_valid_list_and_reference_only_keys(self):
        empty = FakeApi([{"key_sum": 0, "key_list": []}])
        self.assertEqual((await module.async_with_key_data(empty, self.remote()))["key_list"], [])
        refs = FakeApi(
            [
                {
                    "key_sum": 1,
                    "key_list": [{"name": "preset", "id": 7, "ac_status": "P1_M1_T26_S0_D0"}],
                }
            ]
        )
        self.assertNotIn(
            "pulse", (await module.async_with_key_data(refs, self.remote()))["key_list"][0]
        )

    async def test_failure_cooldown_prevents_request_storm(self):
        api = FakeApi([Error("not supported")])
        for _ in range(3):
            self.assertEqual(await module.async_with_key_data(api, self.remote()), self.remote())
        self.assertEqual(len(api.calls), 1)

    async def test_timeout_is_bounded(self):
        api = FakeApi(["wait"])
        with patch.object(module, "CODE_QUERY_TIMEOUT_SECONDS", 0.01):
            out = await module.async_with_key_data(api, self.remote())
        self.assertEqual(out, self.remote())
        self.assertEqual(api.key_code_diagnostics["last_error_type"], "TimeoutError")

    async def test_cancellation_is_not_swallowed(self):
        api = FakeApi(["wait"])
        task = asyncio.create_task(module.async_with_key_data(api, self.remote()))
        await asyncio.sleep(0.01)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(api.key_code_diagnostics["failures"], 0)

    async def test_failures_also_respect_cache_capacity(self):
        api = FakeApi([Error("offline")])
        for i in range(module.MAX_CACHED_REMOTES + 2):
            remote = self.remote()
            remote["device_id"] = str(i)
            await module.async_with_key_data(api, remote)
        self.assertEqual(len(api._key_data_cache), module.MAX_CACHED_REMOTES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
