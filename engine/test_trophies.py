r"""Trophies by name (Trial, 2026-12-10, engine/trophies.py): a plain script, PASS/FAIL counts, exit 0 only when every check
passes. The saves of engine\testdata\vehicles, read only; nothing is written back, nothing is sent anywhere.
Run: python -I engine/test_trophies.py            (about ten minutes)
     python -I engine/test_trophies.py --quick    (C, D and E on one save only, about two minutes)

  A list       55 trophies as Save Garage names them, 11 to set, a reason for each other one, the order of the 54 marks
  B read       every save: no byte changes, the states, the marks; a save whose marks are not known still reads; a mark
               alone is not done, and apply sets a marked one (the marks of "All trophies & challenges", then Top Fun);
               marked and blocked, ready or unknown is not done either; the Platinum is done only with the 11 done too
  C one        every trophy that is open, set alone: done after (and two or three of its values read straight from the
               saved stats rows and sections), its own sections only, everything else byte for byte, the story, Wyman's
               cars and the trophy marks as before, the save reads (money.scan), a second run changes nothing
  D all        all 11 together, in any order the same; the counters agree with their items, as in saves the game wrote;
               the Platinum after them (done on a save with its own marks, not where the map is open)
  E with       each feature that touches the same data (Gold medals, Races & drones, Stunts, Unique cars, the map, All
               trophies & challenges), before the trophies in one Prepare: nothing twice, nothing undone; and after them
  F values     what is written against what the game itself writes for it (finished saves read on 2026-12-10)
  G refusals   unknown ids, the ones that cannot be set, broken layouts (a map section of another version or with a
               region listed twice: The Goodtime State reads unknown and says layout): a clear code, nothing written
  H app        /api/trophies and /api/patch's 'trophies' through app.py (the import into the transfer library stood in);
               job_patch with trophies on a normal save and on the library editor's (refused: bad_request)
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import app  # noqa: E402
import money  # noqa: E402
import trophies as T  # noqa: E402

M = T._mods()
fl = M.fl
PASS, FAIL = [], []
T0 = time.time()
QUICK = '--quick' in sys.argv[1:]
SAVES = sorted((HERE / 'testdata' / 'vehicles').glob('*.dat'))


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('    FAIL', name, '--', str(detail)[:400], flush=True)
    return bool(ok)


def code(fn, *a):
    try:
        fn(*a)
    except T.TrophyError as e:
        return str(e), e.detail
    except Exception as e:
        return type(e).__name__, str(e)
    return None, None


def part(t):
    print('%s  (%.0f s)' % (t, time.time() - T0), flush=True)


def stats(b):
    return fl.Stats(fl.Save(b).text(fl.STATS))


def rows(b):
    s = stats(b)
    return {k: s.groups[g]['value'][r] for k, (g, r) in s.where.items()}


def states(b):
    return {r['id']: r for r in T.read(b)['trophies']}


def secs(b):
    e, s, *_ = money._load(b)
    return [x[0] & 0xffffffff for x in e], s


def with_stats(b, edit):
    """b with its stats text changed by edit(text) (a broken or odd save, made in memory)."""
    s = fl.Save(b)
    t = s.text(fl.STATS)
    n = edit(t)
    assert n != t
    s.set_text(fl.STATS, n)
    return s.build()


GT = 'the_goodtime_state'


def can(b):
    """The trophies that can be set in b: all 11, or 10 when the map is open already (T.read: blocked)."""
    return [x['id'] for x in T.read(b)['trophies'] if x['settable'] and not x.get('blocked')]


def is_set(x):
    """Done; The Goodtime State: the map open but for the region the player walks into."""
    return x['state'] == ('ready' if x['id'] == GT and x['leaves'] else 'done')


def by_progress(x):
    """A trophy that can be set is done by its progress, nothing blocking it (its mark alone is not proof, 2026-12-12)."""
    return x['state'] == 'done' and not x.get('blocked')


def unlocks(b):
    return M.act._unlock_states(fl.Save(b))[0]


def raw(t, o, was):
    """Two or three values of trophy t read straight from save o (its stats rows, its sections), not through
    trophies.read: [(what, ok, value)]. was: the trophy's row before the edit."""
    s, S = stats(o), fl.Save(o)
    v = lambda *a: s.value(*a) or 0
    if t == 'cunning_stunts':
        done = sum(1 for g in M.savedit.STUNT_GROUPS for h in g[2] if s.value('completionstate', h))
        return [('250 stunt rows done', done >= 250, done), ('the unique stunts counter', v('uniquestuntscompleted', 'totalstunts') >= 250, v('uniquestuntscompleted', 'totalstunts'))]
    if t == 'the_shootist':
        return [('the gold medals counter at 42', v('shootingrangegoldmedals') == 42, v('shootingrangegoldmedals')), ('42 courses at gold', M.gold.read(o)['gold'] == 42, M.gold.read(o)['gold'])]
    if t == 'top_fun':
        r = [x for x in (s.value('completionstate', q, w) for w in M.act.DRONE_VENUES for q in M.act.DRONE_ROUTES) if x is not None]
        return [('42 drone routes flown under par', sum(x & 3 == 3 for x in r) >= 42, sum(x & 3 == 3 for x in r)), ('the routes counter', v('droneracesroutescompleted') >= 42, v('droneracesroutescompleted')),
                ('every venue found', all(s.value('found', 0, w) for w in M.act.DRONE_VENUES), [w for w in M.act.DRONE_VENUES if not s.value('found', 0, w)])]
    if t == 'earn_cash_not_kudos':
        won = sum(1 for q in M.act.RACES if s.value('raceswon', q))
        return [('20 race rows won', won >= 20, won), ('the unique races counter', v('uniqueraceswon') >= 20, v('uniqueraceswon'))]
    if t == 'stick_fiddler':
        g = [x for x, _ in M.act.ARCADE if s.value('completed', 0, x)]
        return [('an arcade game finished', len(g) >= 1, g), ('the finished games counter', v(T.ARCADE_DONE, 0, T.ARCADE_ANY) == len(g), v(T.ARCADE_DONE, 0, T.ARCADE_ANY))]
    if t == 'positive_mental_attitude':
        n = sum(1 for x in M.med.SPOTS if s.value(M.med.SPOT_BASE, x))
        return [('18 meditation spot rows', n == len(M.med.SPOTS) == 18, n), ('the unique meditations counter', v(*M.med.UNIQUE) >= 18, v(*M.med.UNIQUE))]
    if t == 'one_last_thing':
        n = M.chal.read(o)['done']
        return [('50 complete challenges in their section', n >= 50, n), ('the challenges counter', v('challengescompleted') >= 50, v('challengescompleted'))]
    if t == 'whip_it_good':
        n = len(M.cars._listed(S.text(M.cars.SEC)))
        return [('100 vehicles in the compendium list', n >= 100, n), ('the base vehicles counter', v(M.cars.STUDIED, M.cars.C_BASE) >= 100, v(M.cars.STUDIED, M.cars.C_BASE))]
    if t == 'maximum_withdrawal':
        return [('the vaults hit counter', v('robbedvaultsunique') >= 5, v('robbedvaultsunique')), ('vault robberies no fewer', v('robbedvaults') >= v('robbedvaultsunique'), v('robbedvaults'))]
    if t == 'the_goodtime_state':
        n = len(json.loads(S.text(M.fog.SEC))[fl.CODE][fl.key(M.fog.SEC)][M.fog.K_LIST])
        key = next(x for x, name in M.fog.PLACE.items() if name == was['place'])
        vis = {x: s.value(M.fog.VISITED, M.fog.REGION_ID[x]) for x in M.fog.PLACE}
        return [('the map list holds all but what stays covered', n == 889 - was['leaves'], n), ('51 named regions visited', sum(x is True for x in vis.values()) == 51, sum(x is True for x in vis.values())),
                ('the region left is not visited', vis[key] is False, vis[key])]
    if t == 'dime_on_the_dollar':
        who = [v('lifetimemoneyearned', 'soldcash', c) for c in ('charlucia', 'charjason')]       # as in saves the game wrote
        return [('$250,000 of Marked Bills fenced', v('lifetimemoneyearned', 'soldcash') >= 250000, v('lifetimemoneyearned', 'soldcash')),
                ('Lucia\'s and Jason\'s rows add up to it', sum(who) == v('lifetimemoneyearned', 'soldcash'), who)]
    return [('a raw check', False, t)]


