r"""Offline test of 0.6.5 Police & emergency (neon_vehicles._police_variants, police_sub; data engine\neon\police_variants.json
from tools\sg_police_extract.py: Save Garage 1.51.0 facts, GPL-3.0, NotHGM). A plain script: PASS/FAIL counts, exit 0 only
when every check passed. No PS5, no GarlicSaves, no network, no ports; every edit is made in memory and thrown away.

  python engine\test_police_variants.py

  A data      the JSON reads; 21 configurations; every fact checked again here with our own joaat (model, key, item,
              spec), no marker, no tracker word, no part twice; 3 PS5-tested upstream (Enforcer Coquette, Valiant
              Tempesta, '19 Buffalo slicktop); 5 slicktops; kinds 19 police, 1 ambulance, 1 fire
  B catalog   20 offered (the Pumper's configuration 0 is our plain MTL Pumper part for part: withheld same_as_plain);
              ids, names, class, base, police look, normal spec and item, OriginalPresets none, fresh serial; every one
              a trial (badge police) until tested.json lists it; the page catalog's sub-group and police block
  C add       each configuration on save copies: the record names the model's normal spec and the model, its section 1
              is exactly the configuration's parts (read by this test from the bytes), no tracker; the row names the
              model's item, OriginalPresets 0, a serial no other row or build has; Items +1 (+27 for a Tempesta, its
              MOD_ROWS under it); undo gives the original bytes back
  D rules     one car per model (two configurations of one model, or one of a model the save has: phone_duplicate;
              drop_duplicates drops it instead); trials off: trial_not_allowed; tested.json lifts one badge only
  E missing   without police_variants.json the catalog loads as before, with no configuration
"""
import json, os, random, shutil, struct, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import money                      # noqa: E402
import neon_vehicles as nv        # noqa: E402

sys.stdout.reconfigure(errors='replace')
PASSED, FAILED = [], []
J = money.joaat
TRACK = {0xbcd8a25f, 0x3a402c7e, 0x2650b00f, 0x24532939, 0x41c9fac3}   # tracker words, tracker rows, the marker


def _plate_words():
    # 0.8.3 (car audit, Save Garage PLATE WORD): the game's plate_text words, read from the vendored data file itself
    import importlib.util
    sp = importlib.util.spec_from_file_location('gp_data', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sgx', 'garageplates.py'))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return frozenset(mod.PLATE_TEXT_WORDS)


PLATE_WORDS = _plate_words()
REAL_SWITCHES = nv._switches


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, ('-- ' + str(detail)[:300]) if detail != '' else '', flush=True)
    return ok


