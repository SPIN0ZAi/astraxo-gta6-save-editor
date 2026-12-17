r"""Offline tests of the helper lifecycle (app.py E1-E9, main.py M1-M3, dt_source.py S1-S3, dt_pair.py P1): helpers end
with their engine, one owner per PS5 port, no crash dialog, cleanup before each transfer.

  python -I engine/test_lifecycle.py [T1 T2 ...] [--exe <a throwaway GTA6SaveEditor.exe>] [--scale 0.25] [--report out.json] [--keep]

--exe: a build made for the test (tools\build_editor.ps1 -Kind user -OutDir build_out\try-lifecycle), never build_out\dist.
--scale: fewer repeats in T2, T9, T10; --keep: leave the temp folder (logs) for a look afterwards.

  T1 bind matrix            T2 immediate rebind (go/no-go for plain TCP binds)    T3 two helpers on one port
  T4 dead pipe, no dialog (c-e need --exe)    T5 engine death ends helpers (Node starts the engine as Astra XO does)
  T6 one layer at a time    T7 watchdog edges    T8 cleanup safety    T9 one helper per engine
  T10 start_job race (the pre-round app.py is the control)    T11 port error mapping
  T12 protocol untouched (but for the 0.3.2 ps5-pro parts, which engine\test_ps5pro.py checks, and the 0.3.2
      paid-by-content check of a free upload's files, which engine\test_paid_by_content.py checks)
  T13 frozen backups, and the parts of app.py this round must not change
  T15 (needs --exe) the exe imports its own modules, not files dropped beside them; Astra XO only without the flag file
  T16 (needs --exe) the exe reads the data of the Car Editor and the cars

Safety: no PS5, no LAN, no GarlicSaves. Loopback and spare ports only (41xxx-43xxx), never 1004-1006. Data and logs go to
a temp folder, never to the editor's real data folder. The test stops only processes it started (by their handle, or by
pid and creation time), and app.CLEANUP_SCOPE limits the editor's cleanup code to those same processes, so it can never
end a real GTA6SaveEditor.exe. A frozen exe is only ever started with --mod (engine mode would use the real data folder).
Not part of the build: nothing imports it, and build_editor.ps1 leaves engine/test_*.py out of its snapshot.
"""
import ast, difflib, hashlib, itertools, json, os, re, shutil, socket, statistics, subprocess, sys, tempfile, threading, time, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BEFORE = ROOT / 'backups' / 'before-round2'          # the files as they were before this round
NODE_SCRIPT = HERE / 'test_lifecycle_node.cjs'
NOWIN = 0x08000000
P41, P42, P43 = 41004, 42004, 43004                  # spare stand-ins for 1004 (TCP), +1 = 1005 (TCP), +2 = 1006 (UDP)
ORACLE_CLOSED, ORACLE_FAKE, MAIN_PORT = 41009, 41010, 43606
SAVE_LIMITS_APP_SHA = '0508d19497cd71402ad0c9211163f75305716e67ea3dd3e0e7b2a175c011bf18'    # backups\before-save-limits\engine\app.py
LISTENER = ("import socket, sys, time; s = socket.socket(); s.bind(('0.0.0.0', int(sys.argv[1]))); s.listen(1); "
            "print('ready', flush=True); time.sleep(600)")
OLD_RUNNER = ("import runpy, sys; sys.path.insert(0, sys.argv[1]); sys.argv = ['poc.dt_source']; "
              "runpy.run_module('poc.dt_source', run_name='__main__', alter_sys=True)")
WINDOW = ("import ctypes, time\nfrom ctypes import wintypes\nu = ctypes.WinDLL('user32')\nu.CreateWindowExW.restype = wintypes.HWND\n"
          "u.CreateWindowExW.argtypes = (wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,"
          " ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID)\n"
          "h = u.CreateWindowExW(0x08000080, 'STATIC', 'gse window check', 0x90000000, -32000, -32000, 1, 1, None, None, None, None)\n"
          "print('ready' if h else 'no window', flush=True)\ntime.sleep(60)")   # visible, off screen, never activated

PASSED, FAILED, REPORT = [], [], {}
OPT = {'scale': 1.0, 'exe': None}
TMP = None          # this run's temp folder
APP = None          # engine/app.py, imported in this process (this process plays the engine)


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok or detail == '' else '  --  ' + str(detail)[:1500]), flush=True)
    return ok


def reps(n):
    return max(1, int(round(n * OPT['scale'])))


# ================= processes: only ever the test's own =================
OWN = {}            # pid -> psutil create time of every process this test started, itself or through a fake engine
HANDLES = {}        # pid -> handle (wait, exit code, terminate) of the processes a fake engine started for the test
POPENS = []         # the processes this test started itself


def born_of(handle):
    """Creation time of a process (a FILETIME as an int), or None."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.GetProcessTimes.restype = wintypes.BOOL
    k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    t = [wintypes.FILETIME() for _ in range(4)]
    if not k.GetProcessTimes(int(handle), *[ctypes.byref(x) for x in t]):
        return None
    return t[0].dwHighDateTime << 32 | t[0].dwLowDateTime


def is_own(proc):
    """app.CLEANUP_SCOPE here: a process this test started (same pid and creation time)."""
    try:
        return proc.pid in OWN and abs(OWN[proc.pid] - proc.create_time()) < 1e-3
    except Exception:
        return False


def start(cmd, **kw):
    """Starts a process of this test. A frozen exe only with --mod: without it the exe would run the real editor."""
    cmd = [str(c) for c in cmd]
    if os.path.basename(cmd[0]).lower() == 'gta6saveeditor.exe' and (len(cmd) < 2 or cmd[1] != '--mod'):
        raise RuntimeError('refusing to start GTA6SaveEditor.exe without --mod')
    kw.setdefault('creationflags', NOWIN)
    p = subprocess.Popen(cmd, **kw)
    POPENS.append(p)
    try:
        import psutil
        OWN[p.pid] = psutil.Process(p.pid).create_time()
    except Exception:
        pass                                    # gone already: nothing to end later
    return p


def watch(pid, born, ct):
    """A process a fake engine started for this test: opened after checking it is that process (creation time)."""
    import _winapi
    h = _winapi.OpenProcess(_winapi.SYNCHRONIZE | 0x1000 | 0x0001, False, int(pid))     # query limited, terminate
    if born_of(h) != born:
        _winapi.CloseHandle(h)
        raise RuntimeError('pid %d is no longer the process the fake engine started' % pid)
    HANDLES[pid], OWN[pid] = h, ct
    return pid


def wait_exit(pid, timeout):
    """The exit code of a watched process once it ended within `timeout` s; None while it runs."""
    import _winapi
    if _winapi.WaitForSingleObject(HANDLES[pid], max(0, int(timeout * 1000))) != 0:
        return None
    return _winapi.GetExitCodeProcess(HANDLES[pid])


def end_watched(pid):
    import _winapi
    try:
        if wait_exit(pid, 0) is None:
            _winapi.TerminateProcess(HANDLES[pid], 1)
            wait_exit(pid, 5)
    except OSError:
        pass


def stop(p, timeout=5):
    """Ends a process this test started itself, by its own handle."""
    if p.poll() is None:
        try:
            p.kill()
        except OSError:
            pass
    try:
        p.wait(timeout)
    except subprocess.TimeoutExpired:
        pass
    try:
        if p.stdin:
            p.stdin.close()
    except Exception:
        pass


def cleanup_all():
    for p in POPENS:
        if p.poll() is None:
            stop(p)
    import _winapi
    for pid, h in list(HANDLES.items()):
        end_watched(pid)
        try:
            _winapi.CloseHandle(h)
        except OSError:
            pass
        HANDLES.pop(pid, None)


class Lines:
    """A process's output, read line by line in a thread."""

    def __init__(self, stream):
        self.lines, self.eof, self.cond = [], False, threading.Condition()
        threading.Thread(target=self._read, args=(stream,), daemon=True).start()

    def _read(self, stream):
        try:
            for line in stream:
                with self.cond:
                    self.lines.append(line.rstrip('\r\n'))
                    self.cond.notify_all()
        except (OSError, ValueError):
            pass
        with self.cond:
            self.eof = True
            self.cond.notify_all()

    def text(self):
        with self.cond:
            return '\n'.join(self.lines)

    def wait(self, pred, timeout):
        end = time.time() + timeout
        with self.cond:
            while True:
                if pred('\n'.join(self.lines)):
                    return True
                left = end - time.time()
                if left <= 0 or self.eof:
                    return False
                self.cond.wait(left)


# ================= helpers on spare ports =================
def logs_dir():
    return TMP / 'data' / 'logs'


def helpers_log():
    try:
        return (logs_dir() / 'helpers.log').read_text('utf-8')
    except OSError:
        return ''


def dt_env(base, log, oracle=ORACLE_CLOSED):
    return {'DT_PORT': str(base), 'DT_DATA_PORT': str(base + 1), 'DT_DISCOVERY_PORT': str(base + 2), 'DT_ORACLE_HOST': '127.0.0.1',
            'DT_ORACLE_PORT': str(oracle), 'DT_LOG': str(log), 'DT_HOST_NAME': 'GTA6 Save Editor', 'DT_SYSTEM_VERSION': '00000000'}


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(('AXO_', 'GSE_', 'DT_', 'PYTHON'))}


