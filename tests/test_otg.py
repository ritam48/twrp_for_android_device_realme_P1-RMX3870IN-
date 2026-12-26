#!/usr/bin/env python3
"""Run the real USB controls against a disposable sysfs model, no phone or mounts."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
source = (root / "prebuilt/recovery/system/bin/p1-media").read_text()
theme = ET.parse(root / "overlay/twres/portrait.xml")
media = theme.find('.//page[@name="p1media"]')
assert media is not None
for command in ("enable", "disable"):
    cmd = "/system/bin/sh /system/bin/p1-media usb " + command
    matches = [
        b for b in media.findall("button") if b.findtext('actions/action[@function="cmd"]') == cmd
    ]
    assert len(matches) == 1
    b = matches[0]
    assert b.findtext("text") == command.title() + " OTG"
    assert b.find('conditions/condition[@var1="tw_busy"][@var2="0"]') is not None
    assert (
        b.find('conditions/condition[@var1="tw_simulate_actions"][@op="!="][@var2="1"]') is not None
    )
    assert b.findall("actions/action")[-1].text == "p1_otg_note=%property.twrp.p1.media%"
    assert sum(node.text == cmd for node in theme.iter("action")) == 1
assert not any("otg_switch" in p.read_text() for p in (root / "prebuilt/recovery").rglob("*.rc"))
assert source.count('> "$control"') == 1
assert not any(s in source for s in ['> "$role"', '> "$usbdir/otg_online"', "setenforce", "chmod "])
assert source.count("sys=/sys\n") == source.count("PATH=/system/bin\n") == 1
count = 0
for shell in ("dash", "bash"):
    with TemporaryDirectory() as temp:
        d = Path(temp).resolve()
        sys = d / "sys"
        bindir = d / "bin"
        bindir.mkdir()
        for n in ("cat", "readlink"):
            (bindir / n).symlink_to(shutil.which(n))
        for name, script in {
            "getprop": """case "$1" in
          ro.twrp.boot) echo "${BOOT:-1}";;
          ro.twrp.fastbootd) echo "${FAST:-0}";;
          ro.product.device) echo "${MODEL:-RE5C86L1}";;
          ro.boot.hardware) echo "${HW:-mt6877}";;
        esac""",
            "setprop": '''[ "$1" = twrp.p1.media ] || exit 1
        printf '%s' "$2" > "$NOTE"''',
        }.items():
            f = bindir / name
            f.write_text("#!/bin/sh\n" + script + "\n")
            f.chmod(0o700)
        usb = sys / "devices/virtual/oplus_chg/usb"
        usb.mkdir(parents=True)
        alias = sys / "class/oplus_chg/usb"
        alias.parent.mkdir(parents=True)
        alias.symlink_to(usb, target_is_directory=True)
        control = usb / "otg_switch"
        online = usb / "otg_online"
        role = sys / "class/usb_role/p1/role"
        role.parent.mkdir(parents=True)
        supply = sys / "class/power_supply/usb"
        supply.mkdir(parents=True)
        mounts = d / "mountinfo"
        mounts.write_text("8 1 8:1 / /external_sd rw - vfat /dev/block/mmcblk0p1 rw\n")
        dest = d / "usb-otg"
        note = d / "ui"
        f = d / "p1-media"
        original = (
            source.replace("sys=/sys\n", "sys=" + str(sys) + "\n")
            .replace("PATH=/system/bin", "PATH=" + str(bindir))
            .replace("info=/proc/self/mountinfo", "info=" + str(mounts))
            .replace("dest=/usb-otg", "dest=" + str(dest))
        )
        assert "sys=/sys" not in original and "/proc/self/mountinfo" not in original
        f.write_text(original)

        def run(action, message, new=None, kind="usb", **kw):
            global count
            note.unlink(missing_ok=True)
            before = control.read_bytes() if control.exists() else None
            env = {"NOTE": str(note), **kw}
            args = [shell, str(f), kind, action]
            result = subprocess.run(args, env=env, cwd=d, text=True, capture_output=True, timeout=4)
            assert result.returncode == (0 if new is not None else 1), (result, message)
            assert message in result.stdout, (result, message)
            if "Only for" not in message:
                assert note.read_text() == result.stdout.strip()
            after = control.read_bytes() if control.exists() else None
            assert after == ((str(new) + "\n").encode() if new is not None else before)
            count += 1

        role.write_text("none\n")
        online.write_text("0\n")
        control.write_text("0\n")
        for var in [{"BOOT": "0"}, {"FAST": "1"}, {"MODEL": "other"}, {"HW": "other"}]:
            run("enable", "Only for", **var)
        run("enable", "USB control only", kind="sd")
        run("enable", "OTG on", 1)
        run("enable", "OTG on", 1)
        run("disable", "OTG off", 0)
        for path in (supply / "online", supply / "present"):
            path.write_text("1\n")
            run("enable", "PC or charger")
            path.write_text("0\n")
        role.write_text("device\n")
        run("enable", "Unplug")
        role.write_text("unexpected\n")
        run("enable", "Unknown USB role")
        role.unlink()
        run("enable", "role unavailable")
        role.write_text("none\n")
        run("enable", "OTG on", 1)
        role.write_text("host\n")
        run("disable", "Unplug")
        role.write_text("none\n")
        online.write_text("1\n")
        run("disable", "Disconnect OTG adapter")
        online.unlink()
        run("disable", "status unavailable")
        online.write_text("0\n")
        for path in (dest, dest / "nested"):
            mounts.write_text(f"99 10 8:64 / {path} ro - vfat /dev/block/sdh1 ro\n")
            run("disable", "Unmount")
        mounts.unlink()
        run("disable", "Cannot check")
        mounts.write_text("1 1 0:1 / / rw - rootfs rootfs rw\n")
        run("disable", "OTG off", 0)
        control.write_text("unknown\n")
        run("enable", "Unknown OTG state")
        control.unlink()
        run("enable", "switch unavailable")
        bait = d / "other"
        bait.write_text("0\n")
        control.symlink_to(bait)
        run("enable", "switch unavailable")
        control.unlink()
        control.write_text("0\n")
        alias.unlink()
        fake = d / "other-device/usb"
        fake.mkdir(parents=True)
        (fake / "otg_switch").write_text("0\n")
        alias.symlink_to(fake)
        run("enable", "Unexpected OTG path")
        assert (fake / "otg_switch").read_text() == "0\n"
        alias.unlink()
        alias.symlink_to(usb)
        # A hardware readback may remain stale. Both a rejected write and a
        # failed readback must return an error, never report an enabled device.
        f.write_text(original.replace('printf \'%s\\n\' "$requested" > "$control"', "false"))
        run("enable", "write failed")
        f.write_text(original.replace('printf \'%s\\n\' "$requested" > "$control"', "true"))
        run("enable", "did not change")
print("Passed", count, "simulated OTG switch runs across dash and bash. No real hardware accessed.")
