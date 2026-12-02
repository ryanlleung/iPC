# iPC commissioning and troubleshooting

How to put an iPC into service on a cryostat, and what to check when it does not behave. Day-to-day operation is in the [operation manual](operation-manual.md); section numbers below refer to it. The wiring is on sheet IPC-E-001 in [`hardware/wiring/schematic/`](hardware/wiring/schematic/ipc-wiring-schematic.pdf).

## Before power

1. Fit the cassette in its subrack and connect the earth stud E1 to the rack earth.
2. Check the inside wiring against IPC-E-001: the 12 V from splitter output 1 on the main board terminal, the 12 V from output 2 on the Stepper 3 Click, and nothing but the socket 3.3 V on the Boost 10 Click.
3. Check that the splitter is set to 12 V and that SW1 on the main board is on.
4. Check the one 0 V to chassis earth bond, from splitter 1 V- to E1.
5. Plug the valve lead into X1 (15-way) and the transducer cable into X2 (9-way). The two connectors are different sizes and cannot be swapped.
6. With a meter on the valve lead: Fischer 5 to each of Fischer 1 to 4 reads one phase resistance, 110 Ω (26M048B2U) or 72 Ω (35M048B2U). Fischer 6 to 7 reads closed with the valve off its closed end.

## First power-up

1. Connect the PoE cable to X3. The screen stays black (OFF) with "Double tap to turn on".
2. Double tap. Home opens in NOT HOMED.
3. Menu > System: check the firmware version. Set the IP address and mask for the instrument subnet, Save, and restart. Every controller starts at 192.168.1.100/24.
4. Set the clock over the text port: `TIME SET 2026-11-23 09:00:00`. Where a Frappy server runs the driver, `sync_time` on its `system` module does the same from the server's clock.
5. Menu > Diagnostics: the Supply reads about 10 V, the Barometer reads the room pressure, and the limit switch reads Released.

## Valve

1. Check the limit switch on Diagnostics: it reads Pressed with the valve at its closed end and Released away from it.
2. Menu > Motor > Jog: Open, and check that the valve opens. If it closes, change Direction on Motor > Settings. If the motor vibrates and does not turn, the coil order at the plug is wrong.
3. Menu > Valve > Position: check Travel, 4.00 turns for the Oxford Instruments needle valve.
4. Home valve (section 7). It ends with "Homed in N s" and the valve at 0.00 %.
5. In MANUAL, Go to 50 % and back to 0 %, and check that the valve moves and no warning appears.

## Pressure sensor

1. With the line at vacuum, on Menu > Pressure sensor capture the Vacuum point, typing the reference gauge reading if it is not zero.
2. With the sensor at room air, capture the Air point at the Pressure 21 Click reading or a typed barometer reading.
3. Compare the Pressure reading with the reference gauge at both ends, then Save (section 8).

Bringing the line to vacuum and to room air is done by the cryostat's own procedures, which this guide does not cover.

## Control

1. With the cryostat cold and running by its own procedures, in MANUAL find the valve opening that gives the working pressure.
2. Record the pressure band (mbar either side of the setpoint), the maximum settling time and the required time in band for this cryostat. Start AUTO at the working pressure and watch Menu > Trend for 10 minutes. The pressure stays within the band.
3. Step the setpoint up and down by 1 to 2 mbar at each working pressure. For each step, record the setpoints, the peak overshoot and the time to enter and remain in the band. Mark the result against the recorded limits.
4. If it is slow or swings, change that zone's gains on Menu > PID (section 10): lower KP or raise TI for a swing, raise KP or lower TI when slow. Save.
5. If the valve should never close fully in AUTO, set AUTO min on PID > Settings.

## Remote access

1. From a PC on the same subnet, connect to TCP 8888 and send `*IDN?`. The reply names the controller and the firmware version.
2. Read the pressure and change the setpoint over the text port or Modbus TCP on port 502, and check the strip shows "Network: setpoint X mb".
3. If the network must only read, set Menu > System > Network control to Off.

## Record

