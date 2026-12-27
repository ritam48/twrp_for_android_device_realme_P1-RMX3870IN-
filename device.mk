# Realme P1 5G (RMX3870IN) recovery product
P1_PATH := device/realme/RE5C86L1

PRODUCT_USE_DYNAMIC_PARTITIONS := true
PRODUCT_BUILD_SUPER_PARTITION := false
AB_OTA_UPDATER := true
# Recovery-only partition set. Do not use this list to generate a ROM OTA.
AB_OTA_PARTITIONS += boot init_boot vendor_boot
$(call inherit-product, $(SRC_TARGET_DIR)/product/virtual_ab_ota/compression.mk)

# Stock PLATFORM and RECOVERY fragments have separate first-stage tables.
PRODUCT_COPY_FILES += $(call find-copy-subdir-files,*,$(P1_PATH)/prebuilt/platform,$(TARGET_COPY_OUT_VENDOR_RAMDISK))
PRODUCT_COPY_FILES += $(call find-copy-subdir-files,*,$(P1_PATH)/prebuilt/recovery,$(TARGET_COPY_OUT_RECOVERY)/root)
PRODUCT_COPY_FILES += $(call find-copy-subdir-files,*,$(P1_PATH)/recovery/root,$(TARGET_COPY_OUT_RECOVERY)/root)
