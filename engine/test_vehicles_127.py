# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
"""1.2.7 vehicles package: fixes and Trials ported from the Save Garage radar (Save Garage 1.57.0 -> 1.63.1 by NotHGM).
Every check runs on REAL saves of this PC (read only, copies in memory; nothing is written back) where the fault can be
seen there, and each one fails on the 1.2.6 code. Run: python -I -B -X utf8 engine/test_vehicles_127.py"""
import glob
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import money  # noqa: E402
import neon_vehicles as nv  # noqa: E402
import save_doctor as sd  # noqa: E402
import vehicle_doctor as vdoc  # noqa: E402
from money import joaat  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
M32 = 0xffffffff
SAVE_GLOB = str(Path.home() / 'GTA6SaveEditor' / 'consoles' / '*' / 'sessions' / '*' / 'dec' / 'sdimg_SAVEDATASARC*' / 'SARC*')


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  ' + str(detail)[:400]), flush=True)


def raises(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except money.SaveError as e:
        return str(e) == code
    except Exception as e:                      # noqa: BLE001
        return type(e).__name__ == code or str(e) == code
    return False


_SAVES = []


def real_saves():
    """[(path, bytes)] of the distinct decrypted saves on this PC, oldest session first (read only)."""
    if not _SAVES:
        seen = set()
        for f in sorted(glob.glob(SAVE_GLOB)):
            if '.secrets' in f:
                continue
            b = Path(f).read_bytes()
            h = hashlib.sha1(b).hexdigest()
            if h not in seen and len(b) > 100000:
                seen.add(h)
                _SAVES.append((f, b))
    return _SAVES


def state(b):
    _, secs, _, _, _, ii, iv = nv._sections(b)
    return nv._state(secs[ii], secs[iv])


def secs_of(b):
    ents, secs = money._load(b)[:2]
    return secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, money.SEC_VEH)]


def first_save(pred, limit=400):
    for f, b in real_saves()[:limit]:
        try:
            if pred(b):
                return f, b
        except (money.SaveError, ValueError, KeyError, IndexError):
            continue
    return None, None


# ---------------------------------------------------------------- 1. trunk rows on every car we add
print('-- 1 trunk rows on added cars (Save Garage TRUNKS OF ADDED CARS, #136 PS5, #283)', flush=True)
TRUNK = joaat('slotid_trunk') & M32
SIZE = {joaat('vehicle_trunk_storage_%d' % n) & M32: n for n in (2, 4, 6, 10, 16)}
PICKS = ['stanier55', 'carbonizzare', 'kamacho_so_9a7e96f5', 'sanchez', 'stanierg2_pv6', 'buffalo6_police', 'lazer']
WANT = {'stanier55': 2, 'carbonizzare': 2, 'kamacho_so_9a7e96f5': 6, 'sanchez': 0, 'stanierg2_pv6': 4, 'buffalo6_police': 4, 'lazer': 0}


def can_add(b):
    st = state(b)
    return st['why'] is None and st['rows'] + len(PICKS) <= nv.LIMIT and not any(nv._owned(nv.pick_entry(i), st) for i in PICKS)


