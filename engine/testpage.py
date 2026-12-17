# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0.
"""The Testing section's engine side: what ui/testing.js asks for (contract: ui/TESTING-README.md).

  data(app)            POST /api/testing         story points, carry list, the saves of this download, the modes, "Your tests"
  plan(app, body)      POST /api/testing_plan    builds the save in memory and says what comes, what stays and why (codes)
  make(app, body)      POST /api/testing_make    starts a job: the same save through Save Swap's own way into the chosen slot;
                                                 the user's save there is kept first (Community -> My backups), then Upload
  report(app, body)    POST /api/testing_report  {id, answer}: what the user says the PS5 did

Story points come from the saves Save Swap already lists on this PC (the user's own downloads first, then others), and after
them from Community saves, which their makers shared for this: the name a save has in the game's Load menu is its last
finished main mission (35 of 35 real saves), so the list alone says which missions one can start; it is fetched and checked
only when the user picks such a mission (_fetch). Every file is read once (DATA/testing/stories.json keeps what it found), a
few seconds' worth per call, and the lists are read beside the page: it opens at once and asks again while 'reading' is not
0. The engine (timemachine.py, gamemodes.py) takes bytes and gives bytes; only make() writes, in DATA/testing and through
app.job_swap. `app` is the app module itself (its STATE, its swap list, its jobs)."""
import hashlib
import json
import os
import shutil
import threading
import time
from pathlib import Path

import gamemodes
import timemachine

READ_SECONDS = 3          # how long one call may read saves it has not seen yet
SHARED_PAGES, SHARED_EVERY = 8, 600      # Community saves: pages of the newest ones looked at, at most every ten minutes
KEEP_FILES, KEEP_TESTS = 10, 40
ICONS = {k: v[0] for k, v in gamemodes.MODES.items()}
_LOCK = threading.RLock()
_BUILT = {}               # the last built save: {'key', 'data', 'report', 'name'}
_COUNT = {'key': None, 'have': None, 'thread': None}                                  # contents() of the main save, counted beside the page
_LIST = {'key': None, 'done': None, 'rows': [], 'thread': None}                       # Save Swap's list, read beside the page
_SHARED = {'at': 0.0, 'rows': [], 'thread': None, 'bad': set()}                       # Community saves' list, the same way


def _home(app):
    return app.DATA / 'testing'


def _read(f, empty):
    try:
        v = json.loads(f.read_text('utf-8'))
        return v if isinstance(v, type(empty)) else empty
    except (OSError, ValueError):
        return empty


def _write(f, v):
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name('%s.%d.tmp' % (f.name, os.getpid()))
    tmp.write_text(json.dumps(v, ensure_ascii=False), 'utf-8')
    os.replace(tmp, f)


# ----------------------------------------------------------------------------------------------- story points on this PC
def _key(path):
    st = os.stat(path)
    return '%s|%d|%d' % (hashlib.sha1(path.encode('utf-8')).hexdigest()[:16], st.st_size, st.st_mtime_ns)


def _beside(box, work, wait):
    """Runs `work` beside the page, one at a time per box, and waits a little for it. -> True when it has ended."""
    t = box['thread']
    if t is None or not t.is_alive():
        t = box['thread'] = threading.Thread(target=work, daemon=True)
        t.start()
    t.join(wait)
    return not t.is_alive()


def _rows(app, wait=0.0):
    """(Save Swap's list of the saves on this PC, True when it is today's). Its first time reads every save (swap_info)."""
    key = json.dumps([(app.STATE.get('console') or {}).get('hostId'), (app.STATE.get('user') or {}).get('id')])
    if _LIST['key'] != key:
        _LIST.update(key=key, rows=[])

    def work():
        try:
            rows = app.swap_sources()
        except Exception as e:                   # a folder that went away meanwhile: the list of the last time stays
            app.log('testing: the saves on this PC did not read (%s)' % type(e).__name__)
            rows = _LIST['rows']
        if _LIST['key'] == key:
            _LIST['rows'] = rows
        _LIST['done'] = key
    ended = _beside(_LIST, work, wait)
    return _LIST['rows'], ended and _LIST['done'] == key


def _shared(app, wait=0.0):
    """(Community saves as the server lists them, True when the list is there or cannot be had now). Not signed in, no network:
    none, and it is asked again a minute later."""
    if time.time() - _SHARED['at'] < SHARED_EVERY:
        return _SHARED['rows'], True

    def work():
        rows, ok = [], True
        try:
            for _ in range(SHARED_PAGES):
                r = app.comm_list({'sort': 'new', 'offset': len(rows)})
                rows += r['items']
                if not r.get('more') or not r['items']:
                    break
        except Exception as e:
            ok = False
            app.log('testing: no list of Community saves (%s)' % (getattr(e, 'code', None) or type(e).__name__))
        _SHARED.update(rows=rows or _SHARED['rows'], at=time.time() - (0 if ok else SHARED_EVERY - 60))
    ended = _beside(_SHARED, work, wait)
    return _SHARED['rows'], ended


