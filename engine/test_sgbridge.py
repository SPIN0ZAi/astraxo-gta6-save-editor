r"""The Save Garage bridge (Trial; 2026-12-14 the owner's copy, 2026-12-17 every build on Windows as the Free key switch):
engine\sgbridge.py and app.py's job_*_sg. The switch's own setup (install, sign-in): engine\test_sginstall.py.

  python -I engine/test_sgbridge.py                              with a stand-in for Save Garage (part S)
  python -I engine/test_sgbridge.py --source <save-garage repo>  the same steps with the real Save Garage code too (part R)

  F  which Save Garage counts (none, too old, right, odd version), and what its engine never gets (Astra XO's token)
  S  a stand-in engine (made-up main.py, its own process, 127.0.0.1): pairing, a download with "Choose a console user", an
     unlock on demand, a change, get ready, upload, restore; every error, Cancel, a restart of this editor, a save changed
     after "get ready", another change in Save Garage, its engine ending in the middle, its process gone after each job
  R  the real Save Garage source (a copy; its PS5 search on a spare port), a made-up GarlicSaves on 127.0.0.1 and a made-up
     PS5 that only answers the search: the download is planted (no PS5 to download from), the rest is real: open, unlock,
     take the edited save, lock it, check it, and the upload up to waiting for the PS5, where it is cancelled

The save is the newest whole download on this PC, copied to a temp folder. No PS5, no GarlicSaves, no savegarage.dev, never ports
1004-1006; the installed Save Garage and its data are not touched.
"""
import hashlib, io, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'vendor')]
sys.stdout.reconfigure(errors='replace')
os.environ['AXO_PS5_TOKEN'] = 'secret-of-astra-xo'          # must never reach Save Garage
import app, sgbridge  # noqa: E402
sgbridge.REGISTRY = False    # 2.0.0: only the stand-in folders count, never the Save Garage installed on this PC
app.AXO_TOKEN = ''

PASSED, FAILED = [], []
HID, FW, DATE = '0A1B2C3D4E5F', '14230000', '20260102-030405'
SCAN, DT = 21016, {'SAVEGARAGE_DT_PORT': '21014', 'SAVEGARAGE_DT_DATA_PORT': '21015', 'SAVEGARAGE_DT_DISCOVERY_PORT': '21017'}
CONSOLE = {'host': '127.0.0.1', 'name': 'PS5', 'hostId': HID, 'firmware': FW}


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' :: %s' % (str(detail)[:600],)), flush=True)
    return bool(ok)


