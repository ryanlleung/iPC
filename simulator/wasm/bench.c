/* The bench side of the simulator: what the firmware's pins and sensors
 * see. The pumping line is a simple lag, not a cryostat; the needle is
 * turned by whatever the firmware writes to the four Stepper 3 outputs, so
 * the direction setting acts as it does on the bench. Not firmware. */
#include <math.h>
#include <string.h>

#include "bench.h"

bench_t B;

/* ---- noise ---------------------------------------------------------------- */
static uint32_t rng_a = 12345;
static double rnd(void)
{
    rng_a += 0x6D2B79F5u;
    uint32_t t = rng_a;
    t = (t ^ (t >> 15)) * (1u | t);
    t = (t + ((t ^ (t >> 7)) * (61u | t))) ^ t;
    return (double)(t ^ (t >> 14)) / 4294967296.0;
}
static double gauss(void) { return (rnd() + rnd() + rnd() - 1.5) * 2; }

/* ---- pumping line ---------------------------------------------------------- */
// Not a model of a cryostat: just enough for the screens to have something to
// show. The valve position gives a pressure from the table below; the line
// pressure follows it through a plain lag, with a little slow noise. The
// table has the shape the factory PID table was tuned on, so AUTO settles.
// Helium off: the floor. Pump off: the line fills towards room pressure.
typedef struct { double x, y; } pt_t;
static const pt_t MAP[] = {   // valve % open, mbar
    {0, 0.7}, {38.5, 0.9}, {39, 3.0}, {39.5, 5.5}, {40, 7.9}, {42, 17.1}, {44, 25.1}, {50, 41.2}, {100, 58.3}
};
#define N(a) (int)(sizeof a / sizeof a[0])
#define LAG_S      20.0     // time constant, s
#define NOISE      0.01     // slow noise, fraction of the pressure
#define FILL_MBAR  1000.0   // where the line goes with the pump off
// Valve % from the needle with the factory travel (valve.c): 0 % is 400 steps
// above the switch and 100 % is 66048 steps further.
#define ZERO_HALF  800.0
#define FULL_HALF  132096.0

static double fn_;

static double map_mbar(double pct)
{
    if (pct <= MAP[0].x) return MAP[0].y;
    for (int i = 1; i < N(MAP); i++)
        if (pct <= MAP[i].x)
            return MAP[i - 1].y + (MAP[i].y - MAP[i - 1].y) * (pct - MAP[i - 1].x) / (MAP[i].x - MAP[i - 1].x);
    return MAP[N(MAP) - 1].y;
}

static void line_tick(double dt)
{
    double pct = (B.needle_half - ZERO_HALF) / FULL_HALF * 100;
    B.P_set = !B.pump ? FILL_MBAR : B.he ? map_mbar(pct) : MAP[0].y;
    fn_ += -fn_ * dt / 2 + NOISE * sqrt(dt) * gauss();
    B.P += (B.P_set * (1 + fn_) - B.P) * dt / LAG_S;
    if (B.P < 0) B.P = 0;
}

/* ---- motor and needle ----------------------------------------------------- */
// Half-step sequence as stepper3.c; index = rotor phase.
static const uint8_t seq[8] = { 0x1, 0x3, 0x2, 0x6, 0x4, 0xC, 0x8, 0x9 };
#define SEAT_HALF   (-60)          // the needle seats 30 full steps past the switch
#define TOP_HALF    (2 * 6 * 16512)
#define HYST_HALF   40             // switch releases 20 full steps off the seat side

void bench_coils(uint8_t coils)
{
    // coils: bit n = motor coil n energised, after the firmware's coil order
    // has been undone by the caller (the wiring of the real motor).
    B.coils = coils;
    if (!coils)
        return;   // detent: the rotor stays where it is
    int k = -1;
    for (int i = 0; i < 8; i++)
        if (seq[i] == coils) k = i;
    if (k < 0)
        return;   // not a pattern the rotor follows (three or four coils)
    int d = (k - B.rotor + 8) & 7;
    if (d > 4) d -= 8;
    if (d == 4 || d == -4 || B.supply_v < 8.0) {
        // Opposite coils (wrong order) or no torque: the rotor does not follow.
        if (B.supply_v >= 8.0) B.rotor = k;
        return;
    }
    B.rotor = k;
    // With the factory direction (MOT DIR 0) the firmware opens by stepping
    // the sequence backwards, so a backward rotor step lifts the needle.
    int nd = -d;
    if (!B.coupled) { B.slipped += nd; return; }
    int to = B.needle_half + nd;
    if (to < SEAT_HALF || to > TOP_HALF) { B.stalled++; return; }
    B.needle_half = to;
}

bool bench_limit_pin_high(void)
{
    // NC contact to ground with the pull-up: actuated (open) reads high.
    switch (B.limit_fault) {
    case LIMFAULT_BROKEN: return true;    // broken wire reads as tripped
    case LIMFAULT_STUCK:  return false;   // never trips
    default: break;
    }
    int trip = B.limit_fault == LIMFAULT_EARLY ? B.early_half : 0;
    if (B.needle_half <= trip) B.lim_raw = true;
    else if (B.needle_half >= trip + HYST_HALF) B.lim_raw = false;
    return B.lim_raw;
}

/* ---- Druck and the Power Monitor ------------------------------------------ */
// Signal in mV at 10 V excitation for p mbar: the bench Druck through the
// INA228 input loading (about 5 % low), as model.c.
static double druck_mv(double p)
{
    const double zero = 0.05, span = 100.02, fs = 1034, load = 1 / 1.0512;
    return (zero + p / fs * (span - zero)) * load;
}

void bench_read(int32_t *raw_shunt, int32_t *raw_bus, int16_t *raw_temp)
{
    double v = B.boost_low ? 5.0 : B.exc_v;
    double exc = v > 0 ? v + gauss() * 0.0005 : 0.0;
    double p = B.vent ? B.room_mbar : B.P;
    p += (rnd() - 0.5) * 0.01;
    double mv = B.druck ? druck_mv(p) * exc / 10.0 : (rnd() - 0.5) * 0.002;
    mv += gauss() * 0.0003;   // about 0.3 uV of reading noise
    *raw_shunt = (int32_t)lround(mv * 1e6 / 312.5);
    *raw_bus = (int32_t)lround(exc * 1e6 / 195.3125);
    *raw_temp = (int16_t)lround((B.die_c + gauss() * 0.05) / 0.0078125);
}

/* ---- set-up and time ------------------------------------------------------ */
void bench_init(void)
{
    memset(&B, 0, sizeof B);
    fn_ = 0;
    B.P = 2.0;
    B.he = B.pump = B.coupled = B.druck = B.pm = B.pm_conv = true;
    B.exc_v = 10.051;
    B.room_mbar = 1013.2;
    B.baro = true;
    B.baro_err = 0;
    B.supply_v = 12.1;
    B.die_c = 31.0;
    B.early_half = 2 * 600;
    B.needle_half = 0;
    B.lim_raw = true;
    B.rotor = 1;
}

void bench_set_pressure(double mbar)
{
    B.P = mbar;
}

void bench_tick_10ms(void)
{
    line_tick(0.01);
}
