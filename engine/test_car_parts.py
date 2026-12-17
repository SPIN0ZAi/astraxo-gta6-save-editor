r"""0.8.9 cars: the parts, the plates and the looks (engine\car_parts.py, engine\neon\car_parts.json, car_looks.json) and the
nine faults the car review of 2026-12-10 found (its numbers 2 to 10). A plain script, PASS/FAIL counts, exit 0 only when every
check passes. No network but 127.0.0.1, no PS5; saves are only read (testdata\vehicles, and the owner's decrypted saves in
Documents\GTA VI Saves when they are there), every edit stays in memory.

  D data      the two data files: only model ids, hashes, names and proof; every proven option is offered; a tag for credit
  P plates    plate_bytes on every plate of every save; cars without plate parts get some, or no_plate_parts
  S slots     each catalogue car: label, group, opts, ok; the proof flag; Lowered / Raised
  T tune      the row of a bought part follows the part (2), nothing else in the save changes, odd rows are refused
  G garage    copies without a record (3), tracker rows (4), story parking (5)
  W swap      the old car's plate kept on a swap (6), two cars trade plates
  R rims      Double / Double-T (7), spoiler and roof spoiler (8)
  O owned     the GTA+ widebody Elegy and the police Coquette stay changeable (9), a changed one-off stays that car (10)
  L looks     real part lists, preset ids, the new models, the crash flag, two versions of one model
  N names     review 2: every refusal about one car says which car ('Car: <name>')
  V review 2  a look without a wheel, the Trial label against 0.8.8 (96324d4), the police looks, service specs, a Boxville
              0.8.8 added, names by preset, the Montagne police plates (the owner's saves and 0.8.8's engine, git archive)
  X added     2026-12-11: the parts of Save Garage 1.57.0 (tools\car_parts_add157.py): nothing taken out, no proof, no name twice;
              each new slot written on cars of the saves, on a new car, refused where the list has no such part; the turbo, and
              each upgrade of the Car upgrades card beside a Car Studio part; real codes; the table SEEN against the saves; whose
              names the plate designs have
  A api       /api/catalog through app.py carries all of it
"""
import json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import money, neon_vehicles as nv  # noqa: E402

PASSED, FAILED = [], []
POL = dict(nv.OWNER_POLICY, replace=True)
J = lambda n: money.joaat(n) & 0xffffffff
T = HERE / 'testdata' / 'vehicles'


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, ('-- ' + str(detail)[:400]) if detail != '' else '', flush=True)


def save(n):
    return (T / ('save%02d.dat' % n)).read_bytes()


def state(b):
    _, s, _, _, _, i, v = nv._sections(b)
    return nv._state(s[i], s[v])


def edit(b, pick=(), swap=(), tune=()):
    v = next(i for i in money.scan(b, POL)['items'] if i['kind'] == 'phonecars')
    ch = {'src': 'phone', 'inv': 0, 'idx': 0, 'value': v['value'], 'newValue': v['value'] + len(pick) - len(swap), 'pick': list(pick)}
    if swap:
        ch['swap'] = list(swap)
    if tune:
        ch['tune'] = list(tune)
    return money.patch(b, [ch], POL)


def code(fn, *a, **k):
    try:
        fn(*a, **k)
    except money.SaveError as e:
        return str(e)
    return None


def copy_of(b, model):
    it = next((i for i in money.scan(b, POL)['items'] if i['kind'] == 'car' and i.get('model') == model), None)
    if it is None:
        return None
    return money.patch(b, [{'src': it['src'], 'inv': it['inv'], 'idx': it['idx'], 'value': it['value'], 'newValue': it['value'] + 1}], POL)[0]


def under(st, r):
    return [tuple(x[:5]) for x in nv._rows_under(st, r)[1] or []]


def rows_of(st):
    """The main list without the column that counts ParentGuids entries: (guid, item, slot, quantity, flag) per row."""
    return [tuple(r[c] for c in (money.K_GUID, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG)) for r in money._rows(st['invs'][0], money.K_MAIN)]


def case_data():
    print('-- D data', flush=True)
    import car_parts
    P = json.load(open(HERE / 'neon' / 'car_parts.json', encoding='utf-8'))
    L = json.load(open(HERE / 'neon' / 'car_looks.json', encoding='utf-8'))
    for n, d in (('car_parts', P), ('car_looks', L)):
        check('Save Garage' in json.dumps(d['_meta']) and 'GPL-3.0' in json.dumps(d['_meta']), 'D %s.json says where it is from' % n)
        check(not re.search(r'SARC|Users|Documents|192\.168|BL3', json.dumps(d)), 'D %s.json: nothing private (no path, save name or address)' % n)
    for p in (HERE.parent / 'NOTICE.md', HERE / 'neon' / 'NOTICE.md'):
        t = p.read_text('utf-8')
        check('car_parts.json' in t and 'car_looks.json' in t and 'Save Garage 1.56.0' in t and 'NotHGM' in t, 'D credit in %s' % p.parent.name)
    cp = car_parts.load(str(HERE))
    check(cp['ok'] and len(cp['slots']) >= 50, 'D car_parts loads and checks', len(cp.get('slots') or ()))
    f = HERE.parent / 'tools' / 'compare_build.py'
    if f.is_file():
        t = f.read_text('utf-8')
        check("'car_parts.json'" in t and "'car_looks.json'" in t, 'D the build check knows the two files')


def case_plates():
    print('-- P plates', flush=True)
    odd, n, groups, seen = [], 0, 0, set()
    for f in [T / ('save%02d.dat' % k) for k in range(1, 11)] + sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('SARC*')):
        try:
            st = state(f.read_bytes())
        except Exception:
            continue
        for r in st.get('recs') or []:
            raw = nv._plate_raw(r['blob'])
            if not raw or raw in seen:
                continue
            seen.add(raw)
            t = raw.decode('latin-1')
            if not re.fullmatch('[A-Z0-9 ]{8}', t) or ' '.join(t.split()) == 'BOB RU' or not t.strip():
                continue
            n += 1
            groups += len(t.split()) > 2
            if nv.plate_bytes(t) != raw:
                odd.append(t)
    check(n >= 20 and not odd, 'P every plate in the saves goes in exactly as it is (%d different ones)' % n, odd[:10])
    check(groups == 0 and nv.plate_bytes('A B C') is None, 'P no plate in any save has three groups: a short "A B C" is refused')
    off = nv.catalog_data()['offer']
    info = {i: nv.studio_info(m) for i, m in off.items()}
    info = {i: x for i, x in info.items() if x}
    why = {i: x.get('plate') for i, x in info.items()}
    check(all(isinstance(p, dict) and (p['why'] in (None, 'plate_unproven') if p['ok'] is True else p['ok'] is False and p['why'] == 'no_plate_parts')
              for p in why.values()), 'P studio.plate: ok and a reason', [(i, p) for i, p in why.items() if not p][:5])
    added, refused, bad = 0, 0, []
    for i, p in why.items():
        m, e = off[i], nv.pick_entry(i + '|p=QNL 1737')
        if not p['ok']:
            refused += 1
            if not e or e.get('refused') != 'no_plate_parts':
                bad.append(i)
            continue
        had = m['build']['parts']
        ps = e['build']['parts'] if e and not e.get('refused') else []
        if not ps or nv.plate_parts(m, ps)[:2] != (ps, True):
            bad.append(i)
        added += nv.plate_parts(m, had)[0] != had
    check(not bad and added >= 10 and refused >= 5, 'P a typed plate brings a design and a frame where the car has none (%d), or is refused with its reason (%d)' % (added, refused), bad[:5])
    b = save(8)
    no = next(i for i, p in why.items() if not p['ok'] and not off[i]['build'].get('air'))
    check(code(nv.add_phone_cars, b, [no + '|p=QNL 1737']) == 'no_plate_parts', 'P %s: the writer says no_plate_parts' % no, code(nv.add_phone_cars, b, [no + '|p=QNL 1737']))
    yes = next(i for i, p in why.items() if p['ok'] and nv.plate_parts(off[i], off[i]['build']['parts'])[0] != off[i]['build']['parts'])
    new, _ = nv.add_phone_cars(b, [yes + '|p=VBFIGHTR'])
    rec = state(new)['recs'][-1]
    ps = nv._parts_of(rec['blob'])
    check(nv._plate_raw(rec['blob']) == b'VBFIGHTR' and nv.plate_parts(off[yes], ps)[:2] == (ps, True), 'P %s: the record holds VBFIGHTR, a design and a frame' % yes)


def case_slots():
    print('-- S slots', flush=True)
    off = nv.catalog_data()['offer']
    groups, ok_n, all_n, bad, susp, every = set(), 0, 0, [], set(), set()
    for i, m in off.items():
        for k, d in ((nv.studio_info(m) or {}).get('mods') or {}).items():
            groups.add(d['group'])
            every.add(k)
            hx = [o[0] for o in d['opts']]
            all_n += len(hx)
            ok_n += len(d['ok'])
            if k == 'suspension':
                susp |= {o[2] for o in d['opts']}
            if set(d['ok']) - set(hx) or len(set(hx)) != len(hx) or any(len(o) != 3 or not o[2] for o in d['opts']) \
                    or not d['label'].strip() or {'now', 'opts', 'pics', 'spots', 'label', 'ok', 'group'} - set(d):
                bad.append((i, k))
    check(not bad, 'S every slot: label, group, options with a shown name, ok only of its options', bad[:5])
    check(groups <= {'body', 'interior', 'paint', 'wheels', 'performance', 'plate', 'stance', 'other'} and {'body', 'performance', 'plate', 'wheels', 'stance', 'paint'} <= groups, 'S groups', groups)
    check(1000 < ok_n < all_n, 'S proven options (%d) are marked, the others are trials (%d in all)' % (ok_n, all_n))
    want = {'plate_front_rear', 'plate_base', 'bumper_f', 'wing_mirrors', 'Hood', 'roof', 'exhaust_vfx', 'wheel_rim_size', 'light_tint_front',
            'engine', 'transmission', 'boost', 'suspension'}
    check(want <= every, "S there are slots for plate, bumper, mirror, hood, roof, flames, wheel size, tint, engine, gearbox, boost, suspension", want - every)
    check(any(re.match(r'Lowered \d+', n) for n in susp) and any(re.match(r'Raised \d+', n) for n in susp), 'S suspension: Lowered NN, Raised NN', sorted(susp)[:8])


def tune_cases(b):
    """(table row, car key, part, another part of its slot, the two shop items, is it the rim) for every bought-part row of a
    car that can be changed."""
    import car_parts
    st, rd = state(b), nv.rims_data()
    cp = car_parts.load(str(HERE))
    rows = set(st['row_keys'])
    for r in range(st['rows']):
        rec = st['by_key'].get(st['row_keys'][r]) if st['row_keys'][r] else None
        mid = nv._model_id(rec['model']) if rec is not None else None
        if not mid or not nv._tunable(rec, rows) or st['row_keys'].count(rec['key']) != 1:
            continue
        parts, names = nv._parts_of(rec['blob']), nv._part_names(mid)
        have, base = {x[0]: x[1] for x in under(st, r)}, {'elegy_widebody': 'elegy'}.get(mid, mid)
        for w in parts:
            it = car_parts.item_of(cp, w, names.get(w))
            s, words = nv._slot_of(mid, w) if it in have else (None, ())
            if s is None or s == car_parts.LIVERY or sum(1 for x in words if x in parts) != 1:
                continue
            opts = [h for h in rd['rims'] if not nv._is_cover(rd['rims'][h])] if s == car_parts.RIMS else rd['mods'][mid].get(s, {})
            other = next((x for x in sorted(opts) if x != w and car_parts.item_of(cp, x, names.get(x))), None)
            suffix = {car_parts.RIMS: 'rims'}.get(s) or cp['slots'][s]['suffix']
            if other is not None and have[it] == car_parts.slot_hash(base, suffix):      # save09's Emerus has a second set in another car's slots
                yield r, rec['key'], w, other, it, car_parts.item_of(cp, other, names.get(other)), s == car_parts.RIMS


