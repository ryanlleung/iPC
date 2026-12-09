#include <stdarg.h>
#include <string.h>

#include "lvgl.h"   // lv_snprintf, lv_vsnprintf
#include "ipc_config.h"
#include "link.h"
#include "fixed.h"
#include "clicks.h"
#include "rtclock.h"
#include "sysinfo.h"
#include "stepper3.h"
#include "sense.h"
#include "cal.h"
#include "valve.h"
#include "valvepos.h"
#include "remote.h"
#include "textport.h"
#include "cfg.h"
#include "events.h"
#include "hours.h"

static void net(const char *fmt, ...);   // a set taken, as a NET event (below)

/*
 * Error codes, from the refusal reasons the valve, the control loop and the
 * clock give (shared with the screen). The first match on the start of the
 * reason wins, case ignored.
 *   100 unknown command           201 homing, STOP to cancel
 *   101 expected: <the form>      202 switch to MANUAL first
 *   102 outside <low> to <high>   203 reset the fault first
 *   103 line too long             204 home the valve first
 *   104 EVENT? on its own line    205 no valid pressure
 *                                 206 set a setpoint first
 *                                 207 setpoint outside the sensor range
 *                                 208 not used
 *                                 209 control settings not set
 *                                 210 not reset, cause still present
 *                                 211 read only over the network
 *                                 212 the valve cannot move now (the
 *                                     switch, a move running), or the
 *                                     clock is not running
 *                                 213 controller off or shutting down:
 *                                     TURN ON (or the screen) turns it on,
 *                                     STOP cancels a shut down
 *                                 214 no saved position on offer
 */
static const struct { const char *head; int num; const char *text; } why_codes[] = {
    { "Homing", 201, "Homing, STOP to cancel" },
    { "Switch to MANUAL", 202, "Switch to MANUAL first" },
    { "Stop AUTO", 202, "Switch to MANUAL first" },   // the screen's wording
    { "Reset the fault", 203, "Reset the fault first" },
    { "Home the valve", 204, "Home the valve first" },
    { "Direction or coil", 204, NULL },   // Set as % after a Direction change
    { "No valid pressure", 205, "No valid pressure" }, { "No pressure", 205, "No valid pressure" },
    { "Set a setpoint", 206, NULL },
    { "Setpoint outside", 207, NULL },
    { "Pressure response", 209, "Control settings not set" },
    { "Tuning not set", 209, "Control settings not set" },
    { "Controller is off", 213, "Controller is off" },
    { "Shutting down", 213, "Shutting down, STOP to cancel" },
    { "No saved position", 214, "No saved position on offer" },
    { "B2 must", 102, NULL },   // TABLE SET boundaries
    { "B3 must", 102, NULL },   // and the third
    { "Expected", 101, NULL },
    { "Outside", 102, NULL },
};

// The handover page's text for a listed code (the screen's own wording can
// differ); the reason itself for 101, 102 and 212.
static void refuse_why(const char *why)
{
    for (size_t i = 0; i < sizeof why_codes / sizeof why_codes[0]; i++) {
        size_t n = strlen(why_codes[i].head), k = 0;
        while (k < n && why[k] && (why[k] | 0x20) == (why_codes[i].head[k] | 0x20))
            k++;
        if (k == n) {
            textport_refuse(why_codes[i].num, "%s", why_codes[i].text ? why_codes[i].text : why);
            return;
        }
    }
    textport_refuse(212, "%s", why);
}

/* --------------------------------------------------------------------------
 * Queries
 * ------------------------------------------------------------------------ */

// ALARM?: faults first (tag, whether ALARM RESET clears it now, text), then
// the warnings: 1 for a warning ALARM OK clears, 0 while its cause is there.
// The parts join with '|'; a '|' or ';' in a text would split the reply, so
// it becomes ','.
static void alarm_query(void)
{
    char a[200];
    size_t n = 0;
    valve_fault_t f;
    int32_t at;
    a[0] = '\0';
#define PART(tag, ok, text) do { \
        char t_[80]; lv_strlcpy(t_, text, sizeof t_); \
        for (char *c_ = t_; *c_; c_++) if (*c_ == '|' || *c_ == ';') *c_ = ','; \
        n += (size_t)lv_snprintf(a + n, n < sizeof a ? sizeof a - n : 0, "%s%s,%d,%s", n ? "|" : "", tag, ok, t_); \
    } while (0)
    for (int i = 0; valve_fault_get(i, &f) && n < sizeof a; i++)
        PART(f.tag, f.can_reset ? 1 : 0, f.text);
    bool q = valve_question(&at);
    if (q)
        PART("W-1", 0, "Limit-switch question waiting at the screen");
    // The strip's warning under its code: W-1 for what the limit switch
    // stopped, which waits behind the question's W-1. A line with no code is
    // the screen's alone.
    const char *w = valve_warning(), *tag = valve_warning_tag();
    if (w && tag[0] && !(q && !strcmp(tag, "W-1")) && n < sizeof a) {
        size_t k = strlen(tag);
        if (!strncmp(w, tag, k) && w[k] == ' ')
            w += k + 1;   // a text that starts with its code does not say it twice
        PART(tag, 1, w);
    }
