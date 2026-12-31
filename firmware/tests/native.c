// Exercise the firmware itself. The mock substitutes only GPIO + USB transport.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define NOD_HOST_TEST 1
#include "usb.c"
nod_t nod;

static void descriptors(void) {
    assert(sizeof(nod_dev)==18 && nod_dev[7]==64);
    assert(nod_dev[12]==2 && nod_dev[13]==2 && NOD_REV==0xC2);
    assert(nod_config[2]+nod_config[3]*256==sizeof(nod_config));
    assert(nod_config[4]==4);
    assert(nod_config[5]==1 && nod_config[8]==250);
    unsigned seen[4]={0},eps=0,n_alt=0,n_pcm=0,num_channels=0;
    int cur=-1,alt=-1;
    for(unsigned i=0;i<sizeof(nod_config);) {
        const uint8_t *d=nod_config+i;
        assert(d[0]>=2 && i+d[0]<=sizeof(nod_config));
        if(d[1]==4) {
            cur=d[2]; alt=d[3];
            assert(cur>=0 && cur<=3);
            seen[cur]++;
            if (alt) n_alt++;
        } else if(d[1]==0x24 && cur==0 && d[2]==1) {
            assert(i+d[6]+d[7]*256==141);
        } else if(d[1]==0x24 && alt==1 && d[2]==1) {
            num_channels=d[10];
            assert(num_channels==(cur==1?2:1));
        } else if(d[1]==0x24 && alt==1 && d[2]==2) {
            assert(d[3]==1 && d[4]==2 && d[5]==16); n_pcm++;
        } else if(d[1]==5) {
            eps++;
            if(cur==1 || cur==2) {
                assert(alt==1 && d[4]==49*2*num_channels && d[6]==1);
                assert(cur==1 ? d[2]==1 && d[3]==9 : d[2]==0x82 && d[3]==5);
            } else assert(cur==3 && d[3]==3 && d[4]==NOD_REPORT);
        } else if(d[1]==0x21) {
            assert(d[7]==sizeof(nod_hid) && nod_hid[2]==0xff);
        }
        i+=d[0];
    }
    assert(n_alt==2 && eps==4 && n_pcm==2 && seen[0]==1 && seen[1]==2 && seen[2]==2 && seen[3]==1);
    puts("PASS descriptor tree, interfaces, alternates, PCM and HID sizes");
}

static void permissions(void) {
    permission_t p={0};
    assert(!permission_tick(&p,false,1));
    for(int i=0;i<59;i++) assert(!permission_tick(&p,true,1));
    assert(permission_tick(&p,true,1));
    assert(!permission_tick(&p,false,1));
    assert(!permission_tick(&p,true,500));
    assert(mic_locked());
    uint8_t state[32];telemetry(state);
    assert((state[4]&64) && state[7]==0xC2);
    for (int m=0;m<256;m++) {
        nod.mounted=m&1; nod.suspended=m&2; nod.capturing=m&4; nod.mic_mute=m&8;
        nod.mic_unlocked=m&16; nod.permit=m&32; gpio_closed=m&64; nod.download=m&128;
        assert(capture_wanted()==((m&~96)==21));
        int16_t pcm[BLOCK]={0};
        for(int i=0;i<7;i++) stream_push(&nod.mic,pcm,BLOCK);
        assert(tud_audio_tx_done_pre_load_cb(0,0,0x82,1));
        assert((stream_depth(&nod.mic)>0)==(m==53));
        stream_discard(&nod.mic);
    }
    nod.suspended=nod.mic_mute=nod.download=false;
    uint8_t c[32]={'N',2,5,0,'L','O','C','K'};
    tud_umount_cb();
    assert(mic_locked() && !command(c,32));
    tud_mount_cb();
    assert(command(c,32) && !mic_locked());
    tud_suspend_cb(false);
    assert(!command(c,32) && !capture_wanted());
    tud_resume_cb();
    assert(!mic_locked() && !nod.permit);
    tud_event_hook_cb(0,DCD_EVENT_BUS_RESET,true);
    assert(mic_locked() && !nod.mounted);
    tud_mount_cb();
    assert(mic_locked() && command(c,32) && !mic_locked());
    uint8_t boot[32]={'N',2,0x70,0xB1};
    memcpy(boot+4,"NOD-USB-ROM",11);
    c[3]=1;
    assert(command(c,32) && mic_locked());
    assert(!command(boot,32)); // previous revision cannot enter maintenance
    boot[3]=NOD_REV;
    nod.gate_active=true;
    assert(!command(boot,32));
    nod.gate_active=false;
    nod.capturing=true;
    assert(!command(boot,32));
    nod.capturing=false;
    assert(command(boot,32) && nod.download);
    assert(!command(c,32));
    nod.mounted=nod.download=false;
    puts("PASS 256 capture gate combinations, 60 ms startup, session lock, C2 ROM interlock");
}

