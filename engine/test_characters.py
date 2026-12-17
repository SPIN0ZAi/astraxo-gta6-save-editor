"""Characters (Trial, 2026-12-11, engine/characters.py): every look on and off, on the 8 real saves, both characters.
Uses the saves of testdata/learn read only (or the folder given with --saves); nothing is written back or sent.

2026-12-14: about 1,260 looks, written by Save Garage 1.61.0's writer (engine/sgx161). The first 33 run on all 8 saves, as
they did; each new one on one save (its place in the list says which), Niko Bellic on all 8.

PART 1, the engine, in several processes. For each look, with and without the look's clothes:
  apply() changes PlayerAppearance only, and two things beside it, each checked here row by row: the one row of the hairstyle
  bought at the barber goes out of that character's inventory, and for Niko Bellic the game's director rows of Jason change;
  the other character's entry keeps its bytes; in the character's own entry only
  the look records with a face, the outfit worn, the two pointers, the cache and the times may differ (for Niko Bellic three
  more values); the kits are the
  ones the copied data names (compared here with charlooksworn / charlooks, not with the module's own helpers); read()
  says the look is on; the same again changes nothing; "back" with the kept copy gives the WHOLE save back byte for byte;
  "back" without a copy reads as the own look again and leaves no piece of the look, and Lucia has her six body kits that
  Mandy's block takes out (engine/play_as.py names them). Mandy with her clothes is byte for byte play_as.apply().
  Without the look's clothes she keeps her own outfit, not one that is on for a while only (save03 was made in one).
  A look an older version of this editor wrote (Save Garage 1.57.0's writer, engine/sgx): read() says it can be put on again,
  that gives the bytes of a look put on now, and the way back still gives the whole save.
  One look to another, with and without a copy. Both characters in one edit.
  A look that is only half gone (her own head back, the rest of the look still on): not the own look, no copy is taken of it,
  and both ways back work.
  What the game may have changed while a look was on (a look record filled, clothes changed, the times moved on, an outfit
  emptied): "back" still puts the own look in every record with a face, and no pointer on an empty outfit.
PART 2, the refusals: an unknown look, the other character's look, two choices for one character; a save laid out another
  way offers nothing for that character and refuses every look; a copy that is damaged, of the other character, of another
  game or not a copy of an own look is never used; the self-check made to fail on purpose (verify_failed, nothing given back).
  The copy of another slot (save05 and save06 are two saves of one game): only its face, hair and body come back, never its
  clothes. The own look that is on and another one that is kept: the kept one takes its place.
  The editor's own readers and Save Doctor read every save with a look as they read it before, the other character's
  outfits and the wardrobe exactly so.
PART 3, the editor, on every save (money.py): the two rows, only where the policy has them; a change writes what apply()
  writes; a change made on another look, or not in the page's form, is stale. The rules with saved outfits, for Lucia and
  for Jason, each with its control (the same change goes through without the look): a saved outfit, the same one worn now,
  "wear the main outfit again" in one edit with a look (playas_with_outfits, either order), and while a look is on
  (playas_look_on); the other character's outfits go through.
  The editor's own path (app.py, the import stood in, a data folder of its own): a users' build and the library editor have
  no rows, no table and refuse the change by name; the owner's build keeps the own look in a file BEFORE the new save is
  made, and puts exactly that back; a friend's save swapped into the slot (app._use_base): both Lucias are kept, each save
  gets its own back, and a save of a third game gets neither; the copy of another slot, no copy, a damaged file, a copy sent
  by the page, a folder that cannot be written, a refused Prepare; what the page is told about the copy.

Run: python -B engine/test_characters.py            (about 5 minutes)
     python -B engine/test_characters.py --all      (also reads every save on this PC: which look does each one have?)"""
import functools
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import characters as C  # noqa: E402
import money  # noqa: E402
import play_as as PA  # noqa: E402
# 1.2.6 Body sliders: a row also says the body (shape, shapeSame, wornShape, lookShape). A look brings its own body, so for the
# character who changes look these four are compared apart (nb, and lookShape where it is known); the other character stays whole.
# 1.2.7 (Body Editor): and 'build', the fitness build kit of the base record: a look brings its own (Mandy's and Vicki's 4f23a9d1) or
# none, so it is a part of the body too (test_body_editor.py checks it).
SHAPE = ('shape', 'shapeSame', 'wornShape', 'lookShape', 'build')


def nb(d):
    return {k: v for k, v in d.items() if k not in SHAPE}


# 1.2.5 (money.worn_kits, Save Garage 1.58.0): All clothing leaves out the pieces of the outfit worn, so the wardrobe row's max
# follows the worn outfit, which a look changes. That row may differ by its max alone (and stay a wardrobe row of that character).
def ward_max_only(x, y):
    return x['kind'] == y['kind'] == 'wardrobe' and x.get('inv') == y.get('inv') and {k for k in set(x) | set(y) if x.get(k) != y.get(k)} <= {'max', 'idx'}


from sgx import charlooks as CL0, charlooksdata as CD, guns, items, jsonedit as je  # noqa: E402
from sgx161 import barber as BB, charlooks as CL, charlookscache as CC, charlooksworn as CW, nikolookdata as NK  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
SEC_KEY = '$0x%08x' % PA.SEC
MAY = (PA.K_RECS, PA.K_ACTIVE, PA.K_PREF, PA.K_HEAD, PA.K_TIMERS)
OLD_ONES = {x[:2] for x in C._TABLE[:33]}
PROVEN = {'mandy': 'mandy', 'vicki': 'vicki', 'sexyy_red': 'tal_sr', 'valentina': 'valentina'}    # our id -> his
# the copied files (Save Garage 1.57.0): nobody edits them here; a newer copy changes these on purpose
# 2026-12-11: the whole of 1.57.0 is in engine/sgx now (tools/vendor_savegarage.py): the same code, only the copy's header
# line is new, charlooks.py imports storyhair.py again, and storyhair157.py (1.57.0's storyhair.py under another name) is
# gone, as storyhair.py is 1.57.0's itself
COPIED = {'charlooks.py': 'a0e98037c33d1ce5b6fb3a6098a92e3721a1ac94f2e16de1878047e2ec897ddd',
          'charlooksdata.py': 'cd97db9c202eb1091f65bc906aa1503048467dea382cf6a25bedf9a12b2ecc3a',
          'charlooksworn.py': 'd73eccfc07289963b21708f50fc36478067473e18f0412cf71660179bd46d49d',
          'storyhair.py': 'dd24b53d256939aaeca62827740929b93d5745ea98f7d0435aa24d1b45812c47'}


# 2026-12-14: the files of Save Garage 1.61.0 (tools/vendor_savegarage.py --beside): only the header and the import lines differ, and
# bodysliders.py is his bodysliders.json as a module
BESIDE = {'barber.py': '271d73b9b2dd792090983c743292f8e6eca960873f624d9c28e23114cf1c3929',
          'charlooks.py': '345121b6dd9721e17da8e1674ddb7e9718d57ed747aaa80994640a4b1e796e5c',
          'charlookscache.py': 'd5c8392940bb91c9436278ed7d675241ce7ee47373d98a2be4f2fbcf1d8455ab',
          'charlooksnpc.py': 'fa761e1f198b5aad52e0cfd541d6d0cdaa30845e13752604dae87138ecc376ab',
          'charlooksworn.py': '735937fec8db7a9459f0800d0c3a7af30dbe16f8b67431154ea8a1b8b5ef8f38',
          'bodysliders.py': '833abb9d978387c54fb6cf96f7abe201520a45e3fe77d843b9ff1f3b5fe76f72',
          'nikolookdata.py': 'dd60a9a0f7ef901b96173a4fb552878e9a7c245e5eaae670767bc5ed1b5e7c8f'}
NIKO = {NK.ARMOUR[0], CL.K_RPG}                              # two more fields of Jason's entry, for Niko Bellic alone
KNOWN_CACHE = {k: v.encode() for k, v in CC.entries().items()}        # the game's drawing data of a piece, as the save has it
# 2026-12-16 (engine/new_looks.py, DRAW): 66 heads whose record in Save Garage's data names no group (0x00000000) get the record of
# VIce Studio's list, which names one (0x378ad10c); checked here that nothing else in them differs
import new_looks as NL  # noqa: E402
for _k, _v in NL.records().items():
    if _k in KNOWN_CACHE and KNOWN_CACHE[_k] != _v:
        _a, _z = (C.re.split(rb'(0x[0-9a-f]{8})', x) for x in (KNOWN_CACHE[_k], _v))
        assert len(_a) == len(_z) and [(p, q) for p, q in zip(_a, _z) if p != q] == [(b'0x00000000', b'0x378ad10c')], _k
        KNOWN_CACHE[_k] = _v
OLD = 33                                                     # the looks of before 2026-12-14: first in the module's table


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:300], flush=True)


def raised(fn, *args, **kw):
    """The code of the SaveError fn raises, 'none' when it raises nothing, or the class name of anything else."""
    try:
        fn(*args, **kw)
    except money.SaveError as e:
        return str(e)
    except Exception as e:                            # noqa: BLE001
        return type(e).__name__
    return 'none'


def learn():
    """The 8 real saves: --saves <folder>, testdata/learn here, else the main tree's (a worktree has no testdata)."""
    at = [Path(sys.argv[sys.argv.index('--saves') + 1])] if '--saves' in sys.argv else []
    for d in at + [HERE / 'testdata' / 'learn', Path.home() / 'Desktop' / 'gta6-save-editor-main' / 'engine' / 'testdata' / 'learn']:
        got = sorted(d.glob('save0[1-8].dat')) if d.is_dir() else []
        if len(got) == 8:
            return got
    return []


# ---- the save as this test reads it (its own reading, not the module's) ----

@functools.lru_cache(maxsize=12)
def sections(b):
    ents, secs, *_ = money._load(b)
    return [e[0] for e in ents], secs


def appearance(b):
    ids, secs = sections(b)
    return secs[ids.index(PA.SEC)]


@functools.lru_cache(maxsize=24)
def entry(b, inv):
    """(index, raw text, parsed entry, {record: [(kit, state)]}) of a character. Kept for the last saves asked for: read only."""
    t = appearance(b)
    ents = json.loads(t)[PA.CODE][SEC_KEY][PA.K_ENTS]
    li = next(i for i, e in enumerate(ents) if int(e['$key'], 16) == PA.PEDS[inv])
    recs = {int(r['$key'], 16): [(k[PA.K_KIT]['$data'][2:], k[PA.K_STATE]['$data'][2:]) for k in r[PA.K_KITS]] for r in ents[li][PA.K_RECS]}
    return li, je.get(t, PA._PATH + [li]), ents[li], recs


def rebuilt(b, txt):
    ents, secs, gaps, head, tail = money._load(b)
    secs[money._sec(ents, PA.SEC)] = txt
    return money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)


def role(who, k):
    return CD.OWN[who].get(k) or CL.ROLES.get(k)


def with_face(inv, recs):
    """The look records that hold a face: 3db5f65a always; 2750d0b2, 13cbed55 and a714bf1a only where the game filled them."""
    return [k for k in recs if k not in CL.OUTFIT_SLOTS and k != PA.MAIN and any(role(C.WHO[inv], x) in ('head', 'eyes') for x, _ in recs[k])]


@functools.lru_cache(maxsize=12)
def inventory(b):
    """Per inventory (Lucia, Jason): ([a row of the main list: (its item, all its values)], [the other lists and fields but
    the running list of numbers], that list's length)."""
    ids, secs = sections(b)
    out = []
    invs = guns._inventories(secs[ids.index(money.SEC_INV)])[1]
    for inv in (invs[guns.NTH[w]] for w in C.WHO):
        main = {k: v if isinstance(v, list) else v['$data'] for k, v in inv[guns.LISTS[0]].items()}
        rows = [tuple(json.dumps(c[n]) for c in main.values()) for n in range(len(next(iter(main.values()))))]
        items = inv[money.K_ITEMS]
        out.append((rows, {k: v for k, v in inv.items() if k not in (guns.LISTS[0], money.K_ITEMS)}, len(items if isinstance(items, list) else items['$data'])))
    return out


@functools.lru_cache(maxsize=24)
def style_rows(b, inv):
    """The rows of the character's main list that are a hairstyle the barber sells, by this test's own look at the save."""
    sold = {x['id'] for x in BB.OFFER[C.WHO[inv]]['style']}
    return [r for r in inventory(b)[inv][0] if any('%08x' % (int(v) & 0xffffffff) in sold for v in r if v.lstrip('-').isdigit())]


# ---- 2026-12-16: what a look may change in the inventory besides the hairstyle row (this test's own reading) ----
# 1. The barber's colour rows (engine/colour_rows.py): the game keeps the hair colour, and Jason's beard colour, also as a row of the
#    main list, and the row wins over the look records (Save Garage's issues 400, 488, 498). A look that brings a colour changes the
#    item of that row and gives it a new GUID from the save's own counter, as Save Garage's barber does; the way back puts the item
#    back. So two ways to the same look give the same rows with other GUID numbers (no_colour_guids).
# 2. The wardrobe's worn marks (engine/worn_marks.py, the armour report of 2026-12-15): a garment that leaves the outfit worn loses
#    its mark (EquippedFlags), one that comes into it and is owned gets it on its first row, and another marked row at that slot loses
#    it. Nothing else of the wardrobe changes (marks_right).
CR_KINDS = {'lucia': ('colour',), 'jason': ('colour', 'beardColour')}
CR_START = {'lucia': {'colour': 'afa8b4c2'}, 'jason': {'colour': 'ca00e972', 'beardColour': '0f893530'}}    # the game's own start rows


def _cols(b, inv):
    """(main list columns {key: [values]}, wardrobe columns {key: [values]}) of a character's inventory."""
    ids, secs = sections(b)
    x = guns._inventories(secs[ids.index(money.SEC_INV)])[1][guns.NTH[C.WHO[inv]]]
    col = lambda d: {k: list(v if isinstance(v, list) else v['$data']) for k, v in d.items() if isinstance(v, (list, dict)) and (isinstance(v, list) or '$data' in v)}
    return col(x[guns.LISTS[0]]), col(x[money.K_SUBLISTS[2]])


def colours(b, inv):
    """{kind: item (8 hex digits)} of the character's barber colour rows (one row of the kind; a kind with two or none is left out)."""
    main, _ = _cols(b, inv)
    out = {}
    for kind in CR_KINDS[C.WHO[inv]]:
        at = [n for n, sl in enumerate(main[money.K_SLOT]) if sl & 0xffffffff == BB.SLOT[kind]]
        if len(at) == 1:
            out[kind] = '%08x' % (main[money.K_ITEM][at[0]] & 0xffffffff)
    return out


def calm(b, inv):
    """inventory(b)[inv] with the item and GUID of the barber colour rows, and the wardrobe's worn marks, as None."""
    rows, rest, n = inventory(b)[inv]
    main, _ = _cols(b, inv)
    keys = list(main)
    at = {n_ for kind in CR_KINDS[C.WHO[inv]] for n_, sl in enumerate(main[money.K_SLOT]) if sl & 0xffffffff == BB.SLOT[kind]}
    rows = [tuple(None if k in at and keys[c] in (money.K_ITEM, money.K_GUID) else v for c, v in enumerate(r)) for k, r in enumerate(rows)]
    rest = json.loads(json.dumps(rest))
    w = rest.get(money.K_SUBLISTS[2])
    if isinstance(w, dict) and money.K_FLAG in w:
        w[money.K_FLAG] = None
    return rows, rest, n


def worn_now(b, inv):
    """The kits of the outfit the character has on (the record its Active pointer names), by this test's reading."""
    _, _, ent, recs = entry(b, inv)
    return {k for k, _ in recs.get(int(ent[PA.K_ACTIVE]['$data'], 16), [])}


def marks_right(b, out, inv):
    """The worn marks of out are those of b, moved as the outfit worn moved (module text above, 2)."""
    _, w0 = _cols(b, inv)
    _, w1 = _cols(out, inv)
    it, sl, f0, f1 = [x & 0xffffffff for x in w0[money.K_ITEM]], [x & 0xffffffff for x in w0[money.K_SLOT]], w0[money.K_FLAG], list(w1[money.K_FLAG])
    if [x & 0xffffffff for x in w1[money.K_ITEM]] != it or [x & 0xffffffff for x in w1[money.K_SLOT]] != sl:
        return False
    a, z = {int(k, 16) for k in worn_now(b, inv)}, {int(k, 16) for k in worn_now(out, inv)}
    want = list(f0)
    for n, i in enumerate(it):
        if i in a - z and want[n]:
            want[n] = False
    for i in z - a:
        if i in it:
            first = it.index(i)
            for n, (j, s) in enumerate(zip(it, sl)):
                if s == sl[first] and n != first and want[n] and j not in z:
                    want[n] = False
            want[first] = True
    return f1 == want