def case_tune():
    print('-- T tune', flush=True)
    done, bad, rest = 0, [], []
    for n in (1, 3, 9):
        b = save(n)
        st = state(b)
        for r, k, w, other, it, want, rim in tune_cases(b):
            out, _ = nv.tune_cars(b, ['%08x|%s=%08x' % (k, 'r' if rim else 'm', other)])
            s2 = state(out)
            a, z = under(st, r), under(s2, r)
            gone, new = [x for x in a if x not in z], [x for x in z if x not in a]
            done += 1
            if [x[0] for x in gone] != [it] or [x[0] for x in new] != [want] or gone[0][1:4] != new[0][1:4] or gone[0][4] == new[0][4]:
                bad.append((n, r, '%08x' % w, '%08x' % other, len(gone), len(new)))
                continue
            e0, t0 = money._load(b)[:2]
            e1, t1 = money._load(out)[:2]
            mine = {money._sec(e0, money.SEC_INV), money._sec(e0, money.SEC_VEH)}
            if [x for x in rows_of(st) if x[0] != gone[0][4]] != [x for x in rows_of(s2) if x[0] != new[0][4]] \
                    or [x['blob'] for x in st['recs'] if x['key'] != k] != [x['blob'] for x in s2['recs'] if x['key'] != k] \
                    or len(t0) != len(t1) or any(x != y for j, (x, y) in enumerate(zip(t0, t1)) if j not in mine) or s2['cols'] != st['cols']:
                rest.append((n, r, '%08x' % w))
    check(done >= 50 and not bad, 'T 2: the old part\'s row goes, the new part\'s comes in its place (%d cases)' % done, bad[:5])
    check(done >= 50 and not rest, 'T 2: no other row, car, record or section changes', rest[:5])
    b = save(1)
    st = state(b)
    r, k, w, other, it, want, rim = next(iter(tune_cases(b)))
    pick = '%08x|%s=%08x' % (k, 'r' if rim else 'm', other)
    check(nv.tune_cars(b, [pick])[0] == nv.tune_cars(b, [pick])[0] == edit(b, tune=[pick])[0], 'T the same change writes the same bytes, also through Prepare')
    e, s, gaps, head, tail = money._load(b)
    i = money._sec(e, money.SEC_INV)
    row = next(x for x in nv._rows_under(st, r)[1] if x[0] == it)[5]
    a0, z0 = money._list_bounds(s[i], 0, money.K_MAIN)
    a, q = nv._array(s[i], a0, z0, money.K_QTY)
    cells = s[i][a:q].split(b',')
    cells[row] = b'2'
    s = list(s)
    s[i] = s[i][:a] + b','.join(cells) + s[i][q:]
    odd = money._rebuild(head, e, s, gaps, tail)
    check(code(nv.tune_cars, odd, [pick]) == 'car_rows_changed', 'T a part row with quantity 2 (in no save): refused, nothing written', code(nv.tune_cars, odd, [pick]))
    try:
        nv.tune_cars(odd, [pick])
    except nv.SaveError as e:
        name = nv._car_name(st, r)[1]
        check(getattr(e, 'detail', '').startswith('Car: %s' % name), 'T 3: the refusal names the car (%s)' % e.detail)
    try:
        edit(odd, tune=[pick])
        check(False, 'T 3: Prepare refuses it with the car\'s name')
    except Exception as e:
        check(str(e) == 'car_rows_changed' and 'Car: ' in getattr(e, 'detail', ''), 'T 3: Prepare refuses it with the car\'s name', repr(e))
    # review 2: this check never ran on save01 (no car there has a rim and no part rows); save03 (an MTL Pumper) and save09 (an
    # Itali RSX) have one each
    rims, found = nv.rims_data()['rims'], []
    for n in (3, 9):
        b = save(n)
        st = state(b)
        for c in nv.my_cars(st):
            rec = st['by_key'].get(int(c['k'], 16)) if c.get('k') else None
            ps = nv._parts_of(rec['blob']) if rec is not None and nv._tunable(rec, set(st['row_keys'])) else []
            if any(p in rims for p in ps) and nv._rows_under(st, st['row_keys'].index(rec['key']))[1] == []:
                out, _ = nv.tune_cars(b, ['%s|r=%08x' % (c['k'], next(h for h in rims if h not in ps and not nv._is_cover(rims[h])))])
                check(rows_of(state(out)) == rows_of(st), 'T save%02d: a car with no part rows gets none made up (%s)' % (n, c['name']))
                found.append(c['name'])
                break
    check(len(found) == 2, 'T a car with a rim and no part rows is in save03 and save09', found)


def case_garage():
    print('-- G garage', flush=True)
    b = save(5)
    cars = {i.get('model') for i in money.scan(b, POL)['items'] if i['kind'] == 'car'}
    U = {c['model']: c for c in money.unlocks()['cars']}
    known = ('car_29975587', 'car_629d02cc', 'car_e569d872', 'jugular')
    check(not cars & {'infernus2', 'riot'} and set(known) <= cars, 'G 3: a copy nothing can build is not offered')
    for m in known:
        st = state(copy_of(b, m))
        rec = st['by_key'].get(st['row_keys'][-1])
        check(rec is not None and any(p in nv.rims_data()['rims'] for p in nv._parts_of(rec['blob'])) and nv._plate_raw(rec['blob']),
              'G 3: %s comes with its real build: a record, wheels, a plate' % U[m]['name'])
    for m in ('dubsta', 'toros'):
        st = state(copy_of(b, m))
        rows = under(st, st['rows'] - 1)
        check(rows and not {x[0] for x in rows} & nv.TRACKER_ROWS, 'G 4: the %s copy has its rows but no tracker row' % m, len(rows))
    for n in (1, 5, 7):
        b = save(n)
        st = state(b)
        inv = st['invs'][0]
        parents, main = money._data(inv[money.K_PARENTS]), money._rows(inv, money.K_MAIN)
        amb = {x[money.K_GUID] for x in main if x[money.K_SLOT] == money.joaat('slotid_garage_container_ambient')}
        story = {x[money.K_GUID] for x in main if x[money.K_ITEM] in money.GARAGES and parents[x[money.K_PARENT]] in amb}
        check(story and not story & {g for g, _ in money._garage_spots(inv)} and not story & {int(g['g']) for g in nv.garage_map(st)},
              'G 5: save%02d: no story parking among the free spots or on the planner' % n, len(story))
        car = next((c for c in nv.my_cars(st) if c['where'] == 'garage'), None)
        if car:
            _, s, _, _, _, i, v = nv._sections(b)
            check(all(code(nv.move_garage_cars, s[i], s[v], [{'g': car['g'], 'to': str(g), 'k': k}]) for g in story for k in (0, 1)),
                  'G 5: save%02d: no car is moved into story parking' % n)
    it = [i for i in money.scan(save(7), POL)['items'] if i['kind'] == 'car' and not i['value']][0]
    check(code(money.patch, save(7), [{'src': it['src'], 'inv': it['inv'], 'idx': it['idx'], 'value': 0, 'newValue': 1}], POL) == 'garage_full',
          'G 5: save07 has only story parking: a copy is refused (garage_full)')
    # 2026-12-15 (a player: the Scooter Bros ride crashed the game when every parking spot was filled): Garage copies leave
    # money.KEEP_FREE spots empty; the page is told the spots it may fill (garageFree)
    for n in range(1, 9):
        b = save(n)
        free = len(money._garage_spots(money._invs(nv._sections(b)[1][nv._sections(b)[5]])[0]))
        sc = money.scan(b, POL)
        cars = [i for i in sc['items'] if i['kind'] == 'car' and not i['value']]
        if free < 2 or len(cars) < free:
            continue
        check(sc.get('garageFree') == free - money.KEEP_FREE == free - 1, 'K: save%02d: the page may fill %d of %d free spots' % (n, free - 1, free), sc.get('garageFree'))
        ch = [{'src': c['src'], 'inv': c['inv'], 'idx': c['idx'], 'value': 0, 'newValue': 1} for c in cars]
        check(code(money.patch, b, ch[:free], POL) == 'garage_full', 'K: save%02d: filling every free spot is refused (garage_full)' % n)
        out = money.patch(b, ch[:free - 1], POL)
        out = out[0] if isinstance(out, tuple) else out
        left = len(money._garage_spots(money._invs(nv._sections(out)[1][nv._sections(out)[5]])[0]))
        check(left == 1, 'K: save%02d: %d cars added, one spot stays empty' % (n, free - 1), left)


def case_swap():
    print('-- W swap', flush=True)
    b = save(1)
    st = state(b)
    raw_of = lambda s, c: nv._plate_raw(s['by_key'][int(c['k'], 16)]['blob']).decode()
    cars = [c for c in nv.my_cars(st) if c['where'] == 'garage' and c['swap'] and c.get('k') and c['plate'] and nv._plate_raw(st['by_key'][int(c['k'], 16)]['blob'])[3:5] == b'  ']
    c, raw = cars[0], raw_of(st, cars[0])
    # review 2: the page's Keep button sends the 8 places as the save holds them (plateKeep; review 3: my_cars plate8); typed
    # with one space ('FX7 50U', up to 0.8.8 the only form taken) a plate goes either side of the emblem, as the save holds
    # it ('FX7  50U': the shape of 312 of the 417 different plates in the owner's saves and testdata, test_car_studio P)
    plate, typed = raw, ' '.join(raw.split())
    check(nv.phone_state(b)['room'] > 0 and 'aleutian' not in nv.owned_versions(b), 'W 6: save01 has room on the list')
    check(c.get('plate8') == raw, 'W 6: my_cars gives the page the plate\'s 8 places (plate8)', c.get('plate8'))
    out, _ = edit(b, ['aleutian|p=' + plate], [c['g']])
    s2 = state(out)
    hit = [x for x in s2['recs'] if nv._plate_raw(x['blob']) == raw.encode()]
    check(s2['rows'] == st['rows'] and len(hit) == 1 and nv._model_id(hit[0]['model']) == 'aleutian' and c['g'] not in {x['g'] for x in nv.my_cars(s2)},
          'W 6: a swap with room on the list keeps the old car\'s plate (%s)' % plate, len(hit))
    out2, _ = edit(b, ['aleutian|p=' + typed], [c['g']])
    check([x for x in state(out2)['recs'] if nv._plate_raw(x['blob']) == raw.encode()], 'W 6: typed with one space it goes in the same (%s)' % typed)
    # review 3 (an older gap): a plate with a blank first (' XC 223 '; 16 different ones in the owner's saves and testdata)
    # reached the page as ' XC 223', and Keep sent 'XC 223' (written 'XC   223'). The record is made in memory: a tune gives
    # a car that plate
    lead = ' XC 223 '
    # 1.2.7: a typed plate whose last place is blank is refused (plate_blank_end), so the record gets it in memory here
    check(code(nv.tune_cars, b, ['%s|p=%s' % (cars[1]['k'], lead)]) == 'plate_blank_end', 'W 6: typing such a plate onto another car is refused (1.2.7)')
    _, s3, _, _, _, i3, v3 = nv._sections(b)
    st3, k3 = nv._state(s3[i3], s3[v3]), int(cars[1]['k'], 16)
    r3 = st3['by_key'][k3]
    s3[v3] = s3[v3].replace(nv._record_text(k3, r3['blob']), nv._record_text(k3, nv._retuned(r3['blob'], nv._parts_of(r3['blob']), lead.encode())))
    o3 = money._rebuild(*[money._load(b)[i] for i in (3, 0)], s3, *[money._load(b)[i] for i in (2, 4)])
    c3 = next(x for x in nv.my_cars(state(o3)) if x['g'] == cars[1]['g'])
    o4, _ = edit(o3, ['aleutian|p=' + c3['plate8']], [c3['g']])
    s4 = state(o4)
    check(c3['plate'] == lead.rstrip() and c3['plate8'] == lead and [nv._model_id(x['model']) for x in s4['recs'] if nv._plate_raw(x['blob']) == lead.encode()] == ['aleutian']
          and cars[1]['g'] not in {x['g'] for x in nv.my_cars(s4)}, 'W 6: a swap that keeps the plate %r (the 8 places the page has) writes it byte for byte' % lead,
          (c3['plate'], c3['plate8']))
    check(code(edit, b, ['aleutian|p=' + plate]) == 'plate_taken' and code(edit, b, ['aleutian|p=' + typed]) == 'plate_taken', 'W 6: without the swap that plate is still taken')
    check(code(edit, b, ['aleutian|p=' + plate], [cars[1]['g']]) == 'plate_taken', 'W 6: and when another car goes out, too')
    p = [x for x in nv.my_cars(st) if x.get('k') and x['plateWhy'] is None and x['plate'] and nv._plate_raw(st['by_key'][int(x['k'], 16)]['blob'])[3:5] == b'  '][:2]
    raws = [raw_of(st, x) for x in p]
    typed = [' '.join(x.split()) for x in raws]
    out, _ = edit(b, tune=['%s|p=%s' % (p[0]['k'], raws[1]), '%s|p=%s' % (p[1]['k'], raws[0])])
    s3 = state(out)
    check([raw_of(s3, x) for x in p] == raws[::-1], 'W 6: two cars trade their plates')
    out, _ = edit(b, tune=['%s|p=%s' % (p[0]['k'], typed[1]), '%s|p=%s' % (p[1]['k'], typed[0])])
    check([raw_of(state(out), x) for x in p] == raws[::-1], 'W 6: typed with one space too (either side of the emblem, as the saves hold them)')
    check(code(edit, b, (), (), ['%s|p=%s' % (p[0]['k'], typed[1])]) == 'plate_taken', 'W 6: one of them alone: taken')