def helper_env(base, log, engine=True, eof=True, oracle=ORACLE_CLOSED, extra=None):
    """The environment the engine gives a helper (app.vendor_env), with this test process as its engine."""
    e = clean_env()
    e.update(PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1', GSE_LOG_DIR=str(logs_dir()))
    if engine:
        e.update(GSE_ENGINE_PID=str(os.getpid()), GSE_ENGINE_BORN=APP.engine_born())
    if eof:
        e['DT_EXIT_ON_EOF'] = '1'
    e.update(dt_env(base, log, oracle))
    e.update(extra or {})
    return e


def old_vendor():
    """vendor\\poc with dt_source.py and dt_pair.py as they were before this round (an old build's helpers)."""
    d = TMP / 'old-vendor'
    if not d.exists():
        shutil.copytree(ROOT / 'vendor' / 'poc', d / 'poc', ignore=shutil.ignore_patterns('__pycache__'))
        for f in ('dt_source.py', 'dt_pair.py'):
            shutil.copyfile(BEFORE / 'vendor' / 'poc' / f, d / 'poc' / f)
    return d


def start_helper(base, log, exe=None, old=False, read=True, **kw):
    """dt_source as the engine starts it (main.py --mod, or the frozen exe --mod), or an unmodified one (old=True)."""
    if old:
        cmd = [sys.executable, '-u', '-c', OLD_RUNNER, old_vendor()]
    elif exe:
        cmd = [exe, '--mod', 'poc.dt_source']
    else:
        cmd = [sys.executable, '-u', HERE / 'main.py', '--mod', 'poc.dt_source']
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    p = start(cmd, cwd=str(TMP), env=helper_env(base, log, **kw), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
              stdin=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
    p.lines = Lines(p.stdout) if read else None
    return p


def listening(base):
    return lambda t: ('source listening on %d' % base) in t and ('listening on UDP %d' % (base + 2)) in t


def ports_free(base):
    """The three ports can be taken again: plain TCP binds on base and base+1, an exclusive UDP bind on base+2."""
    socks = []
    try:
        for port in (base, base + 1):
            s = socket.socket()
            socks.append(s)
            s.bind(('0.0.0.0', port))
            s.listen(1)
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        socks.append(u)
        u.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        u.bind(('0.0.0.0', base + 2))
        return True
    except OSError:
        return False
    finally:
        for s in socks:
            s.close()


def recv_exact(s, n, timeout=10):
    s.settimeout(timeout)
    data = b''
    while len(data) < n:
        chunk = s.recv(n - len(data))
        if not chunk:
            break
        data += chunk
    return data


def udp_ask(port, payload, timeout=3):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
        u.settimeout(timeout)
        u.sendto(payload, ('127.0.0.1', port))
        try:
            return u.recvfrom(4096)[0]
        except socket.timeout:
            return None


def windows_of(pid):
    """[(visible, title)] of the top-level windows a process owns (a crash dialog would be one)."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = (proto, wintypes.LPARAM)
    found = []

    def each(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            buf = ctypes.create_unicode_buffer(200)
            user32.GetWindowTextW(hwnd, buf, 200)
            found.append((bool(user32.IsWindowVisible(hwnd)), buf.value))
        return True
    user32.EnumWindows(proto(each), 0)
    return found


def last_line(path):
    try:
        lines = [x for x in Path(path).read_text('utf-8', 'replace').splitlines() if x.strip()]
        return lines[-1] if lines else ''
    except OSError:
        return ''


def time_waits(ports):
    import psutil
    return sorted({c.laddr.port for c in psutil.net_connections('tcp')
                   if c.status == psutil.CONN_TIME_WAIT and c.laddr and c.laddr.port in ports})


# ================= child modes =================
def sleeper():
    time.sleep(600)


def launcher(out):
    """T8: starts the decoy D1 (--mod in its command line, but not engine\\main.py) and exits, so D1's parent is gone."""
    import psutil
    p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)', '--mod', 'poc.dt_source'], creationflags=NOWIN,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    Path(out).write_text(json.dumps({'pid': p.pid, 'born': born_of(p._handle), 'ct': psutil.Process(p.pid).create_time()}))


def pair_driver(udp, tcp):
    """T11: dt_pair's own main() (options on stdin, errors as JSON) on spare ports; main() always uses 1006/1004."""
    import poc.dt_pair as P
    real = P.pair
    P.pair = lambda options: real(options, discovery_port=int(udp), command_port=int(tcp), bind_ip='127.0.0.1')
    sys.argv = ['poc.dt_pair', '-']
    P.main()


def fake_engine(cfg_path):
    """A stand-in for the editor's engine (T5, T6, T8): the real app.spawn with its job, then it ends as the test says."""
    cfg = json.loads(Path(cfg_path).read_text('utf-8'))
    sys.path.insert(0, cfg['engine_dir'])
    import app, psutil
    app.DATA = Path(cfg['data'])
    app.PS5_TCP, app.PS5_UDP = tuple(cfg['tcp']), tuple(cfg['udp'])
    allowed = {int(pid): ct for pid, ct in cfg['allowed']}
    app.CLEANUP_SCOPE = lambda proc: abs(allowed.get(proc.pid, -1.0) - proc.create_time()) < 1e-3
    if cfg.get('exe'):
        app.FROZEN, app.PY = True, cfg['exe']
    if cfg.get('no_tie'):
        app.tie_to_engine = lambda p: False
    real_env = app.vendor_env

    def env(extra=None):
        e = real_env(extra)
        if cfg.get('no_engine_pid'):
            e.pop('GSE_ENGINE_PID', None)
            e.pop('GSE_ENGINE_BORN', None)
        if cfg.get('no_eof'):
            e.pop('DT_EXIT_ON_EOF', None)
        return e
    app.vendor_env = env
    if cfg['then'] == 'main':                           # T8: the real main(), on a spare port, GarlicSaves not asked
        app.G.reachable = lambda: True
        app.auto_connect = lambda *a, **k: None
        app.already_running = lambda: False             # nothing on that port (a refused connect takes 2 s on Windows)
        Path(cfg['out'] + '.tmp').write_text(json.dumps({'engine': os.getpid(), 'main_at': time.time()}))
        os.replace(cfg['out'] + '.tmp', cfg['out'])
        app.main()
        return
    p = app.spawn([cfg.get('mod') or 'poc.dt_source'], env=cfg['env'])
    up, seen = threading.Event(), set()

    def drain():
        with open(cfg['helper_out'], 'a', encoding='utf-8') as f:
            for line in p.stdout:
                f.write(line)
                f.flush()
                for k in ('source listening on', 'listening on UDP'):
                    if k in line:
                        seen.add(k)
                if len(seen) == 2:
                    up.set()
    threading.Thread(target=drain, daemon=True).start()
    up.wait(20)
    import ctypes
    from ctypes import wintypes
    k, Limits = app._k32()
    job, flags, member = app.HELPER_JOB['h'], None, None
    if job:
        info = Limits()
        if k.QueryInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info), None):
            flags = info.BasicLimitInformation.LimitFlags
        r = wintypes.BOOL()
        if k.IsProcessInJob(int(p._handle), job, ctypes.byref(r)):
            member = bool(r.value)
    out = {'engine': os.getpid(), 'engine_born': int(app.engine_born() or 0), 'engine_ct': psutil.Process().create_time(),
           'helper': p.pid, 'helper_born': born_of(p._handle), 'helper_ct': psutil.Process(p.pid).create_time(),
           'listening': up.is_set(), 'job': bool(job), 'job_flags': flags, 'helper_in_job': member,
           'engine_in_job': app.engine_in_job(), 'limits_size': ctypes.sizeof(Limits)}
    Path(cfg['out'] + '.tmp').write_text(json.dumps(out))
    os.replace(cfg['out'] + '.tmp', cfg['out'])
    end = time.time() + 60
    while not os.path.exists(cfg['go']) and time.time() < end:
        time.sleep(0.02)
    if cfg['then'] == 'exit':
        os._exit(0)                                     # no kill_proc, no cleanup
    if cfg['then'] == 'raise':
        raise RuntimeError('fake engine: an unhandled error in the main thread')
    time.sleep(600)


def run_fake_engine(name, how='direct', then='sleep', base=P41, exe=None, oracle=ORACLE_CLOSED, allowed=(), extra_env=None, **layers):
    """Starts a fake engine (directly, or through Node as Astra XO does) and waits until its helper listens.
    Returns (folder, info). The engine and the helper are watched (exit codes) and belong to this test."""
    d = TMP / 'engines' / name
    d.mkdir(parents=True)
    cfg = {'engine_dir': str(HERE), 'data': str(TMP / 'data'), 'tcp': [base, base + 1], 'udp': [base + 2],
           'allowed': [list(a) for a in allowed], 'env': dt_env(base, d / 'dt.log', oracle), 'out': str(d / 'info.json'),
           'go': str(d / 'go'), 'then': then, 'exe': exe, 'helper_out': str(d / 'helper.out'),
           'no_tie': layers.get('no_tie', False), 'no_engine_pid': layers.get('no_engine_pid', False), 'no_eof': layers.get('no_eof', False)}
    (d / 'cfg.json').write_text(json.dumps(cfg))
    env = clean_env()
    env.update(extra_env or {})
    if how == 'node':
        runner = start(['node', NODE_SCRIPT, sys.executable, HERE / 'test_lifecycle.py', d / 'cfg.json', d / 'go'], env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        runner = start([sys.executable, '-I', HERE / 'test_lifecycle.py', '--fake-engine', d / 'cfg.json'], env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 30
    while not (d / 'info.json').exists() and time.time() < end and runner.poll() is None:
        time.sleep(0.02)
    if not (d / 'info.json').exists():
        raise RuntimeError('fake engine %s did not start (exit %s)' % (name, runner.poll()))
    info = json.loads((d / 'info.json').read_text())
    info['runner'] = runner
    if then != 'main':
        watch(info['engine'], info['engine_born'], info['engine_ct'])
        watch(info['helper'], info['helper_born'], info['helper_ct'])
    return d, info


def make_orphan(name, base=P41):
    """A helper left by an engine that is gone, as an old build leaves it: no job, no watchdog, no stdin end; its fake
    engine is then killed (taskkill /F, by pid: the test started it)."""
    d, info = run_fake_engine(name, base=base, no_tie=True, no_engine_pid=True, no_eof=True)
    subprocess.run(['taskkill', '/PID', str(info['engine']), '/F'], capture_output=True, creationflags=NOWIN, timeout=15)
    wait_exit(info['engine'], 10)
    return info


# ================= T1: bind matrix =================
def t1_bind_matrix():
    S = socket
    opts = {'plain': None, 'reuse': S.SO_REUSEADDR, 'excl': S.SO_EXCLUSIVEADDRUSE}
    addrs = {'any': '0.0.0.0', 'lo': '127.0.0.1'}
    res, port = {}, 41100
    for proto in ('tcp', 'udp'):
        for ao, aa, bo, ba in itertools.product(opts, addrs, opts, addrs):
            port += 1
            a = S.socket(S.AF_INET, S.SOCK_STREAM if proto == 'tcp' else S.SOCK_DGRAM)
            b = S.socket(S.AF_INET, S.SOCK_STREAM if proto == 'tcp' else S.SOCK_DGRAM)
            try:
                if opts[ao] is not None:
                    a.setsockopt(S.SOL_SOCKET, opts[ao], 1)
                a.bind((addrs[aa], port))
                if proto == 'tcp':
                    a.listen(1)
                if opts[bo] is not None:
                    b.setsockopt(S.SOL_SOCKET, opts[bo], 1)
                try:
                    b.bind((addrs[ba], port))
                    r = 0
                except OSError as e:
                    r = e.winerror or e.errno
            finally:
                b.close()
                a.close()
            res[(proto, ao, aa, bo, ba)] = r
    REPORT['T1'] = {'%s first %s@%s, second %s@%s' % k: v for k, v in res.items()}
    check(all(res[('tcp', ao, 'any', 'plain', 'any')] == 10048 for ao in opts),
          'T1 TCP: a plain wildcard bind after any wildcard holder gets WinError 10048')
    check(all(res[('udp', ao, aa, 'excl', 'any')] == 10048 for ao in opts for aa in addrs),
          'T1 UDP: an exclusive wildcard bind after any holder gets WinError 10048')
    check(all(res[('udp', 'excl', 'any', bo, ba)] != 0 for bo in opts for ba in addrs),
          'T1 UDP: every bind after an exclusive wildcard holder fails')
    print('     recorded: binds that succeed over a holder: %s' % '; '.join(
        '%s %s@%s over %s@%s' % (p, bo, ba, ao, aa) for (p, ao, aa, bo, ba), r in res.items() if r == 0))
    print('     recorded: WinError 10013 cases: %s' % '; '.join(
        '%s %s@%s over %s@%s' % (p, bo, ba, ao, aa) for (p, ao, aa, bo, ba), r in res.items() if r == 10013))


# ================= T2: immediate rebind (go/no-go for S2's plain TCP binds) =================
def t2_command_client(port, out):
    """The PS5's command connection: the 64-byte hello each way. The helper's oracle connect is refused, so the helper
    closes first and its side ends in TIME_WAIT."""
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=10) as s:
            hello = recv_exact(s, 64)
            s.sendall(os.urandom(16) + bytes(48))
            s.settimeout(15)
            out.append(('cmd', len(hello) == 64 and hello[16:] == bytes(48) and s.recv(1) == b''))
    except OSError as e:
        out.append(('cmd', repr(e)))


def t2_data_client(port, out):
    """The data connection: the PS5 sends its 64 bytes first."""
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=10) as s:
            s.sendall(os.urandom(16) + bytes(48))
            hello = recv_exact(s, 64)
            s.settimeout(15)
            out.append(('data', len(hello) == 64 and s.recv(1) == b''))
    except OSError as e:
        out.append(('data', repr(e)))


