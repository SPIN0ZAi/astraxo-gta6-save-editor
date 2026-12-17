r"""The Free key's setup (Trial, 2026-12-17): engine\sginstall.py and app.py's sg_switch (the switch in the GarlicSaves card).

  python -I engine/test_sginstall.py

  I  sginstall alone, against a stand-in GitHub on 127.0.0.1 (its API answer, the release files, GitHub's redirect to its file
     servers) and a release key made for this test: a good release; a file that is not the one GitHub and the signed list
     name; GitHub's digest and the signed list apart; wrong names, tags, drafts and addresses; signatures that are not the
     key's; no network; an old release; the switch turned off during the download; a redirect elsewhere; an installer that
     fails or puts another version; Save Garage open. Each refusal: nothing runs, nothing is left.
  A  the switch in app.py, with a stand-in installer and a stand-in Save Garage engine (made-up main.py, its own process,
     127.0.0.1): nothing installed -> download, install, start, its GarlicSaves sign-in (the code, GarlicSaves' page), on;
     turned off half way; a failure says why and stays off; an old copy is replaced; a copy that is fine and signed in is
     used as it is (GitHub not asked); a refused sign-in; the switch waits for a running task; one Save Garage at a time.

Never the real GitHub, never a real installer, never a browser, never the PS5 or GarlicSaves; the installed Save Garage and
its data on this PC are not touched (LOCALAPPDATA points into a temp folder, sgbridge.is_open is a stand-in).
"""
import base64, hashlib, json, os, shutil, socket, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'vendor')]
sys.stdout.reconfigure(errors='replace')
os.environ['AXO_PS5_TOKEN'] = 'secret-of-astra-xo'          # must never reach Save Garage or its installer
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
import sgbridge, sginstall  # noqa: E402

PASSED, FAILED = [], []
README_PEM = 'MCowBQYDK2VwAyEAbwv7xvlWMCQqZ/VVnNwiVN4Mx19Ss4UHWyHVbp6LP1E='     # Save Garage's README, "Updates"
V, OLDV = '1.63.1', '1.58.0'
KEY, OTHER = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
PINNED = sginstall.PUBLIC_KEY


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' :: %s' % (str(detail)[:600],)), flush=True)
    return bool(ok)


def sha(b):
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------- a stand-in Save Garage engine (only what the setup asks)
STUB = r'''
import json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
E = os.environ
DATA, TOKEN = Path(E['SAVEGARAGE_DATA']), E['SAVEGARAGE_TOKEN']
DATA.mkdir(parents=True, exist_ok=True)
(DATA / 'env.json').write_text(json.dumps(sorted(E)))
(DATA / 'values.txt').write_text('\n'.join(E.values()), 'utf-8')
mode = lambda: (DATA / 'mode').read_text() if (DATA / 'mode').exists() else ''
S = {'signin': {'status': 'idle', 'code': None, 'link': None, 'expiresIn': None, 'error': None}}


def signed():
    return (DATA / 'signed-in').exists()


def state():
    if not signed() and (DATA / 'approve').exists():
        (DATA / 'signed-in').touch(); S['signin'] = {'status': 'done'}
    return {'titles': ['PPSA01547'], 'version': 'stub', 'job': {'status': 'idle'}, 'garlic': {'signedIn': signed(), 'signin': S['signin']}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self.out(200, state()) if self.headers.get('X-SaveGarage-Token') == TOKEN else self.out(403, {'error': 'forbidden'})

    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if self.headers.get('X-SaveGarage-Token') != TOKEN:
            return self.out(403, {'error': 'forbidden'})
        with open(DATA / 'calls.txt', 'a') as f:
            f.write(self.path + '\n')
        if self.path == '/api/signin':
            m = mode()
            S['signin'] = ({'status': 'error', 'error': m[13:]} if m.startswith('signin_error:') else
                           {'status': 'waiting', 'code': 'WXYZ-1234', 'link': 'https://evil.example/x' if m == 'badlink' else 'https://garlicsaves.com/activate?code=WXYZ-1234', 'expiresIn': 600})
        elif self.path == '/api/signin/cancel':
            S['signin'] = {'status': 'idle'}
        self.out(200, state())


def lifeline():
    while os.read(0, 100):
        pass
    os._exit(0)


threading.Thread(target=lifeline, daemon=True).start()
ThreadingHTTPServer(('127.0.0.1', int(E['SAVEGARAGE_PORT'])), H).serve_forever()
'''

