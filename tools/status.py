#!/usr/bin/env python3
"""Read-only reference checks for one Realme P1. No write, root, reboot or flashing commands."""
import argparse, hashlib, os, re, subprocess, sys
from pathlib import Path

HASH = {
    "twrp-3.7.1_12-0-RMX3870IN-ritam48-vendor_boot.img": "dabc8813e5af5f27dd3f0b7d7278307c319764d2535bc2546d3084f25710dec1",
    "RESTORE-vendor_boot.img": "d8cae282d4425621f29b6d3c0d132db17d7bc675ad9e6f1f1e4a7349ef830c9d",
}
EXPECTED = {
    "sys.boot_completed": "1",
    "ro.product.vendor.device": "RE5C86L1",
    "ro.boot.hardware": "mt6877",
    "ro.build.version.release": "15",
    "ro.build.fingerprint": "realme/RMX3870IN/RE5C86L1:15/AP3A.240617.008/U.R4T2.20a2fcf_14a36:user/release-keys",
    "ro.boot.vbmeta.digest": "17488c7d8e736f9c361e80ca2bff2f0f7ed216d5906522122a24e36beb4d9e55",
    "ro.boot.slot_suffix": "_a",
}
KERNEL = "6.6.82-android15-8-o-g125f9846e4d8-4k"


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def files(base):
    for name, digest in HASH.items():
        f = base / name
        require(
            not f.is_symlink() and f.is_file() and f.stat().st_size == 67108864,
            "Missing or wrong size for " + name,
        )
        h = hashlib.sha256()
        with f.open("rb") as fd:
            for section in iter(lambda: fd.read(1048576), b""):
                h.update(section)
        require(h.hexdigest() == digest, "Different image " + name)
        print("OK  64 MiB SHA-256", name)


def cmd(args):
    try:
        r = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        raise ValueError(args[0] + " timed out. Check connection and mode.")
    require(
        r.returncode == 0, args[0] + " command failed. Check connection, mode and authorisation."
    )
    if args[0] == "fastboot" and "getvar" in args:
        return r.stdout + "\n" + r.stderr
    return r.stdout.strip()


def phone(tool, in_recovery=False):
    s = cmd([tool, "devices"])
    lines = [
        l.split()
        for l in s.splitlines()
        if l.strip() and not l.startswith("List of devices attached")
    ]
    require(len(lines) == 1 and len(lines[0]) >= 2, "Connect exactly one " + tool + " device.")
    serial, state = lines[0][:2]
    require(
        state
        in (
            ("device", "recovery")
            if in_recovery
            else (("device",) if tool == "adb" else ("fastboot",))
        ),
        "Wrong state. Check phone mode and USB authorisation.",
    )
    require(
        re.fullmatch(r"[A-Za-z0-9._-]+", serial) and not serial.startswith(("-", "emulator-")),
        "Use a USB connection.",
    )
    return [tool, "-s", serial]


def bootloader():
    prefix = phone("fastboot")
    for k, v in [
        ("is-userspace", "no"),
        ("unlocked", "yes"),
        ("current-slot", "a"),
        ("partition-size:vendor_boot_a", "0x4000000"),
    ]:
        result = cmd(prefix + ["getvar", k])
        values = re.findall(
            r"(?im)^\s*(?:\(bootloader\)\s*)?" + re.escape(k) + r":\s*(\S+)\s*$", result
        )
        require(len(values) == 1, "Cannot establish " + k)
        if k.startswith("partition-size:"):
            ok = re.fullmatch(r"0[xX][0-9a-fA-F]+", values[0]) and int(values[0], 16) == 67108864
        else:
            ok = values == [v]
        require(ok, "Unexpected " + k)
        print("OK ", k)
    print("Bootloader checks match. Live images and compatibility remain unverified.")


RECOVERY = "e85dbc7c856605b3977f10561427a0ecdecda12dec256c388f0015e3dbc4702c"
CARD = "/dev/block/mmcblk0p1"


def recovery_link():
    prefix = phone("adb", True) + ["shell"]

    def shell(*tokens):
        return cmd(prefix + list(tokens)).strip()

    return shell


