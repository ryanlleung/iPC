#ifndef _REMOTE_H_
#define _REMOTE_H_

/**
 * @brief The remote command set on the text link: what an operator can use
 * and judge away from the cryostat. Homing, calibration, settings, tuning,
 * saving and the motor are on the touch screen. The full description is
 * docs/text-port-commands.md.
 *
 *   SETPOINT <mbar>   MODE AUTO   MODE MANUAL   VALVE SET <%>   STOP
 *   ALARM RESET   ALARM OK   TIME SET <YYYY-MM-DD> <HH:MM:SS>
 *   PRESSURE?  SETPOINT?  MODE?  VALVE?  VALVE MOVING?  BAROMETER?
 *   ALARM?  EVENT? [n]  TIME?  *IDN?
 *   PIDS?  PIDS SET  TABLE?  TABLE SET (the PID table)
 *
 * The reply rules are textport.h's: a query replies one line starting with
 * its own words ("PRESSURE 4.625 mbar", "VALVE NONE"); a set command
 * replies nothing unless refused.
 */

// The commands are remote.c's textport_query and textport_set (textport.h,
// which also answers *IDN?, TIME?, TIME SET and EVENT?).

#endif // _REMOTE_H_
