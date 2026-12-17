"""2026-12-16 Outfit Studio 2, part A1: engine/outfit_catalog.py and the keys outfit_builder adds with it to POST /api/outfit_studio.

  A. collections: at least 5 styles in and 5 out of each, by name and type words as the game has them (read against every
     style's name of both characters); every rule's id is one of COLLECTIONS
  B. the plain words of a type, the numbered colour words, lay, fit, Save Garage 1.61.0's tips, the fallback names
  C. on fixed saves of the repository (read into memory, nothing written): engine/testdata/vehicles/save01 and, with 10 or
     11 saved outfits a character, testdata/outfits/owner_jason_list_SARC0004, save03 and save08:
     every new key and its shape; tiles' collections and the collections' counts; no two colours of a tile with one word;
     lay only on the engine's TIGHTS / UNDIES; pieces carry why and state; Lucia's Bandana headband and Classic Foam Slides
     have a tile, Jason's two Body Armor (Brown) and the nine piercings of Jason's model on Lucia have none (unless owned)
  D. loose: for what is worn and every saved outfit, one piece taken off, the Outfit editor's own check of each piece
     (outfiteditor.check_pieces in that place, and app._oe_guard) refuses exactly the loose pieces (fewer only where a
     whole game outfit is still in it)
  E. once: the answer worked out without reading the save again is the same as the evidence of the save with that place
     emptied (read again, the slow way) for every saved outfit; and for a sample the place really emptied (OE.apply) and
     the record checked again (app._oe_guard + OE.check)
  F. warm(): two threads and a request at once work out each character's styles once and all get the same
python -I engine/test_outfit_catalog.py
"""
import collections
import json
import os
import sys
import threading
import time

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


t0 = time.time()
import outfit_catalog as C

