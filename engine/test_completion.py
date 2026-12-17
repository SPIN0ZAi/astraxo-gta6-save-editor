"""Completion tab (Trial, 2026-12-10, engine/completion.py; everything that writes is Save Garage's, engine/sgx).
Uses saves on this PC read only; nothing is written back, nothing is sent anywhere.
Run: python -I engine/test_completion.py [--saves=N] [--seed=N] [--only=4f30c1d9,...] [--repairs=N|all]
(a sample, default 8 saves; about 20 s each. The two collectible repairs: N saves of each kind, default 4; 'all' runs
them on every save that has something to undo)"""
import copy
import hashlib
import os
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import money  # noqa: E402
import completion as C  # noqa: E402
import save_doctor  # noqa: E402
from sgx import activities2, reapply, savedit  # noqa: E402

PASS, FAIL = [], []
ARG = dict(a[2:].split('=', 1) for a in sys.argv[1:] if a.startswith('--') and '=' in a)
T0 = time.time()


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:300], flush=True)


def saves():
    """The saves on this PC: only the folders of GTA6SaveEditor that hold saves, never the folder itself (config.json, with
    the GarlicSaves key, is there); .secrets is not even looked into, config.json is skipped by name."""
    seen = {}
    app = Path.home() / 'GTA6SaveEditor'
    for root in (app / 'consoles', app / 'swaplib', app / 'community', Path.home() / 'Documents' / 'GTA VI Saves', HERE / 'testdata'):
        for dp, dirs, fn in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d != '.secrets')
            for f in sorted(fn):
                if f == 'config.json':
                    continue
                p = Path(dp) / f
                try:
                    if p.stat().st_size >= 100000 and p.open('rb').read(4) == b'JSAV':
                        seen.setdefault(hashlib.sha1(p.read_bytes()).hexdigest(), p)
                except OSError:
                    pass
    return seen


def coll(*cats):
    exp = [c for c in cats if c in ('bookswaps', 'magazinestyles', 'flamingos')]
    return {'collectibles': dict({'categories': list(cats), 'card_items': 'skip', 'watch_items': 'skip'},
                                 **({'experimental': exp} if exp else {}))}


ONLY = [x for x in ARG.get('only', '').split(',') if x]
# what each button of the tab sends (his page's objects), and the checklist lines it must finish
PICKS = {
    'stunts': ({'stunts': {'groups': ['jumps', 'base', 'bridges']}}, ['stunts']),
    'animals': ({'compendium': {'groups': ['animals']}}, ['animals']),
    'weapons': ({'compendium': {'groups': ['weapons']}}, ['weapons']),
    'discovery': ({'discovery': {'categories': 'all'}}, []),
    'challenges': ({'challenges': {'categories': 'all'}}, ['challenges']),
    'cheats': ({'cheats': {'cheats': 'all'}}, []),
    'gyms': ({'gyms': {'gyms': 'all'}}, ['gyms']),
    'meditation': ({'activities': {'spots': 'all', 'character': 'lucia'}}, ['meditation']),
    'robberies': ({'robberies': {'lines': ['bankjobs', 'paydayloans', 'smashngrabs', 'stickups', 'vaults'], 'vaults': 'large'}},
                  ['bankjobs', 'paydayloans', 'smashngrabs', 'stickups', 'vaults']),
    'stores': ({'robberies': {'lines': ['convenience', 'liquor'], 'vaults': 'large'}}, []),
    'fencing': ({'fencing': {'lines': ['narcotics', 'jewelry', 'markedbills', 'vehicles'], 'character': 'lucia'}},
                ['narcotics', 'jewelry', 'markedbills', 'vehiclesfenced']),
    'hoops': ({'hoops': {'hoops': 'all', 'scored': True, 'county_counters': 'update'}}, ['hoops']),
    'vehicles': ({'vehicles': {'count': 'min'}}, ['vehicles']),
    'magazines': (coll('magazines', 'bookswaps'), []),
    'cards': (coll('cards'), ['cardsets']),
    'watches': (coll('watches', 'magazinestyles'), ['styles']),
    'flamingos': (coll('flamingos'), []),
}
ACTS = ['races', 'racechallenges', 'shootingranges', 'videogames', 'pool', 'minigolf', 'drones']


def act_pick(b, keys):
    """actPick of his page: 'full' where the line can be written whole, else the counter."""
    lines = {x['key']: x for x in activities2.read(b)['lines']}
    level = {k: 'full' if lines[k].get('confidence') in ('verified', 'tested', 'experimental') or reapply._can_raise(lines[k])
             else 'counter' for k in keys}
    return {'activities2': {'lines': list(keys), 'level': level, 'unverified_ok': any(
        level[k] == 'full' and lines[k].get('confidence') not in ('verified', 'tested') for k in keys)}}


