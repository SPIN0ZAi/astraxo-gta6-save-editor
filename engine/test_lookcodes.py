"""2026-12-11 Trial: share codes on the Outfits page and in the Outfit editor (engine/lookcodes.py, app.share_look_code,
share_kits_code, share_apply, and outfit_editor_check's soft). A plain script: PASS/FAIL counts, exit 0 only when every
check passes. No network, no PS5: the real saves of testdata/outfits are read into memory only (a save written to is a copy in
memory); the HTTP checks use one OS-chosen 127.0.0.1 port and a temporary folder that is removed at the end.

  A our lists   every offered outfit of both characters gives a code that reads back to the same pieces; 'p12' and 'n1012'
                are one code; a body set, the other character's outfit and a bad input are refused
  B page        the code of an outfit the page holds: its shapes, its refusals
  C bodies      whose body a piece is made for: every named catalogue garment is that character's
  D apply       on every real save: a code with costume pieces and one without, into a free and a used slot: the Outfit
                editor's check, the real write, the save read again: the slot holds exactly the target, nothing else changed
  E lists       outfits of our lists (up to 60 of each character) into an early save and a full one, checked and written
  F fitting     an unknown way, name and flag; what stays out (story piece, hideout watch, hides, armour not owned, deleted by
                the PS5, the other character's, the other body's, two at one place, a full list); a slot that takes nothing
  G other texts an outfit file, a piece's number, a car code, the other character's outfit, refusals
  H soft        /api/outfit_editor_check with soft: a refusal as data, a fine outfit, without soft as before
  I routes      over HTTP, nothing written
python -I -B engine/test_lookcodes.py"""
import glob
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(errors='replace')
import app  # noqa: E402
import lookcodes as L  # noqa: E402
import money  # noqa: E402
import neon_outfits as NO  # noqa: E402
import outfit_room  # noqa: E402
import sharecodes as S  # noqa: E402
from sgx import equip  # noqa: E402
from sgx import gamewardrobeitems  # noqa: E402
from sgx import featurelib as fl  # noqa: E402
from sgx import garmentdrops  # noqa: E402
from sgx import items  # noqa: E402
from sgx import money as sgmoney  # noqa: E402
from sgx import outfiteditor as OE  # noqa: E402
from sgx import outfitshare as osh  # noqa: E402
from sgx import tryonpieces  # noqa: E402

passed = failed = 0
T0 = time.time()
app.log = lambda m: None
WHO = S.WHO
GEN = 'cbe62f7c'
MASCOT = next(x['code'] for x in json.load(open(os.path.join(HERE, 'rims', 'outfits.json'), encoding='utf-8'))['presets'] if x['id'] == 'jason_blue_fur_mascot')


def check(ok, name, info=''):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print('PASS' if ok else 'FAIL', name, '' if ok else str(info)[:500], flush=True)
    return ok


def code_of(fn, *a):
    """The code fn refuses with ('code' or 'code: detail'), 'ok' when it returns, 'EXC <type>' for anything else."""
    try:
        fn(*a)
        return 'ok'
    except app.Fail as e:
        return e.code
    except fl.FeatureError as e:
        return str(e)
    except Exception as e:  # noqa: BLE001 - that is what is tested
        return 'EXC %s' % type(e).__name__


h8 = lambda v: '%08x' % (int(v) & 0xffffffff)

# ------------------------------------------------------------------------------------------------------------------ A
LOOKS = {}                                       # (nth, look) -> its code
for nth in (0, 1):
    named, pre = NO.named_offer(nth), NO.preset_offer(nth, body_sets=True)
    bad = []
    for look, kits, label, flag in [('n%d' % o['n'], o['kits'], o['label'], o['flag']) for o in named] \
            + [('p%d' % p['i'], p['kits'], NO.OUTFIT_LABEL, 0) for p in pre if not p['bodySet']]:
        c = L.code(nth, look)
        r = S.read('my outfit:\n**' + c['code'] + '**')
        want = [[h8(i), h8(s)] for i, s in kits]
        LOOKS[(nth, look)] = c['code']
        if (r['who'], [[k['item'], k['state']] for k in r['kits']], r['label'], r['flag']) != (WHO[nth], want, h8(label), flag) \
                or (c['who'], c['nth'], c['look'], c['kits'], c['label'], c['flag'], c['length'], c['trial']) != (WHO[nth], nth, look, want, h8(label), flag, len(c['code']), True) \
                or (c['short'] is not None and [[k['item'], k['state']] for k in S.read(c['short'])['kits']] != want):
            bad.append(look)
    check(len(named) >= 30 and not bad, 'A. %s: every outfit of our lists (%d of the game\'s list, %d "Wear now") gives a code that reads back the same'
          % (WHO[nth], len(named), sum(1 for p in pre if not p['bodySet'])), bad)
    sets = [p['i'] for p in pre if p['bodySet']]
    check(len(sets) == 3 and all(code_of(L.code, nth, 'p%d' % i) == 'share_unsupported' and i in NO.BODY_SETS for i in sets), 'A. %s: the body sets %s are refused' % (WHO[nth], sets))
    twins = [(p['i'], 'n%d' % (1000 + p['i'])) for p in pre if (nth, 'n%d' % (1000 + p['i'])) in LOOKS]
    check(len(twins) >= 15 and all(LOOKS[(nth, 'p%d' % i)] == LOOKS[(nth, n)] for i, n in twins), 'A. %s: a preset and its entry in the game\'s list are one code (%d of them)' % (WHO[nth], len(twins)))
    theirs = [k for (q, k) in LOOKS if q == nth]
    other = [code_of(L.code, 1 - nth, k) for k in theirs if (1 - nth, k) not in LOOKS] or [code_of(L.code, 1 - nth, 'n9999')]
    check(set(other) == {'not_in_catalog'}, 'A. %s\'s outfits are refused for the other character (%d tried)' % (WHO[nth], len(other)), set(other))
