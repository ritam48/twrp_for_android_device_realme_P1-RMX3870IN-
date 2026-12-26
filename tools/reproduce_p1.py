#!/usr/bin/env python3
"""Reproduce the recovery image from an exact P1 Gate image. Local files only."""
import argparse
from pathlib import Path
import sys

import p1image as img
from inputs import EXE, GATE, RELEASE_SHA, ROOT, layout, need, read_local, sha
from repack import assemble
from runtime import outside_tree, public_build_labels

ASSETS = ("system/bin/p1-media", "twres/portrait.xml")


def reproduce(path):
    need(not path.is_symlink(), "Supply the original Gate file")
    raw = img.get(path, img.PART, GATE)
    header = img.parse(raw)
    img.check_footer(raw, header["end"])
    codec = img.Codec()
    need(codec.version == "1.10.0", "Use liblz4 1.10.0 for matching output")
    entries = layout()
    old = codec.unpack(header["recovery"])
    idx, _ = img.index_cpio(old, len(entries))
    img.check_list(old, idx, entries[EXE].digest, 3398)
    need(list(idx) == list(entries), "Wrong Gate recovery layout")
    files = {n: img.content(old, idx, n) for n in entries}
    for name, entry in entries.items():
        need(idx[name][-1] == entry.mode, "Different file mode in Gate")
        if entry.kind == "tree":
            source = read_local(ROOT, entry.source)
            if name in ASSETS:
                files[name] = source
            else:
                need(files[name] == source, "Extra local modification in " + name)
    files[img.PROP] = public_build_labels(files[img.PROP])
    result = assemble(entries, files, True)
    ix, _ = img.index_cpio(result, len(entries))
    diff = {n for n in entries if img.content(result, ix, n) != img.content(old, idx, n)}
    need(diff == {*ASSETS, img.SUMS, img.PROP}, "Unexpected change list")
    fp = img.values(files[img.PROP], "ro.vendor.build.fingerprint")
    need(len(fp) == 1, "Missing recovery build identifier")
    candidate = img.repack(header, codec, result, print, fp[0].encode())
    need(sha(candidate) == RELEASE_SHA, "Complete image differs from the release")
    print("Exact P1 release verified. No phone connection used.")
    return candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate", type=Path, required=True, help="Local P1-Gate-vendor_boot.img")
    parser.add_argument("--out", type=Path, help="Optional new image outside this repository")
    args = parser.parse_args()
    dst = outside_tree(args.out) if args.out else None
    result = reproduce(args.gate.expanduser())
    if dst:
        with dst.open("xb") as stream:
            dst.chmod(0o600)
            stream.write(result)
        need(sha(dst.read_bytes()) == RELEASE_SHA, "Disk verification failed")
        print("Wrote", dst)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit("STOP  " + str(exc))