def raises(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except money.SaveError as e:
        return str(e) == code
    return False


def roundtrip(b):
    ents, secs, gaps, head, tail = money._load(b)
    return money._rebuild(head, ents, secs, gaps, tail)


def records(veh_txt):
    """{key: blob} of every vehicle record, read with this test's own walk of the section JSON."""
    out = {}

    def walk(x):
        if isinstance(x, dict):
            if nv.K_REC_KEY in x and nv.K_REC_DATA in x:
                out[x[nv.K_REC_KEY] & 0xffffffff] = bytes(x[nv.K_REC_DATA]['$data'])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(json.loads(veh_txt))
    return out


def section1(blob):
    sid, ln, fl, n = struct.unpack_from('<IIII', blob, 26)
    return list(struct.unpack_from('<%dI' % n, blob, 42)) if sid == 1 and ln == 4 * (n + 1) and fl == 0 else None


def table(inv_txt):
    inv = money._invs(inv_txt)[0]
    t = inv[nv.K_TABLE]
    return {name: money._data(t[k]) for k, name, _ in nv.VEH_COLS}, money._data(inv[nv.K_ITEMS])


nv._switches = lambda: {}          # badges never depend on the owner's file during the run
nv._CAT.clear()

# ================================================================================================= A. the data
print('A. police_variants.json', flush=True)
DATA = json.load(open(os.path.join(HERE, 'neon', 'police_variants.json'), encoding='utf-8'))
V = DATA['variants']
meta = DATA['_meta']['source']
check(meta['name'] == 'Save Garage' and meta['version'] == '1.51.0' and meta['licence'] == 'GPL-3.0'
      and len(meta['commit']) == 40 and 'garagepolicevariants.py' in meta['files'][0], 'source: Save Garage 1.51.0, its commit, GPL-3.0')
check(len(V) == 21 and len({(v['model_id'], v['config']) for v in V}) == 21, '21 configurations, none twice')
ok = True
for v in V:
    p = v['parts']
    ok = ok and v['model'] == J(v['model_id']) and v['spec'] == J(v['model_id'] + '_base_spec') \
        and v['item'] == J('vehiclespec_%s_base_spec_item' % v['model_id']) \
        and int(v['key'], 16) == (J(v['preset_name']) if v['standout'] else J('%s_emergency_config_%d' % (v['model_id'], v['config']))) \
        and len(set(p)) == len(p) and all(type(x) is int and 0 < x < 2 ** 32 for x in p) and not set(p) & TRACK
check(ok, 'every fact checks with our joaat: model, key (preset or <model>_emergency_config_<n>), item, spec; no marker, no tracker')
check(sorted((v['model_id'], v['config']) for v in V if v['ps5'] == 'savegarage') == [('buffalo6', 7), ('coquette4', 1), ('tempesta', 3)],
      'PS5-tested upstream: Enforcer Coquette (1), Valiant Tempesta (3), \'19 Buffalo slicktop (7)')
check(sorted((v['model_id'], v['config']) for v in V if v['slicktop']) ==
      [('bison1800', 21), ('buffalo', 3), ('buffalo6', 7), ('gauntlet4', 14), ('tempesta', 22)]
      and all(not v['roof_bar'] for v in V if v['slicktop']) and all(v['roof_bar'] for v in V if v['kind'] == 'police' and not v['slicktop']),
      '5 slicktops (no roof bar); every other police car has one')
check([v['kind'] for v in V].count('police') == 19 and [(v['model_id'], v['config']) for v in V if v['kind'] != 'police']
      == [('ambulance', 4), ('firetruk2', 0)], '19 police, the Ambulance (4) and the Pumper (0)')
check(sorted(v['standout'] for v in V if v['standout']) == ['Alpha Bison', 'Enforcer Coquette', 'Valiant Tempesta'],
      'the three standouts by their game names')

# ================================================================================================= B. the catalog
print('B. catalog', flush=True)
cat = nv.catalog_data()
PV = {i: m for i, m in cat['offer'].items() if m.get('variant')}
# 0.8.9 (review: no duplicates): the Valiant Tempesta's and the Alpha Bison's configurations (3, 31) have their unique car's parts: offered once, as that unique car
want_ids = {'%s_pv%d' % (v['model_id'], v['config']) for v in V} - {'firetruk2_pv0', 'tempesta_pv3', 'bison1800_pv31'}
check(set(PV) == want_ids and len(PV) == 18 and cat['alias']['tempesta_pv3'] == 'tempesta_u_valiant_tempesta' and cat['alias']['bison1800_pv31'] == 'bison1800_u_alpha_bison',
      '18 configurations offered, 2 as their unique car', sorted(set(PV) ^ want_ids))
check(cat['withheld'].get('firetruk2_pv0') == 'same_as_plain'
      and [p for p in cat['offer']['firetruk2']['build']['parts'] if p != nv.OMITTED_PART] == next(v['parts'] for v in V if v['model_id'] == 'firetruk2'),
      "the Pumper's configuration 0 is our MTL Pumper part for part: withheld same_as_plain, not offered twice")
byid = {'%s_pv%d' % (v['model_id'], v['config']): v for v in V}
ok = True
for i, m in PV.items():
    v, b = byid[i], m['build']
    base = cat['by_id'][v['model_id']]
    # 0.8.9: the parts as given, + the Stockade's rim (RIM_ADD)
    ok = ok and m['base'] == v['model_id'] and m['hash'] == v['model'] and b['spec'] == v['spec'] and b['item'] == v['item'] \
        and b['parts'] == v['parts'] + ([nv.RIM_ADD[v['model_id']]] if v['model_id'] in nv.RIM_ADD else []) \
        and b['look'] == m['look'] == 'police_look' and b.get('preset') is None and b['fresh_serial'] \
        and m['class'] == ('Police' if v['kind'] == 'police' else 'Emergency') and m['base_class'] == base.get('class') \
        and nv.trial(m) == 'police' and 'police' in nv.trial_flags(m) and m.get('picture_credit')
check(ok, 'each: its model, normal spec and item, the parts as given, police look, no preset, own serial, Police / Emergency, trial police, a credited picture')
check(PV['coquette4_pv1']['name'] == 'Enforcer Coquette' and cat['offer']['tempesta_u_valiant_tempesta']['name'] == 'Valiant Tempesta'     # 0.8.9: one
      # car, findable by both names
      and 'config3' in nv.search_words(cat['offer']['tempesta_u_valiant_tempesta']) and PV['stanierg2_pv6']['name'] == 'Stanier G2 (police, config 6)'
      and PV['buffalo6_pv7']['name'] == "'19 Buffalo (police slicktop, config 7)" and PV['ambulance_pv4']['name'] == 'Ambulance (EMS, config 4)',
      'names: standouts by game name, the others by model, kind and configuration')
check(not cat['by_id']['coquette4'].get('build') and 'coquette4' not in cat['offer'] and {'coquette4_pv1', 'coquette4_pv12'} <= set(PV),
      'the Coquette D10 (no plain build here) comes in by its two police configurations')
SUB = {i: nv.police_sub(m) for i, m in PV.items()}
check(sorted(i for i, s in SUB.items() if s == 'slicktop') == ['bison1800_pv21', 'buffalo6_pv7', 'buffalo_pv3', 'gauntlet4_pv14', 'tempesta_pv22']
      and sorted(i for i, s in SUB.items() if s == 'super') == ['coquette4_pv1', 'coquette4_pv12']           # 0.8.9: pv3 and pv31 are
      and sorted(i for i, s in SUB.items() if s == 'heavy') == ['bison1800_pv18', 'stockade_pv10']           # their unique cars
      and SUB['ambulance_pv4'] is None and list(SUB.values()).count('patrol') == 8 and list(SUB.values()).count(None) == 1,
      'sub-groups: 8 patrol, 2 supercars, 5 slicktops, 2 trucks and armoured; the EMS configuration none (0.6.5: Fire & EMS is its own chip)')
check(nv.police_sub(cat['offer']['ambulance']) is None and 'riot' not in cat['offer'] and cat['withheld'].get('riot') == 'police_spec'
      and nv.police_sub(cat['offer']['tempesta_police']) == 'super' and nv.police_sub(cat['offer']['buffalo6_police']) == 'patrol'
      and nv.police_sub(cat['offer']['polmav']) == 'air' and nv._cls(cat['offer']['polmav']) == 'police'
      and nv.police_sub(cat['offer']['tempesta']) is None and set(nv.POLICE_SUBS) == {'patrol', 'super', 'slicktop', 'heavy', 'air'},
      'the older police cars get a sub-group too, the Police Maverick "air" in Police; the ambulance and a plain car none; the Police Riot (a police spec) withheld')
page = {x['id']: x for x in nv.catalog()['items']}
check(all(page[i]['sub'] == SUB[i] and page[i]['police']['config'] == byid[i]['config'] and page[i]['police']['base'] == byid[i]['model_id']
          and page[i]['police']['ps5'] == byid[i]['ps5'] and page[i]['cls'] == ('police' if byid[i]['kind'] == 'police' else 'emergency')
          and page[i]['trial'] == 'police' for i in PV)
      and page['tempesta']['police'] is None and page['tempesta']['sub'] is None
      and {x['id'] for x in page.values() if x['cls'] == 'police'} == {i for i in PV if byid[i]['kind'] == 'police'} | {'tempesta_police', 'buffalo6_police', 'polmav'}
      and {x['id'] for x in page.values() if x['cls'] == 'emergency'} == {i for i in PV if byid[i]['kind'] != 'police'} | {'ambulance', 'firetruk2'},
      "the page catalog: sub-group, configuration, model and PS5 status of each; the Police chip holds every police car (the 19 police configurations, the 2 police looks, the Police Maverick), Fire & EMS the rest; trial badge")
check(nv.trial(PV['stanierg2_pv6'], {'stanierg2_pv6'}) is None and nv.trial(PV['stanierg2_pv16'], {'stanierg2_pv6'}) == 'police',
      'a tested.json entry lifts that one badge only')

# ================================================================================================= C. adds
print('C. adds on save copies', flush=True)
SAVES = sorted(os.path.join(HERE, 'testdata', 'vehicles', f) for f in os.listdir(os.path.join(HERE, 'testdata', 'vehicles')) if f.endswith('.dat'))
done = set()
for path in SAVES:
    b = open(path, 'rb').read()
    owned = set(nv.owned_ids(b))
    ents, secs, *_ = money._load(b)
    i_inv, i_veh = money._sec(ents, nv.SEC_INV), money._sec(ents, nv.SEC_VEH)
    old_t, old_reg = table(secs[i_inv])
    for i in sorted(PV):
        if i in done or i in owned or nv._owned(PV[i], nv._state(secs[i_inv], secs[i_veh])):
            continue
        money._RNG = random.Random(len(done) + 7)
        try:
            nb, log = nv.add_phone_cars(b, [i])
        except money.SaveError as e:
            if str(e) in ('phone_full', 'no_street_vehicle', 'layout_changed'):
                continue
            check(False, '%s on %s: added' % (i, os.path.basename(path)), e)
            done.add(i)
            continue
        v, a = byid[i], log['vehicles'][0]
        ne, ns, *_ = money._load(nb)
        recs = records(ns[money._sec(ne, nv.SEC_VEH)])
        blob = recs.get(a['key'])
        t, reg = table(ns[money._sec(ne, nv.SEC_INV)])
        r = len(old_t['item'])
        # 1.2.7 (Save Garage POLICE TRUNKS 1.59.1): a police configuration gets its model's trunk row, as the plain car
        from sgx import garage as SG
        trunk = 1 if (SG.MODELS.get(v['model']) or {}).get('trunk') in (2, 4, 6, 10) else 0
        rows = 1 + (26 if v['model_id'] == 'tempesta' else trunk)
        serials = [x & 0xffffffff for x in t['serial']]
        check(blob is not None and struct.unpack_from('<II', blob, 16) == (v['spec'], v['model']) and section1(blob) == [p for p in v['parts'] + ([nv.RIM_ADD[v['model_id']]] if v['model_id'] in nv.RIM_ADD else []) if p not in PLATE_WORDS]
              and not set(section1(blob)) & (TRACK | PLATE_WORDS),
              '%s on %s: the record names the normal spec and the model; section 1 is exactly the %d parts less the plate words (0.8.3)' % (i, os.path.basename(path), len(v['parts'])))
        check(len(t['item']) == r + 1 and t['item'][r] & 0xffffffff == v['item'] and t['preset'][r] == 0 and t['key'][r] & 0xffffffff == a['key']
              and serials.count(t['serial'][r] & 0xffffffff) == 1 and (t['serial'][r] & 0xffffffff) not in cat['configs']
              and len(reg) == len(old_reg) + rows and log['items'][1] - log['items'][0] == rows == nv.items_add(PV[i]),
              '%s: the row names the model\'s item, OriginalPresets 0, a serial of its own; Items +%d' % (i, rows))
        back, _ = nv.remove_phone_cars(nb, [a['key']])
        check(back == roundtrip(b), '%s: undo gives the original bytes back' % i)
        done.add(i)
check(done == set(PV), 'every configuration was added on some copy', sorted(set(PV) - done))

# ================================================================================================= D. rules
print('D. one per model, trials, duplicates', flush=True)
b = next(open(p, 'rb').read() for p in SAVES if 'stanierg2' not in nv.owned_ids(open(p, 'rb').read()))
# 0.8.9: two versions of one model may come together (the game's own saves hold such cars: 3 Emerus, 2 Tempestas); one version twice may not
check(raises('phone_duplicate', nv.add_phone_cars, b, ['stanierg2_pv6', 'stanierg2_pv6'])
      and nv.add_phone_cars(b, ['stanierg2_pv6', 'stanierg2_pv16'])[1]['added'] == ['stanierg2_pv6', 'stanierg2_pv16'], 'two configurations of one model in one basket go in; the same one twice: phone_duplicate')
nb, log = nv.add_phone_cars(b, ['stanierg2_pv6'])
# 0.7.7 (owner: "do both"): the same configuration again and the normal car stay phone_duplicate; another configuration of
# an owned model is no longer refused with trials on (a second car of the model, Trial) and still is with trials off
check(raises('phone_duplicate', nv.add_phone_cars, nb, ['stanierg2_pv6']) and raises('phone_duplicate', nv.add_phone_cars, nb, ['stanierg2'], allow_trials=False)
      and 'stanierg2_pv18' in nv.owned_ids(nb), 'a model the save has: the same configuration is phone_duplicate (with trials off the normal car too); it reads as owned')
check('stanierg2_pv6' in nv.owned_versions(nb) and 'stanierg2_pv17' not in nv.owned_versions(nb),
      '0.7.7: owned_versions has the configuration the save holds, not the other configurations of its model')
check(raises('phone_duplicate', nv.add_phone_cars, nb, ['stanierg2_pv17'], allow_trials=False),
      '0.7.7: trials off: another configuration of an owned model is still phone_duplicate')
nb2, log2 = nv.add_phone_cars(nb, ['stanierg2_pv17'])
check(log2['added'] == ['stanierg2_pv17'] and {'stanierg2_pv6', 'stanierg2_pv17'} <= set(nv.owned_versions(nb2))
      and nv.phone_state(nb2, 'cars')['cars'] == nv.phone_state(nb, 'cars')['cars'] + 1,
      '0.7.7: trials on: another configuration goes in as a second car of the model and reads back as itself')
check(raises('phone_duplicate', nv.add_phone_cars, nb2, ['stanierg2_pv17']), '0.7.7: and then that configuration is a duplicate')
_, secs_, *_ = money._load(b)
ents_, *_ = money._load(b)
kp, kg, sk = nv.drop_duplicates(secs_[money._sec(ents_, nv.SEC_INV)], secs_[money._sec(ents_, nv.SEC_VEH)], ['stanierg2_pv6', 'stanierg2_pv16'], [])
check(kp == [0] and [x['why'] for x in sk] == ['twice'], 'drop_duplicates drops the second configuration of a model instead')
check(raises('trial_not_allowed', nv.add_phone_cars, b, ['stanierg2_pv6'], allow_trials=False), 'trials off: trial_not_allowed')
nv._switches = lambda: {'vehicles': {'stanierg2_pv6': '2026-12-06, test'}}
nv._CAT.clear()
check(nv.add_phone_cars(b, ['stanierg2_pv6'], allow_trials=False)[1]['added'] == ['stanierg2_pv6']
      and raises('trial_not_allowed', nv.add_phone_cars, b, ['stanierg2_pv16'], allow_trials=False),
      'tested.json lists one: that one goes in with trials off, another is still refused')
nv._switches = lambda: {}
nv._CAT.clear()

# ================================================================================================= E. missing data
print('E. without the data file', flush=True)
tmp = tempfile.mkdtemp()
try:
    os.makedirs(os.path.join(tmp, 'neon'))
    shutil.copy(os.path.join(HERE, 'neon', 'vehicles.json'), os.path.join(tmp, 'neon', 'vehicles.json'))
    real_base = nv._base
    nv._base = lambda: tmp
    nv._CAT.clear()
    c2 = nv.catalog_data()
    check(c2['ok'] and not any(m.get('variant') for m in c2['offer'].values()) and set(c2['offer']) == set(cat['offer']) - set(PV)
          and not any('_pv' in k for k in c2['withheld']), 'no police_variants.json: the catalog loads as before, with no configuration')
    with open(os.path.join(tmp, 'neon', 'police_variants.json'), 'w') as f:
        f.write('{"variants": [{"model_id": "stanierg2"}]')
    nv._CAT.clear()
    c3 = nv.catalog_data()
    check(c3['ok'] and not any(m.get('variant') for m in c3['offer'].values()), 'a damaged file: the same')
    d = json.loads(json.dumps(DATA))
    d['variants'][6]['parts'].append(0x3a402c7e)            # a tracker word slipped in
    d['variants'][7]['item'] ^= 1                           # a wrong item
    json.dump(d, open(os.path.join(tmp, 'neon', 'police_variants.json'), 'w'))
    nv._CAT.clear()
    c4 = nv.catalog_data()
    bad = {'%s_pv%d' % (d['variants'][k]['model_id'], d['variants'][k]['config']) for k in (6, 7)}
    check(all(c4['withheld'].get(x) == 'police_variant' and x not in c4['offer'] for x in bad)
          and len([m for m in c4['offer'].values() if m.get('variant')]) == 16 and not bad & set(c4['alias']),     # 0.8.9: 18 offered (2 are their unique car), less these 2
          'a configuration with a tracker word or a wrong item is withheld (police_variant), the rest still offered')
finally:
    nv._base = real_base
    nv._CAT.clear()
    shutil.rmtree(tmp, ignore_errors=True)

nv._switches = REAL_SWITCHES
nv._CAT.clear()
print('%d passed, %d failed' % (len(PASSED), len(FAILED)))
sys.exit(1 if FAILED else 0)
