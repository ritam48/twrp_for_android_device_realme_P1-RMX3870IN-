#!/usr/bin/env python3
"""Create the private runtime inputs from a local Gate image or a matching recovery root."""
import argparse
import io
from pathlib import Path
import sys
import zipfile

import p1image as img
from inputs import ROOT, GATE, EXE, layout, need, sha, read_local

NOTE = """Private Realme P1 development inputs. Keep this archive outside Git.
This ZIP contains compiled software, local build metadata and vendor files.
Do not upload, install or extract on a phone. It contains no installer.
Use the matching source tree's tools/repack.py with --runtime pointing
to this archive and --stock pointing to your original stock vendor_boot.
The reference pair provides the historic ARM64 outputs for offline checks.
Use --artifacts with both new local ARM64 outputs for development.
"""


def public_build_labels(blob):
    # Only the historical Gate recovery's own eng build labels contain the local host name.
    # Only the exact input is eligible. The caller also checks the public output hash.
    if sha(blob) != "dc05604dbe5992399e71631f718261ce4f5011381081db02a7638cf88a1edc8f":
        return blob
    source = img.values(blob, "ro.build.user")
    need(len(source) == 1 and source == img.values(blob, "ro.build.host"), "Unknown build host")
    token = source[0].encode()
    allowed = {
        "ro.build.user",
        "ro.build.host",
        "ro.build.display.id",
        "ro.build.description",
        "ro.build.version.incremental",
    }
    for group in ("system", "vendor", "odm", "product", "system_ext"):
        allowed.update(
            ("ro." + group + ".build.fingerprint", "ro." + group + ".build.version.incremental")
        )
    changed = {line.split(b"=", 1)[0].decode() for line in blob.splitlines() if token in line}
    need(changed == allowed and blob.count(token) == len(allowed), "Unrecognized build labels")
    return blob.replace(token, b"p1otg")


def members(entries, reference):
    result = {}
    for e in entries.values():
        if e.kind == "runtime":
            result["runtime/" + e.name] = e
        if e.kind == "build" and reference:
            result["reference/" + e.source] = e
    return result


def read_zip(path, entries, reference=True):
    need(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= 100 * 1024 * 1024,
        "Missing or unexpected runtime ZIP",
    )
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        names = {info.filename for info in infos}
        has_ref = "reference/recovery" in names
        need(has_ref or not reference, "Supply --artifacts or a runtime with the reference pair")
        expected = members(entries, has_ref)
        need(
            len(names) == len(infos) and names == set(expected) | {"PRIVATE.txt"},
            "Unexpected runtime ZIP inventory",
        )
        need(sum(i.file_size for i in infos) <= 80 * 1024 * 1024, "Invalid runtime size")
        result = {}
        for n, e in expected.items():
            b = z.read(n)
            if e.name == img.PROP:
                b = public_build_labels(b)
            need(sha(b) == e.digest, "Wrong runtime hash " + e.name)
            if reference or e.kind != "build":
                result[e.name] = b
        return result


def gate_reader(path, entries):
    raw = img.get(path, img.PART, GATE)
    image = img.parse(raw)
    img.check_footer(raw, image["end"])
    data = img.Codec().unpack(image["recovery"])
    idx, _ = img.index_cpio(data, len(entries))
    img.check_list(data, idx, entries[EXE].digest, 3398)
    return lambda n: img.content(data, idx, n)


def outside_tree(path):
    path = path.expanduser()
    need(not path.is_symlink() and not path.exists(), "Output must be a new file")
    path = path.resolve()
    need(
        ROOT not in path.parents and path.parent.is_dir(),
        "Use an existing directory outside the repository",
    )
    return path


def dump(entries, read, out, reference):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:

        def put(name, data):
            info = zipfile.ZipInfo(name, (2026, 12, 26, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)

        put("PRIVATE.txt", NOTE)
        for name, entry in members(entries, reference).items():
            data = read(entry.name)
            if entry.name == img.PROP:
                data = public_build_labels(data)
            need(sha(data) == entry.digest, "Local runtime differs at " + entry.name)
            put(name, data)
    with out.open("xb") as stream:
        out.chmod(0o600)
        stream.write(buf.getbuffer())
    read_zip(out, entries, reference)
    print("Private runtime verified. Keep outside Git.")
    print(sha(buf.getvalue()), out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--image", type=Path, help="Exact local P1 Gate vendor_boot reference")
    source.add_argument(
        "--root", type=Path, help="Directory of the matching, staged recovery runtime"
    )
    ap.add_argument(
        "--out", type=Path, required=True, help="New private ZIP outside this repository"
    )
    ap.add_argument(
        "--no-reference",
        action="store_true",
        help="Omit both compiled targets. Later supply --artifacts.",
    )
    a = ap.parse_args()
    entries = layout()
    out = outside_tree(a.out)
    if a.image:
        reader = gate_reader(a.image.expanduser(), entries)
    else:
        root = a.root.expanduser().resolve()
        reader = lambda n: read_local(root, n)
    dump(entries, reader, out, not a.no_reference)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, zipfile.BadZipFile) as e:
        sys.exit("STOP  " + str(e))
