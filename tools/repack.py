#!/usr/bin/env python3
"""Assemble and validate a local RMX3870IN vendor_boot, with no device operations."""
import argparse
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile

import build
import p1image as img
from elfcheck import check_elf
from inputs import EXE, TAR, ROOT, RELEASE_SHA, layout, need, read_local, sha, stock, stock_items
from runtime import outside_tree, read_zip


def write_entry(out, name, ino, mode, links, data):
    # Linux newc. All uid, gid, timestamp and device fields are zero in this layout.
    label = name.encode("utf-8") + b"\0"
    fields = (ino, mode, 0, 0, links, 0, len(data), 0, 0, 0, 0, len(label), 0)
    header = b"070701" + "".join(f"{v:08x}" for v in fields).encode("ascii")
    need(len(header) == 110, "Invalid newc entry " + name)
    out.extend(img.padded(header + label, 4))
    out.extend(img.padded(data, 4))


def assemble(entries, files, reference):
    # CPIO order and Android's ramdisk-files order differ.
    order = sorted(entries.values(), key=lambda e: e.order)
    files[img.LIST] = (".\n" + "".join(e.name + "\n" for e in order)).encode("utf-8")
    files[img.SUMS] = b"".join(
        sha(files[e.name]).encode() + b"  ./" + e.name.encode() + b"\n"
        for e in order
        if stat.S_ISREG(e.mode) and e.name not in (img.SUMS, img.PROP)
    )
    out = bytearray()
    for n, e in entries.items():
        data = files[n]
        if stat.S_ISREG(e.mode) and (reference or e.kind not in ("generate", "build")):
            need(sha(data) == e.digest, "Unexpected input " + n)
        write_entry(out, n, e.inode, e.mode, e.links, data)
    write_entry(out, "TRAILER!!!", 303625, 0o755, 1, b"")
    data = img.padded(bytes(out), 512)
    idx, _ = img.index_cpio(data, len(entries))
    need(list(idx) == list(entries), "Entry order changed")
    for n, entry in entries.items():
        need(
            img.content(data, idx, n) == files[n] and idx[n][-1] == entry.mode,
            "Invalid CPIO member " + n,
        )
    img.check_list(data, idx, sha(files[EXE]), 3398)
    print("Verified 3,731 CPIO entries and 3,398 file hashes.")
    return data


def populate(entries, parts, archive, artifacts):
    files = read_zip(archive, entries, artifacts is None)
    for n, e in entries.items():
        if e.kind == "tree":
            files[n] = read_local(ROOT, e.source)
        elif e.kind == "stock":
            files[n] = parts["recovery"][e.source]
        elif e.kind in ("dir", "empty"):
            files[n] = b""
        elif e.kind == "link":
            files[n] = e.source.encode("utf-8")
        elif e.kind == "build" and artifacts is not None:
            files[n] = read_local(artifacts, e.source)
    build.validate_target(files[EXE])
    for n in (EXE, TAR):
        need(build.linked_to_keymint(files[n]), "Missing expected ARM64 KeyMint dependency in " + n)
        for msg in ("verifying_aidl", "authorization_accepted", "gatekeeper_timeout"):
            need(("P1 owner: " + msg).encode() in files[n], "Wrong version of " + n)
    return files


def make(stock_path, runtime_path, artifacts=None):
    image, codec, parts, fields = stock(stock_path)
    stock_items(parts)
    need(codec.version == "1.10.0", "Use liblz4 1.10.0 for this pinned assembly")
    entries = layout()
    files = populate(entries, parts, runtime_path, artifacts)
    for k, v in fields.items():
        need(img.values(files[img.PROP], k) == [v], "Wrong recovery field " + k)
    fp = img.values(files[img.PROP], "ro.vendor.build.fingerprint")
    need(len(fp) == 1, "Missing original local recovery fingerprint")
    with tempfile.TemporaryDirectory() as temp:
        check_elf(files, print, Path(temp))
    data = assemble(entries, files, artifacts is None)
    result = img.repack(image, codec, data, print, fp[0].encode())
    rebuilt = img.parse(result)
    need(codec.unpack(rebuilt["recovery"]) == data, "Repacked recovery differs")
    need(all(image[v] == rebuilt[v] for v in ("dtb", "cmd", "platform")), "Stock component changed")
    if artifacts is None:
        need(sha(result) == RELEASE_SHA, "Different complete reference image")
        print("P1 release reference matches byte for byte.")
    else:
        print("Local ARM64 build checked. Device operation remains untested.")
        print("Matches P1 reference:", sha(result) == RELEASE_SHA)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stock", type=Path, required=True, help="Full matching stock vendor_boot.img"
    )
    parser.add_argument("--runtime", type=Path, required=True, help="Private pinned runtime ZIP")
    parser.add_argument(
        "--artifacts", type=Path, help="Work folder containing rebuilt recovery and libtar.so"
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="Optional new file outside this repository. Default checks in memory.",
    )
    args = parser.parse_args()
    dst = outside_tree(args.out) if args.out else None
    source = args.artifacts.expanduser().resolve() if args.artifacts else None
    result = make(args.stock, args.runtime.expanduser(), source)
    if dst:
        with dst.open("xb") as f:
            dst.chmod(0o600)
            f.write(result)
        need(dst.read_bytes() == result, "Saved image verification failed")
        print("Unsigned development artifact", dst)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
        sys.exit("STOP  " + str(e))
