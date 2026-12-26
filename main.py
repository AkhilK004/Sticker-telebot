"""Entry point for hosts that run a single file, without installing the package."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from sticker_bot.__main__ import main

main()