f_add, b_add = first_save(can_add)
check(b_add is not None, 'a real save of this PC takes the seven test cars', f_add)
if b_add is not None:
    new, log = nv.add_phone_cars(b_add, PICKS)
    st0, st1 = state(b_add), state(new)
    got = {}
    for v in log['vehicles']:
        _, under = nv._rows_under(st1, v['row'])
        got[v['id']] = under
    sizes = {i: [SIZE.get(x[0]) for x in (got[i] or []) if x[1] == TRUNK] for i in PICKS}
    check(all(sizes[i] == ([WANT[i]] if WANT[i] else []) for i in PICKS),
          'each car gets exactly one trunk row of its model\'s size (Stanier 2, Carbonizzare 2, Kamacho standout 6, '
          'police Stanier 4 and police Buffalo 4: POLICE TRUNKS); none on the Sanchez or the LAZER', sizes)
    check(all(len(got[i] or []) == (1 if WANT[i] else 0) and all(x[2] == 1 and x[3] is False for x in got[i] or [])
              for i in PICKS), 'the row is the game\'s: quantity 1, not equipped, nothing else under the car', got)
    trunk_guids = [x[4] for i in PICKS for x in got[i] or []]
    parents1 = money._data(st1['invs'][0].get(money.K_PARENTS))
    check(not set(trunk_guids) & set(parents1), 'nothing hangs under a new trunk (an empty trunk)')
    reg = money._data(st1['invs'][0][money.K_ITEMS])
    rows_main = {x[5] for i in PICKS for x in got[i] or []}
    check(all(reg.count((r << 4) | 1) == 1 for r in rows_main) and log['items'][1] - log['items'][0] == 7 + len(rows_main),
          'every trunk row is registered once in Items ((row << 4) | 1); Items grow by the cars and their trunks', log['items'])
    check(all(nv._ours(st1, v['row']) for v in log['vehicles']), 'the new cars still read as ours (with their trunk)')
    back, rlog = nv.remove_phone_cars(new, [v['key'] for v in log['vehicles']])
    check(back == money._rebuild(*[money._load(b_add)[i] for i in (3, 0, 1, 2, 4)]), 'taking the seven cars back out gives the save\'s bytes back')
    # a bag in a trunk: the car is no longer removable (the player's things are never thrown away)
    v0 = next(v for v in log['vehicles'] if v['id'] == 'carbonizzare')
    tr = got['carbonizzare'][0]
    inv_t, veh_t = secs_of(new)
    p_idx = len(parents1)
    bag = {c: [money._text(x)] for c, x in zip(nv.MAIN_COLS, (money._fresh(money._used_guids(money._invs(inv_t)), 1, 2 ** 62), p_idx,
                                                              0x8c703474, joaat('slotid_trunk_slot_0') & M32, 1, False))}
    inv_b = money._append_rows(inv_t, 0, money.K_MAIN, bag)
    n_main = len(money._data(money._invs(inv_t)[0][money.K_MAIN][money.K_GUID]))
    inv_b = money._append(inv_b, 0, money.K_ITEMS, b'%d' % ((n_main << 4) | 1))
    inv_b = money._append(inv_b, 0, money.K_PARENTS, b'%d' % tr[4])
    check(raises('vehicle_changed', nv._remove_phone_cars, inv_b, veh_t, [v0['key']]),
          'a car with a bag in its trunk is refused (vehicle_changed), the bag is never thrown away')
    check(nv.items_add(nv.pick_entry('carbonizzare')) == 2 and nv.items_add(nv.pick_entry('sanchez')) == 1
          and nv.items_add(nv.pick_entry('tempesta')) == 27, 'catalog itemsAdd: 2 for a car with a trunk, 1 for a bike, 27 for the Tempesta (its 26 MOD_ROWS hold its trunk)')

# trunk sizes against what the game itself writes under its own cars of the same model: per model, the size most of its
# distinct game cars (by row guid) carry in the saves here (a lone car with another size is another tool's edit)
import collections  # noqa: E402
by_model = collections.defaultdict(dict)
for f, b in real_saves():
    try:
        st = state(b)
    except (money.SaveError, ValueError):
        continue
    if st['why'] == 'layout':
        continue
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        if rec is None or (rec['plate'] or '').startswith(nv.PLATE_PREFIX):
            continue
        _, under = nv._rows_under(st, r)
        t = [SIZE.get(x[0]) for x in under or () if x[1] == TRUNK]
        if len(t) != 1 or t[0] in (10, 16) or nv.pick_entry(nv._model_id(rec['model']) or '') is None:
            continue                            # 10/16: Save Garage Trunks-tab edits, not the game's own size
        by_model[rec['model']][st['cols']['guid'][r]] = t[0]