def lines(b):
    from sgx import checklist
    return {x['key']: x for x in checklist.read(b, items=False)['lines']}


def fin(x):
    return bool(x.get('done')) or (x.get('percent') or 0) >= 99.99


def findings(b):
    """What Save Doctor finds (each check's numbers, its problems, the missions that can be stuck)."""
    d = save_doctor.scan(b, None)
    assert d['ok'] and d['checks'], d.get('error')
    return {'checks': d['checks'], 'problems': sorted(str(x.get('id') or x.get('key')) for x in d['problems']),
            'stuck': d.get('stuck'), 'missions': d.get('missions')}


def held_watches(r):
    """Watches of gang hideouts not cleared yet: marked found early, their hideout can never be finished, so his 1.56.0
    leaves them out of the pick (sgx/collectibles2.py HIDEOUT WATCHES) and the styles line stops that much short."""
    w = next(c for c in r['collectibles']['categories'] if c['key'] == 'watches')
    return sum(1 for x in w.get('hideouts') or [] if not x['taken'] and not x['found'])


def marks(r):
    """Records marked done and all there are, for the two lines whose records another tool may have marked: {line: (n, of)}."""
    a = next(t for t in r['compendium']['types'] if t['group'] == 'animals')
    return {'challenges': (r['challenges']['done'], r['challenges']['of']), 'animals': (a['discovered'], a['candidates'])}


def garments(b):
    """Money, clothes, guns and cars as our own scan counts them: no pick may touch them."""
    out = {}
    for x in money.scan(b)['items']:
        if x['kind'] in ('cash', 'bank', 'savings', 'clean', 'garments', 'wardrobe', 'gun', 'car', 'outfit', 'ammo', 'story'):
            out.setdefault(x['kind'], []).append((x.get('name'), x['value']))
    return {k: sorted(v, key=str) for k, v in out.items()}


