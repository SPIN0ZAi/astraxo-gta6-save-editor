r"""Unique cars (owner's ask 2026-12-02, step 1 of the car customizer): the game's one-off preset versions on the phone
list, from six.mics.dev (Mic Scripts; permission given to the owner). A plain script, PASS/FAIL counts, exit 0 only when
every check passes. No network, no PS5; real decrypted saves from Documents\GTA VI Saves are only read (edits stay in
memory).

  A data      vehicles.json: 152 unique versions on buildable models; every preset id = joaat(its key), the source and
              the permission recorded, the credit in both NOTICE.md files
  B catalog   each one offered as '<model>_u_<key>': its name, class Unique (the Unique cars chip, first), the model's
              picture and label, a trial; its build = the model's but OriginalPresets = the preset and its own livery in
              place of the model's liveries
  C add       on a save copy: the record is the model's (spec, model) with that part list, the row holds the preset;
              the save reads back; a second car of a model the save has is refused (one per model)
"""
import json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import money, neon_vehicles as nv, neon_learn as nl  # noqa: E402

PASSED, FAILED = [], []
J = lambda n: money.joaat(n) & 0xffffffff


def _plate_words():
    # 0.8.3 (car audit, Save Garage PLATE WORD): the game's plate_text words, read from the vendored data file itself
    import importlib.util
    sp = importlib.util.spec_from_file_location('gp_data', str(HERE / 'sgx' / 'garageplates.py'))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return frozenset(mod.PLATE_TEXT_WORDS)


PLATE_WORDS = _plate_words()


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, ('-- ' + str(detail)[:300]) if detail != '' else '', flush=True)


