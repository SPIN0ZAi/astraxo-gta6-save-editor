"""Offline test of engine/neon_catalog.py: the 0.4.0 catalog (page data), the picture lookup behind
GET /neon/pictures/<file>, the credit pages, the picture pins and sizes, and the credit promises of
engine/neon/NOTICE.md and the two CREDITS.txt files. No PS5, no network, no ports, no saves written.

  python engine/test_neon_catalog.py

The tampering checks run on a scratch copy of engine/neon in <work copy>/testdata/catalog/scratch/, removed at the end.
It reads, when present: the guns topic's game kits (testdata/weapons/gun_kits_pc.json) and one of its save copies
(testdata/weapons/save01.dat), and Neon Tide's own folder for the provenance check; each part is SKIPPED without them.
Prints every FAIL, then the PASS and FAIL counts; exits 0 only when every check passed.
"""
import gzip, hashlib, inspect, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import neon_catalog as nc

WORK = os.path.dirname(HERE)
NEON = os.path.join(HERE, 'neon')
SCRATCH = os.path.join(WORK, 'testdata', 'catalog', 'scratch')
PINS = os.path.join(HERE, nc.PINS_FILE)
UNLOCKS = os.path.join(HERE, 'unlocks.json')
PC_KITS = os.path.join(WORK, 'testdata', 'weapons', 'gun_kits_pc.json')    # guns topic: derive_game_kits, 137 saves
SAVE = os.path.join(WORK, 'testdata', 'weapons', 'save01.dat')              # guns topic: a decrypted save copy
NT = os.path.join(os.path.dirname(WORK), 'neon-tide-0.5.18')                 # Neon Tide 0.5.18 (assets/)
NT_EXTRA = os.path.join(os.path.dirname(WORK), 'gta6-save-editor-main', 'tools', 'neon_extra', 'vehicles')
NT_WEXTRA = os.path.join(os.path.dirname(WORK), 'gta6-save-editor-main', 'tools', 'neon_extra', 'weapons')   # 40 GTABase (3 arcade guns) + 3 GTA Wiki + 33 six.mics.dev extras
WIKI_WEAPONS = ('weapons/special_flaregun_default.webp', 'weapons/special_stungun_default.webp', 'weapons/tool_detector_default.webp')   # 2026-12-05: "via GTA Wiki" (owner's permission)
MICS_WEAPONS = tuple('weapons/%s.webp' % w for w in (     # 2026-12-05: "via six.mics.dev" (Mic Scripts' permission)
    'launched_rpg_homing', 'melee_bat_metal', 'melee_cleaver_01a', 'melee_crowbar_01a', 'melee_hammer_01a', 'melee_hammer_03a',
    'melee_hammerlady_01', 'melee_knife_chef_01a', 'melee_knife_fillet', 'melee_knife_vegetable_01a', 'melee_machete_default',
    'melee_mallethammer_01a', 'melee_pipe_01a', 'melee_shovel_01a', 'melee_shovel_02a', 'melee_sledgehammer_01a', 'melee_spade_01a',
    'melee_spade_02a', 'melee_spanner_04a', 'melee_toolhammer_02a', 'melee_torquewrench_01a', 'melee_wrench_01a', 'melee_wrench_01b',
    'sports_american_football_default', 'sports_american_football_mini', 'sports_basketball_default', 'sports_flying_disc_default',
    'sports_golf_putter_default', 'sports_tennis_racket_default', 'sports_volleyball_default', 'tool_binoculars_hightech',
    'tool_flashlight_default', 'tool_fuelcan_default'))
WLABEL = lambda n: 'via GTA Wiki' if n in WIKI_WEAPONS else 'via six.mics.dev' if n in MICS_WEAPONS else '(c) GTABase.com'
# sha256 over the sorted lines '<name> <sha256 of its bytes>' of the 397 reviewed pictures (engine/neon_catalog_pins.json,
# re-proven from Neon Tide's sources by provenance() on 2026-12-01; 2026-12-05: + 25 GTABase weapon pictures from
# tools/neon_extra/weapons (41 there), and every weapon picture remade with one neat look (neon_catalog._weapon_look), each
# looked at, re-proven the same way; + 3 GTA Wiki weapon pictures, the same way; + 29 six.mics.dev weapon renders and 4
# GTABase ones replaced by theirs, Brass Knuckles turned to lie flat, the same way; + the 3 arcade guns showing their normal
# gun's GTABase picture). Change it only together with a reviewed --pin.
PINNED_DIGEST = 'eedabd3bfd361a29e2a9f685f4bd1d136066a554330f9f8efba387a45b63a242'
PASSED, FAILED, SKIPPED = [], [], []


def check(ok, name):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('FAIL', name)


def _stopped(kind, exc, tb):
    """A crash is a failure too: show it, then the counts (the exit code stays 1)."""
    import traceback
    traceback.print_exception(kind, exc, tb)
    FAILED.append('stopped early: %r' % exc)
    print('FAIL the test stopped early: %r' % exc)
    print('PASS %d  FAIL %d' % (len(PASSED), len(FAILED)))


sys.excepthook = _stopped


