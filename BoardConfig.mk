# Experimental twrp-12.1 port for RMX3870IN / RE5C86L1
DEVICE_PATH := device/realme/RE5C86L1
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-a
TARGET_CPU_ABI := arm64-v8a
TARGET_CPU_VARIANT := generic
TARGET_NO_BOOTLOADER := true
TARGET_NO_KERNEL := true
TARGET_COPY_OUT_VENDOR := vendor
BOARD_USES_GENERIC_KERNEL_IMAGE := true
BOARD_MOVE_RECOVERY_RESOURCES_TO_VENDOR_BOOT := true
BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT := true
BOARD_MOVE_GSI_AVB_KEYS_TO_VENDOR_BOOT := true
include $(DEVICE_PATH)/StockConfig.mk

# The boot chain and system remain outside this build target.
BOARD_USES_METADATA_PARTITION := true
TARGET_USERIMAGES_USE_EXT4 := true
TARGET_USERIMAGES_USE_F2FS := true
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery.fstab
TW_THEME := portrait_hdpi
TW_INCLUDE_EROFS := true
TW_EXCLUDE_TWRPAPP := true
# RE5C86L1 DRM needs XBGR8888. The 12.1 minuitwrp make variable maps RGBX to XBGR.
TARGET_RECOVERY_PIXEL_FORMAT := "RGBX_8888"
# On this branch TW_INCLUDE_CRYPTO also enables FBE, fscrypt and metadata support.
# The P1 recovery patch defers service startup until the owner requests it.
TW_INCLUDE_CRYPTO := true
# Do not set a fictitious security patch level or change AVB verification flags.

# Temporary Android 12L compatibility setting for this recovery build.
# The 227 stock kernel modules and their matching loader metadata are copied
# together. Android's generic ELF copy check would reject the .ko files.
# This setting covers the product's copy rules. It does not change AVB.
BUILD_BROKEN_ELF_PREBUILT_PRODUCT_COPY_FILES := true