def case_rims():
    print('-- R rims', flush=True)
    off, rd = nv.catalog_data()['offer'], nv.rims_data()
    cover = lambda p: rd['rims'][p]['m'].startswith('rim_aerocover')
    three = [i for i, m in off.items() if sum(1 for p in m['build']['parts'] if p in rd['rims']) > 1]
    bad = []
    for i in three:
        ps = off[i]['build']['parts']
        covers = [p for p in ps if p in rd['rims'] and cover(p)]
        new = next(h for h in rd['rims'] if h not in ps and not cover(h))
        e = nv.pick_entry('%s|r=%08x' % (i, new))
        got = e['build']['parts'] if e else []
        if got.count(new) != 1 or [p for p in got if p in covers] != covers or len(got) != len(ps):
            bad.append((i, got.count(new), len(covers)))
    check(len(three) >= 1 and not bad, 'R 7: a rim pick changes the wheel only; both aerocovers stay', (three[:6], bad[:4]))
    info = {i: nv.studio_info(m) or {} for i, m in off.items()}
    check(any('Spoiler' in x.get('mods', {}) and 'roof_spoiler' in x['mods'] for x in info.values()), 'R 8: spoiler and roof spoiler are two slots')
    many, n, P, also = [], 0, nv.car_parts.load(nv._base()), []
    for i, x in info.items():
        for k, d in (x.get('mods') or {}).items():
            o = next((y for y in d['opts'] if y[0] != d['now']), None)
            if o is None:
                continue
            n += 1
            e = nv.pick_entry('%s|m=%s' % (i, o[0]))
            # every word of that slot, also one this model's list lacks (a stock stitching), so nothing is left in it beside the pick
            here = {int(y[0], 16) for y in d['opts']} | set(nv.car_parts.members(P, nv.rims_data()['mods'][off[i].get('base') or i], k))
            # 1.2.0 (review): nor a word no list of ours names that the game has in the very same place (car_editor.place_of): 14 picks
            # left one beside the new part until then. Nothing else goes
            more = {p for p in off[i]['build']['parts'] if nv.car_editor.place_of(p) and nv.car_editor.place_of(p) == nv.car_editor.place_of(int(o[0], 16))} - here
            here |= more
            also += [(i, k)] * bool(more)
            if e is None or sum(1 for p in e['build']['parts'] if p in here) != 1 \
                    or [p for p in e['build']['parts'] if p not in here] != [p for p in off[i]['build']['parts'] if p not in here]:
                many.append((i, k))
    check(n > 1000 and not many, 'R 8: a pick in any slot of any car (%d) leaves one part in that slot and touches no other' % n, (len(many), many[:6]))
    check(len(also) == 14, 'R 8: 14 of those picks also take the unnamed part of the same place', also)


def case_owned():
    print('-- O owned', flush=True)
    b = save(9)
    st = state(b)
    rims = nv.rims_data()['rims']
    wide = next(c for c in nv.my_cars(st) if 'widebody' in c['name'].lower())
    e = {x['id']: x for x in nv.catalog(b)['items']}.get('elegy_widebody')
    check(e and e['fam'] == 'elegy' and any(o['k'] == wide['k'] for o in e['own']), 'O 9: the widebody Elegy is in the Car Studio', e and e.get('own'))
    check('elegy_widebody' not in {x['id'] for x in nv.catalog(save(8))['items']} and code(nv.add_phone_cars, b, ['elegy_widebody']) == 'not_in_catalog',
          'O 9: it is never offered to add')
    new = next(h for h in rims if not rims[h]['m'].startswith('rim_aerocover') and h not in nv._parts_of(st['by_key'][int(wide['k'], 16)]['blob']))
    out, _ = nv.tune_cars(b, ['%s|r=%08x' % (wide['k'], new)])
    check(new in nv._parts_of(state(out)['by_key'][int(wide['k'], 16)]['blob']), 'O 9: its wheels can be changed')
    for i in ('coquette4_pv1', 'akane_u_cousin_carlo_s_akane', 'tempesta_police', 'tempesta_pv22'):
        o, _ = edit(save(8), [i])
        c = nv.my_cars(state(o))[-1]
        o2, _ = edit(o, tune=['%s|r=%08x' % (c['k'], new)])
        c2 = nv.my_cars(state(o2))[-1]
        own = {x['id']: x for x in nv.catalog(o2)['items']}[i]
        check(c['id'] == c2['id'] == i and i in nv.owned_versions(o2) and any(x['k'] == c2['k'] for x in own['own']),
              'O 9, 10: %s is still that car after new wheels, and can be changed again' % i, (c['id'], c2['id']))
        check(code(nv.add_phone_cars, o2, [i]) == 'phone_duplicate', 'O 10: %s is not added twice' % i)


