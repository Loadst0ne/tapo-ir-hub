"""Offline regressions for API, entity and coordinator boundaries."""
from __future__ import annotations

import asyncio
import base64
import importlib
import sys
import unittest
from copy import deepcopy
from datetime import UTC, datetime
from enum import Enum, IntFlag, auto
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).parents[1] / "custom_components" / "tapo_ir"
PACKAGE = "runtime_test_pkg"


class HAError(Exception):
    pass


class Modes(str, Enum):
    OFF = "off"
    COOL = "cool"
    HEAT = "heat"
    AUTO = "auto"
    FAN_ONLY = "fan_only"
    DRY = "dry"
    HEATING = "heating"
    COOLING = "cooling"
    IDLE = "idle"
    FAN = "fan"
    DRYING = "drying"


class Features(IntFlag):
    TURN_ON = auto()
    TURN_OFF = auto()
    TARGET_TEMPERATURE = auto()
    FAN_MODE = auto()
    SWING_MODE = auto()


class EntryState(Enum):
    LOADED = auto()
    SETUP_RETRY = auto()


class CoordinatorEntity:
    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return self.coordinator.last_update_success

    def async_write_ha_state(self):
        pass

    async def async_added_to_hass(self):
        pass

    async def async_will_remove_from_hass(self):
        pass

    def _handle_coordinator_update(self):
        self.async_write_ha_state()


class DataCoordinator:
    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, hass, logger, **kwargs):
        self.hass = hass
        self.config_entry = kwargs["config_entry"]
        self.always_update = kwargs["always_update"]
        self.data = {}
        self.last_update_success = True
        self.last_exception = None
        self.shutdown_called = False

    def async_set_updated_data(self, value):
        self.data = value

    async def async_refresh(self):
        try:
            self.data = await self._async_update_data()
            self.last_update_success = True
        except HAError as err:
            self.last_update_success = False
            self.last_exception = err

    async def async_shutdown(self):
        self.shutdown_called = True


class ClimateEntity:
    @property
    def min_temp(self):
        return self._attr_min_temp

    @property
    def max_temp(self):
        return self._attr_max_temp


class Flow:
    def __init_subclass__(cls, **kwargs):
        pass


class Request:
    def __init__(self, method="", params=None):
        self.method = method
        self.params = params

    @classmethod
    def get_child_device_list(cls, index):
        return cls("get_child_device_list", {"start_index": index})


def module(name, **attributes):
    result = ModuleType(name)
    result.__path__ = []
    result.__dict__.update(attributes)
    sys.modules[name] = result
    return result


def load_runtime():
    package = module(PACKAGE)
    package.__path__ = [str(ROOT)]
    module("homeassistant")
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    module("homeassistant.config_entries", ConfigEntry=object, ConfigEntryState=EntryState,
           SIGNAL_CONFIG_ENTRY_CHANGED="entry_changed", ConfigEntryChange=SimpleNamespace(UPDATED="updated"),
           ConfigFlow=Flow, OptionsFlow=Flow, ConfigFlowResult=dict)
    module("homeassistant.const", Platform=SimpleNamespace(SWITCH="switch", INFRARED="infrared", BUTTON="button", CLIMATE="climate", REMOTE="remote", SENSOR="sensor"),
           ATTR_TEMPERATURE="temperature", UnitOfTemperature=SimpleNamespace(CELSIUS="C"),
           EVENT_HOMEASSISTANT_STOP="stop")
    module("homeassistant.exceptions", HomeAssistantError=HAError, ConfigEntryAuthFailed=HAError, ConfigEntryNotReady=HAError)
    module("homeassistant.helpers")
    module("homeassistant.helpers.device_registry", DeviceInfo=dict, DeviceEntry=object, async_get=Mock())
    module("homeassistant.helpers.entity_registry", async_get=Mock())
    module("homeassistant.helpers.entity", EntityCategory=SimpleNamespace(CONFIG="config", DIAGNOSTIC="diagnostic"),
           entity_sources=Mock())
    module("homeassistant.helpers.dispatcher", async_dispatcher_connect=Mock(),
           async_dispatcher_send=Mock())
    module("homeassistant.helpers.typing", ConfigType=dict)
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module("homeassistant.helpers.update_coordinator", CoordinatorEntity=CoordinatorEntity,
           DataUpdateCoordinator=DataCoordinator, UpdateFailed=HAError)
    module("homeassistant.helpers.issue_registry", async_create_issue=Mock(), async_delete_issue=Mock(),
           IssueSeverity=SimpleNamespace(WARNING="warning"))
    module("homeassistant.util")
    module("homeassistant.util.dt", utcnow=lambda: datetime.now(UTC))
    module("homeassistant.components")
    module("homeassistant.components.infrared",
           InfraredEmitterEntity=type("Emitter",(),{}),
           InfraredReceiverEntity=type("Receiver",(),{}),
           InfraredReceivedSignal=SimpleNamespace,
           InfraredCommand=SimpleNamespace,
           async_get_emitters=Mock(return_value=["infrared.tweezer"]),
           async_send_command=AsyncMock())
    module("homeassistant.components.switch", SwitchEntity=type("SwitchEntity", (), {}))
    module("homeassistant.components.button", ButtonEntity=type("ButtonEntity", (), {}))
    module("homeassistant.components.remote", RemoteEntity=type("RemoteEntity", (), {}))
    module("homeassistant.components.climate", ClimateEntity=ClimateEntity)
    module("homeassistant.components.climate.const", ClimateEntityFeature=Features, HVACAction=Modes, HVACMode=Modes)
    module(f"{PACKAGE}.compat", TapoRequest=Request, AuthCredential=lambda *args: args,
           DeviceConnectConfiguration=lambda **kwargs: kwargs, connect=AsyncMock())
    selector_names = ("NumberSelector", "NumberSelectorConfig", "SelectSelector", "SelectSelectorConfig",
                      "SelectOptionDict", "TextSelector", "TextSelectorConfig")
    module("homeassistant.helpers.selector", **{name: Mock() for name in selector_names},
           NumberSelectorMode=SimpleNamespace(BOX="box"), SelectSelectorMode=SimpleNamespace(DROPDOWN="dropdown"),
           TextSelectorType=SimpleNamespace(EMAIL="email", PASSWORD="password", TEXT="text"))
    module("voluptuous", Schema=lambda value: value,
           Required=lambda value, **kwargs: value, Optional=lambda value, **kwargs: value,
           All=lambda *args: args, Length=Mock(), In=Mock(), Coerce=Mock(), Range=Mock())
    module("homeassistant.helpers.service", async_register_admin_service=Mock())
    module("homeassistant.helpers.config_validation", entity_id=str, string=str, boolean=bool, ensure_list=list)
    module("homeassistant.components.websocket_api", ActiveConnection=object,
           require_admin=lambda fn: fn, websocket_command=lambda schema: lambda fn: fn,
           async_response=lambda fn: fn)
    modules = {
        name: importlib.import_module(f"{PACKAGE}.{name}")
        for name in ("api", "shared_api", "coordinator", "button", "remote", "climate", "config_flow", "websocket", "infrared", "waveforms", "switch")
    }
    module(f"{PACKAGE}.frontend", async_register_frontend=AsyncMock())
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.lifecycle", ROOT / "__init__.py")
    lifecycle = importlib.util.module_from_spec(spec)
    lifecycle.__package__ = PACKAGE
    spec.loader.exec_module(lifecycle)
    modules["lifecycle"] = lifecycle
    modules["flipir"] = importlib.import_module(f"{PACKAGE}.flipir")
    return SimpleNamespace(**modules)


