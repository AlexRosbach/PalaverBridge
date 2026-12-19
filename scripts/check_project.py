"""Static release and documentation checks. No dependencies or network access."""
import json
import re
from pathlib import Path
from urllib.parse import unquote

root = Path(__file__).resolve().parents[1]
version = (root / "VERSION").read_text().strip()
assert re.fullmatch(r"\d+\.\d+\.\d+", version)
compose = (root / "compose.yaml").read_text()
for name in ("voxbridge", "voxbridge-voice-de"):
    assert f"local/{name}:{version}\n" in compose, "Image tag in compose.yaml does not match VERSION"
# Third-party actions run with repository access, so they are pinned to a commit.
for workflow in (root / ".github/workflows").glob("*.yml"):
    for action in re.findall(r"uses: (\S+)", workflow.read_text()):
        assert action.startswith("./") or re.search(r"@[0-9a-f]{40}$", action), f"Unpinned {action} in {workflow.name}"
assert f"## {version} " in (root / "CHANGELOG.md").read_text()
assert f"version-{version}-" in (root / "README.md").read_text()
for env in (root / ".env.example").read_text().splitlines():
    if not env or env.startswith("#"):
        continue
    key, value = env.split("=", 1)
    if key.endswith(("_KEY", "_TOKEN")):
        assert value in ("", "@RANDOM@"), key
for file in (root / "integrations").rglob("*.json"):
    json.loads(file.read_text())
for file in [root / "README.md", *root.glob("*.md"), *(root/"docs").rglob("*.md"),
             *(root/"integrations").rglob("*.md"), root/"voice/README.md"]:
    for link in re.findall(r"\]\(([^()\s]+)\)", file.read_text()):
        if ":" in link or link.startswith("#"):
            continue
        target = unquote(link.split("#")[0])
        assert (file.parent / target).exists(), f"Broken local link in {file.name} to {target}"
print(f"VoxBridge {version} • image tags, changelog, sample keys, JSON and local links OK")
