# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0.
"""The Testing section's engine side (testpage.py) with a stand-in app: real saves from testdata, a temporary folder, no
PS5, no server. python -I -X utf8 test_testpage.py"""
import glob
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gamemodes  # noqa: E402
import testpage as tp  # noqa: E402
import timemachine as tm  # noqa: E402

PASS = FAIL = 0


def check(name, ok, more=''):
    global PASS, FAIL
    PASS, FAIL = PASS + bool(ok), FAIL + (not ok)
    if not ok:
        print('FAIL', name, more)


class Fail(Exception):
    def __init__(self, code, detail=''):
        Exception.__init__(self, code)
        self.code, self.detail = code, detail


class App(object):
    """What testpage.py uses of app.py."""
    Fail = Fail

    def __init__(self, home, saves):
        self.DATA, self.logs, self.swaps, self.refuse = Path(home), [], [], None
        self.wait, self.shared, self.files, self.asked, self.got = 0, None, {}, 0, []      # how slow the list is; Community saves
        self.JOB, self.stages, self.old = {'id': 0, 'status': 'idle', 'error': None}, [], False
        rows = []
        for k, p in enumerate(saves):
            st = os.stat(p)
            rows.append({'id': 'id%d' % k, 'user': 'Me' if k != 5 else 'Friend: Kim', 'subtitle': '(Autosave) Save %d' % k if k == 6 else 'Save %d' % k,
                         'file': 'SARC000%d' % k, 'where': 'x', 'saved': int(st.st_mtime) + k, 'progress': 10.0 * k, 'path': p})
        self.rows = rows
        slot = lambda k, p, pct, **m: dict({'file': 'SLOT%d' % k, 'inner': os.path.basename(p), 'dir': os.path.dirname(p), 'subtitle': 'Slot %d' % k, 'progress': pct, 'gameSaved': k}, **m)
        self.STATE = {'user': {'name': 'Me'}, 'slots': [slot(0, saves[1], 100.0), slot(1, saves[4], 47.0), slot(2, saves[6], 27.0, locked=True)]}

    def swap_sources(self):
        time.sleep(self.wait)
        return [dict(r) for r in self.rows]

    def comm_list(self, body):
        self.asked += 1
        if self.shared is None:
            raise Fail('comm_signin', 'not signed in')
        at = body['offset']
        return {'items': self.shared[at:at + 2], 'more': at + 2 < len(self.shared), 'me': None}

    def comm_library(self, item, say=None):
        self.got.append(item['id'])
        return Path(self.files[item['id']])

    def swap_info(self, f):
        return 12.5, 1

    def log(self, text):
        self.logs.append(text)

    def stage(self, name):
        self.stages.append(name)

    def need_fresh(self):
        if self.old:
            raise Fail('save_download_old', 'old download')

    def run(self, body):
        """Check, then make() and its job to the end, as the page does it (with the key the check gave): the job's error, or None."""
        r = tp.make(self, dict(body, key=tp.plan(self, body)['key']))
        while self.JOB['status'] == 'running':
            time.sleep(0.02)
        assert r == {'ok': True, 'job': self.JOB['id']}, r
        return (self.JOB['error'] or {}).get('code')

    def start_job(self, kind, fn):
        self.JOB.update(id=self.JOB['id'] + 1, status='running', error=None)

        def run():
            try:
                fn()
                self.JOB['status'] = 'done'
            except Fail as e:
                self.JOB.update(status='error', error={'code': e.code, 'detail': e.detail})
        threading.Thread(target=run, daemon=True).start()
        return self.JOB['id']

    def job_swap(self, source, slot, src=None):
        time.sleep(0.2)
        if self.refuse:
            raise Fail(self.refuse, 'no')
        self.swaps.append((slot, src, Path(src['path']).read_bytes()))


