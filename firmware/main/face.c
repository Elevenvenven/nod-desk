#include "nod.h"
#include <string.h>

static void dot(uint16_t *r,int x,int y) {
    if ((unsigned)x<16 && (unsigned)y<12) r[y]|=(uint16_t)(1u<<(15-x));
}

static void bar(uint16_t *r,int x,int y,int width) {
    for (int i=0;i<width;i++) dot(r,x+i,y);
}

void draw_face(uint16_t *r,int mode,unsigned ms,bool wink,bool listen,int level) {
    memset(r,0,12*sizeof(*r));
    bool blink=(ms%4300)<125;
    if (listen && mode==CALL) {
        // A moving sound envelope, not a recording indicator.
        for (int i=0;i<7;i++) {
            int h=1+((level*(2+((i*11+ms/75)%5)))/165);
            if (h>5) h=5;
            for (int y=6-h;y<=5+h;y++) dot(r,1+2*i,y);
        }
        return;
    }
    // Speech input must not animate the mouth or override other statuses.
    if (listen) level=0;
    if (mode==CUSTOM) {
        for (int y=0;y<12;y++) r[y]=nod.custom[y];
        return;
    }
    if (mode==DONE) {
        for (int x=0;x<12;x++) {
            int y=x<4 ? x+4 : 12-x;
            bar(r,2+x,y,2);
            bar(r,2+x,y+1,2);
        }
        return;
    }
    int gaze=mode==THINK ? (int)((ms/750)%3)-1 : 0;
    for (int i=0;i<2;i++) {
        int x=3+8*i+gaze;
        if (mode==AWAY || blink || (i==1 && wink)) bar(r,x-1,5,4);
        else if (mode==FOCUS) {
            bar(r,x-1,3,4);
            bar(r,x,4,2); bar(r,x,5,2);
        } else if (mode==CALL) {
            bar(r,x-1,4,2); bar(r,x,3,2); bar(r,x+1,4,2);
        } else {
            for (int y=3;y<6;y++) bar(r,x,y,2);
        }
    }
    if (mode==CALL) {
        for(int i=0;i<3;i++) {
            bar(r,0,4+i,2); bar(r,14,4+i,2);
        }
        bar(r,11,8,4); dot(r,14,7); dot(r,11,9);
    }
    if (mode==THINK) {
        for (int i=0;i<3;i++) bar(r,4+i*3,i==(int)(ms/265%3)?8:9,2);
    } else if (mode==AWAY) {
        bar(r,6,8,4); bar(r,12,0,3); dot(r,13,1); bar(r,12,2,3);
    } else if (level>7) {
        int h=level>48?3:2;
        for (int y=0;y<h;y++) bar(r,6,8+y,4);
    } else if (mode==FOCUS) bar(r,6,9,4);
    else {
        bar(r,6,9,4); dot(r,5,8); dot(r,10,8);
    }
}

void pixels(const uint16_t *rows,uint8_t *pwm) {
    // D101 at top left is ROW1/COL16. PG1 address 0 is SW1/CS1.
    for(int i=0;i<192;i++) pwm[i]=(rows[i/16] & (1u<<(i%16))) ? 255 : 0;
}

// Protocol v2. Only the four visual commands are exposed to the AI tools.
// The guarded local controls below are not an authentication mechanism.
bool command(const uint8_t *b,unsigned n) {
    if (n!=NOD_REPORT || b[0]!='N' || b[1]!=2) return false;
    switch(b[2]) {
        case 1:
            if (b[3]>=CUSTOM) return false;
            nod.mode=b[3];
            break;
        case 2:
            if (b[3]>60) return false;
            nod.brightness=b[3];
            break;
        case 3:
            nod.wink++;
            break;
        case 4:
            for(int i=0;i<12;i++) nod.custom[i]=(uint16_t)(b[4+2*i]<<8 | b[5+2*i]);
            nod.mode=CUSTOM;
            break;
        case 5: // session only; no NVS write or power-loss window
            if (b[3]>1 || memcmp(b+4,"LOCK",4) || !nod.mounted || nod.suspended || nod.download) return false;
            if (nod.mic_unlocked!=(b[3]==0)) {
                nod.mic_unlocked=b[3]==0;
                nod.permit=false;
                nod.mic_seq++;
            }
            break;
        case 0x70: // explicit USB maintenance, locked and idle only
            if (b[3]!=NOD_REV || memcmp(b+4,"NOD-USB-ROM",11) || nod.mic_unlocked ||
                nod.download || nod.playing || nod.capturing ||
                nod.gate_active || !nod.mounted || nod.suspended) return false;
            nod.download=true;
            break;
        default: return false;
    }
    return true;
}

void telemetry(uint8_t *b) {
    memset(b,0,NOD_REPORT);
    b[0]='N'; b[1]=2; b[2]=nod.mode; b[3]=nod.brightness;
    b[4]=nod.permit | nod.capturing<<1 | nod.playing<<2 | nod.mic_mute<<3 |
          nod.spk_mute<<4 | nod.panel_ok<<5 | mic_locked()<<6 | nod.suspended<<7;
    b[5]=nod.level;
    b[6]=nod.gate_active<<2; // former NVS error/pending bits 0..1 reserved
    b[7]=NOD_REV;
    const uint32_t v[]={nod.speaker.underrun,nod.speaker.dropped,nod.mic.underrun,nod.mic.dropped,nod.i2c_errors,nod.dma_errors};
    for(unsigned i=0;i<6;i++) for(int j=0;j<4;j++) b[8+i*4+j]=(uint8_t)(v[i]>>(8*j));
}
