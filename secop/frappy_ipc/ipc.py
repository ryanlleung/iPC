"""Frappy (SECoP) driver for the iPC pressure controller.

The iPC is reached over its text port (TCP 8888). Five modules share one
connection (names as in cfg/ipc_cfg.py):

    pressure       value = pressure (mbar), target = setpoint (starts AUTO),
                   control_active = AUTO (writable: starts or ends AUTO),
                   stop
    valve          value = valve % open, target = valve % (ends AUTO),
                   controlled_by = self or pressure, _saved_position,
                   _use_saved_position, _set_position_as
    room_pressure  value = room pressure (mbar), if the barometer is fitted
    system         the whole controller: _mode, _alarm_text, reset (faults
                   and the warning that waits for OK), _turn_on, _time (the
                   board clock), _sync_time, _events, _last_event,
                   _firmware, _serial, _run_time
    pid            the PID table: _zone (in use), _kp1 _ti1 _kd1 to _kp4
                   _ti4 _kd4, _zone2_from _zone3_from _zone4_from, _hysteresis

The SECoP side follows the standard controller pattern: the pressure module
controls the valve module (control_active, controlled_by), and writing
either target takes control, as SECoP expects.

It uses the text port's remote command set by its whole-word names.
Every command gets one reply line: a
query its words and value (PRESSURE? -> PRESSURE 4.625 mbar), a set command
nothing unless refused (ERR <code> <text>), so each set line here ends with
a query. Each reading is its own query (PRESSURE?, SETPOINT?, MODE?, VALVE?,
VALVE MOVING?, VALVE SAVED?, BAROMETER?, ALARM?, TIME?, HOURS?, PIDS?, TABLE?), and each poll chains
its queries on one line with ';'. EVENT? is the one reply of several lines
(a count, then the events) and goes on a line of its own. Nothing here homes the valve, calibrates,
drives the motor or shuts the controller down, and the PID table is the
only setting it changes (PIDS SET, TABLE SET). The rest stays on the touch
screen. The board starts OFF at every power-up; while OFF (or
shutting down) both modules read DISABLED (or BUSY) and refuse every change
with the board's reason, and turn_on on the system module turns it on (TURN
ON), as a double tap on the screen does. After a power-up without Shut down the valve is not
homed; the valve module answers the screen's start-up question:
use_saved_position (VALVE USE SAVED) or set_position_as (VALVE SET AS).
"""

import time
from datetime import datetime

from frappy.core import BUSY, DISABLED, ERROR, IDLE, WARN, ArrayOf, BoolType, Command, Drivable, \
    FloatRange, HasIO, IntRange, Module, Parameter, Readable, StatusType, StringIO, StringType, nopoll
from frappy.mixins import HasControlledBy, HasOutputModule
from frappy.errors import CommunicationFailedError, ImpossibleError


class IpcIO(StringIO):
    """Line link to the iPC text port: one reply line per command."""
    end_of_line = '\n'   # the board ends lines with CR LF; CR is stripped
    timeout = 3
    identification = [('*IDN?', r'MercShore,iPC,')]

    def do(self, command):
        """Send one line and read its reply; an ERR is raised to the client.
        Set commands reply only when refused, so a line that sets something
        ends with a query (MODE AUTO;MODE?) to always get one line back."""
        reply = self.communicate(command).strip()   # the CR of CR LF
        if reply.startswith('ERR'):
            raise ImpossibleError(reply[3:].strip())
        return reply

    def get(self, *queries):
        """Values of one-value queries, sent as one chained line, without
        their leading words or unit: get('PRESSURE?', 'MODE?') -> ['4.625',
        'AUTO']. None where the board answers NONE."""
        parts = self.do(';'.join(queries)).split(';')
        for part in parts:
            if part.startswith('ERR'):
                raise ImpossibleError(part[3:].strip())
        if len(parts) != len(queries):
            raise CommunicationFailedError(f'{len(parts)} replies to {len(queries)} queries')
        values = []
        for query, part in zip(queries, parts):
            words = query[:-1]
            if not part.startswith(words + ' '):
                raise CommunicationFailedError(f'unexpected reply to {query}: {part}')
            value = part[len(words) + 1:]
            if value == 'NONE':
                value = None
            elif value.endswith((' mbar', ' %', ' h')):
                value = value.rsplit(' ', 1)[0]
            values.append(value)
        return values

    def events(self, n):
        """The last n events (EVENT? n), newest first, each (age in s, tag,
        text). The reply is a count line (EVENT <k>) and then k lines
        <age s>,<tag>,<text>, read here in one piece so that no other
        module's poll falls between them."""
        with self._lock:
            head = self.do(f'EVENT? {n}')
            if not head.startswith('EVENT '):
                raise CommunicationFailedError(f'unexpected reply to EVENT?: {head}')
            found = []
            for _ in range(int(head[6:])):
                age, tag, text = self.line().split(',', 2)
                found.append((float(age), tag, text))
            return found

    def line(self):
        """One more line of a reply of several lines (within self._lock)."""
        try:
            return self._conn.readline(self.timeout).decode(self.encoding).strip()
        except Exception as e:
            self.closeConnection()   # the rest of the reply must not answer the next query
            raise CommunicationFailedError(f'EVENT? reply cut short: {e!r}') from None


