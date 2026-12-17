"""Linux and macOS support (2026-12-10): the Linux parts of app.py, the launchers and the Mac/Linux build list.

  python -I engine/test_platforms.py

Runs on Windows, Linux and macOS. No PS5, no network, no real port, no real dialog: the Linux code gets made-up answers
(network cards, /proc files, dialog programs), and start.sh runs in a temp folder where every program it can reach is a
stand-in (python3, git, curl, uname, id, sudo), so nothing real is installed, updated or started.
"""
import ast, fnmatch, json, os, re, shutil, socket, stat, subprocess, sys, tempfile, time, types
from collections import namedtuple
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix='gse-platforms-'))
os.environ.pop('GSE_DOCUMENTS', None)
import app

app.DATA = TMP / 'data'                         # never the real data folder
app.DATA.mkdir(parents=True)
app.CLEANUP_SCOPE = lambda proc: False          # the editor's cleanup code may end nothing here
app.G.key = 'test-key'                          # never sent: every helper below is a stand-in
app.G.server = 'http://127.0.0.1:9'

ok = bad = 0
SKIPPED = []
PREFIX = ''                         # which shell a launcher check ran under


def check(c, m, detail=''):
    global ok, bad
    ok += bool(c); bad += not c
    print(('PASS ' if c else 'FAIL ') + PREFIX + m + ('' if c or detail == '' else '  --  ' + str(detail)[:700]), flush=True)
    return bool(c)


def skip(m):
    SKIPPED.append(m); print('SKIP ' + m, flush=True)


def fail_of(fn):
    """(code, detail) of the Fail `fn` raises, or (None, '')."""
    try:
        fn()
    except app.Fail as e:
        return e.code, str(e.detail)
    return None, ''


SRC = (HERE / 'app.py').read_text('utf-8')


def text_of(rel):
    """The text of a file of the tree, or '' when it is missing (its own check then FAILs, the test goes on)."""
    p = ROOT / rel
    return p.read_text('utf-8') if p.is_file() else ''

TREE = ast.parse(SRC)
FUNCS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}

# ================= A. the Linux parts of app.py =================
print('---- A. Linux parts of the engine')
check(app.LINUX == sys.platform.startswith('linux') and app.MAC == (sys.platform == 'darwin'), 'LINUX and MAC say which system this is')

# A1. network cards
Row = namedtuple('Row', 'family address netmask broadcast ptp')
V4 = socket.AF_INET
cards = {'lo': [Row(V4, '127.0.0.1', '255.0.0.0', None, None), Row(socket.AF_INET6, '::1', None, None, None)],
         'enp3s0': [Row(V4, '192.168.1.23', '255.255.255.0', '192.168.1.255', None), Row(-1, 'aa:bb:cc:dd:ee:ff', None, 'ff:ff:ff:ff:ff:ff', None)],
         'wlp2s0': [Row(V4, '10.0.5.7', '255.255.252.0', None, None)],
         'docker0': [Row(V4, '172.17.0.1', '255.255.0.0', '172.17.255.255', None)],
         'tun0': [Row(V4, '10.8.0.2', None, None, '10.8.0.1')],
         'again': [Row(V4, '192.168.1.23', '255.255.255.0', '192.168.1.255', None)]}
got = app.linux_ipv4s(cards)
check(got.count(('192.168.1.23', '192.168.1.255')) == 1, 'cards: an address with its broadcast address, listed once', got)
check(('10.0.5.7', '10.0.7.255') in got, 'cards: no broadcast address given -> worked out from the netmask (/22)', got)
check(('10.8.0.2', '10.8.0.255') in got, 'cards: no netmask either -> the /24 of the address', got)
ip4 = re.compile(r'\d+\.\d+\.\d+\.\d+')
check(len(got) == 5 and all(ip4.fullmatch(a) and ip4.fullmatch(b) for a, b in got), 'cards: IPv4 rows only (no IPv6, no hardware address)', got)
saved = (app.LINUX, app.MAC, app.linux_ipv4s)
try:
    app.LINUX, app.MAC = True, False
    app.linux_ipv4s = lambda: [('192.168.50.9', '192.168.50.255')]
    check(app.local_ipv4s() == [('192.168.50.9', '192.168.50.255')], 'local_ipv4s on Linux: the cards, not the host name (127.0.1.1 on Ubuntu)')

    def boom():
        raise ImportError('no psutil')
    app.linux_ipv4s = boom
    try:
        r = app.local_ipv4s()
    except OSError:                             # a host name that does not resolve: the old way's own error, as before
        r = []
    check(isinstance(r, list) and all(len(x) == 2 for x in r), 'local_ipv4s on Linux: cards not readable -> the old way, no new error', r)
    app.LINUX = False
    asked = []
    app.linux_ipv4s = lambda: asked.append(1) or []
    try:
        app.local_ipv4s()
    except OSError:
        pass
    check(asked == [], 'local_ipv4s on Windows: the Linux code is not asked')
finally:
    app.LINUX, app.MAC, app.linux_ipv4s = saved

# A2. may this user listen on 1004-1006?
def proc_dir(first=None, capeff=None):
    d = Path(tempfile.mkdtemp(dir=TMP))
    if first is not None:
        (d / 'sys' / 'net' / 'ipv4').mkdir(parents=True)
        (d / 'sys' / 'net' / 'ipv4' / 'ip_unprivileged_port_start').write_text('%s\n' % first)
    if capeff is not None:
        (d / 'self').mkdir()
        (d / 'self' / 'status').write_text('Name:\tpython3\nCapInh:\t0000000000000000\nCapPrm:\t%s\nCapEff:\t%s\nCapBnd:\t000001ffffffffff\n' % (capeff, capeff))
    return d


ZERO = '0000000000000000'
if hasattr(os, 'geteuid') and os.geteuid() == 0:
    skip('A2 port permission: this test runs as root, and root may always listen')
else:
    for first, cap, want, name in ((1024, ZERO, False, 'the usual Linux setting (1024), no capability -> not allowed'),
                                   (1024, None, False, '1024 and nothing known about capabilities -> not allowed'),
                                   (1005, ZERO, False, '1005 -> not allowed (1004 is still closed)'),
                                   (1004, ZERO, True, '1004 -> allowed (what start.sh sets)'),
                                   (0, ZERO, True, '0 -> allowed'),
                                   (None, ZERO, True, 'no such setting (unknown) -> the helper decides'),
                                   ('abc', ZERO, True, 'unreadable setting (unknown) -> the helper decides'),
                                   (1024, '0000000000000400', True, '1024 with CAP_NET_BIND_SERVICE -> allowed'),
                                   (1024, '000001ffffffffff', True, '1024 with every capability -> allowed'),
                                   (1024, '0000000000000200', False, '1024 with another capability only -> not allowed')):
        check(app.linux_ports_ok(proc_dir(first, cap)) is want, 'port permission: ' + name)

saved = (app.LINUX, app.linux_ports_ok, app.end_orphans, app.port_holders)
try:
    cleaned = []
    app.end_orphans = lambda: cleaned.append(1) or []
    app.port_holders = lambda: []
    app.LINUX, app.linux_ports_ok = True, lambda: False
    for mod in sorted(app.PORT_HELPERS):
        code, detail = fail_of(lambda: app.clear_ps5_ports(mod))
        check(code == 'port_denied' and 'sudo sysctl -w net.ipv4.ip_unprivileged_port_start=1004' in detail and len(detail) <= 300,
              'Linux, not allowed: %s does not start, port_denied with the command (%d chars)' % (mod, len(detail)), (code, detail))
    check(fail_of(lambda: app.clear_ps5_ports('poc.dt_download'))[0] is None, 'Linux, not allowed: a download still starts (it listens on no PS5 port)')
    app.linux_ports_ok = lambda: True
    check(all(fail_of(lambda: app.clear_ps5_ports(m))[0] is None for m in app.PORT_HELPERS), 'Linux, allowed: pairing and upload start')
    app.LINUX, asked = False, []
    app.linux_ports_ok = lambda: asked.append(1) or False
    check(all(fail_of(lambda: app.clear_ps5_ports(m))[0] is None for m in app.PORT_HELPERS) and asked == [],
          'Windows and macOS: the Linux check is not asked')
finally:
    app.LINUX, app.linux_ports_ok, app.end_orphans, app.port_holders = saved

# A3. a refused port in the helper's own words
yes = ['Pairing stopped (PermissionError): [Errno 13] Permission denied', '[ddp] UDP 1006 is in use: [Errno 13] Permission denied',
       'PermissionError: [Errno 13] Permission denied', 'PermissionError: [Errno 13] Keine Berechtigung',
       '[dt] [ddp] UDP 1006 is in use: [Errno 13] Permission denied']       # the helper's prompt on the same line
no = ["PermissionError: [Errno 13] Permission denied: '/home/u/GTA6SaveEditor/logs/dt-source.log'",
      "Pairing stopped (PermissionError): [Errno 13] Permission denied: '/home/u/.config/garlic-transfer/pairing.bin'",
      '[cmd] session ended: [Errno 13] Permission denied', '[ddp] advertise: [Errno 13] Permission denied',
      '[dt] [cmd] session ended: PermissionError: [Errno 13] Permission denied', '[tcp] PermissionError: [Errno 13] Permission denied',
      'OSError: [Errno 98] Address already in use', '[ddp] UDP 1006 is in use: [Errno 98] Address already in use',
      'OSError: [WinError 10048] Only one usage of each socket address', '']
check(all(app.PORT_DENIED.search(x) for x in yes) and not any(app.PORT_DENIED.search(x) for x in no),
      'PORT_DENIED: a refused bind in the helpers\' own words; not a file that may not be written, a port in use, or any other line')
check(not any(app.PORT_BUSY.search(x) for x in yes), 'PORT_BUSY (port_in_use) does not take a refused bind')


class FakeHelper:
    def __init__(self, lines):
        self.stdout, self.pid, self.returncode = iter([x + '\n' for x in lines]), 0, 1

    def wait(self, *a):
        return 1

    def poll(self):
        return 1


LAST = {}                           # what the upload helper was last started with


def upload_code(lines, linux, spawn=None):
    """The upload's output loop (_send_upload, through job_upload) over `lines` from a stand-in helper (or over the output
    of the helper `spawn` starts): the error code."""
    base = TMP / 'sessions'
    sess = base / ('s%d' % (len(list(base.glob('*'))) if base.exists() else 0))
    (sess / 'lib').mkdir(parents=True)
    saved = (app.spawn, app.run_tool, app.relay, app.LINUX, app.AXO_TOKEN)
    app.spawn = spawn or (lambda args, env=None, stdin_text=None: (LAST.update(args=list(args), env=dict(env or {})), FakeHelper(lines))[1])
    app.run_tool = lambda *a, **k: ''
    app.relay = lambda: types.SimpleNamespace(port=9)
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5 test', 'hostId': 'aabbccddeeff', 'firmware': '00000000'}, paired=True,
                     session=str(sess), user={'id': 'u1', 'name': 'Player'}, entryId=1, title='PPSA01547', readyToUpload=True,
                     slots=[{'file': 'sdimg_SAVEDATASARC0001', 'modified': False, 'items': [], 'changes': []}])
    app.LINUX, app.AXO_TOKEN = linux, ''
    try:
        return fail_of(app.job_upload)
    finally:
        app.spawn, app.run_tool, app.relay, app.LINUX, app.AXO_TOKEN = saved


def pair_code(msg, linux, spawn=None):
    saved = (app.spawn, app.relay, app.LINUX)
    lines = [json.dumps({'type': 'status', 'message': 'Pairing listener ready.'}), json.dumps({'type': 'error', 'message': msg})]
    app.spawn = spawn or (lambda args, env=None, stdin_text=None: FakeHelper(lines))
    app.relay = lambda: types.SimpleNamespace(port=9)
    app.STATE.update(console={'host': '127.0.0.2', 'name': 'PS5 test', 'hostId': 'aabbccddeeff', 'firmware': '00000000'})
    app.LINUX = linux
    try:
        return fail_of(app.job_pair)
    finally:
        app.spawn, app.relay, app.LINUX = saved


denied_tb = ['Traceback (most recent call last):', '  File "dt_source.py", line 749, in open_data_listener', 'PermissionError: [Errno 13] Permission denied']
denied_udp = ['[ddp] UDP 1006 is in use: [Errno 13] Permission denied']
for name, lines in (('TCP bind refused', denied_tb), ('UDP bind refused', denied_udp)):
    code, detail = upload_code(lines, True)
    check(code == 'port_denied' and 'ip_unprivileged_port_start=1004' in detail, 'upload on Linux: %s -> port_denied with the command' % name, (code, detail))
    code, detail = upload_code(lines, False)
    check(code == 'upload_failed', 'upload on Windows/macOS: the same lines -> upload_failed, as before', (code, detail))
code, detail = upload_code(['[tcp] connection from 127.0.0.1:50000'] + denied_tb, True)
check(code == 'upload_failed', 'upload on Linux: the same line after the PS5 has connected is not a refused port (the ports were open) -> upload_failed', (code, detail))
for linux in (True, False):
    code, _ = upload_code(['OSError: [WinError 10048] Only one usage of each socket address'], linux)
    code2, _ = upload_code(['OSError: [Errno 98] Address already in use'], linux)
    check(code == code2 == 'port_in_use', 'upload (%s): a port in use is still port_in_use' % ('Linux' if linux else 'Windows/macOS'), (code, code2))
# the upload helper is told the PS5's address (it then calls the PS5 itself) on macOS, and anywhere with GSE_ADVERTISE=1
saved_mac, saved_adv = app.MAC, os.environ.pop('GSE_ADVERTISE', None)
try:
    app.MAC = False
    upload_code(['x'], True)
    check(LAST['args'] == ['poc.dt_source'] and LAST['env'].get('DT_PORT') == '1004' and 'DT_CONSOLE_IP' not in LAST['env'],
          'upload on Linux and Windows: the helper waits for the PS5 to search, as before', LAST)
    os.environ['GSE_ADVERTISE'] = '1'
    upload_code(['x'], True)
    check(LAST['env'].get('DT_CONSOLE_IP') == '127.0.0.1', 'GSE_ADVERTISE=1: the helper calls the PS5 itself, the Mac way', LAST['env'].get('DT_CONSOLE_IP'))
    os.environ['GSE_ADVERTISE'] = '0'
    upload_code(['x'], True)
    check('DT_CONSOLE_IP' not in LAST['env'], 'GSE_ADVERTISE=0: off')
    os.environ.pop('GSE_ADVERTISE')
    app.MAC = True
    upload_code(['x'], False)
    check(LAST['env'].get('DT_CONSOLE_IP') == '127.0.0.1', 'upload on macOS: the helper calls the PS5 itself, as before', LAST['env'].get('DT_CONSOLE_IP'))
finally:
    app.MAC = saved_mac
    os.environ.pop('GSE_ADVERTISE', None)
    if saved_adv is not None:
        os.environ['GSE_ADVERTISE'] = saved_adv
perm = 'Pairing stopped (PermissionError): [Errno 13] Permission denied'
code, detail = pair_code(perm, True)
check(code == 'port_denied' and 'ip_unprivileged_port_start=1004' in detail, 'pairing on Linux: a refused port -> port_denied with the command', (code, detail))
check(pair_code(perm, False)[0] == 'pair_failed', 'pairing on Windows/macOS: the same message -> pair_failed, as before')
check(all(pair_code('Pairing stopped (OSError): [WinError 10048] Only one usage of each socket address', x)[0] == 'port_in_use' for x in (True, False)),
      'pairing: a port in use is still port_in_use')
check(pair_code('Pairing stopped (TimeoutError): pairing timed out before the PS5 request arrived', True)[0] == 'pair_failed',
      'pairing on Linux: any other error -> pair_failed')

# A3b. the same with the REAL helpers (poc.dt_pair, poc.dt_source through engine/main.py --mod, as the editor starts them),
# on a system that refuses the port: socket.bind answers errno 13, as Linux does below ip_unprivileged_port_start. No PS5
# port is opened: the bind is refused before it happens, and in "udp" a TCP listener gets a loopback port the system picks.
REFUSE = r'''
import runpy, socket, sys
mode, engine = sys.argv[1], sys.argv[2]
real_bind = socket.socket.bind
def bind(self, address):
    if mode == 'all' or self.type == socket.SOCK_DGRAM:
        raise PermissionError(13, 'Permission denied')
    return real_bind(self, ('127.0.0.1', 0))
socket.socket.bind = bind
sys.argv = [engine + '/main.py', '--mod'] + sys.argv[3:]
runpy.run_path(engine + '/main.py', run_name='__main__')
'''
HELPERS = []


