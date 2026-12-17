# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
"""1.2.7 cars: fixes of Save Garage 1.58.0 -> 1.63.1 (Save Garage by NotHGM, GPL-3.0) that our engine still missed.
Each part fails on the code before its fix. Real saves of this PC are read into memory only (copies; nothing is written
back), no network, no PS5. Run: python -I -B -X utf8 engine/test_cars_sg163.py [part ...]   (parts: 1 2 3 4 5 6 7)

  2 the police spec in codes and car files: read, written and kept (Save Garage 1.58.0)"""
import glob
import hashlib
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import money  # noqa: E402
import neon_vehicles as nv  # noqa: E402
import sharecodes as S  # noqa: E402
import vehiclecode as vc  # noqa: E402
from sgx import featurelib as fl  # noqa: E402
from sgx import garage as g  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
M32 = 0xffffffff
SAVE_GLOB = str(Path.home() / 'GTA6SaveEditor' / 'consoles' / '*' / 'sessions' / '*' / 'dec' / 'sdimg_SAVEDATASARC*' / 'SARC*')
PARTS = set(sys.argv[1:]) or {'2', '3', '5', '10', '11', '12', '13', '14', '7'}


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  ' + str(detail)[:400]), flush=True)


def err_of(fn, *a, **k):
    try:
        fn(*a, **k)
    except Exception as e:                      # noqa: BLE001
        return str(e)
    return None


_SAVES = []


def real_saves():
    """[(name, bytes)] of the distinct decrypted saves on this PC (read only; name: the first 10 hex of its sha1)."""
    if not _SAVES:
        seen = set()
        for f in sorted(glob.glob(SAVE_GLOB)):
            if '.secrets' in f:
                continue
            b = Path(f).read_bytes()
            h = hashlib.sha1(b).hexdigest()
            if h not in seen and len(b) > 100000:
                seen.add(h)
                _SAVES.append((h[:10], b))
    return _SAVES


def state(b):
    _, secs, _, _, _, ii, iv = nv._sections(b)
    return nv._state(secs[ii], secs[iv])


def cars_of(pred, want=1, limit=None):
    """[(save name, bytes, state, row, record)] of up to `want` vehicle rows of real saves for which pred(st, r, rec)."""
    out = []
    for name, b in real_saves()[:limit]:
        try:
            st = state(b)
        except (money.SaveError, ValueError, KeyError, IndexError):
            continue
        if not st.get('cols'):
            continue
        for r in range(st['rows']):
            k = st['row_keys'][r]
            rec = st['by_key'].get(k) if k else None
            if rec is not None and pred(st, r, rec):
                out.append((name, b, st, r, rec))
                break
        if len(out) >= want:
            break
    return out


