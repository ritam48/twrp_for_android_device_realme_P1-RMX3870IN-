#!/usr/bin/env python3
"""Exercise only the original AWK layout predicate with simulated mountinfo."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
script = (root / "prebuilt/recovery/system/bin/p1-vintf-check.sh").read_text()
program = (
    script.split("p1layout() {", 1)[1]
    .split('"$rec" \'', 1)[1]
    .split("' /proc/self/mountinfo", 1)[0]
)
pv = "/mnt/.p1-gk"
pub = "/mnt/vendor/persist"
rec = "mcRegistry/failure_records.dat"


def row(
    path, rw="ro", base="/", dev="8:20", fs="ext4", options="nosuid,nodev,noexec", superblock="rw"
):
    return (
        f"43 1 {dev} {base} {path} {rw},{options} shared:1 - {fs} /dev/block/example {superblock}\n"
    )


def check(mode, rows, ok):
    p = subprocess.run(
        [
            "awk",
            "-v",
            "mode=" + mode,
            "-v",
            "dev=8:20",
            "-v",
            "pv=" + pv,
            "-v",
            "pub=" + pub,
            "-v",
            "rec=" + rec,
            program,
        ],
        input="".join(rows),
        text=True,
        timeout=5,
    )
    assert p.returncode == (0 if ok else 1), (mode, rows, ok, p.returncode)


full = row(pv + "/full", "rw")
view = row(pv + "/view")
public = row(pub)
record = row(pub + "/" + rec, "rw", "/" + rec)
cases = [
    ("unused", [], True),
    ("unused", [full], False),
    ("private", [full, view], True),
    ("private", [view], False),
    ("private", [full, view, record], False),
    ("active", [public, record], True),
    ("active", [public], False),
    ("active", [row(pub, "rw"), record], False),
    ("active", [public, record, full], False),
    ("active", [public, record, row("/unrelated")], False),
    ("active", [public, record, row("/unrelated", dev="9:9")], True),
    ("active", [public, row(pub + "/" + rec, "ro", "/" + rec)], False),
    ("active", [public, row(pub + "/" + rec, "rw", "/other")], False),
    ("active", [row(pub, dev="9:9"), record], False),
    ("active", [row(pub, fs="f2fs"), record], False),
    ("active", [row(pub, options="nosuid,nodev"), record], False),
    ("active", [row(pub, superblock="rw,noload"), record], False),
    ("closed", [public], True),
    ("closed", [public, record], False),
    ("closed", [], False),
]
for case in cases:
    check(*case)
print(f"Passed {len(cases)} simulated persist mount layouts. No mounts performed.")
