// Minimal host-side transport. No ESP peripheral, file, or USB access.
#pragma once
#ifdef NOD_TINYUSB_TEST
#include "tusb.h"
#include "device/dcd.h"
static bool gpio_closed=true;
static int gpio_get_level(int n) {return n==GPIO_GATE_N && gpio_closed;}
#else
#include "tusb_config.h"
enum {DCD_EVENT_BUS_RESET=1};
typedef struct { uint8_t bRequest; uint16_t wValue,wIndex,wLength; } tusb_control_request_t;
typedef enum { HID_REPORT_TYPE_INPUT=1, HID_REPORT_TYPE_OUTPUT=2 } hid_report_type_t;
static uint8_t answer[64];
static uint16_t length;
static bool gpio_closed=true;
static int16_t to_pc[49],from_pc[98];
static int gpio_get_level(int n) {return n==GPIO_GATE_N && gpio_closed;}
static bool tud_audio_buffer_and_schedule_control_xfer(uint8_t port,const tusb_control_request_t *r,void *src,uint16_t n) {
    (void)port;(void)r;
    assert(n<=sizeof(answer));
    length=n; memcpy(answer,src,n); return true;
}
static uint16_t tud_audio_read(void *buf,uint16_t n) {
    assert(n<=sizeof(from_pc)); memcpy(buf,from_pc,n);return n;
}
static uint16_t tud_audio_write(void *buf,uint16_t n) {
    assert(n<=sizeof(to_pc)); memcpy(to_pc,buf,n);length=n;return n;
}
static void tud_audio_n_clear_ep_out_ff(int fn) {(void)fn;}
#endif