def case_looks():
    print('-- L looks', flush=True)
    off, rims = nv.catalog_data()['offer'], nv.rims_data()['rims']
    I = {x['id']: x for x in nv.catalog()['items']}
    uniq = [i for i in off if '_u_' in i]
    paints = nv.rims_data()['liveries']
    thin = [i for i in uniq if off[i]['base'] in off and len(set(off[i]['build']['parts']) - set(off[off[i]['base']]['build']['parts']) - set(paints.get(off[i]['base'], ()))) < 2]
    check(len(uniq) == 149 and len(thin) == 16,      # 0.8.9: 152, less 2 that are their plain car and 1 with no wheel
          'L 133 of the 149 unique cars have 2 or more parts of their own, not only a livery (16 do not; up to 0.8.8: none had)', (len(thin), thin[:8]))
    ours, got = {(m['hash'], m['build'].get('preset')) for m in off.values() if m['build'].get('preset')}, set()
    for n in (1, 2, 3, 9):
        st = state(save(n))
        for r in range(st['rows']):
            p, rec = nv._row_preset(st, r) if hasattr(nv, '_row_preset') else 0, st['by_key'].get(st['row_keys'][r])
            if p and rec:
                got.add((rec['model'], p & 0xffffffff))
    check(len(got & ours) >= 5, 'L preset ids: one-offs in the game\'s own rows carry the ids we write (%d of %d)' % (len(got & ours), len(got)), got - ours)
    # review 2026-12-10: Save Garage's stock lists are the record's own bytes (little-endian words). Read the other way (up to
    # the review) not one word was a part the game knows, and every rim was missing, so 6 had a wheel made up and 7 were
    # withheld. Read right, 13 name their own wheel, and most of their words are in game-written cars
    new = ('asterope2', 'blast', 'blazer4', 'eboost', 'emperor', 'journey', 'jugular', 'mallard', 'minivan', 'nimbe', 'ragno', 'rancher',
           'reclaimerclassic', 'willard')
    known = {p for x in off.values() if not x['build'].get('new_build') for p in x['build']['parts']}
    check(all(i in off and I[i]['trial'] and I[i]['proof'] == 'trial' for i in new)
          and all(any(p in rims for p in off[i]['build']['parts']) for i in new if i not in ('eboost', 'mallard'))
          and all(sum(p in known for p in off[i]['build']['parts']) >= 0.6 * len(off[i]['build']['parts']) for i in new),
          'L 14 new models: Trials (4), each with its own wheel; at least 6 in 10 of their parts are in the build of another listed car (a check of the data, no proof that the car loads)',
          [(i, sum(p in known for p in off[i]['build']['parts']), len(off[i]['build']['parts'])) for i in new if i in off])
    held = nv.catalog_data()['withheld']
    nimbe_rim = next(h for h, x in rims.items() if x['m'] == 'rim_motorbike_scooter_001')
    check(nimbe_rim in off['nimbe']['build']['parts'], 'L the Nimbe has the rim a game-written Nimbe has')
    check({i for i, w in held.items() if w == 'no_wheels'} == {'taco', 'boxville', 'boxville_u_cherry_popper_boxville'}
          and not [i for i, x in off.items() if nv._no_wheel(x)]
          and next(h for h, x in rims.items() if x['m'] == 'rim_uni_10_suv_012') in set(off['stockade']['build']['parts']) & set(off['stockade_pv10']['build']['parts']),
          'L 2: no road car without a wheel: the Stockade gets the rim a game Stockade has, the Boxvilles and the Taco Van stay out',
          {i: w for i, w in held.items() if w == 'no_wheels'})
    # review 4: a stock list from data is never proof, even when the game's saves hold a car of that model
    # review 2: the plain Tempesta is a Trial now (its MOD_ROWS were never tried in the game: trial() 'shared'), as it was at
    # 96324d4; a proven one: the Vapid Aleutian (the game's saves hold it, no trial flag)
    check(all(nv.proof(off[i]) == 'trial' for i in off if off[i]['build'].get('new_build')) and nv.proof(off['tempesta']) == 'trial'
          and nv.proof(off['aleutian']) == 'ok', 'L 4: every car built from a stock list is a Trial')
    # review 5: a plain ambulance holding some of configuration 4's own parts (it has only 4) is still the plain ambulance
    amb, pv = off['ambulance'], off['ambulance_pv4']
    own = [p for p in pv['build']['parts'] if p not in set(amb['build']['parts']) and p not in nv.PLATE_TEXT_WORDS]
    rec = lambda ps: {'model': amb['hash'], 'spec': amb['build']['spec'], 'blob': nv.build_record(amb['build']['spec'], amb['hash'], ps, b'AB12CD34', 0, 0)}
    half = amb['build']['parts'] + own[:len(own) // 2]
    most = [p for p in pv['build']['parts'] if p != own[0]] + [amb['build']['parts'][0]]
    check(len(own) == 4 and nv._version_of(rec(half), 0)['id'] == 'ambulance' and nv._version_of(rec(most), 0)['id'] == 'ambulance'
          and nv._version_of(rec(pv['build']['parts']), 0)['id'] == 'ambulance_pv4',
          'L 5: a car with 2 or 3 of the 4 parts of ambulance configuration 4 is the plain ambulance, with all 4 it is that one')
    # review 2: the rule for a look with 8 or more own parts (19 of the 20 police looks): more than half of them
    buf, bp = off['buffalo6'], off['buffalo6_police']
    lv = nv.rims_data()['liveries'].get('buffalo6', set())
    own = sorted(set(bp['build']['parts']) - set(buf['build']['parts']) - nv.PLATE_TEXT_WORDS, key=lambda p: (p not in lv, p))   # its paint job first
    recb = lambda ps: {'model': buf['hash'], 'spec': buf['build']['spec'], 'blob': nv.build_record(buf['build']['spec'], buf['hash'], ps, b'AB12CD34', 0, 0)}
    h = len(own) // 2
    check(len(own) >= nv.FEW_OWN and own[0] in lv and nv._version_of(recb(buf['build']['parts'] + own[:h]), 0)['id'] == 'buffalo6'
          and nv._version_of(recb(buf['build']['parts'] + own[:h + 1]), 0)['id'] == 'buffalo6_police',
          'L 5: a plain Buffalo STX with %d of the police look\'s %d own parts is the plain car, with %d the police one' % (h, len(own), h + 1))
    # review 3: exactly half is not more than half (configuration 8 has an even number of own parts, 78)
    p8 = off['buffalo6_pv8']
    own8 = sorted(set(p8['build']['parts']) - set(buf['build']['parts']) - nv.PLATE_TEXT_WORDS, key=lambda p: (p not in lv, p))
    h8 = len(own8) // 2
    check(len(own8) % 2 == 0 and len(own8) >= nv.FEW_OWN and own8[0] in lv and nv._version_of(recb(buf['build']['parts'] + own8[:h8]), 0)['id'] == 'buffalo6'
          and nv._version_of(recb(buf['build']['parts'] + own8[:h8 + 1]), 0)['id'] == 'buffalo6_pv8',
          'L 5: with exactly half (%d of %d) of configuration 8\'s own parts it is the plain car, with one more that one' % (h8, len(own8)))
    # review 3: a look with no paint job is read only by the words that mark it (no plain or one-off build of the model has
    # them) and its own wheel. The slicktop Tempesta (tempesta_pv22) has 80 own words; 72 of them, its wheel too, are on the
    # Tempesta's one-offs. A plain Tempesta with all of those is the plain car; with the 8 marking words it is the slicktop
    tp, t22, trims = off['tempesta'], off['tempesta_pv22'], nv.rims_data()['rims']
    own22 = set(t22['build']['parts']) - set(tp['build']['parts']) - nv.PLATE_TEXT_WORDS
    w22 = {p for p in own22 if p in trims and not nv._is_cover(trims[p])}
    ones = set().union(*(set(x['build']['parts']) for x in off.values() if x['hash'] == tp['hash'] and not x.get('look')))
    mark22, generic = sorted(own22 - ones), sorted(own22 & ones)
    rect = lambda ps: {'model': tp['hash'], 'spec': tp['build']['spec'], 'blob': nv.build_record(tp['build']['spec'], tp['hash'], ps, b'AB12CD34', 0, 0)}
    read = lambda ps: (nv._version_of(rect(tp['build']['parts'] + ps), 0) or {}).get('id')
    check(len(own22) == 80 and len(mark22) == 8 and len(w22) == 1 and w22 <= set(generic) and not set(t22['build']['parts']) & nv.rims_data()['liveries'].get('tempesta', set())
          and read(generic) == 'tempesta' and read(mark22) == 'tempesta_pv22' and read(mark22[:3] + generic) == 'tempesta' and read(mark22[:4] + sorted(w22)) == 'tempesta_pv22',
          'L 5: no paint job: a plain Tempesta with the %d own words of the slicktop the one-offs have too (its wheel among them) is the plain car, '
          'and with 3 of its %d marking words (4 of the 9 that count); with all of them, or 4 and its wheel (5 of 9), the slicktop' % (len(generic), len(mark22)),
          (len(own22), len(mark22), read(generic), read(mark22), read(mark22[:3] + generic), read(mark22[:4] + sorted(w22))))
    # review 3: the Coquette D10 has no stock list and no plain car: its police configurations are told apart by what they do
    # not share. Configuration 12 (no paint job) with another wheel is still configuration 12; it was None (and could be added twice)
    q1, q12 = off['coquette4_pv1'], off['coquette4_pv12']
    other = next(h for h, r in trims.items() if r['m'] == 'rim_donk_033')
    wheel = lambda m: [p for p in m['build']['parts'] if p in trims and not nv._is_cover(trims[p])]
    w1, w12 = wheel(q1), wheel(q12)
    recq = lambda ps: {'model': q12['hash'], 'spec': q12['build']['spec'], 'blob': nv.build_record(q12['build']['spec'], q12['hash'], ps, b'AB12CD34', 0, 0)}
    ch = [other if p in w12 else p for p in q12['build']['parts']]
    check('coquette4' not in off and len(w1) == len(w12) == 1 and nv._version_of(recq(ch), 0)['id'] == 'coquette4_pv12'
          and nv._version_of(recq([other if p in w1 else p for p in q1['build']['parts']]), 0)['id'] == 'coquette4_pv1'
          and nv._version_of(recq([p for p in ch if p not in set(q12['build']['parts']) - set(q1['build']['parts'])]), 0) is None,
          'L 5: a police Coquette D10 of configuration 12 on another wheel is that configuration, configuration 1 the same; without 12\'s own words, none')
    crash = {i for i, x in I.items() if x.get('proof') == 'crash'}
    # 1.2.7: + the four Save Garage 1.57.x CRASH_WARN_CALL names (ScooterBrothers delivery), not the two Buffalos
    call = ('sandking_4dr', 'ganado', 'coquette', 'akane')
    check({'marshall', 'pulsebike'} | set(call) <= {I[i]['fam'] for i in crash} | crash
          and all(I[i]['fam'] in ('marshall', 'pulsebike', 'riot') + call for i in crash)
          and not any(I[i]['fam'] in ('buffalo', 'buffalo6') for i in crash), 'L crash flag: Marshall, Pulsebike and (1.2.7) the four cars players report crash on delivery', crash)
    names = {}
    for i, m in off.items():
        names.setdefault(m['name'], []).append(i)
    check(not [v for v in names.values() if len(v) > 1] and I['tempesta_u_valiant_tempesta']['name'] == 'Valiant Tempesta'
          and 'tempesta_pv3' not in I and nv.catalog_data()['alias']['tempesta_pv3'] == 'tempesta_u_valiant_tempesta', 'L no two cars with one name (the two Valiant Tempestas are one car)', [v for v in names.values() if len(v) > 1])
    b, two = save(8), ['emerus', 'emerus_u_royal_ruby_emerus']
    o, log = nv.add_phone_cars(b, two)
    st = state(o)
    check(log['added'] == two and set(two) <= set(nv.owned_versions(o)) and len({r['key'] for r in st['recs']}) == len(st['recs']),
          'L two versions of one model together: two cars, each itself')
    check(log['sameModel'] == two and nv.add_phone_cars(b, ['emerus', 'akane'])[1]['sameModel'] == [],
          'L 8 (review 2): the log names two versions of one model in one basket (a Trial), and only those', log['sameModel'])
    check(code(nv.add_phone_cars, o, ['emerus']) == 'phone_duplicate' and code(nv.add_phone_cars, b, ['emerus', 'emerus']) == 'phone_duplicate', 'L the same version twice is refused')


def detail(fn, *a, **k):
    """(code, .detail) of the refusal fn raises, or (None, '')."""
    try:
        fn(*a, **k)
    except nv.SaveError as e:
        return str(e), getattr(e, 'detail', '')
    return None, ''


def case_named():
    """Review 2 (12): one check per refusal code about one car: .detail starts 'Car: <name>' (an owned car with its plate)."""
    print('-- N names', flush=True)
    off = nv.catalog_data()['offer']
    b = save(9)
    st = state(b)
    _, s, _, _, _, i_inv, i_veh = nv._sections(b)
    row = {str(st['cols']['guid'][r]): r for r in range(st['rows'])}
    cars = nv.my_cars(st)
    owned = lambda c: '%s (%s)' % (nv._car_name(st, row[c['g']])[1], st['by_key'][int(c['k'], 16)]['plate'])
    can = [c for c in cars if c.get('k') and c['plateWhy'] is None and st['by_key'][int(c['k'], 16)]['plate']]
    other = next(c['plate'].strip() for c in cars if c['plate'] and c['g'] != can[0]['g'] and nv.plate_bytes(c['plate'].strip()))
    got = detail(nv.tune_cars, b, ['%s|p=%s' % (can[0]['k'], other)])
    check(got == ('plate_taken', 'Car: ' + owned(can[0])), 'N plate_taken (a tune) names the car', got)
    new = next(m for m in off.values() if not m['build'].get('air') and not nv._owned(m, st) and nv.plate_parts(m, m['build']['parts'])[1])
    got = detail(nv.add_phone_cars, b, ['%s|p=%s' % (new['id'], other)])
    check(got == ('plate_taken', 'Car: %s (%s)' % (nv._name(new), other)), 'N plate_taken (a new car) names the car and the plate', got)
    shut = [c for c in cars if c.get('k') and c['plateWhy'] not in (None, 'no_plate_parts') and not c['plateTrial']]
    got = detail(nv.tune_cars, b, ['%s|p=NEW 123' % shut[0]['k']]) if shut else None
    check(got and got[0] == 'plate_not_editable' and got[1] == 'Car: ' + owned(shut[0]), 'N plate_not_editable names the car', got)
    noplate = next(m for m in off.values() if not nv.plate_parts(m, m['build']['parts'])[1] and not nv._owned(m, st))
    got = detail(nv.add_phone_cars, b, ['%s|p=QNL 1737' % noplate['id']])
    check(got == ('no_plate_parts', 'Car: ' + nv._name(noplate)), 'N no_plate_parts (a new car) names the car', got)
    trial = next(m for m in off.values() if nv.trial(m) and not nv._owned(m, st))
    got = detail(nv.add_phone_cars, b, [trial['id']], allow_trials=False)
    check(got == ('trial_not_allowed', 'Car: ' + nv._name(trial)), 'N trial_not_allowed names the car', got)
    air = next(m for m in off.values() if m['build'].get('air') and not nv._owned(m, st))
    keep = nv._spare_item, nv.NICK_WORDS
    try:
        nv._spare_item = lambda *a: None                 # in memory only: no spare item left
        got = detail(nv.add_phone_cars, b, [air['id']])
        check(got == ('no_spare_item', 'Car: ' + nv._name(air)), 'N no_spare_item names the aircraft', got)
        nv._spare_item, nv.NICK_WORDS = keep[0], ()       # every Flying word in use
        got = detail(nv.add_phone_cars, b, [air['id']])
        check(got == ('no_flying_name', 'Car: ' + nv._name(air)), 'N no_flying_name names the aircraft', got)
    finally:
        nv._spare_item, nv.NICK_WORDS = keep
    keep = nv._swap_gather
    c = next(c for c in cars if c['swap'])
    try:
        nv._swap_gather = lambda *a: None                # the rows under the car are not as they were
        got = detail(nv.swap_out, s[i_inv], s[i_veh], [c['g']], {'replace': True})
    finally:
        nv._swap_gather = keep
    check(got == ('vehicle_changed', 'Car: ' + nv._car_name(st, row[c['g']])[1]), 'N vehicle_changed (Replace) names the car', got)
    k = can[0]['k']
    got = detail(nv.tune_cars, b, ['%s|r=deadbeef' % k])
    check(got == ('not_in_catalog', 'Car: ' + owned(can[0])), 'N not_in_catalog (a tune) names the car', got)
    keep = nv._record_text
    try:
        nv._record_text = lambda *a: b'\0 not in the text \0'     # the record is not written the way the tune reads it
        got = detail(nv.tune_cars, b, ['%s|p=NEW 123' % k])
    finally:
        nv._record_text = keep
    check(got == ('layout_changed', 'Car: ' + owned(can[0])), 'N layout_changed (a tune) names the car', got)
    m = off['jugular']
    rims = nv.rims_data()['rims']
    bare = nv.look_hex([p for p in m['build']['parts'] if p not in rims and p != nv.OMITTED_PART])
    got = detail(nv.add_phone_cars, b, ['jugular|x=' + bare])
    check(got == ('no_wheels', 'Car: ' + nv._name(m)), 'N no_wheels (a look as a new car) names the car', got)


OLD = '96324d4'          # 0.8.8's engine, what review 2 compares with


def old_engine(tmp):
    """0.8.8's engine (git archive of OLD, read only; the big picture folders left out) in tmp: its path."""
    import io, subprocess, tarfile
    ex = ['engine/rims/mods', 'engine/rims/thumbs', 'engine/rims/cars', 'engine/rims/clothes', 'engine/neon/pictures']
    tar = subprocess.run(['git', '-C', str(HERE.parent), 'archive', OLD, 'engine'] + [':(exclude)' + x for x in ex],
                         capture_output=True, check=True, timeout=600).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(tmp, filter='data')
    return tmp / 'engine'


def old_run(eng, code, data=b'', *args):
    """Run code with 0.8.8's engine (its own process): stdout."""
    import subprocess
    r = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(eng)] + list(args), input=data, capture_output=True, timeout=900)
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors='replace')[-300:])
    return r.stdout


OLD_ADD = "import sys; sys.path.insert(0, sys.argv[1]); import neon_vehicles as nv; sys.stdout.buffer.write(nv.add_phone_cars(sys.stdin.buffer.read(), sys.argv[2:])[0])"
OLD_TRIAL = "import sys, json; sys.path.insert(0, sys.argv[1]); import neon_vehicles as nv; print(json.dumps({i: nv.trial(m) for i, m in nv.catalog_data()['offer'].items()}))"
OLD_OWNED = "import sys, json; sys.path.insert(0, sys.argv[1]); import neon_vehicles as nv; print(json.dumps([nv.owned_versions(open(f, 'rb').read()) for f in json.loads(sys.stdin.read())]))"


# The V checks pin exact counts over the owner's saves (20 Aleutians, 12 plain cars, 7 police Montagnes ...). They were taken
# over the folder as it was on 2026-12-11 at 10:50 local time (09:50 UTC). The folder grows whenever he downloads saves: a
# save that arrived at 10:55 that day held one more service Aleutian and Buffalo STX, and V 4 failed on unchanged code (21
# and 20 for 20 and 19; without that file 150/150). So a save file written after that time is not part of these counts;
# the counts themselves stay exact.
DOCS_COUNTED = 1796982600.0


def doc_saves():
    """The owner's saves on this PC (Documents\\GTA VI Saves) as they were when the counts were taken (DOCS_COUNTED), each
    file once (the same bytes in two folders count once)."""
    import hashlib
    out, seen = [], set()
    for f in sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('SARC*')):
        try:
            if f.stat().st_mtime >= DOCS_COUNTED:
                continue
            h = hashlib.sha1(f.read_bytes()).digest()
        except OSError:
            continue
        if h not in seen:
            seen.add(h)
            out.append(f)
    return out