def number(text):
    """A reading as a float, None when the board had no value."""
    return None if text is None else float(text)


def off_status(mode):
    """The status while the controller is off or shutting down, else None.
    MODE? answers OFF from power-up until the controller is turned on (a
    double tap on the screen, or TURN ON), and SHUTDOWN while Shut down
    closes the valve (STOP cancels it). The board refuses MODE AUTO, MODE
    MANUAL and VALVE SET then (ERR 213)."""
    if mode == 'OFF':
        return DISABLED, 'controller off: _turn_on on the system module, or a double tap on the screen, turns it on'
    if mode == 'SHUTDOWN':
        return BUSY, 'shutting down: valve closing (stop cancels)'
    return None


def alarm_tags(text):
    """Tags of the active alarms from ALARM?, faults first ('' if none)."""
    return '' if text is None else ','.join(a.split(',')[0] for a in text.split('|'))


def alarm_texts(text):
    """The active alarms from ALARM? as the screen words them, faults
    first: 'F-1 No pressure signal; W-1 ...' ('' if none). Each part of the
    reply is <tag>,<0|1>,<text>."""
    if text is None:
        return ''
    parts = [a.split(',', 2) for a in text.split('|')]
    return '; '.join(f'{p[0]} {p[2]}' if len(p) == 3 else p[0] for p in parts)