def one(b, tag):
    r = C.read(b)
    check(not r['errors'] and all(r[k] is not None for k, _ in C.readers(b)), tag + ': every part is read', r['errors'])
    picks = {k: (p, ls) for k, (p, ls) in PICKS.items()}
    picks['activities'] = (act_pick(b, ACTS), ACTS)
    acts = {x['key']: x for x in r['activities2']['lines']}
    picks['bret'] = ({'activities2': {'lines': ['bret'], 'level': {'bret': 'full'}, 'unverified_ok': True}}, ['bret'])
    vc = r['activities2']['vc']['available']       # his page has no button for it on a save that has not got the race records
    if vc:
        picks['hit n run'] = ({'activities2': {'lines': ['vc'], 'level': {'vc': 'full'}, 'unverified_ok': True}}, [])
    below = [x['id'] for x in acts['shootingranges']['items'] if (x.get('medal') or 0) < 4]
    if len(below) > 3:
        picks['three courses'] = ({'activities2': {'lines': ['shootingranges'], 'level': {'shootingranges': 'full'},
                                                   'unverified_ok': False, 'courses': below[:3]}}, [])
    if any(e['key'] == 'collab1010' and e.get('canReoffer') for e in r['missedEvents']['events']):
        picks['missed'] = ({'missedEvents': {'collab1010': 'read'}}, [])
    before, mine, found = lines(b), garments(b), findings(b)
    held = held_watches(r)
    # another tool marked records and left the counter behind (the checklist says the two do not agree): his code marks the
    # records still missing and raises the counter by exactly those, so every record is done and the line stays short
    marked = marks(r)
    behind = {k for k in marked if r['checklist'] and next(x for x in r['checklist']['lines'] if x['key'] == k).get('itemsAgree') is False
              and not fin(before[k])}

    def short(after, want, now):
        """The wanted lines that are not finished; styles may stop short by exactly the held-back watches."""
        return {k: (after[k].get('value'), after[k].get('of')) for k in want if k in after and not fin(after[k])
                and not (k in behind and now[k][0] == now[k][1]
                         and round(after[k]['value'] - before[k]['value']) == now[k][0] - marked[k][0])
                and not (k == 'styles' and held and after[k]['of'] - after[k]['value'] <= held
                         and after[k]['value'] > before[k]['value'])}
    for name, (p, want) in picks.items():
        keep = copy.deepcopy(p)
        try:
            nb, log = C.apply(b, p)
        except money.SaveError as e:
            check(False, '%s: %s applies' % (tag, name), (str(e), getattr(e, 'part', ''), getattr(e, 'detail', '')))
            continue
        check(p == keep, '%s: %s leaves the pick as it was' % (tag, name))
        after = lines(nb)
        left = short(after, want, marks(C.read(nb)))
        check(not left, '%s: %s finishes its lines' % (tag, name), left)
        if name == 'watches':
            check(held_watches(C.read(nb)) == held, tag + ': watches of hideouts not cleared stay for the player')
        check(all((after[k].get('percent') or 0) >= (before[k].get('percent') or 0) - 0.01 for k in before),
              '%s: %s lowers no line' % (tag, name))
        check(garments(nb) == mine, '%s: %s leaves money, clothes, guns and cars alone' % (tag, name),
              [k for k, v in garments(nb).items() if v != mine.get(k)])
        check(C.apply(nb, p)[0] == nb, '%s: %s a second time changes nothing' % (tag, name))
    # everything at once, as one Prepare
    every = {}
    for name, (p, _) in picks.items():
        for part, choice in p.items():
            if part == 'activities2':             # one pick for the tab: every line, as his actPick builds it
                every[part] = act_pick(b, ACTS)[part]
                for k in ['bret'] + (['vc'] if vc else []):
                    every[part]['lines'].append(k)
                    every[part]['level'][k] = 'full'
                every[part]['unverified_ok'] = True
            elif part not in every:
                every[part] = copy.deepcopy(choice)
            else:
                for k in ('groups', 'lines', 'categories', 'experimental'):
                    if k in choice:
                        every[part][k] = list(every[part].get(k) or []) + choice[k]
    try:
        nb, log = C.apply(b, every)
        after = lines(nb)
        left = short(after, [k for _, ls in picks.values() for k in ls], marks(C.read(nb)))
        check(not left, tag + ': all at once finishes every line', left)
        check(findings(nb) == found, tag + ': Save Doctor finds nothing new after all at once', (found, findings(nb)))
        check(C.read(nb)['errors'] == {}, tag + ': every part still reads after all at once')
        check(money.scan(nb)['items'] and garments(nb) == mine, tag + ': all at once leaves the rest alone')
        pv = C.preview(b, every)
        check(pv['ok'] and abs(pv['overall']['percent'] if isinstance(pv['overall'], dict) and 'percent' in pv['overall'] else 0) >= 0
              and {x['key']: x['percent'] for x in pv['lines']} == {k: v.get('percent') for k, v in after.items()},
              tag + ': the preview shows what is written')
        # 1.2.7: the page offers Apply again for the stunt ticks and the range rewards too (no line of their own, so not in
        # the all-at-once pick): offered here, and after them nothing is left
        again = C.reapply(nb)
        check(not (set(again) - {'shootingranges', 'stuntTicks', 'rangeRewards'}), tag + ': nothing left to apply again', again)
        extra = {k: again[a]['choice'] for k, a in (('stunts', 'stuntTicks'), ('rangeRewards', 'rangeRewards')) if a in again}
        if extra:
            nb2, _ = C.apply(nb, extra)
            check(not (set(C.reapply(nb2)) - {'shootingranges'}), tag + ': after the stunt ticks and range rewards nothing is left to apply again', C.reapply(nb2))
        print('%s %.0f s, +%d bytes, %s' % (tag, time.time() - T0, len(nb) - len(b), pv['overall']), flush=True)
    except money.SaveError as e:
        check(False, tag + ': all at once applies', (str(e), getattr(e, 'part', ''), getattr(e, 'detail', '')))


