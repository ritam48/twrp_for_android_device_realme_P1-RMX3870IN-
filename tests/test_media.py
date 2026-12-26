#!/usr/bin/env python3
"""Offline shell tests only. Never call real mount, umount, ADB or block tools."""
from pathlib import Path
import os, tempfile, subprocess, shutil, sys

p = Path(__file__).resolve().parent
original = (p.parent / "prebuilt/recovery/system/bin/p1-media").read_text()


class FS:
    def __init__(self, d, kind):
        self.p = d
        self.k = kind
        self.t = d / ("external_sd" if kind == "sd" else "usb-otg")
        for directory in ["bin", "sys/dev/block", "sys/block", "dev/block"]:
            (d / directory).mkdir(parents=True)
        (d / "fs").write_text("nodev\tproc\n\tvfat\n\texfat\n")
        for file in ["mountinfo", "calls", "statmap"]:
            (d / file).touch()
        patch = (
            original.replace("PATH=/system/bin", f"PATH={d}/bin")
            .replace("sys=/sys", f"sys={d}/sys")
            .replace("dev=/dev/block", f"dev={d}/dev/block")
            .replace("info=/proc/self/mountinfo", f"info={d}/mountinfo")
            .replace("fslist=/proc/filesystems", f"fslist={d}/fs")
            .replace("dest=/external_sd", f"dest={d}/external_sd")
            .replace("dest=/usb-otg", f"dest={d}/usb-otg")
            .replace('[ -b "$source" ]', '[ -f "$source" ]')
        )
        assert (
            "dev=/dev/block" not in patch
            and "sys=/sys" not in patch
            and "PATH=/system" not in patch
        )
        for cmd in ["cat", "grep", "mkdir", "readlink", "printf"]:
            (d / "bin" / cmd).symlink_to(shutil.which(cmd))
        for name, s in {
            "getprop": """case "$1" in ro.twrp.boot) echo "$boot";; ro.twrp.fastbootd) echo 0;; ro.product.device) echo RE5C86L1;; ro.boot.hardware) echo mt6877;;esac""",
            "setprop": ":",
            "stat": """while read -r path hex num; do if [ "$path" = "$3" ]; then echo "$hex"; exit; fi; done < "$TEST_ROOT/statmap"; exit 2""",
            "mount": """echo "mount $*" >> "$TEST_ROOT/calls"
[ "$1" = -t ] && [ "$3" = -o ] && [ "$4" = ro,nosuid,nodev,noexec ] && [ "$#" = 6 ] || exit 11
[ "$2" = "$format" ] || exit 12
while read -r path hex num; do if [ "$path" = "$5" ]; then echo "77 19 $num / $6 $opts,relatime shared:2 - $2 $5 ro,sync" >> "$TEST_ROOT/mountinfo"; exit 0; fi; done < "$TEST_ROOT/statmap"; exit 2""",
            "umount": '''echo "umount $*" >> "$TEST_ROOT/calls"
[ "$busy" = 0 ] || exit 1
: > "$TEST_ROOT/mountinfo"''',
        }.items():
            f = d / "bin" / name
            f.write_text("#!/bin/sh\n" + s + "\n")
            f.chmod(0o700)
        (d / "test").write_text(patch)

    def disk(self, kind, name, part=1, bus=0, stype=None):
        path = {
            "usb": f"11201000.usb0/11200000.xhci0/usb1/1-2/1-2:1.0/host{bus}/target7:0:0/7:0:0:0",
            "sd": "11240000.mmc/mmc_host/mmc1/mmc1:0001",
            "ufs": "11270000.ufshci/host0/target0:0:0/0:0:0:0",
            "other": "fake/host0/target0:0:0/0:0:0:0",
        }[kind]
        base = self.p / f"sys/devices/platform/{path}/block/{name}"
        (base / "device").mkdir(parents=True)
        (base / "device/type").write_text(
            (stype if stype is not None else "SD" if kind == "sd" else "0") + "\n"
        )
        (base / "size").write_text("17688888\n")
        (self.p / "sys/block" / name).symlink_to(base)
        for i in range(part + 1):
            child = name + ((("p" if kind == "sd" else "") + str(i)) if i else "")
            x = base / child if i else base
            if i:
                x.mkdir()
                (x / "partition").write_text(str(i) + "\n")
            (x / "holders").mkdir()
            major = 179 if kind == "sd" else 8
            minor = bus * 16 + i
            no = f"{major}:{minor}"
            (x / "dev").write_text(no + "\n")
            (self.p / f"sys/dev/block/{no}").symlink_to(x)
            node = self.p / "dev/block" / child
            node.touch()
            with (self.p / "statmap").open("a") as f:
                print(node, format(major, "x") + ":" + format(minor, "x"), no, file=f)
        return x

    def run(self, want, action="open", success=False, **override):
        env = {
            "TEST_ROOT": str(self.p),
            "boot": "1",
            "format": "vfat",
            "opts": "ro,nodev,nosuid,noexec",
            "busy": "0",
            **override,
        }
        r = subprocess.run(
            [shell, str(self.p / "test"), self.k, action],
            env=env,
            text=True,
            capture_output=True,
            timeout=3,
        )
        assert (r.returncode == 0) == success and want in r.stdout and not r.stderr, (
            r,
            shell,
            r.stdout,
            r.stderr,
            self.calls(),
        )
        return r

    def calls(self):
        return (self.p / "calls").read_text()