def main():
    raw = json.load(open(HERE / 'neon' / 'vehicles.json', encoding='utf-8'))
    M = {m['id']: m for m in raw['models']}
    U = [(m, u) for m in raw['models'] for u in m.get('unique') or []]
    print('-- A data', flush=True)
    check(len(U) == 152, 'A 152 unique versions', len(U))
    check(all((m.get('build') or m.get('learned_build')) and m.get('class') != 'Boat' for m, u in U),
          'A all on buildable models (no boats; a build learned from the owner\'s saves counts)')
    check(all(u['preset'] == J(u['preset_name']) and u['preset_name'].startswith('vehiclepreset_%s_' % m['id']) for m, u in U),
          'A every preset id = joaat(its key), and the key names its model')
    check(all(isinstance(u['name'], str) and u['name'].strip() for m, u in U), 'A every unique car has a name')
    check(len({u['preset'] for m, u in U}) == 152 and len({(m['id'], u['key']) for m, u in U}) == 152, 'A presets and ids all different')
    src = raw['_meta'].get('unique_source') or {}
    check(src.get('label') == 'via six.mics.dev (Mic Scripts)' and 'permission' in src and src.get('url', '').startswith('https://six.mics.dev/'),
          'A the source, its label and the permission are recorded')
    for p in (HERE.parent / 'NOTICE.md', HERE / 'neon' / 'NOTICE.md'):
        check('six.mics.dev' in p.read_text('utf-8') and 'Mic Scripts' in p.read_text('utf-8'), 'A credit in %s' % p.relative_to(HERE.parent))

    print('-- B catalog', flush=True)
    off, alias, held = nv.catalog_data()['offer'], nv.catalog_data()['alias'], nv.catalog_data()['withheld']
    c = {x['id']: x for x in nv.catalog()['items']}
    ok_ids = ok_build = real = 0
    wheelless = []
    # 0.8.9 (the owner: no duplicates): a unique car that is the very plain car (model, preset, parts: the Gold Rush Tempesta,
    # the Vapid Dominator Buggy) is offered once, as that entry with the unique car's name; one with no wheel part is withheld
    gone = {'tempesta_u_gold_rush_tempesta': 'tempesta', 'dominatorbuggy_u_vapid_dominator_buggy': 'dominatorbuggy'}
    check({k: v for k, v in alias.items() if '_u_' in k} == gone and held.get('boxville_u_cherry_popper_boxville') == 'no_wheels',
          'B two unique cars are their plain car, one has no wheel (withheld)', alias)
    # 0.8.9: up to 0.8.8 a unique car was the stock car with its livery (no real rims, kit or paint) and its row held
    # joaat('vehiclepreset_<key>'). The game's own rows hold joaat('<key>') (28 cars in the owner's saves), and its real
    # part list is in car_looks.json (Save Garage 1.56.0) for all but the few named here
    LISTS = nv.looks_data()['looks']
    POLICE = json.load(open(HERE / 'neon' / 'police_variants.json', encoding='utf-8'))['variants']
    for m, u in U:
        i = '%s_u_%s' % (m['id'], u['key'])
        if held.get(i) == 'no_wheels':
            wheelless.append(i)
            continue
        v, row = off.get(alias.get(i, i)), c.get(alias.get(i, i))
        if not v or not row:
            check(False, 'B %s offered' % i)
            continue
        ok_ids += row['name'] == u['name'] and (row['cls'] == 'unique' or i in alias) and row['pic'] and row['credit'] and row['trial'] \
            and row['pic'] == os.path.splitext(os.path.basename(m['picture']))[0]
        b = m.get('build') or m['learned_build']
        bp = nv._no_tracker_parts(b['parts'])         # 2026-12-05: builds are read without tracker words
        want = [p for p in bp if p not in set(u['model_liveries']) | {u['livery']}] + [u['livery']] if u['livery'] else bp
        game_id = J(u['preset_name'].removeprefix('vehiclepreset_'))
        if u['key'] == 'independence_boomazoom':       # six.mics.dev's key ends with 'reset1'; the game's data has 'preset1'
            game_id = J('mobilityscooter_unique_patriotic_preset1')
        look = LISTS.get((m['hash'], game_id))
        if look:
            real += 1
            want = nv._no_tracker_parts(look['parts'])
        elif m['id'] in ('tempesta', 'bison1800'):     # a police one-off: its list is in police_variants.json, by the same key
            want = nv._no_tracker_parts(next(x['parts'] for x in POLICE if x['model_id'] == m['id'] and J(x['preset_name'] or '') == game_id))
        # (a merged one keeps its plain car's order of the same parts: the order a game-written car of it has)
        ok_build += (v['build']['preset'] == game_id and v['build']['spec'] == b['spec'] and v['build']['item'] == b['item']
                     and (v['build']['parts'] == want or i in alias and sorted(v['build']['parts']) == sorted(want)) and v['hash'] == m['hash'] and (v.get('base') or v['id']) == m['id'])
    # 0.8.9: 151 checked; the Cherry Popper Boxville (its list has no wheel part) is withheld, so 145 of them have a real list
    check(ok_ids == 151 and wheelless == ['boxville_u_cherry_popper_boxville'], 'B each listed with its name, class Unique, its model\'s picture and label, a trial badge', (ok_ids, wheelless))
    check(ok_build == 151 and real == 145, 'B each build: the model\'s spec and item, OriginalPresets the game\'s own id of it, its real part list', (ok_build, real))
    cls = nv.catalog()['classes']
    so = sum(1 for x in nv.catalog()['items'] if nv.SO_SEP in x['id'] and x['cls'] == 'unique')
    check(cls[0] == ['unique', 149 + 92] and so == 92, 'B the Unique cars chip comes first with 241: the 149 (152 less the two plain cars and the one with no wheel) + the 20 Save Garage standouts (0.8.4) + 72 looks (0.8.9)', cls[:2])
    loc = (HERE.parent / 'ui' / 'locales.js').read_text('utf-8')
    check(loc.count("unique:'") >= 10 and "unique:'Unique cars'" in loc, 'B the chip is named in all 10 languages')

    print('-- C add', flush=True)
    src = None
    for f in sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('SARC*')):
        try:
            b = f.read_bytes()
            cat = nv.catalog(b)
            free = [x['id'] for x in cat['items'] if '_u_' in x['id'] and not x['owned'] and off[x['id']]['build']['preset']]
            if len(free) >= 2 and cat.get('phone', {}).get('room', 1):
                src = (f, b, free)
                break
        except Exception:
            continue
    check(src is not None, 'C a save with phone room is on this PC (review 2: no SKIP on the owner\'s PC)')
    if not src:
        return
    f, b, free = src
    picks, bases = [], set()
    for i in free:
        if off[i]['base'] not in bases:
            picks.append(i); bases.add(off[i]['base'])
        if len(picks) == 2:
            break
    try:
        new, log = nv.add_phone_cars(b, picks)
    except money.SaveError as e:
        check(False, 'C two unique cars added', e)
        return
    old_keys = {r['key'] for r in nl.records(b)}
    added = [r for r in nl.records(new) if r['key'] not in old_keys]
    check(len(added) == 2, 'C two records added', len(added))
    for r in added:
        v = next(off[i] for i in picks if off[i]['hash'] == r['model_hash'])
        check(r['spec_hash'] == v['build']['spec'] and r['parts'] == [p for p in v['build']['parts'] if p != nv.OMITTED_PART and p not in PLATE_WORDS]
              and not set(r['parts']) & PLATE_WORDS,
              'C %s: the model\'s spec, the unique part list less the plate words (0.8.3)' % v['id'])
    txt = b''.join(money._load(new)[1])
    check(all(str(money._s32(off[i]['build']['preset'])).encode() in txt for i in picks), 'C the rows hold the presets (OriginalPresets)')
    e2, s2 = money._load(new)[:2]       # review 2: a real check, not check(True)
    _, s0 = money._load(b)[:2]
    check(len(s2) == len(s0) and nl.records(new) and len(nl.records(new)) == len(nl.records(b)) + 2
          and all(x == y for j, (x, y) in enumerate(zip(s0, s2)) if j not in (money._sec(e2, money.SEC_INV), money._sec(e2, money.SEC_VEH))),
          'C the save reads back: the same sections, 2 records more, every section but the inventory and the vehicles unchanged')
    try:
        nv.add_phone_cars(new, [picks[0]])
        check(False, 'C the same model again is refused')
    except money.SaveError as e:
        check(str(e) in ('phone_duplicate', 'phone_owned'), 'C the same model again is refused (one per model)', e)