def jload(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def rbytes(path):
    with open(path, 'rb') as f:
        return f.read()


def wbytes(path, data):
    with open(path, 'wb') as f:
        f.write(data)


def find(rows, keycol, query):
    """The page's search: the words of the query, normalised, each one inside the item's key."""
    words = nc.norm(query).split()
    return [r for r in rows if all(w in r[keycol] for w in words)]


V = jload(os.path.join(NEON, 'vehicles.json'))
WP = jload(os.path.join(NEON, 'weapons.json'))
GA = jload(os.path.join(NEON, 'garments.json'))
PR = jload(os.path.join(NEON, 'outfit_presets.json'))
WINDEX = jload(os.path.join(NEON, 'pictures', 'weapons', 'index.json'))
MODELS = {m['id']: m for m in V['models']}
BUILD = [m for m in V['models'] if m['buildable']]

# The exact counts below are those of the data with nothing tested yet and no game-written gun kits. engine/tested.json
# and engine/gun_kits.json may appear while the 0.4.0 work goes on, so N reads neither (paths that do not exist); D is
# the module's default, with whatever is there.
NO_TESTED = os.path.join(SCRATCH, 'no-such-tested.json')
NO_KITS = os.path.join(SCRATCH, 'no-such-gun-kits.json')
N = nc.Neon(tested=NO_TESTED, gun_kits=NO_KITS)
C = N.catalog()
CB = N.catalog_bytes()
D = nc.Neon()
DB = D.catalog_bytes()
for f in ('tested.json', 'gun_kits.json'):
    if os.path.exists(os.path.join(HERE, f)):
        print('NOTE engine/%s exists: the module default differs from the counts checked here' % f)

# ================= 1. loading, version, shape =================
check(N.ok() and C['ok'] is True and C['format'] == nc.FORMAT == 2, 'the data loads (format 2)')
check(re.fullmatch(r'[0-9a-f]{8}', N.version()) is not None and C['version'] == N.version(), 'version: 8 hex digits')
check(C['credits'] == [None, 'via GTA Wiki', 'via XenoKing', '(c) GTABase.com', 'via six.mics.dev'], 'credits legend')
check(C['route'] == 'neon/pictures/' and nc.ROUTE == '/neon/pictures/', 'route given to the page without "/"')
check(list(C) == ['format', 'ok', 'version', 'route', 'credits', 'vehicles', 'weapons', 'garments', 'presets',
                  'counts'], 'top-level keys and their order')
S = N.summary()
check(S == {'ok': True, 'version': N.version(), 'vehicles': 194, 'weapons': 114, 'garments': 2699, 'presets': 50},
      'summary() for /api/state: %s' % S)

VE, WE, GE, PE = C['vehicles'], C['weapons'], C['garments'], C['presets']
GR = VE['garage']
for sec, rows, cols in (('vehicles', VE['items'], VE['cols']), ('garage', GR['items'], GR['cols']),
                        ('weapons', WE['items'], WE['cols']), ('garments', GE['items'][0] + GE['items'][1], GE['cols']),
                        ('presets', PE['items'][0] + PE['items'][1], PE['cols'])):
    check(rows and all(len(r) == len(cols) for r in rows), '%s: every row has the %d columns' % (sec, len(cols)))
for sec, legends in (('vehicles', ('groups', 'classes', 'makers', 'trials')),
                     ('weapons', ('kinds', 'kitSources', 'slots', 'parts', 'trials')),
                     ('garments', ('groups', 'types', 'cuts')), ('presets', ('trials',))):
    for leg in legends:
        check(C[sec][leg][0] is None and None not in C[sec][leg][1:], '%s.%s: index 0 is null, only there' % (sec, leg))


def in_range(rows, col, legend):
    return all(0 <= r[col] < len(legend) for r in rows)


vc = {c: i for i, c in enumerate(VE['cols'])}
gc = {c: i for i, c in enumerate(GR['cols'])}
wc = {c: i for i, c in enumerate(WE['cols'])}
check(in_range(VE['items'], vc['maker'], VE['makers']) and in_range(VE['items'], vc['cls'], VE['classes'])
      and in_range(VE['items'], vc['trial'], VE['trials']) and in_range(VE['items'], vc['credit'], C['credits'])
      and in_range(GR['items'], gc['credit'], C['credits']), 'vehicles: every index points into its legend')
check(in_range(WE['items'], wc['kind'], WE['kinds'])
      and all(len(r[wc['kit']]) == 2 and all(0 <= x < len(WE['kitSources']) for x in r[wc['kit']]) for r in WE['items'])
      and all(len(r[wc['trial']]) == 2 and all(0 <= x < len(WE['trials']) for x in r[wc['trial']]) for r in WE['items'])
      and all(len(r[wc['parts']]) == 2 for r in WE['items'])
      and all(0 <= s[1] < len(WE['slots']) and all(0 <= o[1] < len(WE['parts']) for o in s[3])
              for r in WE['items'] for plist in r[wc['parts']] for s in plist),
      'weapons: every index points into its legend; kit, trial and parts hold [Lucia, Jason]')
check(all(1 <= r[0] < len(GE['types']) and 0 <= r[3] < len(GE['cuts']) and 1 <= r[4] < len(GE['groups'])
          for rows in GE['items'] for r in rows), 'garments: every index points into its legend')
check(all(1 <= c[2] < len(VE['groups']) for c in VE['classes'][1:]), 'vehicles: every class points to a group')

# ================= 2. counts (what the data holds) =================
VC = C['counts']['vehicles']
check(VC['items'] == 194 == len(BUILD) and len(VE['items']) == 194, 'vehicles: the 194 buildable models')
check(sorted(r[0] for r in VE['items']) == sorted(m['id'] for m in BUILD), 'vehicles: exactly the buildable ids')
check(VC['pictures'] == 193 and VC['credits'] == {'via GTA Wiki': 150, 'via XenoKing': 43},
      'vehicles: 193 pictures, 150 via GTA Wiki + 43 via XenoKing (%s)' % VC)
check([r[0] for r in VE['items'] if not r[vc['pic']]] == ['pulsebike'], 'vehicles: only pulsebike has no picture')
check(VC['trials'] == {'aircraft': 18, 'police': 2, 'shared': 51, 'untried': 10} and VC['trial'] == 81,
      'vehicles: 81 trials = 18 aircraft + 2 police + 51 shared + 10 untried (%s)' % VC['trials'])
T = {r[0]: VE['trials'][r[vc['trial']]] for r in VE['items']}
check(T['montagne_police'] == 'police' and T['riot'] == 'police' and T['polmav'] == 'aircraft'
      and T['tempesta'] == 'shared' and T['apc'] == 'untried' and T['akane'] is None,
      'vehicles: trial reasons (montagne_police police, riot police, polmav aircraft, tempesta shared, apc untried)')
check(all((T[m['id']] is None) == (m['build']['sure'] and not m['police_built']) for m in BUILD),
      'vehicles: no badge exactly when the build is sure and not police-built')
check(sum(1 for m in BUILD if not m['build']['sure']) == 80, 'vehicles: Neon Tide\'s own rule gives 80 (not sure)')
WC = C['counts']['weapons']
check(WC['items'] == 114 and WC['pictures'] == 109 and WC['credits'] == {'(c) GTABase.com': 73, 'via GTA Wiki': 3, 'via six.mics.dev': 33},
      'weapons: 114, 109 pictures: 73 (c) GTABase.com, 3 via GTA Wiki, 33 via six.mics.dev')
check(WC['trial'] == [30, 30] and WC['noKit'] == [48, 48] and WC['gameKits'] is False
      and {k: v for k, v in WC['kits'].items() if v != [0, 0]} == {'seen': [36, 36], 'trial': [30, 30]},
      'weapons without game kits (the fallback of the writer): per character 30 kit trials, 48 without a kit, 36 seen '
      '(%s)' % WC)
check(WC['finishes'] == 128 and WC['finishesHidden'] == 2 and WC['finishTrials'] == 128,
      'weapons: 128 finishes offered (2 paid-edition hidden), all trials')
fin_names = {f[1] for r in WE['items'] for f in r[wc['finishes']]}
check('Duval Signature ES9' not in fin_names and 'Caminos Signature K17' not in fin_names,
      'weapons: the paid-edition finishes are not offered')
check([r[1] for r in WE['items'] if r[0] == 'autorifle_assault_default'] == ['Kozlov KZ-59']
      and not any(r[0].startswith('weaponspec_') for r in WE['items']), 'weapons: ids without weaponspec_, real names')
variants = sorted((r[1], r[2]) for r in WE['items'] if r[2])
check(len(variants) == 13 and ('Claw Hammer', 3) in variants and all(r[2] == 0 for r in WE['items']
                                                                    if r[1] not in {v[0] for v in variants}),
      'weapons: the 13 same-name weapons get a variant number, the others 0')
check([k[0] for k in WE['kinds'][1:]] == ['pistol', 'revolver', 'smg', 'assault', 'sporting', 'tactical', 'shotgun',
                                          'sniper', 'mg', 'thrown', 'launcher', 'melee', 'tool', 'sports', 'other']
      and WE['kinds'][-1] == ['other', 'Other', 4], 'weapons: kinds as categories, Unarmed + Weapon = Other 4')
GC = C['counts']['garments']
check(GC == {'items': 2699, 'who': [1865, 834], 'types': 160, 'groups': 13, 'trial': 0, 'withheld': 0},
      'garments: 2699 (Lucia 1865, Jason 834), 160 types, 13 groups (%s)' % GC)
check(GE['body'] == ['fr1', 'mr1'] and GE['who'] == ['Lucia', 'Jason'], 'garments: bodies fr1 / mr1')
codes = {x['code'] for x in GA['garments']}
built = set()
for who, rows in enumerate(GE['items']):
    for r in rows:
        built.add(GE['code'].format(type=GE['types'][r[0]][0], body=GE['body'][who], style=r[1], colour=r[2]))
check(built == codes and len(built) == 2699, 'garments: the code rule rebuilds every garment\'s code (the id)')
import money                                # our save code: its joaat() names every item in a save
check(all(money.joaat('garment_s01_' + x['code']) == x['item'] for x in GA['garments']),
      'garments: item = money.joaat("garment_s01_" + code) for all 2699, so rows need no item id')
by_code = {x['code']: x for x in GA['garments']}
ok_rows = True
for who, rows in enumerate(GE['items']):
    for r in rows:
        x = by_code[GE['code'].format(type=GE['types'][r[0]][0], body=GE['body'][who], style=r[1], colour=r[2])]
        ok_rows &= (GE['types'][r[0]][1] == x['name'] and GE['cuts'][r[3]] == x['cut']
                    and GE['groups'][r[4]][1] == x['group'] and nc.WHO[who] == x['character'])
check(ok_rows, 'garments: every row\'s name, cut, group and character match garments.json')
PC = C['counts']['presets']
check(PC == {'items': 50, 'who': [24, 26], 'named': 37, 'bodySetsLeftOut': 6, 'trial': 50},
      'presets: 50 offered (Lucia 24, Jason 26), 6 body sets left out, all trials (%s)' % PC)
offered = sorted(r[0] for rows in PE['items'] for r in rows)
check(sorted(set(range(56)) - set(offered)) == [0, 2, 4, 27, 29, 31], 'presets: body sets = 0, 2, 4, 27, 29, 31')
check(all(len(p['kits']) <= 60 for p in PR['presets']), 'presets: each at most 60 kits (outfit_max)')

# ================= 3. categories: groups and their sub-categories from the class data =================
groups = {g['name']: g['classes'] for g in V['catalog_groups'] if g['classes']}
check([g[1] for g in VE['groups'][1:]] == ['Cars', 'Bikes', 'Aircraft', 'Emergency', 'Military', 'Work', 'Police'],
      'vehicles: Neon Tide\'s groups in its order (ui.rs CATALOG_GROUPS, minus All)')
check({g[1]: g[2] for g in VE['groups'][1:]} == {'Cars': 140, 'Bikes': 22, 'Aircraft': 17, 'Emergency': 4,
                                                 'Military': 4, 'Work': 6, 'Police': 1}, 'vehicles: group counts')
cls_count = {}
for m in BUILD:
    cls_count[m['class']] = cls_count.get(m['class'], 0) + 1
check({c[1]: c[3] for c in VE['classes'][1:]} == cls_count, 'vehicles: sub-categories = the classes, with counts')
check(all(c[1] in groups[VE['groups'][c[2]][1]] for c in VE['classes'][1:]), 'vehicles: each class in its group')
check(all(MODELS[r[0]]['class'] == VE['classes'][r[vc['cls']]][1] for r in VE['items']), 'vehicles: item classes')
check(all(m['class_src'] == 'durtyfree' for m in BUILD), 'vehicles: every class comes from the class data (durtyfree)')
check([c[0] for c in VE['classes'][1:12]] == ['super', 'sports', 'sportsclassic', 'muscle', 'coupe', 'sedan', 'compact',
                                              'suv', 'offroad', 'pickup', 'van'], 'vehicles: class order (car chips)')
check(sum(c[4] for c in VE['classes'][1:]) == 81 and sum(g[3] for g in VE['groups'][1:]) == 81,
      'vehicles: trial counts per class and per group add up to 81')

# ================= 4. credits: every picture carries its label =================
pics = [(VE['picdir'] + r[vc['pic']], C['credits'][r[vc['credit']]], r[0]) for r in VE['items'] if r[vc['pic']]]
pics += [(WE['picdir'] + r[wc['pic']], C['credits'][r[wc['credit']]], r[0]) for r in WE['items'] if r[wc['pic']]]
check(len(pics) == 302, 'catalog: 302 pictures (193 vehicles + 109 weapons)')
gpics = [(VE['picdir'] + r[gc['pic']], C['credits'][r[gc['credit']]], r[gc['id']]) for r in GR['items'] if r[gc['pic']]]
lacking = [p for p in pics + gpics if p[1] not in nc.LABELS]
check(not lacking, 'credits: every picture in the catalog has a credit label (lacking: %s)' % lacking[:5])
check(all(r[vc['credit']] == 0 for r in VE['items'] if not r[vc['pic']]) and
      all(r[wc['credit']] == 0 for r in WE['items'] if not r[wc['pic']]) and
      all(r[gc['credit']] == 0 for r in GR['items'] if not r[gc['pic']]), 'credits: no label without a picture')
check(all(lbl == MODELS[i]['picture_credit'] for n, lbl, i in pics + gpics if n.startswith('vehicles/')),
      'credits: each vehicle label is the data\'s picture_credit')
check(all(lbl == WLABEL(n) for n, lbl, i in pics if n.startswith('weapons/'))
      and sum(1 for n, lbl, i in pics if n in WIKI_WEAPONS) == 3 and sum(1 for n, lbl, i in pics if n in MICS_WEAPONS) == 33,
      'credits: weapons GTABase, but the 3 GTA Wiki ones via GTA Wiki and the 33 six.mics.dev ones via six.mics.dev')
src_label = {'gtawiki': 'via GTA Wiki', 'xenoking': 'via XenoKing'}
check(all(lbl == src_label[MODELS[i]['picture_source']] for n, lbl, i in pics + gpics if n.startswith('vehicles/')),
      'credits: each vehicle label matches the picture\'s source')
raw_lack = [(m['id'], p.get('kind', 'model')) for m in V['models'] for p in [m] + m['service']
            if p['picture'] and p['picture_credit'] not in ('via GTA Wiki', 'via XenoKing')]
raw_lack += [k for k in WINDEX if not os.path.isfile(os.path.join(NEON, 'pictures', 'weapons', k + '.webp'))]
raw_lack += [f for f in os.listdir(os.path.join(NEON, 'pictures', 'weapons'))
             if f.endswith('.webp') and f[:-5] not in WINDEX]
check(not raw_lack, 'credits (read straight from the data): every picture has its label (%s)' % raw_lack[:5])
CR = N.credited()
AL = N.allowed()
check(len(CR) == 397 and all(v in nc.LABELS for v in CR.values()), 'credited: 397 pictures, each with a label')
on_disk = sorted('%s/%s' % (s, f) for s in ('vehicles', 'weapons') for f in os.listdir(os.path.join(NEON, 'pictures', s))
                 if f.endswith('.webp'))
check(on_disk == sorted(CR), 'credited: exactly the picture files on disk (none withheld, none unnamed)')
check(all(n in AL and AL[n] == lbl for n, lbl, _ in pics + gpics), 'allowlist: every catalog picture can be served')
check(N.problems() == [], 'problems(): none (%s)' % N.problems()[:3])
check(b'http' not in CB and b'://' not in CB and b'www.' not in CB, 'catalog: no http text (link targets stay engine-side)')
check(not re.search(rb'[<>]', CB), 'catalog: no < or > anywhere')

# ================= 4b. finding 8: the route serves exactly the pictures some page row labels =================
labelled = {}
for n, lbl, _ in pics + gpics:
    labelled[n] = lbl
POLICE_OWN = {'vehicles/bison1800_police.webp': 'via GTA Wiki', 'vehicles/buffalo6_police.webp': 'via GTA Wiki',
              'vehicles/tempesta_police.webp': 'via GTA Wiki'}   # 2026-12-02: the phone list's police versions' own pictures
labelled.update(POLICE_OWN)
LEARNED_OWN = {'vehicles/chavosxs.webp': 'via GTA Wiki', 'vehicles/dominatorbuggy.webp': 'via GTA Wiki', 'vehicles/enduro.webp': 'via XenoKing',
               'vehicles/montagne.webp': 'via GTA Wiki', 'vehicles/paragon.webp': 'via XenoKing', 'vehicles/ruiner.webp': 'via GTA Wiki',
               'vehicles/windsor2.webp': 'via GTA Wiki'}    # 2026-12-02: the 7 phone-list models built from the owner's saves
check(all(labelled.get(k, v) == v for k, v in LEARNED_OWN.items()) and len(set(LEARNED_OWN) - set(labelled)) == 4,
      'served: 3 of the 7 learned models\' pictures were already Garage copies rows, with the same label')
labelled.update(LEARNED_OWN)
check(AL == labelled and len(AL) == 316, 'served = exactly the pictures a page row labels, with that label (316 = 193 '
                                         'phone list + 7 Garage copies only + 109 weapons + 3 police versions + 4 learned models; %d)' % len(AL))
check(all(CR[n] == lbl for n, lbl in AL.items()), 'served: each label is the credited label')
unshown = sorted(set(CR) - set(AL))
check(len(unshown) == 81 and 'vehicles/buffalo_police.webp' in unshown and 'vehicles/montagne_police.webp' not in unshown
      and not (set(POLICE_OWN) | set(LEARNED_OWN)) & set(unshown)
      and all(N.picture(n) is None and N.credit_page(n) is None for n in unshown),
      'credited pictures no page row labels (81: police builds, models not offered) are not served')
GC_ROWS = {r[gc['model']]: r for r in GR['items']}
garage_cars = jload(UNLOCKS)['cars']
check(len(GR['items']) == len(garage_cars) == 42 and [r[gc['i']] for r in GR['items']] == list(range(42))
      and [r[gc['model']] for r in GR['items']] == [c['model'] for c in garage_cars],
      'garage: one row per Garage copies car (unlocks.json cars), in its order')
only_garage = ['chavosxs', 'infernus2', 'jugular', 'paragon', 'windsor2']
check(all(GC_ROWS[m][gc['pic']] == m + '.webp' and N.picture('vehicles/%s.webp' % m) is not None
          and C['credits'][GC_ROWS[m][gc['credit']]] == MODELS[m]['picture_credit'] for m in only_garage),
      'garage: the 5 Garage copies cars without a phone row get their photo, served with their label')
UNNAMED = {'car_76a6c58c': 'jet2', 'car_2d22fa8d': 'bison900', 'car_e569d872': 'brigade', 'car_3c1d32da': 'stockade',
           'car_629d02cc': 'mambagt', 'car_8c75e61f': 'duster2', 'car_fc4e8c1a': 'vitello', 'car_e2d35a72': 'blade500',
           'car_29975587': 'cometretro', 'car_609e6002': 'mallard', 'car_97f01789': 'lazer', 'car_c4132b34': 'valkyrie'}
check({m: GC_ROWS[m][gc['id']] for m in UNNAMED} == UNNAMED
      and all(GC_ROWS[m][gc['name']] == nc.Neon._vname(MODELS[i]) for m, i in UNNAMED.items()),
      'garage: the 12 "Unnamed car" entries are found by their item (build or spec item) and get Neon Tide\'s names')
check(all((money.joaat('vehiclespec_%s_base_spec_item' % i) == c['item'] or MODELS[i]['build'].get('item') == c['item'])
          for c in garage_cars if c['model'] in UNNAMED for i in [UNNAMED[c['model']]]),
      'garage: each of the 12 items is that model\'s build item or joaat("vehiclespec_<id>_base_spec_item")')
check(VC['garage'] == {'items': 42, 'models': 42, 'pictures': 42}, 'garage: 42 cars, 42 models found, 42 photos')

# ================= 5. deterministic and small; catalog() hands out copies (finding 5) =================
check(N.catalog_bytes() == CB and nc.Neon(tested=NO_TESTED, gun_kits=NO_KITS).catalog_bytes() == CB
      and nc.Neon().catalog_bytes() == DB, 'deterministic: the same bytes when built again')
code = ('import sys,hashlib; sys.path.insert(0, %r); import neon_catalog as nc; b = nc.catalog_bytes(); '
        'sys.stdout.write(hashlib.sha256(b).hexdigest() + " " + str("PIL" in sys.modules) + " " '
        '+ str(any(p.rstrip("/\\\\").endswith("neon") for p in sys.path)))' % HERE)
outs = []
for seed in ('1', '2', '987654'):
    r = subprocess.run([sys.executable, '-c', code], cwd=HERE, capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, PYTHONHASHSEED=seed))
    outs.append(r.stdout.strip())
