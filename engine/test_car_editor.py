# -*- coding: utf-8 -*-
"""Tests of the Car Editor's parts (engine/car_editor.py and its options f, d, t in neon_vehicles). Real saves are read from this
PC's own test folders, changed in memory only and read back; nothing is written to disk, no PS5 and no network is used.

  python -X utf8 engine\\test_car_editor.py [--all]      --all: every part of every car on every third model (some minutes)"""
import random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import car_armour, car_editor as ce, money, neon_vehicles as nv

OK = BAD = 0


def check(x, what, extra=None):
    global OK, BAD
    if x:
        OK += 1
    else:
        BAD += 1
        print('    FAIL', what, '' if extra is None else str(extra)[:400])


def why(fn, *a, **k):
    try:
        fn(*a, **k)
        return None
    except ValueError as e:
        return str(e)


def entries():
    return list(nv.catalog_data()['offer'].values())


def data():
    print('-- A the data')
    sys._MEIPASS = str(HERE / 'x')              # a built program keeps the data under _MEIPASS/engine (1.2.0 missed it there)
    try:
        check(ce._base() == nv._base() == str(HERE / 'x' / 'engine'), 'A the folder of the data in a built program', ce._base())
    finally:
        del sys._MEIPASS
    d, home = ce.load(), ce.load()['home']
    check(len(d['cars']) == 324 and len(home) > 20000, 'A 324 models, over 20,000 parts', (len(d['cars']), len(home)))
    bad = nv.TRACKER_PARTS | {nv.MARKER_PART, nv.OMITTED_PART, money.joaat('null')} | car_armour.WORDS
    check(not bad & set(home), 'A no tracker, marker or armour word is a part here', bad & set(home))
    twice = [(m['id'], s) for m in entries() for s, n in places(m['build']['parts']).items() if n > 1]
    check(twice == [('schutzen', 'respray_int_stitching')], 'A no build of our lists but one has two parts in one place', twice[:5])
    cp = nv.car_parts.load(nv._base())
    wrong = [(k, '%08x' % w, home[w]) for k, ws in cp['members'].items() for w in ws if w in home and home[w] != cp['slots'][k]['suffix']]
    check(not wrong, 'A our own part lists name the same place for every part', wrong[:5])
    raw = ce.raw()
    check(all(nv.joaat(s) == int(h, 16) for s, h in raw['slots'].items() if s != h and nv._hex8(s) is None), 'A every named place is the hash of its name')
    for lid, _, mh, ws in raw['looks']:
        ws = ce._words(ws)
        check(ws and len({home.get(w) for w in ws} - {None}) == len(ws) and nv._hex8(mh), 'A look %s: known parts, one a place' % lid)
    check(len(ce.page()) > 500000 and ce.page().startswith(b'{"format":"astra-car-editor/1"'), 'A the page data')


def places(parts):
    out = {}
    for p in parts:
        s = ce.place_of(p)
        if s:
            out[s] = out.get(s, 0) + 1
    return out