def colours_right(b, out, inv, look, clothes):
    """The colour rows of out: the look's colours where it brings one (Mandy with her clothes, the block the owner tested, brings
    none), the rest as in b; for the own look (look None) the start colours where b had the colour of the look that was on."""
    had, got = colours(b, inv), colours(out, inv)
    if set(had) != set(got):
        return False
    if look is None:
        now = next((r['now'] for r in C.read(b) if r['inv'] == inv), None)
        theirs = C._preset(inv, now).get('rows', {}) if now not in (None, 'own', 'mixed') and (inv, now) in C._SG else {}
        return all(got[k] == (CR_START[C.WHO[inv]][k] if had[k] == theirs.get(k) else had[k]) for k in had)
    brings = {} if look == 'mandy' and clothes else C._preset(inv, look).get('rows', {})
    return all(got[k] == brings.get(k, had[k]) for k in had)


def no_colour_guids(b):
    """The save with the GUID of every barber colour row as 0 (above, 1): for comparing two ways to one look."""
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, money.SEC_INV)
    t = secs[i]
    for inv, who in enumerate(C.WHO):
        st = BB._state(guns._inventories(t)[1], who)
        at = [r['pos'] for kind in CR_KINDS[who] for r in BB._rows(st, BB.SLOT[kind])]
        for key, vs, _ in reversed(BB._inv_spans(t, who)[1]):
            if key == items.G and at:
                toks = items._array_tokens(t, vs)
                for p in at:
                    toks[p] = b'0'
                t = items._rewrite_array(t, vs, toks)
    secs[i] = t
    return money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)


def inv_moved(x, y, inv, like=None):
    """y's inventories are x's but for the worn marks, which moved with the outfit worn (marks_right), and the colour rows, which
    have the colours of `like` (a save; default x itself). Used where a check compared whole inventories before 2026-12-16."""
    return inventory(x)[1 - inv] == inventory(y)[1 - inv] and calm(x, inv) == calm(y, inv) and marks_right(x, y, inv) \
        and colours(y, inv) == colours(like if like is not None else x, inv)


def same_rows(x, y):
    """The same bytes, but for the GUID numbers of the barber colour rows (above, 1)."""
    return x == y or no_colour_guids(x) == no_colour_guids(y)


def other_sections(b, out, inv, look, clothes, name, where):
    """What may change beside PlayerAppearance: the one hairstyle row goes out with the look (not with the block the owner
    tested, Mandy with her clothes), and Niko Bellic's director rows."""
    ids, s0 = sections(b)
    s1 = sections(out)[1]
    diff = {ids[k] for k, (x, y) in enumerate(zip(s0, s1)) if x != y} - {PA.SEC}
    style = style_rows(b, inv)
    hers = {k for k, _ in C._preset(inv, look)['hair']}              # the look wears the very hairstyle that was bought: it may stay
    goes = len(style) == 1 and not (look == 'mandy' and clothes) and not any('%08x' % (int(v) & 0xffffffff) in hers for v in style[0] if v.lstrip('-').isdigit())
    extra = colours(b, inv) != colours(out, inv) or _cols(b, inv)[1] != _cols(out, inv)[1]     # 2026-12-16: colour rows, worn marks
    check(diff - {C.DIRECTOR} == ({money.SEC_INV} if goes or extra else set()) and (look == 'hitman' or C.DIRECTOR not in diff),
          '%s: beside PlayerAppearance only the hairstyle row (and Niko’s director rows) change' % name, (where, ['%08x' % x for x in diff], len(style)))
    check(colours_right(b, out, inv, look, clothes) and marks_right(b, out, inv), '%s: the barber colour rows and the worn marks are as the look wants' % name,
          (where, colours(b, inv), colours(out, inv)))
    if money.SEC_INV in diff:
        a, z = inventory(b), inventory(out)
        ca, cz = calm(b, inv), calm(out, inv)
        if goes:
            check(a[1 - inv] == z[1 - inv] and ca[1] == cz[1] and [r for r in ca[0] if r != style[0]] == cz[0] and len(cz[0]) == len(ca[0]) - 1
                  and cz[2] == ca[2] - 1, '%s: the one row of her hairstyle goes out of the inventory, nothing else' % name, where)
        else:
            check(a[1 - inv] == z[1 - inv] and ca == cz, '%s: in the inventory only the colour rows and the worn marks' % name, where)


def same_but(b, out, inv, name, where, look=None, clothes=None):
    """Everything a look must not touch, compared as bytes; the records of the character that did change. look: the one put on
    (the sections beside PlayerAppearance are other_sections' matter then)."""
    ids0, s0 = sections(b)
    ids1, s1 = sections(out)
    i = ids0.index(PA.SEC)
    # 2026-12-16 (above): the own look back without a copy also puts the start colours into the colour rows that had the look's,
    # and moves the worn marks with the outfit; the inventory may change in that and nothing else
    moved = look is None and ids0 == ids1 and money.SEC_INV in ids0 and inventory(b)[1 - inv] == inventory(out)[1 - inv] \
        and calm(b, inv) == calm(out, inv) and colours_right(b, out, inv, None, None) and marks_right(b, out, inv)
    check(ids0 == ids1 and s0[i] != s1[i] and (look is not None or all(x == y for k, (x, y) in enumerate(zip(s0, s1)) if k != i and not (moved and ids0[k] == money.SEC_INV))),
          '%s: only PlayerAppearance changes' % name, where)
    if look is not None:
        other_sections(b, out, inv, look, clothes, name, where)
    check(entry(b, 1 - inv)[1] == entry(out, 1 - inv)[1], '%s: the other character’s entry keeps its bytes' % name, where)
    _, raw0, ent0, r0 = entry(b, inv)
    _, raw1, ent1, r1 = entry(out, inv)
    m0, m1 = je.members(raw0), je.members(raw1)
    may = set(MAY) | (NIKO if 'hitman' in name else set())
    check([k for k, _ in m0] == [k for k, _ in m1] and all(x == y for (k, x), (_, y) in zip(m0, m1) if k not in may),
          '%s: every other field of the entry keeps its bytes' % name, where)
    if 'hitman' in name:
        check({k: v for k, v in ent0[CL.K_RPG].items() if k not in NK.FIELDS} == {k: v for k, v in ent1[CL.K_RPG].items() if k not in NK.FIELDS}
              and list(ent0[CL.K_RPG]) == list(ent1[CL.K_RPG]), '%s: of his skills only sweat and dirt change' % name, where)
    check(list(r0) == list(r1) and all({k: v for k, v in x.items() if k != PA.K_KITS} == {k: v for k, v in y.items() if k != PA.K_KITS}
                                       for x, y in zip(ent0[PA.K_RECS], ent1[PA.K_RECS])), '%s: the look records are the same ones, only kits differ' % name, where)
    return {k for k in r0 if r0[k] != r1[k]}


def kits_right(b, out, inv, look, clothes, name, where):
    """The kits written, against the copied data itself."""
    who, p = C.WHO[inv], C._preset(inv, look)
    _, _, e0, r0 = entry(b, inv)
    _, _, e1, r1 = entry(out, inv)
    if look == 'hitman':                                         # a recipe, written whole: every record it names, as it names it
        check(all(r1[int(k, 16)] == [(x, NK.STATE) for x in v] for k, v in NK.RECORDS.items()) and all('%08x' % int(e1[f]['$data'], 16) == NK.ACTIVE for f in (PA.K_ACTIVE, PA.K_PREF)),
              '%s: the records and both pointers are the recipe’s' % name, where)
        check(all(r1[f] == [(x, NK.STATE) for x in NK.RECORDS[NK.COPY]] for f in with_face(inv, r0) if '%08x' % f not in NK.RECORDS), '%s: another record with Jason’s face (a mission’s) gets the recipe’s look too' % name, where)
        return
    faces = with_face(inv, r0)
    # the working saves keep her upper-body skin (and two hair strands); since 2026-12-14 every look keeps the player's own
    keep = CL.KEEP_KITS | frozenset(CL.OWN_KEEP[who])
    # a look with no skin of its own for a place (hands, feet) has the player's there
    skin = {r for r in ('hands', 'feet') if not any(role(who, x) == r for g in ('face', 'hair', 'body') for x, _ in p[g])}
    if look in PROVEN:
        src = CW.LOOKS[PROVEN[look]]
        want = [tuple(x) for g in ('face', 'hair', 'body') for x in src[g]]
        gone = {'head', 'eyes', 'brows', 'lashes', 'hands', 'feet'}
    else:
        want = [tuple(x) for g in ('face', 'hair', 'body') for x in p[g]]
        gone = {'head', 'eyes', 'brows', 'lashes'} | (({'hands', 'feet'} if p['body'] else set()) - skin)
    names = {x for x, _ in want}
    check(PA.BASE in faces and all(r1[f].count(x) == 1 for f in faces for x in want), '%s: every record with a face holds each kit of the look once' % name, where)
    left = {x for f in faces for x, _ in r1[f] if CD.OWN[who].get(x) in gone and x not in names | keep}
    check(not left, '%s: no head, eyes, brows, hands or feet of %s’s own are left beside it' % (name, who), (where, left))
    if look in PROVEN and clothes and look != 'mandy':
        src = CW.LOOKS[PROVEN[look]]
        check(r1[PA.MAIN] == [tuple(x) for x in src['worn']] and {tuple(x) for x in src['outfit']} <= set(r1[PA.MAIN]),
              '%s: the outfit worn is exactly the one the working save holds' % name, where)
    if look in PROVEN and look != 'mandy':
        cache = je.get(appearance(out), PA._PATH + [entry(out, inv)[0], PA.K_HEAD])
        used = {x for x, _ in r1[PA.MAIN]}
        check(all(v.encode() in cache for k, v in CW.LOOKS[PROVEN[look]]['cache'].items() if k in used), '%s: the cache holds the working save’s own entries' % name, where)
    cast = {x for g in ('face', 'hair', 'body') for x, _ in p[g]}
    bare = {k for k, _ in p['outfit']} if p.get('cw') and not clothes else set()      # Nicole: her worn list has her clothes too
    drawn = [tuple(x) for x in p.get('worn') or () if x[0] not in bare]
    outfit = [] if p.get('kind') == 'people' else [k for k, _ in p.get('pieces') or p['outfit'] if CL.group_of(who, k) is None]
    if look not in PROVEN and look != 'nicole' and clothes and outfit and not p.get('pieces'):
        own = [x for x in r1[PA.MAIN] if x[0] not in outfit]
        check([x for x in r1[PA.MAIN] if x not in own] == [(k, CL.BASE) for k in outfit] and all(CL.group_of(who, k) or k in cast or (k, st) in drawn for k, st in own),
              '%s: the outfit worn is the look’s outfit, every kit at BASE' % name, where)
    if look not in PROVEN and p.get('src') != 'story':
        # what the older writer did not do, and why its looks did not show: the drawn pieces are in the outfit worn, each with
        # the game's drawing data in the cache where Save Garage has it
        have, cache = {x for x, _ in r1[PA.MAIN]}, je.get(appearance(out), PA._PATH + [entry(out, inv)[0], PA.K_HEAD])
        check({k for k, _ in drawn} <= have, '%s: the look’s drawn pieces are in the outfit worn' % name, (where, {k for k, _ in drawn} - have))
        data = {k for k, _ in drawn} & set(KNOWN_CACHE)
        check(all(KNOWN_CACHE[k] in cache for k in data), '%s: ... with the game’s drawing data for them' % name, (where, [k for k in data if KNOWN_CACHE[k] not in cache]))
        check(not [x for x in have if CD.OWN[who].get(x) in ('head', 'eyes', 'brows', 'lashes') and x not in cast], '%s: ... and no face of %s’s own beside them' % (name, who), where)
    if clothes and outfit or look in PROVEN or drawn:
        check(all(int(e1[f]['$data'], 16) == PA.MAIN for f in (PA.K_ACTIVE, PA.K_PREF)), '%s: both pointers are on the outfit worn' % name, where)
    else:
        check(all(e1[f] == e0[f] for f in (PA.K_ACTIVE, PA.K_PREF)) and (r1[PA.MAIN] == r0[PA.MAIN] or PA.MAIN in faces),
              '%s: what %s wears stays as it is' % (name, who), where)


def own_clothes_kept(b, out, inv, name, where):
    """A proven look without its clothes: her own outfit is in the outfit worn. Her own is the one the Preferred pointer names;
    the one the Active pointer names is on now, and where the two differ it is there for a while only (save03: a mission's)."""
    who = C.WHO[inv]
    _, _, e0, r0 = entry(b, inv)
    r1 = entry(out, inv)[3]
    on, pref = (int(e0[f]['$data'], 16) for f in (PA.K_ACTIVE, PA.K_PREF))
    other = PA.MAIN not in (on, pref) and r0.get(pref) and not any(role(who, x) in ('head', 'eyes') for x, _ in r0[pref])
    had = r0[pref] if other else r0[PA.MAIN]
    ring = lambda k: CL.shop_piercing(k)                        # noqa: E731 - the shop's face piercings go with the face
    check([x for x in had if not CL.group_of(who, x[0]) and not ring(x[0])] == [x for x in r1[PA.MAIN] if not CL.group_of(who, x[0])], '%s: she keeps her own outfit' % name, where)


SIX = {'07d27af3', '343c3d48', '492eee75', '144e6ee3', '5ba5864b', '9b098d4e'}      # her own body kits that Mandy's block takes out (play_as.py)
BLOCK = {'dd500b66', '1da907af'}                                                    # two kits that only Mandy's block brings


def start_right(b, start, inv, look, name, where):
    """The save b had a look and got "back" without a copy: the start look is in every record with a face, nothing of the look is left."""
    who, r0, r1 = C.WHO[inv], entry(b, inv)[3], entry(start, inv)[3]
    head = next(k for k in CL.OWN_LOOK[who]['face'] if role(who, k) == 'head')
    want = {k for g in CL.GROUPS for k in CL.OWN_LOOK[who][g]}
    faces = with_face(inv, r0)
    r = C.read(start)[inv]
    check(r['now'] == 'own' and all(head in [k for k, _ in r1[f]] for f in faces) and want <= {k for k, _ in r1[PA.BASE]},
          '%s: back without a copy gives the face, hair and body the game starts with' % name, (where, r))
    look_kits = {k for g in CL.GROUPS for k, _ in C._preset(inv, look)[g]} - want - {k for k, _ in r0[PA.BASE]}
    left = {k for f in faces + [PA.MAIN] for k, _ in r1[f]} & (look_kits | BLOCK)
    check(not left, '%s: back without a copy leaves no kit of the look in a record with a face or in the outfit worn' % name, (where, left))
    if inv == 0:
        gone = {'%08x' % f: sorted(k for k in SIX if [x for x, _ in r1[f]].count(k) != 1) for f in faces if {k for k, _ in r0[f]} >= SIX}
        check(len(gone) == len(faces) and not any(gone.values()), '%s: back without a copy gives Lucia her six body kits back, in every record with a face' % name, (where, gone))


def own_head(b, on, inv):
    """The save `on` with only the head back to the character's own (b's), in every record that has another one."""
    who, t, (li, _, ent, recs) = C.WHO[inv], appearance(on), entry(on, inv)
    head = next(k for k, _ in entry(b, inv)[3][PA.BASE] if role(who, k) == 'head')
    for i, r in enumerate(ent[PA.K_RECS]):
        kits = recs[int(r['$key'], 16)]
        new = [(head, s) if role(who, k) == 'head' else (k, s) for k, s in kits]
        if new != kits:
            t = je.put(t, PA._PATH + [li, PA.K_RECS, i, PA.K_KITS], CL._text(new))
    return rebuilt(on, t)


def looks_for(k, part):
    """The looks save number k (0 to 7) gets in job `part` of PARTS: the first 33 and Niko Bellic on every save, the others
    each on one save."""
    old = [x[:2] for x in C._TABLE[:OLD]] + [(1, 'hitman')]
    by = {(x['inv'], x['id']): x for x in C.looks()}
    new = [x[:2] for x in C._TABLE if x[:2] not in old]
    return [by[x] for x in (old + new[k::8])[part::PARTS]]


PARTS = 6