want = '%s False False' % hashlib.sha256(DB).hexdigest()
check(outs == [want] * 3, 'deterministic: same sha256 under 3 hash seeds; Pillow not imported; neon not on sys.path')
sizes = {k or 'all': len(N.catalog_bytes(k)) for k in (None,) + nc.KINDS}
gz = {k: len(gzip.compress(N.catalog_bytes(None if k == 'all' else k), 9, mtime=0)) for k in sizes}
check(sizes['all'] <= 160000 and sizes['vehicles'] <= 26000 and sizes['weapons'] <= 60000
      and sizes['garments'] <= 60000 and sizes['presets'] <= 5000, 'size within budget: %s' % sizes)
check(all(len(N.catalog_bytes(k)) < sizes['all'] for k in nc.KINDS), 'size: one kind alone is smaller than all')
check(json.loads(N.catalog_bytes('vehicles'))['vehicles'] == VE, 'catalog(kind) gives the same section')
try:
    N.catalog('cars')
    check(False, 'catalog(unknown kind) refused')
except ValueError:
    check(True, 'catalog(unknown kind) refused')
before = N.catalog_bytes('vehicles')
c1 = N.catalog('vehicles')
c1['vehicles']['items'][0].append(True)     # an owned flag for one save, as a caller might add it
dict(c1)['vehicles']['items'][1].append(True)
c1['ok'] = 'changed'
c1['vehicles']['garage']['items'].clear()
c2 = N.catalog('vehicles')
check(N.catalog_bytes('vehicles') == before and c2 is not c1 and c2['ok'] is True
      and c2['vehicles']['items'][0] == VE['items'][0] and len(c2['vehicles']['garage']['items']) == 42,
      'catalog(): a caller changing the dict it got changes nothing for later callers (deep copy)')
c3 = N.catalog()
c3['vehicles']['items'][0].append(True)
check(N.catalog_bytes() == CB and N.catalog() == C, 'catalog(None): the same')
nc.reload()
m1 = nc.catalog('weapons')
m1['weapons']['items'][0][wc['finishes']].append(['ffffffff', 'x', 0])
check(nc.catalog('weapons') != m1 and nc.catalog_bytes('weapons') == D.catalog_bytes('weapons'),
      'module catalog(): a copy too')

# ================= 6. search keys =================
allkeys = [r[vc['key']] for r in VE['items']] + [r[wc['key']] for r in WE['items']] + \
          [t[2] for t in GE['types'][1:]] + [r[5] for rows in PE['items'] for r in rows]
check(all(re.fullmatch(r'([a-z0-9]+( [a-z0-9]+)*)?', k) for k in allkeys), 'keys: only a-z, 0-9 and single spaces')
check(all(len(k.split()) == len(set(k.split())) for k in allkeys), 'keys: each word once')
check(all(set(nc.norm(r[1]).split()) <= set(r[vc['key']].split()) and set(nc.norm(r[0]).split()) <=
          set(r[vc['key']].split()) for r in VE['items']), 'keys: vehicle keys hold the name and id words')
check(all(set(nc.norm(VE['classes'][r[vc['cls']]][1]).split()) <= set(r[vc['key']].split()) for r in VE['items']),
      'keys: vehicle keys hold the class words')
check(nc.norm("'95 Grotti Cheetah") == '95 grotti cheetah' and nc.norm('Übermacht FCR 1000') == 'ubermacht fcr 1000'
      and nc.norm('KZ-59') == 'kz 59' and nc.norm(None) == '', 'norm(): punctuation, accents, case')
ids = lambda rows: {r[0] for r in rows}
check('cheetah2' in ids(find(VE['items'], vc['key'], 'GROTTI')), "search: 'GROTTI' finds cheetah2")
check('cheetah2' in ids(find(VE['items'], vc['key'], "'95")), "search: \"'95\" finds cheetah2")
heli = find(VE['items'], vc['key'], 'helicopter')
check('polmav' in ids(heli) and len(heli) == 9, "search: 'helicopter' finds the 9 helicopters, polmav too")
ub = find(VE['items'], vc['key'], 'Übermacht')
check(ub and all(VE['makers'][r[vc['maker']]] == 'Übermacht' for r in ub), "search: 'Übermacht' (accent) works")
check(find(VE['items'], vc['key'], 'zzz') == [], "search: 'zzz' finds nothing")
both = find(VE['items'], vc['key'], 'grotti cheetah')
check('cheetah2' in ids(both) and len(both) < len(find(VE['items'], vc['key'], 'grotti'))
      and all('grotti' in r[vc['key']] and 'cheetah' in r[vc['key']] for r in both), 'search: words are ANDed')
check('autorifle_assault_default' in ids(find(WE['items'], wc['key'], 'KZ-59')), "search: 'KZ-59' finds the KZ-59")
check(len(find(WE['items'], wc['key'], 'assault rifle')) == 7, "search: 'assault rifle' finds the 7")
sneak = [t for t in GE['types'][1:] if all(w in t[2] for w in nc.norm('sneakers').split())]
check(sneak and all('sneakers' in t[2] for t in sneak), "search: 'sneakers' finds type rows (%d)" % len(sneak))
dive = [r for rows in PE['items'] for r in rows if 'diving' in r[5]]
check(len(dive) == 5, "search: 'diving' finds the 5 diving presets (%d)" % len(dive))

# ================= 7. order (Neon Tide ui.rs fn catalog: by name, leading non-letters ignored) =================
check([r[0] for r in VE['items']] == [m['id'] for m in sorted(BUILD, key=lambda m: (nc._sort_name(m['name']),
                                                                                       m['id']))],
      'order: vehicles by name without the leading year')
check(nc._sort_name("'95 Grotti Cheetah") == 'grotti cheetah' and nc._sort_name('Übermacht APOC') == 'ubermacht apoc',
      'order: sort name helper')

# ================= 8. picture(): the safe lookup =================
p = N.picture('vehicles/akane.webp')
check(p is not None and p.ctype == 'image/webp' and p.size == len(p.data) and p.data[:4] == b'RIFF'
      and p.data[8:12] == b'WEBP', 'picture: akane served as image/webp')
if p is None:                               # stand-in, so the checks below still run (and fail) on broken data
    p = nc.Picture('vehicles/akane.webp', b'', 'none', -1, '')
served = os.path.join(NEON, 'pictures', 'vehicles', 'akane.webp')
check(p.size == os.path.getsize(served) and p.data == rbytes(served), 'picture: right bytes and size')
check(re.fullmatch(r'"[0-9a-f]{16}"', p.etag) is not None and p.etag[1:17] == hashlib.sha256(p.data).hexdigest()[:16],
      'picture: ETag = first 16 hex of sha256')
check(list(inspect.signature(nc.Neon.picture).parameters) == ['self', 'name'] and nc.Picture._fields ==
      ('name', 'data', 'ctype', 'size', 'etag') and list(inspect.signature(nc.picture).parameters) == ['name'],
      'picture: no small argument; it reads pictures/ only (finding 1)')
check(dict(nc.headers(p)) == {'Content-Type': 'image/webp', 'Content-Length': str(p.size),
                              'Cache-Control': 'private, max-age=31536000, immutable', 'ETag': p.etag,
                              'X-Content-Type-Options': 'nosniff'}, 'headers(): type, length, cache, ETag, nosniff')
w = N.picture('weapons/autorifle_assault_default.webp')
check(w is not None and w.ctype == 'image/webp', 'picture: a weapon picture')
check(all(N.picture(n) is not None for n in AL), 'picture: all 241 served pictures are served')
check(all((N.picture(n) or p).size <= nc.PIC_MAX for n in AL), 'picture: none above PIC_MAX')
NASTY = ['../app.py', '..\\app.py', 'vehicles/../vehicles/akane.webp', 'vehicles/./akane.webp', '/vehicles/akane.webp',
         'vehicles//akane.webp', 'C:/Windows/win.ini', 'C:\\Windows\\win.ini', 'c:vehicles/akane.webp',
         '\\\\server\\share\\akane.webp', '//server/share/akane.webp', 'vehicles\\akane.webp',
         'vehicles/akane.webp::$DATA', 'vehicles/akane.webp:zone', 'vehicles/AKANE.webp', 'Vehicles/akane.webp',
         'vehicles/akane.WEBP', 'vehicles/akane.webp ', ' vehicles/akane.webp', 'vehicles/akane.webp.',
         'vehicles/akane.webp\x00', 'vehicles/akane\x00.webp', 'vehicles/akane', 'vehicles/akane.png', 'vehicles/akane.jpg',
         'vehicles/akane.webp/', 'vehicles/akane.webp/..', 'vehicles/con.webp', 'vehicles/nul.webp', 'vehicles/aux.webp',
         'vehicles/%2e%2e/akane.webp', 'vehicles%2fakane.webp', 'vehicles/akane%2ewebp', 'pictures/vehicles/akane.webp',
         'CREDITS.txt', 'weapons/CREDITS.txt', 'weapons/index.json', 'vehicles/bison4.webp', 'vehicles/bombora.webp',
         'vehicles/pulsebike.webp', 'vehicles/nosuchcar.webp', 'weapons/weaponspec_autorifle_assault_default.webp',
         'weapons/akane.webp', 'vehicles/autorifle_assault_default.webp', 'neon_catalog.py', '../neon_catalog.py',
         'weapons/../../neon_catalog.py', 'vehicles/' + 'a' * 49 + '.webp', 'x' * 5000, '', '.', '..',
         'vehicles/ａkane.webp', 'vehicles/akane\u200b.webp', 'vehicles/akane\u2215x.webp', 'vehicles/akane.webp\n',
         'vehicles/\u0430kane.webp', 'vehicles/akane.webp?v=1', 'vehicles/akane.webp#x', '~/akane.webp',
         '$HOME/akane.webp', 'vehicles/*.webp', 'vehicles/akan?.webp', 'vehicles/ak"ane.webp', 'vehicles/akane.webp;',
         'vehicles/buffalo_police.webp', '../pictures-small/vehicles/akane.webp', 'pictures-small/vehicles/akane.webp']
