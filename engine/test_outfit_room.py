"""2026-12-16 Outfit studio 2 (Trial): engine/outfit_room.py and its spots in app.py. A plain script: PASS/FAIL counts, exit 0
only when every check passes. No network, no PS5; every save is read into memory only (a save written to is a copy in memory).

  A rule       cap(n) = max(7217 + 300, n), over(n, add), the detail in Save Garage's words
  B the others Save Garage's own stop is not changed for anybody else: items.item_over, items.apply and its globals, OE.items,
               neon_outfits' copy of the rule, and items.apply itself still refuses a full list (the Items page, gifts, all
               clothes go through it), before and after the outfits' write ran
  C full list  engine/testdata/vehicles/save01.dat (Lucia 5,832 things, past Save Garage's stop): new clothes go into a free
               place: Save Garage's own OE.apply refuses (item_limit, the bug), the check of one place and Prepare both say
               yes, the place reads back piece by piece, only those pieces are new, nothing owned is lost, Save Doctor finds
               nothing new, the same edit again changes nothing
  D over ours  the same with outfit_room.SEEN lowered (a list past our number): the check and Prepare both refuse item_limit,
               name the place and the first piece with no room; a pasted code leaves those pieces out (lookcodes' room)
  E earrings   two earrings at one place (one or both not owned) are refused slot_clash with the piece, check and Prepare
               alike; written the old way they lock the outfit (OE.check on the result), which proves the rule; a record the
               save holds already is not refused by it; an earring of item list 1 (allowUnwritten) is compared too
  F the page   a refusal of /api/outfit_editor_check without soft answers {error, detail, why, piece}; OE_SAY has a sentence
               for every code the check and the write can give
  G more saves optional: python -I -B engine/test_outfit_room.py <saves.json: [{path} or path]> [2,5,6,7,11]: C on each
               (Lucia; a free place, else a place that is not worn), with three new pieces. The paths are never printed.
python -I -B engine/test_outfit_room.py"""
import io
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(errors='replace')
import app  # noqa: E402
import lookcodes as L  # noqa: E402
import money  # noqa: E402
import neon_outfits as NO  # noqa: E402
import outfit_room as R  # noqa: E402
import save_doctor  # noqa: E402
from sgx import featurelib as fl  # noqa: E402
from sgx import items  # noqa: E402
from sgx import money as sgmoney  # noqa: E402
from sgx import outfiteditor as OE  # noqa: E402
from sgx import outfitshare as osh  # noqa: E402

passed = failed = 0
T0 = time.time()
app.log = lambda m: None
WHO = OE.WHO
GEN = 'cbe62f7c'
ITEM_OVER, ITEMS_APPLY, OE_ITEMS = items.item_over, items.apply, OE.items
ITEMS_GLOBALS = dict(vars(items))


def check(ok, name, info=''):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print('PASS' if ok else 'FAIL', name, '' if ok else str(info)[:500], flush=True)
    return ok


def h8(g):
    return '%08x' % (g & 0xffffffff)


def code_of(f):
    """(why, piece) of an app.Fail of the Outfit editor (_oe_fail), or (code, None) of another."""
    return (getattr(f, 'why', None), getattr(f, 'piece', None)) if hasattr(f, 'why') else (getattr(f, 'code', repr(f)), None)


def fail_of(fn, *a):
    try:
        fn(*a)
    except (app.Fail, fl.FeatureError) as e:
        return e
    return None


NOW = {'p': None}
app._find_slot = lambda n: {'base': NOW['p']} if n == 'T' else None


def ev_of(b, who):
    s = fl.Save(b)
    return OE._Evidence(s.text(OE.SEC), s.text(sgmoney.SEC_INV), who)


def doctor(b):
    s = save_doctor.scan(b)
    return {(p.get('kind'), p.get('id')) for p in s.get('problems') or []}, s.get('ok', True)