# A. collections: (name, type words) a player would put in (yes) and would not (no)
YES = {
    'police': [('Police duty shirt', 'shirtduty'), ('Police vest', 'armortorsolaw'), ('Duty belt', 'beltattachmentpolice'), ('Police jeans', ''),
               ('SWAT vest', 'armortorsoswat'), ('Police combat boots', 'bootscombat')],
    'heist': [('1 Hole Ski Mask', 'wrapbalaclava'), ('Tactical gloves', 'glovestactical'), ('Body Armor', 'armortorsomilitary'),
              ('The Cartel Heist neck gaiter', 'wrapneckgaiter'), ('Bird in the Hand night vision goggles', 'gogglestactical'), ('Gas mask', 'masksgas'),
              ('Soldier costume piece', '')],
    'beach': [('Bandeau Strap Bikini Top', 'brabikini'), ('Classic Swim Shorts', 'shortsswim'), ('Flip-flops', 'shoesflipflops'), ('Hawaiian Shirt', 'shirtcasual'),
              ('Wetsuit', 'fullbodyscuba'), ('Baggy Board Shorts', 'shortsboard')],
    'biker': [('Classic Biker Jacket', 'jacketbiker'), ('Motorcycle helmet', 'helmetmotor'), ('Motocross Boots', 'bootsmotorcross'), ('Motocross Jersey', 'tshirtcrewneck'),
              ('Leather Racer Jacket', 'jacketracer')],
    'gym': [('Eris Elite Sports Bra', 'brasports'), ('Eris Basics Track Pants', 'pantstrack'), ('Rivers 9 Jersey', 'tshirtsports'), ('Ajax Gym T-Shirt', 'tshirtcrewneck'),
            ('Cycle Shorts', ''), ('Plain Sports Socks', 'sockssports')],
    'formal': [('Fitted Suit Jacket', 'jacketsuit'), ('Necktie', 'neckweartie'), ('Leather Oxfords', 'shoesoxford'), ('Dress trousers', 'pantsdress'),
               ('Peep Toe Stilettos', 'shoescourts'), ('Top hat', 'hattophat')],
    'party': [('Werewolf mask', 'masksnovelty'), ('Demon horns', 'schornsdemon'), ('Animal suit', 'costumeanimal'), ('Luchador Mask', 'wrapbalaclava'),
              ('Zombie cropped tank top', ''), ('Mermaid tail', 'costumetail')],
    'night': [('Bustier', 'bodicebustier'), ('G-string', 'undiesgstring'), ('Strappy Bodycon Dress', 'dressmini'), ('Fishnet Tights', 'basebottomstights'),
              ('Laced Latex Pants', 'pantsleggings'), ('Stripper costume piece', '')],
    'work': [('VCIA Takedown hi-vis vest', 'gilethivis'), ('Safety helmet', 'helmetsafety'), ('Leather Work Boots', 'bootswork'), ('BDC Hazmat Suit', 'fullbodyboilersuit'),
             ('Firefighter coat', 'coatturnout'), ('PG Fire Service Cap', 'hatcapcasual')],
    'western': [('Cowboy Hat', 'hatcowboy'), ('Genuine Cowboy Hat', 'hatcowboy'), ('Stitch Detail Cowboy Boots', 'bootscowboy'), ('Cowboy hat, model 3', 'hatcowboy'),
                ('Rodeo boots', '')],
    'medical': [('Scrubs top', 'tshirtscrubs'), ('Lab coat', 'coatmedical'), ('Stethoscope', 'neckwearstethoscope'), ('Hospital gown', 'dresshospital'),
                ('Surgical Mask', 'maskssurgical')],
    'winter': [('Slouch Beanie', 'hatbeanie'), ('Cropped Thick Fur Jacket', 'jacketfur'), ('Rib Knit Beanie', 'hatbeanie'), ('Fur Bucket Hat', 'hatbucket'),
               ('Puffer Jacket', '')],
    'bling': [('Crowex Octane', 'watchcrowex'), ('Classic Cuban Chain', 'necklacechain'), ('Riviere necklace', 'necklaceriviere'),
              ('Heavy Cuban Link Bracelet', 'braceletchain'), ('Signet Ring', 'ringssignet'), ('Bejeweled Body Chains', 'necklacechain')],
}
NO = {
    'police': [('Officer XXX thong', 'undiesthong'), ('Military Shirt', 'shirtduty'), ('Army Cap', 'hatcaparmy'), ('Tactical gloves', 'glovestactical'),
               ('Baseball cap', 'hatcapcasual')],
    'heist': [('Motocross Pants', 'pantstactical'), ('Flannel Shirt', 'shirttactical'), ('Lightweight Hiking Boots', 'bootstactical'), ('Combat Boots', 'bootscombat'),
              ('US Army T-Shirt', 'tshirtcrewneck'), ('Luchador Mask', 'wrapbalaclava'), ('Police tactical boots', 'bootstactical')],
    'beach': [('Vice Beach T-Shirt', 'tshirtcrewneck'), ('Aviators', 'shadesaviators'), ('Shadeswrap', 'shadeswrap'), ('Square Scoop Sports Bra', 'brabikini'),
              ('Surfing Manatee T-Shirt', 'tshirtcrewneck'), ('Vice Beach Cap', 'hatcapcasual')],
    'biker': [('Steel Horse Motorcycles Tank', 'tshirtcrewneck'), ('Western Motorcycles T-Shirt', 'tshirtcrewneck'), ('Braided Leather Bracelet', 'braceletbangle'),
              ('Leather Oxfords', 'shoesoxford'), ('Distressed Leather Jeans', 'pantsjeans')],
    'gym': [('Jersey Mini Skirt', 'skirtpencil'), ('Basic Jersey T-Shirt', 'tshirtcrewneck'), ('Sport Motorcycle Helmet', 'helmetmotor'), ('LSP Track Team Cap', 'hatcapcasual'),
            ('Double Track Baseball Jacket', 'jacketbaseball'), ('SWAT top', 'basetopscrew')],
    'formal': [('Hospital gown', 'dresshospital'), ('BDC Hazmat Suit', 'fullbodyboilersuit'), ('Wetsuit', 'fullbodyscuba'), ('Raffia Panama Hat', 'hatfedora'),
               ('Animal suit', 'costumeanimal'), ('Flight suit', 'fullbodyflightsuit')],
    'party': [('Day Release costume piece', ''), ('Police costume piece', ''), ('MID Mascot Canvas Low Tops', 'shoescanvas'), ('Bondage suit', 'costumebondage'),
              ('Prologue costume piece', ''), ('Waitress costume piece', '')],
    'night': [('Cushioned Mesh Runners', 'shoessneakers'), ('Tall lace-up boots', 'bootscombat'), ('Eris Basics Cutout Bra', 'brasports'), ('Short Sarong', 'skirttube'),
              ('Drawstring Split Maxi Skirt', 'skirttube'), ('Mesh & Rubber Sneakers', 'shoessneakers')],
    'work': [('Tactical Cargos', 'pantswork'), ('Soldier safety goggles', 'gogglessafety'), ('Work Hard T-Shirt', 'tshirtcrewneck'), ('Utility belt', 'beltattachmentpolice'),
             ('Hiking boots', 'bootshiking')],
    'western': [('Ranch Rodeo Style T-Shirt', 'tshirtcrewneck'), ('Western Motorcycles T-Shirt', 'tshirtcrewneck'), ('Fedora', 'hatfedora'), ('Logger Boots', 'bootslogger'),
                ('Bucket hat', 'hatbucket')],
    'medical': [('The Cartel Heist disposable gloves', 'glovesdisposable'), ('Medical Center T-Shirt', 'tshirtcrewneck'), ('Dust mask', 'masksdust'),
                ('Gas mask', 'masksgas'), ('Chemical gloves', 'gloveschemical')],
    'winter': [('Alpha Gas Ski Mask', 'wrapbalaclava'), ('Snow Day T-Shirt', 'tshirtcrewneck'), ('Fleece Sweatshirt', 'sweatshirtcrewneck'), ('Baseball cap', 'hatcapcasual'),
               ('Fur Lined Graphic Hoodie', 'hoodiepullover')],
    'bling': [('Gold Rush T-Shirt', 'tshirtcrewneck'), ('Diamond Stripe Shirt', 'shirtcasual'), ('Assorted Thrift Rings', 'ringsassort'), ('Chunky Wood Bead Bracelet', 'braceletbeaded'),
              ('Dainty Charm Bracelet Set', 'braceletchain'), ('Gold Hoop Earrings', 'piercingshoop'), ('Fishbone Choker', 'necklacechain')],
}
ids = [i for i, _ in C.COLLECTIONS]
check(ids == ['police', 'heist', 'beach', 'biker', 'gym', 'formal', 'party', 'night', 'work', 'western', 'medical', 'winter', 'bling']
      and [r[0] for r in C._RULES] == ids, 'A. the 13 collections in the contract\'s order, one rule each')
