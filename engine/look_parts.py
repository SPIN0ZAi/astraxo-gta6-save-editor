"""Parts from other characters (Trial, editor 1.2.7; a player in the owner's Discord: "Raul's hair, Billy's tattoos, older
Jason's beard, makeup"; the owner wants it): ONE part of another character's look of the game on Lucia or Jason, while the
face and the body stay the player's own. Hair, Jason's beards and brows, Lucia's lashes, a character's tattoos and skin
marks (Jason), Lucia's tattoos and skin details. Women's parts on Lucia, men's on Jason.

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
  The way one kit is written is his "Custom hash" (charlookshash.py, Save Garage 1.62.0, GPL-3.0): a part goes into every
  look record that holds a head, into the outfit the character wears (9d26590d) with its render-cache entry, and both
  outfit pointers go on that outfit, exactly as a look's drawn piece (engine/sgx161/charlooks.py, his, unchanged: this
  module calls it). The rules of _put below are his _put, ported; the rest (the offer, reading, the way back, the copy on
  this PC) is ours.

WHAT IS OFFERED (offer())
  Every look of our Characters page (characters._TABLE: the names it leaves out, characters._NOT, stay out here too), and
  of each only the pieces made for the player's body (a look on fr1 for Lucia, mr1 for Jason) that have the game's
  drawing data (CL.ALL_CACHE, a render-cache entry built from the game's data): without it the game draws the own hair
  (players, Save Garage #427 and #442). Left out: what the barbers, the Hair editor or the Tattoo editor already sell,
  and the player's own kits. A piece several characters wear is one entry, named after all of them ("Raul's hair and 3
  others"), the best known look first.
    hair      the hairstyle (is_style_kit). With the hair's own colour (the first wearer's hair colours, written as his
              look's Hair part writes them: CL.reskin of the hair group) or with the player's colour (the style alone).
    beard     Jason: a man's 'brows' kit that is facial hair. His 'brows' kits are beards and stubble too (charlooks
              GROOMING). Sure ones: the barber's beard kinds (barber._kind 'beard'). Told from the game's data (guess):
              of 619 men's looks with two 'brows' kits, one is always an eyebrow kit that also comes beside a barber beard,
              so the other one is facial hair (69 kits; none of them is ever the eyebrow of another look). 6 kits nothing
              tells apart are left out. eac6dd23, one of those 69, is a beard the game itself kept in real saves.
    brows     Jason: the eyebrow kits of that rule (25). Lucia's brows of other characters have no drawing data: none.
    lashes    Lucia: other characters' lashes with drawing data.
    tattoos   one entry = one character's whole set (Billy's 3 skin decals). Jason: his 'decal' kits (the game's data
              does not tell a tattoo from a scar or a skin mark: the page says "tattoos and skin marks"); Lucia: her
              'tattoo' kits (body decals).
    skin      Lucia: a character's face decals as one set. Save Garage calls them make-up decals, but nothing in the data
              tells make-up from scars or freckles, so the page says "skin details" and promises nothing.
  Skin overlays are NOT offered: they are the skin itself (Save Garage's npcskin research names them the suspects of the
  "burnt skin" reports), and Lucia's own eleven stay under them.

WHAT IS KNOWN (each entry's 'seen'; the page shows "not tried in the game yet" for every other)
  * Pieces seen as part of a WHOLE look (characters.SEEN of the look: the owner's PS5, working saves, players): 'look'.
    Alone they are not tried.
  * Bones's skin decals on Jason: a player saw the chest and arm ones on a PS5, the ones on top of his head did not show
    (Save Garage issue 312): 'part'.
  * Beards a9fd96f8 and 7c1cedde (our "more beards", pull request 17 on our repo, the owner's friend on his PS5): written
    into the look records only, a9fd96f8 was deleted from every look at load, 7c1cedde stayed and was not shown. Here a
    beard is written the full way (worn record, render-cache entry, pointers): whether that shows is NOT known.
  * How the game itself holds beards (385 different real saves of this PC, 2026-12-16): the barber's beards 6ce0ddaa,
    54c2f03c, 7b5b5658, eac6dd23, 6527af78, ca49803a, d4d4a60c, a2793f3a, bd527351, 29cc4614, 9ce0fb76 are only in the
    look records 3db5f65a, 2750d0b2, 13cbed55, a714bf1a, state base, never in the worn record, never with a cache entry.
    That is the way the game keeps the player's OWN barber beard. Another character's kit written that way did not show
    (above); the working Jason look saves wear the look's brows in the worn record with an entry. So the full way here.
  * Older Jason (cs_jason_old, Save Garage's jason_old) has NO beard of his own in the game's data: his only 'brows' kit
    is Jason's own eyebrow kit 025f155a. His hair f0ad9952 is offered.

READING (read(b))
  Which parts each character wears now: an entry is on when all its kits are in the base look record (else the first
  record with a head), or, for a part the look records lost, in the worn record. While a whole look of another character
  is on (characters.read 'now'), a piece of that look belongs to the look ('look': True): "Take off" is not offered for it.

WRITING (apply(b, choice, kept))
  choice = {'lucia'|'jason': {'on': [{'id', 'colour': 'its'|'own' (hair only)}], 'off': [id]}}. At most one hair, one
  beard, one brows, one lashes, any number of tattoo and skin sets per character. In the character's entry of
  PlayerAppearance (9653b39d) and the barber's hairstyle row of the inventory, nothing else:
    1. before a part that is drawn (all of them): where neither outfit pointer names 9d26590d, the outfit the Preferred
       pointer names (not empty, no face in it) is copied into 9d26590d first, so the clothes stay (characters._wear,
       the same rule);
    2. each part as Save Garage's custom hash (_put): in every look record with a head it takes the place of the kits it
       replaces (hair: every hairstyle; beard: every beard; brows: the eyebrows; lashes: the lashes), or goes after the
       last kit of its group (a tattoo or skin set: beside those kits; a record without a kit of the group gets none);
       in the worn record in the same place, else at the end;
    3. the render cache from the worn record as for a look (CL._cache_extras); a part whose entry the save's cache cannot
       take is refused (no_cache): written without it, the game draws the own hair;
    4. both outfit pointers on 9d26590d;
    5. hair: the barber's hairstyle row comes out (barber.cut_style): while it is there the game draws that style over
       another hair (Save Garage 1.60.0, hairfix), as every look with hair does.
  Read back: the section parses to the old one with exactly the planned kit lists, cache and pointers; every other
  section is byte for byte the same (the inventory only loses the row); the same choice again changes nothing.

THE WAY BACK ("Take off")
  Before a part goes in, a copy of what it changes is kept on this PC (keep(): DATA/look_parts/<account>-<who>.json):
  the look records, the worn record, the cache and the pointers before and after, and the hairstyle row it took out.
  "Take off" with that copy:
    * when the save still holds exactly what the part wrote, the copy goes back: byte for byte;
    * else (the game saved the file again, or other parts came and went): the part's kits come out of every record and
      the kits it replaced go back at its place, the cache is rebuilt from the worn record, the pointers go back when no
      part with an entry is left, and the hairstyle row goes back where barber.put_style can put it.
  Without a copy (another PC): the part comes out, and the look the game gives the character fills its place (hair:
  her story ponytail or his buzz cut; brows and lashes: the own ones; a beard, tattoos, skin details: nothing).

TOGETHER WITH OTHER PICKS IN ONE UPLOAD (app.py's /api/patch 'parts')
  After the Characters looks and body sliders, the tattoos and the Hair editor's picks, before the trophies. Refused:
  a part of a character whose whole look changes in the same upload (parts_look_change), a hair part with the Hair
  editor's hairstyle or colour of the same character, a beard part with its beard or beard colour, brows or lashes with
  its brows or lashes (parts_barber).

REFUSED (PartsError, nothing written): bad_request, not_offered, layout (the entry, the records or the worn record are
not laid out as the game writes them), no_look (no record with a head), no_cache, not_on (Take off of a part the save
does not wear), verify_failed.
"""
import hashlib
import json
import os
import re
import time
from pathlib import Path

