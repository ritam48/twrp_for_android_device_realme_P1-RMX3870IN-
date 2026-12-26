# Validation and known issues

**This build has only been verified offline.** The preceding Gate build was tested on one P1 running the ColorOS 17 port. Hardware results apply only to the particular revision and setup observed.

## What has actually been seen

| Area | Last relevant observation | Remaining work |
| --- | --- | --- |
| Boot and display | Early test gave a black screen with ADB. Later RGBX builds reached the main menu. | Confirm the current image and repeated cold starts. |
| Touch | A prior build needed a power-key cycle. A later build accepted touch at startup. | Check first input, lock and wake again on P1 TWRP. |
| Reboot | Earlier Android boot with TWRP installed succeeded. Some intermediate builds returned to recovery or stalled at the splash. Bootloader restore worked. | Validate all reboot destinations on each new build. |
| ADB and MTP | Disabling MTP restored ADB during a previous session. | Test concurrent transfer and reconnect. Fastboot enumeration is separate from the TWRP main menu. |
| Tray card | A Boot backup succeeded on the selected microSD. | Verify backup contents independently, large-file splitting and a safe restore plan. |
| Internal backups | A reported Init Boot backup was missing in Android's file manager. | Treat internal backup reliability as unresolved. Never rely on a single success message. |
| Metadata encryption | A prior revision mounted Data as mapped F2FS read/write. | Validate mount identity and access at every stage. |
| User 0 file encryption | PIN type was recognized. Gatekeeper returned an error. A filtered message said “Error opening file” without a path. | No successful owner unlock is documented. Lock-free, password, pattern and secondary users are unverified. |
| OTG and ROMs | Gate booted, passed a read-only ZIP execution test and accepted mouse input after the manual OTG switch. The port was installed separately through fastboot. | Test the new buttons and a physical drive. ROM installation and restore remain unverified. |

## Host evidence for the export

The public recovery image adds a visible credit for @ritam48. In the 1080-wide portrait theme the text occupies the gap between the header and the Install / Wipe controls. This is an offline layout check.

- The seven-file C++ patch applied in memory to the saved upstream sources. Both the original source hashes and all seven post-patch hashes matched.
- The saved ARM64 pair matched the binaries inside the Gate recovery fragment. The separate private runtime excludes both from the generic runtime directory.
- The repacker checked 148 distinct ARM64 objects for dependency names and strong imports. It checked 3,731 CPIO entries and 3,398 Android file hashes.
- Two assembly paths produced the same 67,108,864-byte P1 recovery image. The original PLATFORM, DTB, load addresses and arguments were retained.
- Host simulations cover removable media, backup destination selection, persist mount layouts, status redaction and invalid inputs. The storage selection test uses matching upstream C++ files and a fake storage layer.

A full Android checkout was unavailable during export. No new ARM64 compile, ROM installation or physical device test was performed for this release.

## Interpreting the storage stages

| Report | Meaning |
| --- | --- |
| `services=ready` | Service readiness passed at that point. The credential path can still fail. |
| `metadata` or `mapper_missing` | The encrypted volume is being opened or its block mapping is unavailable. |
| `mapping_mismatch` | The observed Data mount does not match the expected mapped device. |
| `device_failed` | Device-wide file encryption initialization failed. |
| `prompt_available` | A credential layout was recognized. This does not prove owner access. |
| `gatekeeper_transport` | The previous code received a non-OK status. It cannot identify the exact cause or prove a wrong PIN. |
| `owner_failed` or `owner_unverified` | There is no verified owner access. Stop the attempt. |
| `owner_open` | Recovery reports access. Confirm using a harmless known owner file before claiming success. |
| `view=active`, `closed` or `blocked` | The special persist view passed setup, passed closure or failed a check, respectively. |

## Optional diagnostics for maintainers

Only use a mode matching the phone's current state. The commands read information and never switch modes. The default source checks require no phone. A different image or firmware should fail the reference checks.

| Command from the tree | Use |
| --- | --- |
| `python3 -B tools/status.py --android` | Check the reported Android fingerprint, slot, digest and kernel over ADB. Modified properties can mislead this check. |
| `python3 -B tools/status.py --bootloader` | Read bootloader Fastboot mode, unlock report, slot and partition capacity. |
| `python3 -B tools/status.py --status` | For a matching Android 15 P1 recovery session only, verify the running components and save filtered stage labels to a private file in the PC home directory. |
| `python3 -B tools/status.py --bundle /path/to/images` | Check the release reference and stock images on disk, without a phone. |

A mismatch is a reason to stop. Do not alter properties, wipe Data or metadata, change slots or retry credentials to pass a test. Never interrupt an active write or backup. Keep independent copies of essential files and a verified restore image for the installed firmware.

For a hardware report, record the exact image hash, reference build, feature tested, result and only the relevant filtered status labels. Keep credentials, filenames, serial numbers, raw logs, authentication records and personal backups private.
