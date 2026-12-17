# Contains material from VIce Studio by Loomirr, GPL-3.0 (https://github.com/Loomirr/VIceStudio): the method below (an NPC
# piece goes on together with its full drawing record) and the data in engine/npcwear_data.py. VIce Studio is an
# unofficial modified version of Save Garage. Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage):
# the model and the wearers of each piece (its npcpiecedata.py). Both GPL-3.0; see NOTICE.md. The code is Astra XO's own.
"""Clothes of characters (Trial, 2026-12-16): a piece of another character's clothes that no shop of the game sells goes
on Jason together with its drawing data. First case: Dook's "cross patch" jeans, 0xC3EEC7E4. With only the piece's code in
the outfit (what this editor and Save Garage wrote until now) the PS5 showed camo shorts instead.

WHICH WAY VICE STUDIO'S AUTHOR SAW WORKING (read in VIce Studio's source, 2026-12-16, src/npc_wear.rs)
  Two ways, both reported by him for a PS5:
  * "wear now" (wear_rendered): its panel marks "Dook's jeans" (C3EEC7E4 and 4928BA55: "This style appeared on Jason's
    current look") and "Wear Dook's party outfit" ("The outfit appeared on Jason") as seen on a PlayStation. Its test
    local_cross_patch_jeans shows what it writes for C3EEC7E4: in Jason's worn record 9d26590d the bottoms go out and the
    jeans (state base) go in at the end; Jason's wardrobe gets a row for the jeans, marked worn, with the jeans' state, and
    the old bottoms' row is no longer marked worn; the jeans' full drawing record goes into the render cache $0xcabbe057
    at entry 19, in place of an empty entry. It refuses unless both outfit pointers already name 9d26590d ("Choose an
    unsaved outfit in-game first"). A worn-kit code alone "did not display the jeans on PS5" (its own words).
  * a saved outfit (README: "Dook's cross-patch jeans and Kodak's 1800 chain working together on a saved outfit for
    regular Jason. I tested that combo on PS5."): the piece in a saved outfit, its record in the cache, a wardrobe row not
    marked worn; the player then picks the outfit in the game.
  This module follows the first way (the one his panel marks for the jeans themselves), as exactly as our checks allow.
  Two differences, both on purpose:
  * the cache: only an empty entry 12..21 that is exactly the game's empty entry (charlooks.EMPTY_ENTRY) is taken, never
    entry 0..11 or 22, and never a new entry after 22. VIce appends after entry 22 when 12..21 are full; no save the game
    wrote on this PC has a cache longer than 23 entries (377 game-written saves read on 2026-12-16), so that is refused
    here ('no_cache_room'). VIce's own place for each piece (_AT, from its place_render_record) is used when it is empty.
  * VIce also points the game's "remembered bottoms" (a row of another section) at the jeans when such a row exists
    (sync_jeans). Not done here: only PlayerAppearance and the inventory change. Whether the game needs it is not known.

WHAT IT WRITES, for each character asked for (only Jason has pieces), in two sections and nowhere else
  PlayerAppearance 9653b39d, the character's entry: the kits of the worn record 9d26590d (a piece of the same wardrobe
  slot goes out, the new one goes in at the end; the look's face, hair and body kits and every other piece stay) and, for
  each piece, its record in the render cache (an empty entry 12..21; an entry that holds the piece already is kept, or
  written again with our record when it differs: never a second one).
  Inventory d3f59a5e, the character's clothing table: the piece's row marked worn with the piece's state (a new row,
  exactly as the wardrobe writes one, when it has none); every other row of that slot marked worn is no longer marked
  worn. Nothing is deleted.
  Refused with no change: a save not laid out as known ('layout'), pointers not on 9d26590d ('not_worn'), no empty cache
  entry left ('no_cache_room'), two worn pieces or wants in one slot ('slot_twice'), a cache entry of the piece in 0..11 /
  22 or twice ('cache_conflict'), a wardrobe row of the piece in another slot, twice, or in a locker ('row_conflict'), more
  than 60 kits ('too_many'), the item cap ('items_limit'), a piece of the other body ('wrong_body'), an unknown piece or
  state ('unknown_kit', 'bad_state'), wants not in the page's form ('bad_request'). The result is read back (both sections
  parsed against the plan, the cache entries as exact text, every other section byte for byte; 'verify_failed' otherwise);
  the same wants again change nothing.
THE WAY BACK: the log's 'back' is a kept copy of what was there before (worn kits, cache entries, row flags and states,
  the rows added). undo(b, back) puts it back while the save still holds exactly what apply wrote ('stale' otherwise).
NOT KNOWN (why it is a Trial): nobody tried it from this editor on a PS5. The records are VIce's, made from the game's
  Xbox files, not taken from a PS5 save (one game-written PS5 record of Dook's sunglasses 8d05cdc0 on this PC has the same
  drawables but other print tags and three bytes 255 where VIce's has 0). The game may rebuild the cache, drop the row, or
  take the piece off when clothes are changed in the game.
"""
import base64
import hashlib
import json
import re
import zlib