def refusing(mode):
    def spawn(args, env=None, stdin_text=None):
        p = subprocess.Popen([sys.executable, '-I', '-c', REFUSE, mode, str(HERE)] + list(args), cwd=str(app.DATA), env=app.vendor_env(env),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
        HELPERS.append(p)
        if stdin_text is not None:
            p.stdin.write(stdin_text); p.stdin.flush()
        return p
    return spawn


try:
    for mode, what in (('all', 'TCP 1005'), ('udp', 'UDP 1006')):
        code, detail = upload_code([], True, refusing(mode))
        check(code == 'port_denied' and 'ip_unprivileged_port_start=1004' in detail,
              'the real upload helper, %s refused, on Linux -> port_denied with the command' % what, (code, detail))
        check(upload_code([], False, refusing(mode))[0] == 'upload_failed', 'the real upload helper, %s refused, on Windows/macOS -> upload_failed, as before' % what)
    code, detail = pair_code('', True, refusing('all'))
    check(code == 'port_denied' and 'ip_unprivileged_port_start=1004' in detail, 'the real pairing helper, port refused, on Linux -> port_denied with the command', (code, detail))
    code, detail = pair_code('', False, refusing('all'))
    check(code == 'pair_failed' and 'PermissionError' in detail, 'the real pairing helper, port refused, on Windows/macOS -> pair_failed with its message, as before', (code, detail))
finally:
    for p in HELPERS:                   # only helpers this test started; each has ended by itself unless a check failed
        if p.poll() is None:
            p.kill()
        p.wait()
        p.stdout.close(); p.stdin.close()

# A3c. On a real Linux only: the upload helper exactly as the editor starts it, on ports this system truly refuses
# (1001-1003, below the 1004 that start.sh sets; the helper stops at its first bind and opens nothing).
def port_refused(port):
    s = socket.socket()
    try:
        s.bind(('127.0.0.1', port))
    except PermissionError:
        return True
    except OSError:
        return False
    finally:
        s.close()
    return False


def low_ports(args, env=None, stdin_text=None):
    p = subprocess.Popen(app.py_cmd(*args), cwd=str(app.DATA), env=dict(app.vendor_env(env), DT_PORT='1001', DT_DATA_PORT='1002', DT_DISCOVERY_PORT='1003'),
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
    HELPERS.append(p)
    return p


if not sys.platform.startswith('linux'):
    skip('A3c the upload helper on a port Linux really refuses: this is not Linux')
elif not all(port_refused(n) for n in (1001, 1002, 1003)):
    skip('A3c the upload helper on a port Linux really refuses: ports 1001-1003 are allowed here (root, or the setting is below 1002)')
else:
    del HELPERS[:]
    try:
        code, detail = upload_code([], True, low_ports)
        check(code == 'port_denied' and 'ip_unprivileged_port_start=1004' in detail,
              'Linux, a port the system really refuses: the upload helper ends, the editor says port_denied with the command', (code, detail))
    finally:
        for p in HELPERS:
            if p.poll() is None:
                p.kill()
            p.wait()
            p.stdout.close(); p.stdin.close()

# A4. the folder dialog
def runner(log, answers):
    def run(cmd, **kw):
        name = Path(cmd[0]).name
        log.append([name] + list(cmd[1:]))
        a = answers[name]
        if isinstance(a, Exception):
            raise a
        return types.SimpleNamespace(returncode=a[0], stdout=a[1], stderr=a[2] if len(a) > 2 else '')
    return run


def which_of(*have):
    return lambda n: '/usr/bin/' + n if n in have else None


desk = os.environ.pop('XDG_CURRENT_DESKTOP', None)
try:
    log = []
    r = app.linux_pick_folder(which_of('zenity'), runner(log, {'zenity': (0, '/home/u/My Saves\n')}))
    check(r == '/home/u/My Saves' and log[0][0] == 'zenity' and '--file-selection' in log[0] and '--directory' in log[0],
          'folder dialog: zenity, the chosen folder (spaces kept)', (r, log))
    check(app.linux_pick_folder(which_of('zenity'), runner([], {'zenity': (1, '')})) == '', 'folder dialog: closed without a choice -> nothing')
    log = []
    r = app.linux_pick_folder(which_of('kdialog'), runner(log, {'kdialog': (0, '/home/u/x\n')}))
    check(r == '/home/u/x' and log[0][0] == 'kdialog' and '--getexistingdirectory' in log[0], 'folder dialog: kdialog when zenity is not there', (r, log))
    both = {'zenity': (0, '/z\n'), 'kdialog': (0, '/k\n')}
    check(app.linux_pick_folder(which_of('zenity', 'kdialog'), runner([], both)) == '/z', 'folder dialog: both there -> zenity first')
    os.environ['XDG_CURRENT_DESKTOP'] = 'KDE'
    check(app.linux_pick_folder(which_of('zenity', 'kdialog'), runner([], both)) == '/k', 'folder dialog: both there on KDE -> kdialog first')
    os.environ.pop('XDG_CURRENT_DESKTOP')
    log = []
    r = app.linux_pick_folder(which_of('zenity', 'kdialog'), runner(log, {'zenity': OSError('gone'), 'kdialog': (0, '/k\n')}))
    check(r == '/k' and [x[0] for x in log] == ['zenity', 'kdialog'], 'folder dialog: zenity cannot start -> kdialog')
    late = subprocess.TimeoutExpired(['zenity'], 600)
    log = []
    r = app.linux_pick_folder(which_of('zenity', 'kdialog'), runner(log, {'zenity': late, 'kdialog': (0, '/k\n')}))
    check(r == '' and [x[0] for x in log] == ['zenity'], 'folder dialog: left open for ten minutes -> nothing chosen, and no second dialog', (r, log))
    check(fail_of(lambda: app.linux_pick_folder(which_of('zenity'), runner([], {'zenity': late}))) == (None, ''),
          'folder dialog: the same with zenity alone -> nothing chosen (not "install a dialog")')
    code, detail = fail_of(lambda: app.linux_pick_folder(which_of(), runner([], {})))
    check(code == 'no_folder_dialog' and detail == app.LINUX_NO_DIALOG and 'zenity' in detail, 'folder dialog: none installed -> no_folder_dialog, says what to do', (code, detail))
    # a dialog that cannot open (the editor was started outside the desktop session) ends with 1 too, like a closed one
    no_screen = (1, '', 'Unable to init server: Could not connect: Connection refused\n\n(zenity:4242): Gtk-WARNING **: 12:00:00.000: cannot open display: \n')
    log = []
    r = app.linux_pick_folder(which_of('zenity', 'kdialog'), runner(log, {'zenity': no_screen, 'kdialog': (0, '/k\n')}))
    check(r == '/k' and [x[0] for x in log] == ['zenity', 'kdialog'], 'folder dialog: zenity has no screen to open on -> not "closed": kdialog is tried', (r, log))
    code, detail = fail_of(lambda: app.linux_pick_folder(which_of('zenity'), runner([], {'zenity': no_screen})))
    check(code == 'no_folder_dialog' and 'type the folder' in detail, 'folder dialog: zenity alone and no screen -> the page is told to use the path box', (code, detail))
    for words in ('Failed to open display', 'qt.qpa.xcb: could not connect to display :0'):
        code, detail = fail_of(lambda: app.linux_pick_folder(which_of('zenity'), runner([], {'zenity': (1, '', words)})))
        check(code == 'no_folder_dialog', 'folder dialog: "%s" -> not "closed"' % words, (code, detail))
    code, detail = fail_of(lambda: app.linux_pick_folder(which_of('kdialog'), runner([], {'kdialog': (-6, '', '')})))
    check(code == 'no_folder_dialog', 'folder dialog: the dialog program crashed (ended by a signal) -> not "closed"', (code, detail))
    noisy = (1, '', 'Gtk-Message: 12:00:00.000: GtkDialog mapped without a transient parent. This is discouraged.\n')
    check(app.linux_pick_folder(which_of('zenity'), runner([], {'zenity': noisy})) == '', 'folder dialog: closed, with a harmless warning on the side -> nothing')
finally:
    if desk is not None:
        os.environ['XDG_CURRENT_DESKTOP'] = desk
body = FUNCS['pick_folder'].body
first_linux = next((i for i, n in enumerate(body) if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == 'LINUX'), None)
first_ctypes = next((i for i, n in enumerate(body) if isinstance(n, (ast.Import, ast.ImportFrom)) and 'ctypes' in ast.dump(n)), None)
if check(first_linux is not None and first_ctypes is not None and first_linux < first_ctypes, 'pick_folder: the Linux answer comes before the Windows dialog code'):
    saved = (app.LINUX, app.MAC, app.linux_pick_folder)
    try:
        app.LINUX, app.MAC, app.linux_pick_folder = True, False, lambda: '/picked'
        check(app.pick_folder() == '/picked', 'pick_folder on Linux: the Linux dialog, never the Windows one (ctypes.windll is not there)')
    finally:
        app.LINUX, app.MAC, app.linux_pick_folder = saved

# A5. the Documents folder
docs = TMP / 'Dokumente'
docs.mkdir()
answer = lambda rc, text: (lambda cmd, **kw: types.SimpleNamespace(returncode=rc, stdout=text, stderr=''))
check(app.linux_documents(answer(0, str(docs) + '\n')) == docs, 'Documents on Linux: the folder xdg-user-dir names ("Dokumente")')
check(app.linux_documents(answer(0, str(Path.home()) + '\n')) is None, 'Documents on Linux: not set up (it answers the home folder) -> ~/Documents as before')
check(app.linux_documents(answer(0, str(TMP / 'nowhere') + '\n')) is None and app.linux_documents(answer(1, '')) is None
      and app.linux_documents(answer(0, 'Documents\n')) is None, 'Documents on Linux: a missing folder, an error or a relative answer -> ~/Documents')


def no_tool(cmd, **kw):
    raise FileNotFoundError('xdg-user-dir')


def slow_tool(cmd, **kw):
    raise subprocess.TimeoutExpired(cmd, 5)


check(app.linux_documents(no_tool) is None and app.linux_documents(slow_tool) is None, 'Documents on Linux: no xdg-user-dir, or no answer in time -> ~/Documents')
check('linux_documents' in ast.dump(FUNCS['documents_dir']), 'documents_dir asks linux_documents')
if os.name == 'nt':
    skip('A5 documents_dir() itself on Linux: on Windows it answers from the registry first')
else:
    saved = (app.LINUX, app.linux_documents)
    try:
        app.LINUX, app.linux_documents = True, lambda: docs
        check(app.documents_dir() == docs, 'documents_dir on Linux: the desktop\'s Documents folder')
        os.environ['GSE_DOCUMENTS'] = str(TMP)
        check(app.documents_dir() == TMP, 'documents_dir: GSE_DOCUMENTS still wins')
    finally:
        os.environ.pop('GSE_DOCUMENTS', None)
        app.LINUX, app.linux_documents = saved

# A6. GarlicTransfer's own folder (an older pairing is taken over from there)
def sets_gt_dir(n):
    return isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'GT_DIR'


# the Windows and macOS line, and below it the Linux folder (its own statement: "if LINUX: GT_DIR = ...")
gt_nodes = [n for n in TREE.body if sets_gt_dir(n) or (isinstance(n, ast.If) and any(sets_gt_dir(s) for s in n.body))]
gt_src = '\n'.join(ast.get_source_segment(SRC, n) for n in gt_nodes)
check(len(gt_nodes) == 2 and sets_gt_dir(gt_nodes[0]) and isinstance(gt_nodes[1], ast.If) and ast.get_source_segment(SRC, gt_nodes[1].test) == 'LINUX'
      and not gt_nodes[1].orelse, 'GT_DIR: one line for Windows and macOS, then the Linux folder under "if LINUX:"', gt_src)


def gt_dir(mac, linux, env):
    g = {'MAC': mac, 'LINUX': linux, 'Path': Path, 'os': types.SimpleNamespace(environ=env, path=os.path)}
    exec(gt_src, g)
    return g['GT_DIR']


check(gt_dir(False, True, {}) == Path.home() / '.config' / 'garlic-transfer' and gt_dir(False, True, {}).is_absolute(),
      'GT_DIR on Linux: ~/.config/garlic-transfer (it was a folder beside the editor before)')
check(gt_dir(False, True, {'XDG_CONFIG_HOME': str(TMP / 'cfg')}) == TMP / 'cfg' / 'garlic-transfer', 'GT_DIR on Linux: XDG_CONFIG_HOME when set')
check(gt_dir(False, True, {'XDG_CONFIG_HOME': 'cfg'}) == Path.home() / '.config' / 'garlic-transfer',
      'GT_DIR on Linux: a relative XDG_CONFIG_HOME counts as unset (XDG: not valid), so nothing lands beside the editor')
check(gt_dir(True, False, {}) == Path.home() / 'Library' / 'Application Support' / 'garlic-transfer', 'GT_DIR on macOS: as before')
check(gt_dir(False, False, {'APPDATA': str(TMP / 'Roaming')}) == TMP / 'Roaming' / 'garlic-transfer', 'GT_DIR on Windows: as before')
if os.name == 'nt':
    check(app.GT_DIR == Path(os.environ.get('APPDATA', '')) / 'garlic-transfer', 'GT_DIR on this PC: %APPDATA%\\garlic-transfer, unchanged')

# A7. a pasted file:// address (a folder dragged into the box from the file manager)
for url, windows, want in (('file:///home/u/My%20Saves', False, '/home/u/My Saves'), ('file:///Users/u/GTA%20VI/', False, '/Users/u/GTA VI/'),
                           ('file://localhost/home/u/x', False, '/home/u/x'), ('file:///C:/Users/u/My%20Saves', True, 'C:/Users/u/My Saves'),
                           ('file://nas/share/x', True, '//nas/share/x'), ('file:////nas/share/x', True, '//nas/share/x'),
                           ('file:///C:/100%/x', True, 'C:/100%/x'),
                           # a share as Firefox writes it, and "localhost" as the name of this computer
                           ('file://///nas/share/x', True, '//nas/share/x'), ('file://localhost/C:/Users/u/x', True, 'C:/Users/u/x'),
                           ('file://LOCALHOST/C:/x', True, 'C:/x'), ('file:///', True, ''), ('file://LocalHost/home/u/x', False, '/home/u/x'),
                           ('file:///', False, '/'),
                           # Mac and Linux: an address that names another computer is no path on this one, so it is not made into one
                           ('file://nas/share/x', False, 'file://nas/share/x'), ('file://', False, 'file://')):
    got = app._file_url_path(url, windows)
    check(got == want, 'a file:// address, %s: %s -> %s' % ('Windows' if windows else 'Mac and Linux', url, want), got)
there = TMP / 'My Saves'
there.mkdir()
uri = there.as_uri()                    # file:///C:/.../My%20Saves on Windows, file:///tmp/.../My%20Saves on Linux
check('%20' in uri and app._clean_path(uri) == there and app._clean_path('FILE' + uri[4:]) == there,
      'a file:// address of a real folder on this system (a space in its name) leads to that folder', (uri, app._clean_path(uri)))
check(app._clean_path('"%s"' % there) == there and app._clean_path('  ') is None and app._clean_path(str(there)) == there,
      'a plain path, quoted or not, and an empty box: as before')
if os.name == 'nt':
    check(app._clean_path('file:///') is None and app._clean_path('file://///nas/share/x') == Path('//nas/share/x')
          and app._clean_path('file://nas/share/x') == Path('//nas/share/x'),
          'Windows: file:/// alone is an empty box, and a network share is found in both ways of writing it, as before this change',
          (app._clean_path('file:///'), app._clean_path('file://///nas/share/x')))

# A8. Mac and Linux: the data folder (key, pairing, saves) is for this user only
calls = []


def os_like(owner=1000, mode=0o40755, refuse=False):
    def chmod(path, m):
        if refuse:
            raise PermissionError(1, 'Operation not permitted')
        calls.append((Path(path).name, oct(m)))
    return types.SimpleNamespace(name='posix', stat=lambda path: types.SimpleNamespace(st_uid=owner, st_mode=mode), getuid=lambda: 1000, chmod=chmod)


real_os = app.os
try:
    for name, fake, mode, want in (('a folder others can read -> closed to them (0700)', os_like(), 0o700, [('d', '0o700')]),
                                   ('a folder that is private already -> left alone', os_like(mode=0o40700), 0o700, []),
                                   ('a folder of another user -> left alone', os_like(owner=0), 0o700, []),
                                   ('the key file others can read -> closed to them (0600)', os_like(mode=0o100644), 0o600, [('d', '0o600')]),
                                   ('a disk without such rights (the change is refused) -> no error', os_like(refuse=True), 0o700, [])):
        del calls[:]
        app.os = fake
        try:
            app.keep_private('d', mode)
            raised = None
        except Exception as e:
            raised = e
        finally:
            app.os = real_os
        check(calls == want and raised is None, 'keep_private, Mac and Linux: ' + name, (calls, raised))
finally:
    app.os = real_os
del calls[:]
kp_asked = []
app.os = types.SimpleNamespace(name='nt', stat=lambda path: kp_asked.append('stat') or types.SimpleNamespace(st_uid=1000, st_mode=0o40777),
                               getuid=lambda: kp_asked.append('getuid') or 1000, chmod=lambda path, m: calls.append((Path(path).name, oct(m))))
try:
    app.keep_private('d', 0o700)
    raised = None
except Exception as e:
    raised = e
finally:
    app.os = real_os
check(calls == [] and kp_asked == [] and raised is None,
      'keep_private on Windows (a made-up one, with a folder open to all): it looks at nothing and changes nothing', (calls, kp_asked, raised))
if os.name == 'nt':
    app.keep_private(TMP / 'nothing-here', 0o600)
    skip('A8 the rights of real files (0700 / 0600): Windows has no such rights; this part runs on Linux and macOS')
else:
    d_priv = TMP / 'private'
    d_priv.mkdir()
    (d_priv / 'config.json').write_text('{}')
    os.chmod(d_priv, 0o755)
    os.chmod(d_priv / 'config.json', 0o644)
    app.keep_private(d_priv, 0o700)
    app.keep_private(d_priv / 'config.json', 0o600)
    app.keep_private(d_priv / 'missing', 0o600)
    check(stat.S_IMODE(d_priv.stat().st_mode) == 0o700 and stat.S_IMODE((d_priv / 'config.json').stat().st_mode) == 0o600,
          'keep_private on real files: the folder is 0700 and the key file 0600', (oct(d_priv.stat().st_mode), oct((d_priv / 'config.json').stat().st_mode)))
# a new GarlicSaves key (2026-12-12, main's _write_config: a new file, then it takes config.json's place): the data folder
# is closed first; on Mac and Linux the new file is 0600 before the key goes in, so config.json is never readable by others
class OpenNoted:
    """The os module under another name, and os.open notes the file, its mode, its flags and whether it had anything in it."""
    def __init__(self, name, opened):
        self.name, self.opened = name, opened

    def __getattr__(self, attr):
        return getattr(os, attr)

    def open(self, path, flags, mode=0o777, *a, **kw):
        p = Path(path)
        self.opened.append((p.name, oct(mode), bool(flags & os.O_CREAT) and bool(flags & os.O_TRUNC), p.is_file() and p.stat().st_size > 0))
        return os.open(path, flags, mode, *a, **kw)


saved = (app.keep_private, app.G.key, dict(app.CFG), dict(app.LOGIN), app.KEY_BAD.get('job'), app.os)
try:
    for name in ('posix', 'nt'):
        seen, opened = [], []
        (app.DATA / 'config.json').unlink(missing_ok=True)
        (app.DATA / 'config.json.new').write_text('{"left": "by a power cut"}', 'utf-8')
        app.keep_private = lambda path, mode: seen.append((Path(path).name, oct(mode), (app.DATA / 'config.json').is_file()))
        app.os = OpenNoted(name, opened)
        try:
            app._save_key({'worker_key': 'k' * 24})
        finally:
            app.os = saved[5]
        stored = json.loads((app.DATA / 'config.json').read_text('utf-8')).get('workerKey')
        left = (app.DATA / 'config.json.new').exists()
        if name == 'posix':
            check(seen == [(app.DATA.name, '0o700', False)] and opened == [('config.json.new', '0o600', True, False)] and stored == 'k' * 24 and not left,
                  'Mac and Linux, a new GarlicSaves key: the data folder is closed first, the new file is made 0600 and empty before the '
                  'key goes in (an old one left by a power cut is removed first), then it becomes config.json', (seen, opened, stored, left))
            if os.name != 'nt':
                check(stat.S_IMODE((app.DATA / 'config.json').stat().st_mode) == 0o600, 'Mac and Linux, real files: config.json is 0600',
                      oct((app.DATA / 'config.json').stat().st_mode))
            else:
                skip('A8 config.json is really 0600: only on Mac and Linux')
        else:
            check(seen == [(app.DATA.name, '0o700', False)] and opened == [] and stored == 'k' * 24 and not left,
                  'Windows, a new GarlicSaves key: written exactly as before (keep_private does nothing there)', (seen, opened, stored, left))
finally:
    app.keep_private, app.os = saved[0], saved[5]
    app.G.key = saved[1]
    app.CFG.clear(); app.CFG.update(saved[2])
    app.LOGIN.clear(); app.LOGIN.update(saved[3])
    app.KEY_BAD['job'] = saved[4]
    (app.DATA / 'config.json').unlink(missing_ok=True)
    (app.DATA / 'config.json.new').unlink(missing_ok=True)
main_src = ast.get_source_segment(SRC, FUNCS['main'])
check(0 < main_src.find('DATA.mkdir(') < main_src.find('keep_private(DATA, 0o700)') < main_src.find("keep_private(DATA / 'config.json', 0o600)") < main_src.find('srv = '),
      'every start closes the data folder and the key file to other users before the page server starts')

# A9. Mac and Linux: the GarlicSaves key, a job's token and the login's code are not on curl's command line
# (every user of the computer can read the command line of a running program)
class OsNamed:
    """The os module under another name ('posix' or 'nt'): app.py then takes the Mac and Linux path, or the Windows one."""
    def __init__(self, name):
        self.name = name

    def __getattr__(self, attr):
        return getattr(os, attr)


RAN, ANSWER = [], [b'{"ok": true}\n200']


class Noted:
    """The subprocess module, but run() only notes the command line and what it was given, and starts nothing."""
    def __getattr__(self, attr):
        return getattr(subprocess, attr)

    @staticmethod
    def run(cmd, **kw):
        RAN.append((list(cmd), dict(kw)))
        return types.SimpleNamespace(returncode=0, stdout=ANSWER[0], stderr=b'')


class Watched:
    """The subprocess module, run() is the real one: it only notes the command line first."""
    def __getattr__(self, attr):
        return getattr(subprocess, attr)

    @staticmethod
    def run(cmd, **kw):
        RAN.append((list(cmd), dict(kw)))
        return subprocess.run(cmd, **kw)


def on_system(name, fn, runs=Noted):
    """fn() with app.py believing that it runs on `name`; -> (what fn gave back, the last command line, what run() got)."""
    del RAN[:]
    saved = (app.os, app.subprocess)
    app.os, app.subprocess = OsNamed(name), runs()
    try:
        back = fn()
    finally:
        app.os, app.subprocess = saved
    return (back,) + (RAN[-1] if RAN else ([], {}))


KEY, TOKEN = 'KEY-' + 'k' * 20, 'TOKEN-' + 't' * 12
line = ['curl', '-sS', '-m', '20', '-H', 'X-Worker-Key: ' + KEY, '-H', 'X-Job-Token: ' + TOKEN, '-H', 'Accept: application/json', 'http://127.0.0.1:9/api']
given = dict(capture_output=True, timeout=30)
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(line), **given))
check(cmd == ['curl', '-sS', '-m', '20', '-H', '@-', '-H', 'Accept: application/json', 'http://127.0.0.1:9/api']
      and kw == dict(given, input=('X-Worker-Key: %s\nX-Job-Token: %s\n' % (KEY, TOKEN)).encode()),
      'Mac and Linux: the key and the job token leave curl\'s command line and go to curl through its input (-H @-); the rest stays as it was', (cmd, kw))