def place_for(b, n):
    """A place of character n the Prepare may write: a free listed one while the save holds fewer than the 10 outfits the
    game lists (app._oe_ten), else a listed one with an outfit that is not worn (replaced)."""
    c = OE.read(b)['characters'][n]
    worn = (c.get('current') or {}).get('slot')
    ok = [s for s in c['slots'] if s['slot'] != worn and s.get('listed', True) and int(s['slot'], 16) != getattr(OE.O, 'HIDDEN', 0xa1205245)]
    free = [s for s in ok if s.get('empty') or s.get('leftover')]
    if sum((app._oe_places(b).get(n) or {}).values()) >= NO.LIST_LIMIT:
        free = []
    used = [s for s in ok if not (s.get('empty') or s.get('leftover'))]
    return (free or used)[0]['slot'], bool(free)


def usual_of(b, n):
    c = OE.read(b)['characters'][n]
    shown, model, guess = c['shown'], c['modelStates'], c['guessStates']
    return lambda g: int((shown.get(h8(g)) or [None])[0] or model.get(h8(g)) or guess.get(h8(g)) or h8(OE.BASE), 16)


def edit_of(who, place, kits, allow=False):
    return {who: {'slots': {place: dict({'kits': [[h8(g), h8(s)] for g, s in kits], 'label': GEN}, **({'allowUnwritten': True} if allow else {}))}}}


def new_pieces(path, n, place, k, kind='clothing'):
    """k garments character n of the save at path does not own, that the write adds, each at its own wardrobe place (clothes),
    each fine alone (the check of one place says nothing against it) -> [(garment, state)]."""
    NOW['p'] = path
    b = open(path, 'rb').read()
    who, ev, usual, out, at = WHO[n], ev_of(b, WHO[n]), usual_of(b, n), [], set()
    for g in sorted(items.ITEMS):
        e = items.ITEMS[g]
        if e['k'] != kind or ev.catalog(g) != 'mine' or g in ev.owned or g in items.OWNER_ONLY or e['s'] in at and kind == 'clothing':
            continue
        if (g in money.STORY_GARMENTS) or (g in money.LUXURY_WATCHES) or (NO is not None and (g in NO.not_shown() or NO.owner_only(g, n))):
            continue
        st = usual(g)
        if ev.garment(g, st):
            continue
        r = app.outfit_editor_check('T', edit_of(who, place, [(g, st)]), True)
        if r['refused'] or r['problems'][who][place]:
            continue
        out.append((g, st))
        at.add(e['s'])
        if len(out) == k:
            break
    return out


def written_ok(tag, b, nb, n, place, kits):
    """C's checks of a write: piece by piece, owned, Save Doctor, the same again."""
    who = WHO[n]
    x = OE.export(nb, who, place)
    check(x['kits'] == [[h8(g), h8(s)] for g, s in kits] and x['label'] == GEN, '%s: the place reads back piece by piece (Save Garage\'s reader)' % tag, x)
    c = next(s for s in OE.read(nb)['characters'][n]['slots'] if s['slot'] == place)
    check([[k['id'], k['state']] for k in c['kits']] == [[h8(g), h8(s)] for g, s in kits], '%s: OE.read shows the same pieces' % tag)
    o0 = {w: ev_of(b, w).owned for w in WHO}
    o1 = {w: ev_of(nb, w).owned for w in WHO}
    added = {g for g, _ in kits} - o0[who]
    check(all(o0[w] <= o1[w] for w in WHO), '%s: nothing the player owned is lost' % tag)
    check(o1[who] - o0[who] == added and o1[WHO[1 - n]] == o0[WHO[1 - n]], '%s: only the new pieces are added, to %s only (%d)' % (tag, who, len(added)),
          sorted(map(h8, o1[who] - o0[who])))
    c0, c1 = sgmoney.item_counts(b), sgmoney.item_counts(nb)
    check(c1[n] - c0[n] == len(added) and c1[1 - n] == c0[1 - n], '%s: %s has %d things now (%d before)' % (tag, who, c1[n], c0[n]))
    d0, _ = doctor(b)
    d1, ok = doctor(nb)
    check(ok and not (d1 - d0), '%s: Save Doctor finds nothing new' % tag, sorted(map(str, d1 - d0))[:4])
    try:
        nb2, _, cnt, _ = app._list_and_editor(nb, [], edit_of(who, place, kits), None)
        check(nb2 == nb and not cnt, '%s: the same edit again changes nothing' % tag)
    except app.Fail as e:
        check(False, '%s: the same edit again is not refused' % tag, code_of(e))