class Pressure(HasOutputModule, HasIO, Drivable):
    """Line pressure and its control (SECoP: a controller with an output module).

    Writing target sets the setpoint and starts AUTO (control_active true).
    stop ends AUTO and holds the valve. Writing the valve's target ends AUTO
    first (the valve's controlled_by goes back to self). Writing
    control_active true starts AUTO at the present setpoint (MODE AUTO), and
    false ends it with the valve where it is (MODE MANUAL).
    """

    ioClass = IpcIO

    status = Parameter(datatype=StatusType(Drivable, 'DISABLED'))
    value = Parameter('pressure', FloatRange(unit='mbar', fmtstr='%.3f'))
    target = Parameter('setpoint; writing it starts AUTO',
                       FloatRange(0, 1000, unit='mbar', fmtstr='%.1f'), readonly=False)
    control_active = Parameter('true in AUTO (the board regulates the pressure); writing true starts '
                               'AUTO at the present setpoint, false ends it', BoolType(),
                               default=False, readonly=False)
    TOLERANCE = 0.5   # mbar: within this of the setpoint the status is IDLE in AUTO

    def read_value(self):
        p, sp, mode, alarm = self.io.get('PRESSURE?', 'SETPOINT?', 'MODE?', 'ALARM?')
        p, sp = number(p), number(sp)
        if sp is not None:
            self.target = sp
        self.sync_control(mode == 'AUTO')
        self.status = self.status_of(p, sp, mode, alarm_tags(alarm))
        return p if p is not None else self.value

    def sync_control(self, auto):
        """Follow the board's mode, without sending anything."""
        self.control_active = auto
        out = self.output_module
        if out:
            if auto and out.controlled_by != self.name:
                out.controlled_by = self.name
            elif not auto and out.controlled_by:
                out.controlled_by = 0   # self

    def status_of(self, p, sp, mode, alarm):
        if p is None:
            return ERROR, 'no pressure reading'
        if alarm.startswith('F'):
            return ERROR, f'fault {alarm} (see _alarm_text on the system module; its reset clears the fault once the cause has gone)'
        if off_status(mode):
            return off_status(mode)
        if mode == 'HOMING':
            return BUSY, 'valve homing'
        if mode == 'NOT HOMED':
            return WARN, 'valve not homed: home it at the screen, or set its position (valve module)'
        if alarm:
            return WARN, f'warning {alarm}'
        if mode == 'AUTO':
            if sp is not None and abs(p - sp) > self.TOLERANCE:
                return BUSY, 'AUTO, going to the setpoint'
            return IDLE, 'AUTO'
        return IDLE, 'MANUAL'

    def write_target(self, value):
        self.io.do(f'SETPOINT {value:.1f};MODE AUTO;MODE?')
        self.activate_control()
        return value

    def set_control_active(self, active):
        if self.control_active and not active:
            self.io.do('MODE MANUAL;MODE?')
        self.control_active = active

    @nopoll
    def read_control_active(self):
        self.read_value()
        return self.control_active

    def write_control_active(self, value):
        """True: MODE AUTO, with the board's entry checks (a setpoint must
        be set). False: MODE MANUAL when in AUTO, the valve stays where it
        is; outside AUTO there is nothing to end."""
        if value:
            self.io.do('MODE AUTO;MODE?')
            self.activate_control()
        elif self.io.get('MODE?')[0] == 'AUTO':
            self.io.do('MODE MANUAL;MODE?')
        self.read_value()
        return self.control_active

    @Command()
    def stop(self):
        """Stop regulating: AUTO ends and the valve stays where it is (MANUAL).
        It sends STOP, so it also stops a valve move and cancels homing or a
        shut down."""
        self.io.do('STOP;MODE?')
        self.sync_control(False)


def saved_text(text):
    """The saved position on offer from VALVE SAVED?, as the start-up
    question says it: '30.00 %', '30.00 % within ±2.5 %', '' if none."""
    if text is None:
        return ''
    pct, _, within = text.partition(' % WITHIN ')
    return f'{pct} % within ±{within} %' if within else f'{pct} %'


class Valve(HasControlledBy, HasIO, Drivable):
    """Needle valve position. Writing target ends AUTO first (MANUAL).

    While the valve is not homed after a power-up, saved_position is the
    position the start-up question offers. use_saved_position takes it, as
    Use X % on the screen; set_position_as takes a typed value, as Set as %.
    Neither moves the valve or checks it against the limit switch; homing
    stays on the screen.
    """

    ioClass = IpcIO

    status = Parameter(datatype=StatusType(Drivable, 'DISABLED'))
    value = Parameter('valve position', FloatRange(unit='%', fmtstr='%.2f'))
    target = Parameter('valve position to go to; writing it ends AUTO',
                       FloatRange(0, 100, unit='%', fmtstr='%.1f'), readonly=False)
    saved_position = Parameter('saved position on offer at start-up (use_saved_position takes it), '
                               'empty if none', StringType(isUTF8=True), default='')

    def read_value(self):
        v, mode, moving, saved = self.io.get('VALVE?', 'MODE?', 'VALVE MOVING?', 'VALVE SAVED?')
        v = number(v)
        self.saved_position = saved_text(saved)
        if off_status(mode):
            self.status = off_status(mode)
            return self.value if v is None else v
        if mode == 'HOMING':   # VALVE NONE until the switch is found
            self.status = BUSY, 'valve homing'
            return self.value if v is None else v
        if v is None:
            if self.saved_position:
                self.status = WARN, ('valve not homed: saved position on offer (saved_position, '
                                     'use_saved_position), or set_position_as, or home it at the screen')
            else:
                self.status = WARN, 'valve not homed: set_position_as, or home it at the screen'
            return self.value
        if moving == '1':
            self.status = BUSY, 'moving'
        else:
            self.status = IDLE, mode
        return v

    def write_target(self, value):
        self.self_controlled()   # ends AUTO through the pressure module
        self.io.do(f'VALVE SET {value:.1f};VALVE MOVING?')
        self.status = BUSY, 'moving'
        return value

    @Command()
    def stop(self):
        """Stop the valve move now. It sends STOP, so in AUTO it ends AUTO
        (MANUAL), and it cancels homing or a shut down."""
        self.io.do('STOP;MODE?')

    @nopoll
    def read_saved_position(self):
        self.read_value()
        return self.saved_position

    @Command()
    def use_saved_position(self):
        """Take the saved position on offer, as Use X % on the start-up
        question: MANUAL, nothing moves, not checked against the limit
        switch. Refused when nothing is on offer."""
        self.io.do('VALVE USE SAVED;MODE?')
        self.read_value()

    @Command(FloatRange(0, 100, unit='%'))
    def set_position_as(self, value):
        """Take the present valve position as this %, as Set as % on the
        screen: MANUAL, nothing moves, not checked against the limit
        switch."""
        self.io.do(f'VALVE SET AS {value:.2f};MODE?')
        self.read_value()


