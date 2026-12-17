"""1.2.7 Take clothes out of the wardrobe (Trial): engine/take_out.py and its hooks in app.py, tested by another hand.

Part A needs no save, PS5 or network (it runs on GitHub): bad requests are refused as bad_request, nothing picked gives the
same bytes, the library editor refuses 'takeout', both /api/patch routes hand it on (checked through the real HTTP handler on
127.0.0.1 with job_patch stubbed; the old call texts stay as they are), every refusal has words.
Part B runs only where the editor's own downloads are in this home folder (the maintainer's PC), on several different saves,
early and late in the story, both characters. It reads the wardrobe rows and the outfit slots itself (json), never with the
module's own reader, and checks: what is offered is never worn, never in an outfit slot, never a story piece, never body
armour; taking one, some or all out takes exactly those rows, every other row keeps guid, parent, slot, quantity and marks,
the Items list is dense again, every other section is the same bytes, the file ends as the game ends one, money.scan and
Save Doctor read it (no new finding); the same request again is 'gone'; the piece can be added again; whole Prepares
(All clothing + take out, "Wear it now" + take out, a Characters look + take out); /api/wardrobe_list; a broken writer.
Saves are read only, changed in memory; nothing is written into a save folder; a temp folder is the app's data folder.
No path is printed (a short hash of the bytes instead). No console, no network but 127.0.0.1.
Run: python -I -B -X utf8 engine/test_take_out.py"""
import glob
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import app  # noqa: E402
import money as M  # noqa: E402
import neon_outfits as NO  # noqa: E402
import save_doctor as SD  # noqa: E402
import take_out as T  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
M32 = 0xffffffff


def check(ok, what, detail=''):
    (PASS if ok else FAIL).append(what)
    print(('PASS ' if ok else 'FAIL ') + what + ('' if ok else ' -- ' + str(detail)[:600]), flush=True)
    return bool(ok)


def code_of(fn):
    try:
        fn()
    except T.TakeOutError as e:
        return str(e)
    return None


def fail_of(fn):
    try:
        fn()
    except app.Fail as e:
        return e
    return None


TMP = Path(tempfile.mkdtemp(prefix='takeout_test_'))
app.DATA = TMP / 'data'                       # the app's own data folder: a temp one (logs, own looks)
app.DATA.mkdir()

# ---------------------------------------------------------------- A: no save
print('A. no save  (%.0f s)' % (time.time() - T0), flush=True)
JUNK = b'not a save at all'
BAD = [None, [], 'lucia', 1, {'mandy': ['0a0b0c0d']}, {'Lucia': ['0a0b0c0d']}, {'LUCIA': []}, {0: ['0a0b0c0d']},
       {'lucia': '0a0b0c0d'}, {'lucia': ('0a0b0c0d',)}, {'lucia': {'0a0b0c0d': True}}, {'lucia': None},
       {'lucia': ['0A0B0C0D']}, {'lucia': ['0a0b0C0d']}, {'lucia': ['0a0b0c0']}, {'lucia': ['a0b0c0d']}, {'lucia': ['0a0b0c0d0']},
       {'lucia': ['0x0b0c0d']}, {'lucia': [' 0a0b0c0d']}, {'lucia': ['0a0b0c0d\n']}, {'lucia': [0x0a0b0c0d]}, {'lucia': [None]},
       {'lucia': [True]}, {'lucia': ['0a0b0c0g']}, {'jason': ['0a0b0c0d'], 'lucia': 5}, {'lucia': [], 'mandy': []},
       {'lucia': ['0a0b0c0d', 'zz']}]
got = {repr(w): code_of(lambda: T.apply(JUNK, w)) for w in BAD}
check(set(got.values()) == {'bad_request'}, 'A1: %d broken requests (wrong types, unknown names, upper case, short or long codes, not a list) '
      'are refused as bad_request, before the save is read' % len(BAD), {k: v for k, v in got.items() if v != 'bad_request'})
for w in BAD[4:8]:
    e = fail_of(lambda: app._takeout_apply(JUNK, w))
    check(e is not None and e.code == 'takeout_refused' and e.detail == 'Clothes: %s.' % app.TAKE_SAY['bad_request'],
          'A1: through the app, %r is refused as takeout_refused with words' % (w,), e and (e.code, e.detail))
for w in ({}, {'lucia': []}, {'jason': []}, {'lucia': [], 'jason': []}):
    check(T.apply(JUNK, w) == (JUNK, {'out': {}, 'stay': {}, 'gone': {}}), 'A2: nothing picked %r: the same bytes, nothing read' % (w,))
check(app._takeout_apply(JUNK, None) == (JUNK, 0, []) and app._takeout_apply(JUNK, {}) == (JUNK, 0, [])
      and app._takeout_apply(JUNK, {'lucia': []}) == (JUNK, 0, []), 'A2: app._takeout_apply with nothing picked: the save as it was, 0, none stayed')

for label, kw in (('takeout', {'takeout': {'lucia': ['0a0b0c0d']}}), ('takeout and radio', {'takeout': {'jason': ['0a0b0c0d']}, 'radio': {'vault': True}})):
    e = fail_of(lambda: app.job_patch(app.LIBEDIT_FILE, [], **kw))
    check(e is not None and e.code == 'bad_request', 'A3: job_patch of the library editor\'s save with %s: bad_request, not dropped' % label, e and e.code)

SRC = (HERE / 'app.py').read_text('utf-8')
check(SRC.count('job_patch(LIBEDIT_FILE, changes, oe, pk, cp, tr, tt, bb, lp)') == 1 and SRC.count('job_patch(slot, changes, oe, pk, cp, tr, tt, bb, lp))') == 1
      and SRC.count('job_patch(slot, changes, oe, pk, cp, tr, tt, bb, lp, **more))') == 1,
      'A4: the old /api/patch call texts are there as they were, and the new one beside them')

# A5: the real HTTP handler on 127.0.0.1, job_patch stubbed: what each /api/patch body hands on
calls = []
keep = (app.job_patch, dict(app.STATE), app.OWNER_BUILD)
app.job_patch = lambda *a, **k: calls.append((a, k))
app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(TMP),
                 user={'id': 'ABCD1234', 'name': 'user'}, slots=[])
srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path, body):
    r = urllib.request.Request('http://127.0.0.1:%d%s' % (PORT, path), data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with OPENER.open(r, timeout=120) as f:
            return f.status, json.loads(f.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'{}')


def job_done():
    for _ in range(400):
        if app.JOB['status'] != 'running':
            return True
        time.sleep(0.05)
    return False


def route(body):
    calls.clear()
    code, r = post('/api/patch', body)
    done = job_done()
    return code, r, done, list(calls)


TK = {'lucia': ['0a0b0c0d']}
try:
    code, r, done, c = route({'slot': 'sdimg_SAVEDATASARC0001', 'changes': []})
    check(code == 200 and done and c == [(('sdimg_SAVEDATASARC0001', [], None, None, None, None, None, None, None), {})],
          'A5: /api/patch without the new parts: job_patch gets the 8 arguments of before and lp of f127-parts (None), nothing more', (code, r, c))
    code, r, done, c = route({'slot': 'sdimg_SAVEDATASARC0001', 'changes': [], 'takeout': TK})
    check(code == 200 and done and c == [(('sdimg_SAVEDATASARC0001', [], None, None, None, None, None, None, None), {'takeout': TK})],
          'A5: /api/patch hands takeout on to job_patch', (code, r, c))
    code, r, done, c = route({'slot': 'sdimg_SAVEDATASARC0001', 'changes': [], 'takeout': TK, 'radio': {'songs': True}, 'barber': {'x': 1}})
    check(code == 200 and done and c == [(('sdimg_SAVEDATASARC0001', [], None, None, None, None, None, {'x': 1}, None), {'takeout': TK, 'radio': {'songs': True}})],
          'A5: /api/patch hands takeout and radio on beside the older parts', (code, r, c))
    code, r, done, c = route({'slot': 'sdimg_SAVEDATASARC0001', 'changes': [], 'takeout': {}, 'radio': None})
    check(code == 200 and done and c == [(('sdimg_SAVEDATASARC0001', [], None, None, None, None, None, None, None), {})],
          'A5: an empty takeout is nothing: the call of before', (code, r, c))
    for body in ({'slot': app.LIBEDIT_FILE, 'changes': [], 'takeout': TK}, {'slot': app.LIBEDIT_FILE, 'changes': [], 'takeout': {'lucia': []}},
                 {'slot': app.LIBEDIT_FILE, 'changes': [], 'radio': {'vault': True}}):
        code, r, done, c = route(body)
        check(code != 200 and r.get('error') == 'bad_request' and not c, 'A5: the library editor\'s /api/patch with %s: bad_request, no job'
              % ', '.join(k for k in ('takeout', 'radio') if k in body), (code, r, c))
finally:
    app.job_patch = keep[0]
    srv.shutdown()

# A6: words for every refusal
DOC = T.__doc__ or ''
CODES = ('bad_request', 'layout', 'stays', 'gone', 'verify_failed')
check(all(c in DOC for c in CODES) and set(CODES) - {'stays'} <= set(app.TAKE_SAY) and set(app.TAKE_SAY) <= set(CODES)
      and set(T.WHY_SAY) == set(T.WHY), 'A6: every refusal the module names has words in TAKE_SAY, every reason to stay in WHY_SAY',
      (sorted(set(CODES) - set(app.TAKE_SAY)), sorted(T.WHY_SAY)))
real_apply = T.apply


def raising(code, detail=None, gone=None):
    def f(b, want, keep=None):
        raise T.TakeOutError(code, detail, gone)
    return f


try:
    for c in ('bad_request', 'layout', 'gone', 'verify_failed'):
        T.apply = raising(c)
        e = fail_of(lambda: app._takeout_apply(JUNK, TK))
        check(e is not None and e.code == 'takeout_refused' and e.detail == 'Clothes: %s.' % app.TAKE_SAY[c],
              'A6: %s alone: takeout_refused, "Clothes: %s."' % (c, app.TAKE_SAY[c]), e and (e.code, e.detail))
    for c in ('layout', 'verify_failed', 'bad_request'):
        T.apply = raising(c)
        e = fail_of(lambda: app._takeout_apply(JUNK, TK, True))
        check(e is not None and e.code == 'takeout_refused', 'A6: %s with other changes too: still refused (only stays and gone let the others go on)' % c, e)
    some = next(iter(sorted(T._sg()[2].ITEMS)))
    for why in T.WHY:
        T.apply = raising('stays', {1: {some: why}})
        e = fail_of(lambda: app._takeout_apply(JUNK, TK))
        check(e is not None and e.code == 'takeout_refused' and 'Jason' in e.detail and T.WHY_SAY[why] in e.detail and T.name_of(some) in e.detail,
              'A6: stays (%s) alone: refused, the words name Jason, the piece and why' % why, e and e.detail)
        r = app._takeout_apply(JUNK, TK, True)
        check(r == (JUNK, 0, [{'who': 'jason', 'name': T.name_of(some), 'why': why}]),
              'A6: stays (%s) with other changes: the save as it was, the piece named as staying' % why, r)
    T.apply = raising('gone')
    check(app._takeout_apply(JUNK, TK, True) == (JUNK, 0, []), 'A6: gone with other changes: nothing taken, nothing named, no refusal')
    for label, f, n in (('taken with others', lambda b, want, keep=None: (b'NEW', {'out': {0: [some]}, 'stay': {}, 'gone': {1: [some, some + 1]}}), 1),
                        ('the only picks', raising('gone', {}, {1: [some, some + 1]}), 0), ('beside one that stays', raising('stays', {0: {some: 'worn'}}, {1: [some, some + 1]}), 0)):
        T.apply, heard, log0 = f, [], app.log
        app.log = lambda m: heard.append(str(m))
        try:
            r = app._takeout_apply(JUNK, TK, True)
        finally:
            app.log = log0
        check(r[1] == n and sum('Jason, 2 picked piece(s) were not in the wardrobe any more' in x for x in heard) == 1,
              'A6: picks that are gone already (%s): Show details says so, once' % label, (r, heard))
    T.apply = lambda b, want, keep=None: (b'NEW', {'out': {0: [some, some + 1]}, 'stay': {1: {some: 'outfit'}}, 'gone': {}})
    for others in (False, True):
        r = app._takeout_apply(JUNK, TK, others)
        check(r == (b'NEW', 2, [{'who': 'jason', 'name': T.name_of(some), 'why': 'outfit'}]),
              'A6: _takeout_apply (others=%s): the new bytes, 2 taken out, the one that stays named' % others, r)
    told = []
    T.apply = lambda b, want, keep=None: told.append(keep) or (b, {'out': {}, 'stay': {}, 'gone': {}})
    app._takeout_apply(JUNK, TK, True, {1: {some}})
    check(told == [{1: {some}}], 'A6: the pieces of an own look that waits on this PC are handed on', told)
finally:
    T.apply = real_apply
check(T.look_pieces({'records': {'0a': '[{"$0x1":{"$data":"0x0a0b0c0d"},"$0x2":{"$data":"0x00000001"}}]', '0b': '[]'}}) == {0x0a0b0c0d, 1}
      and T.look_pieces(None) == T.look_pieces({}) == T.look_pieces({'game': 'x', 'rest': {}}) == set(), 'A6: look_pieces reads every record of a kept look; none without one')
check(T.name_of(0x0a0b0c0d) == 'code 0A0B0C0D', 'A6: a piece no list knows is named by its code', T.name_of(0x0a0b0c0d))
check(T.marks(JUNK, 0, []) is None and T.status(JUNK) == {0: {'problem': 'layout'}, 1: {'problem': 'layout'}},
      'A7: a file that is no save: status says layout for both, marks offers nothing')
app.STATE.clear()
app.STATE.update(keep[1])

# ---------------------------------------------------------------- B: real saves
ITEMS = T._sg()[2]
K = NO                                         # the save's keys (json member names)


def hx(v):
    """A hash as the save writes it: {"$data": "0x..."} or an int."""
    if isinstance(v, dict):
        v = v.get('$data')
    return int(v, 16) & M32 if isinstance(v, str) else v & M32


def sections(b):
    ents, secs, gaps, head, tail = M._load(b)
    return ents, secs, gaps, head, tail


def inv_json(b):
    ents, secs, *_ = sections(b)
    return json.loads(secs[M._sec(ents, M.SEC_INV)])[K.CODE]['$0x%08x' % M.SEC_INV]['$0x789bdd41']


def my_wardrobe(inv):
    """[(guid, parent's guid, item, slot, qty, flag, wear state)] of a character's clothing table, read here; the Items list;
    the main rows' guids of the wardrobe root."""
    t = inv[K.K_WARD_LIST]
    cols = [M._data(t[k]) for k in K.WARD_COLS]
    parents = M._data(inv[K.K_PARENTS])
    rows = [(g, parents[p], it & M32, sl & M32, q, f, st & M32) for g, p, it, sl, q, f, st in zip(*cols)]
    main = inv[K.K_MAIN]
    mrows = list(zip(*[M._data(main[k]) for k in (K.K_GUID, K.K_ITEM, K.K_SLOT)]))
    root = [g for g, it, sl in mrows if it & M32 == K.WARDROBE_ROOT and sl & M32 == K.WARDROBE_SLOT]
    return rows, list(M._data(inv[K.K_ITEMS])), root


def my_outfits(b):
    """{nth: (set of every kit of every outfit slot, set of the kits of the active slot)}, read here from the json."""
    ents, secs, *_ = sections(b)
    j = json.loads(secs[M._sec(ents, K.SEC_LOOKS)])[K.CODE]['$0x%08x' % K.SEC_LOOKS][K.K_PER_CHAR]
    out = {}
    for e in j:
        nth = K.PEDS.index(hx(e['$key']))
        allk, act = set(), set()
        a = hx(e[K.K_ACTIVE])
        for s in e[K.K_SAVED]:
            kits = {hx(k[K.K_KIT]) for k in s[K.K_KITS]}
            allk |= kits
            if hx(s['$key']) == a:
                act = kits
        out[nth] = (allk, act)
    return out


STORY = {x & M32 for x in M.STORY_GARMENTS} - {x for v in M.STALL_GARMENTS.values() for x in v}
ARMOUR = set(NO.ARMOUR) | set(ITEMS.VEST_GARMENTS)


def tail_ok(b):
    z = len(b) - len(b.rstrip(b'\0'))
    return 2 <= z <= 17 and len(b) % 16 == 0 and b[:len(b) - z].endswith(M.TAIL)


def findings(b):
    d = SD.scan(b, None)
    return set(str(x.get('id') or x.get('key')) for x in d['problems']) if d.get('ok') else None


def story_of(b):
    try:
        from sgx import featurelib as fl
        v = fl.Stats(fl.Save(b).text(M.SEC_STAT)).value('totalprogressmade', 'story')
        return float(v)
    except Exception:
        return None


def owned(b, nth):
    inv = inv_json(b)[nth]
    rows, _, root = my_wardrobe(inv)
    return {r[2] for r in rows if r[1] in root}


def hexes(xs):
    return ['%08x' % x for x in sorted(xs)]


def same_outside(b, out, nths):
    """Every section but the inventory is the same bytes; in it, the other character and every other key are the same."""
    e0, s0, g0, h0, _ = sections(b)
    e1, s1, g1, h1, _ = sections(out)
    i = M._sec(e0, M.SEC_INV)
    if [e[0] for e in e0] != [e[0] for e in e1] or g0 != g1 or h0[:16] != h1[:16] or any(x != y for k, (x, y) in enumerate(zip(s0, s1)) if k != i):
        return 'sections'
    j0, j1 = json.loads(s0[i]), json.loads(s1[i])
    a, z = j0[K.CODE]['$0x%08x' % M.SEC_INV], j1[K.CODE]['$0x%08x' % M.SEC_INV]
    if {k: v for k, v in a.items() if k != '$0x789bdd41'} != {k: v for k, v in z.items() if k != '$0x789bdd41'}:
        return 'inventory top'
    ia, iz = a['$0x789bdd41'], z['$0x789bdd41']
    if len(ia) != len(iz):
        return 'inventories'
    for n, (x, y) in enumerate(zip(ia, iz)):
        if n in nths:
            if {k: v for k, v in x.items() if k not in (K.K_WARD_LIST, K.K_ITEMS)} != {k: v for k, v in y.items() if k not in (K.K_WARD_LIST, K.K_ITEMS)}:
                return 'inventory %d outside its clothing table' % n
        elif x != y:
            return 'inventory %d' % n
    return None


def rows_after(b, out, nth, gone):
    """None when the clothing table of nth lost exactly the rows of `gone` and every other row and the Items list are as
    they should be; else what differs."""
    r0, it0, _ = my_wardrobe(inv_json(b)[nth])
    r1, it1, _ = my_wardrobe(inv_json(out)[nth])
    keep = [r for r in r0 if r[2] not in gone]
    if r1 != keep:
        return 'rows', len(r0), len(r1), len(keep)
    dead = sorted(k for k, r in enumerate(r0) if r[2] in gone)
    want = []
    for v in it0:
        if v & 15 != NO.LIST_CLOTHING:
            want.append(v)
        elif (v >> 4) not in dead:
            n = v >> 4
            want.append(((n - sum(1 for d in dead if d < n)) << 4) | NO.LIST_CLOTHING)
    if it1 != want:
        return 'items list'
    if sorted(v >> 4 for v in it1 if v & 15 == NO.LIST_CLOTHING) != list(range(len(r1))):
        return 'items list not dense'
    return None


def save_list(most=60):
    """(hash, path) of up to `most` different saves spread over the editor's downloads, oldest first."""
    fs = sorted(glob.glob(os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec',
                                       'sdimg_SAVEDATASARC*', 'SARC*')), key=os.path.getmtime)
    seen, out = set(), []
    for f in fs[::max(1, len(fs) // most)]:
        if '.secrets' in Path(f).parts or Path(f).name == 'config.json':
            continue
        try:
            b = Path(f).read_bytes()
        except OSError:
            continue
        h = hashlib.sha1(b).hexdigest()[:10]
        if h not in seen and b[:4] == b'JSAV':
            seen.add(h)
            out.append((h, f))
    return out


ALL = save_list()
if not ALL:
    print('B: no real saves in this home folder (part B is for the maintainer\'s PC): skipped')
    print('%d passed, %d failed (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
    shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(1 if FAIL else 0)

print('B. real saves: %d different ones looked at  (%.0f s)' % (len(ALL), time.time() - T0), flush=True)
# a sample over the whole list: early and late in the story, each with pieces offered
cand = []
for h, f in ALL:
    b = Path(f).read_bytes()
    st = T.status(b)
    if any('ok' in st[n] and st[n]['ok'] for n in (0, 1)):
        cand.append((story_of(b) or 0.0, h, f, {n: len(st[n].get('ok') or ()) for n in (0, 1)}))
cand.sort()
pick = []
for want in (0, 0.25, 0.5, 0.75, 1.0):                     # five saves spread over the story
    x = cand[min(len(cand) - 1, int(want * (len(cand) - 1)))]
    if x not in pick:
        pick.append(x)
print('   %d saves with pieces offered; testing %s' % (len(cand), ', '.join('%s (story %.0f%%, offered %d/%d)' % (h, s, o[0], o[1]) for s, h, _, o in pick)), flush=True)
check(len(pick) >= 4 and pick[0][0] < 35 and pick[-1][0] > 60, 'B: saves early and late in the story', [(round(s), h) for s, h, _, _ in pick])
check(any(o[0] for *_, o in pick) and any(o[1] for *_, o in pick), 'B: pieces of both characters are offered on these saves')

SUBJECTS = []                                    # (h, b, nth, ok) for the Prepares below
for s, h, f, _ in pick:
    b = Path(f).read_bytes()
    st = T.status(b)
    outfits = my_outfits(b)
    invs = inv_json(b)
    f0 = findings(b)
    for nth in (0, 1):
        ok = st[nth].get('ok') or frozenset()
        if 'ok' not in st[nth]:
            check(False, '%s %s: the wardrobe is read' % (h, T.NAME[nth]), st[nth])
            continue
        if not ok:
            continue
        rows, _, root = my_wardrobe(invs[nth])
        allk, act = outfits[nth]
        worn_rows = {r[2] for r in rows if r[5] is not False}
        mine = {r[2] for r in rows if r[1] in root}
        bad = {'worn': ok & (act | worn_rows), 'outfit': ok & allk, 'story': ok & STORY, 'armour': ok & ARMOUR, 'not owned': ok - mine,
               'not clothing of this character': {x for x in ok if T.WHO[nth][0].upper() not in (ITEMS.ITEMS.get(x) or {}).get('c', '')}}
        check(not any(bad.values()), '%s %s: the %d pieces offered are never worn, in an outfit slot, a story piece or body armour (own reading)'
              % (h, T.NAME[nth], len(ok)), {k: hexes(v)[:5] for k, v in bad.items() if v})
        stay = st[nth]['stay']
        check(all(stay.get(x) == 'worn' for x in (act | worn_rows) & mine if x in stay or x in ok),
              '%s %s: every owned piece worn now stays as worn' % (h, T.NAME[nth]), {x: stay.get(x) for x in (act | worn_rows) & mine if stay.get(x) != 'worn'})
        okl = sorted(ok)
        tries = [('one', okl[:1]), ('some', okl[1:4] if len(okl) > 3 else okl[:2]), ('all', okl if len(okl) <= 600 else okl[::max(1, len(okl) // 600)])]
        for label, pk in tries:
            if not pk:
                continue
            t1 = time.time()
            try:
                out, res = T.apply(b, {T.WHO[nth]: hexes(pk)})
            except T.TakeOutError as e:
                check(False, '%s %s: take %s out (%d)' % (h, T.NAME[nth], label, len(pk)), (str(e), e.detail))
                continue
            check(res == {'out': {nth: sorted(pk)}, 'stay': {}, 'gone': {}}, '%s %s: take %s out (%d): the answer names exactly those' % (h, T.NAME[nth], label, len(pk)), res)
            check(rows_after(b, out, nth, set(pk)) is None, '%s %s, %s: exactly those rows are gone, every other row keeps guid, parent, slot, quantity, marks; the Items list is dense'
                  % (h, T.NAME[nth], label), rows_after(b, out, nth, set(pk)))
            check(same_outside(b, out, {nth}) is None, '%s %s, %s: every other section, the other character and the rest of the inventory are the same bytes'
                  % (h, T.NAME[nth], label), same_outside(b, out, {nth}))
            check(tail_ok(out), '%s %s, %s: the file ends with 2 to 17 zero bytes, a multiple of 16' % (h, T.NAME[nth], label), len(out) % 16)
            check(not (owned(out, nth) & set(pk)) and owned(out, nth) == mine - set(pk), '%s %s, %s: those are not owned any more, every other piece still is' % (h, T.NAME[nth], label))
            if label == 'some':                      # money.scan takes long (up to half a minute on a big save): once per save
                try:
                    M.scan(out)
                    sc = True
                except Exception as e:
                    sc = repr(e)
                check(sc is True, '%s %s, %s: money.scan reads the result' % (h, T.NAME[nth], label), sc)
            if label != 'one':                       # Save Doctor on some and all
                f1 = findings(out)
                check(f1 is not None and f0 is not None and f1 <= f0, '%s %s, %s: Save Doctor reads it and finds nothing new' % (h, T.NAME[nth], label), f1 and sorted(f1 - (f0 or set())))
            check(code_of(lambda: T.apply(out, {T.WHO[nth]: hexes(pk)})) == 'gone', '%s %s, %s: the same request again: gone' % (h, T.NAME[nth], label))
            print('      (%s %s %s: %.1f s)' % (h, T.NAME[nth], label, time.time() - t1), flush=True)
            if label == 'some':
                SUBJECTS.append((h, b, nth, okl, out, pk))
        # both characters in one request, with a piece that stays and one that is not owned
        other = st[1 - nth].get('ok') or frozenset()
        stays = sorted(x for x, w in stay.items() if w == 'worn')[:1]
        notmine = sorted(set(ITEMS.ITEMS) - mine - set(stay) - ok)[:1]
        req = {T.WHO[nth]: hexes(okl[:2] + stays + notmine)}
        if other:
            req[T.WHO[1 - nth]] = hexes(sorted(other)[:1])
        out, res = T.apply(b, req)
        want = {'out': {nth: okl[:2], **({1 - nth: sorted(other)[:1]} if other else {})}, 'stay': {nth: {x: 'worn' for x in stays}} if stays else {},
                'gone': {nth: notmine} if notmine else {}}
        check(res == want, '%s %s: one request with pieces to go, a worn one (stays) and one not owned (gone): each named as such' % (h, T.NAME[nth]), (res, want))
        check(rows_after(b, out, nth, set(okl[:2])) is None and (not other or rows_after(b, out, 1 - nth, set(sorted(other)[:1])) is None)
              and same_outside(b, out, {0, 1}) is None, '%s %s: ... and only the rows that go are gone, for both characters' % (h, T.NAME[nth]))
        if stays:
            check(code_of(lambda: T.apply(b, {T.WHO[nth]: hexes(stays)})) == 'stays', '%s %s: a worn piece alone: stays, nothing written' % (h, T.NAME[nth]))
        break                                     # one character per save here (the other one on the next save)

# ---- added again afterwards
print('B2. added again  (%.0f s)' % (time.time() - T0), flush=True)
again_done = 0
for h, b, nth, okl, out, pk in SUBJECTS:
    ward = M.unlocks()['wardrobe'].get(str(nth)) or []
    idx = {i & M32: j for j, (i, _) in enumerate(ward)}
    piece = next((x for x in pk if x in idx), None)
    if piece is None:
        continue
    row = next((x for x in M.scan(out)['items'] if x.get('kind') == 'wardrobe' and x.get('inv') == nth), None)
    if not row:
        continue
    try:
        back, _ = M.patch(out, [{'src': 'wardrobe', 'inv': nth, 'idx': 0, 'value': row['value'], 'newValue': row['value'] + 1, 'pick': [idx[piece]]}])
        ok = piece in owned(back, nth) and T.status(back)[nth].get('ok', set()) >= {piece}
    except Exception as e:
        ok = repr(e)
    check(ok is True, '%s %s: a piece taken out is added again through money.patch (the wardrobe row) and is owned, and can go again' % (h, T.NAME[nth]), ok)
    again_done += 1
    if again_done >= 2:
        break
check(again_done >= 1, 'B2: a piece taken out was added again on at least one save', again_done)


# ---- whole Prepares through app._patch_one, the upload stubbed
def prepare(h, b, changes, **parts):
    made, said = [], []
    d = TMP / ('slot_' + h)
    d.mkdir(exist_ok=True)
    (d / 'SARC0001').write_bytes(b)              # a copy of the save in the temp folder: the slot reads it from there
    slot = {'file': 'sdimg_SAVEDATASARC0001', 'dir': str(d), 'inner': 'SARC0001', 'items': [], 'accountId': '0', 'account': 'TESTACCOUNT'}
    keep = app._import_slot, app._find_slot, app._check_size, app.log
    app._import_slot = lambda s, data, ch, *a, **k: made.append((data, ch))
    app._find_slot = lambda n: slot if n == slot['file'] else None
    app._check_size = lambda s, d: None
    app.log = lambda m: said.append(str(m))
    try:
        app._patch_one(slot, changes, **parts)
    except app.Fail as e:
        return e, made, slot, said
    finally:
        app._import_slot, app._find_slot, app._check_size, app.log = keep
    return (made[0] if len(made) == 1 else None), made, slot, said


print('B3. whole Prepares  (%.0f s)' % (time.time() - T0), flush=True)
ran = {'all': 0, 'wear': 0, 'look': 0}
for h, b, nth, okl, _, _ in SUBJECTS:
    who = T.WHO[nth]
    have = owned(b, nth)
    # "All clothing" to its most + take out 5
    row = next((x for x in M.scan(b)['items'] if x.get('kind') == 'wardrobe' and x.get('inv') == nth), None)
    five = okl[:5]
    if row and row['value'] < row['max'] and len(five) == 5 and not ran['all']:
        ch = [{'src': 'wardrobe', 'inv': nth, 'idx': 0, 'value': row['value'], 'newValue': row['max']}]
        alone = prepare(h, b, ch)[0]
        got, made, slot, said = prepare(h, b, ch, takeout={who: hexes(five)})
        if check(isinstance(got, tuple) and isinstance(alone, tuple), '%s %s: All clothing to its most + take out 5: one Prepare goes through' % (h, T.NAME[nth]),
                 getattr(got, 'detail', got)):
            out, hist = got
            check(not owned(out, nth) & set(five) and owned(out, nth) == owned(alone[0], nth) - set(five),
                  '%s %s: those 5 stay out, every piece All clothing adds is there' % (h, T.NAME[nth]))
            check([x for x in hist if x['kind'] == 'takeout'] == [{'kind': 'takeout', 'from': 0, 'to': 5}] and 'stayed' not in slot,
                  '%s %s: the History names 5 taken out, nothing stayed' % (h, T.NAME[nth]), hist)
            check(sum('Clothes taken out' in x for x in said) == 1, '%s %s: Show details names it once' % (h, T.NAME[nth]), [x for x in said if 'Clothes' in x])
            check(tail_ok(out) and findings(out) is not None, '%s %s: the result ends as the game ends a save, Save Doctor reads it' % (h, T.NAME[nth]))
            ran['all'] += 1
    # "Wear it now" of a piece + take out the same piece and another one
    pr = next((x for x in NO.unlock_rows(*sections(b)[:2]) if x.get('kind') == 'presets' and x.get('inv') == nth), None)
    ents, secs, *_ = sections(b)
    slots_of = NO._piece_slots(nth, secs[M._sec(ents, M.SEC_INV)])
    x = next((x for x in okl if x in slots_of), None)
    y = next((y for y in okl if y != x), None)
    if pr and x and y and not ran['wear']:
        got = None
        for extra in (0, 1):
            ch = [{'src': 'preset', 'inv': nth, 'idx': 0, 'value': pr['value'], 'newValue': pr['value'] + extra, 'pick': [], 'pieces': ['%08x' % x]}]
            got, made, slot, said = prepare(h, b, ch, takeout={who: hexes([x, y])})
            if isinstance(got, tuple) or getattr(got, 'detail', None) != 'stale_item' and 'stale' not in str(getattr(got, 'code', '')):
                break
        if check(isinstance(got, tuple), '%s %s: "Wear it now" of a piece + take out that piece and another: the Prepare goes through' % (h, T.NAME[nth]),
                 (getattr(got, 'code', got), getattr(got, 'detail', ''))):
            out, hist = got
            check(x in owned(out, nth) and y not in owned(out, nth) and x in my_outfits(out)[nth][1],
                  '%s %s: the piece worn now stays (and is worn), the other one goes' % (h, T.NAME[nth]))
            check(slot.get('stayed') == [{'who': who, 'name': T.name_of(x), 'why': 'worn'}] and any(T.name_of(x) in s and 'stays' in s for s in said),
                  '%s %s: the one that stays is named, with why (worn now)' % (h, T.NAME[nth]), (slot.get('stayed'), [s for s in said if 'Clothes' in s]))
            check([z for z in hist if z['kind'] == 'takeout'] == [{'kind': 'takeout', 'from': 0, 'to': 1}], '%s %s: the History says 1 taken out' % (h, T.NAME[nth]), hist)
            # the new save could not be made: the slot still says what its last good Prepare said; made: only this one's
            before = [{'who': who, 'name': 'of the Prepare before', 'why': 'story'}]
            for broken in (True, False):
                sl = {'file': 'sdimg_SAVEDATASARC0001', 'dir': slot['dir'], 'inner': 'SARC0001', 'items': [], 'accountId': '0', 'account': 'TESTACCOUNT', 'stayed': before}
                keep0 = app._import_slot, app._check_size, app.log
                app._import_slot, app._check_size, app.log = (lambda *a, **k: (_ for _ in ()).throw(app.Fail('tool_failed')) if broken else None), (lambda *a: None), (lambda m: None)
                try:
                    e = fail_of(lambda: app._patch_one(sl, ch, takeout={who: hexes([x, y])}))
                finally:
                    app._import_slot, app._check_size, app.log = keep0
                check((e is not None) == broken and (sl['stayed'] == before if broken else [z['name'] for z in sl['stayed']] == [T.name_of(x)]),
                      '%s %s: %s' % (h, T.NAME[nth], 'the save could not be made: the pieces named are still those of the last good Prepare' if broken
                                     else 'made: the pieces named are this Prepare\'s'), (getattr(e, 'code', e), sl.get('stayed')))
            got3, _, _, said3 = prepare(h, b, [], takeout={who: hexes([y]) + ['0badc0de']})
            check(isinstance(got3, tuple) and y not in owned(got3[0], nth) and any('1 picked piece(s) were not in the wardrobe any more' in z for z in said3),
                  '%s %s: a piece that is there + one that is not: the first goes, Show details names the other' % (h, T.NAME[nth]), (getattr(got3, 'detail', ''), said3))
            ran['wear'] += 1
        got2 = prepare(h, b, ch, takeout={who: hexes([x])})[0]
        check(isinstance(got2, tuple) and x in owned(got2[0], nth), '%s %s: "Wear it now" + take out only that piece: it stays, the wear goes through' % (h, T.NAME[nth]),
              getattr(got2, 'detail', got2))
    # a Characters look + take out together
    if not ran['look']:
        import characters as C
        look = 'vicki' if nth == 0 else 'billy'
        try:
            now = [r['now'] for r in C.read(b)]
        except Exception:
            now = None
        if now and now[nth] == 'own':
            ch = [{'src': 'characters', 'inv': nth, 'idx': 0, 'value': 0, 'newValue': 1, 'now': 'own', 'look': look, 'clothes': True}]
            three = okl[:3]
            got, made, slot, said = prepare(h, b, ch, takeout={who: hexes(three)})
            if check(isinstance(got, tuple), '%s %s: a Characters look (%s) + take out 3 in one Prepare goes through' % (h, T.NAME[nth], look),
                     (getattr(got, 'code', got), getattr(got, 'detail', ''))):
                out, hist = got
                check([r['now'] for r in C.read(out)][nth] == look and not owned(out, nth) & set(three) and owned(out, nth) == have - set(three),
                      '%s %s: the look is on, the 3 are gone, nothing else of the wardrobe' % (h, T.NAME[nth]))
                # the own look's outfit is kept on this PC and comes back with "own look back": what it holds must still be there
                own_kits = my_outfits(b)[nth][0]
                st2 = T.status(out)[nth]
                freed = sorted((st2.get('ok') or set()) & own_kits & have)
                check(not freed, '%s %s: with the look on, no piece of the own outfits (kept for "own look back") is offered for taking out'
                      % (h, T.NAME[nth]), [(('%08x' % z), T.name_of(z)) for z in freed[:6]])
                if freed:
                    gone_out, _ = T.apply(out, {who: hexes(freed[:1])})
                    back = C.apply(gone_out, [{'inv': nth, 'look': 'own', 'clothes': True, 'own': C.own(b, nth)}])[0]
                    miss = set(my_outfits(back)[nth][1]) & set(freed[:1]) - owned(back, nth)
                    check(not miss, '%s %s: ... taken out with the look on, then the own look back: the outfit she has on holds a piece she does not own'
                          % (h, T.NAME[nth]), hexes(miss))
                ran['look'] += 1
check(ran['all'] >= 1 and ran['wear'] >= 1 and ran['look'] >= 1, 'B3: the Prepares ran (All clothing %d, Wear it now %d, looks %d)' % (ran['all'], ran['wear'], ran['look']), ran)

# B3b: a piece the own outfit has on whose row is not marked worn (77 of 1,257 characters, the module's docstring): with a
# Characters look on, it is in no outfit of the save any more, but the own look's copy (kept on this PC) still wears it
print('B3b. a look + a piece only the own outfit wears  (%.0f s)' % (time.time() - T0), flush=True)
import characters as C  # noqa: E402


def own_only(b):
    """(nth, piece) of a piece owned, row not marked worn, worn by the active outfit and in no other slot; else None."""
    ents, secs, *_ = sections(b)
    j = json.loads(secs[M._sec(ents, K.SEC_LOOKS)])[K.CODE]['$0x%08x' % K.SEC_LOOKS][K.K_PER_CHAR]
    invs = inv_json(b)
    for e in j:
        nth = K.PEDS.index(hx(e['$key']))
        a = hx(e[K.K_ACTIVE])
        act = set().union(*[{hx(k[K.K_KIT]) for k in x[K.K_KITS]} for x in e[K.K_SAVED] if hx(x['$key']) == a])
        rest = set().union(*[{hx(k[K.K_KIT]) for k in x[K.K_KITS]} for x in e[K.K_SAVED] if hx(x['$key']) != a])
        rows, _, root = my_wardrobe(invs[nth])
        for r in rows:
            if r[1] in root and r[5] is False and r[2] in act - rest and r[2] in ITEMS.ITEMS and ITEMS.ITEMS[r[2]].get('l') == 4 \
                    and r[2] not in STORY and r[2] not in ARMOUR:
                return nth, r[2]
    return None


hit, t_s = None, time.time()
more_files = sorted(glob.glob(os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec',
                                           'sdimg_SAVEDATASARC*', 'SARC*')), key=os.path.getmtime)
for f in [f for _, f in ALL] + more_files:
    if time.time() - t_s > 90:
        break
    try:
        b = Path(f).read_bytes()
        x = own_only(b)
        if x and [r['now'] for r in C.read(b)][x[0]] == 'own':
            hit = (hashlib.sha1(b).hexdigest()[:10], b, x[0], x[1])
            break
    except Exception:
        continue
if hit is None:
    print('   no save with such a piece found within 90 s: B3b skipped')
else:
    h, b, nth, x = hit
    who, look = T.WHO[nth], ('vicki' if nth == 0 else 'billy')
    check(T.status(b)[nth]['stay'].get(x) == 'worn', '%s %s: %s (%s), worn by the own outfit only, row not marked: it stays as worn' % (h, T.NAME[nth], '%08x' % x, T.name_of(x)))
    ch = [{'src': 'characters', 'inv': nth, 'idx': 0, 'value': 0, 'newValue': 1, 'now': 'own', 'look': look, 'clothes': True}]
    got, made, slot, said = prepare(h, b, ch, takeout={who: hexes([x])})
    if check(isinstance(got, tuple), '%s %s: %s\'s look + take out that piece: the Prepare goes through' % (h, T.NAME[nth], look), getattr(got, 'detail', got)):
        out = got[0]
        check(x in owned(out, nth) and any(z.get('why') in ('worn', 'outfit') for z in slot.get('stayed') or ()),
              '%s %s: the piece the own look wears stays in the wardrobe, and is named (its own look comes back with it)' % (h, T.NAME[nth]),
              (x in owned(out, nth), slot.get('stayed')))
        back = C.apply(out, [{'inv': nth, 'look': 'own', 'clothes': True, 'own': C.own(b, nth)}])[0]
        check(not (my_outfits(back)[nth][1] & {x}) or x in owned(back, nth),
              '%s %s: after "own look back" the character does not wear a piece she no longer owns' % (h, T.NAME[nth]),
              (x in my_outfits(back)[nth][1], x in owned(back, nth)))
        # the next time: the look is on already, and the own one waits on this PC (the Prepare above kept it)
        check(x in T.status(out)[nth]['ok'], '%s %s: (the save alone does not tell: with the look on, no outfit in it has the piece)' % (h, T.NAME[nth]))
        got2, made2, slot2, _ = prepare(h + 'l', out, [], takeout={who: hexes([x])})
        check(isinstance(got2, app.Fail) and got2.code == 'takeout_refused' and T.name_of(x) in got2.detail and T.WHY_SAY['outfit'] in got2.detail and not made2,
              '%s %s: a later Prepare with the look on: the own look\'s piece still stays, and the words say why' % (h, T.NAME[nth]), getattr(got2, 'detail', got2))
        rows = [{'item': '%08x' % x, 'owned': True}]
        check(isinstance(app.wardrobe_more(slot2, nth, rows), dict) and rows[0].get('out') == 'outfit', '%s %s: the page is told so too' % (h, T.NAME[nth]), rows)
        rows = [{'item': '%08x' % x, 'owned': True}]
        check(app.wardrobe_more(dict(slot2, file=app.LIBEDIT_FILE), nth, rows) == {} and 'out' not in rows[0], '%s %s: the library editor offers nothing to take out (it refuses it)' % (h, T.NAME[nth]), rows)
        check(app._own_wear(dict(slot2, file='sdimg_SAVEDATASARC0009'), out) == {} and app._own_wear(dict(slot2, account='ANOTHER'), out) == {} and app._own_wear(slot2, b) == {},
              '%s %s: a copy of another slot or account holds nothing back, and neither does one while the own look is on' % (h, T.NAME[nth]))

# B6: a wardrobe or a file not laid out as expected: refused as layout (TakeOutError), never another error
print('B6. odd layouts  (%.0f s)' % (time.time() - T0), flush=True)
h, b = SUBJECTS[0][0], SUBJECTS[0][1]


def refusal(fn):
    try:
        fn()
    except T.TakeOutError as e:
        return str(e)
    except Exception as e:
        return '%s.%s: %s' % (type(e).__module__, type(e).__name__, e)
    return None


cut = b[:len(b.rstrip(b'\0')) - 3]
got = refusal(lambda: T.apply(cut, {'lucia': ['0a0b0c0d'], 'jason': ['0a0b0c0d']}))
check(got == 'layout', '%s cut short at its end: take out is refused as layout' % h, got)
e = None
try:
    app._takeout_apply(cut, {'jason': ['0a0b0c0d']})
except Exception as x:
    e = x
check(isinstance(e, app.Fail) and e.code == 'takeout_refused', '%s cut short: through the app, takeout_refused with words, not an internal error' % h, repr(e))
ents, secs, gaps, head, tail = sections(b)
i = M._sec(ents, M.SEC_INV)
txt = secs[i]
w = txt.index(K.K_WARD_LIST.encode())


def col(key):
    k = txt.index(('"%s":' % key).encode(), w)
    v = k + len(key) + 3
    z = txt.index(b']}', k) + 2 if txt[v:v + 1] == b'{' else txt.index(b']', k) + 1
    return k, z


(q0, q1), (f0, f1) = col(K.K_QTY), col(K.K_FLAG)
if txt[q1:f0] == b',':
    secs[i] = txt[:q0] + txt[f0:f1] + b',' + txt[q0:q1] + txt[f1:]     # Lucia's quantity and flag columns swapped: valid json
    odd = M._rebuild(head, [list(x) for x in ents], secs, gaps, tail)
    try:
        st = T.status(odd)
    except Exception as x:
        st = '%s.%s: %s' % (type(x).__module__, type(x).__name__, x)
    check(isinstance(st, dict) and st.get(0) == {'problem': 'layout'}, '%s, Lucia\'s clothing columns in another order: status says layout for her' % h, st)
    try:
        mk = T.marks(odd, 0, [])
    except Exception as x:
        mk = '%s.%s: %s' % (type(x).__module__, type(x).__name__, x)
    check(mk is None, '%s, columns in another order: marks offers nothing (None)' % h, mk)
    got = refusal(lambda: T.apply(odd, {'lucia': ['0a0b0c0d']}))
    check(got == 'layout', '%s, columns in another order: take out is refused as layout' % h, got)
    e = None
    try:
        app._takeout_apply(odd, {'lucia': ['0a0b0c0d']})
    except Exception as x:
        e = x
    check(isinstance(e, app.Fail) and e.code == 'takeout_refused', '%s, columns in another order: through the app, takeout_refused, not an internal error' % h, repr(e))

# ---- /api/wardrobe_list through the real handler
print('B4. /api/wardrobe_list  (%.0f s)' % (time.time() - T0), flush=True)
srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
keep_state = dict(app.STATE)
listed = 0
try:
    for h, b, nth, okl, _, _ in SUBJECTS[:3]:
        d = TMP / ('list_' + h)
        d.mkdir(exist_ok=True)
        (d / 'SARC0001').write_bytes(b)
        slot = {'file': 'sdimg_SAVEDATASARC0001', 'dir': str(d), 'inner': 'SARC0001', 'items': [], 'locked': False, 'modified': False, 'changes': []}
        app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(TMP),
                         user={'id': 'ABCD1234', 'name': 'user'}, slots=[slot])
        for n in (0, 1):
            code, r = post('/api/wardrobe_list', {'slot': slot['file'], 'inv': n})
            if not check(code == 200 and 'items' in r, '%s %s: /api/wardrobe_list answers' % (h, T.NAME[n]), (code, str(r)[:200])):
                continue
            plain = app.wardrobe_items(slot, n)
            neon = NO.wardrobe_list(b, n)
            items = r['items']
            check([{k: v for k, v in x.items() if k != 'out'} for x in items] == plain
                  and [{k: v for k, v in x.items() if k not in ('out', 'trial')} for x in items] == [{k: v for k, v in x.items() if k != 'trial'} for x in neon[:len(items)]],
                  '%s %s: items are the rows of neon_outfits.wardrobe_list (only the mark out is new)' % (h, T.NAME[n]))
            st = T.status(b)[n]
            if 'ok' not in st:
                check('more' not in r and not any('out' in x for x in items), '%s %s: a wardrobe that cannot be read: nothing marked, no more' % (h, T.NAME[n]))
                continue
            why = {**st['stay'], **dict.fromkeys(st['ok'], 'ok')}
            mine = owned(b, n)
            more = r.get('more')
            marks_ok = all(('out' in x) == bool(x.get('owned')) for x in items) and all(x['out'] == why.get(int(x['item'], 16), 'other') for x in items if x.get('owned'))
            check(isinstance(more, list) and marks_ok, '%s %s: every owned piece of items has its mark out (ok, or why it stays), no other piece has one' % (h, T.NAME[n]))
            listed_items = {int(x['item'], 16) for x in items}
            more_items = [int(x['item'], 16) for x in more or ()]
            check(set(more_items) == (set(why) - listed_items) and len(more_items) == len(set(more_items)),
                  '%s %s: more holds every other owned piece the status knows, each once (%d)' % (h, T.NAME[n], len(more_items)),
                  hexes(set(why) - listed_items ^ set(more_items))[:6])
            check(all(x.get('owned') and x.get('more') and x['out'] == why[int(x['item'], 16)] and x['worn'] == (x['out'] == 'worn') for x in more or ()),
                  '%s %s: the rows of more are owned, marked and worn as the status says' % (h, T.NAME[n]))
            ids = [x['i'] for x in items] + [x['i'] for x in more or ()]
            check(len(ids) == len(set(ids)), '%s %s: no i twice in items and more' % (h, T.NAME[n]))
            page = {int(x['item'], 16) for x in items if x.get('out') == 'ok'} | {int(x['item'], 16) for x in more or () if x['out'] == 'ok'}
            check(page == set(st['ok']), '%s %s: every piece that can be taken out is on the page (%d)' % (h, T.NAME[n], len(st['ok'])),
                  (len(page), len(st['ok'])))
            check(set(why) <= mine, '%s %s: the status speaks of owned pieces only' % (h, T.NAME[n]), hexes(set(why) - mine)[:5])
            listed += 1
finally:
    srv.shutdown()
    app.STATE.clear()
    app.STATE.update(keep_state)
check(listed >= 2, 'B4: /api/wardrobe_list was checked on %d characters' % listed)

# ---- a broken writer: Save Garage's remover replaced in memory
print('B5. a broken writer  (%.0f s)' % (time.time() - T0), flush=True)
real = ITEMS.remove_garments


def qty_changed(t2, nth, row):
    """t2 with the quantity of row `row` of character nth's clothing table one higher (the text of every other value kept)."""
    pos = -1
    for _ in range(nth + 1):
        pos = t2.index(K.K_WARD_LIST.encode(), pos + 1)
    q = t2.index(('"%s":{"$content":"int64_array","$data":[' % K.K_QTY).encode(), pos) + len(('"%s":{"$content":"int64_array","$data":[' % K.K_QTY).encode())
    end = t2.index(b']', q)
    toks = t2[q:end].split(b',')
    toks[row] = b'%d' % (int(toks[row]) + 1)
    return t2[:q] + b','.join(toks) + t2[end:]


broken = 0
for h, b, nth, okl, _, _ in SUBJECTS[:2]:
    if len(okl) < 3:
        continue
    who = T.WHO[nth]
    pk, nb = okl[:2], okl[2]
    rows0 = my_wardrobe(inv_json(b)[nth])[0]
    keep_row = next(k for k, r in enumerate(rows0) if r[2] not in pk)
    keep_row -= sum(1 for k, r in enumerate(rows0[:keep_row]) if r[2] in pk)        # its place after the two rows went
    cases = {
        'also drops a neighbour\'s row': lambda t, want: (real(t, {w: set(hs) | {nb} for w, hs in want.items()})[0], {w: sorted(hs) for w, hs in want.items()}),
        'leaves a picked row': lambda t, want: (real(t, {w: set(sorted(hs)[1:]) for w, hs in want.items()})[0], {w: sorted(hs) for w, hs in want.items()}),
        'changes another row\'s quantity': lambda t, want: (lambda r: (qty_changed(r[0], nth, keep_row), r[1]))(real(t, want)),
    }
    for label, fake in cases.items():
        ITEMS.remove_garments = fake
        try:
            c = code_of(lambda: T.apply(b, {who: hexes(pk)}))
            got, made, slot, said = prepare(h, b, [], takeout={who: hexes(pk)})
        finally:
            ITEMS.remove_garments = real
        check(c == 'verify_failed' and isinstance(got, app.Fail) and got.code == 'takeout_refused' and app.TAKE_SAY['verify_failed'] in got.detail and not made,
              '%s %s: a writer that %s: verify_failed, the Prepare is refused, nothing is written' % (h, T.NAME[nth], label), (c, getattr(got, 'detail', got), len(made)))
    broken += 1
check(broken >= 1, 'B5: the broken writer was tried on %d saves' % broken)

shutil.rmtree(TMP, ignore_errors=True)
print('%d passed, %d failed (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