def settle(b, what):
    """The checks every set save must pass."""
    again = T.apply(b, can(b) if what is None else what)
    return again == (b, []) and again[0] is b


WRITERS = T._writers(M)
check(len(SAVES) == 10, 'the ten saves of testdata\\vehicles are here', len(SAVES))
DATA = {p.stem: p.read_bytes() for p in SAVES}
HASH = {k: hashlib.sha256(b).hexdigest() for k, b in DATA.items()}

part('A. the list')
R = T.read(DATA['save05'])
L = R['trophies']
by = {x.id: x for x in M.data.TROPHIES}
check([x['id'] for x in L] == [x.id for x in M.data.TROPHIES] and len(L) == 55 == R['summary']['total'], '55 trophies, in the game\'s order')
check(all((x['name'], x['grade'], x['hidden'], x['todo']) == (by[x['id']].name, by[x['id']].grade, by[x['id']].hidden, by[x['id']].req) for x in L),
      'names, grades, hidden and what to do are Save Garage\'s, unchanged')
check([t for t, _ in T.AWARDS] == [x.id for x in M.data.TROPHIES if x.grade != 'platinum'] and len({h for _, h in T.AWARDS}) == 54,
      'the 54 marks are the list without the Platinum, in its order')
mine = [x for x in L if x['settable']]
check([x['id'] for x in mine] == list(T.IDS) and len(mine) == 11 and set(WRITERS) == set(T.IDS), '11 can be set, each has its writer')
check(all(x['trial'] and x['proof'] in ('seen', 'rule', 'all', 'sg', 'leave', 'open') and x['reason'] is None for x in mine), 'each of them says Trial and how sure we are')
check(all(x['reason'] in M.data.REASONS + ('hunt',) and x['proof'] is None and not x['trial'] for x in L if not x['settable']),
      'each of the others says why it cannot be set')
check({x.id for x in M.data.TROPHIES if x.back} - set(T.IDS) == {'fair_game'} and next(x for x in L if x['id'] == 'fair_game')['reason'] == 'hunt',
      'Save Garage\'s 12 less Fair Game')
tested = json.loads((HERE / 'tested.json').read_text('utf-8'))
check('troph' not in json.dumps(tested).lower().replace('trophyset', ''), 'tested.json says nothing about a trophy: every one keeps its Trial label')