def one_save(job):
    """Part 1 on one save, the looks of looks_for; in its own process. -> (PASS, FAIL, looks done, the save ends as the game
    writes it)"""
    path, k, first = job
    PASS.clear()
    FAIL.clear()                                       # a process takes several jobs
    b, n = Path(path).read_bytes(), Path(path).stem
    sha = hashlib.sha1(b).hexdigest()
    rows = C.read(b)
    whole = rebuilt(b, appearance(b))                  # this save with the zero bytes at its end as the game writes them: 7 of the 8
    check(whole.rstrip(b'\0') == b.rstrip(b'\0'), 'the engine’s own writer gives the save back, but for zero bytes at the end', n)
    check([(r['inv'], r['who'], r['now'], r['clothes'], r['problem']) for r in rows] == [(0, 'lucia', 'own', False, None), (1, 'jason', 'own', False, None)],
          'read: both characters have the own look', (n, rows))
    sg = CL.read(b)['characters']
    check(all(sg[w]['now'] == 'own' and sg[w]['problem'] is None for w in C.WHO), 'Save Garage’s reader says the same', n)
    copies = [C.own(b, inv) for inv in (0, 1)]
    check(all(C.re.fullmatch('[0-9a-f]{16}', x) for r in rows for x in (r['game'], r['own'])) and [(r['game'], r['own']) for r in rows] == [(c['game'], C.mark(c)) for c in copies],
          'read: which game the save is of, and the mark of the own look that is on', (n, rows))
    for inv in (0, 1):
        check(copies[inv] and C.copy_ok(copies[inv], inv) and not C.copy_ok(copies[inv], 1 - inv), 'own: a whole copy, and only for its own character', n)
        check(C.copy_ok(json.loads(json.dumps(copies[inv])), inv), 'own: the copy is the same after a trip through a JSON file', n)
    done = 0
    for lk in looks_for(k, first):
        inv, look = lk['inv'], lk['id']
        fresh = (inv, look) not in OLD_ONES
        for clothes in (True, False) if lk['clothes'] or not fresh else (False,):
            name = '%s %s' % (look, 'with clothes' if clothes else 'without')
            out, log = C.apply(b, [{'inv': inv, 'look': look, 'clothes': clothes}])
            on = clothes and lk['clothes'] or lk.get('whole', False)
            check(len(log) == 1 and log[0] == {'what': 'characters', 'who': C.WHO[inv], 'look': look, 'was': 'own', 'trial': True, 'name': lk['name'], 'clothes': on},
                  '%s: the log line' % name, (n, log))
            changed = same_but(b, out, inv, name, n, look, clothes)
            check(changed <= set(C.FIVE), '%s: only the five known look records change here' % name, (n, ['%08x' % k for k in changed]))
            kits_right(b, out, inv, look, clothes, name, n)
            if look in PROVEN and not clothes:
                own_clothes_kept(b, out, inv, name, n)
            r = C.read(out)
            check(nb(r[inv]) == nb(dict(rows[inv], now=look, clothes=on, own=None)) and r[1 - inv] == rows[1 - inv], '%s: the save reads as having it on, and as the same game' % name, (n, r))
            check(r[inv]['lookShape'] == C.look_shape(inv, look) and set(SHAPE) <= set(r[inv]), '%s: the row says the body the look brings (1.2.6)' % name, (n, r[inv].get('lookShape')))
            check(CL.read(out)['characters'][C.WHO[inv]]['now'] == C._SG[(inv, look)], '%s: Save Garage’s reader sees the same look' % name, n)
            check(C.own(out, inv) is None and C.own(out, 1 - inv) == copies[1 - inv], '%s: no copy of an own look is taken from it' % name, n)
            if look == 'mandy' and clothes:
                # 2026-12-16: PlayerAppearance and every other section byte for byte what play_as writes; in the inventory only the
                # worn marks move with the outfit worn (the armour report; worn_marks.py), which play_as never wrote
                pa = PA.apply(b, ['mandy'])[0]
                (ids0, s0), (ids1, s1) = sections(out), sections(pa)
                check(ids0 == ids1 and all(x == y for i_, x, y in zip(ids0, s0, s1) if i_ != money.SEC_INV) and calm(out, inv) == calm(pa, inv)
                      and inventory(out)[1 - inv] == inventory(pa)[1 - inv] and colours(out, inv) == colours(pa, inv) and marks_right(b, out, inv),
                      'mandy with clothes: byte for byte what play_as writes, but for the worn marks', n)
            again, log2 = C.apply(out, [{'inv': inv, 'look': look, 'clothes': clothes}])
            check(again == out and log2 == [], '%s: the same again changes nothing' % name, (n, log2))
            if clothes and not fresh or look == 'hitman':
                readers(b, out, inv, name, n)
            back, log3 = C.apply(out, [{'inv': inv, 'look': 'own', 'own': copies[inv]}])
            check(back == whole, '%s: back with the kept copy gives the whole save back, byte for byte' % name, (n, len(back), len(b)))
            check(len(log3) == 1 and (log3[0]['look'], log3[0]['was'], log3[0]['back']) == ('own', look, 'copy'), '%s: back says it used the copy' % name, (n, log3))
            start, log4 = C.apply(out, [{'inv': inv, 'look': 'own'}])
            same_but(out, start, inv, name + ', back without a copy', n)
            r = C.read(start)
            check(log4[0]['back'] == 'start' and nb(r[inv]) == nb(dict(rows[inv], own=r[inv]['own'])) and r[1 - inv] == rows[1 - inv], '%s: back without a copy: it reads as the own look, and says it used none' % name, (n, log4))
            start_right(b, start, inv, look, name, n)
            done += 1
    if first:
        return list(PASS), list(FAIL), done, whole == b
    # one look to another: first the kept copy, else the start look, comes back
    for inv, first, then in ((0, 'mandy', 'vicki'), (0, 'mandy', 'andrea'), (0, 'mandy', 'celine'), (0, 'andrea', 'valentina'), (0, 'vicki', 'mandy'), (0, 'story_face_36', 'jaylah'), (1, 'billy', 'bush'), (1, 'erjon', 'story_face_35')):
        on = C.apply(b, [{'inv': inv, 'look': first}])[0]
        direct = C.apply(b, [{'inv': inv, 'look': then}])[0]
        got, log = C.apply(on, [{'inv': inv, 'look': then, 'own': copies[inv]}])
        if then == 'mandy' and style_rows(b, 0):                # the tested block leaves the hairstyle row; the look before took it out
            check(inventory(got)[0][0] == [r for r in inventory(direct)[0][0] if r not in style_rows(b, 0)] and appearance(got) == appearance(direct), '%s, then mandy with the copy: as mandy on the own look, but for the hairstyle row' % first, n)
            got = direct
        check(same_rows(got, direct) and log[0]['was'] == first, '%s, then %s with the copy: the same bytes as %s on the own look' % (first, then, then), n)
        got, log = C.apply(on, [{'inv': inv, 'look': then}])
        kits = {k for k, _ in entry(got, inv)[3][PA.BASE]}
        check(C.read(got)[inv]['now'] == then and C.apply(got, [{'inv': inv, 'look': then}]) == (got, []), '%s, then %s without a copy: it reads as %s, and is settled' % (first, then, then), n)
        if inv == 0 and then != 'mandy':             # Mandy's block takes her second Hand piece out; the other looks keep it
            check(all('343c3d48' in [k for k, _ in entry(x, 0)[3][f]] for x in (direct, got) for f in with_face(0, entry(b, 0)[3])), '%s, then %s without a copy: her second Hand piece is there, as with %s at once' % (first, then, then), n)
        if then in PROVEN and then != 'mandy':       # the looks of the working saves keep her own teeth, eye caps and skin
            check({k for k, r in CD.OWN['lucia'].items() if r in ('teeth', 'eyecaps') and k in CL.OWN_LOOK['lucia']['face']} | {'c4a50ff5'} <= kits,
                  '%s, then %s without a copy: the own teeth, eye caps and skin the look builds on are there' % (first, then), n)
    # a look that is only half gone: her own head is back, the rest of the look is not
    for inv, look, then in ((0, 'vicki', 'celine'), (0, 'andrea', 'mandy'), (0, 'mandy', 'vicki'), (0, 'story_face_36', 'andrea'), (1, 'billy', 'bush')):
        name, half = '%s but for the head' % look, own_head(b, C.apply(b, [{'inv': inv, 'look': look}])[0], inv)
        r = C.read(half)
        check(nb(r[inv]) == nb(dict(rows[inv], now='mixed', own=None, fell=None if any(CD.OWN[C.WHO[inv]].get(k) == 'head' for k, _ in C._preset(inv, look)['face']) else look)) and r[inv]['lookShape'] is None and C.own(half, inv) is None, '%s: not the own look, and no copy of an own look is taken from it' % name, (n, r[inv]))
        back, log = C.apply(half, [{'inv': inv, 'look': 'own', 'own': copies[inv]}])
        check(back == whole and (log[0]['was'], log[0]['back']) == ('mixed', 'copy'), '%s: back with the kept copy gives the whole save back' % name, (n, log))
        start, log = C.apply(half, [{'inv': inv, 'look': 'own'}])
        check((log[0]['was'], log[0]['back']) == ('mixed', 'start'), '%s: back without a copy says so' % name, (n, log))
        start_right(b, start, inv, look, name, n)
        got, direct = C.apply(half, [{'inv': inv, 'look': then, 'own': copies[inv]}])[0], C.apply(b, [{'inv': inv, 'look': then}])[0]
        check(same_rows(got, direct) or then == 'mandy' and style_rows(b, 0) and not style_rows(got, 0) and appearance(got) == appearance(direct), '%s, then %s with the copy: the same bytes as %s on the own look' % (name, then, then), n)
    # the same look, its clothes on and off
    on = C.apply(b, [{'inv': 0, 'look': 'vicki', 'clothes': True}])[0]
    bare = C.apply(b, [{'inv': 0, 'look': 'vicki', 'clothes': False}])[0]
    check(C.apply(on, [{'inv': 0, 'look': 'vicki', 'clothes': False, 'own': copies[0]}])[0] == bare, 'vicki’s clothes off again, with the copy: as if they were never on', n)
    check(C.apply(on, [{'inv': 0, 'look': 'vicki', 'clothes': False}]) == (on, []), 'vicki’s clothes off again without a copy: nothing to do (her own are not known)', n)
    check(entry(C.apply(bare, [{'inv': 0, 'look': 'vicki', 'clothes': True}])[0], 0)[3] == entry(on, 0)[3], 'vicki’s clothes on later: the same kits as at once', n)
    # both characters in one edit
    both, log = C.apply(b, [{'inv': 0, 'look': 'vicki'}, {'inv': 1, 'look': 'billy', 'clothes': False}])
    check([x['who'] for x in log] == ['lucia', 'jason'] and entry(both, 0)[1] == entry(on, 0)[1]
          and entry(both, 1)[1] == entry(C.apply(b, [{'inv': 1, 'look': 'billy', 'clothes': False}])[0], 1)[1], 'both characters in one edit: each as alone', n)
    back, log = C.apply(both, [{'inv': 1, 'look': 'own', 'own': copies[1]}, {'inv': 0, 'look': 'own', 'own': copies[0]}])
    check(back == whole and len(log) == 2, 'both back in one edit: the whole save again', n)
    meanwhile(b, copies, n)
    older_version(b, copies, whole, n)
    shopping(b, copies, n)
    other_values(b, copies, n)
    niko_played(b, copies, n)
    sliders(b, copies, n)
    check(hashlib.sha1(Path(path).read_bytes()).hexdigest() == sha, 'the save on disk is as it was', n)
    return list(PASS), list(FAIL), done, whole == b


def readers(b, out, inv, name, where):
    """The editor's own pages and Save Doctor read the save with the look as they read it before."""
    import neon_outfits as NO
    import save_doctor as SD
    for what, fn, more in (('read', NO.read, ()), ('outfits', NO.outfits, (inv,)), ('outfit_list', NO.outfit_list, (inv,)),
                           ('wardrobe_list', NO.wardrobe_list, (inv,)), ('Save Doctor', SD.scan, ())):
        check(raised(fn, out, *more) == raised(fn, b, *more) == 'none', '%s: the editor’s %s reads the save' % (name, what), where)
    check(NO.outfits(out, 1 - inv) == NO.outfits(b, 1 - inv) and NO.outfit_list(out, 1 - inv) == NO.outfit_list(b, 1 - inv), '%s: the other character’s outfits read the same' % name, where)
    g0, g1 = NO.garments(b, inv), NO.garments(out, inv)
    less = len(inventory(b)[inv][0]) - len(inventory(out)[inv][0])                  # the hairstyle's row (other_sections)
    unworn = lambda g: dict(g, rows=[{k: v for k, v in r.items() if k != 'worn'} for r in g.get('rows', [])])     # the worn marks move
    check(unworn(g1) == unworn(dict(g0, items=g0['items'] - less)) and less in (0, 1) and marks_right(b, out, inv),        # (2026-12-16)
          '%s: the wardrobe reads the same, but for the worn marks, which follow the outfit worn' % name, where)
    d0, d1 = SD.scan(b), SD.scan(out)
    check((d0['ok'], d0['score'], [f.get('id') for f in d0['problems']]) == (d1['ok'], d1['score'], [f.get('id') for f in d1['problems']]),
          '%s: Save Doctor finds the same as before' % name, (where, d0['score'], d1['score']))


def meanwhile(b, copies, n):
    """The game was played with the look on: what it may have changed, and the way back then."""
    on = C.apply(b, [{'inv': 0, 'look': 'mandy'}])[0]
    t = appearance(on)
    li, _, ent, recs = entry(on, 0)
    at = {int(r['$key'], 16): i for i, r in enumerate(ent[PA.K_RECS])}
    put = lambda txt, path, tok: je.put(txt, PA._PATH + [li] + path, tok)          # noqa: E731
    full = je.get(t, PA._PATH + [li, PA.K_RECS, at[PA.BASE], PA.K_KITS])
    spare = next(k for k in at if k not in C.FIVE and k not in CL.OUTFIT_SLOTS and not recs[k])     # a look record nobody filled
    t = put(t, [PA.K_RECS, at[PA.LOOK3], PA.K_KITS], full)                          # the game filled two more look records
    t = put(t, [PA.K_RECS, at[spare], PA.K_KITS], full)
    t = put(t, [PA.K_RECS, at[PA.MAIN], PA.K_KITS], CL._text([('f3922468', CL.BASE)]))   # other clothes
    times = je.get(t, PA._PATH + [li, PA.K_TIMERS]).replace(b'1567323769', b'1570000000')
    t = put(t, [PA.K_TIMERS], times)
    then = rebuilt(on, t)
    check(C.read(then)[0]['now'] == 'mandy' and not C.read(then)[0]['clothes'], 'played on: still Mandy, her clothes changed', (n, C.read(then)[0]))
    back, log = C.apply(then, [{'inv': 0, 'look': 'own', 'own': copies[0]}])
    li2, _, e2, r2 = entry(back, 0)
    _, _, e0, r0 = entry(b, 0)
    check(C.read(back)[0]['now'] == 'own' and all(r2[k] == r0[k] for k in C.FIVE), 'played on, then back: the five records are the copy’s, kit for kit', n)
    own = [x for x in r0[PA.BASE] if CL.group_of('lucia', x[0])]
    check([x for x in r2[spare] if CL.group_of('lucia', x[0])] == own or {x for x in r2[spare] if CL.group_of('lucia', x[0])} == set(own),
          'played on, then back: a record the game filled meanwhile has her own face, hair and body', n)
    check(je.get(appearance(back), PA._PATH + [li2, PA.K_TIMERS]) == times, 'played on, then back: the game’s newer times stay', n)
    check(all(e2[f] == e0[f] for f in (PA.K_ACTIVE, PA.K_PREF)), 'played on, then back: the pointers are hers again', n)
    # the outfit a pointer of the copy names was emptied meanwhile
    old = int(e0[PA.K_ACTIVE]['$data'], 16)
    if old not in C.FIVE:
        t = put(t, [PA.K_RECS, at[old], PA.K_KITS], b'[]')
        back = C.apply(rebuilt(on, t), [{'inv': 0, 'look': 'own', 'own': copies[0]}])[0]
        check(int(entry(back, 0)[2][PA.K_ACTIVE]['$data'], 16) == PA.MAIN, 'back never points at an empty outfit', n)


def by_older(b, inv, look, clothes=False):
    """The save as this editor's versions up to 1.1.1 wrote the look: Save Garage 1.57.0's writer, and before it the clothes
    (their way to put them on, _dress, is still the one of now)."""
    if clothes:
        t = appearance(b)
        b = rebuilt(b, C._dress(t, inv, C._state(t, inv), C._worn_too(inv, look)))
    return CL0.apply(b, {'experimental': True, C.WHO[inv]: {'preset': C._SG[(inv, look)]}})[0]


def kits_alike(x, y, inv):
    """Two saves with the same kits in every record of the character (their order in a record may differ) and nothing else apart.
    2026-12-16: in the inventory the colour rows may have other GUID numbers (the same items) and the worn marks may differ: a look an
    older version wrote left the marks on the clothes from before (it never wrote them), and putting it on again keeps the outfit worn,
    so nothing moves them; the colour rows' items and every other value of both inventories are compared."""
    (_, _, e0, r0), (_, _, e1, r1) = entry(x, inv), entry(y, inv)
    ids, s0 = sections(x)
    s1 = sections(y)[1]
    return {k: sorted(v) for k, v in r0.items()} == {k: sorted(v) for k, v in r1.items()} and all(e0[k] == e1[k] for k in e0 if k != PA.K_RECS) \
        and entry(x, 1 - inv)[1] == entry(y, 1 - inv)[1] and all(p == q for i, p, q in zip(ids, s0, s1) if i not in (PA.SEC, money.SEC_INV)) \
        and inventory(x)[1 - inv] == inventory(y)[1 - inv] and calm(x, inv) == calm(y, inv) and colours(x, inv) == colours(y, inv)


