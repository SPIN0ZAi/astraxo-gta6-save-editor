"""Only programs of the user who runs the editor may use its page and its GarlicSaves relay (engine/same_user.py, 2026-12-12).

A  the Linux table's addresses as the kernel writes them (IPv4, IPv6, IPv4 in IPv6 form)
L  Linux: who owns the program's end of the connection (a made-up /proc/net folder); tables that cannot be read
W  Windows: the user and session of the process that created the program's end (made-up rows, users, sessions); the
   real table reader with a stand-in for GetExtendedTcpTable
S  allowed() and owner_ok(): no socket, GSE_ANY_USER, a connection that is gone; server_ok(): the program at the other
   end of this program's own connection
R  this PC (Windows): the real table, users and sessions, real loopback connections
P  the ports: same_user.Server's address and port are its alone on Windows; a restart binds at once
H  the real app.H on 127.0.0.1 with a free port (through same_user.Server): this user gets in; another user gets 403
   "other_user" (and nothing runs); Astra XO's copy (its token) is not checked; the phone door keeps its own check;
   the editor's two servers are same_user.Server; already_running(), also with another user's program on the port
   (never asked or opened); the idle timeout
G  the real garlic.OracleRelay with a stand-in GarlicSaves: a key only for this user's programs, GSE_ANY_USER or not
Nothing leaves this PC: servers on 127.0.0.1 with free ports only (never 46606 or 1004-1006), no PS5, no network; its
made-up folders are removed at the end.
Run: python -I engine/test_same_user.py"""
import atexit, builtins, errno, io, json, os, shutil, socket, struct, sys, tempfile, threading, time, urllib.error, urllib.request
os.environ.pop('AXO_PS5_TOKEN', None)                    # a source run: no Astra XO key, never one from the shell
os.environ.pop('GSE_ANY_USER', None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import same_user as su

PASS, FAIL = [], []
def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, detail)


TMP = tempfile.mkdtemp(prefix='su-test-')
atexit.register(shutil.rmtree, TMP, True)


def kaddr(ip, port):
    """An address as the kernel writes it in /proc/net/tcp*: each 32-bit word in this CPU's byte order, then the port."""
    raw = socket.inet_pton(socket.AF_INET6 if ':' in ip else socket.AF_INET, ip)
    return ''.join('%08X' % struct.unpack('=I', raw[i:i + 4])[0] for i in range(0, len(raw), 4)) + ':%04X' % port


def kline(n, local, remote, state, uid, inode=None):
    """A row as the kernel writes it. A TIME_WAIT left-over has inode 0, as in the kernel; a live socket an inode of its own."""
    if inode is None:
        inode = 0 if state == su.TIME_WAIT else 100000 + n
    return ('%4d: %s %s %02X 00000000:00000000 00:00000000 00000000 %5d        0 %d 1 0000000000000000 20 4 30 10 -1'
            % (n, kaddr(*local), kaddr(*remote), state, uid, inode))


HEAD = '  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode'
SRV, CLI = ('127.0.0.1', 46606), ('127.0.0.1', 51234)
ME, OTHER = 1000, 1001


def fake_proc(tcp, tcp6=None):
    d = tempfile.mkdtemp(dir=TMP)
    os.makedirs(os.path.join(d, 'net'))
    for name, rows in (('tcp', tcp), ('tcp6', tcp6)):
        if rows is not None:
            with open(os.path.join(d, 'net', name), 'w', encoding='ascii') as f:
                f.write('\n'.join([HEAD] + [kline(i, *r) for i, r in enumerate(rows)]) + '\n')
    return d


# ---- A: the kernel's address text ----
check(su.proc_addr(kaddr('127.0.0.1', 46606)) == ('127.0.0.1', 46606), 'A1 IPv4 and port back from the kernel text')
if sys.byteorder == 'little':
    check(su.proc_addr('0100007F:B60E') == ('127.0.0.1', 46606), 'A2 "0100007F:B60E" (as a PC with an Intel or AMD CPU writes it) is 127.0.0.1:46606')
