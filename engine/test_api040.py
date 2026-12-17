r"""0.4.0 engine and API (engine\app.py, engine\money.py; notes\contract-0.4.0.md): a plain script, PASS/FAIL counts,
exit 0 only when every check passes. No network, no PS5, no browser: one OS-chosen 127.0.0.1 port for app.H, a data folder
under testdata\api040 that is removed at the end, tested.json documents made up in memory.

  A policy     policy_now / money_policy from tested.json (none, everything off, a made-up release), the owner build,
               Test mode by account id (another PS5 user never gets it), the user build has no Test mode
  B state      public_state: catalog summary, policy, VERSION, no rows of unreleased kinds, presets narrowed to the
               policy's slot kinds, the 9 hidden Garage copies
  C catalog    POST /api/catalog vehicles / weapons / outfits (shapes of the contract), pictures only with their credit,
               refusals (bad_kind, bad_slot, not_released)
  D gates      job_patch's not_released, trial_not_allowed (cars, saved outfits, garments; tested.json lifts them),
               save_not_in_catalog for a Clothing pick outside today's list; money.patch under the same policies, old kinds
               byte for byte with and without a policy, every new kind refused without one
  E credits    credit_url from the catalog's own data only; /api/open_credit never answers or takes a URL
  F pictures   GET /pic/v|w/<id>.webp: 200 with its headers, 304, 404 for every other path
  G wardrobe   /api/wardrobe_list: names; the garments.json extras only while 'garments' is released
  H job_patch  end to end (the transfer-library import stood in): Test mode writes trials and logs TEST MODE and Items
               (no account id or name); Test mode off refuses them; an old kind runs as in 0.3.3
"""
import json, os, random, shutil, sys, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = HERE.parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import app, money, neon_outfits  # noqa: E402

MICS_IDS = ('launched_rpg_homing', 'melee_bat_metal', 'melee_cleaver_01a', 'melee_crowbar_01a', 'melee_hammer_01a', 'melee_hammer_03a', 'melee_hammerlady_01', 'melee_knife_chef_01a', 'melee_knife_fillet', 'melee_knife_vegetable_01a', 'melee_machete_default', 'melee_mallethammer_01a', 'melee_pipe_01a', 'melee_shovel_01a', 'melee_shovel_02a', 'melee_sledgehammer_01a', 'melee_spade_01a', 'melee_spade_02a', 'melee_spanner_04a', 'melee_toolhammer_02a', 'melee_torquewrench_01a', 'melee_wrench_01a', 'melee_wrench_01b', 'sports_american_football_default', 'sports_american_football_mini', 'sports_basketball_default', 'sports_flying_disc_default', 'sports_golf_putter_default', 'sports_tennis_racket_default', 'sports_volleyball_default', 'tool_binoculars_hightech', 'tool_flashlight_default', 'tool_fuelcan_default')   # 2026-12-05: weapon pictures "via six.mics.dev"
PASSED, FAILED = [], []
T0 = time.monotonic()
TMP = W / 'testdata' / 'api040' / ('tmp-%d' % os.getpid())
SAVE = W / 'testdata' / 'page' / 'save02.dat'
NEW = {'phonecars', 'gunkits', 'presets', 'outfitwear', 'garments'}


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, ('-- ' + str(detail)[:300]) if detail != '' else '', flush=True)
    return ok


def fails(code, fn, *a):
    try:
        fn(*a)
    except app.Fail as e:
        return e.code == code
    return False


def refused(code, fn, *a):
    try:
        fn(*a)
    except money.SaveError as e:
        return str(e) == code
    return False


class Tested:
    """app.tested_doc made up in memory (the file on disk is never touched)."""
    def __init__(self, doc):
        self.doc = doc

    def __enter__(self):
        self.saved = app.tested_doc
        app.tested_doc = lambda: self.doc
        return self

    def __exit__(self, *a):
        app.tested_doc = self.saved


ALL_ON = {'release': {k: True for k in app.RELEASE_KINDS}, 'trials_for_users': False, 'phone_rule': 'rows',
          'items': {'rule': 'new', 'max': 5832}, 'preset_kinds': ['set'], 'body_sets': False, 'vehicles': {'akane': 'x'},
          'placements': {}, 'kits': {}, 'parts': {}, 'finishes': {}, 'presets': {'17': 'x'}, 'garments': {}}