bad = [n for n in NASTY if N.picture(n) is not None]
check(not bad, 'picture: %d nasty names refused (%s)' % (len(NASTY), bad))
check(all(N.picture(x) is None for x in (None, 123, b'vehicles/akane.webp', ['vehicles/akane.webp'], {'a': 1})),
      'picture: non-text names refused')
check(N.picture_for_path('/neon/pictures/vehicles/akane.webp') is not None and
      N.picture_for_path('/neon/pictures/vehicles/akane.webp?v=%s' % N.version()) is not None and
      N.picture_for_path('/neon/pictures/weapons/autorifle_assault_default.webp?x=../../x') is not None,
      'picture_for_path: the route with or without ?v=')
NASTY_PATHS = ['/neon/pictures/../engine/app.py', '/neon/pictures/vehicles/..%2f..%2fapp.py',
               '/neon/pictures/vehicles/akane.webp/../x', '/neon/pictures/vehicles%2fakane.webp',
               '/neon/pictures//vehicles/akane.webp', '/neon/pictures/', '/neon/picturesvehicles/akane.webp',
               '/NEON/pictures/vehicles/akane.webp', '/neon/pic/v/akane.webp', '/pic/v/akane.webp',
               '/neon/pictures/CREDITS.txt', '/neon/pictures/weapons/index.json', '/neon/pictures/vehicles/akane.webp#x',
               '/neon/pictures/vehicles/akane.webp\\..\\x', '/neon/pictures/%2e%2e/%2e%2e/app.py', 'neon/pictures/x',
               '/neon/pictures/vehicles/AKANE.webp', '/neon/pictures/vehicles/akane.webp::$DATA', '', '?', None, 5,
               '/neon/pictures-small/vehicles/akane.webp']
badp = [x for x in NASTY_PATHS if N.picture_for_path(x) is not None]
check(not badp, 'picture_for_path: %d nasty paths refused (%s)' % (len(NASTY_PATHS), badp))
nc.reload()
check(nc.picture('vehicles/akane.webp') is not None and nc.catalog_bytes() == DB and nc.ok()
      and nc.picture_for_path('/neon/pictures/vehicles/akane.webp') and nc.summary() == D.summary()
      and nc.problems() == [] and nc.version() == D.version() and nc.allowed() == D.allowed()
      and nc.credited() == D.credited(), 'module functions use the default engine/neon')
catalog_pics_ok = all(N.picture(n) is not None for n, _, _ in pics + gpics)
check(catalog_pics_ok, 'every picture the catalog names is served')

# ================= 9. credit pages (engine-side) =================
check(N.credit_page('vehicles/akane.webp') == 'https://gta.wiki/w/File:Akane-GTAVI-FrontQuarter.png',
      'credit_page: akane opens its GTA Wiki File: page')
check(N.credit_page('vehicles/blista2.webp') == "https://gta.wiki/w/File:Donnie'sBlista1985-GTAVI-FrontQuarter.png",
      'credit_page: a page name with an apostrophe is allowed')
check(N.credit_page('weapons/autorifle_assault_default.webp') == 'https://www.gtabase.com/gta-6/weapons/assault-rifle',
      'credit_page: a weapon opens its GTABase page')
check(N.credit_page('vehicles/emerus.webp') is None, 'credit_page: XenoKing has no page (XENOKING_PAGE None)')
check(all(N.credit_page(n) is None for n in ('vehicles/pulsebike.webp', '../x', 'vehicles/bison4.webp', None, 7,
                                             'vehicles/AKANE.webp', 'https://gta.wiki/w/File:x.png')),
      'credit_page: no page for unknown, withheld or nasty names')
pages = {n: N.credit_page(n) for n in AL}
wiki = [n for n, l in AL.items() if l == 'via GTA Wiki']
check(len(wiki) == 163 and sum(1 for n in wiki if n.startswith('vehicles/')) == 160 and sorted(n for n in wiki if n.startswith('weapons/')) == sorted(WIKI_WEAPONS)
      and sum(1 for l in AL.values() if l == 'via XenoKing') == 47
      and all(pages[n] and nc.PAGE_RULES['via GTA Wiki'].fullmatch(pages[n]) for n in wiki),
      'credit_page: all 163 served GTA Wiki pictures (160 vehicles, 3 weapons) have a valid File: page (the link back); 47 XenoKing served')
check(all(pages[n] and nc.PAGE_RULES['(c) GTABase.com'].fullmatch(pages[n]) for n, l in AL.items()
          if l == '(c) GTABase.com'), 'credit_page: all 73 GTABase weapon pictures have a valid GTABase page')
ARCADE = {'pistol_fiftycal': 'pistol_fiftycal_default', 'shotgun_assault': 'shotgun_assault_default', 'autorifle_special': 'autorifle_special_default'}
check(all(AL.get('weapons/%s_arcade_topdown.webp' % k) == '(c) GTABase.com' and pages['weapons/%s_arcade_topdown.webp' % k] == pages['weapons/%s.webp' % v]
          and N.picture('weapons/%s_arcade_topdown.webp' % k).data == N.picture('weapons/%s.webp' % v).data for k, v in ARCADE.items()),
      'arcade guns: the same GTABase picture, page and label as their normal gun')
check(sorted(n for n, l in AL.items() if l == 'via six.mics.dev') == sorted(MICS_WEAPONS)
      and all(pages[n] and nc.PAGE_RULES['via six.mics.dev'].fullmatch(pages[n]) for n in MICS_WEAPONS),
      'credit_page: all 33 six.mics.dev weapon pictures have a valid six.mics.dev model page')
rows5 = {l.split('\t')[0]: l.split('\t')[4] for l in open(os.path.join(NEON, 'pictures', 'CREDITS.txt'),
                                                            encoding='utf-8').read().splitlines()
         if l.split('\t')[0].endswith('.webp') and len(l.split('\t')) == 5}
check(len(rows5) == 219 and all(nc.PAGE_RULES['via GTA Wiki'].fullmatch(v) for v in rows5.values())
      and all(N._pictures()['good']['vehicles/' + k]['page'] == v for k, v in rows5.items()),
      'credits: all 219 GTA Wiki pictures keep a valid File: page (served or not)')
old = nc.XENOKING_PAGE
nc.XENOKING_PAGE = 'https://www.xenoverse2saveeditor.fun/'
xn = nc.Neon()
check(xn.credit_page('vehicles/emerus.webp') == 'https://www.xenoverse2saveeditor.fun/', 'credit_page: XenoKing on')
nc.XENOKING_PAGE = 'https://evil.example/'
check(nc.Neon().credit_page('vehicles/emerus.webp') is None, 'credit_page: a XenoKing page off the rule is refused')
nc.XENOKING_PAGE = old

# ================= 10. picture sizes and pins (findings 1, 3, 4) =================
M = N.measure()
orig_total = sum(r[1] for r in M)
check(len(M) == 397 and orig_total == 2569054, 'sizes: 397 pictures, %d bytes' % orig_total)
check(all(r[2] and r[2] <= 360 and r[3] for r in M), 'sizes: every original at most 360 px wide')
check(nc.webp_size(rbytes(os.path.join(NEON, 'pictures', 'vehicles', 'akane.webp'))[:64]) == (360, 202) and
      nc.webp_size(b'GIF89a' + b'\0' * 40) == (None, None), 'webp_size(): header parse')
check(not os.path.exists(os.path.join(NEON, 'pictures-small')), 'pictures-small: gone from engine/neon (finding 1)')
PINDOC = jload(PINS)
pinned = PINDOC['pictures']
disk = {}
for name in sorted(pinned):
    path = os.path.join(NEON, 'pictures', *name.split('/'))
    disk[name] = hashlib.sha256(rbytes(path)).hexdigest() if os.path.isfile(path) else None
moved = [n for n in pinned if pinned[n]['sha256'] != disk[n] or pinned[n]['bytes'] != (len(rbytes(os.path.join(
    NEON, 'pictures', *n.split('/')))) if disk[n] else None)]
check(len(pinned) == 397 and not moved, 'pins: each of the 397 files has the bytes its pin names (%s)' % moved[:5])
digest = hashlib.sha256('\n'.join('%s %s' % (n, disk[n]) for n in sorted(disk)).encode()).hexdigest()
check(digest == PINNED_DIGEST, 'pins: the 397 per-file sha256 equal the reviewed set pinned in this test (%s)' % digest)
check(sorted(pinned) == sorted(CR) and all(pinned[n]['label'] == CR[n] for n in CR),
      'pins: exactly the credited pictures, with their labels')
check(nc.pin_doc(N) == PINDOC, 'pins: the pins file is exactly what --pin gives for the data now')
check(all(pinned[n]['row'].split('\t')[0] == n.split('/')[1] for n in pinned)
      and all(pinned[n]['row'].split('\t')[1] == n.split('/')[1][:-5] for n in pinned if n.startswith('vehicles/')),
      'pins: each pinned credit row is the row of that picture and names its model')
try:
    import PIL
    have_pil = PIL.__version__.startswith('13.0.')
except ImportError:
    have_pil = False
if have_pil and os.path.isdir(os.path.join(NT, 'assets', 'vehicles')) and os.path.isdir(NT_EXTRA):
    prov = nc.provenance(NT, NT_EXTRA, N, wextra=NT_WEXTRA)
    off = {k: v for k, v in prov.items() if v != 'ok'}
    check(len(prov) == 397 and not off, 'provenance: all 397 pictures re-encode byte for byte from the same-named '
                                        'source, and each credit page is that source\'s own line (%s)' % list(off.items())[:3])
    nt_polmav = os.path.join(NT, 'assets', 'vehicles', 'polmav.jpg')
    check(os.path.isfile(nt_polmav) and nc._encode(nt_polmav, 360, 72) != rbytes(os.path.join(
        NEON, 'pictures', 'vehicles', 'polmav.webp')), 'provenance: polmav is not Neon Tide\'s withheld speedboat picture')
else:
    SKIPPED.append('provenance: needs Pillow 13.0.x and %s' % NT)

# ================= 11. the credit promises of NOTICE.md and the CREDITS.txt files =================
notice = open(os.path.join(NEON, 'NOTICE.md'), encoding='utf-8').read()
vcred = open(os.path.join(NEON, 'pictures', 'CREDITS.txt'), encoding='utf-8').read()
wcred = open(os.path.join(NEON, 'pictures', 'weapons', 'CREDITS.txt'), encoding='utf-8').read()
check('visible **"via GTA Wiki"** label' in notice and 'visible **"via XenoKing"** label' in notice,
      'NOTICE.md promises the two vehicle labels (the catalog gives them)')
check('a "via GTA Wiki" label' in vcred and 'a "via XenoKing" label' in vcred, 'CREDITS.txt promises the same labels')
check('Every picture is shown with a "(c) GTABase.com" label' in wcred, 'weapons/CREDITS.txt promises its label')
rows5l = [l.split('\t') for l in vcred.splitlines() if l.split('\t')[0].endswith('.webp') and len(l.split('\t')) == 5]
rows4l = [l.split('\t') for l in vcred.splitlines() if l.split('\t')[0].endswith('.webp') and len(l.split('\t')) == 4]
check(len(rows5l) == 219 and len(rows4l) == 69, 'CREDITS.txt: 219 GTA Wiki rows with a page, 69 XenoKing rows')
check(MODELS['bison4']['picture'] is None and MODELS['bombora']['picture'] is None
      and not os.path.exists(os.path.join(NEON, 'pictures', 'vehicles', 'bison4.webp'))
      and not os.path.exists(os.path.join(NEON, 'pictures', 'vehicles', 'bombora.webp')),
      'withheld pictures (bison4, bombora) are absent')
check(MODELS['polmav']['picture_source'] == 'gtawiki' and AL.get('vehicles/polmav.webp') == 'via GTA Wiki',
      'polmav shows the GTA Wiki picture, labelled')
check('(c) Rockstar Games' in vcred and '(c) Rockstar Games' in wcred and 'Rockstar Games' in notice,
      'the Rockstar line is in every credits file (the About view shows it)')
six = {v.get(f) for m in V['models'] for v in m['special_versions'] for f in ('name', 'description')
       if v.get(f + '_src') == 'sixstarmods' and v.get(f)}


