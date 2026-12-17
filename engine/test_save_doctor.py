"""Save Doctor (Trial, 2026-12-05, engine/save_doctor.py). Uses saves on this PC read only. Broken copies are made in
memory, again and again (a tracker put on a car, story clothes given too early, a luxury watch at unlock state 0, owned
clothes hidden in the wardrobe (unlock state 0), a save too big for its slot, all of them at once), then found, fixed,
checked byte for byte and read again. Every real save is
scanned too: a healthy one must show nothing and come back from "Fix all" byte for byte. Nothing is written back, nothing
is sent anywhere.
Run: python engine/test_save_doctor.py [rounds] [seed]"""
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import money as M  # noqa: E402
import neon_outfits as no  # noqa: E402
import neon_variants as nvar  # noqa: E402
import world_127 as W  # noqa: E402
import neon_vehicles as nv  # noqa: E402
import save_doctor as sd  # noqa: E402

PASS, FAIL = [], []
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
RNG = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 20261205)
ADV, INT = 0xbcd8a25f, 0x3a402c7e                    # tracker words (advanced / integrated)
ROW = {ADV: 0x2650b00f, INT: 0x24532939}            # the tracker row of each kind
T0 = time.time()


_APP = []
def _app():
    if not _APP:
        import app as A                 # noqa: E402
        _APP.append(A)
    return _APP[0]
KNOWN_LINES = ('tracker', 'wheels', 'broken', 'variants', 'hidden', 'story', 'watch')
no_line = []


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:300])


def saves():
    roots = [Path.home() / 'GTA6SaveEditor', Path.home() / 'Documents' / 'GTA VI Saves', HERE / 'testdata']
    seen = set()
    for root in roots:
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in sorted(fn):
                p = Path(dp) / f
                try:
                    if p.stat().st_size < 100000 or p.open('rb').read(4) != b'JSAV':
                        continue
                    b = p.read_bytes()
                except OSError:
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h not in seen:
                    seen.add(h)
                    yield p, b


def ids(res, kind=None):
    return {p['id'] for p in res['problems'] if kind is None or p['kind'] == kind}


def other_sections_same(a, b, allow, shown=(), variants=(), lowered=()):
    """Every section of b but the inventory / vehicle sections (allow) equals a's, byte for byte; with `lowered` (1.2.7:
    Bird in the Hand's garments Save Doctor marked not given yet), their states only go to old & ~15; with `shown` (the
    hidden clothes Save Doctor showed), their unlock-list sections may differ only in those states, each 0 -> 15; with
    `variants` (0.7.4: the weapon variants it unlocked), a listed one only goes to old | 15 and an unlisted one is added
    at the end of its list (neon_variants.list_for), state 15, in id order."""
    ea, sa, *_ = M._load(a)
    eb, sb, *_ = M._load(b)
    keep = {M._sec(ea, s) for s in allow}
    if [e[0] for e in ea] != [e[0] for e in eb]:
        return False
    if shown or variants or lowered:
        la, lb = nvar._lists(ea, sa), nvar._lists(eb, sb)
        if any(la.get(it, (0, 0, None))[2] != 0 for it in shown) or any(not la.get(it, (0, 0, 0))[2] & 15 for it in lowered):
            return False
        want = dict(la)
        want.update({it: la[it][:2] + (15,) for it in shown})
        want.update({it: la[it][:2] + (la[it][2] & ~15,) for it in lowered})
        where = nvar._list_secs(ea, sa)
        added = {}
        for it in sorted(variants):
            if it in la:
                want[it] = la[it][:2] + (la[it][2] | 15,)
            else:
                n = where[nvar.list_for(it)]
                size = sum(1 for v in la.values() if v[0] == n) + len(added.get(n, []))
                want[it] = (n, size, 15)
                added.setdefault(n, []).append(it)
        if lb != want:
            return False
        for n in {la[it][0] for it in shown} | {la[it][0] for it in lowered} | {la[it][0] for it in variants if it in la} | set(added):
            exp = json.loads(sa[n])
            blk = exp[nvar.CODE]['$0x%08x' % ea[n][0]]
            data = blk[nvar.K_STATES]['$data']
            for it in shown:
                if la[it][0] == n:
                    data[la[it][1]] = 15
            for it in lowered:
                if la[it][0] == n:
                    data[la[it][1]] &= ~15
            for it in variants:
                if it in la and la[it][0] == n:
                    data[la[it][1]] |= 15
            for it in added.get(n, []):
                blk[nvar.K_IDS]['$data'].append(it)
                data.append(15)
            if json.loads(sb[n]) != exp:
                return False
            keep.add(n)
    return all(x == y for n, (x, y) in enumerate(zip(sa, sb)) if n not in keep)


# ---------------------------------------------------------------- breaking a save on purpose (in memory only)
def canon(b):
    """b as the editor writes it back unchanged (8 saves here end a few bytes differently than the editor writes them;
    every section is the same): what a break and its fix must come back to."""
    ents, secs, gaps, head, tail = M._load(b)
    return M._rebuild(head, [list(e) for e in ents], secs, gaps, tail)


def _edit(b, fn):
    ents, secs, gaps, head, tail = M._load(b)
    fn(ents, secs)
    return M._rebuild(head, [list(e) for e in ents], secs, gaps, tail)


def give(b, nth, items):
    """Character nth gets wardrobe rows for items (as the editor's Wardrobe unlock writes them: state 0, not worn)."""
    def fn(ents, secs):
        i = M._sec(ents, M.SEC_INV)
        used = M._used_guids(M._invs(secs[i]))
        secs[i], g = no._add_garments(secs[i], nth, list(items), used, custom={it: SLOT[it] for it in items})
        assert len(g['rows']) == len(set(items)), 'already owned'
    return _edit(b, fn)


def set_state(b, item, val):
    """The unlock state of item (an unlock-list entry) set to val in place."""
    def fn(ents, secs):
        n, pos, _ = nvar._lists(ents, secs)[item]
        t = secs[n]
        a, z = nvar._span(t, nvar.P_STATES)
        toks = t[a:z].split(b',')
        toks[pos] = b'%d' % val
        secs[n] = t[:a] + b','.join(toks) + t[z:]
    return _edit(b, fn)


def wear(b, nth, item):
    """Mark character nth's wardrobe piece item as worn (its flag column)."""
    def fn(ents, secs):
        i = M._sec(ents, M.SEC_INV)
        t = secs[i]
        cl = no._closet(M._invs(t)[nth], nth)
        r = next(x['row'] for x in cl['rows'] if x['item'] == item)
        s, e = M._list_bounds(t, nth, no.K_WARD_LIST)
        a, q = sd._array(t, s, e, M.K_FLAG)
        toks = t[a:q].split(b',')
        toks[r] = b'true'
        secs[i] = t[:a] + b','.join(toks) + t[q:]
    return _edit(b, fn)


