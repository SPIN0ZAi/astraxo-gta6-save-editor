"""Save Garage bridge (Trial, 2026-12-14 in the owner's copy; every build on Windows since 2026-12-17 as the "Free key"
switch: NotHGM said yes, as long as his name shows, "Save Garage by NotHGM"). The owner: "can't we just merge his tool
with ours, only when doing his job ... bridge to him only when calling and then going back to mine".

Save Garage (by NotHGM, github.com/NotHGM/save-garage) stays its own program: the official copy the user installed (or
that engine/sginstall.py installed from NotHGM's GitHub releases), unchanged. While the bridge is on, pairing, the
download, the unlock, the lock and the upload are done by that copy, through its local API (its docs/API.md), and this
editor does the editing. Which service unlocks and locks a save (GarlicSaves, Save Garage's free backup service or the
user's own PS5) is Save Garage's choice and follows the user's settings there. This editor never reads its relay.token,
its config.json or its sign-in (sign_in() only starts Save Garage's own GarlicSaves sign-in and shows its code), and
never talks to savegarage.dev's relay itself.

Its engine is started without a window, on a free port of 127.0.0.1, with a token made for this start, and only while a
job needs it, one at a time (two engines must never share its data folder). It ends when its standard input closes
(SAVEGARAGE_LIFELINE=stdin), so it never outlives this editor.

Files: a download is read from Save Garage's own data folder (state.dataFolder), which keeps a download in the same
layout as this editor (both come from CoreyLyu76's gta6-save-editor). It is copied, never changed there.
"""
import hashlib, json, os, re, secrets, shutil, socket, subprocess, threading, time, urllib.error, urllib.request
from pathlib import Path

MIN_VERSION = (1, 59, 4)        # the first one that waits for its backup service while GarlicSaves' free queue is closed
NOWIN = 0x08000000 if os.name == 'nt' else 0
PORT_OF_WEB = 7283              # Save Garage's own address when the user opened its web version
START_SECONDS = 90              # an update staged by Save Garage is put in at its start, which takes longer
APP = None                      # tests: the folder with engine/main.py
PYTHON = None                   # tests: the Python that runs it
EXTRA_ENV = {}                  # tests: other ports, another data folder
AUTOSAVE, AUTOSAVE_MAX = 'sdimg_sce_sdmemory', 2080000     # its limit (its engine/savedit.py): a bigger edited Autosave is refused there
NAME = re.compile(r'sdimg_(SAVEDATASARC\d{4}|sce_sdmemory)')
SIGNIN_PAGE = 'https://garlicsaves.com/'    # the only place its GarlicSaves sign-in may send the user (app.py's own sign-in too)


class SGError(Exception):
    """code: Save Garage's own error code, or one of this module (sg_*); detail: its words."""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code, self.detail = code, str(detail or '')[:300]


REGISTRY = os.name == 'nt'      # tests: False (only the folder under LOCALAPPDATA counts, never the copy on this PC)
UNINSTALL = r'Software\Microsoft\Windows\CurrentVersion\Uninstall'


def registered_dir():
    """2.0.0 (review): where Windows says this user's Save Garage is installed (its uninstall entry, by NotHGM), or None.
    Its installer lets the user pick another folder or drive; a later install goes there again. Only read."""
    if not REGISTRY:
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as e:
                        if winreg.QueryValueEx(e, 'DisplayName')[0] == 'Save Garage' and winreg.QueryValueEx(e, 'Publisher')[0] == 'NotHGM':
                            loc = winreg.QueryValueEx(e, 'InstallLocation')[0]
                            if isinstance(loc, str) and loc.strip():
                                return Path(loc.strip().strip('"'))
                except OSError:
                    continue
    except (OSError, ImportError):
        pass
    return None


def default_dir():
    """The folder its installer uses unless the user picked another: LOCALAPPDATA, Programs, Save Garage; or None."""
    if os.name != 'nt' or not os.environ.get('LOCALAPPDATA'):
        return None
    return Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'Save Garage'


def app_dir():
    """The installed app's folder with its engine and its own Python, or None. The folder Windows has for it comes first."""
    if APP:
        return Path(APP)
    for top in (registered_dir(), default_dir()):
        d = top / 'app' if top else None
        if d and (d / 'engine' / 'main.py').is_file() and (d / 'python' / 'python.exe').is_file():
            return d
    return None