check(su.proc_addr(kaddr('::ffff:127.0.0.1', 51234)) == ('127.0.0.1', 51234), 'A3 IPv4 in IPv6 form (a dual-stack socket) comes back as IPv4')
check(su.proc_addr(kaddr('::1', 80)) == ('::1', 80), 'A4 an IPv6 address stays IPv6')
for bad in ('0100007F', '00007F:B60E', 'XYZ:1'):
    try:
        su.proc_addr(bad); ok = False
    except (ValueError, struct.error):
        ok = True
    check(ok, 'A5 %r is refused as an address' % bad)

# ---- L: Linux ----
E, TW, FIN_WAIT2 = 1, su.TIME_WAIT, 5                     # ESTABLISHED, TIME_WAIT, FIN_WAIT2
mine_srv = (SRV, CLI, E, ME)                              # the server's own end of the connection: always ours
def lin(tcp, tcp6=None, uids=frozenset({ME})):
    return su.linux_allowed(CLI, SRV, proc=fake_proc(tcp, tcp6), uids=uids)
check(lin([mine_srv, (CLI, SRV, E, ME)]) is True, 'L1 the program\'s end belongs to this user: in')
check(lin([mine_srv, (CLI, SRV, E, OTHER)]) is False, 'L2 it belongs to another user: out')
check(lin([mine_srv, (CLI, SRV, E, 0)]) is False, 'L3 it belongs to root: out (any user can make some root daemons fetch an address)')
check(lin([mine_srv, (CLI, SRV, E, 0)], uids={0, ME}) is True, 'L4 root is in when this runs as root itself (sudo)')
check(lin([mine_srv]) is False, 'L5 only the server\'s own end is in the table (the program\'s end is gone): out')
check(lin([mine_srv, (CLI, SRV, TW, 0)]) is False and lin([mine_srv, (CLI, SRV, TW, 0)], uids={0, ME}) is False,
      'L6 a closed socket\'s left-over (TIME_WAIT, shown as root) never lets in, even when this runs as root')
check(lin([mine_srv, (CLI, SRV, TW, 0), (CLI, SRV, E, OTHER)]) is False and lin([(CLI, SRV, TW, 0), (CLI, SRV, E, ME)]) is True,
      'L7 next to a left-over, the live socket decides')
check(lin([(SRV, CLI, E, ME), (CLI, ('127.0.0.1', 9), E, ME), (('127.0.0.1', 9), SRV, E, ME), (CLI, SRV, E, OTHER)]) is False,
      'L8 only the exact connection counts (same port to another place, another port to the server)')
check(lin([mine_srv], tcp6=[(('::ffff:127.0.0.1', CLI[1]), ('::ffff:127.0.0.1', SRV[1]), E, ME)]) is True
      and lin([mine_srv], tcp6=[(('::ffff:127.0.0.1', CLI[1]), ('::ffff:127.0.0.1', SRV[1]), E, OTHER)]) is False,
      'L9 a dual-stack program socket is found in tcp6')
check(lin([mine_srv, (CLI, SRV, FIN_WAIT2, 0, 0)]) is False and lin([mine_srv, (CLI, SRV, FIN_WAIT2, 0, 0)], uids={0, ME}) is False,
      'L10 a program sent its request and closed at once: most kernels then name root as the owner (inode 0): out')
check(lin([mine_srv, (CLI, SRV, FIN_WAIT2, ME, 0)]) is False and lin([mine_srv, (CLI, SRV, FIN_WAIT2, ME)]) is True,
      'L11 an end no program holds any more never counts, even with this user\'s uid; a half-closed live one does')
d = fake_proc([mine_srv, (CLI, SRV, E, ME)])
with open(os.path.join(d, 'net', 'tcp'), 'a', encoding='ascii') as f:
    f.write('garbage line\n  9: zz:zz 00:00 01\n')
check(su.linux_allowed(CLI, SRV, proc=d, uids={ME}) is True, 'L12 lines that do not read are skipped')
check(su.linux_allowed(CLI, SRV, proc=tempfile.mkdtemp(dir=TMP), uids={ME}) is True,
      'L13 no /proc/net at all: nothing to check (as before)')
def emfile(path, *a, **k):
    raise OSError(errno.EMFILE, 'Too many open files', path)
def denied(path, *a, **k):
    raise PermissionError(errno.EACCES, 'Permission denied', path)
def tcp6_emfile(path, *a, **k):
    if path.endswith('tcp6'):
        raise OSError(errno.EMFILE, 'Too many open files', path)
    return builtins.open(path, *a, **k)