# ---------------------------------------------------------------- 2. the police spec in codes and files
if '2' in PARTS:
    print('-- 2 the police spec bit of SGV2 codes and "spec" in car files (Save Garage 1.58.0 f472c372)', flush=True)
    import json
    import sharefiles as SF
    from sgx import sharecode2 as sc2

    def _code(b, st, r):
        try:
            return S.car_code(b, '%08x' % st['row_keys'][r])
        except fl.FeatureError:
            return None
    plain = None
    for name, b in real_saves():
        try:
            st = state(b)
        except (money.SaveError, ValueError, KeyError, IndexError):
            continue
        for r in range(st['rows'] if st.get('cols') else 0):
            k = st['row_keys'][r]
            rec = st['by_key'].get(k) if k else None
            if rec is not None and rec['model'] in g.POLICE_SPEC and rec['sound'] and nv._model_id(rec['model']):
                x = _code(b, st, r)
                if x and 'spec' not in x['car'] and S.read(x['code'])['pick']:
                    plain = x['car']
                    break
        if plain:
            break
    check(plain is not None, 'a real car of a model with a police spec, with a share code and a pick')
    if plain:
        # the code Save Garage 1.58.0 and later writes for it on its police spec: the same bits and one 1 bit after the rows
        best = min((vc._bits2(plain, t) for t in range(1, sc2.SETS + 1)), key=lambda vn_: vn_[1])
        theirs = '%s-%s' % (vc.PREFIX2, sc2.to_base62(vc.PREFIX2, (best[0] << 1) | 1, best[1] + 1))
        zero = '%s-%s' % (vc.PREFIX2, sc2.to_base62(vc.PREFIX2, best[0] << 1, best[1] + 1))
        e = err_of(S.read, theirs)
        check(e is None, 'a short code with the police spec bit is read (was share_bad_code "bits left over")', e)
        if e is None:
            got = S.read(theirs)
            check(got['spec'] == 'police' and got['notCarried']['spec'] is True and got['pick'] == S.read(vc.encode(plain))['pick'],
                  'read() says the car is on its police spec and that the spec is not carried over; the pick (its parts) is the same',
                  (got['spec'], got['notCarried'], got['pick'] and got['pick'][:30]))
            check(got['code'] == theirs and vc.decode2(theirs) == dict(plain, spec='police'),
                  'its code stays the short one with the bit (SGV1 has no place for it)', got['code'][:40])
        check(vc.encode2(dict(plain, spec='police')) == theirs, 'our writer writes exactly that code for the car on its police spec')
        check(vc.encode2(plain) == '%s-%s' % (vc.PREFIX2, sc2.to_base62(vc.PREFIX2, *best)) and 'spec' not in vc.decode2(vc.encode2(plain)),
              'without the spec the short code is as before and reads back without it')
        check(err_of(S.read, zero) == 'share_bad_code', 'a 0 bit after the rows is still refused (share_bad_code)', err_of(S.read, zero))
        other = next(mh for mh in sorted(g.MODELS) if mh not in g.POLICE_SPEC and nv._model_id(mh))
        bo = min((vc._bits2(dict(plain, model='%08x' % other), t) for t in range(1, sc2.SETS + 1)), key=lambda vn_: vn_[1])
        forged = '%s-%s' % (vc.PREFIX2, sc2.to_base62(vc.PREFIX2, (bo[0] << 1) | 1, bo[1] + 1))
        check(err_of(S.read, forged) == 'share_bad_code', 'the bit on a model without a police spec is refused', err_of(S.read, forged))
        check(err_of(vc.encode, dict(plain, spec='police')) == 'share_bad_code' and vc.encode_any(plain) == vc.encode(plain),
              'SGV1 refuses the spec; encode_any gives SGV1 without it')
        f = {'format': 'save-garage-vehicles', 'version': 1, 'vehicles': [dict(plain, label='Police car', spec='police'), dict(plain)]}
        e = err_of(SF.read, json.dumps(f))
        check(e is None, 'a car file with "spec": "police" is read (was share_bad_file: the whole file)', e)
        if e is None:
            items = SF.read(json.dumps(f))['items']
            check(items[0].get('spec') == 'police' and items[0]['kind'] == 'vehicle' and items[1].get('spec') is None
                  and items[0]['pick'] == items[1]['pick'] and items[0]['title'] == 'Police car',
                  'the file\'s car keeps its spec, the other car has none, both get the same pick', [(x.get('spec'), x.get('problem')) for x in items])
        f['vehicles'][0]['spec'] = 'swat'
        check(err_of(SF.read, json.dumps(f)) == 'share_bad_file', 'any other "spec" refuses the file, as Save Garage does')
        f['vehicles'][0]['spec'] = 'police'
        f['vehicles'][0]['model'] = '%08x' % other
        check(err_of(SF.read, json.dumps(f)) == 'share_bad_file', '"police" on a model without a police spec refuses the file')
    # writing keeps it: a real car on its model's police spec (198 such records on the 629 saves: Aleutian, '19 Buffalo, APC)
    pol = cars_of(lambda st, r, rec: rec['model'] in g.POLICE_SPEC and rec['spec'] is not None
                  and rec['spec'] & M32 == g.POLICE_SPEC[rec['model']] & M32 and rec['sound'] and nv._model_id(rec['model']), want=2)
    check(len(pol) == 2, 'two real saves hold a car on its model\'s police spec', len(pol))
    for name, b, st, r, rec in pol:
        x = S.car_code(b, '%08x' % st['row_keys'][r])
        back = vc.decode_any(x['code'])
        got = S.read(x['code'])
        check(x['car'].get('spec') == 'police' and x['spec'] == 'police' and x['code'].startswith('SGV2-') and back == x['car']
              and got['spec'] == 'police' and got['code'] == x['code'] and x['base'] in (None, 'stock', 'donor', 'build'),
              'save %s: car_code of the police-spec %s keeps the spec (SGV2 with the bit; it was dropped before) and reads back the same'
              % (name, g.MODELS[rec['model']]['name']), (x['car'].get('spec'), x['code'][:8], got.get('spec')))


