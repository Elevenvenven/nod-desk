#!/bin/sh
# Run from firmware/. Set NOD_TINYUSB to the directory printed by fetch.py.
set -eu
u="$NOD_TINYUSB/src"
mkdir -p build
cc -std=c11 -O1 -g -Wall -Wextra -Werror -fsanitize=undefined -fsanitize-undefined-trap-on-error \
    -Imain -Itests tests/workers.c main/signal.c main/face.c -lm -o build/test-workers
build/test-workers
cc -std=c11 -O1 -g -Wall -Wextra -Werror -fsanitize=undefined -fsanitize-undefined-trap-on-error \
    -DCFG_TUSB_CONFIG_FILE='"stack_config.h"' -Imain -Itests -I"$u" \
    tests/stack.c main/signal.c main/face.c "$u/tusb.c" "$u/common/tusb_fifo.c" \
    "$u/device/usbd.c" "$u/device/usbd_control.c" "$u/class/audio/audio_device.c" \
    "$u/class/hid/hid_device.c" -lm -o build/test-stack
build/test-stack