def require_recovery(shell):
    require(
        shell("getprop", "ro.twrp.boot") == "1" and shell("getprop", "ro.twrp.fastbootd") == "0",
        "Expected TWRP main mode",
    )
    for k in ("ro.boot.hardware", "ro.boot.slot_suffix", "ro.boot.vbmeta.digest"):
        require(shell("getprop", k) == EXPECTED[k], "Unexpected " + k)
    require(
        shell("sha256sum", "/system/bin/p1-vintf-check.sh").split()
        == [
            "65c12ad16049781107bdf35e2ad1d4bf482ed46193258f6f251d20d3c6118adf",
            "/system/bin/p1-vintf-check.sh",
        ],
        "Different recovery guard",
    )
    require(shell("getprop", "ro.product.device") == "RE5C86L1", "Other device")
    require(
        shell("sha256sum", "/system/bin/p1-media").split()
        == [
            "9e70ab7c12a362cac0672742870d76560880ad72397975a814c370ad5b409c85",
            "/system/bin/p1-media",
        ],
        "Unexpected OTG controls",
    )
    require(shell("uname", "-r") == KERNEL, "Kernel differs from reference")
    require(
        shell("sha256sum", "/system/bin/recovery").split() == [RECOVERY, "/system/bin/recovery"],
        "Recovery executable differs",
    )
    require(
        shell("sha256sum", "/init.recovery.mt6877.rc").split()
        == [
            "82858c3f48e2e23c08999da4853e43290e73c8c01115de2c641b2a7bcec88b82",
            "/init.recovery.mt6877.rc",
        ],
        "Different recovery startup file",
    )
    require(
        shell("sha256sum", "/system/lib64/libtar.so").split()
        == [
            "2c53b74216363c1a941e1450210ed9cafdc922be4d89fdbf45351af89cc9f9d8",
            "/system/lib64/libtar.so",
        ],
        "Recovery libtar differs",
    )


# Collect only allowlisted event labels on-device. No filenames, IDs or credentials.
PHRASES = {
    "ring_created": "keyring created with id",
    "ring_preexisting": "keyring is already created",
    "ring_init_failed": "failed to create keyring",
    "ring_builtin_failed": "failed to install keyring",
    "ring_unavailable": "unable to find device keyring",
    "provision_failed": "failed to insert fscrypt-provisioning key",
    "provisioned": "added fscrypt-provisioning key for",
    "kernel_install_failure": "failed to install fscrypt key to",
    "filesystem_install": "installed fscrypt key with ref",
    "alternate_format_attempt": "trying with wrappedkey",
    "initialization_attempt": "attempting to initialize de keys",
    "systemwide_failed": "fscrypt_initialize_systemwide_keys returned fail",
    "systemwide_ready": "wrote per boot key reference to",
    "user0_failed": "fscrypt_init_user0 returned fail",
    "user0_preparation_failed": "failed to prepare user 0 storage",
    "owner_prompt": "p1 menu: owner prompt available",
    "export_rejected": "keystore2 keystore exportkey returned service specific error: -33",
    "operation_rejected": "keystore2 keystore createoperation returned service specific error: -33",
    "keystore_service_error": "returned service specific error:",
}
OWNER_EVENTS = {
    "record_read_failed": "p1 owner: record_read_failed",
    "invalid_record_size": "p1 owner: invalid_record_size",
    "gatekeeper_missing": "p1 owner: gatekeeper_missing",
    "authorization_missing": "p1 owner: authorization_missing",
    "verifying_aidl": "p1 owner: verifying_aidl",
    "gatekeeper_transport": "p1 owner: gatekeeper_transport",
    "gatekeeper_timeout": "p1 owner: gatekeeper_timeout",
    "gatekeeper_rejected": "p1 owner: gatekeeper_rejected",
    "invalid_response": "p1 owner: invalid_response",
    "authorization_failed": "p1 owner: authorization_failed",
    "authorization_accepted": "p1 owner: authorization_accepted",
    "keystore_missing": "p1 owner: keystore_missing",
    "key_entry_failed": "p1 owner: key_entry_failed",
    "security_level_missing": "p1 owner: security_level_missing",
    "operation_missing": "p1 owner: operation_missing",
    "invalid_result": "p1 owner: invalid_result",
    "no_lock_layout": "p1 owner: no_lock_layout",
    "type_unavailable": "p1 owner: type_unavailable",
    "unsupported_type": "p1 owner: unsupported_type",
    "service_key_missing": "key not found",
    "operation_start_failed": "begin operation failed",
    "operation_end_failed": "finish reponse failed",
    "owner_format_unknown": "unsupported synthetic password version",
    "owner_unlock_failed": "failed to unwrapsyntheticpasswordblob",
    "ce_request": "attempting to unlock user storage",
    "ce_failed": "fscrypt_unlock_user_key returned fail",
    "ce_prepare_failed": "failed to fscrypt_prepare_user_storage",
    "owner_unverified": "p1 menu: owner_unverified",
    "owner_open": "p1 menu: owner_open",
    "owner_failed": "p1 menu: owner_failed",
    "auth_data_unavailable": "failed to get_password_data",
    "gatekeeper_no_record": "no password handle supplied",
    "weaver_unavailable": "failed to get weaver service",
    "secdis_unavailable": "failed to get secdis data",
}