def full_list(tag, path, n=0, k=3):
    """C on one save: k new pieces into one place of character n, through the check and Prepare."""
    NOW['p'] = path
    b = open(path, 'rb').read()
    who = WHO[n]
    have = sgmoney.item_counts(b)[n]
    place, free = place_for(b, n)
    kits = new_pieces(path, n, place, k)
    NOW['p'] = path
    if not check(len(kits) == k, '%s: %d new pieces that are fine alone (%s has %d things, %s place)' % (tag, k, who, have, 'a free' if free else 'a used'), kits):
        return None
    edit = edit_of(who, place, kits)
    sg = fail_of(OE.apply, b, edit)
    if items.item_over(have, k):
        check(isinstance(sg, fl.FeatureError) and str(sg) == 'item_limit', '%s: Save Garage\'s own OE.apply refuses it (item_limit at %d: the bug)' % (tag, items.money.item_cap(have)), sg)
        check(str(fail_of(items.apply, b, {'add': [{'owner': who, 'item': h8(g)} for g, _ in kits]})) == 'item_limit',
              '%s: items.apply (the Items page, gifts, all clothes) still stops at Save Garage\'s number' % tag)
    else:
        print('NOTE %s: %s has room under Save Garage\'s own number too (%d things)' % (tag, who, have))
    r = app.outfit_editor_check('T', edit, True)
    check(r['refused'] is None and r['problems'] == {who: {place: []}}, '%s: the check of one place says yes' % tag, r)
    check(app.outfit_editor_check('T', edit) == {'problems': {who: {place: []}}}, '%s: the check without soft says yes' % tag)
    try:
        nb, _plog, cnt, _ = app._list_and_editor(b, [], edit, None)
    except app.Fail as e:
        check(False, '%s: Prepare writes it' % tag, code_of(e))
        return None
    check(cnt == 1, '%s: Prepare writes it (one place)' % tag)
    written_ok(tag, b, nb, n, place, kits)
    return b, nb, place, kits


# ---------------------------------------------------------------------------------------------------------------- A rule
check(R.SEEN == 7217 == app.TATTOO_ITEMS_SEEN and R.HEAD == 300, 'A. SEEN is the most the game wrote here (app.TATTOO_ITEMS_SEEN), HEAD 300')
check(R.cap(0) == R.cap(7517) == 7517 and R.cap(8000) == 8000, 'A. cap(n) = max(7517, n)')
check(not R.over(7232, 285) and R.over(7232, 286) and not R.over(9000, 0) and R.over(9000, 1) and not R.over(7517, 0),
      'A. over(): 7,232 + 285 fits, + 286 does not; adding none never passes; a list past the cap takes nothing more')
check(R.detail('lucia', 7232, 3) == 'lucia: 7232 in use, 3 to add, at most 7517', 'A. the detail in Save Garage\'s words')
check(R.SEEN + R.HEAD > items.money.item_cap(0, items.ITEM_MAX, items.ITEM_HEADROOM), 'A. ours is above Save Garage\'s (%d)' % items.money.item_cap(0))


