# iPC Modbus TCP register map

Register 0 holds the map version.

- TCP port 502, up to 2 clients at once. A third connection replaces the client idle longest. A client that stops in the middle of a request is dropped after 5 s.
- Function codes: 1 (read coils), 3 (read holding registers), 5 (write single coil), 16 (write multiple registers). Every other code answers exception 1.
- The unit id is not checked and is echoed back. Any value works (1 or 255 are usual).
- Addresses are 0-based protocol addresses. A client that numbers from 1, or uses 40001-style numbers, adds 1 (holding register 10 is 40011).
- Floats are IEEE 754 single precision in two registers, high word first (big-endian, ABCD). NaN means there is no value: no pressure reading, no target set, or the valve position is not set.
- The pressure, the excitation and the controller temperature are updated once a second (the pressure read), so polling them faster than 1 Hz adds nothing. The other registers and the coils are read as each request arrives.

## Writes

Network control is On by default. With it Off, reads still work. For writes, the server checks request format and mapped addresses first. A malformed request (count, byte count or coil value) returns exception 3, and an unmapped address returns exception 2. A well-formed write to a mapped address then returns exception 1 if Network control is Off. A value out of range returns exception 3 only after that check.

The writable registers and command coils go through the same calls as the screen buttons, so the same checks and refusals apply. A write the controller refuses answers exception 4 and logs a NET event with the reason ("Stop AUTO first", "Set a setpoint first", ...). While OFF or shutting down (mode 5 or 4), the AUTO coil and the valve going to register are refused ("Controller is off", "Shutting down"); STOP cancels a shut down; the target can still be written; the ON coil turns the controller on from OFF. The USE SAVED coil and the Set position as register answer the start-up question about the valve position (below). Each accepted write that changes something is logged as a NET event with the client's IP address ("Modbus 192.168.1.10: setpoint 7.5 mbar") and shown on the screen's status strip for 5 s as "Network: ...". Reads and refusals show nothing on the screen.

Rewriting the target with the value it already has changes nothing (no event; the Stable timer runs on), and a refused write is logged once a minute at most. A STOP on the screen does not hold the network's moves.

| Exception | Meaning |
| --- | --- |
| 1 | Function code not supported, or writes are off |
| 2 | Address outside the map, a read-only register or coil, or half a float |
| 3 | Bad count, byte count or coil value, or a float out of range or NaN |
| 4 | Refused by the controller (same reason as on the screen, in the event log) |

## Holding registers (FC3; FC16 where marked W)

