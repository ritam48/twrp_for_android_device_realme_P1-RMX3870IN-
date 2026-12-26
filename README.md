# TWRP for realme P1 5G

**RMX3870IN · RE5C86L1 · Unofficial**

**Device port author and maintainer** · **@ritam48**

This device tree brings Team Win Recovery Project **3.7.1_12-0** to the Indian realme P1 5G. This build adds two controls under **Mount → SD / USB OTG** so testers can turn USB host mode on and off from recovery.

[Release notes](docs/releases/v3.7.1_12-0.md) · [Update and rollback](docs/INSTALL.md) · [OTG controls](docs/OTG.md) · [Build guide](docs/BUILD.md) · [Test record](docs/TESTING.md)

> [!WARNING]
> **Experimental update for existing P1 Gate testers on slot A.** The recovery image passed offline checks. It still needs a boot test on the phone. If you are on stock recovery, slot B, another model or a different TWRP build, stop here. There is no validated first-install procedure in this release.

> [!CAUTION]
> **Internal storage decryption is unsupported.** Leave **Prepare Data** unused. The experimental authentication flow can write persistent PIN attempt records. Avoid PIN retries, Format Data and internal backups. Keep a verified backup outside the phone.

## What works today

| Feature | Evidence |
| --- | --- |
| Touch and display | Worked on earlier P1 builds, including initial touch after the wake fix. |
| microSD | Earlier builds opened files and saved a Boot backup to a FAT card. Restore still needs verification. |
| USB mouse | Worked on Gate after a manual driver switch. The new menu controls have passed host simulations only. |
| USB storage | Read-only browser for supported single-partition drives. Physical drive detection remains unverified. |
| ADB | Worked in recovery with MTP disabled. Simultaneous MTP and ADB can be unreliable. |
| ZIP and image installation | Gate ran a harmless test ZIP. A tester also reported flashing a patched Init Boot image. Full ROM installation remains unverified. |
| Encrypted storage | A prior build mounted mapped F2FS. Owner files remained inaccessible. |
| ColorOS 17 port | Gate booted on one installation. The ROM was installed separately with Fastboot. |

## Get the build

Open **Releases** on this repository and select **v3.7.1_12-0**. The release tag is `v3.7.1_12-0`. GitHub's automatic source archives contain the tree. Never install a source ZIP or a fastboot ROM ZIP through TWRP.

| Release asset | Purpose |
| --- | --- |
| `twrp-3.7.1_12-0-RMX3870IN-ritam48-vendor_boot.img` | 64 MiB development image for the checked Gate update path |
| `check_p1.py` | Checks local hashes, the live recovery partition or bootloader variables without writing to the phone |
| `INSTALL.md` | Prerequisites, update checks, testing and rollback |
| `SHA256SUMS.txt` | SHA-256 checksums for the three files above |

The [update guide](docs/INSTALL.md) also requires your existing, matching Gate rollback image. The target is `vendor_boot_a`. Keep the other slot untouched. No update ZIP or automatic flasher is supplied.

The main screen shows **realme P1 5G  |  Author @ritam48** below the TWRP header. The release image SHA-256 is `dabc8813e5af5f27dd3f0b7d7278307c319764d2535bc2546d3084f25710dec1`.

## Use a mouse

1. Disconnect the PC, charger and OTG adapter.
2. Open **Mount → SD / USB OTG → Enable OTG**. Wait for **OTG on. Connect device now.**
3. Connect the adapter and mouse. **Open USB drive** is for storage devices.
4. Disconnect the mouse and adapter. Use the touchscreen to select **Disable OTG** before reconnecting a PC or charger.

For a drive, unmount it before disconnecting. See the [OTG guide](docs/OTG.md) for power and detection checks.

## Device and build

| Item | Reference |
| --- | --- |
| Device | realme P1 5G, Indian RMX3870IN, codename `RE5C86L1` |
| Platform | MediaTek MT6877, arm64 |
| Firmware base | Android 15, `U.R4T2.20a2fcf_14a36`, October 2025 security patches |
| Layout | A/B, dynamic partitions, vendor_boot v4 with a recovery ramdisk |
| TWRP source branch | `twrp-12.1` |
| Product and location | `twrp_RE5C86L1-eng` in `device/realme/RE5C86L1` |

From the repository root on Linux, run the source checks without a phone.

```bash
python3 -B tools/verify.py
```

Already have the exact P1 Gate image? [Reproduce this build](docs/BUILD.md#reproduce-this-build-from-gate) locally with that single image. A full build uses the matching source checkout, original firmware and private runtime inputs. This repository excludes compiled recovery images, proprietary firmware and personal backups.

## Development

- [Build and packaging](docs/BUILD.md) covers the required inputs, compilation and offline verification.
- [Porting notes](docs/PORTING.md) describe storage, display, USB and recovery integration.
- [Change history](CHANGELOG.md) records the differences between builds.
- [Contributing](CONTRIBUTING.md) explains the checks to run before submitting changes.

Report the model, firmware, release tag, active slot and exact on-screen error in **Issues**. Never post credentials, serial numbers, full logs or partition dumps.

## Credits

Thanks to [TeamWin](https://github.com/TeamWin/android_bootable_recovery), [AOSP](https://source.android.com/), the [minimal TWRP manifest maintainers](https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp) and the realme P1 testing community. This community port is independent of TeamWin and realme. See [credits and licensing](NOTICE.md).
