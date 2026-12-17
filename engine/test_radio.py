"""1.2.7 Radio (Trial): engine/radio_unlock.py and its hooks in app.py, tested by another hand.

Part A needs no save, PS5 or network (it runs on GitHub): bad requests, nothing picked, the library editor refuses 'radio',
/api/radio for a slot that is not there (through the real HTTP handler on 127.0.0.1), the 22 stations, words for every refusal.
Part B runs only where the editor's own downloads are in this home folder (the maintainer's PC). It reads the radio section,
the finds and the save's clock itself (json) and checks, on saves with the station off, on, with some flyers, with locked
songs: read() says what the save holds; each part alone and all together change only sections 1ed95b5e, e4fcc5fa and
0635cbd9; in e4fcc5fa only the time and flag of exactly the asked keys (a find the player has keeps its time); in 1ed95b5e
only the station row and the music rows, never VCRR's talk episodes, in whichever list one stands; "Unique Playlists" 0/50/100 and the overall figure in step when it was;
a second run changes nothing; the file ends as the game ends one; money.scan and Save Doctor read it (no new finding); a whole
Prepare with the radio, the Completion picks, trophies and All clothing; a broken writer ends in an error, nothing written;
and a real pair (the save before and after the player found the poster) against what our edit writes.
Saves are read only, changed in memory; a temp folder is the app's data folder. No path is printed (a short hash instead).
No console, no network but 127.0.0.1.
Run: python -I -B -X utf8 engine/test_radio.py"""
import glob
import hashlib
import json
import os
import random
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
import radio_unlock as RU  # noqa: E402
import save_doctor as SD  # noqa: E402
from sgx import checklist as CL, featurelib as FLB, radio as R  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
M32 = 0xffffffff
SECS3 = {R.SEC, M.SEC_COLL, M.SEC_STAT}


def check(ok, what, detail=''):
    (PASS if ok else FAIL).append(what)
    print(('PASS ' if ok else 'FAIL ') + what + ('' if ok else ' -- ' + str(detail)[:600]), flush=True)
    return bool(ok)


def code_of(fn):
    try:
        fn()
    except RU.RadioError as e:
        return str(e)
    return None


def fail_of(fn):
    try:
        fn()
    except app.Fail as e:
        return e
    return None


TMP = Path(tempfile.mkdtemp(prefix='radio_test_'))
app.DATA = TMP / 'data'
app.DATA.mkdir()

# ---------------------------------------------------------------- A: no save
print('A. no save  (%.0f s)' % (time.time() - T0), flush=True)
JUNK = b'not a save at all'
BAD = [None, [], 'vault', True, {'vault': 1}, {'vault': 'true'}, {'vault': False}, {'vault': None}, {'Vault': True}, {'radio': True},
       {'vault': True, 'stations': True}, {'songs': [True]}, {0: True}, {'sniper': 1.0}, {'vault': True, 'sniper': False}]
got = {repr(w): code_of(lambda: RU.apply(JUNK, w)) for w in BAD}
check(set(got.values()) == {'bad_request'}, 'A1: %d broken requests are refused as bad_request, before the save is read' % len(BAD),
      {k: v for k, v in got.items() if v != 'bad_request'})
e = fail_of(lambda: app._radio_apply(JUNK, {'vault': 'yes'}))
check(e is not None and e.code == 'radio_refused' and e.detail == 'Radio: %s.' % app.RADIO_SAY['bad_request'], 'A1: through the app: radio_refused with words', e and (e.code, e.detail))
check(RU.apply(JUNK, {}) == (JUNK, []) and app._radio_apply(JUNK, None) == (JUNK, 0) and app._radio_apply(JUNK, {}) == (JUNK, 0),
      'A2: nothing picked: the same bytes, nothing read')
try:
    r = RU.read(JUNK)
except Exception as e:                       # Save Garage's reader raises its own SaveError, which the module does not catch
    r = '%s.%s: %s' % (type(e).__module__, type(e).__name__, e)
check(isinstance(r, dict) and all(r[p]['problem'] == 'layout' and not r[p]['can'] and not r[p]['on'] for p in RU.PARTS) and r['story'] is None and not r['early'],
      'A2: a file that is no save: read() says every part has a problem, nothing can be switched on', r)


def refusal(fn):
    try:
        fn()
    except RU.RadioError as e:
        return str(e)
    except Exception as e:
        return '%s.%s: %s' % (type(e).__module__, type(e).__name__, e)
    return None