def refusals(b):
    for name, p in {
            'nothing': {}, 'not a pick': [], 'an unknown part': {'money': 1}, 'optional tasks': {'tasks': {'count': 100}},
            'gang operations': {'gangs': {'count': 39}}, 'story fixes': {'storyFixes': {'raulCall': True}},
            'the stunt places alone': {'stuntDiscovery': ['jumps']}, 'raw stats': {'stats': [{'row': 1}]},
            'an unknown stunt type': {'stunts': {'groups': ['loops']}}, 'stunts twice': {'stunts': {'groups': ['jumps', 'jumps']}},
            'a stunt option': {'stunts': {'groups': ['jumps'], 'options': {}}},
            'unnamed map groups': {'discovery': {'categories': 'all', 'allow_unknown': True}},
            'map groups of things not found': {'discovery': {'categories': 'all', 'allow_collectible': True}},
            'vehicles through the compendium': {'compendium': {'groups': ['vehicles'], 'unverified_ok': True}},
            'the compendium vehicles alone': {'compendium': {'groups': ['vehicles']}},
            'weapons never seen': {'compendium': {'groups': ['weapons'], 'unverified_ok': True}},
            'a compendium with no group': {'compendium': {'ids': ['df411a45']}},
            'vehicles held back': {'vehicles': {'count': 'all', 'held': True}},
            # 1.2.7: card sets left one short are offered (test_completion_127); without their experiment or pocket, not
            'card sets left one short without their experiment': {'collectibles': {'categories': ['cards'], 'card_items': 'give', 'card_character': 'lucia',
                                                                                  'cards': 'sets_but_one'}},
            'card sets left one short without the pocket': {'collectibles': {'categories': ['cards'], 'card_items': 'skip',
                                                                            'cards': 'sets_but_one', 'experimental': ['cardsets']}},
            'card sets without the cards': {'collectibles': {'categories': ['magazines'], 'card_items': 'give', 'card_character': 'lucia',
                                                            'cards': 'sets_but_one', 'experimental': ['cardsets']}},
            'an experiment that is not offered': {'collectibles': {'categories': ['cards'], 'card_items': 'skip',
                                                                   'experimental': ['cardsets']}},
            'activity extras': {'activities2': {'lines': ['pool'], 'extras': ['unlocks']}}, 'cheat trackers': {'cheats': {'trackers': 'all'}},
            'a list for a part': {'gyms': ['all']},
            'a stunt option that is not one': {'stunts': {'groups': ['jumps'], 'options': {'x': True}}},
            'the scan targets': {'collectibles': {'categories': ['scantargets'], 'experimental': ['scantargets']}},
            'a collectibles repair': {'collectibles': {'categories': ['cards'], 'card_items': 'skip', 'repair': ['cards_back']}},
            'his card items repair': {'collectibles': {'categories': [], 'repair': ['card_items'], 'card_character': 'lucia'}},
            'a repair as a word': {'collectibles': {'categories': [], 'repair': 'wyman_shells', 'experimental': ['wymanshells']}},
            'a repair twice': {'collectibles': {'categories': [], 'repair': ['wyman_shells', 'wyman_shells'],
                                                'experimental': ['wymanshells']}},
            'a repair without its experiment': {'collectibles': {'categories': [], 'repair': ['hideout_watches']}},
            'a repair that is not a word': {'collectibles': {'categories': [], 'repair': [{}], 'experimental': ['wymanshells']}},
            'an experiment of a repair not picked': {'collectibles': {'categories': ['magazines'], 'experimental': ['hideoutwatches']}},
            'collectibles with nothing in it': {'collectibles': {'categories': []}},
            'stunt places through discovery': {'discovery': {'categories': ['07b59c95'], 'allow_stunt': True}},
            'a wrong robbery': {'robberies': {'lines': ['moon'], 'vaults': 'large'}}}.items():
        try:
            C.apply(b, p)
            check(False, 'refused: ' + name)
        except C.CompletionError as e:
            check(True, 'refused: ' + name)
            check(not p or C.preview(b, p)['ok'] is False, 'preview says no: ' + name)
        except Exception as e:
            check(False, 'refused with a code: ' + name, repr(e))


# ---- 2026-12-11: our own checks after the write, and his two undo repairs (sgx/collectibles2.py WYMAN'S SHELLS, HIDEOUT
# WATCHES), on real saves in memory
def coll_state(b):
    """(tables, stats, stamps, swept shells, hideout watches) of his collectibles section."""
    from sgx import collectibles2 as c2, featurelib as fl
    s = fl.Save(b)
    tabs = c2._tables(s.text(c2.SEC))
    st = fl.Stats(s.text(fl.STATS))
    stamps = c2._stamps(tabs)
    return tabs, st, stamps, [k for k in c2.WYMAN_SHELLS_ALL if c2._swept(tabs, 'U', k, stamps)], c2._hideout_watches(tabs, st, stamps)


def entries(tabs):
    from sgx import collectibles2 as c2
    return {n: [c2._entry(tabs, n, i) for i in range(c2.N_ENTRIES[n])] for n in ('U', 'I')}


def with_entries(b, todo):
    """b with entries of the unique table set in memory: {key: (timestamp, flags)}."""
    from sgx import collectibles2 as c2, featurelib as fl
    s = fl.Save(b)
    t = s.text(c2.SEC)
    tabs = c2._tables(t)
    edits = {}
    for k, (ts, fl_) in todo.items():
        i = tabs['U']['pos'][k & 0xffffffff][0]
        edits.setdefault(('U', c2.K_TIME), {})[i] = b'%d' % ts
        edits.setdefault(('U', c2.K_FLAGS), {})[i] = b'%d' % fl_
    s.set_text(c2.SEC, c2._write(t, tabs, edits))
    return s.build()


