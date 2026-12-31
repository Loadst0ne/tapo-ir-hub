"""Passive FlipIR sessions for the HAIR panel. No HAIR imports or storage access."""

from __future__ import annotations

import asyncio
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import irdb
from .const import DOMAIN, SIGNAL_INDEX_READY, SIGNAL_NATIVE_FRAME

# HAIR reports the receiver, catalog device and stable signal ID on this event.
HAIR_DETECTED = "hair_signal_detected"
PAIR_SECONDS = 3
IDLE_SECONDS = 600
MAX_REMOTES = 8
MAX_BYTES = 2_000_000


@dataclass
class _Remote:
    """One HAIR catalog group from one Tapo receiver, in one admin tab."""

    entry_id: str
    receiver: str
    hub: str
    device_id: str
    samples: dict[str, dict] = field(default_factory=dict)
    fingerprints: dict[str, str] = field(default_factory=dict)
    expires: asyncio.TimerHandle | None = None
    trimmed: bool = False
    presses: int = 0

    def add(self, signal_id: str, sample: dict, fingerprint: str | None) -> None:
        # Keep the latest capture last for the button hint. HAIR may reuse
        # a signal ID for a repeat. identify() also handles equivalent IDs.
        self.samples.pop(signal_id, None)
        self.samples[signal_id] = sample
        self.fingerprints[signal_id] = fingerprint if isinstance(fingerprint, str) else ""
        self.presses += 1
        size = sum(len(row["pulse"]) for row in self.samples.values())
        while len(self.samples) > irdb.MAX_OBSERVATIONS or size > MAX_BYTES:
            oldest = next(iter(self.samples))
            size -= len(self.samples.pop(oldest)["pulse"])
            del self.fingerprints[oldest]
            self.trimmed = True


def _compare(index: Path, samples: list[dict]) -> dict:
    """Read the same local database as the setup wizard, off the event loop."""
    try:
        if not irdb.status(index)["ready"]:
            return {"state": "setup"}
        return {
            "state": "match",
            "revision": irdb.REVISION,
            "result": irdb.identify(index, samples),
        }
    except (OSError, sqlite3.Error, ValueError):
        return {"state": "error"}


class FlipIRSession:
    """Join live Tapo frames to HAIR detections. Nothing is replayed or written."""

    def __init__(
        self, hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg_id: int
    ) -> None:
        self.hass = hass
        self.connection = connection
        self.msg_id = msg_id
        self.index = Path(hass.config.path(DOMAIN, irdb.INDEX_NAME))
        self.pending: dict[str, tuple] = {}
        self.groups: dict[tuple[str, str, str], _Remote] = {}
        self.current: _Remote | None = None
        self.worker: asyncio.Task | None = None
        self.generation = 0
        self.closed = False
        self.unsubs = [
            async_dispatcher_connect(hass, SIGNAL_NATIVE_FRAME, self._on_frame),
            hass.bus.async_listen(HAIR_DETECTED, self._on_detection),
            async_dispatcher_connect(hass, SIGNAL_INDEX_READY, self._on_install),
        ]

    @callback
    def _on_frame(self, receiver, sample: dict) -> None:
        """Hold just one validated frame per receiver until HAIR reports it."""
        if self.closed or "hair" not in self.hass.config.components:
            return
        rid = receiver.entity_id
        if previous := self.pending.pop(rid, None):
            previous[2].cancel()
        expiry = self.hass.loop.call_later(PAIR_SECONDS, self.pending.pop, rid, None)
        self.pending[rid] = receiver, sample, expiry

    @callback
    def _on_detection(self, event) -> None:
        data = event.data
        rid = data.get("receiver_entity_id")
        device_id, signal_id = data.get("device_id"), data.get("signal_id")
        if (
            self.closed
            or event.context.user_id is not None
            or data.get("medium", "ir") != "ir"
            or data.get("device_fingerprint") == "hair-mirror"
            or not all(
                isinstance(v, str) and 0 < len(v) <= 255 for v in (rid, device_id, signal_id)
            )
            or rid not in self.pending
        ):
            return
        receiver, sample, expiry = self.pending.pop(rid)
        expiry.cancel()
        c = receiver.coordinator
        entry = c.config_entry
        if (
            self.hass.loop.time() >= expiry.when()
            or "hair" not in self.hass.config.components
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
            or entry.disabled_by
            or entry.runtime_data is not c
            or c.ir_receiver is not receiver
            or receiver.entity_id != rid
            or not receiver.available
        ):
            return

        key = (entry.entry_id, rid, device_id)
        group = self.groups.pop(key, None)
        if group is None:
            if len(self.groups) >= MAX_REMOTES:
                self._discard(next(iter(self.groups)))
            group = _Remote(entry.entry_id, rid, entry.title, device_id)
        elif group.expires:
            group.expires.cancel()
        self.groups[key] = self.current = group
        group.add(signal_id, sample, data.get("signal_fingerprint"))
        group.expires = self.hass.loop.call_later(IDLE_SECONDS, self._discard, key)
        self._refresh()

    @callback
    def _on_install(self, connection) -> None:
        # A first-time install from this tab can identify the first press too.
        if connection is self.connection and self.current and not self.closed:
            self._refresh()

    @callback
    def _refresh(self) -> None:
        self.generation += 1
        if self.worker is None:
            self.worker = self.hass.async_create_background_task(
                self._match(), "FlipIR Auto-ID", eager_start=False
            )

    async def _match(self) -> None:
        """Serialize lookups and discard late results if another press won."""
        try:
            while not self.closed and (group := self.current) is not None:
                generation = self.generation
                result = await self.hass.async_add_executor_job(
                    _compare, self.index, list(group.samples.values())
                )
                if self.closed or self.current is None:
                    return
                if generation != self.generation:
                    continue
                self.connection.send_event(
                    self.msg_id,
                    {
                        "entry_id": group.entry_id,
                        "receiver": group.receiver,
                        "hub": group.hub,
                        # Preserve label alignment. An ID identifies a Sniffer
                        # row, the fingerprint guards against subsequent edits.
                        "catalog": {
                            "device_id": group.device_id,
                            "signals": [
                                {"id": sid, "fingerprint": group.fingerprints[sid]}
                                for sid in group.samples
                            ],
                        },
                        "presses": group.presses,
                        "trimmed": group.trimmed,
                        **result,
                    },
                )
                return
        finally:
            self.worker = None

    @callback
    def _discard(self, key: tuple[str, str, str]) -> None:
        group = self.groups.pop(key)
        if group.expires:
            group.expires.cancel()
        group.samples.clear()
        group.fingerprints.clear()
        if group is self.current:
            self.current = None
            if not self.closed:
                self.connection.send_event(self.msg_id, {"state": "cleared"})

    @callback
    def close(self) -> None:
        """Release every listener, sample and timer on unsubscribe or disconnect."""
        self.closed = True
        for unsubscribe in self.unsubs:
            unsubscribe()
        self.unsubs.clear()
        for _, _, expiry in self.pending.values():
            expiry.cancel()
        self.pending.clear()
        for key in list(self.groups):
            self._discard(key)
        if self.worker:
            self.worker.cancel()