ok_proc = fake_proc([mine_srv, (CLI, SRV, E, ME)], tcp6=[])
try:                                                      # the module's open() replaced (a global of its own)
    su.open = emfile
    l14 = su.linux_allowed(CLI, SRV, proc=ok_proc, uids={ME})
    su.open = tcp6_emfile
    l15 = su.linux_allowed(CLI, SRV, proc=ok_proc, uids={ME})
    su.open = denied
    l16 = su.linux_allowed(CLI, SRV, proc=ok_proc, uids={ME})
finally:
    del su.open
check(l14 is False, 'L14 the tables are there but cannot be opened now (EMFILE: another user used up the editor\'s open files): out')
check(l15 is False, 'L15 one of them cannot be opened now: out')
check(l16 is True, 'L16 this system lets no program read them (a locked /proc/net): nothing to check, as before')
had = hasattr(os, 'geteuid'); old = getattr(os, 'geteuid', None)
saved_env = {k: os.environ.get(k) for k in ('SUDO_UID', 'PKEXEC_UID')}
try:
    os.environ['SUDO_UID'] = '1000'; os.environ.pop('PKEXEC_UID', None)
    os.geteuid = lambda: 1000
    a = su.my_uids()
    os.geteuid = lambda: 0
    b = su.my_uids()
    os.environ['SUDO_UID'] = 'x'
    c = su.my_uids()
finally:
    if had:
        os.geteuid = old
    else:
        del os.geteuid
    for k, v in saved_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
check(a == {1000} and b == {0, 1000} and c == {0}, 'L17 my_uids: this user; when run as root under sudo also the user who ran it', (a, b, c))
def lin_server_end(rows):                                 # server_ok asks with the roles turned: there SRV, the other end CLI
    return su.linux_allowed(SRV, CLI, proc=fake_proc(rows), uids={ME})
check(lin_server_end([(CLI, SRV, E, ME), (SRV, CLI, E, ME)]) is True and lin_server_end([(CLI, SRV, E, ME), (SRV, CLI, E, OTHER)]) is False
      and lin_server_end([(CLI, SRV, E, ME), (SRV, CLI, E, ME, 0)]) is False,
      'L18 the server\'s end of a connection (server_ok): this user\'s server took it: in; another user\'s: out; not taken yet (inode 0): not yet')

# ---- W: Windows ----
ME_SID, OTHER_SID = 'S-1-5-21-1-2-3-1001', 'S-1-5-21-1-2-3-1002'
def win(rows, sessions, users=None, mine=1, me=ME_SID):
    """windows_allowed with made-up sessions and users ({pid: value}; an exception value is raised)."""
    s, u = dict(sessions), dict(users or {})
    s[os.getpid()], u[os.getpid()] = mine, me
    def get(d):
        def f(pid):
            v = d.get(pid)
            if isinstance(v, Exception):
                raise v
            return v
        return f
    return su.windows_allowed(CLI, SRV, rows=rows, session_of=get(s), user_of=get(u))
srv_row = (SRV, CLI, os.getpid())
row = [srv_row, (CLI, SRV, 4242)]
check(win(row, {4242: 1}, {4242: ME_SID}) is True, 'W1 this user\'s program on this desktop: in')
check(win(row, {4242: 1}) is True, 'W2 a program on this desktop whose user Windows does not show (e.g. the user\'s own, run as admin): in')
check(win(row, {4242: 0}, {4242: ME_SID}) is True and win(row, {4242: 2}, {4242: ME_SID}) is True,
      'W3 this user\'s program in session 0 or another session (the user\'s own SSH login, scheduled task): in')
check(win(row, {4242: 2}) is False and win(row, {4242: 2}, {4242: OTHER_SID}) is False,
      'W4 a program on another user\'s desktop (fast user switching, Remote Desktop): out')
check(win(row, {4242: 0}) is False and win(row, {4242: 0}, {4242: OTHER_SID}) is False,
      'W5 in session 0 anything not this user\'s: another user\'s SSH login or scheduled task, Windows\' services: out')
check(win([srv_row, (CLI, SRV, 0)], {0: 0}) is False, 'W6 no process holds the program\'s end (pid 0): out')
check(win(row, {}) is False, 'W7 the process is gone (no session, no user): out')
check(win(row, {4242: OSError('denied')}) is False and win(row, {4242: 1}, {4242: OSError('denied')}) is False,
      'W8 asking about it fails: out')