seen_bad = []
for model, cars in by_model.items():
    common = collections.Counter(cars.values()).most_common(1)[0][0]
    if nv.trunk_size(model) != common:
        seen_bad.append((nv._model_id(model), common, nv.trunk_size(model), len(cars)))
check(len(by_model) >= 40 and not seen_bad, 'trunk_size equals the size most game-made cars of the model carry, for each of '
      '%d offered models seen with a trunk in the saves here' % len(by_model), seen_bad)

# ---------------------------------------------------------------- 2. Save Doctor: give trunk / military trackers
print('-- 2 Save Doctor: give a trunk to cars added before 1.2.7; aircraft and military trackers', flush=True)


def has_trunk_finding(b):
    try:
        return bool(vdoc.trunks(state(b))[0])
    except (money.SaveError, ValueError):
        return False


f_t, b_t = first_save(has_trunk_finding)
check(b_t is not None, 'a real save holds a car this editor added before 1.2.7 without a trunk row', f_t)
if b_t is not None:
    res = sd.scan(b_t)
    tr = [p for p in res['problems'] if p['kind'] == 'trunk']
    check(tr and all(p['fix'] and not p['auto'] and p['trial'] and p['size'] in (2, 4, 6, 10) for p in tr),
          'scan lists them (kind trunk, a Trial with a fix, never in Fix all)', tr[:2])
    out, flog = sd.fix(b_t, [p['id'] for p in tr])
    st0, st1 = state(b_t), state(out)
    ok = True
    for p in tr:
        r = st0['row_keys'].index(int(p['id'].split(':')[1], 16))
        _, under = nv._rows_under(st1, r)
        ok = ok and [x[:4] for x in under or []] == [(nv.TRUNK_ITEM[p['size']] & M32, TRUNK, 1, False)]
    check(ok, 'after the fix each car has exactly its model\'s trunk row under it')
    e0, s0 = money._load(b_t)[:2]
    e1, s1 = money._load(out)[:2]
    other = [i for i in range(len(s0)) if i != money._sec(e0, money.SEC_INV) and s0[i] != s1[i]]
    check(not other and json.loads(s1[money._sec(e1, money.SEC_VEH)]) == json.loads(s0[money._sec(e0, money.SEC_VEH)]),
          'only the inventory changed (no record, no other section)')
    check(not [p for p in sd.scan(out)['problems'] if p['kind'] == 'trunk'] and sd.fix(out, [p['id'] for p in tr])[0] == out,
          'the finding is gone, and fixing again changes nothing')
    check([x['kind'] for x in flog] == ['trunk'] * len(tr) and all(x['trial'] for x in flog), 'the log says trunk, Trial')
    n_t = sum(1 for f, b in real_saves() if has_trunk_finding(b))
    check(n_t >= 20, 'many saves on this PC hold such cars (the fault is real): %d' % n_t, n_t)

f_m, b_m = first_save(lambda b: bool(vdoc.mil_trackers(state(b))[0]))
check(b_m is not None, 'a real save holds an aircraft or military vehicle with its tracker word', f_m)
if b_m is not None:
    found = [p for p in sd.scan(b_m)['problems'] if p['kind'] == 'miltrack']
    fixable = [p for p in found if p['fix']]
    check(found and all(p['level'] == 'tip' and not p['auto'] and p['trial'] for p in found), 'listed as a tip, a Trial, never in Fix all', found[:2])
    if fixable:
        out, _ = sd.fix(b_m, [p['id'] for p in fixable])
        st0, st1 = state(b_m), state(out)
        keys = {int(p['id'].split(':')[1], 16) for p in fixable}
        ok = all(not any(x & M32 in vdoc.MIL_WORDS for x in nv._parts_of(st1['by_key'][k]['blob'])) for k in keys)
        same = all(st0['by_key'][k]['blob'] == st1['by_key'][k]['blob'] for k in st0['by_key'] if k not in keys)
        check(ok and same and all(st1['by_key'][k]['sound'] for k in keys), 'the word is out, the record sound (CRC), every other record unchanged')
        check(json.loads(secs_of(out)[0]) == json.loads(secs_of(b_m)[0]), 'the inventory is unchanged')