def rules():
    print('-- B what may go on')
    cat = {m['id']: m for m in entries()}
    car, bike, plane = cat['buffalo6'], next(m for m in entries() if nv.body_kind(m) == 'motorcycle'), next(m for m in entries() if nv.body_kind(m) == 'plane')
    parts, mh = car['build']['parts'], car['hash']
    go = lambda m, **k: why(ce.plan, m['build']['parts'], m['hash'], nv.body_kind(m), factory=m['build']['parts'], **k)
    cars = ce.load()['cars']
    part = lambda s, m=mh, n=0: [w for h, o in sorted(cars.items()) if h != m for w in o.get(s, ()) if not ce.own(m, w)][n]
    check(go(car, put=[0x12345678]) == 'unknown', 'B a word that is no part')
    check(go(car, put=[next(iter(nv.TRACKER_PARTS))]) == 'unknown', 'B a tracker')
    for s in ('chassis', 'paint1_type', 'manufacturer_paint', 'plate_front_rear', 'rims'):
        check(go(car, put=[part(s)]) in ('not_foreign', 'never'), 'B another car\'s %s' % s, go(car, put=[part(s)]))
    check(go(car, put=[part('spoiler'), part('spoiler', n=1)]) == 'same_place', 'B two parts for one place')
    check(go(car, put=[part('wheel_camber'), part('wheel_camber_front')]) == 'same_place' and go(car, put=[part('wheel_camber_rear'), part('wheel_camber_front')]) is None,
          'B a setting of both axles and one of one axle do not go together; front and rear do')
    check(go(plane, put=[part('spoiler')]) == 'own_only', 'B a plane takes only its own parts')
    words, _ = ce._bike_words()
    cw, bw = next(w for w in cars[mh]['exhaust'] if w not in words), next(w for w in words if w not in ce._not_bikes())
    check(go(bike, put=[cw]) == 'bike' and go(car, put=[bw]) == 'bike', 'B a car part on a bike, a bike part on a car', (go(bike, put=[cw]), go(car, put=[bw])))
    # 2026-12-16: a body part in a place the model has (the Buffalo has no snorkel place: refused, below)
    sp = next(w for h, o in sorted(cars.items()) if h != mh for w in o.get('bullbars', ()) if not ce.own(mh, w) and ce.may(mh, 'sedan', w, parts, parts) is None)
    check(go(car, put=[part('snorkel')]) == 'no_place', 'B a body part in a place this model does not have (snorkel on the Buffalo)', go(car, put=[part('snorkel')]))
    check(go(car, put=[part('wheel_camber_front')]) is None, 'B a setting is no place of the body: not refused for that')
    new, what, other = ce.plan(parts, mh, 'sedan', [sp], factory=parts)
    check(new == [p & 0xffffffff for p in parts] + [sp] and what == {'on': 1, 'other': 1} and other == {sp}, 'B a new place: at the end, the rest as it was')
    back, what, _ = ce.plan(new, mh, 'sedan', (), [sp], factory=parts)
    check(back == [p & 0xffffffff for p in parts] and what == {'off': 1}, 'B off again: the list as before')
    b = next(p & 0xffffffff for p in parts if ce.place_of(p) == 'bumper_f') if 'bumper_f' in places(parts) else None
    s, w0 = next((ce.place_of(p), p & 0xffffffff) for p in parts if ce.place_of(p) in ('bumper_f', 'bumper_r', 'bonnet', 'tyres', 'calipers'))
    w = part(s)
    new, _, _ = ce.plan(parts, mh, 'sedan', [w], factory=parts)
    check(new == [w if (p & 0xffffffff) == w0 else p & 0xffffffff for p in parts], 'B a part stands where the old one stood')
    back, _, _ = ce.plan(new, mh, 'sedan', (), [w], factory=parts)
    check(back == [p & 0xffffffff for p in parts], 'B off: the factory\'s own part comes back in its place')
    check(why(ce.plan, parts, mh, 'sedan', (), [w0], factory=parts) == 'factory', 'B the factory\'s own part can not be taken off')
    for t in ('', 'x', '1234567', '12345678,12345678', ','.join('%08x' % i for i in range(1, 70))):
        check(ce.parse(t) is None, 'B a bad list', t[:30])
    fin = [m for m in entries() if ce.layers([p & 0xffffffff for p in m['build']['parts']])]
    check(len(fin) > 200, 'B most builds have a paint with three layers', len(fin))
    for h in ce.garagepaint.FINISHES:
        new, name = ce.paint([p & 0xffffffff for p in fin[0]['build']['parts']], '%08x' % h)
        check(len(new) == len(fin[0]['build']['parts']) and ce.finish_now(new) and name, 'B paint finish %08x' % h)
    # a pick for a new car and a tune are read alike; a place of m can not be one of f
    e = nv.pick_entry('buffalo6|f=%08x|t=6bf3ff46' % sp)
    check(e and (sp in e['build']['parts']) and e['custom']['editor']['finish'] == 'Flip' and e['build']['sure'] is False, 'B a new car with a part and a finish', e and e.get('custom'))
    check(nv.pick_entry('buffalo6|f=12345678') is None and nv.pick_entry('buffalo6|d=%08x' % sp) is None and nv.pick_entry('buffalo6|t=12345678') is None, 'B bad picks')
    m = nv.rims_data()['mods']['buffalo6']
    k = next(k for k, o in m.items() if any(ce.place_of(x) for x in o))
    a = next(x for x in m[k] if ce.place_of(x))
    check(nv.pick_entry('buffalo6|m=%08x|f=%08x' % (a, part(ce.place_of(a)))) is None, 'B one place in m and in f')


