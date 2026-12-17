"""Garage planner (2026-12-04): neon_vehicles.garage_map / move_garage_cars through money.patch's 'garagemove' row, on the
page test saves (testdata/page). A move to a free spot, a swap of two cars, a refused move onto a taken spot, a refused
unknown car, and every other car stays where it was. No PS5, no key.   python -I engine/test_garage_planner.py"""
import sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import money, neon_vehicles as nv

passed = failed = 0
def check(ok, what):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('  FAIL', what)

def st_of(b):
    ents, secs, *_ = money._load(b)
    return nv._state(secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, nv.SEC_VEH)])

def spots(gm):
    return {c: (g['g'], int(k)) for g in gm for k, c in g['cars'].items()}

def run(b, row, mv):
    out = money.patch(b, [dict(row, newValue=1, moves=mv)])
    return out[0] if isinstance(out, tuple) else out

t0 = time.time()
saves = sorted((HERE.parent / 'testdata' / 'page').glob('save0*.dat'))
check(len(saves) >= 6, 'testdata/page holds the 6 saves')
for f in saves:
    b = f.read_bytes()
    gm = nv.garage_map(st_of(b))
    row = [i for i in money.scan(b)['items'] if i.get('src') == 'garagemove']
    print('--', f.name, len(gm), 'garages', sum(len(g['cars']) for g in gm), 'cars')
    check(bool(row) == any(g['cars'] for g in gm), f.name + ': a planner row exactly when a garage holds a car')
    check(all(g['name'] and g['spots'] >= 1 and all(0 <= int(k) < g['spots'] for k in g['cars']) for g in gm), f.name + ': names and spots')
    if not row:
        continue
    before = spots(gm)
    free = [(g['g'], k) for g in gm for k in range(g['spots']) if str(k) not in g['cars']]
    # 1.2.7 (Save Garage MOVING CARS, PS5 test on its pull request #171: a swap between two garages lost a car): a car
    # moves only inside its own garage, and never one move_why names (out of its garage, an aircraft or military vehicle)
    why = {c['g']: c.get('moveWhy') for c in nv.my_cars(st_of(b))}
    cars = [(c, p) for c, p in before.items() if not why.get(c)]
    held = {(g['g'], k) for g in gm for k in g.get('held', [])}
    for c, (home_g, home_k) in cars:
        tgt = next((x for x in free if x[0] == home_g and x not in held), None)
        far = next((x for x in free if x[0] != home_g and x not in held), None)
        if far:
            try:
                run(b, row[0], [{'g': c, 'to': far[0], 'k': far[1]}]); check(False, f.name + ': a move into another garage refused')
            except money.SaveError as e:
                check('other_garage' in str(e), f.name + ': a move into another garage refused (%s)' % e)
        if tgt:
            after = spots(nv.garage_map(st_of(run(b, row[0], [{'g': c, 'to': tgt[0], 'k': tgt[1]}]))))
            check(after.get(c) == tgt, f.name + ': moved to a free spot of its own garage')
            check(all(after[x] == p for x, p in before.items() if x != c), f.name + ': the other cars stay')
            break
    for c, w in why.items():
        if w and c in before:
            k = next((x for x in free if x[0] == before[c][0]), None)
            if k:
                try:
                    run(b, row[0], [{'g': c, 'to': k[0], 'k': k[1]}]); check(False, f.name + ': a car the planner may not move is refused')
                except money.SaveError as e:
                    check(w in str(e), f.name + ': a car the planner may not move is refused (%s)' % e)
    pair = next(((a, bb) for i, a in enumerate(cars) for bb in cars[i + 1:] if a[1][0] == bb[1][0]), None)
    if pair:
        (c1, p1), (c2, p2) = pair
        data = run(b, row[0], [{'g': c1, 'to': p2[0], 'k': p2[1]}, {'g': c2, 'to': p1[0], 'k': p1[1]}])
        after = spots(nv.garage_map(st_of(data)))
        check(after.get(c1) == p2 and after.get(c2) == p1, f.name + ': two cars swapped')
        check(len(after) == len(before), f.name + ': no car lost or added')
        check(any(i.get('src') == 'garagemove' for i in money.scan(data)['items']), f.name + ': the edited save opens again')
        for name, mv, code in (('taken spot', [{'g': c1, 'to': p2[0], 'k': p2[1]}], 'spot_taken'),
                               ('unknown car', [{'g': '123', 'to': p2[0], 'k': p2[1]}], 'stale_item'),
                               ('spot out of range', [{'g': c1, 'to': p2[0], 'k': 99}], 'stale_item'),
                               ('same car twice', [{'g': c1, 'to': p2[0], 'k': p2[1]}, {'g': c1, 'to': p1[0], 'k': p1[1]}], 'stale_item')):
            try:
                run(b, row[0], mv); check(False, f.name + ': ' + name + ' refused')
            except money.SaveError as e:
                check(code in str(e), f.name + ': ' + name + ' refused (%s)' % e)
        try:
            out = money.patch(b, [dict(row[0], newValue=1, moves=[{'g': c1, 'to': p2[0], 'k': p2[1]}], swap=[c1])])
            check(False, f.name + ': a moved car may not also be replaced')
        except money.SaveError:
            check(True, '')
    # remove a car (taken out, nothing in its place; needs the Replace policy), then move another car into its spot
    pol = {'replace': True}
    rem = [c for c, _ in cars if True]
    for c_out in rem:
        try:
            data = money.patch(b, [dict(row[0], newValue=1, swap=[c_out])], pol)
            data = data[0] if isinstance(data, tuple) else data
        except money.SaveError as e:
            continue                                     # a car that is not cleanly one car is refused: try the next
        after = spots(nv.garage_map(st_of(data)))
        check(c_out not in after and len(after) == len(before) - 1, f.name + ': removed car is gone, the others stay')
        other = next((c for c, p in cars if c != c_out and p[0] == before[c_out][0]), None)   # 1.2.7: its own garage
        if other:
            data = money.patch(b, [dict(row[0], newValue=1, swap=[c_out], moves=[{'g': other, 'to': before[c_out][0], 'k': before[c_out][1]}])], pol)
            data = data[0] if isinstance(data, tuple) else data
            after = spots(nv.garage_map(st_of(data)))
            check(after.get(other) == before[c_out] and c_out not in after, f.name + ': a car moved into the spot of a removed car')
        try:
            money.patch(b, [dict(row[0], newValue=1, swap=[c_out])])
            check(False, f.name + ': remove refused without the Replace policy')
        except money.SaveError as e:
            check('replace_not_enabled' in str(e), f.name + ': remove refused without the Replace policy')
        break
    # a new Garage copy into an exact free spot (the last free one, not the first)
    copies = [i for i in money.scan(b)['items'] if i.get('kind') == 'car' and i['value'] == 0]
    ok_free = [x for x in free if x not in held]      # 1.2.7: a spot another car still names takes no copy
    for x in [x for x in free if x in held][:1] if copies else []:
        try:
            money.patch(b, [dict(copies[0], newValue=1, spot={'to': str(x[0]), 'k': x[1]})])
            check(False, f.name + ': a copy into a spot another car names is refused')
        except money.SaveError as e:
            check('spot_taken' in str(e) or 'garage_full' in str(e), f.name + ': a copy into a spot another car names is refused (%s)' % e)
    if copies and len(ok_free) >= 2:
        want = ok_free[-1]
        try:
            data = money.patch(b, [dict(copies[0], newValue=1, spot={'to': str(want[0]), 'k': want[1]})])
            data = data[0] if isinstance(data, tuple) else data
            after = spots(nv.garage_map(st_of(data)))
            new = [c for c in after if c not in before]
            check(len(new) == 1 and after[new[0]] == want, f.name + ': new car parked in the chosen spot')
        except money.SaveError as e:
            check(False, f.name + ': new car in a chosen spot (%s)' % e)
        try:
            money.patch(b, [dict(copies[0], newValue=1, spot={'to': str(list(before.items())[0][1][0]), 'k': list(before.items())[0][1][1]})])
            check(False, f.name + ': a chosen spot that is taken is refused')
        except money.SaveError as e:
            check('spot_taken' in str(e), f.name + ': a chosen spot that is taken is refused (%s)' % e)
print('%d passed, %d failed (%.1f s)' % (passed, failed, time.time() - t0))
sys.exit(1 if failed else 0)