#undef PART
    if (n)
        textport_reply("ALARM %s", a);
    else
        textport_reply("ALARM NONE");
}

// One query (textport.h); false if it is not one of the set. *IDN? and
// TIME? are textport.c's.
bool textport_query(const char *c)
{
    const clicks_state_t *s = clicks_state();
    char v[24];
    int32_t t;

    if (strcmp(c, "PRESSURE?") == 0) {
        if (s->reading_ok)
            textport_reply("PRESSURE %s mbar", fixed_fmt(v, sizeof v, s->p_mmbar, 3));
        else
            textport_reply("PRESSURE NONE");
    } else if (strcmp(c, "SETPOINT?") == 0) {
        if (valve_target(&t))
            textport_reply("SETPOINT %s mbar", fixed_fmt(v, sizeof v, fixed_round(t, 2), 1));
        else
            textport_reply("SETPOINT NONE");
    } else if (strcmp(c, "MODE?") == 0) {
        textport_reply("MODE %s", valve_mode_name());
    } else if (strcmp(c, "VALVE?") == 0) {
        if (valve_reference() != VALVE_REF_NONE)
            textport_reply("VALVE %s %%", fixed_fmt(v, sizeof v, fixed_round(valve_pct_milli(), 1), 2));
        else
            textport_reply("VALVE NONE");
    } else if (strcmp(c, "VALVE SAVED?") == 0) {
        // The start-up question's saved position, while it is on offer;
        // WITHIN when it was saved during a move.
        int32_t pct, within;
        char w[16];
        if (!valvepos_offer_pct(&pct, &within))
            textport_reply("VALVE SAVED NONE");
        else if (within)
            textport_reply("VALVE SAVED %s %% WITHIN %s %%", fixed_fmt(v, sizeof v, fixed_round(pct, 1), 2),
                  fixed_fmt(w, sizeof w, fixed_round(within, 2), 1));
        else
            textport_reply("VALVE SAVED %s %%", fixed_fmt(v, sizeof v, fixed_round(pct, 1), 2));
    } else if (strcmp(c, "VALVE MOVING?") == 0) {
        textport_reply("VALVE MOVING %d", stepper3_busy() || valve_mode() == VALVE_CALIBRATING ? 1 : 0);
    } else if (strcmp(c, "BAROMETER?") == 0) {
        if (s->baro_ok)
            textport_reply("BAROMETER %s mbar", fixed_fmt(v, sizeof v, fixed_round(s->baro_mmbar, 1), 2));
        else
            textport_reply("BAROMETER NONE");
    } else if (strcmp(c, "HOURS?") == 0) {
        // The run time over the controller's life, 0.1 h (hours.h).
        textport_reply("HOURS %s h", fixed_fmt(v, sizeof v, (int64_t)(hours_minutes() / 6), 1));
    } else if (strcmp(c, "ALARM?") == 0) {
        alarm_query();
    } else if (strcmp(c, "PIDS?") == 0) {
        // The zone in use, then zones 1 to 4.
        char g[4][3][16];
        for (int n = 1; n <= 4; n++)
            for (int w = 0; w < 3; w++)
                fixed_fmt(g[n - 1][w], sizeof g[0][0], cfg_tune(cfg_pid_key(n, w)), 2);
        textport_reply("PIDS %d,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s", valve_pid_set(), g[0][0], g[0][1], g[0][2],
              g[1][0], g[1][1], g[1][2], g[2][0], g[2][1], g[2][2], g[3][0], g[3][1], g[3][2]);
    } else if (strcmp(c, "TABLE?") == 0) {
        // The PID table's boundaries and hysteresis.
        char b1[16], b2[16], b3[16];
        textport_reply("TABLE %s,%s,%s,%ld",
              fixed_fmt(b1, sizeof b1, cfg_tune(CFG_B1), 1), fixed_fmt(b2, sizeof b2, cfg_tune(CFG_B2), 1),
              fixed_fmt(b3, sizeof b3, cfg_tune(CFG_B3), 1), (long)cfg_tune(CFG_HYST));
    } else {
        return false;
    }
    return true;
}

/* --------------------------------------------------------------------------
 * Set commands: silent unless refused.
 * ------------------------------------------------------------------------ */