# ---------------------------------------------------------------- 3. spots another car still names
print('-- 3 spots another car names (Save Garage CHOOSING A SPOT, 6d9e1293)', flush=True)


def inv0(b):
    return money._invs(secs_of(b)[0])[0]


hit_saves, bad = 0, []
for f, b in real_saves():
    try:
        inv = inv0(b)
        named = money._named_spots(inv)
        free = money._garage_spots(inv)
    except (money.SaveError, ValueError, KeyError):
        continue
    if named:
        hit_saves += 1
    bad += [(f, g, k) for g, k in free if (g, joaat('slotid_vehicle_%d' % k) & M32) in named]
check(hit_saves >= 50, 'many saves here hold a spot another car names (%d)' % hit_saves, hit_saves)
check(not bad, 'Garage copies never offer such a spot any more', bad[:3])

# ---------------------------------------------------------------- 4. the Garage planner moves inside one garage only
print('-- 4 Garage planner: inside its own garage only (Save Garage MOVING CARS, #171 PS5)', flush=True)


def planner_case(b):
    st = state(b)
    gm = nv.garage_map(st)
    cars = [c for c in nv.my_cars(st) if c['where'] == 'garage' and not c.get('moveWhy')]
    held = {(g['g'], k) for g in gm for k in g['held']}
    free = [(g['g'], k) for g in gm for k in range(g['spots']) if str(k) not in g['cars'] and (g['g'], k) not in held and not g['notInGame']]
    home = {c: g['g'] for g in gm for c in g['cars'].values()}
    for c in cars:
        same = [x for x in free if x[0] == home.get(c['g'])]
        far = [x for x in free if x[0] != home.get(c['g'])]
        if same and far:
            return st, c, same[0], far[0]
    return None


case = None
for f, b in real_saves():
    try:
        case = planner_case(b)
    except (money.SaveError, ValueError, KeyError):
        continue
    if case:
        break
check(case is not None, 'a real save has a car with a free spot in its own garage and in another')
if case:
    st, c, same, far = case
    _, s, _, _, _, i, v = nv._sections(b)
    check(raises('other_garage', nv.move_garage_cars, s[i], s[v], [{'g': c['g'], 'to': far[0], 'k': far[1]}]),
          'a move into another garage is refused (other_garage)')
    txt, n = nv.move_garage_cars(s[i], s[v], [{'g': c['g'], 'to': same[0], 'k': same[1]}])
    check(n == 1 and nv.garage_map(nv._state(txt, s[v])) and next(g for g in nv.garage_map(nv._state(txt, s[v])) if g['g'] == same[0])['cars'].get(str(same[1])) == c['g'],
          'a move inside its own garage still works')
    r = next(r for r in range(st['rows']) if str(st['cols']['guid'][r]) == c['g'])
    toks = None
    s0, e0 = money._list_bounds(s[i], 0, nv.K_TABLE)
    kb = s[i].find(b'"%s":' % money.K_CAR_BITS.encode(), s0, e0)
    a = s[i].find(b'[', kb) + 1
    q = s[i].find(b']', a)
    toks = s[i][a:q].split(b',')
    toks[r] = b'%d' % (int(toks[r]) | 0x800)
    inv_bits = s[i][:a] + b','.join(toks) + s[i][q:]
    check(raises('car_out', nv.move_garage_cars, inv_bits, s[v], [{'g': c['g'], 'to': same[0], 'k': same[1]}]),
          'a car with a transient bit (0x800: out of its garage or at a shop) is refused (car_out)')
mil = None
for f, b in real_saves():
    try:
        st = state(b)
        mil = next((c for c in nv.my_cars(st) if c['where'] == 'garage' and c.get('moveWhy') == 'called_car'), None)
    except (money.SaveError, ValueError, KeyError):
        continue
    if mil:
        break
