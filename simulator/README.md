# iPC simulator

The simulator runs the controller's firmware in a web browser, over a simulated bench.

`ipc-wasm.js` is the firmware in `firmware/` compiled to WebAssembly. The screens, messages, fault numbers, settings and behaviour are the board's own code, not a copy of it. Only the hardware underneath is simulated. The bundle is rebuilt with every firmware change, so it matches the firmware beside it.

## Use

Open `index.html` in a browser, from a file or a web server. Nothing needs building.

| Control on the page | What it does |
| --- | --- |
| Screen | The 480 x 272 touchscreen. Use the mouse or a finger |
| Console under the screen | The text port (port 8888). The page shows each line sent; the board does not echo |
| Bench panel | Switches the helium supply and the rotary pump, unplugs the Druck or the Power Monitor Click, stops its conversions or dips its supply, opens the Druck to room air, lowers or raises the excitation, sets the motor supply, slips the needle, breaks or sticks the limit switch or makes it trip early, heats the controller and turns the needle by hand |
| Speed | Paused, real time, 10 x, 60 x, or as fast as the computer allows (about 1000 x with the screen still). A finger on the screen always runs at real time |
| Power cycle | Restarts the firmware and keeps the flash |
| New board | Restarts the firmware and erases the flash |

**Network control.** This is the board's own switch on Menu > System. It is On on a new board and saved as it is set. While it is Off, the console answers set commands with `ERR 211`.

## What is simulated

