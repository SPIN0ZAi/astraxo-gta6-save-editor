"""2026-12-16 (editor 1.2.7): an honest answer for every clothing code, safe outfits, and clothes by a character's name.

The users' case: NPC codes (Dook's jeans C3EEC7E4) typed into Clothing's search got "Add code", and the game deleted or
replaced the piece. Now (engine/npcindex.py, engine/npcindexdata.py from tools/gen_npc_index.py, Save Garage 1.63.1's NPC pieces
in engine/sgx163 by NotHGM, GPL-3.0, and Kerosene's NPC kit pieces, MIT):

  A  the data: Save Garage's two files copied unchanged (engine/sgx163, SOURCE.txt, counts pinned); the index: counts pinned, no
     catalogue code, no piece of Lucia's or Jason's own game outfits, no child's body, one body a piece (its model's fit, and
     six.mics.dev's rig never says the other), no wearer with a sexual or rude name, no nudist, no child
  B  every one of Save Garage's 5,688 codes looks up (neon_outfits.lookup, both characters, a real save) without an error, and
     a code of the index is 'npc', a catalogue code is what the list says, the rest as before
  C  C3EEC7E4: 'npc', worn by Dook and DWNPLY, Jason's body, no shop, refused npc_not_kept; adding it by code is refused with
     nothing written (apply_changes, money.patch: the save's bytes the same); 9300B144: a player saw it on a PS5 (#312)
  D  a catalogue code and an unknown code as before (an unknown one can still be added: test_clothes_by_code.py writes it)
  E  bodies: lookcodes.body_of says Jason for C3EEC7E4; on Lucia it stays out (stays_out, app._oe_guard with Allow);
     an outfit of NPC pieces only is refused (npc_only_outfit, with Allow too); one NPC piece among Jason's own clothes with
     Allow passes the guard (Trial, as before); a place whose record holds those NPC pieces already keeps them
  F  the search by name: "Dook" finds C3EEC7E4, "Mandy" her G-string 191C995C, "police" police people; two letters, a code,
     "nudist" and "sugar" find nothing; the route answers
  G  on the real saves of this PC (read only): no wardrobe row holds a code of the index (the game keeps none: the reason for
     npc_not_kept), and the lookup of C3EEC7E4 is 'npc' on each
  2026-12-16 (after review): wearer names with 'sexy' inside a word are left out (A8); the pieces real saves hold in Lucia's or
  Jason's saved outfits are named in npcindexdata.OUTFIT_SEEN and their card says so (A11, C9, G4); the try-on costume pieces
  (mascot heads ...) say "players' reports differ", not "nobody reported it" (C8), and do not count for npc_only_outfit (E12);
  the real saves are read only from GTA6SaveEditor/consoles/*/sessions/*/dec and Documents/GTA VI Saves (G)

  python -I -B -X utf8 engine/test_npc_codes_127.py        exit 0 = every check passed
  python -I -B -X utf8 engine/test_npc_codes_127.py --broken   the same on a broken engine: must end with failures (exit 1)
"""
import glob, hashlib, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(errors='replace')
import app, characters, lookcodes as L, money as M, neon_outfits as O, npcindex as N, npcindexdata as ND   # noqa: E402
from sgx import featurelib, gamewardrobeitems, items, outfiteditor as OE                                      # noqa: E402
from sgx163 import npcpiecedata as SGD, npcpieces as SGP                                                     # noqa: E402

if '--broken' in sys.argv:              # a deliberately broken engine: no NPC answer, no npc_not_kept, no npc_only_outfit; must FAIL
    O.npcindex = None
    app._oe_npc_only = lambda *a: None
    print('BROKEN on purpose: neon_outfits without npcindex, app._oe_npc_only switched off', flush=True)
PASS, FAIL = [], []
DATA = os.path.join(os.path.dirname(HERE), 'testdata', 'outfits')
GEN = '%08x' % OE.GENERIC
BASE = '44e21c90'


