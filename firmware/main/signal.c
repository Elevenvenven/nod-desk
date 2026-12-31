#include "dsp.h"
#include <math.h>
#include <string.h>

_Static_assert((FIFO_LEN & (FIFO_LEN-1))==0, "Power-of-two PCM ring required");

// Allow the MEMS clock to settle on each new capture. A revoke takes
// effect on the first block, without waiting for the warm-up timer.
bool permission_tick(permission_t *p, bool request, uint32_t dt) {
    if (dt>10) dt=10;
    if (!request) {
        p->on_ms=0;
        return false;
    }
    if (p->on_ms<60) p->on_ms+=dt;
    return p->on_ms>=60;
}

int32_t level_q15(int16_t db256) {
    if (db256>=0) return 32768;
    if (db256 < -60*256) return 0;
    return (int32_t)(32768.f*powf(10.f,db256/(20.f*256.f))+.5f);
}

static int16_t sat(int32_t x,int32_t max) {
    return x>max ? max : (x < -max ? -max : x);
}

unsigned stream_depth(stream_t *s) {
    return (uint32_t)(s->written-s->read);
}

// Single producer owns written. Only the consumer retires samples. If the
// producer outruns the host, drop a whole block instead of overwriting live data.
void stream_push(stream_t *s, const int16_t *pcm, unsigned count) {
    uint32_t w=s->written;
    if (count>FIFO_LEN || w-s->read>FIFO_LEN-count) {
        s->dropped++;
        return;
    }
    for (unsigned i=0;i<count;i++) s->pcm[(w+i)&(FIFO_LEN-1)]=pcm[i];
    s->written=w+count;
}

void stream_discard(stream_t *s) {
    s->read=s->written;
    s->phase=0;
    s->primed=false;
}

static bool can_read(stream_t *s,unsigned n,unsigned need) {
    if (n>PREFILL*4) {
        s->dropped++;
        stream_discard(s);
        return false;
    }
    if (s->primed && n<need) {
        s->primed=false;
        s->underrun++;
        s->phase=0;
    }
    if (!s->primed && n>=PREFILL) s->primed=true;
    return s->primed;
}

unsigned capture_packet(stream_t *s,int16_t *dst,int32_t gain) {
    unsigned n=stream_depth(s);
    if (!can_read(s,n,BLOCK+1)) {
        memset(dst,0,BLOCK*sizeof(*dst));
        return BLOCK;
    }
    // USB async source. Limit the rate correction to one audio slot per packet.
    unsigned count=n>PREFILL+2*BLOCK ? 49 : n<PREFILL-2*BLOCK ? 47 : 48;
    uint32_t r=s->read;
    for (unsigned i=0;i<count;i++) {
        int16_t x=s->pcm[(r+i)&(FIFO_LEN-1)];
        dst[i]=sat(((int32_t)x*gain)/32768,32767);
    }
    s->read=r+count;
    return count;
}

void render_block(stream_t *s,int16_t *dst,int32_t gain) {
    unsigned n=stream_depth(s);
    if (!can_read(s,n,BLOCK+2)) {
        memset(dst,0,BLOCK*sizeof(*dst));
        return;
    }
    // Adaptive sink. Interpolate in Q16 and gently track clock skew instead
    // of periodically losing a frame or replaying stale PCM after a stall.
    int correction=((int)n-PREFILL)*2;
    if (correction>400) correction=400;
    if (correction< -400) correction=-400;
    const uint32_t step=65536+correction;
    uint32_t r=s->read, phase=s->phase;
    for (unsigned i=0;i<BLOCK;i++) {
        int32_t a=s->pcm[r&(FIFO_LEN-1)], b=s->pcm[(r+1)&(FIFO_LEN-1)];
        int32_t val=a+((int64_t)(b-a)*phase)/65536;
        val=(int32_t)((int64_t)val*gain*PLAY_LIMIT/(32768LL*32768));
        dst[i]=sat(val,PLAY_LIMIT);
        phase+=step;
        r+=phase>>16;
        phase&=65535;
    }
    s->phase=phase;
    s->read=r;
}