| On the board | In the simulator |
| --- | --- |
| Display and touch panel | A 480 x 272 canvas. A press lasts at least 80 ms |
| Stepper 3 Click outputs and the TIM7 step interrupt | `stepper3.c`, changed only where it writes fixed hardware addresses (see [Build](#build)), with its timer counted in simulated microseconds. The four outputs turn a simulated motor, so Direction (Motor > Settings) acts as on the board. The coil order is 0-2-1-3 |
| Needle valve and limit switch | A needle with 16512 steps a turn that seats 30 steps past the switch. Switch faults: broken wire, stuck, trips early |
| Druck transducer through the Power Monitor Click | The pressure of the pumping line, read through the 5 % input loading. Open to room air for calibration |
| Pressure 21 Click | The room pressure set on the bench panel, 1013.2 mbar unless changed |
| Boost 10 Click, motor 12 V supply, Power Monitor Click temperature | Bench controls: excitation, supply volts, controller temperature. The motor stalls without its supply |
| Serial flash (settings, saved position) | 8 MB in memory, kept in the browser between visits |
| Port 8888 | The console under the screen |
| Real-time clock | The computer's clock at power-up |
| Backlight | Dims to 20 % after 10 min with no touch and, while OFF, goes dark 30 s after the last touch, as on the board |

## The pumping line

The pumping line is not a model of a cryostat. It only gives the screens a pressure to show. The valve position gives a pressure from the table below, and the line pressure follows it through a 20 s lag with a little slow noise. The table suits the factory PID table, so AUTO settles on the factory gains.

| Valve, % open | 0 | 38.5 | 39 | 39.5 | 40 | 42 | 44 | 50 | 100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Pressure, mbar | 0.7 | 0.9 | 3.0 | 5.5 | 7.9 | 17.1 | 25.1 | 41.2 | 58.3 |

With the helium supply off the line falls to 0.7 mbar. With the rotary pump off it fills towards 1000 mbar.

## Not simulated

- **Ethernet and Modbus TCP.** The build is the host build (`IPC_LINK_ETHERNET 0`), which has no network. Diagnostics reads Network "No client".
- **The mikroBootloader and the watchdog's timing.** An LVGL assert stops the page and restarts the firmware with the reset reason watchdog.
- **Real speed.** Redraw times are the browser's, not the STM32's. The LVGL heap is the board's 64 KB.
- **A late step interrupt.** A move cannot time out by itself here. The tests provoke it with `sim_set(24, 1)`, which stops the step interrupt; the page has no control for it.
- **A real cryostat.** The pumping line is a table and a lag. The Druck and the Power Monitor Click are models. Pressures, times and noise differ from a real cryostat's.

## Build

```
pip install ziglang==0.13.0
simulator/wasm/build.sh
```

`wasm/build.sh` rebuilds `ipc-wasm.js` from `firmware/`. Run it after every firmware change. It needs zig 0.13, for its WebAssembly C library, and a shell.

The application, the screens and the libraries are compiled as they are. The only file changed is `stepper3.c`, by a few `sed` lines for fixed hardware addresses (NVIC, PRIMASK); the script stops if those lines change. `main.c` is compiled whole, and `sim_run()` repeats its loop body. The hardware drivers (display, touch, serial flash, Ethernet, `clicks.c` and `baro.c`) and the Modbus server are not compiled.

The stand-ins for the hardware are in `wasm/`:

| File | Holds |
| --- | --- |
| `include/` | Register structs for GPIO, RCC, TIM7, ADC1, RTC, PWR and IWDG, stand-ins for the mikroSDK board, delay, display, touch and digital output headers, and the LVGL configuration (the firmware's `lv_conf.h` without the CCM section) |
| `sim_main.c` | Registers, timer, flash, display, touch, and the calls the page makes |
| `sim_clicks.c` | `clicks.c` with its readings taken from the bench model |
| `bench.c` | Pumping line (table and lag), motor, limit switch, Druck and supplies |
| `textfit.c` | The label measurements used by `tests/text-fit.js`, `tests/label-jitter.js` and `tests/run.js` |

## Tests

All tests run in node from the repository root. `page.js` also needs Playwright with Chromium.

| Command | Checks | Time |
| --- | --- | --- |
| `node simulator/tests/run.js [--png dir]` | Bench scenarios against the build (listed below). `--png` saves captures of the screen at chosen steps, through `tools/ui-preview/render.py` (Python 3 with Pillow) | 15 s |
| `node simulator/tests/remote-only.js` | The text port's command set, with Network control On: commands outside the remote set answer `ERR 100`; homing on the screen, then the valve, AUTO, STOP and `*IDN?` from the link | 1 s |
| `node simulator/tests/tcp-board-test.js` | Starts `tcp-board.js` with Network control On and Off, and checks its start-up, query replies, and a setpoint write and STOP: taken with Network control On, refused with `ERR 211` with it Off | 1 s |
| `node simulator/tests/page.js [shot.png]` | The page in Chromium: taps, homing, a console command, settings kept over a reload | 15 s |
| `node simulator/tests/text-fit.js [--depth N] [--verbose]` | Checks label bounds on the screens and dialogs visited by the test (default crawl depth 6) | 2 min |
| `node simulator/tests/label-jitter.js` | No label moves while its text stays the same, and no time of day goes back | 15 s |

**`run.js` scenarios**

- Boot and the bundled firmware version.
- Homing from the screen, Set as %, what MANUAL moves need, and the homing Return.
- Starting AUTO from MANUAL, and a setpoint change in AUTO.
- Home's PID and IP tiles, the Menu, and a popup closed by a tap on anything greyed.
- Motor power loss, and a move or a homing that runs past its time.
- Jog, its speed, and Limit override.
- Tuning edits and saves in AUTO.
- Faults F-1 to F-3 and warning W-1.
- A slipping needle and a lost helium supply in AUTO: AUTO stays on, nothing raised, the valve winds to 100 %.
- A pump stopped for 32 min without AUTO ending, and a hot chip without an alarm.
- Settings and the saved position over a power cycle; a record saved in an older layout.
- Save, Undo and Factory reset.
- Dark mode: at once, saved, and kept over a power cycle.
- Sensor calibration: the vacuum and air points, a refused point, and the room sensor lost during a capture.
- The System, Pressure sensor and Diagnostics pages.
- Shut down and OFF: from the screen, from AUTO and while not homed, STOP cancelling it, Close the valve unticked, the switch reached before 0 %, and the power-up after it.
- Network control On and Off.
- The PID table over the text port, and the zone changes with their hysteresis.
- The Disable switch: its range, From and To, and On or Off kept over a power cycle.
- `TURN ON` from the network: after Shut down (MANUAL), without it (NOT HOMED, the start-up question on the screen), while shutting down and with Network control Off.
- Home's strip after the position is set without homing (Set as %, Use X %), through Shut down, and cleared by homing.
- The start-up question answered from the network (`VALVE SAVED?`, `VALVE USE SAVED`, `VALVE SET AS`), AUTO resumed after a power cut in AUTO, and the refusals.
- The tick moved 50 days on, past its 49.7 day wrap.
- The backlight.
- The text port's reply rules and error codes.

**`text-fit.js`**

- It taps through every screen, tab, popup and keypad reachable in six taps from thirteen starting states: not homed, MANUAL, AUTO, each fault, the W-1 question, a homed valve shut down and turned on again, the start-up question, off, high readings, and every setting at the top and bottom of its range with a long address.
- It types the longest entry into every keypad and shows every message, question and keypad refusal in the source with long values filled in.
- A label fails if its text is wider than its box, wraps past its box, is cut by the card or button it is in, or comes within 3 px of its neighbour.
- A status line fails at more than two lines on the strip.

**`label-jitter.js`**

- It samples every screen reachable in three taps from Home, every 0.1 s for 6 s.
- It runs in MANUAL with the pressure held near 0.95, 6, 9, 10, 14 and 99.95 mbar, and in AUTO at 1, 6, 9, 10 and 14 mbar. These are the digit and zone edges, and 10 mbar.
- It checks labels only. The Events rows and the Trend are drawn, not labels.

### A simulated board on a TCP port

```
node simulator/tests/tcp-board.js [port] [speed] [--remote-off] [--off] [--power-cut]
```

This serves the simulated board on a TCP port, 8888 by default, for a program that talks to the text port. Pass port 0 for any free port.

- `speed` runs the simulation that many times faster than the clock, 1 by default.
- The board starts homed, in MANUAL at 5 % open, with the factory settings.
- Start-up fails if the homing or the first move fails.
- `--remote-off` starts it with Network control Off.
- `--off` shuts it down after start-up: the valve closes to 0 % and the controller is OFF, so `MODE AUTO`, `MODE MANUAL` and `VALVE SET` answer `ERR 213` until `TURN ON`.
- `--power-cut` restarts it from its own flash as after a power cut without Shut down: OFF, `VALVE SAVED 5.00 %`, and once turned on NOT HOMED until `VALVE USE SAVED` or `VALVE SET AS`.
