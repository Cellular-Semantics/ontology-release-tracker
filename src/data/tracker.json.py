"""Data loader: runs the collector and prints tracker.json to stdout."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from collector.__main__ import main  # noqa: E402

main([])
