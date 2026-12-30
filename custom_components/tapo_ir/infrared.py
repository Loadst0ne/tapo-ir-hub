"""One native emitter and one manually armed receiver per physical Tapo hub."""

from __future__ import annotations

from homeassistant.components import infrared as ir
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .button import hub_device_info
from .coordinator import TapoIrCoordinator
from .errors import TapoIrError
from .ir_code import IrCodeError, parse_code_text
from .waveforms import decode_signal, encode_signal

PARALLEL_UPDATES = 1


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
    """Subscribing never starts a loop. Only an explicit button press arms reception."""

    def __init__(self, coordinator: TapoIrCoordinator) -> None:
        super().__init__(coordinator, "receiver")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.coordinator.ir_receiver = self

    async def async_will_remove_from_hass(self) -> None:
        self.coordinator.ir_receiver = None
        await super().async_will_remove_from_hass()

    async def async_listen_once(self) -> None:
        if not self.available:
            raise HomeAssistantError("IR hub is offline")
        try:
            captured = await self.coordinator.manager.async_capture_signal(
                None, 30, session="native-receiver"
            )
            hz, timings = decode_signal(parse_code_text(captured["code"]))
        except (IrCodeError, TapoIrError) as err:
            raise HomeAssistantError(str(err)) from err
        if self.coordinator.ir_receiver is self and self.available:
            self._handle_received_signal(ir.InfraredReceivedSignal(timings=timings, modulation=hz))


class StoredCommand(ir.InfraredCommand):
    """Carry an exact learned signal to an explicitly selected emitter."""

    def __init__(self, key: dict) -> None:
        hz, self._timings = decode_signal(key)
        super().__init__(modulation=hz)

    def get_raw_timings(self) -> list[int]:
        return list(self._timings)
