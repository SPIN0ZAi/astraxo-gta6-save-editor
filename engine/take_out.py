# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""Take clothes out of the wardrobe (Trial, 1.2.7; a user on Discord, 2026-12-15: "Option to get rid of some items in
wardrobe").

The writer is Save Garage's, unchanged: sgx/items.remove_garments takes the wardrobe rows of the picked pieces out of the
character's inventory, renumbers its Items list, keeps every other value as the game wrote it and reads the result back
value by value. One of its users took all of Lucia's clothing out that way and the save loaded on a PS5 (Save Garage issue
337). Which pieces may go is its rule too (sgx/removeclothes.py), made stricter here. Every piece a character owns is one of:

  ok      it can go
  worn    the character has it on: its row is marked worn, or the outfit the character has on holds it (77 of the 1,257
          characters in the saves on this PC wear a piece whose row is not marked)
  outfit  an outfit of the character holds it: the ones the game lists, and the game's own hidden places as well
          (Save Garage looks at the listed ones only), so no outfit loses a piece; or the own look holds it that waits on
          this PC (own_looks.py) while the character has another one's look on: it needs its clothes when it comes back
  story   the story gives it and never gives it again: a later mission may wait for it. The Mud Club stall's merch is not
          held back: out of the wardrobe it is back on the stall's shelf, which is what Thrillbillies needs
  other   body armour, a piece of the other character, or a row the game does not write this way

Nothing but the rows goes: the shops' unlock lists stay as they are, so the game can sell the piece again. The default body
rows every wardrobe has (no list knows them) are never shown and never taken.

  status(b)             {nth: {'ok': {item}, 'stay': {item: why}} or {'problem': code}}; read only
  marks(b, nth, items)  puts 'out' = 'ok' or why it stays on every owned piece of the page's list (neon_outfits.wardrobe_list)
                        and gives the owned pieces that list does not know (another tool put them in) as rows of their own
  apply(b, want)        want {'lucia' | 'jason': [8 hex, ...]} -> (new bytes, what happened); all or nothing
  keep                  (all three) {nth: pieces of the own look that is not in the save}, look_pieces() of the kept copy

A picked piece that has to stay (the same Prepare wears it, or puts it into an outfit) is left in and named; the others go.
TakeOutError, nothing written: bad_request, layout, stays (none of them can go), gone (none of them is there any more),
verify_failed."""
import re

import money as M
import neon_outfits as no
import save_doctor as sd

WHO = ('lucia', 'jason')
NAME = ('Lucia', 'Jason')
WHY = ('worn', 'outfit', 'story', 'other')
M32 = 0xffffffff
MORE = 1000000                     # 'i' of the rows no list here has: far above every pick number of the page
_CODE = re.compile(r'garment_s01_([a-z0-9]+)_((?:mr1|fr1)_(\d{3})_(\d{3}))$')
_HEX = re.compile(r'[0-9a-f]{8}')
_DATA = re.compile(r'"\$data":"0x([0-9a-f]{8})"')


class TakeOutError(Exception):
    """str(e) is the code; detail: {character number: {item: why it stays}} of 'stays'; gone: {character number: [item]}, picked
    and not in the wardrobe any more."""

    def __init__(self, code, detail=None, gone=None):
        super().__init__(code)
        self.detail, self.gone = detail or {}, gone or {}


def _sg():
    from sgx import featurelib, guns, items, removeclothes
    return featurelib, guns, items, removeclothes


def _bad():
    """What a reader raises for a file or a section laid out another way: this editor's error, Save Garage's, Python's own."""
    from sgx import money as sgmoney
    return M.SaveError, sgmoney.SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError


def look_pieces(look):
    """The pieces in a copy of the character's own look (characters.own): what it puts on again when it comes back."""
    return {int(h, 16) for text in ((look or {}).get('records') or {}).values() for h in _DATA.findall(text)}