class RoomPressure(HasIO, Readable):
    """Room pressure from the barometer, if fitted."""

    ioClass = IpcIO

    value = Parameter('room pressure', FloatRange(unit='mbar', fmtstr='%.2f'))

    def read_value(self):
        baro = number(*self.io.get('BAROMETER?'))
        if baro is None:
            self.status = ERROR, 'no reading (barometer not fitted?)'
            return self.value
        self.status = IDLE, ''
        return baro


def stamp(age=0.0):
    """The date and time age seconds ago, by this computer's clock, in the
    board's form (YYYY-MM-DD HH:MM:SS)."""
    return datetime.fromtimestamp(time.time() - age).strftime('%Y-%m-%d %H:%M:%S')


class System(HasIO, Module):
    """The whole controller: its mode, its faults and warnings, turning it
    on, its clock, its event log, its identity and its run time.

    mode is the controller mode as the board gives it, and alarm_text the
    active faults and warnings; they read the same whichever of pressure
    and valve a client is driving. turn_on turns the controller on from
    OFF. reset clears latched faults whose cause has gone and the strip
    line that waits for OK.

    sync_time sets the board clock from the clock of the computer the Frappy
    server runs on. events gives the last
    events of the board's log (the last 100 are kept; the log empties at a
    restart). The board sends each event's age; the date and time given here
    are worked out from it with this computer's clock.
    """

    ioClass = IpcIO

    board_mode = Parameter('the controller mode: OFF, NOT HOMED, HOMING, MANUAL, AUTO or SHUTDOWN',
                           StringType(), default='', export='_mode')
    alarm_text = Parameter('the active faults and warnings with their texts, empty if none',
                           StringType(), default='')
    time = Parameter('the board clock, YYYY-MM-DD HH:MM:SS; empty when it is not set',
                     StringType(), default='')
    last_event = Parameter('the newest event in the board log: date and time, tag, text',
                           StringType(), default='')
    firmware = Parameter('firmware version', StringType(), default='')
    serial = Parameter('chip id of the board', StringType(), default='')
    run_time = Parameter('time the controller has been powered over its life, in 0.1 h; '
                         'saved on the board every 10 min and at Shut down',
                         FloatRange(0, unit='h', fmtstr='%.1f'), default=0)

    _last = None       # (time, tag, text) of the event last_event shows
    _last_read = 0.0   # when last_event was last read
    EVENT_EVERY = 5    # s between reads of the newest event

    def doPoll(self):
        """The mode and the alarms at every poll, the newest event every 5 s."""
        self.read_board_mode()
        if time.time() - self._last_read >= self.EVENT_EVERY:
            self.read_last_event()

    def read_board_mode(self):
        mode, alarm = self.io.get('MODE?', 'ALARM?')
        self.alarm_text = alarm_texts(alarm)
        return mode or ''

    @nopoll
    def read_alarm_text(self):
        self.read_board_mode()
        return self.alarm_text

    @Command()
    def turn_on(self):
        """Turn the controller on from OFF, as a double tap on its screen:
        MANUAL with the valve position kept from Shut down, else NOT HOMED
        (the valve is then homed at the screen, or its position set with the
        valve module's use_saved_position or set_position_as). Nothing
        moves. Does nothing when the controller is on."""
        self.io.do('TURN ON;MODE?')
        self.read_board_mode()

    @Command()
    def reset(self):
        """Clear latched faults whose cause has gone, as Reset fault on the
        screen, then the strip line that waits for OK (AUTO stopped by W-1
        or by a fault, Shut down stopped), as OK on the screen. A fault
        whose cause is still there is refused with the board's reason, and
        the line then stays."""
        self.io.do('ALARM RESET;ALARM?')
        self.io.do('ALARM OK;ALARM?')
        self.read_board_mode()

    def read_time(self):
        return self.io.get('TIME?')[0] or ''

    @nopoll
    def read_last_event(self):
        self._last_read = time.time()
        found = self.io.events(1)
        if not found:
            self._last = None
            return ''
        age, tag, text = found[0]
        at = time.time() - age
        # the same event read again keeps its time: the age comes in 0.1 s steps
        if not self._last or self._last[1:] != (tag, text) or abs(self._last[0] - at) > 2:
            self._last = (at, tag, text)
        return f'{stamp(time.time() - self._last[0])}, {tag}, {text}'

    def read_firmware(self):
        idn = self.io.do('*IDN?').split(',')
        if len(idn) != 4:
            raise CommunicationFailedError(f'unexpected reply to *IDN?: {idn}')
        self.serial = idn[2]
        return idn[3]

    def read_run_time(self):
        return float(self.io.get('HOURS?')[0])

    @nopoll
    def read_serial(self):
        self.read_firmware()
        return self.serial

    @Command(result=StringType())
    def sync_time(self):
        """Set the board clock from the clock of the computer this server
        runs on. Gives back the board clock as it then reads."""
        self.io.do(f'TIME SET {stamp()};TIME?')
        return self.read_time()

    @Command(IntRange(1, 100), result=ArrayOf(StringType(), 0, 100))
    def events(self, value):
        """The last events of the board log, newest first, as many as
        asked for (1 to 100): date and time, tag, text."""
        return [f'{stamp(age)}, {tag}, {text}' for age, tag, text in self.io.events(value)]