plain = ['curl', '-sS', '-H', 'Accept: application/json', 'http://127.0.0.1:9/']
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(plain), **given))
check(cmd == plain and kw == given, 'Mac and Linux: a curl call without a secret header is not changed', (cmd, kw))
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(line), input=b'body', **given))
check(cmd == line and kw == dict(given, input=b'body'), 'Mac and Linux: a call that already uses curl\'s input is left alone (no engine call does)', (cmd, kw))
check('input=' not in (HERE / 'garlic.py').read_text('utf-8') and 'stdin=' not in (HERE / 'garlic.py').read_text('utf-8'),
      'garlic.py gives curl no input of its own, so the headers can always go there')
broken = ['curl', '-H', 'X-Worker-Key: a\nX-Evil: 1', 'http://127.0.0.1:9/']
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(broken), **given))
check(cmd == broken and kw == given, 'Mac and Linux: a header with a line break in it is never split into two headers', (cmd, kw))
_, cmd, kw = on_system('nt', lambda: app.curl_run(list(line), **given))
check(cmd == line and kw == given, 'Windows: curl\'s command line and what it is given stay exactly as they were', (cmd, kw))

# a proxy address with a user name and a password in it (config.json "proxy", or the system's own setting)
PROXY = 'http://anna:PROXY-SECRET@127.0.0.1:9'
via = ['curl', '-sS', '-x', PROXY, '-H', 'X-Worker-Key: ' + KEY, 'http://127.0.0.1:9/api']
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(via), **given))
env = kw.get('env') or {}
check(cmd == ['curl', '-sS', '-H', '@-', 'http://127.0.0.1:9/api'] and len(app.PROXY_ENV) == 5 and all(env.get(k) == PROXY for k in app.PROXY_ENV)
      and kw.get('input') == ('X-Worker-Key: %s\n' % KEY).encode()
      and {k: v for k, v in env.items() if k not in app.PROXY_ENV} == {k: v for k, v in os.environ.items() if k not in app.PROXY_ENV},
      'Mac and Linux: a proxy address with a password leaves curl\'s command line too: curl gets it in its environment, and the rest of '
      'the environment is as it was', (cmd, sorted(k for k in env if 'proxy' in k.lower()), kw.get('input')))
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(via), env={'ONLY': 'this'}, **given))
check('-x' not in cmd and kw.get('env') == dict({'ONLY': 'this'}, **dict.fromkeys(app.PROXY_ENV, PROXY)),
      'Mac and Linux: an environment the caller gives is kept, with the proxy added', (cmd, kw.get('env')))
two = ['curl', '-x', PROXY, '-x', 'http://127.0.0.1:8', 'http://127.0.0.1:9/']
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(two), **given))
check(cmd == ['curl', 'http://127.0.0.1:9/'] and all((kw.get('env') or {}).get(k) == 'http://127.0.0.1:8' for k in app.PROXY_ENV),
      'Mac and Linux: of two proxies the last one counts, as for curl itself, and neither stays on the command line', (cmd, kw.get('env', {}).get('all_proxy')))
open_proxy = ['curl', '-sS', '-x', 'http://127.0.0.1:9', 'http://127.0.0.1:9/']
_, cmd, kw = on_system('posix', lambda: app.curl_run(list(open_proxy), **given))
check(cmd == open_proxy and kw == given, 'Mac and Linux: a proxy address without a password is not secret and stays where it was', (cmd, kw))
_, cmd, kw = on_system('nt', lambda: app.curl_run(list(via), **given))
check(cmd == via and kw == given, 'Windows: a proxy address with a password stays exactly where it was', (cmd, kw))
saved_proxy = app.G.proxy
try:
    app.G.proxy = PROXY
    for name, hidden in (('posix', True), ('nt', False)):
        back, cmd, kw = on_system(name, lambda: app._garlic_post('/api/v1/device/code', {'client': 'x'}))
        if hidden:
            check(back == (200, {'ok': True}) and not any('PROXY-SECRET' in str(a) for a in cmd) and '-x' not in cmd
                  and (kw.get('env') or {}).get('https_proxy') == PROXY, 'Mac and Linux: the login request keeps the proxy\'s password off the command line too', (cmd, kw.get('env', {}).get('https_proxy')))
        else:
            check(back == (200, {'ok': True}) and cmd[cmd.index('-x') + 1] == PROXY and 'env' not in kw, 'Windows: the login request names the proxy as before', (cmd, sorted(kw)))
finally:
    app.G.proxy = saved_proxy

runs = app.GarlicRuns()
check(runs.run is app.curl_run and runs.TimeoutExpired is subprocess.TimeoutExpired and runs.SubprocessError is subprocess.SubprocessError
      and runs.CompletedProcess is subprocess.CompletedProcess, 'GarlicRuns: run() is curl_run, everything else is subprocess itself')
if os.name == 'nt':
    check(app.garlic.subprocess is subprocess, 'Windows: garlic.py keeps the real subprocess module (nothing is changed there)')
else:
    check(isinstance(app.garlic.subprocess, app.GarlicRuns), 'Mac and Linux: garlic.py starts curl through curl_run')

# the login: the device code is in the body of the request
for name, hidden in (('posix', True), ('nt', False)):
    back, cmd, kw = on_system(name, lambda: app._garlic_post('/api/v1/device/token', {'device_code': 'DEVICE-CODE-1'}))
    at = cmd.index('--data-binary') + 1 if '--data-binary' in cmd else 0
    if hidden:
        check(back == (200, {'ok': True}) and cmd[at] == '@-' and not any('DEVICE-CODE-1' in str(a) for a in cmd)
              and json.loads(kw.get('input', b'{}')) == {'device_code': 'DEVICE-CODE-1'},
              'Mac and Linux: the login\'s device code goes to curl through its input, not on its command line', (back, cmd, kw))
    else:
        check(back == (200, {'ok': True}) and json.loads(cmd[at]) == {'device_code': 'DEVICE-CODE-1'} and 'input' not in kw and 'stdin' not in kw
              and set(kw) == {'capture_output', 'timeout', 'creationflags'}, 'Windows: the login request is started exactly as before', (back, cmd, kw))

# a key that is pasted on the page: GarlicSaves is asked whether it is valid
saved = (app.G.key, dict(app.CFG), dict(app.LOGIN), app.KEY_BAD.get('job'), app.keep_private)
app.keep_private = lambda path, mode: None      # checked on its own in A8
try:
    for name, hidden in (('posix', True), ('nt', False)):
        ANSWER[0] = b'404'                          # "Job not found": the key is a valid one
        (app.DATA / 'config.json').unlink(missing_ok=True)
        _, cmd, kw = on_system(name, lambda: app.garlic_set_key(KEY))
        stored = json.loads((app.DATA / 'config.json').read_text('utf-8')).get('workerKey') if (app.DATA / 'config.json').is_file() else None
        if hidden:
            check(stored == KEY and not any(KEY in str(a) for a in cmd) and '@-' in cmd and kw.get('input') == ('X-Worker-Key: %s\n' % KEY).encode(),
                  'Mac and Linux: a pasted key is checked with GarlicSaves without being on curl\'s command line', (cmd, kw))
        else:
            check(stored == KEY and 'X-Worker-Key: ' + KEY in cmd and 'input' not in kw and set(kw) == {'capture_output', 'timeout', 'creationflags'},
                  'Windows: a pasted key is checked exactly as before', (cmd, kw))
finally:
    ANSWER[0] = b'{"ok": true}\n200'
    app.G.key = saved[0]
    app.CFG.clear(); app.CFG.update(saved[1])
    app.LOGIN.clear(); app.LOGIN.update(saved[2])
    app.KEY_BAD['job'] = saved[3]
    app.keep_private = saved[4]
    (app.DATA / 'config.json').unlink(missing_ok=True)

# the real curl of this system and a server on this computer (a spare port the system picks): do the headers arrive?
REAL_CURL = shutil.which('curl')
if not REAL_CURL:
    skip('A9 the real curl: curl is not installed here')
else:
    import threading as _threading
    from http.server import BaseHTTPRequestHandler as _Handler, ThreadingHTTPServer as _Server
    ARRIVED = []

    class Echo(_Handler):
        """Notes the headers and the body of every request, answers {"ok": true}."""
        def _answer(self):
            n = int(self.headers.get('Content-Length') or 0)
            ARRIVED.append(({k.lower(): v for k, v in self.headers.items()}, self.rfile.read(n).decode('utf-8', 'replace') if n else '', self.path))
            body = b'{"ok": true}'
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = _answer

        def log_message(self, *a):
            pass

    echo = _Server(('127.0.0.1', 0), Echo)
    _threading.Thread(target=echo.serve_forever, daemon=True).start()
    echo_at = 'http://127.0.0.1:%d' % echo.server_address[1]
    saved = (app.G.server, app.G.proxy, app.G.curl, dict(app.G.tokens), {k: os.environ.get(k) for k in ('NO_PROXY', 'no_proxy', 'CURL_HOME')})
    os.environ['NO_PROXY'] = os.environ['no_proxy'] = '*'       # a proxy set on this computer plays no part
    curl_home = TMP / 'curl-home'                               # nor does a curl settings file of this user (.curlrc, _curlrc)
    curl_home.mkdir()
    for rc in ('.curlrc', '_curlrc'):
        (curl_home / rc).write_bytes(b'')
    os.environ['CURL_HOME'] = str(curl_home)
    try:
        app.G.server, app.G.proxy, app.G.curl = echo_at, '', REAL_CURL
        r, cmd, kw = on_system('posix', lambda: app.curl_run([REAL_CURL, '-sS', '-m', '20', '-H', 'X-Worker-Key: ' + KEY, '-H', 'X-Job-Token: ' + TOKEN,
                                                               '-H', 'Accept: application/json', echo_at + '/x'],
                                                              capture_output=True, timeout=30, creationflags=app.NOWIN), runs=Watched)
        heads = ARRIVED[-1][0] if ARRIVED else {}
        check(r.returncode == 0 and r.stdout == b'{"ok": true}' and heads.get('x-worker-key') == KEY and heads.get('x-job-token') == TOKEN
              and heads.get('accept') == 'application/json' and not any(KEY in str(a) or TOKEN in str(a) for a in cmd),
              'the real curl: the key and the job token arrive at the server although they are not on the command line (-H @-)',
              (r.returncode, r.stderr[-200:], heads, cmd))
        del ARRIVED[:]
        back, cmd, kw = on_system('posix', lambda: app._garlic_post('/api/v1/device/token', {'device_code': 'DEVICE-CODE-2'}), runs=Watched)
        check(back == (200, {'ok': True}) and ARRIVED and json.loads(ARRIVED[-1][1] or '{}') == {'device_code': 'DEVICE-CODE-2'}
              and ARRIVED[-1][0].get('content-type') == 'application/json' and not any('DEVICE-CODE-2' in str(a) for a in cmd),
              'the real curl: the login\'s device code arrives in the body although it is not on the command line (--data-binary @-)', (back, ARRIVED[-1:], cmd))
        # a GarlicSaves request as the editor makes it on THIS system (Windows: as ever; Linux and macOS: through curl's input)
        del ARRIVED[:]
        job = '0123abcd-0000-4000-8000-000000000000'
        app.G.tokens[job] = TOKEN
        saved_run = (app.subprocess,)
        del RAN[:]
        app.subprocess = Watched()
        try:
            out = app.G._curl(['--noproxy', '*', echo_at + '/api/v1/jobs/' + job])
        finally:
            app.subprocess = saved_run[0]
        heads = ARRIVED[-1][0] if ARRIVED else {}
        check(out == b'{"ok": true}' and heads.get('x-worker-key') == app.G.key and heads.get('x-job-token') == TOKEN,
              'a GarlicSaves request of the editor on this system, with the real curl: the key and the job token arrive', (out, heads))
        if os.name == 'nt':
            skip('A9 the same request seen from outside (no key in the command line of the running curl): Windows keeps the key there, '
                 'other users cannot read it; this part runs on Linux and macOS')
        else:
            check(RAN and not any(app.G.key in str(a) or TOKEN in str(a) for a in RAN[-1][0]) and '@-' in RAN[-1][0],
                  'Linux and macOS: the command line of that curl holds neither the key nor the job token', RAN[-1:])
        # a proxy with a password: the echo server stands in for the proxy (curl sends it the whole address and the password)
        import base64 as _base64
        proxy_at = 'http://anna:PROXY-SECRET@127.0.0.1:%d' % echo.server_address[1]
        # this request must go through the proxy, and no proxy setting of this computer may play a part
        no_bypass = {k: v for k, v in os.environ.items() if k.lower() not in ('no_proxy', 'http_proxy', 'https_proxy', 'all_proxy')}
        seen_by_proxy = {}
        for name in ('posix', 'nt'):
            del ARRIVED[:]
            r, cmd, kw = on_system(name, lambda: app.curl_run([REAL_CURL, '-sS', '-m', '20', '-x', proxy_at, '-H', 'X-Worker-Key: ' + KEY,
                                                                   'http://astraxo.invalid/through-the-proxy'],
                                                                  capture_output=True, timeout=30, creationflags=app.NOWIN, env=dict(no_bypass)), runs=Watched)
            seen_by_proxy[name] = (r.returncode, r.stdout, ARRIVED[-1][2] if ARRIVED else None, (ARRIVED[-1][0] if ARRIVED else {}).get('proxy-authorization'),
                                   (ARRIVED[-1][0] if ARRIVED else {}).get('x-worker-key'), any('PROXY-SECRET' in str(a) for a in cmd))
        want = (0, b'{"ok": true}', 'http://astraxo.invalid/through-the-proxy', 'Basic ' + _base64.b64encode(b'anna:PROXY-SECRET').decode(), KEY)
        check(seen_by_proxy['posix'][:5] == want and seen_by_proxy['posix'][5] is False,
              'the real curl, Mac and Linux way: the request goes through the proxy with its user name and password, and the password is not on '
              'the command line', seen_by_proxy['posix'])
        check(seen_by_proxy['nt'][:5] == want and seen_by_proxy['nt'][5] is True,
              'the real curl, Windows way (-x on the command line, as ever): the proxy sees the very same request', seen_by_proxy['nt'])
    finally:
        app.G.server, app.G.proxy, app.G.curl = saved[0], saved[1], saved[2]
        app.G.tokens.clear(); app.G.tokens.update(saved[3])
        for k, v in saved[4].items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        echo.shutdown()
        echo.server_close()

# ================= B. launchers and the Mac/Linux build list =================
print('---- B. launchers and build lists')
SCRIPTS = ['start.sh', 'start.command', 'build_mac.sh', 'build_linux.sh', 'tools/build_unix.sh']


def find_sh():
    """A POSIX shell: sh on Linux and macOS; on Windows the one that comes with Git."""
    sh = shutil.which('sh')
    if sh or os.name != 'nt':
        return sh
    git = shutil.which('git')
    for up in ([Path(git).resolve().parent.parent, Path(git).resolve().parent.parent.parent] if git else []):
        if (up / 'usr' / 'bin' / 'sh.exe').is_file():
            return str(up / 'usr' / 'bin' / 'sh.exe')
    return None