// PIDS SET <zone>,<kp>,<ti>[,<kd>] (for a PC-written PID table): what the
// PID page's Save does, so it works in AUTO and the loop takes the gains at its
// next step (cfg_save_with, tuning only). KP %/mb, TI min, KD %/(mb/s), 2 dp.
// Each change is a settings save in flash: unchanged gains write nothing.
static void pid_set(const char *c)
{
    static const char *const nm[3] = { "KP", "TI", "KD" };
    const char *form = "Expected: PIDS SET <zone>,<kp>,<ti>[,<kd>]";
    int32_t v[CFG_N] = { 0 };
    bool on[CFG_N] = { false }, same = true;
    char buf[LINK_LINE_MAX + 1], a[16], b[16];
    int n = 0, set;
    lv_strlcpy(buf, c, sizeof buf);
    char *p = buf, *e;
    int64_t x;
    e = strchr(p, ',');
    if (!e) {
        textport_refuse(101, form);
        return;
    }
    *e = '\0';
    if (!textport_number(p, 0, &x)) {
        textport_refuse(101, form);
        return;
    }
    if (x < 1 || x > 4) {
        textport_refuse(102, "Outside 1 to 4 for the zone");
        return;
    }
    set = (int)x;
    p = e + 1;
    for (; n <= 3; p = e + 1, n++) {
        e = strchr(p, ',');
        if (e)
            *e = '\0';
        if (n == 3 || !textport_number(p, 2, &x)) {
            textport_refuse(101, form);
            return;
        }
        const cfg_key_t key = cfg_pid_key(set, n);
        int32_t lo, hi;
        cfg_range(key, &lo, &hi);
        if (x < lo || x > hi) {
            textport_refuse(102, "Outside %s to %s for %s", fixed_fmt(a, sizeof a, lo, 2), fixed_fmt(b, sizeof b, hi, 2), nm[n]);
            return;
        }
        v[key] = (int32_t)x;
        on[key] = true;
        same = same && x == cfg_tune(key);
        if (!e)
            break;
    }
    if (n < 1) {   // one number: KP alone is not the form
        textport_refuse(101, form);
        return;
    }
    const char *why;
    if (!same && !cfg_save_with(v, on, &why))
        refuse_why(why);
    else if (!same)
        net("PID settings saved");
}

// TABLE SET <b1>,<b2>,<b3>,<h>: the PID table's boundaries, as Save on
// PID > Zones. Zone 1 is
// below B1, zone 2 to B2, zone 3 to B3, zone 4 above (B3 0: three zones).
// Boundaries in mbar (1 dp), hysteresis %.
static void table_set(const char *c)
{
    static const char *const form = "Expected: TABLE SET <b1>,<b2>,<b3>,<h>";
    static const cfg_key_t key[4] = { CFG_B1, CFG_B2, CFG_B3, CFG_HYST };
    static const char *const nm[4] = { "B1", "B2", "B3", "H" };
    static const int dec[4] = { 1, 1, 1, 0 };
    int32_t v[CFG_N] = { 0 };
    bool on[CFG_N] = { false }, same = true;
    char buf[LINK_LINE_MAX + 1], a[16], b[16];
    lv_strlcpy(buf, c, sizeof buf);
    char *p = buf, *e = NULL;
    for (int n = 0; n < 4; n++, p = e + 1) {
        e = strchr(p, ',');
        if ((n < 3) != (e != NULL)) {
            textport_refuse(101, form);
            return;
        }
        if (e)
            *e = '\0';
        int64_t x;
        if (!textport_number(p, dec[n], &x)) {
            textport_refuse(101, form);
            return;
        }
        int32_t lo, hi;
        cfg_range(key[n], &lo, &hi);
        if (x < lo || x > hi) {
            textport_refuse(102, "Outside %s to %s for %s", fixed_fmt(a, sizeof a, lo, dec[n]),
                   fixed_fmt(b, sizeof b, hi, dec[n]), nm[n]);
            return;
        }
        v[key[n]] = (int32_t)x;
        on[key[n]] = true;
        same = same && x == cfg_tune(key[n]);
    }
    const char *why;
    if (!same && !cfg_save_with(v, on, &why))
        refuse_why(why);
    else if (!same)
        net("PID table saved");
}

/* A set command taken from the text port, as a NET event "Remote: ...". The
 * screen shows "Network: ..." for these and Modbus's (ui.c). */
static void net(const char *fmt, ...)
{
    char t[64];
    va_list args;
    va_start(args, fmt);
    lv_vsnprintf(t, sizeof t, fmt, args);
    va_end(args);
    events_add("NET", "Remote: %s", t);
}

