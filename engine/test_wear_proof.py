"""2026-12-16 Outfit studio 2, part A2: engine/wear_proof.py (ways of wearing real saves prove) and engine/rims/wear_proof.json.

  A. the json: public facts only (hex ids, model names, numbers), its canonical bytes (the generator's form), the counts;
  B. each rule frees what it should and refuses the rest: too few downloads, two ways, a way no game data knows, a piece
     never written (equip.HIDES ...), the other character's piece, a piece the game's data already has, the kind rule
     with one model that disagrees, a model whose colours were worn another way once;
  C. the hoodies: nothing of a kind the game never wears in BASE gets BASE; one the saves show in BASE is left alone;
  D. join(): twice = once, thread safe, equip's kinds (_KINDS) do not move, only empty or 'mixed' entries change;
  E. a save whose own records wear a piece another way wins over the json (the editor reads GAME only for pieces it never
     saw worn);
  F. every piece join() frees passes OE.check (Save Garage by NotHGM, https://github.com/NotHGM/save-garage, GPL-3.0 with the
     terms in NOTICE-SaveGarage, changed: engine/sgx/outfiteditor.py) in an outfit of one and in outfits of five pieces, on
     three test saves;
  G. nothing else changed: on the same saves every catalogue piece's answer in the way the page writes for it is the same or
     better, and every way the editor already chose (model_states) is the same.
Read only (saves are read from engine/testdata, nothing is written).  python -I -X utf8 engine/test_wear_proof.py
"""
import json
import os
import re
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
import wear_proof as W                       # noqa: E402
from sgx import equip, items, wearstates     # noqa: E402
from sgx import featurelib as fl             # noqa: E402
from sgx import money as sgm                 # noqa: E402
from sgx import outfiteditor as OE           # noqa: E402

check(not W._DONE and not any(W.PROOF.values()), 'join() has not run yet in this process (the test runs it itself)')
WHO, BASE, H = W.WHO, W.BASE, lambda g: '%08x' % g
GEN = H(OE.GENERIC)

# ---------------------------------------------------------------- A. the json
path = os.path.join(HERE, 'rims', 'wear_proof.json')
raw = open(path, 'rb').read()
d = json.loads(raw)
check(raw == (json.dumps(d, sort_keys=True, indent=0, separators=(',', ':')) + '\n').encode('utf-8'),
      'A. the json is in the generator\'s canonical form (sorted, no time stamp): the same saves give the same bytes')
check(set(d) == {'about', 'downloads', 'seen', 'models', 'model'} and set(d['seen']) == set(d['models']) == set(WHO),
      'A. the json has exactly its five keys and both characters', sorted(d))
HEX8, NAME = re.compile(r'[0-9a-f]{8}'), re.compile(r'garment_s01_[a-z0-9]+_(fr1|mr1)_\d+')
keys_ok = all(HEX8.fullmatch(g) and all(HEX8.fullmatch(s) and isinstance(n, int) and 0 < n <= d['downloads'] for s, n in v.items())
              for w in WHO for g, v in d['seen'][w].items())
keys_ok &= all(NAME.fullmatch(m) and all(HEX8.fullmatch(s) and isinstance(n, int) and 0 < n <= d['downloads'] for s, n in v.items())
               for w in WHO for m, v in d['models'][w].items())
keys_ok &= all(HEX8.fullmatch(h) and NAME.fullmatch(m) for h, m in d['model'].items())
check(keys_ok, 'A. only hex ids, model names and counts up to the number of downloads')
text = raw.decode('utf-8')
check(not re.search(r'[A-Za-z]:\\|[\\/](Users|home|sessions|dec|mod)[\\/]|@|\.dat|memory|sess|\d{8}-\d{6}', text),
      'A. no path, session, file name or address in the file')
check(d['downloads'] >= 100 and len(d['seen']['lucia']) >= 500 and len(d['seen']['jason']) >= 500,
      'A. the counts: downloads and pieces seen per character', (d['downloads'], {w: len(d['seen'][w]) for w in WHO}))
data = W.load()
check(data and data['seen'] == d['seen'] and data['models'] == d['models'], 'A. load() takes every entry of the shipped file')
check(W.load(os.path.join(HERE, 'rims', 'no_such_file.json')) is None, 'A. a missing file loads as None (join adds nothing: fail closed)')

