#ifndef _INA228_H_
#define _INA228_H_

#include <stdbool.h>
#include <stdint.h>

/**
 * @brief The Power Monitor Click's INA228: its settings and the checks made
 * on every read (clicks.c). Plain C, so the simulator checks the same way.
 *
 * Registers and bits from the INA228 datasheet:
 *   CONFIG 0x00      0: ADCRANGE 0 (+/-163.84 mV), no conversion delay
 *   ADC_CONFIG 0x01  MODE 15-12, VBUSCT 11-9, VSHCT 8-6, VTCT 5-3, AVG 2-0
 *   DIAG_ALRT 0x0B   ALATCH 15, CNVR 14, SLOWALERT 13, APOL 12 (set);
 *                    CNVRF 1 (a conversion has completed), MEMSTAT 0
 *                    (1: the trim memory checks)
 * Each setting is written at set-up and read back on every read. A dip in
 * the Click's supply returns them to their power-up values (no averaging,
 * ALATCH 0) and leaves the INA228 converting, so only the read-back shows it.
 *
 * With ALATCH 1, CNVRF stays set from a completed conversion until
 * DIAG_ALRT is read. The ADC completes one every 600 ms, so a read once a
 * second finds it set. INA228_IDLE_READS reads in a row without it: the
 * conversions have stopped and the result registers hold old values. The
 * check counts only once CNVRF has been seen set after the set-up.
 */
#define INA228_REG_CONFIG     0x00
#define INA228_REG_ADC_CONFIG 0x01
#define INA228_REG_VSHUNT     0x04
#define INA228_REG_VBUS       0x05
#define INA228_REG_DIETEMP    0x06
#define INA228_REG_DIAG_ALRT  0x0B
#define INA228_REG_MFR_ID     0x3E
#define INA228_REG_DEV_ID     0x3F

#define INA228_MFR_TI         0x5449

// ADC_CONFIG fields. CT codes 4 = 540 us, 5 = 1052 us, 6 = 2074 us; AVG 4 = 128.
#define INA228_ADC_CFG(mode, vbusct, vshct, vtct, avg) \
    (uint16_t)(((mode) << 12) | ((vbusct) << 9) | ((vshct) << 6) | ((vtct) << 3) | (avg))
// Continuous shunt, bus and temperature (MODE 0xF), 128 averages. Shunt
// 2074 us, bus 540 us, temperature 2074 us: 600.06 ms, 30.00 cycles of
// 50 Hz mains, so mains pickup averages out. Power-up value 0xFB68.
#define INA228_ADC_CONFIG_RUN INA228_ADC_CFG(0xF, 4, 6, 6, 4)   // 0xF9B4
#define INA228_CONFIG_RUN     0x0000
#define INA228_DIAG_SET_MASK  0xF000u   // ALATCH, CNVR, SLOWALERT, APOL
#define INA228_DIAG_RUN       0x8000u   // ALATCH 1, the rest 0 (ALERT pin unused)
#define INA228_DIAG_CNVRF     0x0002u
#define INA228_DIAG_MEMSTAT   0x0001u

#define INA228_IDLE_READS     3

// VBUS full scale is 85 V: a code above it cannot be a reading.
#define INA228_VBUS_MAX_RAW   435200   // 85 V / 195.3125 uV

typedef enum {
    INA228_OK,
    INA228_RESET,      // a setting reads back other than written: set up again
    INA228_MEMORY,     // MEMSTAT 0: the trim memory fails its check
    INA228_STOPPED     // no conversion for INA228_IDLE_READS reads in a row
} ina228_check_t;

typedef struct {
    int idle;          // reads in a row without CNVRF
    bool seen;         // CNVRF seen since the set-up
} ina228_conv_t;

// After each set-up.
static inline void ina228_conv_start(ina228_conv_t *c)
{
    c->idle = 0;
    c->seen = false;
}

// The settings and DIAG_ALRT as read on this read.
static inline ina228_check_t ina228_check(ina228_conv_t *c, uint16_t config, uint16_t adc_config, uint16_t diag)
{
    if (config != INA228_CONFIG_RUN || adc_config != INA228_ADC_CONFIG_RUN ||
        (diag & INA228_DIAG_SET_MASK) != INA228_DIAG_RUN)
        return INA228_RESET;
    if (!(diag & INA228_DIAG_MEMSTAT))
        return INA228_MEMORY;
    if (diag & INA228_DIAG_CNVRF) {
        c->idle = 0;
        c->seen = true;
    } else if (c->seen && c->idle < INA228_IDLE_READS) {
        c->idle++;
    }
    return c->seen && c->idle >= INA228_IDLE_READS ? INA228_STOPPED : INA228_OK;
}

// What the F-1 cause and the Diagnostics say for each.
static inline const char *ina228_check_text(ina228_check_t k)
{
    switch (k) {
    case INA228_RESET:   return "settings lost, set up again";
    case INA228_MEMORY:  return "memory check failed";
    case INA228_STOPPED: return "not converting";
    default:             return NULL;
    }
}

#endif // _INA228_H_