def every_id():
    """0.8.9 (review 1): EVERY offered id, alone, added to a real save, reads back as itself (_version_of the new row); every
    old id of a merged pair is taken as the id it became."""
    print('-- D every offered id', flush=True)
    cat = nv.catalog_data()
    files, saves = iter(sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('SARC*'))), []

    def room_for(m):                  # a save with phone room that does not have this version yet (the Ganado is in most)
        for x in saves:
            if not nv._own_version(m, x[2]):
                return x
        for f in files:
            try:
                _, secs, _, _, _, ii, iv = nv._sections(f.read_bytes())
                st = nv._state(secs[ii], secs[iv])
            except Exception:
                continue
            if not st['why'] and st['rows'] < nv.LIMIT:
                saves.append((secs[ii], secs[iv], st))
                if not nv._own_version(m, st):
                    return saves[-1]
        return saves[0] if saves else None
    if room_for(next(iter(cat['offer'].values()))) is None:
        check(False, 'D a save with phone room is on this PC (review 2: no SKIP on the owner\'s PC)')
        return
    bad, n = [], 0
    for i in sorted(cat['offer']) + sorted(cat['alias']):
        inv, veh, _ = room_for(cat['offer'][cat['alias'].get(i, i)])
        try:
            ni, nv_, log = nv._add_phone_cars(inv, veh, [i])
            st = nv._state(ni, nv_)
            got = nv._versions(st).get(log['vehicles'][0]['row'])
            if got != cat['alias'].get(i, i) or log['added'] != [cat['alias'].get(i, i)]:
                bad.append((i, got))
            n += 1
        except money.SaveError as e:
            bad.append((i, str(e)))
    check(not bad and n == len(cat['offer']) + len(cat['alias']) == 496,     # allcars: + 20
          'D each of the %d offered ids (and 4 old ones) added alone reads back as itself' % len(cat['offer']), bad[:8])


if __name__ == '__main__':
    main()
    every_id()
    print('unique cars: %d passed, %d failed' % (len(PASSED), len(FAILED)))
    sys.exit(1 if FAILED else 0)
