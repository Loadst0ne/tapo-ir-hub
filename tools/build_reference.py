"""Build the optional local reference using a previously downloaded, pinned ZIP."""

import argparse
import sys
from importlib import import_module
from pathlib import Path
from types import ModuleType


def main() -> None:
    # Import the same dependency-free implementation without running HA setup.
    pkg = ModuleType("tapo_reference_builder")
    pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "tapo_ir")]
    sys.modules[pkg.__name__] = pkg
    ref = import_module(pkg.__name__ + ".irdb")
    parser = argparse.ArgumentParser(description=__doc__, epilog="Pinned archive at " + ref.URL)
    parser.add_argument("archive", type=Path, help="Flipper-IRDB ZIP")
    parser.add_argument(
        "directory", type=Path, help="Output directory, normally <HA config>/tapo_ir"
    )
    args = parser.parse_args()
    target = args.directory / ref.INDEX_NAME
    if ref.status(target)["ready"]:
        print(f"Reference already available at {target}")
        return
    try:
        stats = ref.build_index(args.archive, target)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Indexed {stats['profiles']:,} profiles and {stats['buttons']:,} buttons in {target}")


if __name__ == "__main__":
    main()
