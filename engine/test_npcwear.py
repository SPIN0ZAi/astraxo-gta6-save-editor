"""2026-12-16 Clothes of characters (Trial, engine/npcwear.py): an NPC piece that no shop sells goes on Jason together with
its drawing data (VIce Studio's way, by Loomirr). Saves are only read; nothing is written back or sent.

PART A, no save needed: the 17 records come back as the exact text of VIce's cast-layers.json (its sha256 per record, and
  the file itself where it is on this PC); every piece has a known wardrobe slot, is no shop piece and not on the PS5's
  drop list; offers(); every refusal code has words in app.NPCWEAR_SAY; the Prepare's 'npcWear' reaches the writer from both
  /api/patch routes and the library editor refuses it; a refusal becomes npcwear_refused with words.
PART B, real saves (testdata/learn, testdata/vehicles and the editor's own downloads in this home folder, read only), one
  per layout (Jason's pointers, free cache entries, kits worn, the look he has on), at least 20 where Jason can take it:
  Dook's jeans alone and Dook's whole outfit. Only PlayerAppearance and the inventory change; exactly the asked kits are
  worn, the replaced one of the same slot is gone and every other kit stays in its order; each kit has exactly one cache
  entry, equal to the data byte for byte; no other cache entry changed but the empty ones taken (12..21, never 22); the
  jeans' wardrobe row is marked worn with its state and the old bottoms' row is not, every other row and Lucia's inventory
  stay; the same again changes nothing; undo gives the save back byte for byte; the Outfit editor, the Characters page and
  Save Doctor read the result as before. With another character's look on (Characters: Dook, Kodak), the look's pieces and
  their cache entries stay and the look still reads as on.
PART C, refused with no change: a full cache, a save without the cache, the data without the record, Lucia asked for
  Jason's piece, an unknown piece or state, two pieces in one slot, the pointers on a saved outfit, the record in a place the
  game uses, the piece's row in another slot, kits not in the game's text form, a broken clothing table, the item cap.

Run: python -I -B -X utf8 engine/test_npcwear.py"""
import glob
import hashlib
import json
import os
import sys
import time
from pathlib import Path

T0 = time.time()

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import characters as C  # noqa: E402
import money as M  # noqa: E402
import neon_outfits as NO  # noqa: E402
import npcwear as N  # noqa: E402
import npcwear_data as D  # noqa: E402
import save_doctor  # noqa: E402
from sgx import outfiteditor as OE  # noqa: E402
from sgx161 import charlooks as CL  # noqa: E402

ok = bad = 0


def check(c, what, detail=''):
    global ok, bad
    if c:
        ok += 1
        print('PASS', what)
    else:
        bad += 1
        print('FAIL', what, detail)


def refused(fn):
    try:
        fn()
    except N.NpcWearError as e:
        return e.code
    return None


JEANS, BASE, BOTTOMS = 'c3eec7e4', '44e21c90', '7b3af719'
VICE = Path.home() / 'Desktop' / 'Astra XO' / 'playable-npc-research' / 'vice-studio-2026-12-16' / 'assets' / 'cast-layers.json'

# ------------------------------------------------------------------------------------------------- A
recs = N.records()
check(list(recs) == list(D.ORDER) and len(recs) == 17, 'A: 17 records, one per piece')
check(all(hashlib.sha256(v).hexdigest() == D.RECORD_SHA[k] for k, v in recs.items()), 'A: each record has its sha256')
if VICE.exists():
    raw = VICE.read_bytes()
    lines = [ln[:-1] if ln.endswith(b',') else ln for ln in raw.split(b'\n') if ln.startswith(b'{')]
    check(hashlib.sha256(raw).hexdigest() == D.SOURCE_SHA and sorted(lines) == sorted(recs.values()),
          "A: the records are VIce's cast-layers.json lines byte for byte")
else:
    print('A: VIce Studio folder not on this PC, its file not compared')
check(all(json.loads(v)['$0x65121749']['$data'] == '0x' + k for k, v in recs.items()), 'A: each record is of its own piece')
check(all(json.dumps(json.loads(v), separators=(',', ':')).encode() != v for k, v in recs.items() if k == JEANS),
      'A: the jeans record repeats keys (a json round trip would change it: the writer never does one)')