def older_version(b, copies, whole, n):
    """A look that an older version wrote: told, repaired by picking it again, and the way back as from a new one."""
    for inv, look in ((0, 'andrea'), (0, 'celine'), (1, 'drequan'), (1, 'billy')):
        name, was = '%s by an older version' % look, by_older(b, inv, look)
        old_copy = {k: v for k, v in copies[inv].items() if k not in ('more', 'sum')}
        old_copy['sum'] = C._sum(old_copy)
        r = C.read(was)[inv]
        check((r['now'], r['again'], r['problem']) == (look, True, None) and C.read(was)[1 - inv]['again'] is False, '%s: the save says it can be put on again' % name, (n, r))
        full = C.with_rest(old_copy, was, inv)
        # 2026-12-16: the worn marks are kept only from an own look (a look on may have moved them): not in what is added later
        unmarked = {k: v for k, v in copies[inv]['more'].items() if k != 'marks'}
        check(C.copy_ok(old_copy, inv) and (full is None) == (not unmarked) and (full is None or C.copy_ok(full, inv) and full['more'] == unmarked)
              and ('row' in copies[inv]['more']) == bool(style_rows(b, inv)), '%s: its kept copy is good, and gets the other parts, which the save still has' % name, n)
        check(C.with_rest(full or copies[inv], was, inv) is None and C.with_rest(old_copy, C.apply(b, [{'inv': 1, 'look': 'hitman'}])[0], 1) is None, '... once, and never Niko’s', n)
        for what, c in (('the old copy', full or old_copy), ('a new copy', copies[inv])):
            now, log = C.apply(was, [{'inv': inv, 'look': look, 'clothes': False, 'own': c}])
            check(kits_alike(now, C.apply(b, [{'inv': inv, 'look': look, 'clothes': False}])[0], inv) and log and C.read(now)[inv]['again'] is False,
                  '%s, picked again (%s): every piece of a look put on now, the own skin marks too' % (name, what), n)
            check(C.apply(now, [{'inv': inv, 'look': 'own', 'own': c}])[0] == whole, '%s, picked again, then back (%s): the whole save' % (name, what), n)
        check(C.apply(was, [{'inv': inv, 'look': 'own', 'own': old_copy}])[0] == whole, '%s, then back with its old copy: the whole save' % name, n)
        again = C.apply(was, [{'inv': inv, 'look': look, 'clothes': False}])[0]
        check(C.read(again)[inv]['again'] is False and C.apply(again, [{'inv': inv, 'look': look, 'clothes': False}]) == (again, []), '%s, picked again without a copy: settled' % name, n)
        # ... with its clothes, as 1.1.1 did unless told otherwise
        worn = by_older(b, inv, look, True)
        r = C.read(worn)[inv]
        check((r['now'], r['clothes'], r['again']) == (look, True, True), '%s with clothes: the save says it can be put on again' % name, (n, r))
        want = C.apply(b, [{'inv': inv, 'look': look}])[0]
        other = {'own': old_copy, 'here': False}
        for what, c, asked in (('no copy', {}, False), ('no copy', {}, True), ('another slot’s copy', other, False), ('another slot’s copy', other, True), ('its own copy', {'own': copies[inv]}, True)):
            now, log = C.apply(worn, [dict({'inv': inv, 'look': look, 'clothes': asked}, **c)])
            r = C.read(now)[inv]
            check(log and (r['now'], r['clothes'], r['again']) == (look, True, False) and not style_rows(now, inv), '%s with clothes, picked again (%s, clothes %s): repaired, the clothes stay on' % (name, what, asked), (n, r, log))
            check('own' not in c or kits_alike(now, want, inv), '%s with clothes, picked again (%s): every piece as put on now' % (name, what), n)
        check(C.apply(C.apply(worn, [{'inv': inv, 'look': look, 'own': copies[inv]}])[0], [{'inv': inv, 'look': 'own', 'own': copies[inv]}])[0] == whole, '%s with clothes, picked again, then back: the whole save' % name, n)
        # no copy of this save, only what it has of the other parts (own_looks.py keeps that): that comes back
        kept = C.rest(was, inv)
        recs = kept.get('records', {})
        check({k: v for k, v in kept.items() if k != 'records'} == unmarked and (not kept or C.rest_ok(kept, inv)) and bool(recs) == bool(inv)
              and all(json.loads(v) == entry(was, inv)[2][PA.K_RECS][[int(r['$key'], 16) for r in entry(was, inv)[2][PA.K_RECS]].index(int(k, 16))][PA.K_KITS] for k, v in recs.items())
              and PA.MAIN not in {int(k, 16) for k in recs}, '%s: what a look of now would take out is known' % name, (n, list(kept)))
        for what, c in (('no copy', {}), ('another slot’s copy', other)):
            for then in (look,) + (('hitman',) if inv else ()):
                on = C.apply(was, [dict({'inv': inv, 'look': then, 'rest': kept}, **c)])[0]
                back, log = C.apply(on, [dict({'inv': inv, 'look': 'own', 'rest': kept}, **c)])
                check(style_rows(back, inv) == style_rows(b, inv) and inv_moved(b, back, inv) and C._text_of(back, C.DIRECTOR) == C._text_of(b, C.DIRECTOR) and 'lost' not in log[0]
                      and (not inv or CL.field_spans(appearance(back), 'jason').keys() == CL.field_spans(appearance(b), 'jason').keys()
                           and [v for _, v in CL.field_spans(appearance(back), 'jason').values()] == [v for _, v in CL.field_spans(appearance(b), 'jason').values()]),
                      '%s, %s picked, then back (%s): the bought hairstyle and the rest are there again' % (name, then, what), n)
                if then == 'hitman':
                    r0, r1 = (entry(x, 1)[3] for x in (C.apply(was, [dict({'inv': 1, 'look': 'own', 'rest': kept}, **c)])[0], back))
                    check(all(r0[k] == r1[k] for k in r0 if k != PA.MAIN) and C.rest(on, 1, kept) == kept and C.rest(on, 1) == {},
                          '%s, Niko, then back (%s): every look record as without Niko, the tattoos too' % (name, what), n)
                    # a tattoo from while he is on stays; and what was kept is not taken for another save's
                    r = entry(on, 1)[3]
                    tat = next(('%08x' % k, CL.BASE) for k, x in items.ITEMS.items() if x['k'] == 'tattoo' and '%08x' % k not in {q for v in r0.values() for q, _ in v})
                    li, at = entry(on, 1)[0], {int(x['$key'], 16): i for i, x in enumerate(entry(on, 1)[2][PA.K_RECS])}
                    inked = rebuilt(on, je.put(appearance(on), PA._PATH + [li, PA.K_RECS, at[PA.BASE], PA.K_KITS], CL._text(r[PA.BASE] + [tat])))
                    r2 = entry(C.apply(inked, [dict({'inv': 1, 'look': 'own', 'rest': kept}, **c)])[0], 1)[3]
                    check(sorted(r2[PA.BASE]) == sorted(r0[PA.BASE] + [tat]) and all(r2[k] == r0[k] for k in r0 if k not in (PA.MAIN, PA.BASE)), '... and a tattoo from while he is on', n)
                    # clothes put into a look record while he is on: those stay, in the place of the kept ones of that kind (never two
                    # tops), and the rest of the kept outfit stays; also in a record that holds nothing but clothes (a saved outfit)
                    cat = lambda x: items.ITEMS.get(int(x[0], 16), {}).get('cat') if items.ITEMS.get(int(x[0], 16), {}).get('k') == 'clothing' else None   # noqa: E731
                    known = {q for v in r0.values() for q, _ in v} | set(C._HIS) | set(C._LOOK_KITS[1])
                    two = {c_: [('%08x' % k, CL.BASE) for k, x in items.ITEMS.items() if x['k'] == 'clothing' and x['cat'] == c_ and x['c'] == 'J' and '%08x' % k not in known
                                and CL.group_of('jason', '%08x' % k) is None][:2] for c_ in ('tops', 'bottoms', 'shoes', 'hats')}
                    saved = [two[c_][0] for c_ in ('shoes', 'bottoms', 'tops')]
                    wi, w_at = entry(was, 1)[0], {int(x['$key'], 16): i for i, x in enumerate(entry(was, 1)[2][PA.K_RECS])}
                    only = rebuilt(was, je.put(appearance(was), PA._PATH + [wi, PA.K_RECS, w_at[PA.BOTH], PA.K_KITS], CL._text(saved)))
                    for of, src in (('his own record', was), ('a record with only clothes', only)):
                        keep = C.rest(src, 1)
                        first = entry(C.apply(src, [dict({'inv': 1, 'look': 'own', 'rest': keep}, **c)])[0], 1)[3]
                        him = C.apply(src, [dict({'inv': 1, 'look': 'hitman', 'rest': keep}, **c)])[0]
                        h, hi, h_at = entry(him, 1)[3], entry(him, 1)[0], {int(x['$key'], 16): i for i, x in enumerate(entry(him, 1)[2][PA.K_RECS])}
                        for put in (('hats',), ('tops', 'shoes'), ('tops', 'bottoms', 'shoes')):
                            new, dressed = [two[c_][1] for c_ in put], appearance(him)
                            for k in (PA.BOTH, PA.LOOK2):
                                dressed = je.put(dressed, PA._PATH + [hi, PA.K_RECS, h_at[k], PA.K_KITS], CL._text([x for x in h[k] if cat(x) is None] + new))
                            r3 = entry(C.apply(rebuilt(him, dressed), [dict({'inv': 1, 'look': 'own', 'rest': keep}, **c)])[0], 1)[3]
                            check(all(r3[k] == [x for x in first[k] if cat(x) not in put] + new for k in (PA.BOTH, PA.LOOK2) if first[k])
                                  and all(r3[k] == first[k] for k in first if k not in (PA.MAIN, PA.BOTH, PA.LOOK2)) and (src is was or first[PA.BOTH] == saved)
                                  and (src is only or n not in ('save01', 'save02') or any(map(cat, first[PA.BOTH]))),
                                  '... and %s put on while he is on (%s): those, and the rest of the outfit' % (' and '.join(put), of), n)
                    # a part of him is gone (another program, the game), here his head in every record or in all but one: what was kept counts
                    head = next(x for x in r0[PA.BASE] if C._role('jason', x[0]) == 'head')
                    for which in ((PA.BASE, PA.LOOK2), (PA.BASE, PA.LOOK2, PA.BOTH)):
                        half = appearance(on)
                        for k in which:
                            half = je.put(half, PA._PATH + [li, PA.K_RECS, at[k], PA.K_KITS], CL._text([head] + [x for x in r[k] if C._role('jason', x[0]) != 'head']))
                        half = rebuilt(on, half)
                        r4 = entry(C.apply(half, [dict({'inv': 1, 'look': 'own', 'rest': kept}, **c)])[0], 1)[3]
                        check(C.read(half)[1]['now'] == 'mixed' and C.rest(half, 1, kept) == kept and all(r4[k] == r0[k] for k in r0 if k != PA.MAIN),
                              '... and with his head gone from %d records' % len(which), n)
        if inv:
            on = C.apply(was, [{'inv': 1, 'look': 'hitman', 'own': full or old_copy}])[0]
            check(C.read(on)[1]['now'] == 'hitman' and C.rest(on, 1) == {} and C.apply(on, [{'inv': 1, 'look': 'own', 'own': full or old_copy}])[0] == whole, '%s, then Niko, then back with its old copy: the whole save' % name, n)


def other_values(b, copies, n):
    """Armour, sweat and dirt belong to Niko Bellic's look alone: after another look the way back leaves them as the game has
    them by then, also when that is what his look would write."""
    on = C.apply(b, [{'inv': 1, 'look': 'billy'}])[0]
    t, li = appearance(on), entry(on, 1)[0]
    for k, v in CL.RECIPE_FIELDS.items():
        if k in CL.field_spans(t, 'jason'):
            t = je.put(t, PA._PATH + [li] + ([k] if k == NK.ARMOUR[0] else [CL.K_RPG, k]), v.encode())
    own = json.loads(json.dumps(copies[1]))
    own['more']['fields'] = {k: ('false' if v == 'true' else '7') for k, v in CL.RECIPE_FIELDS.items() if k in own['more'].get('fields', {})}
    own['sum'] = C._sum(own)
    check(C.copy_ok(own, 1), 'control: a copy with other values of those three is a good one', n)
    back = C.apply(rebuilt(on, t), [{'inv': 1, 'look': 'own', 'own': own}])[0]
    check(C.read(back)[1]['now'] == 'own' and {k: v for k, (_, v) in CL.field_spans(appearance(back), 'jason').items()} == {k: v for k, (_, v) in CL.field_spans(t, 'jason').items()},
          'played on with Billy, then back: armour, sweat and dirt stay as they are by then', n)
    niko = C.apply(b, [{'inv': 1, 'look': 'hitman'}])[0]
    back = C.apply(niko, [{'inv': 1, 'look': 'own', 'own': own}])[0]
    check({k: v.decode() for k, (_, v) in CL.field_spans(appearance(back), 'jason').items()} == own['more']['fields'], 'Niko, then back: the kept values come back', n)


def niko_played(b, copies, n):
    """A tattoo and other clothes while Niko Bellic is on; and back with the copy of another slot: all but that slot's clothes."""
    on = C.apply(b, [{'inv': 1, 'look': 'hitman'}])[0]
    t, (li, _, ent, recs) = appearance(on), entry(on, 1)
    at = {int(r['$key'], 16): i for i, r in enumerate(ent[PA.K_RECS])}
    tattoo = ('02c0568e', CL.BASE)
    check(items.ITEMS[int(tattoo[0], 16)]['k'] == 'tattoo' and CL.group_of('jason', tattoo[0]) is None and tattoo[0] not in NK.RECORDS[NK.BASE], 'control: a tattoo, and no look has it')
    more = t
    for k in (PA.BASE, PA.LOOK2):
        more = je.put(more, PA._PATH + [li, PA.K_RECS, at[k], PA.K_KITS], CL._text(recs[k] + [tattoo]))
    then = rebuilt(on, more)
    r = C.read(then)[1]
    check((r['now'], r['clothes'], r['again']) == ('hitman', True, False) and C.apply(then, [{'inv': 1, 'look': 'hitman'}]) == (then, []), 'a tattoo while Niko is on: no word of putting him on again, and picking him takes nothing off', (n, r))
    dressed = rebuilt(on, je.put(more, PA._PATH + [li, PA.K_RECS, at[PA.MAIN], PA.K_KITS], CL._text([x for x in recs[PA.MAIN] if CL.group_of('jason', x[0])] + [('f3922468', CL.BASE)])))
    r = C.read(dressed)[1]
    check((r['now'], r['clothes'], r['again']) == ('hitman', False, False), '... nor with other clothes', (n, r))
    again = entry(C.apply(dressed, [{'inv': 1, 'look': 'hitman'}])[0], 1)[3]
    check(all(again[k] == recs[k] + [tattoo] for k in (PA.BASE, PA.LOOK2)) and again[PA.MAIN] == recs[PA.MAIN], 'Niko again for his clothes: the tattoo stays', n)
    gone = next(x for x, _ in recs[PA.BASE] if CL.group_of('jason', x) == 'body')
    short = more
    for k in (PA.BASE, PA.LOOK2):
        short = je.put(short, PA._PATH + [li, PA.K_RECS, at[k], PA.K_KITS], CL._text([x for x in recs[k] if x[0] != gone] + [tattoo]))
    short = rebuilt(on, short)
    again = entry(C.apply(short, [{'inv': 1, 'look': 'hitman'}])[0], 1)[3]
    check(C.read(short)[1]['again'] is True and all(again[k] == recs[k] + [tattoo] for k in (PA.BASE, PA.LOOK2)), 'one of his own pieces gone: he can be put on again, and the tattoo stays', n)
    check(C.apply(then, [{'inv': 1, 'look': 'own', 'own': copies[1]}])[0] == C.apply(on, [{'inv': 1, 'look': 'own', 'own': copies[1]}])[0], 'a tattoo while he is on, then back with the own copy: that copy', n)
    back, log = C.apply(on, [{'inv': 1, 'look': 'own', 'own': copies[1], 'here': False}])
    r0, r1 = entry(b, 1)[3], entry(back, 1)[3]
    bare = lambda kits: [k for k, _ in kits if items.ITEMS.get(int(k, 16), {}).get('k') != 'clothing' and k not in NK.RECORDS[NK.ACTIVE][-4:]]      # noqa: E731
    check(log[0]['back'] == 'part' and C.read(back)[1]['now'] == 'own' and r1[PA.BASE] == r0[PA.BASE] and all(bare(r1[k]) == bare(r0[k]) for k in (PA.LOOK2, PA.BOTH, PA.LOOK3)),
          'Niko, then back with the copy of another slot: every record of the look, tattoos and all, but for that slot’s clothes', n)
    check(inv_moved(b, back, 1) and C._text_of(back, C.DIRECTOR) == C._text_of(b, C.DIRECTOR)
          and [v for _, v in CL.field_spans(appearance(back), 'jason').values()] == [v for _, v in CL.field_spans(appearance(b), 'jason').values()], '... the hairstyle, the director rows and the three values too', n)
    check([k for k, _ in r1[PA.MAIN]][-4:] == NK.RECORDS[NK.ACTIVE][-4:], '... and the clothes worn now stay', n)
    back = entry(C.apply(then, [{'inv': 1, 'look': 'own', 'own': copies[1], 'here': False}])[0], 1)[3]
    check(back[PA.BASE] == r0[PA.BASE] + ([] if tattoo[0] in {k for k, _ in r0[PA.BASE]} else [tattoo]), '... and a tattoo from since', n)