for cid in ids:
    bad = [n for n, t in YES[cid] if cid not in C.collections([t], n)] + ['not ' + n for n, t in NO[cid] if cid in C.collections([t], n)]
    check(len(YES[cid]) >= 5 and len(NO[cid]) >= 5 and not bad, 'A. %s: %d in, %d out' % (cid, len(YES[cid]), len(NO[cid])), bad)
check(C.collections([''], '') == [] and C.collections([], 'Pants') == [] and C.collections(['wrapbalaclava', 'wrapbalaclava'], 'Ski mask, 1 hole') == ['heist'],
      'A. no words: no collection; one per style, in order')

# B
check(C.plain_words(['wrapbalaclava'], '1 Hole Ski Mask') == ['balaclava'] and 'cargo' in C.plain_words(['pantscargo'], 'Baggy Pants')
      and 'cargo' not in C.plain_words(['pantscargo'], 'Baggy Cargo Pants') and C.plain_words([''], 'Jeans') == []
      and 'sunglasses' in C.plain_words(['shadesaviators'], 'Double Bridge Aviators'), 'B. the plain words of a type its name lacks',
      (C.plain_words(['wrapbalaclava'], '1 Hole Ski Mask'), C.plain_words(['pantscargo'], 'Baggy Pants')))
vs = [{'tone': 'Black'}, {'tone': 'White'}, {'tone': 'black'}, {'tone': None}, {'tone': 'Black'}, {'tone': None}]
C.number_tones(vs)
check([v['tone'] for v in vs] == ['Black', 'White', 'black 2', None, 'Black 3', None], 'B. two colours of a style never have the same word', vs)
from sgx import outfiteditor as OE
check(C.lay('5d61ba5b', OE.TIGHTS, OE.UNDIES) == 'tights' and C.lay('a4e57279', OE.TIGHTS, OE.UNDIES) == 'undies' and C.lay('3e570229', OE.TIGHTS, OE.UNDIES) is None,
      'B. lay: the fishnet tights and the underwear that may share their wardrobe slot')