# ---------------------------------------------------------------- 3. parts of other cars in a code, for every build
if '3' in PARTS:
    print('-- 3 parts of other cars in a code: kept and named in every build (Save Garage 1.60.0 truckcode-160; Trial)', flush=True)
    import build_kind
    check(not getattr(build_kind, 'OWNER_BUILD', False) and S.merged_on() is True,
          'this tree is a users\' build, and merged cars are on in it (MERGED_USERS)')
    # real cars of this PC's saves that hold a body part Save Garage's lists give to other models only
    real = []
    for name, b in real_saves():
        try:
            st = state(b)
        except (money.SaveError, ValueError, KeyError, IndexError):
            continue
        for c in nv.my_cars(st) if st.get('cols') else ():
            rec = st['by_key'].get(int(c['k'], 16)) if c.get('k') else None
            if rec is None or not rec['sound'] or not nv._model_id(rec['model']) \
                    or any(x['car']['model'] == '%08x' % rec['model'] for _, x in real):
                continue
            ws = nv._parts_of(rec['blob']) or []
            if [w for w in vc.wrong_parts(rec['model'], ws) if w not in S._tied_words(rec['model'])]:
                try:
                    real.append((name, S.car_code(b, c['k'])))
                except fl.FeatureError:
                    pass
        if len(real) >= 6:
            break
    check(len(real) >= 3, 'real cars on this PC\'s saves hold a body part of another car (%d found)' % len(real))
    for name, x in real:
        got = S.read(x['code'])
        pc = got['partsCheck']
        words = [w for w in x['car']['words'] if int(w, 16) not in nv.PLATE_TEXT_WORDS]
        ok = pc['wrong'] >= 1 and len(pc['others']) == min(pc['wrong'], S.MERGED_MAX + 1) and all(o['word'] in words for o in pc['others'])
        if pc['refused'] is None and got['pickWhy'] is None:
            ok = ok and pc['merged'] == pc['wrong'] and all(o['word'] in got['pick'] for o in pc['others'])
        check(ok, 'save %s: the %s with %d part(s) of another car: %s, each part named (%s)' % (
            name, got['id'], pc['wrong'], 'pick with every part' if got['pick'] else 'no pick: ' + str(got['pickWhy']),
            ', '.join('%s %s%s' % (o['word'], o['slot'], ' noSlot' if o['noSlot'] else '') for o in pc['others'])), (got['pickWhy'], pc))
    # a part whose slot the model lacks is kept too (the game kept 11 such parts on players' cars), and named noSlot
    bike = next((x for _, x in real if S.read(x['code'])['pick']), None)
    if bike:
        mh = int(bike['car']['model'], 16)
        own = set(int(w, 16) for w in bike['car']['words'])
        far = next((w for w, ms in sorted(vc.body_owners().items()) if mh not in ms and w not in own and w not in S._tied_words(mh)
                    and vc.other_parts(mh, [w])[1]), None)
        got = S.read(vc.encode(dict(bike['car'], words=bike['car']['words'] + ['%08x' % far], rows=[])))
        o = [x for x in got['partsCheck']['others'] if x['word'] == '%08x' % far]
        check(got['pick'] and ('%08x' % far) in got['pick'] and o and o[0]['noSlot'] and got['pickWhy'] is None,
              'one more part of a slot this model lacks (%08x %s): kept in the pick, named noSlot (Save Garage would leave it out)'
              % (far, o[0]['slot'] if o else '?'), (got['pickWhy'], o))


