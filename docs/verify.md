# 复现 C3

工程与工厂输出都已纳入仓库。看板、编辑电路或下载模型均不需要专有服务。

## 硬件

使用 KiCad 10 打开 [工程](../hardware/BL-D1.kicad_pro)，加载官方标准符号、封装库和工程内的本地库。生产数据用 10.0.9 导出。以下命令在项目根目录运行。

```sh
kicad-cli sch erc --severity-all --exit-code-violations -o erc-report.txt hardware/BL-D1.kicad_sch
kicad-cli pcb drc --severity-all --exit-code-violations -o drc-report.txt hardware/BL-D1.kicad_pcb
python -m pip install -r tools/requirements.txt
python tools/export_c3.py
python tools/verify.py
python tools/inspect_fab.py
python mechanical/case.py
python mechanical/magnetic.py
python tools/pack.py
python tools/check_kits.py
```

Python 工具另需系统的 Cairo 运行库。请在工程副本中运行。export_c3.py 会从 KiCad 重新导出网表、制板和贴片文件，使用 board.json 中的 C3 采购表及核定的贴片角补偿。修改元件、坐标或封装后需先同步采购表并核对贴片库原点。校验器检查的是本次导出的 C3 快照，读取 XML 网表、板级清单、Gerber、作业文件、填孔盖帽标志、钻孔、BOM、坐标及基础固件引脚。它会刷新报告。修改原理图或 PCB 后先在 KiCad 同步并重新导出所有相关文件，更新贴片库角度与验证基线，不能只替换 Gerber。结构件脚本读取 [board.json](../hardware/board.json)，仅在器件坐标和封装包络同步后有效。

可选装配渲染使用 Node.js 22、Three.js 0.181.2、Playwright 1.56.1 和 Chromium。先运行上面的结构与铜层脚本，再执行下列命令。中文纸卡需要本机 Noto Sans CJK SC。

```sh
npm install --no-save --no-package-lock three@0.181.2 playwright@1.56.1
npx playwright install chromium
node mechanical/showcase.cjs
node tools/print.cjs
```

打印工具读取 [装配页面](assembly.html)，验证两张纸卡尺寸、M3 坐标和 25 个背视测点后输出 [A4 手册](Nod-assembly.pdf)。如只需检查已下载的套件，可直接运行 `python tools/check_kits.py`。该工具从 ZIP 重新载入实际 STL，检查几何、螺钉通道与六枚磁铁的双面限位，不能据此推断吸附力。

## 基础固件

C3 未新增驱动。下述 C2 文件名保留，供共用电路的基础固件测试。沿用 13 路基础信号，GPIO4/5 在启动时尝试关闭 INA219 连续采样。GPIO6 的 RGB 使能由硬件下拉关闭。程序不包含电脑端 AI、录音上传或联网逻辑。使用支持 tarfile 安全解包的 Python、ESP-IDF 5.5.2 和 TinyUSB 0.18.0。在已加载 ESP-IDF 的 POSIX 终端中运行。

```sh
cd firmware
export NOD_TINYUSB="$(python fetch.py)"
idf.py set-target esp32s3
idf.py build
```

可用主机 C 编译器执行离线测试，无需接板。下列命令仍在 firmware 目录中运行，沿用上一步的 NOD_TINYUSB。

```sh
mkdir -p build
cc -std=c11 -O2 -Wall -Wextra -Werror -Imain -Itests tests/native.c main/signal.c main/face.c -lm -o build/nod_test
build/nod_test build/descriptors.bin
sh tests/stack.sh
python tests/check_mic.py --self-test
```

测试覆盖描述符、虚拟 USB 枚举、10,000 帧双向传输、256 组门控条件、挂起和重连。实际 USB 主机、音频质量、功耗、隐私指示与传感器读数均需首件复测。

板上没有 BOOT 和 RESET 按钮。首次烧录优先使用 ESP32-S3 原生 USB ROM 下载模式。若需要手动进入，在断电时用治具将 TP21（GPIO0）与 TP11（GND）短接，接入 USB 进入 ROM 后释放。先核对下载设备和目标芯片，烧录完成后断开治具并重新上电。如需制作用于空白首板的合并镜像，可在完成以上构建和原生测试后，于 firmware 目录运行以下离线命令。

```sh
mkdir -p flash
(cd build && esptool.py --chip esp32s3 merge_bin -o ../flash/Nod-D1-C2.bin --flash_mode dio --flash_freq 40m --flash_size 8MB 0x0 bootloader/bootloader.bin 0x8000 partition_table/partition-table.bin 0x10000 nod.bin)
python tests/verify.py
```

合并镜像从 0x0 写入。仅用于本型号 ESP32-S3 N8 空白首板，避免覆盖已有数据。锁麦不依赖 NVS。下次上电或 USB 重新枚举时必须重新授权。

## 锁麦验收

仅在获准测试的电脑和本人的 C3 首件上操作。先关闭所有可能已打开麦克风的程序，避免解除锁定时其他应用立即采集。安装 Python hidapi 后，在 firmware 目录先看状态。

```sh
python -m pip install hidapi
python tests/check_mic.py status
```

- 未授权时应有 `locked=1 gate=0 permit=0`。锁定状态下打开录音流仍应无声，MIC 灯灭。关掉录音流。
- 获准后运行 `python tests/check_mic.py unlock`，先确认通路仍关闭。再用系统录音软件选择 Nod Mic 打开未静音输入。MIC 灯应亮，预热后 `status` 应返回 `locked=0 gate=1 permit=1`。
- 运行 `python tests/check_mic.py lock`，确认状态回到锁定、指示灯灭、录音流静音。关闭录音软件，再试一次重插。命令只操作 HID，无录音、上传或身份认证。若读回失败或设备状态未知，请拔线。

[回到项目](../README.md)
