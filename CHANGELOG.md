# Development history

Dates identify the source snapshots. Hardware observations are from individual development builds.

## 2026-12-26 · Unofficial TWRP · `v3.7.1_12-0`

- Added the [release notes](docs/releases/v3.7.1_12-0.md), [update and rollback instructions](docs/INSTALL.md) and a local reproduction path from the Gate image.
- Added manual Enable OTG and Disable OTG controls under Mount → SD / USB OTG. They use the existing `oplus_chg` driver and check the switch readback.
- Kept USB host mode opt-in and separate from drive mounting. The mouse works on the previous build after manual activation. The new buttons are awaiting hardware validation.
- Retained the ARM64 binaries, A/B configuration, device tree blob, kernel modules, display, touch, microSD, USB gadget and Data code from Gate.
- Added 54 switch simulations. The public build includes the @ritam48 main-menu credit, neutral development build labels and updated image checksums.

## 2026-12-26 · Source export

- Consolidated the device configuration, seven C++ changes, two linker edits, verification client definitions and latest Gate resources.
- Updated both copies of the boot and health VINTF fragments. Added the full recovery layout and an offline packer.
- Separated local firmware and runtime inputs from public source files. Added host tests and Git checks.
- Reproduced the existing Gate image from its original ARM64 pair. This export introduces no new device test result.

## 2026-12-25 · P1 Gate

- Added an explicit warning and cancel action before the writable persist experiment.
- Added record and mount checks, a restricted view for the vendor service and an attempt to close the writable bind after an owner result.
- Retained the Owner recovery executable and libtar. The cause of the earlier service error remains open.

## 2026-12-24 · P1 Owner

- Added owner credential layout handling, an Android Gatekeeper v1 verification client and KeyMint linkage for both ARM64 targets.
- On the phone, the earlier PIN prompt matched the lock type. Owner authentication returned an error and user files remained inaccessible.

## Earlier development

- Replaced the black display with a working RGBX configuration. Added one blank/wake sequence for initial touch.
- Moved storage setup behind a menu action after startup hangs. Added service checks and mapper validation.
- Made the physical FAT card available as a backup destination. Added separate read-only media browsing.
- Integrated the Android 15 vendor services, recovery VINTF compatibility files and fscrypt session keyring. A prior build reached mapped F2FS storage.