import characters as CH
import money
from sgx import charlooksdata as CD, featurelib as fl, guns, hairdata, storyhair as SH
from sgx161 import barber as BB, charlooks as CL

WHO = CL.WHO                                               # ('lucia', 'jason'); inv 0 = Lucia, 1 = Jason
KINDS = {'lucia': ('hair', 'lashes', 'tattoos', 'skin'), 'jason': ('hair', 'beard', 'brows', 'tattoos')}
ONE = ('hair', 'beard', 'brows', 'lashes')                 # one of each per character; tattoo and skin sets: any number
SETS = ('tattoos', 'skin')
FIT = {'lucia': 'fr1', 'jason': 'mr1'}
W = '%08x' % CL.WORN
PTR = {CL.K_ACTIVE: W, CL.K_LAST: W}
CREDIT = 'Credit: NotHGM.'


class PartsError(Exception):
    def __init__(self, code, detail=None):
        super().__init__(code)
        self.code, self.detail = code, detail


# ---------------------------------------------------------------- what is known (module text)
# Bones's skin decals on Jason (Save Garage issue 312, a player on a PS5): the chest and arm ones showed, the head ones not.
SEEN_PART = {frozenset({'cd07ec63', 'e7a05f8b', 'f53f0f66', '7981f253', '2d3ce30b'}): 'bones312'}
# Our "more beards" written into the look records only (pull request 17, the owner's friend on his PS5).
SEEN_KIT = {'a9fd96f8': 'deleted17', '7c1cedde': 'hidden17'}


# ---------------------------------------------------------------- the offer
def _role(who, kit):
    return CD.OWN[who].get(kit) or CL.ROLES.get(kit)


def _sold():
    """Every kit the barbers, the Hair editor (its offer, our 56 "more beards" aside: it hides them) or a shop sells, as
    8-digit hex."""
    from sgx import barber as OB, items
    out = set()
    for kinds in OB.OFFER.values():
        for lst in kinds.values():
            for o in lst:
                if o.get('source') != 'more':
                    out.update(x for x in (o.get('id'), o.get('wears'), o.get('model')) if isinstance(x, str))
    out.update('%08x' % h for h in OB.BEARD_KITS if h not in OB.EXPLORER_BEARDS)
    out.update('%08x' % h for h, e in items.ITEMS.items() if e.get('k') in ('hair', 'tattoo', 'makeup'))
    return frozenset(out)


def _facial(presets):
    """(beards, eyebrows, sure beards) of the men's 'brows' kits (module text, beard)."""
    sure = {k for _, p in presets for k, _ in p['face'] if _role('jason', k) == 'brows' and CL._bkind('jason', k) == 'beard'}
    rows = [[k for k, _ in p['face'] if _role('jason', k) == 'brows'] for _, p in presets]
    brows = set()
    for ks in rows:
        u = [k for k in ks if k not in sure]
        if len(u) == 1 and len(ks) == 2:
            brows.add(u[0])                                # the one beside a barber beard
    beards = set(sure)
    for ks in rows:
        u = [k for k in ks if k not in sure]
        if len(u) == 2 and (u[0] in brows) != (u[1] in brows):
            beards.add(u[1] if u[0] in brows else u[0])
    return beards - brows, brows - beards, sure


def _model(who, kit):
    """The piece's model file in the game where the repo knows it (our more beards, Lucia's NPC styles), else None."""
    import barber_more
    if kit in barber_more.BEARDS:
        return barber_more.BEARDS[kit]
    for i, _, m, _ in SH.NPC_STYLES:
        if i == kit and m:
            return m
    return None


def _label(kit):
    """A readable name of the piece where the repo has one (hairdata, the barber's names), else None."""
    n = hairdata.NAMES.get(int(kit, 16))
    if n:
        return n
    try:
        return BB.name(kit)
    except Exception:
        return None


_OFFER = None


