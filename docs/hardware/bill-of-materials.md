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

## Power and network

| Item | Part | Part number | Qty | Function |
| --- | --- | --- | --- | --- |
| 8 | PoE splitter, 802.3bt (runs on 802.3at), DIN rail, two power outputs | Planet IPOE-173S | 1 | Set to 12 V. Outputs on screw terminals. Output 1 to the main board, output 2 to the Stepper 3 Click, data to the shield RJ45 |
| 9 | Cat 6 patch lead, right angle | HARTING 0948E2E27A7030 | 2 | Rear coupler to the splitter, and splitter to the shield RJ45 |

## Enclosure and panel parts

| Item | Part | Part number | Qty | Function |
| --- | --- | --- | --- | --- |
| 10 | Plug-in cassette, 3U, 28 HP | Schroff side panels, with front, rear, top and bottom panels made to suit | 1 | Housing, for a 3U subrack in a 19-inch rack |
| 11 | D-sub gender changer, 15-way, female to female | Phoenix Contact 1652664 | 1 | X1, valve motor and limit switch |
| 12 | D-sub gender changer, 9-way, female to female | Phoenix Contact 1688722 | 1 | X2, transducer |
| 13 | D-sub cable, 15-way, male to female, 1 m, female end cut off | Phoenix Contact 1656262 | 1 | W3, X1 to the Stepper 3 Click and the limit switch input |
| 14 | D-sub cable, 9-way, male to female, 2 m, female end cut off | Phoenix Contact 1656246 | 1 | W4, X2 to the Boost 10 Click and the Power Monitor Click |
| 15 | RJ45 panel coupler | HARTING har-port 09 45 452 1560 | 1 | X3, the PoE and network entry |
| 16 | USB-C panel extension | SparkFun CAB-15455 | 1 | X4, front panel port for flashing |
| 17 | Screen gasket, closed-cell silicone sponge, 1.5 mm | Cut to 106.8 x 67.1 mm with a 99.2 x 57.2 mm opening | 1 | Between the front panel and the screen glass |
| 18 | Hook-up wire and ferrules | Any | 1 lot | Wiring inside the case |
| 19 | PiMF cable, 2 x 2 cores | Any | 1 lot | W5, the 12 V wires 113 to 116 from the splitter to TB1 and the Stepper 3 Click CN2 |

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
