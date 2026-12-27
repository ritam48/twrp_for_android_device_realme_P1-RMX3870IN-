# TWRP for realme P1 5G

**Unofficial · 3.7.1_12-0 · RMX3870IN (RE5C86L1)**  
Device port maintained by [@ritam48](https://github.com/ritam48)

**[Download TWRP from GitHub Releases](https://github.com/ritam48/twrp_for_android_device_realme_P1-RMX3870IN-/releases)**

Use a **FAT32 microSD card** for installation files and backups. This port includes **USB OTG** support. **Internal storage decryption is still unavailable**, even with the Android screen lock removed.

<p align="center">
  <img src="docs/twrp-p1.jpg" width="280" alt="TWRP terminal on a realme P1 5G showing the USB role and OTG switch during testing">
  <br>
  <em>USB host diagnostics on the P1 during an earlier TWRP test, before enabling OTG.</em>
</p>

## Feature status

These results cover earlier builds tested on the P1. The latest published image still needs its own boot test.

| Feature | Status |
| --- | --- |
| Display and touch | Working after the touchscreen wake fix. |
| microSD | Read and write tested. Installation files opened and a Boot backup was saved. Restore remains unverified. |
| USB OTG | A mouse worked after manually enabling host mode. The release menu controls and read-only USB drive browser still need hardware testing. |
| ADB | Working with MTP disabled. If the PC loses the connection, disable MTP under Mount. |
| ZIP and image flashing | A test ZIP ran and a patched Init Boot image was flashed. Full ROM installation remains unverified. |
| Internal storage | **No user data decryption.** Recovery can sometimes mount F2FS while files remain encrypted. Internal storage may show 0 MB. |
| ColorOS 17 | An earlier recovery booted on one P1 running the port. That ROM was installed through Fastboot. Android 17 decryption remains unsupported. |

## Before installing

Check the release notes for your exact build, model and active slot. Follow the installation and rollback guide supplied with that release. Keep a matching stock `vendor_boot.img` and an off-device backup before testing. Verify the download against the published checksums.

> [!WARNING]
> The GitHub source archives contain development files. Do not flash them or a Fastboot ROM ZIP in TWRP. Avoid **Prepare Data**, repeated PIN attempts and internal backups. **Format Data erases user files.**

## Device tree

| Setting | Value |
| --- | --- |
| Device | realme P1 5G, Indian variant · RMX3870IN |
| Codename and platform | `RE5C86L1` · MediaTek `mt6877` · ARM64 |
| Recovery layout | A/B · `vendor_boot_a` and `vendor_boot_b` · 64 MiB each |
| Image format | Header v4 · 4096-byte pages · LZ4 ramdisk · kernel stays in `boot` |
| Display | 1080 × 2400 · `RGBX_8888` · `portrait_hdpi` |
| Filesystems | F2FS userdata · ext4 metadata · VFAT microSD at `/external_sd` |
| Source branch | `twrp-12.1` |
| Checkout path | `device/realme/RE5C86L1` |
| Product and target | `twrp_RE5C86L1-eng` · `vendorbootimage` |

The clean tree uses the standard TWRP theme. It includes the microSD entry in `recovery.fstab` and installs the removable-media helper at `/system/bin/p1-media`. The custom release menu buttons, experimental decryption code and private runtime are excluded. **The standalone tree has not been compiled or boot-tested independently.**

### Prepare local files

Place the tree at the checkout path above. On Linux, install Python 3 and `liblz4.so.1`. Use the original RMX3870IN Android 15 **U.R4T2.20a2fcf_14a36** vendor boot image. Run these commands from the device directory.

```sh
python3 extract-files.py /path/to/stock/vendor_boot.img
sha256sum --check --quiet proprietary-files.txt
```

The extractor verifies the stock image and stages the DTB, kernel modules, first-stage mount tables and touch firmware under `prebuilt/`. Keep these files out of Git. The inventory uses SHA-256.

### Apply the touch fix and build

From the Android checkout root, skip this patch if the wake fix is already present. Otherwise, apply it only if the check succeeds.

```sh
git -C bootable/recovery apply --check -p3 ../../device/realme/RE5C86L1/recovery/touch.patch &&
git -C bootable/recovery apply -p3 ../../device/realme/RE5C86L1/recovery/touch.patch
```

Build from the same checkout root.

```sh
source build/envsetup.sh
lunch twrp_RE5C86L1-eng
m vendorbootimage
```

Before distributing an image, verify both PLATFORM and RECOVERY ramdisk fragments, the DTB, module loading, touch, USB, microSD and boot behavior in recovery and Android.

## Credits and licensing

Thanks to [Team Win](https://twrp.me/) for TWRP. The touchscreen patch modifies TeamWin GUI code, copyright 2012 bigbiff/Dees_Troy TeamWin, under [GPL-3.0-or-later](COPYING). Retain the upstream notices for Android-derived files under the [Apache License 2.0](LICENSES/Apache-2.0.txt).