def owner_events(shell):
    code = "{s=tolower($0)\n"
    for label, literal in OWNER_EVENTS.items():
        code += 'if (index(s,"' + literal + '")) print "' + label + '"\n'
    code += "}"
    try:
        output = shell(
            "cat /tmp/recovery.log 2>/dev/null | /system/bin/awk '" + code + "' | tail -40"
        )
        tags = [l for l in output.splitlines() if l in OWNER_EVENTS]
        return "owner events  " + (" ".join(tags) if tags else "no recognized lines")
    except ValueError:
        return "owner events  unavailable"


def fixed_events(shell):
    awk = """{s=tolower($0)\ngsub(/[[:space:]]+/," ",s)\n"""
    for k, phrase in PHRASES.items():
        awk += 'if (index(s,"' + phrase + '")) print "' + k + '"\n'
    awk += "}"
    result = []
    for name, device in [
        ("recovery", "cat /tmp/recovery.log"),
        ("kernel", "dmesg"),
        ("logcat", "logcat -b all -d -v brief"),
    ]:
        try:
            response = shell(device + " 2>/dev/null | /system/bin/awk '" + awk + "' | tail -64")
            labels = [s for s in response.splitlines() if s in PHRASES]
            result.append(
                name + " events  " + (" ".join(labels) if labels else "no recognized lines")
            )
        except ValueError:
            result.append(name + " events  unavailable")
    result.append("Events are in order within each source. Messages can repeat across sources.")
    return result


def gate_labels(shell):
    code = """{s=tolower($0)
    if (s ~ /tlcteegatekeeper|gatekeeper-service|android[.]hardware[.]gatekeeper/) {
        if (index(s,"error opening file")) {
            if (index(s,"/mnt/vendor/persist/mcregistry/failure_records.dat")) print "record_open_error"
            else print "service_open_error"
        }
        if (index(s,"cannot open file")) print "service_read_open_error"
        if (index(s,"verify ok")) print "verify_ok"
        if (index(s,"error closing file") || index(s,"data size mismatch")) print "service_save_error"
        if (index(s,"avc: denied") || index(s,"permission denied")) print "access_denied"
        if (index(s,"cannot do a user transaction")) print "binder_error"
        if (index(s,"mcopensession returned") || index(s,"mcopendevice returned")) print "tee_session"
    }
    }"""
    try:
        labels = shell(
            "logcat -b all -d -v brief 2>/dev/null | /system/bin/awk '" + code + "' | tail -20"
        )
        known = set(
            "record_open_error service_open_error service_read_open_error verify_ok service_save_error access_denied binder_error tee_session".split()
        )
        return "Gatekeeper messages  " + (
            " ".join(x for x in labels.splitlines() if x in known) or "no recognized lines"
        )
    except ValueError:
        return "Gatekeeper messages  unavailable"