GAINS = ('kp', 'ti', 'kd')
TABLE = ('zone2_from', 'zone3_from', 'zone4_from', 'hysteresis')


class Pid(HasIO, Module):
    """The PID table: the gains of zones 1 to 4, and where the zones start.

    The same settings as Menu > PID on the screen. Zone 1 is below
    zone2_from, zone 2 from there to zone3_from, zone 3 to zone4_from and
    zone 4 above it (zone4_from 0: three zones). zone is the one in use: in
    AUTO the zone the table has switched to, else the one AUTO would start
    with.

    Writing a value saves it on the board, as Save on the PID page (PIDS
    SET, TABLE SET): it is taken in AUTO too, at the next control step, and
    kept through a power cycle. Each change is a save in the board's flash,
    so write when a value changes, not in a loop. A value the board refuses
    comes back with the board's reason.
    """

    ioClass = IpcIO

    zone = Parameter('PID zone in use, 1 to 4', IntRange(1, 4), default=1)
    for _n in range(1, 5):
        locals()[f'kp{_n}'] = Parameter(f'zone {_n} KP, valve % per mbar',
                                        FloatRange(0.01, 100, unit='%/mbar', fmtstr='%.2f'), readonly=False)
        locals()[f'ti{_n}'] = Parameter(f'zone {_n} TI, 0 = off',
                                        FloatRange(0, 100, unit='min', fmtstr='%.2f'), readonly=False)
        locals()[f'kd{_n}'] = Parameter(f'zone {_n} KD, valve % per mbar/s, 0 = off',
                                        FloatRange(0, 100, unit='%/(mbar/s)', fmtstr='%.2f'), readonly=False)
    del _n
    zone2_from = Parameter('pressure where zone 2 starts (zone 1 below)',
                           FloatRange(0.1, 1000, unit='mbar', fmtstr='%.1f'), readonly=False)
    zone3_from = Parameter('pressure where zone 3 starts',
                           FloatRange(0.1, 1000, unit='mbar', fmtstr='%.1f'), readonly=False)
    zone4_from = Parameter('pressure where zone 4 starts; 0 = three zones',
                           FloatRange(0, 1000, unit='mbar', fmtstr='%.1f'), readonly=False)
    hysteresis = Parameter('a zone changes only this far past its boundary, % of the boundary',
                           FloatRange(0, 40, unit='%', fmtstr='%.0f'), readonly=False)

    def doPoll(self):
        self.read_zone()

    def read_zone(self):
        """One poll reads the whole table (PIDS?;TABLE?)."""
        pids, table = self.io.get('PIDS?', 'TABLE?')
        self.take_table(table)
        return self.take_gains(pids)

    def take_gains(self, pids):
        """Set the gain parameters from a PIDS? value: the zone in use,
        then KP, TI, KD of zones 1 to 4. Gives back the zone in use."""
        v = pids.split(',')
        if len(v) != 13:
            raise CommunicationFailedError(f'unexpected reply to PIDS?: {pids}')
        for n in range(4):
            for k, name in enumerate(GAINS):
                setattr(self, f'{name}{n + 1}', float(v[1 + 3 * n + k]))
        return int(v[0])

    def take_table(self, table):
        """Set the zone parameters from a TABLE? value: B1, B2, B3, H."""
        v = table.split(',')
        if len(v) != 4:
            raise CommunicationFailedError(f'unexpected reply to TABLE?: {table}')
        for name, x in zip(TABLE, v):
            setattr(self, name, float(x))

    def set_gain(self, n, name, value):
        """PIDS SET for zone n with one gain changed; the other two as the
        board holds them now."""
        v = self.io.get('PIDS?')[0].split(',')
        gains = dict(zip(GAINS, (float(x) for x in v[3 * n - 2:3 * n + 1])))
        gains[name] = value
        reply = self.io.do(f'PIDS SET {n},{gains["kp"]:.2f},{gains["ti"]:.2f},{gains["kd"]:.2f};PIDS?')
        self.zone = self.take_gains(reply[5:])
        return getattr(self, f'{name}{n}')

    def set_table(self, name, value):
        """TABLE SET with one value changed; the others as the board holds
        them now."""
        table = dict(zip(TABLE, (float(x) for x in self.io.get('TABLE?')[0].split(','))))
        table[name] = value
        reply = self.io.do('TABLE SET {zone2_from:.1f},{zone3_from:.1f},{zone4_from:.1f},{hysteresis:.0f};TABLE?'
                           .format(**table))
        self.take_table(reply[6:])
        return getattr(self, name)

    # read_<name> and write_<name> for each gain and each table value

    def _reader(name):   # pylint: disable=no-self-argument
        @nopoll
        def read(self):
            self.read_zone()
            return getattr(self, name)
        read.__name__ = f'read_{name}'
        return read

    def _gain_writer(n, name):   # pylint: disable=no-self-argument
        def write(self, value):
            return self.set_gain(n, name, value)
        write.__name__ = f'write_{name}{n}'
        return write

    def _table_writer(name):   # pylint: disable=no-self-argument
        def write(self, value):
            return self.set_table(name, value)
        write.__name__ = f'write_{name}'
        return write

    for _n in range(1, 5):
        for _g in GAINS:
            locals()[f'read_{_g}{_n}'] = _reader(f'{_g}{_n}')
            locals()[f'write_{_g}{_n}'] = _gain_writer(_n, _g)
    for _t in TABLE:
        locals()[f'read_{_t}'] = _reader(_t)
        locals()[f'write_{_t}'] = _table_writer(_t)
    del _n, _g, _t, _reader, _gain_writer, _table_writer
