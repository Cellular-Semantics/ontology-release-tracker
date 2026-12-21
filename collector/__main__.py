"""python -m collector [--config tracker.yaml] [--cache .cache/github] > tracker.json"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .collect import collect

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", type=Path, default=ROOT / "tracker.yaml")
    ap.add_argument("--cache", type=Path, default=ROOT / ".cache" / "github",
                    help="ETag cache directory ('' to disable)")
    a = ap.parse_args(argv)
    data = collect(a.config, a.cache if str(a.cache) else None)
    json.dump(data, sys.stdout, indent=1, default=sorted)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