# ---------------------------------------------------------------- the saves and what the editor says before join()
SAVES = [os.path.join(HERE, 'testdata', x) for x in ('vehicles/save01.dat', 'learn/save01.dat', 'learn/save05.dat')]
SAVES = [p for p in SAVES if os.path.isfile(p)]
check(len(SAVES) == 3, 'three test saves are here', SAVES)
_rec, _real_records = {}, equip._records


def _records(t, who):                        # the same answer, read once per save text (the test asks it 40,000 times)
    k = (id(t), who)
    if k not in _rec:
        _rec[k] = (t, _real_records(t, who))
    return _rec[k][1]


equip._records = _records
TEXT = {}
for p in SAVES:
    b = open(p, 'rb').read()
    s = fl.Save(b)
    TEXT[p] = (b, s.text(OE.SEC), s.text(sgm.SEC_INV))
CAT = {w: sorted(g for g, e in items.ITEMS.items() if e.get('l') == 4 and items.WHO_CODE[w] in e.get('c', '')) for w in WHO}


def page_state(ev, ms, g):
    """The way the page writes piece g: model_states, else equip.state_for, else BASE (the editor's pick)."""
    if H(g) in ms:
        return int(ms[H(g)], 16)
    sl = equip._kit_slot(g, ev.rowmap)
    st = equip.state_for(ev.t, ev.who, g, sl, ev.rowmap)[0] if sl is not None else None
    return BASE if st is None else st


before = {}
for p in SAVES:
    b, t, inv = TEXT[p]
    for w in WHO:
        ev = OE._Evidence(t, inv, w)
        ms = ev.model_states()
        st = {g: page_state(ev, ms, g) for g in CAT[w]}
        before[p, w] = (ms, st, {g: ev.garment(g, st[g]) for g in CAT[w]})
GAME0 = {w: dict(wearstates.GAME[w]) for w in WHO}
for w in WHO:
    equip.kind_states(w, 0)
KINDS0 = {w: dict(equip._KINDS[w]) for w in WHO}
P0 = W.plan()

# ---------------------------------------------------------------- B. the rules, one by one (plan() on made-up facts)
empty = lambda: {'downloads': 9, 'seen': {w: {} for w in WHO}, 'models': {w: {} for w in WHO}, 'model': dict(data['model'])}
pe = W.plan(empty())
STATES = sorted(equip.STATES)


def first_way(w, g):
    """Mirror of plan()'s 'first' (the way the editor may already take): any state when None."""
    nb, ks = equip.no_base(w, g), equip.kind_states(w, g)
    sl = equip._slot_of_kit(g)
    if nb and ks:
        return ks[0]
    if sl is not None and not nb and {int(x, 16) for x in equip.STATES_SEEN_BY.get(w, {}).get(sl, {})} <= {BASE}:
        return BASE
    return None


def plain(w):
    """A catalogue piece with no entry in the game's data and nothing from looks for its model, no kind ways, and that
    plan() frees with no facts at all: the rules can be shown on it alone."""
    have = {W.model(x, data)[0] for x in GAME0[w]} | {W.model(int(x, 16), data)[0] for o in W.D.OUTFITS if o['who'] == w for x, _ in o['kits']}
    for g in CAT[w]:
        mm, kd, body = W.model(g, data)
        if g in GAME0[w] or not mm or body != W.BODY[w] or mm in have or equip.kind_states(w, g) or g in pe[w] or first_way(w, g) is not None:
            continue
        if W._other_body(w, g, body) or g in W._never(w):
            continue
        return g, mm
    return None, None


for w in WHO:
    g, mm = plain(w)
    check(g is not None, 'B. %s: a plain catalogue piece to show the rules on' % w)
    if g is None:
        continue
    x = next(s for s in STATES if s != BASE)
    for n, want in ((2, None), (3, ('item', (x,)))):
        f = empty()
        f['seen'][w][H(g)] = {H(x): n}
        check(W.plan(f)[w].get(g) == want, 'B. %s item: the piece itself in %d downloads -> %s' % (w, n, want), W.plan(f)[w].get(g))
    f = empty()
    f['seen'][w][H(g)] = {'deadbeef': 9}
    check(g not in W.plan(f)[w], 'B. %s: a way no game data knows (deadbeef, 9 downloads) is never added' % w)
    f = empty()
    f['seen'][w][H(g)] = {H(x): 5, H(BASE): 4}
    check(W.plan(f)[w].get(g) == ('item', (x, BASE)), 'B. %s item: two proved ways, both, most seen first' % w, W.plan(f)[w].get(g))
    for sv, want, what in (({x: 3}, ('model', (x,)), 'all colours one way in 3 downloads -> model'),
                           ({x: 2}, None, 'one way in 2 downloads only -> nothing'),
                           ({x: 3, BASE: 1}, None, 'a second way once -> nothing (sources disagree)')):
        f = empty()
        f['models'][w][mm] = {H(s): n for s, n in sv.items()}
        check(W.plan(f)[w].get(g) == want, 'B. %s model: %s' % (w, what), W.plan(f)[w].get(g))
    f = empty()
    f['models'][w][mm] = {H(x): 9}
    f['seen'][w][H(g)] = {H(BASE): 2}
    check(g not in W.plan(f)[w], 'B. %s model: the piece itself once worn another way -> nothing' % w)