def same_place():
    """2026-12-14, the review: a pick of the Car Studio (l, m) in a place that holds a part of another car, or one our lists do not
    name, took the place and the old part stayed beside it."""
    print('-- B2 one part a place, whoever put it there')
    rd, offer, n, bad, gone = nv.rims_data(), nv.catalog_data()['offer'], 0, [], []
    for i, m in offer.items():
        mid, was = m.get('base') or m['id'], places(m['build']['parts'])
        for k, ws in [('l', rd['liveries'].get(mid, ()))] + [('m', o) for o in rd['mods'].get(mid, {}).values()]:
            if not ws:
                continue
            n += 1
            e = nv.pick_entry('%s|%s=%08x' % (i, k, sorted(ws)[0]))
            if e and any(c > 1 and c > was.get(s, 0) for s, c in places(e['build']['parts']).items()):
                bad.append((i, k))
        e = nv.pick_entry(i + '|l=00000000')
        if e and places(e['build']['parts']).get('livery'):
            gone.append(i)
    check(n > 10000 and not bad, 'B2 no single pick leaves two parts in one place (%d)' % n, bad[:6])
    check(not gone, 'B2 "No paint job" leaves none', gone[:6])
    pm = offer['polmav']
    check(nv.body_kind(pm) == 'helicopter' and ce.may(pm['hash'], nv.body_kind(pm), next(w for o in ce.load()['cars'].values() for w in o.get('spoiler', ()))) == 'own_only', 'B2 the Police Maverick is a helicopter: no car part is offered')
    # on a car of a save: a part of another car, Prepare, then the car's own part for the same place, Prepare
    tries = two = 0
    for f in sorted((HERE / 'testdata').rglob('save*.dat')):
        b = f.read_bytes()
        try:
            st, _, _ = read(b)
        except Exception:
            continue
        keys = set(st['row_keys'])
        for rec in st['recs'] if st['why'] != 'layout' else ():
            mid = nv._model_id(rec['model'])
            if mid is None or not nv._tunable(rec, keys):
                continue
            e, fac = nv._factory_of(rec, nv._row_preset(st, next(x for x in range(st['rows']) if st['row_keys'][x] == rec['key'])))
            for s, o in rd['mods'].get(mid, {}).items():
                mine = next(iter(o))
                pl = ce.place_of(mine)
                w = next((w for c in ce.load()['cars'].values() for w in c.get(pl, ()) if w not in nv.car_parts.members(nv.car_parts.load(nv._base()), rd['mods'][mid], s)
                          and ce.may(rec['model'], nv.car_kind(e, rec['model']), w, nv._parts_of(rec['blob']), fac) is None), None) if pl else None
                if w is None:
                    continue
                try:
                    b1, _ = nv.tune_cars(b, ['%08x|f=%08x' % (rec['key'], w)])
                    b2, _ = nv.tune_cars(b1, ['%08x|m=%08x' % (rec['key'], mine)])
                except money.SaveError as x:
                    check(str(x) == 'car_rows_changed', 'B2 written or refused for its rows', (f.name, mid, x))
                    break
                got = [p & 0xffffffff for p in nv._parts_of(read(b2)[0]['by_key'][rec['key']]['blob'])]
                tries += 1
                two += [p for p in got if ce.place_of(p) == pl] != [mine & 0xffffffff]
                break
    # a rim size for one axle (another car's, Car Editor), then the car's own size for both (Car Studio): the first one goes
    cars, sizes, left = ce.load()['cars'], 0, []
    rear = 0x26324684           # a Rear Rim Size other cars have
    check(ce.place_of(rear) == 'wheel_rim_size_rear', 'B2 the rear size of the test')
    for f in sorted((HERE / 'testdata').rglob('save*.dat'))[:12]:
        b = f.read_bytes()
        try:
            st, _, _ = read(b)
        except Exception:
            continue
        for rec in st['recs'] if st['why'] != 'layout' else ():
            mid = nv._model_id(rec['model'])
            o = rd['mods'].get(mid, {}).get('wheel_rim_size')
            if not o or not nv._tunable(rec, set(st['row_keys'])) or ce.own(rec['model'], rear):
                continue
            now = {p & 0xffffffff for p in nv._parts_of(rec['blob'])}
            mine = next((w for w in o if w not in now), None)
            try:
                b1, _ = nv.tune_cars(b, ['%08x|f=%08x' % (rec['key'], rear)])
                b2, _ = nv.tune_cars(b1, ['%08x|m=%08x' % (rec['key'], mine)])
            except (money.SaveError, TypeError):
                continue
            got = {p & 0xffffffff for p in nv._parts_of(read(b2)[0]['by_key'][rec['key']]['blob'])}
            sizes += 1
            left += [(f.name, mid)] * (rear in got or mine not in got)
    check(sizes > 5 and not left, 'B2 one rim size for both axles takes another car\'s size of one axle off (%d cars)' % sizes, left[:6])
    check(tries > 20 and not two, 'B2 another car\'s part, then the car\'s own: one is left (%d cars)' % tries, two)


