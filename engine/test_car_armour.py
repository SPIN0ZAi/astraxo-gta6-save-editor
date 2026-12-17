r"""2026-12-14 Bulletproof cars and the aircraft check (1.1.0, both Trials). A plain script, PASS/FAIL counts, exit 0 only
when every check passes. No network, no PS5; the saves (engine/testdata/vehicles, and the owner's decrypted ones when this
PC has them) are only read, every edit stays in memory.

  A levels    car_armour.put on every road car of the catalog: level 1 has glass, tyres and body 03, level 2 the same since
              1.2.7 (one word per place: the game kept only one on 3 of 3 PS5 cars), each word once, every other word where
              it was; level 0 gives the factory's list back, word for word; again: no change
  B picks     '<id>|b=1' and '|b=2' on a new car, with a plate, rims and a whole look beside it; refused: another value, 0 on
              a new car, a bike, a boat, an aircraft, a tank, an armour list of no known shape
  C new car   written through money.patch: the record holds exactly the list, the car has its own row
  D owned     every owned car of the saves that can take it: 1, then 2, then 0 gives the save back byte for byte; only its
              own record changes; the inventory never does
  E codes     an armoured car's share code is read again with the same parts and keeps its pick
  F aircraft  stormfinder09's P-996 LAZER: a whole list with a word no build of the model has is refused as a new car, as a
              change of an owned one, as a share code and as a car file; the stock list and every build of ours pass
  G doctor    such a jet already in a save is found (one problem, 'aircraft') and fixed: its own build again, nothing else
              changed, healthy after; the job log line; no aircraft of any real save here is flagged
"""
import glob
import hashlib
import os
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import car_armour as ca  # noqa: E402
import money  # noqa: E402
import neon_vehicles as nv  # noqa: E402
import save_doctor as sd  # noqa: E402
import sharecodes  # noqa: E402

ok = bad = 0
T0 = time.time()
OFF = nv.catalog_data()['offer']
M32 = 0xffffffff


def check(c, what, detail=''):
    global ok, bad
    if c:
        ok += 1
        print('PASS', what, flush=True)
    else:
        bad += 1
        print('FAIL', what, '--', str(detail)[:400], flush=True)
    return bool(c)


def refused(f, *a, **k):
    try:
        f(*a, **k)
    except money.SaveError as e:
        return str(e)
    return None


def state(b):
    _, secs, _, _, _, i_inv, i_veh = nv._sections(b)
    return nv._state(secs[i_inv], secs[i_veh])


def parts_of(b, key):
    return nv._parts_of(state(b)['by_key'][key]['blob'])


def as_other(blob, rec, model, spec, parts):
    """Record `rec`'s blob as a vehicle of another model with `parts`: every other section stays."""
    b = bytearray(blob[:26])
    for old, new in ((rec['spec'], spec), (rec['model'], model)):
        at = bytes(b).index(struct.pack('<I', old & M32))
        struct.pack_into('<I', b, at, new & M32)
    return nv._retuned(bytes(b) + blob[26:], parts)


# A ------------------------------------------------------------------------------------------------------------------
check(ca.GLASS == money.joaat('cmn_windows_statmod_bulletproof_01') & M32
      and ca.TYRES == tuple(money.joaat('cmn_tyre_armour_statmod_bulletproof_0%d' % n) & M32 for n in (1, 2))
      and ca.LOW + ca.BODY == tuple(money.joaat('cmn_body_armour_statmod_bulletproof_0%d' % n) & M32 for n in (1, 2, 3, 4)),
      'A each armour word is the hash of the game part it is named for')
can = [i for i, m in OFF.items() if nv.armour_can(m)]
wrong = []
for i in can:
    p = [x & M32 for x in OFF[i]['build']['parts']]
    one, two = ca.put(p, 1, p), ca.put(p, 2, p)
    r1, r2 = ca.read(one), ca.read(two)
    rest = [x for x in p if x not in ca.WORDS]
    if not (r1['glass'] and r1['tyres'] and r1['body'] and r1['ok'] and r1['level'] == 1 and two == one and r2['ok']
            and not set(two) & set(ca.LOW) and [x for x in one if x not in ca.WORDS] == rest == [x for x in two if x not in ca.WORDS]
            and len(ca.words(two)) == 3 and not nv.places_twice(two, p) and ca.put(one, 0, p) == p == ca.put(two, 0, p) == ca.put(p, 0, p)
            and ca.put(two, 1, p) == one and ca.put(one, 2, p) == ca.put(two, 2, p) == two and ca.put(one, 1, p) == one):
        wrong.append(i)