static void controls(void) {
    assert(level_q15(0)==32768 && level_q15(-60*256)==33 && level_q15(-61*256)==0);
    tusb_control_request_t req={.bRequest=2,.wValue=256,.wIndex=CLOCK_CAPTURE<<8,.wLength=14};
    assert(tud_audio_get_req_entity_cb(0,&req));
    assert(length==14 && answer[0]==1 && (answer[2]+256*answer[3])==48000 && (answer[6]+256*answer[7])==48000);
    req.wIndex=CLOCK_PLAY<<8;req.bRequest=1;req.wLength=4;
    assert(tud_audio_get_req_entity_cb(0,&req) && length==4 && (answer[0]+256*answer[1])==48000);
    uint8_t bad_clock[4]={0x44,0xac,0,0};
    assert(!tud_audio_set_req_entity_cb(0,&req,bad_clock));
    req.wIndex=FU_PLAY<<8;req.wValue=2<<8;req.wLength=2;
    uint8_t db[2]={0,0xff};
    assert(tud_audio_set_req_entity_cb(0,&req,db));
    assert(nod.spk_gain==level_q15(-256));
    db[1]=1;assert(!tud_audio_set_req_entity_cb(0,&req,db));
    assert(tud_audio_get_req_entity_cb(0,&req) && answer[1]==0xff);
    req.wValue++;assert(!tud_audio_get_req_entity_cb(0,&req));
    req.wValue=1;req.wIndex=NOD_PLAY;
    tud_mount_cb();
    assert(tud_audio_set_itf_cb(0,&req) && nod.playing);
    for(int i=0;i<98;i+=2) {from_pc[i]=32767;from_pc[i+1]=-32767;}
    for(int i=0;i<7;i++) assert(tud_audio_rx_done_post_read_cb(0,192,0,1,1));
    int16_t buf[BLOCK];
    render_block(&nod.speaker,buf,32768);
    assert(nod.speaker.primed);
    for(int i=0;i<BLOCK;i++) assert(buf[i]==0);
    req.wIndex=NOD_CAPTURE;
    assert(tud_audio_set_itf_cb(0,&req) && nod.capturing);
    nod.mic_gain=32768;
    for(int i=0;i<BLOCK;i++) buf[i]=1000;
    for(int i=0;i<7;i++) stream_push(&nod.mic,buf,BLOCK);
    assert(tud_audio_tx_done_pre_load_cb(0,0,0x82,1));
    assert(length==96 && !stream_depth(&nod.mic));
    for(int i=0;i<48;i++) assert(to_pc[i]==0);
    gpio_closed=false; nod.mic_unlocked=nod.permit=true;
    for(int i=0;i<7;i++) stream_push(&nod.mic,buf,BLOCK);
    assert(tud_audio_tx_done_pre_load_cb(0,0,0x82,1) && to_pc[0]==1000);
    gpio_closed=true; // gate readback wins even before worker observes the transition
    assert(tud_audio_tx_done_pre_load_cb(0,0,0x82,1) && to_pc[0]==0 && !stream_depth(&nod.mic));
    gpio_closed=false;
    req.wIndex=FU_CAPTURE<<8;req.wValue=1<<8;req.wLength=1;
    uint8_t muted=1;
    assert(tud_audio_set_req_entity_cb(0,&req,&muted));
    for(int i=0;i<7;i++) stream_push(&nod.mic,buf,BLOCK);
    assert(tud_audio_tx_done_pre_load_cb(0,0,0x82,1) && to_pc[0]==0 && !stream_depth(&nod.mic));
    tud_suspend_cb(false); assert(!nod.permit && nod.suspended);
    tud_resume_cb(); assert(!nod.permit && !nod.suspended);
    tud_umount_cb(); assert(!nod.playing && !nod.capturing && !nod.mounted);
    puts("PASS UAC requests, stereo downmix, gate readback & software mute, suspend and detach");
}

