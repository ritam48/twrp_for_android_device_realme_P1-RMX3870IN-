from pathlib import Path
import runpy, hashlib, io, contextlib, tempfile, subprocess

d = Path(__file__).resolve().parents[1]
g = runpy.run_path(str(d / "tools/status.py"))["android"].__globals__
env = {
    **g["EXPECTED"],
    "ro.product.device": "RE5C86L1",
    "ro.twrp.boot": "1",
    "ro.twrp.fastbootd": "0",
    "twrp.p1.guard": "passed",
    "twrp.p1.step": "prompt_available",
    "twrp.p1.services": "ready",
    "twrp.p1.view": "active",
}
for name in (
    "recovery",
    "servicemanager",
    "mobicore",
    "vendor.keymint-trustonic",
    "vendor.gatekeeper-default",
    "keystore2",
):
    env["init.svc." + name] = "running"
boot = {
    "unlocked": "yes",
    "current-slot": "a",
    "partition-size:vendor_boot_a": "0x4000000",
    "is-userspace": "no",
}
pin = False


def fake(args):
    if args == ["fastboot", "devices"]:
        return "TEST fastboot"
    if args == ["adb", "devices"]:
        return "List of devices attached\nTEST device"
    if args[:4] == ["fastboot", "-s", "TEST", "getvar"]:
        return "(bootloader) " + args[4] + ": " + boot[args[4]] + "\nFinished."
    assert args[:4] == ["adb", "-s", "TEST", "shell"]
    a = args[4:]
    if a[0] == "getprop":
        return env.get(a[1], "")
    if a[0] == "uname":
        return g["KERNEL"]
    if a[0] == "sha256sum":
        k = Path(a[1]).name
        h = {
            "libtar.so": "2c53b74216363c1a941e1450210ed9cafdc922be4d89fdbf45351af89cc9f9d8",
            "recovery": g["RECOVERY"],
        }.get(k)
        if not h:
            h = hashlib.sha256(
                (
                    d
                    / "prebuilt/recovery"
                    / ("system/bin" if k.endswith(".sh") or k == "p1-media" else "")
                    / k
                ).read_bytes()
            ).hexdigest()
        return h + "  " + a[1]
    if " /system/bin/awk " in a[0]:
        program = a[0].split("awk '", 1)[1].split("' | tail")[0]
        sample = "some private information\n"
        if pin:
            sample += "TlcTeeGatekeeper: Error opening file /mnt/vendor/persist/mcRegistry/failure_records.dat\nP1 owner: verifying_aidl\nP1 owner: gatekeeper_transport\nP1 menu: owner_failed\n"
        t = subprocess.run(
            ["awk", program], input=sample, text=True, capture_output=True, check=True
        )
        assert "private" not in t.stdout
        return t.stdout + "unexpected private reply\n"
    if a[0].startswith("v=$("):
        return "mapper_reported\nuserdata_dm_seen\nother private line"
    if "cut -d" in a[0]:
        return "/dev/block/mmcblk0p1 /external_sd vfat rw,nodev\n/dev/block/dm-18 /data f2fs rw\n"
    if a[0].startswith("grep -qF"):
        return "no"
    raise AssertionError(a)


g["cmd"] = fake


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("did not stop")


def status():
    with contextlib.redirect_stdout(io.StringIO()) as out:
        g["status"]()
    t = out.getvalue()
    assert "private" not in t and "failure_records" not in t
    return t


with tempfile.TemporaryDirectory() as tmp:
    g["Path"] = type("Home", (), {"home": lambda: Path(tmp)})
    with contextlib.redirect_stdout(io.StringIO()):
        g["android"]()
        g["bootloader"]()
        for k, v in list(boot.items()):
            boot[k] = "wrong"
            reject(g["bootloader"])
            boot[k] = v
    t = status()
    assert "PIN stage ready." in t, t
    for k, v in [
        ("twrp.p1.view", "blocked"),
        ("twrp.p1.fault", "record"),
        ("twrp.p1.guard", "checking"),
        ("init.svc.vendor.gatekeeper-default", "stopped"),
        ("twrp.p1.services", "gatekeeper"),
    ]:
        orig = env.get(k, "")
        env[k] = v
        assert "PIN stage ready" not in status()
        env[k] = orig
    pin = True
    env.update({"twrp.p1.step": "owner_failed", "twrp.p1.view": "closed"})
    t = status()
    assert (
        "Gatekeeper messages  record_open_error" in t
        and "verifying_aidl gatekeeper_transport owner_failed" in t
        and "PIN stage ready" not in t
    ), t
    env["ro.boot.slot_suffix"] = "_b"
    reject(g["status"])
    reject(g["android"])
print(
    "PASS simulated firmware, bootloader, wrong slot, PIN stage, service failure, record access and status privacy"
)
