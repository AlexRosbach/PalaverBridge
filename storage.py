"""Private JSON files in the data volume."""
import json
import os
import tempfile
from pathlib import Path


def write_json(path, value):
    """Replace the file completely or not at all. NamedTemporaryFile creates it with mode 0600."""
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
            temp = f.name
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        temp = None
    finally:
        if temp:
            Path(temp).unlink(missing_ok=True)
