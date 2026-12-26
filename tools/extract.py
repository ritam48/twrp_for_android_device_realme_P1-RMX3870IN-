#!/usr/bin/env python3
"""Populate ignored device inputs from an original, full Android 15 vendor_boot.img."""
import argparse
from pathlib import Path
import sys
from inputs import ROOT, need, stock, stock_items, verify_extracted


def install(items, root=ROOT):
    pending = []
    # Preflight the entire inventory before creating files.
    for name, data in items.items():
        dst = root / name
        need(dst.resolve() == dst and not dst.is_symlink(), "Refusing symlink " + name)
        for parent in dst.parents:
            if parent == root:
                break
            need(not parent.exists() or parent.is_dir(), "Conflicting parent " + str(parent))
        if dst.exists():
            need(
                dst.is_file() and dst.stat().st_size == len(data) and dst.read_bytes() == data,
                "Refusing to overwrite " + name,
            )
        else:
            pending.append((dst, data))
    for dst, data in pending:
        dst.parent.mkdir(parents=True, exist_ok=True)
        need(dst.parent.resolve() == dst.parent, "Destination parent changed")
        with dst.open("xb") as stream:
            stream.write(data)
    verify_extracted(root)
    return len(pending)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stock", type=Path, required=True)
    ap.add_argument(
        "--check", action="store_true", help="Validate firmware and inventory without extracting"
    )
    args = ap.parse_args()
    _, _, parts, _ = stock(args.stock)
    items = stock_items(parts)
    print(
        "Verified",
        len(items),
        "stock inputs including",
        sum(n.endswith(".ko") for n in items),
        "kernel modules.",
    )
    if not args.check:
        print("Added", install(items), "files. All local inputs verified.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit("STOP  " + str(error))