def case_review2():
    print('-- V review 2', flush=True)
    import shutil, tempfile
    cat = nv.catalog_data()
    off, rims, liv = cat['offer'], nv.rims_data()['rims'], nv.rims_data()['liveries']
    docs = doc_saves()
    check(len(docs) >= 300, 'V the owner\'s saves are on this PC (%d)' % len(docs))
    tmp = Path(tempfile.mkdtemp(prefix='car_parts_'))
    try:
        eng = old_engine(tmp)
        # 1: a look without a wheel is refused as a new car and as a tune; the Stockade's gets the wheel a game Stockade has
        b = save(8)
        st = state(b)
        bare = lambda m: nv.look_hex([p for p in m['build']['parts'] if p not in rims and p != nv.OMITTED_PART])
        for i in ('jugular', 'nimbe', 'tempesta_pv3'):
            m = nv.pick_entry(i)
            check(detail(nv.add_phone_cars, b, ['%s|x=%s' % (i, bare(m))]) == ('no_wheels', 'Car: ' + nv._name(m)), 'V 1: %s: a look with no wheel is refused' % i)
        c = next(c for c in nv.my_cars(st) if c.get('k') and c['id'] in off and not off[c['id']]['build'].get('air') and c['id'] not in nv.NO_RIM_MODELS)
        ps = [p for p in nv._parts_of(st['by_key'][int(c['k'], 16)]['blob']) if p not in rims]
        got = detail(nv.tune_cars, b, ['%s|x=%s' % (c['k'], nv.look_hex(ps))])
        check(got[0] == 'no_wheels' and got[1].startswith('Car: ' + c['name']), 'V 1: a tune to a look with no wheel is refused (%s)' % c['name'], got)
        sk, done = off['stockade'], None
        for f in docs:
            fb = f.read_bytes()
            fs = state(fb)
            k = next((r['key'] for r in fs.get('recs') or () if r['model'] == sk['hash'] and r['key'] in set(fs['row_keys'])
                      and nv._wheel(nv._parts_of(r['blob']) or ()) is None and nv.car_look(fb, '%08x' % r['key'])), None)
            if k is not None:
                lk = nv.car_look(fb, '%08x' % k)
                o, log = nv.add_phone_cars(b, ['stockade|x=' + lk['parts']])
                keys = {r['key'] for r in st['recs']}
                done = [r for r in state(o)['recs'] if r['key'] not in keys]
                break
        check(done and len(done) == 1 and 0xa002985e in nv._parts_of(done[0]['blob']) and nv._wheel(nv._parts_of(done[0]['blob'])) == 'rim_uni_10_suv_012',
              'V 1: a game Stockade with no wheel (Party Hard): its look goes in with the rim a game Stockade has')
        # review 3: an aero cover is no wheel. A look whose only rim word is a cover is refused like one with none, and the
        # Stockade's gets its wheel
        cover = next(h for h, x in rims.items() if x['m'] == 'rim_aerocover_motorbike_f_001')
        cov = lambda ps: nv.look_hex([p for p in ps if p not in rims and p != nv.OMITTED_PART] + [cover])
        m = nv.pick_entry('jugular')
        check(detail(nv.add_phone_cars, b, ['jugular|x=' + cov(m['build']['parts'])]) == ('no_wheels', 'Car: ' + nv._name(m)),
              'V 1: a look with an aero cover and no wheel is refused as a new car')
        got = detail(nv.tune_cars, b, ['%s|x=%s' % (c['k'], cov(nv._parts_of(st['by_key'][int(c['k'], 16)]['blob'])))])
        check(got[0] == 'no_wheels' and got[1].startswith('Car: ' + c['name']), 'V 1: and as a tune (%s)' % c['name'], got)
        o, _ = nv.add_phone_cars(b, ['stockade|x=' + cov(sk['build']['parts'])])
        keys = {r['key'] for r in st['recs']}
        put = [nv._parts_of(r['blob']) for r in state(o)['recs'] if r['key'] not in keys]
        check(len(put) == 1 and cover in put[0] and nv._wheel(put[0]) == 'rim_uni_10_suv_012' and nv._with_rim('stockade', [cover]) == [cover, 0xa002985e],
              'V 1: a Stockade look with only an aero cover gets the Stockade\'s wheel beside it')
        # 2: no car loses its Trial label without proof
        check(not [i for i, m in off.items() if nv.trial(m) and nv.proof(m) == 'ok'], 'V 2: no listed car with a trial flag counts as proven')
        check(nv.proof(off['transgressor_u_axanthic_transgressor']) == 'trial' and nv.proof(off['mambagt_so_9703cc21']) == 'trial',
              'V 2: the Axanthic Transgressor and the Endurance Mamba GT (their lists match the game\'s own car 0.18 and 0.22) are Trials')
        was = json.loads(old_run(eng, OLD_TRIAL))
        both = [i for i in was if i in off]
        lost = [i for i in both if was[i] and nv.proof(off[i]) == 'ok' and not nv.trial(off[i])]
        check(len(both) >= 380 and not lost and sum(1 for i in both if nv.proof(off[i]) != 'ok' or nv.trial(off[i])) >= sum(1 for i in both if was[i]),
              'V 2: every car 0.8.8 showed as a Trial is one still (%d listed by both, %d Trials then)' % (len(both), sum(1 for i in both if was[i])), lost[:5])
        # 3: a car is a police look by its parts only with the look's paint job and no preset of its own
        looks = [x for x in off.values() if x.get('look')]
        hit, saves3, reads = {}, {}, []
        for f in docs:
            fs = state(f.read_bytes())
            for r, k in enumerate(fs['row_keys']):
                rec = fs['by_key'].get(k) if k else None
                pr = nv._row_preset(fs, r) or 0
                if rec is None or nv._entry_of(rec, pr) is not None:
                    continue
                have, best, top = set(nv._parts_of(rec['blob']) or ()), None, 0.5      # the look 8270acc read it as (its rule)
                for x in looks:
                    if x['hash'] != rec['model'] or x['build']['spec'] != rec['spec']:
                        continue
                    base = off.get(x['base']) or cat['by_id'].get(x['base']) or {}
                    own = set(x['build']['parts']) - set((base.get('build') or {}).get('parts') or ()) - nv.PLATE_TEXT_WORDS
                    share = len(own & have) / len(own) if own else 0
                    if share > top and (len(own) >= nv.FEW_OWN or share == 1):
                        best, top = x, share
                if best is not None and (set(best['build']['parts']) & liv.get(best['base'], set()) - have or pr):
                    hit[(str(f), r)] = best['id']
                    saves3.setdefault(str(f), set()).add(best['id'])
                    reads.append((best['id'], (nv._version_of(rec, pr) or {}).get('id')))
        # review 3: the reads pinned. The 6 Tempestas are the plain Tempesta; the 6 Coquette D10s are no listed version at all
        # (None): the list has no plain Coquette D10 ('coquette4' is not offered), only its 2 police configurations
        check(len(hit) == 12 and sorted(set(hit.values())) == ['coquette4_pv1', 'tempesta_police']
              and sorted(reads, key=str) == sorted([('tempesta_police', 'tempesta')] * 6 + [('coquette4_pv1', None)] * 6, key=str) and 'coquette4' not in off,
              'V 3: the 12 plain cars without the police paint job: the 6 Tempestas (preset 33a36a69) read as the plain Tempesta, the 6 Coquette D10s as no listed version (the list has no plain one)',
              (len(hit), sorted(reads, key=str)))
        adds = [(f, i) for f, ids in saves3.items() for i in sorted(ids)]
        check(len(adds) == 12 and all(code(edit, Path(f).read_bytes(), [i]) is None for f, i in adds), 'V 3: and on those 6 saves the police car goes in')
        # 4: a car of one of its model's service specs is that model: owned, in the Car Studio, not added twice
        svc, files4 = {}, []
        for f in docs:
            fs = state(f.read_bytes())
            for r, k in enumerate(fs['row_keys']):
                rec = fs['by_key'].get(k) if k else None
                p = nv._plain_of(rec['model']) if rec is not None else None
                if p is not None and rec['spec'] != p['build']['spec'] and rec['spec'] in nv._specs_of(p):
                    svc.setdefault(p['id'], []).append((str(f), '%08x' % k))
                    if str(f) not in files4:
                        files4.append(str(f))
        check({i: len(v) for i, v in svc.items()} == {'aleutian': 20, 'buffalo6': 19}, 'V 4: the saves hold 20 Aleutians and 19 Buffalo STX of a service spec', {i: len(v) for i, v in svc.items()})
        bad4 = []
        for f in files4[:4]:
            fb = Path(f).read_bytes()
            fs = state(fb)
            items = {x['id']: x for x in nv.catalog(fb)['items']}
            for i, lst in svc.items():
                for ff, k in lst:
                    if ff != f:
                        continue
                    v = nv._versions(fs).get(fs['row_keys'].index(int(k, 16)))
                    if not v or not items[v]['owned'] or k not in [o['k'] for o in items[v]['own']] or code(edit, fb, [v]) != 'phone_duplicate':
                        bad4.append((f[-40:], i, k, v))
        check(len(files4) >= 4 and not bad4, 'V 4: each is owned, listed in the Car Studio, and not added a second time (%d saves)' % min(4, len(files4)), bad4[:3])
        ov_old = json.loads(old_run(eng, OLD_OWNED, json.dumps(files4).encode()))
        check(all('buffalo6_police' in nv.owned_versions(Path(f).read_bytes()) for f, o in zip(files4, ov_old) if 'buffalo6_police' in o)
              and sum('buffalo6_police' in o for o in ov_old) >= 2, 'V 4: owned_versions has buffalo6_police where 0.8.8 had it')
        # 5: a Boxville or a Cherry Popper Boxville 0.8.8 added (no wheel): named by its preset, its plate can change (a
        # Trial). Review 3: no wheel goes on it. A rim added alone, as the last part, is the shape the owner's 0.6.1 test car
        # had in the game without tyres (save_doctor.py), and no data ties a rim to the Boxville: Replace swaps it instead
        b1 = old_run(eng, OLD_ADD, save(8), 'boxville')
        b2 = old_run(eng, OLD_ADD, b1, 'boxville_u_cherry_popper_boxville')
        st2 = state(b2)
        box = {c['id']: c for c in nv.my_cars(st2) if c['id'] and c['id'].startswith('boxville')}
        check({i: c['name'] for i, c in box.items()} == {'boxville': 'Boxville', 'boxville_u_cherry_popper_boxville': 'Cherry Popper Boxville'}
              and all(c['k'] for c in box.values()), 'V 5: a Boxville and a Cherry Popper 0.8.8 added keep their names', {i: c['name'] for i, c in box.items()})
        items = {x['id']: x for x in nv.catalog(b2)['items']}
        check(all(items.get(i, {}).get('owned') and items[i].get('studio') and items[i].get('proof') == 'trial'
                  and {c['k'] for c in box.values()} <= {o['k'] for o in items[i]['own']}
                  and not any('rimAdd' in o or o.get('rim') for o in items[i]['own']) for i in box) and not nv.pick_entry('boxville'),
              'V 5: both are in the Car Studio as a Trial (proof trial), with no wheel to change; neither can be added as a new car',
              {i: (items.get(i, {}).get('proof'), [sorted(o) for o in items.get(i, {}).get('own', [])][:1]) for i in box})
        k = box['boxville']['k']
        # 1.2.6 (Save Garage's PLATE_EDIT): a car on the phone list, not in a garage spot, gets no typed plate: the game puts
        # its own back (a user's plate went back to BOB  RU). Up to 1.2.5 this was a Trial and the plate was written here.
        where = nv._where(st2['invs'][0], st2)[next(r for r in range(st2['rows']) if st2['row_keys'][r] == int(k, 16))][0]
        got = detail(nv.tune_cars, b2, ['%s|p=FIX 123' % k])
        check(where in ('personal', 'pool') and got[0] == 'plate_not_editable' and got[1].startswith('Car: Boxville'),
              'V 5: its plate, on the phone list, is refused now (1.2.6: plates only in a garage), the car named', (where, got))
        rim = next('%08x' % h for h, x in rims.items() if x['m'] == 'rim_uni_10_suv_012')
        for i, c in box.items():
            got = detail(nv.tune_cars, b2, ['%s|r=%s' % (c['k'], rim)])
            check(got[0] == 'no_wheels_replace' and got[1].startswith('Car: ' + c['name']),
                  'V 5: a wheel on the %s is refused with its own reason (use Replace), the car named' % c['name'], got)
            got = detail(nv.tune_cars, b2, ['%s|r=%s|p=FIX 123' % (c['k'], rim)])
            check(got[0] == 'no_wheels_replace', 'V 5: with a plate in the same tune, too (nothing written)', got)
        check(code(nv.add_phone_cars, b2, ['boxville']) == 'not_in_catalog', 'V 5: a new Boxville is still never written')
        # 6: names by preset: a merged plain car is named for the one-off only when its row holds the one-off's preset
        names = {}
        for f in docs:
            fs = state(f.read_bytes())
            for r in range(fs['rows']):
                e, nm = nv._car_name(fs, r)
                if e and e.get('plain_name'):
                    pr = nv._row_preset(fs, r) or 0
                    names.setdefault((e['id'], bool(pr and nv._preset_is(e, pr))), set()).add(nm)
        n0 = {}
        for f in docs:
            fs = state(f.read_bytes())
            for r in range(fs['rows']):
                e = nv._car_name(fs, r)[0]
                if e and e.get('plain_name') and not nv._row_preset(fs, r):
                    n0[e['id']] = n0.get(e['id'], 0) + 1
        check(names.get(('tempesta', False)) == {'Tempesta'} and names.get(('dominatorbuggy', False)) == {"'67 Dominator Buggy"}
              and names.get(('tempesta', True)) == {'Gold Rush Tempesta'} and names.get(('dominatorbuggy', True)) == {'Vapid Dominator Buggy'}
              and names.get(('dominator', True)) == {'Firebug Dominator'}
              and names == {(i, y): {off[i]['name' if y else 'plain_name']} for i, y in names}
              # 0.9.3: 12 more cars of the list have their one-off's name (test_standouts B), so 8 more models are counted here
              and n0 == {'tempesta': 17, 'dominatorbuggy': 1, 'caracara4x4': 23, 'cheetah2': 1, 'elegy': 11, 'growler': 4, 'manana': 2, 'rumpo': 2, 'sfb1000': 1, 'toros': 13},
              'V 6: 17 Tempestas, 1 Dominator Buggy and 57 cars of 8 more models with preset 0 keep the plain name (any preset but the one-off\'s too); with the one-off\'s preset, the one-off\'s', (names, n0))
        # review 3 (B4): one car, one name. A merged card is named for the one-off only when a car of the save has that name in
        # My cars; with only the plain car (testdata vehicles save07 and save08: a Dominator Buggy the game has not built yet)
        # the card has the plain name too. Over 329 different saves (testdata and Documents\GTA VI Saves): 235 cards named for a
        # one-off no car of the save has at 233eb10 (217 Dominator Buggy, 18 Tempesta), 0 now
        cards = []
        for f in [HERE / 'testdata' / d / ('save%02d.dat' % k) for d, n in (('vehicles', 10), ('learn', 8)) for k in range(1, n + 1)]:
            cf = nv.catalog(f.read_bytes())
            for it in cf['items']:
                if off.get(it['id'], {}).get('plain_name') and it['owned']:
                    cards.append((f.parent.name + '/' + f.name, it['id'], it['name'], sorted({c['name'] for c in cf['mine'] if c['id'] == it['id']})))
        wrong = [x for x in cards if x[2] != off[x[1]]['plain_name'] and x[2] not in x[3]]
        plain = [x for x in cards if x[2] == off[x[1]]['plain_name']]
        check(not wrong and ('vehicles/save07.dat', 'dominatorbuggy', "'67 Dominator Buggy", ["'67 Dominator Buggy"]) in cards and len(plain) < len(cards),
              'V 6: a card is named for the one-off only when a car of the save has that name (%d owned cards in the testdata saves, %d with the plain name)'
              % (len(cards), len(plain)), wrong[:3])
        # 7: the police Montagne's plate: its plain model's design and frame (a Trial), not 'no_plate_parts'. Review 3: the
        # page is told (plateWhy 'plate_unproven' with plateTrial) for a car the user owns too, in my_cars and own_copies. Of the
        # 3564 rows my_cars gives over the 321 different saves in Documents\GTA VI Saves, those 7 are the only ones that differ
        # from 233eb10 (id, name, plate, plateWhy, plateTrial compared)
        mont, parked = [], None
        for f in docs:
            fs = state(f.read_bytes())
            for c in nv.my_cars(fs):
                if c['id'] == 'montagne_police':
                    mont.append((c['plateWhy'], c['plateTrial']))
                    if parked is None and c['plateWhy'] == 'plate_unproven' and c.get('k'):
                        parked = fs, c
        mp = cat['by_id']['montagne_police']
        check(nv.plate_parts(dict(mp, id='montagne_police'), [])[1:] == (True, 'plate_unproven') and len(mont) >= 7
              and not [w for w, _ in mont if w in (None, 'no_plate_parts')] and mont.count(('plate_unproven', True)) == 7,
              'V 7: the 7 police Montagnes whose plate 0.8.8 could change can again, and the page is told it is a Trial (plate_unproven)', mont)
        if parked:          # (the police Montagne is a model of its own, withheld from the list: its own entry)
            fs, c = parked
            own = [o for o in nv.own_copies(fs, mp) if o['k'] == c['k']]
            check(len(own) == 1 and own[0]['plateWhy'] == 'plate_unproven' and own[0]['plateTrial'] is True,
                  'V 7: the Car Studio\'s copy of that car carries the mark too (own_copies)', own)
        else:
            check(False, 'V 7: a police Montagne with plate_unproven in the saves')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