def sliders(b, copies, n):
    """A body slider set with Save Garage is part of the own look: it goes with a look, and comes back."""
    for inv, look in ((0, 'andrea'), (1, 'billy')):
        who, t, (li, _, ent, recs) = C.WHO[inv], appearance(b), entry(b, inv)
        at = {int(r['$key'], 16): i for i, r in enumerate(ent[PA.K_RECS])}
        slid = [(o[-1][1], CL.BASE) for o in (s['opts'] for s in CL.SLIDERS)]
        wide = rebuilt(b, je.put(t, PA._PATH + [li, PA.K_RECS, at[PA.BASE], PA.K_KITS], CL._text([x for x in recs[PA.BASE] if x[0] not in CL.SHAPE_LAYER] + slid)))
        own = C.own(wide, inv)
        check(C.read(wide)[inv]['now'] == 'own' and own and C.copy_ok(own, inv), 'every body slider at its end on %s: still the own look' % C.NAME[inv], n)
        on = C.apply(wide, [{'inv': inv, 'look': look, 'own': own}])[0]
        theirs = {k for k, _ in C._preset(inv, look)['body']}
        check(not {k for k, _ in entry(on, inv)[3][PA.BASE]} & ({k for k, _ in slid} - theirs), '... and not one of them is left on %s' % look, n)
        check(C.apply(on, [{'inv': inv, 'look': 'own', 'own': own}])[0] == rebuilt(wide, appearance(wide)), '... and back: the sliders too', n)


def shopping(b, copies, n):
    """The hairstyle row on the way back when the inventory is another one by then: something was sold, or a hairstyle bought."""
    for inv, look in ((0, 'vicki'), (1, 'hitman')):
        row = copies[inv]['more'].get('row')
        if not row:
            continue
        on = C.apply(b, [{'inv': inv, 'look': look}])[0]
        txt, who = sections(on)[1][sections(on)[0].index(money.SEC_INV)], C.WHO[inv]
        invs = guns._inventories(txt)[1]
        st = BB._state(invs, who)
        pos = next(r['pos'] for r in reversed(st.view['rows']) if r['list'] == 1 and r['parent_guid'] == st.wardrobe and not st.kids.get(r['guid']))
        fewer = C._file(on, {money.SEC_INV: items._remove_edit(txt, guns.NTH[who], invs[guns.NTH[who]], [pos])})
        back = C.apply(fewer, [{'inv': inv, 'look': 'own', 'own': copies[inv]}])[0]
        a, z = calm(fewer, inv), calm(back, inv)                # 2026-12-16: the colour rows and worn marks are checked apart (the copy's)
        check(len(z[0]) == len(a[0]) + 1 and [r for r in z[0] if r not in style_rows(b, inv)] == a[0] and style_rows(back, inv) == style_rows(b, inv) and (z[1], z[2]) == (a[1], a[2] + 1)
              and appearance(back) == appearance(b) and colours(back, inv) == {k: v for k, v in colours(b, inv).items() if k in colours(fewer, inv)} and _cols(back, inv)[1] == _cols(b, inv)[1] and inventory(back)[1 - inv] == inventory(fewer)[1 - inv], 'a piece was sold while %s was on, then back: the hairstyle row is there again, the rest as it was' % look, n)
        check(guns._inventories(sections(back)[1][sections(back)[0].index(money.SEC_INV)]) is not None and C.read(back)[inv]['now'] == 'own', '... and the inventory reads whole', n)
        other = next(x['id'] for x in BB.OFFER[who]['style'] if x['id'] != row['item'])
        t2 = C._file(on, {money.SEC_INV: BB.put_style(txt, who, dict(row, row=[str(int(other, 16)) if int(v) == int(row['item'], 16) else v for v in row['row']] if all(v.lstrip('-').isdigit() for v in row['row'])
                                                                     else [str(int(other, 16)) if v == str(int(row['item'], 16)) else v for v in row['row']], item=other))})
        back = C.apply(t2, [{'inv': inv, 'look': 'own', 'own': copies[inv]}])[0]
        check(style_rows(t2, inv) != style_rows(b, inv) and inv_moved(t2, back, inv, b), 'a hairstyle bought while %s was on, then back: that one stays' % look, n)


def part2(b):
    """The refusals."""
    look = lambda **kw: [dict({'inv': 0, 'look': 'vicki'}, **kw)]                    # noqa: E731
    check(raised(C.apply, b, look(look='nobody')) == raised(C.apply, b, look(look='billy')) == raised(C.apply, b, look(inv=1)) == 'unknown'
          == raised(C.apply, b, look(inv=2)) == raised(C.apply, b, look(inv=True)) == raised(C.apply, b, look(look=['vicki']))
          == raised(C.apply, b, look(clothes=1)) == raised(C.apply, b, ['vicki']), 'an unknown look, the other character’s, a made-up choice: refused')
    check(raised(C.apply, b, look() + look(look='mandy')) == 'unknown', 'two looks for one character in one go: refused')
    check(C.apply(b, []) == (b, []) and C.apply(b, look(look='own')) == (b, []), 'no choice, or back while the own look is on: nothing')
    t = appearance(b)
    li, _, ent, recs = entry(b, 0)
    at = {int(r['$key'], 16): i for i, r in enumerate(ent[PA.K_RECS])}
    put = lambda path, tok: je.put(t, PA._PATH + [li] + path, tok)                   # noqa: E731
    kits = je.get(t, PA._PATH + [li, PA.K_RECS, at[PA.BASE], PA.K_KITS])
    cases = {
        'the third look record is missing': t.replace(b'"$key":"0xa714bf1a"', b'"$key":"0xa714bf1b"'),
        'a look record has a label': put([PA.K_RECS, at[PA.BASE], PA.K_LABEL], b'{"$data":"0x12345678"}'),
        'a kit in another text form': put([PA.K_RECS, at[PA.BASE], PA.K_KITS], kits.replace(b'},{', b'}, {', 1)),
        'a kit with one more name': put([PA.K_RECS, at[PA.BASE], PA.K_KITS], kits.replace(b'{"$0x65121749"', b'{"x":0,"$0x65121749"', 1)),
        'a base look without a face': put([PA.K_RECS, at[PA.BASE], PA.K_KITS], b'[]'),
        'a short cache': put([PA.K_HEAD], b'[]'),
    }
    for name, txt in cases.items():
        bad = rebuilt(b, txt)
        r = C.read(bad)
        mine = r if 'missing' in name else r[:1]                                    # that one is gone from both entries
        check(txt != t and all((x['now'], x['problem']) == (None, 'layout') for x in mine) and ('missing' in name or r[1]['problem'] is None),
              'laid out another way (%s): that character can take no look, the other one can' % name, r)
        check(all(raised(C.apply, bad, [{'inv': x['inv'], 'look': x['id']}]) == 'layout' for x in C.looks()[::1 if name == 'a short cache' else 40] if x['inv'] == 0)
              and raised(C.apply, bad, look(look='own', own=C.own(b, 0))) == 'layout' and C.own(bad, 0) is None, 'laid out another way (%s): every look and the way back are refused' % name)
    gone = rebuilt(b, t.replace(b'"$key":"0xd058819f"', b'"$key":"0xd058819e"'))
    check([x['problem'] for x in C.read(gone)] == ['layout', None], 'no entry for Lucia: no look for her, Jason’s stay')
    check(C.read(b'not a save') == [] and C.own(b'not a save', 0) is None, 'not a save: nothing is offered')
    # a copy that is not whole is never used, and never written
    c = C.own(b, 0)
    on = C.apply(b, look())[0]
    start = C.apply(on, look(look='own'))[0]

    def signed(**kw):
        x = json.loads(json.dumps(dict(c, **kw)))
        x['sum'] = C._sum(x)
        return x
    foreign = dict(c['records'], **{'%08x' % PA.BASE: CL._text([tuple(x) for x in C._preset(0, 'andy')['face']]).decode()})
    hands = next(k for k, _ in CW.LOOKS['vicki']['body'] if role('lucia', k) == 'hands')
    piece = dict(c['records'], **{'%08x' % PA.MAIN: CL._text([*recs[PA.MAIN], (hands, CL.BASE)]).decode()})
    bad = {'a changed byte': dict(c, active='00000000'), 'no checksum': {k: v for k, v in c.items() if k != 'sum'}, 'not a copy': 'own', 'a list': [c],
           'a record missing': signed(records={k: v for k, v in c['records'].items() if k != '%08x' % PA.MAIN}),
           'text after a list': signed(cache=c['cache'] + ',1'), 'kits that are no kits': signed(records=dict(c['records'], **{'%08x' % PA.MAIN: '[1]'})),
           'an empty base look': signed(records=dict(c['records'], **{'%08x' % PA.BASE: '[]'})), 'another one’s face in it': signed(records=foreign),
           'a pointer that is no record': signed(active='"}'), 'one more field': signed(extra=1), 'a short cache': signed(cache='[]'),
           'no game': signed(game=''), 'a hairstyle row of no one': signed(more={'row': dict(c['more']['row'], item='zz')}), 'a made-up part': signed(more={'x': 1}),
           'Jason’s values on Lucia': signed(more={'fields': {'a': '1'}}), 'a piece of a look in it': signed(records=piece)}
    check(C.copy_ok(signed(), 0) and all(not C.copy_ok(x, 0) for x in bad.values()), 'copy_ok: a copy that is not whole is refused', [k for k, x in bad.items() if C.copy_ok(x, 0)])
    check(all(C.apply(on, look(look='own', own=x)) == (start, [dict(C.apply(on, look(look='own'))[1][0])]) for x in (bad['a changed byte'], bad['text after a list'])),
          'a damaged copy: back gives the start look, as without one')
    # a save that does not say which game it is of: its own look could not be told from another game's
    real_root, money._character_root = money._character_root, lambda inv, nth: None
    try:
        got = [(x['now'], x['problem'], x['game'], x['own']) for x in C.read(b)], C.own(b, 0), raised(C.apply, b, look()), raised(C.apply, on, look(look='own', own=c))
    finally:
        money._character_root = real_root
    check(got == ([(None, 'layout', None, None)] * 2, None, 'layout', 'layout'), 'a save without its game’s number: no look is offered, none is written', got)
    # Mandy's clothes off: an outfit that is on for a while only never gets into her own one
    while_only, own_at = 0x1116fccb, int(ent[PA.K_PREF]['$data'], 16)
    check(recs[while_only] and own_at not in (PA.MAIN, while_only) and recs[own_at] and recs[own_at] != recs[while_only], 'control: this save has another outfit of her own on', '%08x' % own_at)
    passing = rebuilt(b, put([PA.K_ACTIVE], b'{"$data":"0x%08x"}' % while_only))
    for who in ('vicki', 'mandy'):
        own_clothes_kept(passing, C.apply(passing, look(look=who, clothes=False))[0], 0, who + ', in an outfit for a while', 'save01')
        check(entry(C.apply(passing, look(look=who, clothes=False))[0], 0)[3] == entry(C.apply(b, look(look=who, clothes=False))[0], 0)[3],
              '%s without clothes, in an outfit for a while: the same kits as in her own outfit' % who)
    # a tattoo of her own stays on with a look and after it (Mandy's block alone has no place for it); 4f23a9d1, which 111 of the
    # 572 own looks have and Mandy's block too, is a body shape (Save Garage's table, since 2026-12-14): it goes with the body
    ink = '02c0568e'
    check(items.ITEMS[int(ink, 16)]['k'] == 'tattoo' and CL.SHAPE_LAYER.get('4f23a9d1') and ink not in [k for k, _ in recs[PA.BASE]], 'control: a tattoo, and a body shape')
    hers = rebuilt(b, put([PA.K_RECS, at[PA.BASE], PA.K_KITS], CL._text([*recs[PA.BASE], (ink, CL.BASE), ('4f23a9d1', CL.BASE)])))
    for who, stays in (('vicki', True), ('andrea', True), ('mandy', False)):
        inked = C.apply(hers, look(look=who))[0]
        back = [k for k, _ in entry(C.apply(inked, look(look='own'))[0], 0)[3][PA.BASE]]
        check((ink in back) is stays and '4f23a9d1' not in back, 'a tattoo of her own after %s and back without a copy: %s' % (who, 'it stays' if stays else 'Mandy’s block has no place for it'))
        check(C.apply(inked, look(look='own', own=C.own(hers, 0)))[0] == hers == rebuilt(hers, appearance(hers)), '... and back with the copy after %s: both, the whole save' % who)
    # the self-check, made to fail on purpose
    real_on, real_file = C._put_on, C._file
    others = next(i for i, s in enumerate(sections(b)[1]) if i != sections(b)[0].index(PA.SEC) and b'true' in s)

    def other_entry(b_, t_, inv, *a):                  # the writer also touches Jason's entry
        out = real_on(b_, t_, inv, *a)
        j = entry(b, 1)[0]
        return je.put(out, PA._PATH + [j, PA.K_PREF], b'{"$data":"0x00000001"}')

    def other_field(b_, t_, inv, *a):                  # ... or a field of her entry that is not a look's
        out = real_on(b_, t_, inv, *a)
        k = next(k for k in ent if k not in MAY and k != '$key')
        return je.put(out, PA._PATH + [li, k], b'0')

    def wrong_look(b_, t_, inv, look_, clothes):       # ... or writes another look
        return real_on(b_, t_, inv, 'andy', clothes)

    def other_section(b_, t_):                         # ... or the file gets another section changed
        ents, secs, gaps, head, tail = money._load(real_file(b_, t_))
        secs[others] = secs[others].replace(b'true', b'false', 1)
        return money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    for name, attr, fake in (('the other character', '_put_on', other_entry), ('another field', '_put_on', other_field), ('another look', '_put_on', wrong_look),
                             ('another section', '_file', other_section)):
        setattr(C, attr, fake)
        try:
            code = raised(C.apply, b, look())
        finally:
            C._put_on, C._file = real_on, real_file
        check(code == 'verify_failed', 'the self-check made to fail (%s changed too): refused' % name, code)
    check(C.apply(b, look())[0] == on, 'after that the real writer works again')


