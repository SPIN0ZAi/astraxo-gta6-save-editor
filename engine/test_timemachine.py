# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0.
"""Time Machine (timemachine.py) on real saves. python -I -X utf8 test_timemachine.py [--pairs <source file> <target file> ...]
Reads saves only; every result stays in memory. Never contacts a console or a server."""
import glob
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inspect_save  # noqa: E402
import money  # noqa: E402
import neon_outfits  # noqa: E402
import neon_weapons  # noqa: E402
import save_doctor  # noqa: E402
import timemachine as tm  # noqa: E402

PASS = FAIL = 0


def check(name, ok, more=''):
    global PASS, FAIL
    PASS, FAIL = PASS + bool(ok), FAIL + (not ok)
    if not ok:
        print('FAIL', name, more)


def raises(code, fn, *a):
    try:
        fn(*a)
    except money.SaveError as e:
        return str(e.args[0]) == code
    return False


def pair(name, src, dst):
    at, t = tm.story(dst), time.time()
    out, r = tm.carry(dst, src, tm.PARTS)
    took = time.time() - t
    now = tm.story(out)
    check('%s the story stands where it stood' % name, now == at)
    a, b = money._load(dst), money._load(out)
    check('%s only things changed' % name, all(x == y for e, x, y in zip(a[0], a[1], b[1]) if e[0] not in tm.THINGS))
    end = b[0][-1][3] + b[0][-1][4] + len(b[4])
    check('%s ends as the game writes it' % name, len(out) == end + money._padding(end) and not any(out[end:]))
    check('%s the inspector reads it' % name, inspect_save.report(out).get('ok'))
    bad = {p['id'] for p in save_doctor.scan(out)['problems']} - {p['id'] for p in save_doctor.scan(dst)['problems']}
    check('%s no new problem for the Save Doctor' % name, not [x for x in bad if x.startswith(('story:', 'hidden:', 'broken:'))], str(bad))
    came = {x['id']: x['n'] for x in r['brings']}
    for n in (0, 1):
        had = {x['item'] for x in neon_outfits.garments(dst, n)['rows']}
        has = {x['item'] for x in neon_outfits.garments(out, n)['rows']}
        check('%s no garment lost (%d)' % (name, n), had <= has)
        guns = {g['hash'] for g in neon_weapons.guns(out, n)['guns'] if g['slot'] in ('owned', 'storage')}
        check('%s no gun lost (%d)' % (name, n), {g['hash'] for g in neon_weapons.guns(dst, n)['guns'] if g['slot'] in ('owned', 'storage')} <= guns)
        if n == 1 and 'ft_amuco' not in at['done']:
            own = {int(g['hash'], 16) for g in neon_weapons.guns(dst, 1)['guns']}
            check('%s no long gun before Gear Up' % name, not {int(h, 16) for h in guns} & tm.GEARUP_GUNS - own)
    if at['chapter'] < 2:
        check('%s no cars and garages before chapter 2' % name, 'cars' not in came and 'garages' not in came)
    again, r2 = tm.carry(out, src, tm.PARTS)
    left = [x for x in r2['brings'] if x['id'] not in ('cars', 'guns')]
    check('%s a second time brings nothing new' % name, not left, str(left))
    print('%s: chapter %d, next "%s" | %.1f s | %s | stays %s' % (name, at['chapter'], tm.TITLE.get(at['next'], '-'), took, came, {x['id']: x['n'] for x in r['stays']}))


def main():
    check('97 main missions in 5 chapters', len(tm.MAIN) == 97 and sorted({m[2] for m in tm.MAIN}) == [1, 2, 3, 4, 5])
    check('32 long guns', len(tm.GEARUP_GUNS) == 32)
    ids = [m[0] for m in tm.MAIN]
    pts = tm.points([{'id': 'a', 'done': ids[:10], 'when': 1}, {'id': 'b', 'done': ids[:10], 'when': 2}, {'id': 'c', 'done': ids[:40], 'when': 3}])
    check('the newest of two equal saves', pts[10]['save'] == 'b' and pts[10]['before'] == 0)
    check('no save so early', pts[3]['save'] is None)
    check('a few missions before counts', pts[10 + tm.NEAR]['save'] == 'b' and pts[10 + tm.NEAR]['before'] == tm.NEAR)
    check('too far before does not', pts[11 + tm.NEAR]['save'] is None)
    check('mission 41', pts[40]['save'] == 'c' and pts[40]['before'] == 0)
    args = sys.argv[sys.argv.index('--pairs') + 1:] if '--pairs' in sys.argv else []
    if args:
        read = [(os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p)))) or p, open(p, 'rb').read()) for p in args]
        for k in range(0, len(read) - 1, 2):
            pair('pair %d' % (k // 2 + 1), read[k][1], read[k + 1][1])
    else:
        saves = []
        for p in sorted(glob.glob(os.path.join(HERE, 'testdata', 'vehicles', '*.dat'))):
            b = open(p, 'rb').read()
            s = tm.story(b)
            if s:
                saves.append((len(s['done']), os.path.basename(p), b))
        saves.sort(key=lambda x: x[0])
        print('story points in the test saves:', [(n, x) for n, x, _ in saves])
        top = saves[-1]
        for n, name, b in {s[0]: s for s in saves[:-1]}.values():
            pair(name, top[2], b)
        check('nothing asked is refused', raises('bad_request', tm.carry, saves[0][2], top[2], []))
        check('a file that is no save is refused', raises('story_unreadable', tm.carry, b'nothing', top[2], ['money']) and tm.story(b'nothing') is None)
        check('a cut save is refused', raises('story_unreadable', tm.carry, saves[0][2][:200000], top[2], ['money']))
    print('PASS %d FAIL %d' % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