L, J = C.fit(0), C.fit(1)
pair = lambda f, k: [(x['a'], x['b'], x['k']) for x in f[k]]
check(pair(L, 'never') == [('106d71ba', '022bd537', 'hoodieJacket'), ('f3c4b861', '106d71ba', 'hoodieShirt'), ('025dd593', '3edc3c10', 'braTop')]
      and pair(J, 'never') == pair(L, 'never')[:2] and pair(L, 'maybe') == pair(J, 'maybe') == [('a037e99f', '54c8d2be', 'hatHelmet')],
      'B. fit: the pairs the game never wears together (Lucia\'s bra under a top only for her), a helmet over a hat a maybe')
check(C.vest('aa9decef') and C.vest('82c4094b') and not C.vest('3e570229') and C.head('b6f2da7a') and not C.head('3e570229')
      and C.PHOTO_LABELS == ('e4cdbfa1', 'fb4c383c'), 'B. Save Garage 1.61.0\'s vest, head and photo tips')
check(C.fallback_name('fe12bff8', {'name': 'Bandana headband'}) == 'Bandana headband' and C.fallback_name('d6c55241') == 'Classic Foam Slides (Slate Blue)'
      and C.fallback_name('a51741f8', {'name': 'Body Armor'}) == '' and C.fallback_name('92501c6a') == '' and C.fallback_name('00000001') == '',
      'B. a piece without a game name: our catalogue\'s, else the item database\'s; Jason\'s two armour pieces none')

# C-F on the fixed test saves
import money
import outfit_builder as B
import outfit_studio as ST
from sgx import equip, featurelib as fl, money as sgmoney, outfits as O
import lookcodes

SAVES = [os.path.join(HERE, 'testdata', 'vehicles', 'save01.dat')] + [os.path.join(HERE, '..', 'testdata', 'outfits', n)
                                                                     for n in ('owner_jason_list_SARC0004.dat', 'save03.dat', 'save08.dat')]
