# iPC text port commands

The text port and Modbus both support pressure and valve control, PID tuning and the start-up position prompt. Use the text port to set the clock or retrieve event entries. Modbus exposes an event count. Homing, calibration, motor settings, Shut down and Restart require the touchscreen. See the [Modbus register map](modbus-register-map.md) for the operations available over Modbus.

Connect to TCP port 8888 (for example PuTTY in Raw mode). One client at a time; a new connection replaces the old. Send upper case ASCII, a line ending in LF or CR LF, at most 96 characters. Replies end in CR LF.

- No echo, and nothing is sent unasked: faults, warnings and switch changes go to the event log (`EVENT?`) and show in `ALARM?` and `MODE?`.
- A query (ending in `?`) replies one line starting with its own words, the value then the unit: `PRESSURE 4.625 mbar`, `VALVE 34.12 %`, `VALVE NONE` when there is no value. Pressure 3 dp, setpoint 1 dp, valve 2 dp, room pressure 2 dp.
- A set command replies nothing when accepted, and `ERR <code> <text>` when refused. End a line that sets something with a query (`SETPOINT 5;MODE AUTO;MODE?`) to always get one line back.
- Commands can share a line with `;`: they run in order, the query replies come back on one line joined by `;`, and the first `ERR` ends the line. `EVENT?` is the only multi-line reply and must be on a line of its own.

