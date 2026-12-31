// Execute the production DMA workers with deterministic clocks and channels.
// Inject the same USB transitions used by the real callbacks during a block.
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#define NOD_HOST_TEST 1
#define NOD_IO_TEST 1
#include "usb.c"

nod_t nod;
typedef int esp_err_t;
typedef int i2s_chan_handle_t;
enum { RX=1, TX=2, ESP_OK=0, ESP_FAIL=-1 };
#define ESP_ERROR_CHECK(expr) assert((expr)==ESP_OK)
#define pdMS_TO_TICKS(ms) (ms)
static int channel, starts, stops, frames, pauses, loads, heard;
static bool running, amp;
static uint32_t ms;
static jmp_buf finish;
static int64_t esp_timer_get_time(void) {return (int64_t)ms*1000;}
static void gpio_set_level(int pin, int v) {
    if (pin==GPIO_GATE_N) gpio_closed=v;
    else {assert(pin==GPIO_AMP_EN);amp=v;}
}
static int i2s_channel_preload_data(int c,const void *p,size_t n,size_t *loaded) {
    assert(c==TX && !running && !amp && n==6*2*BLOCK*sizeof(int32_t));
    for (size_t i=0;i<n;i++) assert(((const uint8_t *)p)[i]==0);
    *loaded=n;
    loads++;
    return ESP_OK;
}
static int i2s_channel_enable(int c) {
    assert(c==channel && !running && !nod.suspended && nod.mounted);
    assert(c==RX ? capture_wanted() && gpio_closed : playback_wanted() && !amp && loads==starts+1);
    starts++;
    frames=heard=0;
    running=true;
    return ESP_OK;
}
static int i2s_channel_disable(int c) {
    assert(c==channel && running && gpio_closed && !amp && !nod.permit);
    assert(heard);
    stops++;
    running=false;
    return ESP_OK;
}
static void vTaskDelay(int t) {
    ms+=t;
    assert(!running && !amp && !nod.permit && gpio_closed && !nod.gate_active);
    assert(pauses++<20);
    if (!starts) {
        assert(channel==RX && mic_locked());
        uint8_t unlock[32]={'N',2,5,0,'L','O','C','K'};
        assert(command(unlock,sizeof(unlock)));
    } else if (stops==1) {
        assert(nod.suspended);
        tud_resume_cb();
        assert(!nod.permit && (channel!=RX || !mic_locked()));
    } else if (stops==2) {
        if (channel==RX) {
            assert(mic_locked());
            uint8_t unlock[32]={'N',2,5,0,'L','O','C','K'};
            assert(command(unlock,sizeof(unlock)));
        } else {
            assert(!stream_depth(&nod.speaker));
            nod.spk_mute=false;
            nod.play_seq++;
        }
    } else {
        assert(stops==3 && !nod.mounted && mic_locked());
        longjmp(finish,1);
    }
}
static int i2s_channel_read(int c,void *p,size_t n,size_t *read,int timeout) {
    assert(c==RX && running && n==BLOCK*2 && timeout>0);
    assert(++frames<=80);
    ms++;
    memset(p,30,n);
    *read=n;
    if (frames<=61) assert(!nod.permit);
    else {assert(nod.permit && !gpio_closed && nod.gate_active);heard++;}
    if (frames==74) {
        if (starts==1) tud_suspend_cb(false);
        if (starts==2) {
            uint8_t lock[32]={'N',2,5,1,'L','O','C','K'};
            assert(command(lock,sizeof(lock)));
        }
        if (starts==3) tud_event_hook_cb(0,DCD_EVENT_BUS_RESET,true);
    }
    return ESP_OK;
}
static int i2s_channel_write(int c,const void *p,size_t n,size_t *written,int timeout) {
    assert(c==TX && running && n==BLOCK*8 && timeout>0);
    assert(++frames<=24);
    ms++;
    *written=n;
    if (frames<=6) assert(!amp);
    else {assert(amp && ((const int32_t *)p)[0]!=0);heard++;}
    int16_t buf[BLOCK];
    for(int i=0;i<BLOCK;i++) buf[i]=(i%2?1000:-1000);
    stream_push(&nod.speaker,buf,BLOCK);
    if (frames==18) {
        if (starts==1) tud_suspend_cb(false);
        if (starts==2) {nod.spk_mute=true;nod.play_seq++;}
        if (starts==3) tud_umount_cb();
    }
    return ESP_OK;
}
#include "../main/io.c"

int main(void) {
    mic_rx=RX;speaker_tx=TX;
    for (channel=RX;channel<=TX;channel++) {
        starts=stops=pauses=0;
        tud_mount_cb();
        nod.spk_gain=32768;
        nod.capturing=channel==RX;
        nod.playing=channel==TX;
        if (setjmp(finish)==0) {
            if (channel==RX) mic_worker(NULL);
            else speaker_worker(NULL);
            assert(0);
        }
        assert(starts==3 && stops==3 && !nod.dma_errors);
    }
    puts("PASS real DMA worker loops with simulated suspend, resume, rewarm, lock, mute, bus reset and TX silence preload");
    return 0;
}