def add_tracker(b, r, word=ADV, words=True, row=True):
    """Put a tracker on vehicle row r: the word in its record's parts and/or a tracker row under it (as the game writes
    one: quantity 1, flag false, the model's base_tracker slot)."""
    def fn(ents, secs):
        i_inv, i_veh = M._sec(ents, M.SEC_INV), M._sec(ents, M.SEC_VEH)
        st = nv._state(secs[i_inv], secs[i_veh])
        key = st['row_keys'][r]
        rec = st['by_key'][key]
        if words:
            blob = nv._retuned(rec['blob'], nv._parts_of(rec['blob']) + [word])
            old = nv._record_text(key, rec['blob'])
            assert secs[i_veh].count(old) == 1
            secs[i_veh] = secs[i_veh].replace(old, nv._record_text(key, blob))
        if row:
            txt, pidx = M._parent_index(secs[i_inv], 0, st['cols']['guid'][r])
            inv = M._invs(txt)[0]
            used = M._used_guids(M._invs(txt))
            n = len(M._data(inv[M.K_MAIN][M.K_GUID]))
            slot = sd._tracker_slot(rec['model'])
            assert slot is not None, 'model not in the catalog'
            vals = (M._fresh(used, 1, 2 ** 63 - 1), pidx, ROW[word], slot, 1, False)
            txt = M._append_rows(txt, 0, M.K_MAIN, {c: [M._text(v)] for c, v in zip(nv.MAIN_COLS, vals)})
            secs[i_inv] = M._append(txt, 0, M.K_ITEMS, b'%d' % (n << 4 | 1))
    return _edit(b, fn)


def cars(b):
    """[(row, where, has a record of its own)] of the player's vehicle list, and the state."""
    ents, secs, *_ = M._load(b)
    st = nv._state(secs[M._sec(ents, M.SEC_INV)], secs[M._sec(ents, M.SEC_VEH)])
    if st['why'] == 'layout':
        return [], st
    where = nv._where(st['invs'][0], st)
    out = []
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        ok = rec is not None and rec['sound'] and nv._parts_of(rec['blob']) is not None
        out.append((r, where[r][0], ok))
    return out, st


def given(b):
    """Unlock-list ids at a state the game writes when it hands a piece out (14/15): never counted as too early."""
    ents, secs, *_ = M._load(b)
    return {k for k, v in nvar._lists(ents, secs).items() if v[2] in sd.GAME_GAVE}


def owned(b, nth):
    ents, secs, *_ = M._load(b)
    cl = no._closet(M._invs(secs[M._sec(ents, M.SEC_INV)])[nth], nth)
    return cl['owned'] if cl else None


def in_outfits(b, nth):
    """Pieces character nth's saved outfits use (the doctor keeps those)."""
    ents, secs, *_ = M._load(b)
    return sd._outfit_items(secs, ents).get(nth, set())


# ---------------------------------------------------------------- 1. the data
check(all(s[n] <= {x & 0xffffffff for x in M.STORY_GARMENTS} for s in sd.STORY_SETS for n in (0, 1)),
      'every story piece is one of money.STORY_GARMENTS (garments, no weapon kits)')
check(sum(len(s[0]) + len(s[1]) for s in sd.STORY_SETS) == 190 and len(sd.STORY_SETS) == 8
      and sum(len(s[0]) + len(s[1]) for s in sd.STORY_SETS if s['key'] != 'stall') == 146,
      '8 story sets, 190 pieces: the 7 sets and 146 pieces of Save Garage gen_storyitems STORY, and the Mud Club merch stall')
# 2026-12-10: the Mud Club merch stall (Thrillbillies), the 44 ids Whiteshark sent ("exclude all, they are softlocks")
STALL = {int(h, 16) for h in '''
    03a335c5 0894970c 26f77cef 31d5a7e2 33c695c7 342b975b 349c8d36 37327447 434e35a0 4665b0c8 5028444d 5090d025 5871bdc2
    62ae0a73 6413ce09 65540ede 6ec63d37 70bbc12e 7f18c348 8126e940 84054c40 87421b52 87ddef72 8d88af91 916767e5 91e0d92f
    9319ea69 94af362c 96178be5 a76cb8ab b5efd5b1 bdfd1079 c019b5a0 c0eac5b3 c4d5737c d4ffd87f d7af164b d9dae922 e055d3ce
    ea653bb7 f03ef4fc f0ec9058 f5f852dd fc7c62c9'''.split()}
_st = sd.SET['stall']
check(len(STALL) == 44 and _st[0] | _st[1] == STALL and len(_st[0]) == 23 and len(_st[1]) == 21
      and _st['gate'] == 'thrillbillies' and _st['blocks'] == ('thrillbillies',)
      and sd.need(len(_st[0])) == 12 and sd.need(len(_st[1])) == 11,
      'the stall set: the 44 softlock ids (23 Lucia, 21 Jason), gate and blocked mission Thrillbillies, 12 / 11 pieces count')
check(all(not (s[0] & s[1]) for s in sd.STORY_SETS), 'no piece in both characters of a set')
check(all(s['gate'] in sd.MISSION and all(m in sd.MISSION for m in s['blocks']) for s in sd.STORY_SETS),
      'every gate / blocked mission is a known mission')
check(len(M.LUXURY_WATCHES) == 26 and not (M.LUXURY_WATCHES & set().union(*[s[0] | s[1] for s in sd.STORY_SETS])),
      '26 luxury watches, none of them a story piece')
check([sd.need(n) for n in (0, 1, 2, 3, 4, 13, 25, 29)] == [0, 1, 2, 2, 2, 7, 13, 15], 'need(): half a set, at least 2')
check([s['key'] for s in sd.STUCK] == ['gearup', 'thrillbillies', 'creditcheck', 'hiddencharges', 'toomuchbaggage', 'birdinthehand',
                                      'cellerichain', 'other', 'modshop', 'hideout', 'wardrobe', 'load', 'kenton', 'full', 'looks'],
      '"Stuck on a mission?": 7 missions (1.2.7: Gear Up), any other mission, 7 situations (1.2.7: Kenton, full, looks)')