def offer():
    """{who: [entry]}: entry {'id', 'kind', 'kits' [hex], 'names' [the characters wearing it, best known first],
    'looks' [their Characters ids], 'colours' [hex] and 'colourOf' (hair: the first wearer's colours), 'models' {kit:
    model file}, 'labels' {kit: name}, 'seen' (one of SEEN: '' not tried), 'seenWith' (the look it was seen in),
    'guess' (beard and brows told from the data), 'trial': True}. The same for every save."""
    global _OFFER
    if _OFFER is not None:
        return _OFFER
    sold = _sold()
    order = sorted(CH._TABLE, key=lambda x: CH.SEEN.index(x[4]))
    men = [(i, CL.PRESETS[('jason', sg)]) for inv, i, sg, _, _ in order if inv == 1]
    beards, eyebrows, sure = _facial(men)
    found = {w: {} for w in WHO}                           # (kind, kits) -> entry
    for inv, cid, sg, name, seen in order:
        who = WHO[inv]
        p = CL.PRESETS[(who, sg)]
        if p.get('fit') not in (None, FIT[who]):
            continue

        def ok(k):                                         # (_OWN_TOO: kits that saves with the own look hold: the
            return (k in CL.ALL_CACHE and k not in CD.OWN[who] and k not in sold   # barber's beards the game keeps, ...)
                    and k not in CH._OWN_TOO[inv])

        got = []
        for k, _ in p['hair']:
            if CL.is_style_kit(who, k) and ok(k):
                cols = [x for x, _ in p['hair'] if not CL.is_style_kit(who, x)]
                got.append(('hair', (k,), cols))
        for k, _ in p['face']:
            r = _role(who, k)
            if not ok(k):
                continue
            if who == 'jason' and r == 'brows':
                if k in beards:
                    got.append(('beard', (k,), None))
                elif k in eyebrows:
                    got.append(('brows', (k,), None))
            elif who == 'lucia' and r in ('brows', 'lashes'):
                got.append((r, (k,), None))
        groups = {'tattoos': ('decal', 'tattoo', 'bodydecal') if who == 'jason' else ('tattoo',),
                  'skin': ('decal',) if who == 'lucia' else ()}
        for kind, roles in groups.items():
            ks = tuple(sorted({k for g in CL.GROUPS for k, _ in p[g] if _role(who, k) in roles and ok(k)}))
            if ks:
                got.append((kind, ks, None))
        for kind, ks, cols in got:
            e = found[who].get((kind, ks))
            if e is None:
                key = hashlib.sha1(('%s:%s:%s' % (who, kind, ','.join(ks))).encode()).hexdigest()[:10]
                e = found[who][(kind, ks)] = {
                    'id': '%s-%s-%s' % (who[0], kind, ks[0] if len(ks) == 1 else key), 'kind': kind, 'who': who,
                    'kits': list(ks), 'names': [], 'looks': [], 'models': {}, 'labels': {}, 'seen': '', 'trial': True}
                if cols is not None:
                    e['colours'], e['colourOf'], e['colourLook'] = cols, name, cid
                for k in ks:
                    m, n = _model(who, k), _label(k)
                    if m:
                        e['models'][k] = m
                    if n:
                        e['labels'][k] = n
                if kind in ('beard', 'brows') and ks[0] not in sure:
                    e['guess'] = True
                if frozenset(ks) in SEEN_PART:
                    e['seen'] = SEEN_PART[frozenset(ks)]
                elif ks[0] in SEEN_KIT:
                    e['seen'] = SEEN_KIT[ks[0]]
            if name not in e['names']:
                e['names'].append(name)
                e['looks'].append(cid)
            if seen and not e['seen']:
                e['seen'], e['seenWith'], e['seenAs'] = 'look', name, seen
    _OFFER = {w: sorted(found[w].values(), key=lambda e: (KINDS[w].index(e['kind']), e['names'][0].lower(), e['id']))
              for w in WHO}
    return _OFFER


_BY = {}


def entry(who, eid):
    if who not in _BY:
        _BY[who] = {e['id']: e for e in offer()[who]}
    return _BY[who].get(eid)


_KITS = {}


def part_kits(who):
    """Every kit an entry of this character writes (its colours too): for read() and the drawn pieces."""
    if who not in _KITS:
        sold = _sold_set()
        _KITS[who] = frozenset(k for e in offer()[who] for k in e['kits'] + e.get('colours', []) if k not in CD.OWN[who] and k not in sold)
    return _KITS[who]


def teach_barber(barber):
    """NOT used (kept for the lead): teaching the Hair editor (sgx barber) the offered hairstyles lets it read Jason's
    hair while Raul's is on, but it also makes it read (and write rows for) looks it refused before (a Brittney look
    save then hit item_limit in test_barber_editor). So with a part hair on, the Hair editor says 'barber_no_hair' for
    Jason, and the parts area says to take the hair off first."""
    for w in WHO:
        for e in offer()[w]:
            if e['kind'] == 'hair':
                barber.ALL_STYLES.update(int(k, 16) for k in e['kits'])


# ---------------------------------------------------------------- what each part replaces (his fits(), ported)
def _beard(who, k, mine):
    return who == 'jason' and (CL._bkind(who, k) == 'beard' or k in mine.get('beard', ()))


def fits(who, kit, kind, mine):
    """Whether a kit of a record is what a part of this kind takes the place of. mine: {kind: kits} of every entry of
    the character (an earlier part of the same kind is replaced too)."""
    if kit in mine.get(kind, ()):
        return True
    if kind == 'hair':
        return CL.is_style_kit(who, kit)
    if kind == 'beard':
        return _beard(who, kit, mine)
    if kind == 'brows':
        if who == 'jason':
            return (_role(who, kit) == 'brows' and not _beard(who, kit, mine) and int(kit, 16) not in BB.BEARD_KITS)
        return _role(who, kit) == 'brows' or CL._bkind(who, kit) == 'brows'
    if kind == 'lashes':
        return _role(who, kit) == 'lashes' or CL._bkind(who, kit) == 'lashes'
    return False


_MINE = {}


def _mine(who):
    if who not in _MINE:
        d = {}
        for e in offer()[who]:
            d.setdefault(e['kind'], set()).update(e['kits'])
        _MINE[who] = {k: frozenset(v) for k, v in d.items()}
    return _MINE[who]


def _group(who, kit):
    if kit in part_kits(who):
        return _role(who, kit) and CL.GROUP.get(_role(who, kit))
    return CL.group_of(who, kit)


def _set_roles(who, kind):
    return {'tattoos': ('decal', 'tattoo', 'bodydecal') if who == 'jason' else ('tattoo',), 'skin': ('decal',)}[kind]