def _offers(items):
    """The shared saves as stories (as _stories gives them): every main mission up to the one in its name is done."""
    at, out = {m[1].lower(): i for i, m in enumerate(timemachine.MAIN)}, []
    for x in items:
        info = x.get('info') if isinstance(x.get('info'), dict) else {}
        i = at.get(str(info.get('mission') or '').strip().lower())
        if i is None or x['id'] in _SHARED['bad']:
            continue
        pct, made = info.get('progress'), x.get('created_at')
        out.append({'id': 'c:' + x['id'], 'done': [m[0] for m in timemachine.MAIN[:i + 1]], 'chapter': timemachine.MAIN[i][2], 'when': made if isinstance(made, (int, float)) else 0,
                    'row': {'user': 'Community: ' + str(x.get('title') or ''), 'subtitle': timemachine.MAIN[i][1], 'file': '', 'saved': made if isinstance(made, (int, float)) else 0,
                            'progress': pct if isinstance(pct, (int, float)) else None, 'item': x}})
    return out


def _fetch(app, item, mission):
    """The shared save's file on this PC (fetched and checked once), and really from before `mission`; -> (path, how many main
    missions come before it from there). Its name says the last mission, not whether one was skipped on the way (9 of 35 real
    saves), so a few more than NEAR are fine. One from elsewhere is never offered again, and the next try takes another."""
    f = app.comm_library(item)
    s, ids = timemachine.story(f.read_bytes()), [m[0] for m in timemachine.MAIN]
    gap = sum(1 for x in ids[:ids.index(mission)] if x not in s['done']) if s else 0
    if not s or mission in s['done'] or gap > timemachine.NEAR + 4:
        _SHARED['bad'].add(item['id'])
        raise app.Fail('testing_other')
    return str(f), gap


def _stories(app, rows, budget=READ_SECONDS):
    """([{id, done, chapter, when, row}], how many saves are not read yet). One save per story state and user is enough:
    the newest row of each (user, mission name, percent)."""
    f = _home(app) / 'stories.json'
    known, seen, out, left, until, fresh = _read(f, {}), set(), [], 0, time.time() + budget, False
    for r in rows:
        sort = (r['user'], r['subtitle'], round(r['progress'] or 0, 1))
        if sort in seen:
            continue
        seen.add(sort)
        try:
            k = _key(r['path'])
        except OSError:
            continue
        if k not in known:
            if time.time() > until:
                left += 1
                continue
            try:
                s = timemachine.story(Path(r['path']).read_bytes())
            except (OSError, MemoryError):
                s = None
            known[k] = {'done': sorted(s['done']), 'chapter': s['chapter']} if s else None
            fresh = True
        s = known[k]
        if s:
            out.append({'id': r['id'], 'done': s['done'], 'chapter': s['chapter'], 'when': _when(r), 'row': r})
    if fresh:
        try:
            _write(f, known)
        except OSError:
            pass
    return out, left


def _when(row):
    """The time every list of the page shows for a save (ui/app.js saveT): as the game's Load menu, else the save's own, else the file's."""
    return row.get('menuSaved') or row.get('gameSaved') or row['saved']


def _mine(app, row):
    """The user's own save: it stands under their own name, or no PS5 user is on the page."""
    me = str((app.STATE.get('user') or {}).get('name') or '')
    return bool(me) and row['user'] == me


def _points(app, stories, offers=()):
    """timemachine.points: the user's own saves first, then others on this PC, then Community saves; a later kind only where
    the one before it starts more than one mission further away."""
    by = {s['id']: s for s in list(stories) + list(offers)}
    kinds = [timemachine.points(x) for x in ([s for s in stories if _mine(app, s['row'])], stories, offers)]
    out = []
    for per in zip(*kinds):
        best = per[0]
        for p in per[1:]:
            if p['save'] and (not best['save'] or p['before'] < best['before'] - 1):
                best = p
        row = by[best['save']]['row'] if best['save'] else None
        mine = bool(row) and _mine(app, row)
        out.append({'id': best['id'], 'chapter': best['chapter'], 'n': best['n'], 'title': best['title'], 'ready': bool(row), 'why': None if row else 'new_game' if best['id'] == timemachine.MAIN[0][0] else 'no_point',
                    'kind': 'own' if mine else 'pack', 'from': _label(row) if row else '', 'when': _when(row) if row else None,
                    'who': None if not row or mine else row['user'], 'pct': row['progress'] if row else None, 'before': best['before'], 'save': best['save'],
                    'get': bool(row) and 'item' in row})
    return out