# ---------------------------------------------------------------- 5. light_tint_rear_none
if '5' in PARTS:
    print('-- 5 light_tint_rear_none ef849027 is never offered or written (Save Garage 1.61.0 a947c137 REAR TINT NONE)', flush=True)
    import json
    import car_editor as CE
    NONE = 0xef849027
    raw = (HERE / 'neon' / 'car_editor.json').read_text('utf-8')
    d = json.loads(raw)
    check('ef849027' not in raw and all('ef849027' not in [x[i:i + 8] for i in range(0, len(x), 8)]
                                         for o in d['cars'].values() for x in o.values()),
          'engine/neon/car_editor.json offers the word for no model (the PMP 700 had it)')
    check(json.dumps(d, ensure_ascii=False, separators=(',', ':')) == raw and d['format'] == 'astra-car-editor/1'
          and d['cars']['20fe4623']['light_tint_rear'] == '758f0146', 'the file keeps its format; the PMP 700 keeps its other rear tint')
    check(NONE in nv.NOT_IN_GAME_WORDS and nv.pick_entry('pmp700|f=ef849027') is None,
          'a pick that puts the word on a PMP 700 is refused (was written)', nv.pick_entry('pmp700|f=ef849027') and 'written')
    other = nv.catalog_data()['offer']['pmp700']['build']['parts']
    held = list(other) + [NONE]
    opts = [w for pl, ws in CE.load()['cars'][0x20fe4623].items() if pl != 'light_tint_rear' for w in ws if w not in other]
    on = next(w for w in opts if nv._edited(list(other), 0x20fe4623, 'car', {'f': '%08x' % w}, other, 'pmp700') is not None)
    kept = nv._edited(held, 0x20fe4623, 'car', {'f': '%08x' % on}, other, 'pmp700')
    check(kept is not None and NONE in kept[0], 'a car that already holds the word may still be edited elsewhere, and keeps it '
          '(the guard refuses only what an edit adds)', kept and kept[1])
    # the guard alone: the Car Editor's data as 1.61.0 gave it (the word back in the PMP 700's list, in memory only)
    L = CE.load()
    tint = L['cars'][0x20fe4623]['light_tint_rear']
    try:
        L['cars'][0x20fe4623]['light_tint_rear'] = tuple(tint) + (NONE,)
        L['home'][NONE] = 'light_tint_rear'
        plan = CE.plan(list(other), 0x20fe4623, 'car', [NONE], [], None, other)
        got = nv._edited(list(other), 0x20fe4623, 'car', {'f': 'ef849027'}, other, 'pmp700')
    finally:
        L['cars'][0x20fe4623]['light_tint_rear'] = tint
        L['home'].pop(NONE, None)
    check(NONE in plan[0] and got is None, 'with the old data the Car Editor\'s plan puts the word on; the engine guard (_edited) '
          'refuses it', got and got[1])


