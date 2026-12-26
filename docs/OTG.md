# USB OTG controls on realme P1 5G (RMX3870IN)

The previous Gate release accepted mouse input after a manual driver switch. This revision adds that switch to **Mount → SD / USB OTG**. The control works independently of Prepare Data, the microSD mount and the USB drive browser. It makes no change at startup. The new buttons have passed offline tests. A hardware test is still needed.

## Using the menu

1. Disconnect the charger, PC cable, hub and OTG adapter. Wait for the USB port to settle.
2. In **Mount → SD / USB OTG**, press **Enable OTG**. Wait for **OTG on. Connect device now.**
3. Plug in a known-good OTG adapter and mouse. Move the mouse. A mouse needs no mount operation. You can leave the page and use it in recovery.
4. For a single-partition FAT32 or supported exFAT drive, wait for detection and use **Open USB drive**. The drive browser requests a read-only mount. Physical USB drive support has not yet been demonstrated on this phone.
5. After all file activity ends, use **Unmount USB** for a mounted drive. Confirm unmount before unplugging it. For a mouse, just unplug it. Disconnect the adapter, wait a few seconds, then press **Disable OTG** with the touchscreen before connecting a PC or charger.

If a step fails, record the exact line under the buttons. A successful switch readback means the driver accepted the request. It does not guarantee power or enumeration. Stop if the switch is unavailable, the port reports a connection, or the adapter or connector becomes hot. Never force a USB role, modify driver permissions or interrupt a mounted drive. No Data or PIN action is needed.

## What changed

The public recovery fragment differs from Gate in four files. The portrait theme adds the two actions and the @ritam48 credit. The media helper implements the actions. The file checksum list reflects the resource changes. The development labels in `prop.default` use a generic build name. All other entries are identical in content, ownership and mode. The stock PLATFORM, DTB and boot arguments are unchanged. No C++ rebuild was necessary. The Android 15 Data guard and consent page are unchanged. Leave Prepare Data unused on the Android 17 port.

The new commands run only when requested. They use the existing `/sys/class/oplus_chg/usb/otg_switch` attribute. The helper checks for an idle USB role, offline OTG, no active USB storage mount and no external power reported by the checked supply attributes. It reads the requested value back. The helper does not set a persistent default, override a Type-C role, change the Android installation or request any partition writes.

## Offline checks

The source release reuses the private Gate runtime and Android 15 reference stock image. See [BUILD.md](BUILD.md). The independently rebuilt image matched the original P1 TWRP assembly. Testing covered 54 simulated OTG switch runs, 62 simulated media operations, 20 simulated persist layouts, 148 ARM64 objects and 3,398 ramdisk manifest hashes. The theme was checked at its 1080-pixel design width. These checks cannot establish hardware behavior.

The optional `tools/check_p1.py` utility in the source tree checks both local images in the current directory. Its `--gate` and `--installed` modes read the live slot A image hash from the corresponding TWRP session. Its `--bootloader` mode reads Fastboot variables. The older stock Android 15 Data-path checks in `tools/status.py` remain separate. None of the checkers flashes a phone.
