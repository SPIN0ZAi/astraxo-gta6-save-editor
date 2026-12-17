"""2026-12-11 the new Outfit editor's data (Trial): engine/outfit_builder.py and the keys POST /api/outfit_studio got from it.

Runs on the decrypted saves on this PC (found as engine/test_outfit_studio.py finds them, read into memory only, nothing is
written; a scratch copy for the app's slot lookup lives in a temporary folder and is deleted):
  A. every key of the contract, small types, and everything outfit_studio.studio gives stays as it was;
  B. tiles: each colour in one tile only, each piece outfit_studio offers is in one with the same state, why and flags, a
     tile's category and sub category are in the lists, the 11 categories' counts add up, names are the studio's names;
  C. nothing added is writable that the Outfit editor refuses: why of every colour of one save a character, and of a sample on
     the others, is the Outfit editor's own answer (app.outfit_editor_check of an outfit with just that piece, and the engine's
     own Evidence for why not); no piece the PS5 drops or that hides the outfit, no unowned story piece or hideout watch
     without a reason; 'allow' is right (with allowUnwritten the engine's check passes it, without it refuses it);
  D. all 11 outfits in the save's order with the engine's kits, name, flag and lock; what is worn now; the bare look; the space;
  E. every piece of every outfit, of now, bare and the looks is in tiles or pieces; the tips name only those;
     The ways of wearing a piece: the engine's own list of them, and the Outfit editor takes each way offered for a piece;
  F. the app route gives the module's data, the first answer for a save takes well under a second, a later one is fast, small JSON;
  G. the categories of well known clothes (Save Garage's rules, and the names that say more), no code in a tile's name or
     colour, the try-on pieces, one tile for a style whose colours have no model name, and the page's demo data has the same keys.
  H. (2026-12-12) on fixed saves of testdata/outfits, not the saves of this PC: a colour a save keeps at another wardrobe
     slot than its style's others (the armour vest in a locker) is a tile of its own at that slot, and every tile's
     colours are at the tile's slot (the B check, and the engine's own slot of each colour); which colours keep the key.
python -I engine/test_outfit_builder.py
"""
import collections
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

passed = failed = 0


def check(ok, name, info=''):
    global passed, failed
    if ok:
        passed += 1
        print('PASS', name)
    else:
        failed += 1
        print('FAIL', name, info)


def saves(limit):
    """engine/test_outfit_studio.py's own finder, taken from its source (that file runs its tests when it is imported)."""
    import hashlib
    src = Path(HERE, 'test_outfit_studio.py').read_text('utf-8')
    ns = {'os': os, 'hashlib': hashlib, 'Path': Path}
    exec(src[src.index('def saves(limit):'):src.index('t0 = time.time()')], ns)
    return ns['saves'](limit)


t0 = time.time()
import app
import money
import neon_outfits
import outfit_builder as B
import outfit_studio as ST
from sgx import equip, garmentdrops, items, tryonpieces
from sgx import outfiteditor as OE

pool = saves(160)
good, early = [], []
for b in pool:
    try:
        ents, secs, *_ = money._load(b)
        locks = money.stall_lock(ents, secs)
        if any(c['problem'] for c in OE.read(b)['characters']):
            continue
    except Exception:                             # noqa: BLE001 - a save money cannot read is not one to test with
        continue
    (early if any(locks.values()) else good).append(b)
    if len(good) >= 4 and len(early) >= 2:
        break
sample = good[:4] + early[:2]
check(len(sample) >= 3 and early, 'saves on this PC to test with (one before Thrillbillies among them)', (len(good), len(early)))

