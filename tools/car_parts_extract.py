# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# Reads Save Garage's engine/garagemods.py, garagevariants.py, garagestock.py and standoutdata.py as text.
r"""Make engine\neon\car_parts.json (the Car Studio's mod slots, with the proof of every part) and
engine\neon\car_looks.json (the real part lists of the game's one-off cars, and the models whose stock build was missing).
0.8.9. Facts only: model ids, slot names, part hashes, the game's own names, proof. No code of Save Garage is run
(ast.literal_eval only), and nothing that belongs to one save (no plate text, guid, serial or account) is written.

  python -I tools\car_parts_extract.py <save-garage clone> <saves study .json> <versions .json> <vehicles.json dump>

  All 4 are needed (review 2: without the dump the no_plate list comes out empty), and the clone must be Save Garage
  1.56.0 (its engine/app.py VERSION, read as text): the lists are checked against that version only.

Sources
  Save Garage 1.56.0 (GPL-3.0, NotHGM, https://github.com/NotHGM/save-garage):
    garagemods.py      SLOTS, MODS, LISTS, ITEMS, LOOSE, NAMES: which parts fit which slot of which model, their shop
                       items and the names the game shows (its tools read them from the game's vehicle data)
    garagevariants.py  STANDOUTS, CALLED, GAME_STOCK, NOTE; standoutdata.py RECIPES (DKSus17); garagestock.py _ROWS,
                       _PS5_ROWS (the native rows there: SaveRift, Apache-2.0)
  DurtyFree/gta-vi-data-dumps vehicles.json PlateType (the 4th argument): the models the game gives no plate
  The owner's own saves on his PC, read only, 2026-12-10 (the study .json: models.<id>.slots.<slot>.<part hash> with
    proof GAME / KEPT / NONE, built, game_in_edited; the versions .json: [model, preset] pairs the game itself wrote)
Proof of a part on a model: 'ok' = the study says GAME, or KEPT with built or game_in_edited true; everything else is a
Trial. A part only an editor wrote and the game never touched, and that no game data lists for the model, is left out.
"""
import ast, json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from money import joaat  # noqa: E402

M32 = 0xffffffff
h8 = lambda w: '%08x' % (w & M32)
TRACKERS = {0x3a402c7e, 0x499debec, 0x6cfddd3e, 0xbcd8a25f, 0x24532939, 0x2650b00f, 0x41c9fac3}
# The page's slot keys: the older ones (engine\rims\mods.json, six.mics.dev's names) stay, every other slot has the game's
# own name (the suffix of slotid_vmod_<model>_base_<suffix>). key: (suffix or None when not known, label, group).
OLD = {'bonnet': 'Hood', 'exhaust': 'Exhaust', 'bullbars': 'Bull Bars', 'skidplate': 'Bull Bar Skid Plates',
       'diffuser': 'Diffuser', 'intakes': 'Intakes', 'roof_attachments': 'Roof Attachments', 'lights_roof': 'Roof Lights',
       'skirt_splitter': 'Skirt Splitter', 'splitter': 'Splitter', 'towing': 'Tow Hook', 'spoiler': 'Spoiler',
       'roof_scoops': 'Scoop', 'drag_chute': 'Drag Chute', 'induction': 'Induction', 'seats': 'Seats',
       'lights_front': 'Front Lights', 'truckbed_extras': 'Extras', 'bonnet_catches': 'Hood Pins'}
SPLIT = {'Accessories': ('truckbed_accessories', 'roof_accessories'), 'Spoiler': ('spoiler', 'roof_spoiler')}
LABELS = {'Scoop': 'Roof scoop', 'Drag Chute': 'Drag chute', 'Induction': 'Induction', 'Seats': 'Seats',
          'Front Lights': 'Front lights', 'Extras': 'Truck bed extras', 'Hood Pins': 'Hood pins', 'Wheelie Bar': 'Wheelie bar',
          'Canards': 'Canards', 'Snorkel Body': 'Snorkel body', 'Windows': 'Windows', 'transmission': 'Gearbox',
          'suspension': 'Suspension', 'light_tint_front': 'Headlight tint', 'respray_eng_exh_tips': 'Exhaust tips',
          'respray_int_stitching': 'Stitching', 'respray_wheel_brake_caliper': 'Brake calipers'}