# a stand-in installer: run as "python -I <setup.exe> /S"; it writes what it was asked into LOG and puts the stub where the real
# installer puts Save Garage (LOCALAPPDATA\Programs\Save Garage\app), with build.json naming PUT; it ends with CODE
INSTALLER = r'''
import json, os, sys
from pathlib import Path
LOG, PUT, CODE, STUB = %r, %r, %d, %r
with open(LOG, 'a') as f:
    f.write(json.dumps({'argv': sys.argv[1:], 'env': sorted(os.environ), 'values': '\n'.join(os.environ.values())}) + '\n')
d = Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'Save Garage' / 'app'
(d / 'engine').mkdir(parents=True, exist_ok=True); (d / 'python').mkdir(parents=True, exist_ok=True)
(d / 'engine' / 'main.py').write_text(STUB)
(d / 'python' / 'python.exe').write_bytes(b'')
(d / 'build.json').write_text(json.dumps({'version': PUT}))
sys.exit(CODE)
'''


# ---------------------------------------------------------------- a stand-in GitHub
class GH:
    release, files, status, redirect, slow, lie, hits = None, {}, 200, 'same', 0.0, False, []
    port = 0

    @classmethod
    def base(cls):
        return 'http://127.0.0.1:%d' % cls.port


class GitHub(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, code, b, headers=()):
        self.send_response(code)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        GH.hits.append(self.path)
        if self.path == '/repos/NotHGM/save-garage/releases/latest':
            if GH.status != 200:
                return self.out(GH.status, b'{"message": "made up"}')
            return self.out(200, json.dumps(GH.release).encode(), [('Content-Type', 'application/json')])
        pre = '/NotHGM/save-garage/releases/download/'
        if self.path.startswith(pre):
            name = self.path.rsplit('/', 1)[1]
            if GH.redirect == 'foreign':
                return self.out(302, b'', [('Location', 'http://localhost:%d/assets/%s' % (GH.port, name))])
            if GH.redirect == 'same':
                return self.out(302, b'', [('Location', '%s/assets/%s?sig=made-up' % (GH.base(), name))])
            return self.serve(name)
        if self.path.startswith('/assets/'):
            return self.serve(self.path.split('/')[2].split('?')[0])
        self.out(404, b'not here')

    def serve(self, name):
        b = GH.files.get(name)
        if b is None:
            return self.out(404, b'no such file')
        if not GH.slow or not name.endswith('.exe'):
            n = len(b) + (1000 if GH.lie and name.endswith('.exe') else 0)
            self.send_response(200); self.send_header('Content-Length', str(n)); self.end_headers()
            try:
                self.wfile.write(b)
            except OSError:
                pass
            return
        self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers()
        try:
            for i in range(0, len(b), 4096):
                self.wfile.write(b[i:i + 4096]); self.wfile.flush(); time.sleep(GH.slow)
        except OSError:
            pass                                # the editor stopped reading: turned off


def installer(tmp, put=V, code=0, pad=0):
    return (INSTALLER % (str(tmp / 'installer-log.jsonl'), put, code, STUB) + '#' * pad + '\n').encode()


def sums_of(files, version=V, names=None):
    return ''.join('%s  %s\n' % (sha(b), n) for n, b in files.items() if n.startswith('SaveGarage-') and (names is None or n in names)).replace(
        'SaveGarage-%s-' % V, 'SaveGarage-%s-' % version).encode()


def publish(setup, version=V, *, key=KEY, sums=None, sig=None, tag=None, name=None, digest=None, url=None, draft=False, more=()):
    """The stand-in GitHub's latest release: the installer `setup` (and, for a real-looking list, a zip), its signed list."""
    name = name or 'SaveGarage-%s-windows-x64-setup.exe' % version
    files = {name: setup, 'SaveGarage-%s-windows-x64.zip' % version: b'a zip, made up'}
    sums = sums if sums is not None else sums_of(files, version)
    files.update({'SHA256SUMS.txt': sums, 'SHA256SUMS.txt.sig': sig if sig is not None else key.sign(sums)})
    files.update(dict(more))
    dl = GH.base() + '/NotHGM/save-garage/releases/download/'
    assets = [{'name': n, 'size': len(b), 'state': 'uploaded', 'digest': 'sha256:' + sha(b),
               'browser_download_url': dl + 'v%s/%s' % (version, n)} for n, b in files.items()]
    for a in assets:
        if a['name'] == name:
            if digest is not None:
                a['digest'] = digest
            if url is not None:
                a['browser_download_url'] = url
    GH.release = {'tag_name': tag or 'v' + version, 'draft': draft, 'prerelease': False, 'assets': assets}
    GH.files, GH.status, GH.redirect, GH.slow, GH.lie = files, 200, 'same', 0.0, False


def installed(tmp):
    return tmp / 'lad' / 'Programs' / 'Save Garage' / 'app'