# ---------------------------------------------------------------- 10. one word per place (Bulletproof level 2)
if '10' in PARTS:
    print('-- 10 one word per place: Bulletproof level 2 and a general guard (the owner\'s PS5 test: 3 of 3 cars lost the second grades)', flush=True)
    import car_armour as ca
    import car_editor as CE
    stock = nv.catalog_data()['offer']['sultan']['build']['parts']
    two = ca.put(stock, 2, stock)
    check(two == ca.put(stock, 1, stock) and len(ca.words(two)) == 3 and ca.TYRES[1] not in two and ca.BODY[1] not in two
          and nv.places_twice(two) == [], 'Bulletproof level 2 writes one word per place: glass 01, tyres 01, body 03 (was all five)',
          [hex(w) for w in ca.words(two)])
    check(nv.places_twice([ca.TYRES[0], ca.TYRES[1]]) == ['armour_tyres'] and nv.places_twice([ca.BODY[0], ca.BODY[1]]) == ['armour_body']
          and nv.places_twice([ca.BODY[0], ca.LOW[0]]) == ['armour_body'] and nv.places_twice([ca.TYRES[0], ca.TYRES[1]], [ca.TYRES[1], ca.TYRES[0]]) == [],
          'places_twice: the two tyre grades and the body grades are one place each; what the car held already is no new double')
    # every record of the real saves: what the game wrote passes as it is (before = itself); how many hold a double at all
    recs = dbl = 0
    for name, b in real_saves()[:300]:
        try:
            st = state(b)
        except (money.SaveError, ValueError, KeyError, IndexError):
            continue
        for rec in st.get('recs') or ():
            ps = nv._parts_of(rec['blob']) or []
            recs += 1
            dbl += bool(nv.places_twice(ps))
            if nv.places_twice(ps, ps):
                check(False, 'a record passes against itself', name)
    check(recs > 1000 and dbl * 100 < recs, 'of %d records of 300 real saves %d hold two words of one place (the game keeps one; '
          'a record passes against itself)' % (recs, dbl), dbl)
    # the guard on the writers: two bumpers of one model on a new car and on an owned car are refused
    m = nv.catalog_data()['offer']['sultan']
    home = CE.load()['cars'][m['hash']]
    pl = next(p for p, ws in sorted(home.items()) if len(ws) >= 2 and all(w not in m['build']['parts'] for w in ws[:2]))
    a2, b2 = home[pl][0], home[pl][1]
    look = [w for w in m['build']['parts'] if nv.word_place(w) != pl] + [a2, b2]
    e = nv.pick_entry('sultan|x=' + nv.look_hex(look))
    check(e is not None and not e.get('refused'), 'a whole car copied as it is (a share code, a saved look) keeps the words it '
          'held, two of one place (%s) too: what the game wrote' % pl, e and e.get('refused'))
    e2 = nv.pick_entry('sultan|x=%s|b=2' % nv.look_hex(look + [ca.TYRES[1]]))
    check(e2 is not None and not nv.places_twice(e2['build']['parts'], look + [ca.TYRES[1]]) and ca.TYRES[1] not in e2['build']['parts'],
          'Bulletproof on such a copy adds no second word to a place (the second tyre grade goes)', e2 and e2.get('refused'))
    r = S.read(vc.encode({'model': '%08x' % m['hash'], 'preset': '00000000', 'name': ['00000000', '00000000'], 'plate': 'BOB  RU\x00',
                          'words': ['%08x' % w for w in look], 'rows': []}))
    check(r['pickWhy'] != 'place_twice', 'a share code is not refused for what the shared car held', r['pickWhy'])
    hit = cars_of(lambda st, r_, rec: rec['model'] == m['hash'] and nv._tunable(rec, set(st['row_keys']))
                  and st['row_keys'].count(rec['key']) == 1, want=1) or \
        cars_of(lambda st, r_, rec: nv._tunable(rec, set(st['row_keys'])) and st['row_keys'].count(rec['key']) == 1
                and nv._model_id(rec['model']) and nv.armour_can(nv.catalog_data()['offer'].get(nv._model_id(rec['model']))), want=1)
    if hit:
        name, b, st, r_, rec = hit[0]
        k = '%08x' % rec['key']
        out, _ = nv.tune_cars(b, [k + '|b=2'])
        ps = nv._parts_of(state(out)['by_key'][rec['key']]['blob'])
        check(len(ca.words(ps)) == 3 and not nv.places_twice(ps, nv._parts_of(rec['blob'])),
              'save %s: an owned car set to level 2 holds one word per place' % name, [hex(w) for w in ca.words(ps)])
        mine = nv._parts_of(rec['blob'])
        twice = list(mine) + [next(w for ws in CE.load()['cars'].values() for p_, x in ws.items() for w in x
                                   if p_ == nv.word_place(next(y for y in mine if nv.word_place(y) and not nv.word_place(y).startswith('armour_')))
                                   and w not in mine)]
        e = err_of(nv.tune_cars, b, ['%s|x=%s' % (k, nv.look_hex(twice))])
        check(e == 'place_twice', 'save %s: a tune that gives the car a second word in one place is refused (place_twice)' % name, e)
    else:
        check(False, 'a real car that can take Bulletproof')


