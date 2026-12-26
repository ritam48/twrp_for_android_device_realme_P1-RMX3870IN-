#!/usr/bin/env python3
"""PC-only TWRP recovery builder for the Realme P1, Android 15.
Run with --build and no other build in progress. Uses the existing Linux
checkout and Android host compiler. Sources are backed up and temporarily
patched, then restored. Android build outputs are updated. No network
download, phone connection, credential collection, image writing or flashing.
No hardware test is implied.

The recovery diff derives from TeamWin's GPLv3+ work. The vold
change follows its Apache 2.0 license. Changes concern the menu, owner-only
authentication and error handling. Gatekeeper uses the v1 public interface
as specified in AOSP hardware/interfaces/gatekeeper/aidl. This script calls
the local NDK code generator. It does not implement an authenticator.
"""
import argparse, fcntl, hashlib, os, re, signal, stat, subprocess, sys, tempfile
from pathlib import Path
from inputs import ROOT, hashes, verify_extracted

DEFAULT = ROOT.parents[2]
DEVICE = Path("device/realme/RE5C86L1")
PRODUCT = "out/target/product/RE5C86L1"
BIN = PRODUCT + "/recovery/root/system/bin/recovery"
BUILD = """export OUT_DIR=out
export ALLOW_MISSING_DEPENDENCIES=true
source build/envsetup.sh || exit 1
lunch twrp_RE5C86L1-eng || exit 2
[[ "$TARGET_PRODUCT" == twrp_RE5C86L1 ]] || exit 3
m -j2 recovery || exit 4
"""

BEFORE = hashes(ROOT / "config/before.sha256")
OUTPUT = hashes(ROOT / "config/output.sha256")
DEVICE_FILES = hashes(ROOT / "config/device.sha256")
PATCH = (ROOT / "patches/recovery-vold.patch").read_bytes()
LINK_PATCH = (ROOT / "patches/link.patch").read_bytes()
PATCH_HASH = "6785f83b18868418571faf68c1a96595112fd3720ffd437060994a7ad09331bb"
SCHEMA_HASH = {
    "GatekeeperVerifyResponse.aidl": "508b80451a27fd96b7ccba997e120f8b880ddf9b15dd69a848ecf8ad788ba612",
    "IGatekeeper.aidl": "509502ebfc841d3a5feeb08d6abdfbd3d0d415119470bb0155331c7adafd5a2c",
}
SCHEMAS = {
    name: (ROOT / "interfaces/android/hardware/gatekeeper" / name).read_bytes()
    for name in SCHEMA_HASH
}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(p, limit=4 * 1024 * 1024):
    check(
        p.resolve() == p and p.is_file() and p.stat().st_size <= limit,
        "Unexpected, symlinked or missing file " + str(p),
    )
    return p.read_bytes()


def swap(p, old, new):
    check(
        read(p) == old and p.stat().st_nlink == 1, "Source changed, refusing to replace " + str(p)
    )
    mode = stat.S_IMODE(p.stat().st_mode)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=p.parent, prefix=".p1-build-", delete=False) as f:
            tmp = Path(f.name)
            f.write(new)
        tmp.chmod(mode)
        check(read(p) == old and p.stat().st_nlink == 1, "Concurrent change to " + str(p))
        os.replace(tmp, p)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def apply_exact(patch, originals):
    # Only the device-specific unified diffs, applied in memory with zero offsets.
    lines = patch.splitlines(keepends=True)
    results = {}
    i = 0
    while i < len(lines):
        check(lines[i].startswith(b"--- a/") and i + 1 < len(lines), "Invalid diff header")
        name = lines[i][6:].rstrip(b"\n").decode("ascii")
        check(
            name in originals and name in OUTPUT and name not in results, "Unexpected diff target"
        )
        check(lines[i + 1] == b"+++ b/" + name.encode("ascii") + b"\n", "Unpaired diff target")
        i += 2
        src = originals[name].splitlines(keepends=True)
        x = 0
        out = []
        while i < len(lines) and lines[i].startswith(b"@@ "):
            h = re.fullmatch(rb"@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n", lines[i])
            check(h, "Invalid diff hunk")
            old, n, new, k = map(int, h.groups())
            check(x <= old - 1 <= len(src), "Invalid source line")
            out.extend(src[x : old - 1])
            check(len(out) == new - 1, "Invalid destination line")
            x = old - 1
            i += 1
            remaining = n
            emit = k
            while remaining or emit:
                check(i < len(lines), "Incomplete diff")
                kind, payload = lines[i][:1], lines[i][1:]
                i += 1
                check(kind in (b" ", b"+", b"-"), "Invalid diff line")
                if kind != b"+":
                    check(
                        remaining > 0 and x < len(src) and src[x] == payload,
                        "Source changed in " + name,
                    )
                    remaining -= 1
                    x += 1
                if kind != b"-":
                    check(emit > 0, "Invalid replacement length")
                    emit -= 1
                    out.append(payload)
        out.extend(src[x:])
        results[name] = b"".join(out)
    check(
        {n: sha(b) for n, b in results.items()} == OUTPUT,
        "Patched copies failed SHA-256 validation",
    )
    return results