STUB = r'''
import json, os, re, secrets, shutil, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
E = os.environ
DATA, SRC, TOKEN = Path(E['SAVEGARAGE_DATA']), Path(E['STUB_SRC']), E['SAVEGARAGE_TOKEN']
MODE = lambda: (DATA / 'mode').read_text() if (DATA / 'mode').exists() else ''
(DATA / 'env.json').write_text(json.dumps(sorted(E)))
(DATA / 'values.txt').write_text('\n'.join(E.values()), 'utf-8')
HID, FW, DATE = '%s', '%s', '%s'
C = DATA / 'consoles' / HID
PAIR = C / ('pairing-%%s.bin' %% FW)
meta = json.loads((SRC / 'meta.json').read_text('utf-8'))
JOB = {'id': 0, 'status': 'idle', 'stage': None, 'needPower': False, 'progress': None, 'error': None, 'hint': None, 'accounts': None, 'log': [], 'crypto': {}}
ST = {'sel': 's0', 'dir': None, 'slots': [], 'ready': False, 'console': False}
CANCEL, CHOSEN = threading.Event(), threading.Event()


class Stop(Exception):
    pass


def slots(d):
    out = []
    for f in sorted((d / 'orig').glob('sdimg_*')):
        if re.fullmatch(r'sdimg_(SAVEDATASARC\d{4}|sce_sdmemory)', f.name):
            s = {'file': f.name, 'savedAt': '2026-01-02T03:04:05Z', 'modified': (d / 'mod' / f.name).exists()}
            if not (d / 'dec' / f.name).is_dir():
                s['decrypt'] = 'waiting'
            out.append(s)
    return out


def at(stage, t=0.0, **kw):
    JOB.update(stage=stage, **kw)
    JOB['log'].append({'t': time.time(), 'm': 'stage: ' + stage})
    end = time.time() + t
    while time.time() < end or MODE() == 'hang':
        if CANCEL.is_set():
            raise Stop('cancelled')
        time.sleep(0.02)
    if MODE() == 'die':
        os._exit(3)


def start(fn):
    JOB.update(id=JOB['id'] + 1, status='running', stage='starting', error=None, progress=None, crypto={}, accounts=None, needPower=False)
    CANCEL.clear(); CHOSEN.clear()

    def run():
        m = MODE()
        try:
            if m.startswith('fail:'):
                raise Stop(m[5:])
            fn()
            JOB.update(status='done', needPower=False)
        except Stop as e:
            JOB.update(status='error', error={'code': str(e), 'detail': 'made up'}, needPower=False)
    threading.Thread(target=run, daemon=True).start()


def pair():
    at('pair_waiting_console', 0.8); at('pair_reading', 0.1)
    C.mkdir(parents=True, exist_ok=True); PAIR.write_bytes(bytes(32)); at('paired')


def download():
    at('connecting', 0.1); at('need_power', 0.8, needPower=True); at('reading_list', 0.1, needPower=False)
    JOB['accounts'] = [{'id': 'ffffffff', 'name': 'Other', 'title': 'PPSA01547', 'savedAt': '2026-01-01T00:00:00Z'},
                       {'id': meta['owner'], 'name': meta['name'], 'title': meta['title'], 'savedAt': '2026-01-02T00:00:00Z'}]
    at('choose_account')
    while not CHOSEN.wait(0.05):
        if CANCEL.is_set():
            raise Stop('cancelled')
    (DATA / 'chosen').write_text(json.dumps(CHOSEN.body))
    at('downloading', 0.8, progress={'files': 2, 'total': 4})
    d = C / 'sessions' / DATE
    shutil.rmtree(d, ignore_errors=True)
    for x in ('lib', 'orig'):
        shutil.copytree(SRC / x, d / x)
    JOB['crypto'] = {meta['first']: {'op': 'decrypt', 'service': 'backup', 'position': 3}}
    at('decrypting', 0.8)
    shutil.copytree(SRC / 'dec' / meta['first'], d / 'dec' / meta['first'])
    ST.update(dir=d, sel=secrets.token_hex(4), ready=False)
    at('ready')


def recover(name, data):
    at('recover_check', 0.1)
    r = C / 'sessions' / DATE / 'recoveries' / secrets.token_hex(12)
    shutil.copytree(ST['dir'], r, ignore=shutil.ignore_patterns('recoveries'))
    inner = 'memory.dat' if name == 'sdimg_sce_sdmemory' else name.replace('sdimg_SAVEDATA', '')
    (r / 'dec' / name / inner).write_bytes(data.rstrip(b'\0') + bytes(9))
    shutil.copytree(r / 'dec' / name, r / 'mod' / name)
    (C / 'active-recovery.txt').write_text(DATE + '/' + r.name)
    ST.update(dir=r, sel=secrets.token_hex(4), ready=True)
    at('ready_to_upload')


def prep():
    at('encrypting', 0.1); at('preparing', 0.1); (ST['dir'] / 'send-ready').touch(); at('send_ready')


def upload():
    if not ST['ready'] or not (ST['dir'] / 'send-ready').exists():
        raise Stop('nothing_to_upload')
    at('waiting_console', 0.3); JOB['hint'] = 'console_has_save'; at('waiting_console', 0.8); JOB['hint'] = None
    at('console_connected', 0.1); at('transferring', 0.8, progress={'files': 3, 'total': None})
    with open(DATA / 'uploads.txt', 'a') as f:
        f.write(str(ST['dir']) + '\n')
    at('uploaded')


def restore():
    ST['ready'] = True; at('ready_to_upload')


def state():
    s = {'titles': ['PPSA01547'], 'version': '1.61.0', 'dataFolder': str(DATA), 'selectionId': ST['sel'], 'job': JOB,
         'console': {'hostId': HID, 'host': '127.0.0.1'} if ST['console'] else None, 'paired': PAIR.exists(),
         'garlic': {'signedIn': MODE() != 'signedout'}, 'ownPs5': {'alone': False}, 'hasSession': bool(ST['dir']), 'slots': [],
         'keyService': {'ready': True, 'why': None}, 'readyToUpload': ST['ready'], 'fileCount': 6}
    if ST['dir']:
        s.update(slots=slots(ST['dir']), user={'id': meta['owner'], 'name': meta['name']}, entryId=meta['entryId'], title=meta['title'],
                 snapshot={'date': DATE})
        if MODE() == 'extra':
            next(x for x in s['slots'] if not x['modified'])['modified'] = True
    return s


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == '/api/key-check' and self.headers.get('X-SaveGarage-Token') == TOKEN:      # the state never knows it
            return self.out(200, {'ready': MODE() != 'nokeys', 'why': 'closed' if MODE() == 'nokeys' else None, 'seconds': None})
        self.out(200, state()) if self.headers.get('X-SaveGarage-Token') == TOKEN else self.out(403, {'error': 'forbidden'})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        u = urlsplit(self.path); p = u.path; q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if self.headers.get('X-SaveGarage-Token') != TOKEN:
            return self.out(403, {'error': 'forbidden'})
        with open(DATA / 'calls.txt', 'a') as f:
            f.write(p + '\n')
        body = json.loads(raw) if p != '/api/recover-slot' else {}
        if p == '/api/console':
            ST['console'] = True
        elif p == '/api/cancel':
            CANCEL.set()
        elif p == '/api/choose-account':
            CHOSEN.body = body; CHOSEN.set()
        elif p == '/api/open-history':
            d, _, r = body['session'].partition('/')
            d = C / 'sessions' / d
            d = d / 'recoveries' / r if r else d
            if not d.is_dir():
                return self.out(409, {'error': 'incomplete_backup'})
            ST.update(dir=d, sel=secrets.token_hex(4), ready=bool(r))
        elif p == '/api/decrypt-slot':
            if body['selectionId'] != ST['sel']:
                return self.out(409, {'error': 'selection_changed'})
            threading.Timer(0.5, lambda: shutil.copytree(SRC / 'dec' / body['file'], ST['dir'] / 'dec' / body['file'])).start()
        elif p == '/api/recover-slot':
            if q['selectionId'] != ST['sel']:
                return self.out(409, {'error': 'selection_changed'})
            start(lambda: recover(q['file'], raw))
        else:
            start({'/api/pair': pair, '/api/download': download, '/api/send-prep': prep, '/api/upload': upload, '/api/restore': restore}[p])
        self.out(200, state())


def lifeline():
    while os.read(0, 100):
        pass
    os._exit(0)


threading.Thread(target=lifeline, daemon=True).start()
ThreadingHTTPServer(('127.0.0.1', int(E['SAVEGARAGE_PORT'])), H).serve_forever()
''' % (HID, FW, DATE)


