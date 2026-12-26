# Porting notes

## Hardware reference

| Item | Value |
| --- | --- |
| Device / platform | `RE5C86L1` / `mt6877` |
| Android fingerprint | `realme/RMX3870IN/RE5C86L1:15/AP3A.240617.008/U.R4T2.20a2fcf_14a36:user/release-keys` |
| Reported VBMeta digest | `17488c7d8e736f9c361e80ca2bff2f0f7ed216d5906522122a24e36beb4d9e55` |
| Kernel release | `6.6.82-android15-8-o-g125f9846e4d8-4k` |
| System and vendor patch levels | Both `2025-10-01` |
| First API level / board API level | `34` / `30` |
| Recovery source / product | `twrp-12.1` / `twrp_RE5C86L1-eng` |
| Vendor boot A and B | Each measured `0x04000000` bytes. Development used A only. |

The board API and first API values are separate properties from the reference firmware. The recovery code was built on Android 12.1. Selected compatibility properties in the integrated ramdisk match the original Android 15 firmware. Those values do not upgrade the framework or change its actual patch history.

## Boot chain

The stock header has version 4 and a 4,096-byte page. The two legacy LZ4 fragments are PLATFORM and RECOVERY. The stock PLATFORM bytes, 228,611-byte DTB, header addresses and boot command must remain unchanged. The local packer updates the combined ramdisk length and the RECOVERY entry length. It leaves `boot`, `init_boot`, all separate VBMeta partitions and slot metadata alone.

| Header field | Value |
| --- | --- |
| Kernel address | `0x40080000` |
| Ramdisk address | `0x51100000` |
| Tags and DTB address | `0x47c80000` |
| Stock arguments | `bootopt=64S3,32N2,64N2 buildvariant=user` |
| PLATFORM SHA-256 | `ebb1b415436d3a271cb682afe577849e0d2a96323e4b0d3f987a632d6d7fa1f4` |
| DTB SHA-256 | `6143775c158f020bdcfe7b763c471c7d9ec446cc5bc34c827b3d21456e2444d8` |

The shortened partition list in `device.mk` serves the recovery product. Do not use it to create OTAs. The integrated image uses an unsigned local AVB checksum, with no device signing key. It cannot establish bootloader trust or validate a modified boot chain.

## Source integration

The compiler helper applies [the full recovery and vold patch](../patches/recovery-vold.patch) to the original unmodified sources. The [link patch](../patches/link.patch) records the matching Make changes. The helper computes the link edits inside the intended modules and requires an exact match. Applying a second historical patch on top will conflict.

| Source area | P1 changes |
| --- | --- |
| `BoardConfig.mk` and `gui/gui.cpp` | RGBX pixel format, portrait theme and one display blank/wake during startup for first-touch input |
| `gui/action.cpp`, `twrp.cpp` | Separate storage worker, deferred startup, readiness checks, firmware and slot guard |
| `partition.cpp`, `partitionmanager.cpp` | Mapped F2FS mount identity, device and owner storage stages, status handling |
| `twrpApex.cpp` | P1-specific recovery APEX handling |
| `system/vold/Decrypt.cpp` | Owner-only credential layout handling, Android Gatekeeper verification and authorization handling |
| Recovery and libtar makefiles | Both link the platform KeyMint v1 NDK library because both consume static libvold |
| `interfaces/android/hardware/gatekeeper` | Verification-only AIDL subset. The local compiler generates the client at build time. |
| `prebuilt/recovery` and `overlay` | Recovery-only init and VINTF files, MobiCore, service checks, media helpers, USB rules and consent UI |

The framework client and the vendor services have different runtime requirements. The integrated vendor Gatekeeper and KeyMint processes use libraries under `/system/lib64/p1auth`. The repacker checks this dependency path separately from the framework. Do not replace the common recovery C++ runtime with the vendor copy.

## Data path

1. Recovery defers storage preparation so the main UI can open first. The protected action is limited to this reference, normal recovery and slot A.
2. The consent page warns about persistent writes. The prepare path checks the reported firmware, OTA state, mount identities and boot-control data. Ambiguous states must stop the attempt.
3. The Gate experiment uses a private writable ext4 mount of `persist`. It publishes a read-only view with one writable bind for the existing `mcRegistry/failure_records.dat`. The real vendor service controls authentication. No blank or substitute record is created.
4. MobiCore, Gatekeeper, KeyMint, SecureClock, SharedSecret and Keystore2 must be available. Recovery uses Android's normal metadata and file-encryption paths. It checks the resulting mapped F2FS device before proceeding to the owner stage.
5. After an owner result, init attempts to close the writable bind. A hang or abrupt interruption may prevent cleanup. The initial mount can replay the ext4 journal. A privileged process can affect the underlying filesystem. The mount layout does not isolate a malicious root process.

The vendor Gatekeeper error from the previous build did not identify a filename. The writable-record experiment addresses one hypothesis. It has no confirmed on-device result. A successful owner unlock requires real access to credential-encrypted files. Do not edit the original authentication record or reset credentials to troubleshoot this port.

## Removable storage

The observed physical tray card used `/dev/block/mmcblk0p1`. Its VFAT entry sets `storage` and `removable` so TWRP can offer it as a destination. `backup=0` excludes the entire card from the list of backup sources. The UI cannot wipe it through this entry. Mount flags request `nosuid,nodev,noexec,noatime,umask=0077`. The kernel can still refuse writes. Stop if it reports a read-only card.

The separate `p1-media` helper checks device topology, existing mounts and filesystem support. It limits fallback mounts to read-only browsing. Neither exFAT writes nor USB backup destinations are established by the FAT card test.

## Reproducing the ramdisk layout

[ramdisk.tsv](../config/ramdisk.tsv) describes every CPIO entry, including its path, inode, octal mode, links, order in the Android file list, content source and reference digest. The row order gives the archive order. File-list order differs. The historical layout uses zero uid, gid and mtime fields. Symlinks are constructed inside the archive in memory.

| Content source | Count | Origin |
| --- | ---: | --- |
| runtime | 3,263 | Files from the private integrated runtime |
| stock | 95 | Verified stock RECOVERY fragment |
| tree | 24 | Public tree sources, including shared VINTF files applied at two destinations |
| build | 2 | `recovery` and `libtar.so` |
| generate | 2 | Android ramdisk inventory and its checksums |
| empty | 14 | Empty files |
| link | 207 | Symlink targets in the layout |
| dir | 124 | Directory entries |
| **Total** | **3,731** | **3,398 Android manifest hashes** |

The stock extraction inventory serves the Android build as well as assembly. Its 327 local files include one DTB, 233 PLATFORM entries and 93 RECOVERY inputs. The packer also reads two original entries directly from the stock recovery. The historical Android checksum list excludes itself and `prop.default`. The separate runtime inventory still checks that property file.

## Other firmware

The reported ColorOS 17 port combines an Android 17 framework (API 37, 2026-12-01) with Android 15 vendor (API 35, 2025-10-01). The previous Gate build booted on one phone and ran a basic ZIP check. The storage preparation reference remains the stock Android 15 firmware. Do not change the checks or run the owner experiment on this port.

For a future port, establish a separate target with its own original partition images, DTB, kernel ABI, fstab, service manifests, recovery runtime and regression tests. Preserve the stock restore path for that exact installation. Keep this reference and its checks intact.
