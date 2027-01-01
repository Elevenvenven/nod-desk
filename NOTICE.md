# Attribution and references

Nod · 东小杏 is a personal hardware project by 石佚 · Yi Shi. The authored portrait, ginkgo pin, signature strokes and desk accessories are part of this project. No project-wide reuse license is granted here. Third-party resources remain subject to their own licenses.

## Libraries

- The PCB includes footprints from the [KiCad Libraries](https://www.kicad.org/libraries/license/), maintained by the KiCad library team and contributors. The local ESP32-S3-WROOM-1_edge footprint is adapted from RF_Module/ESP32-S3-WROOM-1 with edge antenna clearance and thermal holes represented by board vias. That derived library footprint retains [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) with the KiCad library exception.
- The firmware builds against [ESP-IDF 5.5.2](https://github.com/espressif/esp-idf/tree/v5.5.2) and [TinyUSB 0.18.0](https://github.com/hathach/tinyusb/tree/0.18.0). Fetch these separately. A copy of either upstream SDK is not included.
- Placement orientations refer to published component library pad positions. Check [JLCPCB assembly placement](https://jlcpcb.com/help/article/how-to-check-and-confirm-parts-placement-before-assembly) for the current order. Stock, price and factory acceptance can change.

## Electrical references

| Function | Original documentation |
| --- | --- |
| Controller | [Espressif ESP32-S3 schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) |
| Power | [TPS22917](https://www.ti.com/lit/ds/symlink/tps22917.pdf), [TLV62569](https://www.ti.com/lit/ds/symlink/tlv62569.pdf), [INA219](https://www.ti.com/lit/ds/symlink/ina219.pdf) |
| Amber and RGB LEDs | [IS31FL3733](https://www.lumissil.com/assets/pdf/core/IS31FL3733_DS.pdf), [IS31FL3237](https://www.lumissil.com/assets/pdf/core/IS31FL3237_DS.pdf), [C601699 RGB package](https://jlcpcb.com/partdetail/TOGIALED-TJ_S3528UG2W9TLCCYRGBA5/C601699) |
| Optical and climate sensing | [VCNL4040](https://www.vishay.com/docs/84274/vcnl4040.pdf), [SHT4x](https://sensirion.com/media/documents/33FD6951/6A7C10A0/HT_DS_Datasheet_SHT4x_V7.3.pdf) |
| Audio | [MP34DT05-A](https://www.st.com/resource/en/datasheet/mp34dt05-a.pdf), [SN74LVC1G125](https://www.ti.com/lit/ds/symlink/sn74lvc1g125.pdf), [MAX98357A](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf), [FS-1540](https://jlcpcb.com/partdetail/Fuet-FS1540/C482341) |

## C3 device drawings

The C3 board uses project-local land patterns for [J2](https://datasheet.lcsc.com/datasheet/pdf/7cd1e6a0f18de5254cb39d90ed55063c.pdf), [L2](https://datasheet.lcsc.com/datasheet/pdf/aef54652dd45bb3b7212064007ae4354.pdf), [U12](https://www.st.com/resource/en/datasheet/lsm6ds3tr-c.pdf) and [D313–D316](https://datasheet.lcsc.com/datasheet/pdf/0907a34a701b4aef568078003f6e9eae.pdf). The [V4 display](https://files.waveshare.com/upload/4/4e/2.13inch_e-Paper_V4_Specification.pdf) and [on-metal tag](https://rfid.averydennison.com/content/dam/rfid/en/products/rfid-products/data-sheets/datasheet-Circus-On-Metal.pdf) are separate accessories. No third-party datasheets are bundled.