def _put(who, kits, kind, kit, worn=False):
    """The kits with one kit of a part put in (his charlooksnash._put, ported): a set's kit beside the kits of its role,
    else after the last kit of its group (a look record holding none of the group gets none); any other part in place
    of the kits it replaces, else after its group's last kit (look record) or at the end (worn record)."""
    have = [k for k, _ in kits]
    grp = CL.GROUP.get(_role(who, kit))
    if kind in SETS:
        if kit in have:
            return kits
        roles = _set_roles(who, kind)
        at = [i for i, (k, _) in enumerate(kits) if _role(who, k) in roles]
        if not at and not worn:
            at = [i for i, (k, _) in enumerate(kits) if _group(who, k) == grp]
            if not at:
                return kits
        n = at[-1] + 1 if at else len(kits)
        return kits[:n] + [(kit, CL.BASE)] + kits[n:]
    mine = _mine(who)
    gone = [i for i, (k, _) in enumerate(kits) if k != kit and fits(who, k, kind, mine)]
    rest = [x for i, x in enumerate(kits) if i not in gone]
    if kit in have:
        return rest
    if gone:
        at = gone[0]
    elif worn:
        at = len(kits)
    else:
        g = [i for i, (k, _) in enumerate(kits) if _group(who, k) == grp]
        if not g:
            return kits
        at = g[-1] + 1
    at -= sum(1 for i in gone if i < at)
    return rest[:at] + [(kit, CL.BASE)] + rest[at:]


def _earlier_colours(who, kits, e):
    """The hair colours an earlier hair part (one whose hairstyle the record holds, not e) put in: never the player's own,
    never one a barber sells."""
    have = {k for k, _ in kits}
    sold = _sold_set()
    return {k for x in offer()[who] if x['kind'] == 'hair' and x is not e and x['kits'][0] in have
            for k in x.get('colours', []) if k not in CD.OWN[who] and k not in sold}


_SOLD = []


def _sold_set():
    if not _SOLD:
        _SOLD.append(_sold())
    return _SOLD[0]


def _record(who, kits, ons):
    """A look record's kits with the parts put in, in their order."""
    out = list(kits)
    for e, colour in ons:
        if e['kind'] == 'hair' and colour == 'its':
            p = {'id': 'part:' + e['id'], 'src': 'gen', 'face': [], 'body': [],     # (CL._brings caches by the id)
                 'hair': [(k, CL.BASE) for k in e['kits']] + [(k, CL.BASE) for k in e['colours'] if k not in e['kits']]}
            if any(CL.group_of(who, k) == 'hair' for k, _ in out):
                new = CL.reskin(who, out, p, ['hair'])
                # an earlier hair part's colours the look writer keeps (none of the player's own): out
                gone = _earlier_colours(who, out, e) - set(e['colours'])
                out = [x for x in new if x[0] not in gone]
                # and a second hairstyle never stays (CL.reskin keeps kits no group holds: none are styles here)
                out = _put(who, out, 'hair', e['kits'][0])
            continue
        for k in e['kits']:
            out = _put(who, out, e['kind'], k)
        if e['kind'] == 'hair':                            # with the player's colour: an earlier hair part's colours out
            gone = _earlier_colours(who, kits, e)
            if any(k in gone for k, _ in out):
                out = [x for x in out if x[0] not in gone]
    return out


def _worn(who, kits, ons):
    """The worn record's kits with the parts put in (hair colours stay in the look records, as every look writes them)."""
    out = list(kits)
    for e, _ in ons:
        for k in e['kits']:
            out = _put(who, out, e['kind'], k, worn=True)
    return out


# ---------------------------------------------------------------- the section
def _texts(b):
    try:
        s = fl.Save(b)
        t = s.text(CL.LOOKS)
    except Exception as e:
        raise PartsError('layout', 'section') from e
    return s, t


_STATES = {}                                               # (sha1 of the section, who) -> _state(): one edit reads it often


def _state(t, who):
    """{'recs': [(slot, span, kits)], 'st': worn_state, 'all': {slot: (span, kits)}} (read only: never changed)."""
    key = (hashlib.sha1(bytes(t)).digest(), who)
    got = _STATES.get(key)
    if got is None:
        got = _state_of(t, who)
        while len(_STATES) >= 16:
            del _STATES[next(iter(_STATES))]
        _STATES[key] = got
    return got


def _state_of(t, who):
    try:
        recs = CL.records(t, who)
        st = CL.worn_state(t, who)
        allr = CL._slots(t, who)
    except fl.FeatureError as e:
        raise PartsError('layout', getattr(e, 'detail', None)) from e
    if any(k is None for _, _, k in recs):
        raise PartsError('layout', 'record')
    return {'recs': recs, 'st': st, 'all': allr}


def _drawn(who, kits):
    """The worn record's kits that take a render-cache entry: a part's, and what a look's write would draw (never the
    player's own facial hair)."""
    pk = part_kits(who)
    return [x for x in kits if x[0] in pk or not CL.grooming(who, x[0])]


def _wear_first(s):
    """characters._wear: (the worn record's kits to start from, why) where neither pointer names 9d26590d and the
    Preferred pointer names a filled record without a face: its kits; else the worn record's own."""
    st = s['st']
    kits = st['kits'][1]
    ptr = {k: v for k, (_, v) in st['ptr'].items()}
    at = ptr.get(CL.K_LAST)
    if at is None or W in (at, ptr.get(CL.K_ACTIVE)):
        return kits
    rec = s['all'].get(int(at, 16))
    faces = {sl for sl, _, _ in s['recs']}
    if not rec or not rec[1] or int(at, 16) in faces:
        return kits
    return list(rec[1])


def _row_text(s):
    try:
        return s.text(money.SEC_INV)
    except Exception:
        return None


def _splice(t, cuts):
    for x, y, new in sorted(cuts, key=lambda c: -c[0]):
        t = t[:x] + new + t[y:]
    return t


