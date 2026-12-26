#!/usr/bin/env python3
"""Keep the public release instructions, checksums and checker in agreement."""
from pathlib import Path
import sys
import re

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tools"))
import check_p1 as c
from inputs import RELEASE_SHA, GATE
from runtime import public_build_labels
import status

assert c.NEW == RELEASE_SHA and c.PRIOR == GATE and GATE != RELEASE_SHA
asset = "twrp-3.7.1_12-0-RMX3870IN-ritam48-vendor_boot.img"
assert status.HASH[asset] == RELEASE_SHA
assert asset in (root / "tools/check_p1.py").read_text()
for doc in ("README.md", "docs/INSTALL.md", "docs/releases/v3.7.1_12-0.md"):
    content = (root / doc).read_text()
    assert RELEASE_SHA in content and asset in content and "@ritam48" in content
guide = (root / "docs/INSTALL.md").read_text()
assert GATE in guide
assert re.findall("^fastboot flash (.+)$", guide, re.M) == [
    "vendor_boot_a " + asset,
    "vendor_boot_a P1-Gate-vendor_boot.img",
]
assert public_build_labels(b"unknown labels") == b"unknown labels"
for file in root.rglob("*.md"):
    if ".git" in file.parts:
        continue
    for target in re.findall(r"\]\(([^)]+)\)", file.read_text()):
        if target.startswith("https://"):
            continue
        path, _, fragment = target.partition("#")
        path = (file.parent / path).resolve() if path else file
        assert root in path.parents and path.is_file(), (file, target)
        if fragment:
            headings = [
                s.lstrip("# ").lower().replace(" ", "-")
                for s in path.read_text().splitlines()
                if s.startswith("#")
            ]
            assert fragment in headings, (file, target)
print("PASS  public author, image, checksums, documentation links and update instructions")
