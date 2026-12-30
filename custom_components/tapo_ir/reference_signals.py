"""Receive-only Flipper identities. All durations here are positive microseconds."""

from __future__ import annotations

import struct
from typing import NamedTuple


class Fingerprint(NamedTuple):
    key: str
    shape: bytes | None = None


def parsed(protocol: str, address: int, command: int) -> Fingerprint | None:
    """Use Flipper's little-endian fields, preserving every NECext wire bit."""
    proto = protocol.casefold()
    widths = {
        "nec": (8, 8),
        "pioneer": (8, 8),
        "necext": (16, 16),
        "nec42": (13, 8),
        "nec42ext": (26, 16),
        "rc5": (5, 6),
        "rc5x": (5, 7),
        "rc6": (8, 8),
        "sirc": (5, 7),
        "sirc15": (8, 7),
        "sirc20": (13, 7),
        "samsung32": (8, 8),
        "rca": (4, 8),
        "kaseikyo": (26, 10),
    }
    if proto not in widths:
        return None
    a, c = widths[proto]
    if not 0 <= address < (1 << a) or not 0 <= command < (1 << c):
        return None
    if proto in ("nec", "pioneer", "nec42"):
        proto = "nec42ext" if a == 13 else "necext"
        address |= ((1 << a) - 1 - address) << a
        command |= (255 - command) << 8
    if proto == "rc5x":
        proto = "rc5"
        command |= 64
    return Fingerprint(f"{proto}:{address:x}:{command:x}")