check(len(can) > 340 and not wrong, 'A %d road cars: both levels (level 2 = level 1 since 1.2.7: one word per place), and back to '
      'the factory list word for word' % len(can), wrong[:5])
_five = ca.put(list(ca.MAX), 2, [])
check(_five == [ca.GLASS, ca.TYRES[0], ca.BODY[0]] and ca.read(list(ca.MAX))['level'] == 2 and not nv.places_twice(_five),
      'A a car with all five (written before 1.2.7) keeps one word per place when set again; read() still calls it level 2', _five)
fac = {i: ca.words(OFF[i]['build']['parts']) for i in can if ca.words(OFF[i]['build']['parts'])}
check({'windsor2', 'landstalker2', 'patriot3', 'ridgway'} <= set(fac) and all(not ca.read(OFF[i]['build']['parts'])['body'] for i in fac),
      'A the %d builds with factory armour: none has the body grade that stops bullets' % len(fac), fac)
check(ca.put([1, 2], 3) is None and ca.put([1, 2], True) is None and ca.put([ca.TYRES[0], ca.TYRES[1]], 1) is None
      and ca.put([ca.GLASS, ca.GLASS], 1) is None and ca.put(list(ca.LOW), 2) is None, 'A another level or an unknown shape of armour: refused')

# B ------------------------------------------------------------------------------------------------------------------
car = 'sultan' if 'sultan' in can else can[0]
stock = OFF[car]['build']['parts']
e = nv.pick_entry(car + '|b=1')
check(e['build']['parts'] == ca.put(stock, 1, stock) and e['custom'] == {'armour': '1'} and nv.trial(e), 'B a new bulletproof car: the parts, and a Trial', e and e['custom'])
rim = next(h for h, r in nv.rims_data()['rims'].items() if not nv._is_cover(r) and h not in stock)
e = nv.pick_entry('%s|r=%08x|p=AB12CD34|b=2' % (car, rim))
check(e is not None and rim in e['build']['parts'] and ca.read(e['build']['parts'])['level'] == 1 and len(ca.words(e['build']['parts'])) == 3
      and e['custom'].get('plate'), 'B with rims and a plate beside it (b=2: one word per place since 1.2.7)', e and e['custom'])
e = nv.pick_entry('%s|x=%s|b=1' % (car, nv.look_hex(stock)))
check(e is not None and e['build']['parts'] == ca.put(stock, 1, stock) and e['custom'] == {'look': True, 'armour': '1'}, 'B with a whole look (share code, saved look) beside it')
none = [i for i in ('sanchez', 'bmx', 'lazer', 'buzzard', 'rhino', 'apc', 'mobilityscooter') if i in OFF]
check(len(none) == 7 and all(nv.pick_entry(i + '|b=1') is None for i in none), 'B a bike, an aircraft, a tank, a scooter: none')
check(all(nv.pick_entry(car + x) is None for x in ('|b=0', '|b=3', '|b=', '|b=1|b=1', '|b=01')), 'B another value, or 0 on a new car: none')
i = nv.studio_info(OFF['windsor2'])['armour']
check(i['can'] and i['weak'] and i['level'] == 0 and not nv.studio_info(OFF['lazer'])['armour']['can'], 'B the page is told what can be armoured, and that a Windsor Drop is not bulletproof', i)

