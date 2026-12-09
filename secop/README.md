# iPC Frappy driver

A [Frappy](https://github.com/SampleEnvironment/frappy) driver for the iPC pressure controller. It runs on a Frappy server, holds the connection to the controller's text port (TCP 8888) and gives SECoP clients the controller as five modules.

`docs/text-port-commands.md` is the specification of the commands, replies and error codes the driver uses.

## Set-up

1. Use the Frappy the server already runs. On a machine without one, install it with `pip install frappy-core` (tested with 0.20.4).
2. Put the `secop` folder on `PYTHONPATH`, or copy `frappy_ipc` next to the server's other driver packages.
3. Copy `cfg/ipc_cfg.py` into the server's configuration folder. Make one copy per board, each with its own node name and SECoP port.
4. Set the board's address in the `IPC_URI` environment variable, or edit the default in the file. The form is `tcp://<address shown on the screen>:8888`.
5. On the board, check that Menu > System > Network control is On. It is On on a new board.
6. Start the server:

   ```
   frappy-server -c ipc_cfg.py ipc
   ```

The board takes one connection on port 8888 at a time, and a new one replaces the old. While the Frappy server is connected, close any terminal on that port.

## Modules

| Module | What it is | Used for |
| --- | --- | --- |
| `pressure` | Line pressure and its control | Reading the pressure, writing the setpoint, starting and ending AUTO |
| `valve` | Needle valve position | Reading and moving the valve in MANUAL, answering the start-up question |
| `room_pressure` | Room pressure from the Pressure 21 Click | Reading only. Leave the module out of the configuration if the Click is not fitted |
| `system` | The whole controller | The mode, faults and warnings, reset, turning on, the clock, the event log, the firmware version, the run time |
| `pid` | The PID table | The gains of zones 1 to 4 and where the zones start |

The modules follow the SECoP controller pattern: `pressure` controls `valve`. Writing either target takes control, as SECoP clients expect:

- writing `target` on `pressure` sets the setpoint and starts AUTO;
- writing `target` on `valve` ends AUTO and moves the valve in MANUAL.

## A first session

The board starts OFF at every power-up. The steps below use the names a SECoP client lists (see [Names on the node](#names-on-the-node)).

1. Run `_turn_on` on `system`. The board is then in MANUAL if the valve position was kept from Shut down, else NOT HOMED.
2. In NOT HOMED, read `_saved_position` on `valve`. If it shows an opening you can accept, run `_use_saved_position`. If you know the actual opening, `_set_position_as` accepts that value in %. Both commands trust the supplied position. If the position is uncertain, home the valve at the touchscreen before continuing.
3. Write `target` on `pressure`. AUTO starts and `status` reads BUSY, then IDLE within 0.5 mbar of the setpoint.
4. `stop` on `pressure` ends AUTO with the valve where it is.

After a power cut in AUTO, follow the same sequence. Read the saved position after turn-on. It can be empty or include an uncertainty if the valve was moving.

## Parameters and commands

In the tables, R is a parameter that is read, RW one that is also written, and C a command.

### `pressure`

| Name | | What it is |
| --- | --- | --- |
| `value` | R | Line pressure, mbar |
| `target` | RW | Setpoint, mbar, 0.1 mbar steps. Writing it sets the setpoint and starts AUTO. The driver cannot set it without starting AUTO |
| `control_active` | RW | True in AUTO. Writing true starts AUTO at the present setpoint (`MODE AUTO`), with the board's entry checks. Writing false ends AUTO with the valve where it is (`MODE MANUAL`) |
| `status` | R | See [Status](#status) |
| `stop` | C | Stop regulating: AUTO ends and the valve stays where it is. It sends the board's `STOP`, as `stop` on `valve` does |

### `valve`

| Name | | What it is |
| --- | --- | --- |
| `value` | R | Valve position, % open |
| `target` | RW | Valve position to go to, 0 to 100 %. Writing it ends AUTO first (MANUAL) |
| `controlled_by` | R | `pressure` in AUTO, `self` in MANUAL |
| `status` | R | See [Status](#status) |
| `stop` | C | Stop the valve move now (`STOP`). In AUTO this ends AUTO. It also cancels homing and Shut down |
| `saved_position` | R | The saved position the start-up question offers while the valve is not homed after a power-up, as the question says it: `30.00 %`, or `30.00 % within ±2.5 %` when it was saved during a move. Empty when none is on offer |
| `use_saved_position` | C | Take the saved position, as Use X % on the start-up question. Refused when none is on offer |
| `set_position_as` | C | Argument 0 to 100 %. Take the present valve position as that %, as Set as % on the screen |

After `use_saved_position` or `set_position_as` the board is in MANUAL. Nothing moves, and the position is not checked against the limit switch.

### `room_pressure`

| Name | | What it is |
| --- | --- | --- |
| `value` | R | Room pressure, mbar |

### `system`

| Name | | What it is |
| --- | --- | --- |
| `mode` | R | The controller mode as the board gives it: `OFF`, `NOT HOMED`, `HOMING`, `MANUAL`, `AUTO` or `SHUTDOWN`. It reads the mode also while a fault or warning fills the status text of `pressure` |
| `alarm_text` | R | The active faults (`F-n`) and warnings (`W-n`) with their texts, as the screen words them: `F-1 No pressure signal`. Several are joined by `; `. Empty if none |
| `reset` | C | Clear latched faults whose cause has gone, as Reset fault on the screen. It also clears the strip line that waits for OK (AUTO stopped by W-1 or by a fault, Shut down stopped), as OK on the screen |
| `turn_on` | C | Turn the controller on from OFF, as a double tap on the screen: MANUAL with the valve position kept from Shut down, else NOT HOMED. Nothing moves. Does nothing when the controller is on |
| `time` | R | The board clock, `2026-12-01 23:30:00`. Empty when the clock is not set |
| `sync_time` | C | No argument. Sets the board clock from the clock of the computer the Frappy server runs on (its local time), and gives back the board clock as it then reads |
| `events` | C | Argument 1 to 100. Gives that many events from the board's log, newest first, each `date time, tag, text` |
| `last_event` | R | The newest event in the log, in the same form |
| `firmware` | R | Firmware version |
| `serial` | R | Chip id of the board |
| `run_time` | R | Time the controller has been powered over its life, h, in 0.1 h. The board saves it every 10 min and at Shut down |

### `pid`

| Name | | What it is |
| --- | --- | --- |
| `zone` | R | The PID zone in use, 1 to 4: in AUTO the zone the table has switched to, else the one AUTO would start with |
| `kp1` to `kp4` | RW | KP of zones 1 to 4, % per mbar, 0.01 to 100 |
| `ti1` to `ti4` | RW | TI of zones 1 to 4, min, 0 to 100, 0 off |
| `kd1` to `kd4` | RW | KD of zones 1 to 4, % per mbar/s, 0 to 100, 0 off |
| `zone2_from`, `zone3_from`, `zone4_from` | RW | The pressure where zones 2, 3 and 4 start, mbar, 0.1 to 1000. `zone4_from` 0 for three zones |
| `hysteresis` | RW | How far past a boundary the pressure goes before the zone changes, % of the boundary, 0 to 40 |

Writing a value saves it on the board, as Save on the PID page.

### Names on the node

`value`, `target`, `status`, `control_active`, `controlled_by`, `stop` and `reset` are SECoP predefined names. The node lists every other name in the tables with a leading underscore: `_saved_position`, `_use_saved_position`, `_set_position_as`, `_mode`, `_alarm_text`, `_turn_on`, `_time`, `_sync_time`, `_events`, `_last_event`, `_firmware`, `_serial`, `_run_time`, and all of `pid` (`_zone`, `_kp1`, `_zone2_from`, `_hysteresis` and so on).

### What the driver does not reach

- Homing, calibration, the motor settings, the settings other than the PID table, Shut down and Restart are on the touchscreen only.
- Of the start-up question the driver gives the two answers that set the position (`use_saved_position`, `set_position_as`). Home valve is on the screen.
- The link module (`ipc_io`) is not exported, so no SECoP client can send raw text commands. Every command of the text port has its place in the tables above.

## Status

`status` on `pressure` and on `valve` follows the board. For each module, the first row that applies gives the status. A dash means the state does not change that module's status.

| Board state | `pressure` | `valve` |
| --- | --- | --- |
| No pressure reading | ERROR | - |
| A fault (F-n) | ERROR | - |
| OFF | DISABLED | DISABLED |
| Shut down closing the valve | BUSY | BUSY |
| Homing | BUSY | BUSY |
| Not homed | WARN | WARN |
| A warning (W-n) | WARN | - |
| AUTO, more than 0.5 mbar from the setpoint | BUSY | - |
| Valve moving | - | BUSY |
| AUTO within 0.5 mbar of the setpoint, or MANUAL | IDLE | IDLE |

The 0.5 mbar band is the driver's, not the board's target band. The status text names the fault or warning (`fault F-1`), and `alarm_text` on `system` gives its text.

## How it behaves

### Polling

Each poll sends its queries on one line.

| Poll | Every | Line sent |
| --- | --- | --- |
| Pressure | 1 s | `PRESSURE?;SETPOINT?;MODE?;ALARM?` |
| Valve | 2 s | `VALVE?;MODE?;VALVE MOVING?;VALVE SAVED?` |
| Room pressure | 10 s | `BAROMETER?` |
| Mode, faults and warnings | 1 s | `MODE?;ALARM?` |
| Newest event | 5 s | `EVENT? 1` |
| Clock, firmware version, run time | 10 s | `TIME?`, then `*IDN?`, then `HOURS?` |
| PID table | 10 s | `PIDS?;TABLE?` |

The driver also sends `*IDN?` when it connects, and `SETPOINT`, `MODE AUTO`, `MODE MANUAL`, `VALVE SET`, `VALVE USE SAVED`, `VALVE SET AS`, `STOP`, `ALARM RESET`, `ALARM OK`, `TURN ON`, `TIME SET`, `EVENT? <n>`, `PIDS SET` and `TABLE SET`.

### Network control

The board takes set commands only while Menu > System > Network control is On. It is On on a new board and saved as it is set.

While it is Off the readings, the clock and the event log still read. Every change (target, mode, valve, stop, alarm reset, turn on, the valve position, the clock, the PID table) comes back as `Read only over the network` (`ERR 211`).

### OFF and Shut down

The board starts OFF at every power-up. `turn_on` on `system` turns it on, as a double tap on its screen does. Shut down is on the screen only.

| Board state | `MODE?` answers | Both modules read | A new target | `turn_on` |
| --- | --- | --- | --- | --- |
| OFF | `OFF` | DISABLED, `controller off: _turn_on on the system module, or a double tap on the screen, turns it on` | Refused, `ERR 213` `Controller is off` | Turns it on |
| Shut down closing the valve | `SHUTDOWN` | BUSY; `stop` cancels it | Refused, `ERR 213` `Shutting down, STOP to cancel` | Refused, the same |

### The valve position after a power-up

After `turn_on` the board is in MANUAL, both modules IDLE, when the valve position was kept from Shut down.

After a power-up without Shut down it is NOT HOMED. Both modules read WARN, and a new target or valve move is refused with `ERR 204` `Home the valve first` until the valve position is set with `use_saved_position` or `set_position_as` on `valve`.

The question on the screen then closes, both modules read IDLE in MANUAL, and a new target starts AUTO. Neither answer is checked against the limit switch: home the valve at the screen when someone is there (the driver cannot home).

### Event log

The board keeps its last 100 events (faults, warnings, mode and setpoint changes, homing, saves, sets taken over the network) and empties the log at a restart.

- `events` on `system` gives the last 1 to 100 of them, newest first.
- `last_event` follows the newest one, so a client that records parameter changes keeps the log as it grows.

The board sends each event's age, not its date. The driver works the date and time out with the server's clock, so they are right whether or not the board clock is set.

### PID table

`pid` holds the same settings as Menu > PID on the screen: the gains of the four zones and the pressures where zones 2, 3 and 4 start.

- Writing one value sends the whole zone (`PIDS SET`) or the whole table (`TABLE SET`) with the other values as the board holds them, and reads the result back.
- The board saves each change in its flash, as Save on the PID page does (with any other setting in use on the screen and not yet saved). It takes the change in AUTO at the next control step and keeps it through a power cycle.
- Write a value when it changes, not in a loop. A value equal to the present one writes nothing.
- The board checks the order of the zones: `zone3_from` must be above `zone2_from`, and `zone4_from` (unless 0) above `zone3_from`, by more than the hysteresis either side. A write that breaks this comes back with the board's reason (`ERR 102`). To move a boundary past the next one, move the next one out of its way first.

### Alarms

The board raises three faults (F-1 to F-3) and one warning (W-1).

- `alarm_text` on `system` lists all active ones with their texts, faults first, as `ALARM?` gives them.
- `pressure` shows a fault as ERROR and a warning as WARN in its `status`. `valve` keeps the status of the valve itself.
- `reset` on `system` clears a fault whose cause has gone and the strip line that waits for OK. A fault whose cause is still there is refused with the board's reason (`ERR 210`).

The board does not check that the pressure follows the valve in AUTO, so `alarm_text` stays empty when the needle is blocked or the helium supply is lost.

## Errors

An `ERR` from the board comes back to the SECoP client as an error with the board's text, for example `Switch to MANUAL first`. The codes a client meets most:

| Code | Board's text | When |
| --- | --- | --- |
| `ERR 211` | `Read only over the network` | Any change while Network control is Off |
| `ERR 213` | `Controller is off` or `Shutting down, STOP to cancel` | A new target while OFF or shutting down, or `turn_on` while shutting down |
| `ERR 204` | `Home the valve first` | A new target or valve move while the valve is not homed and its position not set |

The two valve position answers are refused in these states:

| Command | Refused with |
| --- | --- |
| `use_saved_position` | `ERR 214` `No saved position on offer`; `ERR 213` while OFF |
| `set_position_as` | `ERR 202` in AUTO, `ERR 201` while homing, `ERR 203` with a fault latched, `ERR 212` while the valve moves, `ERR 213` while OFF, `ERR 204` after a change of the motor Direction until homed |

Every code is listed in [`docs/text-port-commands.md`](../docs/text-port-commands.md#error-codes).

## Files

| File | Holds |
| --- | --- |
| `frappy_ipc/ipc.py` | The driver: `IpcIO`, `Pressure`, `Valve`, `RoomPressure`, `System`, `Pid` |
| `cfg/ipc_cfg.py` | A Frappy configuration for one board |
| `tests/fake_ipc.py` | A stand-in board, for testing without hardware |
| `tests/run.py` | Runs the driver against the stand-in board or the simulated board |

## Tests

```
pip install frappy-core
python secop/tests/run.py
python secop/tests/run.py --sim
```

| Run | The board is | Needs | Time |
| --- | --- | --- | --- |
| `run.py` | `tests/fake_ipc.py`. It reaches the screen-only states through `TEST` lines that a real board does not have | Python, frappy-core | 20 s |
| `run.py --sim` | The firmware compiled to WebAssembly (`simulator/tests/tcp-board.js`), run ten times faster than the clock and started four times: Network control On, Off, shut down (then turned on with `turn_on`), and after a power cut without Shut down (then turned on, the saved position taken with `use_saved_position`, and AUTO started) | Python, frappy-core, node | 25 s |

The test starts a board and a Frappy server on local ports and checks, in order:

- readings, the mode, the firmware version and the run time;
- the setpoint starting AUTO, a valve move ending AUTO, stop, and `control_active` starting and ending AUTO;
- the clock (`sync_time`) and the event log (`events`, `last_event`);
- the PID table (read, each value written, the refused orders);
- reset, an out-of-range setpoint and the room pressure;
- a fault and a warning cleared by `reset`;
- Network control Off (`ERR 211`), shutting down and OFF (`ERR 213`);
- `turn_on` from OFF (MANUAL after Shut down; NOT HOMED after a power-up);
- the valve position answers (`saved_position`, `use_saved_position` then AUTO, `set_position_as`, their refusals).
