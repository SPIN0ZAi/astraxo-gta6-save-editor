# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""Player & World (Trial, 1.2.7): one page for the characters' body and levels, the world around them and a few things
that can be missed for good.

Most parts run Save Garage's own modules, unchanged (engine/sgx, by NotHGM, GPL-3.0): levels.py (strength, cardio,
focus, weight and Repair body), growth.py 1.63.1 (Line them up, for a bar whose copies disagree), world.py (time of
day), teleport.py (where the save loads in), phonecontacts.py
(contacts the story took off the phones), newsapp.py (news read), shopintros.py (mod shop intros seen) and guns.py
(standout and legendary weapons, the Molotov, the Flash Grenade and five shop guns). This module only calls them the
way his app does, offers a calmer subset, and checks each result once more (_step): the save keeps its sections in the
same order, only the sections that part may touch changed, and money and weapons are as before.

Two parts are this editor's own, built on what the game itself writes (MISSABLES below): the Rusty Anchor prize, the
Bargain World Delights Cap and the Key Lento yard sale (GitHub issue 433 of Save Garage, tested on a PS5 by a player).

  read(b)           every part, each {..., 'problem': None} or {'problem': code}; nothing is written
  apply(b, choice)  (new bytes, log): the parts of choice in PARTS order, each one checked; all or nothing