static void drift(int sign) {
    stream_t tx={0},rx={0};
    int16_t pcm[49], speaker[48],capture[49];
    unsigned nonzero=0;
    for(int t=0;t<120000;t++) {  // 120 s virtual elapsed, ~ +/-1000 ppm
        unsigned n=(t%21==0 ? 48+sign : 48);
        for(unsigned i=0;i<n;i++) pcm[i]=(i%2) ? 32767 : -32768;
        stream_push(&tx,pcm,n);
        render_block(&tx,speaker,32768);
        stream_push(&rx,pcm,n);
        unsigned k=capture_packet(&rx,capture,32768);
        if (k!=48) nonzero++;
        assert(k>=47 && k<=49);
        for(int i=0;i<48;i++) assert(abs(speaker[i])<=PLAY_LIMIT);
    }
    assert(nonzero>5000 && !tx.underrun && !rx.underrun && !tx.dropped && !rx.dropped);
    printf("PASS virtual drift %+d sample / 21 ms, 120 s, capture corrections %u, final queues %u/%u\n",
           sign,nonzero,stream_depth(&tx),stream_depth(&rx));
    for(int i=0;i<64;i++) stream_push(&tx,pcm,48);
    assert(tx.dropped && stream_depth(&tx)<=FIFO_LEN);
    render_block(&tx,speaker,32768);
    assert(!tx.primed && !stream_depth(&tx));
    for(int i=0;i<48;i++) assert(speaker[i]==0);
}

static void faces(void) {
    uint16_t rows[12]={0};uint8_t pwm[192], report[32]={'N',2,4};
    const int lamps[]={GPIO_FREE,GPIO_BUSY,GPIO_CALL,-1,GPIO_BUSY,GPIO_FREE,-1};
    for(int mode=FREE;mode<N_MODES;mode++) {
        uint16_t before[12];
        assert(status_lamp(mode)==lamps[mode]);
        draw_face(before,mode,700,false,false,0);
        draw_face(rows,mode,700,false,true,127);
        assert((memcmp(before,rows,sizeof(rows))!=0)==(mode==CALL));
    }
    for (unsigned i=0;i<192;i++) {
        memset(rows,0,sizeof(rows));
        rows[i/16]=1u<<(15-i%16);
        pixels(rows,pwm);
        for (unsigned j=0;j<192;j++) assert(pwm[j]==(j==(i^15)?255:0));
    }
    report[4]=128;report[27]=1;
    assert(command(report,sizeof(report)) && nod.mode==CUSTOM);
    draw_face(rows,CUSTOM,0,false,false,0);
    assert(rows[0]==0x8000 && rows[11]==1);
    for(int i=0;i<256;i++) {
        report[2]=i; report[3]=255;
        command(report,32);
        assert(!nod.permit && !nod.capturing && nod.brightness<=60 && nod.mode<N_MODES);
    }
    assert(!command(report,31));
    for(unsigned i=0;i<8000;i++) draw_face(rows,i%N_MODES,i*13,i%7==0,i%3==0,i%128);
    puts("PASS 192 pixel addresses, HID commands and visual commands cannot open capture");
}
int main(int argc,char **argv) {
    if (argc==2) {
        FILE *f=fopen(argv[1],"wb");
        assert(f);
        fwrite(nod_dev,1,sizeof(nod_dev),f);
        fwrite(nod_config,1,sizeof(nod_config),f);
        fwrite(nod_hid,1,sizeof(nod_hid),f);
        fclose(f);
    }
    descriptors();permissions();controls();drift(-1);drift(1);faces();
    return 0;
}