import money as M
import neon_outfits as NO
import npcwear_data as D
import play_as as PA
from sgx import featurelib as fl
from sgx161 import charlooks as CL

SEC_LOOKS, SEC_INV = 0x9653b39d, 0xd3f59a5e
WHO = ('lucia', 'jason')
WORN = '9d26590d'
BASE = '44e21c90'
BLANK = CL.EMPTY_ENTRY                     # the game's empty cache entry, byte for byte
ZONE = range(12, 22)                       # the entries a piece may take (22 is the reserved one)
CACHE_N = 23                               # every game-written cache on this PC
KITS_MAX = 60                              # Neon Tide / VIce: the most kits an outfit record holds
ITEMS_MAX = 5832                           # neon_weapons.ITEMS_MAX: the most Items the game is known to load
# VIce's place_render_record: the entry it puts each piece in when that one is empty (19 for the rest)
_AT = {'2413b688': 17, 'ac629c44': 18, '958612ae': 19, '4928ba55': 19, 'f612293f': 20, '6c1832c8': 21}
SEEN = frozenset({'c3eec7e4', '4928ba55'})  # pieces VIce Studio's author marks as seen on a PS5 (wear now)
SEEN_OUTFITS = frozenset({'dook_party'})    # "Wear Dook's party outfit", marked the same
SLOT_NAME = {'7b3af719': 'Bottoms', '85fc2386': 'Shoes', '025dd593': 'Top', '022bd537': 'Jacket', 'a94cdcc3': 'Necklace',
             '5f8d7725': 'Piercing', '01add2ee': 'Watch', '0c065c44': 'Bracelet', '259c49af': 'Rings', '671df70d': 'Glasses'}
CREDIT = 'VIce Studio by Loomirr (GPL-3.0); wearers: Save Garage by NotHGM (GPL-3.0)'
HEX = re.compile(r'[0-9a-f]{8}')
_RECS = {}


class NpcWearError(M.SaveError):
    """code: one of the words in the module text; detail: the piece (hex) or the character, when there is one."""
    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code, self.detail = code, detail


def records():
    """{kit: its record, the exact text of VIce's cast-layers.json line (bytes)}; checked against RECORD_SHA."""
    if not _RECS:
        blob = zlib.decompress(base64.b64decode(''.join(D.RECORDS_Z)))
        got = dict(zip(D.ORDER, blob.split(b'\n')))
        if len(got) != len(D.ORDER) or any(hashlib.sha256(v).hexdigest() != D.RECORD_SHA[k] for k, v in got.items()):
            raise NpcWearError('layout', 'data')
        _RECS.update(got)
    return _RECS


PIECES = {p['kit']: p for p in D.PIECES}
OUTFITS = {o['id']: o for o in D.OUTFITS}


def offers():
    """What can be put on: {'characters': {'lucia': [], 'jason': [piece...]}, 'outfits': [...], 'credit'}. A piece:
    kit, name, model, slot, slotName, states, base (the state a single pick uses), wearers, seen (VIce's author saw it on a
    PS5), shop False. An outfit: id, name, who, inv, pieces [{kit, state}], seen."""
    out = {'lucia': [], 'jason': []}
    for p in D.PIECES:
        out[p['body']].append({'kit': p['kit'], 'name': p['name'], 'model': p['model'], 'slot': p['slot'],
                               'slotName': SLOT_NAME.get(p['slot'], 'Piece'), 'states': list(p['states']), 'base': BASE,
                               'wearers': list(p['wearers']), 'seen': p['kit'] in SEEN, 'shop': False, 'inv': 1})
    fits = [{'id': o['id'], 'name': o['name'], 'who': o['who'], 'inv': 1, 'seen': o['id'] in SEEN_OUTFITS,
             'pieces': [{'kit': k, 'state': s} for k, s in o['pieces']]} for o in D.OUTFITS]
    return {'characters': out, 'outfits': fits, 'credit': CREDIT}