# never written, the other character's piece, a piece the game's data already has
f = empty()
f['seen']['jason']['d63d6549'] = {H(BASE): 99}
check(0xd63d6549 in CAT['jason'] and 0xd63d6549 not in W.plan(f)['jason'], 'B. a piece of equip.HIDES (Jason\'s sports gloves) is never freed')
f = empty()
other = next(g for g in CAT['jason'] if g not in CAT['lucia'] and g not in GAME0['lucia'])
f['seen']['lucia'][H(other)] = {H(BASE): 99}
check(other not in W.plan(f)['lucia'], 'B. Jason\'s piece in Lucia\'s records is never freed for her')
known = next(g for g, e in GAME0['lucia'].items() if e[0] == 'model' and g in CAT['lucia'])
f = empty()
f['seen']['lucia'][H(known)] = {H(s): 99 for s in STATES[:3]}
check(known not in W.plan(f)['lucia'], 'B. a piece the game\'s own data has (wearstates \'model\') stays as it is')
# the kind rule: every model of the kind worn that way; one more model worn another way only -> nothing of that kind
for w in WHO:
    kp = sorted(g for g, (r, _) in P0[w].items() if r == 'kind')
    check(kp, 'B. %s: the kind rule frees some pieces with the shipped facts' % w, len(kp))
    if not kp:
        continue
    g = kp[0]
    s = P0[w][g][1][0]
    kd = W.model(g, data)[1]
    f = json.loads(json.dumps(data))
    y1, y2 = [x for x in STATES if x != s][:2]
    f['models'][w]['garment_s01_%s_%s_998' % (kd, W.BODY[w])] = {H(y1): 9}
    f['models'][w]['garment_s01_%s_%s_999' % (kd, W.BODY[w])] = {H(y2): 9}
    pf = W.plan(f)[w]
    gone = [H(x) for x in kp if W.model(x, data)[1] == kd and pf.get(x, ('',))[0] == 'kind']
    check(not gone, 'B. %s kind %s: two more models of the kind, each worn only another way -> no piece of it by the kind rule'
          % (w, kd), gone[:5])

# ---------------------------------------------------------------- C. the hoodies
for w in WHO:
    bad = [H(g) for g, (r, sts) in P0[w].items() if equip.no_base(w, g) and BASE in sts]
    check(not bad, 'C. %s: no piece of a kind the game never wears in BASE gets BASE' % w, bad[:5])
    nb = [g for g in CAT[w] if equip.no_base(w, g) and (GAME0[w].get(g) or ('mixed',))[0] == 'mixed' and g not in W._never(w)
          and W.model(g, data)[1] == 'hoodiepullover'] or \
         [g for g in CAT[w] if equip.no_base(w, g) and (GAME0[w].get(g) or ('mixed',))[0] == 'mixed' and g not in W._never(w)]
    check(nb, 'C. %s: a piece of a no-BASE kind without its own game entry' % w)
    if nb:
        g = nb[0]
        f = empty()
        f['seen'][w][H(g)] = {H(BASE): 9, H(equip.kind_states(w, g)[0]): 9}
        check(g not in W.plan(f)[w], 'C. %s: %s (%s) seen in BASE too: the sources disagree, left as it is' % (w, H(g), W.model(g, data)[1]))
        f['seen'][w][H(g)] = {H(equip.kind_states(w, g)[0]): 9}
        check(W.plan(f)[w].get(g, (0, ()))[1][:1] == (equip.kind_states(w, g)[0],),
              'C. %s: the same piece seen only in its kind\'s usual way: freed in that way' % w, W.plan(f)[w].get(g))