def every_part(full):
    print('-- C every part on every car')
    rnd, t0, n = random.Random(6), time.time(), 0
    cars, seen, refused = ce.load()['cars'], set(), {}
    models = [m for m in entries() if not m.get('base') and m['hash'] not in seen and not seen.add(m['hash'])]
    words = sorted({w for o in cars.values() for ws in o.values() for w in ws})
    for k, m in enumerate(models):
        parts, kind = [p & 0xffffffff for p in m['build']['parts']], nv.body_kind(m)
        mine = [w for ws in cars.get(m['hash'], {}).values() for w in ws]
        for w in mine + (words if full and k % 3 == 0 else rnd.sample(words, 400)):
            n += 1
            s = ce.place_of(w)
            try:
                new, _, other = ce.plan(parts, m['hash'], kind, [w], factory=parts)
            except ValueError as e:
                refused[str(e)] = refused.get(str(e), 0) + 1
                if ce.own(m['hash'], w) and kind not in ce.AIR and not ce.NEVER.match(s):
                    check(False, 'C a car takes every part of its own lists', (m['id'], s, '%08x' % w, e))
                continue
            rest = [p for p in parts if ce.place_of(p) != s and not (ce.place_of(p) and ce._clash(ce.place_of(p), s))]
            if [p for p in new if p in set(rest)] != [p for p in rest] and not ce._clash(s, s) or new.count(w) != 1 or places(new)[s] != 1 or len(new) != len(set(new)) and len(parts) == len(set(parts)):
                check(False, 'C one part in its place, every other part as it was', (m['id'], s, '%08x' % w))
    check(n > 60000, 'C parts tried', n)
    print('    %d parts on %d models in %.0f s; refused %s' % (n, len(models), time.time() - t0, refused))


def saves():
    out = sorted((HERE / 'testdata').rglob('save*.dat')) + sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('memory.dat')) \
        + sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('SARC*'))
    return [f for f in out if f.is_file()]


def read(b):
    _, secs, _, _, _, ii, iv = nv._sections(b)
    return nv._state(secs[ii], secs[iv]), secs[ii], secs[iv]