def main():
    if not SAVE.is_file():
        check(False, 'the save copy testdata\\page\\save02.dat is there')
        return
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    app.DATA = TMP / 'data'
    app.DATA.mkdir()
    opened = []
    app._open_unelevated = lambda url: opened.append(url)
    owner0 = app.OWNER_BUILD
    trials0 = app.TRIALS_ALWAYS_OPEN
    app.TRIALS_ALWAYS_OPEN = False      # A-H test the Test mode switch (still the code path when trials are not always open); I tests always open
    b = SAVE.read_bytes()
    mp = app.money_policy()
    slot = {'file': 'sdimg_SAVEDATASARC0001', 'inner': SAVE.name, 'dir': str(SAVE.parent), 'items': money.scan(b, mp)['items'],
            'locked': False, 'modified': False, 'changes': [], 'policySig': app.policy_sig(mp), 'account': '00',
            'subtitle': '', 'revision': '', 'ledger': None, 'garageFree': 0}
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(TMP),
                     user={'id': 'ABCD1234', 'name': 'user'}, slots=[slot])
    srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(path, headers=None):
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), headers=headers or {})
        try:
            with op.open(r, timeout=20) as f:
                return f.status, dict(f.headers), f.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def post(path, body):
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=json.dumps(body).encode(),
                                   headers={'Content-Type': 'application/json'})
        try:
            with op.open(r, timeout=60) as f:
                return f.status, json.loads(f.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b'{}')

    try:
        # ---------------------------------------------------------------------------------------- A policy
        print('A. policy', flush=True)
        check(app.VERSION == '2.0.1', 'VERSION is 2.0.1')
        on_disk = json.loads(app.tested_path().read_text('utf-8'))
        check(not any(on_disk['release'].values()) and on_disk['trials_for_users'] is False and on_disk['items'] == {'rule': 'new', 'max': 5832}
              and on_disk['preset_kinds'] == [] and on_disk['body_sets'] is False
              and all(on_disk[k] == {} for k in ('vehicles', 'placements', 'kits', 'parts', 'finishes', 'presets', 'garments')),
              'engine\\tested.json starts with everything off and nothing tested')
        for doc, why in (({}, 'no tested.json'), (on_disk, 'the shipped tested.json')):
            with Tested(doc):
                p = app.policy_now()
                check(not any(p['release'].values()) and not p['trials'] and p['phone'] == {'rule': 'rows', 'maxCars': 40, 'maxRows': 40}
                      and p['items'] == {'rule': 'new', 'max': 5832} and p['presetKinds'] == [] and p['bodySets'] is False
                      and p['testMode'] == {'available': True, 'on': False, 'account': True}, 'user build, %s: nothing released, Test mode offered but off' % why, p)
                m = app.money_policy(p)
                check(not any(m[k] for k in ('phone', 'gunkits', 'presets', 'outfitwear', 'garments', 'gunrows', 'allow_trial'))
                      and m['items_max'] == m['items_max_new'] == 5832 and m['preset_kinds'] == [], 'money_policy of it: every new kind off', m)
        app.TEST_MODE_IN_USER_BUILD = False
        check(app.policy_now()['testMode']['available'] is False and app.test_mode_on() is False, 'user build with the users switch off: no Test mode')
        app.TEST_MODE_IN_USER_BUILD = True
        with Tested(dict(ALL_ON, vehicles={})):
            check(app.policy_now()['release']['phonecars'] is False, 'release.phonecars waits for one tested vehicle (the base PS5 test)')
        with Tested(dict(ALL_ON, items={'rule': 'warn'}, phone_rule='cars', trials_for_users=True, preset_kinds=['activity', 'x'])):
            p = app.policy_now()
            check(p['items'] == {'rule': 'warn', 'max': None} and p['phone'] == {'rule': 'rows', 'maxCars': 40, 'maxRows': 40} and p['trials']
                  and p['presetKinds'] == ['activity'],
                  'tested.json switches: Items warn, trials for users, preset kinds (junk dropped); 0.8.5: phone_rule cars no longer '
                  'switches the rule (the game keeps only the first 40 rows, neon_vehicles.PS5_ROWS_PROOF)', p)
        with Tested({'release': {'phonecars': 1, 'gunkits': 'yes'}, 'items': {'max': -5}, 'preset_kinds': 'set'}):
            p = app.policy_now()
            check(not any(p['release'].values()) and p['items']['max'] == 5832 and p['presetKinds'] == [], 'malformed switches count as off', p)
        app.OWNER_BUILD = True
        p = app.policy_now()
        check(p['testMode'] == {'available': True, 'on': False, 'account': True} and not any(p['release'].values()),
              'owner build, Test mode off: exactly tested.json')
        code, r = post('/api/test_mode', {'on': True})
        p = app.policy_now()
        check(code == 200 and r['policy']['testMode']['on'] and all(p['release'].values()) and p['trials']
              and p['phone'] == {'rule': 'rows', 'maxCars': 40, 'maxRows': 40} and p['items'] == {'rule': 'warn', 'max': None}
              and p['presetKinds'] == ['set', 'activity'] and p['bodySets'] is True,
              'Test mode on: every kind, trials, Items warn, the body sets (Naked) listed (owner 2026-12-05); 0.8.5: the 40-row cap '
              'stays (the game keeps only the first 40 rows, PS5_ROWS_PROOF)', (code, p))
        check(json.loads((app.DATA / 'consoles' / 'TESTHOST' / 'settings.json').read_text('utf-8'))['testAccounts'] == ['abcd1234'],
              'Test mode is kept by the PS5 account id, per console')
        m = app.money_policy(p)
        check(m['phone'] and m['phone_rule'] == 'rows' == app.neon_vehicles.OWNER_POLICY['phone_rule'] and m['phone_trials'] and m['items_max'] is None
              and m['items_max_new'] is None and m['allow_trial'] and m['gunrows'] and m['preset_kinds'] is None,
              'money_policy in Test mode: neon_vehicles OWNER_POLICY keys (0.8.5: rule rows), both slot kinds', m)
        app.STATE['user'] = {'id': 'FFFF0000', 'name': 'someone else'}
        check(not app.policy_now()['testMode']['on'] and not any(app.policy_now()['release'].values()), 'another PS5 user: no Test mode, nothing released')
        app.STATE['user'] = None
        check(post('/api/test_mode', {'on': True})[1].get('error') == 'no_test_account', 'Test mode with no PS5 user: no_test_account')
        app.STATE['user'] = {'id': 'ABCD1234', 'name': 'user'}
        app.JOB['status'] = 'running'
        check(post('/api/test_mode', {'on': False})[1].get('error') == 'busy', 'Test mode is not switched while a job runs')
        app.JOB['status'] = 'idle'
        # ---------------------------------------------------------------------------------------- B state (Test mode on)
        print('B. state', flush=True)
        code, st = 200, app.public_state()
        rows = st['slots'][0]['items']
        kinds = {i['kind'] for i in rows}
        check(NEW <= kinds, 'Test mode: the rows of the new kinds (read again under the new policy)', kinds & NEW)
        check(st['catalog']['ok'] and st['catalog']['version'] and st['catalog']['vehicles'] == 194 and st['version'] == '2.0.1'
              and 'policySig' not in st['slots'][0], 'state: catalog summary, version; no policySig', st['catalog'])
        pr = next(i for i in rows if i['kind'] == 'presets' and i['inv'] == 0)
        check(pr['free'] == sum(pr['freeByKind'].values()) and pr['max'] == pr['value'] + pr['free'], 'presets row: free counts both kinds in Test mode', pr)
        cars = [i for i in rows if i['kind'] == 'car']
        check(len(cars) == 31 and not any(i['model'] in money.GARAGE_HIDDEN or i['model'] in ('infernus2', 'riot') for i in cars) and all(isinstance(i.get('rec'), bool) for i in cars),
              'Garage copies: 31 of 42 (8 aircraft and the Blade 500 boat hidden; 0.8.9: Infernus 2 and Riot Van, no record and no build, left out), each with rec')
        code, r = post('/api/test_mode', {'on': False})
        check(code == 200 and not r['policy']['testMode']['on'] and not ({i['kind'] for i in r['slots'][0]['items']} & NEW),
              'Test mode off: the new rows leave the state again')
        with Tested(ALL_ON):
            st = app.public_state()
            pr = next(i for i in st['slots'][0]['items'] if i['kind'] == 'presets' and i['inv'] == 0)
            check(pr['free'] == pr['freeByKind']['set'] and pr['max'] == pr['value'] + pr['freeByKind']['set'],
                  'presets row narrowed to the policy\'s slot kinds (set only)', pr)
        app.OWNER_BUILD = owner0
        # ---------------------------------------------------------------------------------------- C catalog
        print('C. /api/catalog', flush=True)
        code, v = post('/api/catalog', {'slot': slot['file'], 'kind': 'vehicles'})
        check(code == 200 and v['kind'] == 'vehicles' and v['items'] == [] and v['phone']['released'] is False
              and set(v['phone']) >= {'rows', 'cars', 'pending', 'limit', 'rule', 'room', 'why', 'itemsNow', 'itemsMax', 'placementTrial'},
              'vehicles, nothing released: the phone state, no phone list', (code, v.get('phone')))
        check(len(v['garage']) == 31 and all(set(g) == {'i', 'model', 'id', 'name', 'pic', 'credit'} for g in v['garage'])
              and all((g['pic'] is None) == (g['credit'] is None) for g in v['garage']) and sum(1 for g in v['garage'] if g['pic']) == 31,
              'vehicles: 31 Garage copies rows with names, photos (all 31, review 2: pinned) and their labels', sum(1 for g in v['garage'] if g['pic']))
        code, w = post('/api/catalog', {'slot': slot['file'], 'kind': 'weapons', 'inv': 1})
        WK = {'id', 'name', 'variant', 'kind', 'kindData', 'pic', 'credit', 'owned', 'gun', 'kit', 'kitTrial', 'kitOk', 'addable',
              'locked', 'parts', 'finishes'}
        check(code == 200 and w['inv'] == 1 and w['kits'] is False and len(w['items']) == 114 and all(set(x) == WK for x in w['items'])
              and all(not x['parts'] and not x['finishes'] and not x['addable'] for x in w['items']),
              'weapons, gunkits not released: 114 names, no parts or finishes', (code, w.get('kits')))
        check(sum(1 for x in w['items'] if x['pic']) == 109 and all(x['credit'] == ('via GTA Wiki' if x['id'] in ('special_flaregun_default', 'special_stungun_default', 'tool_detector_default') else 'via six.mics.dev' if x['id'] in MICS_IDS else '(c) GTABase.com') for x in w['items'] if x['pic'])
              and sum(1 for x in w['items'] if x['credit'] == 'via six.mics.dev') == 33
              and any(x['variant'] for x in w['items']) and any(x['gun'] for x in w['items']), 'weapons: 109 photos with their label (3 via GTA Wiki, 33 via six.mics.dev), variants, gun rows')
        check(post('/api/catalog', {'slot': slot['file'], 'kind': 'outfits', 'inv': 0}) == (409, {'error': 'not_released', 'detail': ''}),
              'outfits, not released: 409 not_released')
        check(post('/api/catalog', {'slot': slot['file'], 'kind': 'cars'})[1].get('error') == 'bad_kind'
              and post('/api/catalog', {'slot': 'nope', 'kind': 'vehicles'})[1].get('error') == 'bad_slot', 'bad_kind, bad_slot')
        with Tested(dict(ALL_ON)):
            v = app.catalog_answer({'slot': slot['file'], 'kind': 'vehicles'})
            VK = {'id', 'name', 'maker', 'cls', 'clsData', 'group', 'pic', 'credit', 'trial', 'flags', 'locked', 'owned', 'ownedBase', 'garage', 'studio', 'unique', 'own',
                  'sub', 'police',                 # 0.6.5: the Police sub-group (Police chip only; Fire & EMS has none) and a police configuration's facts
                  'fam', 'proof', 'pk', 'standout', 'air', 'search',   # 0.8.9: the model's family, the proof, whose picture, a one-off look
                  'game', 'ver'}                   # 0.8.5 (owner: "names make them exactly as in game!"): the game's name, the version in ()
            check(len(v['items']) == 492 and sum('_so_' in x['id'] for x in v['items']) == 92 and sum('_u_' in x['id'] for x in v['items']) == 149 and all(set(x) == VK for x in v['items'])
                  and sum(1 for x in v['items'] if x['police']) == 18 and all((x['sub'] is not None) == (x['cls'] == 'police') for x in v['items'])
                  # 'own' (2026-12-03): the owned copies the Car Studio can change, only on an owned car, in their shape
                  and all(isinstance(x['own'], list) and (x['owned'] or not x['own']) and all(set(o) == {'k', 'plate', 'plateWhy', 'plateTrial', 'rim', 'paint', 'mods', 'w', 'armour', 'fd', 'spray'}   # 1.1.0: 'armour', Bulletproof; 1.2.0 the Car Editor: 'fd', what is not the factory's, 'spray'
                          and set(o['armour']) == {'glass', 'tyres', 'body', 'weak', 'level', 'ok'} for o in x['own']) for x in v['items']) and v['phone']['released'] and v['phone']['rule'] == 'rows',
                  'vehicles, released for users: 492 cars (allcars: + 20; 0.8.9: 213 + 72 looks + 149 unique + 18 police and emergency configurations + 20 standouts (0.8.4); twins once, 0.6.5: the 6 police builds the game deletes are withheld) in the contract\'s shape (0.4.0-police: + the tempesta and 2 police '
                  'versions)', len(v['items']))
            gn = {x['id']: (x['game'], x['ver']) for x in v['items']}
            check(all(isinstance(x['game'], str) and x['game'] and x['game'] == x['game'].strip() for x in v['items'])
                  and all(x['ver'] is None or (x['name'].endswith('(%s)' % x['ver'])) for x in v['items'])
                  and gn['akane'] == ('Akane', None) and gn['rhino'] == ('Rhino Tank', None) and gn['brigade'] == ('Brigade', None)
                  and gn['tempesta'] == ('Tempesta', None) and gn['tempesta_police'] == ('Tempesta', 'police')
                  and gn['buffalo6_police'] == ("'19 Buffalo", 'police'),
                  'vehicles 0.8.5: every car with the name the game shows ("Rhino Tank", not "Hauners Rhino Tank"); a version in () as ver',
                  {k: gn.get(k) for k in ('akane', 'rhino', 'brigade', 'tempesta_police', 'buffalo6_police')})
            pv = {x['id']: x for x in v['items'] if x['id'] in ('tempesta', 'tempesta_police', 'buffalo6_police')}
            check(len(pv) == 3 and all(x['locked'] and x['trial'] for x in pv.values())
                  and (pv['tempesta_police']['trial'], pv['buffalo6_police']['trial'], pv['tempesta']['trial']) == ('police', 'police', 'shared')
                  and (pv['tempesta_police']['pic'], pv['buffalo6_police']['pic']) == ('tempesta_police', 'buffalo6_police')
                  and all(x['credit'] == 'via GTA Wiki' for x in pv.values())
                  and pv['tempesta_police']['name'] == 'Tempesta (police)' and pv['buffalo6_police']['name'] == "'19 Buffalo (police)",
                  'vehicles: the 2 police versions and the tempesta are locked trials for users, with their model\'s picture and label', pv)
            check(all(x['locked'] == bool(x['trial']) for x in v['items']) and sum(1 for x in v['items'] if x['trial']) >= 80
                  and not next(x for x in v['items'] if x['id'] == 'akane')['locked'], 'trials locked for users, with their badge')
            check(all((x['pic'] is None) == (x['credit'] is None) for x in v['items']) and sum(1 for x in v['items'] if x['pic']) >= 190
                  and all(x['garage'] is None or x['garage'] not in {k for k, c in enumerate(money.unlocks()['cars']) if c['model'] in money.GARAGE_HIDDEN}
                          for x in v['items']), 'phone list pictures with their credit; no link to a hidden Garage copy')
            w = app.catalog_answer({'slot': slot['file'], 'kind': 'weapons', 'inv': 0})
            check(w['kits'] and any(x['addable'] and x['parts'] for x in w['items']) and any(x['finishes'] for x in w['items'])
                  and all(not x['parts'] for x in w['items'] if x['owned']), 'weapons, released: parts for guns not owned, finishes', w['kits'])
            o = app.catalog_answer({'slot': slot['file'], 'kind': 'outfits', 'inv': 0})
            check(set(o) >= {'room', 'free', 'active', 'preferred', 'main', 'outfitwear', 'items'} and all(f['kind'] == 'set' for f in o['free'])
                  and o['room'] == len(o['free']) and not any(x['bodySet'] for x in o['items']), 'outfits: set slots only, no body sets', o['free'])
            x17 = next(x for x in o['items'] if x['i'] == 17)
            check(x17['trial'] is None and not x17['locked'] and all(x['locked'] for x in o['items'] if x['i'] != 17),
                  'outfits: preset 17 (tested.json) is no trial; the others are locked trials')
            # 2026-12-06: the owner's outfit photos reach the page (Jason's picture; Lucia has none yet)
            oj = app.catalog_answer({'slot': slot['file'], 'kind': 'outfits', 'inv': 1})
            check(o['photos'] == neon_outfits.photo_info(0) and o['photos']['base'] is None
                  and oj['photos'] == neon_outfits.photo_info(1) and oj['photos']['base'] == {'pic': 'jason_base', 'name': 'Hawaiian Shirt, Tank & Pants'}
                  and oj['photos']['adult'] == [],
                  'outfits: the answer carries the photo info (Jason starts in his game-outfit photo; none blurred: the heart covers)')
        # ---------------------------------------------------------------------------------------- D gates
        print('D. job_patch gates and money.patch', flush=True)
        items = money.scan(b, app.money_policy(app.policy_now()))['items']
        with Tested(ALL_ON):
            pol = app.policy_now()
            mpu = app.money_policy(pol)
            full = money.scan(b, mpu)['items']
            row = lambda kind, n=0: next(i for i in full if i['kind'] == kind and i['inv'] == n)
            ph, pr, ga = row('phonecars'), row('presets'), row('garments')
            phone = lambda ids: {'src': 'phone', 'inv': 0, 'idx': 0, 'value': ph['value'], 'newValue': ph['value'] + len(ids), 'pick': ids}
            preset = lambda ids: {'src': 'preset', 'inv': 0, 'idx': 0, 'value': pr['value'], 'newValue': pr['value'] + len(ids), 'pick': ids}
            garment = lambda ids: {'src': 'garment', 'inv': 0, 'idx': 0, 'value': ga['value'], 'newValue': ga['value'] + len(ids), 'pick': ids}
            cat = neon_outfits.garment_catalog(0)
            tg = next(g['i'] for g in cat if g['src'] == 'neon' and g['trial'])
            sg = next(g['i'] for g in cat if g['src'] == 'neon' and not g['trial'])
            check(fails('trial_not_allowed', app.check_changes, slot, [phone(['lazer'])], pol) and fails('trial_not_allowed', app.check_changes, slot, [phone(['buffalo6_police'])], pol),
                  'a trial car (aircraft, police) is locked for users')
            check(refused('not_in_catalog', money.patch, b, [phone(['riot'])], mpu),
                  'a withheld police build (0.6.5: riot, deleted by the game) is not in the catalog: its writer refuses it')
            check(not fails('trial_not_allowed', app.check_changes, slot, [phone(['akane'])], pol), 'a car that is no trial passes')
            check(fails('trial_not_allowed', app.check_changes, slot, [preset([5])], pol) and not fails('trial_not_allowed', app.check_changes, slot, [preset([17])], pol),
                  'saved outfits: locked until tested.json lists them')
            check(fails('trial_not_allowed', app.check_changes, slot, [garment([tg])], pol) and not fails('trial_not_allowed', app.check_changes, slot, [garment([sg])], pol),
                  'garments: the never-seen ones are locked')
            with Tested(dict(ALL_ON, garments={'%08x' % cat[tg]['item']: 'x'})):
                check(not fails('trial_not_allowed', app.check_changes, slot, [garment([tg])], app.policy_now()), 'a garment tested.json lists is no trial')
            check(fails('save_not_in_catalog', app.check_changes, slot, [{'src': 'wardrobe', 'inv': 0, 'idx': 0, 'value': 0, 'newValue': 1, 'pick': [sg]}], pol)
                  and fails('save_not_in_catalog', app.check_changes, slot, [{'src': 'wardrobe', 'inv': 0, 'idx': 0, 'value': 0, 'newValue': 1, 'pick': [True]}], pol),
                  'a Clothing pick outside today\'s list is refused (it goes as the garment pick)')
            money._RNG = random.Random(3)
            out, log = money.patch(b, [phone(['akane'])], mpu)
            check([x['what'] for x in log] == ['phonecars'] and log[0]['rule'] == 'rows' and log[0]['added'] == ['akane'], 'money.patch writes a phone car under the user policy', log)
            check(refused('trial_not_allowed', money.patch, b, [phone(['lazer'])], mpu), 'its writer refuses a trial car too')
            out, log = money.patch(b, [preset([17])], mpu)
            check(log[-1]['what'] == 'presets' and log[-1]['slots'][0] in ('13cbed55', '2750d0b2', 'a714bf1a'), 'a saved outfit goes into a set slot', log)
        pol0 = app.policy_now()
        mp0 = app.money_policy(pol0)
        check(fails('not_released', app.check_changes, slot, [phone(['akane'])], pol0) and fails('not_released', app.check_changes, slot, [preset([17])], pol0),
              'nothing released: job_patch refuses the new kinds (not_released)')
        check(refused('phone_not_enabled', money.patch, b, [phone(['akane'])], mp0) and refused('phone_not_enabled', money.patch, b, [phone(['akane'])])
              and refused('not_released', money.patch, b, [preset([17])]) and refused('not_released', money.patch, b, [garment([sg])], mp0),
              'money.patch refuses every new kind without a policy that releases it')
        gk = [i for i in full if i['kind'] == 'gunkits']
        check(len(gk) == 2 and refused('not_released', money.patch, b, [{'src': 'gunkit', 'inv': 0, 'idx': 0, 'value': gk[0]['value'], 'newValue': gk[0]['value'] + 1,
                                                                           'pick': [{'w': 'revolver_long_default'}]}], mp0), 'gunkits refused while not released')
        bank = next(i for i in items if i['kind'] == 'bank')
        ch = {'inv': bank['inv'], 'idx': bank['idx'], 'value': bank['value'], 'newValue': bank['value'] + 1000}
        tm = app.money_policy(dict(pol0, release={k: True for k in app.RELEASE_KINDS}, trials=True, items={'rule': 'warn', 'max': None},
                                    testMode={'available': True, 'on': True, 'account': True}))
        check(money.patch(b, [ch])[0] == money.patch(b, [ch], mp0)[0] == money.patch(b, [ch], tm)[0],
              'an old kind writes the same bytes with no policy, the user policy and the Test mode policy')
        # ---------------------------------------------------------------------------------------- E credits
        print('E. credits', flush=True)
        cu = app.credit_url
        check((cu('v', 'akane') or '').startswith('https://gta.wiki/w/File:'), 'GTA Wiki label: its file page', cu('v', 'akane'))
        check(cu('v', 'emerus') == app.XENOKING_PAGE == 'https://www.xenoverse2saveeditor.fun/', 'XenoKing label: the front page (choice 10)')
        check((cu('w', 'autorifle_assault_default') or '').startswith('https://www.gtabase.com/gta-6/weapons/'), 'GTABase label: its page')
        check(all(cu(k, i) is None for k, i in (('v', '../akane'), ('x', 'akane'), ('v', 'AKANE'), ('v', None), ('v', 'pulsebike'),
                                                 ('w', 'nonesuch'), ('v', 'akane.webp'), ('w', 'akane'))), 'no page for junk, an unknown or an unshown picture')
        code, r = post('/api/open_credit', {'kind': 'v', 'id': 'akane', 'url': 'https://evil.example/'})
        check(code == 200 and r == {'ok': True} and opened == [cu('v', 'akane')], 'open_credit: opens the catalog\'s page, answers {ok: true}, ignores a sent url', opened)
        check(post('/api/open_credit', {'kind': 'v', 'id': 'pulsebike'}) == (409, {'error': 'no_credit_page', 'detail': ''}) and len(opened) == 1,
              'open_credit: no page -> 409 no_credit_page, nothing opened')
        # ---------------------------------------------------------------------------------------- F pictures
        print('F. pictures', flush=True)
        ver = app.catalog_summary()['version']
        c, h, body = get('/pic/v/akane.webp?v=' + ver)
        check(c == 200 and h.get('Content-Type') == 'image/webp' and body[:4] == b'RIFF' and body[8:12] == b'WEBP'
              and h.get('Cache-Control') == 'private, max-age=31536000, immutable' and h.get('X-Content-Type-Options') == 'nosniff'
              and h.get('Content-Length') == str(len(body)) and h.get('ETag'), 'GET /pic/v/akane.webp: 200 with its headers', (c, h))
        c2, h2, b2 = get('/pic/v/akane.webp?v=' + ver, {'If-None-Match': h.get('ETag', '')})
        check(c2 == 304 and not b2 and h2.get('ETag') == h.get('ETag'), 'the same ETag: 304, no body')
        c3, h3, b3 = get('/pic/w/autorifle_assault_default.webp')
        check(c3 == 200 and b3[:4] == b'RIFF', 'a weapon picture')
        c5, h5, b5 = get('/pic/o/jason_police.webp')     # 2026-12-05: the owner's own outfit picture (rims/outfits.json)
        check(c5 == 200 and b5[:4] == b'RIFF' and h5.get('Content-Type') == 'image/webp', 'an own outfit picture (Jason Police)', c5)
        for p in ('/pic/o/jason_list_swat.webp', '/pic/o/jason_base.webp'):   # 2026-12-06: the owner's PS5 photos
            c6, h6, b6 = get(p)
            check(c6 == 200 and b6[:4] == b'RIFF' and h6.get('Content-Type') == 'image/webp', 'GET %s: an own photo' % p, c6)
        for p in ('/pic/o/nonesuch.webp', '/pic/o/akane.webp', '/pic/o/Jason_police.webp', '/pic/o/jason_police.png', '/pic/o/%2e%2e.webp',
                  '/pic/o/jason_list.webp', '/pic/o/jason_base.png', '/pic/o/jason_list_swat.webp/x'):
            check(get(p)[0] == 404, 'GET %s: 404' % p)
        for p in ('/pic/v/nonesuch.webp', '/pic/w/akane.webp', '/pic/v/%2e%2e.webp', '/pic/v/AKANE.webp', '/pic/x/akane.webp',
                  '/pic/v/akane.png', '/pic/v/bombora.webp', '/pic/v/pulsebike.webp', '/pic/v/akane.webp/x', '/pic/v/a%5c..%5capp.webp'):
            c4, h4, b4 = get(p)
            check(c4 == 404 and b'RIFF' not in b4, 'GET %s: 404' % p, c4)
        app.TEST_MODE_IN_USER_BUILD = False
        check(post('/api/test_mode', {'on': True}) == (404, {'error': 'not_found'}), 'the user build with the users switch off has no /api/test_mode (404)')
        app.TEST_MODE_IN_USER_BUILD = True
        check(post('/api/test_mode', {'on': True})[0] != 404, 'the user build (users switch on, 2026-12-03) answers /api/test_mode')
        post('/api/test_mode', {'on': False})
        # ---------------------------------------------------------------------------------------- H job_patch
        print('H. job_patch end to end (the import into the transfer library stood in)', flush=True)
        made = []
        real_import = app._import_slot
        app._import_slot = lambda s, data, changes, *a, **k: made.append((s, data, changes))
        try:
            app.OWNER_BUILD = True
            app.set_test_mode(True)
            full = money.scan(b, app.money_policy())['items']
            ph = next(i for i in full if i['kind'] == 'phonecars')
            ga = next(i for i in full if i['kind'] == 'garments' and i['inv'] == 0)
            lazer = {'src': 'phone', 'inv': 0, 'idx': 0, 'value': ph['value'], 'newValue': ph['value'] + 1, 'pick': ['lazer']}
            extra = {'src': 'garment', 'inv': 0, 'idx': 0, 'value': ga['value'], 'newValue': ga['value'] + 1, 'pick': [ga['first']]}
            del app.JOB['log'][:]
            money._RNG = random.Random(9)
            app.job_patch(slot['file'], [lazer, extra])
            lines = [x['m'] for x in app.JOB['log']]
            check(len(made) == 1 and [c['kind'] for c in made[0][2]] == ['phonecars', 'garments'] and made[0][1] != b,
                  'Test mode: a trial aircraft and a never-seen garment are written; the slot\'s changes name their kinds',
                  made and made[0][2])
            check(any(x.startswith('TEST MODE') for x in lines) and any(x.startswith('Items: Lucia') for x in lines)
                  and not any('ABCD1234' in x.upper() or 'someone' in x for x in lines), 'Show details: TEST MODE and Items lines, no account id or name', lines)
            # The PS5 steps ask only for what the editor shows (review of 0.4.0-police): Test 1, '19 Buffalo (police) on this
            # copy of SARC0005. View logs: the TEST MODE line naming it, Items Lucia 5786 -> 5788 (1.2.7: + the car's trunk row); History: 20 -> 21 rows;
            # no file size line (below FILE_WARN); no key to note, the engine finds the car in the save again.
            del app.JOB['log'][:]
            made.clear()
            money._RNG = random.Random(11)
            b6 = {'src': 'phone', 'inv': 0, 'idx': 0, 'value': ph['value'], 'newValue': ph['value'] + 1, 'pick': ['buffalo6_police']}
            app.job_patch(slot['file'], [b6])
            lines = [x['m'] for x in app.JOB['log']]
            nv = app.neon_vehicles
            keys = nv.added_keys(made[0][1]) if made else []
            check(len(made) == 1 and made[0][2] == [{'kind': 'phonecars', 'from': 20, 'to': 21}]
                  and 'TEST MODE (owner build, this PS5 user only): untested items may be written: vehicle buffalo6_police (police)' in lines
                  # 1.2.7 (f127-vehicles a7cc8f6): every phone-list car the editor adds gets its trunk row, one Item more: 5787 -> 5788
                  and any(x.startswith('Items: Lucia 5786 -> 5788, Jason ') for x in lines)
                  and not any(x.startswith('note: the edited save is') for x in lines) and len(made[0][1]) < app.FILE_WARN
                  and len(keys) == 1 and [r['id'] for r in nv.vehicles(made[0][1])['rows'] if r['key'] == keys[0]] == ['buffalo6_police'],
                  'PS5 test 1 checks only what the editor shows: View logs "TEST MODE ... vehicle buffalo6_police (police)" and '
                  '"Items: Lucia 5786 -> 5788", History rows 20 -> 21; no file size line; the key comes back from the save', lines)
            app.set_test_mode(False)
            made.clear()
            try:
                app.job_patch(slot['file'], [lazer])
                check(False, 'Test mode off: the phone change is refused')
            except app.Fail as e:
                check(e.code == 'not_released' and not made, 'Test mode off (nothing released): not_released, nothing written', e.code)
            bank = next(i for i in full if i['kind'] == 'bank')
            # 0.5.6: the account is every money row of its boxes; save02's game box 0xdb44180c holds $999,000,000 past its first
            # row, so it reads $1,000,999,789 (its last checking ledger balance), no longer $1,999,789. Above the 999,999,999 a
            # user may type it can only go down, so the old-kind patch goes 7 down there.
            check(bank['value'] == 1000999789 and bank['max'] == bank['value'], 'the bank reads what the game shows (all rows of a box)', bank)
            to = bank['value'] + 7 if bank['value'] + 7 <= bank['max'] else bank['value'] - 7
            app.job_patch(slot['file'], [{'inv': bank['inv'], 'idx': bank['idx'], 'value': bank['value'], 'newValue': to}])
            check(len(made) == 1 and made[0][2] == [{'kind': 'bank', 'from': bank['value'], 'to': to}], 'an old kind: as in 0.3.3', made)
        finally:
            app._import_slot = real_import
            app.OWNER_BUILD = owner0
        # ---------------------------------------------------------------------------------------- G wardrobe
        print('G. wardrobe_list', flush=True)
        base = len(money.unlocks()['wardrobe']['0'])
        code, r = post('/api/wardrobe_list', {'slot': slot['file'], 'inv': 0})
        check(code == 200 and len(r['items']) == base and any(x.get('name') for x in r['items'])
              and {'i', 'cat', 'label', 'owned', 'name', 'group', 'style', 'colour', 'cut', 'code', 'item', 'trial'} <= set(r['items'][0]),
              'wardrobe_list: today\'s pieces with their names; no extras while garments is not released', (code, len(r.get('items', []))))
        with Tested(ALL_ON):
            code, r = post('/api/wardrobe_list', {'slot': slot['file'], 'inv': 0})
            check(code == 200 and len(r['items']) == base + 17 + 27 + 69 and r['items'][base]['i'] == base and all('story' in x and 'watch' in x and 'dropped' in x for x in r['items']),
                  'garments released: the 17 extras, the 27 save extras (2026-12-04) and the 69 PS5-kept clothes (0.6.5) follow, from first on; each says story / watch / dropped')
        # ---------------------------------------------------------------------------------------- I trials always open
        # owner, 2026-12-03: "remove anything in test mode, just write below them trial ... make everything visible"
        print('I. trials always open (no Test mode switch)', flush=True)
        app.TRIALS_ALWAYS_OPEN = True
        check(trials0 is True, 'the shipped engine has trials always open')
        app.STATE['user'] = {'id': 'FFFF0000', 'name': 'any PS5 user'}
        for owner in (False, True):
            app.OWNER_BUILD = owner
            with Tested(on_disk):
                p = app.policy_now()
                check(p['testMode'] == {'available': False, 'on': True, 'account': True} and all(p['release'].values()) and p['trials']
                      and p['phone'] == {'rule': 'rows', 'maxCars': 40, 'maxRows': 40} and p['items']['rule'] == 'warn',
                      '%s build, any PS5 user: every kind and every trial open, no Test mode page; 0.8.5: the phone list '
                      'by rows, 40 at most (the game keeps only the first 40 rows, PS5_ROWS_PROOF)' % ('owner' if owner else 'user'), p)
                m = app.money_policy(p)
                check(m['allow_trial'] and m['phone_trials'] and all(m[k] for k in ('phone', 'gunkits', 'presets', 'outfitwear', 'garments', 'gunrows', 'gangops')),
                      'money_policy: trials allowed, every new kind on', m)
                q = app.policy_now(test=False)
                check(not any(q['release'].values()) and not q['trials'], 'the library editor still never takes a trial (test=False)', q)
                code, r = post('/api/test_mode', {'on': False})
                check(code == 404 and app.policy_now()['trials'], 'POST /api/test_mode: gone (404), trials stay open', (code, r))
        app.TEST_MODE_IN_USER_BUILD = False
        app.OWNER_BUILD = False
        check(not app.policy_now()['trials'], 'a build without Test mode at all keeps trials closed')
        app.TEST_MODE_IN_USER_BUILD = True
    finally:
        srv.shutdown()
        srv.server_close()
        app.OWNER_BUILD = owner0
        app.TRIALS_ALWAYS_OPEN = trials0
        shutil.rmtree(TMP, ignore_errors=True)
        try:
            TMP.parent.rmdir()
        except OSError:
            pass


if __name__ == '__main__':
    main()
    # 2026-12-05: single clothes worn now are trial picks the gate names (a string id, not an outfit number)
    check(app._trial_picks([{'src': 'preset', 'inv': 0, 'pick': [], 'pieces': ['0000abcd']}]) == ['clothing worn now 0000abcd'],
          'trial gate: a piece worn now is named, not a crash')
    n = len(PASSED) + len(FAILED)
    print('%d/%d passed (PASS %d, FAIL %d; %.1f s)' % (len(PASSED), n, len(PASSED), len(FAILED), time.monotonic() - T0))
    for f in FAILED:
        print('  FAILED:', f)
    sys.exit(0 if not FAILED and n else 1)