# ------------------------------------------------------------------------------------------------- reading a save
def _sections(b):
    try:
        ents, secs, gaps, head, tail = M._load(b)
        return ents, secs, gaps, head, tail, M._sec(ents, SEC_LOOKS), M._sec(ents, SEC_INV)
    except (M.SaveError, ValueError, IndexError, TypeError, AttributeError):
        raise NpcWearError('layout', 'sections')


def _kitid(e):
    try:
        return CL._kitid(e)
    except fl.FeatureError:
        raise NpcWearError('layout', 'cache')


_TYPED = {}


def _typed_slots(nth):
    """{item: slot} six.mics.dev's clothes list suggests for the pieces made for character nth's body."""
    if nth not in _TYPED:
        rig = ('fr1', 'mr1')[nth]
        _TYPED[nth] = {i: v[3] for i, v in NO.known_ids().items() if isinstance(i, int) and i > 0 and v and v[1] == rig and v[3]}
    return _TYPED[nth]


def _state(t, inv_txt, nth):
    """Everything apply needs of character nth, read strictly: {'worn': (span, [(kit, state)]), 'cache': (span, [entry]),
    'spans': [entry spans], 'ptr': (active, preferred), 'closet': neon_outfits._closet(...), 'slots': {item: slot}}."""
    who = WHO[nth]
    try:
        PA._where(t, nth)                               # one entry, the five look records plain, pointers and cache there
        st = CL.worn_state(t, who)
    except (PA.PlayAsError, fl.FeatureError, KeyError, ValueError, TypeError):
        raise NpcWearError('layout', who)
    if not st['kits'] or st['kits'][1] is None or not st['cache']:
        raise NpcWearError('layout', who)
    span, entries = st['cache']
    if len(entries) < CACHE_N:
        raise NpcWearError('layout', who)
    for e in entries:
        _kitid(e)
    spans = [(a, z) for a, z in fl.elements(t, span[0])]
    if [bytes(t[a:z]) for a, z in spans] != entries:
        raise NpcWearError('layout', who)
    ptr = tuple(st['ptr'].get(k, (None, None))[1] for k in (CL.K_ACTIVE, CL.K_LAST))
    try:
        invs = M._invs(inv_txt)
        cl = NO._closet(invs[nth], nth)
    except (M.SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        cl = None
    if cl is None:
        raise NpcWearError('layout', who)
    # the slot of each worn kit: the wardrobe rows (the game's own slot column), else this editor's clothing list, else
    # six.mics.dev's suggestion for the piece's type on this body (12 game-written saves wear Jason's bottoms fffc9516,
    # which only that list places); a kit no list places (a look's face, hair, body) is never taken out
    slots = dict(_typed_slots(nth))
    slots.update(NO._piece_slots(nth))
    for x in cl['rows']:
        slots[x['item']] = x['slot']
    for k, p in PIECES.items():
        slots[int(k, 16)] = int(p['slot'], 16)
    return {'worn': st['kits'], 'cache': st['cache'], 'spans': spans, 'ptr': ptr, 'closet': cl, 'slots': slots}


def read(b):
    """[{'inv', 'who', 'problem' (None | code), 'worn' (both pointers on 9d26590d), 'free' (empty entries 12..21), 'on':
    [{'kit', 'state', 'name', 'record' ('same' | 'other' | 'none'), 'row' ('worn' | 'stored' | 'none')}]}] for Lucia and
    Jason: which of the pieces are in the worn record now and whether their drawing record is there."""
    try:
        _, secs, _, _, _, ia, ii = _sections(b)
    except NpcWearError:
        return []
    recs, out = records(), []
    for nth, who in enumerate(WHO):
        try:
            s = _state(secs[ia], secs[ii], nth)
        except NpcWearError as e:
            out.append({'inv': nth, 'who': who, 'problem': e.code, 'worn': False, 'free': 0, 'on': []})
            continue
        entries = s['cache'][1]
        on = []
        for k, st in s['worn'][1]:
            if k not in PIECES:
                continue
            have = [e for e in entries if _kitid(e) == k]
            rows = [x for x in s['closet']['rows'] if x['item'] == int(k, 16)]
            on.append({'kit': k, 'state': st, 'name': PIECES[k]['name'],
                       'record': 'none' if not have else 'same' if have == [recs[k]] else 'other',
                       'row': 'none' if not rows else 'worn' if any(x['worn'] for x in rows) else 'stored'})
        out.append({'inv': nth, 'who': who, 'problem': None, 'worn': s['ptr'] == (WORN, WORN),
                    'free': sum(1 for i in ZONE if entries[i] == BLANK), 'on': on})
    return out


# ------------------------------------------------------------------------------------------------- the edit
def _wants(wants):
    """[(nth, kit, state, slot)] in the asked order, checked; NpcWearError otherwise."""
    if not isinstance(wants, list) or not wants or len(wants) > 20:
        raise NpcWearError('bad_request')
    out, seen = [], set()
    for w in wants:
        if not isinstance(w, dict) or w.get('inv') not in (0, 1) or type(w.get('inv')) is not int:
            raise NpcWearError('bad_request')
        kit = str(w.get('kit') or '').lower().removeprefix('0x')
        state = str(w.get('state') or BASE).lower().removeprefix('0x')
        if not HEX.fullmatch(kit) or kit not in PIECES:
            raise NpcWearError('unknown_kit', kit[:8])
        p = PIECES[kit]
        if WHO.index(p['body']) != w['inv']:
            raise NpcWearError('wrong_body', kit)
        if not HEX.fullmatch(state) or state not in p['states']:
            raise NpcWearError('bad_state', kit)
        if (w['inv'], p['slot']) in seen:
            raise NpcWearError('slot_twice', kit)
        seen.add((w['inv'], p['slot']))
        out.append((w['inv'], kit, state, p['slot']))
    return out


def _cols(txt, nth):
    """{column key: (start, end) of its values} of character nth's clothing table."""
    s, e = M._list_bounds(txt, nth, NO.K_WARD_LIST)
    return {c: NO._array_span(txt, s, e, c) for c in NO.WARD_COLS}


def _set_tokens(txt, nth, changes):
    """changes: {(column, row): (old token, new token)}; every old token checked, else 'verify_failed'."""
    for col in NO.WARD_COLS:
        mine = {r: v for (c, r), v in changes.items() if c == col}
        if not mine:
            continue
        a, q = _cols(txt, nth)[col]
        vals = NO._tokens(txt, a, q)
        for r, (old, new) in mine.items():
            if r >= len(vals) or vals[r] != old:
                raise NpcWearError('verify_failed', 'row')
            vals[r] = new
        txt = txt[:a] + b','.join(vals) + txt[q:]
    return txt


def _tok(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _plan_one(t, inv_txt, nth, mine, recs):
    """The plan for one character: (appearance edits [(a, z, bytes)], inventory token changes, rows to add, log)."""
    s = _state(t, inv_txt, nth)
    if s['ptr'] != (WORN, WORN):
        raise NpcWearError('not_worn', WHO[nth])
    (wspan, old), (_, entries), slots = s['worn'], s['cache'], s['slots']
    kits, entries, pieces = list(old), list(entries), []
    for _, kit, state, slot in mine:
        sl = int(slot, 16)
        same = [i for i, (k, _) in enumerate(kits) if slots.get(int(k, 16)) == sl]
        if len(same) > 1:
            raise NpcWearError('slot_twice', kit)
        replaced = kits[same[0]] if same else None
        if replaced != (kit, state):
            if same:
                del kits[same[0]]
            kits.append((kit, state))
        # the drawing record
        at = [i for i, e in enumerate(entries) if _kitid(e) == kit]
        if len(at) > 1 or (at and (at[0] < 12 or at[0] == 22)):
            raise NpcWearError('cache_conflict', kit)
        if at:
            how = 'kept' if entries[at[0]] == recs[kit] else 'refreshed'
        else:
            free = [i for i in ZONE if entries[i] == BLANK]
            if not free:
                raise NpcWearError('no_cache_room', kit)
            at = [_AT.get(kit, 19) if _AT.get(kit, 19) in free else free[0]]
            how = 'new'
        entries[at[0]] = recs[kit]
        pieces.append({'kit': kit, 'state': state, 'name': PIECES[kit]['name'], 'slot': slot, 'record': how, 'at': at[0],
                       'replaced': None if replaced is None or replaced[0] == kit else '%s@%s' % replaced})
    if len(kits) > KITS_MAX:
        raise NpcWearError('too_many', WHO[nth])
    edits = []
    if kits != old:
        edits.append((wspan[0], wspan[1], CL._text(kits)))
    cache_old = s['cache'][1]
    for i, (a, z) in enumerate(s['spans']):
        if entries[i] != cache_old[i]:
            edits.append((a, z, entries[i]))
    # the wardrobe rows
    cl, toks, add = s['closet'], {}, []
    for _, kit, state, slot in mine:
        it, sl, st = int(kit, 16), int(slot, 16), int(state, 16)
        rows = [x for x in cl['rows'] if x['item'] == it]
        if len(rows) > 1 or (rows and (rows[0]['slot'] != sl or rows[0]['where'] != 'wardrobe')):
            raise NpcWearError('row_conflict', kit)
        for x in cl['rows']:
            if x['slot'] == sl and x['worn'] and x['item'] != it:
                toks[(NO.K_FLAG, x['row'])] = (b'true', b'false')
        if rows:
            x = rows[0]
            if not x['worn']:
                toks[(NO.K_FLAG, x['row'])] = (b'false', b'true')
            if x['state'] != st:
                toks[(NO.K_WEAR, x['row'])] = (None, _tok(st))     # old token read below
            row = 'linked' if (not x['worn'] or x['state'] != st) else 'kept'
        else:
            add.append((it, sl, st))
            row = 'added'
        next(p for p in pieces if p['kit'] == kit)['row'] = row
    log = {'what': 'npcwear', 'inv': nth, 'who': WHO[nth], 'trial': True, 'pieces': pieces,
           'kits': [[k, v] for k, v in kits], 'entries': entries, 'old': [[k, v] for k, v in old]}
    return edits, toks, add, log


def _old_tokens(txt, nth, toks):
    """Fill in the old token of every (column, row) whose old value is None (read from the text)."""
    out = {}
    for (col, r), (old, new) in toks.items():
        if old is None:
            a, q = _cols(txt, nth)[col]
            old = NO._tokens(txt, a, q)[r]
        if old != new:
            out[(col, r)] = (old, new)
    return out


def _add_rows(txt, nth, add, used):
    """Append clothing rows (item, slot, state), marked worn, exactly as neon_outfits._add_garments writes a row (fresh
    guid, the wardrobe root, quantity 1, Items (row << 4) | 4). Returns (txt, [[guid, item, slot]], root if it was added
    to ParentGuids else None)."""
    if not add:
        return txt, [], None
    cl = NO._closet(M._invs(txt)[nth], nth)
    first, n = cl['n'], len(add)
    had = cl['root'] in cl['parents']
    txt, pidx = M._parent_index(txt, nth, cl['root'])
    guids = [M._fresh(used, 1, 2 ** 63 - 1) for _ in add]
    txt = M._append_rows(txt, nth, NO.K_WARD_LIST, {
        NO.K_GUID: [b'%d' % g for g in guids], NO.K_PARENT: [b'%d' % pidx] * n, NO.K_ITEM: [b'%d' % it for it, _, _ in add],
        NO.K_SLOT: [b'%d' % sl for _, sl, _ in add], NO.K_QTY: [b'1'] * n, NO.K_FLAG: [b'true'] * n,
        NO.K_WEAR: [b'%d' % st for _, _, st in add]})
    txt = M._append(txt, nth, M.K_ITEMS, b','.join(b'%d' % (((first + k) << 4) | NO.LIST_CLOTHING) for k in range(n)))
    return txt, [[g, it, sl] for g, (it, sl, _) in zip(guids, add)], None if had else cl['root']


def _col(inv, key):
    v = inv[NO.K_WARD_LIST][key] if key in NO.WARD_COLS else inv[key]
    return v['$data'] if isinstance(v, dict) else v


def apply(b, wants, items_max=ITEMS_MAX):
    """b, wants [{'inv', 'kit', 'state'}] -> (new bytes, log [one entry per character changed, with 'back']). Nothing to
    change: (b, []). NpcWearError with a code of the module text otherwise; nothing is written then."""
    want = _wants(wants)
    recs = records()
    if any(k not in recs for _, k, _, _ in want):
        raise NpcWearError('layout', 'data')               # a piece without its record is never written
    ents, secs, gaps, head, tail, ia, ii = _sections(b)
    t, inv_txt = secs[ia], secs[ii]
    try:
        used = M._used_guids(M._invs(inv_txt))
    except (KeyError, TypeError, ValueError, AttributeError):
        raise NpcWearError('layout', 'inventory')
    plans = []
    for nth in (0, 1):
        mine = [w for w in want if w[0] == nth]
        if mine:
            plans.append([nth, *_plan_one(t, inv_txt, nth, mine, recs)])
    t2, inv2 = M._splice(t, [e for p in plans for e in p[1]]), inv_txt     # the spans of both characters, the last first
    for p in plans:
        nth, edits, toks, add, log = p
        try:
            toks = p[2] = _old_tokens(inv2, nth, toks)
            cl = NO._closet(M._invs(inv2)[nth], nth)
            if add and items_max is not None and cl['items'] + len(add) > items_max:
                raise NpcWearError('items_limit', WHO[nth])
            inv2 = _set_tokens(inv2, nth, toks)
            inv2, added, parent = _add_rows(inv2, nth, add, used)
        except (M.SaveError, KeyError, IndexError, TypeError, ValueError) as e:
            if isinstance(e, NpcWearError):
                raise
            raise NpcWearError('layout', 'inventory')
        old = [bytes(x) for x in CL.worn_state(t, WHO[nth])['cache'][1]]
        log['back'] = {'inv': nth, 'kits': log.pop('old'), 'nowKits': log['kits'],
                       'cache': [[i, old[i].decode('latin-1'), e.decode('latin-1')] for i, e in enumerate(log['entries']) if e != old[i]],
                       'rows': [[c, r, o.decode(), n.decode()] for (c, r), (o, n) in sorted(toks.items())],
                       'added': [[g, it, sl, st] for (g, it, sl), (_, _, st) in zip(added, add)], 'parent': parent, 'first': cl['n']}
    if t2 == t and inv2 == inv_txt:
        return b, []
    secs2 = list(secs)
    secs2[ia], secs2[ii] = t2, inv2
    out = M._rebuild(head, [list(e) for e in ents], secs2, gaps, tail)
    _verify(b, out, plans, ia, ii)
    done = []
    for nth, edits, toks, add, log in plans:
        entries = log.pop('entries')
        if edits or toks or add:
            log['records'] = sum(1 for p in log['pieces'] if p['record'] != 'kept')
            done.append(log)
    return out, done


def _verify(b, out, plans, ia, ii):
    """The result read back: every other section byte for byte; PlayerAppearance parsed is the old one with the planned
    worn kits and cache entries, and those entries are the exact text; the inventory parsed is the old one with the planned
    tokens and rows; read() finds each piece worn, with its record and its row marked worn."""
    e1, s1, *_ = M._load(b)
    try:
        e2, s2, *_ = M._load(out)
    except M.SaveError:
        raise NpcWearError('verify_failed', 'load')
    if [e[0] for e in e1] != [e[0] for e in e2] or any(s1[k] != s2[k] for k in range(len(s1)) if k not in (ia, ii)):
        raise NpcWearError('verify_failed', 'sections')
    try:
        exp_a, got_a = json.loads(s1[ia]), json.loads(s2[ia])
        exp_i, got_i = json.loads(s1[ii]), json.loads(s2[ii])
        ents_a = exp_a[PA.CODE]['$0x%08x' % SEC_LOOKS][PA.K_ENTS]
        invs = _inv_list(exp_i)
        for nth, edits, toks, add, log in plans:
            ent = next(e for e in ents_a if PA._hash(e['$key']) == PA.PEDS[nth])
            rec = next(r for r in ent[PA.K_RECS] if PA._hash(r['$key']) == int(WORN, 16))
            rec[PA.K_KITS] = json.loads(CL._text([tuple(x) for x in log['kits']]))
            ent[PA.K_HEAD] = [json.loads(x) for x in log['entries']]
            st = CL.worn_state(s2[ia], WHO[nth])
            if st['cache'][1] != log['entries'] or [tuple(x) for x in log['kits']] != st['kits'][1]:
                raise NpcWearError('verify_failed', 'appearance')
            inv, back = invs[nth], log['back']
            for (col, r), (_, new) in toks.items():
                _col(inv, col)[r] = json.loads(new)
            if back['parent'] is not None:
                _col(inv, M.K_PARENTS).append(back['parent'])
            pidx = _col(inv, M.K_PARENTS).index(NO._closet(M._invs(s1[ii])[nth], nth)['root']) if back['added'] else None
            for k, (g, it, sl, st) in enumerate(back['added']):
                for col, v in zip(NO.WARD_COLS, (g, pidx, it, sl, 1, True, st)):
                    _col(inv, col).append(v)
                _col(inv, M.K_ITEMS).append(((back['first'] + k) << 4) | NO.LIST_CLOTHING)
    except (KeyError, IndexError, TypeError, ValueError, StopIteration, fl.FeatureError):
        raise NpcWearError('verify_failed', 'read')
    if got_a != exp_a or got_i != exp_i:
        raise NpcWearError('verify_failed', 'parsed')
    seen = {r['inv']: r for r in read(out)}
    for nth, edits, toks, add, log in plans:
        on = {x['kit']: x for x in seen.get(nth, {}).get('on', [])}
        for p in log['pieces']:
            x = on.get(p['kit'])
            if not x or x['state'] != p['state'] or x['record'] != 'same' or x['row'] != 'worn':
                raise NpcWearError('verify_failed', p['kit'])


def _inv_list(doc):
    """The parsed inventories, in the order money._invs gives them."""
    return doc[M.CODE]['$0x%08x' % SEC_INV]['$0x789bdd41']


def undo(b, backs):
    """The way back: backs, the 'back' of apply's log entries -> the save as it was before. Refused ('stale', nothing
    changed) unless the save still holds exactly what apply wrote there: the worn kits, the cache entries, the row tokens
    and the rows added."""
    if not isinstance(backs, list) or not backs:
        raise NpcWearError('bad_request')
    ents, secs, gaps, head, tail, ia, ii = _sections(b)
    t, inv = secs[ia], secs[ii]
    try:
        for bk in sorted(backs, key=lambda x: -x['inv']):
            nth = bk['inv']
            s = _state(t, inv, nth)
            (wspan, kits), (_, entries) = s['worn'], s['cache']
            if [list(k) for k in kits] != [list(k) for k in bk['nowKits']]:
                raise NpcWearError('stale', 'worn')
            edits = [(wspan[0], wspan[1], CL._text([tuple(k) for k in bk['kits']]))]
            for i, old, new in bk['cache']:
                if entries[i] != new.encode('latin-1'):
                    raise NpcWearError('stale', 'cache')
                edits.append((s['spans'][i][0], s['spans'][i][1], old.encode('latin-1')))
            t = M._splice(t, edits)
            toks = {(c, r): (n.encode(), o.encode()) for c, r, o, n in bk['rows']}
            rows = {x['guid']: x for x in s['closet']['rows']}
            for g, it, sl, st in bk['added']:
                x = rows.get(g)
                if not x or (x['item'], x['slot'], x['worn'], x['state']) != (it, sl, True, st):
                    raise NpcWearError('stale', 'row')
                toks[(NO.K_FLAG, x['row'])] = (b'true', b'false')
                toks[(NO.K_WEAR, x['row'])] = (b'%d' % st, b'0')
            try:
                inv = _set_tokens(inv, nth, toks)
            except NpcWearError:
                raise NpcWearError('stale', 'tokens')
            inv, _ = NO._remove_garments(inv, nth, [[g, it, sl] for g, it, sl, _ in bk['added']], bk['parent'])
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise NpcWearError('bad_request') from e
    except M.SaveError as e:
        if isinstance(e, NpcWearError):
            raise
        raise NpcWearError('stale', str(e))
    secs2 = list(secs)
    secs2[ia], secs2[ii] = t, inv
    out = M._rebuild(head, [list(e) for e in ents], secs2, gaps, tail)
    e2, s2, *_ = M._load(out)
    if any(s2[k] != secs[k] for k in range(len(secs)) if k not in (ia, ii)):
        raise NpcWearError('verify_failed', 'sections')
    return out