choice (every key optional; what the page sends as /api/patch's 'player'):
  'levels':   {'lucia'|'jason': {'muscle': n, 'cardio': n, 'focus': n, 'weight': n}}   (levels.apply's choice)
  'repair':   True                                   Repair body (levels.repair): every body back to a shape the game writes
  'lineUp':   {'lucia'|'jason': [capacity, ...]}     a bar whose four copies disagree, all four set to one value (growth)
  'time':     {'hour': h, 'minute': m}               the clock; the date stays (world.apply)
  'teleport': spot id                                one of SPOTS: where the game itself loaded a player in
  'contacts': [contact id, ...]                      put back on the phones (only contacts the story took off)
  'news':     True                                   every article read
  'intros':   True                                   every mod shop intro seen
  'missables': ['rustyAnchor', 'delightsCap', 'keyLento']
  'weapons':  {'standout': {kit id: way}, 'extra': {'lucia'|'jason': [weapon spec, ...]}}

MISSABLES (what the game writes, measured on the 385 distinct saves of this PC, 2026-12-16; engine/test_player_127.py)
  * The awards live in each character's inventory, AwardIds ($0x767f4a33): two typed arrays, ids and counts. Rusty Anchor
    0x0C8C65DA is in Jason's in 46 saves, the Delights Cap award 0x0067D469 in Lucia's in 41; every time once, count 1.
    guns.py's standout write appends an award exactly so (guns._write_kits, with its read-back); it is used as it is.
  * The unlock lists (CodeSaveBlocks 6df5d2cf and 7f587594, an id array and a state per id): in all 385 saves list 0
    holds the ids whose low 16 bits are 0x0003..0x88cf and list 1 those at 0x88fb..0xffd6, each in rising order of the
    low 16 bits (a few neighbours a step or two out of order). In every save with the Rusty Anchor award its T-shirt
    C459682E and cap 5D1A200E are in list 0 at 15 (14 once bought); in a save without it they are in neither list. The
    Delights Cap's FF5E50AA (Jason) and 771890C7 (Lucia) are listed in every save, at 0 until the award and 15 after.
    So: the award appended, an id at 0 raised to 15 (the game's own 0 -> 15 when it hands a garment out), a missing id
    inserted in its list at its place by the low 16 bits with state 15, as the player's PS5 test did (issue 433: both
    pieces on the Merch rack, both caps bought). Nothing else.
  * The Key Lento yard sale: ScriptShops' DisabledShopEntrySaveData ($0x87ffdb7d) lists 903454c4 (Key Lento) and
    d7118077 (Port Gellhorn) in all 385 saves. Taking 903454c4 out brought the sale back on the player's PS5 (issue
    433); the Port Gellhorn sale did not come back that way, so it is not offered. Only that one row is removed; every
    other row and byte of the section stays.
"""
import json
import re

import money

PARTS = ('repair', 'levels', 'lineUp', 'time', 'teleport', 'contacts', 'news', 'intros', 'missables', 'weapons')
CHARS = ('lucia', 'jason')
NAME = {'lucia': 'Lucia', 'jason': 'Jason'}
UNLOCK = (0x6df5d2cf, 0x7f587594)          # the two unlock lists that hold ids (BlockIndex 0 and 1)
LIST0_TOP, LIST1_LOW = 0x88cf, 0x88fb      # the low 16 bits each list holds (MISSABLES)
SHOPS = 0x7459c1a4                          # ScriptShops
K_DISABLED, K_SHOP_ID = '$0x87ffdb7d', '$0xe30a73b2'
KEY_LENTO, PORT_GELLHORN = 0x903454c4, 0xd7118077
OWNED = 15
COMPENDIUM = 0xdbf71c51                     # the weapons a pickup discovers (guns.apply writes them, and the 100% stats)
MISSABLES = {
    'rustyAnchor': {'award': 0x0C8C65DA, 'who': 'jason', 'unlock': (0xC459682E, 0x5D1A200E)},
    'delightsCap': {'award': 0x0067D469, 'who': 'lucia', 'unlock': (0xFF5E50AA, 0x771890C7)},
}
# five shop guns of Save Garage 1.55.0 (gamekits.NEW_155) and the two thrown weapons, given with their shop kit / ammo
EXTRA_WEAPONS = ('weaponspec_thrown_molotov_default', 'weaponspec_thrown_flashbang_default')


class PlayerError(money.SaveError):
    """code: a refusal name (his FeatureError codes, or bad_request, verify_failed); part: the part it was about."""

    def __init__(self, code, part=None, detail=''):
        super().__init__(code)
        self.part, self.detail = part, detail


def _sg():
    # 1.2.7: no radio part here (Save Garage's radio.py ships with another part of this update)
    from sgx import featurelib, growth, levels, newsapp, phonecontacts, shopintros, teleport, teleportdata, world
    return featurelib, growth, levels, newsapp, phonecontacts, shopintros, teleport, teleportdata, world


# ---------------------------------------------------------------- the places offered for Teleport
def spots():
    """Save Garage's save spots (teleportdata.SPOTS kind 'save': where the game itself loaded a player in), without the
    ones high up (teleport.HIGH, 30 m: likely inside a building, a roof or a deck). His crime-record places (kind
    'ground') and map markers are not offered: the ground heights for those were never tried on a PS5."""
    _, _, _, _, _, _, teleport, teleportdata, _ = _sg()
    out = []
    for x in teleportdata.SPOTS:
        sid, area, what, n, kind, px, py, pz = x
        if kind == 'save' and pz <= teleport.HIGH:
            out.append({'id': sid, 'area': area, 'what': what, 'n': n, 'x': round(px, 1), 'y': round(py, 1), 'z': round(pz, 1)})
    return out


SPOT_IDS = None


def _spot_ids():
    global SPOT_IDS
    if SPOT_IDS is None:
        SPOT_IDS = frozenset(s['id'] for s in spots())
    return SPOT_IDS


# ---------------------------------------------------------------- reading
def _part(fn):
    try:
        r = fn()
    except money.SaveError as e:
        return {'problem': _code(e)}
    except Exception as e:                       # his FeatureError and a save shaped otherwise: that part is not offered
        return {'problem': _code(e)}
    return r


def _code(e):
    c = str(e)
    return c if c and len(c) < 60 and c.replace('_', '').isalnum() and c == c.lower() else 'layout_changed'


def _teleport_read(b):
    fl, _, _, _, _, _, teleport, teleportdata, _ = _sg()
    st = teleport._state(fl.Save(b))
    x, y, z = st['spawn']
    return {'character': st['character'], 'position': {'x': round(x, 1), 'y': round(y, 1), 'z': round(z, 1)},
            'area': teleportdata.area_of(x, y), 'spots': spots(), 'problem': None}


def _clock(b):
    *_, world = _sg()
    ents, secs, _, _, _ = money._load(b)              # only the clock's section (world.read also reads the outfits: slow)
    t = secs[money._sec(ents, world.SIMPLE)]
    node = json.loads(t)[world.CODE]['$0x%08x' % world.SIMPLE]
    c = {k: node[v] for k, v in world.K.items()}
    c['month'] += 1                                   # the save counts months from 0 (as world.read)
    if not all(isinstance(c.get(k), int) for k in ('hour', 'minute', 'day', 'month', 'year')):
        raise PlayerError('layout_changed')
    return {'hour': c['hour'], 'minute': c['minute'], 'day': c['day'], 'month': c['month'], 'year': c['year'], 'problem': None}


def _missables_read(b):
    from sgx import featurelib as fl, guns
    s = fl.Save(b)
    _, invs = guns._inventories(s.text(guns.SEC))
    found, _ = _unlock_lists(s)
    out = {}
    for key, m in MISSABLES.items():
        ids = guns._award_ids(invs[guns.NTH[m['who']]], missing_ok=True)
        has = bool(ids) and m['award'] in ids[0]
        shown = all(u in found and found[u][2] & OWNED in (14, 15) for u in m['unlock'])
        out[key] = {'who': m['who'], 'given': has and shown, 'award': has, 'unlocked': shown}
    try:
        rows = _disabled(s.text(SHOPS))[1]
        out['keyLento'] = {'given': KEY_LENTO not in [r[0] for r in rows]}
    except PlayerError as e:
        out['keyLento'] = {'problem': str(e)}
    return dict(out, problem=None)


def _weapons_read(b):
    from sgx import guns
    r = guns.read(b)
    so = r.get('standoutList') or {}
    chars = {c['key']: c for c in r.get('characters') or []}
    extra = {}
    for who in CHARS:
        c = chars.get(who) or {}
        extra[who] = [{'id': x['name'], 'label': x.get('label'), 'type': x.get('type'), 'thrown': bool(x.get('thrown'))}
                      for x in c.get('experimental') or [] if isinstance(x, dict) and x.get('name') in _extra_specs()]
    return {'standout': [{k: w.get(k) for k in ('id', 'label', 'gunLabel', 'type', 'ways', 'way', 'story', 'ps5Tested', 'has', 'withGun')}
                         for w in so.get('weapons') or []],
            'standoutOwned': so.get('owned', 0), 'standoutLeft': len(so.get('left') or []),
            'extra': extra,                     # a character his reader can't read is left out; both: not offered
            'problem': 'guns_layout' if all(chars.get(w, {}).get('problem') for w in CHARS) else None}


def _extra_specs():
    from sgx import gamekits
    return set(EXTRA_WEAPONS) | set(gamekits.NEW_155)


def read(b):
    """Every part of the page (read only). Each part a dict with 'problem' None, or {'problem': code} when this save
    cannot show it (the others go on working)."""
    fl, growth, levels, newsapp, phonecontacts, shopintros, teleport, teleportdata, world = _sg()
    return {
        'levels': _part(lambda: levels.read(b)),
        'growth': _part(lambda: growth.read(b)),
        'clock': _part(lambda: _clock(b)),
        'teleport': _part(lambda: _teleport_read(b)),
        'contacts': _part(lambda: (lambda r: {'restore': r.get('restore') or [], 'onPhones': r.get('onPhones'),
                                              'problem': r.get('problem')})(phonecontacts.read(b))),
        'news': _part(lambda: dict(newsapp.read(b), problem=None)),
        'intros': _part(lambda: dict(shopintros.read(b), problem=None)),
        'missables': _part(lambda: _missables_read(b)),
        'weapons': _part(lambda: _weapons_read(b)),
    }


# ---------------------------------------------------------------- unlock lists and the disabled shops (MISSABLES)
def _unlock_lists(s):
    """({id: (list number, position, state)}, {list number: (section text)}). PlayerError unlock_layout."""
    from sgx import challenges, featurelib as fl
    found, texts = {}, {}
    for n, sec in enumerate(UNLOCK):
        try:
            t = s.text(sec)
            mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(sec))[0])}
            _, ids = challenges._typed(t, mem[challenges.K_UNLOCK_IDS], 'int_array')
            _, states = challenges._typed(t, mem[challenges.K_UNLOCK_STATES], 'char_array')
        except Exception as e:
            raise PlayerError('unlock_layout') from e
        if len(ids) != len(states):
            raise PlayerError('unlock_layout')
        for i, (tok, st) in enumerate(zip(ids, states)):
            if not re.fullmatch(rb'-?\d+', tok) or not re.fullmatch(rb'\d+', st) or int(st) > 255:
                raise PlayerError('unlock_layout')
            u = int(tok) & 0xffffffff
            if u in found:
                raise PlayerError('unlock_layout')
            found[u] = (n, i, int(st))
        texts[n] = t
    return found, texts


def _list_of(u):
    lo = u & 0xffff
    if lo <= LIST0_TOP:
        return 0
    if lo >= LIST1_LOW:
        return 1
    raise PlayerError('unlock_layout', detail='%08x' % u)


def _unlock_write(s, want):
    """want: [ids] to be at state 15 (raised from a state without it, or inserted where missing). -> [(id, old, new)]."""
    from sgx import challenges, featurelib as fl
    found, texts = _unlock_lists(s)
    done = []
    for u in want:
        if u in found:
            n, i, old = found[u]
            if old & OWNED in (14, 15):
                continue
            new = old | OWNED
            t = texts[n]
            mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(UNLOCK[n]))[0])}
            texts[n] = fl.typed_set(t, mem[challenges.K_UNLOCK_STATES], i, b'%d' % old, b'%d' % new)
            done.append((u, old, new))
        else:
            n = _list_of(u)
            t = texts[n]
            mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(UNLOCK[n]))[0])}
            span_i, ids = challenges._typed(t, mem[challenges.K_UNLOCK_IDS], 'int_array')
            lo = u & 0xffff
            pos = next((k for k, tok in enumerate(ids) if (int(tok) & 0xffff) > lo), len(ids))
            if span_i is None:
                raise PlayerError('unlock_layout')
            ids.insert(pos, b'%d' % u)               # the id as the game writes it: unsigned
            t = t[:span_i[0]] + b','.join(ids) + t[span_i[1]:]
            mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(UNLOCK[n]))[0])}
            span_s, states = challenges._typed(t, mem[challenges.K_UNLOCK_STATES], 'char_array')
            if span_s is None:
                raise PlayerError('unlock_layout')
            states.insert(pos, b'%d' % OWNED)
            texts[n] = t[:span_s[0]] + b','.join(states) + t[span_s[1]:]
            found = {k: ((v[0], v[1] + 1, v[2]) if v[0] == n and v[1] >= pos else v) for k, v in found.items()}
            found[u] = (n, pos, OWNED)
            done.append((u, None, OWNED))
    for n, sec in enumerate(UNLOCK):
        if texts[n] != s.text(sec):
            s.set_text(sec, texts[n])
    return done


def _unlock_verify(before, after, done):
    """The lists after: the old ones with exactly done's states raised and done's new ids inserted, nothing else."""
    from sgx import featurelib as fl
    f0, _ = _unlock_lists(fl.Save(before))
    f1, _ = _unlock_lists(fl.Save(after))
    want = {u: new for u, _, new in done}
    if set(f1) != set(f0) | set(want):
        raise PlayerError('verify_failed', detail='unlock ids')
    for u, (n, _, st) in f1.items():
        if u in want:
            if st != want[u] or n != _list_of(u) and u not in f0:
                raise PlayerError('verify_failed', detail='unlock %08x' % u)
        elif st != f0[u][2] or n != f0[u][0]:
            raise PlayerError('verify_failed', detail='unlock %08x' % u)
    for n in (0, 1):                             # the old ids keep their order in each list
        old = sorted((v[1], u) for u, v in f0.items() if v[0] == n)
        new = sorted((v[1], u) for u, v in f1.items() if v[0] == n and u in f0)
        if [u for _, u in old] != [u for _, u in new]:
            raise PlayerError('verify_failed', detail='unlock order')


def _disabled(t):
    """(span of the list value, [(shop id, (row start, row end))]) of DisabledShopEntrySaveData in ScriptShops' text."""
    from sgx import featurelib as fl
    try:
        s, e = fl.walk(t, '$0x24d043f2', fl.key(SHOPS), '$0x45a134ec', K_DISABLED)
        rows = []
        for a, z in fl.elements(t, s):
            mem = list(fl.members(t, a))
            if [k for k, _, _ in mem] != [K_SHOP_ID]:
                raise PlayerError('shops_layout')
            v = json.loads(t[mem[0][1]:mem[0][2]])
            if set(v) != {'$data'} or not re.fullmatch(r'0x[0-9a-f]{8}', v['$data']):
                raise PlayerError('shops_layout')
            rows.append((int(v['$data'], 16), (a, z)))
    except PlayerError:
        raise
    except Exception as e:
        raise PlayerError('shops_layout') from e
    if len({r[0] for r in rows}) != len(rows):
        raise PlayerError('shops_layout')
    return (s, e), rows


def _yard_sale(s):
    t = s.text(SHOPS)
    (ls, le), rows = _disabled(t)
    ids = [r[0] for r in rows]
    if KEY_LENTO not in ids:
        return []
    if len(rows) < 2:                            # the list would be empty: never seen, not written
        raise PlayerError('shops_layout')
    i = ids.index(KEY_LENTO)
    a, z = rows[i][1]
    if i + 1 < len(rows):                        # the row and the comma after it
        nt = t[:a] + t[rows[i + 1][1][0]:]
    else:                                        # the last row: the comma before it
        nt = t[:rows[i - 1][1][1]] + t[z:]
    _, after = _disabled(nt)
    if [r[0] for r in after] != [x for x in ids if x != KEY_LENTO]:
        raise PlayerError('verify_failed', detail='shops')
    json.loads(nt)
    s.set_text(SHOPS, nt)
    return [{'what': 'player', 'label': 'Key Lento yard sale', 'from': 'closed', 'to': 'open'}]


def _missables(b, picks):
    from sgx import featurelib as fl, guns
    if not isinstance(picks, list) or not picks or not all(isinstance(x, str) for x in picks) \
            or set(picks) - set(MISSABLES) - {'keyLento'} or len(set(picks)) != len(picks):
        raise PlayerError('bad_request', 'missables')
    before = _missables_read(b)
    s = fl.Save(b)
    log = []
    awards = {}
    want = []
    t = s.text(guns.SEC)
    _, invs = guns._inventories(t)
    for key in picks:
        if key not in MISSABLES:
            continue
        m = MISSABLES[key]
        ids = guns._award_ids(invs[guns.NTH[m['who']]], missing_ok=True)
        if ids is None:
            raise PlayerError('awards_layout', 'missables')
        if m['award'] not in ids[0]:
            awards.setdefault(m['who'], []).append(m['award'])
        want += list(m['unlock'])
    if awards:
        views = {who: guns._view(invs[guns.NTH[who]], who) for who in awards}
        plans = {who: {'rows': [], 'off': [], 'awards': a} for who, a in awards.items()}
        t2, _ = guns._write_kits(t, invs, views, plans)
        s.set_text(guns.SEC, t2)
    done = _unlock_write(s, want) if want else []
    if 'keyLento' in picks:
        log += _yard_sale(s)
    out = s.build()
    if done:
        _unlock_verify(b, out, done)
    for key in picks:
        if key in MISSABLES and not before[key]['given']:     # only what this run gave
            log.append({'what': 'player', 'label': {'rustyAnchor': 'Rusty Anchor prize (Jason)',
                                                    'delightsCap': 'Bargain World Delights Cap'}[key],
                        'from': '', 'to': 'given'})
    r = _missables_read(out)
    for key in picks:
        if not r[key].get('given'):
            raise PlayerError('verify_failed', 'missables', key)
    return out, log


# ---------------------------------------------------------------- writing, part by part
def _sections(b):
    ents, secs, _, _, _ = money._load(b)
    return [e[0] for e in ents], secs


def _allowed(part):
    fl, growth, levels, newsapp, phonecontacts, shopintros, teleport, _, world = _sg()
    from sgx import guns
    inv = guns.SEC
    return {'repair': {levels.SEC, fl.STATS, growth.SEC}, 'levels': {levels.SEC, fl.STATS, growth.SEC},
            'lineUp': {growth.SEC, fl.STATS}, 'time': {world.SIMPLE, world.PERSIST, world.SPAWN},
            'teleport': {teleport.PED, teleport.SPAWN},
            'contacts': {phonecontacts.SEC, phonecontacts.SEC_E}, 'news': {newsapp.SEC}, 'intros': {shopintros.SEC},
            'missables': {inv, SHOPS} | set(UNLOCK), 'weapons': {inv, fl.STATS, COMPENDIUM} | set(UNLOCK)}[part]


def _money_of(b):
    try:
        return [(x['kind'], x['value']) for x in money.scan(b)['items'] if x['kind'] in ('cash', 'bank', 'savings', 'pending', 'stash')]
    except money.SaveError:                      # a save our money reader can't read: compared as such (both sides)
        return None


def _step(part, b, fn):
    """fn(b) -> (new bytes, log), then the checks every part gets: the same sections in the same order, only the
    sections the part may touch changed, money as before, and (but for the weapons part, which checks its own) every
    weapon kept. A refusal of his modules becomes PlayerError(code, part)."""
    from sgx import featurelib as fl, guns
    try:
        out, log = fn(b)
    except PlayerError as e:
        e.part = e.part or part
        raise
    except money.SaveError as e:
        raise PlayerError(_code(e), part) from e
    except Exception as e:                       # his refusals by their name; anything else: the save is not as expected
        from sgx import money as sgmoney
        raise PlayerError(_code(e) if isinstance(e, (fl.FeatureError, sgmoney.SaveError)) else 'layout_changed', part,
                          str(getattr(e, 'detail', '') or '')[:120]) from e
    if out == b:
        return b, []
    h0, s0 = _sections(b)
    h1, s1 = _sections(out)
    if h0 != h1:
        raise PlayerError('verify_failed', part, 'sections')
    moved = {h for h, x, y in zip(h0, s0, s1) if x != y}
    if moved - _allowed(part):
        raise PlayerError('verify_failed', part, 'section %08x' % sorted(moved - _allowed(part))[0])
    for x in s1:
        json.loads(x)
    if guns.SEC in moved and _money_of(b) != _money_of(out):
        raise PlayerError('verify_failed', part, 'money')
    if part != 'weapons' and guns.SEC in moved:
        try:
            guns.check_kept(guns.held_weapons(b), guns.held_weapons(out), strict=True)
        except Exception as e:
            raise PlayerError('verify_failed', part, 'weapons') from e
    return out, log


def _levels(b, choice):
    _, _, levels, *_ = _sg()
    if not isinstance(choice, dict) or not choice or set(choice) - set(CHARS):
        raise PlayerError('bad_request', 'levels')
    for who, c in choice.items():
        if not isinstance(c, dict) or not c or set(c) - {'muscle', 'cardio', 'focus', 'weight'}:
            raise PlayerError('bad_request', 'levels')
    return levels.apply(b, choice)


def _repair(b, on):
    _, _, levels, *_ = _sg()
    if on is not True:
        raise PlayerError('bad_request', 'repair')
    return levels.repair(b)


def _line_up(b, choice):
    """A bar whose four copies disagree (growth.py OUT OF STEP) set to one value in all four: the highest copy, at most
    growth.MAX (100). Only bars read() marks outOfStep with canLineUp; any other is refused."""
    _, growth, *_ = _sg()
    if not isinstance(choice, dict) or not choice or set(choice) - set(CHARS):
        raise PlayerError('bad_request', 'lineUp')
    r = growth.read(b)
    if r.get('problem'):
        raise PlayerError(r['problem'], 'lineUp')
    caps = {c['key']: c['capacities'] for c in r['characters']}
    want = {}
    for who, quals in choice.items():
        if not isinstance(quals, list) or not quals or not all(isinstance(q, str) for q in quals):
            raise PlayerError('bad_request', 'lineUp')
        for q in quals:
            c = (caps.get(who) or {}).get(q)
            if not c:
                raise PlayerError('not_offered', 'lineUp', q)
            if c.get('consistent'):                  # in line already (Character & Skills raised it in this Prepare): nothing to do
                continue
            if not c.get('outOfStep') or not c.get('canLineUp'):
                raise PlayerError('not_offered', 'lineUp', q)
            want.setdefault(who, {})[q] = min(growth.MAX, max(c['copies']))
    return growth.apply(b, want) if want else (b, [])


def _time(b, choice):
    *_, world = _sg()
    if not isinstance(choice, dict) or set(choice) != {'hour', 'minute'} \
            or not all(type(choice[k]) is int for k in choice) or not 0 <= choice['hour'] <= 23 or not 0 <= choice['minute'] <= 59:
        raise PlayerError('bad_request', 'time')
    _clock(b)                                    # a save with no clock is refused (layout_changed), never written
    try:
        return world.apply(b, {'time': {'hour': choice['hour'], 'minute': choice['minute']}})
    except world.WorldError as e:
        raise PlayerError(str(e), 'time') from e


def _teleport(b, sid):
    *_, teleport, _, _ = _sg()
    if not isinstance(sid, str) or sid not in _spot_ids():
        raise PlayerError('not_offered', 'teleport')
    return teleport.apply(b, {'spot': sid})


def _contacts(b, ids):
    _, _, _, _, phonecontacts, *_ = _sg()
    if not isinstance(ids, list) or not ids or not all(isinstance(x, str) and re.fullmatch(r'[0-9a-f]{8}', x) for x in ids):
        raise PlayerError('bad_request', 'contacts')
    offered = {x['id'] for x in phonecontacts.read(b).get('restore') or []}
    if set(ids) - offered:
        raise PlayerError('not_offered', 'contacts', sorted(set(ids) - offered)[0])
    return phonecontacts.apply(b, {'restore': sorted(set(ids))})


def _news(b, on):
    _, _, _, newsapp, *_ = _sg()
    if on is not True:
        raise PlayerError('bad_request', 'news')
    return newsapp.apply(b, {'read': 'all'})


def _intros(b, on):
    _, _, _, _, _, shopintros, *_ = _sg()
    if on is not True:
        raise PlayerError('bad_request', 'intros')
    return shopintros.apply(b, {'experimental': True, 'mark': 'all'})


def _weapons(b, choice):
    """{'standout': {kit id: way}, 'extra': {who: [spec names]}} as guns.apply's legendary / standout and experimental
    choices (his 1.57.0 one Standout weapons list: 'both', 'lucia', 'jason' are the PS5-tested legendary write, 'pickup'
    the game's pickup write). A way the save does not offer for that weapon is refused."""
    from sgx import guns
    if not isinstance(choice, dict) or not choice or set(choice) - {'standout', 'extra'}:
        raise PlayerError('bad_request', 'weapons')
    want = {}
    so = choice.get('standout') or {}
    ex = choice.get('extra') or {}
    if not isinstance(so, dict) or not isinstance(ex, dict) or set(ex) - set(CHARS):
        raise PlayerError('bad_request', 'weapons')
    if so:
        offered = {w['id']: w for w in (guns.read(b).get('standoutList') or {}).get('weapons') or []}
        legend, pickup = {}, []
        held = None
        for kid, way in so.items():
            w = offered.get(kid)
            if not w and way in ('both', 'lucia', 'jason', 'pickup') and isinstance(kid, str) and re.fullmatch(r'[0-9a-f]{8}', kid):
                if held is None:                 # a weapon that is there already (an earlier run): nothing to do
                    from sgx import featurelib as fl
                    _, invs = guns._inventories(fl.Save(b).text(guns.SEC))
                    held = {who: guns._held_kits(guns._view(invs[guns.NTH[who]], who)) for who in CHARS}
                if all(int(kid, 16) in held[who] for who in (CHARS if way in ('both', 'pickup') else (way,))):
                    continue
            if not w or way not in (w.get('ways') or []):
                raise PlayerError('not_offered', 'weapons', kid)
            if way == 'pickup':
                pickup.append(kid)
            else:
                for who in (CHARS if way == 'both' else (way,)):
                    legend.setdefault(who, []).append(kid)
        if legend:
            want['legendary'] = legend
        if pickup:
            want['standout'] = pickup
    if ex:
        ok = _extra_specs()
        for who, specs in ex.items():
            if not isinstance(specs, list) or not specs or not all(isinstance(x, str) and x in ok for x in specs):
                raise PlayerError('not_offered', 'weapons')
        want['experimental'] = {who: ['%08x' % guns.J(x) for x in specs] for who, specs in ex.items()}   # his ids: joaat
    return guns.apply(b, want)


STEPS = {'repair': _repair, 'levels': _levels, 'lineUp': _line_up, 'time': _time, 'teleport': _teleport,
         'contacts': _contacts, 'news': _news, 'intros': _intros, 'missables': _missables, 'weapons': _weapons}


def apply(b, choice):
    """(new bytes, log) for the page's choice (see the top); every part in PARTS order, each checked (_step). All or
    nothing: a part that is refused stops the whole Prepare with PlayerError(code, part)."""
    if not isinstance(choice, dict) or not choice or set(choice) - set(PARTS):
        raise PlayerError('bad_request')
    if 'repair' in choice and 'levels' in choice:
        raise PlayerError('bad_request', 'repair', 'Repair body and levels in one upload')
    out, log = b, []
    for part in PARTS:
        if part in choice and choice[part] not in (None, False, [], {}):
            out, plog = _step(part, out, lambda x, p=part: STEPS[p](x, choice[p]))
            log += [dict(x, part=part) for x in plog]
    return out, log
