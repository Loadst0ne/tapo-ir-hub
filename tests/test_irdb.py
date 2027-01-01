"""Offline test archive and synthetic captures. No Home Assistant imports or network."""

import hashlib
import sys
import tempfile
import unittest
from importlib import import_module
from itertools import groupby, permutations
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
from zipfile import ZipFile

pkg = ModuleType("reference_test_pkg")
pkg.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "tapo_ir")]
sys.modules[pkg.__name__] = pkg
db = import_module(pkg.__name__ + ".irdb")
signals = import_module(pkg.__name__ + ".reference_signals")


def capture(values, period=26):
    return {"pwm": period, "pulse": ",".join(map(str, values))}


def distance(bits, count=32, lead=(9000, 4500), mark=560, zero=560, one=1690):
    return (
        [*lead] + [v for i in range(count) for v in (mark, one if bits >> i & 1 else zero)] + [mark]
    )


def nec(cmd, addr=8):
    return distance(addr | (255 - addr) << 8 | cmd << 16 | (255 - cmd) << 24)


def rca(cmd):
    bits = 15 | cmd << 4
    return capture(distance(bits | (4095 - bits) << 12, 24, (4000, 4000), 500, 1000, 2000), 24)


def manchester(bits, unit):
    return [len(list(group)) * unit for _, group in groupby(bits.strip("0"))]


def make_archive(archive):
    header = "Filetype: IR signals file\nVersion: 1\n#\n"

    def btn(label, num):
        return f"name: {label}\ntype: parsed\nprotocol: NEC\naddress: 08 00 00 00\ncommand: {num:02X} 00 00 00\n"

    with ZipFile(archive, "w") as z:

        def profile(name, text):
            z.writestr("snapshot/TVs/Acme/" + name + ".ir", header + text)

        profile(
            "A", btn("Menu", 1) + btn("Up", 2) + btn("Guide", 3) + btn("Test", 7) + btn("Other", 7)
        )
        profile("B", btn("Menu", 1) + "#\n" + btn("Up", 2) + btn("Guide", 4) + btn("Exit", 5))
        profile("C", btn("Menu", 1) + btn("Up", 9) + btn("Exit", 3))
        profile("D", btn("Info", 10))
        profile("Broken", "name: Oops\ntype: raw\nfrequency: bad\n")
        profile(
            "Raw",
            "name: Fan\ntype: raw\nfrequency: 38000\ndata: 4000 3300 600 1200 600 500 600 300 600 800 600\n",
        )
        profile(
            "Raw_NEC",
            "name: Already decoded\ntype: raw\nfrequency: 38000\ndata: "
            + " ".join(map(str, nec(11))),
        )
        z.writestr("snapshot/universal.ir", "Filetype: IR library file\n" + btn("Menu", 1))
        z.writestr("snapshot/../invalid.ir", header + btn("Menu", 1))


def fixture(directory):
    archive = Path(directory) / "sample.zip"
    index = Path(directory) / db.INDEX_NAME
    make_archive(archive)
    with patch.object(db, "SHA256", hashlib.sha256(archive.read_bytes()).hexdigest()):
        db.build_index(archive, index)
    return index


class Profiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.index = fixture(temp.name)

    def test_groups_and_discriminating_button(self):
        codes = [capture(nec(n)) for n in (1, 2, 3)]
        for i in (1, 2, 3):
            result = db.identify(self.index, codes[:i])
            self.assertEqual(result["leaders"], 4 - i)
            self.assertEqual(result["matched"], i)
            self.assertEqual(result["candidates"][0]["labels"], ["Menu", "Up", "Guide"][:i])
            if i == 2:
                self.assertEqual(result["suggestion"], "Guide")
        self.assertEqual(result["candidates"][0]["name"], "Acme A")
        self.assertEqual(result["candidates"][0]["path"], "TVs/Acme/A.ir")
        self.assertIsNone(result["suggestion"])

    def test_repeat_trains_and_bad_captures(self):
        v = nec(1)
        r = db.identify(
            self.index,
            [
                capture(v),
                capture(v + [41000] + v),
                capture(v + [40000, 9000, 2250, 560]),
                capture([20, 10, 30]),
                {},
                capture(v, 0),
            ],
        )
        self.assertEqual((r["distinct"], r["duplicates"], r["ignored"], r["leaders"]), (1, 2, 3, 3))
        self.assertEqual(r["candidates"][0]["labels"], ["Menu"] * 3 + [None] * 3)
        self.assertNotEqual(signals.fingerprint(v + [41000] + nec(3)), signals.fingerprint(v))

    def test_shared_under_different_label_is_no_hint(self):
        # Code 3 has different labels but cannot distinguish A and C.
        r = db.identify(self.index, [capture(nec(1)), capture(nec(3))])
        self.assertEqual(r["leaders"], 2)
        self.assertEqual(r["suggestion"], "Up")

    def test_unseen_codes_conflicts_and_ambiguous_aliases(self):
        self.assertEqual(db.identify(self.index, [capture(nec(89))])["leaders"], 0)
        r = db.identify(self.index, [capture(nec(i)) for i in (1, 2, 7, 10, 89)])
        self.assertEqual((r["distinct"], r["recognized"], r["matched"], r["leaders"]), (5, 4, 3, 1))
        self.assertEqual(r["candidates"][0]["labels"], ["Menu", "Up", None, None, None])
        self.assertIsNone(r["suggestion"])
        with self.assertRaises(ValueError):
            db.identify(self.index, [capture(nec(1))] * 129)

    def test_raw_boundary_repeat_keeps_match_and_label_in_both_orders(self):
        tail = [3300, 600, 1200, 600, 500, 600, 300, 600, 800, 600]
        a, b = [capture([mark, *tail]) for mark in (3077, 3076)]
        for rows in ([a, b], [b, a]):
            r = db.identify(self.index, rows)
            self.assertEqual((r["distinct"], r["matched"], r["duplicates"]), (1, 1, 1))
            self.assertEqual(r["candidates"][0]["labels"], ["Fan", "Fan"])

    def test_nontransitive_raw_jitter_is_stable_and_preserves_row_order(self):
        tail = [3300, 600, 1200, 600, 500, 600, 300, 600, 800, 600]
        rows = [capture([mark, *tail]) for mark in (3000, 3300, 4000)]
        baseline = None
        for order in permutations(range(3)):
            result = db.identify(self.index, [rows[i] for i in order])
            self.assertEqual((result["distinct"], result["matched"]), (2, 1))
            for candidate in result["candidates"]:
                for field in ("hits", "labels"):
                    candidate[field] = [candidate[field][order.index(i)] for i in range(3)]
            baseline = baseline or result
            self.assertEqual(result, baseline)

    def test_one_raw_record_cannot_count_twice(self):
        v = [4000, 3300, 600, 1200, 600, 500, 600, 300, 600, 800, 600]
        r = db.identify(
            self.index, [capture([round(t * scale) for t in v]) for scale in (0.9, 1.1)]
        )
        self.assertEqual((r["raw"], r["matched"], r["recognized"]), (2, 1, 2))
        # The first observation fits two traces, the second only the first.
        choices = {0: {b"a": {"A"}, b"b": {"B"}}, 1: {b"a": {"A"}}}
        self.assertEqual(db._raw_matches(choices), {0: {"A", "B"}, 1: {"A"}})

    def test_raw_carrier_jitter_and_single_bit(self):
        v = [4000, 3300, 600, 1200, 600, 500, 600, 300, 600, 800, 600]
        shifted = [round(n * 1.08) for n in v] + [30000]
        r = db.identify(self.index, [capture(shifted), capture(v)])
        self.assertEqual((r["leaders"], r["raw"], r["duplicates"]), (1, 1, 1))
        self.assertEqual(r["candidates"][0]["labels"], ["Fan", "Fan"])
        self.assertFalse(db.identify(self.index, [capture(v, 18)])["matched"])
        v[7] = 900
        self.assertFalse(db.identify(self.index, [capture(v)])["matched"])
        self.assertEqual(db.identify(self.index, [capture(nec(11))])["raw"], 0)

    def test_index_rejects_changed_archive_and_skips_unsafe_or_mixed_files(self):
        before = db.status(self.index)
        self.assertEqual((before["profiles"], before["skipped"], before["excluded"]), (6, 1, 3))
        with self.assertRaisesRegex(ValueError, "pinned"):
            db.build_index(self.index.with_name("sample.zip"), self.index)
        self.assertEqual(db.status(self.index), before)
        self.assertFalse(db.status(self.index.with_name("missing"))["ready"])
        self.index.write_bytes(b"not a database")
        self.assertFalse(db.status(self.index)["ready"])


class Protocols(unittest.TestCase):
    def test_extended_nec_and_complements(self):
        self.assertEqual(
            signals.fingerprint(distance(0xD02FD880)), signals.parsed("NECext", 0xD880, 0xD02F)
        )
        self.assertEqual(signals.fingerprint(nec(33)), signals.parsed("NEC", 8, 33))
        self.assertNotEqual(
            signals.fingerprint(distance(0xD02FD880)), signals.parsed("NEC", 128, 47)
        )
        self.assertIsNone(signals.parsed("NEC", 256, 0))
        self.assertIsNone(signals.parsed("unsupported", 8, 0))
        self.assertEqual(
            signals.fingerprint(distance(0x123456789, 42)),
            signals.parsed("NEC42ext", 0x123456789 & ((1 << 26) - 1), 0x123456789 >> 26),
        )

    def test_samsung_sony_and_rca(self):
        self.assertEqual(
            signals.fingerprint(distance(0xED120202, lead=(4500, 4500))),
            signals.parsed("Samsung32", 2, 18),
        )
        self.assertEqual(db._capture(rca(59)), signals.parsed("RCA", 15, 59))
        for proto, n in (("SIRC", 12), ("SIRC15", 15), ("SIRC20", 20)):
            bits = 0x13 | (1 << (n - 1))
            v = [2400] + [t for i in range(n) for t in (600, 1200 if bits >> i & 1 else 600)]
            self.assertEqual(signals.fingerprint(v), signals.parsed(proto, bits >> 7, 19))

    def test_panasonic_kaseikyo(self):
        bits = int.from_bytes(bytes([2, 32, 0, 4, 61, 57]), "little")
        self.assertEqual(
            signals.fingerprint(distance(bits, 48, (3456, 1728), 432, 432, 1296)),
            signals.parsed("Kaseikyo", 0x200204, 0x3D0),
        )

    def test_toggle_invariance(self):
        for toggle in ("0", "1"):
            bits = "11" + toggle + "00101" + "000011"
            levels = "".join("01" if b == "1" else "10" for b in bits)
            self.assertEqual(
                signals.fingerprint(manchester(levels, 889)), signals.parsed("RC5", 5, 3)
            )
            levels = "10010101" + ("1100" if toggle == "1" else "0011")
            levels += "".join("10" if b == "1" else "01" for b in "0000010100000011")
            self.assertEqual(
                signals.fingerprint([2664, 888] + manchester(levels, 444)),
                signals.parsed("RC6", 5, 3),
            )


if __name__ == "__main__":
    unittest.main()