part('B. read')
READ = {}
for k, b in DATA.items():
    r = READ[k] = T.read(b)
    check(hashlib.sha256(b).hexdigest() == HASH[k] and r == T.read(b), k + ': reading changes no byte and says the same twice')
    ok = all(x['state'] in ('done', 'partial', 'none') and (x['state'] == 'done') == (x['value'] >= x['of']) and x['value'] >= 0
             for x in r['trophies'] if x['settable'])
    check(ok, k + ': every trophy that can be set reads, done exactly from its number on', [(x['id'], x['state'], x['value'], x['of']) for x in r['trophies'] if x['settable']])
    aw = M.chal.read_awards(b)
    want = {int(a['id'], 16): a['done'] for a in aw['awards']} if aw.get('awards') else {}
    got = {h: next(x['given'] for x in r['trophies'] if x['id'] == t) for t, h in T.AWARDS}
    check(want == got if want else r['summary']['given'] is not None, k + ': the marks are the save\'s own', (len(want), len(got)))
    # done (2026-12-12): one that can be set by its progress; one only the game gives by its mark; the Platinum, which has no
    # mark of its own, when the 54 are marked AND the 11 are done by their progress (the marks can be copied in)
    mine, plat = [x for x in r['trophies'] if x['settable']], next(x for x in r['trophies'] if x['grade'] == 'platinum')
    known = r['summary']['given'] is not None
    marked = known and all(g is True for g in got.values())
    earned = marked and all(by_progress(x) for x in mine)
    fin = lambda x: by_progress(x) if x['settable'] else earned if x is plat else x['given'] is True
    check(r['summary']['settableDone'] == sum(by_progress(x) for x in mine) and r['summary']['done'] == sum(fin(x) for x in r['trophies'])
          and r['summary']['given'] == sum(x['given'] is True for x in r['trophies']), k + ': the summary counts the rows')
    check(all((x['state'] == 'done') == fin(x) for x in r['trophies'] if not x['settable']) and plat['given'] == (marked if known else None)
          and plat['state'] == ('done' if earned else 'partial' if marked else 'none'),
          k + ': one only the game gives reads done exactly when it is; the Platinum marked when the 54 are, done only with the 11 too',
          (plat['given'], plat['state'], [x['id'] for x in mine if not by_progress(x)]))
real = T.AWARDS
try:
    T.AWARDS = real[:-1] + (('on_the_spot', 0x11111111),)
    r = T.read(DATA['save08'])
    check(r['summary']['given'] is None and all(x['given'] is None for x in r['trophies']) and r['summary']['settable'] == 11
          and all(x['state'] != 'unknown' for x in r['trophies']), 'marks in an order we do not know: none are shown, the list still reads')
finally:
    T.AWARDS = real
check(states(DATA['save05'])['stick_fiddler']['state'] == 'none' and stats(DATA['save05']).value(T.ARCADE_STARTED, 0, T.ARCADE_ANY) >= 1,
      'Stick Fiddler: games started are not games finished')
# a trophy the save marks as given while its progress is part-way: not done (2026-12-12: the mark alone is not proof, the
# page keeps its button); the summary counts the mark and nothing else
real_marks = T._marks
k = next(k for k, b in DATA.items() if real_marks(M, b).get('one_last_thing', (True,))[0] is False and states(b)['one_last_thing']['state'] != 'done')
was = T.read(DATA[k])['summary']
try:
    T._marks = lambda m, b: {i: ((True, n) if i == 'one_last_thing' else (g, n)) for i, (g, n) in real_marks(m, b).items()}
    r = T.read(DATA[k])
    x = next(y for y in r['trophies'] if y['id'] == 'one_last_thing')
    check(x['given'] is True and x['state'] != 'done' and r['summary']['settableDone'] == was['settableDone'] and r['summary']['done'] == was['done']
          and r['summary']['given'] == was['given'] + 1, k + ': One Last Thing marked as given, part-way: not counted as done, its mark counted', (x['state'], r['summary'], was))
finally:
    T._marks = real_marks
# the owner's case (2026-12-12, Top Fun and Earn Cash, Not Kudos): "All trophies & challenges" copies the 54 marks in, not
# the progress behind them. Marked and part-way is not done, and apply sets it (it never looks at the mark): done after,
# the 54 marks as they were, the summary counts the two then
pol = app.money_policy()
ach = [i for i in money.scan(DATA['save06'], pol)['items'] if i['kind'] == 'trophyset' and i['name'] == 'Achievements' and i['value'] < i['max']]
marked = money.patch(DATA['save06'], [{'src': 'trophyset', 'inv': i['inv'], 'idx': i['idx'], 'value': i['value'], 'newValue': i['max']} for i in ach], pol)[0] if ach else DATA['save06']
PAIR = ['top_fun', 'earn_cash_not_kudos']
s0, s1, m1 = T.read(DATA['save06'])['summary'], states(marked), T._marks(M, marked)
check(len(ach) == 1 and len(m1) == 54 and all(g is True for g, _ in m1.values()) and not any(g for g, _ in T._marks(M, DATA['save06']).values())
      and all(s1[t]['given'] is True and s1[t]['state'] in ('partial', 'none') for t in PAIR) and T.read(marked)['summary']['settableDone'] == s0['settableDone'],
      'save06 with the 54 marks of "All trophies & challenges": Top Fun and Earn Cash are marked, part-way and not done', ([(t, s1[t]['state'], s1[t]['given']) for t in PAIR], s0))