REP = {'wyman_shells': 'wymanshells', 'hideout_watches': 'hideoutwatches'}


def rpick(*names, cats=()):
    c = {'categories': list(cats), 'repair': list(names), 'experimental': [REP[n] for n in names]}
    if 'watches' in cats:
        c.update(watch_items='skip', card_items='skip')
    return {'collectibles': c}


def refused(fn, detail):
    try:
        fn()
        return False
    except C.CompletionError as e:
        return str(e) == 'verify_failed' and e.detail == detail


def blind(b):
    """Characters with weapons (our reader) that his reader can't read (a damaged inventory): every pick is refused."""
    from sgx import guns
    return C._armed(b) - set(guns.held_weapons(b))


def guard_units(b, tag):
    """Made-up "after" saves in memory: each thing the guard is for, alone, is refused; the save itself passes."""
    from sgx import collectibles2 as c2, featurelib as fl, guns
    if blind(b):
        check(refused(lambda: C._verify(b, b), 'weapons'), tag + ': weapons his reader cannot read are refused')
        BLIND.append(tag)
        return
    tabs, st, stamps, shells, hw = coll_state(b)
    E = entries(tabs)
    now = c2._save_time(fl.Save(b))
    unfound = lambda k: E['U'][tabs['U']['pos'][k & 0xffffffff][0]][1] not in (5, 7)
    C._verify(b, b)
    check(True, tag + ': the save checked against itself passes')
    cases = {'a Wyman shell': [k for k in c2.WYMAN_SHELLS_ALL if unfound(k)][:1],
             'a Wyman car': [k for k in c2.WYMAN.values() if unfound(k)][:1],
             'a hideout watch whose slot is not taken': [c2.WATCHES[h['watch']] for h in hw if not h['taken'] and not h['found']][:1]}
    # 2026-12-11: our gate (story and Wyman's five cars: money.SCAN_GATE, Save Garage's 'unidentified'), not 1.57.0's
    # default, which opens on the story alone; on such a save a scan key marked found is refused too
    if not c2.scan_gate(tabs, st, money.SCAN_GATE)['open']:
        cases['a scan family key with the gate shut'] = [k for k in c2.SCAN146 if unfound(k)][:1]
    for what, ks in cases.items():
        if ks:
            fake = with_entries(b, {ks[0]: (now, 5)})
            check(refused(lambda: C._verify(b, fake), 'collectibles'), '%s: the guard refuses %s marked found' % (tag, what))
            GUARD.add(what)
    found = [k for k in c2.MAGAZINES.values() if not unfound(k)] + [k for k in c2.WATCHES.values() if not unfound(k)]
    if found:
        fake = with_entries(b, {found[0]: (0, 0)})
        check(refused(lambda: C._verify(b, fake, rpick('wyman_shells', 'hideout_watches')), 'collectibles'),
              tag + ': the guard refuses a found entry put back that no repair resets')
        GUARD.add('lowered')
    keep = guns.held_weapons
    try:                                             # his reader can't read the inventory: no weapon would be checked
        guns.held_weapons = lambda x: {}
        check(not C._armed(b) or refused(lambda: C._verify(b, b), 'weapons'), tag + ': weapons that cannot be read are refused')
    finally:
        guns.held_weapons = keep
    check(not (C._armed(b) - set(guns.held_weapons(b))), tag + ': his reader reads every character with weapons')


GUARD = set()
BLIND = []
RAN = {'wyman_shells': [], 'hideout_watches': []}