got = [refusal(lambda: RU.apply(JUNK, {'vault': True})), refusal(lambda: RU.apply(JUNK, {'songs': True}))]
check(got == ['layout', 'layout'], 'A2: ... and an edit of it is refused as layout (RadioError)', got)
e = None
try:
    app._radio_apply(JUNK, {'sniper': True})
except app.Fail as x:
    e = x
except Exception as x:
    e = x
check(isinstance(e, app.Fail) and e.code == 'radio_refused', 'A2: ... through the app: radio_refused with words, not an internal error', repr(e))
e = fail_of(lambda: app.job_patch(app.LIBEDIT_FILE, [], radio={'songs': True}))
check(e is not None and e.code == 'bad_request', 'A3: job_patch of the library editor\'s save with radio: bad_request, not dropped', e and e.code)
e = fail_of(lambda: app.radio_read('sdimg_SAVEDATASARC0099'))
check(e is not None and e.code == 'bad_slot', 'A4: radio_read of a slot that is not there: bad_slot', e and e.code)

keep_state = dict(app.STATE)
app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(TMP),
                 user={'id': 'ABCD1234', 'name': 'user'}, slots=[])
srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path, body):
    rq = urllib.request.Request('http://127.0.0.1:%d%s' % (PORT, path), data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with OPENER.open(rq, timeout=120) as f:
            return f.status, json.loads(f.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'{}')


try:
    for body in ({'slot': 'sdimg_SAVEDATASARC0099'}, {}, {'slot': None}, {'slot': app.LIBEDIT_FILE}):
        code, r = post('/api/radio', body)
        check(code != 200 and r.get('error') == 'bad_slot', 'A4: /api/radio with %r: bad_slot' % (body,), (code, r))
    calls = []
    keep_jp = app.job_patch
    app.job_patch = lambda *a, **k: calls.append((a, k))
    try:
        code, r = post('/api/patch', {'slot': app.LIBEDIT_FILE, 'changes': [], 'radio': {'vault': True}})
        check(code != 200 and r.get('error') == 'bad_request' and not calls, 'A3: the library editor\'s /api/patch with radio: bad_request, no job', (code, r))
        code, r = post('/api/patch', {'slot': 'sdimg_SAVEDATASARC0001', 'changes': [], 'radio': {'sniper': True}})
        for _ in range(400):
            if app.JOB['status'] != 'running':
                break
            time.sleep(0.05)
        check(code == 200 and calls == [(('sdimg_SAVEDATASARC0001', [], None, None, None, None, None, None, None), {'radio': {'sniper': True}})],
              'A3: /api/patch hands radio on to job_patch', (code, r, calls))
    finally:
        app.job_patch = keep_jp
finally:
    srv.shutdown()

check(len(RU.ALWAYS) == 22 and len({n.lower() for n in RU.ALWAYS}) == 22 and RU.VAULT not in RU.ALWAYS and RU.SNIPER not in RU.ALWAYS,
      'A5: the 22 stations every player has, each once, without the two locked sources', len(RU.ALWAYS))
DOC = RU.__doc__ or ''
check(all(c in DOC for c in ('bad_request', 'layout', 'verify_failed')) and set(app.RADIO_SAY) == {'bad_request', 'layout', 'verify_failed'}
      and set(app.RADIO_LOG) == set(RU.PARTS), 'A6: every refusal the module names has words in RADIO_SAY; every part has its line in RADIO_LOG')
real_apply = RU.apply
try:
    for c in ('bad_request', 'layout', 'verify_failed'):
        def boom(b, want, c=c):
            raise RU.RadioError(c)
        RU.apply = boom
        e = fail_of(lambda: app._radio_apply(JUNK, {'vault': True}))
        check(e is not None and e.code == 'radio_refused' and e.detail == 'Radio: %s.' % app.RADIO_SAY[c], 'A6: %s: radio_refused, "Radio: %s."' % (c, app.RADIO_SAY[c]),
              e and e.detail)
    said = []
    keep_log = app.log
    app.log = said.append
    RU.apply = lambda b, want: (b'NEW', [{'what': 'vault', 'station': True, 'poster': 3}, {'what': 'sniper', 'flyers': 4, 'had': 0}, {'what': 'songs', 'songs': 2, 'rows': 3}])
    r = app._radio_apply(JUNK, {'vault': True, 'sniper': True, 'songs': True})
    app.log = keep_log
    check(r == (b'NEW', 3) and len(said) == 3 and all('Radio (Trial' in s for s in said) and '(2)' in said[2], 'A6: _radio_apply: the new bytes, one line in Show details per part', (r, said))
finally:
    RU.apply = real_apply
app.STATE.clear()
app.STATE.update(keep_state)


# ---------------------------------------------------------------- B: real saves
def hx(v):
    if isinstance(v, dict):
        v = v.get('$data')
    return int(v, 16) & M32 if isinstance(v, str) else v & M32


def secmap(b):
    e, s, *_ = M._load(b)
    return {x[0]: y for x, y in zip(e, s)}


def j_of(b, sec):
    return json.loads(secmap(b)[sec])


def my_radio(b):
    j = j_of(b, R.SEC)['$0x24d043f2']['$0x%08x' % R.SEC]['$0x45a134ec']
    st = [hx(x[R.K_STATION]) for x in j[R.K_STATIONS]]
    rows = [(hx(x[R.K_STATION]), hx(x[R.K_TRACK]), x[R.K_ON]) for x in j[R.K_TRACKS]]
    return st, rows


def my_finds(b):
    t = j_of(b, M.SEC_COLL)[M.CODE]['$0x%08x' % M.SEC_COLL][M.K_UNIQUE]
    keys = [k & M32 for k in M._data(t[M.K_CKEYS])]
    return keys, {k: (tm, f) for k, tm, f in zip(keys, M._data(t[M.K_CTIME]), M._data(t[M.K_CFLAGS]))}


def my_clock(b):
    j = j_of(b, M.SEC_SPAWN)
    for k in M.SPAWN_TIME:
        j = j[k]
    return j


def leaves(j, p=()):
    if isinstance(j, dict):
        for k, v in j.items():
            yield from leaves(v, p + (k,))
    elif isinstance(j, list):
        yield p + ('#len',), len(j)
        for i, v in enumerate(j):
            yield from leaves(v, p + (i,))
    else:
        yield p, j


def changed(a, z):
    la, lz = dict(leaves(a)), dict(leaves(z))
    return {p for p in set(la) | set(lz) if la.get(p, '<none>') != lz.get(p, '<none>') or type(la.get(p)) is not type(lz.get(p))}


def stats(b):
    st = FLB.Stats(FLB.Save(b).text(M.SEC_STAT))
    return st.value('totalprogressmade', RU.LINE), st.value('totalprogressmade', 0), CL.overall(st)


def tail_ok(b):
    z = len(b) - len(b.rstrip(b'\0'))
    return 2 <= z <= 17 and len(b) % 16 == 0 and b[:len(b) - z].endswith(M.TAIL)


def findings(b):
    d = SD.scan(b, None)
    return set(str(x.get('id') or x.get('key')) for x in d['problems']) if d.get('ok') else None


def save_list():
    fs = sorted(glob.glob(os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec',
                                       'sdimg_SAVEDATASARC*', 'SARC*')), key=os.path.getmtime)
    seen, out = set(), []
    for f in fs:
        if '.secrets' in Path(f).parts:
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


