"""Body sliders (Trial, editor 1.2.6, engine/characters.py BODY SLIDERS; Save Garage's "Body sliders" by NotHGM), on the 8 real
saves of testdata/learn (or --saves <folder>), read only: nothing is written back or sent.

PART 1, every slider and every value: each of the 438 kits of the table, alone, on Lucia or Jason (the saves take turns). The save
  loads, read() and this test's own reader say that value in every look record with a face, and nothing else changed: the other
  sections byte for byte, the other character's entry byte for byte, in the character's own entry only the kits of the look records
  with a face, and in them only the kits of that layer (the clothes, the outfit worn and its pointers, the cache, the times, the
  face, the hair and beard and the look stay). The same choice again changes nothing. "Reset body" gives the save back byte for byte.
  ("The whole save back": as in test_characters.py, the zero padding at the end of the file is the editor's own, so a file that
  the game padded otherwise is compared rebuilt by money._rebuild.)
PART 2, several sliders at once, presets, reset and undo: a whole set (every slider at its end), on both characters in one edit; the
  body presets; '' takes a layer out; reset after many edits; the look that is on stays.
PART 3, the hair and the beard (Save Garage 1.60.0, GitHub #202: a long beard vanished when the sliders came after it): no slider kit
  ever sits after the first hair or beard kit of the barber, the hair and beard kits keep their order; a save that an older version
  wrote with a slider after the beard is repaired by the next slider edit (this needs characters.py's SLIDER_LAYERS: it was empty).
PART 4, refusals: an unknown layer, a kit of another layer, a value that is no kit, a wrong type, too many layers, nothing asked,
  'reset' where parts of another look are on: PlayAsError('unknown'), nothing written.
PART 5, with a look: Mandy (the block the owner tested, and without her clothes), Vicki, Niko Bellic (his recipe), a look of the
  street (face and hair only), Celine (two kits on one layer): the look is on, the sliders read as asked, the same again changes
  nothing, read() says nothing about "again", reset gives the look's own body back, and "back" with the kept copy gives the whole
  save back. A body edit on a look keeps the look and its clothes.
PART 6, the editor (money.py): the rows say the shape; a change with 'shape' and 'look' None writes what characters.apply writes;
  a change made on other sliders is stale; a saved outfit goes with the sliders alone (they touch other records), not with a look.
--broken: the same parts against a broken writer (five ways, the module's own self-check switched off), to show that this test
  catches each of them.

Run: python -I -B -X utf8 engine/test_body_sliders_126.py            (about 7 minutes)
     python -I -B -X utf8 engine/test_body_sliders_126.py --broken   (the broken writers)"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import characters as C  # noqa: E402
import money  # noqa: E402
import play_as as PA  # noqa: E402
from play_as import PlayAsError  # noqa: E402
from sgx import jsonedit as je  # noqa: E402
from sgx161 import bodysliders, charlooks as CL  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
SLIDERS = bodysliders.DATA['sliders']                     # the table itself, not the module's copy of it
LAYER = {k: s['id'] for s in SLIDERS for _, k in s['opts']}
ALL_LAYERS = {s['id'] for s in SLIDERS}
SHAPE = bodysliders.DATA['layers']


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:300], flush=True)


def learn():
    at = [Path(sys.argv[sys.argv.index('--saves') + 1])] if '--saves' in sys.argv else []
    for d in at + [HERE / 'testdata' / 'learn', Path.home() / 'Desktop' / 'gta6-save-editor-main' / 'engine' / 'testdata' / 'learn']:
        got = sorted(d.glob('save0[1-8].dat')) if d.is_dir() else []
        if len(got) == 8:
            return got
    return []


# ---- this test's own reading of the save ----

def sections(b):
    ents, secs, *_ = money._load(b)
    return [e[0] for e in ents], [bytes(x) for x in secs]


def appearance(b):
    names, secs = sections(b)
    return secs[names.index(PA.SEC)]


def entry(b, inv):
    """(raw text of the character's entry, parsed entry, {record: [(kit, state)]}, {record: raw kits text})"""
    t = appearance(b)
    li = PA._where(t, inv)[0]
    raw = je.get(t, PA._PATH + [li])
    ent = json.loads(raw)
    recs = {int(r['$key'], 16): [(k[PA.K_KIT]['$data'][2:], k[PA.K_STATE]['$data'][2:]) for k in r[PA.K_KITS]]
            for r in ent[PA.K_RECS] if isinstance(r, dict) and '$key' in r}
    return raw, ent, recs


def faces(b, inv):
    """The look records with a face: a head kit of the character's own data or of a look, the worn outfit and saved outfits not."""
    _, _, recs = entry(b, inv)
    return sorted(k for k, kits in recs.items() if k not in CL.OUTFIT_SLOTS and k != PA.MAIN and any(CL.is_head(C.WHO[inv], x) for x, _ in kits))


def shape_of(kits):
    return {LAYER[k]: k for k, _ in kits if k in LAYER}


def groom(inv, kits):
    return [x for x in kits if CL._bkind(C.WHO[inv], x[0])]


def first_groom(inv, kits):
    return next((n for n, (k, _) in enumerate(kits) if CL._bkind(C.WHO[inv], k) in ('style', 'colour', 'beard', 'beardColour', 'shade')), len(kits))


def only_body(b, out, inv, layers, name):
    """Everything outside the kits of `layers` in the look records with a face is as it was: the other sections, the other
    character, the rest of the entry, the other records, the other kits (their order too, slider kits aside), the hair and beard."""
    (n0, s0), (n1, s1) = sections(b), sections(out)
    i = n0.index(PA.SEC)
    check(n0 == n1 and all(x == y for k, (x, y) in enumerate(zip(s0, s1)) if k != i), name + ': the other sections byte for byte')
    other = 1 - inv
    check(entry(b, other)[0] == entry(out, other)[0], name + ': the other character byte for byte')
    t0, t1 = s0[i], s1[i]
    li = PA._where(t0, inv)[0]
    (a0, a1), (z0, z1) = je.find(t0, PA._PATH + [li]), je.find(t1, PA._PATH + [li])
    check(t0[:a0] == t1[:z0] and t0[a1:] == t1[z1:], name + ': the section outside the entry byte for byte')
    _, e0, r0 = entry(b, inv)
    _, e1, r1 = entry(out, inv)
    f = set(faces(b, inv))
    check({k: v for k, v in e0.items() if k != PA.K_RECS} == {k: v for k, v in e1.items() if k != PA.K_RECS}, name + ': the pointers, the cache, the times as they were')
    check(all(r0[k] == r1[k] for k in r0 if k not in f) and set(r0) == set(r1), name + ': the outfit worn, the saved outfits, the records without a face as they were')
    strip = lambda ks: [x for x in ks if SHAPE.get(x[0]) not in ALL_LAYERS]      # noqa: E731
    ok = all(strip(r0[k]) == strip(r1[k]) and sorted(x for x in r0[k] if LAYER.get(x[0]) not in layers) == sorted(x for x in r1[k] if LAYER.get(x[0]) not in layers) for k in f)
    check(ok, name + ': in the look records only the kits of the sliders changed (face, hair, beard, skin, clothes kept)')
    check(all(groom(inv, r0[k]) == groom(inv, r1[k]) for k in f), name + ': the hair and beard kits as they were, in their order')
    check(all(not any(k in LAYER for k, _ in r1[k2][first_groom(inv, r1[k2]):]) for k2 in f), name + ': no slider after the hair and beard')
    check(faces(out, inv) == sorted(f), name + ': the same records with a face')


def rebuilt(b):
    """The save as the editor writes it back unchanged: the same sections, the editor's zero padding at the end (money._rebuild)."""
    ents, secs, gaps, head, tail = money._load(b)
    return money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)


