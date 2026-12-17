"""1.2.5 (2026-12-15): two fixes from the Save Garage audit. Uses saves on this PC read only; nothing is written back.
- Ocean Beach Garage (1d285cdb, Save Garage 1.62.0 by NotHGM): no garage of the game. Never offered, never given
  (neon_properties), its spots never take a car (money._garage_spots), and a save that has it says so.
- PPSA29660 (Save Garage 1.27.0): GTA VI's third title ID is in app.GTA_TITLES, so its saves are listed and found.
Run: python -I engine/test_fixes_125.py"""
import importlib.util
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import money  # noqa: E402
import neon_properties as np_  # noqa: E402
import app  # noqa: E402
from sgx import gtatitles  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
OCEAN = 0x1d285cdb


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:300])


# A. the title IDs
check(app.GTA_TITLES == ['PPSA01547', 'PPSA38500', 'PPSA29660'], 'the three GTA VI title IDs, the old two first', app.GTA_TITLES)
check(set(app.GTA_TITLES) == set(gtatitles.KNOWN), "the same three as Save Garage's gtatitles.KNOWN", gtatitles.KNOWN)
check('PPSA29660' not in app.REGIONS and app.REGIONS == {'PPSA01547': 'NA / EU', 'PPSA38500': 'AU / NZ'},
      'no region is made up for PPSA29660; the two known ones are as before')

# B. the garage tables
check(money.GARAGE_NOT_IN_GAME == frozenset({OCEAN}) and OCEAN in np_.GARAGES, 'Ocean Beach Garage is the one garage not in the game')
check(money.joaat('property_ocean_beach_garage') & 0xffffffff == OCEAN, '1d285cdb is property_ocean_beach_garage')


def saves():
    roots = [Path.home() / 'GTA6SaveEditor', Path.home() / 'Documents' / 'GTA VI Saves', HERE / 'testdata']
    seen = set()
    for root in roots:
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in fn:
                if f.startswith('memory') or f.startswith('SARC') or f.endswith('.dat'):
                    p = Path(dp) / f
                    try:
                        b = p.read_bytes()
                    except OSError:
                        continue
                    if len(b) < 100000:
                        continue
                    import hashlib
                    h = hashlib.sha1(b).hexdigest()
                    if h not in seen:
                        seen.add(h)
                        yield h, b


def old_money():
    """release-1.2.4's money.py (git show release-1.2.4:engine/money.py) as a module of its own: the control"""
    import subprocess
    try:
        src = subprocess.run(['git', 'show', 'release-1.2.4:engine/money.py'], cwd=str(HERE), capture_output=True, timeout=60).stdout.decode('utf-8')
    except Exception:
        return None
    if 'def _garage_spots' not in src:
        return None
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader('money_124', loader=None))
    m.__file__ = str(HERE / 'money.py')
    exec(compile(src, 'release-1.2.4:engine/money.py', 'exec'), m.__dict__)
    return m


OLD = old_money()
if OLD is None:     # a copy without this repository's history (the public export): the control is skipped, said so
    print('  SKIP the control: release-1.2.4 is not in this copy\'s git history')
looked = owning = gave = planned = 0
for h, b in saves():
    try:
        r = np_.read(b)
        ents, secs, gaps, head, tail = money._load(b)
    except Exception:
        continue
    if r['state'] != 'ok':
        continue
    looked += 1
    t = h[:8]
    g = {x['id']: x for x in r['garages']}
    oc = g.get('%08x' % OCEAN)
    check(oc is not None and oc.get('notInGame') is True, '%s: Ocean Beach Garage is marked not in the game' % t, oc)
    others = [x for k, x in g.items() if k != '%08x' % OCEAN]
    check(not any(x.get('notInGame') for x in others), '%s: no other garage is marked' % t)
    if oc['owned']:
        owning += 1
        check(not oc.get('wait') and 'Move them' in oc['get'], '%s: a save that has it says to move its cars out' % t, oc)
    else:
        check(oc.get('wait') is True, '%s: not owned: waits, so the page never offers or picks it' % t, oc)
        try:
            np_.apply(b, ['%08x' % OCEAN])
            check(False, '%s: giving it is refused' % t)
        except np_.PropertyError as e:
            check(str(e.args[0] if e.args else e) == 'not_in_game' or 'not_in_game' in str(e), '%s: giving it is refused: not_in_game' % t, e)
    row = (money.property_items(b) or [{}])[0]
    want_max = len([x for x in r['garages'] if x['owned'] or not x.get('notInGame')])
    check(row.get('max') == want_max and row.get('value') == r['owned'], '%s: the row counts only garages of the game' % t, row)
    # the spots: the same as 1.2.4's, less those of Ocean Beach
    if OLD is not None:
        try:
            invs = money._invs(secs[money._sec(ents, money.SEC_INV)])
        except Exception:
            continue
        new, old = money._garage_spots(invs[0]), OLD._garage_spots(invs[0])
        props = money._garage_properties(invs[0])
        ocean_rows = {gid for gid, item in props.items() if item is not None and item & 0xffffffff == OCEAN}
        named = money._named_spots(invs[0])       # 1.2.7: less the spots another car still names (Save Garage _taken)
        check(new == [s for s in old if s[0] not in ocean_rows and (s[0], money.joaat('slotid_vehicle_%d' % s[1]) & 0xffffffff) not in named],
              '%s: the free spots are 1.2.4\'s less Ocean Beach\'s (1.2.7: and less the spots another car names)' % t, (len(new), len(old)))
        if ocean_rows and len(new) < len(old):
            gave += 1
        # 1.2.5 review: the Garage planner never moves a car into Ocean Beach (out is fine), and marks it for the page
        if ocean_rows and planned < 40:
            import neon_vehicles as nv
            try:
                _, sec, _, _, _, i, v = nv._sections(b)
                st = nv._state(sec[i], sec[v])
                gm = nv.garage_map(st)
            except Exception:
                gm = None
            if gm:
                oc_g = [x for x in gm if int(x['g']) in ocean_rows]
                check(oc_g and all(x['notInGame'] for x in oc_g) and not any(x['notInGame'] for x in gm if x not in oc_g),
                      '%s: the planner marks Ocean Beach, and only it' % t, [(x['g'], x['notInGame']) for x in gm])
                car = next((c for c in nv.my_cars(st) if c['where'] == 'garage'), None)
                to = next((x for x in oc_g if len(x['cars']) < x['spots']), None)
                if car and to:
                    k = next(k for k in range(to['spots']) if str(k) not in to['cars'])
                    try:
                        nv.move_garage_cars(sec[i], sec[v], [{'g': car['g'], 'to': to['g'], 'k': k}])
                        check(False, '%s: moving a car into Ocean Beach is refused' % t)
                    except money.SaveError as e:
                        check(str(e.args[0]) == 'stale_item', '%s: moving a car into Ocean Beach is refused' % t, e)
                    planned += 1

print('  %d saves looked at, %d have Ocean Beach Garage, %d of them had free spots there that no car gets now; '
      '%d planner moves into it tried; %.0f s' % (looked, owning, gave, planned, time.time() - T0))
check(looked >= 10, 'at least 10 saves looked at', looked)
if OLD is not None:
    check(planned >= 5, 'at least 5 planner moves into Ocean Beach tried', planned)
print('%d passed, %d failed' % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