| Address | Type | Name | Units / values |
| --- | --- | --- | --- |
| 0 | U16 | Map version | 7 |
| 1 | U16 | Heartbeat | Seconds since start-up, wraps at 65535. A value that stops changing means the controller has stopped |
| 2 | U16 | Mode | 0 NOT HOMED, 1 HOMING, 2 MANUAL, 3 AUTO, 4 SHUTTING DOWN (going to 0 % for Shut down), 5 OFF (every start; turned on by a double tap on the screen, coil 4 or `TURN ON` on the text port) |
| 3 | U16 | Status bits | See below |
| 4 | U16 | Regulation | In AUTO: 0 no reading, 1 Regulating, 2 In band, 3 Stable. 0 outside AUTO |
| 5 | U16 | Faults latched | Bit 0 F-1, bit 1 F-2, bit 2 F-3 |
| 6 | U16 | Warnings | Bit 0 W-1 |
| 7 | U16 | Fault count | Latched faults |
| 8 | U16 | Event count | Events since start-up, low 16 bits. A change means a new event in the log |
| 9 | U16 | Reserved | 0 |
| 10-11 | F32 | Pressure | mbar absolute. NaN without a valid reading |
| 12-13 | F32 W | Target | mbar, kept to 0.1 mbar, 0 to the sensor range. NaN until set. Write: as the SP box on Home, in any mode |
| 14-15 | F32 | Valve position | % open. NaN when the position is not set |
| 16-17 | F32 W | Valve going to | % open, where the valve is going. Write: as Go to % on Home, 0 to 100, MANUAL only |
| 18-19 | F32 | Sensor range | mbar, full scale of the sensor, 1034.2 (15 psia) |
| 20-21 | F32 | Excitation | V, the Druck supply. NaN if the Power Monitor does not answer or its readings are not used |
| 22-23 | F32 | Controller temperature | degC, Power Monitor die. NaN if it does not answer or its readings are not used |
| 24-25 | U32 | Uptime | Seconds since start-up, high word first. Carries on past 49.7 days |
| 26 | U16 | PID zone in use | 1 to 4. In AUTO the zone the PID table has switched to; otherwise the zone AUTO would start with now |
| 27 | U16 W | Reserved | Always 2. A write of 2 is taken and changes nothing; any other value answers exception 3 |
| 28-29 | F32 W | Boundary 1 | mbar, kept to 0.1 mbar, 0.1 to 1000: zone 1 below, zone 2 above |
| 30-31 | F32 W | Boundary 2 | mbar, as boundary 1: zone 2 below, zone 3 above |
| 32 | U16 W | Hysteresis | % of the boundary, 0 to 40. On the pressure a zone changes only this far past a boundary |
| 33-38 | F32 W | Zone 1 KP, TI, KD | KP % open per mbar (0.01 to 100), TI min (0 to 100, 0 off), KD % per mbar/s (0 to 100), each kept to 0.01 |
| 39-44 | F32 W | Zone 2 KP, TI, KD | As zone 1 |
| 45-50 | F32 W | Zone 3 KP, TI, KD | As zone 1 |
| 51-56 | F32 W | Zone 4 KP, TI, KD | As zone 1 |
| 57-58 | F32 W | Boundary 3 | mbar, 0 or 0.1 to 1000, kept to 0.1 mbar: zone 3 below, zone 4 above; 0 = three zones (zone 3 above boundary 2, zone 4 unused) |
| 59-60 | F32 | Saved position | % open, the saved position the start-up question offers, while it is on offer. NaN when none is |
| 61-62 | F32 | Saved position within | %, how far off the saved position may be when it was saved during a move (as the question's "within ±E %"); 0 when saved at standstill. NaN when none is on offer |
| 63-64 | F32 W | Set position as | Always reads NaN. Write: as Set as % on the screen, 0 to 100, kept to 0.01 %. Written on its own (63-64 only) |

Reading past address 64 answers exception 2. Read 0 to 64 (65 registers) in one request.

### PID table (registers 26 to 58)

The same settings as Menu > PID on the screen (Gains, Zones and Settings tabs) and the text port's `PIDS` and `TABLE` commands. A write is a tuning save, as Save on the screen (it also saves any other settings in use and not yet saved): it is taken in AUTO too, from the next control step, and kept through a power cycle. One FC16 can write any run of registers 27 to 58 (each float whole); the values are checked first, then saved together in one flash write. A write that changes nothing writes nothing. A value out of range or NaN answers exception 3 and changes nothing. Boundary 2 must be above boundary 1 by more than the hysteresis either side (B1 x (1 + H) below B2 x (1 - H)), and boundary 3, unless 0, above boundary 2 the same way; a write that breaks this answers exception 4 and logs the reason. To move the boundaries past each other, write 27 to 58 in one request (the gains as read), or set boundary 3 to 0 first. Register 26 is read only.

The zone in use changes in AUTO when the lower of the pressure and the setpoint passes a boundary by the hysteresis, so going down the setpoint's zone takes over at once. Each change is logged ("AUTO PID zone 3 to 2, pressure 16.9 mbar"). A change re-bases the integral, so the valve does not jump.

### Status bits (register 3, and status coils 16-25)

| Bit | Coil | Meaning when 1 |
| --- | --- | --- |
| 0 | 16 | Pressure reading valid |
| 1 | 17 | Valve position set (homed, set with Set as %, or taken from the saved position) |
| 2 | 18 | Homed on the closed switch, also when kept through Shut down and a power-off |
| 3 | 19 | Valve moving |
| 4 | 20 | Closed switch pressed |
| 5 | 21 | A fault is latched |
| 6 | 22 | A warning is showing: W-1, or a strip line waiting for OK (coil 3) |
| 7 | 23 | Target set |
| 8 | 24 | Network writes on (Menu > System > Network control On) |
| 9 | 25 | Reserved: always 1. The firmware does not measure the motor supply, so nothing on Modbus shows loss of motor power |

### Faults and warnings (registers 5 and 6)

| Bit | Fault | Warning |
| --- | --- | --- |
| 0 | F-1 No pressure signal (also the excitation under 7 V, over 11.5 V or tripped) | W-1 Limit switch pressed (Skip or Set as closed waiting on the screen) |
| 1 | F-2 Limit switch not found while homing | Always 0 |
| 2 | F-3 Limit switch stays pressed (stuck, or pressed during an opening move) | Always 0 |
| 3 to 5 | Always 0 | Always 0 |

W-1 clears when the question is answered on the screen. Nothing in the map shows a pressure that does not follow the valve: AUTO does not check it.

## Coils (FC1; FC5 where marked W)

| Address | Name | Read | Write 1 (FF00) | Write 0 (0000) |
| --- | --- | --- | --- | --- |
| 0 | AUTO (W) | 1 in AUTO | Start AUTO (entry checks as on the screen) | Switch to MANUAL (the valve ramps down and holds) |
| 1 | STOP (W) | 0 | STOP (in AUTO: to MANUAL, nothing latched; also ends homing, a shut down or a sensor capture) | Nothing |
| 2 | RESET (W) | 1 while a fault is latched | Clear the latches whose cause has gone | Nothing |
| 3 | Warning OK (W) | 1 while a strip line waits for OK (AUTO stopped by W-1 or by a fault, Shut down stopped) | OK the line, as on the strip | Nothing |
| 4 | ON (W) | 1 while the controller is on (0 while OFF or shutting down) | Turn on from OFF, as a double tap on the screen (below). Nothing once on; refused (exception 4, "Shutting down") while shutting down | Nothing |
| 5 | USE SAVED (W) | 1 while a saved position is on offer (registers 59-60) | Take the saved position, as Use X % on the start-up question (below). Refused (exception 4) when none is on offer | Nothing |
| 16-25 | Status | Status bits 0-9 above | Exception 2 | Exception 2 |

Coils 6 to 15 are not in the map (exception 2). Homing, the switch question, calibration, the other settings, Shut down and Restart are not on Modbus.

### Turning on (coil 4)

Writing 1 to coil 4 while OFF does what a double tap on the screen does: the screen shows the start-up logo and bar, then Home. The mode becomes MANUAL (2) when the valve position was kept from Shut down. Otherwise it becomes NOT HOMED (0) and the start-up question waits on the screen; the valve going to register and the AUTO coil are refused ("Home the valve first") until the valve is homed on the screen or its position set (below, or on the screen). Modbus does not home. Nothing moves. The turn-on is logged ("Modbus 192.168.1.10: turned on"). The text port's `TURN ON` does the same.

### The start-up question (registers 59 to 64, coil 5)

After a power-up without Shut down (or a Restart) the valve is NOT HOMED and, when a position was saved, the start-up question offers it on the screen: Home valve, Set as % or Use X %. Registers 59-60 read that saved position while it is on offer, and 61-62 how far off it may be. Modbus can give the other two answers; homing stays on the screen.

- Writing 1 to coil 5 takes the saved position, as Use X %. Writing a value to registers 63-64 takes the present position as that value, as Set as %. Either way the mode becomes MANUAL (2), nothing moves, the position is not checked against the limit switch (status bit 1 set, bit 2 clear; Valve > Position reads Homed: No), and the question on the screen closes. The valve can then be moved and AUTO started.
- Coil 5 is refused (exception 4, "No saved position to use") when nothing is on offer, and while OFF. Set position as is refused (exception 4) in AUTO ("Stop AUTO first"), during homing, while OFF, with a fault latched, while the valve moves ("Wait for the valve to stop") and after a change of the motor Direction until the valve is homed. Set position as is also taken once the position is set, as Set as % on Valve > Position.
- Each is logged as a NET event ("Modbus 192.168.1.10: saved position 30.00 % used", "Modbus 192.168.1.10: position set as 30.00 %"), beside the REF event that the same answer on the screen gives, and shows on the screen's strip for 5 s.

After a power cut in AUTO, for example: coil 4 (on), coil 5 (the saved position), then the target and the AUTO coil resume regulation with nobody at the screen.

## Example: decoding the pressure

Registers 10-11 read `0x4094 0x0000`: the 32-bit word is `0x40940000`, which is 4.625 mbar.