def real(full):
    print('-- D real saves')
    rnd, cars, raw = random.Random(7), ce.load()['cars'], ce.raw()
    looks = [(x[0], ce._words(x[3])) for x in raw['looks']]
    done = models = files = looked = painted = rows = offs = 0
    why_not, seen = {}, set()
    for f in saves():
        b = f.read_bytes()
        try:
            st, _, _ = read(b)
        except Exception:
            continue
        if st['why'] == 'layout' or not st['recs']:
            continue
        files += 1
        keys, tunes, want = set(st['row_keys']), [], {}
        for rec in st['recs']:
            mid = nv._model_id(rec['model'])
            if mid is None or not nv._tunable(rec, keys) or (rec['model'], len(nv._parts_of(rec['blob']))) in seen:
                continue
            seen.add((rec['model'], len(nv._parts_of(rec['blob']))))
            parts = [p & 0xffffffff for p in nv._parts_of(rec['blob'])]
            r = next(x for x in range(st['rows']) if st['row_keys'][x] == rec['key'])
            e, factory = nv._factory_of(rec, nv._row_preset(st, r))
            kind = nv.car_kind(e, rec['model'])
            put, used = [], []
            def add(w):
                s = ce.place_of(w)
                # 2026-12-16: no list longer than the game ever wrote (car_editor.MAX_WORDS; refused by plan, checked in F)
                grow = len({ce.place_of(p) for p in parts} | set(used) | {s}) - len({ce.place_of(p) for p in parts})
                if len(parts) + grow > ce.MAX_WORDS:
                    return False
                if s in used or any(ce._clash(s, x) for x in used) or ce.may(rec['model'], kind, w, [p for p in parts if ce.place_of(p) not in used], [p & 0xffffffff for p in factory]):
                    return False
                put.append(w), used.append(s)
                return True
            lid, ws = looks[len(seen) % len(looks)]
            looked += all([add(w) for w in ws])
            for w in rnd.sample([w for ws in cars.get(rec['model'], {}).values() for w in ws], min(12, sum(map(len, cars.get(rec['model'], {}).values())))):
                add(w)
            for h in rnd.sample(sorted(cars), 6):
                ws = [w for ws in cars[h].values() for w in ws]
                for w in rnd.sample(ws, min(3, len(ws))):
                    add(w)
            t = '%08x' % rnd.choice(sorted(ce.garagepaint.FINISHES)) if ce.layers(parts) and kind not in ce.AIR else None
            if not put and not t:
                continue
            tunes.append('%08x' % rec['key'] + ('|f=' + ','.join('%08x' % w for w in put) if put else '') + ('|t=' + t if t else ''))
            want[rec['key']] = (parts, put, t, factory, rec['model'], kind)
        if not tunes:
            continue
        for tune in tunes:                                  # one at a time: a car whose rows are not the game's way says so by itself
            k = int(tune[:8], 16)
            parts, put, t, factory, mh, kind = want[k]
            try:
                new, log = nv.tune_cars(b, [tune])
            except money.SaveError as e:
                why_not[str(e)] = why_not.get(str(e), 0) + 1
                if str(e) not in ('paint_pns', 'car_rows_changed'):
                    check(False, 'D a tune is written', (f.name, tune[:80], e, getattr(e, 'detail', '')))
                if '|t=' not in tune or str(e) != 'paint_pns':
                    continue
                tune = tune.split('|t=')[0]
                if '|' not in tune:
                    continue
                t = None
                try:
                    new, log = nv.tune_cars(b, [tune])
                except money.SaveError as e2:
                    # 2026-12-16 Wraps & stickers: a Pay 'n' Spray car keeps its body colour too (paint_pns for a paint1..3_colour word)
                    colour = any((ce.place_of(int(w, 16)) or '').startswith(('paint1_colour', 'paint2_colour', 'paint3_colour', 'manufacturer_paint'))
                                 for x in tune.split('|')[1:] if x.startswith('f=') for w in x[2:].split(','))
                    check(str(e2) == 'car_rows_changed' or (str(e2) == 'paint_pns' and colour), 'D the same without the finish', e2)
                    continue
            st2, _, _ = read(new)
            got = [p & 0xffffffff for p in nv._parts_of(st2['by_key'][k]['blob'])]
            done += 1
            painted += t is not None
            rows += sum(log['partRows'])
            base = ce.plan(parts, mh, kind, put, (), t, factory)[0]
            check(got == base and all(w in got for w in put) and max(places(got).values()) == 1 or max(places(parts).values()) > 1, 'D read back: the parts are on, one a place', (f.name, tune[:60]))
            check(all(a['blob'] == z['blob'] for a, z in zip(st['recs'], st2['recs']) if a['key'] != k) and len(st['recs']) == len(st2['recs']), 'D every other car is byte for byte the same')
            r = next(x for x in range(st2['rows']) if st2['row_keys'][x] == k)       # what the engine now reads as its own build
            factory = nv._factory_of(st2['by_key'][k], nv._row_preset(st2, r))[1]
            other = [w for w in put if not ce.own(mh, w) and w not in {p & 0xffffffff for p in factory}]
            if other:                                       # and off again: no part of another car is left, the factory's own are back
                b3, _ = nv.tune_cars(new, ['%08x|d=%s' % (k, ','.join('%08x' % w for w in other))])
                end = [p & 0xffffffff for p in nv._parts_of(read(b3)[0]['by_key'][k]['blob'])]
                build = {ce.place_of(p): p & 0xffffffff for p in factory if ce.place_of(p)}
                check(not set(other) & set(end) and all(build[ce.place_of(w)] in end for w in other if ce.place_of(w) in build), 'D taken off again', (f.name, tune[:60]))
                offs += 1
        models = len({h for h, _ in seen})
        if not full and done >= 400:
            break
    print('    %d cars of %d models in %d saves: %d with a whole look, %d with a paint finish, %d part rows put right, %d taken off again; not written %s'
          % (done, models, files, looked, painted, rows, offs, why_not))
    check(done > 20, 'D cars written and read back', done)