def repairs(b, tag, shells, hw):
    """One save with something to undo: exactly his keys back, the counters, a second run, the readers."""
    from sgx import collectibles2 as c2
    if blind(b):                                     # a damaged inventory (his reader): refused, nothing written
        check(refused(lambda: C.apply(b, rpick('wyman_shells', 'hideout_watches')), 'weapons'), tag + ': a repair on a save whose weapons cannot be read is refused')
        BLIND.append(tag)
        return
    tabs, st, stamps, _, _ = coll_state(b)
    E, nc, sty = entries(tabs), st.value(c2.NC, 'collectibles'), c2._line(st, 'styles')['value']
    pos = lambda k: tabs['U']['pos'][k & 0xffffffff][0]
    for name, want in (('wyman_shells', {pos(k) for k in shells}),
                       ('hideout_watches', {pos(c2.WATCHES[h['watch']]) for h in hw if h['swept'] and not h['taken']})):
        if not want:
            continue
        p = rpick(name)
        try:
            nb, log = C.apply(b, p)
        except money.SaveError as e:
            check(False, '%s: %s applies' % (tag, name), (str(e), getattr(e, 'detail', '')))
            continue
        RAN[name].append(tag)
        t2, s2, _, _, _ = coll_state(nb)
        E2 = entries(t2)
        changed = {i for i in range(len(E['U'])) if E['U'][i] != E2['U'][i]}
        check(changed == want and all(E2['U'][i] == (0, 0) for i in want) and E['I'] == E2['I'],
              '%s: %s puts exactly the bulk-marked keys back to not found' % (tag, name), (sorted(changed ^ want)))
        n = len(want) if name == 'hideout_watches' else 0
        check(s2.value(c2.NC, 'collectibles') == (None if nc is None else nc - n) and c2._line(s2, 'styles')['value'] == (None if sty is None else sty - n),
              '%s: %s lowers the two counters by exactly %d' % (tag, name, n))
        if name == 'hideout_watches':
            stay = [h for h in hw if h['found'] and not (h['swept'] and not h['taken'])]
            check(all(E2['U'][pos(c2.WATCHES[h['watch']])] == E['U'][pos(c2.WATCHES[h['watch']])] for h in stay),
                  tag + ': a hideout key with its own time or a taken slot stays')
            KEPT.extend(stay)
        else:
            stay = [k for k in c2.WYMAN_SHELLS_ALL if pos(k) not in want and E['U'][pos(k)][1] in (5, 7)]
            KEPT.extend(stay)
        check(C.apply(nb, p)[0] == nb, '%s: %s a second time changes nothing' % (tag, name))
        check(money.scan(nb)['items'] and C.read(nb)['errors'] == C.read(b)['errors'], '%s: %s: our scan and his readers still read the save' % (tag, name))
        check(findings(nb) == findings(b), '%s: %s: Save Doctor finds nothing new' % (tag, name))
        if name == 'hideout_watches':                # the watches pick in the same request: untaken hideouts' keys stay not found
            try:
                wb, _ = C.apply(b, rpick(name, cats=['watches']))
                E3 = entries(coll_state(wb)[0])
                check(all(E3['U'][pos(c2.WATCHES[h['watch']])][1] not in (5, 7) for h in hw if not h['taken']),
                      tag + ': with the watches pick, the untaken hideouts keep their watches for the player')
            except money.SaveError as e:
                check(False, tag + ': the watches pick and the repair together', (str(e), getattr(e, 'detail', '')))
    # a key with its own time stays: one bulk-marked key given a time of its own (in memory), then the repair
    own = [k for k in shells[:1]] or [c2.WATCHES[h['watch']] for h in hw if h['swept'] and not h['taken']][:1]
    if own:
        k = own[0]
        name = 'wyman_shells' if k in shells else 'hideout_watches'
        b2 = with_entries(b, {k: (E['U'][pos(k)][0] + 7, 5)})
        nb, _ = C.apply(b2, rpick(name))
        check(entries(coll_state(nb)[0])['U'][pos(k)] == (E['U'][pos(k)][0] + 7, 5), '%s: %s leaves a key with its own time' % (tag, name))
        OWN.append(tag)


KEPT, OWN = [], []


def after_policy(b, tag):
    """_after_completion scans as patch_save checks: a row only the policy scan has (the Explore pack) is re-based. No
    Completion pick moves those rows on the saves here, so the row is moved by the pack itself, as a pick would."""
    import app
    mp = {'explore': True}
    plain = {(x.get('src'), x.get('inv'), x.get('idx')) for x in money.scan(b)['items']}
    rows = [x for x in money.scan(b, mp)['items'] if x.get('src') in money.EXPLORE_KINDS and not x.get('locked')
            and type(x.get('max')) is int and x['value'] < x['max'] and (x['src'], x['inv'], x['idx']) not in plain]
    for x in rows:
        ch = [{'src': x['src'], 'inv': x['inv'], 'idx': x['idx'], 'value': x['value'], 'newValue': x['max']}]
        try:
            moved = money.patch(b, copy.deepcopy(ch), mp)[0]
        except money.SaveError:
            continue
        n = next((y for y in money.scan(moved, mp)['items'] if (y.get('src'), y.get('inv'), y.get('idx')) == (x['src'], x['inv'], x['idx'])), None)
        if not n or n['value'] == x['value']:
            continue
        got = app._after_completion(b, moved, ch, mp)
        check(got != ch and all(c['value'] == n['value'] for c in got), '%s: the %s row only the policy scan has is re-based' % (tag, x['src']), got)
        check(app._after_completion(b, moved, ch) == ch, '%s: control: without the policy the %s row is not seen' % (tag, x['src']))
        REBASED.append(x['src'])
        return