Record for each controller: the cryostat, the firmware version, the IP and MAC addresses, the transducer serial number, the two calibration points and their date, the PID table, Travel and Direction, the pressure band, settling time and time in band with the step results, and the date. `PIDS?` and `TABLE?` over the text port list the PID values.

## Troubleshooting

| Symptom | Cause | What to do |
| --- | --- | --- |
| Screen black | The controller is OFF, or has no power | Double tap. If nothing shows, check the PoE port, the cable on X3, the splitter's power light and SW1 |
| Screen dim | Screen light at 20 % after 10 min with no touch | Touch the screen |
| Pressure shows dashes, F-1 | No valid reading | Diagnostics: the Supply should be about 10 V. Check the transducer cable on X2. A Boost 10 Click trip needs a restart or power cycle |
| F-1 only near vacuum, after a transducer change | The transducer's zero is below 0.005 mV/V, which the firmware reads as no sensor | Menu > Pressure sensor shows the Signal in mV/V. The check is on the raw signal, before the calibration, so a vacuum point cannot be captured. Fit a transducer whose zero is at or above 0.005 mV/V |
| Pressure about 5 % low | The nominal calibration is in use | Calibrate (section 8). Menu > Pressure sensor shows Calibration: Nominal |
| Pressure shifted by tens of mbar, or noisy | The 0 V to chassis earth bond is missing or open | Check the bond at E1 and the lead from E1 to the rack earth |
| Pressure differs from the reference gauge | Calibration drift, or a calibration point taken wrongly | Compare at vacuum and at air, then recalibrate the point that is off |
| Pressure moves the wrong way for a few seconds after a valve move, then follows it | A property of the cryostat | No action. If the pressure keeps moving the wrong way, see Valve moves the wrong way |
| Motor vibrates and does not turn | Coil order at the plug, or one phase open | Meter Fischer 5 to pins 1 to 4. Correct the plug wiring to IPC-E-001 |
| Valve moves the wrong way | Direction | Motor > Settings > Direction, then home again |
| Motor slow, noisy or losing position | Low motor supply, or a stiff or iced drive | Measure the 12 V at the Stepper 3 Click. Home again once the drive moves freely |
| F-2 Limit switch not found | The switch or its wiring, Travel too small, or the motor not turning | Check the switch reading on Diagnostics, then the motor |
| F-3 Limit switch stays pressed | Switch stuck, iced, or a broken wire | An open circuit reads Pressed. Check the lead on X1 and Fischer 6 to 7 |
| W-1 Limit switch pressed at X % | The switch tripped early, often ice | Skip, then home again once the switch has released (section 7) |
| In AUTO the valve % runs towards 100 % or AUTO min and the pressure does not follow | Needle blocked (ice), helium supply lost, drive slipping, or no motor supply. AUTO does not check that the pressure follows the valve | Stop AUTO. Check the pump, the helium supply and a blocked needle. Check the valve really moves and measure the 12 V at the Stepper 3 Click. Home again before Start AUTO |
| AUTO swings | Gains too high for that pressure, or the needle sticking at low openings | Lower that zone's KP or raise TI. Raise AUTO min to stay above the sticking range |
| AUTO slow to reach the setpoint | Gains too low for that pressure | Raise that zone's KP or lower TI |
| Valve position looks wrong | Lost steps, or a position set without homing | Home the valve |
| No network connection | Address or cable | Diagnostics > Network: No cable, No client or Connected. Put the PC on the controller's subnet. There is no gateway and no DHCP |
| Set commands answer ERR 211, Modbus writes exception 1 | Network control is Off | Menu > System > Network control |
| Dates wrong or "Not set" | Clock lost power | `TIME SET` over the text port, or `sync_time` on the Frappy driver's `system` module. Fit a cell in BAT1 to keep the clock through a power-off |
| Controller restarted | The watchdog restarted it, or the power dropped | It comes back OFF. Read Events after turning on, then home or accept the saved position |
| Settings back at factory values after an update | The new firmware does not read the old settings record | Events says so. Enter the recorded settings again and Save. The calibration procedure is in section 8 |