def git_out(*args):
    try:
        r = subprocess.run(['git', '-C', str(ROOT)] + list(args), capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


SH = find_sh()
for s in SCRIPTS:
    b = (ROOT / s).read_bytes() if (ROOT / s).is_file() else b''
    check(b.startswith((b'#!/bin/sh\n', b'#!/bin/bash\n')) and b'\r' not in b and b.endswith(b'\n'),
          '%s: a shell script with Unix line endings (a Windows line ending stops it on macOS and Linux)' % s)
    if SH and b:
        r = subprocess.run([SH, '-n', str(ROOT / s)], capture_output=True, text=True, timeout=60)
        check(r.returncode == 0, '%s: the shell reads it without a syntax error' % s, r.stderr)
if not SH:
    skip('B shell syntax and section D: no POSIX shell on this PC')
modes = git_out('ls-files', '-s', '--', *SCRIPTS)
if modes:
    got = {line.split('\t', 1)[1]: line.split()[0] for line in modes.splitlines() if '\t' in line}
    check(all(got.get(s) == '100755' for s in SCRIPTS), 'git keeps the scripts runnable (mode 100755), so no chmod is needed after a clone', got)
else:
    skip('B git file modes: not a git checkout')
attrs = (ROOT / '.gitattributes').read_text('utf-8') if (ROOT / '.gitattributes').is_file() else ''


def lf_on_checkout(path, attrs):
    """True when .gitattributes gives `path` Unix line endings on every system: eol=lf, and text not turned off. As in git,
    the last line that fits decides each attribute; a pattern without a '/' fits the file name. The private tree says it
    per script ('*.sh text eol=lf'), the public one for every text file ('* text=auto eol=lf'): both are right."""
    got = {}
    for line in attrs.splitlines():
        parts = line.split()
        if not parts or parts[0].startswith('#'):
            continue
        pat = parts[0].lstrip('/')
        if not fnmatch.fnmatchcase(path if '/' in pat else path.rsplit('/', 1)[-1], pat):
            continue
        for a in parts[1:]:
            if a in ('binary', '-text'):
                got['text'] = '-'
            elif a in ('text', 'text=auto'):
                got['text'] = a
            elif a.startswith('eol='):
                got['eol'] = a[4:]
            elif a.lstrip('-!') in ('text', 'eol'):
                got.pop(a.lstrip('-!'), None)
    return got.get('eol') == 'lf' and got.get('text') != '-'


check(attrs and all(lf_on_checkout(s, attrs) for s in SCRIPTS), '.gitattributes keeps every shell script on Unix line endings',
      [s for s in SCRIPTS if not lf_on_checkout(s, attrs)])
launch = text_of('start.command')
check('./start.sh' in launch and 'exec' in launch, 'start.command (macOS double-click) hands over to start.sh')

# the Windows build's lists (update_app.ps1) against the Mac/Linux build's (tools/build_unix.sh)
ps = (ROOT / 'update_app.ps1').read_text('utf-8', errors='replace')
win_data = {(a.replace('\\', '/'), b.replace('\\', '/')) for a, b in re.findall(r"'--add-data',\s*\"\$root\\([^;\"]+);([^\"]+)\"", ps)}
m = re.search(r"\$neonData = @\((.*?)\)\s*\r?\n\$missing", ps, re.S)
block = re.sub(r'#[^\r\n]*', '', m.group(1)) if m else ''
for item in re.findall(r"'([^';]+;[^';]+)'", block):
    a, b = item.split(';')
    win_data.add((a.replace('\\', '/'), b.replace('\\', '/')))
win_data.discard(('astraxo_only.flag', '.'))            # the Astra XO flag: only the Windows build inside Astra XO has it
win_hidden = set(re.findall(r"'--hidden-import',\s*'(\w+)'", ps))
win_collect = set(re.findall(r"'--collect-all',\s*'(\w+)'", ps))
win_exclude = set(re.findall(r"'--exclude-module',\s*'(\w+)'", ps))
unix = text_of('tools/build_unix.sh')
md = re.search(r"\nDATA='\n(.*?)\n'\n", unix, re.S)
mh = re.search(r"\nHIDDEN='([^']*)'\n", unix)
mx = re.search(r"\nEXCLUDE='([^']*)'\n", unix)
unix_data = {tuple(x.split(':', 1)) for x in md.group(1).split()} if md else set()
unix_hidden = set(mh.group(1).split()) if mh else set()
check(len(win_data) > 30 and len(win_hidden) > 15, 'the Windows build list was read (%d data entries, %d modules)' % (len(win_data), len(win_hidden)))
check(unix_data == win_data, 'Mac/Linux app: the same data files as the Windows build (%d)' % len(unix_data),
      'only one side has: %s' % sorted(unix_data ^ win_data))
check(unix_hidden == win_hidden, 'Mac/Linux app: the same built-in modules as the Windows build (%d)' % len(unix_hidden), sorted(unix_hidden ^ win_hidden))
check(win_collect == {'cryptography'} and '--collect-all cryptography' in unix, 'Mac/Linux app: cryptography collected whole, as on Windows')
check(win_exclude and mx and set(mx.group(1).split()) == win_exclude, 'Mac/Linux app: the same modules left out as on Windows (%s)' % ', '.join(sorted(win_exclude)),
      (sorted(win_exclude), mx and mx.group(1)))
# 2026-12-16 (cars join): every data file of engine/neon goes into the build (a built editor without car_kept.json and
# car_geometry.json refused 4,352 of 5,813 kept parts and had no fit numbers); tools/compare_build.py checks the same names
neon_json = sorted(p.name for p in (ROOT / 'engine' / 'neon').glob('*.json'))
check(neon_json and all(('engine/neon/' + n, 'engine/neon') in win_data for n in neon_json),
      'every engine/neon/*.json is in the build list (%d)' % len(neon_json), [n for n in neon_json if ('engine/neon/' + n, 'engine/neon') not in win_data])
_cb = text_of('tools/compare_build.py')
_nf = re.search(r"\nNEON_FILES = \((.*?)\nNEON_PIC_DIRS", _cb, re.S)
check(_nf and all("'%s'" % n in _nf.group(1) for n in neon_json), 'tools/compare_build.py NEON_FILES names every engine/neon/*.json',
      [n for n in neon_json if not _nf or "'%s'" % n not in _nf.group(1)])
missing = [a for a, _ in sorted(unix_data) if not (list(ROOT.glob(a)) if '*' in a else (ROOT / a).exists())]
check(not missing, 'every data file of the build list is in the source tree', missing)
for name in ('build_mac.sh', 'build_linux.sh'):
    check(re.search(r'(?m)^exec /bin/sh tools/build_unix\.sh "\$@"$', text_of(name)), '%s runs the one shared script (tools/build_unix.sh), not a list of its own' % name)
req = [re.split(r'[<>=!~;\s\[]', l.strip())[0].lower() for l in (ROOT / 'requirements.txt').read_text('utf-8').splitlines() if l.strip() and not l.lstrip().startswith('#')]
check(set(req) <= {'cryptography', 'psutil'}, 'requirements.txt: only packages known to install on Windows, macOS and Linux '
      '(a new one: check that it has macOS and Linux wheels, then add it here)', req)

# ================= C. file names, letter for letter (Linux tells Data.json from data.json) =================
print('---- C. file names with the right capitals')
listing = git_out('ls-files', '-z')
if listing:
    FILES = [f for f in listing.split('\0') if f]
else:
    FILES = [str(p.relative_to(ROOT)).replace(os.sep, '/') for top in ('engine', 'ui', 'vendor') for p in (ROOT / top).rglob('*')
             if p.is_file() and '__pycache__' not in p.parts]
FILES = [f for f in FILES if f.split('/')[0] in ('engine', 'ui', 'vendor')]
NAMES = {part for f in FILES for part in f.split('/')}
LOWER = {}
for n in NAMES:
    LOWER.setdefault(n.lower(), set()).add(n)
clash = sorted(v for v in LOWER.values() if len(v) > 1)
print('     %d files; names that differ only by capitals: %s' % (len(FILES), clash or 'none'))


def wrong_case(part):
    return part not in NAMES and part.lower() in LOWER


def path_words(tree):
    """String constants used as path parts: the right side of a / join, and the arguments of os.path.join."""
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and isinstance(n.right, ast.Constant) and isinstance(n.right.value, str):
            yield n.lineno, n.right.value
        elif isinstance(n, ast.Call) and ast.unparse(n.func).endswith('path.join'):
            for a in n.args:
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    yield n.lineno, a.value


sources = [p for p in list(HERE.glob('*.py')) + list((HERE / 'workers').glob('*.py')) + list((ROOT / 'vendor' / 'poc').glob('*.py'))
           if not p.name.startswith('test_')]
wrong, seen = [], 0
MODS = {p.stem for p in sources} | {p.name for p in HERE.iterdir() if p.is_dir()}
MODS_LOWER = {m.lower() for m in MODS}
wrong_imports = []
for p in sources:
    tree = ast.parse(p.read_text('utf-8'))
    for line, text in path_words(tree):
        for part in re.split(r'[\\/]', text):
            if part and part not in ('.', '..') and not re.search(r'[%{}*?<>]', part):
                seen += 1
                if wrong_case(part):
                    wrong.append('%s:%d %r (the tree has %s)' % (p.name, line, part, sorted(LOWER[part.lower()])))
    for n in ast.walk(tree):
        names = [a.name.split('.')[0] for a in n.names] if isinstance(n, ast.Import) else [n.module.split('.')[0]] if isinstance(n, ast.ImportFrom) and n.module and not n.level else []
        wrong_imports += ['%s:%d import %s' % (p.name, n.lineno, x) for x in names if x not in MODS and x.lower() in MODS_LOWER]
check(seen > 200 and not wrong, 'engine and vendor code: %d path parts, each written as the file or folder is named' % seen, wrong[:12])
check(not wrong_imports, 'engine and vendor code: every import names its module with the right capitals', wrong_imports[:12])
html = (ROOT / 'ui' / 'index.html').read_text('utf-8')
refs = sorted({r.split('?')[0] for r in re.findall(r'(?:src|href)="([^"#]+)"', html) if not re.match(r'(?:https?:|data:|//|mailto:)', r)})
bad_refs = [r for r in refs if ('ui/' + r.lstrip('./')) not in FILES]
check(len(refs) >= 5 and not bad_refs, 'ui/index.html: its %d files are there under exactly those names' % len(refs), bad_refs)
check(wrong_case('UNLOCKS.JSON') and wrong_case('Neon') and not wrong_case('unlocks.json') and not wrong_case('config.json'),
      'the capitals check itself: it sees UNLOCKS.JSON for unlocks.json, and leaves the editor\'s own data files alone')

# ================= D. start.sh, run for real against stand-in programs =================
print('---- D. start.sh in a sandbox (stand-in programs only)')
PY_STANDIN = r'''#!/bin/sh
# stand-in for python3 and, once "-m venv" copied it, for .venv/bin/python: notes what it is asked, installs and starts nothing
echo "${0##*/} $*" >> "$FAKE_LOG"
case "$1" in
  -c)
    case "$2" in
      *print*) echo "${FAKE_PYVER:-3.12}" ;;
      *"pip._internal"*) [ -e "${FAKE_HALF_PIP:-/nowhere/x}" ] && exit 1 ;;
      *"import pip"*) [ -e "${FAKE_NO_PIP:-/nowhere/x}" ] && exit 1 ;;
      *) [ "${FAKE_PY_OLD:-0}" = "1" ] && exit 1 ;;
    esac
    exit 0 ;;
  -m)
    if [ "$2" = "venv" ]; then
      mkdir -p "$3/bin"
      [ "${FAKE_VENV_FAILS:-0}" = "1" ] && exit 1
      rm -f "${FAKE_NO_PIP:-/nowhere/x}" "${FAKE_HALF_PIP:-/nowhere/x}"
      cp "$0" "$3/bin/python"
      exit $?
    fi
    if [ "$2" = "pip" ]; then
      [ "${FAKE_PIP_FAILS:-0}" = "1" ] && exit 1
      exit 0
    fi ;;
  engine/main.py) echo "EDITOR STARTED $*"; echo "editor port=${GSE_PORT:-default}" >> "$FAKE_LOG" ;;
esac
exit 0
'''
OLD_PY = '#!/bin/sh\necho "${0##*/} $*" >> "$FAKE_LOG"\ncase "$1" in -c) case "$2" in *print*) echo 3.9 ;; *) exit 1 ;; esac ;; esac\nexit 0\n'
GIT_STANDIN = r'''#!/bin/sh
echo "git $*" >> "$FAKE_LOG"
cmd=$1; [ "$1" = "-c" ] && cmd=$3                  # git -c <setting> <command> ...
case "$cmd" in
  rev-parse) cat "$FAKE_HEAD" ;;
  fetch)
    case "${FAKE_PULL:-same}" in
      fail) exit 1 ;;
      slow) sleep 1 ;;                              # a download that takes a moment
      hang) echo $$ > gitpid; exec sleep 30 ;;      # a connection that hangs: this process stays until it is stopped
    esac ;;
  merge)
    case "${FAKE_PULL:-same}" in
      diverged) exit 1 ;;
      new) echo newer > "$FAKE_HEAD" ;;
    esac ;;
esac
exit 0
'''
CURL_STANDIN = r'''#!/bin/sh
# answers only the launcher's question "is the editor already running?": FAKE_RUNNING=1 on every port it asks,
# FAKE_RUNNING_PORT=N on that port only
case "$*" in
  *api/ping*)
    if [ -n "${FAKE_RUNNING_PORT:-}" ]; then
      case "$*" in *":$FAKE_RUNNING_PORT/"*) ;; *) exit 7 ;; esac
    elif [ "${FAKE_RUNNING:-0}" != "1" ]; then
      exit 7
    fi
    echo '{"app": "gta6-save-editor", "version": "9.9.9"}' ;;
esac
exit 0
'''
# stand-in for sudo: notes what it is asked to run and runs nothing
SUDO_STANDIN = {'sudo': '#!/bin/sh\necho "sudo $*" >> "$FAKE_LOG"\n[ "${FAKE_SUDO_FAILS:-0}" = "1" ] && exit 1\nexit 0\n'}
# The real git for the "GitHub" checks (%(dir)s: its folder, %(git)s: the program). FAKE_CUT ends the launcher at its
# "merge" step, the way a closed window does: early = before git wrote anything; middle = after git put one new file in
# place (and FAKE_CUT_ADD, a file that the update adds; FAKE_CUT_GONE, a file that the update removes or renames away);
# gone = after git took away FAKE_CUT_GONE, before it wrote anything; late = when git was done, before the launcher's
# own last step. half = git itself gives up after it put one new file in place (a full disk), once, and the launcher
# goes on. FAKE_RESET_FAILS=1: git cannot put the files right either (its "reset" fails).
CUT_GIT = r'''#!/bin/sh
PATH="%(dir)s:/usr/bin:/bin:$PATH"
export PATH
cmd=$1; [ "$1" = "-c" ] && cmd=$3                  # git -c <setting> <command> ...
if [ "$cmd" = "reset" ] && [ "${FAKE_RESET_FAILS:-0}" = "1" ]; then echo "reset refused" >> "$FAKE_LOG"; exit 1; fi
if [ "$cmd" = "merge" ]; then
  if [ -e .git/astraxo-update ]; then echo "at merge: note $(cat .git/astraxo-update)" >> "$FAKE_LOG"; else echo "at merge: no note" >> "$FAKE_LOG"; fi
  case "${FAKE_CUT:-}" in
    early) kill -9 $PPID; exit 1 ;;
    middle)
      "%(git)s" show "@{u}:engine/app.py" > engine/app.py
      [ -n "${FAKE_CUT_ADD:-}" ] && "%(git)s" show "@{u}:$FAKE_CUT_ADD" > "$FAKE_CUT_ADD"
      [ -n "${FAKE_CUT_GONE:-}" ] && rm -f "$FAKE_CUT_GONE"
      kill -9 $PPID; exit 1 ;;
    gone) rm -f "$FAKE_CUT_GONE"; kill -9 $PPID; exit 1 ;;
    half)
      if [ ! -e fakebin/half-done ]; then
        : > fakebin/half-done
        "%(git)s" show "@{u}:engine/app.py" > engine/app.py
        exit 1
      fi ;;
    late) "%(git)s" "$@"; kill -9 $PPID; exit 0 ;;
  esac
fi
exec "%(git)s" "$@"
'''
STANDINS = {'python3': PY_STANDIN, 'git': GIT_STANDIN, 'curl': CURL_STANDIN,
            'uname': '#!/bin/sh\necho "${FAKE_OS:-Linux}"\n', 'id': '#!/bin/sh\necho "${FAKE_UID:-1000}"\n'}
REAL = ('sed', 'head', 'cp', 'rm', 'mkdir', 'cat', 'dirname', 'basename', 'grep', 'readlink', 'sleep', 'find', 'sort')      # the system's own, reached by full path


def put(path, text):
    """A sandbox file with Unix line endings on every system (Path.write_text writes \\r\\n on Windows, which no Linux file
    has: dash then reads "1024\\r" from the made-up port setting)."""
    path.write_bytes(text.encode('utf-8'))


def sandbox(without=(), extra=None, git=True, prefix='sb'):
    """A folder with start.sh, a tiny stand-in source tree and fakebin: the only programs start.sh can reach."""
    d = Path(tempfile.mkdtemp(dir=TMP, prefix=prefix))
    shutil.copyfile(ROOT / 'start.sh', d / 'start.sh')
    (d / 'engine').mkdir()
    put(d / 'engine' / 'app.py', "VERSION = '9.9.9'\n")
    put(d / 'engine' / 'main.py', '')
    put(d / 'requirements.txt', 'cryptography\n')
    put(d / 'portfile', '1004\n')
    put(d / 'head.txt', 'first\n')
    if git:
        (d / '.git').mkdir()
    fakebin(d, without, extra)
    return d


def fakebin(d, without=(), extra=None):
    """d/fakebin: the stand-ins, and the few real tools of the system that start.sh uses."""
    tools = dict(STANDINS, **{n: '#!/bin/sh\nfor d in /usr/bin /bin; do [ -x "$d/%s" ] && exec "$d/%s" "$@"; done\nexit 127\n' % (n, n) for n in REAL})
    tools.update(extra or {})
    (d / 'fakebin').mkdir()
    for name, body in tools.items():
        if name not in without:
            f = d / 'fakebin' / name
            f.write_bytes(body.encode('utf-8'))
            f.chmod(0o755)


def start_env(d, env):
    e = dict(os.environ)
    for k in ('GSE_NO_UPDATE', 'GSE_PORT', 'GSE_UPDATE_WAIT', 'SUDO_USER'):
        e.pop(k, None)
    e.update(PATH=str(d / 'fakebin'), FAKE_LOG='fake.log', FAKE_HEAD='head.txt', GSE_PORT_FILE='portfile')
    e.update(env)
    return e


def start(d, *args, cwd=None, script=None, **env):
    e = start_env(d, env)
    put(d / 'fake.log', '')
    r = subprocess.run([SHELL, str(script or d / 'start.sh')] + list(args), cwd=str(cwd or d), env=e, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=180)
    return r.returncode, r.stdout + r.stderr, (d / 'fake.log').read_text()


def start_typed(d, typed, **env):
    """start.sh with a terminal as its input, so that it asks its question; `typed` is what the user types there.
    Linux and macOS only (Python can make such a terminal there: pty)."""
    import pty
    e = start_env(d, env)
    put(d / 'fake.log', '')
    master, slave = pty.openpty()
    try:
        asked = subprocess.Popen([SHELL, str(d / 'start.sh'), '--no-update'], cwd=str(d), env=e, stdin=slave, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True)
        os.close(slave)
        slave = None
        if typed:
            os.write(master, typed.encode())
        try:
            out = asked.communicate(timeout=120)[0]
        except subprocess.TimeoutExpired:
            asked.kill()
            out = 'NO END IN TIME: ' + (asked.communicate()[0] or '')
    finally:
        for fd in (master, slave):
            if fd is not None:
                os.close(fd)
    return asked.returncode, out, (d / 'fake.log').read_text()


def shell_path(p):
    """A path as the shell names it: on Windows /c/Users/..., elsewhere unchanged."""
    p = str(p)
    return '/' + p[0].lower() + p[2:].replace('\\', '/') if os.name == 'nt' and p[1:2] == ':' else p


def link(target, name):
    """A file link made by the shell's own ln. On Windows that is the shell's kind of link (MSYS=winsymlinks:lnk), which
    needs no Windows privilege and is a link for sh, dash and readlink alike. True when `name` is a link afterwards."""
    r = subprocess.run([SH, '-c', 'ln -s "$1" "$2" && [ -L "$2" ]', 'x', str(target), shell_path(name)],
                       env=dict(os.environ, MSYS='winsymlinks:lnk'), capture_output=True, text=True, timeout=60)
    return r.returncode == 0


def gone(d):
    """The stand-in git that "hangs" wrote its process number to d/gitpid: True when that process has ended."""
    f = d / 'gitpid'
    if not f.is_file():
        return False
    return subprocess.run([SHELL, '-c', 'kill -0 "$1" 2>/dev/null', 'x', f.read_text().strip()], timeout=60).returncode != 0


# Runs start.sh ($1: the shell) and stops it (TERM, as closing its window does) while the stand-in git "hangs".
STOP_SH = r'''"$1" ./start.sh &
pid=$!
i=0
while [ ! -s gitpid ] && [ "$i" -lt 60 ]; do sleep 1; i=$((i + 1)); done
kill -TERM "$pid"
wait "$pid"
echo "launcher exit=$?"
'''


def real_git_updates():
    """start.sh's update step with the REAL git: a made-up "GitHub" (a bare repository in the temp folder), a clone of it
    as the user's folder, and new versions pushed to it. Python, curl and the rest stay stand-ins. git reads no settings of
    this PC (an empty config file), so signing, hooks and names set up here play no part."""
    git = shutil.which('git')
    found = subprocess.run([SH, '-c', 'command -v git'], capture_output=True, text=True, timeout=60).stdout.strip() if SH else ''
    if not git or not found:
        skip('D real git: git is not installed')
        return
    put(TMP / 'gitconfig-empty', '')
    genv = dict(GIT_CONFIG_GLOBAL=str(TMP / 'gitconfig-empty'), GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0', GIT_AUTHOR_NAME='test',
                GIT_AUTHOR_EMAIL='test@example.invalid', GIT_COMMITTER_NAME='test', GIT_COMMITTER_EMAIL='test@example.invalid')

    def g(repo, *a):
        r = subprocess.run([git, '-C', str(repo)] + list(a), env=dict(os.environ, **genv), capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise RuntimeError('git %s: %s' % (' '.join(a), r.stderr.strip()[-300:]))
        return r.stdout.strip()

    base = Path(tempfile.mkdtemp(dir=TMP, prefix='realgit'))
    origin, src, clone = base / 'origin.git', base / 'src', base / 'clone'
    for folder, bare in ((origin, True), (src, False)):
        folder.mkdir()
        g(folder, 'init', '-q', '-b', 'main', *(['--bare'] if bare else []))

    def release(version, more=None, gone=()):
        if not (src / 'engine').exists():
            (src / 'engine').mkdir()
            shutil.copyfile(ROOT / 'start.sh', src / 'start.sh')
            put(src / 'engine' / 'main.py', '')
            put(src / 'requirements.txt', 'cryptography\n')
            put(src / '.gitignore', '.venv/\nfakebin/\nfake.log\nportfile\n')
        put(src / 'engine' / 'app.py', "VERSION = '%s'\n" % version)
        for rel, text in (more or {}).items():      # other files this version changes or adds
            put(src / rel, text)
        for rel in gone:                            # files this version removes
            (src / rel).unlink()
        g(src, 'add', '-A')
        g(src, 'commit', '-q', '-m', 'version ' + version)
        g(src, 'push', '-q', 'origin', 'HEAD:main')
        return g(src, 'rev-parse', 'HEAD')

    try:
        g(src, 'remote', 'add', 'origin', str(origin))
        v100 = release('1.0.0')
        g(base, 'clone', '-q', str(origin), str(clone))
        # the real git, with the system's own folders for the programs git itself starts (start.sh still sees fakebin only)
        fakebin(clone, extra={'git': '#!/bin/sh\nPATH="%s:/usr/bin:/bin:$PATH"\nexport PATH\nexec "%s" "$@"\n' % (found.rsplit('/', 1)[0], found)})
        put(clone / 'portfile', '1004\n')
        code, out, log = start(clone, **genv)
        check(code == 0 and 'Checking for updates' in out and 'Update skipped' not in out and 'Updated.' not in out and 'Editor version: 1.0.0' in out
              and STARTED in out, 'real git: nothing new on "GitHub" -> starts the version that is here (1.0.0)', out)
        v101 = release('1.0.1')
        code, out, log = start(clone, **genv)
        check(code == 0 and 'Updated. Starting the new version' in out and 'Editor version: 1.0.1' in out and out.count(STARTED) == 1
              and g(clone, 'rev-parse', 'HEAD') == v101, 'real git: a new version on "GitHub" -> the folder is updated, the new version starts (1.0.1)', out)
        check(not (clone / '.git' / 'astraxo-update').exists() and g(clone, 'status', '--porcelain') == '',
              'real git: after an update no note of it is left, and git sees no changed file', g(clone, 'status', '--porcelain'))
        v102 = release('1.0.2')
        code, out, log = start(clone, FAKE_RUNNING='1', **genv)
        check(code == 0 and 'already running' in out and 'Checking for updates' not in out and g(clone, 'rev-parse', 'HEAD') == v101,
              'real git: the editor is running -> no update under it (the folder stays at 1.0.1), only its page is opened', out)
        put(clone / 'engine' / 'app.py', "VERSION = '1.0.1'\n# my own change\n")
        code, out, log = start(clone, **genv)
        check(code == 0 and 'Update skipped' in out and STARTED in out and g(clone, 'rev-parse', 'HEAD') == v101
              and 'my own change' in (clone / 'engine' / 'app.py').read_text(), 'real git: a file changed by the user that the update also changes -> '
              'update skipped, the user\'s change is kept, the editor starts', out)
        g(clone, 'checkout', '-q', '--', 'engine/app.py')
        code, out, log = start(clone, **genv)
        check(code == 0 and 'Updated.' in out and 'Editor version: 1.0.2' in out and g(clone, 'rev-parse', 'HEAD') == v102,
              'real git: the change undone -> the next start updates (1.0.2)', out)
        put(clone / 'notes.txt', 'mine\n')
        g(clone, 'add', 'notes.txt')
        g(clone, 'commit', '-q', '-m', 'my own commit')
        mine = g(clone, 'rev-parse', 'HEAD')
        release('1.0.3')
        code, out, log = start(clone, **genv)
        check(code == 0 and 'Update skipped' in out and STARTED in out and g(clone, 'rev-parse', 'HEAD') == mine,
              'real git: the user has commits of their own -> update skipped, nothing is rewritten', out)
        g(clone, 'checkout', '-q', '--detach', v102)
        code, out, log = start(clone, **genv)
        check(code == 0 and 'Update skipped' in out and STARTED in out and g(clone, 'rev-parse', 'HEAD') == v102,
              'real git: not on a branch (no place to update from) -> update skipped, it starts', out)

        # an update that changes the launcher itself and requirements.txt: the new launcher runs, and installs the new list
        clone2 = base / 'clone two'                      # a folder with a space in its name
        g(base, 'clone', '-q', str(origin), str(clone2))
        fakebin(clone2, extra={'git': CUT_GIT % {'dir': found.rsplit('/', 1)[0], 'git': found}})
        put(clone2 / 'portfile', '1004\n')
        note = clone2 / '.git' / 'astraxo-update'

        def head2():
            return g(clone2, 'rev-parse', 'HEAD')

        code, out, log = start(clone2, **genv)
        check(code == 0 and 'Editor version: 1.0.3' in out and STARTED in out, 'real git: a second copy, in a folder with a space in its name, starts (1.0.3)', out)
        later = (ROOT / 'start.sh').read_text('utf-8').replace('main() {\n', 'main() {\n  say "launcher of 1.0.4"\n', 1)
        v104 = release('1.0.4', {'start.sh': later, 'requirements.txt': 'cryptography\npsutil\n'})
        code, out, log = start(clone2, **genv)
        check(code == 0 and 'Updated. Starting the new version' in out and out.count('launcher of 1.0.4') == 1 and out.index('Updated.') < out.index('launcher of 1.0.4')
              and out.count(STARTED) == 1 and head2() == v104 and 'at merge: note ' + v104 in log and not note.exists(),
              'real git: an update that changes start.sh itself -> the new start.sh takes over, once', (out, log))
        check('-m pip install' in log and (clone2 / '.venv' / 'requirements.done').read_text() == 'cryptography\npsutil\n',
              'real git: that update also changed requirements.txt -> the new list is installed before the editor starts', log)

        # the window is closed while git puts the new files in place: old and new files mixed, git's own state still old
        v105 = release('1.0.5', {'engine/more.py': '# new in 1.0.5\n'})
        code, out, log = start(clone2, FAKE_CUT='middle', FAKE_CUT_ADD='engine/more.py', **genv)
        check(code != 0 and STARTED not in out and 'at merge: note ' + v105 in log and note.is_file() and note.read_text().strip() == v105
              and head2() == v104 and (clone2 / 'engine' / 'more.py').is_file() and '1.0.5' in (clone2 / 'engine' / 'app.py').read_text(),
              'real git: the start is ended while the update is put in place -> the launcher had noted where the update was going', (code, out, log))
        code, out, log = start(clone2, '--no-update', **genv)
        check(code == 0 and 'The last update was cut off. Finishing it' in out and 'Editor version: 1.0.5' in out and out.count(STARTED) == 1
              and head2() == v105 and g(clone2, 'status', '--porcelain') == '' and not note.exists(),
              'real git: the next start finishes that update first (also with --no-update), then starts the new version', (out, g(clone2, 'status', '--porcelain')))

        # the same, and the user had changed a file that this update does not touch
        v106 = release('1.0.6')
        put(clone2 / 'requirements.txt', 'cryptography\npsutil\n# my own line\n')
        code, out, log = start(clone2, FAKE_CUT='middle', **genv)
        check(code != 0 and STARTED not in out and note.is_file() and note.read_text().strip() == v106 and head2() == v105,
              'real git: ended in the middle again, with a change of the user\'s in a file the update does not touch', (code, out, log))
        code, out, log = start(clone2, **genv)
        check(code == 1 and 'could not be finished' in out and 'fresh copy' in out and 'docs/LINUX.md' in out and STARTED not in out
              and head2() == v105 and 'my own line' in (clone2 / 'requirements.txt').read_text() and note.exists() and 'python' not in log,
              'real git: the next start takes nothing away: the user\'s change stays, the mixed editor is not started, it says what to do', (out, log))
        check('  requirements.txt\n' in out and '  git checkout -- .\n' in out and out.index('  requirements.txt') < out.index('git checkout -- .')
              and 'engine/app.py' not in out,
              'real git: it names the file that was changed here (and no file of the update), then the command that puts the editor\'s files back', out)
        g(clone2, 'checkout', '-q', '--', 'requirements.txt')
        lock = clone2 / '.git' / 'index.lock'
        put(lock, '')                                                         # git was stopped outright: its lock is still there
        code, out, log = start(clone2, **genv)
        check(code == 1 and 'git is at work in this folder' in out and 'Wait a minute' in out and STARTED not in out and lock.exists() and note.exists()
              and head2() == v105 and 'python' not in log,
              'real git: git\'s lock is there and new (a git may still be at work) -> nothing is done under it, and it says to wait', (out, log))
        os.utime(lock, (time.time() - 600, time.time() - 600))                # ten minutes later: no git is at work any more
        code, out, log = start(clone2, **genv)
        check(code == 0 and 'Finishing it' in out and 'Editor version: 1.0.6' in out and out.count(STARTED) == 1 and head2() == v106
              and g(clone2, 'status', '--porcelain') == '' and not note.exists(),
              'real git: that change undone (and git\'s lock left behind) -> the next start finishes the update', out)

        # ended right after git was done, before the launcher's own last step
        v107 = release('1.0.7')
        code, out, log = start(clone2, FAKE_CUT='late', **genv)
        check(code != 0 and STARTED not in out and note.is_file() and head2() == v107, 'real git: the start is ended right after git was done -> the note is still there', (code, out, log))
        code, out, log = start(clone2, **genv)
        check(code == 0 and 'cut off' not in out and 'Editor version: 1.0.7' in out and STARTED in out and not note.exists(),
              'real git: the update had arrived -> the next start only removes the note and starts', out)

        # a later start must never replace a file the user changed: then no note is made in the first place
        v108 = release('1.0.8')
        put(clone2 / 'engine' / 'app.py', "VERSION = '1.0.7'\n# my own change\n")
        code, out, log = start(clone2, FAKE_CUT='early', **genv)
        check(code != 0 and 'at merge: no note' in log and not note.exists(),
              'real git: the user changed a file that the update changes too -> no note is made', (code, out, log))
        code, out, log = start(clone2, **genv)
        check(code == 0 and 'cut off' not in out and 'Update skipped' in out and STARTED in out and head2() == v107
              and 'my own change' in (clone2 / 'engine' / 'app.py').read_text(),
              'real git: the next start keeps that change: update skipped, the version that is here starts', out)
        g(clone2, 'checkout', '-q', '--', 'engine/app.py')
        v109 = release('1.0.9', {'engine/extra.py': '# theirs\n'})
        put(clone2 / 'engine' / 'extra.py', '# mine\n')
        code, out, log = start(clone2, FAKE_CUT='early', **genv)
        check(code != 0 and 'at merge: no note' in log and not note.exists(),
              'real git: a file of the user\'s lies where the update puts a new file -> no note is made', (code, out, log))
        code, out, log = start(clone2, **genv)
        check(code == 0 and 'Update skipped' in out and STARTED in out and head2() == v107 and (clone2 / 'engine' / 'extra.py').read_text() == '# mine\n',
              'real git: the next start keeps that file: update skipped, the version that is here starts', out)
        (clone2 / 'engine' / 'extra.py').unlink()
        code, out, log = start(clone2, **genv)
        check(code == 0 and 'Updated.' in out and 'Editor version: 1.0.9' in out and head2() == v109 and g(clone2, 'status', '--porcelain') == '',
              'real git: that file moved away -> the next start updates (1.0.9)', out)

        # notes that name nothing to finish
        for text, name in (('', 'an empty note'), ('not a commit\n', 'a note that names no commit')):
            put(note, text)
            code, out, log = start(clone2, **genv)
            check(code == 0 and 'cut off' not in out and STARTED in out and not note.exists(), 'real git: %s -> removed, a normal start' % name, out)
        put(clone2 / 'notes.txt', 'mine\n')
        g(clone2, 'add', 'notes.txt')
        g(clone2, 'commit', '-q', '-m', 'my own commit')
        mine2 = head2()
        v110 = release('1.1.0')
        code, out, log = start(clone2, FAKE_CUT='early', **genv)
        check(code != 0 and 'at merge: no note' in log and not note.exists(), 'real git: the user has commits of their own -> no note is made', (code, out, log))
        put(note, v110 + '\n')
        code, out, log = start(clone2, **genv)
        check(code == 1 and 'could not be finished' in out and STARTED not in out and head2() == mine2,
              'real git: a note for an update that does not follow from what is here -> nothing is rewritten, the editor is not started', out)

        # ---- a third copy: updates that rename or remove files, changes of the user's that only git knows about,
        # ---- an update that stops halfway by itself, and cut-off updates that had not really begun ----
        clone3 = base / 'clone3'
        g(base, 'clone', '-q', str(origin), str(clone3))
        fakebin(clone3, extra={'git': CUT_GIT % {'dir': found.rsplit('/', 1)[0], 'git': found}})
        put(clone3 / 'portfile', '1004\n')
        note3 = clone3 / '.git' / 'astraxo-update'
        half_done = clone3 / 'fakebin' / 'half-done'
        own_req = 'cryptography\npsutil\n# my own line\n'

        def head3():
            return g(clone3, 'rev-parse', 'HEAD')

        def status3():
            return g(clone3, 'status', '--porcelain')

        def left3():
            """What the launcher's own lists leave behind in .git (nothing, when it cleans up after itself)."""
            return sorted(f.name for f in (clone3 / '.git').glob('astraxo-update.*'))

        long_text = ''.join('line %d of a file that gets a new name later\n' % i for i in range(80))
        v111 = release('1.1.1', {'engine/old_name.py': long_text})
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Editor version: 1.1.1' in out and STARTED in out and head3() == v111 and (clone3 / 'engine' / 'old_name.py').is_file(),
              'real git: a third copy starts and updates (1.1.1)', out)

        # an update that gives a file a new name, cut off when the old file is gone and the new one is there.
        # git lists such a file under its new name only, so the old name looked like a change of the user's.
        v112 = release('1.1.2', {'engine/new_name.py': long_text}, gone=('engine/old_name.py',))
        renamed = g(src, 'diff', '--name-status', 'HEAD~1', 'HEAD')
        check('R' in [l[:1] for l in renamed.splitlines()], 'real git: git itself sees version 1.1.2 as a renamed file (so the next checks test that case)', renamed)
        code, out, log = start(clone3, FAKE_CUT='middle', FAKE_CUT_ADD='engine/new_name.py', FAKE_CUT_GONE='engine/old_name.py', **genv)
        check(code != 0 and STARTED not in out and 'at merge: note ' + v112 in log and note3.is_file() and head3() == v111
              and not (clone3 / 'engine' / 'old_name.py').exists() and (clone3 / 'engine' / 'new_name.py').is_file(),
              'real git: an update that renames a file is cut off in the middle (the old file gone, the new one there)', (code, out, log))
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Finishing it' in out and 'could not be finished' not in out and 'Editor version: 1.1.2' in out and out.count(STARTED) == 1
              and head3() == v112 and status3() == '' and not note3.exists() and left3() == [],
              'real git: the next start finishes that update too', (out, status3(), left3()))

        # the user changed the file that the next update renames away: git refuses that update, so no note may be made
        v113 = release('1.1.3', {'engine/newer_name.py': long_text}, gone=('engine/new_name.py',))
        put(clone3 / 'engine' / 'new_name.py', long_text + '# my own change\n')
        code, out, log = start(clone3, FAKE_CUT='early', **genv)
        check(code != 0 and 'at merge: no note' in log and not note3.exists(),
              'real git: the user changed a file that the update renames away -> no note is made', (code, out, log))
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Update skipped' in out and 'cut off' not in out and STARTED in out and head3() == v112
              and 'my own change' in (clone3 / 'engine' / 'new_name.py').read_text(),
              'real git: the next start keeps that change: update skipped, the version that is here starts', out)
        g(clone3, 'checkout', '-q', '--', 'engine/new_name.py')

        # a change of the user's that is only in git's own list (git add, then the file put back as it was)
        put(clone3 / 'engine' / 'app.py', "VERSION = '1.1.2'\n# staged by me\n")
        g(clone3, 'add', 'engine/app.py')
        put(clone3 / 'engine' / 'app.py', "VERSION = '1.1.2'\n")
        code, out, log = start(clone3, FAKE_CUT='early', **genv)
        check(code != 0 and 'at merge: no note' in log and not note3.exists(),
              'real git: a change of the user\'s that is only staged (git add), in a file of the update -> no note is made', (code, out, log))
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Update skipped' in out and 'cut off' not in out and STARTED in out and head3() == v112
              and 'staged by me' in g(clone3, 'show', ':engine/app.py'),
              'real git: the next start keeps what was staged: update skipped, the version that is here starts', out)
        g(clone3, 'reset', '-q', '--hard')

        # a folder of the user's lies where the update puts a file
        v114 = release('1.1.4', {'engine/addon': '# a file of 1.1.4\n'})
        (clone3 / 'engine' / 'addon').mkdir()
        put(clone3 / 'engine' / 'addon' / 'mine.txt', 'mine\n')
        code, out, log = start(clone3, FAKE_CUT='early', **genv)
        check(code != 0 and 'at merge: no note' in log and not note3.exists(),
              'real git: a folder of the user\'s lies where the update puts a file -> no note is made', (code, out, log))
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Update skipped' in out and STARTED in out and head3() == v112
              and (clone3 / 'engine' / 'addon' / 'mine.txt').read_text() == 'mine\n',
              'real git: the next start keeps that folder: update skipped, the version that is here starts', out)
        shutil.rmtree(clone3 / 'engine' / 'addon')
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Updated.' in out and 'Editor version: 1.1.4' in out and head3() == v114 and status3() == ''
              and (clone3 / 'engine' / 'newer_name.py').is_file() and not (clone3 / 'engine' / 'new_name.py').exists(),
              'real git: that folder moved away -> the next start updates (1.1.4, with the renamed file)', out)

        # a file of the update that the user DELETED is not in the way (git puts the new one there): a normal update
        v115 = release('1.1.5', {'engine/newer_name.py': long_text + '# changed in 1.1.5\n'})
        (clone3 / 'engine' / 'newer_name.py').unlink()
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Updated.' in out and 'at merge: note ' + v115 in log and head3() == v115 and status3() == '' and not note3.exists(),
              'real git: a file of the update that was deleted here is not in the way -> updated (1.1.5), the file is back', (out, log))

        # cut off before git had put anything in place, and the user has a change in a file the update does not touch:
        # nothing is mixed, so nothing has to be finished, and that change must not keep the editor from starting
        v116 = release('1.1.6')
        put(clone3 / 'requirements.txt', own_req)
        code, out, log = start(clone3, FAKE_CUT='early', **genv)
        check(code != 0 and 'at merge: note ' + v116 in log and note3.is_file() and head3() == v115 and status3() == 'M requirements.txt',
              'real git: an update is cut off before git wrote anything, with a change of the user\'s in another file', (code, out, log, status3()))
        code, out, log = start(clone3, '--no-update', **genv)
        check(code == 0 and 'cut off' not in out and 'could not be finished' not in out and 'Editor version: 1.1.5' in out and out.count(STARTED) == 1
              and head3() == v115 and not note3.exists() and left3() == [] and (clone3 / 'requirements.txt').read_text() == own_req,
              'real git: nothing of that update was put in place -> the next start (--no-update) starts the version that is here, whole, '
              'and the user\'s change stays', (out, left3()))
        code, out, log = start(clone3, FAKE_CUT='early', **genv)
        check(code != 0 and note3.is_file() and head3() == v115, 'real git: cut off again at the same place', (code, out, log))
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'cut off' not in out and 'could not be finished' not in out and 'Updated.' in out and 'Editor version: 1.1.6' in out
              and head3() == v116 and not note3.exists() and (clone3 / 'requirements.txt').read_text() == own_req and status3() == 'M requirements.txt',
              'real git: the next start then updates the normal way (1.1.6), with the user\'s change still there', (out, status3()))

        # cut off in the middle, with that change still there: it stops, names the file, and the command it names works
        v117 = release('1.1.7', {'engine/more2.py': '# new in 1.1.7\n'})
        code, out, log = start(clone3, FAKE_CUT='middle', FAKE_CUT_ADD='engine/more2.py', **genv)
        check(code != 0 and note3.is_file() and head3() == v116, 'real git: cut off in the middle (one file new, one added), the user\'s change in another file', (code, out, log))
        code, out, log = start(clone3, **genv)
        check(code == 1 and 'The update could not be finished here' in out and '  requirements.txt\n' in out and '  git checkout -- .\n' in out
              and 'Updates in docs/LINUX.md' in out and STARTED not in out and note3.exists() and head3() == v116
              and (clone3 / 'requirements.txt').read_text() == own_req and left3() == [] and 'python' not in log,
              'real git: the next start takes nothing away and starts no mixed editor: it names the changed file and what to do', (out, log, left3()))
        g(clone3, 'checkout', '-q', '--', '.')                       # what the message says (the user's change is given up)
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Finishing it' in out and 'could not be finished' not in out and 'Editor version: 1.1.7' in out and out.count(STARTED) == 1
              and head3() == v117 and status3() == '' and not note3.exists() and (clone3 / 'engine' / 'more2.py').is_file(),
              'real git: after "git checkout -- ." the next start finishes the update (1.1.7)', (out, status3()))

        # cut off when git had only taken away a file that the new version no longer has: the old version is not whole
        v118 = release('1.1.8', gone=('engine/more2.py',))
        code, out, log = start(clone3, FAKE_CUT='gone', FAKE_CUT_GONE='engine/more2.py', **genv)
        check(code != 0 and note3.is_file() and head3() == v117 and not (clone3 / 'engine' / 'more2.py').exists() and status3() == 'D engine/more2.py',
              'real git: cut off when git had only removed a file of the old version', (code, out, log, status3()))
        code, out, log = start(clone3, '--no-update', **genv)
        check(code == 0 and 'Finishing it' in out and 'Editor version: 1.1.8' in out and out.count(STARTED) == 1 and head3() == v118
              and status3() == '' and not note3.exists(),
              'real git: the next start finishes that update (the old version is not started with a file missing)', (out, status3()))

        # git itself gives up halfway (a full disk, a file it may not replace): the same start finishes the update
        v119 = release('1.1.9', {'engine/more3.py': '# new in 1.1.9\n'})
        code, out, log = start(clone3, FAKE_CUT='half', **genv)
        check(code == 0 and 'The update stopped halfway. Finishing it' in out and 'Finished. Starting the new version' in out and 'Update skipped' not in out
              and 'Editor version: 1.1.9' in out and out.count(STARTED) == 1 and head3() == v119 and status3() == '' and not note3.exists()
              and (clone3 / 'engine' / 'more3.py').is_file() and half_done.exists() and left3() == [],
              'real git: git gives up after it put one new file in place -> the same start finishes the update and starts the new version (1.1.9)',
              (code, out, log, status3()))
        half_done.unlink()
        v120 = release('1.2.0')
        code, out, log = start(clone3, FAKE_CUT='half', FAKE_RESET_FAILS='1', **genv)
        check(code == 1 and 'The update stopped halfway. Finishing it' in out and 'The update could not be finished here' in out and 'fresh copy' in out
              and STARTED not in out and note3.is_file() and note3.read_text().strip() == v120 and head3() == v119 and 'reset refused' in log
              and '1.2.0' in (clone3 / 'engine' / 'app.py').read_text() and 'python' not in log,
              'real git: git gives up halfway and cannot put the files right either -> the editor is not started on a mix, the note stays', (code, out, log))
        half_done.unlink()
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'The last update was cut off. Finishing it' in out and 'Editor version: 1.2.0' in out and out.count(STARTED) == 1
              and head3() == v120 and status3() == '' and not note3.exists(),
              'real git: the next start (git works again) finishes that update (1.2.0)', (out, status3()))

        # git refuses the update before it writes anything (here: a merge of the user's that was never concluded)
        v121 = release('1.2.1')
        put(clone3 / '.git' / 'MERGE_HEAD', v120 + '\n')
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'at merge: note ' + v121 in log and 'Update skipped' in out and 'stopped halfway' not in out and 'could not be finished' not in out
              and 'Editor version: 1.2.0' in out and out.count(STARTED) == 1 and head3() == v120 and not note3.exists() and left3() == [],
              'real git: git refuses the update and wrote nothing -> update skipped, no note is left, the version that is here starts', (out, log, left3()))
        (clone3 / '.git' / 'MERGE_HEAD').unlink()
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Updated.' in out and 'Editor version: 1.2.1' in out and head3() == v121 and status3() == '',
              'real git: with that out of the way the next start updates (1.2.1)', (out, status3()))

        # a file of the update that was only touched here (the folder was copied: the same content, a newer time) is no
        # change of the user's: git looks again before its dry run, so the update still gets its note
        v1211 = release('1.2.1.1')
        # (review 3) git's own setting merge.autoStash, which a user may have, must not let the update go over a change of
        # the user's in a file of the update: git would put the change aside and leave conflict marks in that file
        g(clone3, 'config', 'merge.autoStash', 'true')
        mine_app = (clone3 / 'engine' / 'app.py').read_bytes() + b'# my own line\n'
        (clone3 / 'engine' / 'app.py').write_bytes(mine_app)
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Update skipped' in out and 'Editor version: 1.2.1.1' not in out and out.count(STARTED) == 1
              and 'at merge: no note' in log and head3() == v121 and (clone3 / 'engine' / 'app.py').read_bytes() == mine_app
              and status3() == 'M engine/app.py' and g(clone3, 'stash', 'list') == '' and not note3.exists() and left3() == [],
              "real git, with git's merge.autoStash on: a change of the user's in a file of the update -> update skipped; "
              'the change stays as it was (no conflict marks, nothing put aside)', (out, log, status3()))
        g(clone3, 'config', '--unset', 'merge.autoStash')
        g(clone3, 'checkout', '--', 'engine/app.py')
        touched = clone3 / 'engine' / 'app.py'
        touched.write_bytes(touched.read_bytes())
        later = time.time() + 120
        os.utime(touched, (later, later))
        stale = g(clone3, 'diff-files', '--name-only')          # git's quick look (it does not look again) sees a change
        code, out, log = start(clone3, **genv)
        check(stale == 'engine/app.py' and code == 0 and 'at merge: note ' + v1211 in log and 'Updated.' in out and 'Editor version: 1.2.1.1' in out
              and head3() == v1211 and status3() == '' and not note3.exists(),
              'real git: a file of the update that was only touched here (same content, a new time) is not in the way -> the update '
              'gets its note and goes through (1.2.1.1)', (stale, out, log))

        # the note itself cannot be read (it was cut off too): the update was going to the newest version that was downloaded
        v122 = release('1.2.2', {'engine/more4.py': '# new in 1.2.2\n'})
        code, out, log = start(clone3, FAKE_CUT='middle', FAKE_CUT_ADD='engine/more4.py', **genv)
        check(code != 0 and note3.is_file() and head3() == v1211, 'real git: cut off in the middle once more', (code, out, log))
        put(note3, '')
        code, out, log = start(clone3, '--no-update', **genv)
        check(code == 0 and 'Finishing it' in out and 'Editor version: 1.2.2' in out and out.count(STARTED) == 1 and head3() == v122 and status3() == ''
              and not note3.exists(), 'real git: an empty note and files of two versions -> the next start finishes the update to the newest '
              'downloaded version (1.2.2)', (out, status3()))

        # notes that cannot be finished, or need no finishing
        put(note3, v122[:12] + '\n')
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'cut off' not in out and STARTED in out and not note3.exists(),
              'real git: a note with half a commit name, and nothing to update -> removed, a normal start', out)
        put(note3, '0123456789abcdef0123456789abcdef01234567\n')
        code, out, log = start(clone3, **genv)
        check(code == 1 and 'could not be finished' in out and STARTED not in out and head3() == v122 and note3.exists() and status3() == '' and left3() == [],
              'real git: a note that names a commit this folder does not have -> the editor is not started, nothing is changed', (out, left3()))
        note3.unlink()
        g(src, 'commit', '-q', '--allow-empty', '-m', 'a version that changes no file')
        g(src, 'push', '-q', 'origin', 'HEAD:main')
        empty = g(src, 'rev-parse', 'HEAD')
        g(clone3, 'fetch', '-q')
        put(note3, empty + '\n')
        put(clone3 / 'requirements.txt', own_req)
        code, out, log = start(clone3, '--no-update', **genv)
        check(code == 0 and 'could not be finished' not in out and STARTED in out and not note3.exists() and head3() == v122
              and (clone3 / 'requirements.txt').read_text() == own_req,
              'real git: a note for an update that changes no file -> nothing can be mixed: the note is removed, the editor starts, '
              'the user\'s change stays', out)
        code, out, log = start(clone3, **genv)
        check(code == 0 and 'Updated.' in out and STARTED in out and head3() == empty and (clone3 / 'requirements.txt').read_text() == own_req,
              'real git: the update that changes no file then goes through, with the user\'s change still there', out)
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        check(False, 'real git: the made-up repository could be set up and used', e)


