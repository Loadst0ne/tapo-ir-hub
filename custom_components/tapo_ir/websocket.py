"""Admin-only websocket API used by the bundled IR control card."""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)

from . import irdb
from .api import TapoIrError
from .button import key_unique_id
from .const import (
    DOMAIN,
    SIGNAL_INDEX_READY,
    WS_CREATE_REMOTE,
    WS_DELETE_KEY,
    WS_DELETE_REMOTE,
    WS_LEARN,
    WS_LIST,
    WS_RENAME_REMOTE,
    WS_SAVE_KEY,
    WS_STOP_LEARN,
)
from .coordinator import TapoIrCoordinator
from .flipir import FlipIRSession
from .ir_code import IrCodeError
from .waveforms import wig_export

_LEARN_READY = f"{DOMAIN}/learn/ready"


def _coordinators(hass: HomeAssistant) -> list[TapoIrCoordinator]:
    return [
        entry.runtime_data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and not entry.disabled_by
        and isinstance(getattr(entry, "runtime_data", None), TapoIrCoordinator)
    ]


def _entry_coordinator(hass: HomeAssistant, entry_id: str) -> TapoIrCoordinator:
    entry = hass.config_entries.async_get_entry(entry_id)
    if (
        entry is None
        or entry.disabled_by
        or entry.domain != DOMAIN
        or entry.state is not ConfigEntryState.LOADED
        or not isinstance(getattr(entry, "runtime_data", None), TapoIrCoordinator)
    ):
        raise HomeAssistantError(f"Tapo IR hub entry {entry_id!r} is not loaded")
    return entry.runtime_data


def _remote_coordinator(hass: HomeAssistant, remote_device_id: str) -> TapoIrCoordinator:
    for coordinator in _coordinators(hass):
        if remote_device_id in (coordinator.data or {}):
            return coordinator
    raise HomeAssistantError(f"IR remote {remote_device_id!r} is not available")


def _send_error(
    connection: websocket_api.ActiveConnection,
    message_id: int,
    err: Exception,
) -> None:
    connection.send_error(message_id, "tapo_ir_error", str(err))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_LIST})
@websocket_api.async_response
async def ws_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return all loaded hubs, remotes, and exact editable key codes."""
    hubs: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        try:
            if getattr(entry, "disabled_by", None):
                continue
            if entry.state is not ConfigEntryState.LOADED or not isinstance(
                getattr(entry, "runtime_data", None), TapoIrCoordinator
            ):
                errors.append(
                    {
                        "entry_id": entry.entry_id,
                        "name": entry.title,
                        "message": "Hub is not loaded",
                    }
                )
                continue
            coordinator: TapoIrCoordinator = entry.runtime_data
            hubs.append(
                {
                    "entry_id": entry.entry_id,
                    "hub_id": coordinator.hub_id,
                    "name": coordinator.hub_name,
                    "model": coordinator.api.hub_model,
                    "host": coordinator.api.host,
                    "connection_mode": entry.data.get("connection_mode", "direct"),
                    "remotes": await coordinator.manager.async_configuration(),
                }
            )
        except (HomeAssistantError, TapoIrError) as err:
            errors.append({"entry_id": entry.entry_id, "name": entry.title, "message": str(err)})
    connection.send_result(msg["id"], {"hubs": hubs, "errors": errors})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "tapo_ir/hub",
        vol.Required("entry_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_hub(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read only this hub's setup state. Never query hardware or export codes."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], "not_found", "Unknown Tapo IR hub")
        return
    result = {"name": entry.title, "ready": False, "paused": bool(entry.disabled_by)}
    if not entry.disabled_by and entry.state is ConfigEntryState.LOADED:
        coordinator = _entry_coordinator(hass, entry.entry_id)
        result.update(
            ready=coordinator.last_update_success and not coordinator.using_cached_data,
            device_id=coordinator.hub_registry_id,
            count=len(coordinator.data or {}),
            remotes=_remote_choices(hass, coordinator),
            hair_loaded="hair" in hass.config.components,
            reference=await hass.async_add_executor_job(irdb.status, _reference_path(hass)),
        )
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "tapo_ir/wig",
        vol.Required("entry_id"): cv.string,
        vol.Required("remote_device_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_wig(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Export only the selected remote. Import remains an explicit HAIR action."""
    try:
        coordinator = _entry_coordinator(hass, msg["entry_id"])
        device_id = msg["remote_device_id"]
        device = (coordinator.data or {}).get(device_id)
        if not device or not coordinator.last_update_success or coordinator.using_cached_data:
            raise HomeAssistantError("Remote unavailable on the selected hub")
        raw = await coordinator.manager.async_read_keys(device_id)
        result = wig_export(device, raw)
    except (HomeAssistantError, TapoIrError, IrCodeError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], result)