# ---------------------------------------------------------------- D. join()
# 2026-12-16 (review): a request thread may read GAME[who] (outfiteditor _Evidence loops over its values) while the warm-up
# runs join(): the dict a reader holds must never change size under it. A reader loops all the time, thread switches forced.
REF = {w: wearstates.GAME[w] for w in WHO}
race, stop = [], []


def _reader():
    while not stop:
        try:
            for w in WHO:
                {x for _, sts in wearstates.GAME[w].values() for x in sts}
        except RuntimeError as e:
            race.append(str(e))
            return


old_si = sys.getswitchinterval()
sys.setswitchinterval(1e-6)
rd = threading.Thread(target=_reader)
rd.start()
th = [threading.Thread(target=W.join) for _ in range(4)]
for x in th:
    x.start()
for x in th:
    x.join()
stop.append(True)
rd.join()
sys.setswitchinterval(old_si)
check(all(dict(REF[w]) == GAME0[w] for w in WHO), 'D. a dict read before join() is not changed by it (a new one is swapped in)')
check(not race, 'D. a reader looping over GAME during join() saw no change of size', race[:1])
G1 = {w: dict(wearstates.GAME[w]) for w in WHO}
W.join()
check(all(dict(wearstates.GAME[w]) == G1[w] for w in WHO), 'D. join() from four threads, then again: the same entries')
check(all(dict(equip._KINDS[w]) == KINDS0[w] for w in WHO), 'D. equip\'s kinds (the hoodie rule) did not move')
changed = {w: [g for g in G1[w] if GAME0[w].get(g) != G1[w][g]] for w in WHO}
check(all(GAME0[w].get(g) is None or GAME0[w][g][0] == 'mixed' for w in WHO for g in changed[w]),
      'D. only empty or \'mixed\' entries changed')
check(all(set(changed[w]) == {int(h, 16) for h in W.PROOF[w]} == set(P0[w]) for w in WHO), 'D. what changed is what plan() said')
check(all(W.KIND[w] == {H(g) for g, (r, _) in P0[w].items() if r == 'kind'} for w in WHO), 'D. KIND holds the kind-rule pieces (hex)')
check(W.plan() == P0, 'D. plan() after join() is the same (it reads the game\'s data as it was)')
for w in WHO:
    print('     %s: freed %d (item %d, model %d, kind %d)' % (w, len(P0[w]), *[sum(r == k for r, _ in P0[w].values()) for k in ('item', 'model', 'kind')]))

# ---------------------------------------------------------------- E. the save's own records win
real, wrong = 0, []
for p in SAVES:
    b, t, inv = TEXT[p]
    for w in WHO:
        ev = OE._Evidence(t, inv, w)
        for g in sorted(P0[w]):
            for y in wearstates.GAME[w][g][1]:
                if g in ev.states and y not in ev.states[g] and y not in ev.kind_states(g) and y not in ev.story_states.get(g, ()) \
                        and (g, y) not in OE.PS5_SEEN[w]:
                    real += 1
                    if 'unknown_state' not in ev.garment(g, y):
                        wrong.append((w, H(g), H(y)))
check(not wrong, 'E. %d pieces the test saves wear another way than the json\'s: its way stays refused there' % real, wrong[:5])
b, t, inv = TEXT[SAVES[0]]
ev = OE._Evidence(t, inv, 'lucia')
g = next(g for g in sorted(ev.states) if items.ITEMS.get(g, {}).get('l') == 4 and not ev.kind_states(g) and g not in ev.story_states)
y = next(s for s in sorted(ev.known_states) if s not in ev.states[g])
keep = wearstates.GAME['lucia'].get(g)
wearstates.GAME['lucia'][g] = ('item', (y,))
try:
    check('unknown_state' in ev.garment(g, y) and not ev.garment(g, sorted(ev.states[g])[0]),
          'E. a piece the save wears one way, the game data says another: the save\'s way only (%d real cases above)' % real)
finally:
    if keep is None:
        del wearstates.GAME['lucia'][g]
    else:
        wearstates.GAME['lucia'][g] = keep

