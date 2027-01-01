"""Transactional IR remote management with read-back verification."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import secrets
import time
from collections.abc import Callable, Mapping
from copy import deepcopy
from typing import Any, Protocol

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .ir_code import (
    IrCodeError,
    parse_code_text,
    serialize_code,
    trim_numeric_silence,
)
from .naming import clean_text, slugify

EVENT_TRANSACTION = f"{DOMAIN}_transaction"
_CONFIG_FIELDS = (
    "device_id",
    "device_type",
    "nickname",
    "avatar",
    "category",
    "model",
    "brand",
    "remote_type",
    "remote_id",
    "frequency",
    "hexData",
    "key_sum",
    "downloaded_key_sum",
    "customize_key_sum",
    "key_list",
    "ac_status",
)


def _b64(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def _decode_b64(value: str | None) -> str:
    if not value:
        return ""
    try:
        return clean_text(base64.b64decode(value, validate=True).decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return clean_text(value)


def _device_id(remote: Mapping[str, Any]) -> str:
    return str(remote.get("device_id") or "")


def _configuration(remote: Mapping[str, Any]) -> dict[str, Any]:
    return {field: deepcopy(remote[field]) for field in _CONFIG_FIELDS if field in remote}


def _snapshot(remotes: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {_device_id(remote): _configuration(remote) for remote in remotes if _device_id(remote)}


def _fingerprint(snapshot: Mapping[str, Any]) -> str:
    payload = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _find_remote(remotes: list[dict[str, Any]], remote_device_id: str) -> dict[str, Any]:
    for remote in remotes:
        if _device_id(remote) == remote_device_id:
            return remote
    raise HomeAssistantError(f"IR remote {remote_device_id!r} is not available")


def _find_key(remote: Mapping[str, Any], key_reference: str) -> dict[str, Any]:
    wanted = key_reference.casefold()
    keys = remote.get("key_list") or []
    matches = [key for key in keys if str(key.get("name", "")).casefold() == wanted]
    if not matches:
        matches = [key for key in keys if _decode_b64(key.get("display_name")).casefold() == wanted]
    if len(matches) == 1:
        return deepcopy(matches[0])
    if matches:
        raise HomeAssistantError(f"Key reference {key_reference!r} is ambiguous")
    raise HomeAssistantError(f"Key {key_reference!r} was not found on {_device_id(remote)}")


def _key_identity(key: Mapping[str, Any]) -> tuple[Any, str]:
    """Return stable-enough identity for before/after key comparisons."""
    return key.get("id"), str(key.get("name", "")).casefold()


def _resolve_saved_key(
    remote: Mapping[str, Any],
    requested: Mapping[str, Any],
    before_identities: set[tuple[Any, str]],
    display_name: str,
    code: Mapping[str, Any],
    *,
    creating: bool = False,
) -> dict[str, Any]:
    """Resolve a key even when the hub replaces its provisional name."""
    keys = [deepcopy(key) for key in remote.get("key_list") or []]
    if creating:
        keys = [key for key in keys if _key_identity(key) not in before_identities]
    requested_name = str(requested.get("name", "")).casefold()
    exact_name = [key for key in keys if str(key.get("name", "")).casefold() == requested_name]
    if len(exact_name) == 1:
        return exact_name[0]

    matching_code = [
        key
        for key in keys
        if key.get("pwm") == code["pwm"]
        and (key.get("pulse") is None or str(key.get("pulse")) == code["pulse"])
    ]
    matching_label = [
        key for key in matching_code if _decode_b64(key.get("display_name")) == display_name
    ]
    if len(matching_label) == 1:
        return matching_label[0]

    new_matching_keys = [
        key for key in matching_code if _key_identity(key) not in before_identities
    ]
    if len(new_matching_keys) == 1:
        return new_matching_keys[0]

    raise HomeAssistantError(
        "The hub accepted the button but its saved identity could not be resolved unambiguously"
    )


def _new_key_name(remote: Mapping[str, Any], display_name: str) -> str:
    stem = slugify(display_name)
    existing = {str(key.get("name", "")).casefold() for key in remote.get("key_list") or []}
    candidate = f"custom_{stem}"
    suffix = 2
    while candidate.casefold() in existing:
        candidate = f"custom_{stem}_{suffix}"
        suffix += 1
    return candidate


def _clone_payload(source: Mapping[str, Any] | None, name: str) -> dict[str, Any]:
    source = source or {}
    return {
        "device_type": source.get("device_type", "SMART.TAPOREMOTE"),
        "nickname": _b64(name),
        "avatar": source.get("avatar", "remote"),
        "category": "ir.remote",
        "model": "Custom",
        "key_sum": 0,
        "brand": None,
        "key_list": [],
        "copy_device_id": None,
        "hexData": None,
        "remote_type": 1,
        "remote_id": None,
        "frequency": source.get("frequency"),
    }


def _find_created_id(response: Any) -> str | None:
    if isinstance(response, Mapping):
        if response.get("device_id"):
            return str(response["device_id"])
        for value in response.values():
            if found := _find_created_id(value):
                return found
    return None


class CaptureWindow(Protocol):
    """One native receiver session. The wizard never supplies this interface."""

    stop_requested: asyncio.Event

    def opened(self, remaining: float) -> None:
        """Report the hardware acknowledgement and remaining seconds."""

    def received(self, code: str) -> None:
        """Forward a validated frame before the window closes."""


class CaptureStopped(HomeAssistantError):
    """A capture was explicitly stopped."""


class CaptureTimeout(HomeAssistantError):
    """No frame arrived during the capture window."""


class IRTransactionManager:
    """Serialize mutations and verify every saved result from the hub."""

    def __init__(self, hass: HomeAssistant, api: Any, entry_id: str | None = None) -> None:
        self._hass = hass
        self.api = api
        self._entry_id = entry_id
        self._lock = asyncio.Lock()
        self._stop_learning: asyncio.Event | None = None
        self._learning_remote_id: str | None = None
        self._learning_session: str | None = None
        self._learning_task: asyncio.Task | None = None

    def _audit(self, action: str, **data: Any) -> None:
        self._hass.bus.async_fire(
            EVENT_TRANSACTION,
            {"action": action, "timestamp": time.time(), **data},
        )

    async def _raw(self) -> list[dict[str, Any]]:
        return await self.api.async_get_raw_devices()

    async def async_emit(self, payload: dict) -> None:
        """Serialize native IR with learning and edits. Never queue a stale action."""
        if self._lock.locked():
            raise HomeAssistantError("IR hub is busy")
        async with self._lock:
            result = await self.api.async_query_hub("sendIrCmd", payload)
            if result is False or (
                isinstance(result, dict)
                and any(result.get(field) is False for field in ("sendIrCmd", "result"))
            ):
                raise HomeAssistantError("IR hub rejected the command")

    async def async_read_keys(self, device_id: str) -> dict:
        """Read exact key data for just one remote, without requesting other hubs."""
        if self._lock.locked():
            raise HomeAssistantError("IR hub is busy")
        async with self._lock:
            raw = await self.api.async_get_raw_remote(device_id)
            if raw.get("device_id") != device_id:
                raise HomeAssistantError("IR remote identity changed")
            return raw

    async def async_check_key(self, device_id: str, label: str, code_text: str) -> dict:
        """Reconcile a possibly committed addition without issuing another write."""
        code = parse_code_text(code_text)
        raw = await self.async_read_keys(device_id)
        matches = [
            key
            for key in raw["key_list"]
            if clean_text(_decode_b64(key.get("display_name")) or key.get("name")).casefold()
            == clean_text(label).casefold()
        ]
        if not matches:
            return {"state": "absent"}
        if len(matches) == 1:
            key = matches[0]
            if (
                key.get("name")
                and _decode_b64(key.get("display_name")) == clean_text(label)
                and key.get("pwm") == code["pwm"]
                and key.get("pulse") == code["pulse"]
            ):
                return {"state": "verified", "key_name": key["name"]}
        # No guess when the firmware hides pulses or another edit conflicts.
        return {"state": "conflict"}

    async def async_configuration(self) -> list[dict[str, Any]]:
        """Return card-safe remotes with exact editable code strings."""
        remotes = await self.api.async_enumerate(include_codes=True)
        for remote in remotes:
            for key in remote["keys"]:
                pwm = key.pop("pwm")
                pulse = key.pop("pulse")
                if isinstance(pulse, str) and pulse:
                    key["code"] = serialize_code(pwm, pulse)
                    key["code_format"] = "waveform"
                else:
                    key["code"] = json.dumps(
                        {
                            "protocol_name": key["name"],
                            "pwm": pwm,
                        },
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    key["code_format"] = "protocol_reference"
        return remotes

    async def async_create_remote(
        self,
        name: str,
        initial_keys: list[dict[str, str]],
    ) -> dict[str, Any]:
        """Create a remote atomically; never leave a blank orphan behind."""
        name = clean_text(name)
        if not name or len(name) > 64:
            raise HomeAssistantError("Remote name must contain 1 to 64 characters")
        if not initial_keys:
            raise HomeAssistantError("A new remote requires at least one button")
        if len({clean_text(k["label"]).casefold() for k in initial_keys}) != len(initial_keys):
            raise HomeAssistantError("Each button needs a different name")
        for key in initial_keys:
            if not 1 <= len(clean_text(key["label"])) <= 64:
                raise HomeAssistantError("Button name must contain 1 to 64 characters")
            try:
                code = parse_code_text(key["code"])
                if key.get("trim_silence", False):
                    trim_numeric_silence(code["pulse"])
            except IrCodeError as err:
                raise HomeAssistantError(str(err)) from err

        async with self._lock:
            before_raw = await self._raw()
            before = _snapshot(before_raw)
            source = before_raw[0] if before_raw else None
            marker = f" [HA-{secrets.token_hex(4)}]"
            temporary_name = f"{name[: 64 - len(marker)]}{marker}"
            response = await self.api.async_query_hub(
                "addIrRemoteDevice",
                _clone_payload(source, temporary_name),
            )
            response_id = _find_created_id(response)
            after_create = await self._raw()
            new_ids = set(_snapshot(after_create)) - set(before)
            marked_ids = {
                _device_id(remote)
                for remote in after_create
                if _device_id(remote) in new_ids
                and _decode_b64(remote.get("nickname")) == temporary_name
            }
            candidates = marked_ids | ({response_id} & new_ids)
            created_id = next(iter(candidates)) if len(candidates) == 1 else None
            if created_id is None:
                for candidate_id in marked_ids:
                    await self.api.async_query_child(candidate_id, "deleteRemote")
                if marked_ids:
                    await self._raw()
                raise HomeAssistantError(
                    "Hub did not identify the new remote. Rescan before trying again."
                )

            try:
                saved_keys = []
                for key in initial_keys:
                    saved_keys.append(
                        await self._save_key_locked(
                            created_id,
                            None,
                            key["label"],
                            key["code"],
                            bool(key.get("trim_silence", False)),
                            inventory=after_create if not saved_keys else None,
                        )
                    )
                await self.api.async_query_child(
                    created_id,
                    "setDeviceInfo",
                    {"nickname": _b64(name)},
                )
                final_raw = await self._raw()
                renamed = _find_remote(final_raw, created_id)
                retained = {key.get("name") for key in renamed.get("key_list") or []}
                saved_names = {key["key_name"] for key in saved_keys}
                if len(saved_names) != len(saved_keys) or not saved_names <= retained:
                    raise HomeAssistantError("The new remote did not retain every button")
                if _decode_b64(renamed.get("nickname")) != name:
                    raise HomeAssistantError("The new remote failed final-name verification")
                after = _snapshot(final_raw)
                for device_id, configuration in before.items():
                    if after.get(device_id) != configuration:
                        raise HomeAssistantError(
                            f"Remote creation unexpectedly changed {device_id}"
                        )
            except (Exception, asyncio.CancelledError):
                try:
                    await self.api.async_query_child(created_id, "deleteRemote")
                    remaining = _snapshot(await self._raw())
                    if created_id in remaining:
                        raise HomeAssistantError("Incomplete remote remains on the hub")
                except Exception as cleanup_error:
                    raise HomeAssistantError(
                        f"Remote creation failed and cleanup also failed: {cleanup_error}"
                    ) from cleanup_error
                raise

            self._audit("create_remote", remote_device_id=created_id, name=name)
            return {
                "remote_device_id": created_id,
                "name": name,
                "key_count": len(initial_keys),
                "keys": saved_keys,
                "verified": True,
            }

    async def _save_key_locked(
        self,
        remote_device_id: str,
        key_reference: str | None,
        display_name: str,
        code_text: str,
        trim_silence: bool,
        *,
        inventory: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        remotes = inventory if inventory is not None else await self._raw()
        remote = _find_remote(remotes, remote_device_id)
        display_name = clean_text(display_name)
        if not display_name or len(display_name) > 64:
            raise HomeAssistantError("Button name must contain 1 to 64 characters")

        if key_reference:
            key = _find_key(remote, key_reference)
            action = "update_key"
        else:
            if any(
                clean_text(_decode_b64(k.get("display_name")) or k.get("name")).casefold()
                == display_name.casefold()
                for k in remote.get("key_list") or []
            ):
                raise HomeAssistantError("This device already has a button with that name")
            key = {
                "name": _new_key_name(remote, display_name),
                "id": -1,
                "icon": "",
                "order": len(remote.get("key_list") or []) + 1,
                "type": "",
            }
            action = "create_key"
        before_identities = {_key_identity(item) for item in remote.get("key_list") or []}

        try:
            code = parse_code_text(code_text, fallback_pwm=key.get("pwm"))
            if trim_silence:
                code["pulse"] = trim_numeric_silence(code["pulse"])
        except IrCodeError as err:
            raise HomeAssistantError(str(err)) from err
        key.update(
            {
                "id": -1,
                "display_name": _b64(display_name),
                "pwm": code["pwm"],
                "pulse": code["pulse"],
            }
        )
        key.pop("enable", None)
        await self.api.async_query_child(
            remote_device_id,
            "setKeyInfo",
            {"delete_key_list": [], "edit_key_list": [key]},
        )

        saved_remote = await self.api.async_get_raw_remote(remote_device_id)
        saved = _resolve_saved_key(
            saved_remote,
            key,
            before_identities,
            display_name,
            code,
            creating=not key_reference,
        )
        saved_pulse = saved.get("pulse")
        if (
            saved.get("pwm") != code["pwm"]
            or _decode_b64(saved.get("display_name")) != display_name
            or (saved_pulse is not None and str(saved_pulse) != code["pulse"])
        ):
            raise HomeAssistantError(f"Button {key['name']!r} failed read-back verification")
        self._audit(
            action,
            remote_device_id=remote_device_id,
            key_name=saved["name"],
        )
        return {
            "remote_device_id": remote_device_id,
            "key_name": saved["name"],
            "display_name": display_name,
            "code": serialize_code(
                saved.get("pwm"),
                saved_pulse if saved_pulse is not None else code["pulse"],
            ),
            "verified": True,
            "waveform_verified": saved_pulse is not None,
        }

    async def async_save_key(
        self,
        remote_device_id: str,
        key_reference: str | None,
        display_name: str,
        code_text: str,
        trim_silence: bool = False,
    ) -> dict[str, Any]:
        """Create or update a key and verify its exact waveform."""
        if self._learning_task is not None:
            raise HomeAssistantError("Stop learning before saving a button")
        async with self._lock:
            return await self._save_key_locked(
                remote_device_id,
                key_reference,
                display_name,
                code_text,
                trim_silence,
            )

    async def async_capture_signal(
        self,
        remote_device_id: str | None,
        timeout: int,
        *,
        session: str | None = None,
        window: CaptureWindow | None = None,
        on_ready: Callable[[float], None] | None = None,
    ) -> dict[str, Any]:
        """Capture one signal without saving or transmitting it."""
        if not 5 <= timeout <= 120:
            raise HomeAssistantError("Learning timeout must be 5 to 120 seconds")
        if self._lock.locked():
            raise HomeAssistantError("Another IR management operation is in progress")
        async with self._lock:
            if remote_device_id is not None:
                _find_remote(await self._raw(), remote_device_id)
            # The wizard's generic Stop command must never close a native listen.
            stop_event = window.stop_requested if window is not None else asyncio.Event()
            self._stop_learning = stop_event if window is None else None
            self._learning_remote_id = remote_device_id
            self._learning_session = session
            self._learning_task = asyncio.current_task()
            try:
                loop = asyncio.get_running_loop()
                deadline = loop.time() + timeout
                async with asyncio.timeout_at(deadline):
                    await self.api.async_query_hub("startIrReceiveMode")
                    delay = 0.0
                    if window is not None and not stop_event.is_set():
                        window.opened(max(0, deadline - loop.time()))
                        # HAIR subscribes after switch.turn_on returns. Its multi-press
                        # flow also treats a re-arm within 0.5 s as a failed window.
                        delay = 0.6
                    elif (
                        on_ready is not None and not stop_event.is_set() and loop.time() < deadline
                    ):
                        on_ready(deadline - loop.time())
                    while True:
                        if delay:
                            try:
                                await asyncio.wait_for(stop_event.wait(), delay)
                            except TimeoutError:
                                pass
                        if stop_event.is_set():
                            raise CaptureStopped("IR learning was stopped")
                        status = await self.api.async_query_hub("getIrReceiveStatus")
                        if stop_event.is_set():
                            raise CaptureStopped("IR learning was stopped")
                        receive_status = status.get("recv_status")
                        pwm = status.get("pwm")
                        pulse = status.get("pulse")
                        if receive_status == 0 and pulse:
                            try:
                                code = serialize_code(pwm, pulse)
                                parse_code_text(code)
                            except IrCodeError as err:
                                raise HomeAssistantError(str(err)) from err
                            self._audit(
                                "capture_signal", remote_device_id=remote_device_id, pwm=pwm
                            )
                            if window is not None:
                                # Native subscribers may process the frame asynchronously.
                                # Deliver it while capturing is true, before hardware cleanup.
                                window.received(code)
                                await asyncio.sleep(0)
                            return {"code": code, "verified": True}
                        if receive_status == -2:
                            raise HomeAssistantError(
                                "The hub reported an invalid or unusable IR signal"
                            )
                        delay = 0.5
            except TimeoutError as err:
                raise CaptureTimeout(f"No IR signal was received within {timeout} seconds") from err
            finally:
                try:
                    async with asyncio.timeout(10):
                        await self.api.async_query_hub("stopIrReceiveMode")
                except TimeoutError as err:
                    raise HomeAssistantError(
                        "Timed out stopping IR receive mode; check the hub before learning again"
                    ) from err
                finally:
                    self._stop_learning = None
                    self._learning_remote_id = None
                    self._learning_task = None
                    self._learning_session = None

    async def async_stop_learning(self, *, session: str | None = None) -> bool:
        """Stop an active capture as soon as the protocol lock is available."""
        if session is not None and self._learning_session != session:
            return False
        if self._stop_learning is None:
            return False
        self._stop_learning.set()
        return True

    async def async_shutdown(self) -> None:
        """Cancel a capture and finish receive-mode cleanup before closing the API."""
        task = self._learning_task
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def async_rename_remote(self, remote_device_id: str, name: str) -> dict[str, Any]:
        """Rename a remote and verify the new nickname."""
        name = clean_text(name)
        if not name or len(name) > 64:
            raise HomeAssistantError("Remote name must contain 1 to 64 characters")
        async with self._lock:
            await self.api.async_query_child(
                remote_device_id, "setDeviceInfo", {"nickname": _b64(name)}
            )
            current = _find_remote(await self._raw(), remote_device_id)
            if _decode_b64(current.get("nickname")) != name:
                raise HomeAssistantError("Remote rename failed read-back verification")
            self._audit("rename_remote", remote_device_id=remote_device_id, name=name)
            return {"remote_device_id": remote_device_id, "name": name, "verified": True}

    async def async_delete_key(self, remote_device_id: str, key_reference: str) -> dict[str, Any]:
        """Delete one key and verify it is gone."""
        async with self._lock:
            remote = await self.api.async_get_raw_remote(remote_device_id)
            key = _find_key(remote, key_reference)
            await self.api.async_query_child(
                remote_device_id,
                "setKeyInfo",
                {
                    "delete_key_list": [{"name": key["name"]}],
                    "edit_key_list": [],
                },
            )
            current = await self.api.async_get_raw_remote(remote_device_id)
            if not isinstance(current.get("key_list"), list):
                raise HomeAssistantError(
                    "Deletion was sent, but the hub did not return a button list "
                    "to verify removal. Reload before retrying."
                )
            if any(item.get("name") == key["name"] for item in current.get("key_list") or []):
                raise HomeAssistantError("Deleted button remains in hub read-back")
            self._audit(
                "delete_key",
                remote_device_id=remote_device_id,
                key_name=key["name"],
            )
            return {"deleted_key_name": key["name"], "verified": True}

    async def async_delete_remote(self, remote_device_id: str) -> dict[str, Any]:
        """Delete one remote and preserve every other remote exactly."""
        async with self._lock:
            before = _snapshot(await self._raw())
            _find_remote(list(before.values()), remote_device_id)
            await self.api.async_query_child(remote_device_id, "deleteRemote")
            after = _snapshot(await self._raw())
            if remote_device_id in after:
                raise HomeAssistantError("Deleted remote remains in hub read-back")
            for device_id, configuration in before.items():
                if device_id != remote_device_id and after.get(device_id) != configuration:
                    raise HomeAssistantError(f"Remote deletion unexpectedly changed {device_id}")
            await self._async_remove_registry_entries(remote_device_id)
            self._audit("delete_remote", remote_device_id=remote_device_id)
            return {"deleted_device_id": remote_device_id, "verified": True}

    async def _async_remove_registry_entries(self, remote_device_id: str) -> None:
        device_registry = dr.async_get(self._hass)
        entity_registry = er.async_get(self._hass)
        identifiers = {
            (DOMAIN, remote_device_id),
            ("tplink", remote_device_id),
        }
        for device in list(device_registry.devices.values()):
            if not identifiers.intersection(device.identifiers):
                continue
            for entry in list(er.async_entries_for_device(entity_registry, device.id)):
                if entry.platform == DOMAIN and (
                    self._entry_id is None or entry.config_entry_id == self._entry_id
                ):
                    entity_registry.async_remove(entry.entity_id)
            if self._entry_id is not None and self._entry_id in device.config_entries:
                device_registry.async_update_device(
                    device.id, remove_config_entry_id=self._entry_id
                )
