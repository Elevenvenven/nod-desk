#include "nod.h"
#include <stdio.h>
#include <string.h>
#ifdef NOD_HOST_TEST
#include "usb_mock.h"
#else
#include "driver/gpio.h"
#include "esp_mac.h"
#include "esp_pm.h"
#include "esp_private/usb_phy.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "tusb.h"
#include "device/dcd.h"
#endif

_Static_assert(CFG_TUD_AUDIO_FUNC_1_DESC_LEN==NOD_AUDIO_LEN,"Audio length mismatch");

static int16_t db_play=-6*256, db_record=0;
static char serial[20];

const uint8_t *tud_descriptor_device_cb(void) {return nod_dev;}
const uint8_t *tud_descriptor_configuration_cb(uint8_t index) {return index==0 ? nod_config : NULL;}
const uint8_t *tud_hid_descriptor_report_cb(uint8_t instance) {return instance==0 ? nod_hid : NULL;}

const uint16_t *tud_descriptor_string_cb(uint8_t index,uint16_t lang) {
    (void)lang;
    static uint16_t buf[40];
    const char *s[]={"","BenchLoop","Nod D1 C2",serial,"Nod Speaker","Nod Mic","Nod Display"};
    if (index==0) {buf[0]=0x0304; buf[1]=0x0409; return buf;}
    if (index>=sizeof(s)/sizeof(s[0])) return NULL;
    int n=strlen(s[index]);
    if (n>39) n=39;
    buf[0]=0x0302+2*n;
    for(int i=0;i<n;i++) buf[i+1]=(uint8_t)s[index][i];
    return buf;
}

// TinyUSB 0.18 resets the class drivers on BUS_RESET without invoking
// tud_umount_cb(). The hook may run in an ISR: stores only, no FIFO access.
static inline void revoke(void) {
    nod.mounted=false;
    nod.mic_unlocked=false;
    nod.playing=false;
    nod.capturing=false;
    nod.permit=false;
}
void tud_event_hook_cb(uint8_t port, uint32_t eventid, bool in_isr) {
    (void)port; (void)in_isr;
    if (eventid==DCD_EVENT_BUS_RESET) revoke();
}

void tud_umount_cb(void) {
    revoke();
    nod.generation++;
    nod.mic_seq++;
    nod.play_seq++;
}
void tud_mount_cb(void) {
    // Always start with alternate setting 0 and a fresh permission epoch.
    tud_umount_cb();
    nod.suspended=false;
    nod.mounted=true;
}
void tud_suspend_cb(bool wake) {
    (void)wake;
    nod.suspended=true;
    nod.permit=false;
    nod.generation++;
    nod.mic_seq++;
    nod.play_seq++;
}
void tud_resume_cb(void) {
    nod.generation++;
    nod.suspended=false;
}

bool tud_audio_set_itf_cb(uint8_t port,tusb_control_request_t const *r) {
    (void)port;
    if (r->wValue>1) return false;
    if (r->wIndex==NOD_CAPTURE) {
        nod.capturing=r->wValue!=0;
        nod.permit=false;
        nod.mic_seq++;
    } else if (r->wIndex==NOD_PLAY) {
        nod.playing=r->wValue!=0;
        nod.play_seq++;
    } else return false;
    return true;
}
bool tud_audio_set_itf_close_EP_cb(uint8_t port,tusb_control_request_t const *r) {
    (void)port;
    if (r->wIndex==NOD_CAPTURE) {
        nod.capturing=false;
        nod.permit=false;
    }
    if (r->wIndex==NOD_PLAY) nod.playing=false;
    return true;
}

bool tud_audio_get_req_entity_cb(uint8_t port,tusb_control_request_t const *r) {
    uint8_t id=r->wIndex>>8, ctl=r->wValue>>8;
    if ((r->wIndex&255)!=0 || (r->wValue&255)!=0) return false;
    uint8_t tmp[14]={0};
    uint16_t len=0;
    if (id==CLOCK_PLAY || id==CLOCK_CAPTURE) {
        if (ctl==1 && r->bRequest==1) { tmp[0]=0x80; tmp[1]=0xbb; len=4; }
        if (ctl==1 && r->bRequest==2) {
            tmp[0]=1;
            tmp[2]=tmp[6]=0x80; tmp[3]=tmp[7]=0xbb; // one fixed 48 kHz range
            len=14;
        }
        if (ctl==2 && r->bRequest==1) {tmp[0]=1;len=1;}
    } else if (id==FU_PLAY || id==FU_CAPTURE) {
        if (ctl==1 && r->bRequest==1) {tmp[0]=id==FU_PLAY ? nod.spk_mute : nod.mic_mute;len=1;}
        if (ctl==2 && r->bRequest==1) {
            uint16_t d=(uint16_t)(id==FU_PLAY ? db_play : db_record);
            tmp[0]=d;tmp[1]=d>>8;len=2;
        }
        if (ctl==2 && r->bRequest==2) {
            tmp[0]=1; tmp[3]=0xc4; tmp[7]=1;  // -60..0 dB, 1 dB steps
            len=8;
        }
    }
    return len && tud_audio_buffer_and_schedule_control_xfer(port,r,tmp,len);
}