def other_shell(name):
    """Another POSIX shell of this system (dash is /bin/sh on Debian and Ubuntu), or None when it is the same as sh."""
    found = shutil.which(name)
    if not found and SH:
        beside = [p for p in (Path(SH).with_name(name), Path(SH).with_name(name + '.exe')) if p.is_file()]
        found = str(beside[0]) if beside else None
    return found if found and SH and os.path.realpath(found) != os.path.realpath(SH) else None


STARTED = 'EDITOR STARTED engine/main.py --open'
SHELLS = ([('sh', SH)] if SH else []) + [(n, other_shell(n)) for n in ('dash',) if other_shell(n)]
print('     shells: %s' % (', '.join('%s = %s' % (n, os.path.realpath(p)) for n, p in SHELLS) or 'none'))
for SHNAME, SHELL in SHELLS if text_of('start.sh') else []:
    PREFIX = '[%s] ' % SHNAME
    d = sandbox()
    code, out, log = start(d)
    check(code == 0 and STARTED in out and 'Editor version: 9.9.9' in out, 'first start on Linux: the editor starts (with --open) and its version is shown', out)
    check('python3 -m venv .venv' in log and '-m pip install' in log and '-r requirements.txt' in log
          and (d / '.venv' / 'requirements.done').read_text() == 'cryptography\n', 'first start: .venv is made and requirements.txt installed', log)
    check('One step for Linux' not in out and 'sudo' not in out, 'ports already allowed (1004): no word about them', out)
    check('git fetch -q' in log and 'git -c merge.autoStash=false merge --ff-only -q @{u}' in log and 'Update skipped' not in out and 'Updated.' not in out,
          'a git clone: asks for updates (fast-forward only); nothing new, nothing said', (out, log))
    code, out, log = start(d)
    check(code == 0 and STARTED in out and '-m venv' not in log and '-m pip' not in log and not [l for l in log.splitlines() if l.startswith('python3')],
          'second start: nothing is installed again, and the system\'s Python is not asked anything', log)
    put(d / 'requirements.txt', 'cryptography\npsutil\n')
    code, out, log = start(d)
    check(code == 0 and STARTED in out and '-m venv' not in log and '-m pip install' in log
          and (d / '.venv' / 'requirements.done').read_text() == 'cryptography\npsutil\n', 'requirements.txt changed by an update: installed again, once', log)
    code, out, log = start(d, cwd=TMP)
    check(code == 0 and STARTED in out, 'started from another folder: it works in its own folder', out)
    code, out, log = start(d, '--help')
    check(code == 0 and './start.sh --no-update' in out and STARTED not in out and log == '', '--help: says how to use it, starts nothing', (out, log))

    put(d / 'portfile', '1024\n')
    code, out, log = start(d)
    check(code == 0 and STARTED in out and "echo 'net.ipv4.ip_unprivileged_port_start=1004' | sudo tee /etc/sysctl.d/90-astraxo.conf" in out
          and 'sudo sysctl -w net.ipv4.ip_unprivileged_port_start=1004' in out and 'Run them in a terminal' in out,
          'Linux ports not allowed (1024), no keyboard: shows both commands, runs neither, still starts the editor', out)
    check('sudo sysctl' in out and out.index('sudo sysctl') < out.index('Starting the editor'), 'the port step is said before the editor starts')
    code, out, log = start(d, FAKE_UID='0')
    check(code == 0 and STARTED in out and 'as root' in out and 'One step for Linux' not in out, 'started as root: a note, no port step', out)
    code, out, log = start(d, FAKE_UID='0', SUDO_USER='anna')
    check(code == 1 and 'Do not start the editor with sudo' in out and 'without sudo' in out and 'sudo chown -R anna: "' in out and STARTED not in out and log == '',
          'started with sudo: refused before anything is asked or made, and it says how to give the folder back', (out, log))
    d_sudo = sandbox()
    code, out, log = start(d_sudo, FAKE_UID='0', SUDO_USER='anna')
    check(code == 1 and not (d_sudo / '.venv').exists() and not (d_sudo / 'data').exists() and log == '',
          'started with sudo in a fresh folder: .venv and data are not made, and no program is asked anything', (out, log, sorted(x.name for x in d_sudo.iterdir())))
    code, out, log = start(d_sudo, '--help', FAKE_UID='0', SUDO_USER='anna')
    check(code == 0 and './start.sh --no-update' in out, 'sudo ./start.sh --help still only shows the help', out)
    code, out, log = start(d, FAKE_UID='0', SUDO_USER='root')
    check(code == 0 and STARTED in out and 'as root' in out and 'Do not start' not in out, 'root itself (sudo from a root login): the note for root, and it starts', out)
    code, out, log = start(d, SUDO_USER='anna')
    check(code == 0 and STARTED in out and 'Do not start' not in out, 'SUDO_USER left in a normal user\'s environment: starts as usual', out)
    code, out, log = start(d, FAKE_OS='Darwin')
    check(code == 0 and STARTED in out and 'Linux' not in out and 'sudo' not in out, 'macOS: no Linux step at all', out)
    (d / 'portfile').unlink()
    code, out, log = start(d)
    check(code == 0 and STARTED in out and 'One step for Linux' not in out, 'the port setting cannot be read: no step (the editor explains it if a port is refused)', out)

    # updates
    d = sandbox()
    code, out, log = start(d, FAKE_PULL='fail')
    check(code == 0 and 'Update skipped' in out and STARTED in out, 'update fails (no internet, own changes): said, and the version that is here starts', out)
    check('see Updates in docs/LINUX.md' in out and not (d / '.git' / 'astraxo-update').exists(), 'Linux: "Update skipped" names the guide that says what to do', out)
    code, out, log = start(d, FAKE_PULL='diverged', FAKE_OS='Darwin')
    check(code == 0 and 'Update skipped' in out and 'see Updates in docs/MACOS.md' in out and STARTED in out and not (d / '.git' / 'astraxo-update').exists(),
          'macOS: "Update skipped" names the Mac guide, and no note of the update is left', out)
    code, out, log = start(d, GSE_UPDATE_WAIT='soon', FAKE_PULL='slow')
    check(code == 0 and STARTED in out and 'git fetch -q' in log and 'Update skipped' not in out,
          'GSE_UPDATE_WAIT that is not a number: the usual wait (a download that takes a moment is not given up), no error', (out, log))
    code, out, log = start(d, FAKE_PULL='new')
    check(code == 0 and 'Updated. Starting the new version' in out and out.count(STARTED) == 1 and log.count('git fetch') == 1,
          'an update came: the new launcher takes over, the editor starts once and updates are asked once', (out, log))
    for how, args, env in (('--no-update', ['--no-update'], {}), ('GSE_NO_UPDATE=1', [], {'GSE_NO_UPDATE': '1'})):
        code, out, log = start(d, *args, **env)
        check(code == 0 and STARTED in out and 'git' not in log, '%s: git is not asked' % how, log)
    d2 = sandbox(git=False)
    code, out, log = start(d2)
    check(code == 0 and STARTED in out and 'git' not in log, 'a ZIP download (no .git folder): no update, it just starts', log)
    check('does not update itself' in out and 'git clone' in out and 'How to get one that does, and keep your data: see Updates in docs/LINUX.md' in out,
          'a ZIP download: says that this copy does not update itself, and where the guide says how to get one that does and keep the data', out)
    code, out, log = start(d2, '--no-update')
    check(code == 0 and STARTED in out and 'does not update itself' not in out, 'a ZIP download with --no-update: nothing is said about updates', out)
    code, out, log = start(d2, FAKE_OS='Darwin')
    check(code == 0 and 'keep your data: see Updates in docs/MACOS.md' in out, 'a ZIP download on a Mac: the Mac guide is named', out)
    d3 = sandbox(without=('git',))
    code, out, log = start(d3)
    check(code == 0 and STARTED in out and 'Checking for updates' not in out, 'no git installed: no update, it just starts', out)
    check('git was not found' in out and 'does not update itself' not in out, 'a git clone but no git program: says that git is missing', out)
    check('cannot look for updates' in out and 'Step 1 of docs/LINUX.md' in out, 'no git program: it names the step of the guide that says what to install', out)
    # a git that is there but does not run: a Mac without Apple's developer tools (its git only offers to install them;
    # start.sh then asks plain python3 nothing either, so this Mac has a Python from Homebrew, python3.12)
    d_tools = sandbox(extra={'git': '#!/bin/sh\necho "git $*" >> "$FAKE_LOG"\necho "xcode-select: note: No developer tools were found, requesting install." >&2\nexit 1\n',
                             'python3.12': PY_STANDIN})
    code, out, log = start(d_tools, FAKE_OS='Darwin')
    check(code == 0 and STARTED in out and 'git does not work here' in out and 'xcode-select --install' in out and 'Checking for updates' not in out
          and 'Update skipped' not in out and 'git was not found' not in out and [l for l in log.splitlines() if l.startswith('git ')] == ['git --version'],
          'a Mac whose git only asks for Apple\'s developer tools: said, with the command that installs them; git is asked nothing else', (out, log))
    code, out, log = start(d_tools)
    check(code == 0 and STARTED in out and 'git does not work here' in out and 'xcode-select' not in out and 'git was not found' not in out,
          'Linux with a git that does not run: said, without the advice for a Mac', out)
    put(d_tools / '.git' / 'astraxo-update', 'f' * 40 + '\n')
    code, out, log = start(d_tools, '--no-update')
    check(code == 1 and 'The last update was cut off, and git is needed to finish it' in out and STARTED not in out
          and (d_tools / '.git' / 'astraxo-update').exists() and 'python' not in log,
          'a cut-off update and no git that runs: the editor is not started (also with --no-update), and it says that git is needed', (out, log))
    d_tree = sandbox(git=False)
    put(d_tree / '.git', 'gitdir: /somewhere/else/.git/worktrees/astraxo\n')
    code, out, log = start(d_tree)
    check(code == 0 and STARTED in out and 'git worktree' in out and 'git pull' in out and 'does not update itself' not in out and 'git' not in log,
          'a git worktree (.git is a file): the launcher does not update it and says so; git is not asked', (out, log))
    code, out, log = start(d_tree, '--no-update')
    check(code == 0 and STARTED in out and 'worktree' not in out, 'a git worktree with --no-update: nothing is said about updates', out)
    d4 = sandbox()
    t0 = time.time()
    code, out, log = start(d4, FAKE_PULL='hang', GSE_UPDATE_WAIT='2')
    took = time.time() - t0
    check(code == 0 and 'Update skipped' in out and STARTED in out and 'merge --ff-only' not in log and took < 25 and gone(d4),
          'the download of an update hangs: given up after the wait (2 s here, a minute for users), the editor starts, no git is left running',
          (round(took, 1), out, log))
    d5 = sandbox()
    put(d5 / 'stop.sh', STOP_SH)
    t0 = time.time()
    code, out, log = start(d5, str(SHELL).replace('\\', '/'), script=d5 / 'stop.sh', FAKE_PULL='hang', GSE_UPDATE_WAIT='25')
    took = time.time() - t0
    check('Checking for updates' in out and 'launcher exit=130' in out and STARTED not in out and took < 20 and gone(d5),
          'stopped while the download of an update hangs: the launcher ends at once and takes the download with it', (round(took, 1), out, log))
    d = sandbox()
    code, out, log = start(d, FAKE_PULL='diverged')
    check(code == 0 and 'Update skipped' in out and STARTED in out, 'the update cannot be put in place (own commits): said, and the version that is here starts', out)
    put(d / 'portfile', '1024\n')
    code, out, log = start(d, FAKE_RUNNING='1', FAKE_PULL='new')
    check(code == 0 and 'already running' in out and 'git' not in log and 'Updated.' not in out and 'Keep this window open' not in out
          and 'One step for Linux' not in out and STARTED in out and '-m venv' not in log and '-m pip' not in log
          and not [l for l in log.splitlines() if l.startswith('python3')],
          'the editor is already running: no update under it and no questions, only its page is opened again', (out, log))
    put(d / 'requirements.txt', 'cryptography\nnew-package\n')
    code, out, log = start(d, FAKE_RUNNING='1')
    check(code == 0 and STARTED in out and '-m pip' not in log, 'the editor is running and requirements.txt is new: nothing is installed under it', (out, log))
    code, out, log = start(d)
    check(code == 0 and STARTED in out and '-m pip install' in log, 'the next start, with no editor running, installs it', log)
    # an editor started on another port (GSE_PORT=46700 ./start.sh) and a later start without it
    d_port = sandbox()
    start(d_port)
    (d_port / 'data').mkdir()
    put(d_port / 'data' / 'running.json', json.dumps({'pid': 4242, 'port': 46700, 'mode': 'standalone'}))
    code, out, log = start(d_port, FAKE_RUNNING_PORT='46700', FAKE_PULL='new')
    check(code == 0 and 'already running' in out and 'git' not in log and 'editor port=46700' in log and STARTED in out and 'Updated.' not in out,
          'an editor runs on another port (noted in data/running.json): a plain start finds it, updates nothing under it and opens its page', (out, log))
    code, out, log = start(d_port, FAKE_RUNNING_PORT='46700', GSE_PORT='46700')
    check(code == 0 and 'already running' in out and 'editor port=46700' in log and 'git' not in log, 'the same start with GSE_PORT=46700: found on that port', (out, log))
    code, out, log = start(d_port, FAKE_RUNNING_PORT='46700', GSE_PORT='46800')
    check(code == 0 and 'already running' in out and 'editor port=46700' in log, 'asked for a third port while that editor runs: its page is opened, no second editor', (out, log))
    code, out, log = start(d_port)
    check(code == 0 and 'already running' not in out and 'editor port=default' in log and 'git fetch' in log,
          'data/running.json names a port where no editor answers any more: a normal start', (out, log))
    put(d_port / 'data' / 'running.json', 'not json at all')
    code, out, log = start(d_port)
    check(code == 0 and 'already running' not in out and STARTED in out, 'data/running.json cannot be read: a normal start', out)
    put(d_port / 'data' / 'running.json', json.dumps({'pid': 4242, 'port': 46606}))
    code, out, log = start(d_port, FAKE_RUNNING_PORT='46700')
    check(code == 0 and 'already running' not in out and 'editor port=default' in log, 'an editor on a port that nothing names: not looked for', (out, log))
    put(d / 'no_pip', '')
    code, out, log = start(d, FAKE_RUNNING='1', FAKE_NO_PIP='no_pip')
    check(code == 1 and 'Stop that editor first' in out and STARTED not in out and (d / '.venv' / 'bin' / 'python').is_file() and '-m venv' not in log,
          'the editor is running and .venv is broken: .venv is not removed under it; says to stop the editor first', (out, log))
    (d / 'no_pip').unlink()
    d6 = sandbox()
    code, out, log = start(d6, FAKE_RUNNING='1')
    check(code == 0 and 'already running' in out and 'python3 -m venv .venv' in log and '-m pip install' in log and STARTED in out,
          'an editor runs from another folder and this one was never started: .venv is made here, then the page opens', (out, log))
    (d / 'engine' / 'main.py').unlink()
    code, out, log = start(d)
    check(code == 1 and 'engine/main.py was not found' in out and log == '' and not (d / 'x.venv').exists(), 'started where the editor is not: says so, touches nothing', (out, log))
    d = sandbox()                       # a link to start.sh (a launcher on the desktop): it works in the real folder
    other = Path(tempfile.mkdtemp(dir=TMP, prefix='links'))
    if link(shell_path(d / 'start.sh'), other / 'astraxo') and link('astraxo', other / 'again'):
        code, out, log = start(d, '--no-update', cwd=other, script=shell_path(other / 'again'))
        check(code == 0 and STARTED in out and (d / '.venv').is_dir() and not (other / '.venv').exists(),
              'started through a link (to a link) to start.sh: works in the editor\'s own folder', out)
    else:
        skip('%sstarted through a link: no links can be made here' % PREFIX)

    # what can be missing
    d = sandbox()
    code, out, log = start(d, FAKE_PY_OLD='1', FAKE_PYVER='3.10')
    check(code == 1 and 'Python 3.10 is too old' in out and '3.11 or newer' in out and STARTED not in out and not (d / '.venv').exists(),
          'Python 3.10 only: stops, says 3.11 or newer is needed, makes nothing', out)
    d = sandbox(extra={'python3': OLD_PY, 'python3.12': PY_STANDIN})
    code, out, log = start(d)
    check(code == 0 and STARTED in out and 'python3.12 -m venv .venv' in log, 'an old python3 beside a python3.12: uses python3.12', log)
    d = sandbox(extra={'python3': OLD_PY, 'python3.14': PY_STANDIN, 'python3.11': PY_STANDIN})
    code, out, log = start(d)
    check(code == 0 and STARTED in out and 'python3.14 -m venv .venv' in log, 'an old python3 beside python3.14 and python3.11: uses the newest', log)
    d = sandbox(extra={'python3': OLD_PY, 'python3.11': PY_STANDIN})
    code, out, log = start(d, FAKE_VENV_FAILS='1')
    check(code == 1 and 'sudo apt install python3.11-venv' in out and not (d / '.venv').exists(),
          'python3.11 without its venv package (Ubuntu 22.04): names the package python3.11-venv', out)
    d = sandbox(extra={'python3.12': PY_STANDIN})
    code, out, log = start(d, FAKE_OS='Darwin')
    check(code == 0 and STARTED in out and 'python3.12 -m venv .venv' in log and not [l for l in log.splitlines() if l.startswith('python3 ')],
          'macOS: a numbered Python is asked first, plain python3 (Apple\'s installer window) is not run at all', log)
    d = sandbox(extra={'python3': OLD_PY})
    code, out, log = start(d, FAKE_OS='Darwin')
    check(code == 1 and 'Python 3.11 or newer was not found' in out and 'brew install' in out and 'python3' not in log and not (d / '.venv').exists(),
          'macOS without Apple\'s developer tools: plain python3 (a stub that opens an install window) is asked nothing; says what to install', (out, log))
    TOOLS_THERE = {'xcode-select': '#!/bin/sh\necho /Library/Developer/CommandLineTools\n'}
    d = sandbox(extra=dict(TOOLS_THERE, python3=OLD_PY))
    code, out, log = start(d, FAKE_OS='Darwin')
    check(code == 1 and 'Python 3.9 is too old' in out and 'brew install' in out and not (d / '.venv').exists(),
          'macOS with the developer tools and Apple\'s old python3 only: says it is too old and what to install', (out, log))
    d = sandbox(extra=TOOLS_THERE)
    code, out, log = start(d, FAKE_OS='Darwin')
    check(code == 0 and STARTED in out and 'python3 -m venv .venv' in log, 'macOS with the developer tools and a new plain python3 only: uses it', log)
    d = sandbox(extra={'python3': OLD_PY, 'apt-get': '#!/bin/sh\nexit 0\n'})
    code, out, log = start(d)
    check(code == 1 and 'Python 3.9 is too old' in out and 'sudo apt install python3 python3-venv curl git' in out and 'python3.11 python3.11-venv' in out,
          'Debian/Ubuntu with an old python3: the apt command, and the package names for Ubuntu 22.04', out)
    d = sandbox(without=('python3',))
    code, out, log = start(d)
    check(code == 1 and 'Python 3.11 or newer was not found' in out and STARTED not in out, 'no Python: stops and says so', out)
    d = sandbox(without=('curl',))
    code, out, log = start(d)
    check(code == 1 and 'curl was not found' in out and STARTED not in out and not (d / '.venv').exists(), 'no curl: stops and says so', out)
    d = sandbox()
    code, out, log = start(d, FAKE_VENV_FAILS='1')
    check(code == 1 and 'python3-venv' in out and STARTED not in out and not (d / '.venv').exists(),
          'the environment cannot be made (Debian/Ubuntu without python3-venv): says so and leaves no half-made .venv', out)
    code, out, log = start(d)
    check(code == 0 and STARTED in out, 'after that is fixed, the next start works', out)
    d = sandbox()
    code, out, log = start(d, FAKE_PIP_FAILS='1')
    check(code == 1 and 'did not finish' in out and STARTED not in out and not (d / '.venv' / 'requirements.done').exists(),
          'the install fails (no internet): stops, and the next start tries again', out)
    check('the reason is above' in out and re.search(r'rm -rf "/[^"\n]*%s/\.venv"' % re.escape(d.name), out) and 'rm -rf .venv' not in out,
          'the install fails: it also says what to do when that keeps happening, with the whole path of .venv (right in every folder)', out)
    code, out, log = start(d)
    check(code == 0 and STARTED in out and '-m pip install' in log, 'next start: installs, then starts', log)
    d_half = sandbox()
    start(d_half, FAKE_PIP_FAILS='1')        # .venv is there, its first install never worked ...
    put(d_half / 'half_pip', '')             # ... and only half of pip is in it (a start that was stopped while .venv was made)
    code, out, log = start(d_half, FAKE_HALF_PIP='half_pip')
    check(code == 0 and 'broken or too old' in out and 'python3 -m venv .venv' in log and '-m pip install' in log and STARTED in out,
          'half of pip in a .venv whose first install never worked: .venv is made new, then it starts', (out, log))
    put(d_half / 'half_pip', '')
    code, out, log = start(d_half, FAKE_HALF_PIP='half_pip')
    check(code == 0 and 'broken or too old' not in out and '-m venv' not in log and STARTED in out,
          'once the first install has worked, that closer look at pip is not taken any more', (out, log))
    if SHNAME == 'sh':
        real_git_updates()
    shutil.rmtree(d / '.venv')
    (d / '.venv').mkdir()
    code, out, log = start(d)
    check(code == 0 and 'broken or too old' in out and STARTED in out and (d / '.venv' / 'bin' / 'python').is_file(), 'a broken .venv: made new, then it starts', out)
    code, out, log = start(d)
    check(code == 0 and 'broken or too old' not in out and '-m venv' not in log and '-m pip install' not in log, 'the start after that: nothing made again', (out, log))
    put(d / 'no_pip', '')                   # a system upgrade put another Python under .venv: it no longer finds its packages
    code, out, log = start(d, FAKE_NO_PIP='no_pip')
    check(code == 0 and 'broken or too old' in out and 'python3 -m venv .venv' in log and '-m pip install' in log and STARTED in out,
          'the Python under .venv was swapped by a system upgrade (its packages are gone): .venv is made new and filled again', (out, log))
    d_space = sandbox(prefix='sb my editor ')
    code, out, log = start(d_space, cwd=TMP)
    check(code == 0 and STARTED in out and (d_space / '.venv' / 'requirements.done').is_file() and ' ' in d_space.name,
          'the editor in a folder with spaces in its name: the first start works', out)

    # the port question, typed at a keyboard (start.sh asks only when its input is a terminal)
    if os.name == 'nt':
        if SHNAME == SHELLS[0][0]:
            skip('D the port question answered at a keyboard (y, Enter, n, no answer, sudo refuses, no sudo): Python can make the terminal '
                 'for it on Linux and macOS only')
    else:
        d_ask = sandbox(extra=SUDO_STANDIN)
        put(d_ask / 'portfile', '1024\n')
        start(d_ask)
        for typed, runs, word, name in (('y\n', True, 'Done.', 'y'), ('\n', True, 'Done.', 'Enter alone'), ('n\n', False, 'Skipped', 'n'),
                                        ('\x04', False, 'Skipped', 'nothing (the input ends)')):
            code, out, log = start_typed(d_ask, typed)
            ran = 'sudo sysctl -q -w net.ipv4.ip_unprivileged_port_start=1004' in log and 'sudo tee /etc/sysctl.d/90-astraxo.conf' in log
            check(code == 0 and STARTED in out and 'Run them now? [Y/n]' in out and word in out and ran == runs and ('sudo' in log) == runs,
                  'the port question, answered with %s: %s' % (name, 'both commands run through sudo, then the editor starts' if runs else 'sudo is not run, the editor starts'),
                  (out, log))
        code, out, log = start_typed(d_ask, 'y\n', FAKE_SUDO_FAILS='1')
        check(code == 0 and STARTED in out and 'That did not work' in out and 'sudo tee' not in log,
              'the port question, and sudo refuses (a wrong password): said, the setting file is not written, the editor still starts', (out, log))
        d_nosudo = sandbox()
        put(d_nosudo / 'portfile', '1024\n')
        start(d_nosudo)
        code, out, log = start_typed(d_nosudo, '')
        check(code == 0 and STARTED in out and 'sudo was not found here' in out and 'Run them now' not in out,
              'a terminal, but no sudo on the system: says how to do it as root, asks nothing', (out, log))

