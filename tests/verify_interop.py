"""Compare both FlipIR experiences against an isolated Core + HAIR run.

The backend test can run on another OS. A log from different Tapo sources or a
different HAIR panel cannot qualify this build. Hardware is always a separate check.
"""

import argparse
import hashlib
import json
from pathlib import Path

import flipir_hair_browser as hair
import identification_browser as wizard
from panel_fixture import SIZES
from playwright.sync_api import sync_playwright
from test_irdb import db

ROOT = Path(__file__).parents[1]
REVIEWED_VERSIONS = {("2026.12.4", "1.8.1"), ("2027.1.0b0", "1.8.1")}


def read_replay(path, frontend):
    raw = path.read_bytes()
    encoding = "utf-16" if raw.startswith(b"\xff\xfe") else "utf-8-sig"
    lines = raw.decode(encoding).splitlines()
    samples = [
        line.removeprefix("INTEROP_FIXTURE=")
        for line in lines
        if line.startswith("INTEROP_FIXTURE=")
    ]
    if len(samples) != 1 or [s for s in lines if s.strip()][-1] != "ALL PASSED":
        raise ValueError("One successful isolated backend run is required.")
    data = json.loads(samples[0])
    if (data["core"], data["hair"]) not in REVIEWED_VERSIONS:
        raise ValueError("Review compatibility before qualifying a new Core or HAIR version.")
    bundle = (frontend / "dist/ha-panel-ir-devices.js").read_bytes()
    if data["bundle"] != hashlib.sha256(bundle.replace(b"\r\n", b"\n")).hexdigest():
        raise ValueError("The installed and tested HAIR frontend bundles differ.")
    # Keep in step with source_digest in the standalone backend test.
    module = ROOT / "custom_components/tapo_ir"
    smoke = ROOT / "tests/hair_capture_smoke.py"
    digest = hashlib.sha256()
    for part in [smoke, *sorted(module.rglob("*"))]:
        if part.suffix in {".py", ".js", ".json"}:
            name = part.relative_to(module).as_posix() if part != smoke else part.name
            digest.update(name.encode() + b"\0" + part.read_bytes().replace(b"\r\n", b"\n"))
    if digest.hexdigest() != data["source"]:
        raise ValueError("Tapo or the backend test changed. Repeat the isolated Core test.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-log", required=True, type=Path)
    parser.add_argument("--hair", required=True, type=Path, help="Stock HAIR frontend directory")
    parser.add_argument("--index", required=True, type=Path, help="Full pinned Flipper-IRDB index")
    parser.add_argument("--icons", type=Path, help="Optional local icon fixture")
    parser.add_argument("--shots", type=Path, help="Optional visual review folder")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Assertions must be enabled.")
    replay = read_replay(args.backend_log, args.hair)
    if not db.status(args.index)["ready"]:
        raise SystemExit("Build the pinned reference before running the paired checks.")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w, h in SIZES:
            left = wizard.exercise(
                browser, w, h, args.index, large=True, icons=args.icons, shots=args.shots
            )
            right = hair.exercise(browser, args, w, h, args.index, replay)
            assert left == right, (w, h, left, right)
            print(f"{w}x{h}: both UIs agree on every step, saved name and suggested aliases")
        browser.close()
    print("Paired software checks passed. Physical hub verification remains separate.")


if __name__ == "__main__":
    main()