# C, D, F, G on the test saves ---------------------------------------------------------------------------------------
SAVES = sorted((HERE / 'testdata' / 'vehicles').glob('*.dat'))
jet = OFF['lazer']['build']['parts']
own_words = {p & M32 for m in OFF.values() if m['hash'] == OFF['lazer']['hash'] for p in m['build']['parts']}
paint = next(p & M32 for p in stock if (p & M32) not in own_words)          # a word of another car: what a new colour brings
blue = [paint] + list(jet[1:])
tuned = added = flown = wide = nine = 0
for p in SAVES:
    b, name = p.read_bytes(), p.stem
    ents, secs, gaps, head, tail, i_inv, i_veh = nv._sections(b)
    st = nv._state(secs[i_inv], secs[i_veh])
    if st['why'] == 'layout':
        continue
    rows = set(st['row_keys'])
    mine = []
    for rec in st['recs']:
        if nv._tunable(rec, rows) and st['row_keys'].count(rec['key']) == 1:
            m, f = nv._factory_of(rec, nv._row_preset(st, st['row_keys'].index(rec['key'])))
            if nv.armour_can(m) and nv._model_id(rec['model']):
                mine.append((rec, m, ca.words(f)))
    miss = []
    for rec, m, f in mine:
        k, was = '%08x' % rec['key'], [x & M32 for x in nv._parts_of(rec['blob'])]
        one, log = nv.tune_cars(b, [k + '|b=1'])
        two, _ = nv.tune_cars(one, [k + '|b=2'])
        off, _ = nv.tune_cars(two, [k + '|b=0'])
        a = state(one)
        good = ca.read(parts_of(one, rec['key']))['level'] == 1 and parts_of(two, rec['key']) == parts_of(one, rec['key']) and log['cars'][0]['armour'] == 1
        good = good and [x for x in parts_of(one, rec['key']) if x & M32 not in ca.WORDS] == [x for x in nv._parts_of(rec['blob']) if x & M32 not in ca.WORDS]
        good = good and all(x['blob'] == y['blob'] for x, y in zip(st['recs'], a['recs']) if x['key'] != rec['key'])
        good = good and nv._sections(one)[1][i_inv] == secs[i_inv] and all(x == y for n, (x, y) in enumerate(zip(secs, nv._sections(one)[1])) if n != i_veh)
        good = good and set(ca.words(was)) == set(f) and off == b       # every car of these saves wears its factory armour
        if not good:
            miss.append((k, m['id']))
        tuned += 1
    if mine:
        check(not miss, 'D %s: %d owned cars: on, max and off again gives the save back byte for byte' % (name, len(mine)), miss)
        pol = dict(phone=True, phone_trials=True)
        allk = ['%08x|b=2' % r['key'] for r, _, _ in mine]
        out, _ = nv.tune_cars(b, allk)
        check(all(ca.read(parts_of(out, r['key']))['level'] == 1 and not nv.places_twice(parts_of(out, r['key']), nv._parts_of(r['blob']))
                  for r, _, _ in mine), 'D %s: all of them in one edit (one word per place)' % name)
        wide += sum(nv._version_of(r, None) is None for r, _, _ in mine)      # the Elegy's widebody (review 2: its tab was there, Prepare refused)
        rep = {q['id'] for q in sd.scan(out)['problems']} - {q['id'] for q in sd.scan(b)['problems']}
        check(not rep, 'D %s: Save Doctor finds nothing new' % name, rep)
    if refused(nv.add_phone_cars, b, [car + '|b=1']) is None:
        out, log = nv.add_phone_cars(b, [car + '|b=1'])
        key = log['vehicles'][0]['key']
        got = [x & M32 for x in parts_of(out, key)]
        check(got == [x & M32 for x in nv._no_plate_words(ca.put(stock, 1, stock))] and state(out)['rows'] == st['rows'] + 1, 'C %s: a new bulletproof car is in the save as asked' % name)
        added += 1
        if added == 1:
            e = state(out)
            r = e['row_keys'].index(key)
            check(nv._ours(e, r), 'C it still reads as a car this editor added')
    if refused(nv.add_phone_cars, b, ['lazer']) is None and not any(r['model'] == OFF['lazer']['hash'] for r in st['recs']):
        fly, log = nv.add_phone_cars(b, ['lazer'])
        key = log['vehicles'][0]['key']
        check(not [q for q in sd.scan(fly)['problems'] if q['kind'] == 'aircraft'], 'G %s: a stock jet is no finding' % name)
        check(refused(nv.tune_cars, fly, ['%08x|x=%s' % (key, nv.look_hex(blue))]) == 'aircraft_parts', 'F %s: the jet on the list is not given another colour\'s parts' % name)
        check(refused(nv.add_phone_cars, b, ['lazer|x=' + nv.look_hex(blue)]) == 'aircraft_parts' and refused(nv.add_phone_cars, b, ['lazer|x=' + nv.look_hex(jet)]) is None,
              'F %s: nor is a new one; its own list goes in' % name)
        # the save stormfinder09 may have had: the same jet, its record written with the other colour's part
        E2, S2, G2, H2, L2, _, v2 = nv._sections(fly)
        rec = state(fly)['by_key'][key]
        # and as the game writes a vehicle that is or was out: all nine sections, here those of a car of this save (review 2)
        out9 = next((x for x in st['recs'] if x['sound'] and x['layout'] and x['layout'] not in nv.REC_LAYOUTS and nv._parts_of(x['blob'])), None)
        was9 = [as_other(out9['blob'], out9, rec['model'], rec['spec'], ps) for ps in (blue, jet[1:] + [0x63cbd1d8])] if out9 else []
        nine += len(was9) > 0
        if was9:                        # a word no list knows on one that is or was out: the game's own, no finding
            S3 = list(S2)
            S3[v2] = S2[v2].replace(nv._record_text(key, rec['blob']), nv._record_text(key, was9[1]))
            odd = money._rebuild(H2, [list(x) for x in E2], S3, G2, L2)
            check(nv.air_foreign(rec['model'], parts_of(odd, key)) and not [q for q in sd.scan(odd)['problems'] if q['kind'] == 'aircraft'], 'G %s: a word the game itself put on a delivered jet is no finding' % name)
        for blob in was9[:1] + [nv._retuned(rec['blob'], blue), nv.build_record(rec['spec'], rec['model'], blue, (nv._plate_raw(rec['blob'])), rec['footer'], rec['b24'] or 0, (1, 7))]:
            S3 = list(S2)
            S3[v2] = S2[v2].replace(nv._record_text(key, rec['blob']), nv._record_text(key, blob))
            broken = money._rebuild(H2, [list(x) for x in E2], S3, G2, L2)
            res = sd.scan(broken)
            hit = [q for q in res['problems'] if q['kind'] == 'aircraft']
            if not check(len(hit) == 1 and hit[0]['fix'] and hit[0]['auto'] == (blob not in was9) and hit[0]['level'] == 'problem' and 'LAZER' in (hit[0]['car'] or '').upper(),
                         'G %s: a jet with a part that is not its own is found (%s)' % (name, state(broken)['by_key'][key]['layout']), hit or res):
                continue
            fixed, flog = sd.fix(broken, [hit[0]['id']])
            check(state(fixed)['by_key'][key]['blob'] == nv._retuned(blob, nv._parts_of(rec['blob'])) and not [q for q in sd.scan(fixed)['problems'] if q['kind'] == 'aircraft']
                  and flog[0]['kind'] == 'aircraft' and all(x == y for n, (x, y) in enumerate(zip(nv._sections(broken)[1], nv._sections(fixed)[1])) if n != v2),
                  'G %s: fixed: its own build, only the vehicle section changed' % name)
            check(sd.fix(fixed, [hit[0]['id']]) == (fixed, []), 'G %s: fixed twice changes nothing' % name)
        if was9:                        # second review: an aircraft that was out has its own Fix, Fix all leaves it; a word the game put on it stays
            S3 = list(S2)
            pol = OFF['polmav']
            game = pol['build']['parts'] + [0x63cbd1d8]
            S3[v2] = S2[v2].replace(nv._record_text(key, rec['blob']), nv._record_text(key, as_other(out9['blob'], out9, pol['hash'], pol['build']['spec'], game[:-1] + [paint, game[-1]])))
            odd = money._rebuild(H2, [list(x) for x in E2], S3, G2, L2)
            hit = [q for q in sd.scan(odd)['problems'] if q['kind'] == 'aircraft']
            fixed = sd.fix(odd, [hit[0]['id']])[0] if len(hit) == 1 else odd
            check(len(hit) == 1 and hit[0]['fix'] and not hit[0]['auto'] and parts_of(fixed, key) == nv._no_plate_words([p for p in game if p != nv.OMITTED_PART]) and nv._parts_of(state(sd.fix_all(odd)[0])['by_key'][key]['blob']) == parts_of(odd, key),
                  'G %s: a police Maverick that was out: its own Fix only, and the word the game put on it stays' % name, hit)
        flown += 1
