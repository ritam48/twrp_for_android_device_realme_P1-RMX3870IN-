# realme P1 5G · TWRP device tree

**RMX3870IN / RE5C86L1 · MT6877 · @ritam48**

Place this directory at `device/realme/RE5C86L1` in a `twrp-12.1` checkout. Product target is `twrp_RE5C86L1-eng`. Recovery lives in the v4 `vendor_boot` image (64 MiB per slot). Keep the kernel in `boot`.

## Local inputs

From this directory, use Python 3 and `liblz4.so.1` on Linux with the original RMX3870IN Android 15 `U.R4T2.20a2fcf_14a36` image.

```sh
python3 extract-files.py /path/to/stock/vendor_boot.img
sha256sum --check --quiet proprietary-files.txt
```

The extractor verifies the original image and stages the DTB, kernel modules, first-stage tables and touch firmware in `prebuilt/`. The inventory uses SHA-256 format. Keep these local files out of Git.

## Integration

- From the Android checkout root, run `git -C bootable/recovery apply --check -p3 ../../device/realme/RE5C86L1/recovery/touch.patch`. If it matches, repeat without `--check` to apply the initial touchscreen wake fix. Skip it on an already patched tree.
- Keep the TWRP base theme. The microSD entry is in `recovery.fstab`. The USB and removable-media helper is installed as `/system/bin/p1-media`. There are no custom menu buttons in this tree.
- Build target for development is `vendorbootimage`. Verify the PLATFORM and RECOVERY fragments, DTB, module loading, USB and boot behavior before distributing an image. This source handoff has not been compiled or boot-tested as a standalone build. It excludes the experimental decryption path and private runtime.

The touch patch modifies TeamWin GUI code, copyright 2012 bigbiff/Dees_Troy TeamWin, GPL-3.0-or-later (see `COPYING`). Retain upstream notices for Android-derived files (see `LICENSES/Apache-2.0.txt`).
