"""More characters to play as, and the looks of Save Garage put right (Characters, Trial, 2026-12-16; the owner: "see how they
are adding aliens, swapping them with characters like Lucia or Jason, go all in on this"). characters.py calls register() once,
before it builds its list; the data is new_looks_data.py, written by tools/gen_new_looks.py.

WHERE IT IS FROM
  VIce Studio by Loomirr, GPL-3.0 (https://github.com/Loomirr/VIceStudio), an unofficial modified version of Save Garage by
  NotHGM: which pieces the alien, the monsters and some people of the story have, what is missing in Save Garage's looks, and
  the drawing records, made by VIce from the game's files (NOTICE.md). Which characters, how they are joined to the looks that
  are here, the colours of the barber and everything in this module is Astra XO's own.

WHAT register() DOES TO THE TABLES OF charlooks.py (his files stay as he wrote them; only the tables in memory change)
  NEW      26 looks more. They are made like his own generated looks, so his writer puts them on: the drawn pieces go into the
           outfit worn and into the render cache too. 'monster' is a kind of its own. 'ownBody': the character has a whole body
           to show without clothes (the alien, three demons).
  HIDDEN   a character without hair wears a hairstyle in the state in which its model is not drawn, so that the player's own
           hair does not show on the alien's head ('hidden'). Nobody has seen yet what the game makes of it.
  FIXED    nine looks had parts twice (Donnie: two heads) and 250 lack some: the beard, the make-up (it was never a tattoo),
           brows, lashes, the skin of the face, the shape of the body. Four held hair of the private parts: out.
  STORY    18 people of the story that were among the people of the streets (face and hair only) get their body and clothes.
  SHADE    the player's own hair colour stayed on nearly every look. The look now brings the barber's colour that comes closest to
           the character's ('rows'), because the game knows that one for sure, in the place of the character's own kit, which it
           mostly does not know. BEARD_SHADE: the same for a beard (Jason's looks): the barber has five colours for it.
  DRAW     206 drawing records: of the new pieces, and of 66 heads whose record named no group.
  The looks of working saves (Mandy, Vicki, Sexyy Red, Valentina, Nicole, Niko Bellic, the Farm Monster Man of Jason's) keep
  their pieces; only the barber's entry gets their colour (ROW: colour_rows.py).

  A look that changed keeps its old pieces in 'was', by group: a save that an older version wrote must still be told (characters._marks).
"""
import base64
import hashlib
import zlib

import new_looks_data as D
from sgx import charlooksdata as CD
from sgx161 import barber as BB, charlooks as CL

HIDDEN = {'jason': ('8e45b3e6', '612d31ea'), 'lucia': ('c3705dc9', '612d31ea')}      # (kit, the state in which it is not drawn)
BEARDS = frozenset(D.BEARDS.split()) | {'%08x' % x for x in BB.BEARD_KITS}            # the kits that are a beard, sold or not


def kits(text):
    """[[kit, state]] of a list of the data file."""
    return [[x[:8], x[9:] or CL.BASE] for x in text.split()]


def records():
    """{kit: its drawing record}: each checked against its checksum."""
    rows = zlib.decompress(base64.b64decode(D.DRAW_Z)).split(b'\n')
    if [hashlib.sha256(x).hexdigest() for x in rows] != list(D.DRAW_SHA.values()):
        raise ValueError('new_looks_data: the drawing records are not whole')
    return dict(zip(D.DRAW_SHA, rows))


def beard_colour(shade):
    """The kits of a beard colour of the barber's: the colour and its four shades, as the game writes them into a look."""
    return [[shade, CL.BASE]] + [['%08x' % x, CL.BASE] for x in BB.BC_ITEMS[int(shade, 16)]]


def _in(p, kit, group=None):
    """A piece more for the look, at the end of the group that its role says."""
    role = CD.OWN[p['who']].get(kit[0]) or CL.ROLES.get(kit[0])
    group = group or (CL.GROUP[role] if role else CL._PRESET_KITS[kit[0]])
    if kit[0] not in {k for k, _ in p[group]}:
        p[group] = p[group] + [kit]