check(win([srv_row], {}) is False, 'W9 only the server\'s own end is in the table: out')
check(win([srv_row, (CLI, ('127.0.0.1', 9), 4242), (('127.0.0.1', 9), SRV, 4242)], {4242: 1}, {4242: ME_SID}) is False,
      'W10 only the exact connection counts')
check(win(row, {4242: 0}, mine=0) is False and win(row, {4242: 0}, {4242: ME_SID}, mine=0) is True
      and win(row, {4242: 1}, {4242: ME_SID}, mine=0) is True and win(row, {4242: 1}, mine=0) is False,
      'W11 the editor itself in session 0 (started over SSH, a task): only this user\'s programs, not all of session 0')
check(win(row, {4242: 1}, {4242: OTHER_SID}, me=None) is True and win(row, {4242: 2}, me=None) is False,
      'W12 this user\'s own SID unknown: the desktop session still decides')
old_rows = su.win_rows
def no_function(port=None):
    raise AttributeError('function GetExtendedTcpTable not found')
try:
    su.win_rows = lambda port=None: None                  # this Windows cannot give the table
    w13a = su.windows_allowed(CLI, SRV, session_of=lambda pid: 1, user_of=lambda pid: None)
    su.win_rows = no_function                             # nor has the function
    w13b = su.windows_allowed(CLI, SRV, session_of=lambda pid: 1, user_of=lambda pid: None)
finally:
    su.win_rows = old_rows
w13c = win(row, {4242: 2}, mine=None)                     # this process's own session is not known
check(w13a is True and w13b is True and w13c is True,
      'W13 no table on this Windows, or this process\'s own session not known: nothing to check (as before)', (w13a, w13b, w13c))
if su.WINDOWS:                                            # the real reader, with a stand-in for GetExtendedTcpTable
    api = su._win_api()
    real_table = api['table']
    def growing(buf, psize, *a):
        psize._obj.value += 100000                        # the table outgrew the room given, every time
        return 122
    def answer(rc):
        return lambda buf, psize, *a: rc
    got = {}
    try:
        for name, fn in (('growing', growing), ('8', answer(8)), ('50', answer(50)), ('87', answer(87))):
            api['table'] = fn
            got[name] = (su.win_rows(), su.windows_allowed(CLI, SRV, session_of=lambda pid: 1, user_of=lambda pid: ME_SID))
    finally:
        api['table'] = real_table
    check(got['growing'] == ([], False), 'W14 a table that keeps growing faster than it can be read (connections opened in bulk): out', got)
    check(got['8'] == ([], False), 'W15 any other error (8: not enough memory, which a user could bring about): out', got)
    check(got['50'] == (None, True) and got['87'] == (None, True), 'W16 50 or 87 (this Windows has no such table): nothing to check, as before', got)

# ---- S: allowed() and owner_ok() ----
check(su.allowed(None, CLI) is True, 'S1 no socket (a test\'s stand-in request): nothing to check')
class Gone:
    def getsockname(self):
        raise OSError('closed')
check(su.allowed(Gone(), CLI) is False and su.owner_ok(Gone(), CLI) is False, 'S2 a connection whose socket is gone: out')
class Sock:
    def getsockname(self):
        return SRV
calls = []
old_l, old_w, old_off = su.linux_allowed, su.windows_allowed, su.OFF
try:
    su.linux_allowed = lambda c, s: calls.append(('linux', c, s)) or False
    su.windows_allowed = lambda c, s: calls.append(('windows', c, s)) or False
    r1 = su.allowed(Sock(), ('127.0.0.1', 51234, 0, 0))
    su.OFF = True
    r2 = su.allowed(Sock(), CLI)
    r3 = su.owner_ok(Sock(), CLI)
finally:
    su.linux_allowed, su.windows_allowed, su.OFF = old_l, old_w, old_off
want = [('linux' if su.LINUX else 'windows', CLI, SRV)] * 2 if (su.LINUX or su.WINDOWS) else []
check(calls == want and r1 is (not want) and r2 is True and r3 is (not want),
      'S3 this system\'s check gets (client, server) as (ip, port); GSE_ANY_USER=1 turns allowed() off, never owner_ok()',
      (calls, r1, r2, r3))