| Command | Reply or action |
| --- | --- |
| `SETPOINT <mbar>` | The pressure setpoint, 0 to the sensor range, kept to 0.1 mbar. Does not start AUTO |
| `MODE AUTO` / `MODE MANUAL` | Start regulating after the entry checks / stop regulating, the valve stays where it is. Both refused (`ERR 213`) while OFF or shutting down |
| `TURN ON` | Turn the controller on from OFF, as a double tap on the screen: the screen shows the start-up logo and bar, then Home. MANUAL when the valve position was kept from Shut down; otherwise NOT HOMED, with the start-up question waiting on the screen, and moves and AUTO answer `ERR 204` until the valve is homed on the screen or its position set (`VALVE USE SAVED`, `VALVE SET AS`, or the screen). The text port does not home. Nothing moves. Taken with nothing done when already on; refused (`ERR 213`) while shutting down |
| `VALVE SET <%>` | Move the valve, 0 to 100 % in 0.1 steps; MANUAL only, valve homed or its position set |
| `VALVE USE SAVED` | Take the saved position on offer (`VALVE SAVED?`) as the valve position, as Use X % on the start-up question: MANUAL, nothing moves, not checked against the limit switch (Valve > Position reads Homed: No). The start-up question on the screen closes. `ERR 214` when no saved position is on offer; refused while OFF (`ERR 213`) |
| `VALVE SET AS <%>` | Take the present valve position as <%>, 0 to 100, 2 dp, as Set as % on the screen: MANUAL, nothing moves, not checked against the limit switch (Homed: No). Taken while NOT HOMED (the start-up question on the screen closes) or once the position is set. Refused in AUTO (`ERR 202`), during homing (`ERR 201`), with a fault latched (`ERR 203`), while the valve moves (`ERR 212`), while OFF (`ERR 213`), and after a change of the motor Direction until the valve is homed (`ERR 204`) |
| `STOP` | Stop the valve now; in AUTO it also ends AUTO. Cancels homing, a shut down and a calibration capture. The only stop. Shut down itself is on the screen only |
| `ALARM RESET` / `ALARM OK` | Clear the latched faults whose cause has gone / clear the strip line that waits for OK (AUTO stopped by W-1 or by a fault, Shut down stopped), as the screen's OK |
| `TIME SET <YYYY-MM-DD> <HH:MM:SS>` | Set the clock |
| `PIDS SET <zone>,<kp>,<ti>[,<kd>]` | Set and save the gains of PID zone 1 to 4, as Save on the PID page: KP in %/mbar, TI in min (0 off), KD in %/(mbar/s) (0 off, left as it is when not given), 2 dp. KP 0.01 to 100, TI and KD 0 to 100. Taken in AUTO too, at the next control step. Each change is a settings save in flash (it also saves any other setting in use on the screen and not yet saved), so send it when the gains change, not every poll; gains equal to the present ones write nothing |
| `TABLE SET <b1>,<b2>,<b3>,<h>` | The PID table's boundaries and hysteresis, saved as `PIDS SET` (as Save on PID > Zones): boundaries B1, B2 and B3 in mbar (1 dp, 0.1 to 1000; zone 1 below B1, zone 2 to B2, zone 3 to B3, zone 4 above; B3 0 for three zones), hysteresis H in % of the boundary (0 to 40). B2 must be above B1, and B3 (unless 0) above B2, by more than H either side (`ERR 102`) |
| `PRESSURE?` | `PRESSURE 4.625 mbar` or `PRESSURE NONE` |
| `SETPOINT?` | `SETPOINT 5.0 mbar` or `SETPOINT NONE` |
| `MODE?` | `MODE MANUAL`, `MODE AUTO`, `MODE HOMING`, `MODE NOT HOMED`, `MODE SHUTDOWN` (going to 0 % for Shut down) or `MODE OFF` |
| `VALVE?` / `VALVE MOVING?` | `VALVE 34.12 %` or `VALVE NONE` / `VALVE MOVING 1` while moving or homing, else 0 |
| `VALVE SAVED?` | The saved position the start-up question offers, while it is on offer: `VALVE SAVED 30.00 %`, or `VALVE SAVED 30.00 % WITHIN 2.5 %` when it was saved during a move (it may be up to that far off, as the question says). `VALVE SAVED NONE` when nothing is on offer: the position is set or was kept from Shut down, homing has started, or nothing was saved |
| `BAROMETER?` | `BAROMETER 1013.25 mbar` or `BAROMETER NONE` (Pressure 21 Click not fitted or not reading) |
| `ALARM?` | `ALARM NONE`, or the active alarms joined by `\|`, faults first: `<tag>,<0\|1>,<text>`. For a fault, 1 when `ALARM RESET` clears it now; for a warning, 1 when `ALARM OK` clears it |
| `EVENT? [<n>]` | `EVENT <n>`, then n lines `<age s>,<tag>,<text>`, newest first; default 1, at most 100 |
| `TIME?` | `TIME 2026-10-27 11:05:00` or `TIME NONE` |
| `HOURS?` | `HOURS 336.0 h`: the run time, the time the controller has been powered over its life, in 0.1 h. Saved every 10 min and at Shut down; nothing resets it |
| `PIDS?` | `PIDS 2,0.06,0.60,0.00,0.12,0.80,0.00,0.60,1.00,0.00,0.20,0.25,0.00` (the factory gains): the zone in use (in AUTO the one the table has switched to, else the one AUTO would start with), then KP, TI, KD of zones 1 to 4 |
| `TABLE?` | `TABLE 6.0,9.0,14.0,5` (the factory table): the PID table's B1, B2, B3 in mbar and H in % |
| `*IDN?` | `MercShore,iPC,<chip id>,<version>` |

## Error codes

A refused command replies `ERR <code> <text>`.

| Code | Meaning |
| --- | --- |
| 100 | Unknown command: anything not in the tables above, while Network control is On. While it is Off, unrecognised input answers 211 |
| 101 | Not in the expected form |
| 102 | Outside the range |
| 103 | Line too long |
| 104 | `EVENT?` not on its own line |
| 201 | Homing, STOP to cancel |
| 202 | Switch to MANUAL first |
| 203 | Reset the fault first |
| 204 | Home the valve first (for `VALVE SET AS` after a change of the motor Direction, the text says so) |
| 205 | No valid pressure |
| 206 | Set a setpoint first |
| 207 | Setpoint outside the sensor range |
| 208 | Not used |
| 209 | Control settings not set |
| 210 | Not reset, cause still present |
| 211 | Read only over the network (Network control is Off) |
| 212 | The valve cannot move now (the limit switch, Close or Open held on the screen, the switch question waiting, a calibration point being taken), the valve is moving (`VALVE SET AS`), or the clock is not running |
| 213 | Controller off (`TURN ON` turns it on) or shutting down (`STOP` cancels the shut down) |
| 214 | No saved position on offer (`VALVE USE SAVED`) |