OLD_PARTS = '3ccff27'    # 0.9.3: the last car_parts.json without the parts of Save Garage 1.57.0
# the slots of 1.57.0 a part was missing in or that were not there at all: our slot key, and its id in the game
NEW_SLOTS = {'Canards': 'bumper_f_canards', 'Hood Pins': 'bonnet_catches', 'Induction': 'induction', 'sidesteps': 'sidesteps', 'steering': 'steering',
             'interior_rollcage': 'interior_rollcage', 'interior_shifter_head': 'interior_shifter_head', 'plaques': 'plaques',
             'tyres_sidewall_sticker': 'tyres_sidewall_sticker'}
TURBO = 0x03b0dbd7, 0xd543d54b                             # its word and its shop item (neon_upgrades.py)


def slot_cases(b, slots, need):
    """(slot, table row, car key, the part on the car or None, a part to put in, kind) of the cars of b that can be changed
    and have the slot in their list, while need[(slot, kind)] is above 0. Kind: 'row' (the part on the car has its row),
    'word' (no row), 'empty' (no part)."""
    import car_parts
    st, rd = state(b), nv.rims_data()
    cp = car_parts.load(str(HERE))
    rows = set(st['row_keys'])
    for r in range(st['rows']):
        rec = st['by_key'].get(st['row_keys'][r]) if st['row_keys'][r] else None
        mid = nv._model_id(rec['model']) if rec is not None else None
        if not mid or not nv._tunable(rec, rows) or st['row_keys'].count(rec['key']) != 1 or nv._rows_under(st, r)[1] is None:
            continue
        mine, parts = rd['mods'].get(mid, {}), nv._parts_of(rec['blob'])
        for s in [s for s in slots if s in mine]:
            on = [p for p in parts if p in car_parts.members(cp, mine, s)]
            sh = car_parts.slot_hash({'elegy_widebody': 'elegy'}.get(mid, mid), cp['slots'][s]['suffix'])
            row = [x for x in under(st, r) if x[1] == sh]
            kind = 'row' if on and row else 'word' if on else 'empty'
            new = [h for h in sorted(mine[s]) if h not in parts and car_parts.item_of(cp, h)]
            if len(on) > 1 or not on and row or not new or not need.get((s, kind)):
                continue
            need[(s, kind)] -= 1
            yield s, r, rec['key'], on[0] if on else None, new[need[(s, kind)] % len(new)], kind


def slot_tune(b, case):
    """One case of slot_cases written and read back: '' or what is wrong."""
    import car_parts
    s, r, k, was, new, kind = case
    cp, st = car_parts.load(str(HERE)), state(b)
    mid = nv._model_id(st['by_key'][k]['model'])
    out, _ = nv.tune_cars(b, ['%08x|m=%08x' % (k, new)])
    s2 = state(out)
    p1, p2 = nv._parts_of(st['by_key'][k]['blob']), nv._parts_of(s2['by_key'][k]['blob'])
    if p2 != ([new if p == was else p for p in p1] if was else p1 + [new]):
        return 'words'
    if [p for p in p2 if p in car_parts.members(cp, nv.rims_data()['mods'][mid], s)] != [new]:
        return 'two words'
    if [x['blob'] for x in st['recs'] if x['key'] != k] != [x['blob'] for x in s2['recs'] if x['key'] != k]:
        return 'another car'
    a, z = under(st, r), under(s2, r)
    gone, come = [x for x in a if x not in z], [x for x in z if x not in a]
    if kind != 'row':
        if gone or come or rows_of(st) != rows_of(s2):
            return 'a row made up'
    else:
        sh = car_parts.slot_hash({'elegy_widebody': 'elegy'}.get(mid, mid), cp['slots'][s]['suffix'])
        if len(gone) != 1 or len(come) != 1 or gone[0][0] != car_parts.item_of(cp, was) or come[0][:4] != (car_parts.item_of(cp, new), sh, 1, False) or come[0][4] == gone[0][4]:
            return 'row %s %s' % (gone, come)
        if [x for x in rows_of(st) if x[0] != gone[0][4]] != [x for x in rows_of(s2) if x[0] != come[0][4]]:
            return 'another row'
    m = nv.catalog_data()['by_id'].get(mid)
    own = next((x for x in nv.own_copies(s2, m) if x['k'] == '%08x' % k), None) if m else None
    return '' if own is None or own['mods'].get(s) == '%08x' % new else 'the Car Studio reads %s' % own['mods'].get(s)


