"""Check ARM64 dependencies with readelf. Never run Android executables."""

from pathlib import Path
import re
import tempfile
from p1image import EXEPATH, need
import os, subprocess, shutil

ENV = dict(os.environ, LC_ALL="C")


def regular(p):
    return p.is_file() and p.resolve() == p


def metadata(exe, p):
    need(
        regular(p) and 52 < p.stat().st_size <= 64 * 1024 * 1024,
        "Missing or unexpected file " + p.name,
    )
    with p.open("rb") as f:
        hdr = f.read(64)
    need(
        hdr[:6] == b"\x7fELF\x02\x01" and hdr[18:20] == b"\xb7\x00",
        "Expected an ARM64 ELF file for " + p.name,
    )
    r = subprocess.run(
        [exe, "-W", "-d", "--dyn-syms", "-l", str(p)],
        env=ENV,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=30,
    )
    need(r.returncode == 0, "readelf error on " + p.name)
    s = r.stdout.decode("ascii", "replace")
    needed = tuple(dict.fromkeys(re.findall(r"\(NEEDED\).*?\[([A-Za-z0-9.+_@-]+)\]", s)))
    soname = re.findall(r"\(SONAME\).*?\[([A-Za-z0-9.+_@-]+)\]", s)
    linker = re.findall(r"interpreter: ([A-Za-z0-9_./+-]+)\]", s)
    exp, imp = set(), set()
    for l in s.splitlines():
        m = re.search(r"\b(GLOBAL|WEAK)\s+(?:DEFAULT|PROTECTED)\s+(\S+)\s+(\S+)", l)
        if not m:
            continue
        name = m[3]
        if m[2] == "UND":
            if m[1] == "GLOBAL":
                imp.add(name)
        else:
            exp.add(name.replace("@@", "@"))
            if "@@" in name:
                exp.add(name.split("@@")[0])
    return needed, soname, linker, exp, imp


KEY = "android.hardware.security.keymint@3.0-service.trustonic_norkp"
GATE = "android.hardware.gatekeeper-service.trustonic"
SM = "system/bin/servicemanager"
LIB = "system/lib64/"
BIN = "system/bin/"
KSXML = "system/etc/vintf/manifest/android.system.keystore2-service.xml"
AUTH = LIB + "p1auth/"
EXES = {
    EXEPATH,
    SM,
    BIN + "keystore2",
    BIN + "fscryptpolicyget",
    BIN + "vold_prepare_subdirs",
    BIN + "keystore_auth",
}
CONTEXTS = {
    "system/etc/selinux/plat_service_contexts",
    "system/etc/selinux/plat_keystore2_key_contexts",
}

EXES.update(
    {
        BIN + "logd",
        BIN + "logcat",
        BIN + "sh",
        BIN + "awk",
        BIN + "toybox",
        BIN + "fastbootd",
        BIN + "reboot",
        BIN + "init",
    }
)


def check_elf(files, log, workdir):
    exe = shutil.which("readelf")
    need(exe, "Install binutils for readelf")
    md = {}
    with tempfile.TemporaryDirectory(prefix="elf-", dir=workdir) as td:

        def info(n):
            if n not in md:
                p = Path(td) / ("object-" + str(len(md)))
                p.write_bytes(files[n])
                md[n] = metadata(exe, p)
                need(
                    md[n][2] == (["/system/bin/linker64"] if n.startswith(BIN) else []),
                    "Unexpected interpreter " + n,
                )
                need(not md[n][1] or md[n][1] == [Path(n).name], "Unexpected SONAME " + n)
            return md[n]

        for k in sorted(EXES | {BIN + KEY, BIN + GATE, BIN + "mcDriverDaemon"}):
            if k not in files:
                need(k in (BIN + "keystore_auth", BIN + "vold_prepare_subdirs"), "Missing " + k)
                continue
            private = k in (BIN + KEY, BIN + GATE)
            todo = [k]
            seen = set()
            exports = set()
            imports = set()
            while todo:
                n = todo.pop()
                if n in seen:
                    continue
                seen.add(n)
                deps, _, _, ex, im = info(n)
                exports.update(ex)
                imports.update(im)
                for dep in deps:
                    m = AUTH + dep if private and AUTH + dep in files else LIB + dep
                    need(m in files, "Missing " + dep + " for " + n)
                    todo.append(m)
            if private:
                need(
                    AUTH + "libc++.so" in seen and LIB + "libc++.so" not in seen,
                    "Private runtime missing",
                )
            unresolved = sorted(imports - exports)
            need(not unresolved, "Unresolved in " + k + " " + str(unresolved[:4])[:250])
            log(
                "ELF check  "
                + Path(k).name
                + "  "
                + str(len(seen))
                + " objects, all dependency names and strong imports found"
            )
        log("Distinct ARM64 files examined  " + str(len(md)))
    log(
        "Static symbol checks cannot prove Android loader, HAL registration or credential compatibility."
    )