# ---------------------------------------------------------------- 11. a car's own livery of Save Garage's shared list
if '11' in PARTS:
    print('-- 11 shared liveries (Save Garage garagemods.LOOSE livery): placed, replaced, shown (crash study 3a)', flush=True)
    import car_editor as CE
    from sgx import garagemods as gm
    loose = set(gm.words(gm.LOOSE['livery']))
    check(all(CE.place_of(w) == 'livery' for w in loose), 'every word of Save Garage\'s shared livery list has the place livery (478 had none)',
          sum(1 for w in loose if CE.place_of(w) != 'livery'))
    other = [(k, w) for k, v in gm.LOOSE.items() for w in gm.words(v) if CE.place_of(w) is None]
    check(not other, 'no word of any other shared list is without a place', other[:5])
    rd = nv.rims_data()
    hit = cars_of(lambda st, r, rec: nv._model_id(rec['model']) and nv._tunable(rec, set(st['row_keys']))
                  and st['row_keys'].count(rec['key']) == 1
                  and any(p in loose and p not in rd['liveries'].get(nv._model_id(rec['model']), set()) for p in nv._parts_of(rec['blob']))
                  and len(rd['liveries'].get(nv._model_id(rec['model']), set())) >= 1, want=2)
    check(len(hit) == 2, 'two real cars wear a livery of the shared list (Ganado, Cheetah2, Penumbra FF ...)')
    for name, b, st, r, rec in hit:
        mid = nv._model_id(rec['model'])
        parts = nv._parts_of(rec['blob'])
        old = next(p for p in parts if p in loose and p not in rd['liveries'][mid])
        new = sorted(rd['liveries'][mid] - set(parts))[0]
        m = nv.catalog_data()['offer'][mid]
        own = [o for o in nv.own_copies(st, m) if o['k'] == '%08x' % rec['key']]
        check(own and own[0]['paint'] == '%08x' % old, 'save %s: the %s shows its livery %08x as on the car now' % (name, mid, old),
              own and own[0]['paint'])
        out, _ = nv.tune_cars(b, ['%08x|l=%08x' % (rec['key'], new)])
        ps = nv._parts_of(state(out)['by_key'][rec['key']]['blob'])
        check(new in ps and old not in ps and sum(1 for p in ps if CE.place_of(p) == 'livery') == 1,
              'save %s: a paint job put on the %s replaces it (one livery; it was left on: two)' % (name, mid),
              [hex(p) for p in ps if CE.place_of(p) == 'livery' or p in loose])


# ---------------------------------------------------------------- 12. a police car keeps its police kit
if '12' in PARTS:
    print('-- 12 a police car keeps its police markers and roof light bar under f= and d= (crash study 3b)', flush=True)
    import car_editor as CE
    from sgx import garagepolice as gp
    KIT = set(gp.POLICE_MARKERS) | {w for w, _ in gp.ROOF_BARS}
    hit = cars_of(lambda st, r, rec: nv._model_id(rec['model']) and nv._tunable(rec, set(st['row_keys']))
                  and st['row_keys'].count(rec['key']) == 1 and KIT & set(nv._parts_of(rec['blob'])), want=1)
    check(len(hit) == 1, 'a real police car (it holds a police marker or roof light bar)')
    if hit:
        name, b, st, r, rec = hit[0]
        k = '%08x' % rec['key']
        parts = nv._parts_of(rec['blob'])
        kit = [w for w in parts if w in KIT]
        tried = 0
        for w in kit:
            pl = CE.place_of(w)
            if pl is None:
                continue
            e = err_of(nv.tune_cars, b, ['%s|d=%08x' % (k, w)])
            check(e is not None, 'save %s: d= cannot take the police kit word %08x (place %s) off the %s' % (name, w, pl, nv._model_id(rec['model'])), e)
            alien = next((x for ws in CE.load()['cars'].values() for p_, xs in ws.items() if p_ == pl for x in xs
                          if x not in parts and not CE.own(rec['model'], x)), None)
            if alien is not None:
                e = err_of(nv.tune_cars, b, ['%s|f=%08x' % (k, alien)])
                check(e is not None, 'save %s: f= cannot put another car\'s part (%08x) in the police kit\'s place %s' % (name, alien, pl), e)
            tried += 1
        check(tried >= 1, 'the police kit words have places to test (%d)' % tried)