out, log = T.apply(marked, PAIR)
s2 = states(out)
check([x['id'] for x in log] == PAIR and all(s2[t]['state'] == 'done' and s2[t]['given'] is True for t in PAIR) and T._marks(M, out) == m1
      and T.read(out)['summary']['settableDone'] == s0['settableDone'] + 2,
      'save06 marked: apply sets Top Fun and Earn Cash done, the 54 marks as they were, the summary counts the two', ([(t, s2[t]['state'], s2[t]['value']) for t in PAIR], log))
# the review of 2026-12-12: a mark next to the other states. The Platinum has no mark of its own: marked when the 54 are, done
# only once the 11 are done by their progress. Marked and blocked (The Goodtime State with the map open), marked and ready (the
# region left for the player), marked and unknown (a counter the save does not have): not done, not counted, no Platinum
P = next(x['id'] for x in L if x['grade'] == 'platinum')
GAME = sum(1 for x in L if not x['settable'] and x['grade'] != 'platinum')       # the 43 only the game gives
r1 = T.read(marked)
check(s1[P]['given'] is True and s1[P]['state'] == 'partial' and r1['summary']['done'] == GAME + r1['summary']['settableDone'] == GAME and r1['summary']['given'] == 55
      and states(out)[P]['state'] == 'partial', 'save06 with the 54 marks: the Platinum is marked, not done and not counted, also with Top Fun and Earn Cash set', (s1[P], r1['summary']))
rd = T.apply(marked, [GT])[0]
g, r2 = states(rd), T.read(rd)
check(g[GT]['given'] is True and g[GT]['state'] == 'ready' and not T._finished(g[GT]) and r2['summary']['settableDone'] == r1['summary']['settableDone'] and g[P]['state'] == 'partial',
      'save06 marked, The Goodtime State set (ready: the region left for the player): not done, not counted', (g[GT]['state'], r2['summary']))
h = fl.joaat('droneracesroutescompleted')
un = with_stats(out, lambda x: re.sub(rb'(?<![0-9-])%d(?![0-9])' % h, b'195948557', x))     # Top Fun's counter renamed
u, r3 = states(un), T.read(un)
check(u['top_fun']['given'] is True and u['top_fun']['state'] == 'unknown' and not T._finished(u['top_fun']) and by_progress(u['earn_cash_not_kudos'])
      and r3['summary']['settableDone'] == T.read(out)['summary']['settableDone'] - 1 == 1, 'save06 marked, Top Fun set, then its counter renamed (unknown): not done, not counted', (u['top_fun'], r3['summary']))
blk = {k: {x['id']: x for x in r['trophies']} for k, r in READ.items()}
blk = {k: s for k, s in blk.items() if s[GT]['given'] is True and s[GT].get('blocked') == 'mapopen'}
check(len(blk) >= 3 and all(s[GT]['state'] != 'unknown' and not T._finished(s[GT]) and s[P]['state'] == 'partial' for s in blk.values()),
      'marked and blocked (The Goodtime State with the map open: %s): not done; the Platinum not done' % ', '.join(blk), {k: s[GT]['state'] for k, s in blk.items()})
k = next(k for k, r in READ.items() if all(x['given'] is True for x in r['trophies']) and by_progress(next(x for x in r['trophies'] if x['id'] == GT)))
s, fill = states(DATA[k]), [t for t in T.IDS if not by_progress(states(DATA[k])[t])]
o, log = T.apply(DATA[k], fill)
so = states(o)
check(s[P]['state'] == 'partial' and fill and [x['id'] for x in log] == fill and all(by_progress(so[t]) for t in T.IDS) and so[P]['state'] == 'done'
      and T.read(o)['summary']['done'] == 55 and T._marks(M, o) == T._marks(M, DATA[k]),
      '%s (its own 54 marks, The Goodtime State done): the Platinum is not done, then done once the other %d are set' % (k, len(fill)), (s[P]['state'], so[P]['state'], fill))