# ---- D2. tools/build_unix.sh, run for real against stand-ins: the command line PyInstaller would get ----
BUILD_PY = r'''#!/bin/sh
# stand-in for python3 and .venv/bin/python: notes what it is asked; "-m PyInstaller" writes its arguments, one a line
echo "${0##*/} $*" >> "$FAKE_LOG"
if [ "$1" = "-c" ]; then
  case "$2" in *"import pip"*) [ "${FAKE_NO_PIP:-0}" = "1" ] && exit 1; exit 0 ;; esac
  [ "${FAKE_PY_OLD:-0}" = "1" ] && exit 1
  exit 0
fi
if [ "$1" = "-m" ] && [ "$2" = "venv" ]; then
  mkdir -p "$3/bin" && cp "$0" "$3/bin/python"
  exit $?
fi
if [ "$1" = "-m" ] && [ "$2" = "PyInstaller" ]; then
  for a in "$@"; do printf '%s\n' "$a"; done > "$FAKE_ARGS"
  mkdir -p build_out/dist/GTA6SaveEditor build_out/dist/GTA6SaveEditor.app/Contents
fi
exit 0
'''
NOTE = '#!/bin/sh\necho "%s $*" >> "$FAKE_LOG"\nexit 0\n'
BUILD_DATA = [tuple(x.split(':', 1)) for x in md.group(1).split()] if md else []