slots = {s['slot'] for s in NO.custom_slots()}
shop = {g['item'] for n in (0, 1) for g in NO.garment_catalog(n)} | set(NO.catalog()['by_item'])
drop = set(NO.catalog().get('dropped', ()))
check(all(p['slot'] in slots and p['slot'] in N.SLOT_NAME for p in D.PIECES), 'A: every piece has a known wardrobe slot')
check(not any(int(p['kit'], 16) in shop or int(p['kit'], 16) in drop for p in D.PIECES), 'A: no piece is sold in a shop or on the drop list')
check(all(BASE in p['states'] and p['body'] == 'jason' and p['wearers'] for p in D.PIECES), 'A: every piece has the base state, a body, wearers')
check(all(s in recs[k].decode() for o in D.OUTFITS for k, s in o['pieces']), "A: Dook's outfits use states their records hold")
off = N.offers()
check(off['characters']['lucia'] == [] and len(off['characters']['jason']) == 17 and off['characters']['jason'][0]['kit'] == JEANS
      and 'Dook' in off['characters']['jason'][0]['wearers'] and off['characters']['jason'][0]['seen'], 'A: offers(): Jason, the jeans first')
check({o['id'] for o in off['outfits']} == {'dook', 'dook_party', 'dook_boots'} and len(OUTFIT := N.OUTFITS['dook']['pieces']) == 9,
      "A: Dook's three outfits, the cross-patch one has 9 pieces")

import app  # noqa: E402
codes = {'layout', 'not_worn', 'no_cache_room', 'slot_twice', 'cache_conflict', 'row_conflict', 'too_many', 'items_limit',
         'wrong_body', 'unknown_kit', 'bad_state', 'bad_request', 'verify_failed'}
check(codes <= set(app.NPCWEAR_SAY) and all("'%s'" % c in N.__doc__ or c in N.__doc__ for c in codes),
      'A: every refusal code is in the module text and has words', sorted(codes - set(app.NPCWEAR_SAY)))
check(app._npcwear_apply(b'x', None) == (b'x', 0) and app._npcwear_apply(b'x', []) == (b'x', 0), 'A: nothing asked: the save as it was, 0')
try:
    app._npcwear_apply(b'x', [{'inv': 0, 'kit': JEANS}])
    e = None
except app.Fail as x:
    e = x
check(e is not None and e.code == 'npcwear_refused' and 'made for the other character' in e.detail, 'A: Lucia and the jeans: npcwear_refused, with words', e and e.detail)
try:
    app.job_patch(app.LIBEDIT_FILE, [], npcwear=[{'inv': 1, 'kit': JEANS}])
    e = None
except app.Fail as x:
    e = x
check(e is not None and e.code == 'bad_request', 'A: the library editor refuses it, never drops it')
src = (HERE / 'app.py').read_text('utf-8')
check(src.count("body.get('npcWear')") == 2 and src.count("'/api/npcwear'") == 1 and 'npcwear=None' in src
      and "data, nw_n = _npcwear_apply(data, npcwear, pol)" in src
      and src.index('_npcwear_apply(data, npcwear') > src.index('_list_and_editor(first, todo, oe, mp)'),
      'A: both /api/patch routes hand npcWear on, after money.patch and the Outfit editor; the read route is there')

# ------------------------------------------------------------------------------------------------- B
H = os.path.expanduser('~')
files = sorted(glob.glob(str(HERE / 'testdata' / '*' / 'save*.dat')))
files += sorted(glob.glob(H + '/GTA6SaveEditor/consoles/*/sessions/*/dec/**/SARC*', recursive=True), key=os.path.getmtime, reverse=True)
seen, saves = set(), []
for f in files:
    try:
        b = open(f, 'rb').read()
    except OSError:
        continue
    h = hashlib.sha256(b).hexdigest()
    if b[:4] != b'JSAV' or h in seen:
        continue
    seen.add(h)
    saves.append((h[:10], b))
    if len(saves) >= 220:                              # the testdata and the newest downloads: enough layouts, a few minutes
        break
print('B: %d distinct saves read' % len(saves))