# 2026-12-10: 190 = the 146 story pieces and the 44 of the merch stall (a stall piece is never "shown" by the hidden fix:
# state 15 would hide it from the stall rule; on the 568 saves of this PC no owned stall piece is in an unlock list)
check(not (sd.STORY_PIECES & M.LUXURY_WATCHES) and len(sd.STORY_PIECES) == 190 and STALL <= sd.STORY_PIECES
      and len(sd.STORY_PIECES - STALL) == 146 and sd.ID_FORM.match('hidden:1')
      and not sd.ID_FORM.match('hidden:2') and not sd.ID_FORM.match('hidden:'), 'hidden clothes: its ids, story pieces known')
check(sd.fix(b'', []) == (b'', []), 'fix with no ids changes nothing')
check(sd.scan(b'not a save')['ok'] is False and sd.scan(b'JSAV' + bytes(64))['ok'] is False, 'scan of junk: ok False')
for bad in (['bogus:1'], ['story'], [':x'], ['tracker:1', 'nope:2'], ['hidden:2'], ['hidden']):
    try:
        sd.fix(b'JSAV', bad)
        check(False, 'fix(%r) refuses: bad_id' % bad)
    except sd.DoctorError as e:
        check(str(e) == 'bad_id', 'fix(%r) refuses: bad_id' % bad, e)
for junk in (b'JSAV', b'JSAV' + bytes(64), b'not a save at all, not even close' * 4):
    try:
        sd.fix(junk, ['size', 'story:ch3:0'])
        check(False, 'fix of a save it cannot read refuses (DoctorError, nothing written)')
    except sd.DoctorError as e:
        check(str(e) not in ('bad_id', 'cannot_fix'), 'fix of a save it cannot read refuses (DoctorError, nothing written)', e)

# ---------------------------------------------------------------- 2. every save on this PC (read only)
ALL, HEALTHY, SLOT = [], [], {}
kinds = {}
for p, b in saves():
    ALL.append((p, b))
    ents, secs, *_ = M._load(b)
    invs = M._invs(secs[M._sec(ents, M.SEC_INV)])
    for nth in (0, 1):
        cl = no._closet(invs[nth], nth) if nth < len(invs) else None
        for x in (cl or {}).get('rows', ()):
            SLOT.setdefault(x['item'], x['slot'])
if not ALL:
    print('no saves on this PC: only the data checks ran')
    print('%d passed, %d failed' % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)

bad_scan, bad_fix, flagged_given, not_ours, healthy_changed, again_changed, left_auto, tips_changed = ([] for _ in range(8))
fixed = hidden_fixed = 0
for p, b in ALL:
    name = str(p)[-50:]
    r = sd.scan(b)
    if not r['ok']:
        bad_scan.append((name, r.get('error')))
        continue
    if r != sd.scan(b):
        bad_scan.append((name, 'not the same twice'))
    for q in r['problems']:
        kinds[(q['kind'], q['level'])] = kinds.get((q['kind'], q['level']), 0) + 1
    # no piece the game handed out (unlock state 14/15) is ever called too early or tool-added
    ents, secs, *_ = M._load(b)
    states = nvar._lists(ents, secs)
    for q in r['problems']:
        if q['kind'] in ('story', 'watch', 'hidden'):
            if any(states.get(int(x, 16), (0, 0, None))[2] in sd.GAME_GAVE for x in q['items']):
                flagged_given.append((name, q['id']))
        if q['kind'] == 'hidden':                       # only owned garments at exactly 0, never a watch or story piece
            if any(states.get(int(x, 16), (0, 0, None))[2] != 0 or int(x, 16) in M.LUXURY_WATCHES
                   or int(x, 16) in sd.STORY_PIECES or int(x, 16) not in nvar._garments() for x in q['items']):
                flagged_given.append((name, q['id'], 'hidden'))
    if not r['problems']:
        out, log = sd.fix_all(b)
        if out is not b or log:
            healthy_changed.append(name)
        HEALTHY.append(b)
        continue
    try:
        out, log = sd.fix_all(b)
    except sd.DoctorError as e:
        bad_fix.append((name, str(e)))
        continue
    fixed += 1
    for x in log:                       # 0.7.6: the job log writes a line for every entry (KeyError 'who' on variants in 0.7.4/0.7.5)
        try:
            line = _app()._doctor_line(x)
            if not isinstance(line, str) or 'fixed' in line and x['kind'] in KNOWN_LINES:
                no_line.append((name, x['kind']))
        except Exception as e:          # noqa: BLE001
            no_line.append((name, '%s %r' % (x['kind'], e)))
    r2 = sd.scan(out)
    if any(q['auto'] for q in r2['problems']) or not r2['ok']:
        left_auto.append(name)
    # what Fix all leaves out (tips without Fix all, cars not parked) is still listed, the same
    keep = [q for q in r['problems'] if not q['auto']]
    if [q for q in r2['problems'] if not q['auto'] and q['kind'] != 'story'] != [q for q in keep if q['kind'] != 'story']:
        tips_changed.append(name)
    if sd.fix_all(out) != (out, []):
        again_changed.append(name)
    shown = {int(x, 16) for q in r['problems'] if q['kind'] == 'hidden' and q['auto'] for x in q['items']}
    vars_ = {int(x, 16) for q in r['problems'] if q['kind'] == 'variants' and q['auto'] for x in q['items']}
    # 1.2.7: Bird in the Hand's garments marked not given yet; Kenton's treasures back (the collectibles and stats sections,
    # checked by world_127.kenton_back itself: here, that nothing of it is left)
    lowered = {int(x, 16) for q in r['problems'] if q['kind'] == 'storymark' and q['auto'] for x in q['items']}
    allow = (M.SEC_INV, M.SEC_VEH) + ((0xe4fcc5fa, M.SEC_STAT) if any(q['kind'] == 'kenton' for q in r['problems']) else ())
    if not other_sections_same(b, out, allow, shown, vars_, lowered) or len(log) != len([q for q in r['problems'] if q['auto']]):
        bad_fix.append((name, 'other sections / log'))
    if any(q['kind'] == 'kenton' for q in r['problems']) and W.kenton(out) is not None:
        bad_fix.append((name, 'kenton left'))
    if shown:
        e2, s2, *_ = M._load(out)
        if any(nvar._lists(e2, s2)[it][2] != 15 for it in shown):
            bad_fix.append((name, 'hidden clothes not at 15'))
        hidden_fixed += 1
    # cars this editor added keep reading as ours; every car stays on the list, in the same place
    c1, st1 = cars(b)
    c2, st2 = cars(out)
    if [x[:2] for x in c1] != [x[:2] for x in c2]:
        not_ours.append((name, 'list'))
    for (rr, _, ok), _ in zip(c1, c2):
        if ok and nv._ours(st1, rr) and not nv._ours(st2, rr):
            not_ours.append((name, rr))
    if any(q['kind'] == 'tracker' for q in r['problems'] if q['auto']):
        # the tracker word and row are gone from every fixed car
        e2, s2, *_ = M._load(out)
        st = nv._state(s2[M._sec(e2, M.SEC_INV)], s2[M._sec(e2, M.SEC_VEH)])
        for q in r['problems']:
            if q['kind'] == 'tracker' and q['auto']:
                key = int(q['id'].split(':')[1], 16)
                rec = st['by_key'][key]
                rr = st['row_keys'].index(key)
                _, under = nv._rows_under(st, rr)
                if any(x in nv.TRACKER_PARTS for x in nv._parts_of(rec['blob'])) or any(x[0] in nv.TRACKER_ROWS for x in under or ()):
                    left_auto.append((name, q['id']))
    if fixed <= 12:                                     # the editor can still read a fixed save (a sample: slow)
        if not M.scan(out).get('ok', True):
            bad_fix.append((name, 'money.scan'))
