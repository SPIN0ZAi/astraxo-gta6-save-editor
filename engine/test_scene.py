# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0.
"""Scene Builder engine (scene.py) on real saves. python -I -X utf8 test_scene.py [--all <json {sha: [paths]}>]
Reads saves only; every result stays in memory. Never contacts a console or a server."""
import glob
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import money  # noqa: E402
import scene  # noqa: E402

PASS = FAIL = 0


def check(name, ok, more=''):
    global PASS, FAIL
    PASS, FAIL = PASS + bool(ok), FAIL + (not ok)
    if not ok:
        print('FAIL', name, more)


def raises(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except money.SaveError as e:
        return str(e.args[0]) == code
    return False


def saves():
    if '--all' in sys.argv:
        for sha, paths in json.load(open(sys.argv[sys.argv.index('--all') + 1], encoding='utf8')).items():
            p = next((x for x in paths if len(x) < 400 and os.path.isfile(x)), None)
            if p:
                yield sha[:8], p
    else:
        for p in sorted(glob.glob(os.path.join(HERE, 'testdata', 'vehicles', '*.dat'))):
            yield os.path.basename(p), p


def others_same(a, b, sec):
    ea, sa, ga, ha, ta = money._load(a)
    eb, sb, gb, hb, tb = money._load(b)
    return ga == gb and ta == tb and [e[0] for e in ea] == [e[0] for e in eb] and \
        all(x == y for e, x, y in zip(ea, sa, sb) if e[0] != sec)


def main():
    rnd = random.Random(20261216)
    check('name code', scene.model_hash('cs_vicki') == 0x63073d1ee4a0783a and scene.model_hash('CS_Mandy') == 0x95460bfdb3907738
          and scene.model_hash('prop_am_paint_tin_01b') == 0x77272339d49fd869)
    n = cars = objs = foreign = 0
    for name, path in saves():
        b = open(path, 'rb').read()
        n += 1
        try:
            r = scene.read(b)
        except Exception as e:
            check('%s reads' % name, False, repr(e)[:160])
            continue
        check('%s has a place list' % name, isinstance(r['cars'], list))
        real = [c for c in r['cars'] if c['x'] or c['y']]
        if r['cars'] and len({c['serial'] for c in r['cars']}) == len(r['cars']):
            pick = rnd.sample(r['cars'], rnd.randint(1, len(r['cars'])))
            want = {c['serial']: (rnd.uniform(-9000, 2500), rnd.uniform(-8000, 9500), rnd.uniform(-5, 200), rnd.uniform(-9, 9)) for c in pick}
            out = scene.place_cars(b, want)
            got = {c['serial']: c for c in scene.read(out)['cars']}
            check('%s cars placed' % name, all(math.isclose(got[s]['x'], p[0], abs_tol=2e-6) and math.isclose(got[s]['heading'], p[3] % scene.TAU, abs_tol=2e-6) for s, p in want.items()))
            check('%s other cars stay' % name, all(got[c['serial']] == c for c in r['cars'] if c['serial'] not in want))
            check('%s only one block changed (cars)' % name, others_same(b, out, scene.SEC_TRACK))
            same = scene.place_cars(b, {c['serial']: (c['x'], c['y'], c['z'], c['heading']) for c in real})
            check('%s same places = same bytes' % name, same == b or money._load(same)[1] == money._load(b)[1])
            cars += len(want)
        k = rnd.randint(1, 12)
        add = [{'model': rnd.choice(['prop_am_paint_tin_01b', 'prop_am_racing_ramp_3x5_20deg_01a', 'prop_am_inflatable_flamingo_01b']),
                'x': rnd.uniform(-9000, 2500), 'y': rnd.uniform(-8000, 9500), 'z': rnd.uniform(-5, 200), 'rz': rnd.uniform(-9, 9)} for _ in range(k)]
        out = scene.place_objects(b, add)
        got = scene.read(out)['objects']
        check('%s objects placed' % name, len(got) == len(r['objects']) + k and got[:len(r['objects'])] == r['objects'])
        check('%s ids differ' % name, len({o['id'] for o in got}) == len(got))
        check('%s only one block changed (objects)' % name, others_same(b, out, scene.SEC_PROPS))
        clear = scene.place_objects(out, [], keep=False)
        check('%s clear gives the empty row' % name, scene.read(clear)['objects'] == [])
        if not r['objects'] and scene.EMPTY_ROW in scene._block(money._load(b)[1], money._load(b)[0], scene.SEC_PROPS):
            check('%s clear = the save as it was' % name, money._load(clear)[1] == money._load(b)[1])
        elif not r['objects']:  # another tool wrote this save's zeros its own way (0.0): the same values, in the game's form
            foreign += 1
            a, c = ([json.loads(t) for t in money._load(v)[1]] for v in (b, clear))
            check('%s clear = the same values' % name, a == c)
        else:
            check('%s the game rows stay byte for byte' % name, money._load(scene.place_objects(b, []))[1] == money._load(b)[1])
        objs += k
        old = scene.pins(b)
        want = [(rnd.uniform(-9000, 2500), rnd.uniform(-8000, 9500), rnd.uniform(-5, 200)) for _ in range(rnd.randint(1, 10))]
        out = scene.place_pins(b, want)
        check('%s pins placed' % name, len(scene.pins(out)) == len(want) and others_same(b, out, scene.SEC_MAP))
        if len(old) < 10:
            out = scene.place_pins(b, want[:10 - len(old)], keep=True)
            check('%s own pins stay' % name, scene.pins(out)[:len(old)] == old)
        check('%s own pins written again = same bytes' % name, money._load(scene.place_pins(b, old))[1] == money._load(b)[1])
        now = scene.season(b)
        check('%s season known' % name, now['season'] in scene.SEASONS, str(now))
        for key in scene.SEASONS:
            out = scene.set_season(b, key, rnd.randint(1, 28), rnd.randint(1, 12))
            check('%s season %s' % (name, key), scene.season(out)['season'] == key and others_same(b, out, scene.SEC_SIMPLE))
        if now['season'] and now['day'] <= 28:
            check('%s own season written again = same bytes' % name, money._load(scene.set_season(b, now['season'], now['day'], now['month']))[1] == money._load(b)[1])
    b = open(next(saves())[1], 'rb').read()
    s = scene.read(b)['cars'][0]['serial'] if scene.read(b)['cars'] else 1
    check('off the map refused', raises('bad_request', scene.place_cars, b, {s: (99999, 0, 0, 0)}))
    check('not a number refused', raises('bad_request', scene.place_cars, b, {s: (float('nan'), 0, 0, 0)}))
    check('unknown car refused', raises('stale_item', scene.place_cars, b, {123456789: (0, 0, 0, 0)}))
    check('bad object name refused', raises('bad_request', scene.place_objects, b, [{'model': 'x"y', 'x': 0, 'y': 0, 'z': 0}]))
    check('too many refused', raises('too_many', scene.place_objects, b, [{'model': 'prop_am_gnome_01a', 'x': 0, 'y': 0, 'z': 0}] * 41))
    check('11 pins refused', raises('too_many', scene.place_pins, b, [(0, 0, 0)] * 11))
    check('unknown season refused', raises('bad_request', scene.set_season, b, 'monsoon'))
    check('30 February refused', raises('bad_request', scene.set_season, b, 'summer', 30, 2))
    print('saves %d, cars moved %d, objects placed %d, empty row in another form %d' % (n, cars, objs, foreign))
    print('PASS %d FAIL %d' % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