bool tud_audio_set_req_entity_cb(uint8_t port,tusb_control_request_t const *r,uint8_t *buf) {
    (void)port;
    uint8_t id=r->wIndex>>8, ctl=r->wValue>>8;
    if ((r->wIndex&255)!=0 || (r->wValue&255)!=0 || r->bRequest!=1) return false;
    if ((id==CLOCK_CAPTURE || id==CLOCK_PLAY) && ctl==1 && r->wLength==4)
        return buf[0]==0x80 && buf[1]==0xbb && buf[2]==0 && buf[3]==0;
    if (id!=FU_PLAY && id!=FU_CAPTURE) return false;
    if (ctl==1 && r->wLength==1) {
        if (id==FU_PLAY) {nod.spk_mute=buf[0]!=0; nod.play_seq++;}
        else {nod.mic_mute=buf[0]!=0; nod.permit=false; nod.mic_seq++;}
        return true;
    }
    if (ctl==2 && r->wLength==2) {
        int16_t val=(int16_t)(buf[0]|buf[1]<<8);
        if (val>0 || val < -60*256) return false;
        if (id==FU_PLAY) {db_play=val; nod.spk_gain=level_q15(val);}
        else {db_record=val; nod.mic_gain=level_q15(val);}
        return true;
    }
    return false;
}

bool tud_audio_rx_done_post_read_cb(uint8_t port,uint16_t bytes,uint8_t fn,uint8_t ep,uint8_t alt) {
    (void)port; (void)fn; (void)ep; (void)alt;
    int16_t pcm[98],mono[49];
    if (bytes>sizeof(pcm) || bytes%4) {
        tud_audio_n_clear_ep_out_ff(0);
        return true;
    }
    unsigned count=tud_audio_read(pcm,bytes)/4;
    if (!playback_wanted()) return true;
    for (unsigned i=0;i<count;i++)
        mono[i]=(int16_t)(((int32_t)pcm[2*i]+pcm[2*i+1])/2);
    stream_push(&nod.speaker,mono,count);
    return true;
}

bool tud_audio_tx_done_pre_load_cb(uint8_t port,uint8_t fn,uint8_t ep,uint8_t alt) {
    (void)port; (void)fn; (void)ep; (void)alt;
    static uint32_t seq;
    int16_t pcm[49]={0};
    unsigned count=BLOCK;
    // Recheck host intent on every IN transfer, independently of the DMA task.
    if (!nod.permit || !capture_wanted() ||
        gpio_get_level(GPIO_GATE_N)!=0 || seq!=nod.mic_seq) {
        stream_discard(&nod.mic);
        seq=nod.mic_seq;
    } else count=capture_packet(&nod.mic,pcm,nod.mic_gain);
    return tud_audio_write(pcm,count*2)==count*2;
}

uint16_t tud_hid_get_report_cb(uint8_t itf,uint8_t id,hid_report_type_t type,uint8_t *buf,uint16_t len) {
    if (itf || id || type!=HID_REPORT_TYPE_INPUT || len<NOD_REPORT) return 0;
    telemetry(buf);
    return NOD_REPORT;
}
void tud_hid_set_report_cb(uint8_t itf,uint8_t id,hid_report_type_t type,uint8_t const *buf,uint16_t len) {
    if (!itf && !id && type==HID_REPORT_TYPE_OUTPUT) command(buf,len);
}

#ifndef NOD_HOST_TEST
static esp_pm_lock_handle_t active_cpu;

static void usb_loop(void *arg) {
    (void)arg;
    uint32_t last=0;
    bool boosted=false;
    for (;;) {
        tud_task_ext(5,false);
        // Change clocks only in task context. Keep the USB PHY and APB
        // clock alive during suspend so a host resume can still interrupt.
        bool active=nod.mounted && !nod.suspended;
        if (active!=boosted) {
            ESP_ERROR_CHECK(active ? esp_pm_lock_acquire(active_cpu) : esp_pm_lock_release(active_cpu));
            boosted=active;
        }
        uint32_t ms=esp_timer_get_time()/1000;
        if (ms-last>=125 && tud_mounted() && !tud_suspended() && tud_hid_ready()) {
            uint8_t data[NOD_REPORT];
            telemetry(data);
            tud_hid_report(0,data,sizeof(data));
            last=ms;
        }
    }
}

void usb_start(void) {
    const esp_pm_config_t pm={.max_freq_mhz=160,.min_freq_mhz=80,.light_sleep_enable=false};
    ESP_ERROR_CHECK(esp_pm_configure(&pm));
    ESP_ERROR_CHECK(esp_pm_lock_create(ESP_PM_CPU_FREQ_MAX,0,"nod-usb",&active_cpu));
    static usb_phy_handle_t phy;
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_efuse_mac_get_default(mac));
    snprintf(serial,sizeof(serial),"D1%02X%02X%02X%02X",mac[2],mac[3],mac[4],mac[5]);
    usb_phy_config_t cfg={
        .controller=USB_PHY_CTRL_OTG,.target=USB_PHY_TARGET_INT,.otg_mode=USB_OTG_MODE_DEVICE,
        .otg_speed=USB_PHY_SPEED_FULL
    };
    ESP_ERROR_CHECK(usb_new_phy(&cfg,&phy));
    tusb_rhport_init_t usb={.role=TUSB_ROLE_DEVICE,.speed=TUSB_SPEED_FULL};
    ESP_ERROR_CHECK(tusb_init(0,&usb) ? ESP_OK : ESP_FAIL);
    ESP_ERROR_CHECK(xTaskCreatePinnedToCore(usb_loop,"uac2",6144,NULL,19,NULL,0)==pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
}
#endif