check(mil is not None, 'a real save holds an aircraft or military vehicle in a garage; the planner says called_car', mil and mil['name'])

# ---------------------------------------------------------------- 5. Garage copies: own record number, no donor cargo
print('-- 5 Garage copies: a record number of their own; the trunk without the donor\'s bags', flush=True)
cars = {c['model']: c for c in money.unlocks()['cars']}
f5, b5 = first_save(lambda b: len(money._garage_spots(inv0(b))) >= 4 + money.KEEP_FREE)
check(b5 is not None, 'a real save has room for three Garage copies', f5)
if b5 is not None:
    inv_t, veh_t = secs_of(b5)
    used = money._used_guids(money._invs(inv_t))
    new_inv, new_veh, _ = money._add_cars(inv_t, veh_t, ['emerus', 'elegy', 'montagnexl'], used)
    st0, st1 = nv._state(inv_t, veh_t), nv._state(new_inv, new_veh)
    nums = [x['b24'] for x in st1['recs']]
    newr = st1['recs'][len(st0['recs']):]
    donor = {m: int.from_bytes(bytes.fromhex(cars[m]['record'])[24:26], 'little') for m in ('emerus', 'elegy', 'montagnexl')}
    check(len(newr) == 3 and all(r['sound'] and r['b24'] and nums.count(r['b24']) == 1 for r in newr),
          'each copy has a non-zero record number no other record of the save has, and a valid CRC', [r['b24'] for r in newr])
    check(all(r['b24'] != donor[m] for r, m in zip(newr, ('emerus', 'elegy', 'montagnexl'))),
          'not the donor\'s number any more (1.2.6 wrote the donor\'s: two Emerus shared 0xf368 in a save here)', donor)
    check(all(r['blob'][:24] + r['blob'][26:] == bytes.fromhex(cars[m]['record'])[:24] + bytes.fromhex(cars[m]['record'])[26:]
              for r, m in zip(newr, ('emerus', 'elegy', 'montagnexl'))), 'every other byte of the record is the donor\'s')
    under = {}
    for r in range(st0['rows'], st1['rows']):
        _, u = nv._rows_under(st1, r)
        under[r] = u
    parents = set(money._data(st1['invs'][0][money.K_PARENTS]))
    trunks = [x for u in under.values() for x in u or [] if x[1] == TRUNK]
    check(len(trunks) == 2 and not any(x[4] in parents for x in trunks),
          'the Elegy and the Montagne XL copies keep their trunk row, with no stash bag under it (1.2.6 copied 2 + 1 bags)')
    money._verify_unlocks(inv_t, new_inv, veh_t, new_veh, cars=3)
    check(True, 'the copies pass the Garage copies\' own check')