KEYS0 = {'cats', 'subs', 'tiles', 'outfits', 'now', 'pieces', 'bare', 'tips', 'space', 'states', 'ways'}
KEYS = KEYS0 | {'collections', 'fit'}            # 2026-12-16 Outfit Studio 2 (test_outfit_catalog.py tests them)
FLAGS = {'code', 'pic', 'guess', 'owned', 'worn', 'story', 'watch', 'trial', 'sg', 'allow', 'name', 'lay', 'proof'}
CODES = {None, 'unknown_state', 'unverified_garment', 'unowned_garment', 'hides_outfit', 'garment_dropped', 'story_garment', 'stall_locked', 'hideout_watch'}
DROPPED = {'%08x' % g for g in garmentdrops.DROPPED}
OUTFIT = 'cbe62f7c'
rnd = random.Random(1157)
tmp = tempfile.mkdtemp(prefix='osb-test-')
real_find, real_log = app._find_slot, app.log
fresh, cached, size, checked, allowed, guarded, added, reasons = [], [], 0, 0, 0, 0, {}, collections.Counter()
B.static(0), B.static(1)                          # once for the app's whole run; the save's own part is timed below
try:
    app.log = lambda m: None
    for si, b in enumerate(sample):
        p = os.path.join(tmp, 'save%d.dat' % si)
        Path(p).write_bytes(b)
        app._find_slot = lambda n, p=p: {'base': p} if n == 'OSB-test' else None
        r0 = OE.read(b)
        for nth, who in enumerate(B.WHO):
            at, c, n = 'save %d %s' % (si, who), r0['characters'][nth], collections.Counter()
            ST._CACHE.clear(), B._CACHE.clear()
            t1 = time.time()
            d = app.outfit_studio_read('OSB-test', nth)
            fresh.append(time.time() - t1)
            t1 = time.time()
            again = app.outfit_studio_read('OSB-test', nth)
            cached.append(time.time() - t1)
            raw = json.dumps({k: d[k] for k in KEYS}, ensure_ascii=False, separators=(',', ':'))      # as the route sends it
            size = max(size, len(raw))
            # A
            old = ST.studio(b, nth)
            check(KEYS <= set(d) and {k: d[k] for k in old} == old and not KEYS & set(old), 'A. %s: the new keys are there, every key of before is unchanged' % at, sorted(d))
            check(again == d == dict(old, **B.build(b, nth)), 'F. %s: the route gives the module\'s data, from the cache too' % at)
            # B
            vs = {v['id']: (t, v) for t in d['tiles'] for v in t['v']}
            check(len(vs) == sum(len(t['v']) for t in d['tiles']) and len({t['k'] for t in d['tiles']}) == len(d['tiles']) and all(t['v'] for t in d['tiles']),
                  'B. %s: %d colours in %d tiles, each in one tile only' % (at, len(vs), len(d['tiles'])))
            # 2026-12-16 (Outfit Studio 2, fit audit): a piece made on the other body's model the character neither owns nor
            # wears here (Lucia's nine piercings of Jason's model) is no tile any more, though today's list has it
            gone9 = {h for h in B.static(nth)['other'] if h not in c['owned']}
            bad = [v['id'] for m in old['models'] for v in m['v'] if v['id'] not in gone9 and v['id'] not in vs
                   or v['id'] in vs and (any(vs[v['id']][1].get(k) != v[k] for k in ('state', 'why'))
                                         or any(bool(vs[v['id']][1].get(k)) != v[k] for k in ('owned', 'story', 'watch'))
                                         or bool(vs[v['id']][1].get('trial')) != (v['trial'] or v['id'] in B.TWO_SLOTS))]   # two slots: Trial
            check(not bad, 'B. %s: all %d pieces of today are in a tile with the same state, why and flags' % (at, sum(len(m['v']) for m in old['models'])), bad[:5])
            gone = set(tryonpieces.NOT_SHOWN.get(who) or ())                  # 1.57.0: no longer offered, the game drops them
            check(not gone & set(vs), 'B. %s: none of the %d pieces Save Garage 1.57.0 no longer offers is offered' % (at, len(gone)), sorted(gone & set(vs)))
            cats, subs = [x['id'] for x in d['cats']], {k: [x['id'] for x in v] for k, v in d['subs'].items()}
            bad = [(t['k'], t['cat'], t['sub']) for t in d['tiles'] if t['cat'] not in cats or t['cat'] == 'npc' or t['sub'] not in subs.get(t['cat'], ['more'])]
            check(not bad and cats[-1] == 'npc' and len(set(cats)) == 10, 'B. %s: every tile\'s category and sub category are in the lists' % at, bad[:5])
            for t in d['tiles']:
                n[t['cat']] += len(t['v'])
            empty = [(k, s) for k, xs in subs.items() for s in xs if not any(t['cat'] == k and t['sub'] == s for t in d['tiles'])]
            check(sum(n.values()) == len(vs) and not empty and all(n[k] for k in cats[:-1]) and any(t.get('npc') for t in d['tiles']),
                  'B. %s: the categories add up to all colours, none and no sub category is empty' % at, (dict(n), empty))
            bad = [(t['k'], v['id']) for t in d['tiles'] for v in t['v'] if set(v) - FLAGS != {'id', 'state', 'tone', 'rgb', 'why'} or v['why'] not in CODES
                   or not (v['rgb'] is None or len(v['rgb']) == 7 and v['rgb'][0] == '#') or any(not v[k] for k in FLAGS & set(v)) or len(v['id'] + v['state']) != 16]
            check(not bad, 'B. %s: every colour has id, state, tone, rgb and why, its flags only when they say something' % at, bad[:5])
            bad = [t['k'] for t in d['tiles'] if t.get('pic') and any('pic' in v for v in t['v']) or not t.get('pic') and t['v'][0].get('pic') and len({v.get('pic') for v in t['v']}) == 1]
            check(not bad and any(t.get('pic') for t in d['tiles']) and any('pic' in v for t in d['tiles'] for v in t['v']), 'B. %s: a picture all colours of a style share stands on the style once, others on their colour' % at, bad[:5])
            words = lambda x: set(re.findall(r'\w+', x.lower()))      # 2026-12-13: a costume colour's own name, only where it says more
            bad = [(t['name'], v['id'], v['name']) for t in d['tiles'] for v in t['v'] if 'name' in v
                   and (not v.get('allow') or not words(v['name']) - words(t['name']) or re.search(r'[0-9a-f]{8}', v['name']) or v['name'].count('(') != v['name'].count(')'))]
            check(not bad, 'B. %s: only a costume colour has a name of its own, one that says more than its style\'s' % at, bad[:5])
            names = {v['id']: B._name(v['name']) for m in old['models'] for v in m['v']}     # each piece's own name of today, less its colour
            same = sum(names[h] == vs[h][0]['name'] for h in names if h in vs)
            check(same >= 0.98 * len(names), 'B. %s: the tiles have the names the pieces have today (%d of %d)' % (at, same, len(names)),
                  [(names[h], vs[h][0]['name']) for h in names if h in vs and names[h] != vs[h][0]['name']][:8])
            bad = [(t['k'], t['slot']) for t in d['tiles'] if t['slot'] and not t.get('slotGuess')
                   and {m['slot'] for m in old['models'] for v in m['v'] if vs.get(v['id'], (None,))[0] is t} - {t['slot']}]
            check(not bad, 'B. %s: a tile\'s slot is the slot of its pieces' % at, bad[:5])
            added[who] = (len(vs) - len(names), len(vs))
            # C
            s = ST.fl.Save(b)
            ev = OE._Evidence(s.text(OE.SEC), s.text(ST.sgmoney.SEC_INV), who)
            slot = next(x['slot'] for x in d['slots'] if x['empty'] or x is d['slots'][-1])
            held = {k['id'] for x in c['slots'] if x['slot'] == slot for k in x['kits']}
            bad = []
            for h, (t, v) in vs.items():
                own = ev.garment(int(h, 16), int(v['state'], 16))
                reasons[v['why']] += 1
                if v['why'] in ('story_garment', 'stall_locked'):
                    ok = int(h, 16) in money.STORY_GARMENTS and h not in c['owned']
                elif v['why'] == 'hideout_watch':
                    ok = int(h, 16) in money.LUXURY_WATCHES and h not in c['owned']
                elif v['why'] == 'garment_dropped':
                    ok = h in DROPPED
                elif v['why'] == 'hides_outfit' and own != ['hides_outfit']:
                    # 2026-12-13 (Trial, costume pieces): Save Garage's check would let it in with allowUnwritten, our own
                    # (app._oe_guard) does not: only an owner can wear it, and the character does not own it
                    one = {who: {'slots': {slot: {'kits': [[h, v['state']]], 'label': OUTFIT, 'allowUnwritten': True}}}}
                    try:
                        app._oe_guard(OE, b, one)
                        says = None
                    except app._oe()[1] as e:        # SaveError
                        says = str(e)
                    ok = own[:1] in (['unowned_garment'], ['unverified_garment']) and h not in c['owned'] \
                        and neon_outfits.owner_only(int(h, 16), nth) and says == 'hides_outfit' \
                        and ev.garment(int(h, 16), int(v['state'], 16), allow=True) == ['unwritten_garment']
                    guarded += 1
                else:
                    ok = v['why'] == (own[0] if own else None)
                if not ok or not v['why'] and (h in DROPPED or h not in c['owned'] and int(h, 16) in money.STORY_GARMENTS | set(money.LUXURY_WATCHES)):
                    bad.append((h, v['why'], own))
            check(not bad, 'C. %s: why of all %d colours is the Outfit editor\'s own reason' % (at, len(vs)), bad[:5])
            bad, new = [], [h for h in vs if h not in names]
            for h in rnd.sample(new, min(150, len(new))) + rnd.sample(sorted(vs), 100):
                v = vs[h][1]
                if h in held:
                    continue
                one = {who: {'slots': {slot: {'kits': [[h, v['state']]], 'label': OUTFIT}}}}
                try:
                    got = app.outfit_editor_check('OSB-test', one)['problems'][who][slot]
                    got = got[0] if got else None
                except app.Fail as e:
                    got = 'refused'
                if got != v['why'] and not (got == 'refused' and v['why'] and v['why'] != 'unknown_state') and v['why'] != 'garment_dropped' \
                        and not (v['why'] == 'unowned_garment' and frozenset([int(h, 16)]) in ev.whole_kits):
                    bad.append((h, v['why'], got))
                if v['why'] in ('unowned_garment', 'unverified_garment'):
                    one[who]['slots'][slot]['allowUnwritten'] = True
                    try:
                        got = OE.check(b, one)[who][slot]
                    except Exception as e:        # noqa: BLE001 - the engine's refusal
                        got = [str(e)]
                    if bool(v.get('allow')) != (got == ['unwritten_garment']) and h not in DROPPED and not (got == [] and frozenset([int(h, 16)]) in ev.whole_kits):   # one piece that is a whole game outfit
                        bad.append((h, 'allow', v.get('allow'), got))
                    allowed += bool(v.get('allow'))
                checked += 1
            check(not bad, 'C. %s: the Outfit editor\'s check of the piece alone (app) says the same for a sample' % at, bad[:5])
            st, bad = [x['id'] for x in d['states']], []
            ways = {h: w for h, w in d['ways'].items() if len(w) < 2 or len(set(w)) != len(w) or not set(w) <= set(st) or h not in vs and h not in d['pieces']}
            check(not ways and st[0] == '44e21c90' and len(set(st)) == len(st) and {x['hash'] for x in c['states']} <= set(st)
                  and not [x for x in d['states'] if x['name'] is not None and not x['name'][:1].isupper()], 'E. %s: the ways of wearing' % at, (ways, d['states']))
            missed = [h for h, (t, v) in vs.items() if not v['why'] and len(c['shown'].get(h, [])) > 1 and not set(c['shown'][h]) <= set(d['ways'].get(h, []))]
            can = [h for h in d['ways'] if h in vs and not vs[h][1]['why'] and h not in held]
            for h in rnd.sample(can, min(40, len(can))):
                if vs[h][1]['state'] not in d['ways'][h]:
                    bad.append((h, 'its usual way is not among them'))
                for w in d['ways'][h]:
                    got = app.outfit_editor_check('OSB-test', {who: {'slots': {slot: {'kits': [[h, w]], 'label': OUTFIT}}}})['problems'][who][slot]
                    if got:
                        bad.append((h, w, got))
            check(not bad and not missed, 'E. %s: the Outfit editor takes every way offered (%d pieces with more than one)' % (at, len(d['ways'])), (bad[:5], missed[:5]))
            check(not [h for h in vs if h in DROPPED and vs[h][1].get('allow') and int(h, 16) not in tryonpieces.DROPPED_OK],
                  'C. %s: no piece the PS5 drops has allow (but the masks Save Garage lets through)' % at)
            # D
            o = d['outfits']
            want = [(x['slot'], i + 1, x['labelName'], x['label'], x['flag'], [[k['id'], k['state']] for k in x['kits']], x['listed'], not x['kits'],
                     'worn' if x['slot'] == c['current']['slot'] else 'unknown' if x['unknown'] else None) for i, x in enumerate(c['slots'])]
            check(len(o) == 11 and want == [tuple(x[k] for k in ('slot', 'pos', 'name', 'label', 'flag', 'kits', 'listed', 'empty', 'lock')) for x in o]
                  and [x['slot'] for x in o if not x['listed']] == ['a1205245'] and all(x['worn'] == (x['lock'] == 'worn') for x in o),
                  'D. %s: all 11 outfits in the save\'s order, as the engine reads them' % at)
            check({k: x for k, x in d['now'].items() if k != 'loose'} == {'slot': c['current']['slot'], 'kits': [[k['id'], k['state']] for k in c['current']['kits']],
                               'over': [{'id': h, 'off': h in c['current']['takeOff']} for h in c['current']['wornElsewhere']]}, 'D. %s: what is worn now' % at)
            check(d['bare'] == dict(OE.BARE[who], flag=0), 'D. %s: the game\'s bare look' % at, d['bare'])
            sp = d['space']
            check(sp['bytes'] == len(b) and sp['outfits'] == {'used': sum(bool(x['kits']) for x in c['slots'] if x['listed']), 'max': 10}
                  and sp['clothes'] and sp['clothes']['owned'] == len(c['owned']) <= sp['clothes']['used'] <= sp['clothes']['max'] and sp['clothes']['usual'] == 5492,
                  'D. %s: the space' % at, sp)
            # E
            need = {k[0] for x in o + [d['now'], d['bare']] + d['looks'] for k in x['kits']} | {x['id'] for x in d['now']['over']}
            check(need <= set(vs) | set(d['pieces']) and not set(vs) & set(d['pieces'])
                  and all(x['name'] and x['cat'] in cats and set(x) >= {'name', 'tone', 'rgb', 'slot', 'place', 'cat', 'sub', 'pic'} for x in d['pieces'].values()),
                  'E. %s: every piece of every outfit is in tiles or pieces, %d of %d in pieces' % (at, len(need & set(d['pieces'])), len(need)), sorted(need - set(vs) - set(d['pieces']))[:5])
            check(set(d['tips']) == {'mask', 'armour', 'trunk', 'bare', 'vest', 'head', 'photo', 'photoLabels'}
                  and all(set(x) <= set(vs) | set(d['pieces']) for k, x in d['tips'].items() if k not in ('photo', 'photoLabels'))
                  and set(d['tips']['mask']) <= set(d['tips']['trunk']) and d['tips']['mask'] and d['tips']['armour'], 'E. %s: the tips name pieces of this answer' % at)