def sample(tmp):
    """The newest whole download of this PC as tmp/src (lib, orig, dec), with a spare unlocked save; its facts."""
    real = Path.home() / 'GTA6SaveEditor' / 'consoles'
    for d in sorted(real.glob('*/sessions/2*'), key=lambda p: p.name, reverse=True):
        try:
            acc = json.loads((d / 'account.json').read_text('utf-8'))
        except (OSError, ValueError):
            continue
        dec = sorted(p.name for p in (d / 'dec').glob('sdimg_*') if sgbridge.NAME.fullmatch(p.name)) if (d / 'decrypted').exists() else []
        if len(dec) < 3 or 'sdimg_sce_sdmemory' not in dec:
            continue
        src = tmp / 'src'
        for x in ('lib', 'orig', 'dec'):
            shutil.copytree(d / x, src / x)
        m = {'owner': acc['owner'], 'title': acc['title'], 'name': acc['name'], 'entryId': acc['entryId'], 'first': dec[0], 'other': dec[1]}
        for f in (src / 'orig').glob('sdimg_*'):            # as the PS5 sent it: an edit of this editor is not in the library
            shutil.copyfile(f, src / 'lib' / 'Saves' / m['owner'] / m['title'] / f.name)
        (src / 'meta.json').write_text(json.dumps(m), 'utf-8')
        return src, m
    return None, None


def tree(d):
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(d).rglob('*')) if p.is_file()}


PIDS = []
_start = sgbridge.Garage.start


def start(self):
    try:
        _start(self)
    finally:
        if self.p is not None:
            PIDS.append(self.p)


sgbridge.Garage.start = start


def run(kind, fn, until=None, seconds=120):
    """One job through start_job, as the page does: (error or None, the stages seen, the states seen). until(JOB): act once."""
    app.JOB['status'] = 'idle'
    app.start_job(kind, fn)
    end, stages, seen = time.time() + seconds, [], []
    while time.time() < end:
        with app.LOCK:
            j = json.loads(json.dumps(app.JOB))
        if not stages or stages[-1] != j['stage']:
            stages.append(j['stage'])
        seen.append(j)
        if until and until(j):
            until = None
        if j['status'] != 'running':
            return j['error'], stages, seen
        time.sleep(0.03)
    raise SystemExit('a job hangs: %s %s' % (kind, stages))


def gone():
    """Every Save Garage process this test started has ended."""
    return all(p.poll() is not None for p in PIDS)


def fresh_app(tmp, name):
    app.OWNER_BUILD = app.BRIDGE_OK = app.NO_LIMITS = True
    app.DATA = tmp / name
    app.DATA.mkdir()
    app.BRIDGE_FILE = app.DATA / 'sg_bridge.json'
    app.HISTORY_FILE = app.DATA / 'history.jsonl'
    app.GT_DIR = tmp / 'no-gt'
    app.documents_dir = lambda: tmp / (name + '-docs')
    app.STATE.update(console=dict(CONSOLE), session=None, slots=[], user=None, accounts=[], readyToUpload=False, libedit=None)

    class NoGarlic:
        key = None

        def __getattr__(self, k):
            raise AssertionError('this editor asked GarlicSaves (%s)' % k)
    app.G = NoGarlic()
    app.run_tool = lambda *a, **k: (_ for _ in ()).throw(AssertionError('this editor ran a transfer tool'))
    app.spawn = app.run_tool
    app._BRIDGE_SEEN['v'] = None


def a_change(slot):
    # 2026-12-17: an Autosave whose cash is 0 has no cash row (the game does not keep it): its bank then
    it = next((i for i in slot['items'] if i['kind'] == 'cash'), None) or next(i for i in slot['items'] if i['kind'] == 'bank')
    c = {'inv': it['inv'], 'idx': it['idx'], 'value': it['value'], 'newValue': it['value'] + 1 if it['value'] < 1000 else it['value'] - 1}
    if it.get('src'):
        c['src'] = it['src']
    return [c]


def slot(name):
    return next(s for s in app.STATE['slots'] if s['file'] == name)


def part_f(tmp):
    d = tmp / 'find' / 'Programs' / 'Save Garage' / 'app'
    was, os.environ['LOCALAPPDATA'] = os.environ.get('LOCALAPPDATA', ''), str(tmp / 'find')
    sgbridge.APP = None
    try:
        check(not sgbridge.find()['installed'], 'F: no Save Garage on the PC: not installed')
        for f in (d / 'engine' / 'main.py', d / 'python' / 'python.exe'):
            f.parent.mkdir(parents=True)
            f.touch()
        for v, ok in (('1.57.0', False), ('1.59.3', False), ('1.59.4', True), ('1.61.0', True), ('2.0', True), ('1.x', False), (None, False)):
            (d / 'build.json').write_text(json.dumps({'version': v}))
            check(sgbridge.find()['installed'] and sgbridge.find()['ok'] is ok, 'F: version %s: %s' % (v, 'used' if ok else 'refused'), sgbridge.find())
    finally:
        os.environ['LOCALAPPDATA'] = was


