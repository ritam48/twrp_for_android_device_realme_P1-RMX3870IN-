#!/usr/bin/env python3
"""Source-only checks and isolated simulations. Works outside a synced Android tree."""
import ast
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as xml

import build
from inputs import ROOT, EXE, TAR, STOCK_MANIFEST, hashes, layout, need, read_local, sha
import status


def check_sources():
    for entry in (ROOT / "tools", ROOT / "tests"):
        for f in entry.glob("*.py"):
            ast.parse(f.read_text(), filename=str(f))
    for name, h in build.DEVICE_FILES.items():
        need(sha(read_local(ROOT, name)) == h, "Review changed device input " + name)
    need(
        len(build.BEFORE) == 13
        and len(build.OUTPUT) == 7
        and set(build.OUTPUT) <= set(build.BEFORE),
        "Incomplete source baseline",
    )
    need(sha(build.PATCH) == build.PATCH_HASH, "Changed integration patch")
    need({n: sha(b) for n, b in build.SCHEMAS.items()} == build.SCHEMA_HASH, "Changed AIDL")
    for name, expected in [
        ("recovery-vold.patch", set(build.OUTPUT)),
        ("link.patch", {build.MAIN_MK, build.LIBTAR_MK}),
    ]:
        with tempfile.TemporaryDirectory() as wd:
            result = subprocess.check_output(
                ["git", "apply", "--numstat", str(ROOT / "patches" / name)], cwd=wd, text=True
            )
            need(
                {r.split("\t", 2)[2] for r in result.splitlines()} == expected,
                "Unexpected patch targets " + name,
            )
    need(
        build.LINK_PATCH.count(b"+" + b"LOCAL_SHARED_LIBRARIES += " + build.KM.encode()) == 2,
        "Both link targets require KeyMint",
    )
    stock = hashes(STOCK_MANIFEST)
    need(
        len(stock) == 327 and sum(n.endswith(".ko") for n in stock) == 227,
        "Stock inventory changed",
    )
    entries = layout()
    need(
        entries[EXE].digest == status.RECOVERY
        and entries[TAR].digest in (ROOT / "tools/status.py").read_text(),
        "Wrong ARM64 reference",
    )
    for e in entries.values():
        if e.kind == "tree":
            need(sha(read_local(ROOT, e.source)) == e.digest, "Unexpected overlay " + e.source)
        if e.kind == "stock" and "prebuilt/recovery/" + e.source in stock:
            need(stock["prebuilt/recovery/" + e.source] == e.digest, "Firmware map " + e.name)
    for n in ("p1-media", "p1-mc-start.sh", "p1-vintf-check.sh"):
        f = ROOT / "prebuilt/recovery/system/bin" / n
        for shell in ("bash", "dash"):
            subprocess.run([shell, "-n", str(f)], check=True)
    for f in (ROOT / "overlay", ROOT / "prebuilt/recovery/system"):
        for doc in f.rglob("*.xml"):
            xml.parse(doc)
    print("Verified build metadata, two patches, AIDL, ramdisk inventory, XML and shell syntax.")


def check_ui():
    theme = xml.parse(ROOT / "overlay/twres/portrait.xml")
    pages = "mount p1gkconsent p1prepare p1media p1sd p1usb p1eject backup restore install filemanagerlist"
    for n in pages.split():
        need(len(theme.findall(f'.//page[@name="{n}"]')) == 1, "Theme page " + n)

    main = theme.find('.//page[@name="main2"]')
    need(main is not None, "Missing main menu")
    credits = [
        node
        for node in main.findall("text")
        if node.findtext("text") == "realme P1 5G  |  Author @ritam48"
    ]
    need(len(credits) == 1 and credits[0].find("condition") is None, "Main screen author credit")
    need(
        credits[0].find('placement[@x="%center_x%"][@y="%row1a_y%"][@placement="5"]') is not None,
        "Credit position",
    )
    need(len(main.findall("button")) == 8, "Main screen button count")

    def targets(page):
        return [v.text for v in theme.findall(f'.//page[@name="{page}"]//action[@function="page"]')]

    need(
        "p1gkconsent" in targets("mount") and "p1prepare" not in targets("mount"),
        "Missing confirmation page before storage setup",
    )
    need({"mount", "p1prepare"} <= set(targets("p1gkconsent")), "Missing cancel or continue")
    need(len(theme.findall('.//action[@function="p1prepare"]')) == 1, "Invalid number of workers")
    need(
        len(theme.findall('.//page[@name="select_storage"]//listtype[@name="storage"]')) == 1,
        "Storage selection missing",
    )
    rows = [
        l.split()
        for l in (ROOT / "recovery.fstab").read_text().splitlines()
        if l.startswith("/dev/block/mmc")
    ]
    need(
        len(rows) == 1 and rows[0][:3] == ["/dev/block/mmcblk0p1", "/external_sd", "vfat"],
        "Unexpected SD mapping",
    )
    need(
        set(rows[0][3].split(",")) == {"nosuid", "nodev", "noexec", "noatime", "umask=0077"},
        "Invalid SD flags",
    )
    need(
        {"storage", "removable", "canbewiped=0", "wipeingui=0", "ignoreblkid", "backup=0"}
        <= set(rows[0][4].split(",")),
        "Invalid storage flags",
    )
    init = (ROOT / "prebuilt/recovery/init.recovery.mt6877.rc").read_text()
    guard = (ROOT / "prebuilt/recovery/system/bin/p1-vintf-check.sh").read_text()
    need(
        "    install_keyring\n" in init and "on property:twrp.p1.step=owner_failed" in init,
        "Incomplete init actions",
    )
    digest = status.EXPECTED["ro.boot.vbmeta.digest"]
    need(digest in guard and digest.encode() in build.PATCH, "Missing firmware guard")
    print("Verified consent, storage actions, slot A reference and microSD flags.")


def check_public():
    hashes_stock = hashes(STOCK_MANIFEST)
    # Only examine files tracked in this repository. Ignore local, extracted inputs.
    if not (ROOT / ".git").exists():
        return
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    for name in filter(None, paths):
        need(name not in hashes_stock, "Tracked stock input " + name)
        data = read_local(ROOT, name, 2 * 1024 * 1024)
        need(
            b"\0" not in data and not data.startswith((b"PK\x03\x04", b"\x7fELF", b"VNDRBOOT")),
            "Unexpected binary in Git " + name,
        )
        need(
            not re.search(rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----", data),
            "Private key detected " + name,
        )
        data.decode("utf-8")
    print("Tracked paths passed stock and binary file checks.")


def main():
    need(__debug__, "Run without Python optimization")
    check_sources()
    check_ui()
    check_public()
    for script in (
        "test_inputs",
        "test_status",
        "test_mounts",
        "test_media",
        "test_otg",
        "test_check_p1",
        "test_release",
    ):
        subprocess.run([sys.executable, "-B", str(ROOT / "tests" / (script + ".py"))], check=True)
    print("PASS  source checks and host simulations. ARM64 build and hardware were not exercised.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit("STOP  " + str(error))