def case_added():
    print('-- X the parts of Save Garage 1.57.0', flush=True)
    import subprocess
    import car_parts
    new = json.loads((HERE / 'neon' / 'car_parts.json').read_text('utf-8'))
    old = json.loads(subprocess.run(['git', '-C', str(HERE.parent), 'show', OLD_PARTS + ':engine/neon/car_parts.json'], capture_output=True, check=True, timeout=60).stdout)
    hx = lambda t: [int(t[k:k + 8], 16) for k in range(0, len(t), 8)]

    def opts(d, mid, s):
        own, *refs = d['models'].get(mid, {}).get(s, '').split('|')
        return hx(own) + [w for r in refs for w in hx(d['lists'][r])]
    # 1: adds only
    gone = [(m, s) for m, x in old['models'].items() for s in x if set(opts(old, m, s)) - set(opts(new, m, s))]
    check(len(old['models']) > 290 and not gone, 'X 1: old minus new is empty: every part every car had is still in its list (%d lists)' % sum(map(len, old['models'].values())), gone[:5])
    lost = [(t, k) for t in ('slots', 'lists', 'names', 'paint_names', 'extra') for k, v in old[t].items() if new[t].get(k) != v and (t, k) != ('slots', 'Canards')]
    lost += [('members', k) for k, v in old['members'].items() if not new['members'].get(k, '').startswith(v)]
    lost += [('plates', k) for k, v in old['plates'].items() if new['plates'].get(k) != v]
    check(not lost and new['items'].startswith(old['items']) and new['slots']['Canards'] == dict(old['slots']['Canards'], suffix='bumper_f_canards')
          and old['slots']['Canards']['suffix'] is None, 'X 1: every slot, name, shop item, member and plate part too; only the empty slot id of the canards was filled in', lost[:5])
    A = new['_meta']['added']
    check({k: v for k, v in new['_meta'].items() if k != 'added'} == old['_meta'] and A['source']['name'] == 'Save Garage' and A['source']['version'] == '1.57.0'
          and 'GPL-3.0' in A['source']['licence'] and A['source']['by'] == 'NotHGM', 'X 1: _meta says what came from which version')
    # 2: the numbers
    per = {}
    for m, x in new['models'].items():
        for s in x:
            d = set(opts(new, m, s)) - set(opts(old, m, s))
            if d:
                n = per.setdefault(s, [0, 0, set()])
                n[0], n[1], n[2] = n[0] + 1, n[1] + len(d), n[2] | d
    got = {s: {'models': n[0], 'options': n[1], 'different': len(n[2])} for s, n in per.items()}
    check(got == A['numbers']['parts'] and set(NEW_SLOTS) <= set(got) and got['steering'] == {'models': 80, 'options': 7120, 'different': 89}
          and got['tyres_sidewall_sticker'] == {'models': 136, 'options': 19176, 'different': 141}, 'X 2: the parts added are the ones _meta counts', got)
    # 3: no proof came in: each new part is a Trial on the page
    cp, rd = car_parts.load(str(HERE)), nv.rims_data()
    check(new['proof'] == old['proof'] and not [(m, s) for m in old['models'] for s, d in nv._studio_slots(cp['extra'][int(m, 16)]['id'] if re.fullmatch('[0-9a-f]{8}', m) else m).items()
                                                if {int(h, 16) for h in d['ok']} - set(opts(old, m, s))], 'X 3: none of them counts as proven')
    # 4: names
    same = [(m, s) for m, x in rd['mods'].items() for s, o in x.items() if len({n[1] for n in o.values()}) != len(o)]
    check(not same, 'X 4: no list of parts shows one name twice', same[:5])
    cls = {m: (nv.catalog_data()['by_id'].get(m) or {}).get('class') for m in rd['mods']}
    kinds = {(cls[m] == 'Motorcycle', sum(n[1].endswith(' (bike)') for n in x['plate_front_rear'].values()), sum(n[1].endswith(' (car)') for n in x['plate_front_rear'].values()))
             for m, x in rd['mods'].items() if 'plate_front_rear' in x}
    check(kinds == {(False, 38, 0), (True, 0, 38)}, 'X 4: a plate design for the other kind of vehicle says so (38 for bikes on a car, 38 for cars on a bike)', kinds)
    check(sum(1 for r in rd['rims'].values() if r['name']) == len(new['rim_names']) == 475 and rd['by_m']['rim_race_008']['name'] == 'Sakiyama Cup Hero Rims'
          and rd['by_m']['rim_race_008']['label'] == 'Race 008' and all(r['name'] is None or r['name'].strip() for r in rd['rims'].values()), 'X 4: 475 of the 569 rims have the game\'s name')
    # 5: the writer, on the saves, in memory: cars with the part and its row, with the word alone, and with nothing in the slot
    need = {(s, k): 3 for s in NEW_SLOTS for k in ('row', 'word', 'empty')}
    done, bad = {}, []
    for f in [HERE / 'testdata' / d / ('save%02d.dat' % k) for d, n in (('vehicles', 10), ('learn', 8)) for k in range(1, n + 1)] + doc_saves():
        left = [s for s in NEW_SLOTS if need[(s, 'row')]]
        if not left and 'testdata' not in str(f):
            break
        b = f.read_bytes()
        for c in slot_cases(b, NEW_SLOTS if 'testdata' in str(f) else left, need):
            why = slot_tune(b, c)
            done.setdefault(c[0], []).append(c[5])
            if why:
                bad.append((f.name, c[0], '%08x' % c[2], why))
    n = {s: [done.get(s, []).count(k) for k in ('row', 'word', 'empty')] for s in NEW_SLOTS}
    check(not bad and all(x[0] >= 2 and sum(x) >= 5 for s, x in n.items() if s != 'interior_rollcage') and n['interior_rollcage'][2] >= 2,
          'X 5: a part of each slot goes in on cars of the saves: the old word goes, the row under the car names the new part (no row: none made up), nothing else changes, and it reads back ([row, word alone, empty]: %s)'
          % ', '.join('%s %s' % (s, x) for s, x in n.items()), (bad[:4], n))
    # a car has one roll cage to pick (one model has two), so none takes the place of another: with a look that has none, the
    # row of a bought one goes out with its word
    b = save(1)
    st = state(b)
    r, rec, cage = next((r, rec, p) for r in range(st['rows']) for rec in [st['by_key'].get(st['row_keys'][r])] if rec is not None and nv._tunable(rec, set(st['row_keys']))
                        for p in nv._parts_of(rec['blob']) if p in cp['members']['interior_rollcage'] and cp['items'][p] in {x[0] for x in under(st, r)})
    s2 = state(nv.tune_cars(b, ['%08x|x=%s' % (rec['key'], ''.join('%08x' % p for p in nv._parts_of(rec['blob']) if p != cage))])[0])
    check(cage not in nv._parts_of(s2['by_key'][rec['key']]['blob']) and [x for x in under(st, r) if x[0] != cp['items'][cage]] == under(s2, r)
          and len(under(s2, r)) == len(under(st, r)) - 1 and max(len(x.get('interior_rollcage', ())) for x in rd['mods'].values()) == 2,
          'X 5: a bought roll cage goes out with its row')
    # several at once: the car of the saves with the most of these slots
    b = save(1)
    st = state(b)
    top = max((c for c in nv.my_cars(st) if c.get('k') and c['id'] and nv._tunable(st['by_key'][int(c['k'], 16)], set(st['row_keys']))),
              key=lambda c: sum(s in NEW_SLOTS for s in rd['mods'].get(c['id'].split('_u_')[0], {})))
    mine = rd['mods'][top['id'].split('_u_')[0]]
    have = nv._parts_of(st['by_key'][int(top['k'], 16)]['blob'])
    put = {s: next(h for h in sorted(mine[s]) if h not in have) for s in NEW_SLOTS if any(h not in have for h in mine.get(s, ()))}
    out, log = nv.tune_cars(b, ['%s|m=%s' % (top['k'], ','.join('%08x' % h for h in put.values()))])
    own = [x for i in nv.catalog(out)['items'] for x in i.get('own') or () if x['k'] == top['k']]
    check(len(put) >= 5 and own and all(own[0]['mods'].get(s) == '%08x' % h for s, h in put.items()), 'X 5: %d of them in one change on one car (%s)' % (len(put), top['name']), (put, own))
    # 6: the turbo is a part of the induction slot: a blower takes its place, word and row, and the turbo comes back the same way
    hit = None
    for f in doc_saves():
        b = f.read_bytes()
        st = state(b)
        for r in range(st['rows']):
            rec = st['by_key'].get(st['row_keys'][r]) if st['row_keys'][r] else None
            mid = nv._model_id(rec['model']) if rec is not None else None
            if TURBO[0] in rd['mods'].get(mid, {}).get('Induction', ()) and nv._tunable(rec, set(st['row_keys'])) and TURBO[0] in nv._parts_of(rec['blob']) \
                    and [x for x in under(st, r) if x[0] == TURBO[1]]:
                hit = b, st, r, '%08x' % rec['key'], mid
                break
        if hit:
            break
    check(hit is not None, 'X 6: a car with a bought turbo and other parts for its slot is in the saves')
    if hit:
        b, st, r, k, mid = hit
        blower = next(h for h in sorted(rd['mods'][mid]['Induction']) if h != TURBO[0])
        o1 = nv.tune_cars(b, ['%s|m=%08x' % (k, blower)])[0]
        o2 = nv.tune_cars(o1, ['%s|m=%08x' % (k, TURBO[0])])[0]
        s1, s2 = state(o1), state(o2)
        sh = car_parts.slot_hash(mid, 'induction')
        at = lambda s: [x[0] for x in under(s, r) if x[1] == sh]
        check(at(st) == at(s2) == [TURBO[1]] and at(s1) == [cp['items'][blower]] and TURBO[0] not in nv._parts_of(s1['by_key'][int(k, 16)]['blob'])
              and nv._parts_of(s2['by_key'][int(k, 16)]['blob']) == nv._parts_of(st['by_key'][int(k, 16)]['blob']), 'X 6: %s: turbo out, %s in, and back' % (mid, rd['mods'][mid]['Induction'][blower][1]))
    # a blower put on a car with nothing in that slot has no row: the Upgrades card does not put the turbo beside it
    import neon_upgrades
    free = None
    for f in doc_saves():
        b = f.read_bytes()
        free = next(((b, c['key'], h) for c in neon_upgrades.read(b)['cars'] if 'turbo' in c['canAdd'] for rec in [state(b)['by_key'][int(c['key'], 16)]]
                     for h in sorted(rd['mods'].get(nv._model_id(rec['model']), {}).get('Induction', ())) if h != TURBO[0]), None)
        if free:
            break
    check(free is not None, 'X 6: a garage car with an empty induction slot is in the saves')
    if free:
        b, k, blower = free
        o1 = nv.tune_cars(b, ['%s|m=%08x' % (k, blower)])[0]
        one = lambda x: next(c for c in neon_upgrades.read(x)['cars'] if c['key'] == k)
        check('turbo' in one(o1)['blocked'] and one(o1)['canAdd'] == [u for u in one(b)['canAdd'] if u != 'turbo'] and code(neon_upgrades.apply, o1, {k: ['turbo']}) == 'slot_in_use',
              'X 6: with a blower on it, no turbo is put in the same slot', one(o1))
    # review: a Car Studio part and "Upgrade all parked cars" in one Prepare, for each of the three upgrades. With the upgrade of
    # the same slot: refused, and it says which car. Without it (what the page sends): the part and all the others are written
    def together(b, tune, picks):
        row = {i['kind']: {f: i[f] for f in ('src', 'inv', 'idx', 'value')} for i in money.scan(b, POL)['items'] if i['kind'] in ('phonecars', 'upgrades')}
        return money.patch(b, [dict(row['phonecars'], newValue=row['phonecars']['value'], pick=[], tune=[tune]),
                               dict(row['upgrades'], newValue=row['upgrades']['value'] + sum(map(len, picks.values())), picks=picks)], POL)[0]
    for u, s in (('turbo', 'Induction'), ('transmission', 'transmission'), ('nitrous', 'boost')):
        hit = None
        for f in [HERE / 'testdata' / d / ('save%02d.dat' % n) for d, m in (('learn', 8), ('vehicles', 10)) for n in range(1, m + 1)] + doc_saves():
            b = f.read_bytes()
            cars, by_key = neon_upgrades.read(b)['cars'], state(b)['by_key']
            hit = next(((b, cars, c, h) for c in cars if u in c['canAdd'] and sum(map(len, (x['canAdd'] for x in cars))) > 1
                        for h in sorted(rd['mods'].get(nv._model_id(by_key[int(c['key'], 16)]['model']), {}).get(s, ())) if h != neon_upgrades.UPGRADES[u][2]), None)
            if hit:
                break
        check(hit is not None, 'X 6: a garage car that can take %s and another part of its slot is in the saves' % u)
        if hit:
            b, cars, c, h = hit
            tune, picks = '%s|m=%08x' % (c['key'], h), {x['key']: list(x['canAdd']) for x in cars if x['canAdd']}
            got = detail(together, b, tune, picks)
            check(got == ('upgrades_slot_in_use', 'Car: ' + c['name'] + (' (%s)' % c['plate'] if c['plate'] else '')),
                  'X 6: %s beside "%s" on one car in one Prepare: refused, and the car is named' % (u, cp['names'].get(h)), got)
            picks[c['key']].remove(u)
            out = together(b, tune, {k: x for k, x in picks.items() if x})
            after, recs = {x['key']: x for x in neon_upgrades.read(out)['cars']}, state(out)['by_key']
            check(all(sum(p in cp['members'][s2] for p in nv._parts_of(recs[int(k, 16)]['blob'])) < 2 for k in after for s2 in ('Induction', 'transmission', 'boost'))
                  and h in nv._parts_of(recs[int(c['key'], 16)]['blob']) and u in after[c['key']]['blocked'] and all(set(x) <= set(after[k]['installed']) for k, x in picks.items()),
                  'X 6: without it the part and the other %d upgrades are written, and no slot has two parts' % sum(map(len, picks.values())), after[c['key']])
    # 7: a plate design no shop sells has no row: the old design's row goes
    unsold = next(w for w in opts(new, 'elegy', 'plate_front_rear') if w not in cp['items'])
    b = save(1)
    st = state(b)
    r, k, design = next((r, rec['key'], x) for r in range(st['rows']) for rec in [st['by_key'].get(st['row_keys'][r])] if rec is not None and nv._tunable(rec, set(st['row_keys']))
                        for mid in [nv._model_id(rec['model'])] if unsold in rd['mods'].get(mid, {}).get('plate_front_rear', ())
                        for x in under(st, r) if x[1] == car_parts.slot_hash(mid, 'plate_front_rear'))
    s2 = state(nv.tune_cars(b, ['%08x|m=%08x' % (k, unsold)])[0])
    check(unsold in nv._parts_of(s2['by_key'][k]['blob']) and [x for x in under(st, r) if x != design] == under(s2, r), 'X 7: a plate design no shop sells: the word goes in, the row of the old one goes out')
    # 8: a new car takes a part of each slot; a part that is not on the model's list is refused, on a new car and an owned one
    off, b, miss, wrong = nv.catalog_data()['offer'], save(8), [], []
    owned = set(nv.owned_versions(b))
    for s in NEW_SLOTS:
        i = next(i for i, m in off.items() if i in rd['mods'] and s in rd['mods'][i] and not m['build'].get('air') and i not in owned and nv.trial(m) is not True and nv.pick_entry(i) and not nv.pick_entry(i).get('refused'))
        h = next(h for h in sorted(rd['mods'][i][s]) if h not in off[i]['build']['parts'])
        e = nv.pick_entry('%s|m=%08x' % (i, h))
        ps = nv._parts_of(state(nv.add_phone_cars(b, ['%s|m=%08x' % (i, h)])[0])['recs'][-1]['blob'])
        if e is None or [p for p in ps if p in car_parts.members(cp, rd['mods'][i], s)] != [h]:
            miss.append((s, i, '%08x' % h))
        j = next((j for j in off if j in rd['mods'] and not any(h in o for o in rd['mods'][j].values())), None)
        if nv.pick_entry('%s|m=%08x' % (j, h)) is not None or code(nv.add_phone_cars, b, ['%s|m=%08x' % (j, h)]) != 'not_in_catalog':
            wrong.append((s, j, '%08x' % h))
    check(not miss, 'X 8: a new car comes with a part of each of the %d slots' % len(NEW_SLOTS), miss)
    foreign = next(h for h in rd['mods']['caracara4x4']['sidesteps'])
    c = next(c for c in nv.my_cars(st) if c.get('k') and nv._tunable(st['by_key'][int(c['k'], 16)], set(st['row_keys']))
             and foreign not in {h for o in rd['mods'].get(nv._model_id(st['by_key'][int(c['k'], 16)]['model']), {}).values() for h in o})
    check(not wrong and code(nv.tune_cars, save(1), ['%s|m=%08x' % (c['k'], foreign)]) == 'not_in_catalog', 'X 8: a part the model\'s list does not have is refused, on a new car and an owned one', wrong)
    # 9: the parts of codes made on Save Garage's own page (1.57.0, 2026-12-11) are on our list of that car. One stitching is on
    # no list of that car, not even in Save Garage: the game has no name for it; it is known as a stitching
    codes = {'chavosxs': '4ef1b5ba 9bee0758 1d45008e dcdc7a31 71562087 f4948a10 26ad23a1 b46620d1 67a6bea5 704c82bc 26c0ab0b 3e0aa3be', 'tulip': '62c7f00a',
             'impaler6': '13495d44 5a687841 81c0c69b 20d4dd0a 0200b1f1'}
    out = [(m, w) for m, t in codes.items() for w in t.split() if not any(int(w, 16) in o for o in list(rd['mods'][m].values()) + [rd['rims'], rd['liveries'].get(m, ())])]
    check(not out and nv._slot_of('chavosxs', 0x7eefcfb1)[0] == 'respray_int_stitching', 'X 9: every part of three real codes of Save Garage 1.57.0 is on our list of that car', out)
    # 10: "City Government" and "County Government" are the plate design of police cars (known since 1.57.0's list): a typed
    # plate puts no second design beside it (0.9.3 would, on 44 cars of 331 saves: the police Buffalo and the police Montagne).
    # What is said of the car stays: the police Montagne's is a Trial (V 7)
    more, plate = cp['plates']['more'], cp['members']['plate_front_rear']
    check(len(more) == A['numbers']['designs'] == 65 and more < plate == cp['plates']['design'] and not more & set(hx(old['plates']['design'])), 'X 10: the plate designs 1.57.0 names are kept apart from the ones we had')
    hits, wrong = {}, []
    for f in doc_saves():
        if hits.get('buffalo6') and 'montagne_police' in hits:
            break
        b = f.read_bytes()
        st = state(b)
        for r in range(st['rows']):
            rec = st['by_key'].get(st['row_keys'][r]) if st['row_keys'][r] else None
            ps = nv._parts_of(rec['blob']) if rec is not None else None
            if ps is None or not more & set(ps) or (plate - more | cp['plates']['frame']) & set(ps):
                continue
            e = nv._plate_entry(rec)
            if nv.plate_parts(e, ps) != (ps,) + nv.plate_parts(e, [p for p in ps if p not in more])[1:]:
                wrong.append((f.name, r, e['id']))
            hits.setdefault(e['id'], None)
            if nv.plate_why(st, r) is None and hits[e['id']] is None and nv._model_id(rec['model']):
                s2 = state(nv.tune_cars(b, ['%08x|p=QQQ 123' % rec['key']])[0])
                new_rec = s2['by_key'][rec['key']]
                hits[e['id']] = nv._parts_of(new_rec['blob']) == ps and under(st, r) == under(s2, r), nv._plate_raw(new_rec['blob'])
    check(not wrong and {'buffalo6', 'montagne_police'} <= set(hits) and hits['buffalo6'] == (True, nv.plate_bytes('QQQ 123')),
          'X 10: a plate typed on a police Buffalo: the text goes in, its one design stays, no part is added; the police Montagne gets no second design either', (wrong[:4], hits))
    # 11: the table of tools\car_parts_add157.py (SEEN), 58 cars and slots Save Garage 1.57.0 does not list: each one is in the owner's
    # saves, a part of the slot in a car's record and the row of that part under the car in this model's own slot. 88093e1b is the
    # widebody Elegy (its slots are the Elegy's); it is built with its shifter: the word, no row
    import ast
    tree = ast.parse((HERE.parent / 'tools' / 'car_parts_add157.py').read_text('utf-8'))
    seen = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == 'SEEN')
    key = {v['suffix']: k for k, v in cp['slots'].items()}
    pairs, word, row, other = {(m, s) for s, ms in seen.items() for m in ms.split()}, set(), set(), []
    for f in doc_saves():
        st = state(f.read_bytes())
        for r, k in enumerate(st['row_keys']):
            rec = st['by_key'].get(k) if k else None
            mid = nv._model_id(rec['model']) if rec is not None else None
            m, base = ('88093e1b', 'elegy') if mid == 'elegy_widebody' else (mid, mid)
            for s in [s for s in seen if (m, s) in pairs]:
                ws = [p for p in nv._parts_of(rec['blob']) or () if p in cp['members'][key[s]]]
                got = [x[0] for x in under(st, r) if x[1] == car_parts.slot_hash(base, s)] if ws else []
                word |= {(m, s)} if ws else set()
                row |= {(m, s)} if got else set()
                other += [(f.name, r, m, s)] if got and got != [cp['items'].get(p) for p in ws] else []
    check(len(pairs) == 58 and not other and pairs == word and pairs - row <= {('88093e1b', 'interior_shifter_head')} and all(opts(new, m, key[s]) for m, s in pairs),
          'X 11: each of the 58 cars and slots Save Garage does not list is in the saves: the word and the row of one part', (sorted(pairs - word), sorted(pairs - row), other[:3]))
    # 12: the game has no name for a plate design no shop sells: the names are Save Garage's own words, and the credit says so (About:
    # ui\selftest.cjs)
    credit = (HERE.parent / 'NOTICE.md').read_text('utf-8')
    check(all(cp['names'].get(w) for w in more) and not {'%08x' % w for w in more} & set(new['game_names'])
          and all(x in credit for x in ('The plate designs no shop sells have no name in the game: their names', "are Save Garage's own words")),
          'X 12: the names of the %d plate designs added are not given as the game\'s, and NOTICE.md says whose they are' % len(more))