OTHER9 = ('01c26b79', '1a212810', '1cfb2342', '1f6e891f', '2bed3f5a', '76b9075c', '86c2d59b', 'c0572a5d', 'dbf362ab')
NEW = {'collections', 'fit'}
seen_keys = collections.Counter()
stats = collections.defaultdict(collections.Counter)
cheap_t = slow_t = 0.0
import app                                # the Outfit editor's own guard (app._oe_guard) for D and E
OEm, SE = app._oe()
for si_, path in enumerate(SAVES):
    b = open(path, 'rb').read()
    s = fl.Save(b)
    t, inv = s.text(OE.SEC), s.text(sgmoney.SEC_INV)
    r = OE.read(b)
    for nth, who in enumerate(B.WHO):
        at = 'save %d %s' % (si_ + 1, who)
        ST._CACHE.clear(), B._CACHE.clear()
        d = B.studio(b, nth)
        c = r['characters'][nth]
        ev = OE._Evidence(t, inv, who)
        owned = set(c.get('owned') or [])
        vs = {v['id']: (x, v) for x in d['tiles'] for v in x['v']}
        # C
        cids = {x['id'] for x in d['collections']}
        cnt = collections.Counter(k for x in d['tiles'] for k in x.get('col', ()))
        check(NEW <= set(d) and cids <= set(ids) and all(x['c'] == cnt[x['id']] and x['n'] for x in d['collections'])
              and [x['id'] for x in d['collections']] == [i for i in ids if cnt[i]] and all(x.get('col') != [] for x in d['tiles']),
              'C. %s: collections %s' % (at, dict(cnt)))
        bad = [(x['name'], [v['tone'] for v in x['v']]) for x in d['tiles'] if len({(v['tone'] or '').lower() for v in x['v'] if v['tone']}) != sum(bool(v['tone']) for v in x['v'])]
        check(not bad, 'C. %s: no two colours of a tile have the same word' % at, bad[:3])
        bad = [h for h, (x, v) in vs.items() if v.get('lay') != C.lay(h, OE.TIGHTS, OE.UNDIES)] + [h for h, p in d['pieces'].items() if p.get('lay') != C.lay(h, OE.TIGHTS, OE.UNDIES)]
        check(not bad, 'C. %s: lay only on the tights and underwear the engine lets share a slot (%d)' % (at, sum('lay' in v for _, v in vs.values())), bad[:5])
        check(all('why' in p and len(p['state']) == 8 for p in d['pieces'].values()) and all(p.get('proof') in (None, 'kind') for p in d['pieces'].values())
              and all(v.get('proof') in (None, 'kind') and not (v.get('proof') and v['why']) for _, v in vs.values()),
              'C. %s: %d pieces carry why and state; proof only "kind" and only where nothing is against the piece' % (at, len(d['pieces'])))
        here = set(vs) | set(d['pieces'])
        tips = d['tips']
        check({'vest', 'head', 'photo', 'photoLabels'} <= set(tips) and set(tips['vest']) <= here and set(tips['head']) <= here
              and all(C.vest(h) for h in tips['vest']) and tips['photoLabels'] == ['e4cdbfa1', 'fb4c383c'] and d['fit'] == C.fit(nth),
              'C. %s: tips vest %d, head %d, photo labels; fit' % (at, len(tips['vest']), len(tips['head'])))
        sp = d['space']['clothes']
        check(sp and sp['seen'] == 7217 and sp['max'] >= max(sp['used'], 7517) and sp['usual'] == 5492, 'C. %s: space.clothes max and seen' % at, sp)
        if nth == 0:
            check('fe12bff8' in vs and vs['fe12bff8'][0]['name'] == 'Bandana headband' and 'd6c55241' in vs and vs['d6c55241'][0]['name'] == 'Classic Foam Slides'
                  and vs['d6c55241'][1].get('trial'), 'C. %s: Bandana headband and Classic Foam Slides (Slate Blue, Trial) have a tile' % at,
                  [(h, vs[h][0]['name'], vs[h][1]) for h in ('fe12bff8', 'd6c55241') if h in vs])
            bad = [h for h in OTHER9 if h in vs and h not in owned]
            check(not bad, 'C. %s: no piercing of Jason\'s model in Lucia\'s list she does not own (%d owned)' % (at, sum(h in owned for h in OTHER9)), bad)
        else:
            check(not {'a51741f8', '92501c6a'} & here - {k[0] for o in d['outfits'] + [d['now']] for k in o['kits']},
                  'C. %s: Jason\'s Body Armor (Brown) and (Brown Camo) have no tile' % at)
        # D. loose
        empty = next((o['slot'] for o in d['outfits'] if o['empty'] and o['listed'] and not o['lock']), None)
        cases = [(None, d['now']['kits'], d['now']['loose'], 'now')] + [(o['slot'], o['kits'], o['loose'], 'place %d' % o['pos'])
                                                                         for o in d['outfits'] if len(o['kits']) >= 2 and not o['lock'] and o['listed']]
        bad, same, fewer = [], 0, 0
        for sl, kits, loose, name in cases:
            if len(kits) < 2:
                continue
            target = sl or empty
            if target is None:
                continue
            drop = next((k for k in reversed(kits) if k[0] not in loose), kits[-1])
            rest = [k for k in kits if k is not drop]
            edit = {who: {'slots': {target: {'kits': rest, 'label': 'cbe62f7c'}}}}
            got = {h: [x for x in cs if x not in OE.ALLOWED_CODES] for h, cs in OE.check_pieces(b, edit)[who][target].items()}
            got = {h: cs[0] for h, cs in got.items() if cs}
            try:
                app._oe_guard(OEm, b, edit)
                guard = None
            except SE as e:
                guard = (str(e), (getattr(e, 'detail', '') or '')[:8])
            want = {h: x for h, x in loose.items() if h != drop[0]}
            soft = {h for h, x in want.items() if x in ('story_garment', 'hideout_watch', 'not_shown', 'hides_outfit') and h not in got}
            if guard and (guard[1] not in want or want[guard[1]] != guard[0]) and guard[0] != 'look_garment':
                bad.append((name, 'guard', guard, want))
            if set(got) - set(want) or any(want[h] != got[h] for h in got):
                bad.append((name, 'refused but not loose', got, want))
            missing = set(want) - set(got) - soft
            ks = {int(h, 16) for h, _ in rest}
            if missing and not any(w and w <= ks for w in ev.whole_kits if w & {int(h, 16) for h in missing}):
                bad.append((name, 'loose but taken', sorted(missing), want))
            same += not missing
            fewer += bool(missing)
            stats[who]['loose_cases'] += 1
        check(not bad, 'D. %s: loose = what the Outfit editor refuses once one piece is off (%d cases, %d the same, %d fewer by a whole game outfit)'
              % (at, same + fewer, same, fewer), bad[:3])
        stats[who]['loose_outfits'] += sum(bool(o['loose']) for o in d['outfits']) + bool(d['now']['loose'])
        stats[who]['outfits'] += sum(bool(o['kits']) for o in d['outfits'])
        # E. once
        spans = O._layout(t)[who]
        ctx = B._Ctx(ev, who, nth)
        bad, n = [], 0
        for o in d['outfits']:
            if not o['kits'] or o['lock'] or not o['listed']:
                check('once' not in o, 'E. %s place %d: no once where it can not be replaced' % (at, o['pos'])) if o['kits'] else None
                continue
            si = int(o['slot'], 16)
            t1 = time.time()
            cheap = ctx.once(si, o['kits'], int(o['label'], 16) if o['label'] else 0, o['flag'] or 0)
            cheap_t += time.time() - t1
            t1 = time.time()
            a, z = spans[si]
            t2 = t[:a] + O.empty_text(si) + t[z:]
            ev2 = OE._Evidence(t2, inv, who)
            ks = [(int(g, 16), int(x, 16)) for g, x in o['kits']]
            whole = OE._whole(ev2, si, ks)
            slow = any(ctx._guard(g, False) for g, _ in ks) or any(x not in OE.ALLOWED_CODES for g, x0 in ks for x in ev2.garment(g, x0, False, g in whole)) \
                or OE.slot_clash([(g, equip._kit_slot(g, ev2.rowmap)) for g, _ in ks]) \
                or bool(o['label'] and int(o['label'], 16) not in ev2.labels) or bool(o['flag'] and (tuple(ks), int(o['label'], 16), o['flag']) not in ev2.whole)
            slow_t += time.time() - t1
            n += 1
            if cheap != slow or o['once'] != cheap:
                bad.append((o['pos'], cheap, slow, o['once']))
            stats[who]['once'] += bool(cheap)
            stats[who]['once_asked'] += 1
        check(not bad, 'E. %s: once without reading the save again = the evidence with the place emptied (%d outfits, %d once)'
              % (at, n, sum(bool(o.get('once')) for o in d['outfits'])), bad[:5])
        # the place really emptied, then its record checked again: a sample (the slow part of this test)
        bad, n = [], 0
        for o in [o for o in d['outfits'] if o.get('once')][:2] + [o for o in d['outfits'] if o.get('once') is False][:2]:
            si = o['slot']
            b2, _ = OE.apply(b, {who: {'slots': {si: None}}})
            edit = {who: {'slots': {si: {'kits': o['kits'], 'label': o['label'], 'flag': o['flag'] or 0}}}}
            try:
                app._oe_guard(OEm, b2, edit)
                probs = OE.check(b2, edit)[who][si]
                real = any(x not in OE.ALLOWED_CODES for x in probs)
            except SE:
                real = True
            n += 1
            if real != o['once']:
                bad.append((o['pos'], o['once'], real))
        check(not bad, 'E. %s: %d places really emptied and checked again agree with once' % (at, n), bad)
        stats[who]['once_real'] += n