def part_s(tmp, src, m):
    stub, data = tmp / 'stub', tmp / 'stub-data'
    (stub / 'engine').mkdir(parents=True)
    data.mkdir()
    (stub / 'engine' / 'main.py').write_text(STUB, 'utf-8')
    (stub / 'build.json').write_text('{"version": "1.61.0"}')
    sgbridge.APP, sgbridge.PYTHON = str(stub), sys.executable
    sgbridge.EXTRA_ENV = {'SAVEGARAGE_DATA': str(data), 'STUB_SRC': str(src)}
    mode = lambda t='': (data / 'mode').write_text(t)
    calls = lambda: (data / 'calls.txt').read_text().split() if (data / 'calls.txt').exists() else []
    fresh_app(tmp, 'app-s')

    v = app.public_state()['sg']
    check(v and v['ok'] and not v['on'] and not v['session'], 'S: the bridge is there and off at first', v)
    app.bridge_set(True)
    check(app.public_state()['sg']['on'] and app.public_state()['paired'] is False, 'S: switched on: not paired with Save Garage yet')

    mode('signedout')
    e, st, _ = run('pair', app.job_pair)
    check(e and e['code'] == 'sg_signin' and '/api/pair' not in calls() and gone(), 'S: not signed in there: said so, nothing started', (e, calls()))
    mode()
    e, st, _ = run('download', app.job_download)
    check(e and e['code'] == 'not_paired', 'S: a download before pairing: not_paired', e)
    e, st, _ = run('pair', app.job_pair)
    check(e is None and 'pair_waiting_console' in st and st[-1] == 'paired' and app.STATE['paired'] and gone(), 'S: pairing through Save Garage', (e, st))
    keys = json.loads((data / 'env.json').read_text())
    check(not [k for k in keys if k.upper().startswith(('AXO', 'GSE', 'DT_'))] and 'secret-of-astra-xo' not in (data / 'values.txt').read_text('utf-8')
          and 'SAVEGARAGE_NO_BROWSER' in keys, 'S: its engine gets no token or setting of ours, and opens no browser', keys)

    e, st, _ = run('download', app.job_download, lambda j: j['stage'] == 'need_power' and (app.BRIDGE.update(stop=True) or True))
    check(e and e['detail'] == 'process ended' and app.STATE['session'] is None and gone(), 'S: Cancel during the download', (e, st))
    for code, ours in (('power_timeout', 'power_timeout'), ('no_gta_save', 'no_gta_save'), ('garlic_queue_cap', 'sg_busy'),
                       ('backup_unreachable', 'sg_busy'), ('something_new', 'sg_failed')):
        mode('fail:' + code)
        e, st, _ = run('download', app.job_download)
        check(e and e['code'] == ours and gone(), 'S: its error %s is %s here' % (code, ours), e)
    mode('die')
    e, st, _ = run('download', app.job_download)
    check(e and e['code'] == 'sg_gone' and app.STATE['session'] is None, 'S: its engine ends in the middle: sg_gone, no half download', (e, st))
    mode()
    check(not list((app.DATA / 'consoles' / HID / 'sessions').glob('*')) if (app.DATA / 'consoles' / HID / 'sessions').exists() else True,
          'S: no session folder after the failed downloads')

    e, st, seen = run('download', app.job_download, lambda j: j['choice'] and (app.answer_account(m['owner']) or True))
    sess = Path(app.STATE['session'] or tmp / 'none')
    ch = next((j['choice'] for j in seen if j['choice']), None)
    check(e is None and st[-1] == 'ready' and ch and ch['default'] == m['owner'] and [a['name'] for a in ch['accounts']] == [m['name'], 'Other'],
          'S: a download with the choice of the PS5 user, the newest first', (e, st, ch and len(ch['accounts'])))
    check(json.loads((data / 'chosen').read_text())['owner'] == m['owner'] and any(j['needPower'] for j in seen)
          and any((j['sg'] or {}).get('who') == 'sg' and j['sg']['position'] == 3 for j in seen), 'S: the power button and who works on it are shown')
    there = data / 'consoles' / HID / 'sessions' / DATE
    before = tree(there)
    check([s['file'] for s in app.STATE['slots']] == [m['first']] and app.STATE['slots'][0]['items'] and tree(sess / 'orig') == tree(src / 'orig'),
          'S: the unlocked save is open, the PS5\'s own files are kept')
    w = app.public_state()['sg']
    check(w['session'] and m['other'] in [x['file'] for x in w['waiting']] and m['first'] not in [x['file'] for x in w['waiting']], 'S: the other saves wait', w)

    e, _, _ = run('sg_slot', lambda: app.job_sg_slot(m['other']))
    check(e is None and {s['file'] for s in app.STATE['slots']} == {m['first'], m['other']}
          and m['other'] not in [x['file'] for x in app.public_state()['sg']['waiting']], 'S: one more save unlocked on demand', e)
    e, _, _ = run('sg_slot', lambda: app.job_sg_slot('../../x'))
    check(e and e['code'] == 'bad_slot', 'S: an odd save name is refused', e)

    auto = sgbridge.AUTOSAVE
    e, _, _ = run('sg_slot', lambda: app.job_sg_slot(auto))
    big = len(slot(auto) and (sess / 'dec' / auto / 'memory.dat').read_bytes()) > sgbridge.AUTOSAVE_MAX
    e2, _, _ = run('patch', lambda: app.job_patch(auto, a_change(slot(auto))))
    if check(e is None and big, 'S: the Autosave of this download is over the limit of Save Garage (needed for the next check)'):
        check(e2 and e2['code'] == 'sg_autosave_big' and not slot(auto)['modified'] and not app.STATE['readyToUpload'] and not (sess / 'mod').exists(),
              'S: a too big Autosave is refused at Prepare, nothing is half made', e2)

    for n in (m['first'], m['other']):
        e, st, _ = run('patch', lambda: app.job_patch(n, a_change(slot(n))))
        check(e is None and st[-1] == 'ready_to_upload' and 'encrypting' not in st and slot(n)['modified'], 'S: a change of %s, not locked yet' % n, (e, st))
    check(tree(sess / 'lib') == tree(src / 'lib'), 'S: the transfer library here stays as the PS5 sent it')
    e, _, _ = run('upload', app.job_upload)
    check(e and e['code'] == 'sg_not_ready' and '/api/upload' not in calls(), 'S: Upload before "get ready" is refused', e)

    mode('nokeys')
    e, st, _ = run('sg_ready', app.job_sg_ready)
    check(e and e['code'] == 'sg_busy' and not app.bridge_ready(), 'S: the PS5 could not get its keys: said before anything is deleted', e)
    n0 = calls().count('/api/send-prep')
    mode()
    e, st, _ = run('sg_ready', app.job_sg_ready)
    check(e is None and st[-1] == 'sg_ready' and app.bridge_ready() and calls().count('/api/send-prep') == n0, 'S: ready the second time, not locked twice', (e, st))
    want = app.bridge_files()
    key = app.bridge_ready()['key']
    got = there / 'recoveries' / key.split('/')[1]
    check(all(sgbridge.same_save((got / 'mod' / n / app._sg_inner(n)).read_bytes(), b) for n, b in want.items()) and len(want) == 2,
          'S: it holds both edited saves, byte for byte')
    check({k: v for k, v in tree(there).items() if not k.startswith('recoveries')} | {} == before | {k: v for k, v in tree(there).items() if k.startswith('dec')},
          'S: its own download is unchanged')

    mode('extra')
    e, _, _ = run('upload', app.job_upload)
    check(e and e['code'] == 'sg_check' and '/api/upload' not in calls(), 'S: nothing is sent while Save Garage holds another change', e)
    mode()
    check(not app.bridge_ready(), 'S: after that, "get ready" has to run again')
    e, _, _ = run('sg_ready', app.job_sg_ready)
    key = app.bridge_ready()['key']
    got = there / 'recoveries' / key.split('/')[1]
    f = got / 'dec' / m['first'] / app._sg_inner(m['first'])
    keep = f.read_bytes()
    f.write_bytes(keep[:-60] + b'x' * 20 + keep[-40:])
    e, _, _ = run('upload', app.job_upload)
    check(e and e['code'] == 'sg_check' and '/api/upload' not in calls(), 'S: nothing is sent when its copy differs', e)
    f.write_bytes(keep)
    e, _, _ = run('sg_ready', app.job_sg_ready)
    key = app.bridge_ready()['key']
    shutil.rmtree(there / 'recoveries' / key.split('/')[1])
    app.bridge_note_set(sess, ready=None)
    e2, _, _ = run('sg_ready', app.job_sg_ready)
    check(e is None and e2 is None and app.bridge_ready()['key'] != key, 'S: Save Garage threw its copy away: made again', (e, e2))
    key = app.bridge_ready()['key']

    st0 = dict(app.STATE)                                   # a restart of this editor
    app.STATE.update(session=None, slots=[], user=None, accounts=[], readyToUpload=False)
    app.RESTORE_HOURS = 6
    app.restore_session()
    check(app.STATE['session'] == st0['session'] and app.STATE['readyToUpload'] and {s['file'] for s in app.STATE['slots'] if s['modified']} == set(want)
          and bool(app.bridge_ready()), 'S: after a restart both edits and "ready" are still there')

    e, _, _ = run('patch', lambda: app.job_patch(m['first'], [dict(a_change(slot(m['first']))[0], newValue=7)]))
    check(e is None and not app.bridge_ready() and not app.public_state()['sg']['ready'], 'S: another change: "get ready" has to run again', e)
    e, _, _ = run('sg_ready', app.job_sg_ready)
    check(e is None and app.bridge_ready()['key'] != key, 'S: ready again, with the new change', e)
    app.bridge_set(False)                                   # such a download goes back through Save Garage with the bridge off too
    e, st, seen = run('upload', app.job_upload, lambda j: j['stage'] == 'waiting_console' and (app.BRIDGE.update(stop=True) or True))
    check(e and e['code'] == 'upload_failed' and not (sess / 'uploaded').exists() and app.STATE['readyToUpload'] and gone(), 'S: Cancel during the upload: the edits stay', (e, st))
    e, st, seen = run('upload', app.job_upload)
    check(e is None and st[-1] == 'uploaded' and (sess / 'uploaded').exists() and any(j['hint'] == 'console_has_save' for j in seen)
          and (data / 'uploads.txt').read_text().split('\n')[0].endswith(app.bridge_note(sess)['ready']['key'].split('/')[1]), 'S: the upload sends the checked copy', (e, st))
    h = app.read_history()
    check(h and len(h[0]['slots']) == 2 and not app.STATE['readyToUpload'] and app.public_state()['uploaded'], 'S: History has it, the download counts as used')
    for k, fn in (('sg_ready', app.job_sg_ready), ('upload', app.job_upload), ('sg_slot', lambda: app.job_sg_slot(app.public_state()['sg']['waiting'][0]['file']))):
        if k == 'sg_slot' and not app.public_state()['sg']['waiting']:
            continue
        e, _, _ = run(k, fn)
        check(e and e['code'] == 'save_download_old', 'S: %s after the upload needs a new download' % k, e)

    e, _, _ = run('restore', app.job_restore)                  # the edit was bad in the game: the originals go back after the Upload
    e2, _, _ = run('sg_ready', app.job_sg_ready)
    e3, _, _ = run('upload', app.job_upload)
    last = (data / 'uploads.txt').read_text().split()[-1]
    check([e, e2, e3] == [None] * 3 and last.endswith(DATE), 'S: Restore original after an Upload goes back too', (e, e2, e3, last))

    app.bridge_set(True)                                    # Restore original
    time.sleep(1.1)
    e, _, _ = run('download', app.job_download, lambda j: j['choice'] and (app.answer_account(m['owner']) or True))
    e2, _, _ = run('patch', lambda: app.job_patch(m['first'], a_change(slot(m['first']))))
    e3, _, _ = run('restore', app.job_restore)
    e4, _, _ = run('sg_ready', app.job_sg_ready)
    e5, _, _ = run('upload', app.job_upload)
    last = (data / 'uploads.txt').read_text().split()[-1]
    check([e, e2, e3, e4, e5] == [None] * 5 and last.endswith(DATE), 'S: Restore original sends the download as it was', (e, e2, e3, e4, e5, last))

    time.sleep(1.1)                                         # Save Garage is gone: this editor sends the edited save itself
    run('download', app.job_download, lambda j: j['choice'] and (app.answer_account(m['owner']) or True))
    run('patch', lambda: app.job_patch(m['first'], a_change(slot(m['first']))))
    own, want = Path(app.STATE['session']), app.bridge_files()
    e, _, _ = run('sg_own', app.job_sg_own)
    check(e and e['code'] == 'sg_not_here' and app.bridge_note(own), 'S: "Send without Save Garage" only with the bridge off', e)
    app.bridge_set(False)
    nog, tool, packed, tools = app.G, app.run_tool, [], []

    class Own:
        key = 'made-up'

        def encrypt(self, z, account, out, on_status=None):
            with zipfile.ZipFile(z) as zf:
                packed.append((account, {n: zf.read(n) for n in zf.namelist()}))
            Path(out).write_bytes(b'locked')
            return out
    app.G, app.run_tool = Own(), lambda a, *k, **kw: tools.append(a)
    e, _, _ = run('sg_own', app.job_sg_own)
    n = m['first'] + '/' + app._sg_inner(m['first'])
    check(e is None and app.bridge_note(own) is None and app.STATE['readyToUpload'] and len(packed) == 1 and packed[0][1].get(n) == want[m['first']]
          and packed[0][0] == slot(m['first'])['account'] and any('sce_sys' in x for x in packed[0][1]) and [t[-2] for t in tools] == [m['first']],
          'S: without Save Garage: the same edited save is locked and packed by this editor', (e, [list(p[1]) for p in packed], tools))
    app.G, app.run_tool = nog, tool
    app.bridge_set(True)
    e, _, _ = run('refresh_users', app.job_refresh_users)
    check(e and e['code'] == 'sg_not_here', 'S: Refresh from PS5 is not part of the bridge', e)
    check(gone(), 'S: no Save Garage process is left')
    sgbridge.ONE.acquire()                                  # 2026-12-17: the free key's setup has Save Garage running right now
    try:
        e, _, _ = run('pair', app.job_pair)
        check(e and e['code'] == 'busy' and gone(), 'S: one Save Garage at a time: a task meanwhile is told to wait', e)
    finally:
        sgbridge.ONE.release()
    for kind in ('free', 'user', 'owner'):                  # 2026-12-17: every build has it (NotHGM's OK, his name shows)
        app.OWNER_BUILD, app.FREE_BUILD = kind == 'owner', kind == 'free'
        check(app.public_state()['sg'] is not None and app.bridge_on(), 'S: the %s build has the bridge too' % kind)
    app.OWNER_BUILD, app.FREE_BUILD = True, False
    app.BRIDGE_OK = False
    check(app.public_state()['sg'] is None and not app.bridge_on(), 'S: not on Windows: no bridge, even with the switch file there')
    try:
        app.bridge_set(True)
        check(False, 'S: not on Windows: the switch is refused')
    except app.Fail as x:
        check(x.code == 'bad_request', 'S: not on Windows: the switch is refused', x.code)
    app.BRIDGE_OK = True