def _label(row):
    s = str(row['subtitle'] or '').strip()
    return s[11:].strip() if s.startswith('(Autosave)') else s or row['file']


# --------------------------------------------------------------------------------------------------- the page's data
def _slots(app):
    return [s for s in app.STATE.get('slots') or []]


def _base(slot):
    return Path(slot.get('base') or Path(slot['dir']) / slot['inner'])


def _contents(slot, wait=0.0):
    """(timemachine.contents of the main save, True), or ({}, False) while it is still counted (all its guns, clothes, cars)."""
    f = _base(slot)
    k = _key(str(f))
    if _COUNT['key'] != k:
        def work():
            try:
                have = timemachine.contents(f.read_bytes())
            except (OSError,) + timemachine._BAD:
                have = {}
            _COUNT.update(key=k, have=have)
        _beside(_COUNT, work, wait)
    return (_COUNT['have'], True) if _COUNT['key'] == k else ({}, False)


def data(app, body=None):
    with _LOCK:
        slots = _slots(app)
        free = [s for s in slots if not s.get('locked')]
        main = max(free, key=lambda s: (s.get('progress') or 0, s.get('gameSaved') or 0)) if free else None
        until = time.time() + 2.0                # the three run beside the page and together get two seconds; then it opens
        wait = lambda: max(0.0, until - time.time())
        _rows(app)
        _shared(app)
        have, counted = _contents(main, wait()) if main else ({}, True)
        rows, listed = _rows(app, wait())
        shared, asked = _shared(app, wait())
        stories, left = _stories(app, rows)
        points = _points(app, stories, _offers(shared))
        first = next((p for p in points if p['id'] == timemachine.MAIN[1][0]), None)      # right after the Prologue
        return {'ok': True, 'points': points, 'reading': left, 'listing': not (listed and asked and counted),      # the page asks again while one is on
                'start': {'title': first['title'], 'kind': first['kind'], 'from': first['from'], 'when': first['when'], 'pct': first['pct'], 'id': first['id']}
                if first and first['ready'] and first['before'] == 0 else None,
                'carry': [{'id': p, 'count': have.get(p, 0) if counted else None, 'can': bool(main) and (not counted or bool(have.get(p))), 'why': None if not counted or have.get(p) else 'not_in_save'} for p in timemachine.PARTS],
                'mains': [{'slot': s['file'], 'name': _label({'subtitle': s.get('subtitle'), 'file': s['file']}), 'when': s.get('menuSaved') or s.get('gameSaved'),
                           'pct': s.get('progress'), 'main': s is main, 'locked': bool(s.get('locked')),
                           'auto': str(s.get('subtitle') or '').startswith('(Autosave)')} for s in slots],
                'modes': [{'id': m, 'icon': ICONS[m], 'chips': [c for c, _ in gamemodes.MODES[m][2]]} for m in gamemodes.MODES],
                'tests': [{k: t.get(k) for k in ('id', 'feature', 'name', 'title', 'mode', 'when', 'answer')} for t in _read(_home(app) / 'tests.json', [])]}


# ------------------------------------------------------------------------------------------------------ build, make
def _ask(app, body):
    """The request, checked: (feature, the main save's slot, the point or None, the mode or None, parts)."""
    feature = body.get('feature')
    slot = next((s for s in _slots(app) if s['file'] == body.get('source') and not s.get('locked')), None)
    if feature not in ('replay', 'ngplus', 'mode') or not slot:
        raise app.Fail('bad_request')
    if feature == 'mode':
        if body.get('mode') not in gamemodes.MODES:
            raise app.Fail('bad_request')
        return feature, slot, None, body['mode'], []
    want = body.get('point') if feature == 'replay' else timemachine.MAIN[1][0]
    stories, _ = _stories(app, _rows(app, 120)[0])
    offers = _offers(_shared(app)[0])
    point = next((p for p in _points(app, stories, offers) if p['id'] == want), None)
    if not point or not point['ready'] or (feature == 'ngplus' and point['before'] != 0):
        raise app.Fail('no_point')
    carry = body.get('carry') if isinstance(body.get('carry'), dict) else {}
    parts = [p for p in timemachine.PARTS if carry.get(p)]          # none: the story point as it is, as Save Swap does it
    if feature == 'ngplus' and not parts:
        raise app.Fail('ngplus_empty')
    row = next(s['row'] for s in stories + offers if s['id'] == point['save'])
    path, gap = (row['path'], point['before']) if 'path' in row else _fetch(app, row['item'], point['id'])
    whose = 'shared' if 'path' not in row else 'own' if _mine(app, row) else 'was'
    return feature, slot, dict(point, path=path, before=gap, whose=whose, item=row.get('item')), None, parts


