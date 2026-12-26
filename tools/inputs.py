"""Read the public bill of materials and the exact local RMX3870IN firmware."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import re
import stat

import p1image as img
from p1image import need, sha

ROOT = Path(__file__).resolve().parents[1]
GATE = "28415c331312d246e2399491d0fd5f3a883bed4fd1d1a6a4df57eb5161a5e037"
RELEASE_SHA = "dabc8813e5af5f27dd3f0b7d7278307c319764d2535bc2546d3084f25710dec1"
RUNTIME_COUNT = 3263
COUNT = 3731
EXE = img.EXEPATH
TAR = "system/lib64/libtar.so"
STOCK_MANIFEST = ROOT / "proprietary-files.txt"


def relative(name):
    p = PurePosixPath(name)
    need(
        name
        and name == p.as_posix()
        and not p.is_absolute()
        and p.parts
        and ".." not in p.parts
        and "\\" not in name
        and "\0" not in name,
        f"Invalid relative path {name!r}",
    )
    return name


def hashes(file):
    values = {}
    for line in file.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        digest, name = line.split("  ", 1)
        need(re.fullmatch("[a-f0-9]{64}", digest) and name not in values, "Invalid digest list")
        values[relative(name)] = digest
    return values


def read_local(root, name, limit=16 * 1024 * 1024):
    path = root / relative(name)
    need(
        path.resolve() == path and path.is_file() and path.stat().st_size <= limit,
        f"Missing or unsafe input {path}",
    )
    return path.read_bytes()


@dataclass(frozen=True)
class Entry:
    name: str
    inode: int
    mode: int
    links: int
    order: int
    kind: str
    source: str
    digest: str


def layout():
    entries = {}
    lines = (ROOT / "config/ramdisk.tsv").read_text(encoding="utf-8").splitlines()
    for line in lines:
        if line.startswith("#"):
            continue
        name, ino, mode, links, order, kind, source, digest = line.split("\t")
        relative(name)
        need(name not in entries and name != "TRAILER!!!", "Duplicate or reserved entry")
        entry = Entry(name, int(ino), int(mode, 8), int(links), int(order), kind, source, digest)
        need(entry.links in (1, 2) and entry.inode > 0, "Invalid link or inode")
        if kind == "dir":
            need(stat.S_ISDIR(entry.mode) and source == "-" and digest == "-", "Bad directory")
        elif kind == "link":
            need(
                stat.S_ISLNK(entry.mode) and source and digest == "-" and "\0" not in source,
                "Bad link",
            )
        else:
            need(
                kind in ("stock", "tree", "runtime", "empty", "build", "generate")
                and stat.S_ISREG(entry.mode)
                and re.fullmatch("[a-f0-9]{64}", digest),
                "Invalid regular file " + name,
            )
            if kind in ("stock", "tree", "build"):
                relative(source)
            else:
                need(source == "-", "Bad source field")
        entries[name] = entry
    need(
        len(entries) == COUNT
        and len({e.inode for e in entries.values()}) == COUNT
        and {e.order for e in entries.values()} == set(range(1, COUNT + 1)),
        "Wrong CPIO inventory",
    )
    group = lambda kind: {e.name for e in entries.values() if e.kind == kind}
    need(
        len(group("runtime")) == RUNTIME_COUNT
        and group("build") == {EXE, TAR}
        and group("generate") == {img.LIST, img.SUMS},
        "Unexpected payload selection",
    )
    return entries


def stock(path):
    """Check the original full partition and parse its two fragments in memory."""
    path = path.expanduser()
    need(not path.is_symlink(), "Supply the real stock image")
    image = img.parse(img.get(path, img.PART, img.STOCK))
    need(
        image["cmd"] == img.CMD and sha(image["platform"]) == img.PLATFORM,
        "Unexpected boot command or PLATFORM",
    )
    codec = img.Codec()
    fields = img.verified_os(image, codec)
    fields["ro.product.first_api_level"] = "34"
    need(
        fields
        == dict(s.split("=", 1) for s in (ROOT / "recovery.properties").read_text().splitlines()),
        "Unexpected documented firmware values",
    )
    parts = {"dtb": {"vendor_boot.dtb": image["dtb"]}}
    for name, count in [("platform", 236), ("recovery", 761)]:
        raw = codec.unpack(image[name])
        idx, _ = img.index_cpio(raw, count)
        parts[name] = {
            path: img.content(raw, idx, path) for path, info in idx.items() if stat.S_ISREG(info[4])
        }
    return image, codec, parts, fields


def stock_items(parts):
    items = {}
    files = hashes(STOCK_MANIFEST)
    need(len(files) == 327, "Wrong stock list length")
    for f, digest in files.items():
        folder, fragment, name = f.split("/", 2)
        need(folder == "prebuilt" and fragment in parts, "Bad stock path")
        b = parts[fragment][name]
        need(sha(b) == digest, "Wrong stock input " + f)
        items[f] = b
    return items


def verify_extracted(tree=ROOT):
    expected = hashes(STOCK_MANIFEST)
    need(len(expected) == 327, "Incomplete stock manifest")
    for f, h in expected.items():
        need(sha(read_local(tree, f)) == h, "Different local input " + f)
    # device.mk recursively copies these directories. Reject stale extras.
    allowed = set(expected)
    allowed.update(e.source for e in layout().values() if e.kind == "tree")
    for p in (tree / "prebuilt").rglob("*"):
        name = p.relative_to(tree).as_posix()
        need(
            not p.is_symlink() and (p.is_dir() or name in allowed),
            "Review extra prebuilt path " + name,
        )