def ran(tmp):
    f = tmp / 'installer-log.jsonl'
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def clean(tmp):
    shutil.rmtree(tmp / 'lad', ignore_errors=True)
    (tmp / 'installer-log.jsonl').unlink(missing_ok=True)
    (tmp / 'lad').mkdir()


def try_setup(tmp, stop=lambda: False):
    """sginstall.setup into tmp/setup: (version or None, error code or None, the steps seen)."""
    steps = []
    try:
        v = sginstall.setup(tmp / 'setup', lambda s, got, total: steps.append((s, got, total)), stop)
        return v, None, steps
    except sginstall.SetupError as e:
        return None, e.code, steps


def part_i(tmp):
    pub = PINNED
    check(hashlib.sha256(pub).hexdigest() == '869f51ec785be3965a30092c9f9efab9a553096f3d6e95ed585ab691ab325e0a'
          and base64.b64decode(README_PEM) == bytes.fromhex('302a300506032b6570032100') + pub,
          'I: the pinned key is NotHGM\'s release key, as his README gives it')
    sginstall.PUBLIC_KEY = KEY.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    sginstall.FINGERPRINT = sha(sginstall.PUBLIC_KEY)

    def refused(want, why, setup=None, **kw):
        clean(tmp)
        if setup is not None:
            publish(setup, **kw)
        v, e, _ = try_setup(tmp)
        check(e == want and v is None and not ran(tmp) and not installed(tmp).exists() and not (tmp / 'setup').exists(),
              'I: %s: refused (%s), nothing runs, nothing is left' % (why, want), (e, ran(tmp)))

    clean(tmp)
    good = installer(tmp, pad=300000)                       # about 300 KB: many reads, progress on the way
    publish(good)
    GH.slow = 0.001
    GH.hits.clear()
    v, e, steps = try_setup(tmp)
    r = ran(tmp)
    check(v == V and e is None and sgbridge.find()['ok'] and sgbridge.find()['version'] == V, 'I: a good release is installed', (v, e))
    check(len(r) == 1 and r[0]['argv'] == ['/S'], 'I: the installer runs once, silently (/S), nothing else asked', r and r[0]['argv'])
    check(r and not [k for k in r[0]['env'] if k.upper().startswith(('AXO', 'GSE', 'DT_', 'SAVEGARAGE'))] and 'secret-of-astra-xo' not in r[0]['values'],
          'I: the installer gets no token or setting of this editor')
    downs = [g for s, g, t in steps if s == 'download']
    check([s for s, _, _ in steps if s != 'download'] == ['check', 'install'] and len(downs) > 5 and downs[-1] == len(good)
          and downs == sorted(downs) and all(t == len(good) for s, _, t in steps if s == 'download'), 'I: the steps: check, download with its bytes, install',
          [(s, g) for s, g, _ in steps][:4])
    check(not (tmp / 'setup').exists(), 'I: the installer file is deleted afterwards')
    check(any(h.startswith('/assets/') for h in GH.hits) and GH.hits[0] == '/repos/NotHGM/save-garage/releases/latest',
          'I: GitHub\'s answer first, then the file from where GitHub sends it', GH.hits[:4])

    clean(tmp)
    publish(good)
    GH.files['SaveGarage-%s-windows-x64-setup.exe' % V] = good[:-2] + b'x\n'      # the same size, another file
    v, e, _ = try_setup(tmp)
    check(e == 'sg_hash' and not ran(tmp) and not installed(tmp).exists() and not (tmp / 'setup').exists(),
          'I: wrong hash: a file that is not NotHGM\'s is refused before it runs, and deleted', e)
    refused('sg_signature', 'GitHub\'s digest and the signed list apart', good, digest='sha256:' + 'ab' * 32)
    refused('sg_release', 'no digest from GitHub', good, digest='')
    refused('sg_release', 'wrong name (Setup.exe)', good, name='SaveGarage-%s-windows-x64-Setup.exe' % V)
    refused('sg_release', 'wrong name (another version in it)', good, name='SaveGarage-1.63.2-windows-x64-setup.exe')
    clean(tmp)
    publish(good)
    GH.release['assets'].append(dict(next(a for a in GH.release['assets'] if a['name'].endswith('setup.exe'))))
    v, e, _ = try_setup(tmp)
    check(e == 'sg_release' and not ran(tmp), 'I: two assets with the installer\'s name: refused', e)
    refused('sg_release', 'an address that is not NotHGM\'s', good, url='%s/someone/else/releases/download/v%s/SaveGarage-%s-windows-x64-setup.exe' % (GH.base(), V, V))
    refused('sg_release', 'a tag that is not v<version>', good, tag='v%s-rc1' % V)
    refused('sg_release', 'a draft', good, draft=True)
    refused('sg_signature', 'signed with another key', good, key=OTHER)
    refused('sg_signature', 'a signature that is not 64 bytes', good, sig=b'x' * 63)
    files = {'SaveGarage-%s-windows-x64-setup.exe' % V: good, 'SaveGarage-%s-windows-x64.zip' % V: b'a zip, made up'}
    refused('sg_signature', 'a signed list of another version', good, sums=sums_of(files, '1.62.0'))
    refused('sg_signature', 'a signed list without the installer', good, sums=sums_of(files, names={'SaveGarage-%s-windows-x64.zip' % V}))
    refused('sg_too_old', 'older version (%s, before %s)' % (OLDV, '.'.join(map(str, sgbridge.MIN_VERSION))), installer(tmp, put=OLDV), version=OLDV)

    clean(tmp)
    publish(good)
    GH.status = 500
    v, e, _ = try_setup(tmp)
    check(e == 'sg_net' and not ran(tmp), 'I: GitHub answers 500: said, nothing runs', e)
    GH.status = 403
    v, e, _ = try_setup(tmp)
    check(e == 'sg_net', 'I: GitHub refuses (its limit for this network): said', e)
    keep = sginstall.API
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        closed = s.getsockname()[1]
    sginstall.API = 'http://127.0.0.1:%d/repos/NotHGM/save-garage/releases/latest' % closed
    v, e, _ = try_setup(tmp)
    sginstall.API = keep
    check(e == 'sg_net' and not ran(tmp), 'I: no network: said, nothing runs', e)

    clean(tmp)
    publish(good)
    GH.redirect = 'foreign'
    v, e, _ = try_setup(tmp)
    check(e == 'sg_release' and not ran(tmp) and not (tmp / 'setup').exists(), 'I: GitHub sends the download to another address: refused', e)
    clean(tmp)
    publish(good)
    GH.lie = True
    v, e, _ = try_setup(tmp)
    check(e == 'sg_release' and not ran(tmp), 'I: a download larger than GitHub said: refused', e)

    clean(tmp)
    publish(good)
    GH.slow, n = 0.01, {'got': 0}

    def stop():
        return n['got'] > 20000
    steps = []
    try:
        sginstall.setup(tmp / 'setup', lambda s, got, total: (steps.append(s), n.update(got=got or 0)), stop)
        e = None
    except sginstall.SetupError as x:
        e = x.code
    check(e == 'cancelled' and 'install' not in steps and not ran(tmp) and not (tmp / 'setup').exists() and not installed(tmp).exists(),
          'I: turn off during the download: it stops, nothing runs, nothing is left', (e, steps[-3:]))

    for put, code, why in ((V, 2, 'the installer fails (code 2)'), ('1.62.0', 0, 'the installer puts another version')):
        clean(tmp)
        publish(installer(tmp, put=put, code=code))
        v, e, _ = try_setup(tmp)
        check(e == 'sg_install' and v is None and len(ran(tmp)) == 1, 'I: %s: said (sg_install)' % why, (e, sgbridge.find()))
    clean(tmp)
    publish(good)
    sgbridge.is_open = lambda: True
    v, e, _ = try_setup(tmp)
    sgbridge.is_open = lambda: False
    check(e == 'sg_open' and not ran(tmp), 'I: Save Garage is open: it is not installed over', e)
    # 2.0.0 (review): a copy of its engine another program started (is_open() cannot see it): its files are in use
    clean(tmp)
    publish(good)
    seen, real = [], sgbridge.procs_in
    sgbridge.procs_in = lambda d: seen.append(d) or ['python.exe']
    v, e, _ = try_setup(tmp)
    sgbridge.procs_in = real
    check(e == 'sg_open' and not ran(tmp) and seen == [tmp / 'lad' / 'Programs' / 'Save Garage'],
          'I: a program runs from Save Garage\'s folder: it is not installed over', (e, seen))
    me = Path(sys.executable)
    check(me.name in sgbridge.procs_in(me.parent) and sgbridge.procs_in(tmp / 'lad') == [],
          'I: the programs running from a folder are found (this test\'s own Python), none from an empty one')
    # 2.0.0 (review): Save Garage installed in another folder (its installer lets the user pick one): Windows' entry for it
    other = tmp / 'elsewhere'
    (other / 'app' / 'engine').mkdir(parents=True)
    (other / 'app' / 'python').mkdir()
    (other / 'app' / 'engine' / 'main.py').write_text(STUB)
    (other / 'app' / 'python' / 'python.exe').write_bytes(b'')
    (other / 'app' / 'build.json').write_text(json.dumps({'version': '1.62.0'}))
    real = sgbridge.registered_dir
    sgbridge.registered_dir = lambda: other
    f1, d1 = sgbridge.find(), sgbridge.install_dir()
    clean(tmp)
    publish(installer(tmp))
    v, e, _ = try_setup(tmp)                                # the stand-in installer puts it in the default folder
    sgbridge.registered_dir = real
    check(f1['installed'] and f1['version'] == '1.62.0' and d1 == other, 'I: a Save Garage in another folder is found there', (f1, d1))
    check(e == 'sg_install', 'I: ... and an install that puts another copy elsewhere is not taken for the one Windows names', e)
    shutil.rmtree(other, ignore_errors=True)
    sgbridge.REGISTRY = True
    try:
        r = sgbridge.registered_dir()                       # only read: Windows' list of installed programs for this user
    finally:
        sgbridge.REGISTRY = False
    check(r is None or (isinstance(r, Path) and r.is_absolute()), 'I: Windows\' entry for Save Garage is read without an error', r)


