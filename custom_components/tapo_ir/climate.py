"""Conservative climate entities for Tapo AC IR profiles."""

from __future__ import annotations

from typing import Any, ClassVar

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .ac import supports_mitsubishi_real_max
from .button import child_device_info
from .const import CONF_AC_SWING
from .coordinator import TapoIrCoordinator

PARALLEL_UPDATES = 1

_HVAC_TO_TAPO = {
    HVACMode.COOL: 0,
    HVACMode.HEAT: 1,
    HVACMode.AUTO: 2,
    HVACMode.FAN_ONLY: 3,
    HVACMode.DRY: 4,
}
_TAPO_TO_HVAC = {value: key for key, value in _HVAC_TO_TAPO.items()}
_NON_TEMPERATURE_HVAC_MODES = {
    HVACMode.AUTO,
    HVACMode.FAN_ONLY,
    HVACMode.DRY,
}
_FAN_TO_TAPO = {
    "auto": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
}
_TAPO_TO_FAN = {value: key for key, value in _FAN_TO_TAPO.items()}
_MITSUBISHI_MAX_FAN = "max"
_SWING_TO_TAPO = {
    "swing": (0, 6),
    "auto": (1, 7),
    "position_2": (2, 7),
    "position_3": (3, 7),
    "position_4": (4, 7),
    "position_5": (5, 7),
    "position_6": (6, 7),  # Experimental: not exposed by the Tapo app.
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create climate entities only for AC profiles."""
    coordinator: TapoIrCoordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new_ac_remotes() -> None:
        entities: list[TapoIrAcClimate] = []
        for device in (coordinator.data or {}).values():
            if device.get("model") != "AC" or device["device_id"] in known:
                continue
            known.add(device["device_id"])
            entities.append(TapoIrAcClimate(coordinator, device))
        if entities:
            async_add_entities(entities)

    _add_new_ac_remotes()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_ac_remotes))


class TapoIrAcClimate(
    CoordinatorEntity[TapoIrCoordinator],
    ClimateEntity,
):
    """Optimistic state control for an IR-only AC profile."""

    _attr_has_entity_name = True
    _attr_translation_key = "air_conditioner"
    _attr_icon = "mdi:air-conditioner"
    if hasattr(ClimateEntity, "native_temperature_unit"):
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 16
    _attr_max_temp = 30
    _attr_target_temperature_step = 1
    _attr_hvac_modes: ClassVar[list[HVACMode]] = [
        HVACMode.OFF,
        HVACMode.COOL,
        HVACMode.HEAT,
        HVACMode.AUTO,
        HVACMode.FAN_ONLY,
        HVACMode.DRY,
    ]
    _attr_supported_features = (
        ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
    )

    def __init__(
        self,
        coordinator: TapoIrCoordinator,
        device: dict[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._device_id = device["device_id"]
        self._attr_unique_id = f"{self._device_id}_climate"
        self._attr_device_info = child_device_info(coordinator, device)
        self._attr_fan_modes = list(_FAN_TO_TAPO)
        self._swing_map = dict(_SWING_TO_TAPO)
        if coordinator.config_entry.options.get(CONF_AC_SWING, "legacy") == "legacy":
            self._swing_map = {
                "auto": (0, 7),
                "fixed": (1, 7),
                **{k: v for k, v in _SWING_TO_TAPO.items() if k.startswith("position_")},
            }
        self._attr_swing_modes = list(self._swing_map)
        self._last_temperature: float | None = None
        self._supports_mitsubishi_max = supports_mitsubishi_real_max(device.get("hex_data"))
        if self._supports_mitsubishi_max:
            self._attr_fan_modes = [*_FAN_TO_TAPO, _MITSUBISHI_MAX_FAN]
        self._remember_temperature()

    @property
    def _device(self) -> dict[str, Any] | None:
        return (self.coordinator.data or {}).get(self._device_id)

    @property
    def _state(self) -> dict[str, int]:
        return (self._device or {}).get("ac_state", {})

    def _remember_temperature(self) -> None:
        value = self._state.get("T")
        if value is not None and self.min_temp <= value <= self.max_temp:
            self._last_temperature = float(value)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._remember_temperature()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        return super().available and self._device is not None

    @property
    def hvac_mode(self) -> HVACMode | None:
        if self._state.get("P") == 0:
            return HVACMode.OFF
        if self._state.get("P") != 1:
            return None
        return _TAPO_TO_HVAC.get(self._state.get("M"))

    @property
    def hvac_action(self) -> HVACAction | None:
        if self.hvac_mode is None:
            return None
        return {
            HVACMode.OFF: HVACAction.OFF,
            HVACMode.COOL: HVACAction.COOLING,
            HVACMode.HEAT: HVACAction.HEATING,
            HVACMode.AUTO: HVACAction.IDLE,
            HVACMode.FAN_ONLY: HVACAction.FAN,
            HVACMode.DRY: HVACAction.DRYING,
        }[self.hvac_mode]

    @property
    def native_target_temperature(self) -> float | None:
        value = self._state.get("T")
        if value is not None and self.min_temp <= value <= self.max_temp:
            return float(value)
        return self._last_temperature

    if not hasattr(ClimateEntity, "native_target_temperature"):
        target_temperature = native_target_temperature

    @property
    def fan_mode(self) -> str | None:
        if (
            self.coordinator.is_mitsubishi_max_active(self._device_id)
            and self._state.get("S") == _FAN_TO_TAPO["high"]
        ):
            return _MITSUBISHI_MAX_FAN
        return _TAPO_TO_FAN.get(self._state.get("S"))

    @property
    def swing_mode(self) -> str | None:
        return next((k for k, (d, _) in self._swing_map.items() if d == self._state.get("D")), None)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Clarify that state is last-command state, not device feedback."""
        attributes: dict[str, Any] = {
            "state_source": "last_known_ir_profile",
            "raw_tapo_state": dict(self._state),
        }
        if self._supports_mitsubishi_max:
            attributes["mitsubishi_max_fan_active"] = self.coordinator.is_mitsubishi_max_active(
                self._device_id
            )
        return attributes

    async def _async_control_ac(
        self,
        *,
        pressed_fid: int | None = None,
        use_mitsubishi_max: bool | None = None,
        **changes: Any,
    ) -> None:
        """Preserve the transient MAX profile mapping across state changes."""
        await self.coordinator.async_control_ac(
            self._device_id,
            pressed_fid=pressed_fid,
            use_mitsubishi_max=use_mitsubishi_max,
            **changes,
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode is HVACMode.OFF:
            await self._async_control_ac(
                power=False,
                pressed_fid=1,
            )
            return
        if hvac_mode not in _HVAC_TO_TAPO:
            raise HomeAssistantError(f"Unsupported AC mode: {hvac_mode}")

        changes: dict[str, Any] = {
            "power": True,
            "mode": _HVAC_TO_TAPO[hvac_mode],
        }
        self._remember_temperature()
        if hvac_mode in _NON_TEMPERATURE_HVAC_MODES:
            changes["temp"] = -1
        else:
            if self._last_temperature is None:
                raise HomeAssistantError("No previous target temperature is available for this AC")
            changes["temp"] = round(self._last_temperature)

        await self._async_control_ac(
            pressed_fid=2,
            **changes,
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_control_ac(
            power=True,
            pressed_fid=1,
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_control_ac(
            power=False,
            pressed_fid=1,
        )

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            raise HomeAssistantError("A target temperature is required")
        rounded = round(float(temperature))
        if not self.min_temp <= rounded <= self.max_temp:
            raise HomeAssistantError(
                f"Target temperature must be {self.min_temp}-{self.max_temp} °C"
            )

        changes: dict[str, Any] = {"temp": rounded}
        if (hvac_mode := kwargs.get("hvac_mode")) is not None:
            if hvac_mode == HVACMode.OFF:
                await self.async_turn_off()
                return
            elif hvac_mode in _HVAC_TO_TAPO:
                changes.update(power=True, mode=_HVAC_TO_TAPO[hvac_mode])
                if hvac_mode in _NON_TEMPERATURE_HVAC_MODES:
                    changes["temp"] = -1
            else:
                raise HomeAssistantError(f"Unsupported AC mode: {hvac_mode}")
        elif _TAPO_TO_HVAC.get(self._state.get("M")) in _NON_TEMPERATURE_HVAC_MODES:
            # Off masks the last mode. Keep its -1 sentinel through the next power-on.
            self._last_temperature = float(rounded)
            self.async_write_ha_state()
            return

        await self._async_control_ac(
            pressed_fid=3,
            **changes,
        )
        self._last_temperature = float(rounded)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        if fan_mode == _MITSUBISHI_MAX_FAN:
            if not self._supports_mitsubishi_max:
                raise HomeAssistantError("MAX fan is not supported by this AC profile")
            await self._async_control_ac(
                wind_speed=_FAN_TO_TAPO["high"],
                pressed_fid=5,
                use_mitsubishi_max=True,
            )
            self.async_write_ha_state()
            return

        if fan_mode not in _FAN_TO_TAPO:
            raise HomeAssistantError(f"Unsupported fan mode: {fan_mode}")
        await self._async_control_ac(
            wind_speed=_FAN_TO_TAPO[fan_mode],
            pressed_fid=5,
            use_mitsubishi_max=False,
        )
        self.async_write_ha_state()

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        if swing_mode not in self._swing_map:
            raise HomeAssistantError(f"Unsupported swing mode: {swing_mode}")
        wind_direct, pressed_fid = self._swing_map[swing_mode]
        await self._async_control_ac(
            wind_direct=wind_direct,
            pressed_fid=pressed_fid,
        )