class Garlic(BaseHTTPRequestHandler):
    """A made-up GarlicSaves: decrypt gives the sample's unlocked folder, encrypt the sample's own image, and it keeps the
    game file it was given."""
    src = None
    jobs, took, device = {}, [], []

    def log_message(self, *a):
        pass

    def out(self, code, b, ctype='application/json'):
        b = b if isinstance(b, bytes) else json.dumps(b).encode()
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(b))); self.end_headers()
        self.wfile.write(b)

    def body(self):
        if 'chunked' not in (self.headers.get('Transfer-Encoding') or ''):
            return self.rfile.read(int(self.headers.get('Content-Length') or 0))
        out = b''
        while True:
            n = int(self.rfile.readline().split(b';')[0], 16)
            out += self.rfile.read(n)
            self.rfile.readline()
            if not n:
                return out

    def do_POST(self):
        raw = self.body()
        if self.path == '/api/v1/device/code':          # 2026-12-17: GarlicSaves' device sign-in, as Save Garage asks for it
            Garlic.device.append('code')
            return self.out(200, {'device_code': 'dev-code-made-up', 'user_code': 'MADE-UP1', 'verification_uri': 'https://garlicsaves.com/activate',
                                  'expires_in': 600, 'interval': 1})
        if self.path == '/api/v1/device/token':
            Garlic.device.append('token')
            if Garlic.device.count('token') < 2:            # the user has not approved it yet
                return self.out(202, {'status': 'authorization_pending'})
            return self.out(200, {'status': 'authorized', 'worker_key': 'made-up-worker-key-0001', 'installation_id': 'made-up-install'})
        if not self.path.startswith('/api/v1/jobs'):
            return self.out(404, {'error': 'not here'})
        mark = b'--' + re.search(r'boundary=(\S+)', self.headers['Content-Type'])[1].encode()
        parts = {}
        for p in raw.split(mark)[1:-1]:
            head, _, val = p[2:-2].partition(b'\r\n\r\n')
            parts[re.search(rb'name="([^"]+)"', head)[1].decode()] = (val, re.search(rb'filename="([^"]+)"', head))
        op = parts['operation'][0].decode()
        out = io.BytesIO()
        data, fn = parts['files']
        with zipfile.ZipFile(out, 'w') as z:
            if op == 'decrypt':
                name = fn[1].decode()
                for f in (self.src / 'dec' / name).rglob('*'):
                    if f.is_file():
                        z.write(f, name + '/' + f.relative_to(self.src / 'dec' / name).as_posix())
            else:
                with zipfile.ZipFile(io.BytesIO(data)) as w:
                    n = next(n for n in w.namelist() if re.search(r'(^|/)(memory\.dat|SARC\d{4})$', n))
                    Garlic.took.append((n.split('/')[-1], w.read(n)))
                img = 'sdimg_sce_sdmemory' if n.endswith('memory.dat') else 'sdimg_SAVEDATA' + n.split('/')[-1]
                z.write(self.src / 'orig' / img, 'image')
        jid = 'job%d' % (len(Garlic.jobs) + 1)
        Garlic.jobs[jid] = out.getvalue()
        self.out(200, {'job_id': jid, 'job_token': '', 'status': 'queued'})

    def do_GET(self):
        p = self.path.split('?')[0].split('/')
        if p[-1] == 'result' and p[-2] in Garlic.jobs:
            return self.out(200, Garlic.jobs[p[-2]], 'application/zip')
        if p[-1] in Garlic.jobs:
            return self.out(200, {'job_id': p[-1], 'status': 'done', 'logs': []})
        self.out(200, {'workers': {'online': 5}, 'queue': {'open': True}}) if self.path.endswith('/stats') else self.out(404, {})