# ---------------------------------------------------------------- F. every freed piece passes OE.check, alone and five together
STATE_CODES = ('unknown_state', 'untested_state', 'bad_state')
for p in SAVES:
    b, t, inv = TEXT[p]
    for w in WHO:
        ev = OE._Evidence(t, inv, w)
        worn = equip.parse_hash(ev.entry[OE.O.ENTRY_KEYS[2]]['$data'])
        free = [x for x in sorted(OE.O.OUTFIT_SLOTS) if x != worn and x not in ev.unknown]
        # each in the way join() proved first (the page's way is G's matter); a piece this save wears another way keeps the
        # save's way (E), so it is left out here and counted
        pieces = [(g, wearstates.GAME[w][g][1][0]) for g in sorted(P0[w])]
        own = [x for x in pieces if x[0] in ev.states and x[1] not in ev.states[x[0]]]
        pieces = [x for x in pieces if x not in own]
        def run(outfits):
            """[(outfit, codes)] of the refused ones, and how many were checked."""
            bad, n = [], 0
            for i in range(0, len(outfits), len(free)):
                part = outfits[i:i + len(free)]
                edit = {w: {'slots': {H(sl): {'kits': [[H(g), H(s)] for g, s in o], 'label': GEN} for sl, o in zip(free, part)}}}
                try:
                    res = OE.check(b, edit)[w]
                    bad += [(o, res[H(sl)]) for sl, o in zip(free, part) if res[H(sl)]]
                    n += len(part)
                except fl.FeatureError:              # one at a time, to name it
                    for sl, o in zip(free, part):
                        try:
                            r = OE.check(b, {w: {'slots': {H(sl): {'kits': [[H(g), H(s)] for g, s in o], 'label': GEN}}}})[w][H(sl)]
                        except fl.FeatureError as e:
                            r = [str(e), getattr(e, 'detail', None)]
                        n += 1
                        if r:
                            bad.append((o, r))
            return bad, n
        bad1, n1 = run([[x] for x in pieces])
        out1 = {o[0] for o, _ in bad1}
        # outfits of five: pieces that pass alone, at five different wardrobe slots (one garment a slot, slot_clash)
        by = {}
        for x in pieces:
            if x not in out1:
                by.setdefault(equip._kit_slot(x[0], ev.rowmap), []).append(x)
        rows, fives = sorted(by.values(), key=len, reverse=True), []
        while len(rows) >= 5:
            fives.append([r.pop() for r in rows[:5]])
            rows = sorted((r for r in rows if r), key=len, reverse=True)
        bad5, n5 = run(fives)
        bad, n = bad1 + bad5, n1 + n5
        # a refusal that has nothing to do with the way of wearing (body armour only an owner can wear) is not this file's
        state_bad = [([H(g) for g, _ in o], r) for o, r in bad if any(c in STATE_CODES for c in r) or len(o) == 5]
        other = [(H(o[0][0]), r) for o, r in bad if len(o) == 1 and not any(c in STATE_CODES for c in r)]
        other_ok = all(any(c in r for c in OE.HARD_CODES) and ev.garment(int(h, 16), BASE) for h, r in other)
        check(not state_bad and other_ok and n == len(pieces) + len(fives),
              'F. %s %s: %d freed pieces alone and in %d outfits of five pass OE.check (%d worn here another way; %d refused for '
              'another reason: %s)' % (os.path.basename(os.path.dirname(p)) + '/' + os.path.basename(p), w, len(pieces), len(fives),
                                       len(own), len(other),
                 sorted({c for _, r in other for c in r if isinstance(c, str) and not HEX8.fullmatch(c)})),
              (state_bad[:4], other[:4]))

# ---------------------------------------------------------------- G. nothing else changed
for p in SAVES:
    b, t, inv = TEXT[p]
    for w in WHO:
        ms0, st0, codes0 = before[p, w]
        ev = OE._Evidence(t, inv, w)
        ms = ev.model_states()
        moved = [h for h, s in ms0.items() if ms.get(h) != s]
        worse = [H(g) for g in CAT[w] if set(ev.garment(g, st0[g])) - set(codes0[g])]
        other = [H(g) for g in CAT[w] if g not in P0[w] and ev.garment(g, st0[g]) != codes0[g]]
        ways = [H(g) for g in CAT[w] if not codes0[g] and page_state(ev, ms, g) != st0[g]]
        freed = sum(1 for g in P0[w] if 'unknown_state' in codes0[g] and not ev.garment(g, page_state(ev, ms, g)))
        name = os.path.basename(os.path.dirname(p)) + '/' + os.path.basename(p)
        check(not moved and not worse and not other and not ways,
              'G. %s %s: no piece answers worse, pieces not freed answer the same, no way the page wrote before moved; %d freed'
              % (name, w, freed), (moved[:4], worse[:4], other[:4], ways[:4]))
equip._records = _real_records
print('%d passed, %d failed (%.0f s)' % (passed, failed, time.time() - t0))
sys.exit(1 if failed else 0)