def unpack(d):
    """What app.js unpackCatalog does, in Python."""
    T = d.pop('studio')
    for c in d['items']:
        s = c['studio']
        if not s:
            continue
        own, now, sets = {k: v for k, v in s.items() if k not in ('set', 'now')}, s['now'], T['sets'][s['set']]
        mods = {}
        for slot, lst, ok, pics, spots in sets['mods']:
            name, label, group = T['slots'][slot]
            opts = T['opts'][lst]
            mods[name] = {'label': label, 'group': group, 'now': now.get(name), 'opts': opts, 'ok': [opts[i][0] for i in ok],
                          'pics': [opts[i][1] for i in pics], 'spots': spots}
        c['studio'] = dict(own, **{k: v for k, v in sets.items() if k != 'mods'}, mods=mods)
    return d


def case_api():
    print('-- A api', flush=True)
    import hashlib, shutil, tempfile, threading, urllib.request
    from http.server import ThreadingHTTPServer
    import app
    tmp = Path(tempfile.mkdtemp(prefix='car_parts_'))
    app.DATA = tmp / 'data'
    app.DATA.mkdir()
    app.OWNER_BUILD, app.TRIALS_ALWAYS_OPEN = True, True
    src = T / 'save09.dat'
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    mp = app.money_policy()
    slot = {'file': 'sdimg_SAVEDATASARC0001', 'inner': src.name, 'dir': str(src.parent), 'items': money.scan(src.read_bytes(), mp)['items'],
            'locked': False, 'modified': False, 'changes': [], 'policySig': app.policy_sig(mp), 'account': '00', 'subtitle': '', 'revision': '',
            'ledger': None, 'garageFree': 0}
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(tmp),
                     user={'id': 'ABCD1234', 'name': 'user'}, slots=[slot])
    srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for turn in ('first', 'from the cache'):
            rq = urllib.request.Request('http://127.0.0.1:%d/api/catalog' % srv.server_address[1],
                                        data=json.dumps({'slot': slot['file'], 'kind': 'vehicles'}).encode(), headers={'Content-Type': 'application/json'})
            packed = json.loads(op.open(rq, timeout=60).read())
            v = unpack(json.loads(json.dumps(packed)))
            X = v['items']
            check(len(X) > 400 and all({'fam', 'proof', 'pk', 'standout'} <= set(x) and x['proof'] in ('ok', 'trial', 'crash') and isinstance(x['fam'], str)
                                       and isinstance(x['standout'], bool) for x in X), 'A %s: every car has fam, proof, pk and standout' % turn)
            lz = next(x for x in X if x['id'] == 'lazer')
            check(lz.get('air') == 'plane' and lz['cls'] == 'military' and {'lazer', 'p-996', 'p996', 'plane'} <= set(lz['search'].split()),
                  'A %s: the P-996 LAZER is a plane too, found by "Lazer" and "P-996"' % turn, {k: lz.get(k) for k in ('cls', 'air', 'search')})
            apart = [(x['id'], a + b) for x in X for n in (x['name'], x['game']) for a, b in re.findall(r'(?=\b([a-z0-9]+)[- ]([a-z0-9]+))', n.lower())
                     if a[-1].isdigit() != b[0].isdigit() and a + b not in x['search'].split()]
            check(not apart and any('fcr1000' in x['search'].split() for x in X), 'A %s: a name with a dash or space between letters and digits is also found in one piece' % turn, apart[:5])
            check(all(x.get('air') == x['cls'] for x in X if x['cls'] in ('plane', 'helicopter')) and {x.get('air') for x in X} == {None, 'plane', 'helicopter'}
                  and next(x for x in X if x['id'] == 'polmav')['air'] == 'helicopter' and all(x.get('search') for x in X), 'A %s: every aircraft says so' % turn)
            so = [x for x in X if x.get('pk') == 's']
            check(len(so) == 20 and all(x['standout'] for x in so), 'A %s: the 20 standouts with their own photo say so' % turn, len(so))
            S = [x['studio'] for x in X if x['studio']]
            check(len(S) > 300 and all({'rimsOk', 'paintsOk', 'paintNames', 'plate', 'mods', 'rim', 'paints'} <= set(s) and set(s['plate']) == {'ok', 'why'} for s in S),
                  'A %s: studio.rimsOk, paintsOk, paintNames, plate' % turn)
            check(all({'label', 'group', 'ok', 'now', 'opts', 'pics', 'spots'} <= set(d) for s in S for d in s['mods'].values()), 'A %s: every slot has label, group and ok' % turn)
            check(sum(len(s.get('rimsOk', ())) for s in S) > 50 and sum(len(s.get('paintNames', ())) for s in S) > 50, 'A %s: proven rims and paint names are filled' % turn)
            size = len(json.dumps(packed, ensure_ascii=False).encode('utf-8'))
            full = {x['id']: x for x in nv.catalog(src.read_bytes())['items']}
            got = v
            check(size < 2_500_000 and 'studio' in packed and 'studio' not in got and all(x['studio'] == full[x['id']]['studio'] for x in got['items'])
                  and len(got['items']) == len(full), 'A %s: the answer is %.2f MB, and opens to exactly the full studio of every car (6)' % (turn, size / 1e6))
            node = shutil.which('node')
            if turn == 'first':
                check(node is not None, 'A node is on this PC (it runs the page\'s unpackCatalog)')
            if node and turn == 'first':
                js = (HERE.parent / 'ui' / 'app.js').read_text('utf-8')
                a = js.index('  function unpackCatalog(d) {')
                f = tmp / 'unpack.cjs'
                f.write_text(js[a:js.index('\n  }\n', a) + 4] + "\nconst fs = require('fs'); process.stdout.write(JSON.stringify(unpackCatalog(JSON.parse(fs.readFileSync(process.argv[2], 'utf8')))));\n", 'utf-8')
                (tmp / 'v.json').write_text(json.dumps(packed), 'utf-8')
                import subprocess
                out = subprocess.run([node, str(f), str(tmp / 'v.json')], capture_output=True, timeout=120)
                check(out.returncode == 0 and json.loads(out.stdout) == got, 'A the page (app.js unpackCatalog) opens it the same way', out.stderr[-300:])
            check(v.get('alias') == nv.catalog_data()['alias'] and len(v['alias']) == 4, 'A %s: the 4 old ids of merged cars' % turn)
            w = [x for x in X if x['id'] == 'elegy_widebody']
            check(len(w) == 1 and w[0]['owned'] and w[0]['own'] and w[0]['pic'] == 'elegy' and w[0]['credit'], 'A %s: the widebody Elegy with its picture' % turn,
                  w and {k: w[0][k] for k in ('owned', 'pic', 'credit')})
            check('marshall' in {x['id'] for x in X if x.get('proof') == 'crash'}, 'A %s: the crash flag' % turn)
            check(not {g['model'] for g in v['garage']} & {'infernus2', 'riot'}, 'A %s: no Garage copy nothing can build' % turn)
    finally:
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(tmp, ignore_errors=True)
    check(hashlib.sha256(src.read_bytes()).hexdigest() == before, 'A the save file is untouched')


if __name__ == '__main__':
    for fn in (case_data, case_plates, case_slots, case_tune, case_garage, case_swap, case_rims, case_owned, case_looks, case_named, case_review2, case_added, case_api):
        try:
            fn()
        except Exception as e:
            import traceback
            tb = traceback.extract_tb(e.__traceback__)[-1]
            check(False, '%s raised %s: %s (line %s of %s)' % (fn.__name__, type(e).__name__, e, tb.lineno, os.path.basename(tb.filename)))
    for f in FAILED:
        print('  FAILED:', f)
    print('test_car_parts.py: %d/%d passed' % (len(PASSED), len(PASSED) + len(FAILED)))
    sys.exit(1 if FAILED else 0)