# ---------------------------------------------------------------- 13. parts of other cars come off again (plan C6)
if '13' in PARTS:
    print('-- 13 a car with a second set of rows in another model\'s slots: parts of other cars come off again (plan C6)', flush=True)
    import car_editor as CE
    EM = nv.catalog_data()['offer']['emerus']['hash']
    PUT = [0x9b0d2c20, 0xb8f4dc82, 0x6e9df9e4, 0xb74270a4, 0xdd534707, 0x4d6ed3b5, 0x3c7a5cd0]
    hit = cars_of(lambda st, r, rec: rec['model'] == EM and nv._tunable(rec, set(st['row_keys'])) and st['row_keys'].count(rec['key']) == 1
                  and any(x[1] != nv.car_parts.slot_hash('emerus', 'respray_ext_trim1') and x[0] == 0x9ef650d6
                          for x in (nv._rows_under(st, r)[1] or ())), want=1)
    check(len(hit) == 1, 'a real Emerus with leftover rows in another model\'s slots')
    if hit:
        name, b, st, r, rec = hit[0]
        k = '%08x' % rec['key']
        try:
            one, _ = nv.tune_cars(b, ['%s|f=%s' % (k, ','.join('%08x' % x for x in PUT))])
            e = err_of(nv.tune_cars, one, ['%s|d=%s' % (k, ','.join('%08x' % x for x in PUT))])
        except Exception as x:                  # noqa: BLE001
            e = 'f= refused: %s' % x
        check(e is None, 'save %s: 7 parts of other cars put on the Emerus come off again (was car_rows_changed)' % name, e)
        if e is None:
            two, _ = nv.tune_cars(one, ['%s|d=%s' % (k, ','.join('%08x' % x for x in PUT))])
            s1, s2 = state(one), state(two)
            left = lambda s_: sorted(x for x in (nv._rows_under(s_, r)[1] or ()) if x[0] == 0x9ef650d6)   # noqa: E731
            check(left(s1) == left(s2) and not set(PUT) & set(nv._parts_of(s2['by_key'][rec['key']]['blob'])),
                  'the leftover rows stay as they were, and none of the 7 parts is left')


# ---------------------------------------------------------------- 14. one car refuses a several-car change: which one
if '14' in PARTS:
    print('-- 14 a car that refuses a change of several cars is named by key and reason (plan I4)', flush=True)
    import car_editor as CE
    def _six(st):
        return [rec for rec in st['recs'] if nv._tunable(rec, set(st['row_keys'])) and st['row_keys'].count(rec['key']) == 1
                and nv._model_id(rec['model'])]
    hit = cars_of(lambda st, r, rec: len(_six(st)) >= 6, want=1)
    check(bool(hit), 'a real save with six cars that can be changed')
    if hit:
        name, b, st, r, rec = hit[0]
        six = _six(st)[:6]
        bad = six[3]
        ps = nv._parts_of(bad['blob'])
        pl = next(p for p in sorted({CE.place_of(w) for w in ps} - {None}) if len([w for w in CE.load()['home'] if CE.load()['home'][w] == p]) > 1)
        two = next(w for w, p in CE.load()['home'].items() if p == pl and w not in ps)
        tunes = ['%08x|b=0' % x['key'] if i != 3 else '%08x|x=%s' % (x['key'], nv.look_hex(ps + [two])) for i, x in enumerate(six)]
        try:
            nv.tune_cars(b, tunes)
            got = None
        except money.SaveError as e:
            got = e
        car = getattr(got, 'car', None)
        check(got is not None and isinstance(car, dict) and car['key'] == '%08x' % bad['key'] and car['reason'] == str(got)
              and car['name'], 'save %s: the change of six cars is refused for the fourth, and the refusal names it: key %08x, reason %s'
              % (name, bad['key'], got), car)
        import app
        f = app.Fail('save_' + str(got), 'Car: x')
        f.car = car
        check(app._job_error(f.code, 'Car: x', f).get('car') == car, 'the page gets it in the job\'s error (error.car)')


