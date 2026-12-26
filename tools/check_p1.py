#!/usr/bin/env python3
"""Read-only P1 Gate to P1 TWRP checks for Linux. Never writes to or reboots the phone."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys

SIZE = 67108864
PRIOR = "28415c331312d246e2399491d0fd5f3a883bed4fd1d1a6a4df57eb5161a5e037"
NEW = "dabc8813e5af5f27dd3f0b7d7278307c319764d2535bc2546d3084f25710dec1"
SLOT = "/dev/block/by-name/vendor_boot_a"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def local_images(folder):
    for name, digest in [
        ("P1-Gate-vendor_boot.img", PRIOR),
        ("twrp-3.7.1_12-0-RMX3870IN-ritam48-vendor_boot.img", NEW),
    ]:
        f = folder / name
        need(
            f.is_file() and not f.is_symlink() and f.stat().st_size == SIZE,
            "Missing or wrong size for " + name,
        )
        need(hashlib.sha256(f.read_bytes()).hexdigest() == digest, "Wrong hash for " + name)
        print("OK  local SHA-256", name)


def call(*args):
    r = subprocess.run(
        args, stdin=subprocess.DEVNULL, capture_output=True, timeout=35, text=True, errors="replace"
    )
    need(r.returncode == 0, "Command failed. Check mode, connection and permissions.")
    return (r.stdout + "\n" + r.stderr).strip() if args[0] == "fastboot" else r.stdout.strip()


def connection(tool):
    states = ["device", "recovery"] if tool == "adb" else ["fastboot"]
    rows = [
        line.split()
        for line in call(tool, "devices").splitlines()
        if line.strip() and not line.startswith("List of devices attached")
    ]
    need(
        len(rows) == 1 and len(rows[0]) >= 2 and rows[0][1] in states,
        "Connect only the P1 in the expected mode.",
    )
    sid = rows[0][0]
    need(
        re.fullmatch(r"[A-Za-z0-9._-]+", sid) and not sid.startswith(("-", "emulator-")),
        "Use a direct USB connection.",
    )
    return (tool, "-s", sid)


def recovery(wanted):
    base = connection("adb") + ("shell",)
    for key, value in [
        ("ro.twrp.boot", "1"),
        ("ro.twrp.fastbootd", "0"),
        ("ro.product.device", "RE5C86L1"),
        ("ro.boot.hardware", "mt6877"),
        ("ro.boot.slot_suffix", "_a"),
    ]:
        need(call(*base, "getprop", key) == value, "Unexpected recovery property " + key)
    need(
        call(*base, "getprop", "twrp.p1.request") in ("", "0"),
        "Storage preparation was requested. Do not mix tests.",
    )
    need(
        call(*base, "sha256sum", SLOT).split() == [wanted, SLOT],
        "Active vendor_boot_a differs from the expected image.",
    )
    print("OK  P1 recovery and live slot A partition match", "Gate" if wanted == PRIOR else "P1 release")


def bootloader():
    base = connection("fastboot")
    for key, value in [
        ("is-userspace", "no"),
        ("unlocked", "yes"),
        ("current-slot", "a"),
        ("partition-size:vendor_boot_a", "0x4000000"),
    ]:
        output = call(*base, "getvar", key)
        entries = re.findall(
            r"(?im)^\s*(?:\(bootloader\)\s*)?" + re.escape(key) + r":\s*(\S+)\s*$", output
        )
        need(len(entries) == 1, "Cannot confirm " + key)
        if key.startswith("partition-size"):
            need(
                re.fullmatch(r"0[xX][0-9a-fA-F]+", entries[0]) and int(entries[0], 16) == SIZE,
                "Wrong partition size",
            )
        else:
            need(entries[0] == value, "Different " + key)
        print("OK ", key, value)
    print("Fastboot variables checked. This mode cannot verify the live image.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--gate", action="store_true", help="Check the prior live Gate partition in TWRP"
    )
    mode.add_argument(
        "--bootloader", action="store_true", help="Check the four required Fastboot variables"
    )
    mode.add_argument(
        "--installed", action="store_true", help="Check the installed recovery image in TWRP"
    )
    args = parser.parse_args()
    local_images(Path.cwd())
    if args.bootloader:
        bootloader()
    elif args.gate or args.installed:
        recovery(PRIOR if args.gate else NEW)
    else:
        print("Local images checked. No phone connection used.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit("STOP  " + str(error))