def build_sandbox():
    """A stand-in source tree (every data file of the list, empty) in a folder with a space in its name, and fakebin."""
    d = Path(tempfile.mkdtemp(dir=TMP, prefix='sb build '))
    (d / 'tools').mkdir()
    shutil.copyfile(ROOT / 'tools' / 'build_unix.sh', d / 'tools' / 'build_unix.sh')
    for name in ('build_mac.sh', 'build_linux.sh'):
        shutil.copyfile(ROOT / name, d / name)
    put(d / 'requirements.txt', 'cryptography\n')
    for src, _ in BUILD_DATA:
        if '*' not in src:
            f = d / src
            if (ROOT / src).is_dir():
                f.mkdir(parents=True, exist_ok=True)
            else:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text('')
    tools = {'python3': BUILD_PY, 'uname': '#!/bin/sh\ncase "$1" in -m) echo x86_64 ;; *) echo "${FAKE_OS:-Linux}" ;; esac\n'}
    tools.update({n: NOTE % n for n in ('tar', 'plutil', 'codesign', 'ditto', 'objdump')})
    tools.update({n: '#!/bin/sh\nfor d in /usr/bin /bin; do [ -x "$d/%s" ] && exec "$d/%s" "$@"; done\nexit 127\n' % (n, n)
                  for n in ('dirname', 'rm', 'mkdir', 'cp', 'sed', 'head', 'grep')})
    (d / 'fakebin').mkdir()
    for name, body in tools.items():
        f = d / 'fakebin' / name
        f.write_bytes(body.encode('ascii'))
        f.chmod(0o755)
    return d