# libvold is linked statically into both products. The NDK Gatekeeper
# parcelable now makes both of them direct users of the platform KeyMint ABI.
KM = "android.hardware.security.keymint-V1-ndk_platform"
LIBTAR_MK = "bootable/recovery/libtar/Android.mk"
MAIN_MK = "bootable/recovery/Android.mk"
LINK_RULES = (
    (MAIN_MK, "recovery", "BUILD_EXECUTABLE"),
    (LIBTAR_MK, "libtar", "BUILD_SHARED_LIBRARY"),
)
SYM = (
    b"_ZN4aidl7android8hardware8security7keymint17HardwareAuthToken14readFromParcelEPK7AParcel",
    b"_ZNK4aidl7android8hardware8security7keymint17HardwareAuthToken13writeToParcelEP7AParcel",
)


def add_keymint(data, module, rule):
    # Operate inside the one shared libtar / recovery module and keep the
    # static libtar and other unrelated modules byte for byte unchanged.
    lines = data.splitlines(True)
    names = [
        i
        for i, t in enumerate(lines)
        if re.fullmatch(rb"LOCAL_MODULE\s*:?=\s*" + module.encode() + rb"\s*", t.strip())
    ]
    check(len(names) == 1, "Expected exactly one " + module + " module in Android.mk.")
    start = names[0]
    stop = next(
        (
            i
            for i in range(start + 1, len(lines))
            if re.match(rb"^\s*include\s+\$\(CLEAR_VARS\)", lines[i])
        ),
        len(lines),
    )
    end = [
        i for i in range(start, stop) if lines[i].strip() == b"include $(" + rule.encode() + b")"
    ]
    check(len(end) == 1, "Unknown build rule for " + module)
    end = end[0]
    body = b"".join(lines[start:end])
    check(
        b"libvold" in body
        and b"LOCAL_SHARED_LIBRARIES" in body
        and b"android.system.keystore2-V1-ndk_platform" in body,
        "Unexpected library list for " + module,
    )
    if re.search(rb"(?<![\w.-])" + re.escape(KM.encode()) + rb"(?![\w.-])", body):
        return data
    check(lines[end - 1].strip()[-1:] != b"\\", "Incomplete make variable assignment in " + module)
    lines.insert(end, b"LOCAL_SHARED_LIBRARIES += " + KM.encode() + b"\n")
    return b"".join(lines)


def link_diffs(before, after):
    import difflib

    result = b""
    for name, module, rule in LINK_RULES:
        if name in after:
            result += b"".join(
                difflib.diff_bytes(
                    difflib.unified_diff,
                    before[name].splitlines(True),
                    after[name].splitlines(True),
                    b"a/" + name.encode(),
                    b"b/" + name.encode(),
                    n=2,
                )
            )
    return result


def valid_arm(data):
    return data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\0"


def linked_to_keymint(data):
    return (
        valid_arm(data)
        and (KM + ".so").encode() + b"\0" in data
        and all(x + b"\0" in data for x in SYM)
    )


