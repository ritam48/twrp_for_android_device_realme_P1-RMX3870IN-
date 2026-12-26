# Credits and source notices

**Device port author and maintainer** · @ritam48

This is an independent community port for the Indian Realme P1 5G. It is unaffiliated with TeamWin, Realme, MediaTek and Trustonic. The device configuration and test history come from the RMX3870IN port and its maintainer's hardware reports.

## Upstream work

- [TeamWin Recovery Project](https://github.com/TeamWin/android_bootable_recovery) provides the recovery framework, UI and the basis for the recovery changes.
- [TWRP minimal AOSP manifest](https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp) supplies the Android 12.1 build environment and selects the matching repositories.
- The [Android Open Source Project](https://source.android.com/) provides Android build tools, boot formats and hardware interfaces. The verification client follows the [Android Gatekeeper AIDL contract](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/gatekeeper/aidl/).
- The port uses the original Realme software for the specified device and build. Realme, MediaTek, Trustonic and other vendors retain their respective rights.

## Licensing scope

| Material | Notices |
| --- | --- |
| TWRP-derived C++ and UI changes | Retain upstream notices. TWRP files carrying GPL-3.0-or-later terms have the [GNU GPL v3 text](COPYING) included. |
| Android build code, AIDL and vold changes | Retain the applicable Apache notices. The [Apache License 2.0](LICENSES/Apache-2.0.txt) is included. |
| Other device configuration, tools and tests | Preserve existing author notices. No additional blanket license for third-party material is asserted. |
| Firmware, DTB, modules, HALs and compiled runtime | Excluded from this public source export. Inventory paths and hashes identify the necessary local inputs. |

Relevant notices retained from the source checkout include the following.

- TWRP GUI, copyright 2012 and 2013 bigbiff/Dees_Troy TeamWin.
- TWRP partition and main code, copyright 2012–2021 TeamWin as dated in the individual files.
- `system/vold/Decrypt.cpp`, copyright 2016–2020 The TeamWin Recovery Project, Apache License 2.0.
- Recovery `Android.mk`, copyright 2007 The Android Open Source Project, Apache License 2.0.

The patch files identify modified upstream paths. [Change history](CHANGELOG.md) and the [porting notes](docs/PORTING.md) describe those modifications. Applying the patches preserves the original source headers. Keep any distribution of compiled recovery or firmware separate from this source release and review the applicable source and redistribution obligations first.
