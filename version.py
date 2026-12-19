"""Release version. The VERSION file is the single source, see scripts/check_project.py."""
from pathlib import Path

VERSION = (Path(__file__).parent / "VERSION").read_text(encoding="utf-8").strip()
