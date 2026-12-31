#pragma once
#include <stdint.h>

// Kept freestanding: the descriptor tests compile and parse these exact bytes.
// Development VID/PID only. Obtain an assignment before shipping a product.
#define NOD_VID 0xcafe
#define NOD_PID 0x4d12
#define NOD_REV 0xC2
#define NOD_REPORT 32
#define DESC_U16(x) ((x)&255),(((x)>>8)&255)
#define NOD_AUDIO_LEN 242
#define NOD_CONFIG_LEN (9 + NOD_AUDIO_LEN + 32)
#define NOD_PLAY 1
#define NOD_CAPTURE 2
#define NOD_HID 3
#define FU_PLAY 2
#define FU_CAPTURE 6
#define CLOCK_PLAY 4
#define CLOCK_CAPTURE 8

static const uint8_t nod_dev[] = {
    18,1,0,2, 0xef,2,1,64, DESC_U16(NOD_VID), DESC_U16(NOD_PID), DESC_U16(0x0202),1,2,3,1
};

static const uint8_t nod_hid[] = {
    0x06,0x00,0xff, 0x09,1, 0xa1,1, 0x15,0, 0x26,0xff,0, 0x75,8,
    0x95,NOD_REPORT, 0x09,2, 0x81,2, 0x95,NOD_REPORT, 0x09,3, 0x91,2, 0xc0
};

#define AUDIO_CLOCK(id) 8,0x24,10,id,1,5,0,0
#define INPUT_TERM(id,type,clk,n,mask) 17,0x24,2,id,DESC_U16(type),0,clk,n,mask,0,0,0,0,0,0,0
#define OUTPUT_TERM(id,type,src,clk) 12,0x24,3,id,DESC_U16(type),0,src,clk,0,0,0
#define STREAM(ifc,label,terminal,ch,mask,ep,attr,packet) \
    9,4,ifc,0,0,1,2,0x20,label,   /* alternate 0: idle */ \
    9,4,ifc,1,1,1,2,0x20,label,   /* alternate 1: PCM */ \
    16,0x24,1,terminal,0,1,1,0,0,0,ch,mask,0,0,0,0, \
    6,0x24,2,1,2,16, \
    7,5,ep,attr,DESC_U16(packet),1, \
    8,0x25,1,0,0,0,0,0

static const uint8_t nod_config[] = {
    9,2,DESC_U16(NOD_CONFIG_LEN),4,1,0,0x80,250,   // Bus powered, 500 mA configured
    8,11,0,3,1,0,0x20,2,                         // UAC2 IAD
    9,4,0,0,0,1,1,0x20,2,
    9,0x24,1,0,2,4,DESC_U16(115),0,              // Class-specific AC including header
    AUDIO_CLOCK(CLOCK_PLAY),
    INPUT_TERM(1,0x0101,CLOCK_PLAY,2,3),
    18,0x24,6,FU_PLAY,1, 15,0,0,0, 0,0,0,0, 0,0,0,0,0,
    OUTPUT_TERM(3,0x0301,FU_PLAY,CLOCK_PLAY),
    AUDIO_CLOCK(CLOCK_CAPTURE),
    INPUT_TERM(5,0x0201,CLOCK_CAPTURE,1,0),
    14,0x24,6,FU_CAPTURE,5, 15,0,0,0, 0,0,0,0,0,
    OUTPUT_TERM(7,0x0101,FU_CAPTURE,CLOCK_CAPTURE),
    // Adaptive OUT: fractional playback resampling follows SOF. No implicit
    // feedback or dependence on an open microphone. IN varies by +/- one sample.
    STREAM(NOD_PLAY,4,1,2,3,0x01,0x09,196),
    STREAM(NOD_CAPTURE,5,7,1,0,0x82,0x05,98),
    9,4,NOD_HID,0,2,3,0,0,6,                    // Vendor page, not keyboard input
    9,0x21,0x11,1,0,1,0x22,DESC_U16(sizeof(nod_hid)),
    7,5,0x03,3,NOD_REPORT,0,8,
    7,5,0x83,3,NOD_REPORT,0,8,
};
_Static_assert(sizeof(nod_config)==NOD_CONFIG_LEN, "Unexpected configuration length");
