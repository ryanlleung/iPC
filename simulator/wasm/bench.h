/* The bench model (bench.c): pumping line, needle, limit switch, Druck,
 * motor supply and controller temperature. */
#ifndef _BENCH_H_
#define _BENCH_H_

#include <stdbool.h>
#include <stdint.h>

typedef enum { LIMFAULT_NONE, LIMFAULT_BROKEN, LIMFAULT_STUCK, LIMFAULT_EARLY } limfault_t;

typedef struct {
    // pumping line
    double P, P_set;          // line pressure, and the pressure it is heading for (mbar)
    bool he, pump;            // helium supply, rotary pump
    // needle and motor
    int32_t needle_half;      // needle lift in half steps from the switch point
    int rotor;                // rotor phase, index into the half-step sequence
    uint8_t coils;            // coils energised now
    bool coupled;             // drive turns the needle (false: slipping)
    int32_t slipped, stalled; // steps lost to slipping / to the end stops
    // limit switch
    bool lim_raw;
    int limit_fault;          // limfault_t
    int32_t early_half;       // LIMFAULT_EARLY: trips this far above the seat
    // sensors
    bool druck, pm;           // Druck plugged in, INA228 answering
    bool pm_conv;             // INA228 converting (sim_clicks.c: CNVRF each read)
    double exc_v;             // Druck excitation from the Boost 10 (F-1 under 7 V; the reading is a ratio)
    bool boost_low;           // Boost 10 tripped (sim_clicks.c): about 5 V whatever exc_v
    bool vent;                // Druck open to room air (bench calibration)
    double room_mbar;
    bool baro;                // Pressure 21 fitted; it reads room_mbar + baro_err
    double baro_err;
    double supply_v;          // motor 12 V supply (under 8 V the rotor does not turn)
    double die_c;             // INA228 die temperature (Diagnostics; no alarm)
} bench_t;

extern bench_t B;

void bench_init(void);
void bench_tick_10ms(void);
void bench_set_pressure(double mbar);   // the line pressure now
void bench_coils(uint8_t coils);
bool bench_limit_pin_high(void);
void bench_read(int32_t *raw_shunt, int32_t *raw_bus, int16_t *raw_temp);
void sim_pm_dip(void);   // sim_clicks.c: a dip in the Power Monitor's supply

#endif