def talk_of(rows):
    """The tracks that are VCRR's talk episodes: some of them stand in a second list too (d1394acd)."""
    return {t for s, t, _ in rows if s == R.VCRR}


def mine(b):
    """What the save holds, read here: station on, posters found, flyers found, locked music (distinct tracks), all tracks;
    'at': for each of the 22 stations its locked songs, 'none': the locked songs in none of the 22."""
    st, rows = my_radio(b)
    _, f = my_finds(b)
    talk = talk_of(rows)
    music = [r for r in rows if r[1] not in talk]
    shut = {t for _, t, on in music if not on}
    at = {n: {t for s, t, on in music if not on and (R.STATIONS.get(s) or '').lower() == n.lower()} for n in RU.ALWAYS}
    return {'station': st == [R.VAULT], 'poster': sum(1 for k in RU.POSTER if f.get(k, (0, 0))[1]),
            'flyers': sum(1 for k in RU.FLYERS if f.get(k, (0, 0))[1]), 'locked': len(shut),
            'total': len({t for _, t, _ in music}), 'shape': len(st) == 1, 'listed': all(k in f for k in RU.POSTER + RU.FLYERS),
            'at': [(n, len(x)) for n, x in at.items()], 'none': len(shut - set().union(*at.values())), 'talk': len(talk)}


