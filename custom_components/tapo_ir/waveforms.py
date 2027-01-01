"""Translate Tapo period and unsigned microseconds to native IR and HAIR Wig v3."""

from __future__ import annotations

import re

from .ir_code import IrCodeError

# Bound a single request, including all repeated frames. Never truncate a command.
MAX_TIMINGS = 4096
MAX_DURATION_US = 2_000_000
PRONTO_UNIT = 0.241246
MIN_PERIOD = 17
MAX_PERIOD = 49
MIN_HZ = 20_001
MAX_HZ = 58_823


def _carrier_period(hz: int) -> int:
    """Accept only carriers that also produce a supported integer Tapo period."""
    if type(hz) is int and MIN_HZ <= hz <= MAX_HZ:
        period = round(1_000_000 / hz)
        if MIN_PERIOD <= period <= MAX_PERIOD:
            return period
    raise IrCodeError("Only modulated IR with a supported carrier is available")


def _check(values: list[int]) -> None:
    if not 3 <= len(values) <= MAX_TIMINGS:
        raise IrCodeError("Unsupported IR signal length")
    if any(type(v) is not int or v <= 0 for v in values) or sum(values) > MAX_DURATION_US:
        raise IrCodeError("Invalid or excessive IR durations")


def decode_signal(key: dict) -> tuple[int, list[int]]:
    """Tapo pwm is the integer carrier period in microseconds, not Hz."""
    period = key.get("pwm")
    if type(period) is not int or not MIN_PERIOD <= period <= MAX_PERIOD:
        raise IrCodeError("Unavailable or unsupported IR carrier period")
    pulse = key.get("pulse")
    if not isinstance(pulse, str) or len(pulse) > MAX_TIMINGS * 10:
        raise IrCodeError("Stored waveform unavailable or too long")
    fields = pulse.split(",")
    if len(fields) > MAX_TIMINGS or any(not re.fullmatch(r"[0-9]{1,7}", x) for x in fields):
        raise IrCodeError("Unsupported Tapo pulse encoding")
    values = [int(x) for x in fields]
    _check(values)
    return 1_000_000 // period, [v if i % 2 == 0 else -v for i, v in enumerate(values)]


def encode_signal(hz: int, timings: list[int]) -> dict:
    """Build the hub-level sendIrCmd payload without creating a temporary key."""
    period = _carrier_period(hz)
    if not 3 <= len(timings) <= MAX_TIMINGS or any(
        type(v) is not int or (v <= 0 if i % 2 == 0 else v >= 0) for i, v in enumerate(timings)
    ):
        raise IrCodeError("Expected alternating positive marks and negative spaces")
    values = [abs(x) for x in timings]
    _check(values)
    return {"data": {"pwm": period, "pulse": ",".join(map(str, values))}}


def _pronto(key: dict) -> str:
    """Express a learning frame in carrier cycles, with HAIR's zero closing gap."""
    _, timings = decode_signal(key)
    # At 17 µs the nearest word (70) decodes above the emitter limit.
    # Word 71 still rounds to 17 µs. Compute cycles with the exported word.
    word = round(key["pwm"] / PRONTO_UNIT)
    if round(1_000_000 / (word * PRONTO_UNIT)) > MAX_HZ:
        word += 1
    period = word * PRONTO_UNIT
    if _carrier_period(round(1_000_000 / period)) != key["pwm"]:
        raise IrCodeError("IR carrier cannot be represented in Pronto")
    if timings[-1] < 0:
        timings.pop()
    cycles = [round(abs(t) / period) for t in timings]
    if any(not 1 <= c <= 65535 for c in cycles):
        raise IrCodeError("Pulse duration cannot be represented in Pronto")
    _check([round(c * period) for c in cycles])
    cycles.append(0)
    return " ".join(f"{x:04X}" for x in (0, word, len(cycles) // 2, 0, *cycles))


def wig_export(device: dict, raw: dict) -> dict:
    """Use HA labels, match fresh data by protocol identity and report every skip."""
    signals, skipped = [], []
    seen = set()
    by_name = {key["name"]: key for key in raw["key_list"]}
    if len(by_name) != len(raw["key_list"]):
        raise IrCodeError("Duplicate key identity. Rescan the hub.")
    for button in device["keys"]:
        alias = button["label"]
        name = button["name"]
        key = by_name.get(name)
        if not key or (button.get("id") not in (None, -1) and button["id"] != key.get("id")):
            skipped.append({"alias": alias, "reason": "Button changed. Rescan the hub."})
            continue
        try:
            pronto = _pronto(key)
        except IrCodeError as err:
            skipped.append({"alias": alias, "reason": str(err)})
            continue
        suffix = 1
        while alias.casefold() in seen:
            suffix += 1
            alias = f"{button['label']} ({suffix})"
        seen.add(alias.casefold())
        signals.append({"alias": alias, "pronto": pronto})
    return {
        "wig": {"format": "hair-wig/3", "name": device["name"], "signals": signals},
        "skipped": skipped,
    }
