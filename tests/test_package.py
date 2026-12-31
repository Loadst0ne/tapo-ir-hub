"""Dependency-free packaging and safety checks."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "tapo_ir"


class PackageTests(unittest.TestCase):
    """Keep bundled metadata and frontend safety boundaries aligned."""

    def test_versions_match(self) -> None:
        manifest = json.loads((INTEGRATION / "manifest.json").read_text())
        const_text = (INTEGRATION / "const.py").read_text()
        card_text = (INTEGRATION / "frontend" / "tapo-ir-control-card.js").read_text()
        const_version = re.search(r'INTEGRATION_VERSION: Final = "([^"]+)"', const_text)
        card_version = re.search(r'CARD_VERSION = "([^"]+)"', card_text)
        self.assertIsNotNone(const_version)
        self.assertIsNotNone(card_version)
        self.assertEqual(manifest["version"], const_version.group(1))
        self.assertEqual(manifest["version"], card_version.group(1))
        for path in (INTEGRATION / "frontend").glob("*.js"):
            for dependency, version in re.findall(
                r'from "\./(flipir-[\w-]+\.js)\?v=([^"]+)"', path.read_text(encoding="utf8")
            ):
                self.assertTrue((path.parent / dependency).is_file())
                self.assertEqual(version, manifest["version"], path.name)

    def test_english_translation_matches_source(self) -> None:
        strings = json.loads((INTEGRATION / "strings.json").read_text())
        english = json.loads((INTEGRATION / "translations" / "en.json").read_text())
        self.assertEqual(strings, english)

    def test_brand_icons_and_setup_scope(self) -> None:
        for name, side in [("icon.png", 256), ("icon@2x.png", 512)]:
            png = (INTEGRATION / "brand" / name).read_bytes()
            self.assertEqual(png[:8], bytes.fromhex("89504e470d0a1a0a"))
            self.assertEqual(png[16:24], side.to_bytes(4, "big") * 2)
            self.assertEqual(png[25], 6)  # truecolor + alpha
        panel = (INTEGRATION / "frontend" / "tapo-ir-setup.js").read_text(encoding="utf8")
        for forbidden in ("sendIrCmd", "remote.send_command", ".callService(", "remotes/list"):
            self.assertNotIn(forbidden, panel)

    def test_control_card_has_no_transmit_path(self) -> None:
        card_text = (INTEGRATION / "frontend" / "tapo-ir-control-card.js").read_text()
        for forbidden in (
            "sendIrCmdById",
            "sendIrCmdByStatus",
            "remote.send_command",
            ".callService(",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, card_text)

    def test_flipir_companion_uses_only_reviewed_actions_and_an_inline_row(self) -> None:
        frontend = INTEGRATION / "frontend"
        script = (frontend / "flipir-hair.js").read_text(encoding="utf8")
        catalog = (frontend / "flipir-catalog.js").read_text(encoding="utf8")
        result = (frontend / "flipir-ui.js").read_text(encoding="utf8")
        self.assertIn("flipir-hair.js", (INTEGRATION / "frontend.py").read_text())
        self.assertIn('card.slot = "subRow"', script)
        self.assertIn('id === "apply" && this.review', script)
        self.assertEqual(
            set(re.findall(r'type:\s*"([^"]+)"', script)),
            {"tapo_ir/reference", "tapo_ir/flipir/subscribe"},
        )
        self.assertEqual(
            set(re.findall(r'type:\s*"([^"]+)"', catalog)),
            {
                "hair/unknown/device",
                "hair/unknown/rename",
                "hair/unknown/signal/set-alias",
                "tapo_ir/reference",
            },
        )
        self.assertEqual(re.findall(r'action:\s*"([^"]+)"', script + catalog), ["install", "match"])
        self.assertNotRegex(script + result, r"position:\s*(fixed|absolute)")
        for text in (
            "showPopover(",
            "document.body.append",
            "callService(",
            "sendIrCmd",
            "localStorage",
            "sessionStorage",
            "fetch(",
        ):
            with self.subTest(text=text):
                self.assertNotIn(text, script + catalog + result)


if __name__ == "__main__":
    unittest.main()