def install_dir():
    """The folder Save Garage is installed in (or goes to): what its installer writes."""
    if APP:
        return Path(APP).parent
    d = app_dir()
    return d.parent if d else registered_dir() or default_dir()


def procs_in(folder):
    """2.0.0 (review): the names of the programs running from `folder` (also a Save Garage engine another program started, which
    is_open() cannot see): its files are in use then, so it is not installed over. Windows only; [] when it cannot tell."""
    if os.name != 'nt' or not folder:
        return []
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)      # its own: ctypes.windll.kernel32 elsewhere keeps its defaults
    k.K32EnumProcesses.restype, k.K32EnumProcesses.argtypes = wintypes.BOOL, (ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    k.OpenProcess.restype, k.OpenProcess.argtypes = wintypes.HANDLE, (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    k.CloseHandle.restype, k.CloseHandle.argtypes = wintypes.BOOL, (wintypes.HANDLE,)
    n = 2048
    while True:
        ids, got = (wintypes.DWORD * n)(), wintypes.DWORD()
        if not k.K32EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(got)):
            return []
        if got.value < ctypes.sizeof(ids):
            break
        n *= 2
    try:
        root = os.path.normcase(os.path.abspath(str(folder))).rstrip('\\') + '\\'
    except (OSError, ValueError):
        return []
    out, buf = [], ctypes.create_unicode_buffer(32768)
    for pid in ids[:got.value // ctypes.sizeof(wintypes.DWORD)]:
        h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION: its file name only
        if not h:
            continue
        try:
            size = wintypes.DWORD(len(buf))
            if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) and os.path.normcase(buf.value).startswith(root):
                out.append(os.path.basename(buf.value))
        finally:
            k.CloseHandle(h)
    return out


def version():
    """The installed Save Garage's version as text, or None."""
    d = app_dir()
    if d is None:
        return None
    try:
        v = json.loads((d / 'build.json').read_text('utf-8')).get('version')
    except (OSError, ValueError, AttributeError):
        return None
    return v if isinstance(v, str) and re.fullmatch(r'\d+(\.\d+){1,3}', v) else None


def find():
    v = version()
    return {'installed': app_dir() is not None, 'version': v, 'min': '.'.join(map(str, MIN_VERSION)),
            'ok': bool(v) and tuple(int(x) for x in v.split('.')) >= MIN_VERSION}


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # 127.0.0.1 never goes through a proxy


def is_open():
    """True when the user has Save Garage open: two engines must not use its data folder at the same time."""
    if APP:
        return False
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq Save Garage.exe', '/NH', '/FO', 'CSV'], capture_output=True,
                             timeout=20, creationflags=NOWIN).stdout
        if b'save garage.exe' in out.lower():
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        with OPENER.open('http://127.0.0.1:%d/api/state' % PORT_OF_WEB, timeout=2) as r:
            return b'"titles"' in r.read()
    except (OSError, ValueError):
        return False


def same_save(a, b):
    """Two game files hold the same save: equal but for the zero bytes after the JSON, which Save Garage writes anew."""
    return a.rstrip(b'\0') == b.rstrip(b'\0')


def sha(data):
    return hashlib.sha256(data.rstrip(b'\0')).hexdigest()


ONE = threading.Lock()          # 2026-12-17: one run of its engine at a time (a job, the free key's setup): never two on its data