check(not bad_scan, 'every save on this PC scans (and the same way twice): %d' % len(ALL), bad_scan)
check(not flagged_given, 'no piece the game handed out (unlock state 14/15) is ever flagged', flagged_given)
check(len(HEALTHY) > 0 and not healthy_changed,
      'healthy saves: 0 problems and "Fix all" gives the same bytes (%d)' % len(HEALTHY), healthy_changed)
check(not no_line, 'every Save Doctor fix writes its own job log line (variants too)', no_line[:5])
check(not bad_fix, 'every save with problems is fixed (%d), only the inventory / vehicle sections change (and the hidden '
      'clothes\' unlock states, 0 -> 15: %d saves)' % (fixed, hidden_fixed), bad_fix)
check(not left_auto, 'after "Fix all" nothing it covers is left, no tracker word or row on a fixed car', left_auto)
check(not tips_changed, 'what "Fix all" leaves out is still listed, unchanged', tips_changed)
check(not again_changed, '"Fix all" a second time changes nothing', again_changed)
check(not not_ours, 'every car stays on the list in its place; cars this editor added still read as ours', not_ours)
print('  saves %d: healthy %d, fixed %d; findings %s (%.0f s)' % (len(ALL), len(HEALTHY), fixed, kinds, time.time() - T0))

# ---------------------------------------------------------------- 3. break healthy saves on purpose, fix them, again and again
stats = dict(story=0, stall=0, story_short=0, watch=0, tracker=0, tracker_tip=0, not_parked=0, worn=0, outfit=0, size=0, all=0, wheels=0, wheels_old=0, personal=0,
             hidden=0, hidden_not=0, story_given=0)


def shown_pieces(b, nth):
    """Garments character nth owns that the game shows (unlock state 14/15), that the hidden-clothes check covers."""
    ents, secs, *_ = M._load(b)
    lists = nvar._lists(ents, secs)
    mine = owned(b, nth) or set()
    return sorted(it for it in mine if it in nvar._garments() and it not in M.LUXURY_WATCHES and it not in sd.STORY_PIECES
                  and lists.get(it, (0, 0, None))[2] in sd.GAME_GAVE)


def hidden_round(b):
    """Owned clothes put at unlock state 0 (hidden in the wardrobe, as after a tool's "unlock all clothes"): found as a
    problem in Fix all, listed under the wardrobe situation, fixed to 15 (exact bytes), fixing again changes nothing."""
    nth = RNG.randint(0, 1)
    pool = shown_pieces(b, nth)
    if not pool:
        return None
    pick = RNG.sample(pool, RNG.randint(1, min(6, len(pool))))
    broken, want = canon(b), canon(b)
    for it in pick:
        broken = set_state(broken, it, 0)
        want = set_state(want, it, 15)
    r = sd.scan(broken)
    fid = 'hidden:%d' % nth
    q = next((x for x in r['problems'] if x['id'] == fid), None)
    check(q is not None and q['kind'] == 'hidden' and q['level'] == 'problem' and q['n'] == len(pick) and q['who'] == nth
          and q['fix'] and q['auto'] and sorted(int(x, 16) for x in q['items']) == sorted(pick), 'hidden: %s found' % fid, q)
    check(ids(r) == {fid}, 'hidden: only that finding', ids(r))
    check(fid in next(x for x in r['stuck'] if x['key'] == 'wardrobe')['ids']
          and next(c for c in r['checks'] if c['key'] == 'wardrobe') == {'key': 'wardrobe', 'n': 1, 'bad': 1}
          and r['fixable'] == 1 and r['score'] == 80, 'hidden: under "bought clothes are not in the wardrobe", its check red')
    out, log = sd.fix(broken, [fid])
    check(out == want, 'hidden: fixed to state 15, exact bytes (%d pieces)' % len(pick))
    check(other_sections_same(broken, out, (), set(pick)), 'hidden: only those unlock states change, 0 -> 15')
    check(len(log) == 1 and log[0] == {'what': 'doctor', 'kind': 'hidden', 'id': fid, 'who': sd.WHO[nth], 'shown': len(pick),
                                       'trial': True}, 'hidden: the log says what was shown', log)
    check(sd.fix(out, [fid]) == (out, []) and not ids(sd.scan(out)), 'hidden: fixing again changes nothing, healthy')
    check(sd.fix_all(broken) == (out, log), 'hidden: Fix all does the same')
    stats['hidden'] += 1
    # not hidden: a state other than 0 (1), and a garment at 0 nobody owns
    other = set_state(canon(b), pick[0], 1)
    check(not ids(sd.scan(other)), 'hidden: an owned garment at another state (1) is left alone')
    ents, secs, *_ = M._load(b)
    lists = nvar._lists(ents, secs)
    nobody = sorted(it for it in nvar._garments() if lists.get(it, (0, 0, None))[2] in sd.GAME_GAVE
                    and it not in (owned(b, 0) or set()) and it not in (owned(b, 1) or set()))
    if nobody:
        check(not ids(sd.scan(set_state(canon(b), RNG.choice(nobody), 0))), 'hidden: a garment at 0 that nobody owns is not flagged')
        stats['hidden_not'] += 1
    return pick, nth