def check(ok, name, info=''):
    (PASS if ok else FAIL).append(name)
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, '' if ok else '  %s' % (info,)), flush=True)
    return ok


def tag(b):
    return hashlib.sha1(b).hexdigest()[:10]          # a save is named by its hash, never by its path


def refused(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except (M.SaveError, featurelib.FeatureError) as e:
        return str(e) == code
    return False


def guard(b, edit):
    """app._oe_guard's refusal code for an Outfit editor edit, or None when it lets it through."""
    try:
        app._oe_guard(OE, b, edit)
    except featurelib.FeatureError as e:
        return str(e)
    return None


def real_saves():
    """Every distinct decrypted save of this PC that an editor did not send (no mod/ folder; read only). Only the folders that
    hold saves: GTA6SaveEditor/consoles/*/sessions/*/dec and Documents/GTA VI Saves (never the rest of GTA6SaveEditor, never
    config.json, community_login.bin or a .secrets folder)."""
    home = os.path.expanduser('~')
    roots = sorted(glob.glob(os.path.join(home, 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec'))) + [os.path.join(home, 'Documents', 'GTA VI Saves')]
    seen = set()
    for root in roots:
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp or os.sep + 'mod' in dp or dp.endswith('mod'):   # mod/: what an editor sent, not what the game wrote
                continue
            for f in fn:
                if f.lower() in ('config.json', 'community_login.bin'):
                    continue
                p = os.path.join(dp, f)
                try:
                    if os.path.getsize(p) < 100000:
                        continue
                    with open(p, 'rb') as fh:
                        if fh.read(4) != b'JSAV':
                            continue
                        fh.seek(0)
                        b = fh.read()
                except OSError:
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h not in seen:
                    seen.add(h)
                    yield b


# ======================================================================= A. the data
print('A. the data', flush=True)
src = open(os.path.join(HERE, 'sgx163', 'SOURCE.txt'), encoding='utf-8').read()
check('bdf5ee11 Version 1.63.1' in src and 'npcpiecedata.py, npcpieces.py' in src and 'NOTICE-SaveGarage' in src, 'A1 engine/sgx163: Save Garage 1.63.1 (bdf5ee11), its two files, the notice named')
heads = [open(os.path.join(HERE, 'sgx163', f), encoding='utf-8').read().splitlines()[:4] for f in ('npcpieces.py', 'npcpiecedata.py')]
check(all('GPL-3.0' in h[0] and 'Copied unchanged' in h[1] and 'NotHGM' in h[3] for h in heads), 'A2 each copied file says where it is from and that it is unchanged but for its imports')
check(len(SGD.PIECES) == 5688 and len(SGD.PEOPLE) == 1429 and 'COUNTS: 5688 pieces' in SGD.__doc__, 'A3 Save Garage: 5,688 pieces, 1,429 wearers', (len(SGD.PIECES), len(SGD.PEOPLE)))
check(len(ND.PIECES) == 10470 and len(ND.PEOPLE) == 1654 and ND.COUNTS['body'] == {'jason': 5800, 'lucia': 4499, 'other': 171}
      and ND.COUNTS['source'] == {'both': 1042, 'kerosene': 4967, 'save garage': 4461}
      and ND.COUNTS['left'] == {'catalogue': 55, 'child body': 1, 'player outfit': 176} and ND.COUNTS.get('notes') == {'model differs (Save Garage kept)': 26}
      and 'model differs' not in ND.__doc__.split('Left out:')[1].split('Kept')[0], 'A4 the index: counts pinned (the 26 model disagreements are kept, not left out)', ND.COUNTS)
own = {int(x, 16) for x in gamewardrobeitems.GAME_ITEMS} | set(items.ITEMS)
player = {int(g, 16) for o in OE.D.OUTFITS for g, _ in o['kits']}
check(not [c for c in ND.PIECES if int(c, 16) in own], 'A5 no code of the index is one the player can own (catalogue, the game\'s item list)')
check(not [c for c in ND.PIECES if int(c, 16) in player], 'A6 no code of the index is a piece of Lucia\'s or Jason\'s own game outfits')
two = []
for c, (model, group, kind, body, ix, more, srcbits) in ND.PIECES.items():
    fit = model.split('_')[1] if model.count('_') >= 2 else ''
    want = {'fr1': 'lucia', 'mr1': 'jason'}.get(fit, 'other' if fit else None)
    k = O.known_ids().get(int(c, 16))
    if (fit and body != want) or body not in ('lucia', 'jason', 'other', '') or fit in ('mc1', 'fc1', 'mk1', 'mi1', 'msk1') \
            or (k and body in ('lucia', 'jason') and {'lucia': 'fr1', 'jason': 'mr1'}[body] != k[1]) \
            or group not in ('tops', 'bottoms', 'full', 'feet', 'acc', 'under', 'other') or not kind or srcbits not in (1, 2, 3):
        two.append(c)
check(not two, 'A7 one body a piece: its model\'s fit (fr1 Lucia, mr1 Jason, other), never a child\'s, six.mics.dev never says the other one', two[:5])
bad = [n for n in ND.PEOPLE if characters._NOT.search(n) or re.search(r'nudist|sugar ?baby|strip ?club|sexy(?!y\b)|\bkid\b|child|toddler', n, re.I)]
check(not bad and len(set(n.casefold() for n in ND.PEOPLE)) == len(ND.PEOPLE), 'A8 no wearer with a sexual or rude name, no nudist, no child; each name once', bad[:5])
check(all(0 <= i < len(ND.PEOPLE) for p in ND.PIECES.values() for i in p[4]) and all(p[5] >= 0 for p in ND.PIECES.values()), 'A9 every wearer index points into PEOPLE')
data = open(os.path.join(HERE, 'npcindexdata.py'), encoding='utf-8').read()
SEEN = getattr(ND, 'OUTFIT_SEEN', None)
check(SEEN == {'1aca4373': 'jason', '32502521': 'jason', '8820ed70': 'lucia', '95abba1e': 'jason', 'aaf13f8a': 'jason', 'c016cb2f': 'jason', 'c47b3fa4': 'jason'}
      and all(ND.PIECES[c][3] == w for c, w in SEEN.items()), 'A11 the 7 pieces real saves hold in saved outfits: pinned, in the index, each with that character\'s body', SEEN)
check('MIT License' in data and 'Copyright (c) 2026 ACDevkit and the Kerosene contributors' in data and 'Based on Save Garage by NotHGM' in data,
      'A10 the index keeps Kerosene\'s MIT notice and Save Garage\'s credit')

# ======================================================================= B. every Save Garage code looks up
print('B. every Save Garage code looks up', flush=True)
saves = sorted(glob.glob(os.path.join(DATA, '*.dat')))
check(len(saves) == 12, 'B0 the 12 test saves are here', len(saves))
b0 = open(saves[0], 'rb').read()
# a test-only speed-up: the save and both characters' lists are read once (lookup reads them for every code: 0.1 s each)
_load, _gc, _closet, _slots = M._load, O.garment_catalog, O._closet, O.custom_slots
memo = {}


def once(key, fn, *a):
    if key not in memo:
        memo[key] = fn(*a)
    return memo[key]


M._load = lambda b: once(('load', id(b)), _load, b)
O.garment_catalog = lambda nth: once(('gc', nth), _gc, nth)
O._closet = lambda inv, nth: once(('cl', nth), _closet, inv, nth)
O.custom_slots = lambda: once('slots', _slots)
errors, states, wrong = [], {}, []
try:
    cat = {n: {g['item'] for g in O.garment_catalog(n)} for n in (0, 1)}
    for code in SGD.PIECES:
        for n in (0, 1):
            try:
                r = O.lookup(b0, n, '0x' + code.upper())
            except Exception as e:          # noqa: BLE001 - the check is that none is raised
                errors.append((code, n, repr(e)))
                continue
            states[r['state']] = states.get(r['state'], 0) + 1
            it = int(code, 16)
            # 'dropped' (a PS5 deleted it after a load: Save Garage's garmentdrops) is said first, as before: it is the stronger fact
            if (code in ND.PIECES and r['state'] not in ('npc', 'dropped') and it not in cat[n] | cat[1 - n]) or (r['state'] == 'npc' and code not in ND.PIECES) \
                    or (it in cat[n] and r['state'] not in ('catalog', 'owned')) or r['item'] != code:
                wrong.append((code, n, r['state']))
finally:
    M._load, O.garment_catalog, O._closet, O.custom_slots = _load, _gc, _closet, _slots
check(not errors and sum(states.values()) == 2 * 5688, 'B1 every one of the 5,688 codes looks up, for Lucia and for Jason, without an error', errors[:3])
drop = set(O.catalog().get('dropped', ()))
check(not wrong and states.get('npc', 0) == 2 * len([c for c in SGD.PIECES if c in ND.PIECES and int(c, 16) not in drop]),
      'B2 a code of the index is npc (one the PS5 deletes after a load: dropped, as before), a catalogue code what the list says', (wrong[:5], states))
print('   states:', states, flush=True)

# ======================================================================= C. Dook's jeans and the gilet
print('C. C3EEC7E4 and 9300B144', flush=True)
r = O.lookup(b0, 0, 'C3EEC7E4')
check(r['state'] == 'npc' and r['by'] == ['Dook', 'DWNPLY'] and r['made'] == 'Jason' and r['model'] == 'pantsjeans_mr1_006' and r['group'] == 'bottoms'
      and r['shop'] is False and r['refused'] == 'npc_not_kept' and r['console'] is None and r['name'] == 'Jeans', 'C1 C3EEC7E4 on Lucia: npc, Dook and DWNPLY, Jason\'s body, jeans, no shop, refused, nobody reported it', r)
check(O.lookup(b0, 1, '0xc3eec7e4')['state'] == 'npc', 'C2 ... and on Jason too (a wardrobe row is never kept)')
g = O.lookup(b0, 1, '9300B144')
check(g['state'] == 'npc' and g['console'] == {'seen': 'shown', 'platform': 'PS5', 'ref': 'GitHub #312'} and g['by'] == ['Delights Bouncer'], 'C3 9300B144: a player saw it show on a PS5 (#312)', g)
check(N.info('4c172372')['console']['seen'] == 'not_shown', 'C4 4C172372 (the same gilet, another colour): nothing showed on a PS5')
mh = O.lookup(b0, 1, 'C69879C5')
check(mh['state'] == 'npc' and mh['console'] is None and mh.get('tryon') is True and N.info('c69879c5').get('tryon') and not N.info('c3eec7e4').get('tryon')
      and not r.get('tryon') and len([c for c in ND.PIECES if N.info(c).get('tryon')]) == 147, 'C8 the orange mascot head C69879C5: npc, a try-on costume piece (players\' reports differ); Dook\'s jeans not; 147 such pieces', mh)
sc = O.lookup(b0, 0, '8820ed70')
check(sc['state'] == 'npc' and sc.get('outfitSeen') == 'Lucia' and sc['refused'] == 'npc_not_kept' and 'outfitSeen' in r and r['outfitSeen'] is None, 'C9 the cap 8820ED70: real saves hold it in Lucia\'s saved outfits (outfitSeen), still no wardrobe row', sc)
TOPS = next(s['slot'] for s in O.custom_slots() if s['group'] == 'Tops')
BOTTOMS = next(s['slot'] for s in O.custom_slots() if s['group'] == 'Bottoms')
done = 0
for path in saves[:6]:
    b = open(path, 'rb').read()
    ents, secs, gaps, head, tail = M._load(b)
    rows = {(x['src'], x['inv']): x for x in O.unlock_rows(ents, secs)}
    for n in (0, 1):
        row = rows.get(('garment', n))
        if row is None:
            continue
        for custom in ([['c3eec7e4', BOTTOMS]], [['93338372', TOPS], ['c3eec7e4', BOTTOMS]], [['9300b144', TOPS]]):
            ch = {'src': 'garment', 'inv': n, 'idx': 0, 'value': row['value'], 'newValue': row['value'] + len(custom), 'custom': custom}
            s3 = list(secs)
            check(refused('npc_not_kept', O.apply_changes, ents, s3, [ch], []) and s3 == secs, 'C5 adding %s by code is refused, nothing written (%s, %s)' % ('+'.join(x[0] for x in custom), tag(b), 'LJ'[n]))
            try:
                out, _log = M.patch(b, [ch], policy={'garments': True})
                same = out == b
            except M.SaveError as e:
                same = str(e) == 'npc_not_kept'
            check(same, 'C6 ... through money.patch too: refused, the save the same (%s, %s)' % (tag(b), 'LJ'[n]))
        done += 1
check(done >= 6, 'C7 tried on at least 6 characters of the test saves', done)

# ======================================================================= D. as before
print('D. as before', flush=True)
own0 = {x['item'] for x in O.garments(b0, 0)['rows'] if x['where'] == 'wardrobe'}
piece = next(x for x in O.garment_catalog(0) if x['item'] not in own0)
lk = O.lookup(b0, 0, '%08x' % piece['item'])
check(lk['state'] == 'catalog' and lk['i'] == piece['i'], 'D1 a catalogue code: catalog, with its index, as before')
check(O.lookup(b0, 0, '93338372')['state'] == 'unknown' and not N.is_npc(0x93338372), 'D2 a code no list knows: unknown (Add code stays)')
k = next(h for h, v in O.known_ids().items() if h != -1 and not N.is_npc(h) and h not in cat[0] | cat[1] and v[1] == 'fr1')
check(O.lookup(b0, 0, '%08x' % k)['state'] == 'known', 'D3 a six.mics.dev code no NPC list has: known, as before')
check(O.lookup(b0, 0, 'Dook') is None, 'D4 text that is no code: None')

# ======================================================================= E. bodies and outfits
print('E. bodies and outfits', flush=True)
check(L.body_of(0xc3eec7e4) == 'jason' and L.body_of(0x191c995c) == 'lucia' and all(L.body_of(int(c, 16)) is None for c in ('f3566a4d', '2a7b538b')),
      'E1 body_of: C3EEC7E4 Jason\'s, Mandy\'s G-string Lucia\'s, the pieces the game put on both still neither')
check(all(L.body_of(int(g, 16)) in (None, o['who']) for o in OE.D.OUTFITS for g, _ in o['kits']), 'E2 no piece of a game outfit gets the other character\'s body')
check(L.stays_out('lucia', None, set(), 0xc3eec7e4) == 'not_compatible' and L.stays_out('jason', None, set(), 0xc3eec7e4) is None,
      'E3 stays_out: C3EEC7E4 never goes to Lucia, Jason may have it')


def free_slot(c):
    worn = c['current']['slot']
    return next(s['slot'] for s in c['slots'] if s['empty'] and s['listed'] and s['slot'] != worn)


def own_pieces(c, b, nth, k):
    """k owned catalogue pieces of the character at different wardrobe places, each in a state the save shows for it."""
    ev = L._evidence(b, OE.WHO[nth])
    out, at = [], set()
    for g in sorted(ev.owned):
        st = sorted(ev.states.get(g, ()))
        sl = OE.equip._kit_slot(g, ev.rowmap)
        if g in items.ITEMS and st and sl is not None and sl not in at and L.body_of(g) in (None, OE.WHO[nth]) and not N.is_npc(g):
            out.append(['%08x' % g, '%08x' % st[0]])
            at.add(sl)
        if len(out) == k:
            break
    return out


tried = 0
for path in saves:
    b = open(path, 'rb').read()
    rd = OE.read(b)
    J, Lu = rd['characters'][1], rd['characters'][0]
    if J.get('problem') or Lu.get('problem'):
        continue
    try:
        sj, sl = free_slot(J), free_slot(Lu)
    except StopIteration:
        continue
    mine = own_pieces(J, b, 1, 2)
    if len(mine) < 2:
        continue
    ed = lambda who, si, kits, allow: {who: {'slots': {si: dict({'kits': kits, 'label': GEN, 'flag': 0}, **({'allowUnwritten': True} if allow else {}))}}}
    t = tag(b)
    check(guard(b, ed('lucia', sl, [['c3eec7e4', BASE]] + own_pieces(Lu, b, 0, 1), True)) == 'not_compatible', 'E4 C3EEC7E4 in Lucia\'s outfit, with Allow: not_compatible (%s)' % t)
    for allow in (False, True):
        check(guard(b, ed('jason', sj, [['c3eec7e4', BASE], ['6c1832c8', BASE]], allow)) == 'npc_only_outfit',
              'E5 Jason\'s outfit of Dook\'s jeans and jacket only: npc_only_outfit%s (%s)' % (' with Allow' if allow else '', t))
    mixed = mine + [['c3eec7e4', BASE]]
    g1 = guard(b, ed('jason', sj, mixed, True))
    probs = OE.check(b, ed('jason', sj, mixed, True))['jason'][sj] if g1 is None else None
    check(g1 is None and probs is not None and 'unwritten_garment' in probs, 'E6 one NPC piece among Jason\'s own clothes, with Allow: passes the guard, the Outfit editor marks it unwritten (Trial) (%s)' % t, (g1, probs))
    check(guard(b, ed('jason', sj, mixed, False)) is None and refused('unverified_garment', OE.check, b, ed('jason', sj, mixed, False)),
          'E7 ... without Allow the Outfit editor refuses it itself, as before (%s)' % t)
    # a place whose record holds NPC pieces only already (written here around the guard) keeps them; a new NPC piece does not go in
    only = [['c3eec7e4', BASE], ['6c1832c8', BASE]]
    nb, _ = OE.apply(b, ed('jason', sj, only, True))
    check(guard(nb, ed('jason', sj, only, True)) is None and guard(nb, ed('jason', sj, only[:1], True)) is None
          and guard(nb, ed('jason', sj, only + [['ac629c44', BASE]], True)) == 'npc_only_outfit', 'E8 a place already holding those NPC pieces keeps them (or fewer); one more is refused (%s)' % t)
    check(guard(b, ed('jason', sj, [], False)) is None, 'E9 emptying a place is never refused (%s)' % t)
    tr = [['c69879c5', BASE], ['408405aa', BASE]]
    check(all(N.is_npc(int(c, 16)) and not getattr(N, 'outfit_npc', N.is_npc)(int(c, 16)) for c, _ in tr) and guard(b, ed('jason', sj, tr, True)) != 'npc_only_outfit'
          and O._allow_refusal(1, None, None, None, None, [(int(c, 16), 0) for c, _ in tr], [('unowned_garment', ())]) == 'no_wardrobe'
          and O._allow_refusal(1, None, None, None, None, [(0xc3eec7e4, 0), (0x6c1832c8, 0)], [('unowned_garment', ())]) == 'npc_only_outfit',
          'E12 an outfit of try-on costume pieces only (orange mascot head and suit): not npc_only_outfit, they keep their try-on path (%s)' % t)
    tried += 1
    if tried >= 3:
        break
check(tried >= 3, 'E10 tried on 3 test saves', tried)
check(app.OE_SAY.get('npc_only_outfit', '').startswith('every piece of this outfit') and 'Mix in your own clothes' in app.OE_SAY['npc_only_outfit'], 'E11 the refusal has its sentence')

# ======================================================================= F. the search by name
print('F. the search by name', flush=True)
f = N.find('Dook')
dook = next((p for p in f['people'] if p['name'] == 'Dook'), None)
check(dook and 'c3eec7e4' in [x['id'] for x in dook['pieces']] and '4928ba55' in [x['id'] for x in dook['pieces']] and dook['count'] == len(dook['pieces']) >= 15,
      'F1 "Dook": his pieces, the jeans C3EEC7E4 and 4928BA55 among them', dook and [x['id'] for x in dook['pieces']])
m = N.find('mandy')
check(any(p['name'] == 'Mandy' and '191c995c' in [x['id'] for x in p['pieces']] for p in m['people']), 'F2 "mandy": her G-string 191C995C')
po = N.find('police')
check(len(po['people']) == N.FIND_MAX and po['more'] > 0 and all('police' in p['name'].lower() for p in po['people']), 'F3 "police": 12 police people, "more" for the rest', (len(po['people']), po['more']))
check(N.find('do') is None and N.find('c3eec7e4') is None and N.find('nudist')['people'] == [] and N.find('sugar')['people'] == [] and N.find('x' * 61) is None,
      'F4 two letters, a code or 61 letters: no search; "nudist", "sugar": nothing')
check(sum(len(p['pieces']) for p in N.find('a b c')['people'] or []) <= N.PIECES_MAX, 'F5 a search never returns more than %d pieces' % N.PIECES_MAX)
ans = app.npc_pieces({'who': 'Dook'})
check(isinstance(ans, dict) and 'result' in ans and (ans['result'] is None or any(p['name'] == 'Dook' for p in ans['result']['people'])), 'F6 the route answers (None when clothes by code are off in this build)', str(ans)[:200])
check(app.npc_pieces({'who': 5}) == {'result': None} or app.npc_pieces({'who': 5})['result'] is None, 'F7 the route takes only text')

# ======================================================================= G. the real saves of this PC
print('G. the real saves of this PC (read only)', flush=True)
n_saves = n_rows = 0
bad_rows, bad_look, in_outfit, only_npc = [], [], {}, []
for b in real_saves():
    try:
        g0 = O.garments(b, 0)['rows']
        g1 = O.garments(b, 1)['rows']
    except Exception:                    # noqa: BLE001 - a save not laid out as known: not counted
        continue
    n_saves += 1
    for rows in (g0, g1):
        for x in rows:
            n_rows += 1
            if N.is_npc(x['item']):
                bad_rows.append((tag(b), '%08x' % x['item']))
    try:
        chars = OE.read(b)['characters']
    except Exception:                    # noqa: BLE001 - the Outfit editor can not read it: no outfit checked
        chars = []
    for c in chars:
        if c.get('problem'):
            continue
        for sl in c['slots']:
            ks = [str(k['id']).lower() for k in sl.get('kits') or []]
            for k in ks:
                if N.is_npc(int(k, 16)):
                    in_outfit.setdefault((c['key'], k), set()).add(tag(b))
            if ks and all(getattr(N, 'outfit_npc', N.is_npc)(int(k, 16)) for k in ks):
                only_npc.append((tag(b), c['key']))
    if n_saves % 25 == 1:
        try:
            if O.lookup(b, 0, 'c3eec7e4')['state'] not in ('npc', 'layout'):
                bad_look.append(tag(b))
        except Exception as e:           # noqa: BLE001
            bad_look.append((tag(b), repr(e)))
check(n_saves >= 50, 'G1 real saves read: %d' % n_saves)
check(not bad_rows, 'G2 no clothing row of %d (%d saves) holds a code of the index: the game keeps none' % (n_rows, n_saves), bad_rows[:5])
check(not bad_look, 'G3 C3EEC7E4 looks up as npc on every 25th real save', bad_look[:3])
odd = sorted((w, k, len(v)) for (w, k), v in in_outfit.items() if (SEEN or {}).get(k) != w)
check(not odd and not only_npc, 'G4 every piece of the index in a saved outfit of the real saves is named in OUTFIT_SEEN for that character (%d pieces); no saved outfit is made only of NPC pieces' % len(in_outfit), (odd[:8], only_npc[:3]))

print('%d passed, %d failed' % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