class Garage:
    """One run of Save Garage's engine, as a context manager. stop() true: cancel (there too) and raise 'cancelled'."""

    def __init__(self, log=lambda m: None, stop=lambda: False):
        self.log, self.stop = log, stop
        self.p = self.port = self.token = self.link = None
        self.held = False

    def __enter__(self):
        try:
            self.start()
        except BaseException:
            self.close()
            raise
        return self

    def __exit__(self, *a):
        self.close()

    def start(self):
        if not self.held:
            if not ONE.acquire(blocking=False):
                raise SGError('sg_in_use')      # this editor runs it for another task right now
            self.held = True
        f = find()
        if not f['installed']:
            raise SGError('sg_missing')
        if not f['ok']:
            raise SGError('sg_old', f['version'] or '')
        if is_open():
            raise SGError('sg_open')
        d = app_dir()
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        self.token = secrets.token_urlsafe(32)
        # nothing of this editor's own settings, and above all not Astra XO's token, goes to another program
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('SAVEGARAGE_', 'GSE_', 'AXO_', 'ASTRA', 'DT_', 'PYTHON', '_MEI', '_PYI'))}
        env.update(SAVEGARAGE_DESKTOP='1', SAVEGARAGE_NO_BROWSER='1', SAVEGARAGE_PORT=str(self.port), SAVEGARAGE_TOKEN=self.token,
                   SAVEGARAGE_LIFELINE='stdin', **EXTRA_ENV)
        self.p = subprocess.Popen([PYTHON or str(d / 'python' / 'python.exe'), str(d / 'engine' / 'main.py')], cwd=str(d), env=env,
                                  stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN)
        end = time.monotonic() + START_SECONDS
        while True:
            try:
                st = self.state()
                if 'titles' in st:
                    self.log('Save Garage %s started in the background' % st.get('version'))
                    return
            except SGError:
                pass
            if self.stop():
                raise SGError('cancelled')
            if self.p.poll() is not None:
                raise SGError('sg_start', 'it ended with code %s' % self.p.returncode)
            if time.monotonic() > end:
                raise SGError('sg_start', 'no answer in %d s' % START_SECONDS)
            time.sleep(0.4)

    def call(self, path, body=None, raw=None, timeout=60):
        """GET (no body) or POST one address of its API: the JSON answer. An error answer raises with Save Garage's code."""
        h = {'X-SaveGarage-Token': self.token}
        data = None
        if raw is not None:
            data, h['Content-Type'] = raw, 'application/octet-stream'
        elif body is not None:
            data, h['Content-Type'] = json.dumps(body).encode(), 'application/json'
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path), data=data, headers=h)
        try:
            with OPENER.open(req, timeout=timeout) as r:
                out = json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            try:
                j = json.loads(e.read().decode('utf-8'))
            except (OSError, ValueError):
                j = None
            j = j if isinstance(j, dict) else {}
            raise SGError(str(j.get('error') or 'http_%d' % e.code), j.get('detail'))
        except (OSError, ValueError) as e:
            raise SGError('sg_gone', type(e).__name__)
        if not isinstance(out, dict):
            raise SGError('sg_gone', 'odd answer')
        return out

    def state(self):
        return self.call('/api/state', timeout=30)

    def job(self, path, body=None, raw=None, on_state=lambda st: None):
        """Start one of its jobs and follow it to its end: the state then. Raises with the job's error code."""
        self.call(path, body or {}, raw)
        gone = 0
        while True:
            try:
                st, gone = self.state(), 0
            except SGError:
                gone += 1
                if self.p.poll() is not None or gone >= 5:
                    raise SGError('sg_gone')
                time.sleep(1)
                continue
            j = st.get('job') or {}
            on_state(st)
            if j.get('status') == 'error':
                e = j.get('error') or {}
                raise SGError(str(e.get('code') or 'internal'), e.get('detail'))
            if j.get('status') != 'running':
                return st
            if self.stop():
                raise SGError('cancelled')      # close() cancels it there and ends the engine
            time.sleep(0.7)

    def console(self, host, host_id):
        """Choose the PS5 there. The same console ID must answer: never another PS5 that took the address."""
        st = self.call('/api/console', {'host': host})
        if str((st.get('console') or {}).get('hostId') or '').upper() != str(host_id or '').upper():
            raise SGError('console_not_found')
        return st

    def session_dir(self, st, host_id, key):
        """The folder of a download ('<date>') or of a recovery copy ('<date>/<id>') in its data folder."""
        root = st.get('dataFolder')
        m = re.fullmatch(r'(\d{8}-\d{6})(?:/([0-9a-f]{24}))?', str(key))
        if not root or not m or not re.fullmatch(r'[0-9A-Fa-f]{6,32}', str(host_id)):
            raise SGError('sg_layout')
        d = Path(root) / 'consoles' / str(host_id) / 'sessions' / m[1]
        d = d / 'recoveries' / m[2] if m[2] else d
        if not d.is_dir():
            raise SGError('sg_layout', 'that download is not in its folder')
        return d

    def recovery_key(self, st, host_id):
        """The recovery copy it has open now, '<date>/<id>' (it keeps that name in the PS5's folder), or None."""
        try:
            k = (Path(st['dataFolder']) / 'consoles' / str(host_id) / 'active-recovery.txt').read_text('ascii').strip()
        except (OSError, KeyError, TypeError, ValueError):
            return None
        return k if re.fullmatch(r'\d{8}-\d{6}/[0-9a-f]{24}', k) else None

    def sign_in(self, on_code=lambda code, left: None):
        """2026-12-17, the free key: Save Garage's own GarlicSaves sign-in (its POST /api/signin, a device code), when it has
        none. on_code(code, seconds left) while the user approves the code on GarlicSaves' page (open_signin opens it). Of its
        state only garlic.signedIn and garlic.signin's status, code, link and expiresIn are read: never a key, never its
        config.json. Raises with 'signin_<its error>' when it stops, 'cancelled' when stop() asks."""
        st = self.state()
        if (st.get('garlic') or {}).get('signedIn') is True:
            return
        self.call('/api/signin', {})
        self.link, asked = None, time.monotonic()
        try:
            while True:
                g = self.state().get('garlic') or {}
                s = g.get('signin') if isinstance(g.get('signin'), dict) else {}
                if g.get('signedIn') is True:
                    return
                status = str(s.get('status') or '')
                if status == 'error':
                    raise SGError('signin_' + re.sub(r'[^a-z_]', '', str(s.get('error') or 'internal'))[:40], s.get('detail'))
                if status == 'waiting' and isinstance(s.get('code'), str):
                    link = str(s.get('link') or '')
                    if not link.startswith(SIGNIN_PAGE):      # only GarlicSaves' own page, as this editor's own sign-in
                        raise SGError('signin_bad_link', 'not a GarlicSaves address')
                    self.link = link
                    on_code(s['code'][:32], s.get('expiresIn') if type(s.get('expiresIn')) is int else None)
                elif status in ('idle', 'done') and time.monotonic() - asked > 15:
                    raise SGError('signin_internal', 'it stopped without a sign-in')
                if self.stop():
                    raise SGError('cancelled')
                time.sleep(1)
        except BaseException:
            try:
                self.call('/api/signin/cancel', {}, timeout=5)    # a key GarlicSaves gives after this is not kept there
            except SGError:
                pass
            raise
        finally:
            self.link = None

    def close(self):
        p = self.p
        try:
            if p is None:
                return
            if p.poll() is None:
                try:
                    self.call('/api/cancel', {}, timeout=5)
                except SGError:
                    pass
            try:
                p.stdin.close()             # its lifeline: it ends its own helpers, then itself
            except OSError:
                pass
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                if os.name == 'nt':         # only the process started here, by its ID, with its own children
                    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, creationflags=NOWIN, timeout=15)
                else:
                    p.kill()
            self.p = None
            self.log('Save Garage closed')
        finally:
            if self.held:
                self.held = False
                ONE.release()