part('C. one trophy alone')
done_alone, tried = {t: 0 for t in T.IDS}, 0
SOME = {k: b for k, b in DATA.items() if not QUICK or k == 'save06'}
for k, b in SOME.items():
    st, (ids, s1) = states(b), secs(b)
    for t in T.IDS:
        if st[t].get('blocked'):
            check(t == GT and code(T.apply, b, [t]) == ('map_open', by[t].name) and st[t]['place'] is None, '%s %s: the map is open: map_open, by name' % (k, t), st[t])
            continue
        try:
            out, log = T.apply(b, [t])
        except T.TrophyError as e:
            check(False, '%s %s: set' % (k, t), (str(e), e.detail))
            continue
        if st[t]['state'] == 'done':
            check(out is b and log == [], '%s %s: done already, no change at all' % (k, t))
            continue
        tried += 1
        done_alone[t] += 1
        now, (ids2, s2) = states(out), secs(out)
        check(is_set(now[t]) and [x['id'] for x in log] == [t] and log[0]['trial'] is True, '%s %s: reads as done after' % (k, t), now[t])
        for what, ok, val in raw(t, out, st[t]):
            check(ok, '%s %s: %s (read straight from the save)' % (k, t, what), val)
        other = [hex(ids[n]) for n in range(len(ids)) if s1[n] != s2[n] and ids[n] not in WRITERS[t][1]]
        check(ids == ids2 and not other, '%s %s: every other section is byte for byte the same' % (k, t), other)
        check(T._facts(M, b) == T._facts(M, out), '%s %s: story, Wyman\'s cars and the trophy marks as before' % (k, t))
        check(all(now[x]['state'] == 'done' for x in st if st[x]['state'] == 'done')
              and all(now[x]['given'] == st[x]['given'] for x in st), '%s %s: no other trophy is undone' % (k, t))
        own = {'top_fun': 'drones', 'earn_cash_not_kudos': 'races'}.get(t)
        u, v = unlocks(b), unlocks(out)
        check(all(dict(M.act.UNLOCKS)[M.act.UNLOCK_NAME[q]] == own for q in v if v[q] != u.get(q)), '%s %s: opens no other line\'s menu entries' % (k, t), [M.act.UNLOCK_NAME[q] for q in v if v[q] != u.get(q)])
        if t == GT:
            f = M.fog.read(out)
            covered = [x['name'] for x in f['namedRegions'] if not x['revealed']]
            check(covered == [st[t]['place']] and f['regions'] == 889 - st[t]['leaves'] == now[t]['value'] and f['visited'] == 51, '%s: one named region stays covered and is the one it names' % k, (covered, f['regions'], st[t]))
        a, z = rows(b), rows(out)
        check(not [1 for q in a if q not in z] and not [q for q, v in a.items() if type(v) in (int, float) and z[q] < v],
              '%s %s: no stat goes away or goes down' % (k, t))
        check(bool(money.scan(out)['items']), '%s %s: the editor reads the save' % (k, t))
        check(settle(out, [t]), '%s %s: a second run changes nothing' % (k, t))
    part('   %s' % k)
check(all(done_alone.values()), 'every trophy was really set on at least one save', done_alone)

part('D. all together')
ALL, PLAT = {}, {}
for k, b in SOME.items():
    ids = can(b)
    out, log = T.apply(b, ids)
    ALL[k] = out
    s = states(out)
    check(all(is_set(s[t]) for t in ids) and len(log) == sum(not is_set(states(b)[t]) for t in ids), k + ': all %d read as set' % len(ids))
    p, all11 = s[P], all(by_progress(s[t]) for t in T.IDS)
    check(p['given'] == states(b)[P]['given'] and p['state'] == ('done' if p['given'] is True and all11 else 'partial' if p['given'] is True else 'none'),
          k + ': after them the Platinum is done only when it is marked and the 11 are done', (p['given'], p['state'], [t for t in T.IDS if not by_progress(s[t])]))
    PLAT.setdefault(p['state'], []).append(k)
    check(len(ids) >= 10 and (len(ids) == 11 or code(T.apply, b, list(T.IDS))[0] == 'map_open'), k + ': 11, or 10 with the map open')
    check(settle(out, None), k + ': a second run changes nothing')
    check(T.apply(b, list(reversed(ids)))[0] == out, k + ': the order they are picked in does not matter')
    st, r = stats(out), M.chal.read(out)
    check(all(c['counter'] == c['done'] for c in r['categories']) and st.value('challengescompleted') == r['done'],
          k + ': every challenge counter is its number of complete challenges', [(c['key'], c['counter'], c['done']) for c in r['categories']])
    med = M.med.read(out)['meditation']
    check(med['done'] == 18 and med['counters']['unique'] >= 18 and med['counters']['total'] >= 18, k + ': 18 meditation spots, counters in step', med['counters'])
    check(st.value(T.ARCADE_DONE, 0, T.ARCADE_ANY) == sum(bool(st.value('completed', 0, g)) for g, _ in M.act.ARCADE), k + ': finished arcade games, counter in step')
    check(abs(st.value(*M.check.OVERALL) - stats(T.apply(out, ids)[0]).value(*M.check.OVERALL)) < 1e-9 and 0 < st.value(*M.check.OVERALL) <= 100,
          k + ': the completion stays between 0 and 100', st.value(*M.check.OVERALL))
if not QUICK:                                              # the saves with their own 54 marks: the map open keeps it from done
    check(PLAT.get('done') and PLAT.get('partial') and all(next(x for x in READ[k]['trophies'] if x['id'] == GT).get('blocked') == 'mapopen' for k in PLAT['partial']),
          'all 11 on the saves with their own marks: the Platinum done on %s; not on %s (the map open: The Goodtime State cannot be set)'
          % (', '.join(PLAT.get('done', [])), ', '.join(PLAT.get('partial', []))), PLAT)

part('E. with the features that touch the same data')
POL = app.money_policy()
KINDS = {'medals': ('the_shootist',), 'activities': ('the_shootist', 'top_fun', 'earn_cash_not_kudos'), 'stunts': ('cunning_stunts',),
         'uniquecars': (), 'fog': (), 'trophyset': (), 'explore': ('cunning_stunts', 'top_fun', 'earn_cash_not_kudos')}
used = {k: 0 for k in KINDS}


def changes(b, kind):
    out = []
    for i in money.scan(b, POL)['items']:
        if i['kind'] == kind and not i.get('locked') and i.get('max') is not None and i['value'] < i['max']:
            out.append({'src': i.get('src', 'inv'), 'inv': i['inv'], 'idx': i['idx'], 'value': i['value'], 'newValue': i['max']})
    return out