finally:
    app._find_slot, app.log = real_find, real_log
    shutil.rmtree(tmp, ignore_errors=True)

check(checked >= 200 and allowed >= 20, 'C. pieces asked one by one: %d, %d of them with allow' % (checked, allowed))
check(guarded, 'C. costume pieces only an owner can wear, shown with our own check\'s reason (hides_outfit): %d' % guarded)
check(all(reasons[k] for k in (None, 'unknown_state', 'unverified_garment', 'unowned_garment', 'hides_outfit', 'story_garment', 'stall_locked', 'hideout_watch')),
      'C. every reason was seen in these saves', dict(reasons))
check(added and all(n >= 400 and total > 2700 for n, total in added.values()), 'B. more clothes than today: (added, all) %s' % added)
check(fresh and max(fresh) < 1.0 and max(cached) < 0.2, 'F. the first answer for a save %.2f s at most, a later one %.3f s' % (max(fresh or [9]), max(cached or [9])))
# 2026-12-16 (Outfit Studio 2): + collections, fit, find words, loose, once, the pieces' why: 620 -> 649 kB on save01 (Lucia),
# the whole answer the same (1,382 -> 1,379 kB: fewer reasons since part A2)
check(0 < size < 700000, 'F. the added part is %d kB at most' % (size // 1000))

# G
cat = {}
for nth in (0, 1):
    for t in B.static(nth)['tiles']:
        for h in t['ids']:
            cat.setdefault(B.type_word(h), set()).add(B.categorize(h))                 # by its type word alone
for word, want in (('hoodiepullover', 'tops hoodies'), ('tshirtcrewneck', 'tops tshirts'), ('gilettactical', 'tops gilets'), ('pantscargo', 'bottoms trousers'),
                   ('pantsdress', 'bottoms trousers'), ('skirtpencil', 'bottoms skirts'), ('dressmini', 'full dresses'), ('fullbodyboilersuit', 'full jumpsuits'),
                   ('sockssports', 'shoes socks'), ('bootstactical', 'shoes boots'), ('hatbeanie', 'hats hats'), ('helmetmotor', 'hats hats'), ('wrapbalaclava', 'hats masks'),
                   ('maskstactical', 'hats masks'), ('shadesround', 'glasses more'), ('necklacechain', 'jewellery neck'), ('braceletchain', 'jewellery wrist'),
                   ('watchcasual', 'jewellery wrist'), ('undiesthong', 'under under'), ('brabikini', 'under bras'), ('swimsuitsport', 'under swim'),
                   ('armortorsoswat', 'other armour'), ('glovestactical', 'other gloves'), ('backpacktank', 'other bags'), ('beltattachmentmilitary', 'other belts')):
    check(cat.get(word) == {tuple(want.split())}, 'G. %s is in %s' % (word, want), cat.get(word))
for word, want in (('shortsjeans', 'bottoms shorts'), ('pantsjeans', 'bottoms jeans')):
    check(cat.get(word) == {tuple(want.split())}, 'G. %s is in %s' % (word, want), cat.get(word))
tiles = [t for n in (0, 1) for t in B.static(n)['tiles']]
for name, want in (('FAILE Tank', 'tops tanks'), ('Cycle Shorts', 'bottoms shorts'), ('Denim Cutoffs', 'bottoms shorts'), ('Baggy Cargo Jeans', 'bottoms jeans'),
                   ('Anna Rex Crop Top', 'tops crop'), ('Sessanta Nove Romper', 'full jumpsuits'), ('Velasco 2 Jersey', 'tops tshirts'), ('Polo Sweatshirt', 'tops sweat'),
                   ('Wooden demon mask', 'hats masks'), ('Bath Towel', 'under more'), ('Quickscope T-Shirt', 'tops tshirts'), ('Motocross helmet', 'hats hats')):
    got = {(t['cat'], t['sub']) for t in tiles if t['name'] == name}
    check(got == {tuple(want.split())}, 'G. "%s" is in %s' % (name, want), got)
bad = [(t['k'], t['name']) for t in tiles if re.search(r'[0-9a-f]{8}|0x|_', t['name'])] \
    + [(h, B._look(h)['tone']) for t in tiles for h in t['ids'] if re.search(r'[0-9a-f]{8}|0x|_|^costume$|^likely', B._look(h)['tone'] or '', re.I)]
check(not bad, 'G. no code in the name or the colour of a tile', bad[:5])
check({h for h, x in items.TRY_ON.items() if x['who'] == 'lucia'} <= set(B.static(0)['look']) and all(any(h in t['ids'] for t in B.static(0)['tiles'])
      for h, x in items.TRY_ON.items() if x['who'] == 'lucia'), 'G. every try-on piece made for Lucia has a tile')
check(sorted(len(t['ids']) for t in B.static(0)['tiles'] if t['name'] == 'Split Flared Leggings') == [2, 2], 'G. the colours without a model name are one tile a wardrobe slot')
# Save Garage 1.57.0 (tryonpieces NOT_SHOWN, GitHub #263): Vicki's dancer boots b9871841 and fb74931b are no try-on pieces any
# more (the game drops them on Lucia; never offered here either: B). Lucia's try-on piece with its wearer: the bunny mask
check(all(h in items.TRY_ON for h in ('c98f25b5', '7f442986')) and any('7f442986' in t['ids'] and t['npc'] and 'Camila Fuentes' in t['by'] for t in B.static(0)['tiles'])
      and any('c98f25b5' in t['ids'] and t['npc'] for t in B.static(1)['tiles']), 'G. the try-on pieces are there, with who wears them')
check(tryonpieces.NOT_SHOWN == {'jason': [], 'lucia': ['b9871841', 'fb74931b']} and not {'b9871841', 'fb74931b'} & set(items.TRY_ON),
      'G. Vicki\'s dancer boots are no try-on piece in Save Garage 1.57.0', tryonpieces.NOT_SHOWN)
mock = Path(HERE, '..', 'ui', 'mock.js').read_text('utf-8')
demo = mock[mock.index('function outfitBuilder('):mock.index('window.SaveDemoOutfitStudio =')]
check(all(k + ':' in demo or k + ',' in demo for k in KEYS0), 'G. the demo data has the same keys (the 2026-12-16 ones: part F)')

# H. 2026-12-12: test B failed on a user's save (save 3 of this PC: Lucia's armour vest aa9decef kept in a locker,
# slotid_locker_armor_01 1d9bc810, filed under the style's slot 9fd13851). The same on fixed saves of testdata/outfits:
# Jason's vest in save05.dat, Lucia's in owner_jason_police_SARC0002.dat
from sgx import player as P
LOCKER, ARMOUR = '1d9bc810', '9fd13851'
for name, nth in (('save05.dat', 1), ('owner_jason_police_SARC0002.dat', 0)):
    b, who = Path(HERE, '..', 'testdata', 'outfits', name).read_bytes(), B.WHO[nth]
    at, vest = 'testdata %s %s' % (name, who), '%08x' % P.VEST[who]
    ST._CACHE.clear(), B._CACHE.clear()
    d, old = B.studio(b, nth), ST.studio(b, nth)
    s = ST.fl.Save(b)
    ev = OE._Evidence(s.text(OE.SEC), s.text(ST.sgmoney.SEC_INV), who)
    vs = {v['id']: t for t in d['tiles'] for v in t['v']}
    bad = [(t['k'], t['slot']) for t in d['tiles'] if t['slot'] and not t.get('slotGuess')            # test B, as above
           and {m['slot'] for m in old['models'] for v in m['v'] if vs.get(v['id']) is t} - {t['slot']}]
    bad += [(t['k'], v['id'], t['slot']) for t in d['tiles'] for v in t['v']                         # the engine's slot of each colour
            if equip._kit_slot(int(v['id'], 16), ev.rowmap) is not None and ST._hex(equip._kit_slot(int(v['id'], 16), ev.rowmap)) != t['slot']]
    t = vs.get(vest)
    rest = t and next((x for x in d['tiles'] if x['k'] + '@' + LOCKER == t['k']), None)
    check(ev.rowmap.get(P.VEST[who]) == int(LOCKER, 16) and not bad and t and t['slot'] == LOCKER and [v['id'] for v in t['v']] == [vest]
          and rest and rest['slot'] == ARMOUR and len(rest['v']) > 1 and t['name'] == rest['name'] and (t['cat'], t['sub']) == (rest['cat'], rest['sub'])
          and len({x['k'] for x in d['tiles']}) == len(d['tiles']),
          'H. %s: the vest kept in an armour locker is a tile of its own there, every tile\'s colours are at its slot' % at,
          (t and (t['k'], t['slot']), rest and (rest['k'], rest['slot']), bad[:5]))
# which colours keep the style's key: those at the slot most of its colours have in the catalogue (a bangle on the other
# wrist gets a tile of its own), and a colour no list gives a slot stays with them
T = next(t for t in B.static(0)['tiles'] if t['k'] == 'L:braceletbangle_fr1_003:aba38e9c')
got = [[(k, ST._hex(sl), guess, [y['id'] for y in xs]) for k, sl, guess, xs in B._by_slot(T, [{'id': h} for h in T['ids']], rm)]
       for rm in ({}, {0xac9949e0: 0x0c065c44})]
check(T['ids'] == ['ac9949e0', 'c80f00cb'] and got == [[(T['k'], '01add2ee', False, ['ac9949e0', 'c80f00cb'])],
                                                       [(T['k'], '01add2ee', False, ['c80f00cb']), (T['k'] + '@0c065c44', '0c065c44', False, ['ac9949e0'])]],
      'H. the style\'s key stays at the slot of most of its colours, a colour no list gives a slot stays with them', got)

print('\n%d passed, %d failed (%.1f s)' % (passed, failed, time.time() - t0))
sys.exit(1 if failed else 0)
