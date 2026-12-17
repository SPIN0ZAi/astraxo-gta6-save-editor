"""The barber's colour rows (Characters, Trial, 2026-12-16): the one row of the hair colour and, for Jason, the one of the beard
colour in the main list of the character's inventory. characters.py gives a look its own colours with it, and takes them back.

WHY
  The game keeps the colour twice: as a kit in the look records and as a row in the inventory, and the row wins. Save Garage's
  players told it (github.com/NotHGM/save-garage, issues 400, 488 and 498: Vicki with Lucia's earlier hair colour; Cal with
  Jason's). On the 643 saves of the development machine, with the own look on (read on 2026-12-16):
    hair    Jason: the row's item is the colour kit of the base record in all 619 saves with the row. Lucia: in 587 of 600, where
            her story colour b9691420 (or no colour kit) goes with the row afa8b4c2; in 10 the row has the colour of her fourth
            look record (a714bf1a) and the base record another one, in 3 the base record has the story colour and the row
            another one.
    beard   the row 0f893530 goes with no beard colour in the base record (Jason's own one), and any other item with the four
            shades of that very colour there: all 635 saves with the row.
  So a look that brings a colour changes the row too, and the way back puts it back (beside: what the records say; a kept copy
  has the rows themselves).

WHAT IT WRITES
  Two numbers of the row that is there: the item, and the row's own number (GUID), a new one as the barber's writer of Save
  Garage gives it (barber._write_rows). No row is added and none is removed: a save without one, with two, or with rows under
  it keeps what it has. put() reads its own text again: nothing else in the inventories differs.
"""
import copy
import re

import money
from sgx import featurelib as fl, guns, items
from sgx161 import barber as BB

WHO = ('lucia', 'jason')
KINDS = {'lucia': ('colour',), 'jason': ('colour', 'beardColour')}
START = {'lucia': {'colour': 'afa8b4c2'}, 'jason': {'colour': 'ca00e972', 'beardColour': '0f893530'}}     # the game's own start
STORY_COLOUR = '%08x' % BB.STORY_COLOUR                      # Lucia's hair at the start, in the records; the row has START's
_TOKEN = re.compile(r'-?\d{1,20}')
_BAD = (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError)


def _read(t, who, kinds):
    """(the parsed top, inventories, {kind: (place in the main list, item, GUID, as the save's own text)})"""
    top, invs = guns._inventories(t)
    st = BB._state(invs, who)
    cols = {k: items._array_tokens(t, vs) for k, vs, _ in BB._inv_spans(t, who)[1] if k in (items.I, items.G)}
    out = {}
    for kind in kinds:
        got = BB._rows(st, BB.SLOT[kind])
        if len(got) == 1 and not st.kids.get(got[0]['guid']):
            pos = got[0]['pos']
            item, guid = cols[items.I][pos].decode(), cols[items.G][pos].decode()
            if _TOKEN.fullmatch(item) and _TOKEN.fullmatch(guid) and int(guid) == got[0]['guid'] and int(item) & fl.M32 == got[0]['item'] & fl.M32:
                out[kind] = (pos, item, guid)
    return top, invs, out


def rows(t, who):
    """{kind: {'item' (8 hex digits), 'guid' (as text)}} of the character's colour rows; a kind without one row is not there, and
    an inventory laid out another way has none."""
    try:
        return {k: {'item': '%08x' % (int(i) & fl.M32), 'guid': g} for k, (_, i, g) in _read(t, who, KINDS[who])[2].items()}
    except _BAD:
        return {}


def ok(x, who):
    """What was kept of the rows is whole (it comes from a file): {kind: {'item', 'guid'}}, with a colour the barber has."""
    known = {'colour': {int(o['id'], 16) for w in WHO for o in BB.OFFER[w]['colour']} | {int(v['colour'], 16) for v in START.values()},
             'beardColour': set(BB.BC_ITEMS) | {int(o['id'], 16) for o in BB.OFFER['jason']['beardColour']}}
    return isinstance(x, dict) and bool(x) and all(
        k in KINDS[who] and isinstance(v, dict) and set(v) == {'item', 'guid'} and all(isinstance(y, str) for y in v.values())
        and re.fullmatch(r'[0-9a-f]{8}', v['item']) and int(v['item'], 16) in known[k] and _TOKEN.fullmatch(v['guid'])
        and -1 << 63 <= int(v['guid']) < 1 << 63 for k, v in x.items())


def beside(who, kits):
    """{kind: item}: what the rows say beside these kits of a base record with the own look (module text, WHY)."""
    out = {}
    of = {}
    for k, _ in kits:
        of.setdefault(BB._kind(who, int(k, 16)), []).append(k)
    if of.get('colour'):
        out['colour'] = START[who]['colour'] if of['colour'][0] == STORY_COLOUR else of['colour'][0]
    elif STORY_COLOUR in {k for k, _ in kits}:
        out['colour'] = START[who]['colour']
    if 'beardColour' in KINDS[who]:
        shade = next((BB.BC_SUBS[int(k, 16)] for k in of.get('shade', ())), None)
        out['beardColour'] = '%08x' % shade if shade is not None else (of.get('beardColour') or [START[who]['beardColour']])[0]
    return out


def put(t, who, want):
    """The inventory's text with the rows of want, {kind: {'item', 'guid' (None: a new one)}}, changed in place. A kind without
    one row of its own stays as it is; so does a row that holds the item already (with the GUID asked for, if one is). A GUID
    that another row has by now is not used twice: that row gets a new one. The hairstyle's row ('style') can be named too."""
    try:
        top, invs, now = _read(t, who, tuple(want))
        todo = {k: w for k, w in want.items() if k in now and (int(now[k][1]) & fl.M32 != int(w['item'], 16) or w['guid'] not in (None, now[k][2]))}
        if not todo:
            return t
        high, used, low = items._console(invs)
    except _BAD:
        return t
    new = {}
    for kind, w in todo.items():
        pos, item, guid = now[kind]
        g = int(w['guid']) if w['guid'] is not None else None
        if g is None or g & items.U64 in used and g != int(guid):
            while True:
                low += 1
                if low > fl.M32:
                    raise fl.FeatureError('guid_overflow')
                if (high << 32 | low) not in used:
                    break
            g = items._signed(high << 32 | low)
        used.add(g & items.U64)
        new[pos] = (b'%d' % int(w['item'], 16), b'%d' % g)
    t2 = t
    for key, vs, _ in reversed(BB._inv_spans(t, who)[1]):
        if key in (items.I, items.G):
            toks = items._array_tokens(t, vs)
            for pos, (item, guid) in new.items():
                toks[pos] = item if key == items.I else guid
            t2 = items._rewrite_array(t2, vs, toks)
    top2, invs2 = guns._inventories(t2)
    exp = copy.deepcopy(invs)
    for pos, (item, guid) in new.items():
        main = exp[guns.NTH[who]][guns.LISTS[0]]
        items._column(main[items.I])[pos], items._column(main[items.G])[pos] = int(item), int(guid)
    if exp != invs2 or {k: v for k, v in top.items() if k != guns.K_INVS} != {k: v for k, v in top2.items() if k != guns.K_INVS}:
        raise fl.FeatureError('verify_failed')
    return t2