class Conn:                                               # this program's socket, connected to a server at SRV
    def getsockname(self):
        return CLI
    def getpeername(self):
        return SRV
asked = []
old_l, old_w, old_off, old_lin, old_win = su.linux_allowed, su.windows_allowed, su.OFF, su.LINUX, su.WINDOWS
try:
    answers = iter([False, False, True])
    def check_end(c, s):
        asked.append((c, s))
        return next(answers, True)
    su.linux_allowed = su.windows_allowed = check_end
    s4 = su.server_ok(Conn(), wait=2)
    su.linux_allowed = su.windows_allowed = lambda c, s: False
    t0 = time.monotonic(); s5 = su.server_ok(Conn(), wait=0.2); dt5 = time.monotonic() - t0
    su.OFF = True
    s6 = su.server_ok(Conn(), wait=0.2)
    su.OFF = False
    s7 = su.server_ok(Gone(), wait=0.2)
    su.LINUX = su.WINDOWS = False
    s8 = su.server_ok(Conn(), wait=0.2)
finally:
    su.linux_allowed, su.windows_allowed, su.OFF, su.LINUX, su.WINDOWS = old_l, old_w, old_off, old_lin, old_win
if su.LINUX or su.WINDOWS:
    check(s4 is True and len(asked) == 3 and asked[0] == (SRV, CLI),
          'S4 server_ok asks about the server\'s end (there the server, the other end this program), and waits for a yes', (s4, asked))
    check(s5 is False and 0.15 < dt5 < 2, 'S5 no yes within the wait: out', (s5, round(dt5, 2)))
check(s6 is True and s7 is False and s8 is True,
      'S6 server_ok: yes with GSE_ANY_USER=1; no for a connection that is gone; yes where nothing can be checked (macOS)', (s6, s7, s8))

# ---- R: this PC ----
if su.WINDOWS:
    srv = socket.socket(); srv.bind(('127.0.0.1', 0)); srv.listen(1)
    cli = socket.create_connection(srv.getsockname()); conn, caddr = srv.accept()
    try:
        rows = su.win_rows()
        mine = [r for r in rows or [] if r[0] == caddr and r[1] == srv.getsockname()]
        check(len(mine) == 1 and mine[0][2] == os.getpid(), 'R1 the real table names this process for the program\'s end', mine)
        only = su.win_rows(srv.getsockname()[1])
        check(mine[0] in only and all(r[1][1] == srv.getsockname()[1] for r in only) and len(only) < len(rows),
              'R2 with a port, only the connections to that port are read out', (len(only), len(rows)))
        check(su.allowed(conn, caddr) is True and su.owner_ok(conn, caddr) is True, 'R3 a real connection from this process: in')
        me = su.win_user(os.getpid())
        check((me or '').startswith('S-1-5-21-') and su.win_session(os.getpid()) == su.wts_sessions().get(os.getpid()) is not None,
              'R4 this process: its user from its token, its session both ways', (me and me[:9], su.win_session(os.getpid())))
        check(su.win_user(4) is None and su.win_session(4) == 0,
              'R5 the System process: no user shown to this user, session 0 (through the process list): it would be out')
        check(su.win_user(0x7ffffff0) is None and su.win_session(0x7ffffff0) is None, 'R6 a process that does not exist: no user, no session')
    finally:
        cli.close(); conn.close(); srv.close()
    srv = socket.socket(); srv.bind(('127.0.0.1', 0)); srv.listen(1)
    c6 = socket.socket(socket.AF_INET6); c6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
    c6.connect(('::ffff:127.0.0.1', srv.getsockname()[1])); conn, caddr = srv.accept()
    try:
        check(su.allowed(conn, caddr) is True, 'R7 a real dual-stack (IPv6 socket) connection from this process: in')
    finally:
        c6.close(); conn.close(); srv.close()
    srv = socket.socket(); srv.bind(('127.0.0.1', 0)); srv.listen(1)
    cli = socket.create_connection(srv.getsockname())
    try:
        t0 = time.monotonic(); ok = su.server_ok(cli); dt = time.monotonic() - t0
        check(ok is True and dt < 0.5, 'R8 server_ok, real: a server of this process is this user\'s at once (even before it took the connection)',
              (ok, round(dt, 3)))
    finally:
        cli.close(); srv.close()