def _distance(v: list[int], unit: int, zero: int, one: int) -> int | None:
    """Decode LSB-first pulse distances. Reject intermediate/ambiguous spaces."""
    if not unit * 0.55 <= v[-1] <= unit * 1.55:
        return None
    result = 0
    for i in range(2, len(v) - 1, 2):
        if not unit * 0.55 <= v[i] <= unit * 1.5:
            return None
        t = v[i + 1]
        if abs(t - zero) <= zero * 0.34:
            continue
        if abs(t - one) > one * 0.24:
            return None
        result |= 1 << (i // 2 - 1)
    return result


def _manchester(v: list[int], rc6: bool) -> Fingerprint | None:
    # RC5 starts with a half-bit space, which receivers omit. RC6 has a
    # double-width toggle. Ignore only the toggle, never address or command.
    unit = 444 if rc6 else 889
    levels = "" if rc6 else "0"
    for i, t in enumerate(v):
        n = round(t / unit)
        if not 1 <= n <= (3 if rc6 else 2) or abs(t - n * unit) > unit * 0.42:
            return None
        levels += ("0" if i % 2 else "1") * n
    length = 44 if rc6 else 28
    if len(levels) == length - 1:
        levels += "0"
    if len(levels) != length:
        return None
    if rc6:
        if levels[8:12] not in ("0011", "1100"):
            return None
        levels = levels[:8] + levels[12:]
    bits = 0
    for i in range(0, len(levels), 2):
        pair = levels[i : i + 2]
        if pair not in ("01", "10"):
            return None
        bits = bits * 2 + int(pair == ("10" if rc6 else "01"))
    if rc6 and bits >> 16 == 8:
        return parsed("rc6", (bits >> 8) & 255, bits & 255)
    if not rc6 and bits >> 13 == 1:
        return parsed("rc5" if bits & 4096 else "rc5x", (bits >> 6) & 31, bits & 63)
    return None


def _decode(v: list[int]) -> Fingerprint | None:
    n = len(v)
    mark, space = v[:2]
    if n in (67, 87) and 6950 <= mark <= 10700 and 3100 <= space <= 5550:
        bits = _distance(v, 560, 560, 1690)
        if bits is not None:
            width = 16 if n == 67 else 26
            return parsed(
                "necext" if n == 67 else "nec42ext", bits & ((1 << width) - 1), bits >> width
            )
    if n == 67 and 3500 <= mark <= 5500 and 3500 <= space <= 5500:
        bits = _distance(v, 560, 560, 1690)
        if (
            bits is not None
            and bits & 255 == (bits >> 8) & 255
            and (bits >> 16) & 255 == 255 - (bits >> 24)
        ):
            return parsed("samsung32", bits & 255, (bits >> 16) & 255)
    if n == 51 and 3000 <= mark <= 4950 and 2900 <= space <= 5050:
        bits = _distance(v, 500, 1000, 2000)
        if bits is not None and bits >> 12 == 4095 - (bits & 4095):
            return parsed("rca", bits & 15, (bits >> 4) & 255)
    if n == 99 and 2700 <= mark <= 4250 and 1250 <= space <= 2150:
        bits = _distance(v, 432, 432, 1296)
        if bits is not None:
            a, b, c, d, e, f = bits.to_bytes(6, "little")
            if c & 15 == ((a ^ b) ^ (a ^ b) >> 4) & 15 and f == c ^ d ^ e:
                return parsed(
                    "kaseikyo",
                    (e >> 6) << 24 | b << 16 | a << 8 | c & 240 | d & 15,
                    (d >> 4) | ((e & 63) << 4),
                )
    if n in (25, 31, 41) and 1840 <= mark <= 2920 and 365 <= space <= 845:
        bits = 0
        for i in range(2, n, 2):
            if not 360 <= v[i - 1] <= 850:
                return None
            if 935 <= v[i] <= 1530:
                bits |= 1 << (i // 2 - 1)
            elif not 355 <= v[i] <= 835:
                return None
        return parsed({25: "sirc", 31: "sirc15", 41: "sirc20"}[n], bits >> 7, bits & 127)
    if 21 <= n <= 47 and 2100 <= mark <= 3220 and 640 <= space <= 1180:
        return _manchester(v[2:], True)
    if 13 <= n <= 27 and 550 <= mark <= 2040:
        return _manchester(v, False)
    return None


def _similar(left: list[int] | tuple, right: list[int] | tuple) -> bool:
    """One different data bit must not be averaged away by many matching pulses."""
    if len(left) != len(right):
        return False
    error = 0
    for a, b in zip(left, right):
        delta = abs(a - b)
        if delta > max(120, min(a, b) * 0.30):
            return False
        error += delta / max(a, b)
    return error < 0.145 * len(left)


def fingerprint(values: list[int], hz: int = 38000) -> Fingerprint | None:
    """Reduce repeat trains but keep dissimilar multipart messages intact."""
    if len(values) % 2 == 0:
        values = values[:-1]
    if not 11 <= len(values) <= 4095 or min(values) < 45 or max(values) > 2_000_000:
        return None
    gaps = [i for i in range(1, len(values), 2) if values[i] >= 6200]
    if gaps and gaps[0] >= 11:
        first = values[: gaps[0]]
        key = _decode(first)
        for start, end in zip(gaps, gaps[1:] + [len(values)]):
            rest = values[start + 1 : end]
            if (
                key
                and key.key.startswith(("necext:", "nec42ext:"))
                and len(rest) == 3
                and 6900 <= rest[0] <= 10700
                and 1550 <= rest[1] <= 2900
                and 300 <= rest[2] <= 850
            ):
                continue
            if not _similar(first, rest) and not (key and len(rest) >= 11 and _decode(rest) == key):
                break
        else:
            values = first
    if key := _decode(values):
        return key
    # A coarse, indexed timing bucket is only a shortlist. Always verify
    # individual durations as well. Store microseconds in a portable byte order.
    return Fingerprint(f"raw:{len(values)}", struct.pack(f"<{len(values) + 1}I", hz, *values))


def equivalent(a: Fingerprint, b: Fingerprint) -> bool:
    if a.key != b.key:
        return False
    if not a.shape or not b.shape:
        return a.shape == b.shape
    if len(a.shape) != len(b.shape) or len(a.shape) % 4:
        return False
    fmt = f"<{len(a.shape) // 4}I"
    left, right = struct.unpack(fmt, a.shape), struct.unpack(fmt, b.shape)
    return abs(left[0] - right[0]) <= 0.12 * min(left[0], right[0]) and _similar(
        left[1:], right[1:]
    )