def part_r(tmp, src, m, source):
    """The real Save Garage source."""
    cp, data = tmp / 'sg', tmp / 'sg-data'
    for x in ('engine', 'vendor', 'ui', 'docs'):
        if (Path(source) / x).is_dir():
            shutil.copytree(Path(source) / x, cp / x, ignore=shutil.ignore_patterns('__pycache__', 'media'))
    for f in Path(source).iterdir():
        if f.is_file():
            shutil.copyfile(f, cp / f.name)
    scan = cp / 'vendor' / 'poc' / 'dt_discovery.py'
    t = scan.read_text('utf-8')
    assert '1006' in t
    scan.write_text(t.replace('1006', str(SCAN)), 'utf-8')
    v = re.search(r"^VERSION = '([^']+)'", (cp / 'engine' / 'app.py').read_text('utf-8'), re.M)[1]
    (cp / 'build.json').write_text(json.dumps({'version': v}))
    check(not (cp / 'relay.token').exists(), 'R: Save Garage %s, its source: no token, so its own PS5 service is off in this test' % v)

    Garlic.src = src
    srv = ThreadingHTTPServer(('127.0.0.1', 0), Garlic)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ps5 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ps5.bind(('127.0.0.1', SCAN))

    def answer():
        while True:
            try:
                _, a = ps5.recvfrom(4096)
            except ConnectionResetError:
                continue
            except OSError:
                return
            ps5.sendto(('HTTP/1.1 200 Ok\nhost-id:%s\nhost-type:PS5\nhost-name:PS5\nsystem-version:%s\n' % (HID, FW)).encode(), a)
    threading.Thread(target=answer, daemon=True).start()
    there = data / 'consoles' / HID / 'sessions' / DATE
    there.mkdir(parents=True)
    for x in ('lib', 'orig'):
        shutil.copytree(src / x, there / x)
    shutil.copytree(src / 'dec' / m['first'], there / 'dec' / m['first'])
    (there / 'download-entry.txt').write_text(str(m['entryId']))
    (data / 'consoles' / HID / ('pairing-%s.bin' % FW)).write_bytes(bytes(32))
    (data / 'config.json').write_text(json.dumps({'serverUrl': 'http://127.0.0.1:%d' % srv.server_address[1], 'autoUpdate': False, 'backupService': False}))
    sgbridge.APP, sgbridge.PYTHON = str(cp), sys.executable
    sgbridge.EXTRA_ENV = dict(DT, SAVEGARAGE_DATA=str(data), NO_PROXY='*', no_proxy='*')    # 2026-12-17: no key yet: its own sign-in
    codes = []
    try:
        with sgbridge.Garage() as g:
            g.sign_in(lambda c, left: codes.append((c, left)))
            signed = (g.state().get('garlic') or {}).get('signedIn')
    except sgbridge.SGError as e:
        signed = e.code
    check(signed is True and codes and codes[0][0] == 'MADE-UP1' and Garlic.device[:2] == ['code', 'token'] and gone(),
          'R: the free key\'s sign-in through its own /api/signin: its code shown here, approved, signed in', (signed, codes[:1], Garlic.device))
    sgbridge.EXTRA_ENV = dict(DT, SAVEGARAGE_DATA=str(data), SAVEGARAGE_DEV_WORKER_KEY='a-made-up-key-for-this-test-0001', NO_PROXY='*', no_proxy='*')
    fresh_app(tmp, 'app-r')
    app.bridge_set(True)
    real_job = sgbridge.Garage.job

    def job(self, path, body=None, raw=None, on_state=lambda st: None):
        if path == '/api/download':                         # no PS5 here: the planted download, opened by Save Garage itself
            return self.call('/api/open-history', {'session': DATE})
        return real_job(self, path, body, raw, on_state)
    sgbridge.Garage.job = job
    try:
        e, st, _ = run('download', app.job_download)
        if not check(e is None and st[-1] == 'ready' and [s['file'] for s in app.STATE['slots']] == [m['first']],
                     'R: its download opens here', (e, st, [x['m'] for x in app.JOB['log']][-12:])):
            return
        sess = Path(app.STATE['session'])
        before = {k: h for k, h in tree(there).items() if k.startswith(('lib', 'orig', 'dec'))}
        e, _, _ = run('sg_slot', lambda: app.job_sg_slot(m['other']))
        check(e is None and len(app.STATE['slots']) == 2 and slot(m['other'])['items'], 'R: Save Garage unlocks one more save', (e, [x['m'] for x in app.JOB['log']][-12:]))
        for n in (m['first'], m['other']):
            e, _, _ = run('patch', lambda: app.job_patch(n, a_change(slot(n))))
            check(e is None, 'R: a change of %s' % n, e)
        want = app.bridge_files()
        e, st, _ = run('sg_ready', app.job_sg_ready, seconds=300)
        check(e is None and st[-1] == 'sg_ready', 'R: Save Garage takes both edited saves and locks them', (e, st, [x['m'] for x in app.JOB['log']][-25:]))
        check(len(Garlic.took) == 2 and all(any(sgbridge.same_save(b, g) for _, g in Garlic.took) for b in want.values()),
              'R: what was locked is the edited save, byte for byte', [(n, len(b)) for n, b in Garlic.took])
        now = {k: h for k, h in tree(there).items() if k.startswith(('lib', 'orig', 'dec'))}
        check(all(now.get(k) == h for k, h in before.items()), 'R: its own download is unchanged')
        e, st, seen = run('upload', app.job_upload, lambda j: j['stage'] == 'waiting_console' and (time.sleep(2) or app.BRIDGE.update(stop=True) or True))
        check(e and e['code'] == 'upload_failed' and e['detail'] == 'process ended' and 'waiting_console' in st and not (sess / 'uploaded').exists(),
              'R: the upload gets as far as waiting for the PS5, Cancel ends it', (e, st, [x['m'] for x in app.JOB['log']][-12:]))
        check(len(Garlic.took) == 2, 'R: the upload locks nothing again', len(Garlic.took))
        e, _, _ = run('restore', app.job_restore)
        e2, st, _ = run('sg_ready', app.job_sg_ready)
        e3, st3, _ = run('upload', app.job_upload, lambda j: j['stage'] == 'waiting_console' and (app.BRIDGE.update(stop=True) or True))
        check(e is None and e2 is None and len(Garlic.took) == 2 and 'waiting_console' in st3, 'R: Restore original: the download as it was is ready to go', (e, e2, st, e3, st3))
        check(gone(), 'R: no Save Garage process is left')
    finally:
        sgbridge.Garage.job = real_job
        srv.shutdown()
        ps5.close()


def main():
    tmp = Path(tempfile.mkdtemp(prefix='axo-sgbridge-'))
    try:
        part_f(tmp)
        src, m = sample(tmp)
        if not src:
            print('SKIP parts S and R: no whole download on this PC')
        else:
            part_s(tmp, src, m)
            if '--source' in sys.argv:
                part_r(tmp, src, m, sys.argv[sys.argv.index('--source') + 1])
            else:
                print('SKIP part R: give --source <a Save Garage source folder>')
    finally:
        for p in PIDS:                                      # only this test's own processes
            if p.poll() is None:
                p.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    print('\n%d passed, %d failed' % (len(PASSED), len(FAILED)))
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