bool textport_set(const char *c)
{
    const char *why, *v_text;
    int64_t v;
    char a[16];

    if ((v_text = textport_after(c, "SETPOINT")) != NULL) {
        int32_t fs = valve_range_mmbar();
        if (!textport_number(v_text, 3, &v))
            textport_refuse(101, "Expected: SETPOINT <mbar>");
        else if (v < 0 || v > fs)
            textport_refuse(102, "Outside 0 to %s mbar", fixed_fmt(a, sizeof a, fixed_round(fs, 2), 1));
        else if (!valve_set_target((int32_t)v, &why))
            refuse_why(why);
        else
            net("setpoint %s mbar", fixed_fmt(a, sizeof a, fixed_round(v, 2), 1));
    } else if (strcmp(c, "MODE AUTO") == 0) {
        if (!valve_start_auto(&why))
            refuse_why(why);
        else
            net("AUTO started");
    } else if (strcmp(c, "MODE MANUAL") == 0) {
        // Outside AUTO there is nothing to end and nothing is logged, as the
        // Modbus AUTO coil written 0; the valve stays where it is. Off or
        // shutting down it is refused: TURN ON turns it on.
        if (valve_off_why())
            refuse_why(valve_off_why());
        else if (!valve_auto())
            ;
        else if (!valve_to_manual(&why))
            refuse_why(why);
        else
            net("switched to MANUAL");
    } else if (textport_after(c, "MODE")) {
        textport_refuse(101, "Expected: MODE AUTO or MODE MANUAL");
    } else if (strcmp(c, "TURN ON") == 0) {
        // OFF to on, as the double tap: MANUAL with the position kept from
        // Shut down, else NOT HOMED with the start-up question on the
        // screen (no saved position is taken from here). Nothing moves. On
        // already: nothing to do. Shutting down: refused (213).
        if (valve_off_why()) {
            if (!valve_turn_on_net(&why))
                refuse_why(why);
            else
                net("turned on");
        }
    } else if (textport_after(c, "TURN")) {
        textport_refuse(101, "Expected: TURN ON");
    } else if (strcmp(c, "VALVE USE SAVED") == 0) {
        // The start-up question's Use X %: the saved position taken, not
        // verified by homing. Refused (214) once nothing is on offer.
        int32_t pct, within;
        bool had = valvepos_offer_pct(&pct, &within);
        if (!valvepos_use(&why))
            refuse_why(why);
        else if (had)
            net("saved position %s %% used", fixed_fmt(a, sizeof a, fixed_round(pct, 1), 2));
    } else if (textport_after(c, "VALVE USE")) {
        textport_refuse(101, "Expected: VALVE USE SAVED");
    } else if ((v_text = textport_after(c, "VALVE SET AS")) != NULL) {
        // Set as %: the present position taken as <%>, nothing moves, not
        // verified by homing. The same checks as the screen's keypad.
        if (!textport_number(v_text, 2, &v))
            textport_refuse(101, "Expected: VALVE SET AS <%%>");
        else if (v < 0 || v > 10000)
            textport_refuse(102, "Outside 0 to 100 %%");
        else if (!valve_set_position((int32_t)v, &why))
            refuse_why(why);
        else
            net("position set as %s %%", fixed_fmt(a, sizeof a, v, 2));
    } else if ((v_text = textport_after(c, "VALVE SET")) != NULL) {
        if (!textport_number(v_text, 1, &v))
            textport_refuse(101, "Expected: VALVE SET <%%>");
        else if (v < 0 || v > 1000)
            textport_refuse(102, "Outside 0 to 100 %%");
        else if (!valve_goto_pct10((int32_t)v, &why))
            refuse_why(why);
        else
            net("valve to %s %%", fixed_fmt(a, sizeof a, v, 1));
    } else if (strcmp(c, "STOP") == 0) {
        net("STOP");
        (void)cal_capture_cancel();   // STOP ends a sensor capture too
        valve_stop();
    } else if (strcmp(c, "ALARM RESET") == 0) {
        char left[40];
        valve_reset(left, sizeof left);
        if (left[0])
            textport_refuse(210, "Not reset, cause still present: %s", left);
        else
            net("fault reset");
    } else if (strcmp(c, "ALARM OK") == 0) {
        // The screen OK and the Modbus OK coil: clear the strip warning.
        const char *w = valve_warning();
        if (w) {
            events_add("OK", "Warning OK (link): %s", w);
            valve_warning_clear();
        }
    } else if ((v_text = textport_after(c, "PIDS SET")) != NULL) {
        pid_set(v_text);
    } else if ((v_text = textport_after(c, "TABLE SET")) != NULL) {
        table_set(v_text);
    } else {
        return false;
    }
    return true;
}


// Set commands (STOP included) need the Network control switch On.
bool textport_writes(void) { return cfg_remote(); }