def story_round(b, res, only=None):
    """Give one story set too early; it is found, named, fixed back to the exact bytes. Fewer than need(): not found.
    only: the key of the one set to give (2026-12-10: the stall round below), else any set whose gate is not recorded."""
    sets = [(s, nth) for s in sd.STORY_SETS for nth in (0, 1) if s[nth] and res['missions'][s['gate']] is False
            and (only is None or s['key'] == only)]
    if not sets:
        return None
    s, nth = RNG.choice(sets)
    mine = owned(b, nth)
    if mine is None or mine & s[nth]:
        return None
    size = len(s[nth])
    used = in_outfits(b, nth) & s[nth]
    gave = given(b) & s[nth]
    free = sorted(s[nth] - used - gave)
    if len(free) < sd.need(size):
        return None
    k = RNG.randint(sd.need(size), len(free))
    pick = RNG.sample(free, k)
    broken = give(b, nth, pick)
    r = sd.scan(broken)
    fid = 'story:%s:%d' % (s['key'], nth)
    q = next((x for x in r['problems'] if x['id'] == fid), None)
    check(q is not None and q['level'] == 'problem' and q['n'] == k and q['of'] == size and q['take'] == k and q['auto']
          and q['who'] == nth and q['mission'] == s['blocks'][-1], 'story: %s found' % fid, q)
    check(ids(r) == {fid}, 'story: only that finding (%s)' % fid, ids(r))
    for m in s['blocks']:
        st = next(x for x in r['stuck'] if x['key'] == m)
        check(fid in st['ids'], 'story: listed under "Stuck on %s?"' % m)
    check(fid in next(x for x in r['stuck'] if x['key'] == 'other')['ids'], 'story: listed under any other mission')
    out, log = sd.fix(broken, [fid])
    check(out == canon(b), 'story: fixed back to the exact bytes (%s, %d pieces)' % (fid, k))
    check(len(log) == 1 and log[0]['kind'] == 'story' and log[0]['removed'] == k and log[0]['trial'] is True,
          'story: the log says what was taken out', log)
    check(sd.fix(out, [fid]) == (out, []), 'story: fixing again changes nothing')
    stats['story'] += 1
    if s['key'] == 'stall':
        stats['stall'] += 1
    # 2026-12-06: a piece the game gave (state 14/15, e.g. the Cellerica cap bought early) is never counted or taken out
    ents, secs, *_ = M._load(broken)
    listed = [x for x in pick if x in nvar._lists(ents, secs)]
    if listed:
        g = set_state(broken, listed[0], 15)
        q = next((x for x in sd.scan(g)['problems'] if x['id'] == fid), None)
        check(('%08x' % listed[0]) not in (q or {}).get('items', ()) and ((q is None) == (k - 1 < sd.need(size)))
              and (q is None or (q['n'] == k - 1 and q['take'] == k - 1)), 'story: a piece the game gave (state 15) is not counted', q)
        if q is not None:
            out4, _ = sd.fix(g, [fid])
            check(owned(out4, nth) & s[nth] == {listed[0]}, 'story: the fix keeps the piece the game gave')
        stats['story_given'] += 1
    if sd.need(size) > 1:                               # fewer than half a set (a shop buy): never flagged
        few = give(b, nth, pick[:sd.need(size) - 1])
        check(fid not in ids(sd.scan(few)), 'story: %d of %d pieces (bought in a shop) is not flagged' % (sd.need(size) - 1, size))
        stats['story_short'] += 1
    # one piece being worn is kept, and the card says so
    if k >= 2 and RNG.random() < .5:
        w = wear(broken, nth, pick[0])
        q = next(x for x in sd.scan(w)['problems'] if x['id'] == fid)
        check(q['take'] == k - 1 and q['kept'] == 1 and q['keptWhy'] == ['worn'], 'story: a worn piece is kept', q)
        out2, _ = sd.fix(w, [fid])
        q2 = next((x for x in sd.scan(out2)['problems'] if x['id'] == fid), None)
        left = owned(out2, nth) & s[nth]
        check(left == {pick[0]} and (k - 1 < sd.need(size) - 1 or q2 is None or (q2['take'] == 0 and not q2['auto'])),
              'story: after the fix only the worn piece is left', (left, q2))
        check(sd.fix_all(out2)[1] == [], 'story: Fix all leaves the worn piece alone')
        stats['worn'] += 1
    # a piece a saved outfit uses is kept too (taking it out could break the outfit)
    if used:
        u = sorted(used)[0]
        w = give(b, nth, pick + [u])
        q = next(x for x in sd.scan(w)['problems'] if x['id'] == fid)
        check(q['kept'] == 1 and q['keptWhy'] == ['outfit'] and q['take'] == k, 'story: a piece used in a saved outfit is kept', q)
        out3, _ = sd.fix(w, [fid])
        check(owned(out3, nth) & s[nth] == {u}, 'story: after the fix only the outfit piece is left')
        stats['outfit'] += 1
    return pick, nth, fid


def watch_round(b):
    """A luxury watch given by a tool (unlock state 0): a tip, not in Fix all, its own fix takes it out."""
    nth = RNG.randint(0, 1)
    mine, theirs = owned(b, nth), owned(b, 1 - nth) or set()
    # the unlock state is one per piece, for both characters: only a watch neither of them owns
    free = sorted(w for w in M.LUXURY_WATCHES if mine is not None and w not in mine and w not in theirs)
    if not free:
        return None
    pick = RNG.sample(free, RNG.randint(1, min(3, len(free))))
    s0 = canon(b)
    for w in pick:
        s0 = set_state(s0, w, 0)
    check(not ids(sd.scan(s0)), 'watch: state 0 alone (not owned) is not flagged')
    broken = give(s0, nth, pick)
    r = sd.scan(broken)
    q = next((x for x in r['problems'] if x['id'] == 'watch:%d' % nth), None)
    check(q is not None and q['level'] == 'tip' and q['n'] == len(pick) and q['fix'] and not q['auto'], 'watch: found as a tip', q)
    check(sd.fix_all(broken) == (broken, []), 'watch: Fix all leaves it alone')
    out, log = sd.fix(broken, ['watch:%d' % nth])
    check(out == s0 and log[0]['removed'] == len(pick), 'watch: its own fix takes the watches out, exact bytes')
    given = set_state(broken, pick[0], 15)              # handed out by the game (state 15): not listed
    q = next((x for x in sd.scan(given)['problems'] if x['id'] == 'watch:%d' % nth), None)
    check((q is None) == (len(pick) == 1) and (q is None or q['n'] == len(pick) - 1),
          'watch: one the game handed out (state 15) is not listed', q)
    stats['watch'] += 1
    return pick, nth, s0