def sig(b):
    """The layout of Jason's part of a save: pointers, empty cache entries, how many kits worn, the look on."""
    r = {x['inv']: x for x in N.read(b)}.get(1)
    if not r or r['problem']:
        return ('problem', r and r['problem'])
    t = C._section(b)
    try:
        look = C._state(t, 1)['now']                     # the look on (characters.read without its slow 'again')
    except C.PlayAsError:
        look = None
    return (r['worn'], min(r['free'], 9), len(CL.worn_state(t, 'jason')['kits'][1]) // 5, look)


def parts(b):
    ents, secs, *_ = M._load(b)
    return ents, secs, M._sec(ents, N.SEC_LOOKS), M._sec(ents, N.SEC_INV)


def rows_of(b, nth):
    return NO._closet(M._invs(parts(b)[1][parts(b)[3]])[nth], nth)['rows']


_READ = {}


def readers(b):
    """What the Outfit editor, the Characters page and Save Doctor say of a save, the parts this must not move: the Outfit
    editor's Lucia whole and Jason's saved outfits and labels (his outfit worn, what he owns and shows do change), each
    character's look, Save Doctor's verdict."""
    h = hashlib.sha256(b).digest()
    if h not in _READ:
        oe = OE.read(b)
        cs = {c['key']: c for c in oe['characters']}
        slots = [dict(x, kits=[{k: v for k, v in kit.items() if k != 'worn'} for kit in x.get('kits') or []]) for x in cs['jason']['slots']]
        o = (oe['feature'], cs['lucia'], cs['jason']['problem'], slots, cs['jason']['labels'])     # 'worn' of a saved outfit's
        # kit says whether it is worn now: the replaced piece is not
        ch = [(x['inv'], x['now'], x['problem']) for x in C.read(b)]
        sd = save_doctor.scan(b)
        _READ[h] = (o, ch, (sd.get('ok'), sd.get('count'), sorted((p.get('kind'), str(p.get('id'))) for p in sd.get('problems', []))))
    return _READ[h]


def norm(b):
    """The save as this editor writes any save it changes (money._rebuild: the game's zero padding)."""
    ents, secs, gaps, head, tail = M._load(b)
    return M._rebuild(head, [list(e) for e in ents], secs, gaps, tail)


def full_check(tag, b, wants, look=None, deep=True):
    """apply + everything PART B promises (the three readers only when deep: they take seconds); True when it was written,
    else the refusal's code."""
    try:
        out, log = N.apply(b, wants)
    except N.NpcWearError as e:
        return e.code
    e1, s1, ia, ii = parts(b)
    e2, s2, _, _ = parts(out)
    check([e[0] for e in e1] == [e[0] for e in e2] and all(s1[k] == s2[k] for k in range(len(s1)) if k not in (ia, ii)),
          '%s: only PlayerAppearance and the inventory change' % tag)
    a1, a2 = CL.worn_state(s1[ia], 'jason'), CL.worn_state(s2[ia], 'jason')
    old, new = a1['kits'][1], a2['kits'][1]
    want = [(w['kit'], w.get('state', BASE)) for w in wants]
    wslots = {N.PIECES[k]['slot'] for k, _ in want}
    smap = N._state(s1[ia], s1[ii], 1)['slots']
    gone = [x for x in old if '%08x' % smap.get(int(x[0], 16), 0) in wslots and x not in want]
    kept = [x for x in old if x not in gone]
    check(new == kept + [x for x in want if x not in kept], '%s: exactly the asked kits are worn, the rest in their order' % tag, (old, new))
    check(len(gone) <= len(wslots) and all(x[0] not in [k for k, _ in want] or x in want for x in gone),
          '%s: what went out is one piece per slot asked' % tag, gone)
    c1, c2 = a1['cache'][1], a2['cache'][1]
    changed = [i for i in range(len(c1)) if c1[i] != c2[i]]
    check(len(c1) == len(c2) and all(12 <= i < 22 and c1[i] == N.BLANK for i in changed) and c1[22] == c2[22],
          '%s: only empty entries 12..21 of the cache taken, entry 22 untouched' % tag, changed)
    check(all([e for e in c2 if CL._kitid(e) == k] == [recs[k]] for k, _ in want),
          '%s: each kit has exactly one drawing record, the data byte for byte' % tag)
    r1, r2 = rows_of(b, 1), rows_of(out, 1)
    by2 = {x['guid']: x for x in r2}
    wanted_items = {int(k, 16): int(s, 16) for k, s in want}
    ws = {int(s, 16) for s in wslots}
    okrows = True
    for x in r1:
        y = by2.get(x['guid'])
        if y is None:
            okrows = False
            break
        if x['item'] in wanted_items:
            okrows &= y['worn'] and y['state'] == wanted_items[x['item']]
        elif x['slot'] in ws and x['worn']:
            okrows &= not y['worn'] and y['state'] == x['state'] and y['item'] == x['item']
        else:
            okrows &= x == dict(y, row=x['row'])
    new_rows = [y for y in r2 if y['guid'] not in {x['guid'] for x in r1}]
    okrows &= all(y['item'] in wanted_items and y['worn'] and y['state'] == wanted_items[y['item']] and y['where'] == 'wardrobe'
                  and '%08x' % y['slot'] == N.PIECES['%08x' % y['item']]['slot'] for y in new_rows)
    okrows &= all(sum(1 for y in r2 if y['item'] == it) == 1 for it in wanted_items)
    okrows &= all(sum(1 for y in r2 if y['slot'] == s and y['worn']) == 1 for s in ws)
    check(okrows, "%s: the pieces' rows marked worn with their state, the old ones of those slots not, nothing else" % tag)
    check(M._invs(s1[ii])[0] == M._invs(s2[ii])[0], "%s: Lucia's inventory stays" % tag)
    again, log2 = N.apply(out, wants)
    check(again == out and log2 == [], '%s: the same again changes nothing' % tag)
    check(N.undo(out, [x['back'] for x in log]) == norm(b), '%s: the way back gives the save back byte for byte' % tag)
    if deep:
        rb, ro = readers(b), readers(out)
        check(rb == ro and ro[0][2] is None,
              '%s: the Outfit editor, the Characters page and Save Doctor read it as before' % tag, (rb[1], ro[1], rb[2], ro[2]))
    if look:
        kits_look = [x for x in old if x not in gone]
        check(all(x in new for x in kits_look) and all(c1[i] == c2[i] for i in range(len(c1)) if c1[i] != N.BLANK),
              '%s: the look (%s) keeps its pieces and their cache entries' % (tag, look))
        check({x['inv']: x for x in C.read(out)}[1]['now'] == look, '%s: the look still reads as on' % tag)
    r = {x['inv']: x for x in N.read(out)}[1]
    check(all(any(o['kit'] == k and o['state'] == s and o['record'] == 'same' and o['row'] == 'worn' for o in r['on']) for k, s in want),
          '%s: read() finds every piece on, with its record and its row' % tag)
    return True


groups = {}
for h, b in saves:
    groups.setdefault(sig(b), []).append((h, b))
order = sorted(groups.items(), key=lambda x: str(x[0]))
chosen = [lst[0] for _, lst in order] + [lst[1] for _, lst in order if len(lst) > 1] + [lst[2] for _, lst in order if len(lst) > 2]
print('B: %d layouts' % len(groups))
jason_ok = outfit_ok = refused_room = refused_worn = 0
tried = []
for h, b in chosen:                                    # one save of each layout first, then a second, a third
    if jason_ok >= 22 and outfit_ok >= 6:
        break
    r = {x['inv']: x for x in N.read(b)}.get(1, {})
    if r.get('problem') or not r.get('worn'):
        if refused_worn < 3:                            # a few of them, for the refusal
            got = refused(lambda: N.apply(b, [{'inv': 1, 'kit': JEANS}]))
            check(got == ('not_worn' if r and not r.get('problem') else 'layout'), 'save %s: refused (%s): %s' % (h, 'pointers' if r and not r.get('problem') else 'layout', got))
            refused_worn += 1
        continue
    got = full_check('save %s jeans' % h, b, [{'inv': 1, 'kit': JEANS}], deep=jason_ok < 6)
    check(got is True, 'save %s: the jeans go on' % h, got)
    jason_ok += got is True
    if got is True:
        tried.append(sig(b))
    if outfit_ok < 6 or r['free'] >= 9:
        got = full_check('save %s outfit' % h, b, [{'inv': 1, 'kit': k, 'state': s} for k, s in OUTFIT], deep=outfit_ok < 3)
        if got is True:
            outfit_ok += 1
        else:
            check(got == 'no_cache_room' and r['free'] < 9, 'save %s: the outfit refused only for room (%d empty places)' % (h, r['free']), got)
            refused_room += 1
print('B: jeans on %d saves, the outfit on %d; refused: %d saved outfit worn, %d no room' % (jason_ok, outfit_ok, refused_worn, refused_room))
print('B: %d layouts among the saves that took the jeans: %s' % (len(set(tried)), sorted(set(map(str, tried)))))
check(jason_ok >= 20 and len(set(tried)) >= 10 and outfit_ok >= 5, 'B: at least 20 real saves (10 or more layouts) took the jeans, and 5 the whole outfit', (jason_ok, len(set(tried)), outfit_ok))

# with another character's look on (Characters): a look puts its face, hair and body entries into the cache's empty places,
# so some looks leave none (then: no_cache_room, nothing changed); the jeans go on over the others
looked = full = 0
base = next(b for h, b in chosen if {x['inv']: x for x in N.read(b)}[1]['worn'] and {x['inv']: x for x in N.read(b)}[1]['free'] >= 9)
for lk in [x['id'] for x in C.looks() if x.get('inv') == 1]:
    if looked >= 3 and full >= 1:
        break
    try:
        lb, _ = C.apply(base, [{'inv': 1, 'look': lk, 'clothes': True}])
    except Exception:  # noqa: BLE001 - a look this save cannot take: the next one
        continue
    r = {x['inv']: x for x in N.read(lb)}[1]
    if {x['inv']: x for x in C.read(lb)}[1]['now'] != lk or not r['worn']:
        continue
    if r['free'] == 0 and not full:
        check(refused(lambda: N.apply(lb, [{'inv': 1, 'kit': JEANS}])) == 'no_cache_room', 'look %s: no empty place left: no_cache_room' % lk)
        full += 1
    elif r['free'] > 0 and looked < 3:
        got = full_check('look %s, jeans' % lk, lb, [{'inv': 1, 'kit': JEANS}], look=lk, deep=looked < 2)
        check(got is True, 'look %s: the jeans go on over it' % lk, got)
        looked += 1
check(looked >= 3 and full >= 1, 'B: tried with three looks on, and one that leaves no room', (looked, full))

# ------------------------------------------------------------------------------------------------- C
def _ready(b):
    r = {x['inv']: x for x in N.read(b)}.get(1, {})
    return not r.get('problem') and r.get('worn') and r.get('free', 0) >= 9


good = next(b for h, b in chosen if _ready(b))
ents, secs, ia, ii = parts(good)
t = secs[ia]
st = N._state(t, secs[ii], 1)


def with_app(t2):
    s2 = list(secs)
    s2[ia] = t2
    return M._rebuild(M._load(good)[3], [list(e) for e in ents], s2, M._load(good)[2], M._load(good)[4])


def with_inv(i2):
    s2 = list(secs)
    s2[ii] = i2
    return M._rebuild(M._load(good)[3], [list(e) for e in ents], s2, M._load(good)[2], M._load(good)[4])


filler = N.BLANK.replace(b'0x00000000', b'0x12345678', 1)                # an entry of some other piece
full = M._splice(t, [(a, z, filler) for i, (a, z) in enumerate(st['spans']) if 12 <= i < 22 and st['cache'][1][i] == N.BLANK])
check(refused(lambda: N.apply(with_app(full), [{'inv': 1, 'kit': JEANS}])) == 'no_cache_room', 'C: a full cache: no_cache_room')
cspan = st['cache'][0]
short = M._splice(t, [(st['spans'][22][0] - 1, st['spans'][22][1], b'')])          # entry 22 and its comma gone: 22 entries
check(refused(lambda: N.apply(with_app(short), [{'inv': 1, 'kit': JEANS}])) == 'layout', 'C: a cache of 22 entries: layout')
keep = dict(N._RECS)
try:
    N._RECS.clear()
    N._RECS.update({k: v for k, v in keep.items() if k != JEANS})
    check(refused(lambda: N.apply(good, [{'inv': 1, 'kit': JEANS}])) == 'layout', 'C: the data without the jeans record: refused')
finally:
    N._RECS.clear()
    N._RECS.update(keep)
check(refused(lambda: N.apply(good, [{'inv': 0, 'kit': JEANS}])) == 'wrong_body', "C: Lucia asked for Jason's piece: wrong_body")
check(refused(lambda: N.apply(good, [{'inv': 1, 'kit': '12345678'}])) == 'unknown_kit', 'C: an unknown piece: unknown_kit')
check(refused(lambda: N.apply(good, [{'inv': 1, 'kit': JEANS, 'state': '1e2f0834'}])) == 'bad_state', 'C: a state the record lacks: bad_state')
check(refused(lambda: N.apply(good, [{'inv': 1, 'kit': JEANS}, {'inv': 1, 'kit': '4928ba55'}])) == 'slot_twice', 'C: two pieces for one slot: slot_twice')
check(refused(lambda: N.apply(good, [])) == 'bad_request' and refused(lambda: N.apply(good, [{'inv': True, 'kit': JEANS}])) == 'bad_request',
      'C: no wants, or not in the form: bad_request')
pa = N.CL.worn_state(t, 'jason')['ptr'][N.CL.K_ACTIVE][0]
moved = M._splice(t, [(pa[0], pa[1], b'{"$data":"0x563e915a"}')])
check(refused(lambda: N.apply(with_app(moved), [{'inv': 1, 'kit': JEANS}])) == 'not_worn', 'C: Active on a saved outfit: not_worn')
early = M._splice(t, [(st['spans'][5][0], st['spans'][5][1], recs[JEANS])])
check(refused(lambda: N.apply(with_app(early), [{'inv': 1, 'kit': JEANS}])) == 'cache_conflict', 'C: the record in entry 5: cache_conflict')
twice = M._splice(t, [(st['spans'][i][0], st['spans'][i][1], recs[JEANS]) for i in range(12, 22) if st['cache'][1][i] == N.BLANK][:2])
check(refused(lambda: N.apply(with_app(twice), [{'inv': 1, 'kit': JEANS}])) == 'cache_conflict', 'C: the record twice: cache_conflict')
w = st['worn'][0]
odd = t[:w[0]] + t[w[0]:w[1]].replace(b'},{', b'}, {', 1) + t[w[1]:]
check(refused(lambda: N.apply(with_app(odd), [{'inv': 1, 'kit': JEANS}])) == 'layout', 'C: worn kits not in the game text form: layout')
inv = secs[ii]
cols = N._cols(inv, 1)
a, q = cols[NO.K_ITEM]
vals = NO._tokens(inv, a, q)
r0 = next(x for x in st['closet']['rows'] if '%08x' % x['slot'] != BOTTOMS and x['where'] == 'wardrobe')
vals[r0['row']] = b'%d' % int(JEANS, 16)
other = inv[:a] + b','.join(vals) + inv[q:]
check(refused(lambda: N.apply(with_inv(other), [{'inv': 1, 'kit': JEANS}])) == 'row_conflict', 'C: the jeans already in another slot: row_conflict')
a, q = cols[NO.K_QTY]
broken = inv[:a] + inv[a:q] + b',1' + inv[q:]
check(refused(lambda: N.apply(with_inv(broken), [{'inv': 1, 'kit': JEANS}])) == 'layout', 'C: a clothing table with columns of other lengths: layout')
n_items = st['closet']['items']
check(refused(lambda: N.apply(good, [{'inv': 1, 'kit': JEANS}], items_max=n_items)) in ('items_limit', None),
      'C: at the item cap: items_limit (or nothing added)')
has_row = any(x['item'] == int(JEANS, 16) for x in st['closet']['rows'])
if not has_row:
    check(refused(lambda: N.apply(good, [{'inv': 1, 'kit': JEANS}], items_max=n_items)) == 'items_limit', 'C: a new row past the cap: items_limit')
out, log = N.apply(good, [{'inv': 1, 'kit': JEANS}])
check(refused(lambda: N.undo(good, [log[0]['back']])) == 'stale', 'C: the way back on a save without the change: stale')
later, _ = N.apply(out, [{'inv': 1, 'kit': '4928ba55'}])
check(refused(lambda: N.undo(later, [log[0]['back']])) == 'stale', 'C: the way back after another change: stale')

print('%.0f s' % (time.time() - T0))
print('%d passed, %d failed' % (ok, bad))
sys.exit(1 if bad else 0)