# ---------------------------------------------------------------- the browser opener (app.py, 2.0.1)
def part_o():
    """2.0.1: an address with a query (the free key's GarlicSaves page with its code) opens through webbrowser, never through
    explorer.exe (on the owner's PC that opened his Documents folder); an address without one still goes to explorer.exe."""
    import app, webbrowser
    ran, opened = [], []
    keep = (app.subprocess.Popen, webbrowser.open)
    app.subprocess.Popen = lambda a, **k: ran.append(list(a))
    webbrowser.open = lambda u, *a, **k: opened.append(u)
    try:
        app._open_unelevated('https://garlicsaves.com/activate?code=WXYZ-1234')
        check(opened == ['https://garlicsaves.com/activate?code=WXYZ-1234'] and not ran,
              'O: the GarlicSaves page with its code opens in the browser, never through explorer.exe', (ran, opened))
        del opened[:]
        app._open_unelevated('https://discord.gg/vmpcVMerAN')
        if os.name == 'nt':
            check(len(ran) == 1 and ran[0][0].lower().endswith('explorer.exe') and ran[0][1] == 'https://discord.gg/vmpcVMerAN' and not opened,
                  'O: an address without a query still goes to explorer.exe, as before', (ran, opened))
        else:
            check(opened == ['https://discord.gg/vmpcVMerAN'] and not ran, 'O: not Windows: the browser, as before', (ran, opened))
    finally:
        app.subprocess.Popen, webbrowser.open = keep


