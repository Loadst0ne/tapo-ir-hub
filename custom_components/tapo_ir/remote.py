"""Remote entities for each virtual IR profile."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Iterable

from homeassistant.components import infrared as ir
from homeassistant.components.remote import RemoteEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .button import child_device_info
from .coordinator import TapoIrCoordinator
from .errors import TapoIrError
from .infrared import StoredCommand
from .ir_code import IrCodeError
from .naming import slugify

PARALLEL_UPDATES = 1


def _resolve_key(device: dict, command: str) -> str:
    wanted = command.strip().casefold()
    wanted_slug = slugify(command)
    keys = device.get("keys", [])
    for matches in (
        [key for key in keys if wanted == key["name"].casefold()],
        [key for key in keys if wanted == key["label"].casefold()],
        [key for key in keys if wanted_slug in {slugify(key["name"]), key["slug"]}],
    ):
        if wanted and len(matches) == 1:
            return matches[0]["name"]
        if wanted and len(matches) > 1:
            raise HomeAssistantError(f"Ambiguous IR command {command!r}")
    raise HomeAssistantError(f"Unknown IR command {command!r} for this remote")


async def async_replay(
    coordinator: TapoIrCoordinator, device_id: str, command: str, emitter_entity_id: str
) -> None:
    """Route one learned key to a chosen emitter, including HAIR's observer."""

    if not coordinator.last_update_success or coordinator.using_cached_data:
        raise HomeAssistantError("IR hub is offline")
    if emitter_entity_id not in ir.async_get_emitters(coordinator.hass):
        raise HomeAssistantError("Select a loaded infrared emitter")
    device = coordinator.data[device_id]
    name = _resolve_key(device, command)
    button = next(k for k in device["keys"] if k["name"] == name)
    try:
        raw = await coordinator.manager.async_read_keys(device_id)
        matches = [key for key in raw["key_list"] if key["name"] == name]
        if len(matches) != 1 or (
            button.get("id") not in (None, -1) and button["id"] != matches[0].get("id")
        ):
            raise HomeAssistantError("Stored button changed. Rescan the hub.")
        signal = StoredCommand(matches[0])
    except (TapoIrError, IrCodeError) as err:
        raise HomeAssistantError(str(err)) from err
    # No fallback to sendIrCmdById. The target can be a non-emitting observer.
    await ir.async_send_command(coordinator.hass, emitter_entity_id, signal)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a remote entity for each discovered profile."""
    coordinator: TapoIrCoordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new_remotes() -> None:
        entities: list[TapoIrRemote] = []
        for device in (coordinator.data or {}).values():
            if device["device_id"] in known:
                continue
            known.add(device["device_id"])
            entities.append(TapoIrRemote(coordinator, device))
        if entities:
            async_add_entities(entities)

    _add_new_remotes()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_remotes))


class TapoIrRemote(CoordinatorEntity[TapoIrCoordinator], RemoteEntity):
    """A virtual remote that sends only explicitly requested stored keys."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_icon = "mdi:remote"
    _attr_is_on = True

    def __init__(
        self,
        coordinator: TapoIrCoordinator,
        device: dict,
    ) -> None:
        super().__init__(coordinator)
        self._device_id = device["device_id"]
        self._attr_unique_id = f"{self._device_id}_remote"
        self._attr_device_info = child_device_info(coordinator, device)

    @property
    def _device(self) -> dict | None:
        return (self.coordinator.data or {}).get(self._device_id)

    @property
    def available(self) -> bool:
        return super().available and self._device is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Expose readable command metadata without waveform payloads."""
        keys = (self._device or {}).get("keys", [])
        return {
            "commands": [key["name"] for key in keys],
            "button_names": {key["name"]: key["label"] for key in keys},
        }

    def _resolve_key(self, command: str) -> str:
        return _resolve_key(self._device or {}, command)

    async def async_send_command(self, command: Iterable[str], **kwargs: object) -> None:
        repeats = int(kwargs.get("num_repeats", 1))
        delay = float(kwargs.get("delay_secs", 0.4))
        if repeats < 1 or not math.isfinite(delay) or delay < 0:
            raise HomeAssistantError("Repeats must be positive and delay non-negative")
        if kwargs.get("hold_secs", 0):
            raise HomeAssistantError("Holding IR commands is not supported")
        commands = [command] if isinstance(command, str) else list(command)
        resolved = [self._resolve_key(requested) for requested in commands]
        first = True
        for key_name in resolved:
            for _repeat in range(repeats):
                if not first:
                    await asyncio.sleep(delay)
                await self.coordinator.async_fire(self._device_id, key_name)
                first = False

    async def async_turn_on(self, **kwargs: object) -> None:
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: object) -> None:
        self._attr_is_on = False
        self.async_write_ha_state()