def others_keep_their_stop(when):
    check(items.item_over is ITEM_OVER and items.apply is ITEMS_APPLY and OE.items is OE_ITEMS and items.apply.__globals__ is vars(items),
          'B. %s: items.item_over, items.apply and OE.items are Save Garage\'s own' % when)
    check(all(vars(items).get(k) is v for k, v in ITEMS_GLOBALS.items()) and set(vars(items)) == set(ITEMS_GLOBALS),
          'B. %s: no global of engine/sgx/items.py changed' % when)
    check(items.item_over(5792, 1) and not items.item_over(5791, 1) and NO._sg_item_over(5792, 1) and sgmoney.item_over(5792, 1),
          'B. %s: Save Garage\'s stop is 5,792 for everybody else (items, neon_outfits, money)' % when)


others_keep_their_stop('before')
x = R._Items(items)
check(x.apply is not items.apply and x.apply.__code__ is items.apply.__code__ and x.apply.__globals__['item_over'] is R.over
      and x.ITEMS is items.ITEMS and x.OWNER_ONLY is items.OWNER_ONLY, 'B. the outfits\' items: Save Garage\'s apply with our rule, the rest as it is')

# ------------------------------------------------------------------------------------------------------- C the full list
SAVE01 = os.path.join(HERE, 'testdata', 'vehicles', 'save01.dat')
got = full_list('C. save01', SAVE01)
others_keep_their_stop('after the outfits\' write')
check(not any(t.name == 'outfit-warm' for t in threading.enumerate()) and not app.STATE_ASKED.is_set(),
      'C. no warm-up thread in a test (only main() starts it)')

# ------------------------------------------------------------------------------------------------------- D past our number
if got:
    b, nb, place, kits = got
    have = sgmoney.item_counts(b)[0]
    seen = R.SEEN
    R.SEEN = have - R.HEAD + 1                          # a list with room for one more thing only
    try:
        NOW['p'] = SAVE01
        edit = edit_of('lucia', place, kits)
        r = app.outfit_editor_check('T', edit, True)
        ref = r['refused'] or {}
        check(ref.get('code') == 'item_limit' and ref.get('piece') == h8(kits[1][0]) and ref.get('slot') == place and ref.get('who') == 'lucia'
              and 'no room' in ref.get('text', ''), 'D. the check refuses item_limit with the place and the first piece with no room', r)
        f = fail_of(app._list_and_editor, b, [], edit, None)
        check(isinstance(f, app.Fail) and f.code == 'outfit_refused' and code_of(f) == ('item_limit', h8(kits[1][0])) and place in f.detail,
              'D. Prepare refuses the same (outfit_refused, why item_limit, the same piece, the place named)', (f, code_of(f)))
        one = edit_of('lucia', place, kits[:1])
        check(app.outfit_editor_check('T', one, True)['refused'] is None and fail_of(app._list_and_editor, b, [], one, None) is None,
              'D. one new piece still fits: check and Prepare say yes')
        a = L.apply(b, 'lucia', place, osh.encode('lucia', [[h8(g), h8(s)] for g, s in kits], GEN, 0))
        check([x['id'] for x in a['pieces']] == [h8(kits[0][0])] and [(x['id'], x['why']) for x in a['left']] == [(h8(g), 'item_limit') for g, _ in kits[1:]],
              'D. a pasted code: the pieces with no room stay out (item_limit), the one that fits goes in (lookcodes\' room)', (a['pieces'], a['left']))
    finally:
        R.SEEN = seen
    a = L.apply(b, 'lucia', place, osh.encode('lucia', [[h8(g), h8(s)] for g, s in kits], GEN, 0))
    check(not a['left'] and [x['id'] for x in a['pieces']] == [h8(g) for g, _ in kits] and all(x['add'] for x in a['pieces']),
          'D. with our number the pasted code keeps all three (they are added)', (a['pieces'], a['left']))
    NOW['p'] = SAVE01
    check(app.share_apply('T', 'lucia', place, osh.encode('lucia', [[h8(g), h8(s)] for g, s in kits], GEN, 0))['problems'] == [],
          'D. /api/share_apply\'s check says yes too')

