"""Run the Frappy driver against a stand-in board.

    python secop/tests/run.py          the fake board (tests/fake_ipc.py)
    python secop/tests/run.py --sim    the simulated board: the firmware
                                       itself, compiled to WebAssembly
                                       (simulator/tests/tcp-board.js, needs node)

Needs frappy-core (pip install frappy-core). Starts the board and
frappy-server on spare local ports, talks SECoP to it with the Frappy
client, and prints PASS or FAIL for each check.

The fake board covers every state through its TEST lines. The simulated
board is started four times: Network control On, Network control Off
(read only), shut down (OFF) and after a power cut without Shut down, as
only the screen reaches those; the last two are then turned on with
turn_on, and the power cut one resumes AUTO with use_saved_position.
"""

import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from frappy.client import SecopClient

HERE = Path(__file__).resolve().parent
SECOP = HERE.parent
REPO = SECOP.parent
failures = 0

# Valve positions and setpoints that suit each board's pressure: the fake
# gives 0.2 mbar per % open, the simulated pumping line 5.5 mbar at 39.5 %
# and 7.9 mbar at 40 % (the simulated board runs ten times faster than the
# clock). Both boards have the factory gains.
PROFILES = {
    'fake': dict(valve1=20.0, sp1=3.0, valve2=10.0, sp2=2.0, settle=60),
    'sim': dict(valve1=39.5, sp1=6.0, valve2=40.0, sp2=4.0, settle=90),
}
SIM_SPEED = 10
VERSION = re.search(r'IPC_FW_VERSION\s+"([^"]+)"', (REPO / 'firmware' / 'ipc_config.h').read_text()).group(1)
STAMP = r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d'


def clock_off(text):
    """How far a board time (YYYY-MM-DD HH:MM:SS) is from this computer's, s."""
    return abs((datetime.strptime(text, '%Y-%m-%d %H:%M:%S') - datetime.now()).total_seconds())


def check(name, ok, detail=''):
    global failures
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail and not ok else ''))
    failures += not ok


