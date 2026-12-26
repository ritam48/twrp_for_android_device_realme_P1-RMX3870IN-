# TWRP 3.7.1_12-0 · Update and rollback

**TWRP 3.7.1_12-0 · realme P1 5G RMX3870IN · Port author @ritam48**

This is a test procedure for **one specific starting point**. Only proceed on the Indian P1 that already boots normally with the verified Gate build on slot A. The new image has been verified offline only. An incompatible recovery can prevent Android from booting.

**Stop if any condition differs.** No tested path is provided here for stock recovery, slot B, a different device, a new ROM installation, a locked bootloader or phone-only flashing. Do not install Gate just to pass these checks. Do not change slots or lock state. Never use **Prepare Data**, Format Data, a wipe or a PIN retry as an installation step.

## 1. Prepare on Linux

- Charge the phone. Back up important files outside it. Have a reliable cable, a working PC with Python 3 and Android platform tools, and a known way to reach bootloader Fastboot if recovery will not start.
- Keep the original restore files for the exact installed firmware separately. The Gate rollback image is a custom recovery. It cannot restore the original ROM or lost data.
- Finish all writes and backups. Stop if an update is pending or the current phone cannot boot Android normally.
- Put the four release assets in an empty directory. Add your **existing** matching Gate image named `P1-Gate-vendor_boot.img`. Do not rename a different image to match. The checker verifies both files.
- Open a terminal there. Run each command separately. Stop at any mismatch, timeout or error. Do not paste all the steps at once.

| Image | SHA-256 |
| --- | --- |
| Previous Gate, 64 MiB | `28415c331312d246e2399491d0fd5f3a883bed4fd1d1a6a4df57eb5161a5e037` |
| TWRP 3.7.1_12-0, 64 MiB | `dabc8813e5af5f27dd3f0b7d7278307c319764d2535bc2546d3084f25710dec1` |

```bash
sha256sum --check SHA256SUMS.txt
python3 check_p1.py
```

Compare the image digest with the release notes as well. Checksums detect changes. The image carries no manufacturer signature.

## 2. Confirm the current recovery

Use the existing Gate main menu with no task running. Disconnect all OTG hardware after unmounting any drive. USB host mode must be off before connecting the PC. If needed, disable MTP for ADB. Connect only this phone.

```bash
python3 check_p1.py --gate
```

Require both local hashes and the **live slot A Gate partition** to match. The bootloader check cannot replace this step. Never alter the script or device properties to make a check pass.

## 3. Confirm the bootloader

After the Gate check passes, enter the bootloader.

```bash
adb reboot bootloader
```

Wait until the same device is in bootloader Fastboot, then run the following.

```bash
python3 check_p1.py --bootloader
```

All four values must match. A failure means stop before writing.

| Variable | Required value |
| --- | --- |
| `is-userspace` | `no` |
| `unlocked` | `yes` |
| `current-slot` | `a` |
| `partition-size:vendor_boot_a` | `0x4000000` (64 MiB) |

## 4. Write only the verified slot A update

**This command changes vendor_boot_a.** Use it only after all checks above pass, with the same phone connected and the known-good Gate file available.

```bash
fastboot flash vendor_boot_a twrp-3.7.1_12-0-RMX3870IN-ritam48-vendor_boot.img
```

Do not interrupt a write. If Sending or Writing fails, stay in the bootloader and save the exact error. Avoid blind retries or rebooting after a failed write.

Only after both stages report **OKAY**, run the following.

```bash
fastboot reboot recovery
```

This procedure leaves slot B, boot, init_boot and separate vbmeta partitions untouched. Root behavior, boot and USB operation after this change still need a hardware test.

## 5. Test the menu

1. Check the main screen for **realme P1 5G  |  Author @ritam48**. Confirm touch works. If ADB is available, run `python3 check_p1.py --installed` from the same PC folder while recovery is idle.
2. Disconnect the PC and charger. With the port empty choose **Mount → SD / USB OTG → Enable OTG**. Wait for **OTG on. Connect device now.**
3. Connect the adapter and mouse. Move and click it. Leave **Open USB drive** alone for a mouse. Drive detection is a separate test.
4. For a drive, finish reads and unmount it first. Unplug the accessory and adapter, wait a few seconds and use the touchscreen to select **Disable OTG** before reconnecting the PC.
5. Confirm normal Android boot before reporting success. Do not experiment with encryption or full ROM flashing in this test.

## 6. Return to the previous Gate build

This rollback only applies if you just followed this guide and the phone is still on the same firmware and slot. With no write in progress, enter **Reboot → Bootloader** or use your previously verified hardware route. Connect only the same phone and repeat the checks from the same folder.

```bash
python3 check_p1.py --bootloader
```

Require the two image hashes and all four bootloader values to match again. Only then restore your exact prior Gate image.

```bash
fastboot flash vendor_boot_a P1-Gate-vendor_boot.img
```

Wait for both **OKAY** results before rebooting.

```bash
fastboot reboot
```

This restores the previous recovery only. The checker does not restore files, reset PIN attempt records or repair unrelated ROM changes.
