# Android 15, RMX3870IN, build U.R4T2.20a2fcf_14a36
# A zero base makes the offsets equal to the addresses in the stock header.
TARGET_BOARD_PLATFORM := mt6877
BOARD_BOOT_HEADER_VERSION := 4
BOARD_KERNEL_PAGESIZE := 4096
BOARD_KERNEL_BASE := 0x00000000
BOARD_RAMDISK_USE_LZ4 := true
BOARD_MKBOOTIMG_ARGS += --header_version $(BOARD_BOOT_HEADER_VERSION)
BOARD_MKBOOTIMG_ARGS += --kernel_offset 0x40080000
BOARD_MKBOOTIMG_ARGS += --ramdisk_offset 0x51100000
BOARD_MKBOOTIMG_ARGS += --tags_offset 0x47c80000
BOARD_MKBOOTIMG_ARGS += --dtb_offset 0x47c80000

# The Android build can append buildvariant=eng. Stock used buildvariant=user.
# Don't append a second variant here. Compare the generated header afterwards.
BOARD_KERNEL_CMDLINE := bootopt=64S3,32N2,64N2
BOARD_INCLUDE_DTB_IN_BOOTIMG := true
BOARD_PREBUILT_DTBIMAGE_DIR := $(DEVICE_PATH)/prebuilt/dtb

# Both vendor_boot slots measured 0x4000000 on the reference RMX3870IN.
BOARD_VENDOR_BOOTIMAGE_PARTITION_SIZE := 67108864