def _expect(t, who, recs_new, worn_new, cache_new, ptr_new):
    """The section t parsed, with the character's records, worn record, cache and pointers as planned."""
    exp = json.loads(t)
    e = next(x for x in exp[fl.CODE][fl.key(CL.LOOKS)][CL.K_OUTFITS] if x.get('$key') == '0x%08x' % CL.P.OUTFIT_KEY[who])
    want = dict(recs_new)
    if worn_new is not None:
        want[CL.WORN] = worn_new
    for r in e[CL.K_SAVED]:
        if isinstance(r, dict) and r.get('$key') and int(r['$key'], 16) in want:
            r[CL.K_KITS] = [{CL.K_KIT: {'$data': '0x' + k}, CL.K_STATE: {'$data': '0x' + st}} for k, st in want[int(r['$key'], 16)]]
    if cache_new is not None:
        e[CL.K_CACHE] = [json.loads(x) for x in cache_new]
    for k, v in (ptr_new or {}).items():
        e[k] = {'$data': '0x' + v}
    return exp


def _rewrite(t, who, s, recs_new, worn_new, ptr_want, gone=()):
    """(new section text, cache entries or None, pointers written) with these record lists, the worn record and the
    pointers; the cache rebuilt from the worn record (CL._cache_extras). PartsError('no_cache') when a part's entry
    cannot go in."""
    st = s['st']
    cuts, info = [], {}
    for slot, span, kits in s['recs']:
        if slot in recs_new and recs_new[slot] != kits:
            cuts.append((span[0], span[1], CL._text(recs_new[slot])))
    for slot, new in recs_new.items():                     # a record without a head (put back from a copy)
        if slot not in {sl for sl, _, _ in s['recs']}:
            span, kits = s['all'][slot]
            if kits != new:
                cuts.append((span[0], span[1], CL._text(new)))
    if worn_new is not None and st['kits'] is not None:
        span, kits = st['kits']
        if worn_new != kits:
            cuts.append((span[0], span[1], CL._text(worn_new)))
        out = []
        CL._cache_extras(t, who, st, worn_new, _drawn(who, worn_new), [], None, None, out, info, gone)
        if info.get('cacheSkipped'):
            raise PartsError('no_cache', info['cacheSkipped'])
        cuts += out
    pout, pinfo = [], {}
    CL._ptr_extras(st, ptr_want, pout, pinfo)
    cuts += pout
    return _splice(t, cuts), info.get('cache'), pinfo.get('ptr', {})


# ---------------------------------------------------------------- reading
def _on(who, recs, worn):
    """[(entry, where)] of the entries the records hold: 'records' (in the base look record, else the first with a head)
    or 'worn' (the look records lost it, the worn record has it)."""
    base = next((k for sl, _, k in recs if sl == CL.BASE_LOOK), None) or (recs[0][2] if recs else [])
    have = {k for k, _ in base or []}
    wk = {k for k, _ in worn or []}
    out = []
    for e in offer()[who]:
        if all(k in have for k in e['kits']):
            out.append((e, 'records'))
        elif all(k in wk for k in e['kits']):
            out.append((e, 'worn'))
    return out


def read(b, kept=None):
    """{'characters': [{'who', 'inv', 'problem', 'look' (characters' 'now'), 'on': [{'id', 'kind', 'where', 'look' (it
    belongs to the whole look that is on), 'colour' ('its' when the hair's colours are there), 'copy' (a kept copy can
    take it off exactly)}]}]}. kept: {who: [copies]} (kept())."""
    out = {'characters': []}
    try:
        _, t = _texts(b)
    except PartsError:
        t = None
    looks = {}
    try:
        sec = CH._section(b)
        for inv, who in enumerate(WHO):
            try:
                looks[who] = CH._state(sec, inv)['now']      # (characters.read's 'now', without its slower parts)
            except CH.PlayAsError:
                looks[who] = None
    except Exception:
        pass
    for inv, who in enumerate(WHO):
        c = {'who': who, 'inv': inv, 'problem': None, 'look': looks.get(who), 'on': []}
        out['characters'].append(c)
        if t is None:
            c['problem'] = 'layout'
            continue
        try:
            s = _state(t, who)
        except PartsError as e:
            c['problem'] = e.code
            continue
        if not s['recs']:
            c['problem'] = 'no_look'
            continue
        worn = s['st']['kits'][1] if s['st']['kits'] else None
        lk = c['look'] if c['look'] not in (None, 'own', 'mixed') else None
        theirs = set()
        if lk and (inv, lk) in CH._SG:
            p = CH._preset(inv, lk)
            theirs = {k for part in (*CL.GROUPS, 'worn') for k, _ in p.get(part) or ()}
        copies = {x['id'] for x in (kept or {}).get(who, [])}
        base = {k for k, _ in (next((k for sl, _, k in s['recs'] if sl == CL.BASE_LOOK), None) or s['recs'][0][2])}
        for e, where in _on(who, s['recs'], worn):
            x = {'id': e['id'], 'kind': e['kind'], 'where': where, 'look': bool(theirs) and all(k in theirs for k in e['kits']),
                 'copy': e['id'] in copies}
            if e['kind'] == 'hair':
                x['colour'] = 'its' if any(k in base for k in e['colours'] if k not in CD.OWN[who]) else 'own'
            c['on'].append(x)
    return out


# ---------------------------------------------------------------- the choice
def _choice(choice):
    """{who: {'on': [(entry, colour)], 'off': [entry]}}, checked."""
    if not isinstance(choice, dict) or not choice or set(choice) - set(WHO):
        raise PartsError('bad_request')
    out = {}
    for who, c in choice.items():
        if not isinstance(c, dict) or set(c) - {'on', 'off'} or not (c.get('on') or c.get('off')):
            raise PartsError('bad_request', who)
        on, off, kinds, ids = [], [], set(), set()
        for x in c.get('on') or []:
            if not isinstance(x, dict) or set(x) - {'id', 'colour'} or not isinstance(x.get('id'), str):
                raise PartsError('bad_request', who)
            e = entry(who, x['id'])
            if e is None:
                raise PartsError('not_offered', x['id'][:40])
            colour = x.get('colour', 'its' if e['kind'] == 'hair' else None)
            if e['kind'] == 'hair' and colour not in ('its', 'own') or e['kind'] != 'hair' and colour is not None:
                raise PartsError('bad_request', who)
            if e['id'] in ids or e['kind'] in ONE and e['kind'] in kinds:
                raise PartsError('bad_request', '%s: one %s' % (who, e['kind']))
            kinds.add(e['kind'])
            ids.add(e['id'])
            on.append((e, colour))
        for x in c.get('off') or []:
            e = entry(who, x) if isinstance(x, str) else None
            if e is None:
                raise PartsError('not_offered', str(x)[:40])
            if e['id'] in ids:
                raise PartsError('bad_request', '%s: on and off' % who)
            ids.add(e['id'])
            off.append(e)
        if len(on) + len(off) > 40:
            raise PartsError('bad_request', who)
        out[who] = {'on': on, 'off': off}
    return out


