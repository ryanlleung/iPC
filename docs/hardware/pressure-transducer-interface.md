# Pressure transducer interface specification

The interface between the Druck UNIK 5000 pressure transducer and the iPC. The wiring is drawn on sheet IPC-E-001 in [`wiring/schematic/`](wiring/schematic/ipc-wiring-schematic.pdf). The measurement in the firmware is described in [`../firmware.md`](../firmware.md), and the calibration procedure in [`../operation-manual.md`](../operation-manual.md), section 8.

## Transducer

| Item | Value |
| --- | --- |
| Part | Druck UNIK 5000, PDCR50G1-TC-A3-CA-H0-RQ-15PSIA |
| Range | 0 to 15 psia absolute, 0 to 1034.2 mbar |
| Output | mV linearised, four-wire, ratiometric, 10 mV/V |
| Supply | 7 to 12 V, under 3 mA |
| Full-scale output | 100 mV at 10 V excitation |
| Zero and span tolerance | ±3.0 mV |
| Accuracy | Premium grade, ±0.04 % full scale best straight line, ±0.41 mbar |
| Connector | M12 x 1, 4-pin male (code G), datasheet 920-483M |
| Case | Electrically insulated from the circuit |

## Connector and cable

The transducer cable is an M12 4-pin female sensor cable to a 9-way D plug, with the Mercury iTC pressure board pin allocation. It plugs into X2 on the rear panel, a 9-way D female to female gender changer. The cable has no screen.

| M12 pin | Function | Core colour | X2 pin | Controller terminal | Wire | Inside core colour |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | +Supply | Black | 4 | Boost 10 Click VOUT, linked to Power Monitor Click VBUS by wire 112 | 110 | Yellow |
| 2 | +Output | Blue | 1 | Power Monitor Click IN+ | 108 | Brown |
| 3 | -Supply | White | 5 | Boost 10 Click GND (0 V) | 111 | Green |
| 4 | -Output | Brown | 2 | Power Monitor Click IN- | 109 | Red |

X2 pins 3 and 6 to 9 are not connected. Inside the case, X2 is wired with a 9-way D-sub cable with the female end cut off (W4). The inside core colours are that cable's cores at each X2 pin.

## Electrical values

| Connection | Value | Limit |
| --- | --- | --- |
| Excitation, X2 pin 4 to pin 5 | 10 V nominal from the Boost 10 Click. Under 3 mA | Transducer supply 7 to 12 V. The firmware gives no reading under 7 V or above 11.5 V, and trips the Boost 10 Click to about 5 V on two readings above 11.5 V in a row |
| Signal, X2 pin 1 to pin 2 | 0 to 100 mV nominal over 0 to 15 psia at 10 V, unloaded, zero and span each within ±3.0 mV. 0.097 mV per mbar: 0.29 to 0.77 mV above the zero at 3 to 8 mbar | Power Monitor Click input ±163.84 mV |
| Input loading | The Power Monitor Click input averages about 92 kΩ while converting, so the signal reads about 5 to 6 % lower than unloaded (93.5 mV in room air) | Taken in by the two-point calibration |
| Common mode | -Supply is joined to the controller 0 V, which keeps the output inside the input's common-mode range | -0.3 to 85 V |
| Lead resistance | The excitation is measured at the controller. A lead resistance of 0.5 Ω out and back drops 1.5 mV, under 0.002 mbar at 3 to 8 mbar | Taken in by the calibration |

## Measurement

| Item | Value |
| --- | --- |
| Method | Ratio of signal to excitation (mV/V). Both are read by the Power Monitor Click on one converter and reference |
| Averaging | 128 averages over 600 ms, 30 cycles of 50 Hz mains |
| Read rate | Once a second |
| Scaling | A straight line through two calibration points: a vacuum point and an air point. A point not captured is the nominal one, 0 mbar at 0 mV/V or 1034.2 mbar at 10 mV/V |
| Valid reading | Excitation 7.0 to 11.5 V and not tripped, the Power Monitor Click answering and converting with its settings as written, and the ratio within 0.005 to 11 mV/V. Otherwise fault F-1 No pressure signal |
| Display | 0.1 mbar |
| Accuracy after calibration | Set by the transducer (±0.41 mbar) and the two calibration points |

## Calibration

A two-point calibration on Menu > Pressure sensor, read live through the board as wired:

- Vacuum point: the transducer pumped down, taken as 0 mbar or as the reading typed from the reference gauge (0 to 50 mbar).
- Air point: the transducer vented, taken at the room pressure from the Pressure 21 Click or a typed barometer reading (500 to 1100 mbar).

The board holds one transducer with one calibration, saved in the serial flash. A replacement transducer is calibrated in place.

## Earthing

One point of the controller 0 V is bonded to the chassis earth (E1 on IPC-E-001). Without the bond the reading shifts by about 20 mbar and fluctuates.
