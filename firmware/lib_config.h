#ifndef _LIB_CONFIG_H_
#define _LIB_CONFIG_H_

#include "ipc_config.h"

/**
 * @brief What the shared libraries in lib/ take from this controller
 * (lib/README.md). The values are set in ipc_config.h.
 */

// net: the text port and its address; the Modbus TCP server beside it.
#define LIB_LINK_ETHERNET  IPC_LINK_ETHERNET
#define LIB_TCP_PORT       IPC_TCP_PORT
#define LIB_HOSTNAME       IPC_HOSTNAME
#define LIB_IP             IPC_IP
#define LIB_MASK           IPC_MASK
#define LIB_MODBUS         1
#define LIB_MODBUS_PORT    IPC_MODBUS_PORT
#define LIB_MODBUS_CLIENTS IPC_MODBUS_CLIENTS
#define LIB_MODBUS_IDLE_MS IPC_MODBUS_IDLE_MS

// net: *IDN? answers "<LIB_IDN>,<chip id>,<LIB_FW_VERSION>".
#define LIB_IDN            "MercShore,iPC"
#define LIB_FW_VERSION     IPC_FW_VERSION

// hours: the run time in the serial flash, sectors 0x7EA000 and 0x7EB000.
#define LIB_HOURS_ADDR     0x7EA000UL

// trend: pressure, target and valve (trendlog.h); the target is not averaged.
#define TREND_CH           3
#define TREND_LAST         (1u << 1)

#endif // _LIB_CONFIG_H_