def wait_until(pred, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if pred():
                return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def refused(action, text):
    """True if action raises an error whose message holds text."""
    try:
        action()
    except Exception as e:
        return text in str(e)
    return False


def fake_test(port, line):
    """A TEST line to the fake board (its own connection; it takes several)."""
    with socket.create_connection(('127.0.0.1', port)) as s:
        s.sendall((line + '\n').encode())
        time.sleep(0.3)


def start_board(kind, port, *flags):
    if kind == 'fake':
        cmd = [sys.executable, str(HERE / 'fake_ipc.py'), str(port)]
    else:
        cmd = ['node', str(REPO / 'simulator' / 'tests' / 'tcp-board.js'), str(port), str(SIM_SPEED), *flags]
    board = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    board.stdout.readline()   # the port is open
    return board


def with_server(kind, board_port, secop_port, checks, *flags):
    """Start the board and the Frappy server, run checks(client, get), stop both."""
    tmp = tempfile.mkdtemp()
    env = dict(os.environ, IPC_URI=f'tcp://127.0.0.1:{board_port}',
               FRAPPY_CONFDIR=str(SECOP / 'cfg'), FRAPPY_LOGDIR=tmp, FRAPPY_PIDDIR=tmp,
               PYTHONPATH=str(SECOP) + os.pathsep + os.environ.get('PYTHONPATH', ''))
    board = start_board(kind, board_port, *flags)
    server = subprocess.Popen(['frappy-server', '-q', '-p', str(secop_port),
                               '-c', str(SECOP / 'cfg' / 'ipc_cfg.py'), 'ipc'], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        client = SecopClient(f'localhost:{secop_port}')
        wait_until(lambda: client.connect(1) or True, 20)
        get = lambda m, p: client.getParameter(m, p)[0]
        checks(client, get)
        client.disconnect()
    finally:
        server.terminate()
        err, _ = server.communicate(timeout=10)
        board.terminate()
        board.wait(timeout=10)
    return err


def main_checks(kind):
    pr = PROFILES[kind]

    def checks(client, get):
        check('reads a pressure', wait_until(lambda: get('pressure', 'value') > 0))
        check('reads the valve %', wait_until(lambda: abs(get('valve', 'value') - 5.0) < 0.5),
              get('valve', 'value'))
        check('starts in MANUAL', get('pressure', 'control_active') is False and
              get('valve', 'controlled_by').name == 'self')
        check('mode reads MANUAL', wait_until(lambda: get('system', '_mode') == 'MANUAL'), get('system', '_mode'))
        check(f'firmware reads {VERSION}, with a chip id', wait_until(
            lambda: get('system', 'firmware') == VERSION and len(get('system', 'serial')) == 24),
            (get('system', 'firmware'), get('system', 'serial')))
        check('run time reads in hours', wait_until(
            lambda: get('system', 'run_time') == 336.0 if kind == 'fake' else 0 <= get('system', 'run_time') < 1),
            get('system', 'run_time'))
        moved = ('_mode', 'alarm_text', 'reset', 'turn_on')
        names = {m: set(client.modules[m]['parameters']) | set(client.modules[m]['commands'])
                 for m in ('pressure', 'valve', 'system')}
        check('mode, alarm_text, reset and turn_on are on system only',
              all(n in names['system'] and n not in names['pressure'] and n not in names['valve']
                  for n in moved), names['system'])

        client.setParameter('valve', 'target', pr['valve1'])
        check(f'valve move reaches {pr["valve1"]:g} %',
              wait_until(lambda: abs(get('valve', 'value') - pr['valve1']) < 0.2 and
                         get('valve', 'status')[0].name == 'IDLE', 30),
              (get('valve', 'value'), get('valve', 'status')))

        client.setParameter('pressure', 'target', pr['sp1'])
        check(f'setpoint {pr["sp1"]:g} mbar read back',
              wait_until(lambda: abs(get('pressure', 'target') - pr['sp1']) < 1e-6), get('pressure', 'target'))
        check('writing the setpoint starts AUTO',
              wait_until(lambda: get('pressure', 'control_active') is True and
                         get('valve', 'controlled_by').name == 'pressure'))
        check(f'AUTO settles near {pr["sp1"]:g} mbar',
              wait_until(lambda: abs(get('pressure', 'value') - pr['sp1']) < 0.5 and
                         get('pressure', 'status')[0].name == 'IDLE', pr['settle']),
              (get('pressure', 'value'), get('pressure', 'status')))

        client.setParameter('valve', 'target', pr['valve2'])
        check('writing the valve ends AUTO',
              wait_until(lambda: get('pressure', 'control_active') is False and
                         get('valve', 'controlled_by').name == 'self'))
        check(f'valve then reaches {pr["valve2"]:g} %',
              wait_until(lambda: abs(get('valve', 'value') - pr['valve2']) < 0.2, 30), get('valve', 'value'))

        client.setParameter('pressure', 'target', pr['sp2'])
        check('AUTO again', wait_until(lambda: get('pressure', 'control_active') is True))
        client.execCommand('pressure', 'stop')
        check('stop ends AUTO', wait_until(lambda: get('pressure', 'control_active') is False))

        client.setParameter('pressure', 'control_active', True)
        check('control_active true starts AUTO at the present setpoint', wait_until(
            lambda: get('pressure', 'control_active') is True and get('system', '_mode') == 'AUTO'
            and get('valve', 'controlled_by').name == 'pressure'
            and abs(get('pressure', 'target') - pr['sp2']) < 1e-6),
            (get('system', '_mode'), get('pressure', 'target')))
        client.setParameter('pressure', 'control_active', False)
        check('control_active false ends AUTO', wait_until(
            lambda: get('pressure', 'control_active') is False and get('system', '_mode') == 'MANUAL'
            and get('valve', 'controlled_by').name == 'self'), get('system', '_mode'))
        client.setParameter('pressure', 'control_active', False)
        check('control_active false outside AUTO: still MANUAL', get('system', '_mode') == 'MANUAL')
        clock_checks(client, get, kind)
        event_checks(client, get, kind)
        pid_checks(client, get, kind)

        client.execCommand('system', 'reset')
        check('reset accepted', True)
        gone = ('alarm', 'ok_warning', 'set_time', 'tolerance')
        check('alarm, ok_warning, set_time and tolerance are not there',
              not any(n in names[m] for n in gone for m in names))
        check('setpoint above 1000 mbar refused (the driver\'s range)',
              refused(lambda: client.setParameter('pressure', 'target', 2000), ''))

        # a board without the barometer replies BAROMETER NONE: status says so instead
        baro = get('room_pressure', 'value')
        check('room pressure read', 900 < baro < 1100
              or get('room_pressure', 'status')[1].startswith('no reading'), baro)

        if kind == 'fake':
            fake_checks(client, get)

    return checks


def clock_checks(client, get, kind):
    """The board clock: read, set from this computer."""
    if kind == 'fake':   # the stand-in's clock is not set at start
        check('clock not set: time reads empty', wait_until(lambda: get('system', 'time') == ''),
              get('system', 'time'))
    now = client.execCommand('system', 'sync_time')[0]
    check('sync_time sets the board clock to this computer\'s', clock_off(now) < 30, now)
    check('time reads the board clock', wait_until(lambda: clock_off(get('system', 'time')) < 120),
          get('system', 'time'))


def event_checks(client, get, kind):
    """The event log: the last n, newest first, each with a date and time."""
    events = client.execCommand('system', 'events', 30)[0]
    check('events gives the log, each line a date and time, a tag and a text',
          len(events) >= 5 and all(re.fullmatch(STAMP + r', [^,]+, .+', e) for e in events), events[:3])
    check('events is newest first', any('switched to MANUAL' in e for e in events[:3])
          and events.index(next(e for e in events if 'Remote: setpoint' in e))
          < events.index(next(e for e in events if 'Remote: valve to' in e)), events[:6])
    check('events 1 gives one event', len(client.execCommand('system', 'events', 1)[0]) == 1)
    check('events 0 and 101 refused (the driver\'s range)',
          refused(lambda: client.execCommand('system', 'events', 0), '')
          and refused(lambda: client.execCommand('system', 'events', 101), ''))
    client.execCommand('pressure', 'stop')
    check('last_event shows the newest event', wait_until(
        lambda: re.fullmatch(STAMP + r', .*(?i:stop).*', get('system', 'last_event')), 15),
        get('system', 'last_event'))
    if kind == 'fake':   # the simulated board's clock runs ten times faster, and its ages with it
        first = get('system', 'last_event')
        time.sleep(6)   # one more poll of the same event
        check('last_event keeps its time while no new event comes', get('system', 'last_event') == first,
              (first, get('system', 'last_event')))


def pid_checks(client, get, kind):
    """The PID table: read, each value written on its own, the board's refusals."""
    fresh = lambda p: client.getParameter('pid', p, trycache=False)[0]
    kp2, ti2 = 0.12, 0.80   # the factory gains of zone 2
    check('pid reads the gains and the zone in use', wait_until(
        lambda: abs(get('pid', 'kp2') - kp2) < 1e-6 and abs(get('pid', 'ti2') - ti2) < 1e-6
        and get('pid', 'kd2') == 0 and 1 <= get('pid', 'zone') <= 4),
        (get('pid', 'kp2'), get('pid', 'ti2'), get('pid', 'kd2'), get('pid', 'zone')))
    check('pid reads the table: zones from 6, 9 and 14 mbar, hysteresis 5 %',
          (get('pid', 'zone2_from'), get('pid', 'zone3_from'), get('pid', 'zone4_from'),
           get('pid', 'hysteresis')) == (6.0, 9.0, 14.0, 5.0))
    client.setParameter('pid', 'kp2', 0.85)
    check('kp2 written: read back from the board, TI and KD of the zone and the other zones kept',
          abs(fresh('kp2') - 0.85) < 1e-6 and abs(fresh('ti2') - ti2) < 1e-6 and fresh('kd2') == 0
          and abs(fresh('kp3') - 0.60) < 1e-6,
          (fresh('kp2'), fresh('ti2'), fresh('kd2'), fresh('kp3')))
    client.setParameter('pid', 'ti3', 0.4)
    client.setParameter('pid', 'kd1', 0.5)
    check('ti3 and kd1 written', abs(fresh('ti3') - 0.4) < 1e-6 and abs(fresh('kd1') - 0.5) < 1e-6
          and abs(fresh('kp2') - 0.85) < 1e-6, (fresh('ti3'), fresh('kd1'), fresh('kp2')))
    check('the log has the save', any('PID settings saved' in e
                                      for e in client.execCommand('system', 'events', 5)[0]))
    check('kp above 100 and below 0.01 refused (the driver\'s range)',
          refused(lambda: client.setParameter('pid', 'kp1', 200), '')
          and refused(lambda: client.setParameter('pid', 'kp1', 0), ''))
    client.setParameter('pid', 'zone2_from', 7.0)
    client.setParameter('pid', 'hysteresis', 4)
    check('zone2_from and hysteresis written, the rest of the table kept',
          (fresh('zone2_from'), fresh('zone3_from'), fresh('zone4_from'), fresh('hysteresis'))
          == (7.0, 9.0, 14.0, 4.0),
          (fresh('zone2_from'), fresh('zone3_from'), fresh('zone4_from'), fresh('hysteresis')))
    check('zone3_from below zone2_from refused (ERR 102)',
          refused(lambda: client.setParameter('pid', 'zone3_from', 6.0), 'B2 must be above B1'))
    check('zone4_from too near zone3_from refused (ERR 102)',
          refused(lambda: client.setParameter('pid', 'zone4_from', 9.5), 'B3 must be above B2'))
    client.setParameter('pid', 'zone4_from', 0)
    check('zone4_from 0: three zones', fresh('zone4_from') == 0.0)
    # as it was, for the checks that follow
    for name, value in (('zone4_from', 14.0), ('hysteresis', 5), ('zone2_from', 6.0),
                        ('kp2', kp2), ('ti3', 1.0), ('kd1', 0)):
        client.setParameter('pid', name, value)
    check('the table put back', (fresh('zone2_from'), fresh('zone4_from'), fresh('hysteresis'), fresh('kd1'))
          == (6.0, 14.0, 5.0, 0.0) and abs(fresh('kp2') - kp2) < 1e-6)


def fake_checks(client, get):
    """The states only the screen reaches, through the fake board's TEST lines."""
    port = PORTS['fake'][0]

    fake_test(port, 'TEST FAULT F-1')
    check('fault: pressure status ERROR', wait_until(
        lambda: get('pressure', 'status')[0].name == 'ERROR' and get('system', 'alarm_text').startswith('F-1')))
    check('fault: alarm_text gives its text', get('system', 'alarm_text') == 'F-1 Test fault',
          get('system', 'alarm_text'))
    check('fault: the log has it', wait_until(lambda: 'F-1, Test fault' in get('system', 'last_event')),
          get('system', 'last_event'))
    check('fault: setpoint refused (ERR 203)',
          refused(lambda: client.setParameter('pressure', 'target', 2.0), 'Reset the fault first'))
    client.execCommand('system', 'reset')
    check('reset clears the fault', get('system', 'alarm_text') == ''
          and wait_until(lambda: get('pressure', 'status')[0].name != 'ERROR'), get('pressure', 'status'))
    fake_test(port, 'TEST WARN W-1')
    check('warning: pressure status WARN, alarm_text gives its text', wait_until(
        lambda: get('pressure', 'status')[0].name == 'WARN' and get('system', 'alarm_text') == 'W-1 Test warning'),
        (get('pressure', 'status'), get('system', 'alarm_text')))
    client.execCommand('system', 'reset')
    check('reset clears the warning that waits for OK', get('system', 'alarm_text') == ''
          and wait_until(lambda: get('pressure', 'status')[0].name != 'WARN'), get('pressure', 'status'))

    fake_test(port, 'TEST REMOTE 0')
    check('Network control Off: setpoint refused (ERR 211)',
          refused(lambda: client.setParameter('pressure', 'target', 2.0), 'Read only over the network'))
    check('Network control Off: stop refused (ERR 211)',
          refused(lambda: client.execCommand('pressure', 'stop'), 'Read only over the network'))
    check('Network control Off: turn_on refused (ERR 211)',
          refused(lambda: client.execCommand('system', 'turn_on'), 'Read only over the network'))
    net_off_checks(client, get)
    p0 = get('pressure', 'value')
    check('Network control Off: readings still update',
          wait_until(lambda: client.getParameter('pressure', 'value', trycache=False)[0] != p0, 10))
    fake_test(port, 'TEST REMOTE 1')

    client.setParameter('valve', 'target', 10.0)
    wait_until(lambda: abs(get('valve', 'value') - 10.0) < 0.2, 20)
    fake_test(port, 'TEST SHUTDOWN')
    check('shutting down: both modules BUSY', wait_until(
        lambda: get('pressure', 'status')[0].name == 'BUSY' and get('valve', 'status')[0].name == 'BUSY'
        and get('pressure', 'status')[1].startswith('shutting down')))
    check('shutting down: mode reads SHUTDOWN', get('system', '_mode') == 'SHUTDOWN', get('system', '_mode'))
    check('then OFF: both modules DISABLED', wait_until(
        lambda: get('pressure', 'status')[0].name == 'DISABLED' and get('valve', 'status')[0].name == 'DISABLED', 20),
        (get('pressure', 'status'), get('valve', 'status')))
    off_checks(client, get)
    turn_on_checks(client, get)

    fake_test(port, 'TEST OFF')   # a power-up without Shut down: the valve not homed
    check('OFF after a power-up: DISABLED', wait_until(
        lambda: get('pressure', 'status')[0].name == 'DISABLED'))
    client.execCommand('system', 'turn_on')
    check('turn_on, valve not homed: both modules WARN, not homed', wait_until(
        lambda: get('pressure', 'status')[0].name == 'WARN' and get('valve', 'status')[0].name == 'WARN'
        and 'not homed' in get('pressure', 'status')[1]), (get('pressure', 'status'), get('valve', 'status')))
    check('not homed: mode reads NOT HOMED', get('system', '_mode') == 'NOT HOMED', get('system', '_mode'))
    check('not homed: control_active true refused (ERR 204)',
          refused(lambda: client.setParameter('pressure', 'control_active', True), 'Home the valve first'))
    check('not homed: setpoint refused (ERR 204)',
          refused(lambda: client.setParameter('pressure', 'target', 2.0), 'Home the valve first'))
    saved_checks(client, get, '6.00 %', 6.0, 2.0)

    fake_test(port, 'TEST OFF MOVING')   # saved during a move: within ±2.5 %
    client.execCommand('system', 'turn_on')
    check('saved during a move: saved_position says within', wait_until(
        lambda: get('valve', 'saved_position').endswith(' % within ±2.5 %')), get('valve', 'saved_position'))
    client.execCommand('valve', 'set_position_as', 12.5)
    check('set_position_as 12.5: IDLE at 12.50 %, nothing on offer', wait_until(
        lambda: get('valve', 'status')[0].name == 'IDLE' and abs(get('valve', 'value') - 12.5) < 1e-6
        and get('valve', 'saved_position') == ''), (get('valve', 'status'), get('valve', 'value')))
    check('set_position_as above 100 % refused (the driver\'s range)',
          refused(lambda: client.execCommand('valve', 'set_position_as', 150), ''))
    client.setParameter('pressure', 'target', 2.5)
    check('set_position_as in AUTO refused (ERR 202)', wait_until(
        lambda: get('pressure', 'control_active') is True) and
          refused(lambda: client.execCommand('valve', 'set_position_as', 10), 'Switch to MANUAL first'))
    client.execCommand('pressure', 'stop')

    client.setParameter('valve', 'target', 20.0)
    wait_until(lambda: abs(get('valve', 'value') - 20.0) < 0.2, 20)
    fake_test(port, 'TEST HOMING')   # Home valve on the screen: VALVE NONE until the switch is found
    check('homing: both modules BUSY, valve homing', wait_until(
        lambda: get('valve', 'status')[0].name == 'BUSY' and get('valve', 'status')[1] == 'valve homing'
        and get('pressure', 'status')[0].name == 'BUSY'), (get('valve', 'status'), get('pressure', 'status')))
    check('homed: the valve IDLE at 0 %', wait_until(
        lambda: get('valve', 'status')[0].name == 'IDLE' and abs(get('valve', 'value')) < 0.01, 20),
        (get('valve', 'status'), get('valve', 'value')))


def saved_checks(client, get, offer, pct, sp):
    """NOT HOMED after a power-up without Shut down, the saved position on
    offer: use_saved_position takes it, then AUTO is taken."""
    check(f'not homed: saved_position {offer}, the valve status names it', wait_until(
        lambda: get('valve', 'saved_position') == offer and 'use_saved_position' in get('valve', 'status')[1]),
        (get('valve', 'saved_position'), get('valve', 'status')))
    client.execCommand('valve', 'use_saved_position')
    check(f'use_saved_position: both modules IDLE in MANUAL at {pct:g} %, nothing on offer', wait_until(
        lambda: get('pressure', 'status')[0].name == 'IDLE' and get('valve', 'status')[0].name == 'IDLE'
        and abs(get('valve', 'value') - pct) < 0.01 and get('valve', 'saved_position') == ''),
        (get('pressure', 'status'), get('valve', 'status'), get('valve', 'value')))
    check('use_saved_position again: refused (ERR 214)',
          refused(lambda: client.execCommand('valve', 'use_saved_position'), 'No saved position on offer'))
    client.setParameter('pressure', 'target', sp)
    check('then the setpoint starts AUTO', wait_until(lambda: get('pressure', 'control_active') is True))
    client.execCommand('pressure', 'stop')


def turn_on_checks(client, get):
    """OFF after Shut down, the position kept: turn_on gives MANUAL."""
    client.execCommand('system', 'turn_on')
    check('turn_on: both modules IDLE in MANUAL', wait_until(
        lambda: get('pressure', 'status')[0].name == 'IDLE' and get('valve', 'status')[0].name == 'IDLE'
        and get('pressure', 'control_active') is False), (get('pressure', 'status'), get('valve', 'status')))
    client.execCommand('system', 'turn_on')
    check('turn_on when on: still MANUAL', get('pressure', 'status')[0].name == 'IDLE')
    client.setParameter('valve', 'target', 6.0)
    check('turned on: the valve moves', wait_until(lambda: abs(get('valve', 'value') - 6.0) < 0.2, 30),
          get('valve', 'value'))


def net_off_checks(client, get):
    """Network control Off: the clock and AUTO cannot be set, the log reads."""
    check('Network control Off: sync_time refused (ERR 211)',
          refused(lambda: client.execCommand('system', 'sync_time'), 'Read only over the network'))
    check('Network control Off: control_active true refused (ERR 211)',
          refused(lambda: client.setParameter('pressure', 'control_active', True), 'Read only over the network'))
    check('Network control Off: events still read', len(client.execCommand('system', 'events', 3)[0]) == 3)
    check('Network control Off: a gain and a zone refused (ERR 211), the table still reads',
          refused(lambda: client.setParameter('pid', 'kp1', 0.5), 'Read only over the network')
          and refused(lambda: client.setParameter('pid', 'zone2_from', 7.0), 'Read only over the network')
          and get('pid', 'zone2_from') == 6.0, get('pid', 'zone2_from'))


def off_checks(client, get):
    check('OFF: mode reads OFF', wait_until(lambda: get('system', '_mode') == 'OFF'), get('system', '_mode'))
    check('OFF: control_active true refused (ERR 213)',
          refused(lambda: client.setParameter('pressure', 'control_active', True), 'Controller is off'))
    check('OFF: setpoint refused (ERR 213)',
          refused(lambda: client.setParameter('pressure', 'target', 2.0), 'Controller is off'))
    check('OFF: valve move refused (ERR 213)',
          refused(lambda: client.setParameter('valve', 'target', 5.0), 'Controller is off'))
    check('OFF: still not in AUTO', get('pressure', 'control_active') is False)


def read_only_checks(client, get):
    check('reads a pressure', wait_until(lambda: get('pressure', 'value') > 0))
    check('Network control Off: turn_on refused (ERR 211)',
          refused(lambda: client.execCommand('system', 'turn_on'), 'Read only over the network'))
    check('Network control Off: setpoint refused (ERR 211)',
          refused(lambda: client.setParameter('pressure', 'target', 20.0), 'Read only over the network'))
    check('Network control Off: valve move refused (ERR 211)',
          refused(lambda: client.setParameter('valve', 'target', 8.0), 'Read only over the network'))
    check('Network control Off: stop refused (ERR 211)',
          refused(lambda: client.execCommand('valve', 'stop'), 'Read only over the network'))
    net_off_checks(client, get)
    check('Network control Off: still MANUAL at 5 %',
          get('pressure', 'control_active') is False and abs(get('valve', 'value') - 5.0) < 0.2)


def sim_off_checks(client, get):
    check('OFF: both modules DISABLED', wait_until(
        lambda: get('pressure', 'status')[0].name == 'DISABLED' and get('valve', 'status')[0].name == 'DISABLED'),
        (get('pressure', 'status'), get('valve', 'status')))
    off_checks(client, get)
    turn_on_checks(client, get)


def sim_power_cut_checks(client, get):
    check('OFF after a power cut: both modules DISABLED', wait_until(
        lambda: get('pressure', 'status')[0].name == 'DISABLED' and get('valve', 'status')[0].name == 'DISABLED'),
        (get('pressure', 'status'), get('valve', 'status')))
    check('OFF: saved_position 5.00 %', wait_until(lambda: get('valve', 'saved_position') == '5.00 %'),
          get('valve', 'saved_position'))
    check('OFF: use_saved_position refused (ERR 213)',
          refused(lambda: client.execCommand('valve', 'use_saved_position'), 'Controller is off'))
    client.execCommand('system', 'turn_on')
    check('turn_on after a power cut: both modules WARN, not homed', wait_until(
        lambda: get('pressure', 'status')[0].name == 'WARN' and get('valve', 'status')[0].name == 'WARN'
        and 'not homed' in get('pressure', 'status')[1]), (get('pressure', 'status'), get('valve', 'status')))
    saved_checks(client, get, '5.00 %', 5.0, 4.0)


def log_errors(err, what):
    bad = [l for l in err.splitlines() if 'ERROR' in l or 'Traceback' in l]
    check(f'server log has no errors ({what})', not bad, '; '.join(bad[:3]))


PORTS = {'fake': (15601, 15701), 'sim': (15602, 15702)}

if __name__ == '__main__':
    kind = 'sim' if '--sim' in sys.argv else 'fake'
    board_port, secop_port = PORTS[kind]
    print(f'-- {kind} board')
    log_errors(with_server(kind, board_port, secop_port, main_checks(kind)), kind)
    if kind == 'sim':
        print('-- simulated board, Network control Off')
        log_errors(with_server(kind, board_port + 10, secop_port + 10, read_only_checks, '--remote-off'),
                   'read only')
        print('-- simulated board, shut down (OFF), then turn_on')
        log_errors(with_server(kind, board_port + 20, secop_port + 20, sim_off_checks, '--off'), 'OFF')
        print('-- simulated board, a power cut without Shut down, then turn_on and use_saved_position')
        log_errors(with_server(kind, board_port + 30, secop_port + 30, sim_power_cut_checks, '--power-cut'),
                   'power cut')
    print('all passed' if not failures else f'{failures} failed')
    sys.exit(1 if failures else 0)