def _snap(t, who, s, inv_text):
    """What a part may change, as the save's own text: {'recs': {slot: text} (records with a head), 'worn', 'cache',
    'ptr': {key: slot}}."""
    st = s['st']
    return {'recs': {'%08x' % sl: CL._text(k).decode() for sl, _, k in s['recs']},
            'worn': CL._text(st['kits'][1]).decode() if st['kits'] and st['kits'][1] is not None else None,
            'cache': bytes(t[slice(*st['cache'][0])]).decode() if st['cache'] else None,
            'ptr': {k: v for k, (_, v) in st['ptr'].items()}}


def _kits_of(text):
    return [(x[CL.K_KIT]['$data'][2:], x[CL.K_STATE]['$data'][2:]) for x in json.loads(text)]


# ---------------------------------------------------------------- putting on
def _put_on(t, inv_t, who, ons):
    """(new section text, new inventory text, the row taken out or None) with the parts put on."""
    s = _state(t, who)
    if not s['recs']:
        raise PartsError('no_look')
    if s['st']['kits'] is None or s['st']['kits'][1] is None:
        raise PartsError('layout', W)
    recs_new = {sl: _record(who, k, ons) for sl, _, k in s['recs']}
    for sl, new in recs_new.items():
        if not any(CL.is_head(who, k) for k, _ in new):
            raise PartsError('verify_failed', '%08x' % sl)
    start = _wear_first(s)
    worn_new = _worn(who, start, ons)
    gone = set()
    if any(e['kind'] == 'hair' for e, _ in ons):
        gone = {k for k, _ in s['st']['kits'][1] if CL.is_style_kit(who, k)} - {k for k, _ in worn_new}
    want = PTR if any(k in CL.ALL_CACHE for k, _ in _drawn(who, worn_new)) else {}
    t2, cache, ptr = _rewrite(t, who, s, recs_new, worn_new, want, gone)
    final = cache if cache is not None else (s['st']['cache'][1] if s['st']['cache'] else [])
    have = {CL._kitid(x) for x in final}
    if any(k in CL.ALL_CACHE and k not in have for e, _ in ons for k in e['kits']):
        raise PartsError('no_cache')
    row, inv2 = None, inv_t
    hair = [e for e, _ in ons if e['kind'] == 'hair']
    if hair and inv_t is not None:
        new_inv, row, _why = BB.cut_style(inv_t, who, set(hair[0]['kits']))
        if row is not None:
            if BB.cut_style(new_inv, who, set(hair[0]['kits']))[1] is not None:
                raise PartsError('verify_failed', 'row')
            inv2 = new_inv
    # the read-back: exactly the planned lists, cache and pointers
    exp = _expect(t, who, {sl: v for sl, v in recs_new.items()}, worn_new, cache, ptr)
    if json.loads(t2) != exp:
        raise PartsError('verify_failed', 'section')
    return t2, inv2, row


# ---------------------------------------------------------------- taking off
def _start_kits(who, kind):
    """What the look the game gives the character has of a kind (CL.OWN_LOOK): the fill without a copy."""
    own = CL.OWN_LOOK[who]
    if kind == 'hair':
        return [k for k in own['hair'] if CL.is_style_kit(who, k)]
    if kind in ('brows', 'lashes'):
        return [k for k in own['face'] if _role(who, k) == kind and not (who == 'jason' and CL._bkind(who, k) == 'beard')]
    return []


def _back(kits, take, put):
    """kits less `take`, with `put` (those not there already) at the place of the first one taken out (none: as it is)."""
    idx = [i for i, (k, _) in enumerate(kits) if k in take]
    if not idx:
        return kits
    have = {k for k, _ in kits if k not in take}
    add = [x for x in put if x[0] not in have and x[0] not in take]
    rest = [x for x in kits if x[0] not in take]
    at = idx[0]
    return rest[:at] + add + rest[at:]


def _merge(before, after, now):
    """A three-way merge of a kit list: `before` the part, `after` it, `now` (the game or other parts changed it since):
    before, less what was taken out since, with what came in since at its place."""
    out = [x for x in before if x in now or x not in after]
    for i, x in enumerate(now):
        if x in after or x in out:
            continue
        nxt = next((now[j] for j in range(i + 1, len(now)) if now[j] in out), None)
        if nxt is not None:                                # before the next kit that stays
            out.insert(out.index(nxt), x)
        else:                                              # nothing that stays after it: at the end
            out.append(x)
    return out