bad = [(x, code_of(L.code, 0, x)) for x in (None, '', 'x1', 'n-1', 'n01', 'n 1', 'N1', 'n1 ', 'n1234567', 'n', 'p', '12', 12, ['n1'], {'n': 1}, True, 'n1\n', 'n٣')]
check(all(c == 'bad_request' for _, c in bad) and code_of(L.code, 0, 'n999999') == 'not_in_catalog' == code_of(L.code, 0, 'p999'), 'A. a look of any other shape is bad_request, an unknown number not_in_catalog', [x for x in bad if x[1] != 'bad_request'])
check([code_of(L.code, w, 'n0') for w in (2, -1, None, 'mandy', '', True, 1.0, ['lucia'])] == ['bad_request'] * 8, 'A. any other character is bad_request')

# ------------------------------------------------------------------------------------------------------------------ B
one = L.code(1, 'p%d' % next(p['i'] for p in NO.preset_offer(1, body_sets=True) if not p['bodySet']))
k1 = L.kits_code('jason', one['kits'], one['label'], one['flag'])
check((k1['code'], k1['length'], k1['who'], k1['kits']) == (one['code'], len(one['code']), 'jason', one['kits']), 'B. the outfit on the page gives the code its list entry gives')
up = [['0x' + a.upper(), b.upper()] for a, b in one['kits']]
check(L.kits_code(1, up, GEN.upper())['code'] == one['code'] and all(L.kits_code(1, one['kits'], x, f)['label'] == GEN for x, f in ((None, None), ('', 0), ('00000000', 0))),
      'B. 0x and capitals are the same piece; no name is the game\'s own "Outfit"')
ok = one['kits']
bad = [code_of(L.kits_code, 1, k, GEN, 0) for k in (None, 'x', {}, [ok[0][0]], [[ok[0][0]]], [ok[0] + ['1']], [[int(ok[0][0], 16), int(ok[0][1], 16)]], [['xyz', ok[0][1]]], [['00000000', ok[0][1]]],
                                                        [[ok[0][0], '00000000']], ok + [ok[0]], [[h8(0x1000 + i), GEN] for i in range(61)], [None], [['1234567', GEN]])]
check(set(bad) == {'bad_request'} and code_of(L.kits_code, 1, [], GEN, 0) == 'share_empty_outfit', 'B. pieces of any other shape, one twice, more than 60: bad_request; none: share_empty_outfit', bad)
check([code_of(L.kits_code, 1, ok, GEN, f) for f in (-1, 1000, True, '1', 1.5)] == ['bad_request'] * 5 and [code_of(L.kits_code, 1, ok, x) for x in (5, 'Outfit', ['x'], '123456789')] == ['bad_request'] * 4
      and code_of(L.kits_code, 'mandy', ok) == 'bad_request' and L.kits_code(1, ok, GEN, 999)['flag'] == 999, 'B. a bad flag, name or character: bad_request')

# ------------------------------------------------------------------------------------------------------------------ C
named = {g: L.body_of(g) for g, e in items.ITEMS.items() if e['l'] == 4 and L.body_of(g)}
check(len(named) >= 3800 and all(items.WHO_CODE[w] in items.ITEMS[g]['c'] for g, w in named.items())
      and not any(L.body_of(int(g, 16)) not in (None, o['who']) for o in OE.D.OUTFITS for g, _ in o['kits']),
      'C. the body in a garment\'s name is its character\'s: %d catalogue garments, every piece of the game\'s own outfits' % len(named))
wrong = [(WHO[nth], o.get('n', o.get('i')), h8(g)) for nth in (0, 1) for o in NO.named_offer(nth) + [p for p in NO.preset_offer(nth, body_sets=True) if not p['bodySet']]
         for g, _ in o['kits'] if L.body_of(g & 0xffffffff) not in (None, WHO[nth])]
check(len(L.ONE_BODY) >= 450 and not wrong and L.body_of(0x6df7e091) == 'jason' and all(L.body_of(g) is None for g in L.SHARED),
      'C. a costume piece without a name is for the body whose game outfits hold it (%d of them, the Mascot suit is Jason\'s); none of our outfits holds one of the other body' % len(L.ONE_BODY), wrong[:5])
own = sorted(h for h in gamewardrobeitems.GAME_ITEMS if any(L.needs_owning(int(h, 16), w) for w in WHO))
# 2026-12-11: Save Garage 1.57.0's item list holds 9 of them (the gun shop's body armour, which its Wardrobe adds one at a
# time): each is in its items.OWNER_ONLY, which an outfit never gives (OE.apply, L._added), and in our neon_outfits.ARMOUR
listed = [h for h in own if int(h, 16) in items.ITEMS]
check(20 <= len(own) <= 60 and {h8(v) for v in items.VEST_GARMENTS} | {'e54125f5'} <= set(own) and len(listed) == 9
      and all(int(h, 16) in items.OWNER_ONLY and int(h, 16) in NO.ARMOUR and all(NO.owner_only(int(h, 16), n) for n in (0, 1)) for h in listed),
      'C. the pieces only an owner can wear: the body armour, the boots a PS5 showed hiding an outfit, %d in all; the %d of them in '
      'Save Garage\'s item list are owner-only armour, never given' % (len(own), len(listed)), (own, listed))

# ------------------------------------------------------------------------------------------------------------------ saves
FILES = sorted(glob.glob(os.path.join(HERE, '..', 'testdata', 'outfits', '*.dat')))
SAVES = [(p, open(p, 'rb').read()) for p in FILES]
if not SAVES:
    print('NOTE no saves in testdata/outfits: D to I were skipped (the real saves are not part of the public source)')
    print('%d passed, %d failed, D to I SKIPPED (%.0f s)' % (passed, failed, time.time() - T0))
    sys.exit(1 if failed else 0)
NOW = {'p': None}                                # the save the app's slot 'T' is
app._find_slot = lambda n: {'base': NOW['p']} if n == 'T' else None


def apply(p, who, slot, text, **k):
    NOW['p'] = p
    return app.share_apply('T', who, slot, text, **k)