# ---------------------------------------------------------------- 6. share codes of Save Garage 1.58+, the '90 Elegy
print('-- 6 share codes: police spec bit (f472c372), chat text (6ecd1937), the \'90 Elegy (a3a4db66, #425)', flush=True)
import sharecodes as sc  # noqa: E402
import vehiclecode as vc  # noqa: E402
from sgx import garage as SG  # noqa: E402
# codes written by Save Garage 1.63.1's own encode2 (radar helper, mkcode.py): an Aleutian, plain and on its police spec
PLAIN = 'SGV2-8CR5pbunfwgv8I4g9PW6xFisILegguZ3PWiPsYggMw4FzjavcnPxzM3pngrU7qKD7F8zz66TM7rzBGa52FXqLj6cERwWSQ3keJo40YtGYyqID5qHtkwzlYbobcO7qyg1QR2c6S4xaM8QEJAyTaikL7XvZ8gMtRWAzoJwsj0YjEcVxRpRCVehg6u5Dv2Yw2jK3Y8e6bptJBy35MclUSrejzmVO0xOGmYDlTrsPjX6e99nAU9Psd3XYCGvKGvJRkJmRnJvTdPZSpYOdLnHrNn83lHzI97ZLxbtw8mFePwhQWtkIJf7EmbXKFwsaHLCLGgzrEnmid3HdmzLx5qNGrmZ'
POLICE = 'SGV2-GR2s32j6V7r02Xhv2Wp8NoOnkadis1QbXalhoSaK5oT06LmVyq5G4T6DhimWkVnBrRT0UY5BB2JMZ4JwltZLIJemvke25IsNebNqRgj17l8vm3CGnXNwE8vCks0rCSVVqDT2dInHVtR89rHn3QChyzPlhGiGDfwWUY6REzxXWsozhTnyUTUbtsuNKIdEAB9JeVeNoQyDa4ZQ9x8x0j3v1aFtqOfBqb84L76tu6tqvhQIsou1CQbnFHZ5ZPdRyiYO1LDgCM5HCMETfjHAJCkdfoRZb90bdXTQYQggYint1xV9MQ1d8oYcIDtGSmBlMLFHgM0u1x0Qbhc4VC0Pxe2x'
car_p, car_q = vc.decode2(PLAIN), vc.decode2(POLICE)
check('spec' not in car_p and car_q.get('spec') == 'police' and car_q['words'] == car_p['words'] and car_q['model'] == car_p['model'],
      'a police-spec SGV2 code reads (1.2.6: share_bad_code, bits left over): the same car, spec police')
rq = sc.read(POLICE)
check(rq.get('pick') and rq['notCarried'].get('spec') is True and 'spec' not in sc.read(PLAIN)['notCarried'],
      'the import adds it on its normal spec and says so (notCarried.spec)')
wrapped = {'curly quotes': '\u201c' + PLAIN + '\u201d', 'non-breaking hyphen': PLAIN.replace('-', '\u2011', 1),
           'en dash': PLAIN.replace('-', '\u2013', 1), 'zero-width space after': PLAIN + '\u200b',
           'zero-width space inside': PLAIN[:40] + '\u200b' + PLAIN[40:], 'soft hyphen inside': PLAIN[:60] + '\u00ad' + PLAIN[60:],
           'all of them (a Discord paste)': '“SGV2‑8CR5pbunfwgv8I4g9PW6xFisILegguZ3PWiPsYggMw4FzjavcnPxzM3pngrU7qKD7F8zz66TM7rzBGa52FXqLj6cERwWSQ3keJo40YtGYyqID5qHtkwzlYbobcO7qyg1QR2c6S4xaM8QEJAyTaikL7XvZ8gMtRWAzoJwsj0YjEcVxRpRCVehg6u5Dv2Yw2jK3Y8e6bptJBy35MclUSrejzmVO0xOGmYDlTrsPjX6e99nAU9Psd3XYCGvKGvJRkJmRnJvTdPZSpYOdLnHrNn83lHzI97ZLxbtw8mFePwhQWtkIJf7EmbXKFwsaHLCLGgzrEnmid3HdmzLx5qNGrmZ\u200b”'}
for name, text in wrapped.items():
    try:
        ok = vc.decode2(text) == car_p and sc.read(text).get('id') == 'aleutian'
    except Exception as e:  # noqa: BLE001
        ok = False
        name += ' (%s)' % e
    check(ok, 'a code pasted from a chat reads: ' + name)
check(raises('share_bad_code', vc.decode2, POLICE[:-3] + ('A' if POLICE[-3] != 'A' else 'B') + POLICE[-2:]) or raises('share_checksum', vc.decode2, POLICE[:-3] + 'A' + POLICE[-2:]),
      'a broken code is still refused')