# ---------------------------------------------------------------- the switch (app.py)
def part_a(tmp):
    import app
    app.AXO_TOKEN = ''
    stub = tmp / 'stub-data'
    sgbridge.PYTHON, sgbridge.EXTRA_ENV = sys.executable, {'SAVEGARAGE_DATA': str(stub)}
    opened = []
    app._open_unelevated = opened.append
    app.DATA = tmp / 'app-data'
    app.DATA.mkdir()
    app.BRIDGE_FILE = app.DATA / 'sg_bridge.json'
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'ABCDEF012345', 'firmware': '14230000'}, session=None, slots=[])
    app.JOB['status'] = 'idle'
    mode = lambda t='': (stub.mkdir(exist_ok=True), (stub / 'mode').write_text(t))
    calls = lambda: (stub / 'calls.txt').read_text().split() if (stub / 'calls.txt').exists() else []

    def view():
        app._BRIDGE_SEEN['v'] = None
        return app.public_state()['sg']

    def follow(until, seconds=60):
        """Views until until(view) or the setup ends; every step seen."""
        seen, end = [], time.time() + seconds
        while time.time() < end:
            v = view()
            if not seen or seen[-1] != (v['setup'] or {}).get('step'):
                seen.append((v['setup'] or {}).get('step'))
            if until(v):
                return v, seen
            if v['setup'] is None or v['setup']['step'] == 'error':
                return v, seen
            time.sleep(0.05)
        raise SystemExit('the setup hangs: %s' % seen)

    def closed(seconds=15):
        """Save Garage's engine ended and nothing holds it (sgbridge.ONE free), within `seconds`."""
        end = time.time() + seconds
        while time.time() < end:
            if sgbridge.ONE.acquire(blocking=False):
                sgbridge.ONE.release()
                return True
            time.sleep(0.1)
        return False

    def fresh():
        clean(tmp)
        shutil.rmtree(stub, ignore_errors=True)
        opened.clear()
        app.sg_switch(False)

    fresh()
    publish(installer(tmp, pad=200000))
    GH.slow = 0.01
    v0 = view()
    check(v0 and not v0['on'] and not v0['installed'] and v0['setup'] is None, 'A: no Save Garage: the switch is off, nothing runs', v0)
    app.sg_switch(True)
    pct = []
    v, seen = follow(lambda v: (pct.append((v['setup'] or {}).get('percent')) and False) or (v['setup'] or {}).get('step') == 'signin')
    check(seen[:3] == ['check', 'download', 'install'] and 'start' in seen and v['setup']['step'] == 'signin' and not v['on'],
          'A: on with nothing installed: check, download, install, start, then its GarlicSaves sign-in', seen)
    got = [p for p in pct if isinstance(p, (int, float))]
    check(len(got) > 2 and got == sorted(got) and 0 <= got[0] < 100, 'A: the download shows how far it is', got[:5])
    check(v['setup']['code'] == 'WXYZ-1234' and isinstance(v['setup']['left'], int) and 590 <= v['setup']['left'] <= 600
          and 'link' not in v['setup'], 'A: the code to enter and its time are shown (the address stays in the engine)', v['setup'])
    check(opened == ['https://garlicsaves.com/activate?code=WXYZ-1234'], 'A: GarlicSaves\' page opens once, for the code', opened)
    app.sg_open_signin()
    check(opened[-1].startswith('https://garlicsaves.com/') and len(opened) == 2, 'A: Open GarlicSaves again: the same page')
    (stub / 'approve').touch()
    v, seen = follow(lambda v: v['setup'] is None)
    check(v['on'] and v['ok'] and v['setup'] is None and v['version'] == V, 'A: approved there: the free key is on and ready', v)
    keys = json.loads((stub / 'env.json').read_text())
    check(not [k for k in keys if k.upper().startswith(('AXO', 'GSE', 'DT_'))] and 'secret-of-astra-xo' not in (stub / 'values.txt').read_text('utf-8')
          and 'SAVEGARAGE_NO_BROWSER' in keys, 'A: Save Garage started without a window and with nothing of ours', keys)
    check(closed(), 'A: Save Garage is closed again (nothing holds it)')

    fresh()
    publish(installer(tmp, pad=400000))
    GH.slow = 0.01
    app.sg_switch(True)
    follow(lambda v: (v['setup'] or {}).get('step') == 'download' and (v['setup'].get('got') or 0) > 8000)
    app.sg_switch(False)
    time.sleep(1.0)
    v = view()
    check(not v['on'] and v['setup'] is None and not installed(tmp).exists() and not ran(tmp) and not (app.DATA / 'sg-setup').exists(),
          'A: turned off during the download: off, nothing installed, nothing left', v)

    fresh()
    publish(installer(tmp), digest='sha256:' + 'cd' * 32)
    app.sg_switch(True)
    v, _ = follow(lambda v: False)
    check(v['setup']['step'] == 'error' and v['setup']['error']['code'] == 'sg_signature' and not v['on'] and not ran(tmp),
          'A: a failure says why, and the switch stays off', v['setup'])
    publish(installer(tmp))
    app.sg_switch(True)
    v, _ = follow(lambda v: (v['setup'] or {}).get('step') == 'signin')
    check(v['setup']['step'] == 'signin', 'A: on again after a failure: it starts over', v['setup'])
    app.sg_switch(False)
    check(not view()['on'] and closed() and '/api/signin/cancel' in calls(), 'A: off while the sign-in waits: its sign-in is called off and Save Garage closes', calls())

    fresh()
    publish(installer(tmp, code=2))                         # it ends badly, but leaves a copy that looks whole
    app.sg_switch(True)
    v, _ = follow(lambda v: False)
    check(v['setup']['error']['code'] == 'sg_install' and v['installed'] and not v['on'], 'A: the installer fails: said, the switch stays off', v['setup'])
    publish(installer(tmp))
    app.sg_switch(True)
    v, seen = follow(lambda v: (v['setup'] or {}).get('step') == 'signin')
    check(len(ran(tmp)) == 2 and 'install' in seen and v['setup']['step'] == 'signin', 'A: ... and what it left is never used: on again installs again', (len(ran(tmp)), seen))
    app.sg_switch(False)
    closed()

    fresh()
    (installed(tmp) / 'engine').mkdir(parents=True)        # an old copy on the PC (put there by hand here)
    (installed(tmp) / 'python').mkdir()
    (installed(tmp) / 'engine' / 'main.py').write_text(STUB)
    (installed(tmp) / 'python' / 'python.exe').write_bytes(b'')
    (installed(tmp) / 'build.json').write_text(json.dumps({'version': '1.57.0'}))
    v = view()
    check(v['installed'] and not v['ok'] and v['version'] == '1.57.0' and v['min'] == '1.59.4', 'A: an old Save Garage is named as too old', v)
    publish(installer(tmp))
    mode()
    stub.mkdir(exist_ok=True)
    (stub / 'signed-in').touch()
    app.sg_switch(True)
    v, seen = follow(lambda v: v['setup'] is None)
    check(v['on'] and v['version'] == V and len(ran(tmp)) == 1 and 'signin' not in seen, 'A: an old copy: the newest is installed, its sign-in kept', (v, seen))

    GH.hits.clear()
    app.sg_switch(False)
    app.sg_switch(True)
    v, seen = follow(lambda v: v['setup'] is None)
    check(v['on'] and not GH.hits and len(ran(tmp)) == 1, 'A: a copy that is fine and signed in: used as it is, GitHub not asked', GH.hits)

    app.sg_switch(False)
    (stub / 'signed-in').unlink()
    mode('signin_error:refused')
    app.sg_switch(True)
    v, _ = follow(lambda v: False)
    check(v['setup']['step'] == 'error' and v['setup']['error']['code'] == 'sg_signin_failed' and 'refused' in v['setup']['error']['detail'] and not v['on'],
          'A: GarlicSaves refuses the sign-in: said, the switch stays off', v['setup'])
    mode('badlink')
    app.sg_switch(True)
    v, _ = follow(lambda v: False)
    check(v['setup']['error']['code'] == 'sg_signin_failed' and opened[-1:] != ['https://evil.example/x'] and all(u.startswith('https://garlicsaves.com/') for u in opened),
          'A: a sign-in page that is not GarlicSaves\' is never opened', (v['setup'], opened))
    try:
        app.sg_open_signin()
        check(False, 'A: Open GarlicSaves with no code waiting: refused')
    except app.Fail as x:
        check(x.code == 'bad_request', 'A: Open GarlicSaves with no code waiting: refused', x.code)

    mode()
    (stub / 'signed-in').touch()
    app.JOB['status'] = 'running'                           # a task of this editor runs: the switch waits for its end
    app.sg_switch(True)
    v, seen = follow(lambda v: (v['setup'] or {}).get('step') == 'wait')
    time.sleep(0.8)
    check(view()['setup']['step'] == 'wait' and not view()['on'], 'A: a task runs: the switch waits for it', seen)
    app.JOB['status'] = 'idle'
    v, _ = follow(lambda v: v['setup'] is None)
    check(v['on'], 'A: the task ended: the free key is on')
    app.JOB['status'] = 'running'                           # on, and a task runs (it may be Save Garage's): off waits
    try:
        app.sg_switch(False)
        e = None
    except app.Fail as x:
        e = x.code
    check(e == 'busy' and view()['on'], 'A: on while a task runs: turning it off waits for the task (busy)', e)
    app.JOB['status'] = 'idle'
    app.sg_switch(False)
    (stub / 'signed-in').unlink()
    app.sg_switch(True)
    follow(lambda v: (v['setup'] or {}).get('step') == 'signin')
    app.JOB['status'] = 'running'                           # only a setup runs: it stops at once, also during a task
    app.sg_switch(False)
    check(view()['setup'] is None and not view()['on'] and closed(), 'A: a setup stops at once, also while a task runs')
    app.JOB['status'] = 'idle'
    (stub / 'signed-in').touch()

    (stub / 'signed-in').unlink()
    app.sg_switch(False)
    app.sg_switch(True)
    follow(lambda v: (v['setup'] or {}).get('step') == 'signin')
    app.JOB['status'] = 'idle'
    e = None
    try:
        with sgbridge.Garage() as g:
            e = 'started'
    except sgbridge.SGError as x:
        e = x.code
    check(e == 'sg_in_use' and app._sg_fail(sgbridge.SGError('sg_in_use')).code == 'busy',
          'A: one Save Garage at a time: a task meanwhile is told to wait (busy)', e)
    app.sg_switch(False)
    check(closed(), 'A: off: Save Garage is closed, no process of it is left')

    # 2.0.0 (review): while the setup fetches and installs, no task starts Save Garage (it is told busy) and nothing of it runs
    fresh()
    publish(installer(tmp, pad=200000))
    GH.slow = 0.01
    app.sg_switch(True)
    follow(lambda v: (v['setup'] or {}).get('step') == 'download')
    n = len(calls())
    try:
        with sgbridge.Garage() as g:
            e = 'started'
    except sgbridge.SGError as x:
        e = x.code
    try:
        app._with_sg(lambda g, st: 'started')
        e2 = None
    except app.Fail as x:
        e2 = x.code
    check(e == 'sg_in_use' and e2 == 'busy' and len(calls()) == n, 'A: during the download and install no task starts Save Garage (busy)', (e, e2))
    app.sg_switch(False)
    check(closed(), 'A: ... and off then: nothing holds Save Garage')

    # 2.0.0 (review): the switch is on with an old copy, Get it again, and its installer fails: the switch goes off and what it
    # left is never started by a task (sg_broken) until an install works
    fresh()
    (installed(tmp) / 'engine').mkdir(parents=True)
    (installed(tmp) / 'python').mkdir()
    (installed(tmp) / 'engine' / 'main.py').write_text(STUB)
    (installed(tmp) / 'python' / 'python.exe').write_bytes(b'')
    (installed(tmp) / 'build.json').write_text(json.dumps({'version': '1.57.0'}))
    app.BRIDGE_FILE.write_text(json.dumps({'on': True}))   # on from before; its copy got old
    mode()
    publish(installer(tmp, code=2))
    app.sg_switch(True)                                     # the card's "Get it again" (sg_fix)
    v, _ = follow(lambda v: False)
    n = len(calls())
    try:
        app._with_sg(lambda g, st: 'started')
        e = None
    except app.Fail as x:
        e = x.code
    check(v['setup']['error']['code'] == 'sg_install' and not v['on'] and v['broken'] and (app.DATA / app.SG_FAILED).read_text() == V,
          'A: on, Get it again, the installer fails: the switch goes off and the copy it left is marked', v)
    check(e == 'sg_broken' and len(calls()) == n and closed(), 'A: ... and a task never starts that copy (sg_broken)', e)
    publish(installer(tmp))
    (stub / 'signed-in').touch()
    app.sg_switch(True)
    v, seen = follow(lambda v: v['setup'] is None and v['on'])
    check(v['on'] and not v['broken'] and 'install' in seen and not (app.DATA / app.SG_FAILED).exists(), 'A: ... on again: installed again, then used', (v, seen))
    app.sg_switch(False)
    closed()

    # 2.0.0 (review): the user turns it off right before the setup's end: that end writes nothing (no switch on after off)
    run = app.SG_SETUP['run']
    stale = lambda: app.SG_SETUP['run'] != run
    app.sg_switch(False)
    w = app.bridge_set(True, unless=stale)
    check(w is False and not app.bridge_on() and app.bridge_set(True, unless=lambda: False) is None and app.bridge_on(),
          'A: a setup turned off meanwhile never turns the switch on (a current one does)', w)
    app.sg_switch(False)
    # ... and a state poll while the setup clears what it saw of Save Garage never fails
    class Flaky(dict):
        def __getitem__(self, k):
            v = dict.__getitem__(self, k)
            if k == 'v':
                dict.__setitem__(self, 'v', None)
            return v
    was = app._BRIDGE_SEEN
    app._BRIDGE_SEEN = Flaky(t=time.monotonic(), v=sgbridge.find())
    try:
        x = app.bridge_view()
        e = None
    except TypeError as y:
        e = y
    app._BRIDGE_SEEN = was
    check(e is None and x and 'on' in x, 'A: the page\'s state with the setup clearing what it saw: no error', e)
    app.BRIDGE_OK = False
    check(app.public_state()['sg'] is None, 'A: no switch where there is no Save Garage for Windows (BRIDGE_OK false)')
    try:
        app.sg_switch(True)
        check(False, 'A: ... and the switch is refused there')
    except app.Fail as x:
        check(x.code == 'bad_request', 'A: ... and the switch is refused there', x.code)
    app.BRIDGE_OK = True
    check({'/api/sg_bridge', '/api/sg_signin_open', '/api/sg_github'} <= app.PHONE_ONLY_PC, 'A: the switch, the sign-in page and the credit link work on the PC only')


