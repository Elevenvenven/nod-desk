#include "nod.h"
#include <string.h>
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_check.h"
#include "esp_timer.h"
#include "esp_system.h"
#include "soc/soc.h"
#include "soc/rtc_cntl_reg.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

nod_t nod={.brightness=32,.mode=FREE,.mic_gain=32768,.spk_gain=16423};
static i2c_master_dev_handle_t driver;

// C2 U11 powers up sampling continuously. No readings are needed yet.
// One best-effort write on the separate AUX bus; a missing part is nonfatal.
static void quiet_monitor(void) {
    i2c_master_bus_handle_t aux;
    i2c_master_dev_handle_t monitor;
    i2c_master_bus_config_t bus={
        .i2c_port=I2C_NUM_1,.sda_io_num=GPIO_NUM_4,.scl_io_num=GPIO_NUM_5,
        .clk_source=I2C_CLK_SRC_DEFAULT,.glitch_ignore_cnt=7
    };
    i2c_device_config_t dev={.dev_addr_length=I2C_ADDR_BIT_LEN_7,.device_address=0x40,.scl_speed_hz=100000};
    const uint8_t down[]={0x00,0x39,0x98}; // INA219 config, MODE=000
    if (i2c_new_master_bus(&bus,&aux)!=ESP_OK) {
        nod.i2c_errors++;
        return;
    }
    if (i2c_master_bus_add_device(aux,&dev,&monitor)==ESP_OK) {
        if (i2c_master_transmit(monitor,down,sizeof(down),8)!=ESP_OK) nod.i2c_errors++;
        i2c_master_bus_rm_device(monitor);
    } else nod.i2c_errors++;
    i2c_del_master_bus(aux);
}

static bool send_bytes(const uint8_t *buf,size_t n) {
    esp_err_t result=i2c_master_transmit(driver,buf,n,16);
    if (result!=ESP_OK) nod.i2c_errors++;
    return result==ESP_OK;
}
static bool reg(uint8_t addr,uint8_t value) {
    uint8_t b[]={addr,value};
    return send_bytes(b,2);
}
static bool page(uint8_t id) {
    return reg(0xfe,0xc5) && reg(0xfd,id);
}
static bool init_display(void) {
    uint8_t enable[25],black[193]={0};
    memset(enable,255,sizeof(enable));
    enable[0]=0;
    gpio_set_level(GPIO_PANEL_EN,1);
    vTaskDelay(pdMS_TO_TICKS(5));
    return page(3) && reg(0,0) && reg(1,0) && reg(15,7) && reg(16,7) &&
           page(1) && send_bytes(black,sizeof(black)) &&
           page(0) && send_bytes(enable,sizeof(enable)) &&
           page(3) && reg(0,1) && page(1);
}

void app_main(void) {
    gpio_config_t out={
        .pin_bit_mask=(1ULL<<GPIO_AMP_EN)|(1ULL<<GPIO_PANEL_EN)|(1ULL<<GPIO_FREE)|
                      (1ULL<<GPIO_BUSY)|(1ULL<<GPIO_CALL),
        .mode=GPIO_MODE_OUTPUT
    };
    ESP_ERROR_CHECK(gpio_config(&out));
    gpio_set_level(GPIO_AMP_EN,0);
    gpio_set_level(GPIO_PANEL_EN,0);
    // Release the active-low bus before enabling the open-drain driver.
    ESP_ERROR_CHECK(gpio_set_level(GPIO_GATE_N,1));
    gpio_config_t gate={.pin_bit_mask=1ULL<<GPIO_GATE_N,.mode=GPIO_MODE_INPUT_OUTPUT_OD};
    ESP_ERROR_CHECK(gpio_config(&gate));

    i2c_master_bus_handle_t bus;
    i2c_master_bus_config_t config={
        .i2c_port=I2C_NUM_0,.sda_io_num=GPIO_SDA,.scl_io_num=GPIO_SCL,
        .clk_source=I2C_CLK_SRC_DEFAULT,.glitch_ignore_cnt=7
    };
    ESP_ERROR_CHECK(i2c_new_master_bus(&config,&bus));
    i2c_device_config_t dev={.dev_addr_length=I2C_ADDR_BIT_LEN_7,.device_address=0x50,.scl_speed_hz=400000};
    ESP_ERROR_CHECK(i2c_master_bus_add_device(bus,&dev,&driver));
    io_start();
    usb_start();
    quiet_monitor();

    uint32_t last=0, wink=0, wink_start=0, retry=0;
    bool was_enabled=false;
    int light=-1;
    while (true) {
        vTaskDelay(pdMS_TO_TICKS(was_enabled ? 2 : 10));
        uint32_t ms=esp_timer_get_time()/1000;
        if (nod.download) {
            gpio_set_level(GPIO_GATE_N,1);
            gpio_set_level(GPIO_AMP_EN,0);
            gpio_set_level(GPIO_PANEL_EN,0);
            vTaskDelay(pdMS_TO_TICKS(160));
            REG_WRITE(RTC_CNTL_OPTION1_REG, RTC_CNTL_FORCE_DOWNLOAD_BOOT);
            esp_restart();
        }
        if (wink!=nod.wink) {wink=nod.wink;wink_start=ms;}
        bool enabled=nod.mounted && !nod.suspended;
        // Do not wait for the next 20 Hz frame to blank on USB suspend.
        if (enabled==was_enabled && ms-last<50) continue;
        last=ms;
        int mode=nod.mode;
        int lamp=enabled ? status_lamp(mode) : -1;
        gpio_set_level(GPIO_FREE,lamp==GPIO_FREE);
        gpio_set_level(GPIO_BUSY,lamp==GPIO_BUSY);
        gpio_set_level(GPIO_CALL,lamp==GPIO_CALL);
        if (!enabled) {
            if (was_enabled) {
                gpio_set_level(GPIO_PANEL_EN,0);
                nod.panel_ok=false;
                retry=0; // resume immediately even if the last init was recent
                light=-1;
                nod.level=0;
            }
            was_enabled=false;
            continue;
        }
        was_enabled=true;
        if (!nod.panel_ok) {
            if (retry && ms-retry<1500) continue;
            retry=ms;
            nod.panel_ok=init_display();
            light=-1;
        }
        int b=nod.brightness;
        if (nod.panel_ok && b!=light) {
            nod.panel_ok=page(3) && reg(1,(uint8_t)b) && page(1);
            light=b;
        }
        if (nod.panel_ok) {
            uint16_t rows[12];
            uint8_t frame[193]={0};
            bool listen=nod.permit && capture_wanted();
            int peak=atomic_exchange(&nod.level,0);
            draw_face(rows,mode,ms,wink && ms-wink_start<500,listen,peak);
            pixels(rows,frame+1);
            nod.panel_ok=send_bytes(frame,sizeof(frame));
        }
        if (!nod.panel_ok) gpio_set_level(GPIO_PANEL_EN,0);
    }
}
