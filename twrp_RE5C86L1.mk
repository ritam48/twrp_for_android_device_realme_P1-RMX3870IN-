# Local TWRP test product for the Indian RMX3870. This builds recovery only.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/base.mk)
$(call inherit-product, vendor/twrp/config/common.mk)
$(call inherit-product, device/realme/RE5C86L1/device.mk)

PRODUCT_DEVICE := RE5C86L1
PRODUCT_NAME := twrp_RE5C86L1
PRODUCT_BRAND := realme
PRODUCT_MANUFACTURER := realme
PRODUCT_MODEL := RMX3870