def find_tar(src, log):
    paths = [
        "system/lib64/libtar.so",
        "obj/SHARED_LIBRARIES/libtar_intermediates/libtar.so",
        "recovery/root/system/lib64/libtar.so",
    ]
    for n in paths:
        f = src / PRODUCT / n
        if not f.is_file() or f.resolve() != f or f.stat().st_size > 8388608:
            continue
        b = read(f, 8388608)
        if (
            linked_to_keymint(b)
            and b"P1 owner: verifying_aidl" in b
            and b"P1 owner: authorization_accepted" in b
            and b"P1 owner: gatekeeper_timeout" in b
        ):
            log("ARM64 " + n + "  " + sha(b))
            return b
    raise ValueError(
        "No fresh installed ARM64 libtar.so with the expected KeyMint API. Keep the previous recovery."
    )


def source_changes(src):
    check(sha(PATCH) == PATCH_HASH, "Patch changed.")
    old = {}
    for n, h in BEFORE.items():
        data = read(src / n)
        check(sha(data) == h, "Different source revision in " + n + ". No edits.")
        if n in OUTPUT:
            old[n] = data
    after = apply_exact(PATCH, old)
    return old, after


def prepare(src):
    old, after = source_changes(src)
    check(
        (src / DEVICE).resolve() == ROOT,
        "Install this repository at device/realme/RE5C86L1 under the selected checkout.",
    )
    for n, h in DEVICE_FILES.items():
        check(sha(read(ROOT / n)) == h, "Different device configuration in " + n)
    for n, h in SCHEMA_HASH.items():
        check(sha(SCHEMAS[n]) == h, "Different AIDL declaration in " + n)
    for n, module, rule in LINK_RULES:
        data = read(src / n)
        new = add_keymint(data, module, rule)
        if new != data:
            old[n] = data
            after[n] = new
    check(
        link_diffs(old, after) == LINK_PATCH,
        "Link patch mismatch. Inspect recovery and libtar makefiles.",
    )
    return old, after


def tool(src, work, log):
    host = src / "out/host/linux-x86"
    candidates = [host / "bin/aidl", src / "prebuilts/build-tools/linux-x86/bin/aidl"]

    def ready():
        return next((x for x in candidates if x.is_file() and os.access(x, os.X_OK)), None)

    if not ready():
        log("Building the checkout AIDL host tool.")
        with (work / "aidl.log").open("w") as f:
            p = subprocess.run(
                ["bash", "-c", BUILD.replace("m -j2 recovery", "m -j2 aidl")],
                cwd=src,
                stdout=f,
                stderr=subprocess.STDOUT,
            )
        if p.returncode:
            diagnostics(work / "aidl.log", log)
            raise ValueError("Host AIDL tool build failed")
    exe = ready()
    check(exe, "No AIDL compiler under out/host or prebuilts/build-tools.")
    return exe