def evidence(b, who):
    return L._evidence(b, who)


KEPT = {}


def state(b):
    """parts(b), kept for the saves of testdata (they are read again and again)."""
    if not any(b is x for _, x in SAVES):
        return parts(b)
    if id(b) not in KEPT:
        KEPT[id(b)] = parts(b)
    return KEPT[id(b)]


def parts(b):
    """The parts of a save an outfit edit may touch, apart: ({(who, slot): its record}, the rest of the saved-outfits section,
    {who: wardrobe ids}, {number of section: bytes} of every section but the saved outfits')."""
    ents, secs = money._load(b)[:2]
    s = fl.Save(b)
    doc = json.loads(s.text(OE.SEC))
    recs, own = {}, {}
    for who in WHO:
        e = OE._entry(doc, who)
        for slot, r in OE._recs(e).items():
            recs[(who, h8(slot))] = r
        e[OE.O.K_OUTFITS] = None
        own[who] = set(evidence(b, who).owned)
    looks = s.text(OE.SEC)
    return recs, doc, own, {i: x for i, x in enumerate(secs) if looks.strip(b'\0') not in x}


def written(b, r):
    """What the Prepare's own write of an apply() answer does to save b: [] when the slot holds exactly the target, the
    pieces it names are added to the wardrobe as the Wardrobe adds them (every other section is byte for byte what that gives),
    and nothing else changed; else what is wrong."""
    t, who, slot = r['target'], r['who'], r['slot']
    try:
        nb, n = app._oe_apply(b, L.edit(r))
    except app.Fail as e:
        return ['refused: %s' % e.detail]
    x, out = OE.export(nb, who, slot), []
    if (x['kits'], x['label'], x['flag']) != (t['kits'], t['label'], t['flag']):
        out.append('the slot holds something else')
    a, z = state(b), state(nb)
    if {k for k in a[0] if a[0][k] != z[0][k]} - {(who, slot)} or set(a[0]) != set(z[0]):
        out.append('another outfit changed')
    if a[1] != z[1]:
        out.append('the rest of the outfits section changed')
    adds = {int(p['id'], 16) for p in r['pieces'] if p['add']}
    if z[2][who] != a[2][who] | adds or z[2][WHO[1 - WHO.index(who)]] != a[2][WHO[1 - WHO.index(who)]]:
        out.append('the wardrobes are not the old ones and the added pieces')
    # 2026-12-16: the Wardrobe's own add with the Outfit editor's item limit (outfit_room), as the write has it
    alone = outfit_room._Items(items).apply(b, {'add': [{'owner': who, 'item': h8(g)} for g in sorted(adds, key=[int(i, 16) for i, _ in t['kits']].index)]})[0] if adds and a[0][(who, slot)] != z[0][(who, slot)] else b
    if z[3] != state(alone)[3] or (not adds and a[3] != z[3]):
        out.append('another section changed')
    if n != (a[0][(who, slot)] != z[0][(who, slot)]):
        out.append('%s slots logged' % n)
    b2, n2 = app._oe_apply(nb, L.edit(r))
    if b2 != nb or n2:
        out.append('the same again changes something')
    return out


def slots(b, nth):
    """(a free slot, a used one, the worn one when it is one of the 11) of a character, each None when there is none."""
    c = OE.read(b)['characters'][nth]
    own = [s for s in c['slots'] if s['slot'] != c['current']['slot'] and not s['unknown']]
    return (next((s['slot'] for s in own if not s['kits']), None), next((s['slot'] for s in own if s['kits']), None),
            next((s['slot'] for s in c['slots'] if s['slot'] == c['current']['slot']), None))


# ------------------------------------------------------------------------------------------------------------------ D
# costume: one that needs the switch on every save. Jason: the Blue Fur Mascot code the owner got from a player. Lucia: pieces
# of her police outfit (the duty belt and the gloves, game outfit costume pieces) over her own clothes of one of our looks
belt = [[g, s] for o in OE.BUNDLED['lucia'] for g, s in o['kits'] if g in ('ccffceef', 'e91b96f1')]
belt = list({g: [g, s] for g, s in belt}.values())
KEEP = money.STORY_GARMENTS | money.LUXURY_WATCHES
def clothes(code):                               # only its catalogue clothes: no costume piece, story piece or hideout watch
    return [[k['item'], k['state']] for k in S.read(code)['kits'] if (items.ITEMS.get(int(k['item'], 16)) or {}).get('l') == 4 and int(k['item'], 16) not in KEEP]


PLAIN = {nth: L.kits_code(nth, max((clothes(c) for (q, _), c in LOOKS.items() if q == nth), key=len))['code'] for nth in (0, 1)}
base0 = S.read(PLAIN[0])
COSTUME = {0: osh.encode('lucia', [[k['item'], k['state']] for k in base0['kits']] + belt, GEN, 0), 1: MASCOT}
done = {'costume': [0, 0], 'plain': [0, 0]}
for p, b in SAVES:
    name = os.path.basename(p)
    for nth in (0, 1):
        free, used, worn = slots(b, nth)
        for what, code in (('costume', COSTUME[nth]), ('plain', PLAIN[nth])):
            src = S.read(code)
            for j, slot in enumerate((free, used)):
                if slot is None:
                    continue
                r = apply(p, WHO[nth], slot, code)
                probs = {'costume': ['unwritten_garment'], 'plain': []}[what]
                soft = app.outfit_editor_check('T', L.edit(r), True)
                wrong = written(b, r)
                ok = (r['kind'], r['who'], r['slot'], r['other'], r['left']) == ('outfit', WHO[nth], slot, False, []) \
                    and [p_['id'] for p_ in r['pieces']] == [k['item'] for k in src['kits']] and r['target']['allow'] == (what == 'costume') \
                    and r['problems'] == probs and soft == {'problems': {WHO[nth]: {slot: probs}}, 'refused': None} and not wrong
                done[what][j] += ok
                if not ok:
                    check(False, 'D. %s, %s: the %s code into %s slot %s' % (name, WHO[nth], what, ('free', 'used')[j], slot),
                          (wrong, r['problems'], r['left'], r['notes'], soft))
        if worn:
            r = apply(p, WHO[nth], worn, PLAIN[nth])
            if not (r['target'] is None and r['problems'] == ['slot_worn'] and r['pieces'] and not r['left']):
                check(False, 'D. %s: the slot %s wears takes nothing' % (name, WHO[nth]), r)
            done['worn'] = done.get('worn', 0) + 1