for k in (x for x in ('save05', 'save06', 'save08') if x in SOME):
    b = DATA[k]
    for kind, gives in KINDS.items():
        ch = changes(b, kind)
        if not ch:
            continue
        used[kind] += 1
        first, _ = money.patch(b, ch, POL)
        st = states(first)
        check(all(st[t]['state'] == 'done' for t in gives), '%s %s: gives %s' % (k, kind, ', '.join(gives) or 'no trophy of the list'), [(t, st[t]['state'], st[t]['value']) for t in gives])
        if kind == 'fog':
            check(st[GT].get('blocked') == 'mapopen' and code(T.apply, first, [GT]) == ('map_open', by[GT].name), '%s fog: the map card opens it all: The Goodtime State says so and refuses' % k, st[GT])
        have = [t for t in can(first) if is_set(st[t])]
        if have:
            check(T.apply(first, have) == (first, []), '%s %s: what it did is not done twice' % (k, kind), have)
        ids = can(first)
        both, log = T.apply(first, ids)
        s2 = states(both)
        check(all(is_set(s2[t]) for t in ids) and not set(have) & {x['id'] for x in log}, '%s %s, then all 11: all done' % (k, kind))
        check(not changes(both, kind), '%s %s: the trophies undo nothing of it' % (k, kind), changes(both, kind)[:2])
        later = changes(ALL[k], kind)                      # the other way round: the feature on a save with the trophies
        if later:
            o, _ = money.patch(ALL[k], later, POL)
            s3 = states(o)
            left = [t for t in T.IDS if t != GT or kind != 'fog']     # the map card opens the region left for the player
            check(all(is_set(s3[t]) for t in left), '%s: all 11, then %s: all still done' % (k, kind), [(t, s3[t]['value'], s3[t]['of']) for t in left if not is_set(s3[t])])
        else:
            check(True, '%s: all 11, then %s: nothing left to do' % (k, kind))
    for kinds in (list(KINDS), [x for x in KINDS if x != 'fog']):      # every older card in one Prepare, then the trophies
        ch = [c for kind in kinds for c in changes(b, kind)]
        first, _ = money.patch(b, ch, POL)
        ids = can(first)
        both, log = T.apply(first, ids)
        s2, f = states(both), 'fog' in kinds
        check(len(ids) == (10 if f else 11) and all(is_set(s2[t]) for t in ids) and settle(both, ids), '%s: all older cards%s, then all %d: all set' % (k, '' if f else ' but the map', len(ids)), [(t, s2[t]['value']) for t in ids if not is_set(s2[t])])
        check(not [c for kind in kinds for c in changes(both, kind)], '%s: nothing of the older cards%s is undone' % (k, '' if f else ' but the map'))
    part('   %s' % k)
check(all(used.values()), 'every one of these features was really used', used)

part('F. against what the game writes')
# the rows of a save the game wrote with one finished arcade game (two separate playthroughs): count of finished 1, "any"
# started and finished true, the finished game started; and every game started is counted
for k, o in ((k, T.apply(b, ['stick_fiddler'])[0]) for k, b in DATA.items()):
    s = stats(o)
    g = [(bool(s.value('started', 0, x)), bool(s.value('completed', 0, x))) for x, _ in M.act.ARCADE]
    check(sum(c for _, c in g) == s.value(T.ARCADE_DONE, 0, T.ARCADE_ANY) == 1 and all(a for a, c in g if c) and s.value('started', 0, T.ARCADE_ANY) is True
          and s.value('completed', 0, T.ARCADE_ANY) is True and s.value(T.ARCADE_STARTED, 0, T.ARCADE_ANY) >= sum(a for a, _ in g), k + ': Stick Fiddler: the shape of a finished game', g)
golds = M.gold.read(T.apply(DATA['save06'], ['the_shootist'])[0])
check(golds['gold'] == golds['all'] == 42, 'The Shootist: the 42 game-earned golds of range_medals.json', golds.get('gold'))
fogged = M.fog.read(T.apply(DATA['save06'], ['the_goodtime_state'])[0])
check(fogged['named'] == 51 and fogged['unknown'] == 0 and fogged['leaveDefault'], 'The Goodtime State: 51 of the 52 named regions, one left to walk into', fogged['regions'])
races, vaults = (states(T.apply(DATA['save06'], [t])[0])[t]['value'] for t in ('earn_cash_not_kudos', 'maximum_withdrawal'))
check((races, vaults) == (41, 13), 'the page says 41 races and 13 vaults: that is what is written', (races, vaults))
cars = states(T.apply(DATA['save06'], ['whip_it_good'])[0])['whip_it_good']
check(100 <= cars['value'] <= 200, 'Whip It Good: between the 100 it needs and the 200 of the checklist', cars['value'])

part('F2. Earn Cash, Not Kudos: what the races line can write')
LABELS = [p[2] for p in M.act.RACE_CONTENT]
line = lambda b: M.act.apply(b, {'lines': ['races'], 'level': 'full', 'unverified_ok': True})[1]
s6, s5 = states(DATA['save06']), states(DATA['save05'])
check(M.act._read_records(fl.Save(DATA['save06'])) is not None and not any(x['present'] for x in M.act._read_records(fl.Save(DATA['save06'])))
      and not any(e.get('what') == 'race_records' for e in line(DATA['save06'])), 'save06 has none of the race areas: the races line writes counters only')
