# iPC Pressure Controller

The iPC holds the pressure in the pumping line of an Oxford Instruments dry cryostat at a setpoint, by moving the needle valve.

<img src="docs/screens/home-in-auto.png" width="480" alt="The Home screen in AUTO">

This repository holds the firmware, the documents, the wiring and the test tools. It is for use inside the sample environment group.

## At a glance

| Item | Detail |
| --- | --- |
| Controller | MikroE Mikromedia 4 (STM32F407ZG) with five Click boards in its four sockets. Built from off-the-shelf modules, with no custom circuit boards |
| Operation | 4.3 in touchscreen, with two operating modes: MANUAL (the operator sets the valve position in %) and AUTO (the controller holds the pressure at a setpoint) |
| Pressure | Displayed with 0.1 mb resolution. Typical setpoints are 1 to 50 mb |
| Remote access | A text command port on TCP 8888 and Modbus TCP on port 502, over Ethernet |
| Closing stop | The valve's limit switch, monitored by the firmware. There is no hardware interlock |
| Status | Tested on the controller with a bench cryostat |

## Repository

| Folder | Holds |
| --- | --- |
| `firmware/` | The firmware: a NECTO Studio 7 project on the mikroSDK with LVGL 9.4 |
| `docs/` | The documents below, the screen captures and the hardware documents and wiring |
| `simulator/` | A build of the firmware that runs in a web browser, and its tests |
| `secop/` | A Frappy (SECoP) driver for the text port |
| `tools/` | The PC tests, a Modbus shell client and the screen previews |

## Documents

**For operators**

| Document | Covers |
| --- | --- |
| [Operation manual](docs/operation-manual.md) | Power-up, homing, MANUAL and AUTO, calibration, faults and warnings, settings, remote access, maintenance |
| [Commissioning and troubleshooting](docs/commissioning.md) | Putting a controller into service on a cryostat, the record to keep, and troubleshooting by symptom |
| [Screens](docs/screens/README.md) | A capture of every screen |

**For instrument control**

| Document | Covers |
| --- | --- |
| [Text port commands](docs/text-port-commands.md) | The text port on TCP 8888: commands, replies and error codes |
| [Modbus register map](docs/modbus-register-map.md) | The Modbus TCP server on port 502: registers, coils and exceptions |
| [Frappy driver](secop/README.md) | The SECoP driver and its tests |

**For maintainers**

| Document | Covers |
| --- | --- |
| [Firmware](docs/firmware.md) | Boards, connections and socket pins, firmware structure, pressure measurement, storage, build and flash |
| [Hardware documents](docs/hardware/README.md) | The wiring drawings, the transducer and valve interface specifications and the bill of materials |
| [Tools](tools/README.md) | Each PC tool and test, and how to run it |

## Hardware

![iPC architecture: the transducer and needle valve on the cryostat, the Click boards, main board and PoE splitter in the iPC, and the network clients](docs/img/ipc-architecture.svg)

The transducer and the valve each connect through a single cable. A single Ethernet cable from a PoE switch provides both power and the network connection.

| Board | Where | What it does |
| --- | --- | --- |
| Mikromedia 4 for STM32 Capacitive, with the Mikromedia 4 Capacitive Shield | Main board and its socket shield | Runs the firmware. Touchscreen, Ethernet, serial flash, real-time clock |
| Adapter Click | Socket S1 | Carries the Pressure 21 Click and brings out the limit switch input |
| Pressure 21 Click | On the Adapter Click | Room pressure, for the air point of the calibration |
| Stepper 3 Click | Socket S2 | Drives the valve's unipolar stepper motor |
| Boost 10 Click | Socket S3 | 10 V excitation for the Druck transducer |
| Power Monitor Click | Socket S4 | Reads the Druck output and the excitation |

Off the board:

- The Druck UNIK 5000 transducer, 15 psia absolute.
- The Oxford Instruments needle valve, with its geared stepper and limit switch.
- A PoE splitter giving a regulated 12 V.

Connections, pins and cautions are in [`docs/firmware.md`](docs/firmware.md).

## Quick start

**Operate.** The controller is driven from its touchscreen. Sections 4 to 6 of the [operation manual](docs/operation-manual.md) cover power-up, the screens, MANUAL and AUTO.

**Connect.** The controller has a static IP address, 192.168.1.100/24 unless it is changed on Menu > System.

| Port | Service |
| --- | --- |
| TCP 8888 | Text commands |
| TCP 502 | Modbus TCP |

Neither port has authentication or encryption. Keep the controller on the instrument network only.

**Build and flash.** Open `firmware/` in NECTO Studio 7, build Debug, and flash over USB-C with mikroBootloader. See [`docs/firmware.md`](docs/firmware.md).

**Run the tests.** [`tools/README.md`](tools/README.md) lists the PC tests.

## Changes

- A change to the firmware raises the firmware version. A change in behaviour is described in the documents in the same change.

## Disclaimer

The iPC design, firmware and documents are released under the licence below.

- The controller is not a safety device. It has no hardware interlock and must not be relied on to protect people, the cryostat or the valve.
- The cryostat manufacturer's manuals and the local safety rules and procedures come first. These documents describe what the firmware does and do not replace them.
- Electrical work, cryogen handling and work on the cryostat are for authorised persons only.

## Licence

The project's own files are under the Apache License 2.0 (`LICENSE`, `NOTICE`).

The repository also holds third-party software and documents under their own licences, and the firmware image links the mikroSDK. Read [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md) before building or distributing it.

Oxford Instruments, Mercury, MikroE, mikroBUS, Druck and the other company and product names in this repository are trademarks of their owners. They are used only to identify the equipment the controller works with. The project is independent, and is not affiliated with, endorsed by or supported by any of them.