def words():
    """Every code the engine's three files can send has its words: a row of ten in ui/testing.locales.js (no code reaches a user)."""
    read = lambda f: open(os.path.join(HERE, f), encoding='utf8').read()
    loc = read(os.path.join('..', 'ui', 'testing.locales.js'))
    rows = {m.group(1): re.findall(r"'(?:[^'\\\\]|\\\\.)*'", m.group(2)) for m in re.finditer(r"^    (ts\w+):\[(.*)\],\r?$", loc, re.M)}
    each = {k: len(re.findall(r"\b%s:'" % k, loc)) for k in set(re.findall(r"\b(ts\w+):'", loc))}
    has = lambda k: len(rows.get(k, ())) == 10 or each.get(k) == 10
    src = read('timemachine.py')
    came, stay, warn = (set(re.findall(r"\.%s\('([a-z0-9_]+)'" % w, src)) for w in ('came', 'stayed', 'warn'))
    stay = {c for c in stay if not c.endswith('_')} | {'money_no_' + k for k in ('bank', 'savings', 'cash')}
    steps = [c for m in gamemodes.MODES.values() for c, _ in m[2]]
    need = ['tsCarry_' + c for c in came if c != 'skills'] + ['tsCarry_' + p for p in tm.PARTS] + ['tsS_' + c for c in stay] + ['tsW_' + c for c in warn | {w for v in gamemodes.WARN.values() for w in v}]
    need += ['tsChip_' + c for c in steps] + [a + m for m in gamemodes.MODES for a in ('tsMode_', 'tsModeD_')] + ['tsWhy_no_point', 'tsWhy_not_in_save', 'tsS_failed', 'tsS_step', 'tsSkillBars', 'tsWhy_new_game', 'tsErr_no_point', 'tsErr_save_unreadable', 'tsErr_testing_other', 'tsErr_plan_changed', 'tsErr_ngplus_empty']
    check('the codes were found', len(came) == 7 and len(stay) > 12 and len(steps) == 18, '%s %s %d' % (came, stay, len(steps)))
    check('every code has its words in ten languages', all(has(k) for k in need), str([k for k in need if not has(k)]))


def refused(code, fn, *a):
    try:
        fn(*a)
    except Fail as e:
        return e.code == code
    return False


def again(app, body=None):
    """data() as the page asks for it: until nothing is left to read."""
    for _ in range(200):
        d = tp.data(app)
        if not d['reading'] and not d['listing']:
            return d
    raise AssertionError('never done')


def fresh():
    tp._LIST.update(key=None, done=None, rows=[], thread=None)
    tp._SHARED.update(at=0.0, rows=[], thread=None, bad=set())
    tp._COUNT.update(key=None, have=None, thread=None)


def shared(saves):
    """Community saves as start points, and a page that opens while the list of this PC is still being read."""
    home = tempfile.mkdtemp(prefix='axo-testpage-')
    fresh()
    try:
        app = App(home, saves)
        app.wait, t = 6, time.time()
        d = tp.data(app)
        took = time.time() - t
        check('the page opens while the saves are still read', took < 6 and d['listing'] and d['mains'] and d['modes'] and all(c['can'] for c in d['carry']), '%.1f s' % took)
        app.wait = 0
        d = again(app)
        check('not signed in to Community: the own list works', app.asked == 1 and any(p['ready'] for p in d['points']) and not any(p['get'] for p in d['points']))
        mine = {p['id']: p for p in d['points']}

        stories = [(p, tm.story(Path(p).read_bytes())) for p in saves]
        ids = [m[0] for m in tm.MAIN]
        path, s = next((p, s) for p, s in stories if s and 10 < len([x for x in ids if x in s['done']]) < 90 and ids.index(s['next']) > 10)
        i = max(k for k, x in enumerate(ids) if x in s['done'] and all(y in s['done'] for y in ids[:k + 1]))
        full, end = max(((p, x['done']) for p, x in stories if x), key=lambda x: len(x[1]))
        k = next(k for k in range(i + tm.NEAR + 2, 95) if ids[k + 1] in end)          # the name says k is the last one done, the file is further
        item = lambda cid, mission, title: {'id': cid, 'sha256': 'x', 'size': 1, 'title': title, 'created_at': 1796000000, 'info': {'mission': mission, 'progress': 33.3}}
        fresh()
        app.rows = [r for r in app.rows if r['path'] == full]                       # this PC only has a save from the end
        app.shared = [item('c1', tm.MAIN[i][1], 'Night drive'), item('c2', 'My own name', 'No mission name'), item('c3', tm.MAIN[k][1], 'Wrong name')]
        app.files = {'c1': path, 'c3': full}
        d = again(app)
        by = {p['id']: p for p in d['points']}
        a = by[ids[i + 1]]
        check('a shared save starts the mission after the one in its name', a['ready'] and a['get'] and a['before'] == 0 and a['who'] == 'Community: Night drive' and a['kind'] == 'pack' and a['pct'] == 33.3, str(a))
        check('up to eight missions on', by[ids[i + 1 + tm.NEAR]]['ready'] and by[ids[i + 1 + tm.NEAR]]['before'] == tm.NEAR and (i + 2 + tm.NEAR > 95 or not by[ids[i + 2 + tm.NEAR]]['get']))
        check('the list says which, nothing is fetched yet', app.got == [] and app.asked == 3, '%s %d' % (app.got, app.asked))
        ask = {'feature': 'replay', 'point': a['id'], 'source': 'SLOT0', 'into': 'SLOT1', 'carry': {'skills': True}}
        p = tp.plan(app, ask)
        check('the check fetches it', p['ok'] and app.got == ['c1'] and p['point']['who'] == 'Community: Night drive' and p['point']['before'] == 0, str(p.get('point')))
        check('and the save is that story', app.run(ask) is None and tm.story(app.swaps[-1][2])['done'] == s['done'])
        check('a Community start is marked as somebody else’s game', app.swaps[-1][1]['whose'] == 'shared', str(app.swaps[-1][1].get('whose')))
        w = by[ids[k + 1]]
        check('its point is offered by its name', w['get'] and w['who'] == 'Community: Wrong name' and w['before'] == 0, str(w))
        check('a shared save whose name is not true is refused', refused('testing_other', tp.plan, app, dict(ask, point=w['id'])))
        check('and not offered again', not any(p['who'] == 'Community: Wrong name' for p in again(app)['points']))
        app.rows.append(dict(App(home, saves).rows[0], path=path, user='Me', id='mine', subtitle='Mine'))
        check('the user’s own save comes first', again(app)['points'][i + 1]['kind'] == 'own')
        return mine
    finally:
        shutil.rmtree(home, ignore_errors=True)
        fresh()


