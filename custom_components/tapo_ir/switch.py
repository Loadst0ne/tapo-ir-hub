"""One transient capture control on the same device as each native receiver."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .button import hub_device_info
from .coordinator import TapoIrCoordinator

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add a non-restoring control. Loading the integration never starts capture."""
    async_add_entities([TapoCaptureSwitch(entry.runtime_data)])


class TapoCaptureSwitch(CoordinatorEntity[TapoIrCoordinator], SwitchEntity):
    """Expose the receiver's actual hardware window to HAIR and Home Assistant."""

    _attr_has_entity_name = True
    _attr_translation_key = "ir_capture"
    _attr_icon = "mdi:access-point"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TapoIrCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.hub_id}_ir_capture"
        self._attr_device_info = hub_device_info(coordinator)

    @property
    def available(self) -> bool:
        receiver = self.coordinator.ir_receiver
        return receiver is not None and receiver.available

    @property
    def is_on(self) -> bool:
        receiver = self.coordinator.ir_receiver
        return receiver is not None and receiver.capturing

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.coordinator.ir_capture_switch = self
        receiver = self.coordinator.ir_receiver
        if receiver is not None:
            receiver.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        if self.coordinator.ir_capture_switch is self:
            self.coordinator.ir_capture_switch = None
            receiver = self.coordinator.ir_receiver
            if receiver is not None:
                receiver.async_write_ha_state()
                await receiver.async_stop_capture()
        await super().async_will_remove_from_hass()

    async def async_turn_on(self, **kwargs: Any) -> None:
        receiver = self.coordinator.ir_receiver
        if receiver is None:
            raise HomeAssistantError("Enable the hub's infrared receiver first")
        await receiver.async_start_capture()

    async def async_turn_off(self, **kwargs: Any) -> None:
        receiver = self.coordinator.ir_receiver
        if receiver is not None:
            error = await receiver.async_stop_capture()
            if error is not None:
                raise error