def strings(o, into):
    if isinstance(o, str):
        into.add(o)
    elif isinstance(o, list):
        for x in o:
            strings(x, into)
    elif isinstance(o, dict):
        for x in o.values():
            strings(x, into)
    return into


cat_strings = strings(C, set())
# 0.6.4: the SixStarMods texts left the data (special versions: 0), so there were none to compare and the check failed
# for that alone. Now every text of theirs at any depth of the car entries (a field whose <field>_src is sixstarmods) is
# checked, and with none left there must be no special version at all
def their_texts(o, into):
    if isinstance(o, dict):
        for k, x in o.items():
            if isinstance(x, str) and x and o.get(k + '_src') == 'sixstarmods':
                into.add(x)
            their_texts(x, into)
    elif isinstance(o, list):
        for x in o:
            their_texts(x, into)
    return into


theirs = their_texts(V['models'], set())
check(six <= theirs and not (theirs & cat_strings) and (bool(six) or not any(m.get('special_versions') for m in V['models'])),
      'no SixStarMods text in the catalog (%d of their strings checked%s)' % (len(theirs), '' if six else '; no special version left'))
# OnlyMoisties: shipped by the owner's decision; with the switch off, no name column holds one of their names, and no
# garment code (each code is tagged 'community|onlymoisties': the stricter counts) can be read or rebuilt (finding 6)
nc.SHIP_ONLYMOISTIES = False
FN = nc.Neon(tested=NO_TESTED, gun_kits=NO_KITS)
FC = FN.catalog()
nc.SHIP_ONLYMOISTIES = True
om = lambda src: 'onlymoisties' in (src or '')
fv, fw, fg = FC['vehicles'], FC['weapons'], FC['garments']
left = []                                   # row by row: the same words may come from a free source on another row
for r in fv['items']:
    m = MODELS[r[0]]
    if om(m['name_src']) and r[1] == m['name'] and r[1] not in (m['label'], m['id']):
        left.append(r[0])
    if om(m['maker_src']) and fv['makers'][r[2]] is not None:
        left.append(r[0] + ' maker')
for r in fv['garage']['items']:
    m = MODELS.get(r[2])
    if m and om(m['name_src']) and r[3] == m['name'] and r[3] not in (m['label'], m['id']):
        left.append('garage ' + r[2])
wsrc = {x['id'][len('weaponspec_'):]: x for x in WP['weapons']}
for r in fw['items']:
    x = wsrc[r[0]]
    if om(x['name_src']) and r[1] != nc._id_words(r[0]):
        left.append(r[0])
    fins = {nc._hex(f['kit']): f for y in WP['weapons'] for f in y['finishes']}   # a finish may move to another gun
    left += ['%s finish %s' % (r[0], f[0]) for f in r[wc['finishes']] if om(fins[f[0]]['name_src'])
             and f[1] == fins[f[0]]['name']]
tsrc = {t['code']: t for t in GA['types']}
left += [t[0] for t in fg['types'][1:] if om(tsrc[t[0]]['name_src']) and t[1] != t[0]]
n_om = sum(1 for m in BUILD if om(m['name_src'])) + sum(1 for x in WP['weapons'] if om(x['name_src']))
# allcars (2026-12-16): every vehicle name is now the game's own text (name_src 'game', tools/vehicle_names.py), so
# OnlyMoisties names are left in the guns (85) only; the check that none of them ships with the switch off stays
check(n_om > 80 and not left, 'switch SHIP_ONLYMOISTIES=False: no OnlyMoisties name or maker left (%s)' % left[:5])
check(FC['counts']['vehicles']['items'] == 194 and FC['counts']['weapons']['items'] == 114
      and FN.version() != N.version(), 'switch: same cars and guns, new version')
om_codes = {x['code'] for x in GA['garments'] if om(x['code_src'])}
om_codes |= {x['type'] for x in GA['garments'] if om(x['code_src'])} | {x['body'] for x in GA['garments']}
f_strings = strings(FC, set())
check(len(om_codes) > 2800 and not (om_codes & f_strings),
      'switch off: no garment code, type code or body code anywhere in the catalog (%d checked)' % len(om_codes))
check(fg['items'] == [[], []] and fg['code'] is None and fg['types'] == [None] and fg['body'] == [None, None]
      and fg['cuts'] == [None] and FC['counts']['garments']['withheld'] == 2699 and FC['counts']['garments']['items'] == 0,
      'switch off: the garments section is empty (2699 withheld), so no code can be rebuilt')
om_words = set()
for m in V['models']:
    om_words |= {m[k] for k in ('name', 'maker') if m.get(k) and om(m.get(k + '_src')) and m[k] not in (m['label'], m['id'])}
for x in WP['weapons']:
    om_words |= {f['name'] for f in x['finishes'] if om(f.get('name_src'))}
    if om(x['name_src']) and x['name'] != nc._id_words(nc._short(x['id'])):
        om_words.add(x['name'])
om_words |= {t['name'] for t in GA['types'] if om(t['name_src'])} | {x['name'] for x in GA['garments'] if om(x['name_src'])}
free = {m[k] for m in V['models'] for k in ('name', 'label', 'maker') if m.get(k) and not om(m.get(k + '_src'))}
free |= {x['name'] for x in WP['weapons'] if not om(x['name_src'])} | {nc._id_words(nc._short(x['id'])) for x in WP['weapons']}
free |= {x[k] for x in PR['presets'] for k in ('name', 'detail') if x.get(k) and not om(x.get(k + '_src'))}  # Neon Tide's
check(not ((om_words - free) & f_strings) and len(om_words - free) > 250,     # allcars: no vehicle names among them now
      'switch off: no OnlyMoisties-tagged text at all in the catalog (%d strings)' % len(om_words - free))
check(FC['counts']['presets']['items'] == 50 and FC['counts']['garments']['groups'] == 13,
      'switch off: presets (Neon Tide\'s own words) and garment groups still listed')
nc.POLICE_TRIAL = False
check(nc.Neon(tested=NO_TESTED, gun_kits=NO_KITS).catalog()['counts']['vehicles']['trials'] ==
      {'aircraft': 18, 'police': 0, 'shared': 51, 'untried': 11}, 'switch POLICE_TRIAL=False: 80 trials')
nc.POLICE_TRIAL = True
nc.OFFER_BODY_SETS = True
check(nc.Neon(tested=NO_TESTED, gun_kits=NO_KITS).catalog('presets')['counts']['presets']['items'] == 56,
      'switch OFFER_BODY_SETS=True: 56 presets')
nc.OFFER_BODY_SETS = False
old_q = nc.SMALL_QUALITY, nc.SMALL_WIDTH
nc.SMALL_QUALITY, nc.SMALL_WIDTH = 50, 200
check(nc.Neon(tested=NO_TESTED, gun_kits=NO_KITS).version() == N.version(), 'version(): the small-copy settings are '
                                                                           'not part of it (nothing serves copies)')
nc.SMALL_QUALITY, nc.SMALL_WIDTH = old_q

# ================= 12. guns: one rule with the writer (finding 2) =================
# The writer (engine/neon_weapons.py) owns the kit and trial rules and its evidence (gun_kits.json); its rules and data
# keep improving, so these checks compare the catalog with what the writer says at run time instead of pinning counts.
import neon_weapons as nw


def writer_view(kits_doc, tested_doc=None):
    """What the writer says for every gun and character: neon_weapons.offer's rules for a gun the character does not
    have (kit_for, part_options, finishes_of, tested_data), without a save."""
    gk, td = nw.game_kits(kits_doc or {}), nw.tested_data(tested_doc or {})
    out = {}
    for ww in nw.catalog()['weapons'].values():
        for nth in (0, 1):
            kit = nw.kit_for(ww, nth, gk)
            stock = {s: p for p, s in (kit['parts'] if kit else [])}
            parts = {}
            for slot, opts in nw.part_options(ww, nth, gk).items():
                o = {'%08x' % p: bool(v['trial'] and p not in td['parts'] and (ww['hash'], p) not in td['weapon_parts'])
                     for p, v in opts.items() if p != stock.get(slot)}
                if o:
                    parts['%08x' % slot] = ('%08x' % stock[slot] if slot in stock else None, o)
            fins = {'%08x' % k: (k not in td['finishes'], bool(f.get('game'))) for k, f in nw.finishes_of(ww, gk).items()}
            src = kit['source'] if kit else None
            out[(ww['short'], nth)] = (src, src if kit and kit['trial'] and ww['hash'] not in td['kits'] else None,
                                       parts, fins)
    return out


def catalog_view(neon):
    cw = neon.catalog('weapons')['weapons']
    out = {}
    for r in cw['items']:
        for nth in (0, 1):
            parts = {s[0]: (s[2], {o[0]: bool(o[2]) for o in s[3]}) for s in r[wc['parts']][nth]}
            fins = {f[0]: (bool(f[2]), bool(f[3])) for f in r[wc['finishes']]}
            out[(r[0], nth)] = (cw['kitSources'][r[wc['kit']][nth]], cw['trials'][r[wc['trial']][nth]], parts, fins)
    return out


def writer_diffs(neon, kits_doc, tested_doc=None):
    """Every (gun, character) where the catalog's kit source, kit trial, stock parts, part options, part trials or
    finishes differ from the writer's."""
    a, b = catalog_view(neon), writer_view(kits_doc, tested_doc)
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def per_char(view, f):
    return [sum(f(v) for (g, n), v in view.items() if n == nth) for nth in (0, 1)]


WV0 = writer_view(None)
check(writer_diffs(N, None) == [] and len(WV0) == 228, 'guns without game kits: kit, kit trial, stock parts, part '
                                                       'options, part trials and finishes equal the writer\'s for all 114 '
                                                       'guns and both characters')
check(WC['parts'] == per_char(WV0, lambda v: sum(len(o) for st, o in v[2].values()))
      and WC['partTrials'] == per_char(WV0, lambda v: sum(sum(o.values()) for st, o in v[2].values()))
      and WC['trial'] == per_char(WV0, lambda v: v[1] is not None) and WC['finishes'] == 128,
      'guns without game kits: the counts are the writer\'s (parts %s, part trials %s)' % (WC['parts'], WC['partTrials']))
check(nc.Neon(tested=NO_TESTED, gun_kits=NO_KITS).gun_trials('nosuchgun', 0) is None and N.gun_trials('pistol_default', 2)
      is None and N.gun_trials('weaponspec_pistol_default', 0) == N.gun_trials('pistol_default', 0),
      'gun_trials(): an unknown gun or character gives None; ids with or without weaponspec_')
