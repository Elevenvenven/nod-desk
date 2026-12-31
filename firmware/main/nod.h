#pragma once
#include "dsp.h"
#include "descriptors.h"

typedef enum {FREE, FOCUS, CALL, AWAY, THINK, DONE, CUSTOM, N_MODES} mode_t_nod;
enum {
    GPIO_PDM_CLK=1, GPIO_PDM_IN=2, GPIO_BCLK=9, GPIO_LRCLK=10, GPIO_DAC_IN=11, GPIO_AMP_EN=12,
    GPIO_SDA=13, GPIO_SCL=14, GPIO_PANEL_EN=21, GPIO_FREE=47, GPIO_BUSY=48, GPIO_CALL=37,
    GPIO_GATE_N=38
};
typedef struct {
    stream_t mic, speaker;
    _Atomic bool mounted, suspended, playing, capturing, permit, mic_mute, spk_mute, panel_ok;
    // A zero-initialized device is locked. Never persist microphone consent.
    _Atomic bool mic_unlocked, gate_active, download;
    _Atomic int mic_gain, spk_gain, level, mode, brightness;
    _Atomic uint32_t wink, generation, mic_seq, play_seq;
    _Atomic uint16_t custom[12];
    _Atomic uint32_t i2c_errors, dma_errors;
} nod_t;

extern nod_t nod;
static inline bool mic_locked(void) {
    return !nod.mic_unlocked || nod.download;
}
static inline bool capture_wanted(void) {
    return nod.mounted && !nod.suspended && nod.capturing && !nod.mic_mute && !mic_locked();
}
static inline bool playback_wanted(void) {
    return nod.mounted && !nod.suspended && nod.playing && !nod.spk_mute && !nod.download;
}
// Status tells a visitor what the owner selected. The red MIC lamp has its
// own hardware signal and must never be interpreted as a meeting detector.
static inline int status_lamp(int mode) {
    if (mode==FREE || mode==DONE) return GPIO_FREE;
    if (mode==FOCUS || mode==THINK) return GPIO_BUSY;
    if (mode==CALL) return GPIO_CALL;
    return -1;
}
void usb_start(void);
void io_start(void);
void draw_face(uint16_t *rows, int mode, unsigned ms, bool wink, bool listen, int level);
void pixels(const uint16_t *rows, uint8_t *pwm);
bool command(const uint8_t *buf, unsigned size);
void telemetry(uint8_t *buf);
