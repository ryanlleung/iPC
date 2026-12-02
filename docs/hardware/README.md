# Hardware documents

Wiring diagrams, the interface specifications, the bill of materials and where to find the board schematics.

| Document | Covers |
| --- | --- |
| [Pressure transducer interface specification](pressure-transducer-interface.md) | The Druck transducer: connector, cable, electrical values, measurement and calibration |
| [Needle-valve actuator interface specification](valve-actuator-interface.md) | The valve: motor, gearbox, travel, connector, drive and limit switch |
| [Bill of materials](bill-of-materials.md) | The parts of one controller, with part numbers and the chip on each Click board |

[`docs/firmware.md`](../firmware.md) lists the boards, their sockets and the connections.

## Board schematics

MikroE publishes the schematic of each board, and the Mikromedia 4 manual, on the board's product page at mikroe.com. The pages are found by part number.

| Board | MikroE part | Main chip |
| --- | --- | --- |
| Mikromedia 4 for STM32 Capacitive | MIKROE-3618 | STM32F407ZG |
| Mikromedia 4 Capacitive Shield | MIKROE-3631 | None |
| Adapter Click | MIKROE-1432 | None |
| Pressure 21 Click | MIKROE-5274 | Bosch BMP581 |
| Stepper 3 Click | MIKROE-2035 | ULN2003 |
| Boost 10 Click | MIKROE-6927 | Analog Devices LT8337 |
| Power Monitor Click | MIKROE-4810 | TI INA228 |

## Wiring (`wiring/`)

| File | Shows |
| --- | --- |
| [`motor-to-fischer`](wiring/motor-to-fischer.svg) | Inside the valve's motor housing: the six motor leads and the limit microswitch to the Fischer 7-pin receptacle, with lead colours (pins 1 to 4 A-, A+, B+, B-, 5 the coil centre taps, 6 and 7 the switch) |
| [`oi-valve-cable`](wiring/oi-valve-cable.svg) | The existing Oxford Instruments valve lead, Fischer 7-pin to the Mercury iTC 15-way D (auxiliary I/O) |
| [`schematic/ipc-wiring-schematic`](wiring/schematic/ipc-wiring-schematic.pdf) | The whole controller on one A3 sheet (PDF, and a [PNG](wiring/schematic/ipc-wiring-schematic.png) copy): PoE splitter, rear panel D-subs, valve, Druck, Clicks and the earth bond. Sheet IPC-E-001 |

### Coil order

- The firmware drives the coils in the order 0-2-1-3, for the 26M048B2U motor.
- No screen or command changes the order. A motor wired in another order is fixed at the plug.
- Direction (Menu > Motor > Settings) reverses the motor without rewiring.