def other_saves(saves):
    """Part 2, the copies of other saves: another slot of the same game, another game, and an own look that is on while another
    one is kept."""
    b1, b5, b6 = (saves[i].read_bytes() for i in (0, 4, 5))
    check([C.game(b5, i) for i in (0, 1)] == [C.game(b6, i) for i in (0, 1)] and len({C.game(x, i) for x in (b1, b5) for i in (0, 1)}) == 4,
          'save05 and save06 are two saves of one game, save01 is of another one')
    theirs_wears = {k for k, _ in entry(b6, 0)[3][PA.MAIN]}
    check({'33c695c7', '84054c40'} <= theirs_wears and {0x33c695c7, 0x84054c40} <= money.STORY_GARMENTS, 'control: in save06 she wears two pieces that only the story gives')
    for inv, look, then in ((0, 'vicki', 'andrea'), (0, 'mandy', 'vicki'), (0, 'andrea', 'vicki'), (1, 'billy', 'bush')):
        who, theirs, src = C.WHO[inv], C.own(b6, inv), entry(b6, inv)[3]
        grouped, rest = ([lambda kits, g=g: [x for x in kits if bool(CL.group_of(who, x[0])) is g] for g in (True, False)])
        for clothes in (True, False):
            name = '%s%s, back with the copy of another slot' % (look, '' if clothes else ' without clothes')
            on = C.apply(b5, [{'inv': inv, 'look': look, 'clothes': clothes}])[0]
            start = C.apply(on, [{'inv': inv, 'look': 'own'}])[0]
            part, log = C.apply(on, [{'inv': inv, 'look': 'own', 'own': theirs, 'here': False}])
            (_, _, e0, r0), (_, _, e1, r1) = entry(start, inv), entry(part, inv)
            faces = with_face(inv, r1)
            check([(x['back'], x['clothes']) for x in log] == [('part', False)] and C.read(part)[inv]['now'] == 'own', '%s: it says that it is a part' % name, log)
            check(faces == with_face(inv, r0) and all(sorted(grouped(r1[f])) == sorted(grouped(src[PA.BASE])) for f in faces) and part != start, '%s: her face, hair and body are the ones of that save' % name)
            check(all(rest(r1[k]) == rest(r0[k]) for k in r0) and r1[PA.MAIN] == r0[PA.MAIN] and all(e0[k] == e1[k] for k in e0 if k != PA.K_RECS),
                  '%s: the clothes and all the rest are as without a copy' % name, {'%08x' % k for k in r0 if rest(r1[k]) != rest(r0[k])})
            check(clothes or rest(r1[PA.MAIN]) == rest(entry(b5, inv)[3][PA.MAIN]), '%s: what this save wore is still on' % name)
            check(not {k for k, _ in r1[PA.MAIN]} & {k for k, _ in rest(src[PA.MAIN])}, '%s: not one piece of that save’s clothes' % name)
            check(C.apply(on, [{'inv': inv, 'look': look, 'clothes': False, 'own': theirs, 'here': False}]) == (on, []), '%s: the look’s clothes off needs this save’s own copy' % look)
            got = C.apply(on, [{'inv': inv, 'look': then, 'own': theirs, 'here': False}])[0]
            check(C.read(got)[inv]['now'] == then and C.apply(got, [{'inv': inv, 'look': then, 'own': theirs, 'here': False}]) == (got, []), '%s, then %s with the copy of another slot: it reads as %s, and is settled' % (look, then, then))
            whole = entry(C.apply(on, [{'inv': inv, 'look': 'own', 'own': theirs}])[0], inv)[3]
            check(all(whole[f] == src[f] for f in C.FIVE), 'control: the very same copy as this slot’s own brings the clothes too')
            check(all(C.apply(on, [{'inv': inv, 'look': 'own', 'own': C.own(b1, inv), 'here': h}])[0] == start for h in (True, False)), '%s: a copy of another game is not used' % look)
        # her own look is on, and this slot has another own look kept
        back, log = C.apply(b5, [{'inv': inv, 'look': 'own', 'own': theirs}])
        r = entry(back, inv)[3]
        check([(x['was'], x['back'], x['clothes']) for x in log] == [('own', 'copy', True)] and all(r[f] == src[f] for f in C.FIVE) and C.read(back)[inv]['own'] == C.mark(theirs),
              'back while %s has an own look on: the kept one takes its place' % C.NAME[inv], log)
        check(C.apply(back, [{'inv': inv, 'look': 'own', 'own': theirs}]) == (back, []) and C.apply(b5, [{'inv': inv, 'look': 'own', 'own': C.own(b5, inv)}]) == (b5, [])
              and C.apply(b5, [{'inv': inv, 'look': 'own', 'own': theirs, 'here': False}]) == (b5, []), '... and nothing to do when it is on already, or is another slot’s')
    check(raised(C.apply, b1, [{'inv': 0, 'look': 'own', 'here': 1}]) == 'unknown', 'a made-up "here": refused')
    rec = C.rest(C.apply(b1, [{'inv': 1, 'look': 'billy'}])[0], 1)['records']
    check(C.rest_ok({'records': rec}, 1) and not any(C.rest_ok(x, i) for x, i in (({'records': rec}, 0), ({'records': {}}, 1), ({'records': []}, 1), ({'records': dict(rec, zz='[]')}, 1),
          ({'records': dict(rec, **{'%08x' % PA.MAIN: '[]'})}, 1), ({'records': {k: v + ' ' for k, v in rec.items()}}, 1), ({'records': {k: 1 for k in rec}}, 1), ({}, 1), ('x', 1))),
          'kept look records: only whole ones, in the save’s own text, never the clothes worn, and only Jason’s')
    check(raised(C.apply, b1, [{'inv': 0, 'look': 'own', 'rest': {'row': 1}}]) == raised(C.apply, b1, [{'inv': 0, 'look': 'own', 'rest': 'x'}]) == 'unknown', 'a made-up "rest": refused')
    # the hairstyle row names the wardrobe by its place in the list of parents, and the game moves that one between two saves
    (b3, b4), moved = ((HERE.parent / 'testdata' / 'outfits' / x).read_bytes() for x in ('save03.dat', 'save04.dat')), 0
    for a, z in ((b3, b4), (b4, b3), (b5, b6), (b6, b5)):
        for inv, look in ((0, 'nicole'), (1, 'billy')):
            who, kept = C.WHO[inv], C.own(a, inv)
            if not style_rows(a, inv):
                continue                                     # the starting hair: no row to bring back
            on = C.apply(z, [{'inv': inv, 'look': look, 'own': C.own(z, inv)}])[0]
            back, log = C.apply(on, [{'inv': inv, 'look': 'own', 'own': kept}])
            r0, r1 = C._row(a, who), C._row(back, who)
            moved += C._row(a, who)['row'] != r1['row'] if r1 else 0
            check(C.game(a, inv) == C.game(z, inv) and not style_rows(on, inv) and r1 and (r0['guid'], r0['item']) == (r1['guid'], r1['item']) and 'lost' not in log[0],
                  'back with a copy from another moment of the game: %s’s bought hairstyle is there again' % who, log)
    check(moved >= 2, 'control: in some of them the wardrobe has another place in the list', moved)
    # a row that cannot go back is told
    on = C.apply(b1, [{'inv': 0, 'look': 'nicole'}])[0]
    real, BB.put_style = BB.put_style, lambda *a: (_ for _ in ()).throw(C.fl.FeatureError('restore_mismatch'))
    try:
        log = C.apply(on, [{'inv': 0, 'look': 'own', 'own': C.own(b1, 0)}])[1]
    finally:
        BB.put_style = real
    check(log[0].get('lost') == 'hairstyle', 'a hairstyle row that cannot go back: the log says so', log)
    # an inventory the barber code cannot read (a game update): the look still comes back, and the log says what did not
    inv, look = next((i, x) for i, x in ((0, 'nicole'), (1, 'billy')) if style_rows(b1, i))
    on, copy, real = C.apply(b1, [{'inv': inv, 'look': look}])[0], C.own(b1, inv), C.BB.style_row

    def unreadable(*a):
        raise C.fl.FeatureError('hair_layout')
    C.BB.style_row = unreadable
    try:
        back, log = C.apply(on, [{'inv': inv, 'look': 'own', 'own': copy}])
    finally:
        C.BB.style_row = real
    check(not style_rows(on, inv) and C.read(back)[inv]['now'] == 'own' and log[0].get('lost') == 'hairstyle' and inv_moved(on, back, inv, b1),
          'an inventory the barber code cannot read: the own look comes back all the same, and the log says the hairstyle did not', log)
    # a look of an older version with its clothes on, repaired without the own copy: if the repair lost the clothes, it is refused
    worn, real = by_older(b1, inv, 'andrea' if inv == 0 else 'billy', True), C._put_on

    def undressed(b_, t_, inv_, look_, clothes):
        out = real(b_, t_, inv_, look_, clothes)
        s = C._state(out, inv_)
        return C._write(out, s['li'], [C._set(s, PA.MAIN, s['kits'][PA.MAIN][:1])])
    want = {'inv': inv, 'look': C.read(worn)[inv]['now'], 'clothes': False}
    good = C.read(C.apply(worn, [want])[0])[inv]
    C._put_on = undressed
    try:
        code = raised(C.apply, worn, [want])
    finally:
        C._put_on = real
    check(good['clothes'] is True and good['again'] is False and code == 'verify_failed', 'a repair that loses the look’s clothes is refused', (good, code))


# ---- part 3: the editor ----
ROWS = {'characters': True}                                  # the policy that has the rows (app.money_policy, the owner's build)
OUTFITS = dict(ROWS, playas=True, presets=True, outfitwear=True, garments=True, preset_kinds=None, body_sets=True)
KINDS = ('presets', 'outfitwear', 'named')                   # the rows of a character's outfits


def pick(inv, look, now='own', **kw):
    """A choice as the page sends it."""
    return dict({'src': 'characters', 'inv': inv, 'idx': 0, 'value': 0, 'newValue': 1, 'now': now, 'look': look, 'clothes': True}, **kw)


def rows_of(b, kind, policy=ROWS):
    return [x for x in money.scan(b, policy)['items'] if x['kind'] == kind]


def edited(b, changes, policy=OUTFITS):
    """(new save, log), or (None, the code of the refusal)."""
    try:
        return money.patch(b, changes, policy)
    except money.SaveError as e:
        return None, str(e)


def editor_save(path):
    """Part 3 on one save, in its own process -> (PASS, FAIL, {what was seen: how often})."""
    PASS.clear()
    FAIL.clear()
    b, n, seen = Path(path).read_bytes(), Path(path).stem, dict.fromkeys(NEED, 0)
    plain = money.scan(b)['items']
    with_rows = money.scan(b, ROWS)['items']
    rows = [x for x in with_rows if x['kind'] == 'characters']
    check([x for x in with_rows if x['kind'] != 'characters'] == plain and not any(x['kind'] == 'characters' for x in plain + money.scan(b, {'playas': True, 'characters': 1})['items']),
          'scan: the two rows only with the policy on, and no other row differs', n)
    copies = [C.own(b, i) for i in (0, 1)]
    check(rows == [{'src': 'characters', 'inv': i, 'idx': 0, 'kind': 'characters', 'name': 'Look of ' + C.NAME[i], 'value': 0, 'max': 1, 'now': 'own', 'clothes': False, 'problem': None,
                    'game': C.game(b, i), 'own': C.mark(copies[i]), 'again': False, 'fell': None, **{k: C.read(b)[i][k] for k in SHAPE}}
                   for i in (0, 1)], 'scan: one row for Lucia and one for Jason', (n, rows))
    both = [pick(0, 'vicki'), pick(1, 'billy', clothes=False)]
    on, log = edited(b, both, ROWS)
    want = C.apply(b, [{'inv': 0, 'look': 'vicki'}, {'inv': 1, 'look': 'billy', 'clothes': False}])
    check((on, log) == want, 'patch: both choices write what apply() writes', (n, log))
    after = money.scan(on, ROWS)['items']
    check([(x['now'], x['clothes'], x['value']) for x in after if x['kind'] == 'characters'] == [('vicki', True, 0), ('billy', False, 0)], 'scan after: the rows name the looks', n)
    # the rows below a hairstyle's row are one place higher now ('idx'); nothing else of them differs
    up = [(x['kind'], x['idx'] - y['idx']) for x, y in zip(with_rows, after) if x['kind'] not in KINDS + ('characters',) and x['idx'] != y['idx']]
    check({d for _, d in up} <= {1} and (not up or style_rows(b, 0) or style_rows(b, 1)), 'scan after: rows move up by the one row that went out, or not at all', (n, up[:4]))
    diff = [(x['kind'], x['inv']) for x, y in zip(with_rows, after) if dict(x, idx=0) != dict(y, idx=0) and x['kind'] != 'characters'
            and not ward_max_only(x, y)]
    check(len(after) == len(with_rows) and all(k in KINDS for k, _ in diff), 'scan after: no other row changes but the outfit rows', (n, diff))
    # money and ammo in the same edit as a look: each amount in its own row, everything else as with the look alone
    sums = [dict({k: x[k] for k in ('src', 'inv', 'idx', 'value') if k in x}, newValue=x['value'] + 7) for x in plain
            if x['kind'] in ('cash', 'bank', 'savings', 'ammo') and x['value'] + 7 <= x['max']]
    if sums:
        alone, mixed = edited(b, sums, ROWS)[0], edited(b, sums + both, ROWS)[0]
        said = lambda x: [(r['kind'], r['inv'], r['value']) for r in money.scan(x, ROWS)['items'] if not r.get('src')]      # noqa: E731
        check(said(mixed) == said(alone) != said(b) and [(x['now'], x['clothes']) for x in C.read(mixed)] == [('vicki', True), ('billy', False)],
              'money and ammo in one edit with two looks: every amount is the one asked for, in its own row', (n, len(sums)))
    back, log = edited(on, [pick(i, 'own', now, own=copies[i]) for i, now in ((0, 'vicki'), (1, 'billy'))], ROWS)
    check(back == rebuilt(b, appearance(b)) and [x['back'] for x in log] == ['copy', 'copy'], 'patch: both own looks back, the whole save again', (n, log))
    armour = next(x for x in plain if x['kind'] == 'armour' and x['inv'] == 1 and x['value'] < x['max'])      # another field of the very same entry
    more = {'src': 'armour', 'inv': 1, 'idx': armour['idx'], 'value': armour['value'], 'newValue': armour['max']}
    mixed = edited(b, [more, pick(1, 'billy')], ROWS)[0]
    check(mixed and mixed == edited(b, [pick(1, 'billy'), more], ROWS)[0] == C.apply(edited(b, [more], ROWS)[0], [{'inv': 1, 'look': 'billy'}])[0]
          and rows_of(mixed, 'armour')[1]['value'] == armour['max'], 'patch: a look and body armour for Jason in one edit, in either order: both are written', n)
    if n == 'save01':
        stale = {'no policy': (pick(0, 'vicki'), None), 'another look is on by now': (pick(0, 'vicki', 'mandy'), ROWS), 'the row says nothing about the look': (pick(0, 'vicki', None), ROWS),
                 'a value the row never has': (pick(0, 'vicki', value=1), ROWS), 'no look named': (pick(0, None), ROWS), 'a list': (pick(0, ['vicki']), ROWS), 'a third character': (pick(2, 'vicki'), ROWS)}
        got = {k: edited(b, [ch], pol)[1] for k, (ch, pol) in stale.items()}
        check(set(got.values()) == {'stale_item'}, 'patch: a choice that does not fit the save is stale', got)
        got = [edited(b, [ch], ROWS)[1] for ch in (pick(0, 'nobody'), pick(0, 'billy'), pick(0, 'vicki', clothes=1))] + [edited(b, [pick(0, 'vicki'), pick(0, 'mandy')], ROWS)[1]]
        check(got == ['playas_unknown'] * 4, 'patch: an unknown look, Jason’s on Lucia, a made-up switch, two looks for one character: refused', got)
        check(edited(b, [pick(0, 'vicki', newValue=0)], ROWS) == (b, []), 'patch: 0 -> 0 writes nothing')
        mandy = {'src': 'playas', 'inv': 0, 'idx': 0, 'value': 0, 'newValue': 1}         # the older row (engine/play_as.py) is still in money.py
        got = [edited(b, x)[1] for x in ([mandy, pick(0, 'vicki')], [pick(0, 'vicki'), mandy])]
        check(got == ['playas_unknown'] * 2, 'patch: the older "Play as" row and a look for Lucia in one edit: refused, in either order', got)
        check(edited(b, [mandy, pick(1, 'billy')])[0] == edited(b, [pick(0, 'mandy'), pick(1, 'billy')])[0], 'patch: ... and with a look for Jason: both are written')
        bad = rebuilt(b, appearance(b).replace(b'"$key":"0xa714bf1a"', b'"$key":"0xa714bf1b"'))
        check([x['problem'] for x in rows_of(bad, 'characters')] == ['layout'] * 2 and edited(bad, [pick(0, 'vicki', None)], ROWS)[1] == 'playas_layout', 'a save laid out another way: the rows say so, a look is refused')
        real = sys.modules.pop('characters')
        sys.modules['characters'] = None
        try:
            gone = rows_of(b, 'characters'), edited(b, [pick(0, 'vicki')], ROWS)[1]
        finally:
            sys.modules['characters'] = real
        check(gone == ([], 'stale_item'), 'a build without the module: no rows, no error', gone)
    for inv, look in ((0, 'vicki'), (1, 'billy')):
        outfit_rules(b, inv, look, n, seen)
    return list(PASS), list(FAIL), seen


NEED = tuple('%s %s' % (what, who) for who in C.WHO for what in ('saved outfit', 'worn now', 'main again', 'other character'))