REBASED = []


def app_path(b):
    """/api/patch's side in app.py: the same bytes, a named refusal, nothing without a pick."""
    import app
    p = {'gyms': {'gyms': 'all'}, 'cheats': {'cheats': 'all'}}
    out, n = app._completion_apply(b, p)
    check(out == C.apply(b, p)[0] and (n > 0) == (out != b), 'app: a Prepare writes what the module writes')
    check(app._completion_apply(b, None) == (b, 0), 'app: no pick, no change')
    try:
        app._completion_apply(b, {'tasks': {'count': 1}})
        check(False, 'app: a refusal is a Fail')
    except app.Fail as e:
        check(str(e) == 'completion_refused' or e.args[0] == 'completion_refused', 'app: a refusal is a Fail', e.args)
    for e in (C.CompletionError('weapons_lost', 'stunts'), C.CompletionError('verify_failed', None, 'weapons')):
        f = app._completion_fail(e)
        check('a weapon would have been lost' in f.detail, 'app: %s says a weapon would have been lost' % e, f.detail)


def together(b, tag):
    """The older cards for the same things ticked in the same Prepare (Collectibles, the challenge and trophy sets, stunts,
    activities, medals, Explore everything): the 100% lines come out as full as with the Completion picks alone."""
    import app
    pick = {'challenges': {'categories': 'all'}, 'stunts': {'groups': ['jumps', 'base', 'bridges']}, 'cheats': {'cheats': 'all'},
            **coll('magazines', 'cards', 'watches'), **act_pick(b, ACTS)}
    first, n = app._completion_apply(b, pick)
    alone = lines(first)
    old = [x for x in money.scan(b)['items'] if x.get('src') in ('trophyset', 'collect', 'stunts', 'activities', 'medals', 'explore')
           and type(x.get('max')) is int and x['value'] < x['max'] and not x.get('locked')]
    for label, rows in [(x['src'] + ' ' + str(x.get('name')), [x]) for x in old if x['src'] != 'trophyset'] \
            + [('every set', [x for x in old if x['src'] == 'trophyset']), ('all of them', old)]:
        if not rows:
            continue
        ch = [{'src': x['src'], 'inv': x['inv'], 'idx': x['idx'], 'value': x['value'], 'newValue': x['max']} for x in rows]
        keep = copy.deepcopy(ch)
        todo = app._after_completion(b, first, ch)
        try:
            out = money.patch(first, todo)[0] if todo else first
        except money.SaveError as e:
            check(False, '%s: together with %s' % (tag, label), repr(e))
            continue
        now = lines(out)
        check(ch == keep and not [k for k in alone if (now[k].get('percent') or 0) < (alone[k].get('percent') or 0) - 0.01],
              '%s: with %s no line is shorter than with Completion alone' % (tag, label),
              {k: (now[k].get('value'), alone[k].get('value')) for k in alone if (now[k].get('percent') or 0) < (alone[k].get('percent') or 0) - 0.01})
        check(findings(out) == findings(b), '%s: with %s Save Doctor finds nothing new' % (tag, label))
    if old:                                          # the control: the order of before this test leaves a line short
        wrong = app._completion_apply(money.patch(b, [{'src': x['src'], 'inv': x['inv'], 'idx': x['idx'], 'value': x['value'],
                                                       'newValue': x['max']} for x in old])[0], pick)[0]
        CONTROL.append(any((lines(wrong)[k].get('percent') or 0) < (alone[k].get('percent') or 0) - 0.01 for k in alone))
    stale = {'src': 'collect', 'inv': 0, 'idx': 0, 'value': -5, 'newValue': 9}
    check(app._after_completion(b, first, [stale, 'x']) == [stale, 'x'], tag + ': a change that did not fit the save stays as it was')


CONTROL = []