def _status(ents, secs, keep=None):
    _, guns, items, rc = _sg()
    bad = {0: {'problem': 'layout'}, 1: {'problem': 'layout'}}
    try:
        invs = guns._inventories(secs[M._sec(ents, M.SEC_INV)])[1]
        looks = no._outfit_entries(secs[M._sec(ents, no.SEC_LOOKS)])
    except _bad():
        return bad
    out = {}
    for nth in (0, 1):
        e = looks.get(nth)
        try:
            if not e or not e['slots']:
                raise ValueError('outfits')             # it cannot be told which pieces an outfit needs: nothing is offered
            slots = {s['key']: {it & M32 for it, _ in s['kits']} for s in e['slots']}
            on = slots.get(e['active'], set())
            held = set().union(*slots.values())
            ok, _, kept = rc._plan(invs[nth], WHO[nth], held)
            t = invs[nth][items.K_WARDROBE]
            marked = {i & M32 for i, f in zip(items._column(t[items.I]), items._column(t[items.F])) if f is not False}
        except _bad():
            out[nth] = {'problem': 'layout'}
            continue
        wait = frozenset(ok) & frozenset((keep or {}).get(nth, ()))
        out[nth] = {'ok': frozenset(ok) - wait, 'stay': {it: 'worn' if it in on or it in marked else 'outfit' if it in held or it in wait
                                                         else 'story' if rc.story_kept(it) else 'other' for it in [*kept, *wait]}}
    return out


def status(b, keep=None):
    """{character number: {'ok': items that can go, 'stay': {item: why not}}}, or {'problem': 'layout'}. Read only."""
    try:
        ents, secs, *_ = M._load(b)
    except _bad():
        return {0: {'problem': 'layout'}, 1: {'problem': 'layout'}}
    return _status(ents, secs, keep)


# ---- the page's list -------------------------------------------------------------------------------------------------
_TYPES = {}


def _types():
    """{garment type of an internal name: the name our list has for it}: 'shoessneakers' -> 'Sneakers'."""
    if not _TYPES:
        for g in no.catalog()['garments']:
            m = re.match(r'([a-z0-9]+)_(?:mr1|fr1)_\d{3}_\d{3}', g.get('code') or '')
            if m and g.get('name'):
                _TYPES.setdefault(m.group(1), g['name'])
    return _TYPES


def _more(item, k):
    """The page's row of an owned piece our own list lacks, from Save Garage's catalogue."""
    items = _sg()[2]
    e, h = items.ITEMS[item], '%08x' % item
    m = _CODE.match(e.get('n') or '')
    slot = int(e['s'], 16)
    cat = M.WARD_SLOT_CAT.get(slot, 'Other')
    code = '%s_%s' % (m.group(1), m.group(2)) if m else ''
    return dict({'i': MORE + k, 'cat': cat, 'label': '%s %s' % (M.WARD_LABEL[cat], h.upper()), 'owned': True, 'game': no.piece_name(item),
                 'name': _types().get(m.group(1)) if m else None, 'group': no.catalog()['groups'].get(slot, 'Other'),
                 'style': int(m.group(3)) if m else None, 'colour': int(m.group(4)) if m else None, 'cut': None, 'code': code,
                 'item': h, 'trial': False, 'pic': no.piece_pic(item, {'code': code}), 'slot': e['s'], 'worn': False, 'story': False,
                 'watch': False, 'dropped': False, 'more': True}, **no.family_fields(item))


def marks(b, nth, items, keep=None):
    """Put 'out' on each owned piece of `items` (the rows of neon_outfits.wardrobe_list of this save) -> the rows of the owned
    pieces that list lacks. A wardrobe laid out in another way: nothing is marked and the answer is None, so the page offers
    nothing."""
    st = status(b, keep).get(nth) or {}
    if 'ok' not in st:
        return None
    why = {**st['stay'], **dict.fromkeys(st['ok'], 'ok')}
    known = set()
    for x in items:
        it = int(x.get('item') or '0', 16)
        known.add(it)
        if x.get('owned'):
            x['out'] = why.get(it, 'other')
    more = [_more(it, k) for k, it in enumerate(sorted(set(why) - known))]
    for x in more:
        x['out'] = why[int(x['item'], 16)]
        x['worn'] = x['out'] == 'worn'
    return more


# ---- the edit --------------------------------------------------------------------------------------------------------
def _want(want):
    """{character number: set of items} of the Prepare's 'takeout', or TakeOutError('bad_request')."""
    if not isinstance(want, dict) or set(want) - set(WHO):
        raise TakeOutError('bad_request')
    out = {}
    for who, hs in want.items():
        if not isinstance(hs, list) or not all(isinstance(h, str) and _HEX.fullmatch(h) for h in hs):
            raise TakeOutError('bad_request')
        if hs:
            out[WHO.index(who)] = {int(h, 16) for h in hs}
    return out