def outfit_rules(b, inv, look, n, seen):
    """Saved outfits and "wear it now" write the records a look fills: never on a character with a look, never in one edit."""
    who, name = C.WHO[inv], C.NAME[inv]
    on = C.apply(b, [{'inv': inv, 'look': look}])[0]
    row, row_on = ([x for x in rows_of(s, 'presets', OUTFITS) if x['inv'] == inv] for s in (b, on))
    if not row or not row_on or row[0]['max'] <= row[0]['value']:
        return
    v, v_on = row[0]['value'], row_on[0]['value']
    put = lambda i, at, **kw: dict({'src': 'preset', 'inv': inv, 'idx': 0, 'value': at, 'newValue': at + 1, 'pick': [i]}, **kw)      # noqa: E731
    i = next((i for i in range(56) if edited(b, [put(i, v)])[0]), None)
    if i is None:
        return

    def rule(what, chg, chg_on):
        fine, code = edited(b, [chg])
        check(fine and fine != b, 'control: %s for %s goes through without a look' % (what, name), (n, code))
        got = [edited(b, x)[1] for x in ([chg, pick(inv, look)], [pick(inv, look), chg], [chg, pick(inv, 'own', own=C.own(b, inv))])]
        check(got == ['playas_with_outfits'] * 3, '%s for %s in one edit with a look, or with the own look back: refused, in either order' % (what, name), (n, got))
        check(edited(on, [chg_on])[1] == 'playas_look_on', '%s for %s while a look is on: refused' % (what, name), (n, edited(on, [chg_on])[1]))
        seen['%s %s' % (what, who)] += 1
        return fine
    rule('saved outfit', put(i, v), put(i, v_on))
    if edited(b, [put(i, v, wear=i)])[0]:
        worn = rule('worn now', put(i, v, wear=i), put(i, v_on, wear=i))
        if [x['value'] for x in rows_of(worn, 'outfitwear', OUTFITS) if x['inv'] == inv] == [1]:
            main = {'src': 'outfitwear', 'inv': inv, 'idx': 0, 'value': 1, 'newValue': 0}
            fine = edited(worn, [main])[0]
            got = [edited(worn, x)[1] for x in ([main, pick(inv, look)], [pick(inv, look), main])]
            check(fine and got == ['playas_with_outfits'] * 2, '“wear the main outfit again” for %s in one edit with a look: refused, in either order' % name, (n, got))
            seen['main again ' + who] += 1
            # the look takes the outfit worn off the pointers, and "back" puts them on it again
            dressed = C.apply(worn, [{'inv': inv, 'look': look}])[0]
            check(C.apply(dressed, [{'inv': inv, 'look': 'own', 'own': C.own(worn, inv)}])[0] == worn, 'a saved outfit worn now, then a look for %s, then back: it is worn again, the whole save back' % name, n)
    chg = put(i, v)
    other = dict(look='billy' if inv == 0 else 'vicki', inv=1 - inv)
    got = edited(b, [chg, pick(other['inv'], other['look'])])[0]
    check(got and got == C.apply(edited(b, [chg])[0], [other])[0], 'a saved outfit for %s goes with a look for the other character' % name, n)
    seen['other character ' + who] += 1


def part3_app(path):
    """The editor's own path, with a data folder of its own; nothing is sent and no other program is asked."""
    import shutil
    import tempfile
    import app
    import own_looks as OL
    b = Path(path).read_bytes()
    tmp = Path(tempfile.mkdtemp(prefix='characters-'))
    keep = (app.DATA, app.OWNER_BUILD, app._import_slot, app.tested_doc, dict(app.STATE), app.same_subnet)
    app.DATA, made, kept_first = tmp / 'data', [], []
    app.DATA.mkdir()
    app.same_subnet = lambda host: True                       # public_state() looks up no route to the PS5 port
    folder = app.DATA / 'own_looks'
    app._import_slot = lambda s, data, changes, *a, **k: (made.append((data, changes)), kept_first.append(sorted(x.name for x in folder.glob('*')) if folder.is_dir() else []))
    app.tested_doc = lambda: {}                               # nothing released, as tested.json is today

    def slot_of(data, file='sdimg_SAVEDATASARC0001', account='1234567890', mp=None):
        d = tmp / ('%s-%d' % (file, len(list(tmp.iterdir()))))
        d.mkdir()
        (d / 'SARC').write_bytes(data)
        mp = mp or app.money_policy(app.policy_now())
        return {'file': file, 'inner': 'SARC', 'dir': str(d), 'items': app.scan_save(data, mp)['items'], 'locked': False, 'modified': False, 'changes': [],
                'policySig': app.policy_sig(mp), 'account': account, 'subtitle': '', 'revision': '', 'ledger': None, 'garageFree': 0}

    def job(slot, *changes):
        """(the Fail code of Prepare or 'none', the save it made or None)."""
        del made[:], kept_first[:]
        lib = slot['file'] == app.LIBEDIT_FILE
        app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(tmp), user={'id': 'ABCD1234', 'name': 'user'},
                         slots=[] if lib else [slot], libedit=slot if lib else None)
        try:
            app.job_patch(slot['file'], list(changes))
        except app.Fail as e:
            return e.code, (made or [(None,)])[0][0]
        return 'none', made[0][0] if len(made) == 1 else None
    vicki, start = C.apply(b, [{'inv': 0, 'look': 'vicki'}])[0], None
    whole = rebuilt(b, appearance(b))
    one, acct, her = 'sdimg_SAVEDATASARC0001', '1234567890', C.own(b, 0)

    def kept_for(slot):
        """What the page is told about Lucia's kept copy for this slot (state.characters.kept)."""
        app.STATE.update(slots=[slot])
        return app.public_state()['characters']['kept'][slot['file']][0]
    try:
        # a users' build: since 1.0.5 (2026-12-12, the owner: "Yes, open it") the Characters category is there as in the
        # owner's build (a trial, on wherever trials are open), while the "Play as Mandy" card stays the owner's
        app.OWNER_BUILD = False
        us = slot_of(b)
        mp = app.money_policy(app.policy_now())
        check(mp['characters'] is True and mp['playas'] is False and [x['now'] for x in us['items'] if x['kind'] == 'characters'] == ['own', 'own'],
              'a users’ build: the policy is on (Play as Mandy stays off), two rows', (mp['characters'], mp['playas']))
        app.STATE.update(slots=[us])
        ul = app.public_state()['characters']
        sent = app.characters_looks()
        check(ul is not None and set(ul) == {'key', 'kept', 'marks'} and ul['marks'] == {us['file']: [False, False]} and ul['key'] == sent['key'] and [x['id'] for x in sent['looks']] == [x['id'] for x in C.looks()] and ul['kept'] == {us['file']: [None, None]},
              'a users’ build: the page gets the looks, nothing kept yet', ul and ul['kept'])
        got = job(us, pick(0, 'vicki'))
        check(got == ('none', vicki) and made[0][1] == [{'kind': 'characters', 'from': 0, 'to': 1}] and kept_first == [['1234567890-lucia.json']],
              'a users’ build: Prepare writes the look, with the own one kept first', (got[0], made and made[0][1], kept_first))
        shutil.rmtree(folder)                                     # the owner's part below starts with nothing kept
        app.OWNER_BUILD = True
        # the owner's library editor (its copies can go to any PS5 user): as if it were not there
        app.tested_doc = lambda: {'trials_for_users': True}
        lmp = app.money_policy(app.policy_now(test=False))
        lib = dict(slot_of(b, app.LIBEDIT_FILE, None, lmp), library={'mode': 'new', 'user': 'u', 'subtitle': 's', 'file': 'SARC', 'progress': None, 'name': '', 'saved': None, 'savedName': None})
        check(lmp['characters'] is False and not [x for x in lib['items'] if x['kind'] == 'characters'] and job(lib, pick(0, 'vicki')) == ('trial_not_allowed', None),
              'the library editor: no rows, and the change is refused by name, also the day trials are open for users')
        app.tested_doc = lambda: {}
        # the owner's build: a look, with the own one kept first
        own = slot_of(b)
        check(app.money_policy(app.policy_now())['characters'] is True and [x['now'] for x in own['items'] if x['kind'] == 'characters'] == ['own', 'own'], 'the owner’s build: the policy is on, two rows')
        check(app._trial_picks([pick(0, 'vicki')]) == ['play as look'], 'the change counts as a trial')
        check(job(own, pick(0, 'nobody')) == ('save_playas_unknown', None) and not folder.exists(), 'a refused Prepare keeps nothing')
        got = job(own, pick(0, 'vicki'))
        f = folder / '1234567890-lucia.json'
        check(got == ('none', vicki) and made[0][1] == [{'kind': 'characters', 'from': 0, 'to': 1}], 'Prepare writes what apply() writes and names the change', (got[0], made and made[0][1]))
        check(kept_first == [['1234567890-lucia.json']], 'the own look is in its file before the new save is made, and nothing else is there', kept_first)
        d = json.loads(f.read_text('utf-8'))
        check(d['v'] == 2 and [(x['slot'], x['look']) for x in d['copies']] == [(one, her)], 'the file holds exactly the own look of that slot')
        app.STATE.update(slots=[own])
        items = json.dumps(own['items'])
        st = app.public_state()
        kept, said = st['characters']['kept'], json.dumps(st)
        check(kept == {one: [{'at': d['copies'][0]['at'], 'slot': one, 'here': True, 'same': True, 'shape': C.kept_shape(her, 0)}, None]}, 'the page is told when, for which slot, and that this save has it now (1.2.7: and the body sliders Back brings)', kept)
        check(not [x for x in (her['sum'], her['game'], C.mark(her)) if x in said] and [set(x) for x in st['slots'][0]['items'] if x['kind'] == 'characters']
              == [{'src', 'inv', 'idx', 'kind', 'name', 'value', 'max', 'now', 'clothes', 'problem', 'again', 'fell', *SHAPE}] * 2,
              '... not the copy, and not which game it is of (1.2.6: and the body, SHAPE)')
        check('kept' not in json.dumps(st['slots']) and json.dumps(own['items']) == items, 'the rows of the save stay as they were (the page drops its picks when they change)')
        check(sent['looks'][0]['pic'] == 'playas-mandy.webp' and all(x['pic'] is None or (app.UI / x['pic']).is_file() for x in sent['looks'])
              and [{k: v for k, v in x.items() if k != 'pic'} for x in sent['looks']] == C.looks(), 'the page gets every look, each with its picture only when the file is there')
        check(len(json.dumps(st['characters'])) < 1000, 'the state, asked for every second, has only their key', len(json.dumps(st['characters'])))
        # the save with the look is on the PS5 by now and was downloaded again
        on = slot_of(vicki)
        kept = kept_for(on)
        check((kept['slot'], kept['here'], kept['same']) == (one, True, False), 'the page is told that the kept copy is not the look this save has now', kept)
        check(job(on, pick(0, 'own', 'vicki')) == ('none', whole), 'back, from the kept copy: the whole save again, byte for byte')
        b5, b6 = (Path(learn()[i]).read_bytes() for i in (4, 5))       # two saves of one game, and not b's
        fake = C.own(b5, 0)
        check(fake and fake != her and job(on, pick(0, 'own', 'vicki', own=fake, here=False)) == ('none', whole) == job(on, pick(0, 'own', 'vicki', own=dict(fake, game=her['game']), here=False)),
              'a copy sent with the change is thrown away, and whose it is: the kept one is used')
        first = f.read_bytes()
        got, direct = job(on, pick(0, 'mandy', 'vicki')), C.apply(b, [{'inv': 0, 'look': 'mandy'}])[0]       # Vicki took the hairstyle row out; Mandy's
        check(got[0] == 'none' and appearance(got[1]) == appearance(direct) and inventory(got[1])[1] == inventory(direct)[1]                  # block leaves that row alone
              and inventory(got[1])[0][0] == [r for r in inventory(direct)[0][0] if r not in style_rows(b, 0)] and f.read_bytes() == first,
              'from one look to another: as from the own look (but for the hairstyle row), and the file stays as it is')
        got = job(on, pick(0, 'andrea', 'vicki'))              # (byte for byte but for the colour rows' GUID numbers: same_rows)
        check(got[0] == 'none' and same_rows(got[1], C.apply(b, [{'inv': 0, 'look': 'andrea'}])[0]) and f.read_bytes() == first, 'from one look to a third: byte for byte as from the own look')
        # only the head went back to her own (an older editor, another tool): this look is not kept in place of the good copy
        half = slot_of(own_head(b, vicki, 0))
        kept = kept_for(half)
        check([x['now'] for x in half['items'] if x['kind'] == 'characters'] == ['mixed', 'own'] and (kept['here'], kept['same']) == (True, False), 'a half-gone look: the save says so, and the kept copy is offered', kept)
        got = job(half, pick(0, 'andrea', 'mixed'))
        check(got[0] == 'none' and same_rows(got[1], C.apply(b, [{'inv': 0, 'look': 'andrea'}])[0]) and f.read_bytes() == first, 'the next look on a half-gone one: as from the own look, and the good copy stays the only one')
        check(job(half, pick(0, 'own', 'mixed')) == ('none', whole), 'back from a half-gone look: the whole save again, byte for byte')
        # a look this editor's older versions wrote, with the copy they kept (no hairstyle row in it, and the save still has it)
        bare = {k: v for k, v in her.items() if k not in ('more', 'sum')}
        bare['sum'] = C._sum(bare)
        good = f.read_bytes()
        f.write_text(json.dumps({'v': 2, 'copies': [{'at': 1795000000, 'slot': one, 'look': bare}]}), 'utf-8')
        was = slot_of(by_older(b, 0, 'andrea'))
        check([x['again'] for x in was['items'] if x['kind'] == 'characters'] == [True, False] and kept_for(was)['here'], 'a look of an older version: the page is told')
        check(job(was, pick(0, 'andrea', 'andrea', clothes=False)) == ('none', C.apply(by_older(b, 0, 'andrea'), [{'inv': 0, 'look': 'andrea', 'clothes': False, 'own': her}])[0])
              and kits_alike(made[0][0], C.apply(b, [{'inv': 0, 'look': 'andrea', 'clothes': False}])[0], 0), '... picked again: every piece of a look put on now')
        now = OL.copies(folder, acct, 0)
        # (2026-12-16: and the colour rows, which an older version never changed: colour_rows.py)
        check([(x['at'], x['slot'], x['look']['more']) for x in now] == [(1795000000, one, {k: her['more'][k] for k in ('row', 'shades') if k in her['more']})], '... its copy got the hairstyle row before that row went out, with its old date', now and now[-1]['at'])
        check(job(slot_of(made[0][0]), pick(0, 'own', 'andrea')) == ('none', whole), '... and back: the whole save again, byte for byte')
        f.write_bytes(good)
        # the same, and no copy of this save: what it has of the other parts is kept alone, and comes back
        f.unlink()
        older = by_older(b, 0, 'andrea')
        was = slot_of(older)
        rest = {k: her['more'][k] for k in ('row', 'shades') if k in her['more']}      # 2026-12-16: the colour rows are kept too
        check(kept_for(was) is None and job(was, pick(0, 'andrea', 'andrea', clothes=False)) == ('none', C.apply(older, [{'inv': 0, 'look': 'andrea', 'clothes': False}])[0]) and not style_rows(made[0][0], 0),
              'a save that came with an older version’s look, no copy: picked again, it is repaired')
        check(json.loads(f.read_text('utf-8')) == {'v': 2, 'copies': [], 'left': [{'slot': one, 'game': her['game'], 'rest': rest}]} and OL.copies(folder, acct, 0) == [] and OL.left(folder, acct, one, 0, her['game']) == rest
              and OL.left(folder, acct, 'x', 0, her['game']) == OL.left(folder, acct, one, 0, 'x') == {} and kept_for(slot_of(made[0][0])) is None, '... its hairstyle row is kept, and that is no copy of a look')
        again = made[0][0]
        check(job(slot_of(again), pick(0, 'own', 'andrea', rest={'row': 1})) == ('none', C.apply(again, [{'inv': 0, 'look': 'own', 'rest': rest}])[0]) and style_rows(made[0][0], 0) == style_rows(b, 0),
              '... and back: the start look, and the hairstyle row again (what the page sends for it is thrown away)')
        check(job(slot_of(b), pick(0, 'vicki'))[0] == 'none' and [x['look'] for x in OL.copies(folder, acct, 0)] == [her] and OL.left(folder, acct, one, 0, her['game']) == rest, 'a copy kept later stands beside it')
        # Jason came with Billy by an older version, and there is no copy: Niko's look replaces the records with his tattoos, so
        # those are kept first, the page is told, and they come back as without Niko
        g1 = C.game(b, 1)
        billy = by_older(b, 1, 'billy')
        own1, f1 = C.rest(billy, 1), folder / f.name.replace('lucia', 'jason')
        had1 = f1.read_bytes() if f1.is_file() else None
        f1.unlink(missing_ok=True)
        told = lambda sl: (app.STATE.update(slots=[sl]), app.public_state()['characters'])[1]                  # noqa: E731
        check(job(slot_of(billy), pick(1, 'hitman', 'billy')) == ('none', C.apply(billy, [{'inv': 1, 'look': 'hitman'}])[0]) and OL.left(folder, acct, one, 1, g1) == own1 and 'records' in own1,
              'Niko over a look that came with the save: Jason’s look records are kept first')
        niko = made[0][0]
        v = told(slot_of(niko))
        check(v['kept'][one][1] is None and v['marks'][one] == [False, True] and told(slot_of(niko, account='99'))['marks'][one] == [False, False], '... and the page is told that his tattoos come back')
        check(job(slot_of(niko), pick(1, 'hitman', 'hitman'))[0] in ('none', 'no_change', 'nothing') and OL.left(folder, acct, one, 1, g1) == own1, '... what Niko’s save has of them never takes their place')
        check(job(slot_of(niko), pick(1, 'own', 'hitman')) == ('none', C.apply(niko, [{'inv': 1, 'look': 'own', 'rest': own1}])[0])
              and all(entry(made[0][0], 1)[3][k] == v for k, v in entry(C.apply(billy, [{'inv': 1, 'look': 'own'}])[0], 1)[3].items() if k != PA.MAIN), '... and back: as without Niko')
        f1.unlink()
        if had1 is not None:
            f1.write_bytes(had1)
        f.write_text(json.dumps({'v': 2, 'copies': [], 'left': [{'slot': one, 'game': her['game'], 'rest': {'row': dict(rest['row'], item='zz')}}]}), 'utf-8')
        check(OL.left(folder, acct, one, 0, her['game']) == {}, 'a kept row that is not whole is not used')
        f.write_bytes(good)
        # Save Swap: a friend's save comes into the slot, and gets a look too
        b4 = Path(learn()[3]).read_bytes()
        theirs, friend = C.own(b4, 0), tmp / 'friend'
        friend.write_bytes(b4)
        app._use_base(on, friend, {'user': 'friend', 'subtitle': 'theirs'})
        check(theirs['game'] != her['game'] and kept_for(on) is None, 'a friend’s save in the slot: no copy of the user’s own Lucia is offered for it')
        got = job(on, pick(0, 'andrea'))
        check(got == ('none', C.apply(b4, [{'inv': 0, 'look': 'andrea'}])[0]) and [c['kind'] for c in made[0][1]] == ['swap', 'characters'], 'the friend’s save gets a look: from the friend’s save')
        check([(x['slot'], x['look']) for x in OL.copies(folder, acct, 0)] == [(one, her), (one, theirs)], 'both Lucias are kept for the slot, the user’s own one as it was')
        app._use_base(on, None)
        kept = kept_for(on)
        check((kept['at'], kept['here'], kept['same']) == (d['copies'][0]['at'], True, False) and job(on, pick(0, 'own', 'vicki')) == ('none', whole), 'the user’s own save again, then back: her own Lucia, the whole save byte for byte', kept)
        back = slot_of(got[1])
        check(kept_for(back)['here'] and job(back, pick(0, 'own', 'andrea')) == ('none', rebuilt(b4, appearance(b4))), 'and the friend’s save gets the friend’s Lucia back')
        third = C.apply(Path(learn()[6]).read_bytes(), [{'inv': 0, 'look': 'vicki'}])[0]
        check(kept_for(slot_of(third)) is None and job(slot_of(third), pick(0, 'own', 'vicki')) == ('none', C.apply(third, [{'inv': 0, 'look': 'own'}])[0]),
              'a third game that came with a look: neither of the two Lucias, but the one the game starts with')
        # another slot of the same account: the face, hair and body of the newest copy of the same game; its own one as soon as it has one
        two = 'sdimg_SAVEDATASARC0002'
        kept, part = kept_for(slot_of(vicki, two)), C.apply(vicki, [{'inv': 0, 'look': 'own', 'own': her, 'here': False}])[0]
        check((kept['slot'], kept['here'], kept['same']) == (one, False, False) and part not in (whole, start) and job(slot_of(vicki, two), pick(0, 'own', 'vicki')) == ('none', part),
              'another slot of the account gets the face, hair and body of the newest copy of its game, and the page says whose it is', kept)
        check(job(slot_of(b5, two), pick(0, 'andrea'))[0] == 'none' and OL.find(folder, acct, two, 0, C.game(b5, 0))['look'] == C.own(b5, 0) and OL.find(folder, acct, one, 0, her['game'])['look'] == her
              and OL.find(folder, acct, two, 0, her['game'])['look'] == her, 'each save keeps its own look')
        # the slot has another own look by now (a save from before, another haircut): the kept one is offered, and comes back exactly
        older = slot_of(b6, two)
        kept = kept_for(older)
        check((kept['here'], kept['same']) == (True, False), 'an own look is on, and it is not the kept one: the page is told', kept)
        check(job(older, pick(0, 'own')) == ('none', C.apply(b6, [{'inv': 0, 'look': 'own', 'own': C.own(b5, 0)}])[0]) and all(entry(made[0][0], 0)[3][k] == entry(b5, 0)[3][k] for k in C.FIVE), 'back then: the kept look, its clothes too')
        check(job(older, pick(0, 'vicki'))[0] == 'none' and [x['look'] for x in OL.copies(folder, acct, 0) if x['slot'] == two] == [C.own(b5, 0), C.own(b6, 0)]
              and OL.find(folder, acct, two, 0, C.game(b5, 0))['look'] == C.own(b6, 0), 'a look on that one: both own looks are kept, the newest is the way back')
        # no copy: another account, a damaged file
        start = C.apply(vicki, [{'inv': 0, 'look': 'own'}])[0]
        check(start not in (whole, part) and job(slot_of(vicki, account='99'), pick(0, 'own', 'vicki')) == ('none', start), 'without a copy: the look the game starts with')
        good = f.read_text('utf-8')
        for what, text in (('cut off', good[:-40]), ('changed', good.replace('3db5f65a', '3db5f65b')), ('a list', '[]'), ('empty', ''), ('the form before', json.dumps({'v': 1, 'copies': {one: {'at': 1, 'look': her}}}))):
            f.write_text(text, 'utf-8')
            check(OL.copies(folder, acct, 0) == [] and job(on, pick(0, 'own', 'vicki')) == ('none', start), 'a damaged file (%s) is not used' % what)
        check(job(own, pick(0, 'vicki')) == ('none', vicki) and [x['look'] for x in OL.copies(folder, acct, 0)] == [her], 'a damaged file is written anew with the next look')
        # no way back kept, no look
        at = OL.copies(folder, acct, 0)[0]['at']
        OL.keep(folder, acct, one, [(0, her)], at + 500)
        check([x['at'] for x in OL.copies(folder, acct, 0)] == [at], 'the same look again: the file stays as it is')
        later = dict(her, times=her['times'].replace(']', ',0]', 1) if her['times'] != '[]' else '[0]')
        later['sum'] = C._sum(later)
        OL.keep(folder, acct, one, [(0, later)], at + 900)
        check([(x['at'], x['look']) for x in OL.copies(folder, acct, 0)] == [(at + 900, later)], 'the same look with the game’s newer times: one copy, the newer one')
        shutil.rmtree(folder)
        folder.write_text('in the way')
        check(job(own, pick(0, 'vicki')) == ('look_not_kept', None), 'the copy cannot be written: no look goes into the save')
        folder.unlink()
        # how many are kept: the older looks of one save go first, then the oldest
        his = [C.own(x, 1) for x in (b5, b6)]
        for k, (slot, look) in enumerate([('a', his[0]), ('b', his[0]), ('b', his[1])] + [('slot%02d' % k, C.own(b, 1)) for k in range(OL.COPIES - 3)]):
            OL.keep(folder, 'a/b:c', slot, [(1, look)], 1000 + k)
        full = [(x['at'], x['slot']) for x in OL.copies(folder, 'a/b:c', 1)]
        OL.keep(folder, 'a/b:c', 'c', [(1, his[0])], 2000)
        more = [(x['at'], x['slot']) for x in OL.copies(folder, 'a/b:c', 1)]
        OL.keep(folder, 'a/b:c', 'd', [(1, his[0])], 2001)
        check(len(full) == OL.COPIES and full[:3] == [(1000, 'a'), (1001, 'b'), (1002, 'b')] and more == [full[0]] + full[2:] + [(2000, 'c')]
              and [(x['at'], x['slot']) for x in OL.copies(folder, 'a/b:c', 1)] == more[1:] + [(2001, 'd')], 'a full file: first the older look of a save that has a newer one goes, then the oldest')
        check([x.name for x in folder.iterdir()] == ['a_b_c-jason.json'], 'one file for an account and character, with a name Windows takes', [x.name for x in folder.iterdir()])
        # Jason, and a saved outfit on a character with a look
        jason = slot_of(b, account='7')
        check(job(jason, pick(1, 'bush', clothes=False)) == ('none', C.apply(b, [{'inv': 1, 'look': 'bush', 'clothes': False}])[0]) and C.copy_ok(OL.find(folder, '7', 'x', 1, C.game(b, 1))['look'], 1), 'Jason the same way')
        worn = slot_of(vicki)
        row = next(x for x in worn['items'] if x['kind'] == 'presets' and x['inv'] == 0)
        code = job(worn, {'src': 'preset', 'inv': 0, 'idx': 0, 'value': row['value'], 'newValue': row['value'] + 1, 'pick': [0]})
        check(code == ('save_playas_look_on', None), 'a saved outfit while a look is on: refused with the code the page knows', code)
    finally:
        app.DATA, app.OWNER_BUILD, app._import_slot, app.tested_doc = keep[:4]
        app.same_subnet = keep[5]
        app.STATE.clear()
        app.STATE.update(keep[4])
        shutil.rmtree(tmp, ignore_errors=True)