def give(b, tag):
    """The cards' pocket option: one row per card for the one character, nothing else of either inventory."""
    for who in ('lucia', 'jason'):
        p = coll('cards')
        p['collectibles'].update(card_items='give', card_character=who)
        try:
            nb, log = C.apply(b, p)
        except money.SaveError as e:
            check(str(e) == 'item_limit', '%s: cards for %s: refused only when the inventory is full' % (tag, who), (str(e), getattr(e, 'detail', '')))
            continue
        a, c = items(b), items(nb)
        n = {k: c[k] - a[k] for k in a}
        check(0 <= n[who] <= 480 and n['jason' if who == 'lucia' else 'lucia'] == 0, '%s: cards go to %s only' % (tag, who), n)
        check(C.apply(nb, p)[0] == nb and garments(nb) == garments(b) and findings(nb) == findings(b),
              '%s: cards for %s: settled, the rest alone, Save Doctor finds nothing new' % (tag, who))
        check(lines(nb)['cardsets'] == lines(C.apply(b, coll('cards'))[0])['cardsets'], '%s: cards for %s: the line as without the pocket' % (tag, who))
        GIVEN.append(n[who])


GIVEN = []


def items(b):
    """{character: how many Items entries the inventory has}."""
    from sgx import featurelib, guns, items as sgitems
    _, invs = guns._inventories(featurelib.Save(b).text(sgitems.SEC))
    return {w: len(guns._view(invs[n], w)['items']) for w, n in sgitems.NTH.items()}


found = saves()
keys = sorted(found)
random.Random(int(ARG.get('seed', 7))).shuffle(keys)
keys = [k for k in sorted(found) if any(k.startswith(x) for x in ONLY)] if ONLY else keys[:int(ARG.get('saves', 8))]
check(bool(keys), 'there are saves to test on')
# 1.2.7: 'encounters' is his part of 1.58.0 on (savedit 1.63.1 COMPLETION_KEYS); our savedit is 1.57.0's, so
# completion._encounters runs his encounters.apply itself
from sgx import encounters as _enc  # noqa: E402
check(set(C.PICKS) <= set(savedit.COMPLETION_KEYS) | {'encounters'} and callable(_enc.apply) and 'encounters' not in savedit.COMPLETION_KEYS,
      'every part offered is one of his')
for i, h in enumerate(keys):
    data = found[h].read_bytes()
    if '--only-together' not in sys.argv:
        one(data, h[:8])
    together(data, h[:8])
    give(data, h[:8])
    if not i:
        refusals(data)
        app_path(data)
# the guard and his two repairs: the saves with something to undo (a quick look at every save), N of each kind
from sgx import collectibles2 as _c2  # noqa: E402
want_n = 10 ** 6 if ARG.get('repairs') == 'all' else int(ARG.get('repairs', 4))
cands = {'wyman_shells': 0, 'hideout_watches': 0}
done_n = {'wyman_shells': 0, 'hideout_watches': 0}
units = 0
for h in (keys + [k for k in sorted(found) if k not in keys]):
    if ONLY and h not in keys:
        continue
    data = found[h].read_bytes()
    try:
        _t, _s, _st, sh, hw = coll_state(data)
    except Exception:                                # an early save without the table
        continue
    stuck = [x for x in hw if x['swept'] and not x['taken']]
    cands['wyman_shells'] += bool(sh)
    cands['hideout_watches'] += bool(stuck)
    if units < 3 or (h in keys):
        guard_units(data, h[:8])
        after_policy(data, h[:8]) if h in keys else None
        units += 1
    if (sh and done_n['wyman_shells'] < want_n) or (stuck and done_n['hideout_watches'] < want_n):
        repairs(data, h[:8], sh if done_n['wyman_shells'] < want_n else [], hw if done_n['hideout_watches'] < want_n else [])
        done_n['wyman_shells'] += bool(sh) and done_n['wyman_shells'] < want_n
        done_n['hideout_watches'] += bool(stuck) and done_n['hideout_watches'] < want_n
    if not ONLY and min(done_n.values()) >= want_n and units >= 3 and ARG.get('repairs') != 'all':
        break
print('repairs: saves with something to undo seen %s; applied on %s; refused (weapons unreadable) %s' % (
    cands, {k: len(v) for k, v in RAN.items()}, sorted(set(BLIND))), flush=True)
check(ONLY or (RAN['wyman_shells'] and RAN['hideout_watches']), 'both repairs ran on real saves', RAN)
check(ONLY or {'a Wyman shell', 'a hideout watch whose slot is not taken', 'lowered'} <= GUARD, 'the guard was shown to fire', GUARD)
check(ONLY or OWN, 'a key with its own time stays', OWN)
check(ONLY or REBASED, 'a row only the policy scan has was re-based on one of the saves', REBASED)
check(any(CONTROL) or ONLY, 'control: the older cards first leaves a line short on one of the saves', CONTROL)
check(any(GIVEN) or ONLY, 'cards were added to a pocket', GIVEN)
print('%d saves of %d, %d checks passed, %d failed, %.0f s' % (len(keys), len(found), len(PASS), len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
