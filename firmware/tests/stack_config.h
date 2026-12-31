#pragma once
#include "tusb_config.h"
// Use the exact product endpoint configuration, with a synchronous virtual DCD.
#undef CFG_TUSB_OS
#undef CFG_TUSB_MCU
#define CFG_TUSB_OS OPT_OS_NONE
#define CFG_TUSB_MCU OPT_MCU_NONE
#define TUP_DCD_ENDPOINT_MAX 6
#define TUP_DCD_EDPT_ISO_ALLOC