def _rows(txt):
    """What each character's wardrobe table says, without the row numbers a removal shifts."""
    out = {}
    for nth, inv in enumerate(M._invs(txt)[:2]):
        cl = no._closet(inv, nth)
        if cl is None:
            raise TakeOutError('layout')
        out[nth] = [(x['guid'], cl['parents'][x['parent']], x['item'], x['slot'], x['qty'], x['worn'], x['state'], x['where']) for x in cl['rows']]
    return out


def apply(b, want, keep=None):
    """Take the picked pieces out -> (new bytes, {'out': {nth: [item]}, 'stay': {nth: {item: why}}, 'gone': {nth: [item]}});
    'gone' = picked, but the character does not have it any more. The same bytes when nothing was picked."""
    picks = _want(want)
    if not picks:
        return b, {'out': {}, 'stay': {}, 'gone': {}}
    try:
        return _apply(b, picks, keep)
    except _bad() as e:                                 # TakeOutError is none of them: it passes
        raise TakeOutError('verify_failed' if str(e) == 'verify_failed' else 'layout')


def _apply(b, picks, keep):
    items = _sg()[2]
    ents, secs, gaps, head, tail = M._load(b)
    i_inv = M._sec(ents, M.SEC_INV)
    before, st = secs[i_inv], _status(ents, secs, keep)
    res = {'out': {}, 'stay': {}, 'gone': {}}
    if any('ok' not in st[nth] for nth in picks):
        raise TakeOutError('layout')
    rows = _rows(before)
    for nth, hs in sorted(picks.items()):
        has = {r[2] for r in rows[nth]}
        stay = {h: st[nth]['stay'].get(h, 'other') for h in hs & has - st[nth]['ok']}
        for k, v in (('out', sorted(hs & st[nth]['ok'])), ('stay', stay), ('gone', sorted(hs - has))):
            if v:
                res[k][nth] = v
    # a second look through Save Garage's own reader of the outfit a character has on: what it sees there stays too
    worn = M.worn_kits(ents, secs)
    for nth in list(res['out']):
        late = [h for h in res['out'][nth] if h in worn.get(nth, ())]
        if late:
            res['stay'].setdefault(nth, {}).update(dict.fromkeys(late, 'worn'))
            res['out'][nth] = [h for h in res['out'][nth] if h not in late]
            if not res['out'][nth]:
                del res['out'][nth]
    if not res['out']:
        raise TakeOutError('stays' if res['stay'] else 'gone', res['stay'], res['gone'])
    new, removed = items.remove_garments(before, {WHO[n]: set(hs) for n, hs in res['out'].items()})
    if {WHO.index(w): sorted(set(hs)) for w, hs in removed.items()} != res['out']:
        raise TakeOutError('verify_failed')
    # the file is put together by this editor's own writer: it ends as the game ends a save (2 to 17 zero bytes), where
    # Save Garage's keeps the old length and fills it up with zeros
    old = list(secs)
    secs[i_inv] = new
    out = M._rebuild(head, ents, secs, gaps, tail)
    _, secs2, *_ = M._load(out)
    if [x for i, x in enumerate(secs2) if i != i_inv] != [x for i, x in enumerate(old) if i != i_inv] \
            or _rows(secs2[i_inv]) != {n: [r for r in rr if r[2] not in res['out'].get(n, ())] for n, rr in rows.items()}:
        raise TakeOutError('verify_failed')             # every other piece and section is as it was, the picked pieces are gone
    return out, res


# the words for the list of changes and the log, English as every log line
WHY_SAY = {'worn': 'worn now', 'outfit': 'in an outfit', 'story': 'the story needs it', 'other': 'cannot be taken out safely'}


def name_of(item):
    """A piece in words: the name the page shows, else its kind and number, else its code."""
    m = _CODE.match((_sg()[2].ITEMS.get(item) or {}).get('n') or '')
    kind = _types().get(m.group(1)) if m else None
    return no.piece_name(item) or ('%s (style %d, colour %d)' % (kind, int(m.group(3)), int(m.group(4))) if kind else 'code %08X' % item)