def t2_rebind():
    n, good, rows, waits = reps(20), 0, [], set()
    for i in range(n):
        a = start_helper(P41, TMP / 't2' / ('a%02d.log' % i))
        if not a.lines.wait(listening(P41), 10):
            rows.append((i, 'A did not start', a.lines.text()[-300:]))
            stop(a)
            continue
        res = []
        ts = [threading.Thread(target=t2_command_client, args=(P41, res)), threading.Thread(target=t2_data_client, args=(P41 + 1, res))]
        for t in ts:
            t.start()
        for t in ts:
            t.join(20)
        waits |= set(time_waits((P41, P41 + 1)))
        c3 = socket.create_connection(('127.0.0.1', P41), timeout=10)            # left ESTABLISHED
        hello3 = recv_exact(c3, 64)
        subprocess.run(['taskkill', '/PID', str(a.pid), '/F'], capture_output=True, creationflags=NOWIN, timeout=15)
        a.wait(10)
        t0 = time.time()
        b = start_helper(P41, TMP / 't2' / ('b%02d.log' % i))
        gap = time.time() - t0
        up = b.lines.wait(listening(P41), 2.0)
        time.sleep(max(0.0, 2.0 - (time.time() - t0)))
        text = b.lines.text()
        ok = up and gap < 0.1 and 'WinError' not in text and 'in use' not in text and sorted(res) == [('cmd', True), ('data', True)] and len(hello3) == 64
        good += ok
        if not ok:
            rows.append((i, {'up': up, 'gap': round(gap, 3), 'clients': res, 'hello3': len(hello3), 'B': text[-400:]}))
        c3.close()
        stop(b)
    REPORT['T2'] = {'reps': n, 'ok': good, 'time_wait_ports_seen': waits, 'failures': rows}
    check(waits == {P41, P41 + 1}, 'T2 the helper closed first: TIME_WAIT on both of its ports (%s)' % sorted(waits))
    return check(good == n, 'T2 immediate rebind: B listens on %d within 2 s with no WinError, %d/%d' % (P41, good, n), rows)


# ================= T3: two helpers on the same ports =================
def t3_two_helpers():
    a = start_helper(P41, TMP / 't3' / 'a.log')
    if not check(a.lines.wait(listening(P41), 10), 'T3 helper A listens', a.lines.text()[-300:]):
        stop(a)
        return
    t0 = time.time()
    b = start_helper(P41, TMP / 't3' / 'b.log')
    try:
        code = b.wait(3)
    except subprocess.TimeoutExpired:
        code = None
    b.lines.wait(lambda t: False, 0.3)
    check(code not in (None, 0) and 'WinError 10048' in b.lines.text(),
          'T3 new A + new B: B gets WinError 10048 and exits (exit %s in %.1f s)' % (code, time.time() - t0), b.lines.text()[-500:])
    with socket.create_connection(('127.0.0.1', P41), timeout=5) as s:
        hello = recv_exact(s, 64, 5)
    check(len(hello) == 64 and a.poll() is None, 'T3 A still accepts on %d' % P41)
    stop(a)
    old = start_helper(P41, TMP / 't3' / 'old.log', old=True)
    if not check(old.lines.wait(listening(P41), 10), 'T3 an unmodified helper (SO_REUSEADDR) listens', old.lines.text()[-300:]):
        stop(old)
        return
    b2 = start_helper(P41, TMP / 't3' / 'b2.log')
    try:
        code2 = b2.wait(3)
    except subprocess.TimeoutExpired:
        code2 = None
    b2.lines.wait(lambda t: False, 0.3)
    check(code2 not in (None, 0) and 'WinError 10048' in b2.lines.text(),
          'T3 unmodified A + new B: B gets WinError 10048 (exit %s)' % code2, b2.lines.text()[-500:])
    stop(old)
    for name, lines in (('B', b.lines.lines), ('B beside the unmodified A', b2.lines.lines)):
        code, detail = upload_parse(lines)
        check(code == 'port_in_use', "T3 %s's output through the upload loop -> port_in_use (%s)" % (name, code), detail)


# ================= T4: a dead pipe, and no crash dialog =================
def t4_dead_pipe(exe=None):
    label = 'frozen' if exe else 'source'
    for trigger in ('udp', 'tcp'):
        log = TMP / 't4' / ('%s-%s.log' % (label, trigger))
        p = start_helper(P41, log, exe=exe, read=False)
        timer = threading.Timer(20, stop, args=(p,))
        timer.start()
        seen = ''
        while not listening(P41)(seen):
            line = p.stdout.readline()
            if not line:
                break
            seen += line
        timer.cancel()
        if not check(listening(P41)(seen), 'T4 %s %s: the helper listens' % (label, trigger), seen[-300:]):
            stop(p)
            continue
        p.stdout.close()                                # the engine's end of the pipe is gone; stdin stays open
        conn, visible, t0 = None, [], time.time()
        if trigger == 'udp':
            udp_ask(P41 + 2, b'SRCH * HTTP/1.1\n', timeout=0.2)
        else:
            conn = socket.create_connection(('127.0.0.1', P41), timeout=5)     # main()'s accept, as at 21:48
        while p.poll() is None and time.time() - t0 < 2.0:
            if exe:
                visible += [w for w in windows_of(p.pid) if w[0]]
            time.sleep(0.05)
        code, took = p.poll(), time.time() - t0
        if conn:
            conn.close()
        check(code == 4, 'T4 %s %s trigger: the helper stops with exit 4 within 2 s (exit %s, %.2f s)' % (label, trigger, code, took))
        check('[dt] engine pipe closed' in last_line(log), 'T4 %s %s: DT_LOG ends in "[dt] engine pipe closed"' % (label, trigger), last_line(log))
        check(any(('helper=%d ' % p.pid) in x and 'engine pipe closed' in x for x in helpers_log().splitlines()),
              'T4 %s %s: helpers.log says why' % (label, trigger))
        check(ports_free(P41), 'T4 %s %s: the ports can be taken again' % (label, trigger))
        if exe:
            check(not visible, 'T4c frozen %s: no window while it stops' % trigger, visible)
        stop(p)


