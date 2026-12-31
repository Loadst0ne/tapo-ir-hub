"""Data coordinator and mutation facade for one Tapo IR hub."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .ac import (
    DEFAULT_IR_FREQUENCY,
    AcStateError,
    remap_mitsubishi_high_to_real_max,
    supports_mitsubishi_real_max,
)
from .api import TapoIrApi, TapoIrAuthError, TapoIrError
from .const import (
    CONF_AC_POWER,
    DOMAIN,
    REPAIR_SHARED_PARENT_UNAVAILABLE,
    SHARED_PARENT_MIN_FAILURES,
    SHARED_PARENT_REPAIR_DELAY_SECONDS,
)
from .manager import IRTransactionManager

_LOGGER = logging.getLogger(__name__)


class TapoIrCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Poll one hub while all writes remain serialized by its API adapter."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: TapoIrApi | Any,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} ({api.host})",
            update_interval=timedelta(seconds=scan_interval),
            always_update=True,
        )
        self.api = api
        self.hub_registry_id: str | None = None
        self.manager = IRTransactionManager(hass, api, entry.entry_id)
        self._ac_lock = asyncio.Lock()
        self._mitsubishi_max_states: dict[str, dict[str, int]] = {}
        self.last_scan: datetime | None = None
        self.parent_failure_count = 0
        self.parent_unavailable_since: datetime | None = None
        self.last_parent_error_type: str | None = None
        self.ir_receiver = None
        self.ir_capture_switch = None
        self.using_cached_data = False
        self.command_count = 0
        self.command_failure_count = 0
        self.last_command_at: datetime | None = None
        self.last_command_success: bool | None = None
        self.last_command_latency_ms: int | None = None
        self.last_command_error_type: str | None = None

    @property
    def hub_id(self) -> str:
        """Return the stable hub identifier."""
        return self.api.hub_id or self.api.host

    @property
    def hub_name(self) -> str:
        """Return the normalized hub name."""
        return self.api.hub_name

    @property
    def identifier_domain(self) -> str:
        """Return the registry namespace used by the owning integration."""
        return self.api.identifier_domain

    def is_mitsubishi_max_active(self, device_id: str) -> bool:
        """Return whether HA's optimistic state currently uses hidden MAX."""
        return device_id in self._mitsubishi_max_states

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            devices = await self.api.async_enumerate()
        except TapoIrAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except TapoIrError as err:
            if self.identifier_domain == "tplink" and self.data is not None:
                now = dt_util.utcnow()
                self.parent_failure_count += 1
                self.parent_unavailable_since = self.parent_unavailable_since or now
                self.last_parent_error_type = type(err).__name__
                self.using_cached_data = True
                outage_seconds = (now - self.parent_unavailable_since).total_seconds()
                if (
                    self.parent_failure_count < SHARED_PARENT_MIN_FAILURES
                    or outage_seconds < SHARED_PARENT_REPAIR_DELAY_SECONDS
                ):
                    log = _LOGGER.warning if self.parent_failure_count == 1 else _LOGGER.debug
                    log(
                        "Retaining cached IR inventory for %s after shared "
                        "parent refresh failure #%s (%s)",
                        self.hub_name,
                        self.parent_failure_count,
                        type(err).__name__,
                    )
                    return self.data
                self._async_report_parent_unavailable()
            raise UpdateFailed(str(err)) from err
        if self.parent_failure_count:
            _LOGGER.info(
                "Shared TP-Link hub %s recovered after %s failed refresh(es)",
                self.hub_name,
                self.parent_failure_count,
            )
        self.parent_failure_count = 0
        self.parent_unavailable_since = None
        self.last_parent_error_type = None
        self.using_cached_data = False
        self._async_clear_parent_unavailable()
        self.last_scan = dt_util.utcnow()
        updated = {device["device_id"]: device for device in devices}
        for device_id, state in list(self._mitsubishi_max_states.items()):
            device = updated.get(device_id)
            if device is None or not supports_mitsubishi_real_max(device.get("hex_data")):
                self._mitsubishi_max_states.pop(device_id, None)
                continue
            shadowed = dict(device)
            shadowed["ac_state"] = dict(state)
            updated[device_id] = shadowed
        return updated

    @property
    def _repair_issue_id(self) -> str:
        return f"{REPAIR_SHARED_PARENT_UNAVAILABLE}_{self.config_entry.entry_id}"

    def _async_report_parent_unavailable(self) -> None:
        """Create one actionable issue for a failed shared parent."""
        if self.identifier_domain != "tplink":
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self._repair_issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=REPAIR_SHARED_PARENT_UNAVAILABLE,
            translation_placeholders={"hub": self.hub_name},
        )

    def _async_clear_parent_unavailable(self) -> None:
        """Clear the repair as soon as the parent hub recovers."""
        ir.async_delete_issue(self.hass, DOMAIN, self._repair_issue_id)

    async def async_fire(self, device_id: str, key_name: str) -> None:
        """Fire one stored key and record hub-level acknowledgement telemetry."""
        started = time.monotonic()
        try:
            await self.api.async_fire(device_id, key_name)
        except TapoIrError as err:
            self._record_command(
                "stored_key",
                device_id,
                key_name,
                started,
                error=err,
            )
            raise UpdateFailed(str(err)) from err
        self._record_command("stored_key", device_id, key_name, started)

    def _record_command(
        self,
        command_type: str,
        device_id: str,
        command: str,
        started: float,
        *,
        error: Exception | None = None,
    ) -> None:
        """Record protocol delivery without claiming physical IR actuation."""
        latency_ms = round((time.monotonic() - started) * 1000)
        self.command_count += 1
        self.command_failure_count += int(error is not None)
        self.last_command_at = dt_util.utcnow()
        self.last_command_success = error is None
        self.last_command_latency_ms = latency_ms
        self.last_command_error_type = type(error).__name__ if error else None
        self.hass.bus.async_fire(
            f"{DOMAIN}_command",
            {
                "hub": self.hub_name,
                "remote_device_id": device_id,
                "command_type": command_type,
                "command": command,
                "success": error is None,
                "latency_ms": latency_ms,
                "confirmation": "hub_protocol_acknowledged" if error is None else "failed",
                "error_type": self.last_command_error_type,
            },
        )

    async def async_control_ac(
        self,
        device_id: str,
        *,
        pressed_fid: int | None = None,
        use_mitsubishi_max: bool | None = None,
        **changes: Any,
    ) -> None:
        """Serialize a complete AC state update and its optimistic cache write."""
        async with self._ac_lock:
            await self._async_control_ac_locked(
                device_id,
                pressed_fid=pressed_fid,
                use_mitsubishi_max=use_mitsubishi_max,
                **changes,
            )

    async def _async_control_ac_locked(
        self,
        device_id: str,
        *,
        pressed_fid: int | None = None,
        use_mitsubishi_max: bool | None = None,
        **changes: Any,
    ) -> None:
        device = (self.data or {}).get(device_id)
        if device is None or "ac_state" not in device:
            raise UpdateFailed(f"AC remote {device_id!r} is not available")

        state = dict(self._mitsubishi_max_states.get(device_id, device["ac_state"]))
        mapping = {
            "power": ("P", lambda value: int(bool(value))),
            "mode": ("M", int),
            "temp": ("T", int),
            "wind_speed": ("S", int),
            "wind_direct": ("D", int),
        }
        for name, value in changes.items():
            if name not in mapping:
                raise UpdateFailed(f"Unsupported AC state field: {name}")
            key, converter = mapping[name]
            state[key] = converter(value)

        max_active = (
            self.is_mitsubishi_max_active(device_id)
            if use_mitsubishi_max is None
            else use_mitsubishi_max
        )

        previous = device["ac_state"]
        if "power" in changes and (not state["P"] or previous.get("P") != 1):
            pressed_fid = 1
        elif "mode" in changes:
            pressed_fid = 2
        elif "temp" in changes:
            pressed_fid = 4 if state["T"] < previous.get("T", state["T"]) else 3
        elif "wind_speed" in changes:
            pressed_fid = 5
        elif "wind_direct" in changes:
            pressed_fid = pressed_fid or 7
        else:
            pressed_fid = pressed_fid or 1
        method = "sendIrCmdAc" if max_active else "sendIrCmdByStatus"
        started = time.monotonic()
        try:
            if max_active:
                if state.get("S") != 3:
                    raise UpdateFailed("Mitsubishi MAX requires the Tapo HIGH fan slot (S3)")
                hex_data = device.get("hex_data")
                if not supports_mitsubishi_real_max(hex_data):
                    raise UpdateFailed(
                        "The AC profile does not expose hexData required for MAX fan"
                    )
                try:
                    patched_hex_data = remap_mitsubishi_high_to_real_max(hex_data)
                except AcStateError as err:
                    raise UpdateFailed(str(err)) from err
                await self.api.async_control_ac_profile(
                    current_state=state,
                    hex_data=patched_hex_data,
                    frequency=int(device.get("frequency", DEFAULT_IR_FREQUENCY)),
                    pressed_fid=pressed_fid,
                )
            else:
                await self.api.async_control_ac(
                    device_id,
                    dual_power=self.config_entry.options.get(CONF_AC_POWER) == "dual",
                    current_state=state,
                    pressed_fid=pressed_fid,
                )
        except TapoIrError as err:
            self._record_command("ac_state", device_id, method, started, error=err)
            raise UpdateFailed(str(err)) from err
        self._record_command("ac_state", device_id, method, started)

        if max_active:
            self._mitsubishi_max_states[device_id] = dict(state)
        else:
            self._mitsubishi_max_states.pop(device_id, None)

        updated = dict(self.data or {})
        updated_device = dict(device)
        updated_device["ac_state"] = state
        updated[device_id] = updated_device
        self.async_set_updated_data(updated)

    async def async_refresh_after_mutation(self, *, fresh_parent: bool = False) -> None:
        """Refresh entities after a verified hub mutation."""
        if self.identifier_domain == "tplink" and not fresh_parent:
            try:
                await self.api.async_get_raw_devices()
            except TapoIrError as err:
                raise UpdateFailed("Hub write completed. Rescan before retrying.") from err
        await self.async_refresh()
        if not self.last_update_success or self.using_cached_data:
            raise UpdateFailed(
                "The hub write completed, but entity refresh failed. "
                "Rescan before retrying the write."
            ) from self.last_exception

    async def async_shutdown(self) -> None:
        """Close only resources owned by this integration."""
        await super().async_shutdown()
        try:
            await self.manager.async_shutdown()
        finally:
            await self.api.async_close()
