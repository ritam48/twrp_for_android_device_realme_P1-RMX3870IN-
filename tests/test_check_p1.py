#!/usr/bin/env python3
"""Validate the read-only P1 checker with fake device responses."""
import contextlib, io, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_p1 as c

props = {
    "ro.twrp.boot": "1",
    "ro.twrp.fastbootd": "0",
    "ro.product.device": "RE5C86L1",
    "ro.boot.hardware": "mt6877",
    "ro.boot.slot_suffix": "_a",
    "twrp.p1.request": "",
}
fb = {
    "is-userspace": "no",
    "unlocked": "yes",
    "current-slot": "a",
    "partition-size:vendor_boot_a": "0x04000000",
}
digest = c.PRIOR
count = 1


def fake(*args):
    if args[1] == "devices":
        return ("P1TEST " + ("recovery" if args[0] == "adb" else "fastboot") + "\n") * count
    assert args[1:3] == ("-s", "P1TEST")
    if args[0] == "fastboot":
        assert args[3] == "getvar"
        return f"(bootloader) {args[4]}: {fb[args[4]]}\nFinished."
    assert args[0] == "adb" and args[3] == "shell"
    if args[4] == "getprop":
        return props[args[5]]
    assert args[4:] == ("sha256sum", c.SLOT)
    return digest + "  " + c.SLOT


def reject(f, *args):
    try:
        f(*args)
    except ValueError:
        return
    raise AssertionError("Unexpected pass")


c.call = fake
with contextlib.redirect_stdout(io.StringIO()):
    c.recovery(c.PRIOR)
    reject(c.recovery, c.NEW)
    digest = c.NEW
    c.recovery(c.NEW)
    reject(c.recovery, c.PRIOR)
    c.bootloader()
    for group in [props, fb]:
        for k, v in group.items():
            group[k] = "unexpected"
            if group is props:
                reject(c.recovery, c.NEW)
            else:
                reject(c.bootloader)
            group[k] = v
    for count in (0, 2):
        reject(c.recovery, c.NEW)
        reject(c.bootloader)
print("PASS  simulated live image, slot, bootloader, connection and idle recovery checks.")