if os.path.isfile(PC_KITS):
    PCD = jload(PC_KITS)
    K = nc.Neon(tested=NO_TESTED, gun_kits=PC_KITS)
    KW = K.catalog('weapons')['weapons']
    KC = K.catalog()['counts']['weapons']
    WVK = writer_view(PCD)
    check(writer_diffs(K, PCD) == [], 'guns with the game-written kits (testdata/weapons/gun_kits_pc.json): the catalog '
                                      'equals the writer for all 114 guns and both characters (one rule)')
    game_pairs = [k for k, v in WVK.items() if v[0] == 'game']
    check(len(game_pairs) > 90 and all(catalog_view(K)[k][1] is None for k in game_pairs) and KC['gameKits'] is True,
          'guns: no gun the writer builds from a kit the game wrote for that character carries a Trial badge (%d)'
          % len(game_pairs))
    nt_trial = [r[0] for r in WE['items'] if WE['trials'][r[wc['trial']][0]] == 'trial']
    cleared = sorted(g for g in nt_trial if all(WVK[(g, n)][0] == 'game' for n in (0, 1)))
    check(len(nt_trial) == 30 and len(cleared) >= 20 and all(KW['trials'][next(r for r in KW['items'] if r[0] == g)[
          wc['trial']][n]] is None for g in cleared for n in (0, 1)),
          'guns: %d of Neon Tide\'s 30 trial kits have game-written kits, so no Trial badge (the finding: 26 with the '
          'earlier writer)' % len(cleared))
    knives = ('melee_knife_combat', 'melee_knife_survival', 'melee_knife_switchblade')
    check(all(WVK[(w, n)][0] is not None and catalog_view(K)[(w, n)][0] == WVK[(w, n)][0] for w in knives for n in (0, 1))
          and all(WV0[(w, 0)][0] is None for w in knives),
          'guns: the 3 knives get the kit the writer builds them with (none without game kits)')
    differ = sorted(g for g, n in WVK if n == 0 and WVK[(g, 0)][2] != WVK[(g, 1)][2])
    check(differ and all(catalog_view(K)[(g, n)][2] == WVK[(g, n)][2] for g in differ for n in (0, 1)),
          'guns: per character part lists where the game wrote different kits for Lucia and Jason (%d guns, e.g. %s)'
          % (len(differ), differ[:2]))
    krow = {r[0]: r for r in KW['items']}
    g1 = sorted(g for (g, n) in game_pairs if n == 1)[0]
    gt = K.gun_trials('weaponspec_' + g1, 1)
    check(gt == {'kit': 'game', 'trial': None, 'parts': {(s[0], o[0]) for s in krow[g1][wc['parts']][1] for o in s[3]
                                                         if o[2]},
                 'finishes': {f[0] for f in krow[g1][wc['finishes']] if f[2]}},
          'gun_trials(): the row\'s flags, for job_patch (%s)' % g1)
    # a gun whose game kit was written for one character only: the other gets 'game_other', a trial source
    one = json.loads(json.dumps(PCD))
    wid1 = next(w for w, e in sorted(one['weapons'].items()) if all(
        (e.get('kits') or {}).get(n, {}).get('source', 'game') == 'game' for n in ('0', '1'))
        and set(e.get('kits') or {}) == {'0', '1'})
    one['weapons'][wid1]['kits'].pop('1')
    os.makedirs(SCRATCH, exist_ok=True)
    onep = os.path.join(SCRATCH, 'gun_kits_one.json')
    with open(onep, 'w', encoding='utf-8') as f:
        json.dump(one, f)
    O = nc.Neon(tested=NO_TESTED, gun_kits=onep)
    check(writer_diffs(O, one) == [] and O.gun_trials(wid1, 1)['kit'] == 'game_other'
          and O.gun_trials(wid1, 1)['trial'] == 'game_other' and O.gun_trials(wid1, 0)['trial'] is None
          and 'game_other' in nw.TRIAL_SOURCES,
          'guns: a kit the game wrote only for the other character is game_other, badged Trial (%s)' % wid1)
    # a part Neon Tide never saw that the game-written kits show on that gun: no longer a trial, as for the writer
    pw, ps, pp = next((r[0], s[0], o[0]) for r in KW['items'] for s in r[wc['parts']][0] for o in s[3] if o[2])
    seen = json.loads(json.dumps(PCD))
    e = seen['weapons'].setdefault('weaponspec_' + pw, {'kits': {}, 'parts': [], 'finishes': []})
    e['parts'] = sorted(e.get('parts', []) + [[ps, pp]])
    with open(onep, 'w', encoding='utf-8') as f:
        json.dump(seen, f)
    O = nc.Neon(tested=NO_TESTED, gun_kits=onep)
    check(writer_diffs(O, seen) == [] and (ps, pp) in K.gun_trials(pw, 0)['parts']
          and (ps, pp) not in O.gun_trials(pw, 0)['parts'],
          'guns: a part the game-written kits show on that gun is no longer a trial (the writer\'s part_options rule)')
    with open(onep, 'w', encoding='utf-8') as f:
        f.write('{"weapons": [1, 2')
    B = nc.Neon(tested=NO_TESTED, gun_kits=onep)
    check(B.catalog()['counts']['weapons'] == WC and any('gun_kits.json is broken' in x for x in B.problems()),
          'guns: a broken gun_kits.json is reported and guns use Neon Tide\'s kits, as the writer does')
    with open(onep, 'w', encoding='utf-8') as f:
        json.dump({'weapons': {wid1: {'kits': {'0': {'kit': 'not hex'}}}}}, f)
    B = nc.Neon(tested=NO_TESTED, gun_kits=onep)
    check(B.ok() and B.catalog()['counts']['weapons'] == WC and any('gun_kits.json is malformed' in x
                                                                    for x in B.problems()),
          'guns: a malformed gun_kits.json (valid JSON) is reported and guns use Neon Tide\'s kits, as the writer does')
    if os.path.isfile(SAVE):
        sb = rbytes(SAVE)
        offdiff, n_cmp = [], 0
        for nth in (0, 1):
            for x in nw.offer(sb, nth, PCD, {})['weapons']:
                r = krow[x['id']]
                if x['owned']:
                    continue
                n_cmp += 1
                got = [{'slot': s[0], 'name': KW['slots'][s[1]], 'stock': s[2],
                        'options': sorted([o[0], KW['parts'][o[1]], bool(o[2])] for o in s[3])}
                       for s in r[wc['parts']][nth]]
                exp = [{'slot': s['slot'], 'name': s['name'], 'stock': s['stock'],
                        'options': sorted([o['id'], o['name'], o['trial']] for o in s['options'])} for s in x['parts']]
                gf = sorted([f[0], f[1], bool(f[2]), bool(f[3])] for f in r[wc['finishes']]) if x['kit'] else []
                ef = sorted([f['id'], f['name'], f['trial'], f.get('game', False)] for f in x['finishes'])
                if x['kit'] != KW['kitSources'][r[wc['kit']][nth]] or got != exp or gf != ef or \
                        x.get('kitTrial', bool(r[wc['trial']][nth])) != bool(r[wc['trial']][nth]):
                    offdiff.append((x['id'], nth))
        check(n_cmp > 150 and not offdiff, 'guns: for every gun a real save\'s character lacks (%d), the writer\'s own '
                                           'offer() gives exactly the catalog\'s kit, kit trial, parts and finishes (%s)'
              % (n_cmp, offdiff[:3]))
    else:
        SKIPPED.append('offer() cross-check: no %s' % SAVE)
else:
    SKIPPED.append('game kits: no %s' % PC_KITS)

# ================= 13. tampering, on a scratch copy of engine/neon =================
if os.path.exists(SCRATCH):
    shutil.rmtree(SCRATCH)
os.makedirs(SCRATCH)
ROOT = os.path.join(SCRATCH, 'neon')
shutil.copytree(NEON, ROOT)
TPIC = os.path.join(ROOT, 'pictures')
TSM = os.path.join(ROOT, 'pictures-small')
TPINS = os.path.join(SCRATCH, nc.PINS_FILE)
shutil.copyfile(PINS, TPINS)
PINS_RAW = rbytes(TPINS)
TV = os.path.join(TPIC, 'vehicles')


def fresh(**kw):
    a = dict(tested=NO_TESTED, gun_kits=NO_KITS, unlocks=UNLOCKS, pins=TPINS)
    a.update(kw)
    return nc.Neon(ROOT, **a)


def why(neon, name):
    return [x for x in neon.problems() if name in x]