def _build(app, body):
    feature, slot, point, mode, parts = _ask(app, body)
    main = _base(slot)
    key = json.dumps([feature, _key(str(main)), _key(point['path']) if point else None, mode, parts])
    if _BUILT.get('key') == key:
        return _BUILT
    try:
        src = main.read_bytes()
        if mode:
            out, rep = gamemodes.apply(src, mode, log=app.log)
            name, title = 'Mode: %s' % {'tank': 'Unstoppable'}.get(mode, mode.capitalize()), None
        else:
            at = Path(point['path']).read_bytes()
            bad = [i for i in (timemachine._problems(at) or ()) if i.startswith(('story:', 'broken:'))]
            if bad:                         # an edited start save (review 2026-12-16): never built on
                if point.get('item'):
                    _SHARED['bad'].add(point['item']['id'])
                raise app.Fail('save_unreadable', 'the start save has %s' % bad[0])
            out, rep = timemachine.carry(at, src, parts, log=app.log) if parts else (at, {'brings': [], 'stays': [], 'warnings': []})
            title = timemachine.TITLE[point['id']]
            name = 'New Game Plus' if feature == 'ngplus' else 'Replay: %s' % title
            rep['point'] = {k: point[k] for k in ('id', 'title', 'chapter', 'before', 'from', 'kind', 'who', 'when', 'pct')}
    except timemachine._BAD as e:
        code = str(e.args[0]) if getattr(e, 'args', None) else ''
        app.log('testing: not built (%s: %s)' % (type(e).__name__, str(e)[:160]))
        raise app.Fail('save_unreadable' if code == 'story_unreadable' else 'testing_failed', '%s %s' % (type(e).__name__, str(e)[:80]))
    _BUILT.clear()
    _BUILT.update(key=key, hash=hashlib.sha1(key.encode('utf-8')).hexdigest()[:16], data=out, report=rep, name=name, title=title, feature=feature, mode=mode,
                  whose='own' if mode else point['whose'])
    return _BUILT


def plan(app, body):
    with _LOCK:
        b = _build(app, body)
        return dict(b['report'], ok=True, nothing='nothing_new' in b['report']['warnings'], key=b['hash'])


def make(app, body):
    """-> {'job': id}. The job builds the save (or takes the one the plan built), keeps its file in DATA/testing/<id>, runs
    Save Swap's own job with it (the user's save there is kept first), and then puts it in "Your tests"."""
    # Make takes exactly the save the user checked: the plan's key must still be the built one (review 2026-12-16)
    into = next((s for s in _slots(app) if s['file'] == body.get('into') and not s.get('locked')), None)
    if not into:
        raise app.Fail('bad_slot')
    app.need_fresh()                         # an old download: what was played since would be lost (as Community get)
    with _LOCK:
        if not _BUILT.get('hash') or body.get('key') != _BUILT['hash']:
            raise app.Fail('plan_changed')
        r = dict(_BUILT)
    return {'ok': True, 'job': app.start_job('patch', lambda: _job(app, r, into['file']))}


def _job(app, r, slot):
    app.stage('patching')
    home, tid = _home(app), time.strftime('%Y%m%d-%H%M%S')
    f = home / tid / 'SARC0000'
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(r['data'])
    try:
        app.job_swap(None, slot, {'user': 'Testing', 'subtitle': r['name'], 'file': f.name, 'path': str(f), 'progress': app.swap_info(f)[0],
                                  'title': None, 'region': None, 'whose': r['whose']})
    except BaseException:
        shutil.rmtree(f.parent, ignore_errors=True)
        raise
    try:                                     # the save is in the slot now: a list that cannot be written is no failed job
        with _LOCK:
            tests = _read(home / 'tests.json', [])
            tests.insert(0, {'id': tid, 'feature': r['feature'], 'name': r['name'], 'title': r['title'], 'mode': r['mode'], 'when': int(time.time()), 'answer': None})
            _write(home / 'tests.json', tests[:KEEP_TESTS])
            for d in sorted((d for d in home.iterdir() if d.is_dir()), reverse=True)[KEEP_FILES:]:      # only folders this page made
                shutil.rmtree(d, ignore_errors=True)
    except OSError as e:
        app.log('testing: Your tests not written (%s)' % e)


def report(app, body):
    with _LOCK:
        f = _home(app) / 'tests.json'
        tests = _read(f, [])
        t = next((x for x in tests if x.get('id') == body.get('id')), None)
        if not t or body.get('answer') not in ('yes', 'no', None):
            raise app.Fail('bad_request')
        t['answer'] = body.get('answer')
        _write(f, tests)
        return {'ok': True}