def main():
    tmp = Path(tempfile.mkdtemp(prefix='axo-sginstall-'))
    was = os.environ.get('LOCALAPPDATA')
    os.environ['LOCALAPPDATA'] = str(tmp / 'lad')
    srv = ThreadingHTTPServer(('127.0.0.1', 0), GitHub)
    GH.port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    sginstall.API = GH.base() + '/repos/NotHGM/save-garage/releases/latest'
    sginstall.DOWNLOAD = GH.base() + '/NotHGM/save-garage/releases/download/'
    sginstall.HOSTS, sginstall.SECURE, sginstall.PROXIES = ('127.0.0.1:%d' % GH.port,), False, {}
    sginstall.RUN_WITH = [sys.executable, '-I']
    sgbridge.APP = None
    sgbridge.REGISTRY = False                   # 2.0.0: only the folder under LOCALAPPDATA counts here, never the copy on this PC
    sgbridge.is_open = lambda: False
    try:
        (tmp / 'lad').mkdir()
        part_i(tmp)
        part_o()                                # before part_a: part_a puts a stand-in in place of the opener
        part_a(tmp)
    finally:
        srv.shutdown()
        if was is None:
            os.environ.pop('LOCALAPPDATA', None)
        else:
            os.environ['LOCALAPPDATA'] = was
        time.sleep(0.5)
        shutil.rmtree(tmp, ignore_errors=True)
    print('\n%d passed, %d failed' % (len(PASSED), len(FAILED)))
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