def same_file(x, b):
    return x == b or x == rebuilt(b)


def apply(b, wants):
    try:
        return C.apply(b, wants)
    except PlayAsError as e:
        return None, str(e)


# ---- part 1 ----

def part1(saves):
    """Every kit of the table alone; the saves and the two characters take turns."""
    n, bad = 0, []
    for s in SLIDERS:
        for amount, kit in s['opts']:
            sv = saves[n % len(saves)]
            b, inv = sv['b'], n % 2 if n % 3 else (n // 3) % 2
            n += 1
            name = '%s %s on %s (%s)' % (s['name'], amount, C.NAME[inv], sv['name'])
            out, log = apply(b, [{'inv': inv, 'look': None, 'shape': {s['id']: kit}}])
            if out is None:
                bad.append((name, log))
                continue
            got = [shape_of(entry(out, inv)[2][k]) for k in faces(out, inv)]
            r = C.read(out)[inv]
            if not (log and all(g.get(s['id']) == kit for g in got) and r['shape'].get(s['id']) == kit and r['now'] == 'own' and r['shapeSame']):
                bad.append((name, 'read back', got[:1], r['shape']))
                continue
            if n % 7 == 0 or s['id'] in ('e52a2d00', '79e3b7fc'):  # the whole check of "nothing else" for a part of them (it is slow)
                only_body(b, out, inv, {s['id']}, name)
            again = C.apply(out, [{'inv': inv, 'look': None, 'shape': {s['id']: kit}}])
            if again != (out, []):
                bad.append((name, 'again'))
            back = C.apply(out, [{'inv': inv, 'look': None, 'shape': 'reset'}])[0]
            if not same_file(back, b):
                bad.append((name, 'reset'))
    check(not bad, 'every slider, every value (%d kits): written, read back in every record with a face, the same again changes '
          'nothing, reset gives the save back byte for byte' % n, bad[:5])
    check(n == sum(len(s['opts']) for s in SLIDERS) == 438 and len(SLIDERS) == 35, 'the table has 438 values on 35 sliders (Save Garage 1.63.0’s bodysliders.json is the same)', n)


# ---- part 2 ----

def ends(at):
    return {s['id']: s['opts'][at][1] for s in SLIDERS}


def part2(saves):
    for sv in saves:
        b, nm = sv['b'], sv['name']
        r0 = C.read(b)
        check(all(x['now'] == 'own' and x['shape'] == {} and x['lookShape'] == {} and x['shapeSame'] for x in r0), nm + ': the game wrote no slider kit (own body)', r0)
        both = [{'inv': 0, 'look': None, 'shape': ends(-1)}, {'inv': 1, 'look': None, 'shape': ends(0)}]
        out, log = C.apply(b, both)
        r = C.read(out)
        check(len(log) == 2 and r[0]['shape'] == ends(-1) and r[1]['shape'] == ends(0) and all(x['now'] == 'own' and not x['again'] for x in r),
              nm + ': every slider at one end, Lucia and Jason in one edit', [x['shape'] == y for x, y in zip(r, (ends(-1), ends(0)))])
        for inv in (0, 1):
            only_body(b, C.apply(b, [both[inv]])[0], inv, ALL_LAYERS, '%s: every slider on %s' % (nm, C.NAME[inv]))
        check(C.apply(out, both) == (out, []), nm + ': the same again changes nothing')
        # '' takes one layer out, the others stay
        one = SLIDERS[2]['id']
        less, _ = C.apply(out, [{'inv': 0, 'look': None, 'shape': {one: ''}}])
        check(C.read(less)[0]['shape'] == {k: v for k, v in ends(-1).items() if k != one}, nm + ': an empty value takes that slider out, the rest stay')
        # reset after several edits: the save back byte for byte
        x = less
        for k, s in enumerate(SLIDERS[:6]):
            x = C.apply(x, [{'inv': k % 2, 'look': None, 'shape': {s['id']: s['opts'][len(s['opts']) // 2][1]}}])[0]
        back = C.apply(x, [{'inv': 0, 'look': None, 'shape': 'reset'}, {'inv': 1, 'look': None, 'shape': 'reset'}])[0]
        check(same_file(back, b), nm + ': reset after many edits: the whole save back')
        check(C.apply(b, [{'inv': 0, 'look': None, 'shape': 'reset'}]) == (b, []), nm + ': reset on the own body changes nothing')
    # the presets: real looks' values, on the own body. 1.2.7 (Body Editor): every game body is a preset now; the ones known to show
    # come first and say so ('tried'); every one of them is put on a real save by test_body_editor.py, the known ones here as before
    pres = C.body_presets()
    tried = [p for p in pres if p['tried']]
    check(pres and all(p['tried'] == (p['seen'] in C._PRESET_SEEN) and p['shape'] == C.look_shape(p['inv'], p['id']) and set(p['shape']) <= ALL_LAYERS for p in pres)
          and pres[:len(tried)] == tried and len(tried) >= 9,
          'the body presets are the slider kits of looks, nothing made up; the ones known to show first, and they say so', [(p['id'], p['seen']) for p in pres[:12]])
    b = saves[0]['b']
    for p in tried:
        want = {x: p['shape'].get(x, '') for x in ALL_LAYERS}
        out = C.apply(b, [{'inv': p['inv'], 'look': None, 'shape': want}])[0]
        check(C.read(out)[p['inv']]['shape'] == p['shape'] and C.read(out)[p['inv']]['now'] == 'own', 'the body of %s on %s’s own look' % (p['name'], C.NAME[p['inv']]))


# ---- part 3 ----

def part3(saves):
    seen = 0
    for sv in saves:
        b = sv['b']
        for inv in (0, 1):
            for k in faces(b, inv):
                kits = entry(b, inv)[2][k]
                if first_groom(inv, kits) < len(kits):
                    seen += 1
            out = C.apply(b, [{'inv': inv, 'look': None, 'shape': ends(-1)}])[0]
            only_body(b, out, inv, ALL_LAYERS, '%s %s beard' % (sv['name'], C.NAME[inv]))
    check(seen >= 8, 'the saves have look records with the barber’s hair or beard after the body (%d)' % seen, seen)
    # an older version's write: a slider kit after the beard (Save Garage before 1.60.0). The next slider edit moves it ahead.
    for sv in saves:
        b = sv['b']
        inv = 1
        _, ent, recs = entry(b, inv)
        k = next((k for k in faces(b, inv) if first_groom(inv, recs[k]) < len(recs[k])), None)
        if k is None:
            continue
        t = appearance(b)
        li = PA._where(t, inv)[0]
        at = {int(r['$key'], 16): i for i, r in enumerate(ent[PA.K_RECS])}
        late = SLIDERS[5]['opts'][-1][1]
        old = je.put(t, PA._PATH + [li, PA.K_RECS, at[k], PA.K_KITS], CL._text(recs[k] + [(late, CL.BASE)]))
        ents, secs, gaps, head, tail = money._load(b)
        secs[money._sec(ents, PA.SEC)] = old
        bad = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
        out = C.apply(bad, [{'inv': inv, 'look': None, 'shape': {SLIDERS[0]['id']: SLIDERS[0]['opts'][0][1]}}])[0]
        new = entry(out, inv)[2][k]
        check(late in {x for x, _ in new} and not any(x in LAYER for x, _ in new[first_groom(inv, new):]) and groom(inv, new) == groom(inv, recs[k]),
              '%s: a slider an older version put after Jason’s beard moves ahead of it with the next slider edit; the beard stays' % sv['name'])
        break
    else:
        check(False, 'a Jason save with a beard or hair after the body to repair')


# ---- part 4 ----

def part4(saves):
    b, s0, s1 = saves[0]['b'], SLIDERS[0], SLIDERS[1]
    wrong = [('an unknown layer', {'12345678': s0['opts'][0][1]}), ('a kit of another layer', {s0['id']: s1['opts'][0][1]}),
             ('a value that is no kit', {s0['id']: 'zzzzzzzz'}), ('a number', {s0['id']: 1}), ('upper-case hex', {s0['id']: s0['opts'][0][1].upper()}),
             ('nothing asked', {}), ('a list', [s0['id']]), ('another word', 'all'), ('too many layers', dict(ends(0), **{'aaaaaaaa': ''}))]
    for what, sh in wrong:
        check(apply(b, [{'inv': 0, 'look': None, 'shape': sh}]) == (None, 'unknown'), 'refused: ' + what)
    check(apply(b, [{'inv': 0, 'look': None}]) == (None, 'unknown'), 'refused: no look and no sliders')
    check(apply(b, [{'inv': 0, 'look': None, 'shape': {s0['id']: ''}}, {'inv': 0, 'look': None, 'shape': 'reset'}]) == (None, 'unknown'), 'refused: two choices for one character')
    check(apply(b, [{'inv': 2, 'look': None, 'shape': 'reset'}]) == (None, 'unknown'), 'refused: a third character')
    # parts of a look on (her own head back, the rest of Vicki's look still there): no body of her own to reset to
    on = C.apply(b, [{'inv': 0, 'look': 'vicki'}])[0]
    _, ent, recs = entry(on, 0)
    _, _, own = entry(b, 0)
    t = appearance(on)
    li = PA._where(t, 0)[0]
    at = {int(r['$key'], 16): i for i, r in enumerate(ent[PA.K_RECS])}
    mine = [x for x in own[PA.BASE] if CL.is_head('lucia', x[0])]
    half = [x for x in recs[PA.BASE] if not CL.is_head('lucia', x[0])] + mine
    t = je.put(t, PA._PATH + [li, PA.K_RECS, at[PA.BASE], PA.K_KITS], CL._text(half))
    ents, secs, gaps, head, tail = money._load(on)
    secs[money._sec(ents, PA.SEC)] = t
    mixed = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    if C.read(mixed)[0]['now'] == 'mixed':
        check(apply(mixed, [{'inv': 0, 'look': None, 'shape': 'reset'}]) == (None, 'unknown') and C.read(mixed)[0]['lookShape'] is None,
              'refused: reset while parts of another look are on')
        out = apply(mixed, [{'inv': 0, 'look': None, 'shape': {s0['id']: s0['opts'][3][1]}}])[0]
        check(out is not None and C.read(out)[0]['now'] == 'mixed' and C.read(out)[0]['shape'].get(s0['id']) == s0['opts'][3][1], 'a slider on parts of a look: written, it stays as it was')
    else:
        check(False, 'a save with parts of a look', C.read(mixed)[0]['now'])


# ---- part 5 ----

def part5(saves):
    pick = {SLIDERS[2]['id']: SLIDERS[2]['opts'][-1][1], SLIDERS[20]['id']: SLIDERS[20]['opts'][0][1]}
    cases = [(0, 'mandy', True), (0, 'mandy', False), (0, 'vicki', True), (0, 'briana', False), (1, 'hitman', True), (1, 'billy', False), (0, 'celine', False)]
    people = next(i for inv, i, sg, *_ in C._TABLE if inv == 0 and CL.PRESETS[('lucia', sg)].get('kind') == 'people')
    cases.append((0, people, False))
    for k, (inv, look, clothes) in enumerate(cases):
        sv = saves[k % len(saves)]
        b, nm = sv['b'], '%s on %s (%s)' % (look, C.NAME[inv], sv['name'])
        copy = C.own(b, inv)
        out, log = C.apply(b, [{'inv': inv, 'look': look, 'clothes': clothes, 'shape': pick, 'own': copy}])
        r = C.read(out)[inv]
        ls = C.look_shape(inv, look)
        check(r['now'] == look and all(r['shape'].get(x) == v for x, v in pick.items()) and log and log[0]['look'] == look,
              nm + ': the look and the sliders, read back', (r['now'], r['shape']))
        if ls is not None:
            check({x: v for x, v in r['shape'].items() if x not in pick} == {x: v for x, v in ls.items() if x not in pick},
                  nm + ': the other sliders are the look’s own')
        check(C.apply(out, [{'inv': inv, 'look': look, 'clothes': clothes, 'shape': pick, 'own': copy}]) == (out, []), nm + ': the same again changes nothing')
        check(r['again'] is False, nm + ': read() does not ask to put it on again')
        plain = C.apply(b, [{'inv': inv, 'look': look, 'clothes': clothes, 'own': copy}])[0]
        body = C.apply(plain, [{'inv': inv, 'look': None, 'shape': pick}])[0]
        check(C.read(body)[inv]['now'] == look and C.read(body)[inv]['clothes'] == C.read(plain)[inv]['clothes'], nm + ': sliders alone on the look keep the look and its clothes')
        only_body(plain, body, inv, set(pick), nm + ' (sliders on the look)')
        if ls is not None:
            reset = C.apply(body, [{'inv': inv, 'look': None, 'shape': 'reset'}])[0]
            rr = C.read(reset)[inv]
            f0 = {k2: sorted(v) for k2, v in entry(plain, inv)[2].items()}
            f1 = {k2: sorted(v) for k2, v in entry(reset, inv)[2].items()}
            check(rr['shape'] == C.read(plain)[inv]['shape'] and f0 == f1 and rr['again'] is False, nm + ': reset gives the look’s own body back (every kit)')
        else:
            check(apply(body, [{'inv': inv, 'look': None, 'shape': 'reset'}]) == (None, 'unknown'), nm + ': two kits on one layer: no reset to the look’s body')
        if copy:
            check(same_file(C.apply(out, [{'inv': inv, 'look': 'own', 'own': copy}])[0], b), nm + ': back with the kept copy: the whole save, sliders gone')


# ---- part 6 ----

ROWS = {'characters': True}
OUTFITS = dict(ROWS, playas=True, presets=True, outfitwear=True, garments=True, preset_kinds=None, body_sets=True)


def edited(b, changes, policy=OUTFITS):
    try:
        return money.patch(b, changes, policy)
    except money.SaveError as e:
        return None, str(e)


def part6(saves):
    b = saves[0]['b']
    rows = [x for x in money.scan(b, ROWS)['items'] if x['kind'] == 'characters']
    check(len(rows) == 2 and all(x['shape'] == {} and x['lookShape'] == {} and x['shapeSame'] is True and x['wornShape'] == {} for x in rows), 'the rows say the shape')
    pick = {SLIDERS[3]['id']: SLIDERS[3]['opts'][-2][1]}
    chg = {'src': 'characters', 'inv': 1, 'idx': 0, 'value': 0, 'newValue': 1, 'now': 'own', 'look': None, 'clothes': False, 'shape': pick, 'shapeNow': {}}
    out, log = edited(b, [chg])
    check(out and out == C.apply(b, [{'inv': 1, 'look': None, 'shape': pick}])[0], 'the editor writes what characters.apply writes', log)
    check(edited(b, [dict(chg, shapeNow={SLIDERS[0]['id']: SLIDERS[0]['opts'][0][1]})])[1] == 'stale_item', 'a change made on other sliders is stale')
    check(edited(b, [dict(chg, shape=None)])[1] == 'stale_item', 'no look and no sliders: stale')
    check(edited(b, [dict(chg, shape={'12345678': 'aaaaaaaa'})])[1] == 'playas_unknown', 'a bad slider through the editor: refused by name')
    row = [x for x in money.scan(out, ROWS)['items'] if x['kind'] == 'characters' and x['inv'] == 1][0]
    check(row['shape'] == pick, 'the row of the new save says the slider')
    # a saved outfit goes with the sliders alone, not with a look
    pr = [x for x in money.scan(b, OUTFITS)['items'] if x['kind'] == 'presets' and x['inv'] == 1]
    if pr and pr[0]['max'] > pr[0]['value']:
        v = pr[0]['value']
        put = lambda i: {'src': 'preset', 'inv': 1, 'idx': 0, 'value': v, 'newValue': v + 1, 'pick': [i]}      # noqa: E731
        i = next((i for i in range(56) if edited(b, [put(i)])[0]), None)
        if i is not None:
            both, _ = edited(b, [put(i), chg])
            other, _ = edited(b, [chg, put(i)])
            check(both and both == other == C.apply(edited(b, [put(i)])[0], [{'inv': 1, 'look': None, 'shape': pick}])[0],
                  'a saved outfit and the sliders alone in one edit, either order: both written')
            check(edited(b, [put(i), dict(chg, look='billy')])[1] == 'playas_with_outfits', 'a saved outfit with a look and sliders: refused as before')


# ---- --broken: the writer made wrong on purpose ----

def broken_runs(saves):
    """Each way of breaking the writer must make this test fail (the module's own check is off, as a broken one could be)."""
    real_shape, real_check, real_body = C._shape, C._check, CL.body_shape
    two = saves[:2]

    def run(parts):
        PASS.clear(), FAIL.clear()
        for p in parts:
            try:
                p(two)
            except Exception as e:                          # noqa: BLE001 - a crash is a failure too
                FAIL.append('crash %s' % type(e).__name__)
        return len(FAIL)

    def after_beard(who, kits, pick):                   # the bug of Save Garage before 1.60.0: sliders at the end
        rest = [x for x in kits if CL.SHAPE_LAYER.get(x[0]) not in pick]
        return rest + [(k, CL.BASE) for _, k in sorted(pick.items()) if k]

    def neighbour(who, kits, pick):                     # the next amount of the table instead of the asked one
        nxt = {k: s['opts'][(n + 1) % len(s['opts'])][1] for s in SLIDERS for n, (_, k) in enumerate(s['opts'])}
        return real_body(who, kits, {x: nxt.get(v, v) for x, v in pick.items()})

    def drops_kit(who, kits, pick):                     # one kit of the body lost on the way
        out = real_body(who, kits, pick)
        return [x for x in out if not (CL.SHAPE_LAYER.get(x[0]) and CL.SHAPE_LAYER[x[0]] not in C.CL.SLIDER_LAYERS)]

    def worn_too(t, inv, pick):                         # the outfit worn written too
        t = real_shape(t, inv, pick)
        s = C._state(t, inv)
        return C._write(t, s['li'], [C._set(s, PA.MAIN, CL.body_shape(C.WHO[inv], s['kits'][PA.MAIN] + [(SLIDERS[0]['opts'][0][1], CL.BASE)], {}))])

    def no_reset(inv, look, shape):                     # reset leaves the sliders in
        return {} if shape == 'reset' else shape

    out = []
    C._check = lambda *a, **k: None
    try:
        for name, patch, parts in (('sliders after the beard', ('body', after_beard), [part3]),
                                   ('the wrong amount', ('body', neighbour), [part1]),
                                   ('a body kit lost', ('body', drops_kit), [part2]),
                                   ('the outfit worn changed', ('shape', worn_too), [part2]),
                                   ('reset does nothing', ('pick', no_reset), [part2])):
            real_pick = C._pick
            if patch[0] == 'body':
                CL.body_shape = patch[1]
            elif patch[0] == 'shape':
                C._shape = patch[1]
            else:
                C._pick = patch[1]
            try:
                out.append((name, run(parts)))
            finally:
                CL.body_shape, C._shape, C._pick = real_body, real_shape, real_pick
    finally:
        C._check = real_check
    PASS.clear(), FAIL.clear()
    for name, n in out:
        print('broken writer: %-26s -> %d failed checks' % (name, n))
        check(n > 0, 'this test catches a broken writer: ' + name, n)


def main():
    paths = learn()
    if not paths:
        print('test_body_sliders_126: the 8 real saves are not on this PC (testdata/learn)')
        return 1
    saves = [{'name': p.stem, 'b': p.read_bytes()} for p in paths]
    if '--broken' in sys.argv:
        broken_runs(saves)
    else:
        for part in (part1, part2, part3, part4, part5, part6):
            t = time.time()
            part(saves)
            print('%s done (%.0f s)' % (part.__name__, time.time() - t), flush=True)
    print('test_body_sliders_126: %d/%d passed   (%.0f s)' % (len(PASS), len(PASS) + len(FAIL), time.time() - T0))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