def generate(src, work, log):
    exe = tool(src, work, log)
    base = work / "api"
    dest = base / "android/hardware/gatekeeper"
    dest.mkdir(parents=True)
    for n, b in SCHEMAS.items():
        check(sha(b) == SCHEMA_HASH[n], "Interface declaration changed")
        (dest / n).write_bytes(b)
    roots = [base]
    for component, file in [("keymint", "HardwareAuthToken"), ("secureclock", "Timestamp")]:
        root = src / "hardware/interfaces/security" / component / "aidl"
        api = root / "aidl_api" / ("android.hardware.security." + component)
        candidates = [api / "1", root, api / "current"]
        for loc in candidates:
            if (loc / "android/hardware/security" / component / (file + ".aidl")).is_file():
                roots.append(loc)
                break
        else:
            raise ValueError(
                "Android AIDL import unavailable for "
                + component
                + ". Check hardware/interfaces/security in this repo."
            )
    # Generate only a client for the verify method. Use the checkout KeyMint and
    # secure clock declarations. Do not load the vendor C++ runtime into recovery.
    out = work / "generated"
    out.mkdir()
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = str(src / "out/host/linux-x86/lib64") + (
        ":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else ""
    )
    for name in SCHEMAS:
        command = (
            [
                str(exe),
                "--lang=ndk",
                "--structured",
                "--stability=vintf",
                "-o",
                str(out),
                "-h",
                str(out),
            ]
            + ["-I" + str(q) for q in roots]
            + [str(dest / name)]
        )
        p = subprocess.run(
            command,
            cwd=src,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=90,
        )
        if p.returncode:
            log("AIDL error on " + name + "  " + p.stdout.strip()[:680])
            raise ValueError("AIDL generation failed. No checkout edits.")
    files = {}
    for f in sorted(out.rglob("*")):
        if f.suffix not in (".cpp", ".h"):
            continue
        dst = f.name if f.suffix == ".h" else f.stem + ".inc"
        check(dst not in files, "Duplicate AIDL file")
        b = read(f)
        # Generated includes between these two types must be relative in the
        # existing vold translation unit. All platform imports remain untouched.
        b = re.sub(
            rb'#include\s*[<"](?:aidl/)?android/hardware/gatekeeper/([A-Za-z0-9_]+\.h)[>"]',
            rb'#include "\1"',
            b,
        )
        files[dst] = b
    check(
        {
            "IGatekeeper.h",
            "IGatekeeper.inc",
            "GatekeeperVerifyResponse.h",
            "GatekeeperVerifyResponse.inc",
        }
        <= set(files),
        "AIDL compiler did not generate the expected C++ interface.",
    )
    generated = b"\n".join(files.values())
    check(
        b"Gatekeeper::verify(" in generated
        and b"IGatekeeper::fromBinder" in generated
        and b"GatekeeperVerifyResponse::readFromParcel" in generated,
        "NDK verification code missing.",
    )
    check(
        not any(x in generated for x in [b"deleteUser(", b"deleteAllUsers(", b"::enroll("]),
        "Unexpected administrative method in generated code.",
    )
    check(
        b"AParcel_markSensitive" in generated and b"FLAG_CLEAR_BUF" in generated,
        "Compiler did not emit sensitive-data handling. No checkout edits.",
    )
    check(
        re.search(rb"FIRST_CALL_TRANSACTION\s*\+\s*3\b", generated) is not None,
        "Unexpected Gatekeeper ABI identifier.",
    )
    files["P1Client.inc"] = b'#include "GatekeeperVerifyResponse.inc"\n#include "IGatekeeper.inc"\n'
    log("Verified generated Gatekeeper v1 client. Verification only.")
    return files


def diagnostics(path, log):
    if not path.is_file():
        return
    hits = 0
    with path.open(errors="replace") as f:
        for line in f:
            row = re.sub(r"\x1b\[[;0-9]*m", "", line).strip()
            if re.match(
                r"^(?:(?:system/|bootable/recovery/|out/|bionic/|hardware/|frameworks/|external/|prebuilts/)[^ ]+:.*(?:error:|fatal:|note:)|(?:clang\+\+|ld\.lld|ninja|error):|FAILED: )",
                row,
            ):
                log("Build issue  " + row[:320])
                hits += 1
                if hits >= 14:
                    break


def validate_target(b):
    check(
        len(b) > 1000000 and b[:6] == b"\x7fELF\x02\x01" and b[18:20] == b"\xb7\0",
        "Expected an ARM64 executable.",
    )
    for tag in (
        b"P1 menu: storage deferred until requested",
        b"P1 menu: owner prompt available",
        b"P1-T4 touch wake complete",
        b"P1: no mapped Data block device",
        b"P1: Data mount differs from the mapped block device",
        b"--p1-check-services",
        b"No free loop device.",
        b"owner_open",
        b"owner_unverified",
        b"p1confirmnone",
        b"P1 owner: verifying_aidl",
        b"P1 owner: authorization_accepted",
        b"P1 owner: gatekeeper_timeout",
        b"P1 owner: no_lock_layout",
        b"android.hardware.gatekeeper.IGatekeeper/default",
        b"android.security.authorization",
    ):
        check(tag in b, "Stale or incomplete binary. Missing " + tag.decode())
    check(b"P1-T5 no supported credential prompt available" not in b, "Old owner check remains.")