check(s6['earn_cash_not_kudos']['proof'] == 'open' and s6['earn_cash_not_kudos']['note'] == 'onerace' and s6['top_fun']['proof'] == 'sg' and 'note' not in s6['top_fun'],
      'save06: Earn Cash says not proven, with the one-race note (not sg); Top Fun keeps sg', (s6['earn_cash_not_kudos']['proof'], s6['top_fun']['proof']))
_, l6 = T.apply(DATA['save06'], ['earn_cash_not_kudos'])
check(l6[0]['proof'] == 'open' and l6[0]['note'] == 'onerace' and l6[0]['skipped'] == LABELS, 'save06: its log shows the four race areas left out', l6)
rec5 = next(e for e in line(DATA['save05']) if e.get('what') == 'race_records')
_, l5 = T.apply(DATA['save05'], ['earn_cash_not_kudos'])
check(rec5['skipped'] and s5['earn_cash_not_kudos']['proof'] == 'open' and l5[0]['proof'] == 'open' and l5[0]['skipped'] == [dict((p[1], p[2]) for p in M.act.RACE_CONTENT)[n] for n in rec5['skipped']],
      'save05: the races line skips %s: not proven, the log names it' % rec5['skipped'], (l5, rec5))
real_races, keep = T._races, T._writers
try:                                                       # every race area there and every result written: sg
    T._races = lambda m, b: ([], True)
    T._writers = lambda m: dict(keep(m), earn_cash_not_kudos=(lambda x: (keep(m)['earn_cash_not_kudos'][0](x)[0], [{'what': 'race_records', 'added': {'x': 1}, 'ints': 0, 'skipped': []}]),
                                                              keep(m)['earn_cash_not_kudos'][1]))
    r5 = states(DATA['save05'])['earn_cash_not_kudos']
    _, l5 = T.apply(DATA['save05'], ['earn_cash_not_kudos'])
    check(r5['proof'] == 'sg' and 'note' not in r5 and l5[0]['proof'] == 'sg' and 'skipped' not in l5[0], 'a save with every race area, every result written: sg, no note', (r5, l5))
finally:
    T._races, T._writers = real_races, keep

part('G. refusals')
b = DATA['save06']
for bad in (None, [], 'the_shootist', [1], {}, [['x']]):
    check(code(T.apply, b, bad)[0] == 'unknown_trophy', 'ids %r: unknown_trophy' % (bad,))
check(code(T.apply, b, ['nope']) [0] == 'unknown_trophy', 'a trophy that is not in the list')
for x in L:
    if not x['settable']:
        check(code(T.apply, b, ['the_shootist', x['id']]) == ('not_settable', x['name']), x['id'] + ': not_settable, by name; the good one beside it is not written')