# ---------------------------------------------------------------------------------------------------------- E two earrings
NOW['p'] = SAVE01
b = open(SAVE01, 'rb').read()
place, _ = place_for(b, 0)
ears = new_pieces(SAVE01, 0, place, 2, kind='piercing')
ev = ev_of(b, 'lucia')
if check(len(ears) == 2 and len({items.ITEMS[g]['s'] for g, _ in ears}) == 1, 'E. two earrings Lucia does not own, at one wardrobe place', ears):
    edit = edit_of('lucia', place, ears)
    check(OE.check(b, edit) == {'lucia': {place: []}}, 'E. Save Garage\'s own check lets them in (no slot for a piece not owned)')
    r = app.outfit_editor_check('T', edit, True)
    check(r['refused'] and r['refused']['code'] == 'slot_clash' and r['refused']['piece'] == h8(ears[1][0]),
          'E. our check refuses slot_clash and names the second earring', r)
    f = fail_of(app._list_and_editor, b, [], edit, None)
    check(code_of(f) == ('slot_clash', h8(ears[1][0])), 'E. Prepare refuses the same', code_of(f))
    nb, _ = R.apply(b, edit)                          # written the old way (without places()): the lock the save audit found
    ev1 = ev_of(nb, 'lucia')
    check(all(ev1.rowmap.get(g) == int(items.ITEMS[g]['s'], 16) for g, _ in ears), 'E. the write gives each new earring the catalogue\'s place (what places() expects)')
    check(str(fail_of(OE.check, nb, edit)) == 'slot_clash', 'E. once written, the outfit is refused for ever (OE.check on the result: the bug)')
    check(fail_of(R.places, nb, edit) is None, 'E. a record the save holds exactly so already is not refused by places()')
    mine = next(((g, usual_of(b, 0)(g)) for g in sorted(ev.owned) if (items.ITEMS.get(g) or {}).get('k') == 'piercing'
                 and items.ITEMS[g]['s'] == items.ITEMS[ears[0][0]]['s'] and not ev.garment(g, usual_of(b, 0)(g))), None)
    if mine:
        r = app.outfit_editor_check('T', edit_of('lucia', place, [mine, ears[0]]), True)
        check(r['refused'] and (r['refused']['code'], r['refused']['piece']) == ('slot_clash', h8(ears[0][0])),
              'E. an earring she owns and one she does not: refused, the new one named', r)
    else:
        print('NOTE E: Lucia owns no earring here that is fine alone: the owned + new case was not run on this save')
    one = app.outfit_editor_check('T', edit_of('lucia', place, ears[:1]), True)
    check(one['refused'] is None, 'E. one earring alone still goes in', one)
    # 2026-12-16 (review): an earring of item list 1 (not 'mine': only allowUnwritten lets it in, the write adds no row) sits
    # at its catalogue place too, so it is compared there as well; before, it kept no place and two earrings passed
    u0 = usual_of(b, 0)
    l1 = [g for g in sorted(items.ITEMS) if items.ITEMS[g]['k'] == 'piercing' and g not in ev.owned and ev.catalog(g) != 'mine'
          and items.ITEMS[g].get('s') == items.ITEMS[ears[0][0]]['s'] and g not in {x for x, _ in ears}]

    def alone_ok(g):                              # fine alone with allowUnwritten (some are the other body's)
        r = app.outfit_editor_check('T', edit_of('lucia', place, [(g, u0(g))], allow=True), True)
        return not r['refused'] and set(r['problems']['lucia'][place]) <= {'unwritten_garment'}   # the word allow lets in
    l1 = [g for g in l1 if alone_ok(g)][:1]
    if check(l1, 'E. an earring of item list 1 Lucia does not own, at the same place', len(l1)):
        e1 = edit_of('lucia', place, [ears[0], (l1[0], u0(l1[0]))], allow=True)
        f = fail_of(R.places, b, e1)
        check(str(f) == 'slot_clash' and getattr(f, 'detail', None) == h8(l1[0]),
              'E. with allowUnwritten: a new earring and one of item list 1 at one place: places() refuses, the list 1 one named',
              (f, getattr(f, 'detail', None)))
        r = app.outfit_editor_check('T', e1, True)
        check(r['refused'] and (r['refused']['code'], r['refused']['piece']) == ('slot_clash', h8(l1[0])),
              'E. our check says the same', r)
        check(fail_of(R.places, b, edit_of('lucia', place, [(l1[0], u0(l1[0]))], allow=True)) is None,
              'E. the item list 1 earring alone is not refused by places()')

    # ------------------------------------------------------------------------------------------------------- F the page
    class FakeH(app.H):
        def __init__(self, path, body):
            raw = json.dumps(body).encode()
            self.path, self.headers, self.rfile, self.client_address = path, {'Content-Length': str(len(raw))}, io.BytesIO(raw), ('127.0.0.1', 1)
            self.sent = None

        def _local_only(self):
            return True

        def _authorized(self):
            return True

        def _send(self, code, obj=None, **k):
            self.sent = (code, obj)
    was = {k: app.STATE.get(k) for k in ('console', 'session')}
    # a made-up console and session, as test_lookcodes has them: never contacted, nothing read from the folder (_find_slot is ours)
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=os.path.join(HERE, 'no-such-session'))
    h = FakeH('/api/outfit_editor_check', {'slot': 'T', 'edit': edit})
    h.do_POST()
    check(h.sent and h.sent[0] == 409 and h.sent[1].get('error') == 'outfit_refused' and h.sent[1].get('why') == 'slot_clash'
          and h.sent[1].get('piece') == h8(ears[1][0]) and 'slot_clash' in h.sent[1].get('detail', ''),
          'F. /api/outfit_editor_check without soft: {error, detail, why, piece}', h.sent)
    h = FakeH('/api/outfit_editor_check', {'slot': 'T', 'edit': edit, 'soft': True})
    h.do_POST()
    check(h.sent and h.sent[0] == 200 and h.sent[1]['refused']['code'] == 'slot_clash', 'F. with soft: the refusal as data, as before', h.sent)
    h = FakeH('/api/outfit_editor_check', {'slot': 'NOPE', 'edit': edit})
    h.do_POST()
    check(h.sent and h.sent[0] == 409 and set(h.sent[1]) == {'error', 'detail'}, 'F. any other refusal answers as before (no why)', h.sent)
    app.STATE.update(was)