# ---- P: the ports ----
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
class Ok(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b'ok')
def bind_second(port, opt=None):
    """Can another socket (here: of this process) bind 127.0.0.1:port as well?"""
    s = socket.socket()
    try:
        if opt is not None:
            s.setsockopt(socket.SOL_SOCKET, opt, 1)
        s.bind(('127.0.0.1', port))
        return True
    except OSError:
        return False
    finally:
        s.close()
check(issubclass(su.Server, ThreadingHTTPServer) and su.Server.allow_reuse_address is (not su.WINDOWS),
      'P1 same_user.Server: Python\'s threading HTTP server; SO_REUSEADDR off on Windows, on elsewhere (a restart binds while old connections wait)')
if su.WINDOWS:
    s = su.Server(('127.0.0.1', 0), Ok)
    try:
        tries = tuple(bind_second(s.server_address[1], o) for o in (None, socket.SO_REUSEADDR, socket.SO_EXCLUSIVEADDRUSE))
    finally:
        s.server_close()
    check(tries == (False, False, False), 'P2 Windows: no second program binds its address and port (plain, SO_REUSEADDR, exclusive)', tries)
    stock = ThreadingHTTPServer(('127.0.0.1', 0), Ok)
    shared = bind_second(stock.server_address[1], socket.SO_REUSEADDR)
    stock.server_close()
    print('info: Python\'s own HTTP server lets a second program bind its port here (SO_REUSEADDR): %s' % shared)
    sq = socket.socket(); sq.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); sq.bind(('127.0.0.1', 0)); sq.listen(1)
    try:
        su.Server(('127.0.0.1', sq.getsockname()[1]), Ok).server_close(); started = True
    except OSError:
        started = False
    finally:
        sq.close()
    check(started is False, 'P3 Windows: a program took the port first (SO_REUSEADDR): the server does not start there '
                            '(Python\'s own one did, and every connection went to that program)')
s = su.Server(('127.0.0.1', 0), Ok)
p = s.server_address[1]
threading.Thread(target=s.serve_forever, daemon=True).start()
try:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:%d/' % p, timeout=10) as r:
        got = r.read()
finally:
    s.shutdown(); s.server_close()
try:
    su.Server(('127.0.0.1', p), Ok).server_close(); again = True
except OSError as e:
    again = e
check(got == b'ok' and again is True, 'P4 it answers; once closed, a new one binds the same port at once (a restart)', (got, again))
s = su.Server(('127.0.0.1', 0), Ok)                      # 2026-12-16: a busy PC: for a moment the server gets to no connection
waiting, refused, answers = [], None, []
try:
    for _ in range(60):                                   # the page asks for some 40 files when it opens
        c = socket.socket(); c.settimeout(8)
        try:
            c.connect(s.server_address)
        except OSError as e:
            refused = '%s at connection %d' % (type(e).__name__, len(waiting) + 1); c.close()
            break
        waiting.append(c)
    threading.Thread(target=s.serve_forever, daemon=True).start()      # now it gets to them
    for c in waiting:
        c.settimeout(30); c.sendall(b'GET / HTTP/1.0\r\n\r\n')
    for c in waiting:
        data = b''
        while True:
            part = c.recv(4096)
            if not part:
                break
            data += part
        answers.append(data[-2:])
finally:
    for c in waiting:
        c.close()
    if waiting:
        s.shutdown()
    s.server_close()
check(refused is None and answers == [b'ok'] * 60,
      'P6 a busy moment: 60 connections at once wait for the server and each one is answered (none refused: the page misses no file)',
      (refused, len(answers)))

# ---- H: the real page server ----
import app
check(all('Server' in f.__code__.co_names and 'ThreadingHTTPServer' not in f.__code__.co_names for f in (app.main, app.phone_start)),
      'P5 the editor\'s page server (main) and its phone door (phone_start) are same_user.Server')