check(code(T.read, b'JSAV' + bytes(200))[0] == 'layout' and code(T.read, b'')[0] == 'layout' and code(T.read, b[:len(b) // 2])[0] == 'layout', 'not a save: layout')
need = {'cunning_stunts': None, 'the_shootist': 'shootingrangegoldmedals', 'top_fun': 'droneracesroutescompleted', 'earn_cash_not_kudos': 'uniqueraceswon',
        'stick_fiddler': T.ARCADE_DONE, 'positive_mental_attitude': M.med.UNIQUE[0], 'one_last_thing': 'challengescompleted'}
for t, name in need.items():
    if not name:
        continue
    h = fl.joaat(name) if isinstance(name, str) else name
    broken = with_stats(b, lambda x: re.sub(rb'(?<![0-9-])%d(?![0-9])' % h, b'195948557', x))    # the counter's name, renamed
    c = code(T.apply, broken, [t])
    check(c == ('layout', by[t].name), '%s without its counter: layout, by name' % t, c)
    r = code(T.read, broken)
    check(r[0] is None or r[0] == 'layout', '%s without its counter: the list reads or says layout' % t, r)
# a map section fog.py does not know: The Goodtime State reads unknown (not "the map is open") and says layout
def fogged(b, edit):
    s = fl.Save(b)
    t = s.text(M.fog.SEC)
    n = edit(t)
    assert n != t
    s.set_text(M.fog.SEC, n)
    return s.build()


def twice(t):
    e = re.search(rb'\{"%s":\d+,"%s":\d+\}' % (re.escape(M.fog.K_ID.encode()), re.escape(M.fog.K_TYPE.encode())), t)
    return t[:e.end()] + b',' + e.group(0) + t[e.end():]


v8 = fogged(b, lambda t: t.replace(b'"%s":9' % M.fog.K_VERSION.encode(), b'"%s":8' % M.fog.K_VERSION.encode(), 1))
for name, x, problem in (('dataVersion 8', v8, 'fog_version'), ('a region listed twice', fogged(b, twice), 'fog_repeat')):
    g = states(x)[GT]
    check(M.fog.read(x)['problem'] == problem and g['state'] == 'unknown' and 'blocked' not in g and g['value'] is None and not g.get('place'),
          'map section with %s: The Goodtime State reads unknown, not "the map is open"' % name, g)
    check(code(T.apply, x, [GT]) == ('layout', by[GT].name), 'map section with %s: layout, by name, nothing written' % name)
    check(code(T.apply, x, ['the_shootist', GT]) == ('layout', by[GT].name), 'map section with %s: with another trophy, still layout and nothing' % name)
keep = T._writers
for name, fake, want in (('a writer that raises', lambda x: (_ for _ in ()).throw(KeyError('x')), 'layout'),
                         ('a writer that changes nothing', lambda x: (x, []), 'failed'),
                         ('a writer that touches another section', lambda x: (M.fog.apply(M.gold.apply(x)[0], 'known')[0], []), 'verify_failed'),
                         ('a writer that does not finish the trophy', lambda x: (M.lines.apply(x, {'lines': ['races'], 'fillTimes': False})[0], []), 'verify_failed')):
    T._writers = lambda m, f=fake: dict(keep(m), the_shootist=(f, keep(m)['earn_cash_not_kudos'][1] if 'finish' in name else keep(m)['the_shootist'][1]))
    try:
        c = code(T.apply, b, ['the_shootist', 'stick_fiddler'])
        check(c[0] == want, name + ': ' + want + ', nothing comes back', c)
    finally:
        T._writers = keep

part('H. through the app')
made, real_import, real_find = [], app._import_slot, app._find_slot
slot = {'file': 'sdimg_SAVEDATASARC0001', 'dir': str(SAVES[0].parent), 'inner': 'save06.dat', 'items': [], 'accountId': '0'}
real_size = app._check_size
try:
    app._import_slot = lambda s, data, ch, *a, **k: made.append((data, ch))
    app._find_slot = lambda n: slot if n == slot['file'] else None
    app._check_size = lambda s, d: None
    check(app.trophies_read(slot['file']) == T.read(b), '/api/trophies: the list of the slot\'s save')
    try:
        app.trophies_read('nope')
        check(False, '/api/trophies: an unknown slot')
    except app.Fail as e:
        check(e.code == 'bad_slot', '/api/trophies: an unknown slot is bad_slot', e.code)
    app._patch_one(slot, [], trophies=['top_fun', 'stick_fiddler'])
    check(len(made) == 1 and made[0][0] == T.apply(b, ['top_fun', 'stick_fiddler'])[0] and made[0][1] == [{'kind': 'trophies', 'from': 0, 'to': 2}],
          'Prepare with trophies only: they are written, History names them', made and made[0][1])
    made.clear()
    gold = changes(b, 'medals')
    app._patch_one(slot, gold, trophies=['the_shootist'])
    check(made[0][0] == app.patch_save(b, gold, POL)[0] and [c['kind'] for c in made[0][1]] == ['medals'], 'Gold medals and The Shootist in one Prepare: the medals once', made and made[0][1])
    made.clear()
    for ids, want in ((['nope'], 'trophy_unknown_trophy'), (['trust'], 'trophy_not_settable'), ('x', 'trophy_unknown_trophy')):
        try:
            app._patch_one(slot, gold, trophies=ids)
            check(False, 'Prepare with %r' % (ids,))
        except app.Fail as e:
            check(e.code == want and not made, 'Prepare with %r: %s, nothing is written' % (ids, want), e.code)
    real_slots = app.STATE.get('slots')
    try:                                                   # job_patch: a normal save takes the trophies; the library editor's refuses them
        app.STATE['slots'] = [slot]
        app.job_patch(slot['file'], [], None, None, None, ['stick_fiddler'])
        check(len(made) == 1 and made[0][0] == T.apply(b, ['stick_fiddler'])[0] and made[0][1] == [{'kind': 'trophies', 'from': 0, 'to': 1}],
              'job_patch with trophies on a normal save: they are written', made and made[0][1])
        made.clear()
        for tr, want in ((['stick_fiddler'], 'bad_request'), (None, 'bad_slot')):
            try:
                app.job_patch(app.LIBEDIT_FILE, [], None, None, None, *([tr] if tr else []))
                check(False, 'job_patch on the library editor\'s save, trophies %r' % (tr,))
            except app.Fail as e:
                check(e.code == want and not made, 'job_patch on the library editor\'s save, trophies %r: %s, nothing written' % (tr, want), e.code)
    finally:
        app.STATE['slots'] = real_slots
    slot['inner'] = 'all.dat'
    real_bytes = Path.read_bytes
    try:
        Path.read_bytes = lambda p: ALL['save06'] if p.name == 'all.dat' else real_bytes(p)
        app._patch_one(slot, [], trophies=['the_shootist'])
        check(False, 'Prepare when it is done already')
    except app.Fail as e:
        check(e.code == 'no_change' and not made, 'Prepare when it is done already: no_change', e.code)
    finally:
        Path.read_bytes = real_bytes
finally:
    app._import_slot, app._find_slot, app._check_size = real_import, real_find, real_size
src = (HERE / 'app.py').read_text('utf-8')
check("if path == '/api/trophies':" in src and "job_patch(slot, changes, oe, pk, cp, tr, tt, bb, lp)" in src, 'app.py has the read endpoint and hands the ids to Prepare')
check("job_patch(LIBEDIT_FILE, changes, oe, pk, cp, tr, tt, bb, lp)" in src, 'the library editor\'s Prepare hands trophies on too (job_patch refuses them)')
locales = (HERE.parent / 'ui' / 'locales.js').read_text('utf-8')
check(all(locales.count('trophy_%s:' % c) == 10 for c in ('layout', 'map_open', 'verify_failed', 'failed', 'unknown_trophy', 'not_settable')), 'every code has its text in ten languages')
check(all(p.read_bytes() == DATA[p.stem] for p in SAVES), 'the test saves are as they were')

print('%d passed, %d failed (%.0f s); set alone %d times: %s' % (len(PASS), len(FAIL), time.time() - T0, tried, done_alone))
for f in FAIL:
    print('  FAILED:', f)
sys.exit(1 if FAIL else 0)