def t4_engine_crash():
    """M3, engine branch: an engine that stops on an error writes the traceback to DATA\\logs\\engine-crash.log (or to
    %TEMP% when app cannot even be imported) and exits 1, so the windowed exe shows no dialog. It runs from a copy of the
    engine folder, so its DATA is the copy's own folder, and its port is held by this test: it stops at its own server's
    bind, before anything else (no GarlicSaves check, no PS5, no running.json)."""
    root = TMP / 'engine-copy'
    shutil.copytree(HERE, root / 'engine', ignore=shutil.ignore_patterns('__pycache__', 'test_*'))
    (TMP / 'temp').mkdir(exist_ok=True)
    env = {k: v for k, v in clean_env().items() if 'PROXY' not in k.upper()}
    env.update(GSE_PORT=str(MAIN_PORT + 1), GSE_NO_OPEN='1', TEMP=str(TMP / 'temp'), TMP=str(TMP / 'temp'),
               HTTP_PROXY='http://127.0.0.1:9', HTTPS_PROXY='http://127.0.0.1:9')     # nothing it could do reaches the internet
    holder = socket.socket()
    holder.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)     # its own server can never bind there
    holder.bind(('127.0.0.1', MAIN_PORT + 1))
    holder.listen(1)
    try:
        for what, broken in (('T4f the engine stops on an error', False), ('T4g app cannot even be imported', True)):
            if broken:              # its message names a folder, a console and an account, as a real error might
                (root / 'engine' / 'app.py').write_text("raise RuntimeError(r'engine test: app cannot be imported from "
                                                       "C:\\Users\\Jane Customer\\GTA6SaveEditor\\consoles\\ABCDEF012345 (9f8e7d6c5b4a3921)')\n")
            p = start([sys.executable, '-I', root / 'engine' / 'main.py'], cwd=str(root), env=env, stdin=subprocess.DEVNULL,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
            try:
                out, code = p.communicate(timeout=20)[0], p.returncode
            except subprocess.TimeoutExpired:
                stop(p)
                out, code = '', None
            log = (TMP / 'temp' / 'GTA6SaveEditor-engine-crash.log') if broken else (root / 'data' / 'logs' / 'engine-crash.log')
            text = log.read_text('utf-8') if log.exists() else ''
            want = 'app cannot be imported' if broken else 'WinError'
            check(code == 1 and 'stopped by an error' in text and want in text, '%s: exit 1, the traceback in %s (exit %s)' % (
                what, '%TEMP%' if broken else 'DATA\\logs\\engine-crash.log', code), (out[-500:], text[-500:]))
            check('Users\\' not in text and not [s for s in SCRUB_SECRETS if s in text], '%s: the log has no folder names or ids' % what,
                  text[-300:])
        check(not (root / 'data' / 'running.json').exists(), 'T4f the engine stopped before it wrote running.json')
    finally:
        holder.close()


def t4_window_control():
    """The window check works: it sees the visible (off-screen, never activated) window of a process this test started."""
    p = start([sys.executable, '-c', WINDOW], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    ready = p.stdout.readline().strip()
    seen = windows_of(p.pid)
    stop(p)
    check(ready == 'ready' and any(v for v, _ in seen), 'T4 control: the window check sees a visible window of a process', seen)


def t4_frozen_errors(exe):
    for args, what, needle in ((['poc.no_such_module'], 'T4d a missing module', 'No module named'),
                               (['dl_worker', '{bad'], 'T4e dl_worker with a bad argument', 'JSONDecodeError')):
        before = helpers_log()
        env = clean_env()
        env.update(PYTHONIOENCODING='utf-8', GSE_LOG_DIR=str(logs_dir()), GSE_ENGINE_PID=str(os.getpid()), GSE_ENGINE_BORN=APP.engine_born())
        p = start([exe, '--mod', *args], cwd=str(TMP), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.PIPE,
                  text=True, encoding='utf-8', errors='replace')
        out = Lines(p.stdout)
        visible, t0 = [], time.time()
        while p.poll() is None and time.time() - t0 < 3.0:
            visible += [w for w in windows_of(p.pid) if w[0]]
            time.sleep(0.05)
        code, took = p.poll(), time.time() - t0
        out.wait(lambda t: False, 0.3)
        added = helpers_log()[len(before):]
        check(code == 1, '%s: exit 1 within 3 s (exit %s, %.2f s)' % (what, code, took), out.text()[-400:])
        check(not visible, '%s: no window' % what, visible)
        check(needle in added and 'stopped by an error' in added, '%s: the traceback is in helpers.log' % what, added[-600:])
        check(needle in out.text(), '%s: and on the engine pipe' % what, out.text()[-400:])
        check('Users\\' not in added, '%s: helpers.log has no folder names' % what, added[-300:])
        stop(p)


# A made-up error with the Windows user name, a PS5 console id, a PS5 user id and an account id in its message, as
# dt_metadata's "cannot determine a stable save identity from <path>" or an OSError on a session file would carry them.
SCRUB_SECRETS = ('Jane', 'Customer', 'ABCDEF012345', '1a2b3c4d', '9f8e7d6c5b4a3921')
SCRUB_PROBE = ("import os\n"
               "where = os.path.join('C:' + os.sep, 'Users', 'Jane Customer', 'GTA6SaveEditor', 'consoles', 'ABCDEF012345', 'sessions',"
               " 'lib', 'Saves', '1a2b3c4d', 'PPSA01547')\n"
               "raise ValueError('cannot determine a stable save identity from %s (%r, account 9f8e7d6c5b4a3921, "
               "/user/home/1a2b3c4d/savedata_prospero/PPSA01547)' % (where, where))\n")


def t4_scrub():
    """M3/E9 (2026-12-01 review): helpers.log and engine-crash.log hold no folder name, PS5 path or id, also not inside
    an error message, quoted or not; each frame keeps its file name and line. The engine's pipe still gets it all."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('gse_main_for_test', HERE / 'main.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    home = os.path.expanduser('~')
    sample = ('Traceback (most recent call last):\n  File "C:\\Users\\Jane Customer\\x\\vendor\\poc\\dt_metadata.py", line 211, in save_identity\n'
              '    raise ValueError(f"cannot determine a stable save identity from {path}")\n'
              'ValueError: cannot determine a stable save identity from C:\\Users\\Jane Customer\\GTA6SaveEditor\\consoles\\ABCDEF012345\\x\n'
              "FileNotFoundError: [Errno 2] No such file or directory: 'C:\\\\Users\\\\Jane Customer\\\\GTA6SaveEditor\\\\Saves\\\\1a2b3c4d'\n"
              "KeyError: '/user/home/1a2b3c4d/savedata_prospero/PPSA01547/x' and /user/home/1a2b3c4d/savedata_prospero/y\n"
              'OSError: [WinError 10048] account 9f8e7d6c5b4a3921 in %s, %s\nsee https://garlicsaves.com/api/v1/jobs\n'
              % (home, home.replace('\\', '\\\\')))
    out = m._short(sample)
    left = [s for s in SCRUB_SECRETS + (home,) if s.lower() in out.lower()]
    kept = [s for s in ('dt_metadata.py", line 211', 'ValueError', 'FileNotFoundError', 'KeyError', 'WinError 10048',
                        'https://garlicsaves.com') if s not in out]
    check(not left and not kept and m._short(out) == out, 'T4h the log text keeps file names, lines and error kinds, never a folder, '
          'PS5 path, id or the home folder (left: %s, lost: %s)' % (left, kept), out)
    # a helper that stops on such an error (source mode; the module comes from PYTHONPATH)
    d = TMP / 'scrub'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'gse_scrub_probe.py').write_text(SCRUB_PROBE)
    before = helpers_log()
    env = clean_env()
    env.update(PYTHONIOENCODING='utf-8', GSE_LOG_DIR=str(logs_dir()), GSE_ENGINE_PID=str(os.getpid()), GSE_ENGINE_BORN=APP.engine_born(),
               PYTHONPATH=str(d))
    p = start([sys.executable, '-u', HERE / 'main.py', '--mod', 'gse_scrub_probe'], cwd=str(TMP), env=env, stdout=subprocess.PIPE,
              stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace')
    try:
        piped = p.communicate(timeout=20)[0]
    except subprocess.TimeoutExpired:
        stop(p)
        piped = ''
    added = helpers_log()[len(before):]
    check(p.returncode == 1 and 'stopped by an error' in added and 'ValueError' in added and 'gse_scrub_probe.py' in added and '<path>' in added,
          'T4h a helper stopped by an error with paths in its message: exit 1, the traceback in helpers.log (exit %s)' % p.returncode, added[-600:])
    check(not [s for s in SCRUB_SECRETS if s.lower() in added.lower()] and 'Users\\' not in added,
          'T4h helpers.log: no user name, console, PS5 user or account id from that message', added[-600:])
    check('Jane Customer' in piped and 'ABCDEF012345' in piped, 'T4h the engine pipe still gets the whole message', piped[-400:])


# ================= T5 / T6: the engine dies, its helpers end =================
def ended(name, d, info, how, expect=None, survive=False):
    """Waits for the engine to end, then for its helper (1 s), and checks the ports are free again."""
    eng, helper = info['engine'], info['helper']
    (d / 'go').write_text('go')
    if how == 'node':
        try:
            info['runner'].wait(15)
        except subprocess.TimeoutExpired:
            pass
        check(info['runner'].returncode == 0, '%s: Node exited by itself (%s)' % (name, info['runner'].returncode))
    elif how == 'taskkill':
        subprocess.run(['taskkill', '/PID', str(eng), '/F'], capture_output=True, creationflags=NOWIN, timeout=15)
    ecode = wait_exit(eng, 10)
    check(ecode is not None, '%s: the engine is gone (exit %s)' % (name, ecode))
    t0 = time.time()
    hcode = wait_exit(helper, 2.0 if survive else 1.0)
    took = time.time() - t0
    if survive:
        check(hcode is None, '%s: the helper survives (as before this round)' % name, hcode)
        end_watched(helper)
        check(wait_exit(helper, 0) is not None, '%s: the test ended its own leftover helper' % name)
    else:
        check(hcode is not None and (expect is None or hcode == expect),
              '%s: the helper is gone within 1 s (exit %s%s, %.2f s)' % (name, hcode, '' if expect is None else ', want %d' % expect, took))
    check(ports_free(P41), '%s: the ports are free' % name)
    return ecode, hcode


def t5_engine_death(exe=None):
    variants = [('T5 Node exits (Astra XO quits)', 'node', {}),
                ('T5 Node exits, a client ESTABLISHED on 41004', 'node', {'client': True}),
                ('T5 Node exits after the oracle closed on the helper', 'node', {'oracle_closes': True}),
                ('T5 the engine is ended by taskkill /F', 'taskkill', {}),
                ('T5 the engine calls os._exit(0) without kill_proc', 'exit', {}),
                ('T5 an unhandled error in the engine\'s main thread', 'raise', {})]
    if exe:
        variants.append(('T5 frozen helpers: Node exits', 'node', {'exe': exe}))
    codes = {}
    for n, (name, how, v) in enumerate(variants):
        oracle_srv = None
        if v.get('oracle_closes'):
            oracle_srv = socket.socket()
            oracle_srv.bind(('127.0.0.1', ORACLE_FAKE))
            oracle_srv.listen(4)
            oracle_srv.settimeout(10)
        then = how if how in ('exit', 'raise') else 'sleep'
        try:
            d, info = run_fake_engine('t5-%d' % n, how='node' if how == 'node' else 'direct',
                                      then=then, exe=v.get('exe'), oracle=ORACLE_FAKE if oracle_srv else ORACLE_CLOSED)
        except Exception as e:
            check(False, name + ': the fake engine starts', repr(e))
            if oracle_srv:
                oracle_srv.close()
            continue
        check(info['listening'] and info['job'] and info['job_flags'] is not None and info['job_flags'] & 0x2400 == 0x2400
              and info['helper_in_job'] is True and info['limits_size'] == 144,
              name + ': helper in the engine\'s job (flags %s, in job %s)' % (hex(info['job_flags'] or 0), info['helper_in_job']), info)
        if how == 'node':
            check(info['engine_in_job'] is True, name + ': Node put the engine in its job', info['engine_in_job'])
        conn = None
        if v.get('client'):
            conn = socket.create_connection(('127.0.0.1', P41), timeout=5)
            check(len(recv_exact(conn, 64, 5)) == 64, name + ': the client got the hello')
        if oracle_srv:
            conn = socket.create_connection(('127.0.0.1', P41), timeout=5)
            recv_exact(conn, 64, 5)
            conn.sendall(os.urandom(16) + bytes(48))
            o, _ = oracle_srv.accept()                  # the oracle takes the request and closes: "0/40 bytes"
            o.close()
            back = False
            for _ in range(100):
                if 'waiting for the next command connection' in (d / 'dt.log').read_text('utf-8', 'replace'):
                    back = True
                    break
                time.sleep(0.05)
            check(back, name + ': the helper is back at accept (as at 21:48)', last_line(d / 'dt.log'))
        codes[name] = ended(name, d, info, how)
        if conn:
            conn.close()
        if oracle_srv:
            oracle_srv.close()
    REPORT['T5 exit codes (engine, helper)'] = codes


def t6_layers():
    # With stdin's end (E1) and the watchdog (M2) both on, E1 usually wins (the pipe closes while Windows tears the engine
    # down, before the engine counts as ended), so T6a turns E1 off to show M2 alone; T6a2 has both, as without a job.
    for name, layers, expect, survive in (('T6a no job, no stdin end: the watchdog (M2) ends the helper',
                                           {'no_tie': True, 'no_eof': True}, 3, False),
                                          ('T6a2 no job: watchdog and stdin end together', {'no_tie': True}, None, False),
                                          ('T6b no job, no engine pid: dt_source stops at the end of stdin (E1)',
                                           {'no_tie': True, 'no_engine_pid': True}, 0, False),
                                          ('T6c all three off (before this round)',
                                           {'no_tie': True, 'no_engine_pid': True, 'no_eof': True}, None, True)):
        d, info = run_fake_engine(name.split()[0], **layers)
        check(not info['helper_in_job'], name + ': the helper is not in a job of the engine', info['helper_in_job'])
        ended(name, d, info, 'taskkill', expect=expect, survive=survive)


# ================= T7: the watchdog's edges =================
def t7_watchdog():
    def run(name, pid, born):
        """dt_source told that `pid` (created at `born`) is its engine; this test keeps its stdin open."""
        log = TMP / 't7' / (name + '.log')
        return start_helper(P41, log, extra={'GSE_ENGINE_PID': str(pid), 'GSE_ENGINE_BORN': str(born)}), log

    def exit_code(p, timeout=5):
        try:
            return p.wait(timeout)
        except subprocess.TimeoutExpired:
            return None

    s = start([sys.executable, '-c', 'import time; time.sleep(600)'], stdin=subprocess.DEVNULL)
    sborn = born_of(s._handle)
    stop(s)                                             # it exited; this test still holds its handle
    p, log = run('exited', s.pid, sborn)
    code = exit_code(p)
    p.lines.wait(lambda t: False, 0.2)
    check(code == 3 and 'listening' not in p.lines.text() and not log.exists(),
          'T7 an engine that exited (its process object still held): exit 3 before any bind (exit %s)' % code, p.lines.text()[-300:])
    s._handle.Close()                                   # now that process id names nothing (or a newer process)
    p, log = run('gone', s.pid, sborn)
    code = exit_code(p)
    check(code == 3 and not log.exists(), 'T7 an engine that is gone (pid %d): exit 3 before any bind (exit %s)' % (s.pid, code))
    live = start([sys.executable, '-c', 'import time; time.sleep(600)'], stdin=subprocess.DEVNULL)
    lborn = born_of(live._handle)
    p, log = run('wrong-born', live.pid, lborn + 1)
    code = exit_code(p)
    check(code == 3 and not log.exists(), 'T7 a live pid with another creation time (reused): exit 3 before any bind (exit %s)' % code)
    p, log = run('right-born', live.pid, lborn)
    up = p.lines.wait(listening(P41), 10)
    time.sleep(0.5)
    check(up and p.poll() is None, 'T7 the right pid and creation time: the helper runs', p.lines.text()[-300:])
    stop(live)
    t0 = time.time()
    try:
        code = p.wait(1.0)
    except subprocess.TimeoutExpired:
        code = None
    check(code == 3, 'T7 its engine ends: the helper exits 3 within 1 s (exit %s, %.2f s)' % (code, time.time() - t0))
    stop(p)
    check(ports_free(P41), 'T7 the ports are free')
    # unit: an OpenProcess error other than "no such process" never ends a helper
    import importlib.util, _winapi
    spec = importlib.util.spec_from_file_location('gse_main_under_test', HERE / 'main.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    class Exit(Exception):
        pass

    def fake_exit(code):
        raise Exit(code)
    m.os = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os) if not k.startswith('__')})
    m.os._exit = fake_exit
    real_open, saved = _winapi.OpenProcess, {k: os.environ.get(k) for k in ('GSE_ENGINE_PID', 'GSE_ENGINE_BORN', 'GSE_LOG_DIR')}
    os.environ.update(GSE_ENGINE_PID='4242', GSE_ENGINE_BORN='1', GSE_LOG_DIR=str(logs_dir()))
    try:
        for err, want in ((5, None), (87, 3), (6, None)):
            def boom(*a, _e=err):
                raise OSError(0, 'mocked', None, _e)
            _winapi.OpenProcess = boom
            try:
                m._watch_engine()
                got = None
            except Exit as e:
                got = e.args[0]
            check(got == want, 'T7 unit: OpenProcess fails with winerror %d -> %s' % (err, 'exit 3' if want else 'keeps running'), got)
        os.environ.pop('GSE_ENGINE_PID')
        _winapi.OpenProcess = lambda *a: (_ for _ in ()).throw(AssertionError('must not be called'))
        try:
            m._watch_engine()
            got = 'returned'
        except (Exit, AssertionError) as e:
            got = repr(e)
        check(got == 'returned', 'T7 unit: no GSE_ENGINE_PID (a helper run by hand) -> no watchdog', got)
    finally:
        _winapi.OpenProcess = real_open
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ================= T8: cleanup only ends what it may =================
def t8_cleanup():
    app = APP
    app.PS5_TCP, app.PS5_UDP = (P41, P41 + 1), (P41 + 2,)
    o1 = make_orphan('t8-o1')
    O1 = o1['helper']
    check(wait_exit(O1, 0) is None, 'T8 setup: O1, an orphan helper on %d-%d, runs' % (P41, P41 + 2))
    _, l1 = run_fake_engine('t8-l1', base=P42)
    L1 = l1['helper']
    (TMP / 'engines' / 't8-d1').mkdir(parents=True)
    lp = start([sys.executable, '-I', HERE / 'test_lifecycle.py', '--launcher', TMP / 'engines' / 't8-d1' / 'd1.json'], stdin=subprocess.DEVNULL)
    lp.wait(15)
    d1 = json.loads((TMP / 'engines' / 't8-d1' / 'd1.json').read_text())
    D1 = watch(d1['pid'], d1['born'], d1['ct'])
    f1 = start([sys.executable, '-c', LISTENER, P43], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    check(f1.stdout.readline().strip() == 'ready', 'T8 setup: F1 listens on %d' % P43)
    before = helpers_log()
    t0 = time.time()
    left = app.end_orphans()
    o_code = wait_exit(O1, 3)
    took = time.time() - t0
    check(o_code is not None and left == [], 'T8 end_orphans() ends O1 within 3 s (%.2f s, left %s)' % (took, left))
    check(wait_exit(L1, 0) is None and wait_exit(D1, 0) is None and f1.poll() is None,
          'T8 L1 (its engine runs), D1 (a decoy) and F1 (another program) are untouched')
    added = helpers_log()[len(before):]
    check(str(O1) in added and 'engine that is gone' in added, 'T8 helpers.log names the pid it ended', added[-400:])
    p = app.spawn(['poc.dt_source'], env=dt_env(P41, TMP / 't8' / 'after.log'))
    p.lines = Lines(p.stdout)
    check(p.lines.wait(listening(P41), 10), 'T8 spawn() then listens on %d' % P41, p.lines.text()[-300:])
    app.kill_proc()
    app.PS5_TCP = (P43,)
    t0 = time.time()
    try:
        app.spawn(['poc.dt_source'], env=dt_env(P41, TMP / 't8' / 'busy.log'))
        code, detail = None, ''
    except app.Fail as e:
        code, detail = e.code, e.detail
    check(code == 'port_in_use' and ('pid %d' % f1.pid) in detail and 'TCP %d' % P43 in detail and f1.poll() is None,
          'T8 a port held by another program: port_in_use naming it, and it keeps running (%.1f s)' % (time.time() - t0), detail)
    app.kill_proc()
    app.PS5_TCP = (P41, P41 + 1)
    leak = start_helper(P41, TMP / 't8' / 'leak.log')
    check(leak.lines.wait(listening(P41), 10), 'T8 setup: a helper of this engine outside PROC listens on %d' % P41)
    p2 = app.spawn(['poc.dt_source'], env=dt_env(P41, TMP / 't8' / 'after-leak.log'))
    p2.lines = Lines(p2.stdout)
    up = p2.lines.wait(listening(P41), 10)
    check(leak.poll() is not None and up, 'T8 spawn() ends a leaked helper of this engine and then listens (leak exit %s)' % leak.poll(),
          p2.lines.text()[-300:])
    app.kill_proc()
    o2 = make_orphan('t8-o2')
    O2 = o2['helper']
    d, m = run_fake_engine('t8-main', then='main', allowed=[(O2, o2['helper_ct'])], extra_env={'GSE_PORT': str(MAIN_PORT)})
    code = wait_exit(O2, max(0.1, 2.0 - (time.time() - m['main_at'])))
    check(code is not None, "T8 main()'s start-up thread ends the orphan O2 within 2 s (%.2f s after main())" % (time.time() - m['main_at']))
    check(wait_exit(L1, 0) is None and wait_exit(D1, 0) is None and f1.poll() is None, 'T8 and leaves L1, D1 and F1 alone')
    stop(m['runner'])
    for pid in (L1, D1, l1['engine']):
        end_watched(pid)
    stop(f1)
    # helper_mod_of: which command lines are helpers
    e_main = str(ROOT / 'engine' / 'main.py')
    cases = [([r'C:\Users\u\AppData\Roaming\Astra XO\ps5-editor\0.3.1\GTA6SaveEditor\GTA6SaveEditor.exe', '--mod', 'poc.dt_source'], 'poc.dt_source'),
             ([r'D:\old copy\GTA6SAVEEDITOR.EXE', '--mod', 'dl_worker', '{"a": 1}'], 'dl_worker'),
             ([sys.executable, '-u', e_main, '--mod', 'poc.dt_pair', '-'], 'poc.dt_pair'),
             ([r'C:\Python313\pythonw.exe', '-u', e_main.upper(), '--mod', 'poc.dt_source'], 'poc.dt_source'),
             ([r'C:\x\GTA6SaveEditor.exe'], None),                                       # a packaged engine
             ([sys.executable, '-u', e_main], None),                                    # a source engine
             ([sys.executable, '-c', 'import time', '--mod', 'poc.dt_source'], None),   # the decoy
             ([sys.executable, r'C:\other\engine\main.py', '--mod', 'poc.dt_source'], None),   # another tree's source helper
             ([r'C:\x\notepad.exe', '--mod', 'poc.dt_source'], None),
             ([r'C:\x\GTA6SaveEditor.exe', '--open', '--mod', 'x'], None),
             ([], None)]
    bad = [(c, app.helper_mod_of(c), want) for c, want in cases if app.helper_mod_of(c) != want]
    check(not bad, 'T8 helper_mod_of: packaged and source helpers yes; engines and decoys no (%d cases)' % len(cases), bad)
    t8_access_denied()


def t8_access_denied():
    """A real editor runs elevated: psutil may be refused on it. Cleanup must skip such a process, never crash, and with
    CLEANUP_SCOPE set it can never end a process this test did not start."""
    import psutil
    app, killed = APP, []

    class Fake:
        def __init__(self, pid, name, cmd=None, parent=None, deny=()):
            self.pid, self.info, self._cmd, self._parent, self._deny = pid, {'name': name}, cmd, parent, set(deny)

        def _maybe(self, what, value):
            if what in self._deny:
                raise psutil.AccessDenied(self.pid)
            return value

        def cmdline(self):
            return self._maybe('cmdline', self._cmd)

        def create_time(self):
            return self._maybe('create_time', 1.0)

        def parent(self):
            return self._maybe('parent', self._parent)

        def parents(self):
            return self._maybe('parent', [])

        def name(self):
            return self._maybe('name', self.info['name'])

        def children(self, recursive=False):
            return []

        def kill(self):
            killed.append(self.pid)

        def wait(self, timeout=None):
            return 0

        def is_running(self):
            return False

    exe = r'C:\Users\u\Desktop\gta6-save-editor-main\build_out\dist\GTA6SaveEditor\GTA6SaveEditor.exe'
    fakes = [Fake(900001, 'GTA6SaveEditor.exe', deny=('cmdline', 'create_time', 'parent', 'name')),      # elevated: refused
             Fake(900002, 'GTA6SaveEditor.exe', [exe, '--mod', 'poc.dt_source'], parent=None),            # an orphan, not ours
             Fake(900003, 'GTA6SaveEditor.exe', [exe, '--mod', 'poc.dt_source'], deny=('parent',))]       # refused parent
    row = types.SimpleNamespace(pid=900001, laddr=types.SimpleNamespace(ip='0.0.0.0', port=P41), type=socket.SOCK_STREAM,
                                status=psutil.CONN_LISTEN)
    real = (psutil.process_iter, psutil.net_connections, psutil.Process)

    def process(pid=None):
        if pid in (900001,):
            raise psutil.AccessDenied(pid)
        return real[2](pid)
    psutil.process_iter = lambda *a, **k: iter(fakes)
    psutil.net_connections = lambda *a, **k: [row]
    psutil.Process = process
    try:
        check(app._helper_mod(fakes[0]) is None, 'T8 unit: a process that refuses its command line is not a helper')
        try:
            left = app.end_orphans()
            err = None
        except Exception as e:
            left, err = None, repr(e)
        check(err is None and killed == [] and left == [],
              'T8 unit: end_orphans() skips refused and out-of-scope processes, ends nothing (killed %s)' % killed, err)
        # the same fakes with every fake in scope (no real process is ever a Fake): only the orphan whose command line
        # and parent could be read is ended; the refused ones are skipped
        app.CLEANUP_SCOPE = lambda proc: isinstance(proc, Fake)
        try:
            left = app.end_orphans()
        finally:
            app.CLEANUP_SCOPE = is_own
        check(killed == [900002] and left == [], 'T8 unit: in scope, only the readable orphan is ended (killed %s)' % killed)
        killed.clear()
        t0 = time.time()
        try:
            app.clear_ps5_ports('poc.dt_source')
            code, detail = None, ''
        except app.Fail as e:
            code, detail = e.code, e.detail
        check(code == 'port_in_use' and 'another program (pid 900001)' in detail and killed == [],
              'T8 unit: a refused holder -> port_in_use "another program", nothing ended (%.1f s)' % (time.time() - t0), detail)
        psutil.net_connections = lambda *a, **k: (_ for _ in ()).throw(psutil.AccessDenied(0))
        try:
            app.clear_ps5_ports('poc.dt_source')
            err = None
        except Exception as e:
            err = repr(e)
        check(err is None, 'T8 unit: the port check itself refused -> noted, the transfer goes on', err)
    finally:
        psutil.process_iter, psutil.net_connections, psutil.Process = real


# ================= T9: one helper per engine =================
def t9_one_helper():
    app = APP
    app.PS5_TCP, app.PS5_UDP = (P41, P41 + 1), (P41 + 2,)
    real_popen, events, helpers = app.subprocess.Popen, [], []

    class Recording(real_popen):
        def __init__(self, args, *a, **k):
            mine = '--mod' in [str(x) for x in args]
            if mine:
                events.append(sum(1 for h in helpers if h.poll() is None))
            super().__init__(args, *a, **k)
            if mine:
                helpers.append(self)
    app.subprocess.Popen = Recording
    try:
        p1 = app.spawn(['poc.dt_source'], env=dt_env(P41, TMP / 't9' / 'one.log'))
        p1.lines = Lines(p1.stdout)
        p1.lines.wait(listening(P41), 10)
        p2 = app.spawn(['poc.dt_source'], env=dt_env(P41, TMP / 't9' / 'two.log'))
        p2.lines = Lines(p2.stdout)
        up = p2.lines.wait(listening(P41), 10)
    finally:
        app.subprocess.Popen = real_popen
    check(events == [0, 0] and p1.poll() is not None and up,
          'T9 spawn twice: the first helper is gone before the second starts, and the second listens (%s)' % events, p2.lines.text()[-300:])
    app.kill_proc()
    n, good, rows = reps(50), 0, []
    for i in range(n):
        p = app.spawn(['poc.dt_source'], env=dt_env(P41, TMP / 't9' / 'loop.log'))
        p.lines = Lines(p.stdout)
        if not p.lines.wait(listening(P41), 10):
            rows.append((i, 'no listen', p.lines.text()[-200:]))
            app.kill_proc()
            continue
        app.kill_proc()
        s = socket.socket()
        try:
            s.bind(('0.0.0.0', P41))
            s.listen(1)
            good += 1
        except OSError as e:
            rows.append((i, repr(e)))
        finally:
            s.close()
    check(good == n, 'T9 kill_proc() then an immediate plain bind of %d: %d/%d' % (P41, good, n), rows)


# ================= T10: a job is never 'done' while its helper runs =================
def t10_worker(engine_dir, n, out, control):
    sys.dont_write_bytecode = True                      # the control imports app.py from the backup folder: no __pycache__ there
    sys.path.insert(0, engine_dir)
    if engine_dir != str(HERE):
        sys.path.insert(1, str(HERE))
    import app
    app.ROOT = ROOT                                     # the backup's own ROOT has no engine\main.py
    app.DATA = Path(out).parent / 'data'
    app.DATA.mkdir(parents=True, exist_ok=True)
    app.CLEANUP_SCOPE = lambda proc: False              # this worker may end nothing but its own job's helper
    held, bad, runs = [], 0, 0
    for i in range(n):
        app.JOB['status'] = 'idle'
        app.start_job('t10', lambda: held.append(app.spawn(['test_lifecycle', '--sleeper'])))
        while app.JOB['status'] == 'running':
            pass
        runs += 1
        if not held or held[-1].poll() is None:
            bad += 1
        if held:
            held[-1].wait(15)
        if control and bad >= 5:
            break
    Path(out).write_text(json.dumps({'runs': runs, 'bad': bad, 'helpers': len(held), 'alive': sum(1 for h in held if h.poll() is None)}))


def t10_race():
    results = {}
    for label, engine_dir, n, control in (('patched', HERE, reps(200), False), ('pre-round (control)', BEFORE / 'engine', reps(200), True)):
        d = TMP / 't10' / label.split()[0]
        d.mkdir(parents=True)
        w = start([sys.executable, '-I', '-B', HERE / 'test_lifecycle.py', '--t10-worker', engine_dir, n, d / 'out.json', int(control)],
                  env=clean_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            text = w.communicate(timeout=900)[0]
        except subprocess.TimeoutExpired:
            stop(w)
            text = 'timed out'
        try:
            results[label] = json.loads((d / 'out.json').read_text())
        except (OSError, ValueError):
            results[label] = {'error': text[-800:]}
    REPORT['T10'] = results
    r = results['patched']
    check(r.get('bad') == 0 and r.get('runs') == reps(200) and r.get('alive') == 0,
          "T10 a job leaves 'running' only after its helper is gone: %s/%s runs" % (r.get('runs', 0) - r.get('bad', 0), r.get('runs')), r)
    c = results['pre-round (control)']
    check(c.get('bad', 0) > 0, 'T10 control: the pre-round app.py fails this test (%s of %s runs)' % (c.get('bad'), c.get('runs')), c)


# ================= T11: port errors become port_in_use =================
class FakeHelper:
    def __init__(self, lines):
        self.stdout, self.pid, self.returncode = iter([x + '\n' for x in lines]), 0, 1

    def wait(self, *a):
        return 1

    def poll(self):
        return 1


def upload_parse(lines):
    """Runs the upload's output loop (_send_upload, through job_upload) over `lines` from a helper: the error code."""
    app = APP
    base = TMP / 'sessions'
    sess = base / ('s%d' % (len(list(base.glob('*'))) if base.exists() else 0))
    (sess / 'lib').mkdir(parents=True)
    saved = (app.spawn, app.run_tool, app.relay, app.time.sleep)
    app.spawn = lambda args, env=None, stdin_text=None: FakeHelper(lines)
    app.run_tool = lambda *a, **k: ''
    app.relay = lambda: types.SimpleNamespace(port=ORACLE_CLOSED)
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5 test', 'hostId': 'aabbccddeeff', 'firmware': '00000000'}, paired=True,
                     session=str(sess), user={'id': 'u1', 'name': 'Player'}, entryId=1, title='PPSA01547', readyToUpload=True,
                     slots=[{'file': 'sdimg_SAVEDATASARC0001', 'modified': False, 'items': [], 'changes': []}])
    saved_token, app.AXO_TOKEN = app.AXO_TOKEN, ''
    try:
        app.job_upload()
        return None, ''
    except app.Fail as e:
        return e.code, e.detail
    finally:
        app.spawn, app.run_tool, app.relay, app.time.sleep = saved
        app.AXO_TOKEN = saved_token


def pair_parse(lines):
    app = APP
    saved = (app.spawn, app.relay)
    app.spawn = lambda args, env=None, stdin_text=None: FakeHelper(lines)
    app.relay = lambda: types.SimpleNamespace(port=ORACLE_CLOSED)
    app.STATE.update(console={'host': '127.0.0.2', 'name': 'PS5 test', 'hostId': 'aabbccddeeff', 'firmware': '00000000'})
    try:
        app.job_pair()
        return None, ''
    except app.Fail as e:
        return e.code, e.detail
    finally:
        app.spawn, app.relay = saved


def t11_mapping():
    w10048 = 'OSError: [WinError 10048] Only one usage of each socket address (protocol/network address/port) is normally permitted'
    w10013 = 'OSError: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions'
    for name, lines in (('WinError 10048', ['[oracle] deriving keys via 127.0.0.1:1', 'Traceback (most recent call last):', w10048]),
                        ('WinError 10013', ['Traceback (most recent call last):', w10013]),
                        ('S3: the discovery port', ['[ddp] UDP 1006 is in use: [WinError 10048] Only one usage of each socket address']),
                        ('S3 with 10013', ['[ddp] UDP 1006 is in use: [WinError 10013] An attempt was made to access a socket'])):
        code, detail = upload_parse(lines)
        check(code == 'port_in_use', 'T11 upload: %s -> port_in_use (%s)' % (name, code), detail)
    code, _ = upload_parse(['[tcp] source listening on 1004; select GTA6 Save Editor on the PS5'])
    check(code == 'upload_failed', 'T11 upload: a helper that just ends -> upload_failed as before (%s)' % code)
    for name, msg, want in (('10048', 'Pairing stopped (OSError): [WinError 10048] Only one usage of each socket address', 'port_in_use'),
                            ('10013', 'Pairing stopped (OSError): [WinError 10013] An attempt was made to access a socket', 'port_in_use'),
                            ('a timeout', 'Pairing stopped (TimeoutError): pairing timed out before the PS5 request arrived', 'pair_failed')):
        code, _ = pair_parse([json.dumps({'type': 'status', 'message': 'Pairing listener ready.'}), json.dumps({'type': 'error', 'message': msg})])
        check(code == want, 'T11 pairing: %s -> %s (%s)' % (name, want, code))
    # dt_pair's own main() with a port taken (P1): its real message through the same mapping
    opts = json.dumps({'ps5Ip': '127.0.0.2', 'hostId': 'aabbccddeeff', 'systemVersion': '00000000', 'oracleHost': '127.0.0.1',
                       'oraclePort': ORACLE_CLOSED, 'prefixPath': str(TMP / 'pairing.bin'), 'duration': 1}) + '\n'
    for name, holder in (('UDP %d held' % (P41 + 2), 'udp'), ('TCP %d held' % P41, 'tcp'), ('nothing held', None)):
        h = None
        if holder == 'udp':
            h = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            h.bind(('0.0.0.0', P41 + 2))
        elif holder == 'tcp':
            h = socket.socket()
            h.bind(('127.0.0.1', P41))
            h.listen(1)
        env = helper_env(P41, TMP / 't11' / 'pair.log')
        p = start([sys.executable, '-u', HERE / 'main.py', '--mod', 'test_lifecycle', '--pair-driver', P41 + 2, P41], cwd=str(TMP), env=env,
                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        try:
            out = p.communicate(opts, timeout=20)[0]
        except subprocess.TimeoutExpired:
            stop(p)
            out = ''
        if h:
            h.close()
        code, detail = pair_parse(out.splitlines())
        want = 'pair_failed' if holder is None else 'port_in_use'
        check(code == want, 'T11 dt_pair main() with %s -> %s (%s)' % (name, want, code), out[-400:])


# ================= T12: the protocol is untouched =================
def defs(src):
    tree = ast.parse(src)
    return ({n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))},
            [ast.dump(n) for n in tree.body if not isinstance(n, (ast.FunctionDef, ast.ClassDef))])