def slot_names(st):
    """(saves it has unlocked, saves it has not) of the open download: [{file, savedAt}]."""
    ready, waiting = [], []
    for s in st.get('slots') or []:
        if NAME.fullmatch(str(s.get('file') or '')):
            (waiting if s.get('decrypt') else ready).append({'file': s['file'], 'savedAt': s.get('savedAt')})
    return ready, waiting


def copy_dec(src, sess, name):
    if not NAME.fullmatch(name) or not (Path(src) / 'dec' / name).is_dir():
        raise SGError('sg_layout', 'no unlocked copy')
    to = Path(sess) / 'dec' / name
    shutil.rmtree(to, ignore_errors=True)
    shutil.copytree(Path(src) / 'dec' / name, to)


def copy_session(src, sess, names):
    """Copy a download of Save Garage into this editor's session folder `sess`: the transfer library, the PS5's own files
    and the unlocked folders of `names`. Nothing in Save Garage's folder changes."""
    src, sess = Path(src), Path(sess)
    if not (src / 'lib' / 'Transfer-Metadata' / 'metadata.db').is_file() or not (src / 'orig').is_dir():
        raise SGError('sg_layout', 'the download is not laid out as expected')
    sess.mkdir(parents=True)
    for d in ('lib', 'orig'):
        shutil.copytree(src / d, sess / d)
    for n in names:
        copy_dec(src, sess, n)