# the '90 Elegy: every record of model elegy on this PC (none holds the GTA+ variant model 0x88093e1b)
EL = joaat('elegy') & M32
tried = ok_codes = 0
for f, b in real_saves():
    try:
        st = state(b)
    except (money.SaveError, ValueError):
        continue
    if st['why'] == 'layout':
        continue
    for x in st['recs']:
        if x['model'] == EL and tried < 8 and st['row_keys'].count(x['key']) == 1:
            tried += 1
            try:
                ok_codes += bool(sc.car_code(b, '%08x' % x['key'])['code'])
            except Exception as e:  # noqa: BLE001
                print('   elegy refused', f[-50:], e)
check(tried >= 3 and ok_codes == tried, "the story's '90 Elegy can be shared (1.2.6 refused all %d tried: share_edition_car)" % tried, (tried, ok_codes))
e = SG.EDITIONS[EL]
check(sc._edition_copy(EL, serial=e['serial']) and sc._edition_copy(EL, slot=e['slot']) and sc._edition_copy(EL, rec_model=0x88093e1b)
      and sc._edition_copy(EL, items=[e['kit']]) and not sc._edition_copy(EL, serial=1, slot=2, rec_model=EL, items=[3])
      and sc._edition_copy(joaat('dominatorbuggy') & M32) and sc._edition_copy(joaat('stanier55') & M32) and not sc._edition_copy(joaat('thrax') & M32),
      'the GTA+ Elegy (its serial, slot, variant record or kit) and the other edition cars are still refused')

# ---------------------------------------------------------------- 7. plates, crash warnings
print('-- 7 a typed plate with a blank last place (58c1a325); crash warnings on delivery (CRASH_WARN_CALL)', flush=True)
check(nv.plate_bytes('AB    C ') == b'AB    C ' and nv.plate_bytes('J26 4B7 ') == b'J26 4B7 ', 'plate_bytes still reads every form the game writes')
f_p, b_p = first_save(lambda b: can_add(b))
check(raises('plate_blank_end', nv.add_phone_cars, b_p, ['akane|p=AB    C ']),
      'a new car with a typed plate ending blank is refused (1.2.6 wrote it, the game drops it)')
check(nv.add_phone_cars(b_p, ['akane|p=AB    CD'])[1]['added'] and nv.add_phone_cars(b_p, ['akane|p=MAGIC'])[1]['added'],
      'a plate ending in a character still goes in')
check(nv.plate_blank_end(b'J26 4B7 ', b'J26 4B7 ') is False and nv.plate_blank_end(b'J26 4B7 ', b'AAA  BBB') is True,
      "Keep plate of a game plate that ends blank ('J26 4B7 ') stays allowed, typing it onto another car is refused")
own = None
for f, b in real_saves():
    try:
        st = state(b)
        own = next((c for c in nv.my_cars(st) if c.get('k') and c.get('plateWhy') is None and (c.get('plate8') or '')[-1:] != ' '), None)
    except (money.SaveError, ValueError, KeyError):
        continue
    if own:
        break
check(own is not None, 'a real save has a car whose plate can be typed', own)
if own:
    inv_t, veh_t = secs_of(b)
    check(raises('plate_blank_end', nv._tune_cars, inv_t, veh_t, ['%s|p=AB    C ' % own['k']]),
          'the same plate typed on an owned car is refused (plate_blank_end)')
    keep = nv._tune_cars(inv_t, veh_t, ['%s|p=%s' % (own['k'], own['plate8'])])
    check(keep is not None, "Keep plate (the car's own 8 places) still goes through")
crash = {i for i in ('sandking_4dr', 'ganado', 'coquette', 'akane', 'buffalo6', 'buffalo') if nv.proof(nv.pick_entry(i)) == 'crash'}
check(crash == {'sandking_4dr', 'ganado', 'coquette', 'akane'}, "the four cars players report crash on delivery carry the crash warning; the '19 / '07 Buffalo do not (22 of the owner's own '19 Buffalos came and were parked)", crash)

print('\n%d passed, %d failed (%.1f s)' % (len(PASS), len(FAIL), time.time() - T0))
for x in FAIL:
    print('  FAILED:', x)
sys.exit(1 if FAIL else 0)