def tracker_round(b, res):
    """A tracker put on a car: found; parked in a garage: fixed back to the exact bytes; elsewhere: "park it first"."""
    cs, st = cars(b)
    cs = [x for x in cs if x[2]]
    garage = [x for x in cs if x[1] == 'garage']
    if not cs:
        return None
    r, where, _ = RNG.choice(garage if garage and RNG.random() < .75 else cs)   # mostly cars it can fix
    word = RNG.choice((ADV, INT))
    how = RNG.choice(((True, True), (True, False), (False, True)))
    try:
        broken = add_tracker(b, r, word, *how)
    except (M.SaveError, AssertionError):
        return None
    res2 = sd.scan(broken)
    qs = [x for x in res2['problems'] if x['kind'] == 'tracker']
    check(len(qs) == 1, 'tracker: one car found', [x['id'] for x in qs])
    if len(qs) != 1:
        return None
    q = qs[0]
    unlocked = res['trackerRemoval'] in ('done', 'unlocked')
    check(q['level'] == ('tip' if unlocked else 'problem') and q['words'] == int(how[0]) and q['rows'] == int(how[1])
          and q['trackerKind'] == ('advanced' if word == ADV else 'integrated') and q['car'],
          'tracker: named, kind and level right', q)
    if not q['fix']:
        check(q['why'] in ('not_parked', 'no_record', 'shared') and where != 'garage' or q['why'] != 'not_parked',
              'tracker: a car not parked in a garage is not changed (%s)' % q['why'], q)
        try:
            sd.fix(broken, [q['id']])
            check(False, 'tracker: fix refuses a car it cannot change')
        except sd.DoctorError as e:
            check(str(e) == 'cannot_fix', 'tracker: fix refuses a car it cannot change', e)
        check(sd.fix_all(broken) == (broken, []), 'tracker: Fix all leaves a car it cannot change alone')
        stats['not_parked'] += 1
        return None
    out, log = sd.fix(broken, [q['id']])
    check(out == canon(b), 'tracker: fixed back to the exact bytes (word %s, row %s)' % how)
    check(log[0]['kind'] == 'tracker' and log[0]['words'] == int(how[0]) and log[0]['rows'] == int(how[1]), 'tracker: log', log)
    check(not ids(sd.scan(out), 'tracker'), 'tracker: gone after the fix')
    check(q['id'] in next(x for x in res2['stuck'] if x['key'] == 'modshop')['ids'], 'tracker: listed under "mod shop"')
    stats['tracker'] += 1
    stats['tracker_tip'] += unlocked
    stats['personal'] += where == 'personal'
    return r, word, how, q['id']


RIMS = set(nv.rims_data()['rims'])


def strip_rims(b, r):
    """Take every rim part out of vehicle row r's record (the Jubilee the owner got without wheels, 2026-12-05)."""
    def fn(ents, secs):
        i_inv, i_veh = M._sec(ents, M.SEC_INV), M._sec(ents, M.SEC_VEH)
        st = nv._state(secs[i_inv], secs[i_veh])
        key = st['row_keys'][r]
        rec = st['by_key'][key]
        blob = nv._retuned(rec['blob'], [x for x in nv._parts_of(rec['blob']) if x not in RIMS])
        old = nv._record_text(key, rec['blob'])
        assert secs[i_veh].count(old) == 1
        secs[i_veh] = secs[i_veh].replace(old, nv._record_text(key, blob))
    return _edit(b, fn)


def append_rim(b, r, rim):
    """Vehicle row r's record with its rims taken out and `rim` put last: what the 0.6.0 Fix wrote (the owner's Jubilee
    still had no tyres in the game after it, 2026-12-05)."""
    def fn(ents, secs):
        i_inv, i_veh = M._sec(ents, M.SEC_INV), M._sec(ents, M.SEC_VEH)
        st = nv._state(secs[i_inv], secs[i_veh])
        key = st['row_keys'][r]
        rec = st['by_key'][key]
        blob = nv._retuned(rec['blob'], [x for x in nv._parts_of(rec['blob']) if x not in RIMS] + [rim])
        old = nv._record_text(key, rec['blob'])
        assert secs[i_veh].count(old) == 1
        secs[i_veh] = secs[i_veh].replace(old, nv._record_text(key, blob))
    return _edit(b, fn)


def wheels_round(b, old_fix=False):
    """A car's rim parts taken out (garage or out in the world), or (old_fix) left with only a rim put last as 0.6.0's
    Fix did: found as "no wheels", Fix gives the car its catalog build (nv.stock_build) and keeps its own tracker parts,
    only the vehicle section changes, nothing else is found, a second Fix all changes nothing."""
    cs, st = cars(b)
    cat = nv.catalog_data()['by_hash']
    pick = []
    for r, where, ok in cs:
        if not ok or where not in ('garage', 'personal'):
            continue
        rec = st['by_key'][st['row_keys'][r]]
        m = cat.get(rec['model'])
        sb = nv.stock_build(m['id']) if m and m.get('id') else None
        if sb and sb[0] == rec['spec'] and sb[1] == rec['model'] and any(x in RIMS for x in nv._parts_of(rec['blob'])) \
                and sum(1 for k in st['row_keys'] if k == rec['key']) == 1:
            trk = [x for x in nv._parts_of(rec['blob']) if x in nv.TRACKER_PARTS]
            pick.append((r, rec['key'], next(x for x in sb[2] if x in RIMS), list(sb[2]) + trk))
    if not pick:
        return None
    r, key, rim, want = RNG.choice(pick)
    broken = append_rim(b, r, rim) if old_fix else strip_rims(b, r)
    res2 = sd.scan(broken)
    qs = [x for x in res2['problems'] if x['kind'] == 'wheels']
    check(len(qs) == 1 and qs[0]['id'] == 'wheels:%08x' % key and qs[0]['fix'] and qs[0]['auto'] and qs[0]['level'] == 'problem'
          and qs[0]['car'], 'wheels: the car without a rim is found, named and fixable', qs)
    check({x['kind'] for x in res2['problems']} <= {'wheels'}, 'wheels: nothing else found', ids(res2))
    out, log = sd.fix_all(broken)
    check(log and log[0]['kind'] == 'wheels', 'wheels: log', log)
    import app as _app                               # 0.5.7 bug: the job log line read 'who' -> KeyError('who')
    try:
        line = [_app._doctor_line(x) for x in log]
    except Exception as e:
        line = repr(e)
    check(isinstance(line, list) and 'wheels put back on' in line[0], 'wheels: the job log line works (no KeyError who)', line)
    check(other_sections_same(broken, out, {M.SEC_VEH}), 'wheels: only the vehicle section changes')
    ents, secs, *_ = M._load(out)
    st2 = nv._state(secs[M._sec(ents, M.SEC_INV)], secs[M._sec(ents, M.SEC_VEH)])
    check(nv._parts_of(st2['by_key'][key]['blob']) == want, 'wheels: the record holds the catalog build and its own trackers')
    a, c = st['by_key'][key], st2['by_key'][key]
    check(c['spec'] == a['spec'] and c['model'] == a['model'] and c['layout'] == a['layout'] and c['footer'] == a['footer']
          and nv._raw_plate(c['blob']) == nv._raw_plate(a['blob']), 'wheels: spec, model, layout, footer and plate kept')
    check(not sd.scan(out)['problems'], 'wheels: healthy after the fix')
    check(sd.fix_all(out) == (out, []), 'wheels: a second Fix all changes nothing')
    stats['wheels_old' if old_fix else 'wheels'] += 1


