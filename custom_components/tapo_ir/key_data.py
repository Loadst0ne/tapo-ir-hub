"""Bounded, on-demand retrieval of exact stored IR codes from the hub."""

from __future__ import annotations

import asyncio
import json
import time
from copy import deepcopy
from typing import Any

from .errors import TapoIrConnectionError

CODE_CACHE_SECONDS = 300
CODE_FAILURE_RETRY_SECONDS = 30
CODE_QUERY_TIMEOUT_SECONDS = 15
MAX_KEY_PAGES = 64
MAX_KEY_COUNT = 4096
MAX_CODE_BYTES = 8_000_000
MAX_CACHED_REMOTES = 16


def _fingerprint(remote: dict[str, Any]) -> str:
    """Invalidate codes when the native inventory's key metadata changes."""
    return json.dumps(
        [
            remote.get("key_sum"),
            [
                [key.get(field) for field in ("name", "id", "display_name", "order")]
                for key in remote.get("key_list") or []
                if isinstance(key, dict)
            ],
        ],
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


async def _fetch_keys(api: Any, device_id: str) -> list[dict[str, Any]]:
    keys: list[dict[str, Any]] = []
    names: set[str] = set()
    expected: int | None = None
    size = 0
    for _page in range(MAX_KEY_PAGES):
        response = await api.async_query_child(
            device_id,
            "getKeyListInfo",
            {"start_index": len(keys), "need_pulse": True},
        )
        if not isinstance(response, dict):
            raise TapoIrConnectionError("Hub returned an invalid key-list response")
        total, page = response.get("key_sum"), response.get("key_list")
        if type(total) is not int or not 0 <= total <= MAX_KEY_COUNT:
            raise TapoIrConnectionError("Hub returned an invalid key count")
        if expected is not None and total != expected:
            raise TapoIrConnectionError("Stored keys changed during retrieval; retry")
        expected = total
        if not isinstance(page, list) or (not page and len(keys) < total):
            raise TapoIrConnectionError("Hub returned an incomplete key list")
        for key in page:
            if not isinstance(key, dict) or not isinstance(key.get("name"), str) or not key["name"]:
                raise TapoIrConnectionError("Hub returned an invalid key identity")
            if key["name"] in names:
                raise TapoIrConnectionError("Hub repeated a stored key page")
            pulse = key.get("pulse")
            if pulse is not None and not isinstance(pulse, str):
                raise TapoIrConnectionError("Hub returned invalid pulse data")
            if pulse and (type(key.get("pwm")) is not int or key["pwm"] <= 0):
                raise TapoIrConnectionError("Hub returned an invalid IR carrier period")
            size += len(pulse.encode("utf-8")) if pulse else 0
            if size > MAX_CODE_BYTES:
                raise TapoIrConnectionError("Stored IR code data exceeds the retrieval limit")
            names.add(key["name"])
            keys.append(deepcopy(key))
        if len(keys) > total:
            raise TapoIrConnectionError("Hub returned more keys than its declared total")
        if len(keys) == total:
            return keys
    raise TapoIrConnectionError("Stored key pagination exceeded the retrieval limit")


async def async_with_key_data(
    api: Any,
    remote: dict[str, Any],
    *,
    required: bool = False,
) -> dict[str, Any]:
    """Enrich a private copy; required transaction readback always bypasses cache."""
    device_id = str(remote.get("device_id") or "")
    if not device_id:
        raise TapoIrConnectionError("IR remote has no device identity")
    if not hasattr(api, "_key_data_lock"):
        api._key_data_lock = asyncio.Lock()
        api._key_data_cache = {}
        api.key_code_diagnostics = {
            "fetches": 0,
            "cache_hits": 0,
            "failures": 0,
            "last_error_type": None,
        }
    async with api._key_data_lock:
        cache, stats = api._key_data_cache, api.key_code_diagnostics
        fingerprint, now = _fingerprint(remote), time.monotonic()
        cached = cache.get(device_id)
        if (
            not required
            and cached
            and cached["fingerprint"] == fingerprint
            and now < cached["expires"]
        ):
            stats["cache_hits"] += 1
            if cached["keys"] is None:
                return deepcopy(remote)
            fetched = deepcopy(cached["keys"])
        else:
            stats["fetches"] += 1
            try:
                async with asyncio.timeout(CODE_QUERY_TIMEOUT_SECONDS):
                    fetched = await _fetch_keys(api, device_id)
            except Exception as err:
                stats["failures"] += 1
                stats["last_error_type"] = type(err).__name__
                cache[device_id] = {
                    "fingerprint": fingerprint,
                    "expires": time.monotonic() + CODE_FAILURE_RETRY_SECONDS,
                    "keys": None,
                }
                while len(cache) > MAX_CACHED_REMOTES:
                    cache.pop(next(iter(cache)))
                if required:
                    raise TapoIrConnectionError("Fresh stored-code readback failed") from err
                return deepcopy(remote)
            stats["last_error_type"] = None
            cache[device_id] = {
                "fingerprint": fingerprint,
                "expires": time.monotonic() + CODE_CACHE_SECONDS,
                "keys": deepcopy(fetched),
            }
        while len(cache) > MAX_CACHED_REMOTES:
            cache.pop(next(iter(cache)))
        enriched = deepcopy(remote)
        existing = {key.get("name"): key for key in remote.get("key_list") or []}
        enriched["key_list"] = [{**existing.get(key["name"], {}), **key} for key in fetched]
        enriched["key_sum"] = len(fetched)
        return enriched


async def async_enrich_key_data(api: Any, remotes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fetch only for explicit editor/export requests, never background polls."""
    return [await async_with_key_data(api, remote) for remote in remotes]