def _reference_path(hass):
    return Path(hass.config.path(DOMAIN, irdb.INDEX_NAME))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "tapo_ir/flipir/subscribe"})
@callback
def ws_flipir_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Subscribe only for the current visit. Never return captured waveforms."""
    session = FlipIRSession(hass, connection, msg["id"])
    connection.subscriptions[msg["id"]] = session.close
    connection.send_result(msg["id"])


def _install_reference(data, path):
    """Build in the executor, outside both the component and HA's registry storage."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        archive = Path(tmp) / "reference.zip"
        archive.write_bytes(data)
        return {"ready": True, **irdb.build_index(archive, path)}


async def _download_reference(hass, path):
    """One explicit, pinned download. No entry IDs, device names or captures go to GitHub."""
    from aiohttp import ClientError
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    current = await hass.async_add_executor_job(irdb.status, path)
    if current["ready"]:
        return current
    data = bytearray()
    try:
        async with (
            asyncio.timeout(120),
            async_get_clientsession(hass).get(irdb.URL, allow_redirects=False) as response,
        ):
            if response.status != 200:
                raise HomeAssistantError("Flipper-IRDB download unavailable")
            async for chunk in response.content.iter_chunked(131072):
                if len(data) + len(chunk) > irdb.MAX_DOWNLOAD:
                    raise HomeAssistantError("Flipper-IRDB download exceeded the size limit")
                data.extend(chunk)
    except (ClientError, TimeoutError) as err:
        raise HomeAssistantError(
            "Could not download Flipper-IRDB. Check the server connection."
        ) from err
    return await hass.async_add_executor_job(_install_reference, data, path)


async def _enable_reference(hass, path):
    name = f"{DOMAIN}_irdb_install"
    task = hass.data.get(name)
    if not task or task.done():
        task = hass.async_create_background_task(
            _download_reference(hass, path), "Index Flipper-IRDB"
        )
        hass.data[name] = task

        def release(finished):
            if hass.data.get(name) is finished:
                hass.data.pop(name)

        task.add_done_callback(release)
    return await asyncio.shield(task)


