# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0.
"""Game modes (gamemodes.py) on real saves. python -I -X utf8 test_gamemodes.py. Reads saves only, writes nothing."""
import glob
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gamemodes as gm  # noqa: E402
import inspect_save  # noqa: E402
import money  # noqa: E402
import neon_properties  # noqa: E402
import save_doctor  # noqa: E402
import timemachine as tm  # noqa: E402
from sgx import growth, player, world  # noqa: E402

PASS = FAIL = 0
WHO, CAPS = ('lucia', 'jason'), ('healthmax', 'staminamax', 'meleestaminamax', 'specialabilitymax')


def check(name, ok, more=''):
    global PASS, FAIL
    PASS, FAIL = PASS + bool(ok), FAIL + (not ok)
    if not ok:
        print('FAIL', name, more)


def main():
    for p in sorted(glob.glob(os.path.join(HERE, 'testdata', 'vehicles', '*.dat'))):
        b, name = open(p, 'rb').read(), os.path.basename(p)
        at, ids = tm.story(b), {x['id'] for x in save_doctor.scan(b)['problems']}
        for mode in gm.MODES:
            t = time.time()
            try:
                out, r = gm.apply(b, mode)
            except money.SaveError as e:
                check('%s %s' % (name, mode), mode == 'hunted' and str(e.args[0]) == 'nothing_new' or mode == 'hunted' and not gm.revenge(b)[0], repr(e))
                print('%s %s: %s' % (name, mode, e))
                continue
            tag = '%s %s' % (name, mode)
            steps = [c for c, _ in gm.MODES[mode][2]]
            if mode == 'godfather':          # review 2026-12-16: never a story garage, nothing before chapter 2
                was = {g['id'] for g in neon_properties.read(b)['garages'] if g['owned']}
                got = [g for g in neon_properties.read(out)['garages'] if g['owned'] and g['id'] not in was]
                check(tag + ' garages: only bought ones, from chapter 2', all(g.get('how') in ('buy', 'bonus') for g in got) and ((at or {}).get('chapter', 0) >= 2 or not got), str([(g['id'], g.get('how')) for g in got]))
            check(tag + ' every step is named once: changed, already there or not possible', sorted(x['id'] for x in r['brings'] + r['stays'] + r['already']) == sorted(steps), r)
            check(tag + ' the story stands where it stood', tm.story(out) == at)
            ents, secs, gaps, head, tail = money._load(out)
            end = ents[-1][3] + ents[-1][4] + len(tail)
            check(tag + ' ends as the game writes it', len(out) == end + money._padding(end) and not any(out[end:]))
            check(tag + ' the inspector reads it', inspect_save.report(out).get('ok'))
            new = {x['id'] for x in save_doctor.scan(out)['problems']} - ids
            check(tag + ' no new problem for the Save Doctor', not new, str(new))
            bars = {(x['inv'], x['idx']): x['value'] for x in tm._purse(out) if x['kind'] == 'skill'}
            want = gm.TOP if mode == 'tank' else gm.NEW_GAME
            seen = {(WHO.index(c['key']), CAPS.index(q)): x['value'] for c in growth.read(out).get('characters') or [] for q, x in c['capacities'].items()}
            if mode in ('tank', 'survivor'):          # both readers: ours always, Save Garage's wherever it reads a bar
                check(tag + ' eight bars', len(bars) == 8 and all(v == want[n][k] for (n, k), v in bars.items()), str(bars))
                check(tag + " Save Garage's reader agrees", all(v == want[n][k] for (n, k), v in seen.items()), str(seen))
            w = world.read(out)
            purse = {}
            for x in tm._purse(out):
                purse[x['kind']] = purse.get(x['kind'], 0) + x['value']
            came = {x['id'] for x in r['brings']}
            if mode == 'tank':
                check(tag + ' health 250', w['health'] == 250, str(w['health']))
            elif mode == 'survivor':
                check(tag + ' 21:30, health 50', (w['clock']['hour'], w['clock']['minute'], w['health']) == (21, 30, 50), str(w['clock']))
                check(tag + ' money gone', purse.get('bank', 100) == 100 and purse.get('savings', 0) == 0 and purse.get('cash', 0) <= 200, str(purse))
            elif mode == 'godfather':
                check(tag + ' noon', w['clock']['hour'] == 12)
                check(tag + ' bank full', 'bank' not in purse or purse['bank'] >= 999999999, str(purse))
            else:
                check(tag + ' every known gang', all(v[0] == 3 for v in gm.revenge(out)[0].values()))
                check(tag + ' a second time changes nothing', gm.revenge(gm._hunted(out))[0] == gm.revenge(out)[0])
            print('%s: %.1f s, %s%s' % (tag, time.time() - t, sorted(came), ' | stayed out %s' % [x['id'] for x in r['stays']] if r['stays'] else ''))
    try:
        gm.apply(b, 'god')
        check('an unknown mode is refused', False)
    except money.SaveError as e:
        check('an unknown mode is refused', str(e.args[0]) == 'bad_request')
    print('PASS %d FAIL %d' % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
