# -*- coding: utf-8 -*-
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
r"""Make engine\neon\car_editor.json, the data of the Car Editor page (engine/car_editor.py).

  python -I -B -X utf8 tools\car_editor_data.py <Save Garage 1.61.0 source folder> <its 3D manifest.json>

From Save Garage 1.61.0 (GPL-3.0): ui/studio/studio-cars.json (every part list of 324 models, the names, the handling values),
ui/studio/studio-handling.json (handling options; the idea is expcodes'), ui/app.js PM_PRESETS (the one-click looks, by expcodes)
and the 3D manifest (which parts a police or tow kit is made of, and which parts have a 3D file). Facts only: no model, no
picture. The names of 40 part lists that the game's text does not name were worked out here from their hashes (NAMES)."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r'[0-9a-f]{8}')
# lists without a name in Save Garage: the joaat hash of these words is the list's number (checked below)
NAMES = '''stickers_body_main stickers_windscreen_rear stickers_windscreen_front stickers_bumper_rear stickers_bumper_front
stickers_windows_side respray_ext_door_handle respray_ext_badge respray_ext_wipers respray_ext_headlight_covers respray_int_rollcage
paint1_type paint2_type paint3_type paint1_colour paint2_colour paint3_colour paint1_specular paint3_specular wheelie_bar drag_chute
truckbed_extras roof_extras interior_extras interior_shifter_arm respray_chs_frame respray_chs_skids respray_chs_fuel_tank
respray_chs_underbody respray_int_handlebar_grips respray_int_handlebar_levers respray_int_seat_center respray_int_seat_inner
respray_int_steering_center respray_int_roof_lining respray_ext_roof_softtop respray_ext_spoiler_arms respray_ext_canopy
respray_ext_bumper_strips respray_truckbed_deck respray_truckbed_panels respray_truckbed_pipes respray_eng_cover respray_eng_exh_muffler
radio tracker wear_tires subframe boot_lip_spoiler indicator_tint_front indicator_tint_rear manufacturer_paint
manufacturer_paint_type'''.split()
# one-click looks of Save Garage's Car Editor Studio (PM_PRESETS, by expcodes): id, group, model the parts are from, its parts. Its police
# and tow looks take every word of a configuration; here only what the look shows or sounds: the light bar, the light set, the
# siren, the spotlight, the push bar and the livery (never that car's interior, radio, paint, trims or hood)
LOOKS = [
    ('tow', 'work', '6e7590fc', ['f1717a7c']), ('mixer', 'work', '9a5b1dcc', ['37a45766']), ('tanker', 'work', 'cbb2be0e', ['53264451']),
    ('police', 'police', '36f2d2cf', ['b7ec0dd7', '5603ac09', 'e98f6ca0', '454727a6', '96959320', '888559ca']),
    ('slicktop', 'police', '36f2d2cf', ['eceabcd5', 'e98f6ca0', 'f9678be7', 'd1c47926']), ('searchlight', 'police', '33f2dea5', ['454727a6']),
    ('clarion', 'air', '69f61675', ['a3fa6600']), ('mast', 'air', 'c1ce1183', ['ef005f65']), ('airboat', 'air', '32e37f93', ['3dc66907', '58959bc6']),
    ('rollcage', 'road', '56cdee7d', ['495f5ea8']), ('swamproof', 'road', '12516aec', ['78bf93ce']), ('snorkel', 'road', 'ddc0337e', ['609e6d36']),
    ('snorkel2', 'road', '52db01e0', ['470c3a12']), ('snorkel3', 'road', '17b17bf8', ['355b16b0']), ('stacks', 'road', '49863e9c', ['ffd97801']),
    ('stacks2', 'road', 'f8c2e0e7', ['e821d57a']), ('stack1', 'road', 'cf37bcc3', ['b6bcb656'])]

# 1.2.7: words no game-written save holds, which Save Garage's own lists take out (Save Garage 1.61.0 by NotHGM, a947c137
# REAR TINT NONE: light_tint_rear_none ef849027, 0 of 585 car records; "a car with no rear tint has no rear tint word").
# Its 1.61.0 studio-cars.json still lists it for the PMP 700; never offered here (neon_vehicles.NOT_IN_GAME_WORDS guards it too)
DROP = {'ef849027'}


def joaat(t):
    h = 0
    for c in t.encode('ascii'):
        h = (h + c) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return '%08x' % ((h + (h << 15)) & 0xffffffff)


def named(x):
    """A model's name: the game's, else its file name in words (trailerboats1 -> Trailer boats 1)."""
    n = x.get('display_name') or re.sub(r'(?<=[a-z])(?=\d)', ' ', re.sub(r'^(trailer|freight|metro|rental)(?=[a-z])', r'\1 ', x.get('model') or '').replace('_', ' '))
    return n[:1].upper() + n[1:]


def main(sg, manifest):
    cars = json.loads((sg / 'ui' / 'studio' / 'studio-cars.json').read_text('utf-8'))
    hand = json.loads((sg / 'ui' / 'studio' / 'studio-handling.json').read_text('utf-8'))
    man = json.loads(manifest.read_text('utf-8'))
    ours = {joaat(n): n for n in NAMES}
    slots, rename = {}, {}                                          # our slot key -> its hash; the key in the source -> ours
    for h, n in cars['slots'].items():
        key = ours.get(h, n) if n == h else n
        rename[n] = key
        assert key not in slots, key
        slots[key] = h
    missing = [n for h, n in ours.items() if h not in cars['slots']]
    assert not missing, missing
    out, home = {}, {}
    for mh, x in cars['cars'].items():
        row = {}
        for s, ws in x['o'].items():
            if not ws:
                continue
            s = rename[s]
            ws = [w for w in ws if w not in DROP]
            if not ws:
                continue
            for w in ws:
                assert HEX.fullmatch(w) and home.setdefault(w, s) == s, w        # one part, one place, on every car
            row[s] = ''.join(dict.fromkeys(ws))
        out[mh] = row
    V, ms, looks = man['vehicles'], man['mod_slots'], []
    for lid, group, mh, ws in LOOKS:
        assert all(w in home for w in ws) and len({home[w] for w in ws}) == len(ws), lid        # known parts, one a place
        looks.append([lid, group, mh, ''.join(ws)])
    liv = sorted(w for w, m in V['97e55d11']['mods'].items() if ms.get(m['slot']) == 'livery')
    for i, w in enumerate(liv, 1):
        assert home.get(w) == 'livery', w
        looks.append(['mammatus%d' % i, 'tyres', '97e55d11', w])
    kinds = {k: {'s': next((n for n, h in slots.items() if h == v['cat']), v['cat']), 'w': ''.join(v['words']), 'x': ''.join(v['also'])}
             for k, v in hand['kinds'].items()}
    for v in kinds.values():
        slots.setdefault(v['s'], v['s'] if HEX.fullmatch(v['s']) else joaat(v['s']))
    draws = sorted({w for d in V.values() for w in set(d['mods']) | set(d['decals']) if w in home})
    ready = {'elegy': {'m': hand['presets']['elegyFinishes']['model'], 'w': ''.join(w for w, _ in hand['presets']['elegyFinishes']['words'])},
             'steer': {'m': hand['presets']['tightTurning']['model'], 'w': hand['presets']['tightTurning']['word']}}
    data = {'format': 'astra-car-editor/1',
            'source': 'Save Garage 1.61.0 by NotHGM (GPL-3.0, NOTICE-SaveGarage); the studio, the looks and the handling idea by expcodes',
            'slots': slots, 'cars': out, 'names': {w: n for w, n in cars['names'].items() if w in home},
            'handling': kinds, 'hwords': {w: [x[1], x[2]] for w, x in hand['words'].items()}, 'stats': {h: x['h'] for h, x in cars['cars'].items() if x.get('h')},
            'looks': looks, 'ready': ready, 'draws': ''.join(draws),
            'models': {h: named(V[h]) for h in out if h in V and named(V[h])}}
    dst = ROOT / 'engine' / 'neon' / 'car_editor.json'
    dst.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), 'utf-8', newline='\n')
    print(dst, dst.stat().st_size, 'cars', len(out), 'parts', len(home), 'looks', [(a, len(d) // 8) for a, _, _, d in looks], 'drawn', len(draws))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
