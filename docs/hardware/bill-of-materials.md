# Bill of materials

The parts of one iPC. The boards and their sockets are described in [`../firmware.md`](../firmware.md), and the wiring on sheet IPC-E-001 in [`wiring/schematic/`](wiring/schematic/ipc-wiring-schematic.pdf).

## Controller electronics

| Item | Part | Part number | Qty | Function |
| --- | --- | --- | --- | --- |
| 1 | Mikromedia 4 for STM32 Capacitive, STM32F407ZG | MIKROE-3618 | 1 | Main board: microcontroller, 4.3 in touchscreen, Ethernet, serial flash, clock |
| 2 | Mikromedia 4 Capacitive Shield | MIKROE-3631 | 1 | Four mikroBUS sockets and the RJ45 |
| 3 | Adapter Click | MIKROE-1432 | 1 | Socket S1. Carries the Pressure 21 Click and brings out the limit switch input |
| 4 | Pressure 21 Click | MIKROE-5274 | 1 | Bosch BMP581. Room pressure for the air calibration point |
| 5 | Stepper 3 Click | MIKROE-2035 | 1 | ULN2003. Socket S2. Unipolar motor drive |
| 6 | Boost 10 Click | MIKROE-6927 | 1 | Analog Devices LT8337. Socket S3. 10 V transducer excitation |
| 7 | Power Monitor Click | MIKROE-4810 | 1 | TI INA228. Socket S4. Reads the transducer output and excitation |

Each Click is a standard mikroBUS board, and its logic jumper is set to 3.3 V.

## Board assembly

The headers and terminals soldered to the boards.

| Item | Board | Fitted |
| --- | --- | --- |
| 1 | Mikromedia 4 for STM32 Capacitive (MIKROE-3618) | Two 1x26 male headers, 2.54 mm, on the back (the side without the display), pins towards the shield |
| 2 | Mikromedia 4 Capacitive Shield (MIKROE-3631) | Two 1x26 female headers, which take the main board's male headers |
| 3 | Adapter Click (MIKROE-1432) | Two 1x8 stacking headers, so the Pressure 21 Click plugs in on top. Screw terminals on CN2 for the limit switch wires, and no 2x5 header |
| 5 | Stepper 3 Click (MIKROE-2035) | A 5-way 2.54 mm screw terminal on CN1 for the motor wires |

## Power and network

| Item | Part | Part number | Qty | Function |
| --- | --- | --- | --- | --- |
| 8 | PoE splitter, 802.3bt (runs on 802.3at), DIN rail, two power outputs | Planet IPOE-173S | 1 | Set to 12 V. Outputs on screw terminals. Output 1 to the main board, output 2 to the Stepper 3 Click, data to the shield RJ45 |
| 9 | Cat 6 patch lead, right angle | HARTING 0948E2E27A7030 | 2 | Rear coupler to the splitter, and splitter to the shield RJ45 |

## Enclosure and panel parts

| Item | Part | Part number | Qty | Function |
| --- | --- | --- | --- | --- |
| 10 | Plug-in cassette side panel, 3U, 227 mm | nVent Schroff 34813-100 | 2 | Cassette sides |
| 11 | Cover plate, 28 HP, 227 mm, perforated aluminium | nVent Schroff 34813-978 | 2 | Cassette top and bottom |
| 12 | Front panel | Custom | 1 | Cassette front (screen, USB-C) |
| 13 | Rear panel | Custom | 1 | Cassette rear (D-subs, RJ45) |
| 14 | D-sub gender changer, 15-way, female to female | Phoenix Contact 1652664 | 1 | X1, valve motor and limit switch |
| 15 | D-sub gender changer, 9-way, female to female | Phoenix Contact 1688722 | 1 | X2, transducer |
| 16 | D-sub cable, 15-way, male to female, 1 m, female end cut off | Phoenix Contact 1656262 | 1 | W3, X1 to the Stepper 3 Click and the limit switch input |
| 17 | D-sub cable, 9-way, male to female, 2 m, female end cut off | Phoenix Contact 1656246 | 1 | W4, X2 to the Boost 10 Click and the Power Monitor Click |
| 18 | RJ45 panel coupler | HARTING har-port 09 45 452 1560 | 1 | X3, the PoE and network entry |
| 19 | USB-C panel extension | SparkFun CAB-15455 | 1 | X4, front panel port for flashing |
| 20 | Right angle USB-C adaptor, plug to socket | Adafruit 4432 | 1 | In the Mikromedia 4 USB-C port. The panel extension plugs into it |
| 21 | Screen gasket, conductive foam strip, 3.5 x 1.5 mm, self-adhesive, 1 m | Würth Elektronik 30303501599 | 1 | Between the front panel and the screen glass. Cut to length and laid around the 99.2 x 57.2 mm screen opening |
| 22 | Standoff, M3, male to female, 6 mm | Any | 4 | Holds the Mikromedia 4 behind the front panel |
| 23 | Hex nut, M3 | Any | 4 | On the standoff threads behind the Mikromedia 4 |
| 24 | Countersunk screw, M3 x 6 | Any | 4 | Front panel into the standoffs |
| 25 | Self-tapping screw, M3 x 10, button head | Any | 8 | Front and rear panels to the side panels, four each |
| 26 | Hook-up wire and ferrules | Any | 1 lot | Wiring inside the case |
| 27 | PiMF cable, 2 x 2 cores | Any | 1 lot | W5, the 12 V wires 113 to 116 from the splitter to TB1 and the Stepper 3 Click CN2 |

The D-sub cables and gender changers listed are examples. Any equivalent part can be used.

## Tools

| Part | Function |
| --- | --- |
| USB-C data cable | Flashing with mikroBootloader |
| Reference vacuum gauge | Reading for the vacuum calibration point |

## Substitutes

- The Mikromedia 4 Capacitive Shield has no second source. The Click boards plug into any mikroBUS socket, but the firmware is built for this main board and shield.
- Any 802.3at splitter with a regulated 12 V output of 1 A or more can replace the Planet splitter. The motor supply must be regulated, because the Stepper 3 Click has no current limit.
- The gender changers, D-sub cables and patch leads are common parts.