def every_save():
    """--all: what read() says about every distinct save on this PC (config.json is never opened)."""
    import collections
    seen, got, why = set(), collections.Counter(), collections.Counter()
    t = time.time()
    for root in (Path.home() / 'GTA6SaveEditor', Path.home() / 'Documents', HERE / 'testdata'):
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in fn:
                p = Path(dp) / f
                try:
                    if f.lower() == 'config.json' or p.stat().st_size < 100000 or p.open('rb').read(4) != b'JSAV':
                        continue
                    b = p.read_bytes()
                    money._load(b)
                except (OSError, money.SaveError):
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h in seen:
                    continue
                seen.add(h)
                rows = C.read(b)
                sg = CL.read(b)['characters'] if len(seen) % 20 == 1 or any(r['now'] != 'own' for r in rows) else None
                for r in rows:
                    got[(r['who'], r['now'])] += 1
                    if sg and r['now'] not in (None, 'mixed', 'own') and C._OURS.get((r['inv'], sg[r['who']]['now'])) != r['now']:
                        why[(r['who'], r['now'], sg[r['who']]['now'])] += 1
                if not rows:
                    got[('no PlayerAppearance', None)] += 1
    print('every save: %d distinct, %s   (%.0f s)' % (len(seen), dict(got), time.time() - t))
    check(len(seen) > 8 and not why, '--all: Save Garage’s reader names the same look wherever one is on', dict(why))


def main():
    looks = C.looks()
    by = {(x['inv'], x['id']): x for x in looks}
    old = [by[x[:2]] for x in C._TABLE[:OLD]]
    check([sum(x['inv'] == i for x in old) for i in (0, 1)] == [12, 21] and len({x['id'] for x in old}) == 33, 'the first 33 looks: 12 for Lucia, 21 for Jason')
    check({(C.WHO[i], s) for i, s in ((x[0], x[2]) for x in C._TABLE[:OLD])} == {k for k in CL0.PRESETS if k[1] != 'own'} and len(CL0.PRESETS) == 35, 'every look of Save Garage 1.57.0 is among them')
    left = {k for k in CL.PRESETS if k[1] != 'own'} - {(C.WHO[i], s) for (i, _), s in C._SG.items()}
    words = C.re.compile('nud|naked|porn|dick|fap|douche|sugar|strip|sexy |gay|whore|slut|hooker|escort|fuck|cock|pussy|tits|boobs|penis|orgy|fetish|bdsm|milf|lesb', C.re.I)
    gay = {k for k in CL.PRESETS if C.re.search(r'\bGay\b', CL.PRESETS[k]['name'])}         # the game's mark for these people, not shown
    check(len(gay) == 5 and not gay & left and not [x for x in looks if C.re.search('gay', x['name'], C.re.I)], 'the mark "Gay" is on no card, and the looks are there', gay)
    # 2026-12-16: new_looks.py adds 26 looks of its own to his table (the alien, the monsters, 15 story people): his are the rest
    new = {k for k, p in CL.PRESETS.items() if p.get('new')}
    check(len(new) == 26 and new == {(x[0], x[1]) for x in NL.D.NEW} and {(C.WHO[x['inv']], x['id']) for x in looks} >= new,
          'the 26 new looks are in the table and on the cards')
    check(left and all(words.search(CL.PRESETS[k]['name'] + ' ') for k in left) and len(left) + len(looks) - len(new) + 2 == len(CL.PRESETS) - len(new) == 1311, 'every look of Save Garage 1.61.0 is there but the nudists and the sexual or rude names', (len(left), len(looks)))
    check(not [x['name'] for x in looks if words.search(x['name'] + ' ') or C.re.search(r'[()#]', x['name'])], 'no card has such a name, or a mark of the game’s own')
    check(len({(x['inv'], x['name'].lower()) for x in looks}) == len(looks) == len(by) == len({x['id'] for x in looks}), 'no two looks of a character have the same name, no two looks the same id')
    heads = [(x['inv'], k) for x in looks for k, _ in C._preset(x['inv'], x['id'])['face'] if role(C.WHO[x['inv']], k) == 'head']
    check(len(set(heads)) == len(heads) and {(x['inv'], x['id']) for x in looks} == {(i, C._HEADS[i][k]) for i, k in heads}, 'every look has a head, and no two have the same one: the save says which look is on')
    check({x['id']: x['seen'] for x in looks if x['seen']} == {'mandy': 'ps5', 'vicki': 'saves', 'sexyy_red': 'saves', 'valentina': 'saves',
          'andrea': 'players', 'nicole': 'players', 'drequan': 'players', 'hitman': 'players', 'ped_a701323b': 'one', 'ped_62e3ca83': 'one', 'nastydimez_roxyrashad': 'one',
          'cal': 'part', 'raul': 'part', 'tal_kb': 'part', 'bones': 'part', 'viper': 'part'}, 'only Mandy is marked as tested on the PS5; what players told of the others is marked as theirs')
    check([x['seen'] for x in looks] == sorted((x['seen'] for x in looks), key=C.SEEN.index), 'the best known come first')
    check({x['id'] for x in looks if C._preset(x['inv'], x['id']).get('confirmed')} >= set(PROVEN) and set(CW.LOOKS) == set(PROVEN.values()), 'the four looks with a working save behind them are those four')
    check({x['id'] for x in looks if x['clothes'] and not x.get('try')} == set(PROVEN) | {'nicole', 'hitman', 'tal_kb'} and [x['id'] for x in looks if x.get('whole')] == ['hitman'],
          'clothes are offered as known only for the looks of working saves, Nicole, Niko (always) and Kodak’s chain; all others as never tried')
    check([x['id'] for x in old if not x['clothes']] == [x['id'] for x in old if not x['body']] == ['story_face_36', 'story_face_35'], 'the two story faces have no body and no clothes')
    check(not [x['id'] for x in looks if x['kind'] == 'people' and (x['clothes'] or x['body'])], 'the people of the streets are face and hair only')
    check(all(C.re.fullmatch(r'[a-z0-9_]{2,24}', x['id']) for x in old) and all(C.re.fullmatch(r'[a-z0-9_]{2,60}', x['id']) for x in looks), 'ids that suit a file name (the pictures: ui/characters/<id>.webp)')
    sums = {n: hashlib.sha256((HERE / 'sgx' / n).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for n in COPIED}
    check(sums == COPIED, 'the four copied files are the ones that were copied', sums)
    sums = {n: hashlib.sha256((HERE / 'sgx161' / n).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for n in BESIDE}
    check(sums == BESIDE, 'the files of Save Garage 1.61.0 are the ones that were copied', sums)
    saves = learn()
    check(len(saves) == 8, 'the 8 real saves were found')
    if saves:
        jobs = [(str(p), k, first) for first in range(PARTS) for k, p in enumerate(saves)]
        with ProcessPoolExecutor(max_workers=min(len(jobs), max(2, (os.cpu_count() or 4) - 4))) as ex:
            done = exact = 0
            for ok, bad, n, same in ex.map(one_save, jobs):
                PASS.extend(ok)
                FAIL.extend(bad)
                done, exact = done + n, exact + same
            print('part 1: %d looks put on and taken back on %d saves   (%.0f s)' % (done, len(saves), time.time() - T0), flush=True)
            seen = dict.fromkeys(NEED, 0)
            for ok, bad, got in ex.map(editor_save, [str(p) for p in saves]):
                PASS.extend(ok)
                FAIL.extend(bad)
                seen = {k: seen[k] + got[k] for k in seen}
        print('part 3: the editor on %d saves; outfit rules seen: %s   (%.0f s)' % (len(saves), ', '.join('%s %d' % x for x in seen.items()), time.time() - T0), flush=True)
        clothed = sum(x['clothes'] for x in looks if (x['inv'], x['id']) not in OLD_ONES | {(1, 'hitman')})
        check(done == (66 + 2) * len(saves) + (len(looks) - OLD - 1) + clothed, 'the first 33 looks and Niko, with and without clothes, ran on every save, and every other look on one', done)
        check(exact == 7 * PARTS, 'on 7 of the 8 saves "the whole save back" is the file itself (save08 ends in fewer zero bytes than the game writes)', exact)
        check(all(seen.values()), 'every outfit rule really ran, for Lucia and for Jason', seen)
        part2(saves[0].read_bytes())
        other_saves(saves)
        part3_app(saves[0])
        print('part 2: refusals, part 3: the editor’s own path   (%.0f s)' % (time.time() - T0), flush=True)
    if '--all' in sys.argv:
        every_save()
    print('test_characters: %d/%d passed   (%.0f s)' % (len(PASS), len(PASS) + len(FAIL), time.time() - T0))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