def size_round(b):
    """Too big for its slot: a problem with no automatic fix; one byte of room more and it is gone."""
    r = sd.scan(b, room=len(b) - 1)
    q = next((x for x in r['problems'] if x['id'] == 'size'), None)
    check(q is not None and q['level'] == 'problem' and not q['fix'] and q['size'] == len(b) and r['problems'][0]['id'] == 'size',
          'size: too big is found first', q)
    check('size' not in ids(sd.scan(b, room=len(b))), 'size: exactly the room is fine')
    try:
        sd.fix(b, ['size'], room=len(b) - 1)
        check(False, 'size: no automatic fix')
    except sd.DoctorError as e:
        check(str(e) == 'cannot_fix', 'size: no automatic fix', e)
    check(sd.fix_all(b, room=len(b) - 1) == (b, []), 'size: Fix all leaves it (nothing to take out)')
    check(['size'] == next(x for x in r['stuck'] if x['key'] == 'load')['ids'], 'size: listed under "will not load"')
    stats['size'] += 1


pool = HEALTHY[:]
for n in range(ROUNDS):
    b = RNG.choice(pool)
    res = sd.scan(b)
    if res['problems']:
        check(False, 'round %d: a healthy save shows a problem' % n, ids(res))
        continue
    kind = n % 7
    if kind == 5:
        wheels_round(b, old_fix=bool(n // 7 % 2))
        continue
    if kind == 6:
        hidden_round(b)
        continue
    if kind == 0:
        story_round(b, res)
    elif kind == 1:
        watch_round(b)
    elif kind == 2:
        tracker_round(b, res)
    elif kind == 3:
        size_round(b)
    else:
        # everything at once: two story sets, a watch, a tracker, too big. Fix all, then the watch: back to the bytes
        # with only the watch state left changed (s0)
        w = watch_round(b)
        if w is None:
            continue
        pick, wn, s0 = w
        broken = give(s0, wn, pick)
        want = s0
        sets = [(s, nth) for s in sd.STORY_SETS for nth in (0, 1)
                if s[nth] and res['missions'][s['gate']] is False and not owned(b, nth) & s[nth]]
        done = set()
        for s, nth in RNG.sample(sets, min(2, len(sets))):
            if (s['key'], nth) in done:
                continue
            take = sorted(s[nth] - owned(broken, nth) - in_outfits(b, nth) - given(b))   # outfit pieces would be kept
            if len(take) < sd.need(len(s[nth])):
                continue
            broken = give(broken, nth, take)
            done.add((s['key'], nth))
        cs, _ = cars(broken)
        garage = [x for x in cs if x[2] and x[1] == 'garage']
        car = None
        for r_, _, _ in RNG.sample(garage, len(garage)):
            try:
                t = add_tracker(broken, r_)
            except (M.SaveError, AssertionError):
                continue
            if any(x['kind'] == 'tracker' and x['fix'] for x in sd.scan(t)['problems']):
                broken, car = t, r_
                break
        hn = RNG.randint(0, 1)                            # and owned clothes hidden in the wardrobe
        hid = [it for it in shown_pieces(broken, hn) if it not in pick][:RNG.randint(1, 4)]
        for it in hid:
            broken = set_state(broken, it, 0)
            want = set_state(want, it, 15)
        room = len(broken) - RNG.randint(1, 4096)
        r = sd.scan(broken, room=room)
        want_ids = {'size', 'watch:%d' % wn} | {'story:%s:%d' % k for k in done} | ({'tracker:'} if car is not None else set()) \
            | ({'hidden:%d' % hn} if hid else set())
        got = {x if not x.startswith('tracker:') else 'tracker:' for x in ids(r)}
        check(got == want_ids, 'all at once: everything found', (sorted(got), sorted(want_ids)))
        check(r['count'] == sum(1 for x in r['problems'] if x['level'] == 'problem') and r['problems'][0]['id'] == 'size'
              and r['fixable'] == len(done) + (car is not None) + bool(hid), 'all at once: counted, too big first', r['count'])
        out, log = sd.fix_all(broken, room=room)
        r2 = sd.scan(out, room=room)
        check(ids(r2) == {'watch:%d' % wn} | ({'size'} if len(out) > room else set()),
              'all at once: Fix all leaves only the watch tip (and the size while still too big)', (ids(r2), len(out) - room))
        raised = broken                                 # the shown clothes' states grow one byte each ("0" -> "15")
        for it in hid:
            raised = set_state(raised, it, 15)
        if done or car is not None:
            check(len(out) < len(raised), 'all at once: the fixed save is smaller (bar the states of the shown clothes)', (len(out), len(raised)))
        else:
            check(out == raised, 'all at once: with nothing to take out only the states of the hidden clothes change', hid)
        out2, _ = sd.fix(out, ['watch:%d' % wn])
        check(out2 == want, 'all at once: fixed back to the exact bytes (only the watch state stays 0)')
        check(len(out2) <= len(broken) and not ids(sd.scan(out2, room=len(out2))), 'all at once: healthy at the end')
        stats['all'] += 1
check(all(stats[k] for k in ('story', 'story_given', 'watch', 'tracker', 'size', 'all', 'wheels', 'wheels_old', 'hidden', 'hidden_not'))
      or ROUNDS < 14,
      'every kind of break was made and fixed', stats)
# 2026-12-10 the Mud Club merch stall, on its own (the rounds above pick it only by chance): healthy saves from before
# Thrillbillies get half or more of a character's stall stock, as "All clothing" gave it until 0.8.6; found under
# "Stuck on Thrillbillies?", taken out, the exact bytes back; fewer than half (an outfit bought in the mission) is left
_before = stats['stall']
for b in HEALTHY:
    if stats['stall'] - _before >= 3:
        break
    res = sd.scan(b)
    if not res['problems'] and res['missions']['thrillbillies'] is False:
        story_round(b, res, only='stall')
check(stats['stall'] - _before >= 1, 'the stall set was given too early, found and taken out on its own (%d saves)'
      % (stats['stall'] - _before), stats)
print('  rounds %d: %s (%.0f s)' % (ROUNDS, stats, time.time() - T0))

# ---------------------------------------------------------------- 4. a game-made tracker the doctor finds in real saves
real = [(p, q) for p, b in ALL for q in sd.scan(b)['problems'] if q['kind'] == 'tracker']
if real:
    check(all(q['why'] in (None, 'not_parked', 'no_record', 'shared', 'layout') for _, q in real), 'tracker: every why is known')
    check(all((q['why'] is None) == q['fix'] == q['auto'] for _, q in real), 'tracker: fixable exactly when parked with a record')

# ---------------------------------------------------------------- 5. a broken save structure (0.6.0), made on purpose
# Each of the five rules broken in a copy of a healthy save: found as exactly that, under "will not load"; 'registry'
# (rows missing from it) and 'negative' fixed back (the register to the exact bytes), the others listed with no fix.


def inv_edit(b, fn):
    def go(ents, secs):
        i = M._sec(ents, M.SEC_INV)
        secs[i] = fn(secs[i])
    return _edit(b, go)


def span(txt, nth, key):
    e = M._array_end(txt, nth, key)
    return txt.rindex(b'[', 0, e) + 1, e


def broken_ids(res):
    return {x['id'] for x in res['problems'] if x['kind'] == 'broken'}


bstats = {k: 0 for k in sd.BROKEN}
for b in RNG.sample(HEALTHY, min(6, len(HEALTHY))):
    b = canon(b)
    inv = M._invs(M._load(b)[1][M._sec(M._load(b)[0], M.SEC_INV)])
    nth = 0
    v = M._inventory(M._load(b)[1][M._sec(M._load(b)[0], M.SEC_INV)], nth)
    items = M._data(inv[nth].get(M.K_ITEMS))
    # registry: its last entry taken out -> found, fixed back to the exact bytes
    if items:
        last = items[-1]
        x = inv_edit(b, lambda t: t[:span(t, nth, M.K_ITEMS)[1]].rsplit(b',', 1)[0] + t[span(t, nth, M.K_ITEMS)[1]:])
        r = sd.scan(x)
        q = next((y for y in r['problems'] if y['id'] == 'broken:registry:0'), None)
        check(broken_ids(r) == {'broken:registry:0'} and q and q['fix'] and q['auto'] and q['n'] == 1 and q['level'] == 'problem',
              'broken registry: one row missing is found and fixable', (broken_ids(r), q))
        check('broken:registry:0' in next(s_['ids'] for s_ in r['stuck'] if s_['key'] == 'load'), 'broken: listed under "will not load"')
        out, log = sd.fix(x, ['broken:registry:0'])
        check(out == b and log and log[0]['kind'] == 'broken' and log[0]['part'] == 'registry', 'broken registry: fixed back to the exact bytes', log)
        check(sd.fix_all(x)[0] == b, 'broken registry: Fix all fixes it too')
        # the same entry twice: found; 1.2.7: fixed by Save Garage's invrepair (Items listed twice), back to the exact bytes
        y = inv_edit(b, lambda t: M._append(t, nth, M.K_ITEMS, b'%d' % last))
        r = sd.scan(y)
        q = next((z for z in r['problems'] if z['id'] == 'broken:registry:0'), None)
        check(q is not None and q['fix'] and q['auto'] and q.get('via') == 'invrepair',
              'broken registry: a row named twice is found and fixable (invrepair)', q)
        out, log = sd.fix(y, ['broken:registry:0'])
        check(out == b and not broken_ids(sd.scan(out)) and log and log[0]['kind'] == 'broken',
              'broken registry: a row named twice, fixed back to the exact bytes', log)
        bstats['registry'] += 1
    # negative: a quantity made negative -> found, set to 0, only that number changes
    rows = [r_ for r_, q_ in enumerate(v['qty']) if isinstance(q_, int) and q_ > 0]
    if rows:
        r_ = RNG.choice(rows); q0 = v['qty'][r_]
        x = inv_edit(b, lambda t: M._set(t, M._qty_span(t, nth), r_, q0, -q0))
        r = sd.scan(x)
        check(broken_ids(r) == {'broken:negative:0'}, 'broken negative: found', broken_ids(r))
        out, log = sd.fix(x, ['broken:negative:0'])
        want = inv_edit(b, lambda t: M._set(t, M._qty_span(t, nth), r_, q0, 0))
        check(out == want and not broken_ids(sd.scan(out)), 'broken negative: set to 0, nothing else changes')
        bstats['negative'] += 1
    # dupe: one row given another row's id (a row no other row hangs under)
    free = [r_ for r_ in range(1, len(v['guid'])) if v['guid'][r_] not in v['parents']]
    if free:
        r_ = RNG.choice(free)
        x = inv_edit(b, lambda t: M._set(t, span(t, nth, M.K_GUID), r_, v['guid'][r_], v['guid'][0]))
        r = sd.scan(x)
        check(broken_ids(r) == {'broken:dupe:0'} and not r['fixable'], 'broken dupe: found, no automatic fix', broken_ids(r))
        bstats['dupe'] += 1
    # link: a row under a parent that is not there
    x = inv_edit(b, lambda t: M._set(t, span(t, nth, M.K_PARENT), 0, v['parent'][0], len(v['parents']) + 7))
    r = sd.scan(x)
    check(broken_ids(r) == {'broken:link:0'}, 'broken link: found', broken_ids(r))
    bstats['link'] += 1
    # rows: one column a value longer than the others -> only 'rows' for that inventory
    x = inv_edit(b, lambda t: M._append(t, nth, M.K_QTY, b'1'))
    r = sd.scan(x)
    check(broken_ids(r) == {'broken:rows:0'}, 'broken rows: found, nothing guessed', broken_ids(r))
    bstats['rows'] += 1
check(all(bstats.values()), 'every kind of broken structure was made and found', bstats)
r = sd.scan(HEALTHY[0])
check(r['score'] == 100 and [c['key'] for c in r['checks']] == ['structure', 'story', 'wardrobe', 'variants', 'cars', 'wheels', 'watch',
                                                                  'kenton', 'bank']
      and not any(c['n'] for c in r['checks']), 'a healthy save: score 100, every check clean', r.get('checks'))
check(sd.scan(HEALTHY[0], room=len(HEALTHY[0]) - 1)['score'] == 80 and sd._score([]) == 100
      and sd._score([{'kind': k, 'level': 'problem'} for k in ('broken', 'size', 'story', 'wheels') for _ in range(9)]) == 5,
      'the score: 20 for a kind of problem, never below 5')
print('  broken structures: %s (%.0f s)' % (bstats, time.time() - T0))

print('%d passed, %d failed (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