ALL = save_list()
if not ALL:
    print('B: no real saves in this home folder (part B is for the maintainer\'s PC): skipped')
    print('%d passed, %d failed (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
    shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(1 if FAIL else 0)

print('B. real saves: %d distinct  (%.0f s)' % (len(ALL), time.time() - T0), flush=True)
KINDS = {'off': lambda m: not m['station'] and not m['poster'] and not m['flyers'] and m['locked'],
         'on': lambda m: m['station'] and m['poster'] == 3,
         'some flyers': lambda m: 0 < m['flyers'] < 4,
         'all on': lambda m: m['station'] and m['poster'] == 3 and m['flyers'] == 4 and not m['locked'],
         'locked songs': lambda m: m['locked'] > 1,
         'a song in no station': lambda m: m['none'] > 0,
         'poster without station': lambda m: not m['station'] and m['poster'] == 3}
found, read_bad, split_bad = {}, [], []
for h, f in ALL[::max(1, len(ALL) // 60)] + ALL[-3:]:
    b = Path(f).read_bytes()
    m = mine(b)
    r = RU.read(b)
    if [(x['name'], x['locked']) for x in r['stations']] != m['at'] or r['songs']['elsewhere'] != m['none'] or any(set(x) != {'name', 'locked'} for x in r['stations']):
        split_bad.append((h, r['songs'], [x for x in r['stations'] if x['locked']], m['at'], m['none']))
    want = {'vault': (m['station'] and m['poster'] == 3, m['station'], m['poster'] == 3), 'sniper': (m['flyers'] == 4, m['flyers']),
            'songs': (m['locked'], m['total'], not m['locked'])}
    got = {'vault': (r['vault']['on'], r['vault']['station'], r['vault']['poster']), 'sniper': (r['sniper']['on'], r['sniper']['found']),
           'songs': (r['songs']['locked'], r['songs']['total'], r['songs']['on'])}
    cans = (r['vault']['can'] == (not got['vault'][0]), r['sniper']['can'] == (m['flyers'] < 4), r['songs']['can'] == (m['locked'] > 0))
    if got != want or not all(cans) or any(r[p]['problem'] for p in RU.PARTS) != (not m['shape'] or not m['listed']):
        read_bad.append((h, got, want, cans))
    for k, fn in KINDS.items():
        if k not in found and fn(m) and m['shape'] and m['listed']:
            found[k] = (h, b)
check(not read_bad, 'B1: read() says what each save holds (station, poster, flyers, locked songs; own reading), on a sample of the saves', read_bad[:3])
print('   kinds found: %s' % ', '.join('%s %s' % (k, v[0]) for k, v in found.items()), flush=True)
check(all(k in found for k in ('off', 'on', 'locked songs')), 'B1: saves with the station off, on and with locked songs are here', sorted(found))
check('a song in no station' in found and not split_bad, 'B1: every locked song is told where it stands: at its stations of the 22, or under "elsewhere" when '
      'only a list without a station\'s name has it', split_bad[:2])


def expect_ok(h, b, want, out, log):
    """Every check of one edit; returns True when all passed."""
    ok = True
    s0, s1 = secmap(b), secmap(out)
    e0, _, g0, h0, _ = M._load(b)
    e1, _, g1, h1, _ = M._load(out)
    ch = {k for k in s0 if s0[k] != s1.get(k)}
    lbl = '%s %s' % (h, '+'.join(sorted(want)))
    ok &= check(ch <= SECS3 and [x[0] for x in e0] == [x[0] for x in e1] and g0 == g1 and h0[:16] == h1[:16],
                '%s: only sections 1ed95b5e, e4fcc5fa and 0635cbd9 change' % lbl, sorted('%08x' % k for k in ch - SECS3))
    m0 = mine(b)
    # e4fcc5fa: only time and flag of exactly the asked keys
    keys0, f0 = my_finds(b)
    keys1, f1 = my_finds(out)
    ask = (set(RU.POSTER) if want.get('vault') else set()) | (set(RU.FLYERS) if want.get('sniper') else set())
    new = {k for k in ask if not f0[k][1]}
    clock = my_clock(b)
    j0, j1 = j_of(b, M.SEC_COLL), j_of(out, M.SEC_COLL)
    base = (M.CODE, '$0x%08x' % M.SEC_COLL, M.K_UNIQUE)
    exp = {base + (col, '$data', keys0.index(k)) for k in new for col in (M.K_CTIME, M.K_CFLAGS)}
    got = changed(j0, j1)
    ok &= check(keys0 == keys1 and got <= exp and all(f1[k] == (clock, RU.FOUND) for k in new) and all(f1[k] == f0[k] for k in keys0 if k not in new),
                '%s: in e4fcc5fa only the time and flag of the %d asked keys not found yet (time = the save\'s clock, flag 5); every other find keeps its time'
                % (lbl, len(new)), (sorted(got - exp)[:4], [(hex(k), f0[k], f1[k]) for k in new if f1[k] != (clock, RU.FOUND)]))
    # 1ed95b5e: the station row and the music rows only, never VCRR's
    st0, r0 = my_radio(b)
    st1, r1 = my_radio(out)
    want_st = [R.VAULT] if want.get('vault') else st0
    talk = talk_of(r0)
    want_rows = [(s, t, on or (bool(want.get('songs')) and t not in talk)) for s, t, on in r0]
    ok &= check(st1 == want_st and r1 == want_rows and [x for x in r1 if x[1] in talk] == [x for x in r0 if x[1] in talk],
                '%s: in 1ed95b5e the station row and the locked music rows as asked, the talk episodes as they were in every list' % lbl,
                (st1, sum(1 for a, z in zip(r0, r1) if a != z)))
    twice = [t for t in {t for _, t, _ in r1} if len({on for _, x, on in r1 if x == t}) > 1]
    ok &= check(not twice, '%s: no track is open in one list and locked in another one (no save of the game has that)' % lbl, ['%08x' % t for t in twice][:4])
    jr0, jr1 = j_of(b, R.SEC), j_of(out, R.SEC)
    inner = ('$0x24d043f2', '$0x%08x' % R.SEC, '$0x45a134ec')
    other = {p for p in changed(jr0, jr1) if not (p[:4] == inner + (R.K_STATIONS,) or (p[:4] == inner + (R.K_TRACKS,) and len(p) > 5 and p[5] == R.K_ON))}
    ok &= check(not other, '%s: nothing else of 1ed95b5e changes' % lbl, sorted(other)[:3])
    # the 100% list
    (l0, w0, o0), (l1, w1, o1) = stats(b), stats(out)
    m1 = mine(out)
    if isinstance(l0, float):
        should = max(l0, 50.0 * ((m1['poster'] == 3) + (m1['flyers'] == 4)))
        ok &= check(l1 == should and (l1 in (0.0, 50.0, 100.0) or l1 == l0), '%s: Unique Playlists %s -> %s (posters %d, flyers %d)' % (lbl, l0, l1, m1['poster'], m1['flyers']), should)
        if o0 == w0:
            ok &= check(o1 == w1, '%s: the overall figure was in step with its lines, and still is (%s -> %s)' % (lbl, w0, w1), (o1, w1))
        stat_ch = changed(j_of(b, M.SEC_STAT), j_of(out, M.SEC_STAT))
        ok &= check(len(stat_ch) <= 2 and (l1 != l0 or not stat_ch), '%s: in 0635cbd9 only the line and the overall figure, and only when the line rises' % lbl, sorted(stat_ch)[:4])
    ok &= check(tail_ok(out), '%s: the file ends with 2 to 17 zero bytes, a multiple of 16' % lbl)
    r = RU.read(out)
    ok &= check(all(r[p]['on'] and not r[p]['can'] for p in want) and all(r[p]['on'] for p in RU.PARTS if RU.read(b)[p]['on']),
                '%s: read() of the result: every asked part is on, nothing that was on is off' % lbl, {p: r[p] for p in RU.PARTS})
    again = RU.apply(out, want)
    ok &= check(again == (out, []), '%s: a second run changes nothing' % lbl, again[1])
    whats = [x['what'] for x in log]
    ok &= check(set(whats) == {p for p in want if not RU.read(b)[p]['on']} and len(whats) == len(set(whats)),
                '%s: the log names each part that changed, once' % lbl, whats)
    return ok


# a save cut short at its end (the editor's own loader refuses it: money._load, layout_changed): read and edit must say so
h_c, b_c = found.get('off') or next(iter(found.values()))
cut = b_c[:len(b_c.rstrip(b'\0')) - 3]
try:
    M._load(cut)
    eng = 'loads'
except M.SaveError as x:
    eng = str(x)
rc = RU.read(cut)
check(eng == 'layout_changed' and all(rc[p]['problem'] for p in RU.PARTS) and not any(rc[p]['can'] for p in RU.PARTS),
      '%s cut short: the editor refuses it (%s), and read() offers nothing either' % (h_c, eng), {p: (rc[p]['can'], rc[p]['problem']) for p in RU.PARTS})
got = refusal(lambda: RU.apply(cut, {'vault': True}))
check(got == 'layout', '%s cut short: the edit is refused as layout (RadioError), nothing written' % h_c, got)

print('B2. each part alone and all together  (%.0f s)' % (time.time() - T0), flush=True)
done = 0
order = [k for k in ('off', 'locked songs', 'some flyers', 'poster without station', 'on', 'all on') if k in found]
tried = set()
for k in order:
    h, b = found[k]
    if h in tried:
        continue
    tried.add(h)
    m = mine(b)
    f0 = findings(b)
    print('   %s (%s): %s' % (h, k, m), flush=True)
    for want in ({'vault': True}, {'sniper': True}, {'songs': True}, {'vault': True, 'sniper': True, 'songs': True}):
        if k == 'all on' and len(want) == 1:
            continue
        try:
            out, log = RU.apply(b, want)
        except RU.RadioError as e:
            check(False, '%s %s: the edit goes through' % (h, '+'.join(want)), str(e))
            continue
        if not any(RU.read(b)[p]['can'] for p in want):
            check(out == b and log == [], '%s %s: nothing to switch on: the same bytes' % (h, '+'.join(want)))
            continue
        expect_ok(h, b, want, out, log)
        if len(want) == 3:
            try:
                M.scan(out)
                sc = True
            except Exception as e:
                sc = repr(e)
            check(sc is True, '%s all: money.scan reads the result' % h, sc)
            f1 = findings(out)
            check(f1 is not None and f0 is not None and f1 <= f0, '%s all: Save Doctor reads it and finds nothing new' % h, f1 and sorted(f1 - (f0 or set())))
    done += 1
check(done >= 3, 'B2: the edits were tried on %d kinds of save' % done)

# ---- a whole Prepare: radio + Completion picks + trophies + All clothing
print('B3. a whole Prepare  (%.0f s)' % (time.time() - T0), flush=True)
import completion as CP  # noqa: E402
import trophies as TR  # noqa: E402
from sgx import activities2, reapply  # noqa: E402
ACTS = ['races', 'racechallenges', 'shootingranges', 'videogames', 'pool', 'minigolf', 'drones']


def completion_pick(b):
    rows = {x['key']: x for x in activities2.read(b)['lines']}
    level = {k: 'full' if rows[k].get('confidence') in ('verified', 'tested', 'experimental') or reapply._can_raise(rows[k]) else 'counter' for k in ACTS}
    return {'challenges': {'categories': 'all'}, 'stunts': {'groups': ['jumps', 'base', 'bridges']}, 'cheats': {'cheats': 'all'},
            'collectibles': {'categories': ['magazines', 'cards', 'watches'], 'card_items': 'skip', 'watch_items': 'skip'},
            'activities2': {'lines': list(ACTS), 'level': level, 'unverified_ok': any(
                level[k] == 'full' and rows[k].get('confidence') not in ('verified', 'tested') for k in ACTS)}}


def prepare(h, b, changes, **parts):
    made, said = [], []
    d = TMP / ('slot_' + h)
    d.mkdir(exist_ok=True)
    (d / 'SARC0001').write_bytes(b)
    slot = {'file': 'sdimg_SAVEDATASARC0001', 'dir': str(d), 'inner': 'SARC0001', 'items': [], 'accountId': '0', 'account': 'TESTACCOUNT'}
    keep = app._import_slot, app._find_slot, app._check_size, app.log
    app._import_slot = lambda s, data, ch, *a, **k: made.append((data, ch))
    app._find_slot = lambda n: slot if n == slot['file'] else None
    app._check_size = lambda s, d: None
    app.log = lambda m: said.append(str(m))
    M._RNG = random.Random(7)                       # the new rows' guids are random: the same ones in each Prepare here
    try:
        app._patch_one(slot, changes, **parts)
    except app.Fail as e:
        return e, made, said
    finally:
        app._import_slot, app._find_slot, app._check_size, app.log = keep
    return (made[0] if len(made) == 1 else None), made, said


ALL3 = {'vault': True, 'sniper': True, 'songs': True}
big = found.get('off') or found.get('locked songs')
if big:
    h, b = big
    ids = [r['id'] for r in TR.read(b)['trophies'] if r.get('settable') and not r.get('blocked') and r.get('state') not in ('done', 'unknown')]
    ward = [{'src': 'wardrobe', 'inv': x['inv'], 'idx': 0, 'value': x['value'], 'newValue': x['max']}
            for x in M.scan(b)['items'] if x.get('kind') == 'wardrobe' and x['value'] < x['max']]
    pick = completion_pick(b)
    got, made, said = prepare(h, b, ward, completion=pick, trophies=ids, radio=ALL3)
    if check(isinstance(got, tuple), '%s: one Prepare with the radio, the Completion picks, %d trophies and All clothing (%d rows) goes through'
             % (h, len(ids), len(ward)), (getattr(got, 'code', got), getattr(got, 'detail', ''))):
        out, hist = got
        kinds = [x['kind'] for x in hist]
        r = RU.read(out)
        check(all(r[p]['on'] for p in RU.PARTS) and [x for x in hist if x['kind'] == 'radio'] == [{'kind': 'radio', 'from': 0, 'to': 3}]
              and kinds.index('radio') < kinds.index('trophies') if 'trophies' in kinds else True,
              '%s: every radio part is on in the result, the History names the radio once (3 parts), before the trophies' % h, (kinds, {p: r[p]['on'] for p in RU.PARTS}))
        check(sum('Radio (Trial' in s for s in said) == 3, '%s: Show details has a line per radio part' % h, [s for s in said if 'Radio' in s])
        alone = prepare(h, b, ward, completion=pick, trophies=ids)[0]
        if isinstance(alone, tuple):
            sa, so = secmap(alone[0]), secmap(out)
            other = sorted('%08x' % k for k in sa if sa[k] != so.get(k) and k not in SECS3)
            check(not other, '%s: with and without the radio the Prepare differs only in the three radio sections' % h, other)
            ka, fa = my_finds(alone[0])
            ko, fo = my_finds(out)
            check(ka == ko and all(fa[k] == fo[k] for k in ka if k not in RU.POSTER + RU.FLYERS), '%s: ... and in e4fcc5fa only in the radio\'s keys' % h)
            la, lo = stats(alone[0]), stats(out)
            check(lo[0] == 100.0 and (la[1] != la[2] or lo[1] == lo[2]), '%s: Unique Playlists 100, the overall figure in step when the Prepare without the radio was' % h, (la, lo))
        try:
            TR.read(out)
            CP.read(out)
            M.scan(out)
            rd = True
        except Exception as e:
            rd = repr(e)
        check(rd is True and tail_ok(out), '%s: every reader reads the result, the file ends as the game ends one' % h, rd)
        fb, fo2 = findings(b), findings(out)
        check(fo2 is not None and fb is not None and fo2 <= fb, '%s: Save Doctor finds nothing new' % h, fo2 and sorted(fo2 - (fb or set())))

# ---- a broken writer
print('B4. a broken writer  (%.0f s)' % (time.time() - T0), flush=True)
target = found.get('off')
if target:
    h, b = target
    real_splice, real_mark, real_open, real_r_apply = M._splice, RU._mark, RU._open, R.apply
    keys0, f0 = my_finds(b)
    spare = next(k for k in keys0 if not f0[k][1] and k not in RU.POSTER + RU.FLYERS)     # a find nobody asked for

    def splice_more(txt, edits):
        edits = list(edits)
        if len(edits) == 2:                         # _mark's two columns: time and flag; the flag column gets one more 5
            a, z, new = edits[1]
            toks = new.split(b',')
            toks[keys0.index(spare)] = b'5'
            edits[1] = (a, z, b','.join(toks))
        return real_splice(txt, edits)

    def mark_more(txt, keys, now):
        return real_mark(txt, list(keys) + [spare], now)

    def station_twice(b_, choice):
        out, log = real_r_apply(b_, choice)
        s = FLB.Save(out)
        t = s.text(R.SEC)
        s.set_text(R.SEC, t.replace(R.VAULT_ON, R.VAULT_ON[:-1] + b',' + R.VAULT_ON[1:]))
        return s.build(), log

    def songs_shut(b_):
        return b_, 2                                # says it opened two rows, and opened none

    def episode_too(b_):
        out, n = real_open(b_)                      # opens one of VCRR's talk episodes as well
        s = FLB.Save(out)
        t = s.text(R.SEC)
        x, y = next(r[3] for r in R._rows(t)[1] if r[0] == R.VCRR and not r[2])
        s.set_text(R.SEC, t[:x] + b'true' + t[y:])
        return s.build(), n + 1

    cases = (('money._splice writes one key too many', 'splice', splice_more, {'sniper': True}),
             ('_mark writes one key too many', 'mark', mark_more, {'vault': True}),
             ('the station row is written twice', 'radio', station_twice, {'vault': True}),
             ('the songs are left shut', 'open', songs_shut, {'songs': True}),
             ('a talk episode is opened too', 'open', episode_too, {'songs': True}))
    for label, where, fake, want in cases:
        if where == 'splice':
            M._splice = fake
        elif where == 'mark':
            RU._mark = fake
        elif where == 'open':
            RU._open = fake
        else:
            R.apply = fake
        try:
            c = code_of(lambda: RU.apply(b, want))
            e = fail_of(lambda: app._radio_apply(b, want))
        finally:
            M._splice, RU._mark, RU._open, R.apply = real_splice, real_mark, real_open, real_r_apply
        check(c in ('verify_failed', 'layout') and e is not None and e.code == 'radio_refused',
              '%s: a writer where %s: refused (%s), nothing written' % (h, label, c), (c, e and e.detail))
    # through a whole Prepare once: nothing is written
    RU._open = songs_shut
    try:
        got, made, said = prepare(h, b, [], radio={'songs': True})
    finally:
        RU._open = real_open
    check(isinstance(got, app.Fail) and got.code == 'radio_refused' and not made, '%s: ... through a Prepare: radio_refused, nothing is written' % h, getattr(got, 'detail', got))

# ---- a real pair: the save before and after the player found the poster, against our edit
print('B5. a real pair  (%.0f s)' % (time.time() - T0), flush=True)
S = []
t_pair = time.time()
for h, f in ALL:
    if time.time() - t_pair > 90:                   # the search stops after 90 s (the whole list takes about a minute here)
        break
    try:
        b = Path(f).read_bytes()
        keys, fd = my_finds(b)
        S.append((my_clock(b), h, f, {k: v for k, v in fd.items() if v[1]}))
    except Exception:
        continue
pairs = []
for name, keys in (('vault', RU.POSTER), ('sniper', RU.FLYERS)):
    for t2, h2, f2, d2 in sorted(S):
        if not all(k in d2 for k in keys):
            continue
        when = max(d2[k][0] for k in keys)
        if sum(1 for v in d2.values() if v[0] == when) > len(keys) + 2:
            continue                                 # many finds of the same second: an edit, not play
        before = [x for x in S if x[0] < when and len(x[3]) > 3 and not all(k in x[3] for k in keys) and all(d2.get(k) == v for k, v in x[3].items())]
        if before:
            pairs.append((name, max(before), (t2, h2, f2, d2), when))
            break
print('   pairs found: %d (%s)' % (len(pairs), ', '.join('%s %s -> %s' % (n, a[1], z[1]) for n, a, z, _ in pairs)), flush=True)
for name, (t1, h1, f1, d1), (t2, h2, f2, d2), when in pairs:
    b1, b2 = Path(f1).read_bytes(), Path(f2).read_bytes()
    keys = RU.POSTER if name == 'vault' else RU.FLYERS
    out, log = RU.apply(b1, {name: True})
    _, fo = my_finds(out)
    _, fg = my_finds(b2)
    check([fo[k][1] for k in keys] == [fg[k][1] for k in keys], 'pair %s %s -> %s: the flags of the %s keys are the game\'s (%s)' % (name, h1, h2, name, [fg[k][1] for k in keys]))
    check(len({fg[k][0] for k in keys}) == 1 if name == 'vault' else True and all(t1 <= fo[k][0] < t2 for k in keys),
          'pair %s: the game gives the keys one time, ours is the save\'s clock (between the two saves)' % name, ([fg[k][0] for k in keys], [fo[k][0] for k in keys]))
    if name == 'vault':
        check(my_radio(out)[0] == my_radio(b2)[0] == [R.VAULT] and R._stations(secmap(out)[R.SEC])[1] == R._stations(secmap(b2)[R.SEC])[1] == 'on',
              'pair vault: the station row is the game\'s, byte for byte', (my_radio(out)[0], my_radio(b2)[0]))
    lg, lo = stats(b2)[0], stats(out)[0]
    mg, mo = mine(b2), mine(out)
    check(lo == 50.0 * ((mo['poster'] == 3) + (mo['flyers'] == 4)) and lg == 50.0 * ((mg['poster'] == 3) + (mg['flyers'] == 4)),
          'pair %s: Unique Playlists, ours %s and the game\'s %s, each 50 per complete source' % (name, lo, lg))
check(bool(pairs), 'B5: at least one real pair (the save before and after a find in play) is on this PC', len(S))

shutil.rmtree(TMP, ignore_errors=True)
print('%d passed, %d failed (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