def fit_places():
    """2026-12-16 (fit check, Trial): a body part only where the model has the place; never what the game kept; the GTA+ Elegy has
    its base model's lists; car_own_more.json adds own words; the page gets the fit numbers."""
    print('-- F places, variants, kept parts, the fit numbers')
    cars, home, draws = ce.load()['cars'], ce.load()['home'], ce._draws()
    elegy, wide = nv.joaat('elegy'), 0x88093e1b
    check(ce.base_model(wide) == elegy and ce.base_model(elegy) == elegy, 'F the GTA+ Elegy reads as the Elegy')
    rr = cars[elegy].get('rims_rear', ())
    check(rr and all(ce.own(wide, w) for w in rr) and all(ce.may(wide, 'sports', w) is None for w in rr), 'F the GTA+ Elegy\'s own rear rims are its own', len(rr))
    # every model: a body part of a place it has not got is refused, a setting or a wheel part never for that
    refused = bad = 0
    kp = ce.kept()
    sample = sorted(cars)[::9]
    places = sorted({s for o in cars.values() for s in o})
    for h in sample:
        for s in places[::3]:
            w = next((x for o in cars.values() for x in o.get(s, ()) if x in draws and not ce.own(h, x)), None)
            if w is None:
                continue
            got = ce.may(h, 'sedan', w)
            if got == 'no_place':
                refused += 1
                if s in cars[h] or (h, w) in kp:
                    bad += 1
    check(refused > 50 and bad == 0, 'F body parts refused only where the model has no such place', (refused, bad))
    g = [(h, w) for h, w in sorted(kp) if home.get(w) and w in draws and home[w] not in cars.get(ce.base_model(h), {})][:200]
    check(g and all(ce.may(h, 'sedan', w) != 'no_place' for h, w in g), 'F what the game kept is never refused for its place', len(g))
    # car_own_more.json: its words count as own
    h0 = sorted(cars)[0]
    s0, w0 = next((s, w) for o in cars.values() for s, ws in o.items() for w in ws if s in cars[h0] and w not in cars[h0][s] and w in draws)
    was = ce.more
    try:
        ce.more = lambda: {h0: {s0: frozenset([w0])}}
        check(ce.own(h0, w0), 'F car_own_more.json: an added word is the model\'s own')
    finally:
        ce.more = was
    # the crash study (3c) and the plan (I1): another model's body never; the police kit own only; places nobody proved only in the family
    road = [m for m in entries() if nv.body_kind(m) not in ce.AIR + ce.OWN_ONLY + ('motorcycle',)]
    for s in ('heli_body', 'bodyshell', 'turret'):
        ws = [w for o in cars.values() for w in o.get(s, ())]
        hit = [(m['id'], ce.may(m['hash'], nv.body_kind(m), w)) for m in road[::5] for w in ws[:2] if not ce.own(m['hash'], w)]
        check(hit and all(r == 'not_foreign' for _, r in hit), 'F another model\'s %s is never put on' % s, [x for x in hit if x[1] != 'not_foreign'][:3])
    # 2026-12-16 (join, review of cars-fit item 2): the kit is a set of words (Save Garage's police markers and roof light bars);
    # real police models: 1044926f with light bar 5d95d924 (place 3b15e7e2), 17b17bf8 with marker e98f6ca0 (place 6bb95519)
    kit = ce.police_kit()
    check(kit.get(0x5d95d924) == '3b15e7e2' and kit.get(0xe98f6ca0) == '6bb95519', 'F the police kit: words and their places', sorted('%08x' % w for w in kit))
    for model, kw in ((0x1044926f, 0x5d95d924), (0x17b17bf8, 0xe98f6ca0)):
        ks = kit[kw]
        check(ce.own(model, kw), 'F the police kit: %08x holds its own %08x' % (model, kw))
        foreign = [w for o in cars.values() for w in o.get(ks, ()) if w != kw and not ce.own(model, w)]
        anyw = foreign[:3] + [w for w in (cars.get(model, {}).get(ks, ())) if w != kw][:2]
        for w in anyw:
            check(ce.may(model, 'sedan', w, [kw], [kw]) == 'police_kit', 'F the police kit: %08x keeps %08x, %08x refused there' % (model, kw, w), ce.may(model, 'sedan', w, [kw], [kw]))
            try:
                got = ce.plan([kw], model, 'sedan', put=[w], factory=[kw])
            except ValueError as e:
                got = str(e)
            check(got == 'police_kit', 'F the police kit: plan never puts %08x in place of %08x' % (w, kw), got)
        try:
            got = ce.plan([kw], model, 'sedan', off=[kw])
        except ValueError as e:
            got = str(e)
        check(got == 'police_kit', 'F the police kit: plan never takes %08x off' % kw, got)
        free = [w for w in foreign if w not in kit]
        if model == 0x1044926f:
            check(free and ce.may(model, 'sedan', free[0], [], [kw]) != 'police_kit', 'F the police kit: a car that does not hold it takes another (non-kit) word there', free[:1])
    plain = road[0]['hash']
    check(not ce.own(plain, 0x5d95d924) and ce.may(plain, 'sedan', 0x5d95d924) == 'police_kit', 'F the police kit: another model\'s light bar never goes on (own only)')
    prov = ce.proven_places()
    # proven: Save Garage's slots, the stance words, and what the game kept on a spawned car (the interior of the Schutzen and the
    # Gauntlet Hellfire, save study); never seen kept: the steering wheel, the roll cage, doors, transmission
    check({'bumper_f', 'spoiler', 'wheel_camber_front', 'suspension', 'livery', 'interior'} <= prov and not {'steering', 'interior_rollcage', 'doors', 'transmission'} & prov, 'F the proven places', sorted(prov)[:8])
    un = [(m['hash'], w) for m in road[::7] for w in [x for o in cars.values() for x in o.get('steering', ())][:40] if not ce.own(m['hash'], w)]
    res = [(h, w, ce.may(h, 'sedan', w)) for h, w in un]
    check(res and all(r in ('own_only', 'no_place', 'bike') or (r is None and (ce._family(h, 'steering', w) or (h, w) in ce.kept())) for h, w, r in res)
          and any(r == 'own_only' for _, _, r in res), 'F a steering wheel of another model only in the family', [x for x in res if x[2] is None and not ce._family(x[0], 'steering', x[1])][:3])
    # (join 2026-12-16: road[0] is now the Airbus of cars-all, which has no spoiler place: 'no_place' came first; take a car with one)
    car0 = next(m for m in road if 'spoiler' in cars.get(ce.base_model(m['hash']), {})); many = [p & 0xffffffff for p in car0['build']['parts']]
    fill = [w for w, s in home.items() if s not in {home.get(p) for p in many}][:ce.MAX_WORDS]
    sp0 = next(w for h, o in sorted(cars.items()) if h != car0['hash'] for w in o.get('spoiler', ()) if not ce.own(car0['hash'], w))
    check(ce.may(car0['hash'], 'sedan', sp0, many + fill) == 'too_many' and ce.may(car0['hash'], 'sedan', sp0, many) != 'too_many', 'F at most 211 words a car (the longest list the game wrote)')
    import json as _j
    p = _j.loads(ce.page())
    check(p.get('maxWords') == 211 and p.get('drops', {}).get('46268fee') == 'stickers' and 'bumper_f' in p.get('shapePlaces', []) and 'engine' not in p.get('shapePlaces', []), 'F the page: maxWords, drops, shapePlaces')
    check(all(k in p for k in ('geo', 'more', 'placesOf', 'kept', 'base', 'handlingPlaces', 'bonehash', 'dmg', 'made', 'xnames')) and p['base'].get('88093e1b') == '%08x' % elegy
          and len(p['bonehash']) == len(ce.garagepartswap.BONES), 'F the page gets the fit numbers')