def build(d, script, system, **env):
    e = dict(os.environ)
    e.pop('PYTHON', None)
    e.update(PATH=str(d / 'fakebin'), FAKE_LOG=str(d / 'fake.log'), FAKE_ARGS=str(d / 'args.txt'), FAKE_OS=system,
             HOME=str(d / 'home'))            # a home folder of the sandbox: the build looks there for a built app that runs
    e.update(env)
    for f in ('fake.log', 'args.txt'):
        put(d / f, '')
    r = subprocess.run([SHELL, str(d / script)], cwd=str(TMP), env=e, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    return r.returncode, r.stdout + r.stderr, (d / 'fake.log').read_text(), (d / 'args.txt').read_text().split('\n')[:-1]


for SHNAME, SHELL in SHELLS if BUILD_DATA and unix else []:
    PREFIX = '[%s] ' % SHNAME
    d = build_sandbox()
    for script, system in (('build_linux.sh', 'Linux'), ('build_mac.sh', 'Darwin')):
        code, out, log, args = build(d, script, system)
        head = ['-m', 'PyInstaller', 'engine/main.py', '--name', 'GTA6SaveEditor', '--windowed', '--onedir', '--noconfirm', '--clean',
                '--distpath', 'build_out/dist', '--workpath', 'build_out/work', '--specpath', 'build_out', '--paths']
        check(code == 0 and args[:len(head)] == head and args[len(head)].endswith('/engine') and 'sb build ' in args[len(head)],
              '%s: PyInstaller is called for engine/main.py, from a folder with a space in its name' % script, (code, out[-300:], args[:18]))
        data = [args[i + 1] for i, a in enumerate(args) if a == '--add-data']
        root = args[len(head)][:-len('/engine')] if len(args) > len(head) else ''
        check(data == ['%s/%s:%s' % (root, s, t_) for s, t_ in BUILD_DATA] and len(data) == len(unix_data) and any('*.webp:' in x for x in data),
              '%s: all %d data entries reach PyInstaller, each as <folder>/<file>:<place>, the * patterns untouched' % (script, len(data)), data[:4])
        check([args[i + 1] for i, a in enumerate(args) if a == '--hidden-import'] == mh.group(1).split()
              and [args[i + 1] for i, a in enumerate(args) if a == '--collect-all'] == ['cryptography']
              and [args[i + 1] for i, a in enumerate(args) if a == '--exclude-module'] == ['PIL'],
              '%s: the built-in modules and cryptography, as listed; Pillow left out' % script)
        check('python3 -m venv .venv' in log or '-m venv' not in log, '%s: .venv is made once' % script, log)
        check('-m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller' in log, '%s: requirements.txt and PyInstaller are installed' % script, log)
        if system == 'Linux':
            check('--osx-bundle-identifier' not in args and 'tar -czf build_out/dist/GTA6SaveEditor-linux-x86_64.tar.gz -C build_out/dist GTA6SaveEditor' in log
                  and 'codesign' not in log and 'plutil' not in log, 'build_linux.sh: packs GTA6SaveEditor-linux-<cpu>.tar.gz, no Mac steps', log)
        else:
            check(args[-2:] == ['--osx-bundle-identifier', 'io.github.coreylyu76.gta6saveeditor'] and 'tar ' not in log
                  and 'plutil -replace LSUIElement -bool true build_out/dist/GTA6SaveEditor.app/Contents/Info.plist' in log
                  and 'plutil -replace NSLocalNetworkUsageDescription -string Finds your PS5' in log
                  and 'codesign --force --deep --sign - build_out/dist/GTA6SaveEditor.app' in log
                  and 'ditto -c -k --keepParent build_out/dist/GTA6SaveEditor.app build_out/dist/GTA6SaveEditor-mac.zip' in log,
                  'build_mac.sh: bundle id, no Dock icon, the Local Network text, signed for this Mac, zipped', (args[-2:], log))
    (d / 'engine' / 'unlocks.json').unlink()
    code, out, log, args = build(d, 'build_linux.sh', 'Linux')
    check(code == 1 and 'BUILD FAILED: engine/unlocks.json is missing' in out and not args and 'tar' not in log,
          'a data file is missing: the build stops and names it, nothing is built', (code, out[-300:]))
    d = build_sandbox()
    code, out, log, args = build(d, 'build_linux.sh', 'Linux', FAKE_PY_OLD='1')
    check(code == 1 and 'BUILD FAILED: Python 3.11 or newer was not found' in out and not args and not (d / '.venv').exists(),
          'only an old Python: the build stops and says so, makes nothing', (code, out[-300:], log))
    shutil.copyfile(d / 'fakebin' / 'python3', d / 'fakebin' / 'mypython')
    (d / 'fakebin' / 'mypython').chmod(0o755)
    code, out, log, args = build(d, 'build_linux.sh', 'Linux', PYTHON='mypython')
    check(code == 0 and 'mypython -m venv .venv' in log and len(args) > 80, 'PYTHON=... names the Python to build with', (code, out[-300:], log[:300]))
    code, out, log, args = build(d, 'build_linux.sh', 'Linux', FAKE_PY_OLD='1')
    check(code == 1 and 'the Python in .venv is older than 3.11' in out and not args, 'a .venv with an old Python: the build stops and says so', (code, out[-300:]))
    (d / 'fakebin' / 'objdump').unlink()
    code, out, log, args = build(d, 'build_linux.sh', 'Linux')
    check(code == 1 and 'objdump' in out and 'binutils' in out and not args and log == '', 'Linux without objdump: the build stops first and names the package binutils', (code, out[-300:]))
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin')
    check(code == 0 and len(args) > 80 and 'PYTHON is not used' not in out, 'macOS needs no objdump', (code, out[-300:]))
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin', PYTHON='python3.99')
    check(code == 0 and len(args) > 80 and 'PYTHON is not used' in out and 'python3.99' not in log,
          'PYTHON=... with a .venv that is there already: the build says that it is not used', (code, out[-400:], log[:300]))
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin', FAKE_NO_PIP='1')
    check(code == 1 and 'the .venv folder is broken' in out and not args, 'a .venv whose Python finds no pip: the build stops and says so', (code, out[-300:]))
    d = build_sandbox()
    (d / '.venv' / 'lib').mkdir(parents=True)        # a .venv whose Python is gone (a system upgrade took it away)
    put(d / '.venv' / 'lib' / 'left-over', '')
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin')
    check(code == 0 and len(args) > 80 and 'python3 -m venv .venv' in log and not (d / '.venv' / 'lib' / 'left-over').exists(),
          'a .venv whose Python is gone: taken away and made new, then the build runs', (code, out[-300:], log[:300]))
    (d / 'fakebin' / 'curl').write_bytes(CURL_STANDIN.encode('ascii'))
    (d / 'fakebin' / 'curl').chmod(0o755)
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin', FAKE_RUNNING='1')
    check(code == 1 and 'BUILD FAILED: the editor is running' in out and not args and 'python' not in log,
          'the editor is running: the build stops before it makes, installs or writes anything', (code, out[-300:], log[:300]))
    (d / 'data').mkdir()
    put(d / 'data' / 'running.json', json.dumps({'pid': 4242, 'port': 46700, 'mode': 'standalone'}))
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin', FAKE_RUNNING_PORT='46700')
    check(code == 1 and 'BUILD FAILED: the editor is running' in out and not args and 'python' not in log,
          'the editor runs from this folder on another port (data/running.json): the build stops too', (code, out[-300:], log[:300]))
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin')
    check(code == 0 and len(args) > 80 and '-m pip install' in log, 'no editor answers (data/running.json is an old one): the build runs', (code, out[-300:], log[:300]))
    # the app that was built here keeps its data, and the port it runs on, in the user's home folder
    for where, port in (('GTA6SaveEditor', 46711), ('Library/Application Support/GTA6SaveEditor', 46712)):
        (d / 'home' / where).mkdir(parents=True)
        put(d / 'home' / where / 'running.json', json.dumps({'pid': 4242, 'port': port, 'mode': 'standalone'}))
        code, out, log, args = build(d, 'build_mac.sh', 'Darwin', FAKE_RUNNING_PORT=str(port))
        check(code == 1 and 'BUILD FAILED: the editor is running' in out and not args and 'python' not in log,
              'the built app runs on another port (running.json in ~/%s): the build stops too' % where, (code, out[-300:], log[:300]))
    code, out, log, args = build(d, 'build_mac.sh', 'Darwin', FAKE_RUNNING_PORT='46799')
    check(code == 0 and len(args) > 80, 'an editor on a port that no running.json names does not stop the build (only noted ports are asked)', (code, out[-300:], log[:300]))
PREFIX = ''

# ================= E. the guides say what the files do =================
print('---- E. guides')
start_sh = text_of('start.sh')
SYSCTL, CONF = 'net.ipv4.ip_unprivileged_port_start=1004', '/etc/sysctl.d/90-astraxo.conf'
check(SYSCTL in start_sh and SYSCTL in app.LINUX_PORTS and CONF in start_sh, 'start.sh and the editor name the same Linux setting')
for name in ('LINUX.md', 'MACOS.md'):
    f = ROOT / 'docs' / name
    text = f.read_text('utf-8') if f.is_file() else ''
    scripts = set(re.findall(r'\./((?:tools/)?[A-Za-z_]+\.(?:sh|command))', text))
    check(text and scripts and all((ROOT / s).is_file() for s in scripts), 'docs/%s: every script it names is in the tree (%s)' % (name, ', '.join(sorted(scripts))))
    check('127.0.0.1:%d' % 46606 in text and 'GarlicSaves' in text, 'docs/%s: names the page address and the GarlicSaves step' % name)
linux_md = (ROOT / 'docs' / 'LINUX.md').read_text('utf-8') if (ROOT / 'docs' / 'LINUX.md').is_file() else ''
check(SYSCTL in linux_md and CONF in linux_md and '1004-1005/tcp' in linux_md and '1006/udp' in linux_md,
      'docs/LINUX.md: the same port setting as start.sh, and the firewall ports')
macos_md = (ROOT / 'docs' / 'MACOS.md').read_text('utf-8') if (ROOT / 'docs' / 'MACOS.md').is_file() else ''
for words in ('Update skipped', 'The install did not finish', 'Do not start the editor with sudo', 'The last update was cut off',
              'This copy of the editor does not update itself'):
    check(words in start_sh and words in linux_md and words in macos_md, 'both guides name what start.sh says: "%s"' % words)
for words in ('The update could not be finished here', 'git is at work in this folder', 'git checkout -- .'):
    check(words in start_sh and words in linux_md and words in macos_md, 'both guides name what start.sh says: "%s"' % words)
check('git does not work here' in start_sh and 'git does not work here' in macos_md and 'xcode-select --install' in start_sh
      and macos_md.count('xcode-select --install') >= 2, 'docs/MACOS.md names what start.sh says when git needs Apple\'s developer tools, and the same command')
check('see Updates in $GUIDE' in start_sh and '\n## 8. Updates\n' in linux_md and '\n## 7. Updates\n' in macos_md,
      'the guides have the "Updates" part that start.sh points to')
check('No folder dialog could be opened' in app.LINUX_NO_DIALOG and 'No folder dialog could be opened' in linux_md,
      'docs/LINUX.md names the editor\'s words for a folder dialog that cannot open')
for name, text, folder in (('LINUX.md', linux_md, 'astraxo'), ('MACOS.md', macos_md, 'astraxo-mac')):
    check('git clone https://github.com/jazzbuzz/astraxo-gta6-save-editor ~/Projects/%s\n' % folder in text
          and 'mv ~/Projects/%s-old/data ~/Projects/%s/data' % (folder, folder) in text and 'Download ZIP' in text,
          'docs/%s: how to make a fresh copy and keep the data folder, and that a ZIP download does not update' % name)
    asks = 'Is there a folder `~/Projects/%s-old` already?' % folder
    check(asks in text and text.index(asks) < text.index('mv ~/Projects/%s ~/Projects/%s-old\n' % (folder, folder)),
          'docs/%s: before the fresh copy it asks whether the -old folder is there already (mv would put the copy INTO it)' % name)
    check('mv ~/Projects/%s-old ~/Projects/%s\n' % (folder, folder) in text and 'mv ~/Downloads/astraxo-gta6-save-editor-main/data ~/Projects/%s/data\n' % folder in text
          and 'only when the editor in the new copy shows your GarlicSaves key and your PS5' in text,
          'docs/%s: the fresh copy also says what to do when git clone fails, for a copy in another folder, and when the old folder may go' % name)
    check('rm -rf .venv' not in text and '`rm -rf` command that the message shows' in text and 'rm -rf \\"$PWD/.venv\\"' in start_sh,
          'docs/%s: no rm -rf without its folder; the guide points to the command of the message, which has the whole path' % name)
    check('the next start finishes it, or tells you what to do.' in ' '.join(text.split()),
          'docs/%s: a cut-off update is finished by the next start, "or tells you what to do"' % name)

# ================= F. the page server answers (in this process, on a spare loopback port the system picks) =================
print('---- F. the editor page is served')
import threading, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d' % srv.server_address[1]
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(path):
    try:
        with opener.open(BASE + path, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


try:
    code, body = get('/api/ping')
    j = json.loads(body) if code == 200 else {}
    check(j.get('app') == 'gta6-save-editor' and j.get('version') == app.VERSION, '/api/ping: the editor answers with its version (%s)' % j.get('version'), (code, body[:200]))
    code, body = get('/')
    check(code == 200 and b'<html' in body.lower() and b'app.js' in body, 'the page itself is served', (code, body[:200]))
    lost = ['%s -> %d' % (r, c) for r, c in ((r, get('/' + r.lstrip('./'))[0]) for r in refs) if c != 200]
    check(not lost, 'every file the page loads is served under the name the page asks for (%d files)' % len(refs), lost)
    code, body = get('/api/state')
    st = json.loads(body) if code == 200 else None
    check(isinstance(st, dict) and 'console' in st and 'job' in st, '/api/state: the page gets its state', (code, body[:300]))
finally:
    srv.shutdown()
    srv.server_close()

# ================= G. Ctrl+C in the terminal stops the editor cleanly (the way to stop a source run) =================
print('---- G. stopping with Ctrl+C')
STOPPER = """
import sys, types
sys.path.insert(0, sys.argv[1])
import main                                     # engine/main.py: only its functions, nothing starts
fake = types.ModuleType('app')                  # stands in for the engine: main() ends the way the test asks
fake.DATA = sys.argv[2]
def fake_main():
    raise {'ctrl-c': KeyboardInterrupt, 'error': RuntimeError('test: the engine failed')}[sys.argv[3]]
fake.main = fake_main
sys.modules['app'] = fake
main._engine()
"""
for how, want_code in (('ctrl-c', 0), ('error', 1)):
    data = Path(tempfile.mkdtemp(dir=TMP))
    env = dict(os.environ, TEMP=str(data), TMP=str(data))
    r = subprocess.run([sys.executable, '-I', '-c', STOPPER, str(HERE), str(data), how], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=env, timeout=60)
    crash = data / 'logs' / 'engine-crash.log'
    if how == 'ctrl-c':
        check(r.returncode == 0 and 'Traceback' not in r.stderr and 'stopped' in r.stderr and not crash.exists(),
              'Ctrl+C: exit 0, one line "stopped", no traceback and no crash log', (r.returncode, r.stderr[-300:], crash.exists()))
    else:
        text = crash.read_text('utf-8') if crash.exists() else ''
        check(r.returncode == 1 and 'stopped by an error' in text and 'Traceback' in r.stderr,
              'a real error still ends with exit 1, the traceback and a crash log (unchanged)', (r.returncode, r.stderr[-300:], text[-200:]))

# The built Linux app gives the programs it starts (curl, the browser, the folder dialog) the system's libraries again
# (2026-12-12): PyInstaller's starter put the app's own folder in LD_LIBRARY_PATH and kept the old value in ..._ORIG
msrc = (HERE / 'main.py').read_text('utf-8')
lib_blocks = [n for n in ast.parse(msrc).body if isinstance(n, ast.If) and 'LD_LIBRARY_PATH' in ast.get_source_segment(msrc, n)]


def libpath(frozen, platform, env):
    env = dict(env)
    exec(ast.get_source_segment(msrc, lib_blocks[0]), {'FROZEN': frozen, 'sys': types.SimpleNamespace(platform=platform),
                                                       'os': types.SimpleNamespace(environ=env)})
    return env


SET = {'LD_LIBRARY_PATH': '/opt/app/_internal:/usr/local/lib', 'LD_LIBRARY_PATH_ORIG': '/usr/local/lib', 'HOME': '/home/u'}
check(len(lib_blocks) == 1 and libpath(True, 'linux', SET) == dict(SET, LD_LIBRARY_PATH='/usr/local/lib'),
      'the built Linux app: the programs it starts get the LD_LIBRARY_PATH from before the start', lib_blocks and libpath(True, 'linux', SET))
if lib_blocks:
    check(libpath(True, 'linux', {'LD_LIBRARY_PATH': '/opt/app/_internal', 'HOME': '/home/u'}) == {'HOME': '/home/u'},
          'the built Linux app: none was set before the start -> none for the programs it starts')
    check(libpath(False, 'linux', SET) == SET and libpath(True, 'darwin', SET) == SET and libpath(True, 'win32', SET) == SET,
          'run from source, the Mac app and Windows: nothing is changed')

# The GitHub workflow (2026-12-12): Mac and Linux apps are added to a release, and only then. The Windows app's own
# download (AstraXoGta6Editor-<version>.zip: the GTA app's updater and tools/get_app.ps1 look for that name) is never one
# of them, so no Windows user is ever given a Mac or Linux file.
wf = text_of('.github/workflows/platforms.yml')
jobs = re.split(r'(?m)^  (?=[a-z]+:\n)', wf.split('\njobs:\n', 1)[-1])
rel = next((j for j in jobs if j.startswith('release:')), '')
check(re.search(r'(?m)^on:\n(?:  .*\n)*  release:\n    types: \[published\]$', wf) and re.search(r'(?m)^permissions:\n  contents: read$', wf)
      and "if: github.event_name == 'release'" in rel and 'needs: [run, build]' in rel and wf.count('contents: write') == 1
      and 'contents: write' in rel, 'workflow: the release job runs for a published release only, after every check, and only it may '
      'add files (the rest of the workflow reads only)', rel[:300])
check('persist-credentials: false' in rel and 'overwrite: true' in wf,
      'workflow: the release job does not keep its token in .git, and "Re-run all jobs" may make the same build artifact again', rel[:300])
names = re.findall(r'"up/([^"]+)"', rel)
check(len(names) == 3 and all(n.startswith('GTA6SaveEditor-$v-') for n in names) and not any(n.lower().startswith('astraxo') for n in names)
      and 'gh release upload "$TAG" up/* --clobber' in rel,
      'workflow: the three files are named GTA6SaveEditor-<version>-..., never like the Windows app\'s download', names)
check(all(('file: %s' % f) in wf for f in ('linux-x86_64', 'mac-apple-chip', 'mac-intel')) and 'name: GTA6SaveEditor-${{ matrix.file }}' in wf
      and all(('dl/GTA6SaveEditor-%s/' % f) in rel for f in ('linux-x86_64', 'mac-apple-chip', 'mac-intel')),
      'workflow: one build each for Linux, a Mac with an Apple chip and a Mac with an Intel chip, and each is what the release job takes')
for n in names:     # the guides name the very files the release job adds (the Mac guide the two Mac ones, the Linux guide the other)
    guide = macos_md if '-mac-' in n else linux_md
    check(n.replace('$v', '<version>') in guide, 'docs/%s names the release file %s' % ('MACOS.md' if guide is macos_md else 'LINUX.md', n))
check('tar -xzf ~/Downloads/GTA6SaveEditor-*-linux-x86_64.tar.gz -C ~/Apps' in linux_md and '~/Apps/GTA6SaveEditor/GTA6SaveEditor\n' in linux_md,
      'docs/LINUX.md: the unpack line takes the release file, and the start line the program in it')
uses = re.findall(r'(?m)^\s*- uses: (\S+)(.*)$', wf)
check(uses and all(re.fullmatch(r'actions/[a-z-]+@[0-9a-f]{40}', u) and re.fullmatch(r' # v\d+\.\d+\.\d+', c) for u, c in uses),
      'workflow: every action is pinned to a full commit id, with its version beside it (as in the public workflows)', uses)

print('%d passed, %d failed, %d skipped' % (ok, bad, len(SKIPPED)))
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if bad else 0)