for what, (a, z) in (('costume', done['costume']), ('plain', done['plain'])):
    check(a >= 10 and z >= 8, 'D. %s code: into %d free and %d used slots of %d real saves: the check passes, the write gives exactly the target, nothing else changed'
          % ({'costume': 'a costume (its slot needs allowUnwritten)', 'plain': 'a plain clothes'}[what], a, z, len(SAVES)))
check(done.get('worn', 0) >= 2, 'D. the slot being worn takes nothing (slot_worn), %d times' % done.get('worn', 0))
check(not any(open(p, 'rb').read() != b for p, b in SAVES), 'D. the save files are as they were')

# ------------------------------------------------------------------------------------------------------------------ E
# two saves with a free slot for both: one that has nearly everything (and a full list), and one that lacks a lot
FREE = [(p, b) for p, b in SAVES if all(slots(b, n)[0] for n in (0, 1))]
TWO = sorted(FREE, key=lambda x: sum(len(evidence(x[1], w).owned) for w in WHO))
p1, b1 = TWO[0]
reasons = set()
for (p, b), most in ((TWO[-1], 8), (TWO[0], 60)):          # the big save takes long
    for nth in (0, 1):
        bad, n, allow, left, none = [], 0, 0, [], 0
        free = slots(b, nth)[0]
        codes = list({c: k for (q, k), c in LOOKS.items() if q == nth}.items())     # a preset and its twin are one code
        for code, look in codes[::max(1, -(-len(codes) // most))]:
            r = apply(p, WHO[nth], free, code)
            n += 1
            src = [k['item'] for k in S.read(code)['kits']]
            wrong = written(b, r) if r['target'] else []
            switch = bool(r['target'] and r['target']['allow'])
            if [p_['id'] for p_ in r['pieces']] != [g for g in src if g not in {x['id'] for x in r['left']}] or wrong or bool(r['target']) != bool(r['pieces']) \
                    or r['problems'] != (['unwritten_garment'] if switch else []):
                bad.append((look, r['problems'], wrong))
            allow += switch
            none += not r['target']
            left += [(look, x['name'], x['why']) for x in r['left']]
        reasons |= {w for _, _, w in left}
        check(n >= min(most, len(codes)) // 2 and not bad, 'E. %s, %s: %d of %d outfits of our lists go into a free slot by their code and are written as checked (%d need allowUnwritten); %d leave a piece out (%s), of %d nothing is left'
              % (os.path.basename(p), WHO[nth], n - none, n, allow, len({x[0] for x in left}), ', '.join(sorted({x[2] for x in left})) or '-', none), bad[:4])
check({'story_garment'} <= reasons <= {'story_garment', 'hideout_watch', 'hides_outfit', 'item_limit', 'garment_dropped', 'unknown_state'},
      'E. what stays out is named with its reason (each of them: F)', reasons)
# the way of "Prepare changes" itself (app._patch_one), its last step (the import into a save folder) caught here
r, got = apply(p1, 'jason', slots(b1, 1)[0], MASCOT), []
keep = app._import_slot, app._check_size, app.stage
app._import_slot, app._check_size, app.stage = (lambda s, data, ch, **k: got.append((data, ch))), (lambda *a, **k: None), (lambda *a, **k: None)
try:
    app._patch_one({'base': p1, 'items': []}, [], {'test': True}, L.edit(r))
finally:
    app._import_slot, app._check_size, app.stage = keep
check(len(got) == 1 and got[0][0] == app._oe_apply(b1, L.edit(r))[0] != b1 and {'kind': 'outfit_editor', 'from': 0, 'to': 1} in got[0][1] and r['target']['allow'] is True,
      'E. "Prepare changes" with the Blue Fur Mascot code in a free slot: one changed outfit, the same bytes', [x[1] for x in got])

# ------------------------------------------------------------------------------------------------------------------ F
nth, who = 0, 'lucia'
ev = evidence(b1, who)
free = slots(b1, nth)[0]
other = WHO[1 - nth]
shirt = next(k for k in base0['kits'] if len(ev.states.get(int(k['item'], 16)) or ()) >= 1) if any(int(k['item'], 16) in ev.states for k in base0['kits']) else base0['kits'][0]
kits = [[k['item'], k['state']] for k in base0['kits']]
r0 = apply(p1, who, free, PLAIN[nth])
usual = {p_['id']: p_['state'] for p_ in r0['pieces']}
r = apply(p1, who, free, osh.encode(who, [[g, '12345678' if g == shirt['item'] else s] for g, s in kits], '5a23b5d0', 2))
c_ = OE.read(b1)['characters'][nth]
want = (c_['shown'].get(shirt['item']) or [None])[0] or c_['modelStates'].get(shirt['item']) or c_['guessStates'].get(shirt['item']) or h8(OE.BASE)
check(r['notes'][:3] == ['name', 'flag', 'way'] and r['target']['label'] == GEN and r['labelName'] == 'Outfit' and r['target']['flag'] == 0
      and dict(r['target']['kits'])[shirt['item']] == want and [p_['id'] for p_ in r['pieces'] if p_['way']] == [shirt['item']] and not r['left'] and not written(b1, r),
      'F. a way of wearing, a name and a flag this save does not know: the editor\'s own way, "Outfit" and 0, each said in notes', (r['notes'], r['target']))
check(r0['notes'] == [] and r0['target']['kits'] == kits, 'F. what the save knows stays as the code has it, and nothing is said')
flagged = next(o for o in OE.BUNDLED[who] + OE.BUNDLED[other] if o.get('flag'))
fw, fk = flagged['who'], [[g, s] for g, s in flagged['kits']]
slot_f = slots(b1, WHO.index(fw))[0]
rf = apply(p1, fw, slot_f, osh.encode(fw, fk, flagged['label'], flagged['flag']))
rf2 = apply(p1, fw, slot_f, osh.encode(fw, fk[:-1], flagged['label'], flagged['flag']))
check(rf['target']['flag'] == flagged['flag'] and 'flag' not in rf['notes'] and not written(b1, rf) and rf2['target']['flag'] == 0 and 'flag' in rf2['notes'],
      'F. the flag of a whole outfit of the game (%s, %d) stays, the same with a piece less gets 0' % (flagged['name'], flagged['flag']), (rf['target'], rf['notes'], rf2['notes']))
whole = next(o for o in OE.BUNDLED[who] if any(ev.garment(int(g, 16), int(s, 16)) == ['unowned_garment'] for g, s in o['kits']) and not any(int(g, 16) in money.STORY_GARMENTS for g, _ in o['kits']))
rw = apply(p1, who, free, osh.encode(who, whole['kits'], whole['label'], whole['flag']))
check(rw['target']['allow'] is False and rw['problems'] == [] and not rw['left'] and not written(b1, rw), 'F. a whole outfit of the game (%s) goes in with its costume pieces and without the switch' % whole['name'], (rw['notes'], rw['left']))
# a code that holds one of everything that stays out, between pieces that go in
story = next(g for g in sorted(money.STORY_GARMENTS) if g not in ev.owned and ev.catalog(g) == 'mine')
watch = next(g for g in sorted(money.LUXURY_WATCHES) if g not in ev.owned and ev.catalog(g) == 'mine')
hides = sorted(equip.HIDES[who])[0]
drop = next(g for g in sorted(garmentdrops.DROPPED) if g not in tryonpieces.DROPPED_OK and ev.garment(g, OE.BASE, True) == ['garment_dropped'])
theirs = next(g for g in sorted(items.ITEMS) if ev.catalog(g) == 'other' and ev.garment(g, OE.BASE, True) == ['not_compatible'])
# 2026-12-11: Save Garage 1.57.0 refuses such a piece itself (OTHER BODY: not_compatible; 1.56.0 let it through as unwritten_garment)
body = next(int(g, 16) for o in OE.D.OUTFITS if o['who'] == other for g, _ in o['kits'] if L.body_of(int(g, 16)) == other and int(g, 16) not in items.ITEMS
            and ev.garment(int(g, 16), OE.BASE, True) == ['not_compatible'])
at = {equip._kit_slot(int(g, 16), ev.rowmap): g for g, _ in kits}
vest = next(g for g in sorted(items.VEST_GARMENTS) if g not in ev.owned and g not in equip.HIDES[who] and L.body_of(g) in (None, who) and ev.garment(g, OE.BASE, True) == ['unwritten_garment'])
twin = next(g for g, e in sorted(items.ITEMS.items()) if h8(g) not in dict(kits) and ev.catalog(g) == 'mine' and g not in KEEP
            and equip._kit_slot(g, ev.rowmap) in at and not ev.garment(g, int(OE.BASE)))
out = [(story, 'story_garment'), (watch, 'hideout_watch'), (hides, 'hides_outfit'), (vest, 'hides_outfit'), (drop, 'garment_dropped'), (theirs, 'not_compatible'), (body, 'not_compatible'),
       (twin, 'slot_clash')]
mix = kits[:1] + [[h8(g), h8(OE.BASE)] for g, _ in out[:3]] + kits[1:] + [[h8(g), h8(OE.BASE)] for g, _ in out[3:]] + belt
r = apply(p1, who, free, osh.encode(who, mix, GEN, 0))
check([(x['id'], x['why']) for x in r['left']] == [(h8(g), w) for g, w in out] and r['target']['kits'] == kits + belt and r['target']['allow'] is True and not written(b1, r),
      'F. a story piece, a hideout watch, a piece that hides an outfit, body armour not owned, one the PS5 deletes, the other character\'s, one made for the other body and a second one at a place stay out, each named; the rest goes in',
      ([(x['id'], x['why']) for x in r['left']], r['target'] and r['target']['kits']))
r = apply(p1, who, free, osh.encode(who, [[h8(story), h8(OE.BASE)], [h8(watch), h8(OE.BASE)]], GEN, 0))
check(r['target'] is None and [x['why'] for x in r['left']] == ['story_garment', 'hideout_watch'] and r['pieces'] == [] and r['problems'] == [], 'F. nothing but such pieces: no target')
# a whole game outfit with armour the character does not own: it goes in without it
cartel = next(o for o in OE.D.OUTFITS if o['who'] == who and any(g == 'aa9decef' for g, _ in o['kits']) and any(int(g, 16) not in items.ITEMS for g, _ in o['kits']))
r = apply(p1, who, free, osh.encode(who, cartel['kits'], cartel['label'], cartel['flag']))
check(0xaa9decef not in ev.owned and [(x['id'], x['why']) for x in r['left'] if x['why'] == 'hides_outfit'] == [('aa9decef', 'hides_outfit')] and r['target']['allow'] is True and not written(b1, r),
      'F. the game\'s own "%s" with the vest she does not own: the rest goes in (it needs the switch then)' % cartel['name'], (r['left'], r['target']))
# a character whose list is full already: clothes it owns go in, what would have to be added stays out, and the write goes through.
# 2026-12-16 (Outfit studio 2): full by Save Garage's number; the Outfit editor's own number is outfit_room's now (7,217 + 300,
# what the PS5 itself wrote), so there the new clothes go in. Past outfit_room's number (lowered here to the list's own count,
# no real save is past it) they stay out as before, and the check of one place now says item_limit too (it said nothing).
full = next(((p, b, n) for p, b in SAVES for n in (0, 1) if items.item_over(sgmoney.item_counts(b)[n], 1) and any(slots(b, n)[:2])), None)
if check(full is not None, 'F. a save here has a character whose list of things is full (%d or more)' % items.ITEM_MAX):
    p, b, n = full
    e_, s_ = evidence(b, WHO[n]), next(x for x in slots(b, n) if x)
    mine = [g for g in sorted(e_.owned) if e_.catalog(g) == 'mine' and not e_.garment(g, OE.BASE)][:1]
    at_ = lambda g: equip._kit_slot(g, e_.rowmap) or int(items.ITEMS[g]['s'], 16)      # each at its own wardrobe place
    new = []
    for g in sorted(items.ITEMS):
        if len(new) < 2 and e_.catalog(g) == 'mine' and g not in e_.owned and g not in KEEP and not e_.garment(g, OE.BASE) \
                and at_(g) not in {at_(x) for x in mine + new}:
            new.append(g)
    code_ = osh.encode(WHO[n], [[h8(g), h8(OE.BASE)] for g in new[:1] + mine + new[1:]], GEN, 0)
    seen_ = outfit_room.SEEN
    outfit_room.SEEN = sgmoney.item_counts(b)[n] - outfit_room.HEAD
    try:
        r = apply(p, WHO[n], s_, code_)
        one_ = apply(p, WHO[n], s_, '0x' + h8(new[0]))
        chk_ = app.outfit_editor_check('T', {WHO[n]: {'slots': {s_: {'kits': [[h8(new[0]), h8(OE.BASE)]], 'label': GEN}}}}, True)
        ok_ = (mine and len(new) == 2 and [(x['id'], x['why']) for x in r['left']] == [(h8(g), 'item_limit') for g in new] and [k[0] for k in r['target']['kits']] == [h8(mine[0])]
               and not written(b, r) and one_['why'] == 'item_limit' and one_['add'] is False
               and (chk_['refused'] or {}).get('code') == 'item_limit' and chk_['refused']['piece'] == h8(new[0]))
    finally:
        outfit_room.SEEN = seen_
    check(ok_, 'F. a full list (%s, %d things, past the Outfit editor\'s number): clothes not owned stay out (item_limit; the check of one place says so too), the owned ones go in'
          % (WHO[n], sgmoney.item_counts(b)[n]), (r['left'], r['target'], one_, chk_))
    r = apply(p, WHO[n], s_, code_)
    check(not r['left'] and [k[0] for k in r['target']['kits']] == [h8(g) for g in new[:1] + mine + new[1:]] and [x['add'] for x in r['pieces']] == [True, False, True]
          and not written(b, r) and app.outfit_editor_check('T', {WHO[n]: {'slots': {s_: {'kits': [[h8(new[0]), h8(OE.BASE)]], 'label': GEN}}}}) == {'problems': {WHO[n]: {s_: []}}},
          'F. the same list under the Outfit editor\'s own number (outfit_room, %d): the new clothes go in and are written' % outfit_room.cap(0), (r['left'], r['target']))
have = next(((p, b, n, g) for p, b in SAVES for n in (0, 1) if slots(b, n)[0] for g in sorted(KEEP)
             if g in evidence(b, WHO[n]).owned and not evidence(b, WHO[n]).garment(g, int((OE.read(b)['characters'][n]['shown'].get(h8(g)) or [h8(OE.BASE)])[0], 16))), None)
if check(have is not None, 'F. a save here has a character that owns a story piece or a hideout watch'):
    p, b, n, g = have
    r = apply(p, WHO[n], slots(b, n)[0], osh.encode(WHO[n], [[h8(g), h8(OE.BASE)]], GEN, 0))
    check(not r['left'] and r['target']['allow'] is False and not written(b, r), 'F. a story piece or hideout watch the character owns (%s, %s) goes in' % (h8(g), WHO[n]), r['left'])
# the same costume code again, in the save that has it: those pieces are in that slot's own record now
r = apply(p1, who, free, COSTUME[0])
nb = app._oe_apply(b1, L.edit(r))[0]
TMP = tempfile.mkdtemp(prefix='lookcodes-')
try:
    p2 = os.path.join(TMP, 'SARC0000')
    open(p2, 'wb').write(nb)
    r2 = apply(p2, who, free, COSTUME[0])
    check(r2['target']['kits'] == r['target']['kits'] and r2['problems'] == [] and app._oe_apply(nb, L.edit(r2)) == (nb, 0), 'F. the same code again into the same slot: nothing to change')
    # a slot whose record is none of the game's (pieces and no name): only emptied, never filled
    s = fl.Save(b1)
    t = s.text(OE.SEC)
    a_, z_ = OE.O._layout(t)[who][int(free, 16)]
    s.set_text(OE.SEC, t[:a_] + OE.O.record_text(int(free, 16), [(int(g, 16), int(x, 16)) for g, x in kits], 0, 0) + t[z_:])
    open(p2, 'wb').write(s.build())
    r = apply(p2, who, free, PLAIN[0])
    check(r['target'] is None and r['problems'] == ['slot_unknown'], 'F. a slot this editor does not know takes nothing (slot_unknown)', r['problems'])
finally:
    shutil.rmtree(TMP, ignore_errors=True)

# ------------------------------------------------------------------------------------------------------------------ G
o1 = {'character': who, 'label': GEN, 'flag': 0, 'kits': kits, 'name': 'Night out'}
o2 = {'character': other, 'label': GEN, 'flag': 0, 'kits': [[k['item'], k['state']] for k in S.read(MASCOT)['kits']], 'name': 'Mascot'}
f1 = apply(p1, who, free, osh.build_file([o1]))
check(f1['target'] == r0['target'] and f1['name'] == 'Night out' and f1['labelName'] == 'Outfit' and f1['outfits'] is None and f1['code'] == S.read(PLAIN[0])['code'], 'G. an outfit file gives what its code gives, with its name', f1['name'])
pack = osh.build_file([o2, o1])
fa, fb, fc = apply(p1, who, free, '﻿ ' + pack), apply(p1, who, free, pack, pick=0), apply(p1, other, slots(b1, 1)[0], pack)
check(fa['target'] == r0['target'] and fa['pick'] == 1 and fa['outfits'] == [{'who': other, 'name': 'Mascot', 'pieces': 8}, {'who': who, 'name': 'Night out', 'pieces': len(kits)}]
      and fb['other'] is True and fb['target'] is None and fc['name'] == 'Mascot' and fc['target']['allow'] is True,
      'G. a file of several outfits: this character\'s first one, the list, and any of them by pick')
old = json.dumps({'format': 'save-garage-outfit', 'version': 1, 'character': who, 'slot': free, 'label': GEN, 'labelName': 'Outfit', 'flag': 0, 'kits': kits})
check(apply(p1, who, free, old)['target'] == r0['target'], 'G. the Outfit editor\'s earlier export (one outfit) reads too')
refused = [code_of(apply, p1, who, free, x) for x in ('{}', '{"a":1', json.dumps({'format': 'save-garage-outfits', 'version': 1, 'outfits': [dict(o1, evil=1)]}), '{"x":"' + 'a' * 300000 + '"}', json.dumps({'format': 'save-garage-outfits', 'version': 2, 'outfits': [o1]}))]
check(refused == ['share_bad_file', 'share_bad_file', 'share_bad_file', 'share_too_big', 'share_version'] and [code_of(lambda k: apply(p1, who, free, pack, pick=k), k) for k in (2, -1, '0', True)] == ['bad_request'] * 4,
      'G. a broken, foreign, too big or newer file is refused, and a number that is not in it', refused)
pc = apply(p1, who, free, '0x0DB60FAF')
check((pc['kind'], pc['id'], pc['who'], pc['state'], pc['why'], pc['allow'], pc['slot']) == ('piece', '0db60faf', ['lucia'], '44e21c90', None, False, '025dd593') and pc['name'].startswith('Pajama'),
      'G. one piece\'s number (0x0DB60FAF): its name, whose it is, the way the editor writes it', pc)
same = [apply(p1, who, free, x) for x in ('0db60faf', ' 0DB60FAF\n', '`0x0DB60FAF`', 'Pajama shirt: 0x0DB60FAF, nice!')]
check(all(x == pc for x in same), 'G. the same number without 0x, in a code mark, in a chat line')
whys = [(apply(p1, who, free, '0x' + h8(g))['why'], w) for g, w in out[:-1]]
check(all(a == w for a, w in whys) and apply(p1, other, slots(b1, 1)[0], '0x0DB60FAF')['why'] == 'not_compatible', 'G. a piece that stays out says why', whys)
cp = apply(p1, who, free, '0x' + belt[0][0])
check(cp['why'] is None and cp['allow'] is True and cp['state'] == belt[0][1] and cp['add'] is False, 'G. a costume piece: it goes in with the switch', cp)
v = apply(p1, who, free, S.picks()[0]['code'])
check(v == {'kind': 'vehicle', 'trial': True, 'name': S.picks()[0]['read']['name'], 'code': S.picks()[0]['code']}, 'G. a car code: {kind: vehicle}, for the page to say so')
x = apply(p1, who, free, MASCOT)
check((x['kind'], x['who'], x['other'], x['target'], x['left'], x['notes'], x['problems'], len(x['pieces'])) == ('outfit', other, True, None, [], [], [], 8), 'G. the other character\'s outfit: other, nothing for this slot')
text = [code_of(apply, p1, who, free, t) for t in ('', '   ', None, 5, ['x'], 'hello', '0x0DB60FAF 0x5E478C3C', 'SG1-L-AAAA', 'SG9-L-AAAA', 'x' * 40000, osh.encode(who, [], GEN, 0))]
check(text == ['share_empty', 'share_empty', 'share_empty', 'share_empty', 'share_empty', 'share_not_code', 'share_not_code', 'share_checksum', 'share_version', 'share_too_long', 'share_empty_outfit'],
      'G. no code, a broken, newer or too long one, an empty outfit: the reader\'s own refusals', text)
where = [code_of(apply, p1, w, s_, PLAIN[0]) for w, s_ in ((who, None), (who, ''), (who, 'worn'), (who, 5), (who, '9d26590d'), (who, 'ffffffff'), (None, free), ('mandy', free), (2, free))]
check(where == ['bad_request'] * 4 + ['not_offered'] * 2 + ['bad_request'] * 3 and code_of(app.share_apply, 'nope', who, free, PLAIN[0]) == 'bad_slot', 'G. a slot or a character that is none: bad_request, a game slot: not_offered, no such save: bad_slot', where)
junk = []
for i in range(300):                             # a stranger's text: only known refusals, never a traceback
    cut = bytearray(osh.encode(who, mix, '5a23b5d0', 7).encode())
    cut[(i * 37) % len(cut)] = 33 + (i * 61) % 90
    junk.append(code_of(apply, p1, who, free, cut.decode()))
check(not any(c.startswith('EXC') or c == 'outfit_refused' or c == 'not_offered' for c in junk), 'G. 300 damaged codes: only the reader\'s refusals', set(junk))

# ------------------------------------------------------------------------------------------------------------------ H
NOW['p'] = p1
fine = {who: {'slots': {free: {'kits': kits, 'label': GEN}}}}
bad = {who: {'slots': {free: {'kits': kits + [[h8(story), h8(OE.BASE)]], 'label': GEN}}}}
hard = {}
for edit in (fine, bad):
    try:
        hard[id(edit)] = app.outfit_editor_check('T', edit)
    except app.Fail as e:
        hard[id(edit)] = (e.code, e.detail)
check(hard[id(fine)] == {'problems': {who: {free: []}}} and hard[id(bad)][0] == 'outfit_refused' and h8(story) in hard[id(bad)][1] and 'story piece' in hard[id(bad)][1],
      'H. without soft: the answer and the error as before', hard)
check(app.outfit_editor_check('T', fine, True) == {'problems': {who: {free: []}}, 'refused': None}, 'H. soft, a fine outfit: refused is null')
s = app.outfit_editor_check('T', bad, True)
check(s == {'problems': {}, 'refused': {'code': 'story_garment', 'piece': h8(story), 'who': who, 'slot': free, 'text': hard[id(bad)][1]}}, 'H. soft, a piece the character may not have: the code, the piece, the outfit and the same sentence', s)
clash = {who: {'slots': {free: {'kits': kits + [[h8(twin), h8(OE.BASE)]], 'label': GEN}}}}
more = [(app.outfit_editor_check('T', e, True)['refused'], c, g) for e, c, g in (
    (clash, 'slot_clash', h8(twin)), ({who: {'slots': {free: {'kits': kits + [[h8(hides), h8(OE.BASE)]], 'label': GEN}}}}, 'hides_outfit', h8(hides)),
    ({who: {'slots': {free: {'kits': kits}}}}, 'unnamed_outfit', None), ({who: {'slots': {free: {'kits': kits, 'label': GEN}}, 'allowUntested': True}}, 'bad_request', None), ('x', 'bad_request', None))]
check(all(a['code'] == c and a['piece'] == g and a['text'] for a, c, g in more) and more[0][0]['slot'] == free and code_of(app.outfit_editor_check, 'nope', fine, True) == 'bad_slot',
      'H. soft: the second piece at a place is named, a refusal without a piece has none, no such save is still an error', more)

# ------------------------------------------------------------------------------------------------------------------ I
from http.server import ThreadingHTTPServer  # noqa: E402
TMP = tempfile.mkdtemp(prefix='lookcodes-')
srv = None
del app._find_slot
import importlib  # noqa: E402
app = importlib.reload(app)                      # the real slot lookup again
app.log = lambda m: None
try:
    open(os.path.join(TMP, 'SARC0000'), 'wb').write(b1)
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=TMP, user={'id': 'ABCD1234', 'name': 'user'},
                     slots=[{'file': 'sdimg_SAVEDATASARC0000', 'inner': 'SARC0000', 'dir': TMP, 'items': [], 'locked': False, 'modified': False, 'changes': []}])
    srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def post(path, body):
        q = urllib.request.Request('http://127.0.0.1:%d%s' % (srv.server_address[1], path), data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        try:
            with op.open(q, timeout=60) as fh:
                return fh.status, json.loads(fh.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b'{}')

    SL = 'sdimg_SAVEDATASARC0000'
    look = next(k for q, k in LOOKS if q == 1)
    s_, j = post('/api/share_look_code', {'who': 'jason', 'look': look})
    check(s_ == 200 and j['code'] == LOOKS[(1, look)] and j['look'] == look, 'I. POST /api/share_look_code', (s_, j))
    check([post('/api/share_look_code', x) for x in ({'who': 0, 'look': 'p0'}, {'who': 0, 'look': 'x'}, {'look': 'n0'}, {})]
          == [(409, {'error': 'share_unsupported', 'detail': 'body_set'}), (409, {'error': 'bad_request', 'detail': 'look'}), (409, {'error': 'bad_request', 'detail': 'character'}), (409, {'error': 'bad_request', 'detail': 'character'})],
          'I. POST /api/share_look_code: refusals 409 {error, detail}')
    s_, j = post('/api/share_kits_code', {'who': 'lucia', 'kits': kits, 'label': GEN, 'flag': 0})
    check(s_ == 200 and j['code'] == PLAIN[0] and j['length'] == len(j['code']) and post('/api/share_kits_code', {'who': 'lucia', 'kits': []}) == (409, {'error': 'share_empty_outfit', 'detail': ''}), 'I. POST /api/share_kits_code', (s_, j))
    s_, j = post('/api/share_apply', {'slot': SL, 'who': 'lucia', 'outfit': free, 'text': 'look!\n' + COSTUME[0]})
    check(s_ == 200 and j['target']['kits'] == kits + belt and j['target']['allow'] is True and j['problems'] == ['unwritten_garment'], 'I. POST /api/share_apply', (s_, j.get('problems'), j.get('error')))
    check([post('/api/share_apply', dict({'slot': SL, 'who': 'lucia', 'outfit': free, 'text': PLAIN[0]}, **x))[1].get('error') for x in ({'slot': 'nope'}, {'who': 'x'}, {'outfit': None}, {'outfit': '9d26590d'}, {'text': ''}, {'text': 'SG1-L-AAAA'})]
          == ['bad_slot', 'bad_request', 'bad_request', 'not_offered', 'share_empty', 'share_checksum'] and post('/api/share_apply', {'slot': SL, 'who': 'lucia', 'outfit': free, 'text': pack, 'pick': 0})[1]['other'] is True, 'I. POST /api/share_apply: refusals, and pick')
    s_, j = post('/api/outfit_editor_check', {'slot': SL, 'edit': bad, 'soft': True})
    s2, j2 = post('/api/outfit_editor_check', {'slot': SL, 'edit': bad})
    s3, j3 = post('/api/outfit_editor_check', {'slot': SL, 'edit': fine})
    check(s_ == 200 and j['refused']['piece'] == h8(story) and (s2, j2) == (409, {'error': 'outfit_refused', 'detail': j['refused']['text'], 'why': 'story_garment', 'piece': h8(story)}) and (s3, j3) == (200, {'problems': {who: {free: []}}}),
          'I. POST /api/outfit_editor_check: soft answers with the refusal, without it 409 outfit_refused as before, with why and piece (2026-12-16)', (s_, j, s2, j2, s3, j3))
    check(open(os.path.join(TMP, 'SARC0000'), 'rb').read() == b1 and os.listdir(TMP) == ['SARC0000'], 'I. the routes wrote nothing')
finally:
    if srv:
        srv.shutdown()
        srv.server_close()
    shutil.rmtree(TMP, ignore_errors=True)

print('%d passed, %d failed (%.0f s)' % (passed, failed, time.time() - T0))
sys.exit(1 if failed else 0)