GROUP = {'wheel_rim_size': 'wheels', 'respray_wheel_brake_caliper': 'wheels', 'plate_front_rear': 'plate',
         'plate_base': 'plate', 'plate_position': 'plate', 'engine': 'performance', 'transmission': 'performance',
         'boost': 'performance', 'suspension': 'stance', 'light_tint_front': 'other', 'exhaust_vfx': 'other', 'Seats': 'other'}
SKIP = {'rims', 'livery', 'plate_text', 'wheel_spacing'}      # rims and paint jobs have their own fields on the page
AIR = ('Plane', 'Helicopter')
NO_PLATE_CLASS = ('Plane', 'Helicopter', 'Bicycle', 'Boat')


def consts(path, names):
    out = {}
    for n in ast.parse(path.read_text(encoding='utf-8')).body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in names:
            out[n.targets[0].id] = ast.literal_eval(n.value)
    missing = set(names) - set(out)
    if missing:
        raise SystemExit('%s: no %s' % (path.name, sorted(missing)))
    return out


def hexes(s):
    return [int(s[k:k + 8], 16) for k in range(0, len(s), 8)]


def le_words(s):
    """garagestock.py's and garagevariants.py's parts_hex: the record's own bytes, so each u32 is little-endian (garage.py reads
    them with bytes.fromhex and struct '<I'). Read the other way round, not one word is a part the game knows."""
    return list(struct.unpack('<%dI' % (len(s) // 8), bytes.fromhex(s)))


SG_VERSION = '1.56.0'


def sg_version(sg):
    """Save Garage's VERSION in engine/app.py, read as text (ast), or None."""
    for node in ast.parse((Path(sg) / 'engine' / 'app.py').read_text('utf-8')).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'VERSION' for t in node.targets):
            try:
                return ast.literal_eval(node.value)
            except ValueError:
                return None
    return None


def main(sg, study, versions, dump):
    if not dump or not Path(dump).is_file():          # review 3: an empty 4th argument is no dump (no_plate would be empty)
        raise SystemExit('the vehicles.json dump is needed (the 4th argument): %r is not a file' % (dump,))
    v = sg_version(sg)
    if v != SG_VERSION:
        raise SystemExit('Save Garage %s at %s, not %s: the lists here are checked against %s only' % (v, sg, SG_VERSION, SG_VERSION))
    sg = Path(sg) / 'engine'
    g = consts(sg / 'garagemods.py', ('SLOTS', 'MODS', 'LISTS', 'ITEMS', 'LOOSE', 'NAMES'))
    B = json.loads(Path(study).read_text('utf-8'))
    V = json.loads(Path(versions).read_text('utf-8'))
    veh = json.loads((ROOT / 'engine' / 'neon' / 'vehicles.json').read_text('utf-8'))
    by_hash = {m['hash']: m for m in veh['models']}
    by_id = {m['id']: m for m in veh['models']}
    mods = json.loads((ROOT / 'engine' / 'rims' / 'mods.json').read_text('utf-8'))['mods']

    def words(x):
        own, *refs = x.split('|')
        out = hexes(own)
        for r in refs:
            out += [w for w in words(g['LISTS'][r]) if w not in out]
        return out
    name = {w: n for n, x in g['NAMES'].items() for w in words(x)}
    item = {int(g['ITEMS'][k:k + 8], 16): int(g['ITEMS'][k + 8:k + 16], 16) for k in range(0, len(g['ITEMS']), 16)}
    loose = {s: words(x) for s, x in g['LOOSE'].items()}
    susp = {joaat('cmn_statmod_suspension_%s_%02d' % (n, i)): '%s %02d' % (t, i)
            for n, t in (('lower', 'Lowered'), ('raise', 'Raised')) for i in range(100)}
    key = lambda suffix: OLD.get(suffix, suffix)
    label = dict(g['SLOTS'])
    slots = {}

    def slot_row(k, suffix):
        slots.setdefault(k, {'suffix': suffix, 'label': LABELS.get(k) or label.get(suffix) or k,
                             'group': GROUP.get(k) or ('paint' if k.startswith('respray_') else 'body')})

    # ---- options per model: Save Garage's lists, our own mods.json parts, and proven parts neither has ----
    full, shown, proof = {}, {}, {}
    shared = {n: words(x) for n, x in g['LISTS'].items() if not n.startswith('rims')}
    for mh, x in g['MODS'].items():
        m = by_hash.get(mh)
        if m is None:
            continue
        for s, (opts, stock, _) in x.items():
            if s in SKIP:
                continue
            slot_row(key(s), s)
            full.setdefault(m['id'], {})[key(s)] = list(dict.fromkeys(words(opts) + words(stock)))
    where = {}                                             # word -> suffixes anywhere (for a part our data files another way)
    for x in g['MODS'].values():
        for s, (opts, stock, _) in x.items():
            for w in words(opts) + words(stock):
                where.setdefault(w, set()).add(s)
    for s, ws in loose.items():
        for w in ws:
            where.setdefault(w, set()).add(s)
    back = {v: k for k, v in OLD.items()}
    for mid, x in mods.items():
        for old, opts in x.items():
            for h, n in opts.items():
                w = int(h, 16)
                part, lab = n if isinstance(n, list) else (n, None)
                if joaat(part) != w:
                    continue
                home = next((k for k, o in full.get(mid, {}).items() if w in o), None)
                if home is None:
                    s = where.get(w) or set()
                    if len(s) == 1:
                        home = key(next(iter(s)))
                    elif old in SPLIT:
                        home = key(SPLIT[old][0])
                    else:
                        home = old
                    slot_row(home, slots.get(home, {}).get('suffix') or back.get(home) or (home if home in label else None))
                    full.setdefault(mid, {}).setdefault(home, []).append(w)
                item.setdefault(w, joaat('vehiclemod_' + part))
                if w not in name and lab:
                    name[w] = lab
    ours = {k: v for k, v in back.items()}
    for mid, d in B['models'].items():
        for s, v in d['slots'].items():
            if s in SKIP - {'rims', 'livery'}:
                continue
            for h, e in v.items():
                w = int(h, 16)
                ok = e['proof'] == 'GAME' or e['proof'] == 'KEPT' and bool(e.get('built') or e.get('game_in_edited'))
                if s in ('rims', 'livery'):
                    if ok:
                        proof.setdefault(mid, {}).setdefault(s, []).append(w)
                    if name.get(w) is None and s == 'livery' and e.get('name'):
                        name[w] = e['name']
                    continue
                if e['proof'] == 'NONE' or mid not in by_id:
                    continue
                home = next((k for k, o in full.get(mid, {}).items() if w in o), None)
                if home is None:
                    if not ok and s != 'suspension':
                        continue                           # only an editor wrote it and no game data lists it: left out
                    if s.startswith('our:'):
                        raise SystemExit('%s %s: one of our parts has no slot' % (mid, h))
                    home = key(s)
                    slot_row(home, s)
                    full.setdefault(mid, {}).setdefault(home, []).append(w)
                if w in susp:
                    name[w] = susp[w]
                if ok:
                    proof.setdefault(mid, {}).setdefault(home, []).append(w)
    # the Elegy's widebody (a GTA+ edition body, not in the game data Save Garage reads): the slots every car shares
    wide = {'base': 'elegy', 'suffix': 'widebody'}
    wb = full.setdefault('88093e1b', {})
    for s, ws in V['widebody'].items():
        slot_row(key(s), s)
        wb[key(s)] = list(shared.get(s, [])) + [int(w, 16) for w in ws if int(w, 16) not in shared.get(s, [])]
        proof.setdefault('88093e1b', {})[key(s)] = [int(w, 16) for w in ws]
    for h, e in B['models']['88093e1b']['slots'].get('suspension', {}).items():
        wb.setdefault('suspension', []).append(int(h, 16))
        name[int(h, 16)] = susp[int(h, 16)]
        if e['proof'] == 'GAME':
            proof['88093e1b'].setdefault('suspension', []).append(int(h, 16))
    # ---- what the page shows: no nameless shared part ----
    listed = {n: [w for w in ws if w in name] for n, ws in shared.items()}
    out_models, used_lists, used = {}, {}, set()
    for mid, x in sorted(full.items()):
        seen, row = {}, {}
        for k, ws in sorted(x.items()):
            ws = [w for w in ws if w not in TRACKERS]
            for w in ws:
                if seen.setdefault(w, k) != k:
                    raise SystemExit('%s: %08x in two slots (%s, %s)' % (mid, w, seen[w], k))
            refs = [n for n in listed if listed[n] and set(shared[n]) <= set(ws) and n.split(':')[0] == (slots[k]['suffix'] or k)]
            ref = max(refs, key=lambda n: len(shared[n])) if refs else None
            drop = {w for n in refs for w in shared[n]}
            pr = set(proof.get(mid, {}).get(k, ()))
            own = [w for w in ws if w not in drop or (w not in listed[ref] and w in pr)] if ref else ws
            if slots[k]['group'] != 'body':                # a finish, plate or engine nobody can name and no car has: left out
                own = [w for w in own if w in name or w in pr]
            if not own and not ref:
                continue
            if ref:
                used_lists[ref] = listed[ref]
            row[k] = ''.join(map(h8, own)) + ('|' + ref if ref else '')
            used |= set(own) | set(listed.get(ref, ()))
        out_models[mid] = row
    # every word of a slot, whatever the car (a car can hold one its model's list does not name): never two in one slot
    members = {}
    for w, s in where.items():
        if len(s) == 1:
            members.setdefault(next(iter(s)), set()).add(w)
    members = {s: ws for s, ws in members.items() if s not in SKIP}
    members['suspension'] = set(susp)
    # ---- plates ----
    D, F = set(), set()
    for x in g['MODS'].values():
        D |= set(words(x['plate_front_rear'][0]) + words(x['plate_front_rear'][1])) if 'plate_front_rear' in x else set()
        F |= set(words(x['plate_base'][0]) + words(x['plate_base'][1])) if 'plate_base' in x else set()
    for m in B['models'].values():
        D |= {int(w, 16) for w in m['slots'].get('plate_front_rear', {})}
        F |= {int(w, 16) for w in m['slots'].get('plate_base', {})}
    votes = {}
    for mh, (d, f) in V['plates'].items():
        m = by_hash.get(int(mh, 16))
        if m:
            c = votes.setdefault(m['class'], {})
            c[d, f] = c.get((d, f), 0) + 1
    raw = json.loads(Path(dump).read_text('utf-8'))
    raw = raw if isinstance(raw, list) else list(raw.values())
    none = sorted(str(x['Name']).lower() for x in raw if x.get('PlateType') == 'VPT_NONE' and str(x['Name']).lower() in by_id)
    meta = {'generator': 'tools/car_parts_extract.py', 'made': '2026-12-10',
            'source': {'name': 'Save Garage', 'version': '1.56.0', 'by': 'NotHGM', 'licence': 'GPL-3.0',
                       'url': 'https://github.com/NotHGM/save-garage'}}
    data = {'_meta': dict(meta, what='Facts only: which parts fit which mod slot of which model, the names the game shows, '
                          'the shop item of each part, and which of them the game itself has on that model.',
                          proof='read only from the owner\'s own saves, 2026-12-10: model ids, slots and part hashes only',
                          plates='models without a plate: DurtyFree/gta-vi-data-dumps vehicles.json PlateType',
                          format='models.<id>.<slot key>: part hashes of 8 hex in one text, then |<name of a shared list>'),
            'slots': {k: slots[k] for k in sorted(slots)},
            'lists': {n: ''.join(map(h8, ws)) for n, ws in sorted(used_lists.items())},
            'models': out_models,
            'proof': {m: {s: ''.join(map(h8, sorted(set(ws)))) for s, ws in sorted(x.items())} for m, x in sorted(proof.items())
                      if m in by_id or m == '88093e1b'},
            'names': {h8(w): name[w] for w in sorted(used | {w for x in proof.values() for w in x.get('livery', ())}) if w in name},
            'paint_names': {},
            'items': ''.join(h8(w) + h8(item[w]) for w in sorted(item)),
            'members': {s: ''.join(map(h8, sorted(ws))) for s, ws in sorted(members.items())},
            'extra': {'88093e1b': wide},
            'plates': {'design': ''.join(map(h8, sorted(D))), 'frame': ''.join(map(h8, sorted(F))),
                       'pair': {by_hash[int(m, 16)]['id']: p for m, p in V['plates'].items() if int(m, 16) in by_hash},
                       'class_pair': {c: list(max(sorted(v), key=lambda p: v[p])) for c, v in sorted(votes.items())},
                       'no_plate': none, 'no_plate_class': list(NO_PLATE_CLASS)}}
    liv = json.loads((ROOT / 'engine' / 'rims' / 'rims.json').read_text('utf-8'))['liveries']
    data['paint_names'] = {h8(w): name[w] for w in sorted({w for v in liv.values() for w in v}) if w in name}
    write('car_parts.json', data)
    looks(sg, V, veh, by_hash, by_id, meta)


def write(fn, data):
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    text = text.replace('},"', '},\n"').replace('"_meta":', '\n"_meta":')
    if json.loads(text) != data:
        raise SystemExit('%s does not read back' % fn)
    (ROOT / 'engine' / 'neon' / fn).write_text(text + '\n', encoding='utf-8', newline='\n')
    print(fn, len(text))


# 2026-12-10: the models Save Garage 1.56 (and its players) warn about: the car is offered with the crash word, never hidden
CRASH = {'marshall': 'players report a crash when it spawns (Save Garage 1.56.0 CRASH_WARN_MODELS)',
         'pulsebike': 'players report a crash when it spawns (Save Garage 1.56.0 CRASH_WARN_MODELS)',
         'riot': 'players report a crash when it spawns (Save Garage 1.56.0 CRASH_WARN_MODELS)'}
# 1.2.7: Save Garage 1.57.x CRASH_WARN_CALL (6d9e1293): players report a crash when ScooterBrothers delivers these (cause not
# known there). Not the '19 and '07 Buffalo it also names: the owner's saves hold 22 of our '19 Buffalos parked in garages
# (delivered and parked again), and the '07 report was of the police one only.
CRASH.update({m: 'players report a crash when ScooterBrothers delivers it (Save Garage 1.57.x CRASH_WARN_CALL)'
              for m in ('sandking_4dr', 'ganado', 'coquette', 'akane')})
LEFT_OUT = {(0xb802dd46, 0xecb1223f): "Bret's Rebel: too big for a garage, it clips and explodes when the door opens (Save Garage #170)"}
WITH_LOOKS_ONLY = ('caddy', 'caddy2', 'coquette4', 'esskey', 'infernus2', 'volatus')
NEW_MODELS = ('asterope2', 'blast', 'blazer4', 'eboost', 'emperor', 'journey', 'jugular', 'mallard', 'minivan', 'nimbe', 'ragno',
              'rancher', 'reclaimerclassic', 'taco', 'willard')
# A road car without a rim part comes without wheels (a Jubilee, 2026-12-05): a stock list that names no rim is not offered
# as a plain car (no_wheels: the Taco Van). The eBoost has none in the game's own saves either (3 of 3) and a plane needs none.
NEEDS_NO_RIM = ('eboost', 'mallard')


def looks(sg, V, veh, by_hash, by_id, meta):
    gv = consts(sg / 'garagevariants.py', ('STANDOUTS', 'CALLED', 'GAME_STOCK'))
    sd = consts(sg / 'standoutdata.py', ('RECIPES',))['RECIPES']
    rows = consts(sg / 'garagestock.py', ('_ROWS', '_PS5_ROWS'))
    stock_rows = {r[0]: r for r in rows['_ROWS'] + rows['_PS5_ROWS']}
    rims = {r['hash'] for r in json.loads((ROOT / 'engine' / 'rims' / 'rims.json').read_text('utf-8'))['rims']}
    parts_of = lambda v: le_words(''.join(v['parts_hex'])) if 'parts_hex' in v else list(v['parts'])
    clean = lambda ps: [p for p in ps if p not in TRACKERS]

    def fits(m, v):
        return v['spec'] == joaat(m['id'] + '_base_spec') and v.get('item', joaat('vehiclespec_%s_base_spec_item' % m['id'])) \
            == joaat('vehiclespec_%s_base_spec_item' % m['id'])
    out, skipped, seen = [], [], set()
    for src, table in (('RECIPES', sd), ('STANDOUTS', gv['STANDOUTS']), ('CALLED', gv['CALLED'])):
        for (mh, preset), v in table.items():
            m = by_hash.get(mh)
            if (mh, preset) in seen:
                continue
            seen.add((mh, preset))
            why = LEFT_OUT.get((mh, preset)) or ('model not known here' if m is None else None if fits(m, v) else 'spec or item not the model\'s own')
            ps = clean(parts_of(v))
            if not why and (not ps or len(set(ps)) != len(ps)):
                why = 'parts'
            if why:
                skipped.append({'name': v['name'], 'why': why})
                continue
            out.append({'model': h8(mh), 'id': m['id'], 'preset': h8(preset), 'name': v['name'], 'from': src, 'parts': ''.join(map(h8, ps))})
    stock, no_wheels = {}, []
    for i in NEW_MODELS + WITH_LOOKS_ONLY:
        m = by_id[i]
        v = gv['GAME_STOCK'].get(m['hash'])
        if v is not None and fits(m, v):
            ps = clean(parts_of(v))
        elif m['hash'] in stock_rows and stock_rows[m['hash']][1] == joaat(i + '_base_spec') and i != 'esskey':
            ps = clean(le_words(stock_rows[m['hash']][6]))
        else:
            ps = None
        if ps is not None:
            plain = i in NEW_MODELS and (i in NEEDS_NO_RIM or bool(rims & set(ps)))
            if i in NEW_MODELS and not plain:
                no_wheels.append(i)
            stock[i] = {'parts': ''.join(map(h8, ps)), 'plain': plain}
    write('car_looks.json', {'_meta': dict(meta, what='Facts only: the real part list of each one-off car of the game (model, '
                             'preset, name, parts) and the stock part list of models the older catalogue had no build of.',
                             looks='STANDOUTS / CALLED: the game\'s own vehicle data; RECIPES: put together by DKSus17 (pull request #92), seen on his PS5, from the sources that standoutdata.py of Save Garage names row by row: the XenoKing car library, the SaveRift native vehicle catalog, the standout research collection and drip.zk',
                             preset_form='joaat(<preset key>), the number the game writes in its own car rows (checked on 28 '
                             'cars in the owner\'s saves), not joaat(vehiclepreset_<preset key>)', skipped=skipped),
                             'looks': out, 'stock': stock, 'crash': CRASH, 'looks_only': list(WITH_LOOKS_ONLY), 'no_wheels': no_wheels,
                             'seen': [[m, p] for m, p in V['versions']]})


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