def _take_off(t, inv_t, who, e, copy):
    """(new section text, new inventory text, 'exact' | 'copy' | 'start') with one part taken off."""
    s = _state(t, who)
    if s['st']['kits'] is None or s['st']['kits'][1] is None:
        raise PartsError('layout', W)
    now = _snap(t, who, s, inv_t)
    take = set(e['kits'])
    if e['kind'] == 'hair':
        take |= {k for k in e['colours'] if k not in CD.OWN[who]}
    if not any(k in take for sl, _, ks in s['recs'] for k, _ in ks) and not any(k in take for k, _ in s['st']['kits'][1]):
        raise PartsError('not_on', e['id'])
    if copy and all(now[x] == copy['after'][x] for x in ('recs', 'worn', 'cache', 'ptr')):
        # nothing else changed: the copy goes back, byte for byte
        recs_new = {int(sl, 16): _kits_of(v) for sl, v in copy['before']['recs'].items()}
        worn_new = _kits_of(copy['before']['worn']) if copy['before']['worn'] else None
        cuts = []
        for sl, new in recs_new.items():
            span, _ = s['all'][sl]
            cuts.append((span[0], span[1], CL._text(new)))
        if worn_new is not None:
            cuts.append((s['st']['kits'][0][0], s['st']['kits'][0][1], CL._text(worn_new)))
        if copy['before']['cache'] is not None and s['st']['cache']:
            cuts.append((s['st']['cache'][0][0], s['st']['cache'][0][1], copy['before']['cache'].encode()))
        for k, v in copy['before']['ptr'].items():
            if k in s['st']['ptr'] and s['st']['ptr'][k][1] != v:
                sp = s['st']['ptr'][k][0]
                cuts.append((sp[0], sp[1], b'{"$data":"0x%s"}' % v.encode()))
        t2 = _splice(t, [c for c in cuts if bytes(t[c[0]:c[1]]) != c[2]])
        how = 'exact'
    else:
        fill = [(k, CL.BASE) for k in _start_kits(who, e['kind'])]
        if copy:                                           # what the part put in, as the copy shows it
            take = {k for x in ('recs', 'worn') for v in ([copy['after'][x]] if x == 'worn' else copy['after'][x].values()) if v
                    for k, _ in _kits_of(v)} - {k for x in ('recs', 'worn') for v in ([copy['before'][x]] if x == 'worn' else copy['before'][x].values()) if v
                                                for k, _ in _kits_of(v)}
            take |= set(e['kits'])
        recs_new = {}
        for sl, _, ks in s['recs']:
            b4, af = (copy['before']['recs'].get('%08x' % sl), copy['after']['recs'].get('%08x' % sl)) if copy else (None, None)
            if b4 is not None and af is not None:
                new = _merge(_kits_of(b4), _kits_of(af), ks)
            else:
                new = _back(ks, take, fill)
                if e['kind'] == 'hair' and not any(CL._bkind(who, k) == 'colour' or _role(who, k) == 'haircolour' for k, _ in new):
                    col = [(k, CL.BASE) for k in CL.OWN_LOOK[who]['hair'] if not CL.is_style_kit(who, k)]
                    at = next((i + 1 for i, (k, _) in enumerate(new) if CL.is_style_kit(who, k)), len(new))
                    new = new[:at] + [x for x in col if x[0] not in {k for k, _ in new}] + new[at:]
            recs_new[sl] = new
        wk = s['st']['kits'][1]
        worn_new = _back(wk, take, [])                       # without a copy nothing goes in: no own kit is worn there
        left = [x for x in _drawn(who, worn_new) if x[0] in CL.ALL_CACHE]
        want = {}
        if copy and copy['before']['worn'] and copy['after']['worn']:
            # the outfit worn as before (what the part replaced there too), when the part did not first copy another
            # outfit into it (both pointers were on it), or when the pointers go back now
            moved = any(v != W for v in copy['before']['ptr'].values())
            if not moved or not left:
                worn_new = _merge(_kits_of(copy['before']['worn']), _kits_of(copy['after']['worn']), wk)
                left = [x for x in _drawn(who, worn_new) if x[0] in CL.ALL_CACHE]
        if copy and not left:                              # no part with drawing data is left: the pointers as before
            want = {k: v for k, v in copy['before']['ptr'].items() if s['st']['ptr'].get(k, (None, None))[1] == W}
        gone = {k for k in take if CL.is_style_kit(who, k)}
        t2, _, _ = _rewrite(t, who, s, recs_new, worn_new, want, gone)
        how = 'copy' if copy else 'start'
    inv2 = inv_t
    row = copy and copy.get('row')
    if e['kind'] == 'hair' and row and inv_t is not None and not BB.style_row(inv_t, who)[0]:
        s2 = _state(t2, who)
        # with the copy the hair goes back as it was, and the row with it (also beside a hair the barber does not sell,
        # as the save had it); else only beside its own hair or none (charlooks.wears_row)
        if how in ('exact', 'copy') or CL.wears_row(who, {sl: k for sl, _, k in s2['recs']}, row['item']):
            try:
                inv2 = BB.put_style(inv_t, who, row)
            except fl.FeatureError:
                inv2 = CH._put_row(inv_t, who, row)
    return t2, inv2, how


# ---------------------------------------------------------------- the edit
def apply(b, choice, kept=None, _check_again=True):
    """b, the choice (module text), kept {who: [copies]} -> (new bytes, log, copies to keep: [(who, copy)]). The parts
    taken off first (the newest copy first), then the ones put on. A part that is on already is left as it is."""
    ch = _choice(choice)
    s0, t = _texts(b)
    inv0 = _row_text(s0)
    t2, inv2, log, new = t, inv0, [], []
    size = None                                            # the file's length before the oldest part taken off exactly
    for who in WHO:
        if who not in ch:
            continue
        on_now = {x['id'] for x in read_text(t2, who)}
        s1 = _state(t2, who)
        on_any = {e['id'] for e in offer()[who] if _wears(t2, who, e, s1)}
        copies = {x['id']: x for x in sorted((kept or {}).get(who, []), key=_age)}
        offs = sorted(ch[who]['off'], key=lambda e: _age(copies.get(e['id'], {})), reverse=True)    # the newest first
        for e in offs:
            if e['id'] not in on_any:
                raise PartsError('not_on', e['id'])
            if not _wears(t2, who, e):
                continue                                   # it came off with a part put on after it (its copy)
            t3, inv3, how = _take_off(t2, inv2, who, e, copies.get(e['id']))
            if how == 'exact' and isinstance(copies[e['id']].get('size'), int):
                size = copies[e['id']]['size']
            if t3 != t2 or inv3 != inv2:
                log.append({'what': 'parts', 'who': who, 'id': e['id'], 'kind': e['kind'], 'did': 'off', 'how': how,
                            'name': e['names'][0], 'trial': True})
            t2, inv2 = t3, inv3
        ons = [(e, c) for e, c in ch[who]['on'] if e['id'] not in on_now or e['kind'] == 'hair' and c != _colour_now(t2, who, e)]
        for n, (e, c) in enumerate(ons):                  # one by one: each its own copy, so each comes off exactly
            before = _snap(t2, who, _state(t2, who), inv2)
            t3, inv3, row = _put_on(t2, inv2, who, [(e, c)])
            if t3 == t2 and inv3 == inv2:
                continue
            after = _snap(t3, who, _state(t3, who), inv3)
            new.append((who, {'id': e['id'], 'kind': e['kind'], 'colour': c, 'n': n, 'before': before, 'after': after,
                              'row': row, 'size': len(b)}))
            log.append({'what': 'parts', 'who': who, 'id': e['id'], 'kind': e['kind'], 'did': 'on', 'colour': c,
                        'name': e['names'][0], 'others': len(e['names']) - 1, 'row': bool(row), 'trial': True})
            t2, inv2 = t3, inv3
    if t2 == t and inv2 == inv0:
        return b, [], []
    s0.set_text(CL.LOOKS, t2)
    if inv2 != inv0:
        s0.set_text(money.SEC_INV, inv2)
    out = s0.build()
    if size and not ch_on(ch):                             # (as charlooks.apply's restore: only the zero padding moves)
        bare = CL.money.repad(out)
        if len(bare) <= size:
            out = bare + b'\0' * (size - len(bare))
        else:                                              # a file with less padding than the game's usual: the copy's
            ents, _, _, _, tail = CL.money._load(out)      # length, if the content fits in it
            end = ents[-1][3] + ents[-1][4] + len(tail)
            if end < size and not out[end:].strip(b'\0'):
                out = out[:end] + b'\0' * (size - end)
    _check(b, out, inv2 != inv0)
    # settled: the same choice again changes nothing (what is on stays on, what is off stays off)
    again = {w: {'on': [{'id': e['id'], **({'colour': c} if c else {})} for e, c in ch[w]['on']]} for w in ch if ch[w]['on']}
    if again and _check_again and apply(out, again, _check_again=False)[0] != out:
        raise PartsError('verify_failed', 'again')
    for w in ch:
        have = {x['id'] for x in read_text(fl.Save(out).text(CL.LOOKS), w)}
        if any(e['id'] not in have for e, _ in ch[w]['on']) or any(e['id'] in have for e in ch[w]['off']):
            raise PartsError('verify_failed', 'read')
    return out, log, new