def run(n):
    global total
    with tempfile.TemporaryDirectory(prefix="p1-") as d:
        s = FS(Path(d), "sd" if n.startswith("sd") else "usb")
        f = s.disk
        if n in ("sd-vfat", "sd-noexec", "sd-native-ro", "sd-confirm", "sd-other-mount"):
            f("sd", "mmcblk0")
            node = s.p / "dev/block/mmcblk0p1"
            if n == "sd-other-mount":
                node = s.p / "dev/block/mmcblk1p1"
            opts = {"sd-noexec": "rw,nosuid,nodev", "sd-native-ro": "ro,nosuid,nodev,noexec"}.get(
                n, "rw,nosuid,nodev,noexec"
            )
            target = s.p / "mountinfo"
            target.write_text(
                f"40 1 179:1 / {s.t} {opts},noatime shared:3 - vfat {node} rw,fmask=0077,dmask=0077\n"
            )
            if n == "sd-vfat":
                s.run("read/write", success=True)
            elif n == "sd-native-ro":
                s.run("read-only", success=True)
            elif n == "sd-noexec":
                s.run("Check SD mount options")
            elif n == "sd-other-mount":
                s.run("Eject previous")
            elif n == "sd-confirm":
                s.run("Still mounted", "confirm")
                target.write_text("")
                s.run("mount is clear", "confirm", True)
            assert not s.calls()
        elif n == "sd-no-rw-fallback":
            f("sd", "mmcblk0")
            s.run("Cannot mount")
            assert "mount -t vfat " not in s.calls() and "mount -t exfat " in s.calls()
        elif n == "usb-exfat":
            f("ufs", "sda")
            f("usb", "sdh", 1, 7)
            s.run("exfat", success=True, format="exfat")
            s.run("Busy", "eject", busy="1")
            s.run("unmounted", "eject", True)
            assert (
                "sdh1 " in s.calls() and "sda" not in s.calls() and s.calls().count("mount -t") == 2
            )
        elif n == "usb-empty":
            s.run("No USB")
        elif n == "usb-ufs":
            f("ufs", "sda")
            s.run("No USB")
        elif n == "sd-mmc":
            f("sd", "mmcblk1", stype="MMC")
            s.run("No physical")
        elif n == "usb-notusb":
            f("other", "sdd")
            s.run("No USB")
        elif n == "usb-optical":
            f("usb", "sda", stype="5")
            s.run("No USB")
        elif n == "usb-host":
            (s.p / "sys/class/usb_role/port").mkdir(parents=True)
            (s.p / "sys/class/usb_role/port/role").write_text("device\n")
            s.run("inactive")
        elif n == "sd-empty":
            s.run("No physical")
        elif n == "sd-exfat":
            f("sd", "mmcblk1", 0)
            s.run("exfat", success=True, format="exfat")
            assert "mmcblk1 " in s.calls()
        elif n == "usb-nopart":
            f("usb", "sdi", 0)
            s.run("vfat", success=True)
            assert "sdi " in s.calls()
        elif n == "usb-multi":
            f("usb", "sda", 2)
            s.run("single-partition")
        elif n == "usb-many":
            f("usb", "sdg")
            f("usb", "sdh", bus=1)
            s.run("one drive")
        elif n == "sd-wrongnum":
            f("sd", "mmcblk0")
            (s.p / "statmap").write_text("")
            s.run("changed")
        elif n == "usb-removal":
            f("usb", "sdg")
            (s.p / "sys/dev/block/8:1").unlink()
            s.run("changed")
        elif n == "usb-destination":
            s.t.symlink_to(s.p / "sys")
            s.run("Unsafe")
        elif n == "usb-foreign":
            (s.p / "mountinfo").write_text(f"3 1 8:3 / {s.t} rw - f2fs /dev/block/sda3 rw\n")
            s.run("Unrecognised", "eject")
        elif n == "sd-already":
            f("sd", "mmcblk0")
            (s.p / "mountinfo").write_text(
                "3 1 179:1 / /mnt/else rw - vfat /dev/block/mmcblk0p1 rw\n"
            )
            s.run("elsewhere")
        elif n == "sd-inuse":
            x = f("sd", "mmcblk0")
            (x / "holders/dm-0").touch()
            s.run("in use")
        elif n == "sd-wrongfs":
            f("sd", "mmcblk0")
            s.run("Cannot mount", format="ntfs")
            assert s.calls().count("mount -t") == 1
        elif n == "usb-opts":
            f("usb", "sda")
            s.run("verification failed", opts="rw,nosuid,nodev,noexec")
            assert "umount " in s.calls()
        elif n == "usb-badcmd":
            s.run("Unknown request", "/dev/block/sda")
        elif n == "usb-android":
            s.run("Only for RMX", boot="")
        elif n == "usb-no-fs":
            f("usb", "sde")
            (s.p / "fs").write_text("nodev\tproc\n")
            s.run("Cannot mount")
        elif n == "sd-no-eject":
            s.run("Nothing mounted", "eject")
        elif n == "usb-zero":
            x = f("usb", "sdf", 0)
            (x / "size").write_text("0\n")
            s.run("No USB")
        if n not in (
            "sd-no-rw-fallback",
            "usb-opts",
            "sd-wrongfs",
            "sd-exfat",
            "usb-nopart",
            "usb-exfat",
            "sd-vfat",
        ):
            assert not s.calls(), (s.calls(), n)
        for line in s.calls().splitlines():
            if line.startswith("mount "):
                assert " -o ro,nosuid,nodev,noexec " in line
        total += 1


cases = "sd-vfat sd-native-ro sd-other-mount sd-noexec sd-confirm sd-no-rw-fallback usb-exfat usb-empty usb-ufs sd-mmc usb-notusb usb-optical usb-host sd-empty sd-exfat usb-nopart usb-multi usb-many sd-wrongnum usb-removal usb-destination usb-foreign sd-already sd-inuse sd-wrongfs usb-opts usb-badcmd usb-android usb-no-fs sd-no-eject usb-zero".split()
total = 0
for shell in ("/bin/dash", "/bin/bash"):
    for c in cases:
        run(c)
print(
    "Passed",
    total,
    "runs for",
    len(cases),
    "simulated media scenarios across dash and bash. No hardware or real mounts.",
)