def _saved_samples(raw):
    """Bound an explicit administrator read. Remain within HA's WebSocket budget."""
    codes = []
    size = 0
    for key in raw["key_list"]:
        code = {"pulse": key.get("pulse"), "pwm": key.get("pwm")}
        if (
            type(code["pwm"]) is not int
            or not isinstance(code["pulse"], str)
            or not 0 < len(code["pulse"]) <= 40960
        ):
            continue
        size += len(code["pulse"].encode("utf-8"))
        if len(codes) >= irdb.MAX_OBSERVATIONS or size > 1_000_000:
            break
        codes.append(code)
    return {"codes": codes, "omitted": len(raw["key_list"]) - len(codes)}


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "tapo_ir/reference",
        vol.Required("entry_id"): cv.string,
        vol.Required("action"): vol.In(["install", "saved", "match"]),
        vol.Optional("remote_device_id"): cv.string,
        vol.Optional("codes"): vol.All(
            [
                {
                    vol.Required("pwm"): int,
                    vol.Required("pulse"): vol.All(str, vol.Length(max=40960)),
                }
            ],
            vol.Length(min=1, max=irdb.MAX_OBSERVATIONS),
        ),
    }
)
@websocket_api.async_response
async def ws_reference(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Index on demand, read a selected remote once or compare a set of drafts locally."""
    try:
        c = _entry_coordinator(hass, msg["entry_id"])
        path = _reference_path(hass)
        if msg["action"] == "install":
            result = await _enable_reference(hass, path)
            async_dispatcher_send(hass, SIGNAL_INDEX_READY, connection)
        elif msg["action"] == "saved":
            remote_id = msg.get("remote_device_id")
            if remote_id not in (c.data or {}) or not c.last_update_success or c.using_cached_data:
                raise HomeAssistantError("Remote unavailable on this hub")
            raw = await c.manager.async_read_keys(remote_id)
            result = _saved_samples(raw)
        else:
            if not msg.get("codes"):
                raise HomeAssistantError("Learn a button before identifying the remote")
            if sum(len(c["pulse"]) for c in msg["codes"]) > 2_000_000:
                raise HomeAssistantError("Too many IR timings in one comparison")
            result = await hass.async_add_executor_job(irdb.identify, path, msg["codes"])
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    except (OSError, sqlite3.Error, ValueError, BadZipFile):
        _send_error(
            connection,
            msg["id"],
            HomeAssistantError("FlipIR Auto-ID is unavailable. Check the index or try again."),
        )
        return
    connection.send_result(msg["id"], result)


def _icon_entry(registry, entry_id: str, domain: str, unique_id: str):
    """Only return entities owned by this integration entry, even on split devices."""
    entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
    item = registry.async_get(entity_id) if entity_id else None
    return item if item and item.config_entry_id == entry_id else None


def _remote_choices(hass: HomeAssistant, coordinator: TapoIrCoordinator) -> list[dict]:
    """List names and HA icons from this hub's cache without fetching waveforms."""
    registry = er.async_get(hass)
    result = []
    for remote_id, device in (coordinator.data or {}).items():

        def icon_for(domain, unique_id):
            item = _icon_entry(registry, coordinator.config_entry.entry_id, domain, unique_id)
            return item.icon if item else None

        result.append(
            {
                "id": remote_id,
                "name": device["name"],
                "icon": icon_for("remote", f"{remote_id}_remote"),
                "buttons": [
                    {
                        "key_name": key["name"],
                        "label": key["label"],
                        "default_icon": key["icon"],
                        "icon": icon_for("button", key_unique_id(remote_id, key)),
                    }
                    for key in device["keys"]
                ],
            }
        )
    return result


def _icon_targets(hass, coordinator, remote_id, changes):
    """Resolve all targets before updating any icons. None means registration is pending."""
    device = (coordinator.data or {}).get(remote_id)
    if device is None:
        raise HomeAssistantError("Remote is not on this hub")
    registry = er.async_get(hass)
    targets = {}
    for change in changes:
        if "key_name" in change:
            matches = [k for k in device["keys"] if k["name"] == change["key_name"]]
            if len(matches) != 1:
                raise HomeAssistantError("Unknown or ambiguous button on this device")
            domain, uid = "button", key_unique_id(remote_id, matches[0])
            if sum(key_unique_id(remote_id, k) == uid for k in device["keys"]) != 1:
                raise HomeAssistantError("Ambiguous button identity")
        else:
            domain, uid = "remote", f"{remote_id}_remote"
        item = _icon_entry(registry, coordinator.config_entry.entry_id, domain, uid)
        if not item:
            return None
        if item.entity_id in targets:
            raise HomeAssistantError("Duplicate icon target")
        targets[item.entity_id] = change["icon"] or None
    return targets


def _validate_icon(value):
    if value and (
        not isinstance(value, str)
        or len(value) > 255
        or value.count(":") != 1
        or not all(value.split(":"))
        or any(c.isspace() or ord(c) < 32 for c in value)
    ):
        raise vol.Invalid("Expected a prefix:name icon or an empty string for automatic")
    return value


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "tapo_ir/icons/set",
        vol.Required("entry_id"): cv.string,
        vol.Required("remote_device_id"): cv.string,
        vol.Required("changes"): vol.All(
            [
                {
                    vol.Optional("key_name"): cv.string,
                    vol.Required("icon"): vol.All(cv.string, _validate_icon),
                }
            ],
            vol.Length(min=1, max=4097),
        ),
    }
)
@websocket_api.async_response
async def ws_set_icons(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Set HA registry overrides separately so icon retries cannot replay IR writes."""
    try:
        # Adding entities after a coordinator update is asynchronous.
        for attempt in range(31):
            coordinator = _entry_coordinator(hass, msg["entry_id"])
            targets = _icon_targets(hass, coordinator, msg["remote_device_id"], msg["changes"])
            if targets is not None:
                break
            if attempt == 30:
                raise HomeAssistantError("Waiting for Home Assistant to register these entities")
            await asyncio.sleep(0.1)
        registry = er.async_get(hass)
        for entity_id, icon in targets.items():
            if registry.async_get(entity_id).icon != icon:
                registry.async_update_entity(entity_id, icon=icon)
        if any(registry.async_get(e).icon != icon for e, icon in targets.items()):
            raise HomeAssistantError("Home Assistant did not retain every icon")
    except (HomeAssistantError, ValueError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"updated": len(targets)})


_KEY_SCHEMA = vol.Schema(
    {
        vol.Required("label"): vol.All(cv.string, vol.Length(min=1, max=64)),
        vol.Required("code"): vol.All(cv.string, vol.Length(min=1, max=2_000_000)),
        vol.Optional("trim_silence", default=False): cv.boolean,
    }
)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_CREATE_REMOTE,
        vol.Required("entry_id"): cv.string,
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=64)),
        vol.Required("keys"): vol.All(cv.ensure_list, [_KEY_SCHEMA]),
    }
)
@websocket_api.async_response
async def ws_create_remote(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create a remote with its initial buttons as one verified transaction."""
    try:
        coordinator = _entry_coordinator(hass, msg["entry_id"])
        if coordinator.using_cached_data or not coordinator.last_update_success:
            raise HomeAssistantError("Hub is offline. Check its connection first.")
        result = await coordinator.manager.async_create_remote(msg["name"], msg["keys"])
        # The manager verified the final name and keys with a fresh parent read.
        await coordinator.async_refresh_after_mutation(fresh_parent=True)
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "tapo_ir/key/check",
        vol.Required("entry_id"): cv.string,
        vol.Required("remote_device_id"): cv.string,
        vol.Required("label"): vol.All(cv.string, vol.Length(min=1, max=64)),
        vol.Required("code"): vol.All(cv.string, vol.Length(min=1, max=2_000_000)),
    }
)
@websocket_api.async_response
async def ws_check_key(hass, connection, msg) -> None:
    """Refresh one hub and reconcile the interrupted key from fresh device data."""
    try:
        coordinator = _entry_coordinator(hass, msg["entry_id"])
        remote_id = msg["remote_device_id"]
        await coordinator.async_refresh_after_mutation()
        remote = next((r for r in _remote_choices(hass, coordinator) if r["id"] == remote_id), None)
        if remote is None:
            raise HomeAssistantError("Remote unavailable on the selected hub")
        checked = await coordinator.manager.async_check_key(remote_id, msg["label"], msg["code"])
        if checked["state"] == "verified" and not any(
            k["key_name"] == checked["key_name"] for k in remote["buttons"]
        ):
            raise HomeAssistantError("Hub inventory is still updating. Check again.")
    except (HomeAssistantError, TapoIrError, IrCodeError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {**checked, "remote": remote})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAVE_KEY,
        vol.Optional("entry_id"): cv.string,
        vol.Required("remote_device_id"): cv.string,
        vol.Optional("key_reference"): cv.string,
        vol.Required("label"): vol.All(cv.string, vol.Length(min=1, max=64)),
        vol.Required("code"): vol.All(cv.string, vol.Length(min=1, max=2_000_000)),
        vol.Optional("trim_silence", default=False): cv.boolean,
    }
)
@websocket_api.async_response
async def ws_save_key(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create or update one button."""
    try:
        if entry_id := msg.get("entry_id"):
            coordinator = _entry_coordinator(hass, entry_id)
            if (
                coordinator.using_cached_data
                or not coordinator.last_update_success
                or msg["remote_device_id"] not in (coordinator.data or {})
            ):
                raise HomeAssistantError("Remote unavailable on the selected hub")
        else:
            coordinator = _remote_coordinator(hass, msg["remote_device_id"])
        result = await coordinator.manager.async_save_key(
            msg["remote_device_id"],
            msg.get("key_reference"),
            msg["label"],
            msg["code"],
            msg["trim_silence"],
        )
        await coordinator.async_refresh_after_mutation()
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_RENAME_REMOTE,
        vol.Required("remote_device_id"): cv.string,
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=64)),
    }
)
@websocket_api.async_response
async def ws_rename_remote(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Rename one remote."""
    try:
        coordinator = _remote_coordinator(hass, msg["remote_device_id"])
        result = await coordinator.manager.async_rename_remote(msg["remote_device_id"], msg["name"])
        await coordinator.async_refresh_after_mutation()
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_DELETE_KEY,
        vol.Required("remote_device_id"): cv.string,
        vol.Required("key_reference"): cv.string,
        vol.Required("confirmation"): cv.string,
    }
)
@websocket_api.async_response
async def ws_delete_key(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete one button after explicit confirmation."""
    if msg["confirmation"] != "DELETE":
        connection.send_error(msg["id"], "confirmation_required", 'Enter "DELETE" to continue')
        return
    try:
        coordinator = _remote_coordinator(hass, msg["remote_device_id"])
        result = await coordinator.manager.async_delete_key(
            msg["remote_device_id"], msg["key_reference"]
        )
        await coordinator.async_refresh_after_mutation()
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_DELETE_REMOTE,
        vol.Required("remote_device_id"): cv.string,
        vol.Required("confirmation"): cv.string,
    }
)
@websocket_api.async_response
async def ws_delete_remote(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete one remote after explicit confirmation."""
    if msg["confirmation"] != "DELETE":
        connection.send_error(msg["id"], "confirmation_required", 'Enter "DELETE" to continue')
        return
    try:
        coordinator = _remote_coordinator(hass, msg["remote_device_id"])
        result = await coordinator.manager.async_delete_remote(msg["remote_device_id"])
        await coordinator.async_refresh_after_mutation()
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): _LEARN_READY, vol.Required("session"): cv.string}
)
@callback
def ws_learn_ready(hass, connection, msg) -> None:
    """Notify only the tab and capture that requested private Tapo learning."""

    @callback
    def ready(owner, session, remaining):
        if owner is connection and session == msg["session"]:
            connection.send_event(msg["id"], {"session": session, "remaining": remaining})

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, _LEARN_READY, ready)
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_LEARN,
        vol.Optional("remote_device_id"): cv.string,
        vol.Optional("entry_id"): cv.string,
        vol.Optional("session"): cv.string,
        vol.Optional("timeout", default=30): vol.All(vol.Coerce(int), vol.Range(min=5, max=120)),
    }
)
@websocket_api.async_response
async def ws_learn(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Capture one IR signal without saving or transmitting it."""
    try:
        if remote_device_id := msg.get("remote_device_id"):
            coordinator = _remote_coordinator(hass, remote_device_id)
        elif entry_id := msg.get("entry_id"):
            coordinator = _entry_coordinator(hass, entry_id)
        else:
            raise HomeAssistantError("Learning requires a remote_device_id or entry_id")
        if coordinator.using_cached_data or not coordinator.last_update_success:
            raise HomeAssistantError("Hub is offline. Check its connection first.")
        session = msg.get("session")

        def ready(remaining: float) -> None:
            async_dispatcher_send(hass, _LEARN_READY, connection, session, remaining)

        result = await coordinator.manager.async_capture_signal(
            msg.get("remote_device_id"),
            msg["timeout"],
            session=session,
            on_ready=ready if session else None,
        )
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_STOP_LEARN,
        vol.Optional("session"): cv.string,
        vol.Optional("entry_id"): cv.string,
        vol.Optional("remote_device_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_stop_learn(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Stop learning on the selected hub, or all hubs for legacy callers."""
    stopped = 0
    try:
        if remote_id := msg.get("remote_device_id"):
            coordinators = [_remote_coordinator(hass, remote_id)]
        elif entry_id := msg.get("entry_id"):
            coordinators = [_entry_coordinator(hass, entry_id)]
        else:
            coordinators = _coordinators(hass)
        for coordinator in coordinators:
            stopped += int(
                await coordinator.manager.async_stop_learning(session=msg.get("session"))
            )
    except (HomeAssistantError, TapoIrError) as err:
        _send_error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"stopped": stopped})


def async_register_websocket_api(hass: HomeAssistant) -> None:
    """Register all card API commands once at integration setup."""
    for command in (
        ws_hub,
        ws_flipir_subscribe,
        ws_reference,
        ws_set_icons,
        ws_wig,
        ws_list,
        ws_create_remote,
        ws_check_key,
        ws_save_key,
        ws_rename_remote,
        ws_delete_key,
        ws_delete_remote,
        ws_learn_ready,
        ws_learn,
        ws_stop_learn,
    ):
        websocket_api.async_register_command(hass, command)