CODES = (set(OE.HARD_CODES) | set(OE.ACK_CODES) | set(OE.ALLOWED_CODES)
         | {'bad_request', 'not_offered', 'too_many_kits', 'unnamed_outfit', 'slot_worn', 'slot_unknown', 'slot_clash', 'bad_label',
            'unverified_flag', 'outfits_layout', 'items_layout', 'verify_failed', 'item_limit', 'guid_overflow', 'inventory_damaged',
            'story_garment', 'hideout_watch', 'hidden_place', 'list_full', 'look_garment'})
check(not CODES - set(app.OE_SAY), 'F. OE_SAY has a sentence for every code the check and the write can give', sorted(CODES - set(app.OE_SAY)))
f = app._oe_fail(OE._where(fl.FeatureError('item_limit', '1d5192cc (lucia: 7517 in use, 1 to add, at most 7517)'), 'lucia', 0xfd375f91))
check((f.why, f.piece) == ('item_limit', '1d5192cc') and 'no room' in f.detail and 'lucia:fd375f91' in f.detail, 'F. _oe_fail carries why and piece', f.detail)

# ------------------------------------------------------------------------------------------------------- G more saves
if len(sys.argv) > 1:
    rows = json.load(open(sys.argv[1], encoding='utf-8'))
    pick = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else range(len(rows))
    for i in pick:
        p = rows[i]['path'] if isinstance(rows[i], dict) else rows[i]
        full_list('G. save %d' % i, p)
    others_keep_their_stop('after the more saves')

print('%d passed, %d failed (%.0f s)' % (passed, failed, time.time() - T0))
sys.exit(1 if failed else 0)
