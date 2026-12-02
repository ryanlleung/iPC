# Needle-valve actuator interface specification

The interface between the Oxford Instruments automatic needle valve and the iPC. The wiring is drawn on sheet IPC-E-001 in [`wiring/schematic/`](wiring/schematic/ipc-wiring-schematic.pdf), and inside the motor housing in [`wiring/motor-to-fischer`](wiring/motor-to-fischer.svg). The valve settings are described in [`../operation-manual.md`](../operation-manual.md), sections 7 and 10.

## Actuator

| Item | Value | Source |
| --- | --- | --- |
| Motor | Portescap 26M048B2U or 35M048B2U, unipolar, six leads, 48 steps per turn (7.5° step) | Motor label, Portescap 26M048B and 35M048B datasheets |
| Phase resistance | 26M048B2U 110 Ω, 35M048B2U 72 Ω | Portescap datasheets, 12 V unipolar winding |
| Phase current at 12 V | 26M048B2U 0.11 A, 35M048B2U 0.17 A | Calculated, 12 V over the phase resistance |
| Gearbox | PK22, 344:1 | Gearbox label |
| Steps per output turn | 16,512 full steps (48 x 344) | Calculated. `STEPPER3_STEPS_PER_TURN` in `firmware/clicks/stepper3.h` |
| Travel | 4 turns, 66,048 steps, for 0 to 100 % (Menu > Valve > Position) | Firmware factory setting in `firmware/app/valve.c`, checked on the valve |
| Limit switch | One microswitch at the closed end of travel. Normally closed dry contact, opens at the closed end. Force actuated | Oxford Instruments handbook UMC0005, section 2.5, checked on the valve |
| Connector | Fischer 7-pin receptacle on the motor housing | Oxford Instruments handbook UMC0005, section 2.5 |

The motor is used as found, unipolar, with both centre taps joined on Fischer pin 5.

## Connector and cable

The valve lead is the existing Oxford Instruments lead, Fischer 7-pin to a 15-way D plug. It plugs into X1 on the rear panel, a 15-way D female to female gender changer with the Mercury iTC auxiliary I/O pin allocation.

| Fischer pin | Function | Lead colour in the housing | X1 pin | Controller terminal | Wire | Inside core colour |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | A- | Orange | 2 | Stepper 3 Click OUTA | 101 | Red |
| 2 | A+ | Yellow | 1 | Stepper 3 Click OUTB | 102 | Brown |
| 3 | B+ | Brown | 10 | Stepper 3 Click OUTC | 103 | Violet |
| 4 | B- | Black | 9 | Stepper 3 Click OUTD | 104 | Light blue |
| 5 | Coil centre taps, common | Red and green | 15 | Stepper 3 Click COM | 105 | Red/black |
| 6 | Limit switch | Green | 5 | Adapter Click pad 8 (PD5) | 106 | Yellow |
| 7 | Limit switch | Orange | 7 | Adapter Click pad 10 (GND) | 107 | Light green |

Fischer face: pin 1 in the centre, pin 2 at the key, pins 3 to 7 round the ring.

Sources: the Fischer and X1 pins are from the Oxford Instruments handbook UMC0005, section 2.5, and the Mercury iTC manual UMC0071, section 12.2.3 (auxiliary I/O port). The functions and lead colours were checked on the valve. The Fischer face is from Fischer drawing 102 A056. The controller terminals and wire numbers are from sheet IPC-E-001. Inside the case, X1 is wired with a 15-way D-sub cable with the female end cut off (W3). The inside core colours are that cable's cores at each X1 pin.

## Motor drive

| Item | Value | Source |
| --- | --- | --- |
| Driver | Stepper 3 Click, ULN2003, four open-collector outputs, 500 mA and 50 V per output | Stepper 3 Click schematic, ULN2003 datasheet |
| Supply | Regulated 12 V from power output 2 of the PoE splitter, on the Click's VCC-EXT. The Click has no current limit | Sheet IPC-E-001, Stepper 3 Click schematic |
| Phase voltage | About 1 V with the phase on, 12 V with it off | ULN2003 datasheet, output saturation voltage |
| Common current | Up to 0.34 A (35M048B2U) or 0.22 A (26M048B2U), two phases on | Calculated, twice the phase current |
| Step mode | Full steps. Coils off at rest | `firmware/clicks/stepper3.c` |
| Coil order | 0-2-1-3, fixed in the firmware. A motor wired in another order is corrected at the plug | `firmware/clicks/stepper3.c` |
| Direction | Normal or Reverse on Menu > Motor > Settings. Positive steps open the valve | `firmware/clicks/stepper3.c` |
| Speeds | Speed 400 steps/s, Start 200 steps/s, Accel 3200 steps/s², Jog 100 steps/s. Homing: fast close 400 steps/s, slow close 25 steps/s | Firmware factory settings: `firmware/clicks/stepper3.c`, `firmware/app/cfg.c` (Jog) and `firmware/app/valve.c` (homing) |

At 400 steps/s the full travel takes 165 s (calculated, 66,048 steps at 400 steps/s).

## Limit switch input

| Item | Value | Source |
| --- | --- | --- |
| Input | Socket S1 TX pin, PD5, on Adapter Click pad 8, with the microcontroller pull-up. Return on pad 10, 0 V | Sheet IPC-E-001, Adapter Click schematic, `firmware/clicks/limit.c` |
| Levels | Contact closed reads 0 V: the valve is off the closed end. Contact open reads 3.3 V: the valve is at the closed end, or the wire is broken or unplugged | `firmware/clicks/limit.c`, checked on the valve |
| Current | About 0.1 mA through the closed contact | Calculated, 3.3 V over the STM32F407 pull-up (40 kΩ typical, datasheet) |
| Timing | A trip counts at once. A release is debounced for 20 ms. The pin is read before every closing step | `firmware/clicks/limit.c`, `firmware/clicks/stepper3.c` |

The limit switch is the closing stop. Closing moves are refused and stopped while the switch reads open. The switch can trip before the needle is seated, for example with ice on the drive, so a trip away from 0 % asks the operator (warning W-1) and never zeroes the position by itself.

## Position reference

Homing closes the valve onto the limit switch and sets 0 % at the point 400 steps open of the switch. The closed valve then reads about -0.6 % (400 of 66,048 steps). The homing values are in `firmware/app/valve.c`. The position is kept in the serial flash through Shut down.