check(tuned >= 20 and added >= 3 and flown >= 3 and wide >= 3 and nine >= 3, 'C/D/G ran: %d owned cars (%d Elegy widebodies), %d new cars, %d jets (%d also as one that was out)' % (tuned, wide, added, flown, nine))
# review 2: a one-off Gauntlet whose row has preset 0 reads as the plain Gauntlet; Off must not take its factory window armour
so = [m for i, m in OFF.items() if i.startswith('gauntlet4_') and ca.GLASS in ca.words(m['build']['parts']) and not ca.words(OFF['gauntlet4']['build']['parts'])]
lost = []
for m in so:
    ps = [x & M32 for x in m['build']['parts']]
    rec = {'model': m['hash'], 'spec': m['build']['spec'], 'blob': nv.build_record(m['build']['spec'], m['hash'], ps, b'AB12CD34', 0, 1, nv.REC_LAYOUT)}
    for wear in (ps, ca.put(ps, 1, ps), ca.put(ps, 2, ps)):
        e, f = nv._factory_of(dict(rec, blob=nv._retuned(rec['blob'], wear)), 0)
        if nv._armoured(e, wear, '0', own=True, factory=f) != ps:
            lost.append((m['id'], e and e['id']))
        e = nv.pick_entry('gauntlet4|x=%s|b=0' % nv.look_hex(wear))      # second review: shared under the model's own id
        if e is None or [x & M32 for x in e['build']['parts']] != ps:
            lost.append((m['id'], 'shared', e and ca.words(e['build']['parts'])))
