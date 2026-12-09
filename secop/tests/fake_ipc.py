"""A stand-in iPC text port for testing the Frappy driver without a board.

    python fake_ipc.py [port]

It answers as the firmware does on the text port: no echo, nothing sent
unasked, ';' chaining, and one reply line per command: a query gives its
words and value (PRESSURE 4.625 mbar), a set command nothing unless refused,
and a refusal ERR <code> <text>. EVENT? alone replies several lines: a
count, then the events, newest first, as <age s>,<tag>,<text>.

Only the commands the driver uses are modelled. The controller is on and
the valve homed at start, and the pressure follows the valve with a lag
(0.2 mbar per % open). TURN ON turns it on from OFF: MANUAL if the valve
is homed, else NOT HOMED. VALVE SAVED? reads the saved position on offer,
VALVE USE SAVED takes it and VALVE SET AS sets the position. The clock is
not set at start (TIME NONE) until TIME SET, and the sets taken are logged
as events, as on the board. The PID table starts with the factory values;
PIDS SET and TABLE SET change it with the board's range checks (its own
AUTO does not use it). For the tests,
TEST lines (never on a board) put it in the states that only the screen
reaches:

    TEST OFF            off, as at power-up without Shut down (VALVE NONE:
                        not homed), the position it had on offer
    TEST OFF MOVING     the same, saved during a move (WITHIN 2.5 %)
    TEST SHUTDOWN       Shut down: the valve closes, then OFF
    TEST HOMING         Home valve: VALVE NONE while the valve closes, then
                        MANUAL at 0 %; STOP cancels it (NOT HOMED)
    TEST REMOTE 0|1     Menu > System > Network control Off or On
    TEST FAULT <tag>    a latched fault (F-1 ...); ALARM RESET clears it
    TEST WARN <tag>     a warning that waits for OK (W-1); ALARM OK clears it
"""

import re
import socket
import sys
import threading
import time
from datetime import datetime

VERSION = '1.0.0'