def status():
    shell = recovery_link()
    require_recovery(shell)
    out = ["RMX3870IN TWRP | observed recovery status"]

    def prop(k, valid):
        try:
            v = shell("getprop", k)
        except ValueError:
            v = "unavailable"
        out.append(k + "  " + (v if v in valid else ("unset" if not v else "other")))

    prop("ro.crypto.type", {"file", "block"})
    prop("ro.crypto.state", {"encrypted", "unencrypted"})
    out.extend(fixed_events(shell))
    out.append(owner_events(shell))
    out.append(gate_labels(shell))
    prop("twrp.p1.view", {"mounting", "publish", "active", "blocked", "closed"})
    prop(
        "twrp.p1.fault",
        {
            "firmware",
            "partition",
            "directories",
            "property",
            "busy",
            "views",
            "record",
            "exposure",
            "close",
            "recheck",
        },
    )
    for k in ("p1stage", "p1view", "p1audit", "p1closed"):
        prop("init.svc." + k, {"stopped", "running", "restarting", "stopping"})
    prop(
        "twrp.p1.guard",
        {
            "checking",
            "passed",
            "slot",
            "mode",
            "request",
            "metadata",
            "volume",
            "ota",
            "checkpoint",
            "misc",
            "layout",
            "checksum",
            "unconfirmed",
            "read_error",
        },
    )
    prop(
        "twrp.p1.step",
        {
            "display",
            "partitions",
            "resources",
            "recovery_mode",
            "deferred",
            "menu",
            "prerequisites",
            "mounts",
            "services",
            "services_failed",
            "metadata",
            "metadata_failed",
            "mapper",
            "mapper_missing",
            "mapping_mismatch",
            "mount_failed",
            "device_failed",
            "mount_data",
            "device_setup",
            "device_keys",
            "owner_type",
            "user_list",
            "keystore_db",
            "prompt_available",
            "owner_confirm",
            "owner_invalid",
            "owner_identified",
            "owner_mismatch",
            "owner_unknown",
            "owner_request",
            "owner_unverified",
            "owner_failed",
            "owner_open",
        },
    )
    prop(
        "twrp.p1.services",
        {"keymint", "secureclock", "sharedsecret", "gatekeeper", "keystore2", "ready"},
    )
    for k in (
        "twrp.p1.request",
        "twrp.p1.mcready",
        "ro.vendor.trustonic.ready",
        "twrp.decrypt.done",
        "twrp.apex.loaded",
        "twrp.crash_counter",
    ):
        prop(k, {"0", "1", "2", "true", "false"})
    for k in (
        "recovery",
        "servicemanager",
        "mobicore",
        "vendor.keymint-trustonic",
        "vendor.gatekeeper-default",
        "keystore2",
        "p1check",
    ):
        prop("init.svc." + k, {"stopped", "running", "restarting", "stopping"})
    for k, v in [
        ("ro.build.version.release", "15"),
        ("ro.build.version.security_patch", "2025-10-01"),
        ("ro.vendor.build.security_patch", "2025-10-01"),
        ("ro.board.api_level", "30"),
    ]:
        out.append(k + "  " + ("matches" if shell("getprop", k) == v else "mismatch or absent"))
    try:
        flags = shell(
            """v=$(getprop ro.crypto.fs_crypto_blkdev)
if [ -n "$v" ] && [ -b "$v" ]; then echo mapper_reported; else echo mapper_unconfirmed; fi
for f in /sys/block/dm-*/dm/name; do
  [ -r "$f" ] && grep -q -x 'userdata' "$f" && echo userdata_dm_seen
done
logcat -b all -d -v brief 2>/dev/null | tail -600 | grep -ioE 'Waited one second for android.hardware.(boot|health)' | sort -u
exit 0"""
        )
        for line in flags.splitlines():
            if line in (
                "mapper_reported",
                "mapper_unconfirmed",
                "userdata_dm_seen",
                "Waited one second for android.hardware.boot",
                "Waited one second for android.hardware.health",
            ):
                out.append("observation  " + line)
    except ValueError:
        pass
    mounts = shell(
        """grep -E ' /(external_sd|metadata|data|vendor|odm) ' /proc/mounts | cut -d ' ' -f1-4"""
    ).splitlines()
    for mp in ("/external_sd", "/metadata", "/data", "/vendor", "/odm"):
        entries = [l.split() for l in mounts if len(l.split()) >= 4 and l.split()[1] == mp]
        res = "absent"
        if len(entries) > 1:
            res = "multiple"
        if len(entries) == 1:
            dev, _, fs, opts = entries[0][:4]
            res = fs if fs in ("ext4", "vfat", "exfat", "erofs", "f2fs", "tmpfs") else "other"
            res += " " + ("rw" if "rw" in opts.split(",") else "ro or unknown")
            if mp == "/external_sd":
                res += " expected card" if dev == CARD else " different source"
            if mp == "/data":
                res += " mapped" if re.fullmatch(r"/dev/block/dm-[0-9]+", dev) else " other source"
        out.append(mp + "  " + res)
    # Check recovery.log on the phone and return only fixed event labels.
    for key, word in [
        ("registration_complete", "P1-T5 authentication services registered"),
        ("services_timeout", "P1-T5 services timed out"),
        ("metadata_failure", "Unable to decrypt metadata encryption"),
        ("DE_failure", "Unable to decrypt FBE device"),
        ("preparation_failed", "P1 menu: storage preparation stopped"),
        ("prompt_ready", "P1 menu: owner prompt available"),
    ]:
        try:
            if (
                shell(
                    "grep -qF '" + word + "' /tmp/recovery.log 2>/dev/null && echo yes || echo no"
                )
                == "yes"
            ):
                out.append("event  " + key)
        except ValueError:
            pass
    obs = {l.split("  ", 1)[0]: l.split("  ", 1)[1] for l in out if "  " in l}
    step = obs.get("twrp.p1.step", "")
    view = obs.get("twrp.p1.view", "")
    if view == "blocked" or obs.get("twrp.p1.fault") != "unset":
        out.append(
            "Access check stopped. Do not try the PIN or change any mounts, files or permissions."
        )
    elif obs.get("twrp.p1.guard") not in ("passed", "unset"):
        out.append(
            "Stopped at a precondition before the mount attempt. Leave the boot and update records unchanged."
        )
    elif step == "services_failed" or step == "services":
        out.append(
            "Stage  Waiting for the firmware security services. No password test is useful yet."
        )
    elif step in (
        "mapper",
        "mapper_missing",
        "mapping_mismatch",
        "mount_data",
        "mount_failed",
        "metadata_failed",
        "metadata",
    ):
        out.append(
            "Stage  Encrypted volume or filesystem. The owner credential was not tested by this step."
        )
    elif step == "device_failed":
        out.append(
            "Stage  Device encryption setup failed before owner authentication. Do not retry credentials."
        )
    elif step in ("device_setup", "device_keys", "owner_type", "user_list", "keystore_db"):
        out.append("Stage  Device storage or the owner prompt is not ready.")
    elif step == "owner_open":
        out.append(
            "Owner storage reported open. Confirm using a familiar harmless file on the phone."
        )
    elif step == "owner_unverified":
        out.append(
            "Owner access could not be confirmed. Keep your backup and personal files untouched."
        )
    elif step == "owner_failed":
        out.append(
            "Owner access failed. This alone does not identify an incorrect screen lock. Do not retry."
        )
    elif step in (
        "owner_invalid",
        "owner_mismatch",
        "owner_unknown",
        "owner_confirm",
        "owner_identified",
    ):
        out.append(
            "Lock detection stage. If the phone has a lock and the normal prompt is missing, stop here."
        )
    elif step == "owner_request":
        out.append("Owner request in progress or interrupted. Do not start another.")
    elif step == "prompt_available":
        if (
            view == "active"
            and obs.get("twrp.p1.guard") == "passed"
            and obs.get("twrp.p1.services") == "ready"
            and obs.get("/data") == "f2fs rw mapped"
            and all(
                obs.get("init.svc." + name) == "running"
                for name in (
                    "recovery",
                    "mobicore",
                    "vendor.keymint-trustonic",
                    "vendor.gatekeeper-default",
                    "keystore2",
                )
            )
        ):
            out.append(
                "PIN stage ready. Unverified hardware path. Do not repeat authentication attempts."
            )
        else:
            out.append("Readiness unconfirmed. Stop without a PIN attempt.")
    if step in ("owner_open", "owner_failed", "owner_unverified") and view != "closed":
        out.append(
            "Closure of the single-file mount was not confirmed. Leave recovery after all activity finishes."
        )
    out.append("No PIN or filenames recorded. Mount state alone does not prove that files open.")
    import tempfile

    data = "\n".join(out) + "\n"
    with tempfile.NamedTemporaryFile(
        "w", prefix="P1-TWRP-status-", suffix=".txt", dir=Path.home(), delete=False
    ) as f:
        f.write(data)
    print(data, end="")
    print("Saved on PC", f.name)


def android():
    link = phone("adb") + ["shell"]
    for k, v in EXPECTED.items():
        require(cmd(link + ["getprop", k]) == v, "Android reference differs at " + k)
        print("OK ", k)
    require(cmd(link + ["uname", "-r"]) == KERNEL, "Different kernel")
    print(
        "The reported firmware matches. Modified Android properties cannot establish bootloader state."
    )
    print("A separate direct bootloader check is required before a test. No phone changes made.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--bundle", type=Path, help="Optional directory with the P1 release and stock images"
    )
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--android", action="store_true", help="Compare reported build and kernel")
    g.add_argument(
        "--bootloader",
        action="store_true",
        help="Check device count, mode, unlock state, slot and capacity using Fastboot",
    )
    g.add_argument(
        "--status",
        action="store_true",
        help="Print selected recovery labels and store them on this PC",
    )
    a = ap.parse_args()
    if a.bundle:
        files(a.bundle)
    if a.android:
        android()
    elif a.bootloader:
        bootloader()
    elif a.status:
        status()
    elif a.bundle:
        print("PC files verified. No phone connection used.")
    else:
        ap.print_help()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        sys.exit("STOP  " + str(e))
