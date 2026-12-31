#include "nod.h"
#include <stdlib.h>
#include <string.h>
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "driver/i2s_pdm.h"
#include "esp_check.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static i2s_chan_handle_t mic_rx, speaker_tx;
static bool ready(void) {return nod.mounted && !nod.suspended;}

static void mic_worker(void *arg) {
    (void)arg;
    permission_t p={0};
    uint32_t generation=0, last=esp_timer_get_time()/1000;
    bool live=false, gate=false;
    uint32_t sequence=0;
    int32_t dc=0;
    while (true) {
        int16_t buf[BLOCK];
        size_t read=0;
        esp_err_t e=i2s_channel_read(mic_rx,buf,sizeof(buf),&read,20);
        uint32_t now=esp_timer_get_time()/1000;
        bool transfer=e==ESP_OK && read==sizeof(buf);
        if (!transfer) nod.dma_errors++;
        bool want=transfer && capture_wanted();
        if (generation!=nod.generation || sequence!=nod.mic_seq) {
            generation=nod.generation;
            sequence=nod.mic_seq;
            p=(permission_t){0};
        }
        if (gate!=want) {
            gpio_set_level(GPIO_GATE_N,want ? 0 : 1);
            gate=want;
            p=(permission_t){0};
            last=now;
        }
        nod.gate_active=gpio_get_level(GPIO_GATE_N)==0;
        bool send=permission_tick(&p,want && nod.gate_active,now-last);
        last=now;
        if (send!=live) {
            dc=0;
            live=send;
            // Don't reset the warm-up on the producer's own edge.
            sequence=++nod.mic_seq;
        }
        nod.permit=send;
        if (!send) continue;
        int peak=0;
        for(int i=0;i<BLOCK;i++) {
            // DC rejection and conservative voice boost, with headroom.
            dc+=((int32_t)buf[i]*256-dc)/96;
            int32_t y=((int32_t)buf[i]-dc/256)*3;
            if (y>32767) y=32767;
            if (y< -32767) y=-32767;
            buf[i]=(int16_t)y;
            if (abs(y)>peak) peak=abs(y);
        }
        if (peak/256>nod.level) nod.level=peak/256;
        stream_push(&nod.mic,buf,BLOCK);
    }
}

static void speaker_worker(void *arg) {
    (void)arg;
    uint32_t generation=0;
    int32_t dc=0;
    bool amp=false;
    while (true) {
        int16_t mono[BLOCK]={0};
        int32_t frame[2*BLOCK];
        size_t written=0;
        bool active=ready() && nod.playing && !nod.spk_mute;
        if (!active || generation!=nod.play_seq) {
            stream_discard(&nod.speaker);
            generation=nod.play_seq;
            dc=0;
        } else render_block(&nod.speaker,mono,nod.spk_gain);
        bool enable=active && nod.speaker.primed;
        if (enable!=amp) {
            gpio_set_level(GPIO_AMP_EN,enable);
            amp=enable;
        }
        int peak=0;
        for (int i=0;i<BLOCK;i++) {
            // The 15 mm speaker is intended for speech. Remove low frequency
            // energy, then re-limit after the high-pass transient.
            dc+=((int32_t)mono[i]*256-dc)/17;
            int32_t y=enable ? mono[i]-dc/256 : 0;
            if (y>PLAY_LIMIT) y=PLAY_LIMIT;
            if (y< -PLAY_LIMIT) y=-PLAY_LIMIT;
            frame[i*2]=frame[i*2+1]=y*65536;
            if (abs(y)>peak) peak=abs(y);
        }
        if (!(nod.permit && nod.capturing) && peak/128>nod.level) nod.level=peak/128;
        if (i2s_channel_write(speaker_tx,frame,sizeof(frame),&written,20)!=ESP_OK || written!=sizeof(frame)) {
            gpio_set_level(GPIO_AMP_EN,0);
            amp=false;
            nod.dma_errors++;
            stream_discard(&nod.speaker);
        }
    }
}

void io_start(void) {
    i2s_chan_config_t c=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
    c.dma_desc_num=6;
    c.dma_frame_num=BLOCK;
    ESP_ERROR_CHECK(i2s_new_channel(&c,NULL,&mic_rx));
    i2s_pdm_rx_config_t pdm={
        .clk_cfg=I2S_PDM_RX_CLK_DEFAULT_CONFIG(48000),
        .slot_cfg=I2S_PDM_RX_SLOT_PCM_FMT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_MONO),
        .gpio_cfg={.clk=GPIO_PDM_CLK,.din=GPIO_PDM_IN}
    };
    pdm.clk_cfg.dn_sample_mode=I2S_PDM_DSR_8S;
    pdm.slot_cfg.slot_mask=I2S_PDM_SLOT_LEFT;  // MK1 L/R to GND
    ESP_ERROR_CHECK(i2s_channel_init_pdm_rx_mode(mic_rx,&pdm));
    c.id=I2S_NUM_1;
    c.auto_clear=true;
    ESP_ERROR_CHECK(i2s_new_channel(&c,&speaker_tx,NULL));
    i2s_std_config_t i2s={
        .clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(48000),
        .slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT,I2S_SLOT_MODE_STEREO),
        .gpio_cfg={.bclk=GPIO_BCLK,.ws=GPIO_LRCLK,.dout=GPIO_DAC_IN,
                   .din=I2S_GPIO_UNUSED,.mclk=I2S_GPIO_UNUSED}
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(speaker_tx,&i2s));
    ESP_ERROR_CHECK(i2s_channel_enable(speaker_tx));
    ESP_ERROR_CHECK(i2s_channel_enable(mic_rx));
    ESP_ERROR_CHECK(xTaskCreatePinnedToCore(mic_worker,"pdm-in",4096,NULL,17,NULL,1)==pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
    ESP_ERROR_CHECK(xTaskCreatePinnedToCore(speaker_worker,"i2s-out",4096,NULL,16,NULL,1)==pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
}