# ---------------------------------------------------------------- 7. two cars that share one record number
if '7' in PARTS:
    print('-- 7 record numbers two cars share: our adds never make one; Save Doctor repairs one (Trial; Save Garage 1.58.0 '
          'RECORD NUMBERS)', flush=True)
    import collections
    import save_doctor as sd
    import vehicle_doctor as vdoc
    from sgx import garage as sgg

    def clashes(st):
        c = collections.Counter(x['b24'] for x in st['recs'] if x['b24'])
        return {n for n, k in c.items() if k > 1}
    found = []
    for name, b in real_saves():
        try:
            st = state(b)
        except (money.SaveError, ValueError, KeyError, IndexError):
            continue
        if st.get('recs') and clashes(st):
            found.append((name, b, st))
        if len(found) >= 3:
            break
    check(len(found) >= 2, 'real saves of this PC hold a record number two cars share (%d found)' % len(found))
    for name, b, st in found:
        c0 = clashes(st)
        picks = [p for p in ('stanier55', 'carbonizzare', 'sanchez') if not nv._owned(nv.pick_entry(p), st)]
        new, log = nv.add_phone_cars(b, picks)
        s1 = state(new)
        mine = {v['key'] if isinstance(v['key'], int) else int(v['key'], 16) for v in log['vehicles']}
        n_new = [x['b24'] for x in s1['recs'] if x['key'] in mine]
        check(clashes(s1) == c0 and all(n and sum(1 for x in s1['recs'] if x['b24'] == n) == 1 for n in n_new),
              'save %s: %d cars added, each with a number no other record has; the old clash is as it was' % (name, len(mine)))
        res = sd.scan(b)
        nums = [p for p in res['problems'] if p['kind'] == 'number']
        check(len(nums) == len(c0) and all(p['auto'] is False and p['trial'] for p in nums),
              'save %s: Save Doctor finds the clash (%s), a Trial, not in Fix all' % (name, ', '.join(p['car'] for p in nums)))
        can = [p for p in nums if p['fix']]
        if can:
            out, flog = sd.fix(b, [p['id'] for p in can])
            s2 = state(out)
            changed = [(a['key']) for a, c in zip(st['recs'], s2['recs']) if a['blob'] != c['blob']]
            check(not clashes(s2) - (c0 - {p['number'] for p in can}) and all(
                a['blob'][:24] == c['blob'][:24] and a['blob'][26:] == c['blob'][26:] for a, c in zip(st['recs'], s2['recs']))
                and len(changed) == sum(p['change'] for p in can) and [x['kind'] for x in flog] == ['number'] * len(can),
                'save %s: the fix gives %d car(s) a number of their own: bytes 24-25 and the CRC, nothing else' % (name, len(changed)))
            check(sgg.read(out).get('problem') == sgg.read(b).get('problem') and not [p for p in sd.scan(out)['problems'] if p['kind'] == 'number'],
                  'save %s: Save Garage\'s reader reads it as before; Save Doctor finds no clash after' % name)
            check(sd.fix_all(b)[0] == sd.fix(b, [p['id'] for p in res['problems'] if p['auto']])[0],
                  'save %s: Fix all leaves the number alone' % name)


print('\n%d passed, %d failed (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
