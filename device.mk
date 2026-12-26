# The phone reports both ro.virtual_ab.enabled and compression.enabled as true.
P1_PATH := device/realme/RE5C86L1
PRODUCT_USE_DYNAMIC_PARTITIONS := true
PRODUCT_BUILD_SUPER_PARTITION := false
AB_OTA_UPDATER := true
# Recovery build scope only. Do not use this subset to generate an OTA package.
AB_OTA_PARTITIONS += boot init_boot vendor_boot

# Android 12L product config for compressed snapshots. Inherit it just once.
$(call inherit-product, $(SRC_TARGET_DIR)/product/virtual_ab_ota/compression.mk)

# Stock kernel modules and recovery inputs are kept separate.
# The final runtime overrides are applied by tools/repack.py to avoid duplicate module targets.
PRODUCT_COPY_FILES += $(call find-copy-subdir-files,*,$(P1_PATH)/prebuilt/platform,$(TARGET_COPY_OUT_VENDOR_RAMDISK))
PRODUCT_COPY_FILES += $(call find-copy-subdir-files,*,$(P1_PATH)/prebuilt/recovery,$(TARGET_COPY_OUT_RECOVERY)/root)