BIND_LINE = re.compile(r'setsockopt|sys\.platform|\.bind\(|^\s*try:\s*$|except OSError as exc:|\[ddp\] UDP \{port\} is in use|'
                       r'os\._exit\(5\)|^\s*(else|elif\b.*):|^\s*#|^\s*$')
# 0.3.2, item ps5-pro: on purpose, the PS5's power request alone now picks its reply (power_reply_kind; serve_command's
# power-request branch with its [compat] line and the no_ipv6 marker, local_link_local's message), and every data channel
# gets its keys from the key service (derive_session; LOCAL_PSK, set in main, only for --ipv6). Those parts are checked
# against 0.3.1 by engine\test_ps5pro.py (C1-C6: the rest of serve_command and main line for line, and the replies).
PS5PRO_DEFS = {'power_reply_kind', 'serve_command', 'local_link_local', 'derive_session'}
PS5PRO_LINE = re.compile(r'\bLOCAL_PSK\b')
# 0.9.2: a PS5 that asks for IPv6 and never comes for its data is told another address of this PC on its next try (data_ways,
# pick_way and watch_data, new; DATA_WAIT and DATA_TRY; data_server gains one line, checked below). engine\test_ipv6.py checks them.
NEXT_TRY_DEFS = {'data_ways', 'pick_way', 'watch_data', 'refuse_other_console'}
NEXT_TRY_LINE = 'DATA_TRY["waiting"] = False'
# 0.3.2, item paid-by-content: an upload with no save held sends only the PS5's own files. own_files (new) checks each one,
# CheckedFile (new) streams the checked copy, and send_save_chunks gains one line that calls own_files (checked below).
# engine\test_paid_by_content.py checks them against 0.3.1 (C4-C5, and G: the records send_save_chunks sends).
PAID_DEFS = {'own_files', 'CheckedFile', 'send_save_chunks'}
PAID_LINE = 'assets = own_files(assets)'
# 1.2.5: Console Settings (Save Garage 1.61.0 by NotHGM, #436): a 0xB4 gets no answer and ends the transfer. serve_data's
# 0xB4 branch and refuse_console_settings (new); engine\test_ps5pro.py C4-C5 check them against 0.3.1 line for line.
CONSOLE_DEFS = {'serve_data', 'refuse_console_settings'}