print('once: %.3f s without reading the save again, %.3f s with the evidence read again (all outfits of the test saves)' % (cheap_t, slow_t))
print('numbers', {w: dict(x) for w, x in stats.items()})

# F. warm(): two threads and a request together
B._STATIC.clear()
calls = collections.Counter()
real_static = B._static


def counted(nth):
    calls[nth] += 1
    time.sleep(0.2)                          # a slow first call, so the others arrive while it runs
    return real_static(nth)


B._static = counted
got, errs = [], []


def run(f):
    try:
        got.append(f())
    except Exception as e:                   # noqa: BLE001 - reported below
        errs.append(repr(e))


asked = []
ths = [threading.Thread(target=run, args=(B.warm,)), threading.Thread(target=run, args=(B.warm,)),
       threading.Thread(target=run, args=(lambda: asked.append(B.static(0)),))]
for th in ths:
    th.start()
for th in ths:
    th.join(300)
B._static = real_static
check(not errs and calls == {0: 1, 1: 1} and asked and asked[0] is B.static(0) and not any(th.is_alive() for th in ths),
      'F. warm() twice and a request at once: each character\'s styles worked out once, the same answer for all', (dict(calls), errs))

print('\n%d passed, %d failed (%.1f s)' % (passed, failed, time.time() - t0))
sys.exit(1 if failed else 0)