def compile_owner(src, work, old, new, generated, log):
    p = src / BIN
    check(p.resolve() == p and (src / "out").resolve() == src / "out", "Unexpected output symlink.")
    if p.is_file():
        (work / "recovery.before").write_bytes(read(p, 16777216))
    for n, data in old.items():
        dest = work / "backup" / n
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(data)
        check(read(dest) == data, "Local backup verification failed")
    gen = src / "system/vold/P1OwnerAidl"
    check(
        not gen.exists() and not gen.is_symlink(),
        "A P1OwnerAidl directory already exists. No files changed.",
    )
    gen.mkdir()
    try:
        for n, b in generated.items():
            with (gen / n).open("xb") as f:
                f.write(b)
        for n in new:
            swap(src / n, old[n], new[n])
        log("Building recovery and libtar for RE5C86L1 with two jobs. Leave this terminal open.")
        with (work / "build.log").open("wb") as f:
            proc = subprocess.run(
                ["bash", "-c", BUILD.replace("m -j2 recovery", "m -j2 recovery libtar")],
                cwd=src,
                stdout=f,
                stderr=subprocess.STDOUT,
            )
    finally:
        issues = []
        for n in reversed(list(new)):
            try:
                live = read(src / n)
                if live == new[n]:
                    swap(src / n, live, old[n])
                if read(src / n) != old[n]:
                    issues.append(n)
            except (OSError, ValueError):
                issues.append(n)
        for n, b in generated.items():
            f = gen / n
            try:
                if f.is_file() and read(f) == b:
                    f.unlink()
            except (OSError, ValueError):
                issues.append(n)
        try:
            gen.rmdir()
        except OSError:
            issues.append("system/vold/P1OwnerAidl")
        check(
            not issues,
            "Review saved backups in "
            + str(work / "backup")
            + ". Concurrent edits or restoration failure in "
            + ", ".join(issues),
        )
        log("Restored and verified original checkout sources.")
    if proc.returncode:
        diagnostics(work / "build.log", log)
        raise ValueError("Compilation failed. Inspect build.log in the private work folder.")
    target = read(p, 16777216)
    validate_target(target)
    check(
        linked_to_keymint(target),
        "ARM64 recovery lacks the direct KeyMint dependency or parcel symbols.",
    )
    (work / "recovery").write_bytes(target)
    log("ARM64 recovery  " + sha(target))
    libtar = find_tar(src, log)
    (work / "libtar.so").write_bytes(libtar)
    return target, libtar


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkout", type=Path, default=Path(DEFAULT))
    ap.add_argument(
        "--build",
        action="store_true",
        help="Build recovery temporarily. Default is a source check only.",
    )
    args = ap.parse_args()
    src = args.checkout.expanduser().resolve()
    check(
        src.is_dir() and (src / "build/envsetup.sh").is_file(),
        "No checkout found. Verify the tree location or use --checkout PATH.",
    )
    lines = []

    def log(x):
        print(x, flush=True)
        lines.append(x)

    if not args.build:
        prepare(src)
        print("Source revisions and exact patch verified in memory. No build started.")
        return
    verify_extracted()
    check(os.geteuid() != 0, "Use your usual account without sudo.")
    check(
        (src / "build/envsetup.sh").stat().st_size > 1024
        and (src / "vendor/twrp/config/common.mk").is_file(),
        "Full TWRP source checkout required.",
    )
    work = Path(tempfile.mkdtemp(prefix="p1-build-", dir=src.parent))
    print("PC work folder", work, flush=True)
    target = libtar = None
    generated = {}
    error = False

    def stop(sig, _):
        raise KeyboardInterrupt()

    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, stop)
    try:
        with (src / "build/envsetup.sh").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            before, after = prepare(src)
            log(
                "KeyMint dependencies checked for recovery and libtar. Verified "
                + str(len(OUTPUT))
                + " modified C++ files in memory."
            )
            (work / "changes.patch").write_bytes(PATCH)
            (work / "link.patch").write_bytes(link_diffs(before, after))
            generated = generate(src, work, log)
            target, libtar = compile_owner(src, work, before, after, generated, log)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt) as ex:
        error = True
        log("STOP  " + (str(ex) or "Interrupted"))
    report = (
        ("\n".join(lines) + "\n")
        .replace(str(src.parent), "[drive]")
        .replace(str(Path.home()), "[home]")
    )
    (work / "report.txt").write_text(report)
    if not error:
        print("Verified outputs in", work)
        print(
            "Use this directory as --artifacts for tools/repack.py. The two files alone are not installable."
        )
    return 1 if error else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as ex:
        sys.exit("STOP  " + str(ex))