class Board:
    def __init__(self):
        self.t0 = time.time()
        self.p = 1.0
        self.valve = 5.0
        self.goal = 5.0
        self.homed = True
        self.offer = None      # the saved position on offer at start-up
        self.within = 0.0      # how far off it may be (saved during a move)
        self.sp = 5.0
        self.mode = 'MANUAL'
        self.alarm = ''
        self.warning = ''
        self.remote = True
        self.clock = None      # the clock's lead on this computer's, None until TIME SET
        self.gains = [[0.06, 0.60, 0.0], [0.12, 0.80, 0.0], [0.60, 1.00, 0.0], [0.20, 0.25, 0.0]]
        self.table = [6.0, 9.0, 14.0, 5.0]   # B1, B2, B3 (mbar), hysteresis (%)
        self.log = []          # (time, tag, text), oldest first, the last 100
        self.lock = threading.Lock()

    def event(self, tag, text):
        self.log = (self.log + [(time.time(), tag, text)])[-100:]

    def events(self, arg):
        """EVENT? [<n>]: the count line, then the events, newest first."""
        try:
            n = int(arg) if arg.strip() else 1
        except ValueError:
            return 'ERR 101 Expected: EVENT? [<n>]'
        if not 1 <= n <= 100:
            return 'ERR 102 Outside 1 to 100'
        with self.lock:
            now, last = time.time(), self.log[::-1][:n]
        return '\r\n'.join([f'EVENT {len(last)}'] + [f'{now - t:.1f},{tag},{text}' for t, tag, text in last])

    def step(self, dt):
        with self.lock:
            if self.mode == 'AUTO':
                self.goal = min(100.0, max(0.0, self.goal + 2.0 * (self.sp - self.p) * dt))
            d = self.goal - self.valve
            self.valve += max(-5 * dt, min(5 * dt, d))
            self.p += (0.2 * self.valve - self.p) * min(1.0, dt / 3.0)
            if self.mode == 'SHUTDOWN' and self.valve <= 0.0:
                self.mode = 'OFF'
            if self.mode == 'HOMING' and self.valve <= 0.0:
                self.mode, self.homed = 'MANUAL', True   # the switch found: 0 %

    def chain(self, line):
        """The reply to a line of commands separated by ';': the replies of
        its queries, joined by ';'. Set commands answer only when refused, and
        at the first ERR the rest is skipped. None if there is nothing to say."""
        replies = []
        for part in line.split(';'):
            part = part.strip()
            if part == 'EVENT?' or part.startswith('EVENT? '):
                reply = 'ERR 104 EVENT? must be on its own line' if ';' in line else self.events(part[6:])
            else:
                reply = self.command(part)
            if reply is None:
                continue
            replies.append(reply)
            if reply.startswith('ERR'):
                break
        return ';'.join(replies) if replies else None

    def zone(self):
        """The PID zone in use: by the lower of the pressure and the setpoint."""
        b1, b2, b3, _ = self.table
        x = min(self.p, self.sp)
        return 1 if x < b1 else 2 if x < b2 else 3 if not b3 or x < b3 else 4

    def pids_set(self, arg):
        """PIDS SET <zone>,<kp>,<ti>[,<kd>], with the board's ranges."""
        form = 'ERR 101 Expected: PIDS SET <zone>,<kp>,<ti>[,<kd>]'
        try:
            n, *v = arg.split(',')
            n, v = int(n), [round(float(x), 2) for x in v]
        except ValueError:
            return form
        if len(v) not in (2, 3):
            return form
        if not 1 <= n <= 4:
            return 'ERR 102 Outside 1 to 4 for the zone'
        for x, (name, lo) in zip(v, (('KP', 0.01), ('TI', 0.0), ('KD', 0.0))):
            if not lo <= x <= 100:
                return f'ERR 102 Outside {lo:.2f} to 100.00 for {name}'
        new = v + self.gains[n - 1][len(v):]
        if new != self.gains[n - 1]:
            self.gains[n - 1] = new
            self.event('NET', 'Remote: PID settings saved')
        return None

    def table_set(self, arg):
        """TABLE SET <b1>,<b2>,<b3>,<h>, with the board's ranges and order."""
        try:
            b1, b2, b3, h = (float(x) for x in arg.split(','))
        except ValueError:
            return 'ERR 101 Expected: TABLE SET <b1>,<b2>,<b3>,<h>'
        for x, name, lo in ((b1, 'B1', 0.1), (b2, 'B2', 0.1), (b3, 'B3', 0.0)):
            if not lo <= x <= 1000:
                return f'ERR 102 Outside {lo:.1f} to 1000.0 for {name}'
        if not 0 <= h <= 40:
            return 'ERR 102 Outside 0 to 40 for H'
        if b1 * (100 + h) >= b2 * (100 - h):
            return 'ERR 102 B2 must be above B1, by more than the hysteresis either side'
        if b3 and b2 * (100 + h) >= b3 * (100 - h):
            return 'ERR 102 B3 must be above B2, by more than the hysteresis either side, or 0 for three zones'
        new = [round(b1, 1), round(b2, 1), round(b3, 1), float(int(h))]
        if new != self.table:
            self.table = new
            self.event('NET', 'Remote: PID table saved')
        return None

    def off_why(self):
        if self.mode == 'OFF':
            return 'ERR 213 Controller is off'
        if self.mode == 'SHUTDOWN':
            return 'ERR 213 Shutting down, STOP to cancel'
        return None

    def command(self, line):
        """The reply to one command: a query's line, None for a set command
        that was taken, or ERR <code> <text>."""
        with self.lock:
            if line == '*IDN?':
                return f'MercShore,iPC,0123456789ABCDEF01234567,{VERSION}'
            if line == 'PRESSURE?':
                return f'PRESSURE {self.p:.3f} mbar'
            if line == 'SETPOINT?':
                return f'SETPOINT {self.sp:.1f} mbar'
            if line == 'MODE?':
                return f'MODE {self.mode}'
            if line == 'VALVE?':
                return f'VALVE {self.valve:.2f} %' if self.homed else 'VALVE NONE'
            if line == 'VALVE SAVED?':
                if self.offer is None:
                    return 'VALVE SAVED NONE'
                within = f' WITHIN {self.within:.1f} %' if self.within else ''
                return f'VALVE SAVED {self.offer:.2f} %{within}'
            if line == 'VALVE MOVING?':
                return f'VALVE MOVING {int(abs(self.goal - self.valve) > 0.005)}'
            if line == 'BAROMETER?':
                return 'BAROMETER 1013.25 mbar'
            if line == 'HOURS?':
                return 'HOURS 336.0 h'
            if line == 'ALARM?':
                parts = [f'{self.alarm},1,Test fault'] if self.alarm else []
                if self.warning:
                    parts.append(f'{self.warning},1,Test warning')
                return 'ALARM ' + ('|'.join(parts) or 'NONE')
            if line == 'PIDS?':
                return f'PIDS {self.zone()},' + ','.join(f'{x:.2f}' for g in self.gains for x in g)
            if line == 'TABLE?':
                return 'TABLE {:.1f},{:.1f},{:.1f},{:.0f}'.format(*self.table)
            if line == 'TIME?':
                if self.clock is None:
                    return 'TIME NONE'
                return 'TIME ' + (datetime.now() + self.clock).strftime('%Y-%m-%d %H:%M:%S')
            if line.startswith('TEST '):
                return self.test(line[5:])
            if not self.remote:
                return 'ERR 211 Read only over the network'
            if line.startswith('SETPOINT '):
                try:
                    v = float(line[9:])
                except ValueError:
                    return 'ERR 101 Expected: SETPOINT <mbar>'
                if not 0 <= v <= 1034.2:
                    return 'ERR 102 Outside 0 to 1034.2 mbar'
                self.sp = round(v, 1)
                self.event('NET', f'Remote: setpoint {self.sp:.1f} mbar')
                return None
            if line == 'MODE AUTO':
                if self.off_why():
                    return self.off_why()
                if not self.homed:
                    return 'ERR 204 Home the valve first'
                if self.alarm.startswith('F'):
                    return 'ERR 203 Reset the fault first'
                if self.mode != 'AUTO':
                    self.event('NET', 'Remote: AUTO started')
                self.mode = 'AUTO'
                return None
            if line == 'MODE MANUAL':
                if self.off_why():
                    return self.off_why()
                if self.mode == 'AUTO':
                    self.goal = self.valve
                    self.mode = 'MANUAL'   # outside AUTO there is nothing to end
                self.event('NET', 'Remote: switched to MANUAL')
                return None
            if line == 'VALVE USE SAVED':
                if self.offer is None:
                    return 'ERR 214 No saved position on offer'
                if self.off_why():
                    return self.off_why()
                self.valve = self.goal = self.offer
                self.homed, self.offer, self.mode = True, None, 'MANUAL'
                return None
            if line.startswith('VALVE USE'):
                return 'ERR 101 Expected: VALVE USE SAVED'
            if line.startswith('VALVE SET AS'):
                try:
                    v = float(line[12:])
                except ValueError:
                    return 'ERR 101 Expected: VALVE SET AS <%>'
                if not 0 <= v <= 100:
                    return 'ERR 102 Outside 0 to 100 %'
                if self.off_why():
                    return self.off_why()
                if self.mode == 'AUTO':
                    return 'ERR 202 Switch to MANUAL first'
                if abs(self.goal - self.valve) > 0.005:
                    return 'ERR 212 Wait for the valve to stop'
                self.valve = self.goal = round(v, 2)
                self.homed, self.offer, self.mode = True, None, 'MANUAL'
                return None
            if line.startswith('VALVE SET '):
                try:
                    v = float(line[10:])
                except ValueError:
                    return 'ERR 101 Expected: VALVE SET <%>'
                if not 0 <= v <= 100:
                    return 'ERR 102 Outside 0 to 100 %'
                if self.off_why():
                    return self.off_why()
                if self.mode == 'AUTO':
                    return 'ERR 202 Switch to MANUAL first'
                if not self.homed:
                    return 'ERR 204 Home the valve first'
                self.goal = v
                self.event('NET', f'Remote: valve to {v:.1f} %')
                return None
            if line == 'TURN ON':
                if self.mode == 'SHUTDOWN':
                    return self.off_why()
                if self.mode == 'OFF':
                    self.mode = 'MANUAL' if self.homed else 'NOT HOMED'
                return None
            if line.startswith('PIDS SET '):
                return self.pids_set(line[9:])
            if line.startswith('TABLE SET '):
                return self.table_set(line[10:])
            if line.startswith('TIME SET'):
                try:
                    if not re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d', line[9:]):
                        raise ValueError
                    self.clock = datetime.strptime(line[9:], '%Y-%m-%d %H:%M:%S') - datetime.now()
                except ValueError:
                    return 'ERR 101 Expected: TIME SET <YYYY-MM-DD> <HH:MM:SS>'
                return None
            if line == 'STOP':
                self.event('NET', 'Remote: STOP')
                self.goal = self.valve
                if self.mode in ('AUTO', 'SHUTDOWN'):
                    self.mode = 'MANUAL'
                elif self.mode == 'HOMING':
                    self.mode = 'NOT HOMED'
                return None
            if line == 'ALARM RESET':
                self.alarm = ''
                return None
            if line == 'ALARM OK':
                self.warning = ''
                return None
        return 'ERR 100 Unknown command'

    def test(self, what):
        """A state only the screen reaches (stand-in only)."""
        if what in ('OFF', 'OFF MOVING'):
            if self.homed:
                self.offer = round(self.valve, 2)
                self.within = 2.5 if what.endswith('MOVING') else 0.0
            self.mode, self.homed = 'OFF', False
        elif what == 'SHUTDOWN':
            self.mode, self.goal = 'SHUTDOWN', 0.0
        elif what == 'HOMING':
            self.mode, self.homed, self.offer, self.goal = 'HOMING', False, None, 0.0
        elif what in ('REMOTE 0', 'REMOTE 1'):
            self.remote = what.endswith('1')
        elif what.startswith('WARN '):
            self.warning = what[5:]
            self.event(self.warning, 'Test warning')
        elif what.startswith('FAULT '):
            self.alarm = what[6:]
            self.event(self.alarm, 'Test fault')
            if self.mode == 'AUTO':
                self.mode, self.goal = 'MANUAL', self.valve
        else:
            return 'ERR 100 Unknown command'
        return None


def serve(port):
    board = Board()

    def physics():
        last = time.time()
        while True:
            time.sleep(0.1)
            now = time.time()
            board.step(now - last)
            last = now

    threading.Thread(target=physics, daemon=True).start()
    srv = socket.create_server(('127.0.0.1', port))
    print(f'fake iPC on port {port}', flush=True)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=client, args=(board, conn), daemon=True).start()


def client(board, conn):
    try:
        buf = b''
        while True:
            data = conn.recv(1024)
            if not data:
                break
            buf += data
            while b'\n' in buf or b'\r' in buf:
                i = min(x for x in (buf.find(b'\n'), buf.find(b'\r')) if x >= 0)
                line, buf = buf[:i].decode().strip(), buf[i + 1:]
                if line:
                    reply = board.chain(line)
                    if reply is not None:
                        conn.sendall((reply + '\r\n').encode())
    except OSError:
        pass
    finally:
        conn.close()


if __name__ == '__main__':
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8888)