check(so and not lost, 'D %d one-off Gauntlets without a preset: Off keeps the factory window armour' % len(so), lost)
# a Windsor Drop without its factory armour: On and Off gives it the factory's, as the game builds that car; no other word changes
ps = [x & M32 for x in OFF['windsor2']['build']['parts']]
bare = [x for x in ps if x not in ca.WORDS]
off = nv._armoured(OFF['windsor2'], nv._armoured(OFF['windsor2'], bare, '2', own=True), '0', own=True)
check(set(ca.words(off)) <= set(ca.words(ps)) and [x for x in off if x not in ca.WORDS] == bare, 'D a Windsor Drop without armour: Off leaves no part the factory does not put on it', ca.words(off))
# a shared build that is bulletproof already: Off takes the armour away on a new car too
e = nv.pick_entry('%s|x=%s|b=0' % (car, nv.look_hex(ca.put(stock, 2, stock))))
check(e is not None and e['build']['parts'] == list(stock) and nv.pick_entry(car + '|b=0') is None, 'B Off on a shared build that has armour: the same build without it')

# E ------------------------------------------------------------------------------------------------------------------
import app  # noqa: E402
check('original build put back on P-996 LAZER' in app._doctor_line({'kind': 'aircraft', 'car': 'P-996 LAZER'}), 'G the job log line')
done = 0
for p in SAVES:
    b = p.read_bytes()
    st = state(b)
    for rec in st['recs'] if st['why'] != 'layout' else ():
        if done >= 12 or not nv._tunable(rec, set(st['row_keys'])) or st['row_keys'].count(rec['key']) != 1:
            continue
        m, _ = nv._factory_of(rec, nv._row_preset(st, st['row_keys'].index(rec['key'])))
        k = '%08x' % rec['key']
        if not nv.armour_can(m):
            continue
        try:
            before = sharecodes.read(sharecodes.car_code(b, k)['code'])
        except Exception:
            continue
        if not before.get('pick'):
            continue
        out, _ = nv.tune_cars(b, [k + '|b=2'])
        after = sharecodes.read(sharecodes.car_code(out, k)['code'])
        done += 1
        if not (after.get('pick') and ca.read(nv.look_parts(after['parts']))['level'] == 1 and nv.pick_entry(after['pick']) is not None):
            check(False, 'E the share code of a bulletproof %s keeps its pick' % m['id'], (after.get('pickWhy'), after.get('partsCheck')))
check(done >= 5, 'E %d bulletproof cars went through a share code with their armour' % done, done)

# F codes and files, G the owner's own saves --------------------------------------------------------------------------
bad_builds = [i for i, m in OFF.items() if m['build'].get('air') and nv.air_foreign(m['hash'], m['build']['parts'])]
check(not bad_builds and not nv.air_foreign(OFF[car]['hash'], [1, 2, 3]), 'F every aircraft build of the catalog passes; a car is never asked', bad_builds)
try:
    app._look_flies({'id': 'lazer', 'name': 'LAZER', 'parts': nv.look_hex(blue)})
    why = None
except app.Fail as x:
    why = x.code
check(why == 'save_aircraft_parts' and app._look_flies({'id': 'lazer', 'name': 'LAZER', 'parts': nv.look_hex(jet)}) is None, 'F a saved look or car file of such a jet is not kept', why)

H = os.path.expanduser('~')
files = list(SAVES) + glob.glob(H + '/GTA6SaveEditor/consoles/*/sessions/*/dec/sdimg_SAVEDATASARC*/SARC*') + glob.glob(H + '/Documents/GTA VI Saves/**/SARC*', recursive=True)
seen, air, hits = set(), 0, []
for f in files:
    if not os.path.isfile(f) or os.path.getsize(f) < 200000:
        continue
    b = Path(f).read_bytes()
    h = hashlib.sha1(b).digest()
    if h in seen:
        continue
    seen.add(h)
    try:
        st = state(b)
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError):
        continue
    if st['why'] == 'layout':
        continue
    air += sum(1 for k in st['row_keys'] if k and st['by_key'].get(k) and nv.is_air(st['by_key'][k]['model']))
    hits += [(os.path.basename(str(f)), q['id']) for q in sd._aircraft(st)[0]]
check(not hits, 'G no aircraft of the %d real saves here is flagged (%d on their phone lists)' % (len(seen), air), hits[:5])

print('%d passed, %d failed  (%.0f s)' % (ok, bad, time.time() - T0))
sys.exit(1 if bad else 0)
