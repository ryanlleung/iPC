#ifndef _UI_H_
#define _UI_H_

#include <stdbool.h>
#include <stdint.h>

#include "lvgl.h"
#include "uikit.h"

/**
 * @brief Screen framework. 480 x 272.
 *
 * Built once on lv_layer_top(), over every screen:
 *   header  0,0 480x40    Back (one screen back; not on Home), title, mode panel
 *   strip   10,216 343x48 status: fault, message (with OK), prompt or info
 *   STOP    361,216 109x48 VALVE STOP (in AUTO: MANUAL), on every screen
 * Home is kept; other screens are created on open and deleted on leave.
 * A keypad or confirm dialog covers 0,40 480x232 except the STOP slot.
 *
 * Motor > Jog (motor_screen.c makes its row) is a framework screen too.
 *
 * Fonts, colours, buttons, cards and the popups are the uikit library's
 * (lib/uikit/uikit.h).
 */

// An icon (a font symbol or a UI_ICON_ below) centred over the label, which
// moves to the bottom: the Menu's tiles. After ui_btn.
void ui_btn_icon(lv_obj_t *btn, const char *icon);

// Screens. A screen's build() makes its objects on scr; refresh() runs at
// 2 Hz while it is shown, fast() (optional) at 10 Hz for moving readings.
typedef struct {
    const char *title;
    void (*build)(lv_obj_t *scr);
    void (*refresh)(void);
    void (*fast)(void);
} ui_screen_t;

// The OFF screen from the first frame (every start is OFF), right
// after the display driver, until ui_init.
void ui_splash(void);
// "<version>, built 18/11/26": the version and the build date (DD/MM/YY).
const char *ui_fw_text(void);
// Seconds since power-up, past the 49.7 day wrap of lv_tick_get.
uint32_t ui_uptime_s(void);
void ui_init(void);            // after the drivers and valve/cfg init
// The colour set: false light, true dark. Rebuilds Home, Menu and the
// frame in the new colours and opens Menu again. Before ui_init it only
// sets the flag (cfg.c, from the saved record).
void ui_set_dark(bool on);
void ui_open(const ui_screen_t *s);
bool ui_showing(const ui_screen_t *s);   // that screen is up
const char *ui_screen_title(void);       // the screen up (the simulator's tests)
void ui_home(void);            // back to Home (deletes the screen left)
void ui_back(void);            // as the header Back
void ui_service(void);         // Motor (its Jog tab)

// Status strip. A message shows for 5 s with an OK, over the screen's own
// line; refusals use it. The strip's action button is Home's.
void ui_home_valve(void);   // homes at once (ui_home.c)
void ui_fault_detail(void);   // the first latched fault's detail (ui_valve.c)
void ui_note(const char *text);   // a confirmation: the plain line, 5 s, with a tick
void ui_note_icon(const char *icon, const char *text);   // the same with another icon (STOP's square)
void ui_mb(char *t);   // "mbar" -> "mb" in place, for shared texts
// Drops what only the text port needs from an event, in place: " (count
// 1350)", " (slot A)", " (switch at count ..)".
void ui_plain(char *t);
// A network note still showing goes: the operator set the same thing.
void ui_net_note_drop(void);
// The longest homing in whole minutes, rounded up ("up to 4 min").
int ui_home_minutes(void);
const char *ui_steps(char *buf, size_t n, int32_t steps);   // "1 step", "-120 steps"
void ui_msg(const char *text);
void ui_wake(void);   // the backlight to full, as a touch does
void ui_msg_no_ok(const char *text);   // the same without the OK (Restarting)
// CAUTION: a white line with a yellow edge
// and the triangle, for a state to look at that stops nothing.
typedef enum { UI_STRIP_INFO, UI_STRIP_PROMPT, UI_STRIP_CAUTION, UI_STRIP_WARN, UI_STRIP_FAULT } ui_strip_kind_t;
// icon: a font symbol (LV_SYMBOL_...), one of the drawn icons below, or
// NULL; drawn grey on an info line. Warning
// and fault lines take the triangle. UI_ICON_MODE: the status line's icon,
// picked from the valve state, with the pressure sparkline.
#define UI_ICON_MODE   "\x01m"
#define UI_ICON_VALVE  "\x01v"
#define UI_ICON_TARGET "\x01t"
#define UI_ICON_TREND  "\x01p"   // a chart with a pressure line (the Menu's Trend tile)
#define UI_ICON_MOTOR  "\x01o"   // body, end plate and shaft (the Menu's Motor tile)
#define UI_ICON_PID    "\x01k"   // two sliders (the Menu's PID tile)
#define UI_ICON_GAUGE  "\x01g"   // a dial and needle (the Menu's Pressure sensor tile)
#define UI_ICON_MOON   "\x01d"   // a crescent (the Menu's Dark mode tile)
#define UI_ICON_SUN    "\x01l"   // a disc and rays (the same tile in dark: Light mode)
void ui_strip_set(ui_strip_kind_t kind, const char *icon, const char *text);
// Redraws the frame (header, strip, the screen's refresh) within 0.1 s
// rather than at the next 0.5 s refresh; for a state the strip must show
// at once.
void ui_refresh_soon(void);
void ui_strip_action(const char *text, const char *small, lv_event_cb_t cb);   // NULL text: none

// Restart at once (the Power options question's Restart).
void ui_restart_now(void);
// The Power options question (the power icon, and System's Power button).
void ui_shutdown_ask(void);
// The closed-switch question opens itself on every screen (ui.c).

// Home and Menu (ui_home.c).
extern const ui_screen_t ui_scr_home, ui_scr_menu;
void ui_status_line(void);     // mode/move line, in a screen's refresh()
void ui_reset_fault_event(lv_event_t *e);   // the strip's Reset fault (ui_home.c)
// Resets what can be reset; true with the text when a fault stays (ui_home.c).
bool ui_reset_faults(char *t, size_t n);
// Home and Set position (ui_home.c): ui_home_ask the Home confirm,
// ui_set_position_ask the Set position as keypad, ui_position_ask both
// (Home valve on Home's Valve tile while not homed).
void ui_home_ask(void);
void ui_set_position_ask(void);
void ui_position_ask(void);
int32_t ui_pct_shown(int32_t milli);   // valve % as shown (2 dp), in 0.01 %, 0 to 10000
// Trend and the strip's pressure sparkline (ui_trend.c). The sparkline
// redraws when invalidated (the strip does it at each new sample); a tap
// opens Trend.
extern const ui_screen_t ui_scr_trend;
lv_obj_t *ui_spark(lv_obj_t *parent, int32_t x, int32_t y, int32_t w, int32_t h);
// Events, Diagnostics (ui_valve.c).
extern const ui_screen_t ui_scr_faults, ui_scr_diag;
// The settings pages on the Menu (ui_settings.c): System and its IP page,
// Valve, Motor, PID, Pressure sensor.
extern const ui_screen_t ui_scr_namenet, ui_scr_netaddr, ui_scr_valve_set, ui_scr_motor, ui_scr_tune, ui_scr_sensor_cal;
// The header's unsaved icon: asks to save what is in use and not saved.
void ui_unsaved_ask(void);
// The Menu's Reset to factory tile: asks, then resets (cfg_reset_factory).
void ui_factory_reset_ask(void);

#endif // _UI_H_