def every_owned(full):
    """1.2.7 one car editor: every car of a save that the old Car Studio opened (its catalog item has `studio`) has its
    entry in the page's ids, the cars beside the offer too (the Elegy's widebody, a held Boxville), so the page never waits forever.
    The saves of testdata and every 20th other one (--all: every save; reading the catalog of one takes some seconds)."""
    print('-- E every owned car opens in the page')
    import json
    ids = json.loads(ce.page())['ids']
    files = copies = 0
    extra = {v['id'] for v in nv.car_parts.load(nv._base())['extra'].values()}
    seen_extra, lost = set(), []
    own = [f for f in saves() if HERE in f.parents]
    for f in own + [f for i, f in enumerate(x for x in saves() if HERE not in x.parents) if full or i % 20 == 0]:
        try:
            c = nv.catalog(f.read_bytes())
        except Exception:
            continue
        if not c.get('items'):
            continue
        files += 1
        for it in c['items']:
            if not it.get('studio') or not it.get('own'):
                continue
            copies += len(it['own'])
            if it['id'] in extra:
                seen_extra.add(it['id'])
            if it['id'] not in ids or not isinstance(ids[it['id']], list) or len(ids[it['id']]) != 2:
                lost.append((f.name, it['id']))
    print('    %d owned copies with a Studio in %d saves; cars beside the offer seen: %s' % (copies, files, sorted(seen_extra)))
    check(files > 3 and copies > 50, 'E owned cars were read', (files, copies))
    check(not lost, 'E every owned car with a Studio has its page entry', lost[:8])
    check(all(i in ids for i in extra) and all(i in ids for i in nv.catalog_data()['held']), 'E every extra and held entry of the catalog is in the page data')
    check(all(ids[i][0] == '%08x' % h for h, v in nv.car_parts.load(nv._base())['extra'].items() for i in [v['id']] if i in ids), 'E an extra car has its own model hash')


if __name__ == '__main__':
    full = '--all' in sys.argv
    every_owned(full)
    data()
    fit_places()
    rules()
    same_place()
    every_part(full)
    real(full)
    print('car editor: %d passed, %d failed' % (OK, BAD))
    sys.exit(1 if BAD else 0)