def t12_protocol():
    for rel, allowed in (('dt_source.py', {'Tee', 'discovery_server', 'open_data_listener', 'main'}), ('dt_pair.py', {'pair'})):
        item = PS5PRO_DEFS | PAID_DEFS | NEXT_TRY_DEFS | CONSOLE_DEFS | {'data_server'} if rel == 'dt_source.py' else set()
        old_src = (BEFORE / 'vendor' / 'poc' / rel).read_text('utf-8')
        new_src = (ROOT / 'vendor' / 'poc' / rel).read_text('utf-8')
        (do, mo), (dn, mn) = defs(old_src), defs(new_src)
        if item:
            mn = [m for m in mn if not PS5PRO_LINE.search(m) and "id='DATA_TRY'" not in m and "id='DATA_WAIT'" not in m]   # LOCAL_PSK = False, 0.9.2's two
        changed = sorted(k for k in do if do[k] != dn.get(k))
        check(set(do) <= set(dn) and set(dn) - set(do) <= item and mo == mn and set(changed) <= allowed | item,
              'T12a %s: only %s changed (and the 0.3.2 ps5-pro, paid-by-content and 0.9.2 next-try parts: %s); every other function and all '
              'module code identical (changed: %s)' % (rel, sorted(allowed), sorted(item), changed))
        odd = []
        for name in changed:
            if name == 'Tee' or name in item:
                continue
            for line in difflib.ndiff(do[name].splitlines(), dn[name].splitlines()):
                if line[:2] in ('- ', '+ ') and not BIND_LINE.search(line[2:]) and not (item and PS5PRO_LINE.search(line[2:])):
                    odd.append('%s: %s' % (name, line))
        check(not odd, 'T12a %s: inside them only bind options, the bind and its error handling changed%s'
              % (rel, ' (and main\'s LOCAL_PSK)' if item else ''), odd)
    proto = ['srch_response', 'advertise', 'console_info', 'recv_body', 'user_registry_value', 'cache_pairing_prefix',
             'interactive_console', 'submit_packet', 'send_command_record']      # serve_data: 1.2.5, test_ps5pro.py C5
    do, dn = defs((BEFORE / 'vendor' / 'poc' / 'dt_source.py').read_text('utf-8'))[0], defs((ROOT / 'vendor' / 'poc' / 'dt_source.py').read_text('utf-8'))[0]
    ssc = [x for x in difflib.ndiff(do['send_save_chunks'].splitlines(), dn['send_save_chunks'].splitlines()) if x[:2] in ('- ', '+ ')]
    sd = [x for x in difflib.ndiff(do['data_server'].splitlines(), dn['data_server'].splitlines()) if x[:2] in ('- ', '+ ')]
    check(len(sd) == 1 and sd[0].startswith('+ ') and sd[0][2:].strip().startswith(NEXT_TRY_LINE), 'T12a data_server: identical but for 0.9.2\'s one line', sd)
    check(all(do[k] == dn[k] for k in proto) and len(ssc) == 1 and ssc[0].startswith('+ ') and ssc[0][2:].strip().startswith(PAID_LINE),
          'T12a SRCH/LAUNCH4 answers, send_save_chunks and the waits: byte-identical (serve_command and derive_session: '
          '0.3.2 ps5-pro, test_ps5pro.py; send_save_chunks but for the 0.3.2 paid-by-content line, test_paid_by_content.py)', ssc)
    tail = lambda s: s[s.index('print(f"[ddp] listening on UDP {port}"'):]
    check(tail(do['discovery_server']) == tail(dn['discovery_server']), 'T12a discovery_server after the bind (SRCH and LAUNCH4 replies): identical')
    # live: the same answers from an unmodified and a new helper
    answers, lat = {}, {'old': [], 'new': []}
    for kind in ('old', 'new', 'old', 'new', 'old', 'new'):
        t0 = time.time()
        p = start_helper(P41, TMP / 't12' / ('%s.log' % kind), old=kind == 'old')
        up = p.lines.wait(listening(P41), 10)
        lat[kind].append(time.time() - t0)
        if kind not in answers and up:
            srch = udp_ask(P41 + 2, b'SRCH * HTTP/1.1\n')
            launch = udp_ask(P41 + 2, b'LAUNCH4 * HTTP/1.1\n')
            with socket.create_connection(('127.0.0.1', P41), timeout=5) as s:
                hello = recv_exact(s, 64, 5)
            answers[kind] = (srch, launch, len(hello), hello[16:] == bytes(48))
        stop(p)
    o, n = answers.get('old'), answers.get('new')
    check(o and n and o[0] and o[1] and o[0] == n[0] and o[1] == n[1], 'T12b SRCH and LAUNCH4 replies of the old and new helper are byte-identical',
          (o, n))
    check(n and n[2] == 64 and n[3], 'T12b the TCP hello is 64 bytes with 48 zero bytes')
    med = {k: statistics.median(v) for k, v in lat.items()}
    REPORT['T12 spawn-to-listening (s, median of 3)'] = {k: round(v, 3) for k, v in med.items()}
    check(med['new'] < med['old'] + 0.5, 'T12c spawn to "listening": old %.2f s, new %.2f s' % (med['old'], med['new']))