def main():
    words()
    saves = sorted(glob.glob(os.path.join(HERE, 'testdata', 'vehicles', '*.dat')))
    shared(saves)
    home = tempfile.mkdtemp(prefix='axo-testpage-')
    try:
        app = App(home, saves)
        d = again(app)
        check('97 missions', len(d['points']) == 97)
        ready = [p for p in d['points'] if p['ready']]
        check('some missions are ready', 20 < len(ready) < 97, str(len(ready)))
        check('a mission without a save says why', all(p['why'] == ('new_game' if p['title'] == 'Prologue' else 'no_point') and not p['from'] for p in d['points'] if not p['ready']))
        check('a shared save names who', any(p['who'] == 'Friend: Kim' and p['kind'] == 'pack' for p in d['points']) or 'Friend: Kim' not in str(d['points']))
        check('the main save is the furthest', [m['slot'] for m in d['mains'] if m['main']] == ['SLOT0'])
        check('every part is listed', [c['id'] for c in d['carry']] == list(tm.PARTS) and sum(1 for c in d['carry'] if c['can']) >= 5, str(d['carry']))
        check('a new game start from save06', d['start'] and d['start']['title'] == 'Gone Fishing', str(d['start']))
        check('modes', [m['id'] for m in d['modes']] == list(gamemodes.MODES) and all(m['chips'] for m in d['modes']))
        check('no tests yet', d['tests'] == [])
        check('no path and no account leaves the engine', home not in str(d) and 'testdata' not in str(d))
        t = time.time()
        tp.data(app)
        print('second call %.2f s' % (time.time() - t))
        ask = {'feature': 'ngplus', 'source': 'SLOT0', 'into': 'SLOT1', 'carry': {'money': True, 'skills': True, 'tattoos': True}}
        p = tp.plan(app, ask)
        check('the plan says what comes', p['ok'] and {x['id'] for x in p['brings']} == {'skills', 'tattoos'}, str(p['brings']))
        check('and what stays', {'money_no_bank', 'money_no_savings'} <= {x['id'] for x in p['stays']}, str(p['stays']))
        built, real = [], tm.carry
        tm.carry = lambda *a, **k: built.append(1) or real(*a, **k)
        try:
            check('the save is made', app.run(ask) is None and app.stages == ['patching'], str(app.JOB))
            check('make uses the save the plan built', built == [], str(built))
            tp._BUILT.clear()
            tp.plan(app, ask)
            check('without one it is built again', built == [1], str(built))
        finally:
            tm.carry = real
        slot, src, data = app.swaps[-1]
        check('into the chosen slot, by Save Swap', slot == 'SLOT1' and src['subtitle'] == 'New Game Plus' and src['whose'] == 'was')   # its start is another PS5 user's save (save06 = Friend: Kim): somebody else's game, ask first
        check('the story of the new game', len(tm.story(data)['done']) <= 2)
        d = tp.data(app)
        check('Your tests has it', len(d['tests']) == 1 and d['tests'][0]['name'] == 'New Game Plus' and d['tests'][0]['answer'] is None)
        m = d['tests'][0]
        check('the answer is kept', tp.report(app, {'id': m['id'], 'answer': 'yes'})['ok'] and tp.data(app)['tests'][0]['answer'] == 'yes')
        check('a wrong answer is refused', refused('bad_request', tp.report, app, {'id': m['id'], 'answer': 'maybe'}))
        pt = next(p for p in ready if p['chapter'] == 3)
        time.sleep(1.1)                    # the next test gets a name (its second) of its own
        app.run({'feature': 'replay', 'point': pt['id'], 'source': 'SLOT0', 'into': 'SLOT1', 'carry': {'skills': True, 'guns': True}})
        check('a replay', app.swaps[-1][1]['subtitle'] == 'Replay: ' + pt['title'] and pt['id'] not in tm.story(app.swaps[-1][2])['done'])
        time.sleep(1.1)
        app.run({'feature': 'mode', 'mode': 'survivor', 'source': 'SLOT0', 'into': 'SLOT1'})
        check('a mode', app.swaps[-1][1]['subtitle'] == 'Mode: Survivor' and tm.story(app.swaps[-1][2]) == tm.story(Path(saves[1]).read_bytes()))
        check('a locked save is no target', refused('bad_slot', tp.make, app, dict(ask, into='SLOT2')))
        k1 = tp.plan(app, ask)['key']
        tp.plan(app, dict(ask, carry={'skills': True}))
        check('make after another check: refused, nothing written', refused('plan_changed', tp.make, app, dict(ask, key=k1)) and app.JOB['status'] != 'running')
        check('make without a check: refused', refused('plan_changed', tp.make, app, dict(ask, key='')))
        check('New Game Plus with nothing to take: refused', refused('ngplus_empty', tp.plan, app, dict(ask, carry={})))
        app.old = True
        check('an old download: make refused before a job', refused('save_download_old', tp.make, app, dict(ask, key=tp.plan(app, ask)['key'])))
        app.old = False
        check('an empty request is a bad request', refused('bad_request', tp.plan, app, {}))
        check('a locked save is no source', refused('bad_request', tp.plan, app, dict(ask, source='SLOT2')))
        time.sleep(1.1)
        p = tp.plan(app, dict(ask, feature='replay', point=pt['id'], carry={}))
        check('nothing to bring: the plan says so', p['ok'] and p['brings'] == [] and p['point']['id'] == pt['id'])
        at = next(r['path'] for r in app.rows if r['id'] == pt['save'])
        check('nothing to bring: the story point as it is, byte for byte', app.run(dict(ask, feature='replay', point=pt['id'], carry={})) is None and app.swaps[-1][2] == Path(at).read_bytes())
        check('an unknown mission is refused', refused('no_point', tp.plan, app, dict(ask, feature='replay', point='../x')))
        check('an unknown mode is refused', refused('bad_request', tp.plan, app, {'feature': 'mode', 'mode': 'god', 'source': 'SLOT0'}))
        app.refuse = 'garlic_busy'
        n = len(tp.data(app)['tests'])
        time.sleep(1.1)
        check('a job that fails says why', app.run(ask) == 'garlic_busy')
        check('and leaves no test behind', len(tp.data(app)['tests']) == n and len([x for x in (Path(home) / 'testing').iterdir() if x.is_dir()]) == n)
        app.STATE['slots'] = []
        d = tp.data(app)
        check('no saves: an empty page, no error', d['ok'] and d['mains'] == [] and not any(c['can'] for c in d['carry']))
    finally:
        shutil.rmtree(home, ignore_errors=True)
    print('PASS %d FAIL %d' % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
