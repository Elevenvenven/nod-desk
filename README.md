# Nod · 东小杏

**一块会眨眼的 USB-C 工位牌**　｜　石佚  ·  YI SHI　｜　BL-D1 Rev C1

A button-free USB-C desk companion with a 16 × 12 amber face, a segmented RGB bar, USB audio, environmental sensors and a removable magnetic back. Designed by Yi Shi. **Hardware prototype. No physical bring-up yet.**

<p align="center">
  <img src="media/Nod-angle.png" width="48%" alt="东小杏 C1 桌面立式工位牌">
  <img src="media/Nod-M1-wall.png" width="48%" alt="东小杏 C1 磁吸在钢制工位隔板上">
</p>

上面是 CAD 装配渲染。配色、烟色透光膜、像素表情和灯条点亮效果用于说明设计意图。实物尚未制造，当前基础固件未驱动 C1 新增的灯条和传感器。

## 桌立和磁吸共用一块板

[**M1 磁吸背架**](docs/magnetic.md)用四颗 M3 尼龙螺钉，沿用工牌角孔。四枚 Ø15 × 3 mm 圆片磁铁封在两件绝缘打印件之间。把工牌从钢制隔板取下来，可以直接放回桌面底座。磁铁、防滑垫和螺钉需另购。吸附力、抗滑和线缆拉力尚未实测。

| 下载 | 怎么用 |
| --- | --- |
| [嘉立创 PCB 与贴片套件](kits/Nod-C1-JLC.zip) | 先解压外层，再分别使用里面的 Gerber ZIP、BOM 和 CPL |
| [C1 桌面与 M1 磁吸打印套件](kits/Nod-C1-M1-print.zip) | 6 个 STL，按 PRINT.csv 中的数量和用途选择。尺寸单位为毫米 |
| [A4 装配手册与工位纸卡](docs/Nod-assembly.pdf) | 第 2 页核贴装极性，第 3 页核实寸孔位和试挂记录，第 4 页裁切四张状态卡 |
| [磁吸安装与首件试验](docs/magnetic.md) · [文件校验值](kits/SHA256SUMS) | 装背架用 M3 × 25，只装正面板用 M3 × 12 |

<p align="center">
  <img width="48%" src="media/Nod-M1-back.png" alt="装上背架后可直接插回底座">
  <img width="48%" src="media/Nod-M1-parts.png" alt="磁吸背架、封装圆片和防滑贴分解图">
</p>

## 放在工位上

| 场景 | 板上做了什么 |
| --- | --- |
| 隔着桌子看进度 | 192 颗琥珀色 LED 显示表情。12 段 RGB 有独立恒流通道，可以把一小时分成 12 个五分钟格。顶部空闲、专注、通话灯单独保留。 |
| 在电脑上说话和听声音 | 单根 USB-C 供电和传输数据。板载顶部进声数字麦克风、单声道功放和贴片扬声器。红灯和麦克风信号门共用使能节点。 |
| 天色变暗或桌前有物体靠近 | VCNL4040 读取环境光和红外反射，没有摄像头。SHT40 用于观察桌边温湿度趋势。 |
| 调试时突然重启 | INA219 跨接 50 mΩ 采样电阻，给输入电压和电流留下观察点。25 个贯通测点可从背面接触。 |
| 拔线去实验室 | 底座能插一张写了返回时间的纸卡，正面两格浅盘能放拆下的螺丝。 |

<p align="center">
  <img width="48%" src="media/Nod-note.png" alt="断电后可见的纸卡示例">
  <img width="48%" src="media/Nod-bare.png" alt="未装面板的 C1 器件布局示意">
</p>

## 工程入口

- [KiCad 10 工程](hardware/BL-D1.kicad_pro) · [原理图](hardware/BL-D1.kicad_sch) · [PCB](hardware/BL-D1.kicad_pcb) · [正面](media/PCB-front.png) · [背面](media/PCB-back.png)
- [嘉立创下单与装配说明](docs/build.md) · [Gerber 压缩包](manufacturing/BL-D1-C1-Gerber.zip) · [BOM](manufacturing/BL-D1-BOM.csv) · [贴片坐标](manufacturing/BL-D1-CPL.csv)
- [结构件和参数化源文件](mechanical/) · [装配分解图](media/Nod-exploded.png) · [原色面板](media/Nod-plain.png) · [装饰贴花 PDF](mechanical/Nod-transfers.pdf)
- [引脚、上电检查与功能边界](docs/hardware.md) · [基础固件源码](firmware/) · [复现与验证](docs/verify.md)

## 样机进度

| 检查项 | Rev C1 |
| --- | --- |
| 原理图与 PCB | [ERC](hardware/ERC.txt) 0 错误、0 警告，[DRC](hardware/DRC.txt) 0 违规、0 未连接、0 封装错误 |
| 制造导出 | [交叉检查](hardware/release-check.txt)覆盖 34 行 BOM、284 个正面贴装位、811 个顶层钢网开口、4 层铜与钻孔 |
| 结构 | [4 个桌面模型](mechanical/dimensions.json)和 [2 个磁吸背架模型](mechanical/M1.json)均为闭合网格，14 + 12 组名义干涉检查通过 |
| 固件 | 保留基础 USB 音频、麦克风门控、点阵与状态灯源码。C1 辅助总线、RGB 与传感器尚待实板调试 |
| 实物 | 待厂商核料及工艺确认、首件焊接、上电、USB 枚举、光学与声学测试 |

**下单前先读 [工艺要求](docs/build.md)。** 这块板含盘中孔，需要树脂塞孔并电镀盖帽。请在贴装预览中复核极性和方向，避免使用默认开孔工艺。麦克风信号启用时才亮红灯，需要物理隔离时请拔掉 USB。

## 署名

石佚  ·  YI SHI。东小杏形象、银杏发卡与署名字形用于本工位牌。仓库公开供查看，项目没有另行授予开源许可证。第三方库与器件资料保留各自的许可和权利。参见 [来源说明](NOTICE.md)。