# ================= T13: what this round must not touch =================
def no_key_lines(name, src):
    """0.3.2, the no-key rule: the lines (0-based, in `src`, one definition of app.py) that rule added there, when they are
    exactly those and stand where they must: need_key() as the first statement of a PS5 job or of the /api/account branch
    of H, and in diagnose `if not has_key: put('key', 'GarlicSaves key', 'fail', *NO_KEY_HEALTH)` right after its own
    put('key', ...). [] when the definition has none of them; None when they are anything else."""
    tree = ast.parse(src).body[0]
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
             and getattr(n.value.func, 'id', None) == 'need_key' and not n.value.args and not n.value.keywords]
    if name in ('job_upload', 'job_download', 'job_refresh_users', 'job_pair'):
        body = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
        return [calls[0].lineno - 1] if len(calls) == 1 and body and body[0] is calls[0] else (None if calls else [])
    if name == 'H':
        branch = [n for n in ast.walk(tree) if isinstance(n, ast.If) and ast.unparse(n.test) == "path == '/api/account'"]
        return [calls[0].lineno - 1] if len(calls) == 1 and len(branch) == 1 and branch[0].body[0] is calls[0] else (None if calls else [])
    if name == 'diagnose':
        ifs = [i for i, n in enumerate(tree.body) if isinstance(n, ast.If) and ast.unparse(n.test) == 'not has_key']
        if not ifs and not calls:
            return []
        n = tree.body[ifs[0]] if len(ifs) == 1 else None
        if (n and not calls and not n.orelse and len(n.body) == 1 and ast.unparse(n.body[0]) == "put('key', 'GarlicSaves key', 'fail', *NO_KEY_HEALTH)"
                and ast.unparse(tree.body[ifs[0] - 1]).startswith("put('key', 'GarlicSaves key',")):
            return list(range(n.lineno - 1, n.end_lineno))
        return None
    return None if calls else []


def t13_untouched():
    h = hashlib.sha256((ROOT / 'backups' / 'before-save-limits' / 'engine' / 'app.py').read_bytes()).hexdigest()
    check(h == SAVE_LIMITS_APP_SHA, 'T13 backups\\before-save-limits\\engine\\app.py is unchanged')
    check(not list(BEFORE.rglob('__pycache__')), 'T13 nothing was written into backups\\before-round2 (no __pycache__ from the control)')
    # 0.6.4 (the owner: "the engine tests that fail now ... how to fix it?"): pinned to the last published editor, line for
    # line (engine\test_pins.py: 0.6.3, plus this update's own lines); every update since this round changed some of these
    # definitions on purpose, each with its own tests, so the old base could never pass again
    import test_pins
    keep = ['job_upload', 'settle_save', 'loader_watch', 'idle_watch', 'H', 'job_download', 'job_refresh_users', 'answer_account',
            'ask_account', 'restore_session', 'unlock_slots', 'load_account', '_import_slot', 'job_restore', 'diagnose', 'public_state']
    diff = test_pins.drift('app.py', keep)
    check(not diff, 'T13 the upload flow (3 s grace, settle order), loader_watch, idle_watch, /api/cancel and /api/quit are as in %s, '
          'line for line (but for this update\'s pinned lines)' % test_pins.BASE_NAME, diff)
    check(not test_pins.drift('app.py', ['_send_upload']), 'T13 _send_upload: as in %s, line for line' % test_pins.BASE_NAME,
          test_pins.diff_of('app.py', '_send_upload'))
    names = test_pins.changed('app.py')
    REPORT['T13 app.py top-level definitions changed this round'] = names
    print('     recorded: app.py definitions changed since %s: %s' % (test_pins.BASE_NAME, ', '.join(names) or '-'))


# ================= T15: the exe imports its own modules (needs --exe) =================
IMPORT_PROBE = '''"""GTA6SaveEditor.exe --mod gse_import_probe (test_lifecycle T15): imports app as the engine does, writes what it
got to PROBE_OUT. Never calls app.main()."""
import json, os, sys
rep = {'path': list(sys.path)}
try:
    import json as j2
    rep['json_loose'] = bool(getattr(j2, 'LOOSE', False))
    import app
    class NoKey:
        headers = {}
    rep.update(app_loose=bool(getattr(app, 'LOOSE', False)), owner_build=app.OWNER_BUILD, astraxo_only=app.ASTRAXO_ONLY,
               frozen=app.FROZEN, data=str(app.DATA), served_without_key=app.H._authorized(NoKey()),
               build_kind_loose=bool(getattr(sys.modules.get('build_kind'), 'LOOSE', False)))
    from poc.dt_discovery import SRCH, parse_response      # as app.sweep() does: the helpers' modules are still found
    rep['vendor_ok'] = bool(SRCH) and callable(parse_response)
except BaseException:
    import traceback
    rep['error'] = traceback.format_exc()
with open(os.environ['PROBE_OUT'], 'w', encoding='utf-8') as f:
    json.dump(rep, f)
'''
LOOSE = 'LOOSE = True\nOWNER_BUILD = True\nASTRAXO_ONLY = False\n'      # what a file dropped in to change the kind would say


def compare_build(folder):
    r = subprocess.run([sys.executable, '-I', ROOT / 'tools' / 'compare_build.py', '--build', folder], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=180)
    return r.returncode, {l.split(':')[0][6:].strip(): l for l in r.stdout.splitlines() if l.startswith('CHECK ')}


