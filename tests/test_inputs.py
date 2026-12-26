#!/usr/bin/env python3
"""Local path handling and refusal tests. No original firmware or device needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from inputs import layout, relative, ROOT, hashes, STOCK_MANIFEST
from extract import install
from runtime import read_zip, outside_tree
from build import add_keymint, KM


def reject(func, *args):
    try:
        func(*args)
    except (ValueError, OSError):
        return
    raise AssertionError("Expected rejection " + func.__name__)


for name in ("../x", "/file", "./x", "x//y", "a/../f", "x\\y", ""):
    reject(relative, name)
reject(outside_tree, ROOT / "test-output.img")
assert all(f.startswith("prebuilt/") for f in hashes(STOCK_MANIFEST))
with TemporaryDirectory() as work:
    root = Path(work).resolve()
    (root / "exists").write_bytes(b"unchanged")
    reject(install, {"first": b"one", "exists": b"two"}, root)
    assert not (root / "first").exists() and (root / "exists").read_bytes() == b"unchanged"
    (root / "alias").symlink_to(root)
    reject(install, {"alias/unexpected": b"one"}, root)
    assert not (root / "unexpected").exists()
    reject(outside_tree, root / "exists")
    z = root / "invalid.zip"
    with ZipFile(z, "x") as package:
        package.writestr("../bad", "bad")
    reject(read_zip, z, layout())
    assert not (root.parent / "bad").exists()

# Make sure only the shared library rule gets KeyMint. This is a synthetic module.
data = b"""include $(CLEAR_VARS)
LOCAL_MODULE := libtar
LOCAL_STATIC_LIBRARIES += libvold
LOCAL_SHARED_LIBRARIES += android.system.keystore2-V1-ndk_platform
include $(BUILD_SHARED_LIBRARY)
include $(CLEAR_VARS)
LOCAL_MODULE := libtar_static
include $(BUILD_STATIC_LIBRARY)
"""
updated = add_keymint(data, "libtar", "BUILD_SHARED_LIBRARY")
assert updated.count(KM.encode()) == 1
assert (
    updated.split(b"include $(BUILD_SHARED_LIBRARY)")[1]
    == data.split(b"include $(BUILD_SHARED_LIBRARY)")[1]
)
assert add_keymint(updated, "libtar", "BUILD_SHARED_LIBRARY") == updated
reject(add_keymint, data + data, "libtar", "BUILD_SHARED_LIBRARY")
print("Passed local input, overwrite, symlink, archive and linker rule checks.")
