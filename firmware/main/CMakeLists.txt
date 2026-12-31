set(TINY "$ENV{NOD_TINYUSB}/src")
if(NOT EXISTS "${TINY}/tusb.c")
    message(FATAL_ERROR "Set NOD_TINYUSB to a TinyUSB 0.18.0 checkout. See fetch.py")
endif()
set(DWC "${TINY}/portable/synopsys/dwc2")
idf_component_register(
    SRCS main.c io.c usb.c signal.c face.c
         "${TINY}/tusb.c" "${TINY}/common/tusb_fifo.c"
         "${TINY}/device/usbd.c" "${TINY}/device/usbd_control.c"
         "${TINY}/class/audio/audio_device.c" "${TINY}/class/hid/hid_device.c"
         "${DWC}/dcd_dwc2.c" "${DWC}/dwc2_common.c"
    INCLUDE_DIRS "." "${TINY}"
    PRIV_REQUIRES esp_driver_gpio esp_driver_i2s esp_driver_i2c usb esp_timer esp_hw_support nvs_flash
)