def t15_frozen_imports(exe):
    """2026-12-01 review (build kinds): in the exe, a file dropped into a folder on its path (engine\\app.py,
    vendor\\app.pyw, python3.13\\lib-dynload\\app.py, _internal\\app.py, engine\\build_kind.py, engine\\json.py) never
    stands in for one of its own modules (main.py puts the exe's archive first); "Astra XO only" holds with
    astraxo_only.flag deleted (compiled into the kind file); compare_build.py names every such file. On a copy of the
    throwaway build in the temp folder, run only with --mod, its home and AppData in the temp folder."""
    dst = TMP / 't15' / 'GTA6SaveEditor'
    shutil.copytree(Path(exe).parent, dst)
    code, checks = compare_build(dst)
    kind = 'owner' if 'the owner build' in checks.get('build kind', '') else 'user' if 'the user build' in checks.get('build kind', '') else None
    check(code == 0 and kind, 'T15 the copy of the build passes compare_build.py (kind %s)' % kind, checks)
    internal = dst / '_internal'
    (internal / 'astraxo_only.flag').unlink()
    planted = [internal / 'engine' / 'app.py', internal / 'vendor' / 'app.pyw', internal / 'python3.13' / 'lib-dynload' / 'app.py',
               internal / 'app.py', internal / 'engine' / 'build_kind.py', internal / 'engine' / 'json.py', dst / 'app.py']
    for f in planted:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(LOOSE)
    code, checks = compare_build(dst)
    line = checks.get('loose modules', '')
    missed = [str(f.relative_to(dst)) for f in planted if str(f.relative_to(dst)) not in line]
    check(code == 1 and ': FAIL' in line and not missed and ': FAIL' in checks.get('astraxo flag', ''),
          'T15 compare_build.py names every file that could stand in for a module of the exe, and the missing flag', (line, missed))
    (internal / 'vendor' / 'gse_import_probe.py').write_text(IMPORT_PROBE)
    home, out = TMP / 't15' / 'home', TMP / 't15' / 'probe.json'
    for d in ('Local', 'Roaming', 'temp'):
        (home / d).mkdir(parents=True, exist_ok=True)
    env = clean_env()
    env.update(USERPROFILE=str(home), LOCALAPPDATA=str(home / 'Local'), APPDATA=str(home / 'Roaming'), TEMP=str(home / 'temp'),
               TMP=str(home / 'temp'), PROBE_OUT=str(out))
    p = start([dst / 'GTA6SaveEditor.exe', '--mod', 'gse_import_probe'], cwd=str(TMP), env=env, stdin=subprocess.DEVNULL,
              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    try:
        piped = p.communicate(timeout=90)[0]
    except subprocess.TimeoutExpired:
        stop(p)
        piped = ''
    try:
        rep = json.loads(out.read_text('utf-8'))
    except (OSError, ValueError) as e:              # e.g. a json.py dropped in stood in for the real one: no report
        rep = {'error': 'no report (%r): %s' % (e, piped[-800:])}
    REPORT['T15 frozen sys.path'] = rep.get('path')
    check(p.returncode == 0 and not rep.get('error') and rep.get('frozen') is True and str(rep.get('data', '')).startswith(str(home)),
          'T15 the copy runs the probe (frozen, its data in the temp home folder; exit %s)' % p.returncode, rep)
    check(rep.get('app_loose') is False and rep.get('json_loose') is False and rep.get('build_kind_loose') is False,
          'T15 app, build_kind and json are the exe\'s own, not the files dropped beside them', rep)
    check(rep.get('vendor_ok') is True, 'T15 the engine still imports the helpers\' modules from vendor (poc.dt_discovery)', rep)
    check(rep.get('owner_build') is (kind == 'owner'), 'T15 the kind stays the one built in (%s)' % kind, rep)
    check(rep.get('astraxo_only') is True and rep.get('served_without_key') is False,
          'T15 Astra XO only with astraxo_only.flag deleted: nothing served without Astra XO\'s key', rep)
    path = [os.path.normcase(p) for p in rep.get('path') or []]
    base = os.path.normcase(str(internal))
    data = [os.path.normcase(str(internal / s)) for s in ('engine', os.path.join('engine', 'workers'), 'vendor')]
    check(len(path) > 4 and path[0].endswith('base_library.zip') and path[1] == base and path[-3:] == data,
          'T15 the path: base_library.zip, the exe\'s archive, then the rest, the data folders last', rep.get('path'))


# ================= T16: the exe finds the data of the editor (needs --exe) =================
DATA_PROBE = '''"""GTA6SaveEditor.exe --mod gse_data_probe (test_lifecycle T16): what the built program reads of its own data."""
import json, os
rep = {}
try:
    import shutil
    import garlic
    from poc import dt_resign
    rep['curl'] = [shutil.which('curl'), garlic.Garlic(server='http://127.0.0.1:9', proxy='').curl, dt_resign.CURL_BIN]
    import car_editor, neon_vehicles as nv
    page = car_editor.page()
    rep['page'] = len(page or b'')
    rep['models'] = len(car_editor.load()['cars'])
    rep['car'] = len((car_editor.car('buffalo6') or {}).get('w') or '')
    import characters, own_looks
    looks = own_looks.characters.looks()
    rep['looks'] = [len(looks), len({(x['id'], x['inv']) for x in looks}), len(characters.CL.NK.RECORDS), len(characters.look_kits(1))]
    rep['offer'] = len(nv.catalog_data()['offer'])
    look = next(x for x in json.loads(page)['looks'] if x[0] == 'police')
    words = [look[3][k:k + 8] for k in range(0, len(look[3]), 8)]
    e = nv.pick_entry('buffalo6|f=' + ','.join(words))
    rep['police'] = e is not None and all(int(w, 16) in [p & 0xffffffff for p in e['build']['parts']] for w in words)
except BaseException:
    import traceback
    rep['error'] = traceback.format_exc()[-1500:]
with open(os.environ['PROBE_OUT'], 'w', encoding='utf-8') as f:
    json.dump(rep, f)
'''


def t16_frozen_data(exe):
    """2026-12-14: 1.2.0 went out with a Car Editor that could not read its parts ("catalog_missing"): the file was in the build,
    but car_editor.py looked for it beside the module, which is no folder in a built program. Every test ran from the source.
    So the exe itself is asked, in a temp home folder: the page's data, one car, and a one-click look on it."""
    dst = TMP / 't16' / 'GTA6SaveEditor'
    shutil.copytree(Path(exe).parent, dst)
    (dst / '_internal' / 'vendor' / 'gse_data_probe.py').write_text(DATA_PROBE)
    home, out = TMP / 't16' / 'home', TMP / 't16' / 'probe.json'
    for d in ('Local', 'Roaming', 'temp'):
        (home / d).mkdir(parents=True, exist_ok=True)
    env = clean_env()
    env.update(USERPROFILE=str(home), LOCALAPPDATA=str(home / 'Local'), APPDATA=str(home / 'Roaming'), TEMP=str(home / 'temp'),
               TMP=str(home / 'temp'), PROBE_OUT=str(out))
    other = TMP / 't16' / 'other'                # a curl that is not Windows' own, first in PATH (test_garlic_reach R21)
    other.mkdir()
    (other / 'curl.cmd').write_text('@exit /b 1\n')
    path = next((k for k in env if k.upper() == 'PATH'), 'PATH')
    env[path] = str(other) + os.pathsep + env.get(path, '')
    p = start([dst / 'GTA6SaveEditor.exe', '--mod', 'gse_data_probe'], cwd=str(TMP), env=env, stdin=subprocess.DEVNULL,
              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    try:
        piped = p.communicate(timeout=120)[0]
    except subprocess.TimeoutExpired:
        stop(p)
        piped = 'no answer in 120 s'
    try:
        rep = json.loads(out.read_text('utf-8'))
    except (OSError, ValueError) as e:
        rep = {'error': 'no report (%r): %s' % (e, piped[-800:])}
    check(rep.get('page', 0) > 500000 and rep.get('models') == 324, 'T16 the exe reads the parts of the Car Editor', rep)
    check(rep.get('offer', 0) > 400 and rep.get('car', 0) > 100, 'T16 and the cars with their parts', rep)
    check(rep.get('police') is True and not rep.get('error'), 'T16 and puts the police look on a car', rep)
    k = rep.get('looks') or [0, 0, 0, 0]
    # 2.0.0: 1272 = Save Garage's 1246 offered looks + the 26 new looks of engine/new_looks.py (the alien, the demons, the farm
    # monster, the ghosts, Mr. Mangrove, the merman and 15 story people; branch f200-swaps)
    check(k[:3] == [1272, 1272, 4] and k[3] > 1000, 'T16 and the looks of Characters, Niko Bellic too (1.2.3), and the 26 new ones (2.0.0)', k)
    c = [str(x).lower() for x in rep.get('curl') or ['', '', '']]
    check(c[0].startswith(str(other).lower()) and c[1] == c[2] and c[1].endswith('system32\\curl.exe'),
          'T16 with another curl first in PATH the exe uses Windows\' own for GarlicSaves (1.2.1)', rep.get('curl'))


# ================= main =================
TESTS = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'T8', 'T9', 'T10', 'T11', 'T12', 'T13', 'T15', 'T16']


def main():
    global TMP, APP
    args, pick = sys.argv[1:], []
    i, report = 0, None
    while i < len(args):
        a = args[i]
        if a == '--exe':
            OPT['exe'] = str(Path(args[i + 1]).resolve()); i += 1
        elif a == '--scale':
            OPT['scale'] = float(args[i + 1]); i += 1
        elif a == '--report':
            report = args[i + 1]; i += 1
        elif a == '--keep':                             # keep the temp folder (logs) to look at afterwards
            OPT['keep'] = True
        elif a.upper() in TESTS:
            pick.append(a.upper())
        else:
            raise SystemExit('unknown argument %r' % a)
        i += 1
    pick = pick or TESTS
    if os.name != 'nt':
        raise SystemExit('these tests are for Windows')
    TMP = Path(tempfile.mkdtemp(prefix='gse-life-'))
    sys.path.insert(0, str(HERE))
    import app
    APP = app
    app.DATA = TMP / 'data'                             # never the real data folder (source mode would use E\data)
    app.DATA.mkdir(parents=True)
    app.PS5_TCP, app.PS5_UDP = (P41, P41 + 1), (P41 + 2,)
    app.CLEANUP_SCOPE = is_own
    app.G.key = 'test-key'          # 0.3.2: upload and pairing (T11) need this PC's GarlicSaves key, else no_key; never sent here
    app.G.server = 'http://127.0.0.1:9'                 # nothing here may reach GarlicSaves
    exe = OPT['exe']
    if exe and Path(exe).name.lower() != 'gta6saveeditor.exe':
        raise SystemExit('--exe must be a GTA6SaveEditor.exe')
    t_start = time.time()
    try:
        for name in pick:
            t0 = time.time()
            print('---- %s' % name, flush=True)
            try:
                {'T1': t1_bind_matrix, 'T2': t2_rebind, 'T3': t3_two_helpers, 'T5': lambda: t5_engine_death(exe), 'T6': t6_layers,
                 'T7': t7_watchdog, 'T8': t8_cleanup, 'T9': t9_one_helper, 'T10': t10_race, 'T11': t11_mapping,
                 'T12': t12_protocol, 'T13': t13_untouched, 'T15': lambda: exe and t15_frozen_imports(exe), 'T16': lambda: exe and t16_frozen_data(exe),
                 'T4': lambda: (t4_dead_pipe(), t4_engine_crash(), t4_scrub(), exe and t4_window_control(), exe and t4_dead_pipe(exe),
                                exe and t4_frozen_errors(exe))}[name]()
                if name in ('T4', 'T15', 'T16') and not exe:
                    print('     %s skipped: no --exe given' % ('T4c-e' if name == 'T4' else name))
            except Exception:
                import traceback
                check(False, '%s raised' % name, traceback.format_exc()[-1500:])
            finally:
                APP.kill_proc()
                cleanup_all()
            print('     (%s took %.1f s)' % (name, time.time() - t0), flush=True)
    finally:
        cleanup_all()
        alive = [p.pid for p in POPENS if p.poll() is None]
        if report:
            REPORT['passed'], REPORT['failed'] = len(PASSED), FAILED
            Path(report).write_text(json.dumps(REPORT, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else repr(o)), 'utf-8')
        if OPT.get('keep'):
            print('kept: %s' % TMP)
        else:
            shutil.rmtree(TMP, ignore_errors=True)
    print('%d/%d passed in %.0f s%s' % (len(PASSED), len(PASSED) + len(FAILED), time.time() - t_start,
                                       '' if not alive else ' (still running: %s)' % alive))
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--sleeper':
        sleeper()
    elif len(sys.argv) > 2 and sys.argv[1] == '--fake-engine':
        fake_engine(sys.argv[2])
    elif len(sys.argv) > 2 and sys.argv[1] == '--launcher':
        launcher(sys.argv[2])
    elif len(sys.argv) > 3 and sys.argv[1] == '--pair-driver':
        pair_driver(sys.argv[2], sys.argv[3])
    elif len(sys.argv) > 5 and sys.argv[1] == '--t10-worker':
        t10_worker(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5] == '1')
    else:
        main()
