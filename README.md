# Nod · 东小杏

**石佚  ·  YI SHI**　/　BL-D1 Rev C3　/　单根 USB-C，无操控按钮

Nod 是一块能放在桌上、也能吸在钢制隔板上的工位牌。上半部是 16 × 12 像素表情、状态灯和 USB 音频。下半部给返回时间和名片留了独立位置。电脑端的 AI 负责交互，板上不运行大模型。

<p align="center">
  <img src="media/Nod-angle.png" width="48%" alt="东小杏 C3 桌面版，左下 NFC，右下电子纸">
  <img src="media/Nod-M3-wall.png" width="48%" alt="东小杏 C3 在钢制机柜上的效果">
</p>

**硬件工程首样，等待工厂审单和实物验证。** 图片是 CAD 渲染，屏幕内容、标签图案和灯效为示意。保留 C2 基础固件源码，C3 新增的电子纸、六轴和背光还没有驱动。NFC 使用独立的被动标签，可用手机写入短网址。

## 下单入口

| 顺序 | 文件 | 用法 |
| --- | --- | --- |
| 1 | [嘉立创 C3 制板与贴片套件](kits/Nod-C3-JLC.zip) · [下单卡](docs/ORDER-C3.txt) | 解压一次。上传内层 Gerber ZIP、BOM 和 CPL 两份 CSV。四层 100 × 138 mm，46 种、330 处，均为正面贴装 |
| 2 | [打印套件](kits/Nod-C3-M3-print.zip) · [五金表](docs/magnetic.md) | 6 种 STL 按 PRINT.csv 选打印数量。桌面无背架用 6 套 M3 × 12，磁吸背架用 6 套 M3 × 25 |
| 3 | [另购件和装配顺序](docs/build.md) · [五页 A4 手册](docs/Nod-assembly.pdf) | 另购 2.13 英寸 V4 黑白裸屏、绝缘背胶、Ø22 抗金属 NFC 成品标签、扩散膜。磁吸版还要 6 枚磁铁和垫片 |
| 4 | [首件验收](docs/c3.md) · [校验值](kits/SHA256SUMS) | 审核贴片确认图，先打小批首件。烧录和整机装配单独完成 |

**付款前先核料。** [MK1 已停产](https://www.st.com/en/mems-and-sensors/mp34dt05-a.html)，请确认 [C2688664](https://jlcpcb.com/partdetail/STMicroelectronics-MP34DT05TRA/C2688664) 能备齐，且工厂接受四颗 [C5149201 反装灯](https://jlcpcb.com/partdetail/SK6812MINI-E/C5149201)、扬声器和 J2 同单贴装。指定 3313 叠层、沉金、POFV 盘中孔树脂填平盖铜。不要默认替换物料。仓库不代表已锁料或通过工厂审核。

## C3 增加的硬件

| 需求 | 设计与边界 |
| --- | --- |
| 拔线后保留离席信息 | 2.13 英寸 250 × 122 黑白电子纸。升压、关断开关和 24P 翻盖座均随板贴。裸屏回流后插入，内容更新有赖后续固件 |
| 手机轻触取名片 | 正面独立 NTAG213 抗金属标签，可脱机读网址。没有读卡器，不获取访客信息 |
| 感知工牌朝向和移动 | LSM6DS3TR-C 三轴加速度计和三轴陀螺仪，接辅助 I²C。可用于放置姿态感知，没有设置敲击控制 |
| 把状态投到背后的隔板 | 四颗独立 RGB 从正面反装，穿过四个内铣窗向后发光。背架避开光路。上电默认关闭，实际光斑和亮度待测 |

<p align="center">
  <img width="48%" src="media/Nod-M3-back.png" alt="六点背架与下沿四颗背光">
  <img width="48%" src="media/Nod-M3-parts.png" alt="可拆卸背架分解图">
</p>

## 共同功能与文件

- 保留 192 个琥珀色像素、12 段 RGB 灯条、独立忙闲灯、数字麦克风和单声道扬声器。麦克风信号通路默认关闭，红灯与通路使能联动。红灯无法指示电脑是否保存录音。
- 板上还保留环境光和红外反射、温湿度、USB 输入电压电流检测，以及 25 个背面测点。基础固件功能范围见[电路和引脚](docs/hardware.md)及[复现步骤](docs/verify.md)。
- [KiCad 10 工程](hardware/BL-D1.kicad_pro) · [电气检查](hardware/ERC.txt) · [PCB 检查](hardware/DRC.txt) · [制造文件检查](hardware/release-check.txt) · [铜层检查](hardware/fabrication-check.txt)
- [Gerber](manufacturing/BL-D1-C3-Gerber.zip) · [BOM](manufacturing/BL-D1-BOM.csv) · [CPL](manufacturing/BL-D1-CPL.csv) · [结构参数](mechanical/dimensions.json) · [装配分解图](media/Nod-exploded.png) · [装饰贴花](mechanical/Nod-transfers.pdf)
- [C2 存档](https://github.com/Elevenvenven/nod-desk/tree/071c10008269e8bd31455238fe46e1a2105bd58a) 包含原 100 × 80 mm 版本。勿与 C3 的坐标、外壳或套件混用。

东小杏、银杏发卡和署名字形用于本工位牌。仓库公开供查看，项目未另行授予开源许可证。[来源和权利说明](NOTICE.md)
