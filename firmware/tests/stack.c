// Host initiates real TinyUSB 0.18 control, isochronous and interrupt transfers.
// Only the physical USB controller, audio clocks and gate feedback are simulated.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define NOD_HOST_TEST 1
#define NOD_TINYUSB_TEST 1
#include "usb.c"
#include "device/dcd.h"

nod_t nod={.mic_gain=32768,.spk_gain=16423,.brightness=32};
typedef struct {
    uint8_t *buf;
    unsigned max;
    bool pending;
} slot_t;
static slot_t slot[256];
static int opened[256];
static uint8_t reply[512];
static unsigned now;
uint32_t tusb_time_millis_api(void){return now;}
bool dcd_init(uint8_t r,const tusb_rhport_init_t *c){return !r && c->role==TUSB_ROLE_DEVICE;}
void dcd_int_enable(uint8_t r){(void)r;}
void dcd_int_handler(uint8_t r){(void)r;}
void dcd_int_disable(uint8_t r){(void)r;}
void dcd_remote_wakeup(uint8_t r){(void)r;}
void dcd_sof_enable(uint8_t r,bool enable){(void)r;(void)enable;}
void dcd_edpt_stall(uint8_t r,uint8_t ep){
    fprintf(stderr,"Unexpected stall on %u/%02x\n",r,ep);abort();
}
void dcd_edpt_clear_stall(uint8_t r,uint8_t ep){(void)r;(void)ep;}
void dcd_edpt_close_all(uint8_t r){assert(!r);memset(opened,0,sizeof(opened));memset(slot,0,sizeof(slot));}
bool dcd_edpt_open(uint8_t r,tusb_desc_endpoint_t const *d){
    assert(!r);
    opened[d->bEndpointAddress]=tu_edpt_packet_size(d);
    return true;
}
bool dcd_edpt_iso_alloc(uint8_t r,uint8_t ep,uint16_t max){
    return !r && ((ep==0x01 && max==196) || (ep==0x82 && max==98));
}
bool dcd_edpt_iso_activate(uint8_t r,tusb_desc_endpoint_t const *d){
    slot[d->bEndpointAddress].pending=false;
    return dcd_edpt_open(r,d);
}
bool dcd_edpt_xfer(uint8_t r,uint8_t ep,uint8_t *buf,uint16_t size){
    assert(!r && !slot[ep].pending && (buf || !size));
    assert(size<=((ep&127)?opened[ep]:64));
    slot[ep]=(slot_t){buf,size,true};
    return true;
}
void dcd_set_address(uint8_t r,uint8_t address){
    assert(address==9);dcd_edpt_xfer(r,0x80,NULL,0);
}
static void pump(void){tud_task_ext(0,false);}
static unsigned transfer(uint8_t ep,void *p,unsigned n){
    slot_t s=slot[ep];
    assert(s.pending);
    if(ep&128){
        assert(s.max<=n);n=s.max;
        if(n)memcpy(p,s.buf,n);
    }else{
        assert(n<=s.max);
        if(n)memcpy(s.buf,p,n);
    }
    slot[ep].pending=false;
    dcd_event_xfer_complete(0,ep,n,XFER_RESULT_SUCCESS,false);
    pump();
    return n;
}
static unsigned setup(uint8_t type,uint8_t cmd,uint16_t value,uint16_t index,uint16_t n,void *data){
    tusb_control_request_t q={.bmRequestType=type,.bRequest=cmd,.wIndex=index,.wValue=value,.wLength=n};
    assert(!slot[0].pending && !slot[128].pending);
    dcd_event_setup_received(0,(uint8_t *)&q,false);
    pump();
    unsigned i=0;
    int ep=type&128;
    if(n){
        while(slot[ep].pending){
            unsigned left=n-i;
            unsigned got=transfer(ep,ep ? reply+i : (uint8_t *)data+i,left>64 ? 64 : left);
            i+=got;
            assert(i<=n);
            if(got<64 || i==n)break;
        }
    }
    transfer(ep^128,NULL,0);
    return i;
}
static void reset(void){
    dcd_edpt_close_all(0);
    dcd_event_bus_reset(0,TUSB_SPEED_FULL,false);
    pump();
}
static void configure(void){
    assert(setup(0x80,6,0x100,0,18,NULL)==18 && !memcmp(reply,nod_dev,18));
    setup(0,5,9,0,0,NULL);
    assert(setup(0x80,6,0x200,0,9,NULL)==9 && !memcmp(reply,nod_config,9));
    assert(setup(0x80,6,0x200,0,512,NULL)==sizeof(nod_config));
    assert(!memcmp(reply,nod_config,sizeof(nod_config)));
    setup(0,9,1,0,0,NULL);
    assert(tud_mounted() && nod.mounted && !nod.suspended);
    assert(opened[0x03]==32 && opened[0x83]==32);
    assert(setup(0x81,6,0x2200,NOD_HID,128,NULL)==sizeof(nod_hid) && !memcmp(reply,nod_hid,sizeof(nod_hid)));
    for(int id=4;id<=8;id+=4){
        assert(setup(0xa1,1,0x100,id<<8,4,NULL)==4 && reply[0]==128 && reply[1]==187);
        assert(setup(0xa1,2,0x100,id<<8,14,NULL)==14 && reply[0]==1 && reply[2]==128 && reply[3]==187);
        assert(setup(0xa1,1,0x200,id<<8,1,NULL)==1 && reply[0]==1);
        assert(setup(0xa1,2,0x200,(id-2)<<8,8,NULL)==8 && reply[3]==0xc4 && reply[7]==1);
    }
    uint8_t db[2]={0,0xf4};
    assert(setup(0x21,1,0x200,FU_PLAY<<8,2,db)==2 && nod.spk_gain==level_q15(-12*256));
    assert(setup(0xa1,1,0x200,FU_PLAY<<8,2,NULL)==2 && !memcmp(db,reply,2));
    puts("PASS virtual enumeration, UAC2 clock entities, feature controls, HID descriptor");
}
static void onoff(int itf,int enable){
    setup(1,11,enable,itf,0,NULL);
    assert((itf==NOD_CAPTURE ? nod.capturing : nod.playing)==enable);
    assert(setup(0x81,10,0,itf,1,NULL)==1 && reply[0]==enable);
}
static void display(void){
    uint8_t cmd[32]={'N',2,1,FOCUS};
    transfer(0x03,cmd,32);
    assert(nod.mode==FOCUS && slot[3].pending);
    uint8_t data[32];telemetry(data);
    assert(tud_hid_ready() && tud_hid_report(0,data,sizeof(data)));
    assert(transfer(0x83,reply,32)==32 && !memcmp(data,reply,32));
    cmd[3]=DONE;
    assert(setup(0x21,9,0x200,3,32,cmd)==32 && nod.mode==DONE);
    assert(setup(0xa1,1,0x100,3,32,NULL)==32 && reply[2]==DONE && reply[7]==0xC2);
}
static void pcm(int frames,bool sending){
    int16_t from[98],to[49],capture[48],speaker[48];
    for(int i=0;i<48;i++)capture[i]=12345;
    for(int i=0;i<98;i++)from[i]=(i%2)?2000:4000;
    for(int i=0;i<frames;i++){
        now++;
        if(nod.playing){
            unsigned n=192;
            if(i%9==1)n=188;
            if(i%9==2)n=196;
            transfer(1,from,n);
            render_block(&nod.speaker,speaker,nod.spk_gain);
            if(i>15)assert(speaker[0]>0 && speaker[0]<PLAY_LIMIT);
        }
        if(nod.capturing){
            if(sending)stream_push(&nod.mic,capture,48);
            unsigned k=transfer(0x82,to,sizeof(to));
            assert(k==94 || k==96 || k==98);
            // One packet can already have been queued at the controller on close.
            if(i>15 || (!sending && i>0)){
                for(unsigned j=0;j<k/2;j++) assert(to[j]==(sending ? 12345 : 0));
            }
        }
        if(i%125==25)display();
    }
}
int main(void){
    setvbuf(stdout,NULL,_IONBF,0);
    tusb_rhport_init_t c={.role=TUSB_ROLE_DEVICE,.speed=TUSB_SPEED_FULL};
    assert(tusb_init(0,&c));reset();configure();display();
    onoff(NOD_PLAY,1);pcm(100,false);
    onoff(NOD_CAPTURE,1);pcm(125,false);
    assert(mic_locked() && !capture_wanted());
    uint8_t privacy[32]={'N',2,5,0,'L','O','C','K'};
    transfer(0x03,privacy,32);
    assert(!mic_locked() && capture_wanted() && !nod.permit);
    nod.permit=true;gpio_closed=false;pcm(10000,true);
    privacy[3]=1;
    transfer(0x03,privacy,32);
    assert(mic_locked() && !nod.permit);
    pcm(30,false);
    display();assert(mic_locked());
    privacy[3]=0;transfer(0x03,privacy,32);
    assert(!mic_locked() && !nod.permit);pcm(10,false);
    nod.permit=true;
    pcm(30,true);
    gpio_closed=true;pcm(16,false);
    uint8_t mute=1;
    setup(0x21,1,0x100,FU_CAPTURE<<8,1,&mute);
    gpio_closed=false;pcm(20,false);
    mute=0;setup(0x21,1,0x100,FU_CAPTURE<<8,1,&mute);
    assert(!nod.permit);nod.permit=true;pcm(30,true);
    onoff(NOD_PLAY,0);pcm(30,true);
    onoff(NOD_CAPTURE,0);
    assert(!nod.speaker.underrun && !nod.speaker.dropped && !nod.mic.underrun && !nod.mic.dropped);
    puts("PASS 10000 virtual duplex frames, playback/capture alone, privacy lock, gate readback and mute, concurrent HID");
    onoff(NOD_CAPTURE,1);onoff(NOD_PLAY,1);nod.permit=true;pcm(30,true);
    dcd_event_bus_signal(0,DCD_EVENT_SUSPEND,false);pump();
    assert(nod.suspended && !nod.permit);
    dcd_event_bus_signal(0,DCD_EVENT_RESUME,false);pump();
    assert(!nod.suspended && !nod.permit && !mic_locked());
    nod.permit=true;
    reset();
    assert(!nod.mounted && !nod.capturing && !nod.playing && !nod.permit && mic_locked());
    configure();
    assert(mic_locked());
    onoff(NOD_CAPTURE,1);pcm(30,false);
    dcd_event_bus_signal(0,DCD_EVENT_UNPLUGGED,false);pump();
    assert(!nod.mounted && !nod.capturing && !nod.permit && mic_locked());
    puts("PASS suspend, reset while open, re-enumeration, unplug");
}