try:
    check(fresh().catalog_bytes() == CB, 'scratch copy: the same catalog bytes in another folder')
    # tested.json clears trials; a broken one changes nothing
    tj = os.path.join(SCRATCH, 'tested.json')
    kit_trial = next(r[0] for r in WE['items'] if r[wc['trial']][0])
    some_finish = WE['items'][0][wc['finishes']][0][0] if WE['items'][0][wc['finishes']] else next(
        r[wc['finishes']][0][0] for r in WE['items'] if r[wc['finishes']])
    a_part = next((r[0], s[0], o[0]) for r in WE['items'] for s in r[wc['parts']][0] for o in s[3] if o[2])
    with open(tj, 'w', encoding='utf-8') as f:
        json.dump({'vehicles': {'tempesta': '2026-12-05 owner PS5'}, 'kits': {kit_trial: 'x'},
                   'finishes': [some_finish], 'presets': {'3': 'x'}, 'parts': {'%s:%s' % (a_part[0], a_part[2]): 'x'}}, f)
    tc = fresh(tested=tj).catalog()
    tv = {r[0]: r[tc['vehicles']['cols'].index('trial')] for r in tc['vehicles']['items']}
    check(tv['tempesta'] == 0 and tc['counts']['vehicles']['trial'] == 80, 'tested.json: tempesta has no badge')
    row0 = {r[0]: r for r in WE['items']}
    part_was = [sum(1 for s in row0[a_part[0]][wc['parts']][i] for o in s[3] if o[0] == a_part[2] and o[2]) for i in (0, 1)]
    fin_was = sum(1 for r in WE['items'] for f in r[wc['finishes']] if f[0] == some_finish and f[2])
    check(tc['counts']['weapons']['trial'] == [29, 29] and part_was[0] == 1 and fin_was >= 1
          and tc['counts']['weapons']['partTrials'] == [WC['partTrials'][i] - part_was[i] for i in (0, 1)]
          and tc['counts']['weapons']['finishTrials'] == 128 - fin_was and tc['counts']['presets']['trial'] == 49,
          'tested.json: a kit, a part, a finish and preset 3 cleared, for both characters')
    check(writer_diffs(fresh(tested=tj), None, jload(tj)) == [],
          'tested.json: the cleared gun flags equal the writer\'s (neon_weapons.tested_data)')
    gtt = fresh(tested=tj).gun_trials(kit_trial, 0)
    check(gtt['trial'] is None and (a_part[1], a_part[2]) not in fresh(tested=tj).gun_trials(a_part[0], 0)['parts']
          and some_finish not in fresh(tested=tj).gun_trials(WE['items'][0][0], 0)['finishes'],
          'tested.json: gun_trials() follows the cleared flags')
    check(fresh(tested=tj).version() != N.version(), 'tested.json changes the version')
    open(tj, 'w').write('{broken')
    check(fresh(tested=tj).catalog()['counts'] == C['counts'], 'tested.json broken: every trial stays')
    os.remove(tj)

    # a picture whose bytes are not WebP; one too big (each fails closed and is reported)
    good = rbytes(os.path.join(TV, 'akane.webp'))
    buc = rbytes(os.path.join(TV, 'buccaneer.webp'))
    wbytes(os.path.join(TV, 'akane.webp'), b'<html>not a picture</html>' + b'\0' * 64)
    fn = fresh()
    check(fn.picture('vehicles/akane.webp') is None and why(fn, 'akane.webp is not a WEBP'),
          'tamper: bytes that are not WebP are refused and reported')
    big = good[:4] + (nc.PIC_MAX + 100).to_bytes(4, 'little') + good[8:] + b'\0' * (nc.PIC_MAX + 100)
    wbytes(os.path.join(TV, 'akane.webp'), big)
    fn = fresh()
    check(fn.picture('vehicles/akane.webp') is None and why(fn, 'above'), 'tamper: a file above PIC_MAX is refused')
    wbytes(os.path.join(TV, 'akane.webp'), good)
    # finding 1: a stale pictures-small folder (another source's picture under akane's name, and a withheld file) is
    # never read, and problems() names it, because the build would ship it
    os.makedirs(os.path.join(TSM, 'vehicles'))
    wbytes(os.path.join(TSM, 'vehicles', 'akane.webp'), buc)
    wbytes(os.path.join(TSM, 'vehicles', 'bison4.webp'), good)
    fn = fresh()
    t = fn.picture('vehicles/akane.webp')
    check(t is not None and t.data == good and fn.picture('vehicles/bison4.webp') is None,
          'tamper: a stale pictures-small copy is never served: akane keeps its own bytes; bison4 there is not served')
    pr = fn.problems()
    check(any('pictures-small exists' in x for x in pr) and any('pictures-small/vehicles/bison4.webp' in x for x in pr)
          and any('pictures-small/vehicles/akane.webp' in x for x in pr),
          'tamper: problems() names the pictures-small folder and each picture file in it (they would ship)')
    shutil.rmtree(TSM)
    # a planted (withheld) picture: never served, and problems() names it
    shutil.copyfile(os.path.join(TV, 'akane.webp'), os.path.join(TV, 'bison4.webp'))
    fn = fresh()
    check(fn.picture('vehicles/bison4.webp') is None and any('bison4.webp' in x for x in fn.problems()),
          'tamper: a withheld picture on disk is not served and is reported')
    os.remove(os.path.join(TV, 'bison4.webp'))
    wbytes(os.path.join(ROOT, 'stray.png'), b'\x89PNG\r\n\x1a\n')
    check(any('stray.png' in x for x in fresh().problems()), 'tamper: any picture file anywhere in engine/neon that is '
                                                              'not credited is reported')
    os.remove(os.path.join(ROOT, 'stray.png'))
    # a directory junction that leads out of the folder is not followed
    outside = os.path.join(SCRATCH, 'outside')
    shutil.copytree(os.path.join(TPIC, 'weapons'), os.path.join(outside, 'weapons'))
    os.rename(os.path.join(TPIC, 'weapons'), os.path.join(SCRATCH, 'weapons-moved'))
    junction = os.path.join(TPIC, 'weapons')
    made = False
    try:
        import _winapi
        _winapi.CreateJunction(os.path.join(outside, 'weapons'), junction)
        made = True
    except (ImportError, OSError, AttributeError):
        try:
            os.symlink(os.path.join(outside, 'weapons'), junction, target_is_directory=True)
            made = True
        except OSError:
            SKIPPED.append('junction / symlink check: cannot make a link here')
    if made:
        fn = fresh()
        check(fn.picture('weapons/autorifle_assault_default.webp') is None
              and 'weapons/autorifle_assault_default.webp' not in fn.credited()
              and not any(r[wc['pic']] for r in fn.catalog('weapons')['weapons']['items'])
              and why(fn, 'leads out of pictures/'),
              'tamper: a picture behind a junction out of the folder is refused, not listed, and reported')
        os.rmdir(junction)                  # removes the link only
    os.rename(os.path.join(SCRATCH, 'weapons-moved'), os.path.join(TPIC, 'weapons'))
    check(fresh().picture('weapons/autorifle_assault_default.webp') is not None, 'junction removed')

    # a model whose picture lost its label: not served, no label in the catalog, and reported (the test would FAIL)
    vj = os.path.join(ROOT, 'vehicles.json')
    raw = rbytes(vj)
    vd = json.loads(raw)
    next(m for m in vd['models'] if m['id'] == 'akane')['picture_credit'] = None
    next(m for m in vd['models'] if m['id'] == 'buccaneer')['picture_credit'] = 'via GTA Wiki'   # wrong source
    open(vj, 'w', encoding='utf-8').write(json.dumps(vd))
    fn = fresh()
    fc = fn.catalog()
    row = {r[0]: r for r in fc['vehicles']['items']}
    pr = fn.problems()
    check(row['akane'][4] is None and row['akane'][5] == 0 and fn.picture('vehicles/akane.webp') is None
          and any('akane' in x and 'no credit label' in x for x in pr), 'tamper: a picture without a label is dropped')
    check(row['buccaneer'][4] is None and fn.picture('vehicles/buccaneer.webp') is None
          and any('buccaneer' in x and 'does not match' in x for x in pr), 'tamper: a label off its source is dropped')
    check(fn.version() != N.version(), 'tamper: changed data changes the version')
    # finding 7 (m34): XenoKing's permission withdrawn in the data: none of its pictures is credited, listed or served
    vd = json.loads(raw)
    vd['_meta']['picture_sources']['xenoking']['taken'] = False
    open(vj, 'w', encoding='utf-8').write(json.dumps(vd))
    fn = fresh()
    fc = fn.catalog()
    xk = [n for n, l in CR.items() if l == 'via XenoKing']
    check(len(xk) == 69 and not any(l == 'via XenoKing' for l in fn.credited().values())
          and not any(l == 'via XenoKing' for l in fn.allowed().values())
          and all(fn.picture(n) is None for n in xk) and fn.picture('vehicles/akane.webp') is not None
          and not any(r[5] == 2 for r in fc['vehicles']['items'] + fc['vehicles']['garage']['items'])
          and any('not taken' in x for x in fn.problems()),
          'tamper: xenoking taken=false: no XenoKing picture credited, listed or served (checked directly)')
    # finding 7 (m28): http text that reached the catalog is reported by the build check
    vd = json.loads(raw)
    next(m for m in vd['models'] if m['id'] == 'akane')['name'] = 'Akane http://evil.example'
    open(vj, 'w', encoding='utf-8').write(json.dumps(vd))
    check('the catalog holds http text' in fresh().problems(), 'tamper: http text in the catalog is reported')
    open(vj, 'wb').write(raw)

    # finding 3: a credit row naming another model withholds the picture (d05b), in CREDITS.txt as in the pins
    cj = os.path.join(TPIC, 'CREDITS.txt')
    craw = rbytes(cj)
    assert craw.count(b'akane.webp\takane\tAkane\t') == 1
    wbytes(cj, craw.replace(b'akane.webp\takane\tAkane\t', b'akane.webp\tblista2\tBlista\t'))
    fn = fresh()
    check(fn.picture('vehicles/akane.webp') is None and 'vehicles/akane.webp' not in fn.credited()
          and why(fn, "names model 'blista2', not 'akane'"), 'tamper: a CREDITS.txt row naming another model '
                                                             'withholds the picture (row model = data id)')
    pd = nc.pin_doc(fn)
    check('vehicles/akane.webp' not in pd['pictures'] and len(pd['pictures']) == 396,
          'pin_doc(): a picture whose row names another model cannot be pinned')
    wbytes(cj, craw)
    # a credit row with a page off the GTA Wiki rule: the picture and its page are withheld
    wbytes(cj, craw.replace(b'https://gta.wiki/w/File:Akane-GTAVI-FrontQuarter.png',
                            b'https://evil.example/w/File:Akane-GTAVI-FrontQuarter.png'))
    fn = fresh()
    check(fn.credit_page('vehicles/akane.webp') is None and fn.picture('vehicles/akane.webp') is None
          and any('akane' in x for x in fn.problems()), 'tamper: a page off the rule withholds the picture')
    pdoc = json.loads(PINS_RAW)                 # even pinned with that row, the GTA Wiki rule still refuses it
    pdoc['pictures']['vehicles/akane.webp']['row'] = next(l for l in rbytes(cj).decode('utf-8').splitlines()
                                                          if l.startswith('akane.webp	'))
    with open(TPINS, 'w', encoding='utf-8') as f:
        json.dump(pdoc, f)
    fn = fresh()
    check(fn.picture('vehicles/akane.webp') is None and fn.credit_page('vehicles/akane.webp') is None
          and why(fn, 'no valid GTA Wiki file page'), 'tamper: a GTA Wiki page off the rule, pinned, is still refused')
    wbytes(TPINS, PINS_RAW)
    # CREDITS.txt gone: no vehicle picture (its credits must travel with it); weapons unaffected
    os.remove(cj)
    fn = fresh()
    check(not any(n.startswith('vehicles/') for n in fn.allowed()) and fn.picture('vehicles/akane.webp') is None
          and fn.picture('weapons/autorifle_assault_default.webp') is not None and fn.problems(),
          'tamper: without pictures/CREDITS.txt no vehicle picture is served')
    check(all(r[4] is None and r[5] == 0 for r in fn.catalog()['vehicles']['items']), 'tamper: ... and none listed')
    wbytes(cj, craw)
    # finding 3: swapped pictures (d07b, two sources; d04, the same size) fail their pins, so neither is served
    for a, b, what in (('banshee', 'cheetah2', 'two pictures of two sources swapped'),
                       ('devanity', 'shamal', 'two pictures of the same size (2,948 B) swapped')):
        pa, pb = os.path.join(TV, a + '.webp'), os.path.join(TV, b + '.webp')
        ba, bb = rbytes(pa), rbytes(pb)
        assert what.startswith('two pictures of two') or len(ba) == len(bb) == 2948
        wbytes(pa, bb)
        wbytes(pb, ba)
        fn = fresh()
        fc = fn.catalog('vehicles')['vehicles']
        rows = {r[0]: r for r in fc['items']}
        check(fn.picture('vehicles/%s.webp' % a) is None and fn.picture('vehicles/%s.webp' % b) is None
              and rows[a][4] is None and rows[b][4] is None and why(fn, 'bytes of vehicles/%s.webp differ' % a)
              and why(fn, 'bytes of vehicles/%s.webp differ' % b) and fn.version() != N.version(),
              'tamper: %s: neither is served or listed, both reported, new version' % what)
        wbytes(pa, ba)
        wbytes(pb, bb)
    # finding 3: the GTABase pages of two guns swapped in index.json AND weapons/CREDITS.txt (d06b): their pins catch it
    ij = os.path.join(TPIC, 'weapons', 'index.json')
    wj = os.path.join(TPIC, 'weapons', 'CREDITS.txt')
    iraw, wraw = rbytes(ij), rbytes(wj)
    idx = json.loads(iraw)
    pa, pb = idx['melee_bat_default']['page'], idx['melee_golfclub_default']['page']
    idx['melee_bat_default']['page'], idx['melee_golfclub_default']['page'] = pb, pa
    open(ij, 'w', encoding='utf-8').write(json.dumps(idx))
    wbytes(wj, wraw.replace(pa.encode(), b'\0').replace(pb.encode(), pa.encode()).replace(b'\0', pb.encode()))
    fn = fresh()
    check(all(fn.picture('weapons/%s.webp' % x) is None and fn.credit_page('weapons/%s.webp' % x) is None
              and why(fn, 'credit row of weapons/%s.webp changed' % x) for x in ('melee_bat_default', 'melee_golfclub_default'))
          and fn.picture('weapons/melee_baton_default.webp') is not None,
          'tamper: two guns\' pages swapped in both files: both withheld (their pinned rows), the others served')
    wbytes(ij, iraw)
    wbytes(wj, wraw)
    # weapons: the label promise removed, then one page tampered
    wbytes(wj, wraw.replace(b'"(c) GTABase.com" label', b'label'))
    fn = fresh()
    check(not any(n.startswith('weapons/') and n not in WIKI_WEAPONS + MICS_WEAPONS for n in fn.allowed()) and fn.problems()
          and all(n in fn.allowed() for n in WIKI_WEAPONS + MICS_WEAPONS),
          'tamper: without the GTABase label promise no GTABase weapon picture is served (the GTA Wiki and six.mics.dev ones keep theirs)')
    wbytes(wj, wraw.replace(b'"via GTA Wiki" label', b'label'))
    fn = fresh()
    check(not any(n in fn.allowed() for n in WIKI_WEAPONS) and fn.problems()
          and sum(1 for n in fn.allowed() if n.startswith('weapons/')) == 106,
          'tamper: without the GTA Wiki label promise none of the 3 GTA Wiki weapon pictures is served')
    wbytes(wj, wraw.replace(b'"via six.mics.dev" label', b'label'))
    fn = fresh()
    check(not any(n in fn.allowed() for n in MICS_WEAPONS) and fn.problems()
          and sum(1 for n in fn.allowed() if n.startswith('weapons/')) == 76,
          'tamper: without the six.mics.dev label promise none of the 33 six.mics.dev weapon pictures is served')
    wbytes(wj, wraw)
    idx = json.loads(iraw)
    idx['autorifle_assault_default']['page'] = 'https://evil.example/assault-rifle'
    open(ij, 'w', encoding='utf-8').write(json.dumps(idx))
    fn = fresh()
    check(fn.picture('weapons/autorifle_assault_default.webp') is None and fn.credit_page(
        'weapons/autorifle_assault_default.webp') is None and fn.picture('weapons/melee_bat_default.webp') is not None,
          'tamper: a weapon page off the rule withholds that picture only')
    # index.json and weapons/CREDITS.txt must agree on the gun's name, and the gun must be one weapons.json has
    idx = json.loads(iraw)
    idx['melee_bat_default']['name'] = 'Golf Club'
    idx['zzz_default'] = {'name': 'Zzz', 'page': 'https://www.gtabase.com/gta-6/weapons/zzz'}
    open(ij, 'w', encoding='utf-8').write(json.dumps(idx))
    wbytes(wj, wraw + b'zzz_default.webp\tZzz\thttps://www.gtabase.com/gta-6/weapons/zzz\n')
    shutil.copyfile(os.path.join(TPIC, 'weapons', 'melee_baton_default.webp'), os.path.join(TPIC, 'weapons',
                                                                                            'zzz_default.webp'))
    pdoc = json.loads(PINS_RAW)
    pdoc['pictures']['weapons/zzz_default.webp'] = dict(pdoc['pictures']['weapons/melee_baton_default.webp'],
                                                        row='zzz_default.webp\tZzz\thttps://www.gtabase.com/gta-6/weapons/zzz')
    with open(TPINS, 'w', encoding='utf-8') as f:
        json.dump(pdoc, f)
    fn = fresh()
    check(fn.picture('weapons/melee_bat_default.webp') is None and why(fn, 'name differs from its CREDITS.txt row')
          and 'weapons/zzz_default.webp' not in fn.credited() and why(fn, 'weapons.json has no weapon zzz_default')
          and why(fn, 'zzz_default.webp: a picture file that is not credited'),
          'tamper: a gun name that differs between index.json and CREDITS.txt, and a picture of no known gun, are '
          'withheld and reported')
    os.remove(os.path.join(TPIC, 'weapons', 'zzz_default.webp'))
    wbytes(TPINS, PINS_RAW)
    wbytes(wj, wraw)
    wbytes(ij, iraw)
    # finding 7 (m08): an index.json page that passes the rule but differs from its CREDITS.txt row
    idx = json.loads(iraw)
    idx['melee_bat_default']['page'] = 'https://www.gtabase.com/gta-6/weapons/golf-club'
    open(ij, 'w', encoding='utf-8').write(json.dumps(idx))
    fn = fresh()
    check(fn.picture('weapons/melee_bat_default.webp') is None and fn.credit_page('weapons/melee_bat_default.webp') is None
          and why(fn, 'page differs from its CREDITS.txt row'),
          'tamper: an index.json page on the rule but not its CREDITS.txt row withholds the picture')
    wbytes(ij, iraw)
    # finding 7 (m29): a page off the rule in both files, even with a pin made for it, is still refused by the rule
    evil = 'https://evil.example/gta-6/weapons/baseball-bat'
    idx = json.loads(iraw)
    old_page = idx['melee_bat_default']['page']
    idx['melee_bat_default']['page'] = evil
    open(ij, 'w', encoding='utf-8').write(json.dumps(idx))
    wbytes(wj, wraw.replace(old_page.encode(), evil.encode()))
    pdoc = json.loads(PINS_RAW)
    pdoc['pictures']['weapons/melee_bat_default.webp']['row'] = 'melee_bat_default.webp\tBaseball Bat\t' + evil
    with open(TPINS, 'w', encoding='utf-8') as f:
        json.dump(pdoc, f)
    fn = fresh()
    check(fn.picture('weapons/melee_bat_default.webp') is None and fn.credit_page('weapons/melee_bat_default.webp') is None
          and why(fn, 'off the GTABase rule'), 'tamper: a page off the rule, the same in both files and pinned, '
                                               'is still refused')
    wbytes(ij, iraw)
    wbytes(wj, wraw)
    wbytes(TPINS, PINS_RAW)
    # pins: a picture without a pin, a malformed pin, a missing pins file
    pdoc = json.loads(PINS_RAW)
    del pdoc['pictures']['vehicles/akane.webp']
    pdoc['pictures']['vehicles/zentorno.webp'] = dict(pdoc['pictures']['vehicles/emerus.webp'])
    pdoc['pictures']['vehicles/emerus.webp']['sha256'] = 'x' * 64
    with open(TPINS, 'w', encoding='utf-8') as f:
        json.dump(pdoc, f)
    fn = fresh()
    pr = fn.problems()
    check(fn.picture('vehicles/akane.webp') is None and fn.picture('vehicles/emerus.webp') is None
          and fn.picture('vehicles/buccaneer.webp') is not None and any('akane.webp is not pinned' in x for x in pr)
          and any('pin of vehicles/emerus.webp is malformed' in x for x in pr)
          and any('pins vehicles/zentorno.webp, which the data does not name' in x for x in pr),
          'pins: a picture without a pin or with a malformed one is not served; a stray pin is reported')
    pdoc = json.loads(PINS_RAW)
    pdoc['pictures']['vehicles/akane.webp']['label'] = 'via XenoKing'
    with open(TPINS, 'w', encoding='utf-8') as f:
        json.dump(pdoc, f)
    fn = fresh()
    check(fn.picture('vehicles/akane.webp') is None and why(fn, "akane.webp was pinned with the label 'via XenoKing'"),
          'pins: a picture pinned under another label is not served')
    wbytes(TPINS, PINS_RAW)
    vd = json.loads(raw)
    bm = next(m for m in vd['models'] if m['id'] == 'buccaneer')
    bm.update(picture='pictures/vehicles/akane.webp', picture_source='gtawiki', picture_credit='via GTA Wiki')
    open(vj, 'w', encoding='utf-8').write(json.dumps(vd))
    fn = fresh()
    rows = {r[0]: r for r in fn.catalog('vehicles')['vehicles']['items']}
    check(rows['buccaneer'][4] is None and rows['akane'][4] == 'akane.webp' and why(fn, "names model 'akane', not "
                                                                                       "'buccaneer'"),
          'tamper: a model naming the picture of another model gets no picture (a row shows only its own model)')
    open(vj, 'wb').write(raw)
    os.remove(TPINS)
    fn = fresh()
    check(fn.ok() and fn.allowed() == {} and fn.picture('vehicles/buccaneer.webp') is None
          and fn.catalog()['counts']['vehicles']['items'] == 194 and any('missing or broken, so no picture' in x
                                                                         for x in fn.problems()),
          'pins file missing: the catalog still loads, but no picture is listed or served, and it is reported')
    wbytes(TPINS, PINS_RAW)
    # finding 4: one byte changed inside akane (same size): withheld until re-pinned; a re-pin serves the new bytes
    # under a new version, so the immutable cache can never keep the old ones under the same ?v=
    v0 = fresh().version()
    e0 = fresh().picture('vehicles/akane.webp').etag
    flip = bytearray(good)
    flip[-40] ^= 0x5a
    wbytes(os.path.join(TV, 'akane.webp'), bytes(flip))
    fn = fresh()
    check(len(flip) == len(good) and fn.picture('vehicles/akane.webp') is None and fn.version() != v0
          and why(fn, 'bytes of vehicles/akane.webp differ'), 'tamper: a same-size byte change withholds the picture '
                                                             'and changes the version')
    added, removed, changed = nc.write_pins(fresh(), TPINS)
    fn = fresh()
    t = fn.picture('vehicles/akane.webp')
    check((added, removed, changed) == ([], [], ['vehicles/akane.webp']) and t is not None and t.data == bytes(flip)
          and t.etag != e0 and fn.version() not in (v0, N.version()) and fn.problems() == [],
          'pins: a reviewed re-pin serves the changed picture under a new version and ETag')
    wbytes(os.path.join(TV, 'akane.webp'), good)
    wbytes(TPINS, PINS_RAW)
    check(fresh().version() == v0, 'version: back to the same when the bytes and pins are back')
    # finding 8: without unlocks.json the Garage copies rows are empty, so their own pictures are not served
    fn = fresh(unlocks=os.path.join(SCRATCH, 'no-such-unlocks.json'))
    learned_garage = [m for m in only_garage if 'vehicles/%s.webp' % m in LEARNED_OWN]     # 2026-12-02: phone-list cars now
    check(fn.catalog()['vehicles']['garage']['items'] == [] and all(fn.picture('vehicles/%s.webp' % m) is None
                                                                    for m in only_garage if m not in learned_garage)
          and learned_garage == ['chavosxs', 'paragon', 'windsor2'] and all(fn.picture('vehicles/%s.webp' % m) for m in learned_garage)
          and len(fn.allowed()) == 312 and any('unlocks.json missing' in x for x in fn.problems()),
          'garage: without unlocks.json no Garage copies row, and their extra photos are not served but for the 3 the phone '
          'list now offers (312: 302 + 3 police + 7 learned models)')
    # parseable but malformed fields: everything fails closed too
    for what, change in (('a car without its class', lambda vd: next(m for m in vd['models'] if m['buildable'])
                          .pop('class')),
                         ('a service list of words', lambda vd: next(m for m in vd['models'] if m['service'])
                          .__setitem__('service', ['police'])),
                         ('a model that is a number', lambda vd: vd['models'].append(5))):
        vd = json.loads(raw)
        change(vd)
        open(vj, 'w', encoding='utf-8').write(json.dumps(vd))
        fn = fresh()
        cat, pic, summ, probs = fn.catalog(), fn.picture('vehicles/akane.webp'), fn.summary(), fn.problems()
        check(cat == {'format': nc.FORMAT, 'ok': False} and pic is None and summ == {'ok': False} and probs
              and not fn.ok() and fn.credit_page('vehicles/akane.webp') is None,
              'fail closed: %s (%s)' % (what, probs[:1]))
        open(vj, 'wb').write(raw)
    # broken or missing data: everything fails closed
    for f in ('vehicles.json', 'garments.json', 'weapons.json'):
        path = os.path.join(ROOT, f)
        keep = rbytes(path)
        wbytes(path, b'{"models": 5')
        fn = fresh()
        check(not fn.ok() and fn.catalog() == {'format': nc.FORMAT, 'ok': False} and fn.summary() == {'ok': False}
              and fn.picture('vehicles/akane.webp') is None and fn.allowed() == {} and fn.problems(),
              'fail closed: broken %s' % f)
        os.remove(path)
        fn = fresh()
        check(not fn.ok() and fn.picture('weapons/autorifle_assault_default.webp') is None, 'fail closed: no %s' % f)
        wbytes(path, keep)
    check(fresh().catalog_bytes() == CB and fresh().problems() == [], 'scratch copy restored: the same bytes again')

    # finding 1: make_small is an offline experiment outside engine/neon, with a manifest that check_small() uses
    try:
        nc.make_small(os.path.join(ROOT, 'pictures-small'), fresh())
        check(False, 'make_small(): refuses a folder inside engine/neon')
    except ValueError:
        check(not os.path.exists(TSM), 'make_small(): refuses a folder inside engine/neon')
    try:
        import PIL  # noqa: F401  (the experiment needs Pillow)
        SMALL = os.path.join(SCRATCH, 'small')
        rows = nc.make_small(SMALL, fresh())
        check(len(rows) == 397 and all(r[3] <= r[1] for r in rows), 'make_small(): 397 copies, none bigger')
        before = {r[0]: rbytes(os.path.join(SMALL, *r[0].split('/'))) for r in rows}
        rows2 = nc.make_small(SMALL, fresh())
        check(rows2 == rows and all(rbytes(os.path.join(SMALL, *n.split('/'))) == b for n, b in before.items()),
              'make_small(): the same bytes when run again (deterministic)')
        check(nc.check_small(SMALL, fresh()) == [], 'check_small(): a fresh make_small folder is sound')
        wbytes(os.path.join(SMALL, 'vehicles', 'akane.webp'), buc)
        wbytes(os.path.join(SMALL, 'vehicles', 'bison4.webp'), good)
        man = jload(os.path.join(SMALL, 'MANIFEST.json'))
        man['pictures']['vehicles/emerus.webp']['original'] = '0' * 64      # as if emerus changed after the copy
        with open(os.path.join(SMALL, 'MANIFEST.json'), 'w', encoding='utf-8') as f:
            json.dump(man, f)
        sp = nc.check_small(SMALL, fresh())
        check(any('vehicles/akane.webp: changed' in x for x in sp) and any('vehicles/bison4.webp: not in the manifest'
                                                                            in x for x in sp)
              and any('vehicles/emerus.webp: its original changed' in x for x in sp) and len(sp) == 3,
              'check_small(): a stale copy, a withheld extra file and a changed original are each reported')
        check(fresh().problems() == [] and fresh().picture('vehicles/akane.webp').data == good,
              'make_small(): the experiment folder changes nothing the engine serves')
    except ImportError:
        SKIPPED.append('make_small: Pillow is not installed')
finally:
    j = os.path.join(TPIC, 'weapons')
    if os.path.isdir(j) and os.path.realpath(j) != os.path.realpath(os.path.join(SCRATCH, 'neon', 'pictures', 'weapons')):
        os.rmdir(j)
    shutil.rmtree(SCRATCH, ignore_errors=True)
    for d in (os.path.dirname(SCRATCH), os.path.dirname(os.path.dirname(SCRATCH))):
        try:
            os.rmdir(d)                     # testdata/catalog and testdata/, when empty
        except OSError:
            pass

# ================= report =================
print('catalog bytes: ' + ', '.join('%s %d (gzip %d)' % (k, sizes[k], gz[k]) for k in sizes))
print('pictures: %d files, %d B; credited %d, served %d' % (len(M), orig_total, len(CR), len(AL)))
for s in SKIPPED:
    print('SKIP', s)
print('PASS %d  FAIL %d' % (len(PASSED), len(FAILED)))
print('%d/%d passed' % (len(PASSED), len(PASSED) + len(FAILED)))
sys.exit(1 if FAILED else 0)
