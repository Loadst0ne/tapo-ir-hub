"""One native emitter and one single-signal receiver per physical Tapo hub."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.components import infrared as ir
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .button import hub_device_info
from .const import SIGNAL_NATIVE_FRAME
from .coordinator import TapoIrCoordinator
from .errors import TapoIrError
from .ir_code import IrCodeError, parse_code_text
from .manager import CaptureStopped, CaptureTimeout
from .waveforms import decode_signal, encode_signal

PARALLEL_UPDATES = 1
_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Expose standard hardware capabilities independently of HAIR's load order."""
    coordinator = entry.runtime_data
    async_add_entities([TapoEmitter(coordinator), TapoReceiver(coordinator)])


class _HubInfrared(CoordinatorEntity[TapoIrCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TapoIrCoordinator, role: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.hub_id}_infrared_{role}"
        self._attr_device_info = hub_device_info(coordinator)
        self._attr_translation_key = role

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and not self.coordinator.using_cached_data


class TapoEmitter(_HubInfrared, ir.InfraredEmitterEntity):
    """Transmit a native command once using the H110 quick-setup method."""

    def __init__(self, coordinator: TapoIrCoordinator) -> None:
        super().__init__(coordinator, "emitter")

    async def async_send_command(self, command: ir.InfraredCommand) -> None:
        if not self.available:
            raise HomeAssistantError("IR hub is offline")
        try:
            # Protocol dittos and HAIR's bundled repeats are already in the timings.
            payload = encode_signal(command.modulation, command.get_raw_timings())
            await self.coordinator.manager.async_emit(payload)
        except (IrCodeError, TapoIrError) as err:
            raise HomeAssistantError(str(err)) from err


class TapoReceiver(_HubInfrared, ir.InfraredReceiverEntity):
    """Report HAIR's capture attributes on the native receiver, without importing HAIR."""

    def __init__(self, coordinator: TapoIrCoordinator) -> None:
        super().__init__(coordinator, "receiver")
        self._task: asyncio.Task[HomeAssistantError | None] | None = None
        self._ready = asyncio.Event()
        self.stop_requested = asyncio.Event()
        self._ends_at: str | None = None

    @property
    def capturing(self) -> bool:
        return self._ends_at is not None

    @property
    def extra_state_attributes(self) -> dict:
        # Use the registered ID, including any suffix or user rename. A switch
        # on another HA device must never be offered to open this receiver.
        attributes = {"capturing": self.capturing, "capture_mode": "single"}
        switch = self.coordinator.ir_capture_switch
        if switch is not None:
            attributes["capture_switch"] = switch.entity_id
        if self._ends_at:
            attributes["window_ends_at"] = self._ends_at
        return attributes

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.coordinator.ir_receiver = self
        switch = self.coordinator.ir_capture_switch
        if switch is not None:
            switch.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        if self.coordinator.ir_receiver is self:
            self.coordinator.ir_receiver = None
            switch = self.coordinator.ir_capture_switch
            if switch is not None:
                switch.async_write_ha_state()
        await self.async_stop_capture()
        await super().async_will_remove_from_hass()

    @callback
    def _handle_coordinator_update(self) -> None:
        if not self.available:
            self.stop_requested.set()
        super()._handle_coordinator_update()

    @callback
    def _publish(self) -> None:
        if self.coordinator.ir_receiver is self:
            self.async_write_ha_state()
            switch = self.coordinator.ir_capture_switch
            if switch is not None:
                switch.async_write_ha_state()

    @callback
    def opened(self, remaining: float) -> None:
        """Only advertise an open window once startIrReceiveMode succeeded."""
        self._ends_at = (dt_util.utcnow() + timedelta(seconds=remaining)).isoformat()
        self._publish()
        self._ready.set()

    @callback
    def received(self, code: str) -> None:
        if (
            self.coordinator.ir_receiver is self
            and self.available
            and not self.stop_requested.is_set()
        ):
            sample = parse_code_text(code)
            hz, timings = decode_signal(sample)
            # Only in-process subscribers get the original timings. HAIR's
            # normal receive path remains the authority on which frames it kept.
            async_dispatcher_send(self.coordinator.hass, SIGNAL_NATIVE_FRAME, self, sample)
            self._handle_received_signal(ir.InfraredReceivedSignal(timings=timings, modulation=hz))

    async def _capture(self, manual: bool) -> HomeAssistantError | None:
        """Poll under the normal transaction lock. Every exit clears both entities."""
        try:
            if self.stop_requested.is_set():
                return None
            await self.coordinator.manager.async_capture_signal(None, 30, window=self)
        except CaptureStopped:
            return None
        except (HomeAssistantError, TapoIrError, IrCodeError) as err:
            # Start failures go back through switch.turn_on. A quiet 30-second
            # window is normal, while the manual button still reports a timeout.
            if self.capturing and not manual and not isinstance(err, CaptureTimeout):
                _LOGGER.warning("IR capture failed on %s: %s", self.entity_id, err)
            return HomeAssistantError(str(err))
        finally:
            self._ends_at = None
            self._task = None
            self._ready.set()
            self._publish()
        return None

    async def async_start_capture(self, *, manual: bool = False) -> None:
        """Arm once. Switch services return after acknowledgement, before a press."""
        if self.coordinator.ir_receiver is not self or not self.available:
            raise HomeAssistantError("IR hub is offline")
        owner = self._task is None
        if owner:
            self._ready = asyncio.Event()
            self.stop_requested = asyncio.Event()
            self._task = self.coordinator.hass.async_create_background_task(
                self._capture(manual),
                f"Receive IR on {self.coordinator.hub_name}",
                eager_start=False,
            )
        elif self.stop_requested.is_set():
            raise HomeAssistantError("IR receiver is stopping")
        task = self._task
        try:
            await self._ready.wait()
            if manual or task.done():
                error = await asyncio.shield(task)
                if error is not None:
                    raise error
            if not manual and (self._task is not task or not self.capturing):
                raise HomeAssistantError("IR learning was stopped")
        except asyncio.CancelledError:
            if owner and self._task is task:
                await self.async_stop_capture()
            raise

    async def async_stop_capture(self) -> HomeAssistantError | None:
        """Wait for hardware cleanup. A service caller can report a failed stop."""
        task = self._task
        if task is None:
            return None
        self.stop_requested.set()
        return await asyncio.shield(task)

    async def async_listen_once(self) -> None:
        """Preserve the existing manual Listen button."""
        await self.async_start_capture(manual=True)


class StoredCommand(ir.InfraredCommand):
    """Carry an exact learned signal to an explicitly selected emitter."""

    def __init__(self, key: dict) -> None:
        hz, self._timings = decode_signal(key)
        super().__init__(modulation=hz)

    def get_raw_timings(self) -> list[int]:
        return list(self._timings)
