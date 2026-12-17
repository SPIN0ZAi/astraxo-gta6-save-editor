"""1.2.7, the Completion package: Save Garage 1.63.1's Completion modules (engine/sgx, tools/vendor_savegarage.py
--update) and what engine/completion.py and engine/neon_medals.py offer with them. Every check runs on REAL saves of this
PC (read only, copies in memory; nothing is written back, nothing is sent anywhere) where the fault or the feature can be
seen there, and each check of a fault fails on the code of 1.2.6 (release-1.2.7, 82c8910).
Run: python -I -B -X utf8 engine/test_completion_127.py          (about 5 minutes)"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import money  # noqa: E402
import neon_medals  # noqa: E402
import completion as C  # noqa: E402
from sgx import (activities2, challenges, collectibles2 as c2, encounters, featurelib as fl, heistprep,  # noqa: E402
                 missions, rangerewards, reapply, socialposts, storyfixes, vehicles_compendium)

PASS, FAIL = [], []
T0 = time.time()
SESS = Path.home() / 'GTA6SaveEditor' / 'consoles'


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:400], flush=True)


def all_saves():
    """Every distinct decrypted story save of the console sessions on this PC (the folders that hold saves only)."""
    seen = {}
    for p in sorted(glob.glob(str(SESS / '*' / 'sessions' / '*' / 'dec' / 'sdimg_SAVEDATASARC*' / 'SARC*'))):
        try:
            b = Path(p).read_bytes()
        except OSError:
            continue
        if len(b) >= 100000 and b[:4] == b'JSAV':
            seen.setdefault(hashlib.sha1(b).hexdigest(), p)
    return sorted(seen.values())


def save(rel):
    """A save by its session and slot ('20261204-224442/SARC0000'), from whichever console folder has it; None if gone."""
    sess, slot = rel.split('/')
    for p in glob.glob(str(SESS / '*' / 'sessions' / sess / 'dec' / ('sdimg_SAVEDATA' + slot) / slot)):
        return Path(p).read_bytes()
    return None


def sections(b):
    ents, secs, *_ = money._load(b)
    return {e[0] & 0xffffffff: s for e, s in zip(ents, secs)}


def changed(a, b):
    """The sections (hex) whose bytes differ between two saves of the same layout."""
    sa, sb = sections(a), sections(b)
    return sorted('%08x' % h for h in sa if sa[h] != sb.get(h)) if list(sa) == list(sb) else ['layout']


def refused(fn, code=None):
    try:
        fn()
    except Exception as e:
        return code is None or str(e) == code or getattr(e, 'part', None) == code
    return False


def coll_pick(cats, **more):
    return {'collectibles': dict({'categories': list(cats), 'card_items': 'skip', 'watch_items': 'skip'}, **more)}


def entry(b, table, key):
    tabs = c2._tables(fl.Save(b).text(c2.SEC))
    return c2._entry(tabs, table, tabs[table]['pos'][key][0])


S1 = '20261204-224442/SARC0000'      # Chapter 3, the Dumpster Lawyer's two records never end, cards mostly unfound
S_SWEPT = '20261125-111950/SARC0002'  # all 480 cards marked by a bulk edit, no set counted, Kenton's missions waiting
S_RANGE = '20261207-023650/SARC0004'  # five range pools the game made, 0 of 4 won each


# ---------------------------------------------------------------- 1. the copy of 1.63.1 itself
def vendored():
    head = 'bdf5ee11473d'
    for m in ('activities2', 'carddata', 'challenges', 'collectibles2', 'completiondata', 'rangerewards', 'reapply',
              'socialposts', 'textlabels', 'vehicles_compendium', 'encounters', 'missions', 'missionbios', 'progexport'):
        txt = (HERE / 'sgx' / (m + '.py')).read_text(encoding='utf-8')
        check(head in txt.split('\n', 3)[1], 'sgx/%s.py is Save Garage 1.63.1 (bdf5ee11)' % m)
    src = (HERE / 'sgx' / 'SOURCE.txt').read_text(encoding='utf-8')
    check('--update' in src and 'bdf5ee11473de15ad15945500dda6b21f650323a Version 1.63.1' in src and 'encounters.py' in src,
          'SOURCE.txt names the 1.63.1 modules')
    check(not (HERE / 'sgx' / 'missionbios_gtabase.py').exists(), 'no GTABase text is copied (the owner\'s rule)')
    # the tool: refuses a module whose newer copy needs a name the engine/sgx copies lack, and writes nothing then
    repo = HERE.parent.parent / 'sg-read' / 'repo'
    if not (repo / 'engine' / 'gungear.py').exists():
        check(False, 'the Save Garage 1.63.1 clone is there for the tool check', repo)
        return
    tmp = Path(tempfile.mkdtemp(prefix='vt127-'))
    try:
        (tmp / 'tools').mkdir()
        shutil.copy(HERE.parent / 'tools' / 'vendor_savegarage.py', tmp / 'tools')
        shutil.copytree(HERE / 'sgx', tmp / 'engine' / 'sgx', ignore=shutil.ignore_patterns('__pycache__'))
        before = {p.name: p.read_bytes() for p in (tmp / 'engine' / 'sgx').iterdir() if p.is_file()}
        r = subprocess.run([sys.executable, '-I', '-B', str(tmp / 'tools' / 'vendor_savegarage.py'), '--update', 'gungear', str(repo),
                            'bdf5ee11473de15ad15945500dda6b21f650323a Version 1.63.1'], capture_output=True, text=True)
        after = {p.name: p.read_bytes() for p in (tmp / 'engine' / 'sgx').iterdir() if p.is_file()}
        check(r.returncode != 0 and 'items.kit_max' in (r.stderr + r.stdout) and before == after,
              'vendor tool --update refuses gungear (needs items.kit_max) and writes nothing', r.stderr[-300:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- 2. the faults
def books():
    """Books and comics (cd159618, #384): the magazines pick marks the 12 MAGAZINE_BOOKS keys too."""
    b = save(S1)
    nb, _ = C.apply(b, coll_pick(['magazines']))
    keys = getattr(c2, 'MAGAZINE_BOOKS', ())
    check(len(keys) == 12 and all(entry(nb, 'U', k)[:2] == (1, 5) for k in keys if k in c2._tables(fl.Save(nb).text(c2.SEC))['U']['pos']),
          'magazines pick: the 12 books and comics are found (1, 5) like the magazines', len(keys))
    r = C.read(nb)['collectibles']
    mag = next(c for c in r['categories'] if c['key'] == 'magazines')
    check(mag['found'] == mag['entries'] == 24 and mag.get('notIdentified') == 3, 'magazines: 24 of 24 identified found, 3 still unidentified', mag)
    nb2, _ = C.apply(b, coll_pick(['magazines', 'bookswaps'], experimental=['bookswaps']))
    line = next(x for x in C.read(nb2)['checklist']['lines'] if x['key'] == 'magazines')
    check(line['value'] >= 30 or line.get('percent', 0) >= 100, 'magazines with the book swaps: the line reaches 30 of 30', line)


def nopaws():
    """No Paws Clause read done after a rescue, before its aftermath (8fef0019, #373): the shape of the reporter's save."""
    m = next(x for x in socialposts.MISSABLES if x['key'] == 'noPawsClause')
    tags = (socialposts.NP_TAG, socialposts.NP_RESCUED_TAG)
    st, ev = socialposts._missable_state(m, (3, 0), set(), set(), set(), (None, None), set(tags))
    check(st == 'done' and ev[0] == 'tags', 'No Paws Clause: both rescue tags read done', (st, ev))
    st1, _ = socialposts._missable_state(m, (3, 0), set(), set(), set(), (None, None), {tags[0]})
    check(st1 != 'done', 'No Paws Clause: the "over" tag alone stays not done (a kill writes it too)', st1)


def card_names():
    check(c2.CARD_SHOWN.get(0x0343c784) == 'Zaria “RI RI” Luckett (1 of 3)' and c2.CARD_SHOWN.get(0x092176f0) == 'Meghan (1 of 3)',
          'card names: the names the game\'s Collections menu shows (510af3c8, #403)')


def range_cheats():
    """Range gold unlocks Max Ammo, Infinite Ammo and No Reload (20b46b4a, #366): the Completion line and the Money tab."""
    b = save(S_RANGE)
    for name, nb in (('Completion shooting ranges', C.apply(b, {'activities2': {'lines': ['shootingranges'], 'level': {'shootingranges': 'full'}}})[0]),
                     ('Money tab Gold medals', neon_medals.apply(b)[0])):
        sr = next(l for l in activities2.read(nb)['lines'] if l['key'] == 'shootingranges')
        cheats = (sr.get('cheats') or {}).get('items') or []
        check(len(cheats) == 3 and all(c['unlocked'] for c in cheats), '%s: the three range cheats unlocked' % name, cheats)
        recs = [r for r in sr.get('records') or [] if isinstance(r, dict) and r.get('present')]
        check(recs and all(r['won'] == r['known'] for r in recs), '%s: every range pool the game made reads all won' % name, recs)
    # the Money tab write changes only what it may
    nb, log = neon_medals.apply(b)
    check(set(changed(b, nb)) <= {'0635cbd9', 'ba7a26ca', '3000010d', '6df5d2cf', '7f587594'} and log['records']['pools'] == 5
          and log['cheats'] == ['Max Ammo', 'Infinite Ammo', 'No Reload'], 'Money tab Gold medals: stats, range pools, unlock lists and cheats only', (changed(b, nb), log))
    # the trophy page's The Shootist runs the same write: it may change those sections now (engine/trophies.py)
    import trophies
    nt, _ = trophies.apply(b, ['the_shootist'])
    check(nt == nb, 'Trophies: The Shootist writes the same golds, records and cheats')
    # a save without any range pool: the stats alone, as before, no records to add
    b2 = save(S1)
    nb2, log2 = neon_medals.apply(b2)
    check(log2['records']['pools'] == 0 and neon_medals.read(nb2)['state'] == 'open', 'Money tab Gold medals: a save without range pools still gets its 42 golds', log2)


def compendium_keys():
    """The vehicle keys the game writes for four base models (d95888e1, #437)."""
    check(vehicles_compendium.key_of('calder') == fl.joaat('cb69') and vehicles_compendium.key_of('transgressor') == fl.joaat('transgresso'),
          'vehicle compendium: calder and transgressor use the game\'s own keys')


def kenton_gate():
    """Kenton's treasures held until his missions are done (cd159618): his gate and ours (money.kenton_held) agree."""
    b = save(S_SWEPT)
    g = c2.kenton_gate(fl.Save(b))
    ents, secs, *_ = money._load(b)
    held = money.kenton_held(ents, secs)
    check(g['open'] is False and held, 'Kenton: both gates shut on a save without his missions', g)
    check(refused(lambda: c2.apply(b, {'categories': ['kenton'], 'experimental': ['kenton']}), 'kenton_missions'),
          'Kenton: his own write refuses the treasures while the missions wait')


def card_sets():
    """Don't Touch My Deck (#121, #403, #453, #482): one player per set left on the map, and the sets put back."""
    b = save(S1)
    pick = coll_pick(['cards'], card_items='give', card_character='lucia', cards='sets_but_one', experimental=['cardsets'])
    nb, log = C.apply(b, pick)
    left = next(x for x in log if x.get('step') == 'card_sets_left_open' or x.get('what') == 'card_sets_left_open')
    teams = [t for t in left.get('teams', []) if t.get('player')]
    tabs = c2._tables(fl.Save(nb).text(c2.SEC))
    open_left = all(not any(c2._entry(tabs, 'I', tabs['I']['pos'][k][0])) for t in teams
                    for k in c2.CARDS if c2.CARD_TEAM[k] == t['team'] and c2.CARD_PLAYER[k] == t['player'])
    check(len(teams) >= 15 and open_left, 'card sets: one player per set stays never found (%d sets)' % len(teams))
    check(refused(lambda: C.apply(b, coll_pick(['cards'], cards='sets_but_one'))), 'card sets: refused without its experiment and the pocket')
    s = save(S_SWEPT)
    back = {'collectibles': {'categories': [], 'repair': ['cards_back'], 'card_sets': ['joh', 'panic'], 'experimental': ['cardsback']}}
    ns, slog = C.apply(s, back)
    x = next(l for l in slog if l.get('step') == 'card_sets_back' or l.get('what') == 'card_sets_back')
    check(x['reset'] == 4 and 'Zaria “RI RI” Luckett (1 of 3)' in x['sets'][0]['cards'], 'cards back: JOH (3 of Zaria) and Panic (1) back, with the shown names', x)
    check(changed(s, ns) and C.apply(ns, back)[0] == ns, 'cards back: a second run changes nothing')
    check(refused(lambda: C._coll_verify(s, ns, {'collectibles': dict(back['collectibles'], card_sets=['joh'])})),
          'cards back: our check refuses a card reset the pick did not ask for')
    check(refused(lambda: C.apply(s, {'collectibles': {'categories': ['cards'], 'card_items': 'skip', 'repair': ['cards_back'],
                                                         'card_sets': ['joh'], 'experimental': ['cardsback']}})), 'cards back: not together with marking the cards')


def stunt_ticks():
    """His stunt challenges on the map (#231): completionstate 3 for the jumps and par times, only when asked."""
    b = save(S1)
    plain, _ = C.apply(b, {'stunts': {'groups': ['jumps', 'base']}})
    tick, _ = C.apply(b, {'stunts': {'groups': ['jumps', 'base'], 'options': {'challenges': True, 'basePar': True}}})
    g0 = {g['id']: g for g in C.read(plain)['stunts']['groups']}
    g1 = {g['id']: g for g in C.read(tick)['stunts']['groups']}
    check(g0['jumps']['doneExtra'] < g0['jumps']['count'] and g1['jumps']['doneExtra'] == g1['jumps']['count'] and g1['base']['doneExtra'] == g1['base']['count'],
          'stunt ticks: every jump and base jump ticked with the options, not without', (g0['jumps'], g1['jumps']))
    check(refused(lambda: C.apply(b, {'stunts': {'groups': ['bridges'], 'options': {'challenges': True}}}), 'bad_request'),
          'stunt ticks: an option for a type without one is refused')
    check(not reapply.check(tick).get('stuntTicks') and 'stuntTicks' not in C.NOT_AGAIN, 'stunt ticks: Apply again is offered and then not again')


def single_challenges():
    b = save(S1)
    r = challenges.read(b)
    ids = [q['id'] for c in r['categories'] for q in c.get('challenges', []) if not q['done']][:2]
    nb, _ = C.apply(b, {'challenges': {'challenges': ids}})
    done = {q['id'] for c in challenges.read(nb)['categories'] for q in c.get('challenges', []) if q['done']}
    was = {q['id'] for c in r['categories'] for q in c.get('challenges', []) if q['done']}
    check(done - was == set(ids), 'challenges one by one: exactly the two picked are done', (ids, done - was))


def course_medals():
    b = save(S1)
    sr = next(l for l in activities2.read(b)['lines'] if l['key'] == 'shootingranges')
    cid = sr['items'][0]['id']
    nb, _ = C.apply(b, {'activities2': {'lines': ['shootingranges'], 'level': {'shootingranges': 'full'}, 'medals': {cid: 'gold'}}})
    it = {i['id']: i for i in next(l for l in activities2.read(nb)['lines'] if l['key'] == 'shootingranges')['items']}
    check(it[cid]['medal'] == 4 and sum(1 for i in it.values() if i['medal'] == 4) == 1, 'course medals: one course to gold, only it', it[cid])
    check(refused(lambda: C.apply(b, {'activities2': {'lines': ['shootingranges'], 'level': {'shootingranges': 'full'}, 'medals': {cid: 'silver'}}})),
          'course medals: silver is refused without the experiment')


def street_encounters():
    """His encounters.py (#193 Xbox, #412 PS5): only the never-ending ExpireTimes of the family picked go to 0."""
    for rel, fam in ((S1, '3a4319f1'), ('20261203-214141/SARC0001', '8cb946ac')):
        b = save(rel)
        if b is None:
            check(False, 'street encounters: the save %s is on this PC' % rel)
            continue
        f0 = next(f for f in encounters.read(b)['families'] if f['id'] == fam)
        nb, log = C.apply(b, {'encounters': {'experimental': True, 'families': [fam]}})
        f1 = next(f for f in encounters.read(nb)['families'] if f['id'] == fam)
        others0 = [f for f in encounters.read(b)['families'] if f['id'] != fam]
        others1 = [f for f in encounters.read(nb)['families'] if f['id'] != fam]
        check(f0['never'] > 0 and f1['never'] == 0 and f1['free'] == f0['free'] + f0['never'] and others0 == others1
              and changed(b, nb) == ['%08x' % encounters.SEC], 'street encounters %s: its %d never-ending records free, only the Cooldowns section' % (f0['name'], f0['never']), (f0, f1, changed(b, nb)))
        check(C.apply(nb, {'encounters': {'experimental': True, 'families': [fam]}})[0] == nb, 'street encounters %s: a second run changes nothing' % f0['name'])
        check(refused(lambda: C.apply(b, {'encounters': {'families': [fam]}}), 'experimental_off'), 'street encounters: refused without the experiment')
    check(refused(lambda: C.apply(save(S1), {'encounters': {'experimental': True, 'families': ['6a20753b']}})), 'street encounters: an untested family is refused')


def range_rewards():
    found = None
    for p in all_saves():
        b = Path(p).read_bytes()
        try:
            r = rangerewards.read(b)
        except Exception:
            continue
        if r.get('gold') == 42 and r.get('missing'):
            found = b
            break
    if found is None:
        check(False, 'range rewards: a save with gold everywhere and rewards missing is on this PC')
        return
    nb, log = C.apply(found, {'rangeRewards': {'experimental': True, 'give': 'all'}})
    check(rangerewards.read(nb)['missing'] == 0, 'range rewards: all given on a save with gold on every course', rangerewards.read(nb))
    check(refused(lambda: C.apply(save(S1), {'rangeRewards': {'experimental': True, 'give': 'all'}})), 'range rewards: refused before gold on every course')


def awards():
    b = save(S1)
    a0 = challenges.read_awards(b)
    nb, _ = C.apply(b, {'awards': {'awards': 'all'}})
    a1 = challenges.read_awards(nb)
    check(a0['done'] < a0['of'] and a1['done'] == a1['of'] and changed(b, nb) == ['%08x' % challenges.SEC], 'profile awards: all set, only the challenge section changes', (a0['done'], a1['done'], changed(b, nb)))


def heist_intel():
    """Monty's intel (#13, PS5-tested by a player): on a game-written save with his intel, the record taken out in
    memory gives a save in the no-intel state; the fix must give back exactly the game's bytes."""
    tested = 0
    for p in all_saves():
        b = Path(p).read_bytes()
        try:
            s = fl.Save(b)
            t = s.text(heistprep.SEC)
            lst, recs, active = heistprep._records(t)
        except Exception:
            continue
        hit = [r for r in recs if (r[0], r[1]) == (heistprep.BANK, heistprep.INTEL)]
        if len(hit) != 1:
            continue
        a, z = hit[0][2]
        if t[a - 1:a] != b',':
            continue
        s.set_text(heistprep.SEC, t[:a - 1] + t[z:])
        cut = s.build()
        r = heistprep.read(cut)
        if not (r.get('intel') or {}).get('canAdd'):
            continue
        nb, log = C.apply(cut, {'heistPrep': {'intel': True}})
        check(nb == b, 'Monty\'s intel: the fix writes back exactly the game\'s own record (%s)' % Path(p).parts[-5], changed(b, nb))
        tested += 1
        if tested >= 3:
            break
    check(tested >= 1, 'Monty\'s intel: tried on game-written saves of this PC', tested)


def raul():
    """The Raul fix is offered only on a stuck save; on the saves of this PC it is never offered (none is stuck)."""
    states = set()
    for p in all_saves()[::5]:
        try:
            f = storyfixes.read(Path(p).read_bytes())['fixes'][0]
        except Exception:
            continue
        states.add((f['state'], f['canFix']))
    check(states and all(not can for st, can in states if st != 'stuck'), 'Raul: not offered on any save that is not stuck', states)
    b = save(S1)
    check(refused(lambda: C.apply(b, {'storyFixes': {'raulCall': True}})), 'Raul: refused on a save that is not stuck')


def optional_tasks():
    for p in all_saves()[::7]:
        b = Path(p).read_bytes()
        try:
            from sgx import sidemissions
            off = [t['id'] for t in sidemissions.read(b)['tasks'] if t['state'] == 'offered']
        except Exception:
            continue
        ok = []
        for i in off:                           # his own check refuses some tasks on some saves (a stat it can't match):
            try:                                # then nothing is written; the ones it takes are what the page sends
                sidemissions.apply(b, {'experimental': True, 'tasks': [i]})
                ok.append(i)
            except Exception:
                check(refused(lambda: C.apply(b, {'sidemissions': {'experimental': True, 'tasks': [i]}})), 'optional tasks: one his check refuses is refused here too')
        if len(ok) >= 2:
            nb, log = C.apply(b, {'sidemissions': {'experimental': True, 'tasks': ok[:2]}})
            st = {t['id']: t['state'] for t in sidemissions.read(nb)['tasks']}
            check(all(st[i] == 'done' for i in ok[:2]), 'optional tasks: the two picked are recorded done', [st[i] for i in ok[:2]])
            check(refused(lambda: C.apply(b, {'sidemissions': {'tasks': ok[:1]}})), 'optional tasks: refused without the experiment')
            return
    check(False, 'optional tasks: a save with a task on offer is on this PC')


def missions_export():
    saves = all_saves()
    bad = []
    for p in saves[::9]:
        b = Path(p).read_bytes()
        try:
            r = missions.read(b)
            if not r.get('chapters'):
                bad.append(p)
        except Exception as e:
            bad.append('%s %r' % (p, e))
    check(not bad, 'missions: read on every sampled save', bad[:3])
    b = save(S1)
    for fmt in ('json', 'csv'):
        x = C.export(b, fmt, '1.2.7')
        txt = x['text']
        check(x['name'].startswith('astra-xo-progress-') and x['name'].endswith('.' + fmt) and 'GTA6SaveEditor' not in txt and 'SARC' not in txt
              and 'BC33296FC6A8' not in txt and 'consoles' not in txt, 'export %s: a plain file name, nothing of the PC or the console in it' % fmt)
    doc = json.loads(C.export(b, 'json', '1.2.7')['text'])
    ck = C.read(b)['checklist']
    want = round(ck['overall'].get('stored') if ck['overall'].get('stored') is not None else ck['overall']['computed'], 2)
    check(doc['app']['name'] == 'Astra XO' and doc['overall']['percent'] == want and len(doc['items']) > 1000 and not doc['missing'],
          'export json: our name, the 100% figure of the tab, every part', (doc['app'], doc['overall'], doc['missing']))
    check(refused(lambda: C.export(b, 'xml')), 'export: another format is refused')


def apply_again():
    """What the vendored reapply offers on a save the old Completion completed (the range cheats come back as due)."""
    b = save(S_RANGE)
    old_gold = neon_medals._plan  # noqa: the stats-only gold, as 1.2.6 wrote it
    nb, _ = C.apply(b, {'activities2': {'lines': ['shootingranges'], 'level': {'shootingranges': 'full'}}})
    check(not reapply.check(nb).get('shootingranges'), 'Apply again: the range line is not offered again after its write')


for fn in (vendored, books, nopaws, card_names, range_cheats, compendium_keys, kenton_gate, card_sets, stunt_ticks,
           single_challenges, course_medals, street_encounters, range_rewards, awards, heist_intel, raul, optional_tasks,
           missions_export, apply_again):
    t = time.time()
    try:
        fn()
    except Exception as e:
        import traceback
        traceback.print_exc()
        check(False, '%s ran' % fn.__name__, repr(e))
    print('%-20s %5.1fs' % (fn.__name__, time.time() - t), flush=True)
print('%d passed, %d failed in %.0fs' % (len(PASS), len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