def _added(p, key, sg, shades, beards, own_shades):
    """The look p with its missing pieces, without the ones it had twice, and with the barber's colours."""
    out, more = D.FIXED.get(key, ('', ''))
    out, was = set(out.split()), {g: p[g] for g in CL.GROUPS}
    for g in CL.GROUPS:
        p[g] = [x for x in p[g] if x[0] not in out]
    for kit in kits(more):
        _in(p, kit)
    rows = {}
    if key in shades:
        rows['colour'] = shades[key]
        p['hair'] = [x for x in p['hair'] if x[0] not in own_shades or x[0] == shades[key]]
        _in(p, [shades[key], CL.BASE], 'hair')
    if p['who'] == 'jason' and sg in beards:
        rows['beardColour'] = beards[sg]
        for kit in beard_colour(beards[sg]):
            _in(p, kit, 'face')
    if rows:
        p['rows'] = rows
    if any(p[g] != was[g] for g in CL.GROUPS):
        p['was'] = was


def register():
    """Puts the data into charlooks' tables (module text). Once: a second call changes nothing."""
    if (D.NEW[0][0], D.NEW[0][1]) in CL.PRESETS:
        return
    # a role that puts a kit into another group than his looks have it in would make his writer change it again at every
    # write (Valentina's c2e4d73b: 'overlay', his looks have it with the body): such a kit keeps his group, and no role
    CL.ROLES.update({k: r for r, ks in D.ROLES.items() for k in ks.split() if k in CL.ROLES or CL._PRESET_KITS.get(k, CL.GROUP[r]) == CL.GROUP[r]})   # (his own roles: ROLE_FIX)
    CL.ALL_CACHE.update(records())
    shades = {k: s for s, ks in D.SHADE.items() for k in ks.split()}
    beards = {i: s for s, ks in D.BEARD_SHADE.items() for i in ks.split()}
    own_shades, story = set(D.OWN_SHADES.split()), set(D.STORY.split())
    changed = []
    for who, i, name, aka, kind, model, own, face, hair, body, outfit in D.NEW:
        p = {'id': i, 'model': model, 'who': who, 'fit': 'fr1' if who == 'lucia' else 'mr1', 'name': name, 'about': '', 'src': 'gen',
             'gen': True, 'new': True, 'kind': kind, 'outfits': 1, 'face': kits(face), 'hair': kits(hair), 'body': kits(body),
             'outfit': kits(outfit), 'aka': aka}
        if own:
            p['ownBody'] = True
        if tuple(p['hair'][0]) == HIDDEN[who]:
            p['hidden'] = True
        _added(p, '%s/%s' % (who, i), i, shades, beards, own_shades)
        p.pop('was', None)                                   # nobody has written an older one
        if (who, i) in CL.PRESETS:
            raise ValueError('new_looks_data: %s is there already' % i)
        CL.PRESETS[(who, i)] = p
        changed.append(p)
    for (who, sg), p in CL.PRESETS.items():
        key = '%s/%s' % (who, sg)
        if key in D.MONSTER:
            p['kind'] = 'monster'
        if key in D.ROW:
            p['rows'] = {'colour': D.ROW[key]}
        if p.get('new') or p.get('cw') or p.get('recipe') or p.get('community') or p.get('save') or p.get('src') in ('own', 'story'):
            continue
        if sg in story and p.get('kind') == 'people':
            p['kind'] = 'cast'
        _added(p, key, sg, shades, beards, own_shades)
        changed.append(p)
    for p in changed:                                        # as his _presets() does it
        p['worn'], p['faceOnly'] = CL.worn_of(p), CL.face_only(p)
        CL.WORN_KITS.update(k for k, _ in p['worn'])
        for g in CL.GROUPS:
            for k, _ in p[g]:
                CL._PRESET_KITS.setdefault(k, g)
                if CL.ROLES.get(k) == 'hair' and k not in CD.OWN[p['who']]:
                    BB.LOOK_HAIR |= {int(k, 16)}
                if CL.ROLES.get(k) == 'head' and k not in CD.OWN[p['who']]:
                    BB.LOOK_HEADS[p['who']] |= {int(k, 16)}
    CL._BRINGS.clear()
