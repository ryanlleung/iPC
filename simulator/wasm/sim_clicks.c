/* Simulator stand-in for clicks.c: the Power Monitor readings come from the
 * bench model instead of I2C. The reading logic below is clicks.c's
 * (druck_update, powermonitor_poll and boost10_check), with the INA228
 * settings held here as the chip holds them. */
#include <string.h>

#include "lvgl.h"
#include "clicks.h"
#include "cal.h"
#include "stepper3.h"
#include "bench.h"
#include "ina228.h"

#define DRUCK_R_MIN_PPB      5000
#define DRUCK_R_MAX_PPB      11000000

static clicks_state_t state;

// The INA228 registers checked on each read. A dip in the Click's supply
// (sim_pm_dip) puts them back to their power-up values.
static uint16_t ina_config, ina_adc_config = 0xFB68, ina_diag = INA228_DIAG_MEMSTAT;
static bool pm_set_up;           // clicks.c: pm_addr != 0
static ina228_conv_t pm_conv;
static bool boost10_tripped;
static int32_t boost10_trip_mv;
static int boost10_over;

void sim_pm_dip(void)
{
    ina_config = 0;
    ina_adc_config = 0xFB68;
    ina_diag = INA228_DIAG_MEMSTAT;
}

static void pm_setup(void)
{
    ina_config = INA228_CONFIG_RUN;
    ina_adc_config = INA228_ADC_CONFIG_RUN;
    ina_diag = (uint16_t)((ina_diag & ~INA228_DIAG_SET_MASK) | INA228_DIAG_RUN);
    ina228_conv_start(&pm_conv);
}

// DIAG_ALRT as read: with ALATCH set the read clears CNVRF.
static uint16_t pm_read_diag(void)
{
    uint16_t d = ina_diag;
    if (ina_diag & INA228_DIAG_RUN)
        ina_diag &= (uint16_t)~INA228_DIAG_CNVRF;
    return d;
}

static bool boost10_check(int32_t vbus_mv)
{
    if (vbus_mv <= BOOST10_TRIP_MV) {
        boost10_over = 0;
        return false;
    }
    if (!boost10_tripped && ++boost10_over >= 2) {
        boost10_tripped = true;
        boost10_trip_mv = vbus_mv;
        B.boost_low = true;   // the wiper to 0xFF: about 5 V
    }
    return true;
}

static void pm_no_reading(const char *why)
{
    state.pm_why = why;
    state.reading_ok = false;
    state.druck_absent = false;
}

static void druck_update(int32_t raw_shunt, int32_t raw_bus, int32_t bus_mv)
{
    state.reading_ok = false;
    state.druck_absent = false;
    if (bus_mv < DRUCK_VEXC_MIN_MV)
        return;
    int64_t r_ppb = (int64_t)raw_shunt * 1600000 / raw_bus;
    int64_t p = cal_pressure_mmbar(r_ppb);
    state.r_ppb = (int32_t)r_ppb;
    if (r_ppb < DRUCK_R_MIN_PPB || r_ppb > DRUCK_R_MAX_PPB) {
        state.druck_absent = true;
        return;
    }
    state.reading_ok = true;
    state.p_mmbar = (int32_t)p;
}

static void powermonitor_poll(void)
{
    if (!B.pm) {
        pm_set_up = false;
        state.pm_found = false;
        state.pm_why = NULL;
        state.reading_ok = false;
        return;
    }
    if (!pm_set_up) {
        pm_setup();
        pm_set_up = true;
        state.pm_found = true;
    }
    if (B.pm_conv)
        ina_diag |= INA228_DIAG_CNVRF;   // one completes every 600 ms
    ina228_check_t k = ina228_check(&pm_conv, ina_config, ina_adc_config, pm_read_diag());
    if (k != INA228_OK) {
        if (k == INA228_RESET)
            pm_setup();
        pm_no_reading(ina228_check_text(k));
        return;
    }
    int32_t raw_shunt, raw_bus;
    int16_t raw_temp;
    bench_read(&raw_shunt, &raw_bus, &raw_temp);
    if (raw_bus > INA228_VBUS_MAX_RAW) {
        pm_no_reading("reading over full scale");
        return;
    }

    int32_t bus_mv = (int32_t)(((int64_t)raw_bus * 1953125) / 10000000);

    state.pm_why = NULL;
    state.shunt_nv = (int32_t)(((int64_t)raw_shunt * 3125) / 10);
    state.bus_mv = bus_mv;
    state.die_mc = (raw_temp * 125) / 16;
    if (boost10_check(bus_mv)) {
        state.reading_ok = false;
        state.druck_absent = false;
        return;
    }
    druck_update(raw_shunt, raw_bus, bus_mv);
}

static void boost10_poll(void)
{
    state.boost_set_mv = boost10_tripped ? 5000 : 9999;
    state.boost_pg = B.boost_low || B.exc_v > 9.0;
    state.boost_tripped = boost10_tripped;
    state.boost_trip_mv = boost10_trip_mv;
}

void clicks_init(void)
{
    stepper3_init();
    clicks_poll();
}

// Pressure 21: room pressure plus its error, 0.01 mbar steps as
// the BMP581's last digit, 23 degC.
static void baro_sim(void)
{
    state.baro_ok = B.baro;
    state.baro_mmbar = (int32_t)((B.room_mbar + B.baro_err) * 100 + 0.5) * 10;
    state.baro_mc = 23000;
}

void clicks_poll(void)
{
    powermonitor_poll();
    boost10_poll();
    baro_sim();
}

const clicks_state_t *clicks_state(void)
{
    state.cal_nominal = cal_is_default();
    return &state;
}
