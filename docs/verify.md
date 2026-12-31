# 复现 C1

工程与工厂输出都已纳入仓库。看板、编辑电路或下载模型均不需要专有服务。

## 硬件

使用 KiCad 10 打开 [工程](../hardware/BL-D1.kicad_pro)，加载官方标准符号、封装库和工程内的本地库。生产数据用 10.0.9 导出。以下命令在项目根目录运行。

```sh
kicad-cli sch erc --severity-all --exit-code-violations -o erc-report.txt hardware/BL-D1.kicad_sch
kicad-cli pcb drc --severity-all --exit-code-violations -o drc-report.txt hardware/BL-D1.kicad_pcb
python -m pip install -r tools/requirements.txt
python tools/verify.py
python tools/inspect_fab.py
python mechanical/case.py
python mechanical/magnetic.py
python tools/pack.py
python tools/check_kits.py
```

Python 工具另需系统的 Cairo 运行库。校验器检查的是本次导出的 C1 快照，读取 XML 网表、板级清单、Gerber、钻孔、BOM、坐标及基础固件引脚。它会刷新报告。修改原理图或 PCB 后先在 KiCad 同步并重新导出所有相关文件，更新贴片库角度与验证基线，不能只替换 Gerber。结构件脚本读取 [board.json](../hardware/board.json)，仅在器件坐标和封装包络同步后有效。

可选装配渲染使用 Node.js 22、Three.js 0.181.2、Playwright 1.56.1 和 Chromium。先运行上面的结构与铜层脚本，再执行下列命令。中文纸卡需要本机 Noto Sans CJK SC。

```sh
npm install --no-save --no-package-lock three@0.181.2 playwright@1.56.1
npx playwright install chromium
node mechanical/showcase.cjs
node tools/print.cjs
```

打印工具读取 [装配页面](assembly.html)，验证四张纸卡尺寸、十个贴装标记和 M1 坐标后输出 [A4 手册](Nod-assembly.pdf)。如只需检查已下载的套件，可直接运行 `python tools/check_kits.py`。该工具从 ZIP 重新载入实际 STL，检查几何、螺钉通道与四枚磁铁的双面限位，不能据此推断吸附力。

## 基础固件

保留与 C1 共用的 13 路信号。C1 新增的 GPIO4、5、6 尚未由固件使用。程序不包含电脑端 AI、录音上传或联网逻辑。使用支持 tarfile 安全解包的 Python、ESP-IDF 5.5.2 和 TinyUSB 0.18.0。在已加载 ESP-IDF 的 POSIX 终端中运行。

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
```

测试覆盖描述符、虚拟 USB 枚举、10,000 帧双向传输、256 组门控条件、挂起和重连。实际 USB 主机、音频质量、功耗、隐私指示与传感器读数均需首件复测。

板上没有 BOOT 和 RESET 按钮。首次烧录优先使用 ESP32-S3 原生 USB ROM 下载模式。若需要手动进入，在断电时用治具将 TP21（GPIO0）与 TP11（GND）短接，接入 USB 进入 ROM 后释放。先核对下载设备和目标芯片，烧录完成后断开治具并重新上电。擦除 NVS 会清掉锁定设置。

[回到项目](../README.md)