with patch.dict(sys.modules):
    runtime = load_runtime()


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    def api(self):
        return runtime.api.TapoIrApi("test.invalid", "test-user", "test-password")

    def coordinator(self, api=None):
        api = api or SimpleNamespace(
            host="test.invalid", hub_id="hub", identifier_domain="tapo_ir",
            hub_name="Hub", hub_model="H110", hub_fw="test", async_close=AsyncMock(),
            async_control_ac=AsyncMock(), async_control_ac_profile=AsyncMock(),
        )
        return runtime.coordinator.TapoIrCoordinator(
            SimpleNamespace(bus=SimpleNamespace(async_fire=Mock()),
                            async_create_background_task=lambda coro, name, **kw: asyncio.create_task(coro)),
            SimpleNamespace(entry_id="ir", options={}), api, 300,
        )

    async def test_direct_pagination_and_duplicate_page_rejection(self):
        api = self.api()
        pages = [
            {"sum": 2, "child_device_list": [{"device_id": "one", "category": "ir.remote"}]},
            {"sum": 2, "child_device_list": [{"device_id": "two", "category": "ir.remote"}]},
        ]
        api._request = AsyncMock(side_effect=pages)
        self.assertEqual(len(await api.async_get_raw_devices()), 2)
        self.assertEqual(api._request.call_args_list[1].args[0].params["start_index"], 1)
        api._request = AsyncMock(side_effect=[pages[0], pages[0]])
        with self.assertRaisesRegex(runtime.api.TapoIrConnectionError, "repeated"):
            await api.async_get_raw_devices()

    async def test_direct_listing_rejects_protocol_errors(self):
        api = self.api()
        api._request = AsyncMock(return_value={"error_code": -1, "child_device_list": []})
        with self.assertRaises(runtime.api.TapoIrConnectionError):
            await api.async_get_raw_devices()

    async def test_runtime_auth_failure_uses_reauth_error(self):
        api = self.api()
        client = SimpleNamespace(execute_raw_request=AsyncMock(side_effect=RuntimeError("authentication failed")))
        api._get_client = AsyncMock(return_value=client)
        api._async_drop_device = AsyncMock()
        with self.assertRaises(runtime.api.TapoIrAuthError):
            await api._request(Request())
        self.assertEqual(client.execute_raw_request.await_count, 1)

    async def test_direct_writes_are_not_retried(self):
        api = self.api()
        client = SimpleNamespace(execute_raw_request=AsyncMock(side_effect=OSError("offline")))
        api._get_client = AsyncMock(return_value=client)
        api._async_drop_device = AsyncMock()
        with self.assertRaises(runtime.api.TapoIrConnectionError):
            await api.async_query_hub("addIrRemoteDevice", {})
        self.assertEqual(client.execute_raw_request.await_count, 1)

    async def test_cancelled_direct_request_drops_session(self):
        api = self.api()
        client = SimpleNamespace(execute_raw_request=AsyncMock(side_effect=asyncio.CancelledError()))
        api._get_client = AsyncMock(return_value=client)
        api._async_drop_device = AsyncMock()
        with self.assertRaises(asyncio.CancelledError):
            await api._request(Request())
        api._async_drop_device.assert_awaited_once()

    async def test_direct_validation_closes_success_and_failure(self):
        for failure in (None, runtime.api.TapoIrConnectionError("offline")):
            api = SimpleNamespace(async_connect=AsyncMock(side_effect=failure),
                                  async_enumerate=AsyncMock(), async_close=AsyncMock())
            with patch.object(runtime.config_flow, "TapoIrApi", return_value=api):
                if failure:
                    with self.assertRaises(runtime.api.TapoIrConnectionError):
                        await runtime.config_flow._validate_direct({"host": "host", "username": "user", "password": "test"})
                else:
                    self.assertIs(await runtime.config_flow._validate_direct(
                        {"host": "host", "username": "user", "password": "test"}), api)
            api.async_close.assert_awaited_once()

    async def test_initial_flow_keeps_direct_connection_option(self):
        flow = runtime.config_flow.TapoIrConfigFlow()
        flow.hass = object()
        flow.async_show_form = Mock(return_value={})
        hubs = [SimpleNamespace(entry_id="hub")]
        with patch.object(runtime.config_flow, "discover_shared_hubs", return_value=hubs), \
             patch.object(runtime.config_flow, "_shared_schema", return_value={}) as schema:
            await flow.async_step_user()
        schema.assert_called_once_with(hubs)

    async def test_failed_setup_closes_direct_client(self):
        api = SimpleNamespace(async_connect=AsyncMock(side_effect=runtime.api.TapoIrConnectionError("offline")),
                              async_close=AsyncMock())
        entry = SimpleNamespace(options={}, data={}, entry_id="entry", title="Hub")
        with (
            patch.object(runtime.lifecycle, "_build_api", return_value=api),
            self.assertRaises(HAError),
        ):
            await runtime.lifecycle.async_setup_entry(object(), entry)
        api.async_close.assert_awaited_once()

    async def test_failed_first_refresh_shuts_down_coordinator(self):
        api = SimpleNamespace(async_connect=AsyncMock(), async_close=AsyncMock())
        coordinator = SimpleNamespace(async_config_entry_first_refresh=AsyncMock(side_effect=HAError("offline")),
                                      async_shutdown=AsyncMock())
        entry = SimpleNamespace(options={}, data={}, entry_id="entry", title="Hub")
        with (
            patch.object(runtime.lifecycle, "_build_api", return_value=api),
            patch.object(runtime.lifecycle, "TapoIrCoordinator", return_value=coordinator),
            self.assertRaises(HAError),
        ):
            await runtime.lifecycle.async_setup_entry(object(), entry)
        coordinator.async_shutdown.assert_awaited_once()

    async def test_shared_refresh_is_fresh_and_checks_health(self):
        hub = SimpleNamespace(children=[])
        parent = SimpleNamespace(device=hub, last_update_success=True,
                                 async_refresh=AsyncMock(), async_request_refresh=AsyncMock())
        entry = SimpleNamespace(state=EntryState.LOADED, runtime_data=SimpleNamespace(parent_coordinator=parent),
                                title="Hub", entry_id="core")
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _: entry))
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        self.assertEqual(await api.async_get_raw_devices(), [])
        parent.async_refresh.assert_awaited_once()
        parent.async_request_refresh.assert_not_awaited()
        parent.last_update_success = False
        with self.assertRaises(runtime.api.TapoIrConnectionError):
            await api.async_get_raw_devices()

    async def test_coordinator_shutdown_and_timestamp_notifications(self):
        coordinator = self.coordinator()
        self.assertTrue(coordinator.always_update)
        await coordinator.async_shutdown()
        self.assertTrue(coordinator.shutdown_called)
        coordinator.api.async_close.assert_awaited_once()

    async def test_concurrent_ac_changes_preserve_both_fields(self):
        coordinator = self.coordinator()
        coordinator.data = {"ac": {"ac_state": {"P": 1, "M": 0, "T": 22, "S": 1, "D": 0}}}

        async def send(*args, **kwargs):
            await asyncio.sleep(0)

        coordinator.api.async_control_ac.side_effect = send
        await asyncio.gather(
            coordinator.async_control_ac("ac", temp=24),
            coordinator.async_control_ac("ac", wind_speed=3),
        )
        state = coordinator.data["ac"]["ac_state"]
        self.assertEqual((state["T"], state["S"]), (24, 3))

    async def test_post_write_refresh_failure_is_not_silent(self):
        coordinator = self.coordinator()
        coordinator.api.async_enumerate = AsyncMock(side_effect=runtime.api.TapoIrConnectionError("offline"))
        with self.assertRaisesRegex(HAError, "write completed"):
            await coordinator.async_refresh_after_mutation()

    async def test_numeric_key_identity_survives_protocol_rename(self):
        coordinator = self.coordinator()
        key = {"id": 1, "name": "old", "label": "Power", "icon": "mdi:power"}
        device = {"device_id": "remote", "name": "Remote", "keys": [key]}
        button = runtime.button.TapoIrKeyButton(coordinator, device, key, "remote_key_1")
        coordinator.data = {"remote": {**device, "keys": [{**key, "name": "new"}]}}
        coordinator.async_fire = AsyncMock()
        self.assertTrue(button.available)
        await button.async_press()
        coordinator.async_fire.assert_awaited_once_with("remote", "new")

    async def test_remote_resolves_exact_names_and_validates_before_transmission(self):
        coordinator = self.coordinator()
        keys = [
            {"name": "power", "label": "Source", "slug": "source"},
            {"name": "source", "label": "Input", "slug": "input"},
        ]
        device = {"device_id": "remote", "name": "Remote", "keys": keys}
        coordinator.data = {"remote": device}
        remote = runtime.remote.TapoIrRemote(coordinator, device)
        remote.entity_id = "remote.test"
        coordinator.async_fire = AsyncMock()
        self.assertEqual(remote._resolve_key("source"), "source")
        with self.assertRaises(HAError):
            await remote.async_send_command(["power", "invalid"])
        coordinator.async_fire.assert_not_awaited()
        with patch.object(runtime.remote.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            await remote.async_send_command(["power"], num_repeats=2, delay_secs=1)
            sleep.assert_awaited_once_with(1)

    async def test_climate_unknown_and_combined_mode_temperature(self):
        coordinator = self.coordinator()
        device = {"device_id": "ac", "name": "AC", "ac_state": {}}
        coordinator.data = {"ac": device}
        climate = runtime.climate.TapoIrAcClimate(coordinator, device)
        self.assertIsNone(climate.hvac_mode)
        self.assertIsNone(climate.hvac_action)
        coordinator.async_control_ac = AsyncMock()
        await climate.async_set_temperature(temperature=23, hvac_mode=Modes.HEAT)
        coordinator.async_control_ac.assert_awaited_once_with(
            "ac",
            pressed_fid=3,
            use_mitsubishi_max=None,
            temp=23,
            power=True,
            mode=1,
        )

    async def test_inventory_isolates_failed_hubs(self):
        good, bad = self.coordinator(), self.coordinator()
        good.manager.async_configuration = AsyncMock(return_value=[])
        bad.manager.async_configuration = AsyncMock(side_effect=HAError("offline"))
        entries = [
            SimpleNamespace(entry_id=name, title=name, state=EntryState.LOADED, runtime_data=item, data={})
            for name, item in (("bad", bad), ("good", good))
        ]
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda _: entries))
        connection = SimpleNamespace(send_result=Mock(), send_error=Mock())
        await runtime.websocket.ws_list(hass, connection, {"id": 1})
        result = connection.send_result.call_args.args[1]
        self.assertEqual([hub["entry_id"] for hub in result["hubs"]], ["good"])
        self.assertEqual(result["errors"][0]["entry_id"], "bad")

    async def test_reference_saves_read_only_selected_hub(self):
        ws = runtime.websocket
        selected = self.coordinator()
        selected.data = {"box": {}}
        selected.last_update_success = True
        sample = {"pulse": "600,700,600", "pwm": 26}
        selected.manager.async_read_keys = AsyncMock(return_value={"key_list": [
            {**sample, "key_name": "private"}, {"pulse": None}, {"pulse": "123", "pwm": None}
        ]})
        hass = SimpleNamespace(config=SimpleNamespace(path=lambda *p: "test"))
        connection = SimpleNamespace(send_result=Mock(), send_error=Mock())
        message = {"id": 12, "entry_id": "hub", "remote_device_id": "box", "action": "saved"}
        with patch.object(ws, "_entry_coordinator", return_value=selected) as resolve:
            await ws.ws_reference(hass, connection, {**message, "remote_device_id": "other"})
            selected.using_cached_data = True
            await ws.ws_reference(hass, connection, message)
            selected.manager.async_read_keys.assert_not_awaited()
            self.assertEqual(connection.send_error.call_count, 2)
            selected.using_cached_data = False
            await ws.ws_reference(hass, connection, message)
            resolve.assert_called_with(hass, "hub")
            selected.manager.async_read_keys.assert_awaited_once_with("box")
            connection.send_result.assert_called_once_with(12, {"codes": [sample], "omitted": 2})

    async def test_reference_compare_never_reads_hub(self):
        ws = runtime.websocket
        selected = self.coordinator()
        selected.manager.async_read_keys = AsyncMock()
        hass = SimpleNamespace(config=SimpleNamespace(path=lambda *p: "test"),
                               async_add_executor_job=AsyncMock(return_value={"leaders": 1}))
        connection = SimpleNamespace(send_result=Mock(), send_error=Mock())
        message = {"id": 2, "entry_id": "hub", "action": "match"}
        with patch.object(ws, "_entry_coordinator", return_value=selected):
            await ws.ws_reference(hass, connection, message)
            await ws.ws_reference(hass, connection, {**message, "codes": [{"pulse":"3"*40000}]*51})
            self.assertEqual(connection.send_error.call_count, 2)
            codes = [{"pwm": 26, "pulse": "500,500,500"}]
            await ws.ws_reference(hass, connection, {**message, "codes": codes})
            hass.async_add_executor_job.assert_awaited_once_with(ws.irdb.identify, Path("test"), codes)
            connection.send_result.assert_called_once_with(2, {"leaders": 1})
            selected.manager.async_read_keys.assert_not_awaited()

    async def test_reference_install_shared_survives_cancel(self):
        ws = runtime.websocket
        gate = asyncio.Event()
        hass = SimpleNamespace(data={}, async_create_background_task=lambda coro, _: asyncio.create_task(coro))

        async def build(*args):
            await gate.wait()
            return {"ready": True}

        with patch.object(ws, "_download_reference", side_effect=build) as shared:
            first = asyncio.create_task(ws._enable_reference(hass, Path("sample")))
            other = asyncio.create_task(ws._enable_reference(hass, Path("sample")))
            await asyncio.sleep(0)
            first.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await first
            gate.set()
            self.assertEqual(await other, {"ready": True})
            self.assertEqual(hass.data, {})
            shared.assert_awaited_once()

    async def test_delete_websocket_requires_confirmation_and_refreshes(self):
        coordinator = self.coordinator()
        coordinator.manager.async_delete_key = AsyncMock(
            return_value={"deleted_key_name": "source", "verified": True}
        )
        coordinator.async_refresh_after_mutation = AsyncMock()
        connection = SimpleNamespace(send_result=Mock(), send_error=Mock())
        message = {"id": 1, "remote_device_id": "remote", "key_reference": "source", "confirmation": ""}
        with patch.object(runtime.websocket, "_remote_coordinator", return_value=coordinator) as resolve:
            await runtime.websocket.ws_delete_key(object(), connection, message)
            resolve.assert_not_called()
            coordinator.manager.async_delete_key.assert_not_awaited()
            self.assertEqual(connection.send_error.call_args.args[1], "confirmation_required")
            connection.send_error.reset_mock()
            await runtime.websocket.ws_delete_key(object(), connection, {**message, "confirmation": "DELETE"})
            resolve.assert_called_once()
            coordinator.manager.async_delete_key.assert_awaited_once_with("remote", "source")
            coordinator.async_refresh_after_mutation.assert_awaited_once()
            connection.send_error.assert_not_called()
            self.assertTrue(connection.send_result.call_args.args[1]["verified"])
            connection.send_result.reset_mock()
            coordinator.manager.async_delete_key.side_effect = HAError("Delete rejected")
            await runtime.websocket.ws_delete_key(object(), connection, {**message, "confirmation": "DELETE"})
            connection.send_result.assert_not_called()
            self.assertEqual(connection.send_error.call_args.args[2], "Delete rejected")

    async def test_stop_is_scoped_to_requested_hub(self):
        selected, other = self.coordinator(), self.coordinator()
        selected.manager.async_stop_learning = AsyncMock(return_value=True)
        other.manager.async_stop_learning = AsyncMock(return_value=True)
        connection = SimpleNamespace(send_result=Mock(), send_error=Mock())
        with patch.object(runtime.websocket, "_entry_coordinator", return_value=selected):
            await runtime.websocket.ws_stop_learn(
                object(), connection, {"id": 1, "entry_id": "selected"}
            )
        selected.manager.async_stop_learning.assert_awaited_once()
        other.manager.async_stop_learning.assert_not_awaited()

    async def test_kitchen_paused_and_stale_hub_cannot_capture_or_save(self):
        coordinator = self.coordinator()
        coordinator.manager.async_capture_signal = AsyncMock()
        coordinator.manager.async_create_remote = AsyncMock()
        entry = SimpleNamespace(
            entry_id="kitchen",
            domain="tapo_ir",
            title="Kitchen Black Eye",
            disabled_by="user",
            state=EntryState.SETUP_RETRY,
            runtime_data=coordinator,
        )
        config = SimpleNamespace(async_get_entry=lambda _: entry, async_entries=lambda _: [entry])
        hass = SimpleNamespace(config_entries=config)
        connection = SimpleNamespace(send_result=Mock(), send_error=Mock())
        msg = {"id": 1, "entry_id": "kitchen", "timeout": 30, "name": "Fan", "keys": []}
        await runtime.websocket.ws_hub(hass, connection, msg)
        self.assertEqual(
            connection.send_result.call_args.args[1],
            {"name": "Kitchen Black Eye", "ready": False, "paused": True},
        )
        await runtime.websocket.ws_list(hass, connection, msg)
        self.assertEqual(connection.send_result.call_args.args[1], {"hubs": [], "errors": []})
        for disabled in ("user", None):
            entry.disabled_by = disabled
            entry.state = EntryState.LOADED
            coordinator.using_cached_data = not disabled
            await runtime.websocket.ws_learn(hass, connection, msg)
            await runtime.websocket.ws_create_remote(hass, connection, msg)
        self.assertEqual(connection.send_error.call_count, 4)
        coordinator.manager.async_capture_signal.assert_not_awaited()
        coordinator.manager.async_create_remote.assert_not_awaited()

    def test_native_ir_exact_period_round_trip(self):
        wf = runtime.waveforms
        for pwm in (24, 26):
            raw = {"pwm": pwm, "pulse": "9000,4500,560,560,560,99000"}
            hz, timings = wf.decode_signal(raw)
            self.assertEqual(timings, [9000, -4500, 560, -560, 560, -99000])
            self.assertEqual(wf.encode_signal(hz, timings), {"data": raw})
        for hz, values in [
            (0, [1, -2, 3]),
            (38000, [1, 2, 3]),
            (38000, [1, 0, 3]),
            (38000, [1, -2, 3000000]),
            (38000, [True, -1, 2]),
        ]:
            with self.assertRaises(ValueError):
                wf.encode_signal(hz, values)

    def test_wig_carriers_round_trip_through_pronto(self):
        wf = runtime.waveforms
        for period in range(17, 50):
            raw = {"name": "a", "pwm": period, "pulse": "9000,4500,560,560,560"}
            report = wf.wig_export(
                {"name": "Fan", "keys": [{"name": "a", "label": "Speed"}]},
                {"key_list": [raw]},
            )
            self.assertEqual(report["skipped"], [])
            words = [int(v, 16) for v in report["wig"]["signals"][0]["pronto"].split()]
            carrier = words[1] * 0.241246
            timings = [round(c * carrier) * (-1 if i % 2 else 1) for i, c in enumerate(words[4:-1])]
            hz = round(1_000_000 / carrier)
            self.assertEqual(wf.encode_signal(hz, timings)["data"]["pwm"], period)
        for hz in (20_000, 20_001, 20_202, 58_824):
            with self.assertRaises(ValueError):
                wf.encode_signal(hz, [560, -560, 560])
        for hz, pwm in ((20_203, 49), (58_823, 17)):
            self.assertEqual(wf.encode_signal(hz, [560, -560, 560])["data"]["pwm"], pwm)

    def test_wig_only_exports_portable_signals(self):
        buttons = [{"name": n, "label": "Speed"} for n in ("a", "b", "c", "d")]
        raw = [
            {"name": n, "pwm": 26, "pulse": p}
            for n, p in zip("abcd", ["9000,4500,560", "9000,4500,564,10000", None, "opaque"])
        ]
        report = runtime.waveforms.wig_export(
            {"name": "Kitchen fan", "keys": buttons}, {"key_list": raw}
        )
        self.assertEqual(report["wig"]["format"], "hair-wig/3")
        self.assertEqual(len(report["skipped"]), 2)
        signals = report["wig"]["signals"]
        self.assertEqual([s["alias"] for s in signals], ["Speed", "Speed (2)"])
        self.assertEqual(signals[0]["pronto"], "0000 006C 0002 0000 0159 00AD 0015 0000")
        self.assertNotIn("pulse", repr(report["wig"]))

    async def test_native_emitter_no_repeat_or_send_while_busy(self):
        c = self.coordinator()
        c.last_update_success = True
        c.api.async_query_hub = AsyncMock(return_value={})
        emitter = runtime.infrared.TapoEmitter(c)
        cmd = SimpleNamespace(
            modulation=38000, repeat_count=2, get_raw_timings=lambda: [9000, -4500, 560]
        )
        await emitter.async_send_command(cmd)
        c.api.async_query_hub.assert_awaited_once_with(
            "sendIrCmd", {"data": {"pwm": 26, "pulse": "9000,4500,560"}}
        )
        async with c.manager._lock:
            with self.assertRaises(HAError):
                await emitter.async_send_command(cmd)
        c.using_cached_data = True
        with self.assertRaises(HAError):
            await emitter.async_send_command(cmd)
        self.assertEqual(c.api.async_query_hub.await_count, 1)

    async def test_native_receive_only_publishes_explicit_capture(self):
        c = self.coordinator()
        c.last_update_success = True
        c.ir_receiver = rx = runtime.infrared.TapoReceiver(c)
        rx._handle_received_signal = Mock()
        c.api.async_query_hub = AsyncMock(
            side_effect=[{}, {"recv_status": 0, "pwm": 26, "pulse": "9000,4500,560"}, {}] * 2
        )
        c.api.async_query_hub.assert_not_awaited()
        await c.manager.async_capture_signal(None, 5, session="wizard")
        rx._handle_received_signal.assert_not_called()
        await runtime.button.TapoListenButton(c).async_press()
        rx._handle_received_signal.assert_called_once()
        self.assertEqual(rx._handle_received_signal.call_args.args[0].timings, [9000, -4500, 560])
        self.assertEqual(c.api.async_query_hub.await_args.args, ("stopIrReceiveMode",))

    async def capture_pair(self, switch_first=False):
        c = self.coordinator()
        c.api.async_query_hub = AsyncMock(return_value={})
        rx = runtime.infrared.TapoReceiver(c)
        rx.entity_id = "infrared.hub_ir_receiver_manual"
        rx._handle_received_signal = Mock()
        sw = runtime.switch.TapoCaptureSwitch(c)
        sw.entity_id = "switch.renamed_capture_2"
        for entity in ((sw, rx) if switch_first else (rx, sw)):
            await entity.async_added_to_hass()
        return c, rx, sw

    async def test_capture_contract_uses_current_same_device_switch_in_either_setup_order(self):
        for first in (True, False):
            c, rx, sw = await self.capture_pair(first)
            self.assertEqual(sw._attr_device_info, rx._attr_device_info)
            self.assertTrue(sw.available)
            self.assertFalse(sw.is_on)
            self.assertEqual(rx.extra_state_attributes, {
                "capture_mode": "single", "capturing": False,
                "capture_switch": "switch.renamed_capture_2",
            })
            sw.entity_id = "switch.user_choice"
            self.assertEqual(rx.extra_state_attributes["capture_switch"], sw.entity_id)
            await sw.async_will_remove_from_hass()
            self.assertNotIn("capture_switch", rx.extra_state_attributes)
            await rx.async_will_remove_from_hass()
            self.assertFalse(sw.available)
            c.api.async_query_hub.assert_not_awaited()

    async def test_selected_switch_opens_once_and_publishes_before_closing(self):
        c, rx, sw = await self.capture_pair()
        other, _, other_sw = await self.capture_pair()
        c.api.async_query_hub.side_effect = [
            {}, {"recv_status": 0, "pwm": 26, "pulse": "9000,4500,560"}, {},
        ]
        events = []
        rx._handle_received_signal.side_effect = lambda frame: events.append(
            (sw.is_on, rx.extra_state_attributes["capturing"], frame.timings)
        )
        await asyncio.gather(sw.async_turn_on(), sw.async_turn_on())
        self.assertTrue(sw.is_on)
        end = datetime.fromisoformat(rx.extra_state_attributes["window_ends_at"])
        self.assertTrue(0 < (end - datetime.now(UTC)).total_seconds() <= 30)
        self.assertFalse(await c.manager.async_stop_learning())
        self.assertFalse(other_sw.is_on)
        await asyncio.wait_for(rx._task, 2)
        self.assertEqual(events, [(True, True, [9000, -4500, 560])])
        self.assertFalse(sw.is_on)
        self.assertNotIn("window_ends_at", rx.extra_state_attributes)
        self.assertEqual([a.args[0] for a in c.api.async_query_hub.await_args_list],
                         ["startIrReceiveMode", "getIrReceiveStatus", "stopIrReceiveMode"])
        other.api.async_query_hub.assert_not_awaited()

    async def test_capture_cancel_drops_inflight_frame_and_stops_once(self):
        c, rx, sw = await self.capture_pair()
        polling, release = asyncio.Event(), asyncio.Event()

        async def query(method):
            if method == "getIrReceiveStatus":
                polling.set()
                await release.wait()
                return {"recv_status": 0, "pwm": 26, "pulse": "9000,4500,560"}
            return {}

        c.api.async_query_hub.side_effect = query
        await sw.async_turn_on()
        await asyncio.wait_for(polling.wait(), 2)
        closing = asyncio.create_task(sw.async_turn_off())
        await asyncio.wait_for(rx.stop_requested.wait(), 1)
        with self.assertRaisesRegex(HAError, "stopping"):
            await sw.async_turn_on()
        release.set()
        await asyncio.wait_for(closing, 1)
        await sw.async_turn_off()
        rx._handle_received_signal.assert_not_called()
        self.assertEqual(c.api.async_query_hub.await_count, 3)
        self.assertEqual(c.api.async_query_hub.await_args.args, ("stopIrReceiveMode",))
        self.assertFalse(sw.is_on)

    async def test_capture_refused_or_cancelled_before_ack_never_claims_active(self):
        c, rx, sw = await self.capture_pair()
        c.api.async_query_hub.side_effect = [HAError("start rejected"), {}]
        with self.assertRaisesRegex(HAError, "start rejected"):
            await sw.async_turn_on()
        self.assertFalse(sw.is_on)
        starting, release = asyncio.Event(), asyncio.Event()

        async def query(method):
            if method == "startIrReceiveMode":
                starting.set()
                await release.wait()
            return {}

        c.api.async_query_hub.side_effect = query
        opening = asyncio.create_task(sw.async_turn_on())
        await asyncio.wait_for(starting.wait(), 1)
        self.assertFalse(rx.capturing)
        closing = asyncio.create_task(sw.async_turn_off())
        await asyncio.wait_for(rx.stop_requested.wait(), 1)
        release.set()
        await asyncio.wait_for(closing, 1)
        with self.assertRaisesRegex(HAError, "stopped"):
            await opening
        self.assertFalse(sw.is_on)
        self.assertEqual([a.args[0] for a in c.api.async_query_hub.await_args_list],
                         ["startIrReceiveMode", "stopIrReceiveMode"] * 2)

    async def test_capture_switch_leaves_wizard_session_alone(self):
        c, rx, sw = await self.capture_pair()
        started, release = asyncio.Event(), asyncio.Event()

        async def query(method):
            if method == "getIrReceiveStatus":
                started.set()
                await release.wait()
                return {"recv_status": 0, "pwm": 26, "pulse": "9000,4500,560"}
            return {}

        c.api.async_query_hub.side_effect = query
        wizard = asyncio.create_task(c.manager.async_capture_signal(None, 5, session="wizard"))
        await asyncio.wait_for(started.wait(), 1)
        await sw.async_turn_off()
        with self.assertRaisesRegex(HAError, "operation is in progress"):
            await sw.async_turn_on()
        self.assertFalse(sw.is_on)
        release.set()
        self.assertTrue((await wizard)["verified"])
        rx._handle_received_signal.assert_not_called()
        self.assertEqual(c.api.async_query_hub.await_count, 3)

    async def test_capture_timeout_switch_and_manual_button(self):
        c, rx, sw = await self.capture_pair()
        c.api.async_query_hub.side_effect = [{}, TimeoutError(), {}] * 2
        await sw.async_turn_on()
        await asyncio.wait_for(rx._task, 2)
        self.assertFalse(sw.is_on)
        with self.assertRaisesRegex(HAError, "30 seconds"):
            await runtime.button.TapoListenButton(c).async_press()
        self.assertFalse(sw.is_on)
        rx._handle_received_signal.assert_not_called()
        self.assertEqual(c.api.async_query_hub.await_count, 6)

    async def test_capture_reports_failed_hardware_stop_and_releases_lock(self):
        c, rx, sw = await self.capture_pair()
        c.api.async_query_hub.side_effect = [{}, HAError("stop failed"), {}, {}]
        await sw.async_turn_on()
        with (
            self.assertLogs(runtime.infrared._LOGGER, level="WARNING"),
            self.assertRaisesRegex(HAError, "stop failed"),
        ):
            await sw.async_turn_off()
        self.assertFalse(sw.is_on)
        self.assertFalse(c.manager._lock.locked())
        await sw.async_turn_on()
        await sw.async_turn_off()
        rx._handle_received_signal.assert_not_called()
        self.assertEqual([a.args[0] for a in c.api.async_query_hub.await_args_list],
                         ["startIrReceiveMode", "stopIrReceiveMode"] * 2)

    async def test_capture_stops_on_loss_of_availability_or_unload(self):
        for why in ("switch", "receiver", "offline"):
            c, rx, sw = await self.capture_pair()
            await sw.async_turn_on()
            if why == "switch":
                await sw.async_will_remove_from_hass()
            elif why == "receiver":
                await rx.async_will_remove_from_hass()
                with self.assertRaisesRegex(HAError, "Enable"):
                    await sw.async_turn_on()
            else:
                c.using_cached_data = True
                rx._handle_coordinator_update()
                await asyncio.wait_for(rx._task, 2)
                with self.assertRaisesRegex(HAError, "offline"):
                    await sw.async_turn_on()
            self.assertFalse(sw.is_on)
            self.assertFalse(rx.capturing)
            rx._handle_received_signal.assert_not_called()
            self.assertEqual(c.api.async_query_hub.await_args.args, ("stopIrReceiveMode",))

    async def test_pluck_routes_only_to_requested_observer(self):
        c = self.coordinator()
        c.last_update_success = True
        c.data = {"fan": {"keys": [{"name": "key1", "id": 7, "label": "Speed", "slug": "speed"}]}}
        raw = {
            "device_id": "fan", "key_list": [{"name": "key1", "id": 7, "pwm": 26, "pulse": "9000,4500,560"}]
        }
        c.api.async_get_raw_remote = AsyncMock(return_value=raw)
        c.api.async_query_hub = AsyncMock()
        c.api.async_fire = AsyncMock()
        with patch.object(runtime.remote.ir, "async_send_command", new_callable=AsyncMock) as send:
            await runtime.remote.async_replay(c, "fan", "Speed", "infrared.tweezer")
            self.assertEqual(send.await_args.args[1], "infrared.tweezer")
            self.assertEqual(send.await_args.args[2].get_raw_timings(), [9000, -4500, 560])
            with self.assertRaises(HAError):
                await runtime.remote.async_replay(c, "fan", "Speed", "infrared.unrelated")
            raw["key_list"][0]["pulse"] = None
            with self.assertRaises(HAError):
                await runtime.remote.async_replay(c, "fan", "Speed", "infrared.tweezer")
            send.assert_awaited_once()
        c.api.async_query_hub.assert_not_awaited()
        c.api.async_fire.assert_not_awaited()

    async def test_hub_icons_are_scoped_and_do_not_expose_signals(self):
        c = self.coordinator()
        c.data = {
            "fan": {
                "name": "Kitchen fan",
                "keys": [
                    {
                        "id": 7,
                        "name": "speed",
                        "label": "Speed",
                        "icon": "mdi:fan",
                        "pulse": "private",
                    },
                    {"id": -1, "name": "timer", "label": "Timer", "icon": "mdi:timer"},
                ],
            }
        }
        registry = Mock()
        entities = {
            eid: SimpleNamespace(entity_id=eid, config_entry_id="ir", icon=None)
            for eid in ("remote.fan_remote", "button.fan_key_7", "button.fan_key_timer")
        }
        registry.async_get_entity_id.side_effect = lambda domain, platform, uid: f"{domain}.{uid}"
        registry.async_get.side_effect = entities.get
        registry.async_update_entity.side_effect = lambda eid, icon: setattr(
            entities[eid], "icon", icon
        )
        ws = runtime.websocket
        connection = Mock()
        changes = [
            {"icon": "phu:fan"},
            {"key_name": "speed", "icon": "mdi:fan-speed-3"},
            {"key_name": "timer", "icon": "mdi:clock"},
        ]
        message = {"id": 1, "entry_id": "ir", "remote_device_id": "fan", "changes": changes}
        with (
            patch.object(ws.er, "async_get", return_value=registry),
            patch.object(ws, "_entry_coordinator", return_value=c),
        ):
            await ws.ws_set_icons(None, connection, message)
            connection.send_result.assert_called_once_with(1, {"updated": 3})
            view = ws._remote_choices(None, c)[0]
            self.assertEqual(view["icon"], "phu:fan")
            self.assertEqual([k["icon"] for k in view["buttons"]], ["mdi:fan-speed-3", "mdi:clock"])
            self.assertNotIn("private", repr(view))
            await ws.ws_set_icons(None, connection, {**message, "changes": [{"icon": ""}]})
            self.assertIsNone(entities["remote.fan_remote"].icon)
            registry.async_update_entity.reset_mock()
            await ws.ws_set_icons(None, connection, {**message, "remote_device_id": "other"})
            await ws.ws_set_icons(
                None,
                connection,
                {**message, "changes": changes + [{"key_name": "wrong", "icon": ""}]},
            )
            await ws.ws_set_icons(None, connection, {**message, "changes": changes + changes})
            self.assertEqual(connection.send_error.call_count, 3)
            entities["button.fan_key_7"].config_entry_id = "another"
            self.assertIsNone(ws._icon_targets(None, c, "fan", changes))
            self.assertIsNone(ws._remote_choices(None, c)[0]["buttons"][0]["icon"])
            registry.async_update_entity.assert_not_called()

    async def test_kitchen_learn_save_and_discover_child_over_shared_parent(self):
        # Synthetic parent with the same two IR child types and an unrelated sensor.
        # Every mutation is invisible until the next explicit parent refresh.
        raw = {
            "tv": {"device_id": "tv", "model": "TV", "category": "ir.remote", "key_list": []},
            "box": {"device_id": "box", "model": "Box", "category": "ir.remote", "key_list": []},
            "sensor": {"device_id": "sensor", "category": "sensor"},
        }
        original = deepcopy(raw)
        calls = []

        async def hub_query(query, retry_count):
            method, args = next(iter(query.items()))
            calls.append(method)
            if method == "getIrReceiveStatus":
                return {method: {"recv_status": 0, "pwm": 26, "pulse": "100,200,300"}}
            self.assertEqual(retry_count, 0)
            if method == "addIrRemoteDevice":
                raw["new"] = {**args, "device_id": "new"}
                return {method: {"device_id": "new"}}
            self.assertIn(method, ("startIrReceiveMode", "stopIrReceiveMode"))
            return {method: {}}

        async def child_query(query, retry_count):
            method, args = next(iter(query.items()))
            calls.append(method)
            if method == "setKeyInfo":
                self.assertEqual(retry_count, 0)
                keys = raw["new"].setdefault("key_list", [])
                keys.extend(args["edit_key_list"])
                raw["new"]["key_sum"] = len(keys)
            elif method == "setDeviceInfo":
                raw["new"].update(args)
            elif method in ("get_device_info", "getKeyListInfo"):
                return {method: deepcopy(raw["new"])}
            else:
                self.fail(method)
            return {method: {}}

        hub = SimpleNamespace(
            host="test.invalid",
            alias="Kitchen Black Eye",
            model="H110",
            device_id="hub",
            protocol=SimpleNamespace(query=hub_query),
        )

        async def refresh():
            hub.children = [
                SimpleNamespace(_info=deepcopy(v), protocol=SimpleNamespace(query=child_query))
                for v in raw.values()
            ]

        await refresh()
        parent = SimpleNamespace(
            device=hub, last_update_success=True, async_refresh=AsyncMock(side_effect=refresh)
        )
        core = SimpleNamespace(
            state=EntryState.LOADED,
            runtime_data=SimpleNamespace(parent_coordinator=parent),
            title="Kitchen Black Eye H110",
            entry_id="core",
        )
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _: core))
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        await api.async_connect()
        c = self.coordinator(api)
        await c.async_refresh()
        self.assertEqual(set(c.data), {"tv", "box"})
        parent.async_refresh.assert_not_awaited()
        self.assertEqual(
            runtime.button.hub_device_info(c)["configuration_url"], "homeassistant://tapo-ir/ir"
        )
        capture = await c.manager.async_capture_signal(None, 5, session="kitchen")
        self.assertEqual(calls, ["startIrReceiveMode", "getIrReceiveStatus", "stopIrReceiveMode"])
        self.assertEqual(raw, original)
        first = {"label": "Speed", "code": capture["code"]}
        with self.assertRaisesRegex(HAError, "different name"):
            await c.manager.async_create_remote("Fan", [first, {**first, "label": " speed "}])
        self.assertNotIn("addIrRemoteDevice", calls)
        result = await c.manager.async_create_remote(
            "Fan", [first, {"label": "Timer", "code": capture["code"]}]
        )
        self.assertEqual(len(result["keys"]), 2)
        self.assertTrue(result["keys"][0]["waveform_verified"])
        await c.async_refresh_after_mutation(fresh_parent=True)
        self.assertEqual(parent.async_refresh.await_count, 4)
        self.assertEqual(set(c.data), {"tv", "box", "new"})
        self.assertEqual({k: raw[k] for k in original}, original)
        self.assertEqual(base64.b64decode(raw["new"]["nickname"]), b"Fan")
        self.assertEqual([k["label"] for k in c.data["new"]["keys"]], ["Speed", "Timer"])
        self.assertEqual(
            runtime.button.child_device_info(c, c.data["new"])["via_device"], ("tplink", "hub")
        )
        registry = Mock()
        registry.async_get_or_create_from_info.return_value.id = "ir-hub-page"
        with patch.object(runtime.button.dr, "async_get", return_value=registry):
            runtime.button.register_hub(hass, c)
        self.assertEqual(
            runtime.button.child_device_info(c, c.data["new"])["via_device_id"], "ir-hub-page"
        )
        self.assertEqual(
            registry.async_get_or_create_from_info.call_args.kwargs["config_entry_id"], "ir"
        )
        self.assertFalse(any(name.startswith("send") for name in calls))

    async def test_parent_recovery_does_not_reenable_paused_entry(self):
        child = SimpleNamespace(
            data={"connection_mode": "shared", "tplink_entry_id": "core"},
            disabled_by="user",
            entry_id="ir",
            state=Mock(recoverable=True),
        )
        parent = SimpleNamespace(domain="tplink", state=EntryState.LOADED, entry_id="core")
        entries = SimpleNamespace(async_entries=lambda _: [child], async_schedule_reload=Mock())
        hass = SimpleNamespace(config_entries=entries, bus=Mock())
        with (
            patch.object(runtime.lifecycle, "async_dispatcher_connect") as connect,
            patch.object(runtime.lifecycle, "async_register_websocket_api"),
            patch.object(
                runtime.lifecycle,
                "ConfigEntryState",
                SimpleNamespace(LOADED=EntryState.LOADED, SETUP_IN_PROGRESS=object()),
            ),
        ):
            await runtime.lifecycle.async_setup(hass, {})
            callback = connect.call_args.args[2]
            callback("updated", parent)
            entries.async_schedule_reload.assert_not_called()
            child.disabled_by = None
            callback("updated", parent)
            entries.async_schedule_reload.assert_called_once_with("ir")

    async def test_reconcile_reads_the_selected_device_without_writing(self):
        c = self.coordinator()
        key = {
            "name": "key9",
            "display_name": base64.b64encode(b"Timer").decode(),
            "pwm": 26,
            "pulse": "900,450,500",
        }
        raw = {"device_id": "fan", "key_list": [key]}
        c.api.async_get_raw_remote = AsyncMock(return_value=raw)
        c.api.async_query_child = AsyncMock()
        c.async_refresh_after_mutation = AsyncMock()
        conn = SimpleNamespace(send_result=Mock(), send_error=Mock())
        msg = {
            "entry_id": "ir",
            "remote_device_id": "fan",
            "id": 3,
            "label": "Timer",
            "code": '{"pwm":26,"pulse":"900,450,500"}',
        }
        remote = {"id": "fan", "buttons": [{"key_name": "key9", "label": "Timer"}]}
        ws = runtime.websocket
        with (
            patch.object(ws, "_entry_coordinator", return_value=c),
            patch.object(ws, "_remote_choices", return_value=[remote]),
        ):
            for keys, expected in [
                ([key], "verified"),
                ([], "absent"),
                ([key, key], "conflict"),
                ([dict(key, pulse=None)], "conflict"),
                ([dict(key, pwm=25)], "conflict"),
                ([dict(key, pulse="901,450,500")], "conflict"),
            ]:
                raw["key_list"] = keys
                await ws.ws_check_key(object(), conn, msg)
                conn.send_error.assert_not_called()
                result = conn.send_result.call_args.args[1]
                self.assertEqual(result["state"], expected)
                self.assertEqual(result["remote"], remote)
                self.assertEqual("key_name" in result, expected == "verified")
                self.assertNotIn("pulse", repr(result))
            raw["device_id"] = "other"
            await ws.ws_check_key(object(), conn, msg)
            conn.send_error.assert_called_once()
        c.api.async_get_raw_remote.assert_awaited_with("fan")
        c.api.async_query_child.assert_not_awaited()

    async def test_private_ready_follows_ack_and_is_suppressed_on_cancel_or_failure(self):
        for outcome in ("capture", "cancel", "failure"):
            c = self.coordinator()
            waiting, release = asyncio.Event(), asyncio.Event()
            ready = Mock()

            async def query(method, waiting=waiting, release=release, outcome=outcome, ready=ready):
                if method == "startIrReceiveMode":
                    waiting.set()
                    await release.wait()
                    if outcome == "failure":
                        raise HAError("Start failed")
                if method == "getIrReceiveStatus":
                    ready.assert_called_once()
                    return {"recv_status": 0, "pwm": 26, "pulse": "900,450,500"}
                return {}

            c.api.async_query_hub = AsyncMock(side_effect=query)
            task = asyncio.create_task(
                c.manager.async_capture_signal(None, 5, session="one", on_ready=ready)
            )
            await asyncio.wait_for(waiting.wait(), 1)
            ready.assert_not_called()
            if outcome == "cancel":
                self.assertTrue(await c.manager.async_stop_learning(session="one"))
            release.set()
            if outcome == "capture":
                self.assertTrue((await task)["verified"])
                self.assertTrue(0 < ready.call_args.args[0] <= 5)
            else:
                with self.assertRaises(HAError):
                    await task
                ready.assert_not_called()

    async def test_session_isolation_and_stop_cleanup(self):
        c = self.coordinator()
        started = asyncio.Event()
        release = asyncio.Event()

        async def query(method):
            if method == "getIrReceiveStatus":
                started.set()
                await release.wait()
            return {}

        c.api.async_query_hub = AsyncMock(side_effect=query)
        task = asyncio.create_task(c.manager.async_capture_signal(None, 5, session="owner"))
        await asyncio.wait_for(started.wait(), 1)
        self.assertFalse(await c.manager.async_stop_learning(session="stale"))
        self.assertTrue(await c.manager.async_stop_learning(session="owner"))
        release.set()
        with self.assertRaisesRegex(HAError, "stopped"):
            await task
        self.assertEqual(c.api.async_query_hub.call_args.args, ("stopIrReceiveMode",))

    async def test_outage_cache_is_explicit_and_clears_on_recovery(self):
        c = self.coordinator()
        c.api.identifier_domain = "tplink"
        c.api.async_enumerate = AsyncMock(side_effect=runtime.api.TapoIrConnectionError("offline"))
        c.data = {"tv": {"device_id": "tv"}}
        with self.assertLogs(runtime.coordinator._LOGGER, level="WARNING"):
            await c.async_refresh()
        self.assertTrue(c.using_cached_data)
        self.assertEqual(list(c.data), ["tv"])
        self.assertEqual(c.parent_failure_count, 1)
        self.assertIsNone(c.last_scan)
        c.api.async_enumerate = AsyncMock(return_value=[{"device_id": "tv"}])
        await c.async_refresh()
        self.assertFalse(c.using_cached_data)
        self.assertEqual(c.parent_failure_count, 0)
        self.assertIsNotNone(c.last_scan)

    async def test_empty_h110_can_add_first_remote(self):
        hub = SimpleNamespace(children=[], model="H110", device_id="hub", host="test.invalid")
        entry = SimpleNamespace(
            state=EntryState.LOADED,
            entry_id="core",
            title="Hub",
            runtime_data=SimpleNamespace(parent_coordinator=SimpleNamespace(device=hub)),
        )
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda _: [entry]))
        self.assertEqual(len(runtime.shared_api.discover_shared_hubs(hass)), 1)
        hub.model = "P100"
        self.assertFalse(runtime.shared_api.discover_shared_hubs(hass))

    async def test_off_preserves_sentinel_and_recalls_temperature_when_cooling(self):
        for mode in (2, 3, 4):
            c = self.coordinator()
            d = {
                "device_id": "ac",
                "name": "AC",
                "ac_state": {"P": 0, "M": mode, "T": -1, "S": 1, "D": 0},
            }
            c.data = {"ac": d}
            entity = runtime.climate.TapoIrAcClimate(c, d)
            await entity.async_set_temperature(temperature=24)
            c.api.async_control_ac.assert_not_awaited()
            await entity.async_turn_on()
            self.assertEqual(c.api.async_control_ac.await_args.kwargs["current_state"]["T"], -1)
            await entity.async_set_hvac_mode(Modes.COOL)
            self.assertEqual(entity._state["T"], 24)

    async def test_mode_power_temperature_and_swing_buttons(self):
        for mapping in ["legacy", "vane"]:
            c = self.coordinator()
            c.config_entry.options.update(ac_swing_mapping=mapping, ac_power_format="dual")
            d = {
                "device_id": "ac",
                "name": "AC",
                "ac_state": {"P": 0, "M": 0, "T": 22, "S": 1, "D": 0},
            }
            c.data = {"ac": d}
            entity = runtime.climate.TapoIrAcClimate(c, d)
            self.assertEqual(entity.swing_mode, "auto" if mapping == "legacy" else "swing")
            await entity.async_set_hvac_mode(Modes.HEAT)
            self.assertEqual(c.api.async_control_ac.call_args.kwargs["pressed_fid"], 1)
            self.assertTrue(c.api.async_control_ac.call_args.kwargs["dual_power"])
            for mode, action, m in [
                (Modes.AUTO, Modes.IDLE, 2),
                (Modes.FAN_ONLY, Modes.FAN, 3),
                (Modes.DRY, Modes.DRYING, 4),
            ]:
                await entity.async_set_hvac_mode(mode)
                self.assertEqual(entity.hvac_action, action)
                self.assertEqual(entity._state["M"], m)
                self.assertEqual(entity._state["T"], -1)
                self.assertEqual(c.api.async_control_ac.call_args.kwargs["pressed_fid"], 2)
            await entity.async_set_temperature(temperature=24)
            await entity.async_set_hvac_mode(Modes.COOL)
            self.assertEqual(entity._state["T"], 24)
            await entity.async_set_temperature(temperature=21)
            self.assertEqual(c.api.async_control_ac.call_args.kwargs["pressed_fid"], 4)
            await entity.async_set_temperature(temperature=22)
            self.assertEqual(c.api.async_control_ac.call_args.kwargs["pressed_fid"], 3)
            await entity.async_set_fan_mode("medium")
            self.assertEqual(entity._state["S"], 2)
            await entity.async_set_swing_mode("fixed" if mapping == "legacy" else "swing")
            self.assertEqual(
                c.api.async_control_ac.call_args.kwargs["pressed_fid"],
                7 if mapping == "legacy" else 6,
            )
            with self.assertRaises(HAError):
                await entity.async_set_fan_mode("max")

    async def test_both_adapters_support_power_formats_without_resending(self):
        for api in (self.api(), runtime.shared_api.TapoIrSharedApi(None, "parent")):
            for dual in (False, True):
                api.async_query_child = AsyncMock()
                await api.async_control_ac(
                    "ac",
                    current_state={"P": 1, "M": 1, "S": 2, "T": 23, "D": 0},
                    pressed_fid=1,
                    dual_power=dual,
                )
                self.assertEqual(api.async_query_child.await_count, 1)
                data = api.async_query_child.call_args.args[2]
                self.assertEqual("on" in data, dual)
                self.assertIs(type(data["power"]), bool if dual else int)

    async def test_profile_max_is_transient_and_resets_on_normal_fan(self):
        c = self.coordinator()
        profile = "AA040B10034D5000034D5001034D5002034D5003BB"
        dev = {
            "device_id": "ac",
            "name": "AC",
            "hex_data": profile,
            "ac_state": {"P": 1, "M": 0, "T": 22, "S": 1, "D": 0},
        }
        c.data = {"ac": dev}
        entity = runtime.climate.TapoIrAcClimate(c, dev)
        await entity.async_set_fan_mode("max")
        self.assertEqual(entity.fan_mode, "max")
        self.assertEqual(dev["hex_data"], profile)
        await entity.async_set_temperature(temperature=23)
        self.assertEqual(c.api.async_control_ac_profile.await_count, 2)
        await entity.async_set_fan_mode("high")
        self.assertEqual(entity.fan_mode, "high")
        self.assertFalse(c.is_mitsubishi_max_active("ac"))


if __name__ == "__main__":
    unittest.main()