def ch_on(ch):
    return any(c['on'] for c in ch.values())


def _age(c):
    return (c.get('at', 0), c.get('n', 0))


def _wears(t, who, e, s=None):
    s = s or _state(t, who)
    take = set(e['kits'])
    return any(k in take for _, _, ks in s['recs'] for k, _ in ks) or any(k in take for k, _ in s['st']['kits'][1] or [])


def read_text(t, who):
    s = _state(t, who)
    worn = s['st']['kits'][1] if s['st']['kits'] else None
    return [{'id': e['id'], 'where': where} for e, where in _on(who, s['recs'], worn) if where == 'records']


def _colour_now(t, who, e):
    s = _state(t, who)
    base = {k for k, _ in (next((k for sl, _, k in s['recs'] if sl == CL.BASE_LOOK), None) or s['recs'][0][2])}
    mine = [k for k in e['colours'] if k not in CD.OWN[who]]
    return 'its' if any(k in base for k in mine) else 'own'


def _check(b, out, inv):
    """Only PlayerAppearance (and the inventory when a row came out or went back) differs."""
    a, z = fl.Save(b), fl.Save(out)
    ok = {a.index(CL.LOOKS)} | ({a.index(money.SEC_INV)} if inv else set())
    if len(a.secs) != len(z.secs) or any(x != y for i, (x, y) in enumerate(zip(a.secs, z.secs)) if i not in ok):
        raise PartsError('verify_failed', 'sections')
    if inv:
        x, y = guns._inventories(a.text(money.SEC_INV))[1], guns._inventories(z.text(money.SEC_INV))[1]
        if len(x) != len(y):
            raise PartsError('verify_failed', 'inventory')


# ---------------------------------------------------------------- the copies on this PC (as own_looks.py keeps own looks)
COPIES = 60


def _file(folder, account, who):
    return Path(folder) / ('%s-%s.json' % (re.sub(r'[^0-9A-Za-z_-]', '_', str(account or 'unknown'))[:64], who))


def _copy_ok(c):
    try:
        return (isinstance(c, dict) and isinstance(c['id'], str) and isinstance(c['slot'], str) and isinstance(c['game'], str)
                and type(c['at']) is int and all(isinstance(c[x], dict) for x in ('before', 'after'))
                and all(isinstance(c[x]['recs'], dict) and isinstance(c[x]['ptr'], dict) for x in ('before', 'after'))
                and all(_kits_of(v) is not None for x in ('before', 'after') for v in c[x]['recs'].values())
                and all(c[x]['worn'] is None or _kits_of(c[x]['worn']) is not None for x in ('before', 'after'))
                and (c.get('row') is None or CL._row_copy_ok(c.get('who') or 'lucia', c['row'])))
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def kept(folder, account, slot, game, who):
    """The copies kept for this save (slot and game, characters.game), the oldest first; [] without a readable file."""
    try:
        d = json.loads(_file(folder, account, who).read_text('utf-8'))
        return [c for c in d.get('copies', []) if _copy_ok(c) and c['slot'] == slot and c['game'] == game]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def keep(folder, account, slot, games, new, gone=(), now=None):
    """Write the copies of apply() for this save; gone: [(who, id)] taken off (their copies go). games: {who: game}.
    OSError when it did not work (then no part goes into the save)."""
    for who in WHO:
        mine = [c for w, c in new if w == who]
        off = {i for w, i in gone if w == who}
        if not mine and not off:
            continue
        p = _file(folder, account, who)
        try:
            d = json.loads(p.read_text('utf-8'))
            old = [c for c in d.get('copies', []) if _copy_ok(c)]
        except (OSError, ValueError, AttributeError, TypeError):
            old = []
        g = games.get(who) or ''
        here = lambda c: c['slot'] == slot and c['game'] == g          # noqa: E731
        ids = {c['id'] for c in mine} | off
        old = [c for c in old if not (here(c) and c['id'] in ids)]
        at = int(time.time() if now is None else now)
        old += [dict(c, slot=slot, game=g, at=at, who=who) for c in mine]
        while len(old) > COPIES:
            del old[0]
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + '.tmp')
        tmp.write_text(json.dumps({'v': 1, 'copies': old}), 'utf-8')
        os.replace(tmp, p)
        got = {c['id'] for c in kept(folder, account, slot, g, who)}
        if not {c['id'] for c in mine} <= got or got & off:
            raise OSError('the kept parts do not read back')


def view(b, kept_=None):
    """/api/look_parts: {'offer', 'characters': read()'s, 'kinds', 'credit'}."""
    return {'offer': offer(), 'kinds': KINDS, 'credit': CREDIT, **read(b, kept_)}