srv = su.Server(('127.0.0.1', 0), app.H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def ask(path, body=None):
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=None if body is None else json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json'} if body is not None else {})
    try:
        with op.open(req, timeout=10) as r:
            return r.status, r.headers.get('Content-Type'), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get('Content-Type'), e.read()

seen = []
real_allowed = su.allowed
def counting(result):
    def f(conn, client):
        seen.append(client)
        return result
    return f
ran = []
old_discover = app.discover
app.discover = lambda *a, **k: ran.append('discover') or []        # never the real network search, whatever happens
try:
    code, ctype, body = ask('/api/ping')
    check(code == 200 and json.loads(body).get('app') == 'gta6-save-editor', 'H1 this user\'s program (this test) gets in through the real check', (code, body[:80]))
    su.allowed = counting(False)
    code, ctype, body = ask('/api/ping')
    j = json.loads(body) if code == 403 else {}
    check(code == 403 and j.get('error') == 'other_user' and j.get('detail') == app.OTHER_USER and 'GSE_ANY_USER=1' in app.OTHER_USER,
          'H2 another user\'s program: 403 other_user, with words (and the way out when no other account uses this PC)', (code, body[:120]))
    code, ctype, body = ask('/')
    check(code == 403 and ctype.startswith('text/html') and b'This editor belongs to another user' in body and app.OTHER_USER.encode() in body
          and b'Astra XO' not in body, 'H3 its browser gets a page that says why', (code, ctype, body[:80]))
    code, ctype, body = ask('/api/state')
    check(code == 403 and json.loads(body).get('error') == 'other_user', 'H4 no state for it')
    code, ctype, body = ask('/api/discover', {})
    check(code == 403 and json.loads(body).get('error') == 'other_user' and not ran, 'H5 a POST from it is refused and nothing runs', (code, ran))
    check(len(seen) == 4 and all(c[0] == '127.0.0.1' for c in seen), 'H6 every request was checked', seen)
    su.allowed = counting(True)
    code, ctype, body = ask('/api/discover', {})
    check(code == 200 and ran == ['discover'], 'H7 the same POST from this user runs (the stand-in search)', (code, ran))
    seen.clear(); su.allowed = counting(False)
    old_token = app.AXO_TOKEN
    app.AXO_TOKEN = 'T' * 40
    try:
        code, ctype, body = ask('/api/ping')
    finally:
        app.AXO_TOKEN = old_token
    check(code == 200 and not seen, 'H8 Astra XO\'s copy (its token) is not checked here: its key does that', (code, seen))
    check(app.PH._local_only is not app.H._local_only and 'same_user' not in app.PH._local_only.__code__.co_names,
          'H9 the phone door keeps its own check (a paired phone is another device, not a program of this PC)')
    f = type('F', (), {'_send': lambda self, c, obj=None, raw=None, ctype=None: setattr(self, 'out', (c, obj, raw)), 'path': '/api/x'})()
    app.H._refuse(f)
    check(f.out == (403, {'error': 'forbidden'}, None), 'H10 any other refusal stays 403 forbidden')
    # already_running(): another user's editor on the port counts as running, so the page that says why opens
    old_port, old_err = app.PORT, sys.stderr
    app.PORT = port
    try:
        su.allowed = counting(True)
        a1 = app.already_running()
        su.allowed = counting(False)
        sys.stderr = io.StringIO()
        a2 = app.already_running()
        said = sys.stderr.getvalue()
    finally:
        app.PORT, sys.stderr = old_port, old_err
    check(a1 is True and a2 is True and app.OTHER_USER in said, 'H11 already_running: an editor of this user, or of another user (said in the terminal)', (a1, a2, said[:60]))
    class Forbid(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_GET(self):
            b = b'{"error": "forbidden"}'
            self.send_response(403); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    other = ThreadingHTTPServer(('127.0.0.1', 0), Forbid)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    app.PORT = other.server_address[1]
    try:
        a3 = app.already_running()
    finally:
        app.PORT = old_port
        other.shutdown(); other.server_close()
    check(a3 is False, 'H12 any other 403 on the port is not an editor that runs')
    # a program of another user account has the port: it is never asked (nor its page opened); this copy says why, ends
    seen.clear(); su.allowed = counting(True)
    old_ok = su.server_ok
    app.PORT, sys.stderr = port, io.StringIO()
    try:
        su.server_ok = lambda sock, wait=1.0: False
        try:
            app.already_running(); code14 = None
        except SystemExit as e:
            code14 = e.code
        said14 = sys.stderr.getvalue()
    finally:
        su.server_ok = old_ok
        app.PORT, sys.stderr = old_port, old_err
    check(code14 == 1 and not seen and 'port %d' % port in said14 and 'GSE_PORT=%d' % (port + 1) in said14,
          'H14 already_running: a program of another user account on the port is never asked, its page never opened; '
          'this copy says why and ends', (code14, seen, said14[:90]))
    if os.name == 'nt':                                   # the built editor has no console: the same words in a window
        import ctypes
        user32, boxes = ctypes.windll.user32, []
        real_box = user32.MessageBoxW
        old_frozen, old_no_open = app.FROZEN, os.environ.pop('GSE_NO_OPEN', None)
        user32.MessageBoxW = lambda h, text, title, flags: boxes.append((text, title)) or 1
        sys.stderr = io.StringIO()
        try:
            app.FROZEN = True
            for no_open in (None, '1'):
                if no_open:
                    os.environ['GSE_NO_OPEN'] = no_open
                try:
                    app.port_of_other_user()
                except SystemExit:
                    pass
        finally:
            user32.MessageBoxW, app.FROZEN, sys.stderr = real_box, old_frozen, old_err
            os.environ.pop('GSE_NO_OPEN', None)
            if old_no_open is not None:
                os.environ['GSE_NO_OPEN'] = old_no_open
        check(boxes == [(app.OTHER_PORT % {'port': app.PORT, 'next': app.PORT + 1}, 'GTA VI Save Editor')],
              'H15 the built editor shows the same words in a window (it has no console); not when a script started it (GSE_NO_OPEN)', boxes)
    # a connection that sends nothing is not kept open forever (30 s; here made 0.5 s for the test)
    su.allowed = real_allowed
    old_t = app.H.timeout
    app.H.timeout = 0.5
    try:
        s = socket.create_connection(('127.0.0.1', port), timeout=10)
        t0 = time.time()
        try:
            got = s.recv(1)
        except OSError:
            got = b''
        dt = time.time() - t0
        s.close()
    finally:
        app.H.timeout = old_t
    check(old_t == 30 and app.PH.timeout == 30 and got == b'' and dt < 5,
          'H13 a connection that sends nothing is closed by the page (after 30 s; the phone door too)', (old_t, got, round(dt, 2)))
finally:
    su.allowed = real_allowed
    app.discover = old_discover
    srv.shutdown(); srv.server_close()

# ---- G: the GarlicSaves relay (garlic.OracleRelay) ----
import garlic
class StandIn:                                            # no GarlicSaves: never the network, never the real key
    def __init__(self):
        self.calls = []
    def need_key(self):
        pass
    def derive(self, a, b, abort=None):
        self.calls.append((a, b))
        return b'K' * 40
def ask_key(p):
    s = socket.create_connection(('127.0.0.1', p), timeout=10)
    got = b''
    try:
        s.sendall(bytes(range(32)))
        while True:
            x = s.recv(64)
            if not x:
                return got
            got += x
    except OSError:
        return got
    finally:
        s.close()
g, logs = StandIn(), []
relay = garlic.OracleRelay(g, logs.append)
real_owner = su.owner_ok
try:
    k1 = ask_key(relay.port)
    check(k1 == b'K' * 40 and len(g.calls) == 1, 'G1 this user\'s program (this test) gets its key from the relay', (k1[:8], g.calls))
    su.owner_ok = lambda conn, client: False              # as for a program of another user account
    k2 = ask_key(relay.port)
    su.owner_ok = real_owner
    check(k2 == b'' and len(g.calls) == 1 and relay.fails == 0 and any('another user account' in m for m in logs),
          'G2 another user\'s program: closed at once, no key made, and no failed key request counted (an upload goes on)',
          (k2, g.calls, relay.fails, logs[-1:]))
    if su.LINUX or su.WINDOWS:
        name = 'linux_allowed' if su.LINUX else 'windows_allowed'
        real_check, old_off = getattr(su, name), su.OFF
        setattr(su, name, lambda c, s: False)
        su.OFF = True
        try:
            k3 = ask_key(relay.port)
        finally:
            setattr(su, name, real_check); su.OFF = old_off
        check(k3 == b'' and len(g.calls) == 1, 'G3 GSE_ANY_USER=1 opens the page, never the relay', (k3, g.calls))
finally:
    su.owner_ok = real_owner
    relay.sock.close()

print('%d passed, %d failed' % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
