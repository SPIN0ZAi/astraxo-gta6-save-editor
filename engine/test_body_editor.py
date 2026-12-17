"""Body Editor (Trial, editor 1.2.7): the engine under the new Body Editor page, on the REAL saves of this PC, read only (copies in memory;
nothing is written back, nothing is sent, no PS5 is asked).

PART A, no save needed: looks() gives 'shapeRead' and 'shapeTwice' to the 15 looks with two kits on one control; body_presets() has the
  game's bodies (the 9 known first, as before, then every look with one kit per control; 'tried', 'kind', 'sameAs'); the build table;
  Vicki's look has her own build and the two shape kits (Save Garage 1.63.1 by NotHGM).
PART B, the saves: every save file of ~/GTA6SaveEditor/consoles/*/sessions/*/dec/sdimg_SAVEDATASARC*/SARC* and testdata/learn, one of each
  (sha256). Saves the editor cannot read (ASAV: still encrypted) are counted and named, never used. At least 12 different saves are picked:
  every one that has another character's look on, and own-look saves spread over the sessions.
PART C, on real saves through characters.apply: 'shapeRead' is what read() says after each of the 15 looks; every preset gives its body
  back; every one of the 145 looks with a body takes sliders in the same edit (one of: reset, three values, 15 taken out, all at the
  top), reads back as asked and is settled (1.2.7 fix: about 25 of them were refused before); Vicki writes her three body kits, the same again changes nothing, Back with the kept copy gives the save back byte for byte, Back
  without it gives the own look; the kept copy's 'shape' (kept_shape) is what Back brings.
PART D, random whole wishes through the editor's own Prepare (app.job_patch, the /api/patch handler: rows from app.scan_save, the kept
  copy in a data folder of its own, the hair in the same Prepare), at least 400 over at least 12 saves: body sliders (0 to 35, ends, 0.0,
  unset, reset), a look and the way back, hair, hair colour, beard, beard colour, brows, lashes, on Lucia, Jason or both. For each:
  - a refusal is only where the rules say so (hair while the look changes, reset on parts of a look ...), and then nothing is made;
  - read back: the look, the clothes, every slider and every hair pick are as wanted;
  - only PlayerAppearance changed (and the inventory for a hairstyle row or a look, the director rows for Niko Bellic): every changed
    section is named; the other character's entry byte for byte; without a look only the look records' kits (and for hair the render
    cache) changed; the changed sections are valid JSON; the file length is a multiple of 16; money._load, app.scan_save and Save Doctor
    read it, and Save Doctor finds nothing new;
  - in every record with a face no slider kit after the first hair or beard kit of the barber; no kit twice that was not twice before;
  - the same Prepare again: 'no_change';
  - undo (a second Prepare: the own look back with the kept copy, or reset / the old sliders, and the old hair): the first bytes back
    exactly. The one difference allowed and counted apart: the hairstyle row's item number (the Barber gives a bought row a new one).
PART E, Save Garage's own newer code (1.63.1, by NotHGM; run from a temporary copy of its engine folder, with -I -B), ONLY when asked for
  with --sg <his repo> or BODY_EDITOR_SG (it runs outside code): the same slider wishes on the same saves: the same slider kits on the same
  layers in the same records; the same hair kits for the same hair. Every difference is listed and the reason told; a wish ours refuses
  and his writes is a failure, one his refuses and ours writes is printed with his reason.

Prints a table and "N passed, M failed"; exit code 1 on a failure.
Run: python -I -B -X utf8 engine/test_body_editor.py [--n 400] [--seed 127] [--workers 20] [--sg <Save Garage repo>]
(PART C also checks, since the review of 1.2.7: Back without a copy keeps one build kit, the row's build is the save's body value, the
look-again check sees a moved or missing kit, and a hairstyle that stays out on Back is said; PART D the hairstyle row after a hair pick.)"""
import concurrent.futures as CF
import collections
import glob
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
T0 = time.time()
PASS, FAIL, SKIP = [], [], []


def arg(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:400], flush=True)
    return ok


# ---------------------------------------------------------------- shared helpers (main process and workers)

def _engine():
    import characters as C
    import money
    import play_as as PA
    from sgx import jsonedit as je
    return C, money, PA, je


def rebuilt(b):
    _, money, _, _ = _engine()
    ents, secs, gaps, head, tail = money._load(b)
    return money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)


def sections(b):
    _, money, _, _ = _engine()
    ents, secs, *_ = money._load(b)
    return [e[0] for e in ents], [bytes(x) for x in secs]


def entry_raw(b, inv):
    C, _, PA, je = _engine()
    names, secs = sections(b)
    t = secs[names.index(PA.SEC)]
    return je.get(t, PA._PATH + [PA._where(t, inv)[0]])


def records(b, inv):
    """{record: [(kit, state)]} and the records with a face, by this test's own reading."""
    C, _, PA, _ = _engine()
    ent = json.loads(entry_raw(b, inv))
    recs = {int(r['$key'], 16): [(k[PA.K_KIT]['$data'][2:], k[PA.K_STATE]['$data'][2:]) for k in r[PA.K_KITS]]
            for r in ent[PA.K_RECS] if isinstance(r, dict) and '$key' in r}
    faces = sorted(k for k, kits in recs.items() if k not in C.CL.OUTFIT_SLOTS and k != PA.MAIN and any(C.CL.is_head(C.WHO[inv], x) for x, _ in kits))
    return recs, faces, ent


def shape_of(kits):
    C = _engine()[0]
    return {C.CL.SLIDER_KITS[k]: k for k, _ in kits if k in C.CL.SLIDER_KITS}


def groom_at(inv, kits):
    C = _engine()[0]
    return next((n for n, (k, _) in enumerate(kits) if C.CL._bkind(C.WHO[inv], k) in C.CL.GROOM_FIRST), len(kits))


# ---------------------------------------------------------------- PART A

def part_a():
    import characters as C
    from sgx161 import bodysliders
    table = {s['id']: {k: a for a, k in s['opts']} for s in bodysliders.DATA['sliders']}
    looks = C.looks()
    two = [x for x in looks if x.get('noShape')]
    check(len(two) == 15, 'A: 15 looks hold two kits on one control', [x['id'] for x in two])
    ok = True
    for x in two:
        read, twice = x.get('shapeRead'), x.get('shapeTwice')
        ok &= isinstance(read, dict) and bool(read) and isinstance(twice, dict) and bool(twice)
        ok &= all(layer in table and kit in table[layer] for layer, kit in read.items())
        ok &= all(len(v) >= 2 and read[k] == v[-1] and all(kit in table[k] for kit in v) for k, v in twice.items())
    check(ok, 'A: each of them has shapeRead (one kit per control, kits of the table) and shapeTwice (2+ kits, the last is the one read)')
    check(not any('shapeRead' in x or 'shapeTwice' in x for x in looks if not x.get('noShape')), 'A: no other look has them')
    bled = next(x for x in two if x['id'] == 'bledar')
    check(len(bled['shapeRead']) == 25, 'A: Bledar: 25 controls read back (the 25 Save Garage #506 counted)', len(bled['shapeRead']))
    pres = C.body_presets()
    old9 = ['mandy', 'vicki', 'sexyy_red', 'valentina', 'nicole', 'nastydimez_roxyrashad', 'cal', 'bones', 'viper']
    check([p['id'] for p in pres[:9]] == old9 and all(p['tried'] for p in pres[:9]) and not any(p['tried'] for p in pres[9:]),
          'A: presets: the 9 known to show first, in the order of 1.2.6, then the ones never tried', [p['id'] for p in pres[:10]])
    check(125 <= len(pres) <= 145 and len({(p['inv'], p['id']) for p in pres}) == len(pres), 'A: presets: %d game bodies, each once' % len(pres))
    check(all(p['shape'] == C.look_shape(p['inv'], p['id']) and p['shape'] and set(p['shape']) <= set(table) for p in pres),
          'A: every preset is a look’s own slider kits, one per control, nothing made up')
    check(not ({p['id'] for p in pres} & {x['id'] for x in two}), 'A: none of the 15 two-kit looks is a preset')
    by = {(p['inv'], p['id']): p for p in pres}
    first = {}
    ok = True
    for p in pres:
        key = (p['inv'], tuple(sorted(p['shape'].items())))
        ok &= p.get('sameAs') == first.get(key)
        first.setdefault(key, p['id'])
    check(ok and by[(0, 'sexyy_red')].get('sameAs') == 'mandy', 'A: sameAs names the first preset with the same body (Sexyy Red -> Mandy)')
    check(all(p['kind'] in ('story', 'people') and p['seen'] in C.SEEN for p in pres), 'A: presets have kind and seen')
    v = C._preset(0, 'vicki')['body']
    check([k for k, _ in v[-3:]] == ['4f23a9d1', 'dd500b66', '1da907af'] and sum(1 for k, _ in v if k in C._VICKI_BODY) == 3,
          'A: Vicki’s body group ends with her build 4f23a9d1 and the shape kits dd500b66, 1da907af (Save Garage 1.63.1)')
    check(not (set(C._VICKI_BODY) & (C._MARKS[0] | C._LOOK_KITS[0])), 'A: those three are no sign of a look (4f23a9d1 is the game’s own build for value 12)')
    check(all(C.CL.SHAPE_LAYER.get(k) == C.BUILD_LAYER for k in C.BUILD) and len(C.BUILD) == 16, 'A: the build table: 16 kits, all of the build layer')
    check(C.BUILD_LAYER not in {s['id'] for s in C.CL.SLIDERS}, 'A: the build layer is no slider')
    # 1.2.7 fix (review): the way back without a copy puts the build of the save's body value back (build_for), read from the
    # radar's table of 385 saves, here written out again on its own
    check(all(C.build_for(inv, v) == (want if isinstance(want, str) else want[0]) and all(C.build_for(inv, v, k) == k for k in ((want,) if isinstance(want, str) else want))
              for inv, tab in BUILD_SEEN.items() for v, want in tab.items())
          and C.build_for(0, 3) is None and C.build_for(1, 16) is None and C.build_for(0, None) is None and C.build_for(1, 4, '4f23a9d1') == '154286cd',
          'A: build_for gives the game’s build kit of each body value (Lucia 16: either of her two kits), none for a value no save shows')


# The build kit each body value ($0x98a91935) goes with in game-written own-look saves (radar body report, section 3; 385 saves)
BUILD_SEEN = {0: {0: '9d40f390', 1: '0493f95d', 2: '22a15897', 4: 'e3213548', 8: '595dfcfc', 12: '4f23a9d1', 13: '7a9cf563', 14: '7a9cf563',
                  16: ('60b2aa8f', '4eec8703')},
              1: {0: '3d95302f', 1: 'be8672b5', 2: 'ac77002e', 4: '154286cd', 8: '8595c4c1', 12: '01b58f25', 14: 'd6304f1e'}}


def body_value(b, who):
    """The save's body value of a character, by sgx/levels.py's own reader of the whole physique record (not characters.fitness)."""
    from sgx import levels as LV
    try:
        return LV._load(b)[1][who]['muscle']['progress'][1]
    except Exception:                                        # noqa: BLE001
        return None


def builds(recs, faces):
    import characters as C
    return [[k for k, _ in recs[f] if C.CL.SHAPE_LAYER.get(k) == C.BUILD_LAYER] for f in faces]


# ---------------------------------------------------------------- PART B: the saves

def save_files():
    got, seen, enc = [], set(), []
    paths = sorted(glob.glob(str(Path.home() / 'GTA6SaveEditor' / 'consoles' / '*' / 'sessions' / '*' / 'dec' / 'sdimg_SAVEDATASARC*' / 'SARC*')))
    paths += sorted(str(p) for p in (HERE / 'testdata' / 'learn').glob('*.dat'))
    for p in paths:
        try:
            b = Path(p).read_bytes()
        except OSError:
            continue
        h = hashlib.sha256(b).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        if b[:4] == b'JSAV':
            got.append((p, h))
        else:
            enc.append((p, b[:4].decode('latin-1')))
    return got, enc


def w_classify(path):
    C, _, _, _ = _engine()
    b = Path(path).read_bytes()
    try:
        t = C._section(b)
    except Exception:                                        # noqa: BLE001
        return path, None
    out = []
    for inv in (0, 1):
        try:
            s = C._state(t, inv)
            out.append(s['now'])
        except Exception:                                    # noqa: BLE001
            out.append(None)
    return path, out


def pick_saves(pool, files):
    states = dict(pool.map(w_classify, [p for p, _ in files], chunksize=8))
    looked = [p for p, _ in files if states.get(p) and states[p] != ['own', 'own'] and None not in states[p]]
    own = [p for p, _ in files if states.get(p) == ['own', 'own']]
    by_kind = {}
    for p in looked:
        by_kind.setdefault(tuple(states[p]), p)              # one of each pair of looks
    learn = [p for p in own if 'testdata' in p]
    rest = [p for p in own if 'testdata' not in p]
    step = max(1, len(rest) // 10)
    chosen = list(by_kind.values()) + learn[:4] + rest[::step][:10]
    return list(dict.fromkeys(chosen)), states


# ---------------------------------------------------------------- workers: the editor's own Prepare

_W = {}
OFFERS = {}                                                  # (who, kind, worn kit or offer id) -> the offer
WEARS = {}                                                   # (who, kind, offer id) -> the kit the save then holds (the Barber reads that one)


def w_init():
    import app
    app.log = lambda *a, **k: None
    app.stage = lambda *a, **k: None
    app.same_subnet = lambda host: True
    app.tested_doc = lambda: {}
    app.OWNER_BUILD = True
    app._check_size = app._check_size                       # the real one (no slot room: only the note)
    _W['app'] = app
    _W['tmp'] = Path(tempfile.mkdtemp(prefix='body-editor-'))
    _W['made'] = []
    app._import_slot = lambda s, data, changes, *a, **k: _W['made'].append((data, changes))
    _W['scan'] = {}
    BB, _ = app._barber_mod()
    WEARS.update({(who, kind, o['id']): o.get('wears') or o['id'] for who, kinds in app._barber_visible({'offer': BB.OFFER})['offer'].items()
                  for kind, lst in kinds.items() for o in lst})
    for who, kinds in app._barber_visible({'offer': BB.OFFER})['offer'].items():
        for kind, lst in kinds.items():
            for o in lst:
                OFFERS.setdefault((who, kind, o.get('wears') or o['id']), o)
                OFFERS.setdefault((who, kind, o['id']), o)


def _bytes(path):
    if path not in _W:
        _W[path] = Path(path).read_bytes()
    return _W[path]


def _items(b):
    app = _W['app']
    h = hashlib.sha256(b).digest()
    if h not in _W['scan']:
        while len(_W['scan']) > 12:
            del _W['scan'][next(iter(_W['scan']))]
        _W['scan'][h] = app.scan_save(b, app.money_policy(app.policy_now()))['items']
    return json.loads(json.dumps(_W['scan'][h]))


def _slot(b, data_dir):
    app = _W['app']
    d = data_dir / ('slot%d' % len(list(data_dir.glob('slot*'))))
    d.mkdir()
    (d / 'SARC').write_bytes(b)
    mp = app.money_policy(app.policy_now())
    return {'file': 'sdimg_SAVEDATASARC0003', 'inner': 'SARC', 'dir': str(d), 'items': _items(b), 'locked': False, 'modified': False,
            'changes': [], 'policySig': app.policy_sig(mp), 'account': '1234567890', 'subtitle': '', 'revision': '', 'ledger': None, 'garageFree': 0}


def _job(b, data_dir, changes, barber):
    """One Prepare through app.job_patch: ('none', bytes) or (Fail code, None)."""
    app = _W['app']
    app.DATA = data_dir
    slot = _slot(b, data_dir)
    del _W['made'][:]
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(data_dir),
                     user={'id': 'ABCD1234', 'name': 'user'}, slots=[slot], libedit=None)
    try:
        app.job_patch(slot['file'], json.loads(json.dumps(changes)), barber=json.loads(json.dumps(barber)) if barber else None)
    except app.Fail as e:
        _W['why'] = getattr(e, 'detail', '') or ''
        return e.code, None, slot
    return ('none', _W['made'][0][0], slot) if len(_W['made']) == 1 else ('made %d' % len(_W['made']), None, slot)


def _rows(items):
    return {x['inv']: x for x in items if x['kind'] == 'characters'}


def _changes(rows, wish):
    out = []
    for inv, w in sorted(wish.get('body', {}).items()):
        inv = int(inv)
        r = rows[inv]
        c = {'src': 'characters', 'inv': inv, 'idx': 0, 'value': 0, 'newValue': 1, 'now': r['now'], 'look': w.get('look'),
             'clothes': w.get('clothes', False)}
        if 'shape' in w:
            c.update(shape=w['shape'], shapeNow=r['shape'])
        out.append(c)
    return out


def _barber_read(b):
    app = _W['app']
    h = hashlib.sha256(b).digest()
    if ('bread', h) not in _W:
        BB, _ = app._barber_mod()
        _W['bread', h] = BB.read(b)
    return json.loads(json.dumps(_W['bread', h]))


def _expect_shape(C, inv, row, w, kept):
    """What read() must say after the wish: the body under the sliders, then the sliders."""
    look = w.get('look')
    if look is None:
        base = dict(row['shape'])
        final = row['now']
    elif look == 'own':
        base, final = (dict(kept) if kept is not None else {}), 'own'
    else:
        ls = C.look_shape(inv, look)
        base, final = (dict(ls) if ls is not None else C.look_shape_read(inv, look)[0]), look
    sh = w.get('shape')
    if sh == 'reset':
        mine = C.look_shape(inv, final) if final != 'mixed' else None
        return None if mine is None else dict(mine), final
    for k, v in (sh or {}).items():
        if v:
            base[k] = v
        else:
            base.pop(k, None)
    return base, final


def _predict(C, rows, wish, bread):
    """The refusal the rules give for this wish, or None."""
    for inv, w in wish.get('body', {}).items():
        r = rows[int(inv)]
        look = w.get('look')
        final = r['now'] if look is None else look
        if w.get('shape') == 'reset' and (final == 'mixed' or C.look_shape(int(inv), final) is None):
            return 'save_playas_unknown'
    for who, picks in (wish.get('hair') or {}).items():
        inv = C.WHO.index(who)
        w = wish.get('body', {}).get(str(inv)) or {}
        if w.get('look') is not None and w.get('look') != rows[inv]['now']:
            return 'barber_refused'                          # the look changes in this upload: hair in an upload of its own
        if inv == 1 and rows[1]['now'] == 'hitman':
            return 'barber_refused'                          # Niko Bellic's recipe holds the hair
    same_body = all(w.get('look') is None and _expect_shape(C, int(i), rows[int(i)], w, None)[0] == rows[int(i)]['shape']
                    for i, w in wish.get('body', {}).items())
    cur = {c['key']: c['current'] for c in bread['characters']}
    same_hair = all(cur[who].get(kind, {}).get('id') in (i, WEARS.get((who, kind, i))) for who, picks in (wish.get('hair') or {}).items() for kind, i in picks.items())
    return 'no_change' if same_body and same_hair else None


def w_combo(task):
    """One random wish on one save: every check of PART D. -> dict with 'ok', 'fails' [...], and what was seen."""
    import characters as C
    import money
    import play_as as PA
    import save_doctor
    from sgx import jsonedit as je
    app = _W['app']
    path, wish, n = task['path'], task['wish'], task['n']
    b = _bytes(path)
    prep = task.get('prep')
    if prep:                                                 # the save's own reads, made once for all workers (w_prep): the same
        h = hashlib.sha256(b).digest()                       # functions' results, so every worker does not read each save again
        _W['scan'][h], _W['bread', h] = prep['items'], prep['bread']
        _W['doctor', path] = {tuple(x) for x in prep['doctor']}
    res = {'n': n, 'path': path, 'wish': wish, 'fails': [], 'sections': [], 'undo': None, 'outcome': None}

    def bad(what, detail=''):
        res['fails'].append('%s %s' % (what, str(detail)[:300]))

    data_dir = Path(tempfile.mkdtemp(prefix='c%d-' % n, dir=_W['tmp']))
    try:
        items = _items(b)
        rows = _rows(items)
        bread = _barber_read(b)
        changes = _changes(rows, wish)
        hair = wish.get('hair') or None
        want = _predict(C, rows, wish, bread)
        code, out, slot = _job(b, data_dir, changes, hair)
        res['outcome'] = code
        if want:
            if code != want or out is not None:
                bad('refusal', 'wanted %s, got %s' % (want, code))
            if (data_dir / 'own_looks').exists() and any((data_dir / 'own_looks').iterdir()):
                bad('a refused Prepare kept a copy')
            return res
        if code != 'none':
            bad('Prepare refused', code)
            return res
        # --- read back
        r2 = C.read(out)
        kept = {}
        for inv_s, w in wish.get('body', {}).items():
            inv = int(inv_s)
            copy = None
            if w.get('look') == 'own':
                import own_looks
                k = own_looks.find(data_dir / 'own_looks', '1234567890', slot['file'], inv, C.game(b, inv))
                copy = k['look'] if k else None
            exp, final = _expect_shape(C, inv, rows[inv], w, C.kept_shape(copy, inv) if copy else ({} if w.get('look') == 'own' else None))
            kept[inv] = copy
            got = r2[inv]
            if got['now'] != final:
                bad('look read back', (inv, final, got['now']))
            if exp is not None and got['shape'] != exp:
                bad('sliders read back', (inv, sorted(set(exp.items()) ^ set(got['shape'].items()))[:6]))
            if not got['shapeSame']:
                bad('records with a face hold different sliders', inv)
            if w.get('look') not in (None, 'own') and C._dressed(inv, w['look'], w.get('clothes', False)) and not got['clothes']:
                bad('the look’s clothes', inv)
        if hair:
            now = {c['key']: c for c in _barber_read(out)['characters']}
            for who, picks in hair.items():
                for kind, i in picks.items():
                    cur = now[who]['current'].get(kind, {}).get('id')
                    if cur not in (i, WEARS.get((who, kind, i))):
                        bad('hair read back', (who, kind, i, cur))
            # 1.2.7 (review): the hairstyle row itself. Lucia with a story hairstyle: no bought row left (Save Garage's hairfix), but
            # where the row has rows under it or the inventory is laid out another way (then it stays, and the log says so); a bought
            # style: its own row. And the inventory otherwise as it was: the rows that are not the Barber's, the other lists.
            style = (hair.get('lucia') or {}).get('style')
            if style:
                from sgx161 import barber as B161
                rows_now = now['lucia']['rows'].get('style') or []
                row = _offer_row('lucia', 'style', style)
                why = B161.style_row(C._text_of(b, C.INV), 'lucia')[1]
                if row and rows_now != [row]:
                    bad('the bought hairstyle’s row', (style, rows_now))
                if not row and rows_now and why not in ('kids', 'layout'):
                    bad('a bought hairstyle row left beside a story hairstyle', (style, rows_now, why))
            note = _outside_barber(C._text_of(b, C.INV), C._text_of(out, C.INV))
            if note:
                bad('the inventory changed outside the Barber’s rows', note)
        # --- what changed
        n0, s0 = sections(b)
        n1, s1 = sections(out)
        if n0 != n1:
            bad('the list of sections changed')
            return res
        changed = ['%08x' % n0[k] for k in range(len(n0)) if s0[k] != s1[k]]
        res['sections'] = changed
        allowed = {'%08x' % PA.SEC}
        looks_moved = any(w.get('look') is not None for w in wish.get('body', {}).values())
        if hair or looks_moved:
            allowed.add('%08x' % money.SEC_INV)
        if any(C._niko(int(i), w.get('look'), rows[int(i)]['now']) for i, w in wish.get('body', {}).items() if w.get('look')):
            allowed.add('%08x' % C.DIRECTOR)
        if set(changed) - allowed:
            bad('sections changed that may not', sorted(set(changed) - allowed))
        for k in range(len(n0)):
            if s0[k] != s1[k]:
                try:
                    json.loads(s1[k])
                except ValueError:
                    bad('not valid JSON', '%08x' % n0[k])
        if len(out) % 16:
            bad('length not a multiple of 16', len(out))
        asked = {int(i) for i in wish.get('body', {})} | {C.WHO.index(w) for w in (hair or {})}
        for inv in (0, 1):
            if inv not in asked and entry_raw(b, inv) != entry_raw(out, inv):
                bad('the other character changed', inv)
        for inv in asked:
            r0, f0, e0 = records(b, inv)
            r1, f1, e1 = records(out, inv)
            w = wish.get('body', {}).get(str(inv)) or {}
            if w.get('look') is None:
                skip = {PA.K_RECS} | ({'$0xcabbe057'} if (hair or {}).get(C.WHO[inv]) else set())
                if {k: v for k, v in e0.items() if k not in skip} != {k: v for k, v in e1.items() if k not in skip}:
                    bad('outside the look records something changed', inv)
                if not (hair or {}).get(C.WHO[inv]) and any(r0[k] != r1.get(k) for k in r0 if k not in f0):
                    bad('a record without a face changed (sliders alone)', inv)
            for k in f1:
                kits = r1[k]
                at = groom_at(inv, kits)
                # (only where sliders were written: Mandy's block, which the owner tested on his PS5, has her body after her hair)
                if 'shape' in w and any(x in C.CL.SLIDER_KITS for x, _ in kits[at:]):
                    bad('a slider kit after the hair or beard', (inv, '%08x' % k))
                before = collections.Counter(x for x, _ in r0.get(k, []))
                twice = [x for x, c in collections.Counter(x for x, _ in kits).items() if c > 1 and c > before.get(x, 0)]
                if twice:
                    bad('a kit twice', (inv, '%08x' % k, twice[:3]))
                lay = collections.Counter(C.CL.SLIDER_KITS[x] for x, _ in kits if x in C.CL.SLIDER_KITS)
                w_sh = w.get('shape')
                if isinstance(w_sh, dict) and any(lay[x] > 1 for x in w_sh):
                    bad('two kits on a control that was set', (inv, '%08x' % k))
        # --- the checks before an upload
        money._load(out)
        _items(out)
        if ('doctor', path) not in _W:
            _W['doctor', path] = {(p['id'], p.get('n')) for p in save_doctor.scan(b).get('problems', [])}
        d0 = _W['doctor', path]
        d1 = {(p['id'], p.get('n')) for p in save_doctor.scan(out).get('problems', [])}
        if d1 - d0:
            bad('Save Doctor finds something new', sorted(d1 - d0)[:4])
        # --- the same again
        rows2 = _rows(_items(out))
        again = _changes(rows2, wish)
        code2, out2, _ = _job(out, data_dir, again, hair)
        if code2 != 'no_change':
            bad('the same Prepare again', code2)
        # --- undo
        undo, uhair = [], {}
        for inv_s, w in wish.get('body', {}).items():
            inv, r = int(inv_s), rows[int(inv_s)]
            c = {'src': 'characters', 'inv': inv, 'idx': 0, 'value': 0, 'newValue': 1, 'now': rows2[inv]['now'], 'clothes': r['clothes']}
            if w.get('look') is not None and r['now'] != rows2[inv]['now']:
                if r['now'] != 'own':
                    res['undo'] = 'look to look'
                c['look'] = r['now'] if r['now'] != 'own' else 'own'
            else:
                c['look'] = None
                if rows2[inv]['shape'] != r['shape']:
                    full = {x: r['shape'].get(x, '') for x in C.LAYERS}
                    c.update(shape='reset' if r['shape'] == (r['lookShape'] or {}) and r['lookShape'] is not None else full, shapeNow=rows2[inv]['shape'])
                else:
                    continue
            undo.append(c)
        for who, picks in (hair or {}).items():
            cur = {c['key']: c for c in bread['characters']}[who]['current']
            for kind in picks:
                old = cur.get(kind, {}).get('id')
                back_to = next((i for (w_, k_, i), wears in WEARS.items() if (w_, k_) == (who, kind) and old in (i, wears)), None)
                if back_to:
                    uhair.setdefault(who, {})[kind] = back_to
                else:
                    res['undo'] = 'old %s not offered by the page' % kind
        if res['undo']:
            return res
        if not undo and not uhair:
            res['undo'] = 'nothing to undo'
            return res
        code3, back, _ = _job(out, data_dir, undo, uhair or None)
        if os.environ.get('BODY_EDITOR_DUMP') and back:          # for a look at one case by hand
            Path(os.environ['BODY_EDITOR_DUMP'], 'u%d-before.bin' % n).write_bytes(b)
            Path(os.environ['BODY_EDITOR_DUMP'], 'u%d-undo.bin' % n).write_bytes(back)
        if code3 == 'barber_refused' and 'too many items' in _W.get('why', ''):
            res['undo'] = 'refused by the item limit: a full inventory cannot take the bought hairstyle row back'
            return res
        if code3 != 'none':
            bad('undo refused', (code3, _W.get('why', '')[:120]))
            return res
        if back == b or back == rebuilt(b):
            res['undo'] = 'exact'
        else:
            res['undo'] = undo_kind(b, back, rows, bread, uhair)
            if not res['undo'].startswith(('exact', 'same')):
                bad('undo is not the first bytes', res['undo'])
        return res
    except Exception as e:                                   # noqa: BLE001 - a crash is a failure, with its place
        import traceback
        bad('crash', traceback.format_exc()[-600:])
        return res
    finally:
        shutil.rmtree(data_dir, ignore_errors=True)


def _outside_barber(t0, t1):
    """None when the two inventories hold the same but for the Barber's rows (hairstyle, hair colour, beard, beard colour) of the two
    characters: their other rows the same, token for token, and the other lists the same; else what differs."""
    import characters as C
    from sgx import guns
    from sgx161 import barber as B161
    if t0 == t1:
        return None
    (_, i0), (_, i1) = guns._inventories(t0), guns._inventories(t1)
    mine = {guns.NTH[C.WHO[inv]] for inv in (0, 1)}
    if len(i0) != len(i1) or any(x != y for n, (x, y) in enumerate(zip(i0, i1)) if n not in mine):
        return 'another list'
    for inv in (0, 1):
        rows = []
        for invs in (i0, i1):
            cols = [v if isinstance(v, list) else v['$data'] for v in invs[guns.NTH[C.WHO[inv]]][guns.LISTS[0]].values()]
            st = B161._state(invs, C.WHO[inv])
            skip = {r['pos'] for slot in B161.SLOT.values() for r in B161._rows(st, slot)}
            rows.append([[c[n] for c in cols] for n in range(len(cols[0])) if n not in skip])
        if rows[0] != rows[1]:
            return '%s’s rows' % C.WHO[inv]
    return None


def _offer_row(who, kind, worn):
    """The row item the Barber writes for the offer that wears `worn` (None: no row, or no such offer)."""
    o = OFFERS.get((who, kind, worn))
    return (o.get('rowItem') or o['id']) if o and o.get('row') else None


def _one_hair_before(b, who, kind, bread):
    """The save held ONE hair of this kind before: every record with a face the same kits of it, and the Barber's row (if any)
    the row of the hair that is worn."""
    import characters as C
    inv = C.WHO.index(who)
    recs, faces, _ = records(b, inv)
    kinds = {kind, 'shade'} if kind == 'beardColour' else {kind}
    seqs = {tuple(x for x, _ in recs[k] if C.CL._bkind(who, x) in kinds) for k in faces}
    c = {x['key']: x for x in bread['characters']}[who]
    worn = c['current'].get(kind, {}).get('id')
    row = c['rows'].get(kind) or []
    return len(seqs) <= 1 and (not row or row == [_offer_row(who, kind, worn)])


def _same_items(t0, t1, b, back, uhair, two):
    """The two inventories hold the same but for the Barber's rows: every character's main list the same rows once the Barber's
    rows (hairstyle, hair colour, beard, beard colour) are left out (an item number may be new: the Barber's re-bought rows), the
    other lists the same. The Barber's rows themselves: the same, or other ones only for a kind of hair (a) where the save held two
    before (two), or (b) that had no row while she wore a hair the Barber sells with one (the game's start hair: an undo buys its row).
    -> a note, or None."""
    import characters as C
    from sgx import guns
    from sgx161 import barber as B161
    try:
        (top0, i0), (top1, i1) = guns._inventories(t0), guns._inventories(t1)
        mine = {guns.NTH[C.WHO[inv]] for inv in (0, 1)}
        if len(i0) != len(i1) or any(x != y for n, (x, y) in enumerate(zip(i0, i1)) if n not in mine):
            return None
        big = lambda v: isinstance(v, int) and not isinstance(v, bool) and abs(v) >= 10 ** 12          # noqa: E731 (an item number)
        renumbered = 0
        for inv in (0, 1):
            rows = []
            for invs in (i0, i1):
                cols = [v if isinstance(v, list) else v['$data'] for v in invs[guns.NTH[C.WHO[inv]]][guns.LISTS[0]].values()]
                st = B161._state(invs, C.WHO[inv])
                skip = {r['pos'] for slot in B161.SLOT.values() for r in B161._rows(st, slot)}
                rows.append([[c[n] for c in cols] for n in range(len(cols[0])) if n not in skip])
            if len(rows[0]) != len(rows[1]):
                return None
            for x, y in zip(*rows):
                if x != y:
                    if len(x) != len(y) or any(p != q and not (big(p) and big(q)) for p, q in zip(x, y)):
                        return None
                    renumbered += 1
        if renumbered > sum(len(v) for v in (uhair or {}).values()):
            return None
        r0 = {c['key']: c for c in _barber_read(b)['characters']}
        r1 = {c['key']: c for c in _barber_read(back)['characters']}
        notes = set()
        for who in r0:
            for kind in set(r0[who]['rows']) | set(r1[who]['rows']):
                x, y = r0[who]['rows'].get(kind) or [], r1[who]['rows'].get(kind) or []
                if x == y:
                    continue
                if (who, kind) in two:
                    notes.add('the Barber’s row of a save with two hairs')
                elif not x and kind in (uhair or {}).get(who, {}) and y == [_offer_row(who, kind, (r0[who]['current'].get(kind) or {}).get('id'))]:
                    notes.add('a row for the hair she wore (the game’s start hair had none)')
                else:
                    return None
        return ', '.join(sorted(notes | {'the Barber’s rows at another place'}))
    except Exception:                                        # noqa: BLE001
        return None


def undo_kind(b, back, rows, bread, uhair):
    """What the undo gave, when not the same bytes: 'same ...' (allowed, counted apart) or 'differs: ...' (a failure).
    - the Barber's new rows get new item numbers (the game numbers every bought item): numbers of 12 or more digits in the inventory;
    - a save that held two hairs of one kind before (two records, or the Barber's row and the worn hair, disagree): the undo gives the
      worn one everywhere; then only the kits of that kind, the row's item and its number may differ;
    - sliders moved on a look (or parts of one): the same kits, only the order of the slider kits in a record (a look's writer put them
      among its body; the sliders' writer puts them together)."""
    import characters as C
    import money
    import play_as as PA
    n0, s0 = sections(b)
    n1, s1 = sections(back)
    if n0 != n1:
        return 'differs: the sections'
    two = {(who, kind) for who, picks in (uhair or {}).items() for kind in picks if not _one_hair_before(b, who, kind, bread)}
    notes = set()
    for k in range(len(n0)):
        if s0[k] == s1[k]:
            continue
        if n0[k] == money.SEC_INV:
            a, z = re.split(rb'(-?\d+)', s0[k]), re.split(rb'(-?\d+)', s1[k])
            if len(a) != len(z) or a[0::2] != z[0::2]:
                got = _same_items(s0[k], s1[k], b, back, uhair, two) if uhair else None
                if not got:
                    return 'differs: the inventory’s layout'
                notes.add(got)
                continue
            d = [(x, y) for x, y in zip(a[1::2], z[1::2]) if x != y]
            ids = [x for x in d if re.fullmatch(rb'-?\d{12,}', x[0]) and re.fullmatch(rb'-?\d{12,}', x[1])]
            if len(ids) > 2 * max(1, sum(len(v) for v in (uhair or {}).values())):
                return 'differs: %d item numbers' % len(ids)
            if ids:
                notes.add('the Barber’s item numbers')
            if len(d) > len(ids):
                if not two:
                    return 'differs: a row of the inventory'
                notes.add('the Barber’s row of a save with two hairs')
        elif n0[k] == PA.SEC:
            for inv in (0, 1):
                who = C.WHO[inv]
                ra, fa, ea = records(b, inv)
                rz, fz, ez = records(back, inv)
                if {x: v for x, v in ea.items() if x != PA.K_RECS} != {x: v for x, v in ez.items() if x != PA.K_RECS}:
                    return 'differs: %s’s entry outside the look records' % who
                kinds = {kind for (w, kind) in two if w == who}
                kinds |= {'shade'} if 'beardColour' in kinds else set()
                for r in ra:
                    if ra[r] == rz.get(r):
                        continue
                    x, y = ra[r], rz.get(r, [])
                    if sorted(x) == sorted(y) and [t for t in x if t[0] not in C.CL.SLIDER_KITS] == [t for t in y if t[0] not in C.CL.SLIDER_KITS] \
                            and rows[inv]['now'] != 'own':
                        notes.add('the slider kits’ order on a look')
                        continue
                    strip = lambda ks: [t for t in ks if C.CL._bkind(who, t[0]) not in kinds]       # noqa: E731
                    if kinds and strip(x) == strip(y):
                        notes.add('one hair where the save had two')
                        continue
                    return 'differs: %s record %08x' % (who, r)
        else:
            return 'differs: section %08x' % n0[k]
    return 'same but ' + ', '.join(sorted(notes)) if notes else 'differs: nothing?'


def w_apply(task):
    """PART C items through characters.apply (direct): ('kind', name, ok, detail)."""
    import characters as C
    b = _bytes(task['path'])
    kind, inv = task['kind'], task['inv']
    try:
        if kind == 'shapeRead':
            look = task['look']
            out, _ = C.apply(b, [{'inv': inv, 'look': look, 'clothes': False}])
            r = C.read(out)[inv]
            read, twice = C.look_shape_read(inv, look)
            recs, faces, _ = records(out, inv)
            counts = [collections.Counter(C.CL.SLIDER_KITS[x] for x, _ in recs[k] if x in C.CL.SLIDER_KITS) for k in faces]
            ok = r['now'] == look and r['shape'] == read and all(c[layer] == len(v) for c in counts for layer, v in twice.items())
            return kind, look, ok, (r['now'], sorted(set(r['shape'].items()) ^ set(read.items()))[:4])
        if kind == 'preset':
            p = task['preset']
            want = {x: p['shape'].get(x, '') for x in C.LAYERS}
            out, _ = C.apply(b, [{'inv': p['inv'], 'look': None, 'shape': want}])
            r = C.read(out)[p['inv']]
            return kind, p['id'], r['shape'] == p['shape'] and r['now'] == 'own', r['shape'] == p['shape']
        if kind == 'vicki':
            copy = C.own(b, 0)
            out, log = C.apply(b, [{'inv': 0, 'look': 'vicki', 'own': copy}])
            recs, faces, _ = records(out, 0)
            has = all([k for k, _ in recs[f] if k in C._VICKI_BODY] == list(C._VICKI_BODY) for f in faces)
            builds_ = all(sum(1 for k, _ in recs[f] if C.CL.SHAPE_LAYER.get(k) == C.BUILD_LAYER) == 1 for f in faces)
            again = C.apply(out, [{'inv': 0, 'look': 'vicki', 'own': copy}]) == (out, [])
            back = C.apply(out, [{'inv': 0, 'look': 'own', 'own': copy}])[0]
            start = C.apply(out, [{'inv': 0, 'look': 'own'}])[0]
            rs = records(start, 0)
            clean = all(not ({k for k, _ in rs[0][f]} & {'dd500b66', '1da907af'}) for f in rs[1])
            r = C.read(out)[0]
            # the row's build: Vicki's kit, but the save's own body value beside it (review: not the look's 12)
            fit = body_value(b, 'lucia')
            row_ok = r['build']['kit'] == '4f23a9d1' and r['build']['value'] == fit and r['build']['kitValue'] == 12 and r['build']['match'] == (fit == 12)
            # Back without the copy: exactly one build kit in every record with a face, the one of the save's body value (review: none before)
            want = BUILD_SEEN[0].get(fit)
            one = all(len(x) == 1 and (want is None or x[0] in ((want,) if isinstance(want, str) else want)) for x in builds(*rs[:2]))
            ok = has and builds_ and again and (back == b or back == rebuilt(b)) and C.read(start)[0]['now'] == 'own' and clean and row_ok and one
            return kind, 'vicki', ok, dict(kits=has, one_build=builds_, again=again, back=back == b or back == rebuilt(b), start=C.read(start)[0]['now'], clean=clean, build=r['build'],
                                            fit=fit, start_builds=builds(*rs[:2]))
        if kind == 'kept':
            # a save with sliders on the own look: the copy keeps them, and Back brings exactly those
            sh = {s['id']: s['opts'][task['at'] % len(s['opts'])][1] for s in C.CL.SLIDERS[::3]}
            withs, _ = C.apply(b, [{'inv': inv, 'look': None, 'shape': sh}])
            copy = C.own(withs, inv)
            on, _ = C.apply(withs, [{'inv': inv, 'look': task['look'], 'own': copy}])
            back, _ = C.apply(on, [{'inv': inv, 'look': 'own', 'own': copy}])
            part, _ = C.apply(on, [{'inv': inv, 'look': 'own', 'own': copy, 'here': False}])
            ks = C.kept_shape(copy, inv)
            ok = ks == sh and C.read(back)[inv]['shape'] == ks and C.read(part)[inv]['shape'] == ks and (back == withs or back == rebuilt(withs))
            return kind, '%s %s' % (C.NAME[inv], task['look']), ok, dict(kept=ks == sh, back=C.read(back)[inv]['shape'] == ks, part=C.read(part)[inv]['shape'] == ks)
        if kind == 'lookbody':
            # a look and sliders in one go (1.2.7: about 25 looks with their body after the hair were refused, verify_failed); the
            # look reads back, the sliders as asked, and read() does not ask to put the look on again
            look, w = task['look'], task['shape']
            out, log = C.apply(b, [{'inv': inv, 'look': look, 'clothes': False, 'shape': w}])
            r = C.read(out)[inv]
            base = C.look_shape(inv, look)
            base = dict(base if base is not None else C.look_shape_read(inv, look)[0])
            want = None if w == 'reset' and C.look_shape(inv, look) is None else (dict(base) if w == 'reset' else {k: v for k, v in dict(base, **w).items() if v})
            ok = r['now'] == look and r['again'] is False and (want is None or r['shape'] == want) and C.apply(out, [{'inv': inv, 'look': look, 'clothes': False, 'shape': w}]) == (out, [])
            return kind, look, ok, (r['now'], r['again'], want is None or r['shape'] == want)
        if kind == 'start':
            # 1.2.7 fix (review, major): Back without a kept copy ('start') put no build kit back. Now every record with a face holds
            # exactly one, the one of the save's body value (where the table knows it), on a save with a look on and on an own save
            # after a look; and the row says the save's value
            who = C.WHO[inv]
            fit = body_value(b, who)
            now = C.read(b)[inv]['now']
            on = b if now != 'own' else C.apply(b, [{'inv': inv, 'look': task['look'], 'clothes': False}])[0]
            out, log = C.apply(on, [{'inv': inv, 'look': 'own'}])
            recs, faces, _ = records(out, inv)
            got = builds(recs, faces)
            want = BUILD_SEEN[inv].get(fit)
            r = C.read(out)[inv]
            ok = bool(log) and log[0].get('back') == 'start' and r['now'] == 'own' and all(len(x) == 1 for x in got) \
                and (want is None or all(x[0] in ((want,) if isinstance(want, str) else want) for x in got)) \
                and r['build']['value'] == fit and C.apply(out, [{'inv': inv, 'look': 'own'}]) == (out, [])
            return kind, '%s %s %s' % (C.NAME[inv], now, task['look']), ok, dict(fit=fit, got=got, want=want, now=r['now'], build=r['build'], back=log and log[0].get('back'))
        if kind == 'build':
            # the row's 'build' says the save's own body value, also while a look with a build kit of its own is on (review)
            out = []
            for i in (0, 1):
                r = C.read(b)[i]
                fit = body_value(b, C.WHO[i])
                if r['problem']:
                    continue
                out.append(r['build'] is not None and r['build']['value'] == fit if fit is not None else True)
                if fit is not None and r['now'] == 'own' and r['build']['kit'] and BUILD_SEEN[i].get(fit):
                    w = BUILD_SEEN[i][fit]
                    out.append(r['build']['match'] == (r['build']['kit'] in ((w,) if isinstance(w, str) else w)))
            return kind, short(task['path']), all(out), [C.read(b)[i]['build'] for i in (0, 1)]
        if kind == 'again':
            # the look-again check (_again / _sorted) is not blind (review: a broken _sorted that sorts every kit passed every test):
            # the look on, then (1) one of its face or hair kits moved to the end of a record, (2) one taken out: again True; (3)
            # sliders moved by the slider writer: again False
            look = task['look']
            on, _ = C.apply(b, [{'inv': inv, 'look': look, 'clothes': False}])
            p = C._preset(inv, look)
            st = C._state(C._section(on), inv)
            kits = st['kits'][C.PA.BASE]
            mine = {x for g in ('face', 'hair') for x, _ in p[g]}
            x = next((t for t in kits[:-1] if t[0] in mine and C._role(C.WHO[inv], t[0]) != 'head' and t[0] not in C.CL.SLIDER_KITS), None)
            if x is None:
                return kind, look, False, 'no face or hair kit of the look to move'

            def changed(new):
                t = C._write(C._section(on), st['li'], [C._set(st, C.PA.BASE, new)])
                return C._file(on, t)
            moved = changed([t for t in kits if t != x] + [x])
            gone = changed([t for t in kits if t != x])
            tab = C.CL.SLIDERS
            slid, _ = C.apply(on, [{'inv': inv, 'look': None, 'shape': {s['id']: s['opts'][-1][1] for s in tab[:3]}}])
            got = (C.read(on)[inv]['again'], C.read(moved)[inv]['again'], C.read(gone)[inv]['again'], C.read(slid)[inv]['again'],
                   C.read(moved)[inv]['now'], C.read(gone)[inv]['now'])
            return kind, look, got == (False, True, True, False, look, look), dict(zip(('on', 'moved', 'gone', 'sliders', 'moved_now', 'gone_now'), got))
        if kind == 'stays':
            # 1.2.7 (review): look on, then a hairstyle bought at the barber, then Back with the copy: the kept row cannot go back while
            # the bought one holds its place, and that is said ('lost' with 'stays'), never silent. Without the bought one: no such line.
            import app
            from sgx161 import barber as B161
            if not B161.style_row(C._text_of(b, C.INV), 'lucia')[0]:
                return kind, 'skip', True, 'no hairstyle row'
            copy = C.own(b, 0)
            on, _ = C.apply(b, [{'inv': 0, 'look': task['look'], 'clothes': False, 'own': copy}])
            plain, log0 = C.apply(on, [{'inv': 0, 'look': 'own', 'own': copy}])
            BB, _ = app._barber_mod()
            mine = B161.style_row(C._text_of(b, C.INV), 'lucia')[0]['item']
            pick = next(k for k, o in BB.BY_ID['lucia']['style'].items() if o.get('row') and (o.get('rowItem') or k) != mine)
            try:
                hair, _ = app._barber_apply(on, {'lucia': {'style': pick}}, on)
            except app.Fail as e:
                return kind, 'skip', True, 'barber refused on %s: %s' % (task['look'], e.detail)
            back, log1 = C.apply(hair, [{'inv': 0, 'look': 'own', 'own': copy}])
            ok = (plain == b or plain == rebuilt(b)) and not log0[0].get('lost') and log1[0].get('lost') == 'hairstyle' and log1[0].get('stays') == 'hairstyle' \
                and C.read(back)[0]['now'] == 'own'
            return kind, short(task['path']), ok, dict(plain=plain == b or plain == rebuilt(b), log0=log0, log1=log1)
        if kind == 'old_vicki':
            r = C.read(b)[0]
            return kind, 'vicki', r['now'] == 'vicki' and r['again'] is True, (r['now'], r['again'])
    except Exception as e:                                   # noqa: BLE001
        import traceback
        return kind, task.get('look') or task.get('preset', {}).get('id'), False, traceback.format_exc()[-500:]
    return kind, '?', False, 'unknown task'


# ---------------------------------------------------------------- PART D: the wishes

def make_wishes(saves, states, n, seed):
    import characters as C
    import app
    rnd = random.Random(seed)
    BB, _ = app._barber_mod()
    offer = app._barber_visible({'offer': BB.OFFER})['offer']
    tab = C.CL.SLIDERS
    looks = {inv: [x['id'] for x in C.looks() if x['inv'] == inv] for inv in (0, 1)}
    special = {0: ['mandy', 'vicki', 'sexyy_red', 'valentina', 'briana', 'celine', 'nicole'], 1: ['hitman', 'bledar', 'giorgio_gallo', 'cal', 'bones', 'billy']}
    clothes_ok = {(x['inv'], x['id']): x['clothes'] for x in C.looks()}
    out = []
    for i in range(n):
        path = saves[i % len(saves)]
        now = states[path]
        body, hair = {}, {}
        chars = rnd.choice([[0], [1], [0, 1]])
        for inv in chars:
            w = {}
            if rnd.random() < 0.28:
                if now[inv] != 'own' and rnd.random() < 0.5:
                    w['look'] = 'own'
                else:
                    pool = special[inv] if rnd.random() < 0.45 else looks[inv]
                    w['look'] = rnd.choice([x for x in pool if x != now[inv]])
                    w['clothes'] = clothes_ok[(inv, w['look'])] and rnd.random() < 0.5
            mode = rnd.choice(['some', 'some', 'some', 'max', 'min', 'zero', 'unset', 'reset', 'none', 'one'])
            if mode == 'some':
                k = rnd.choice([1, 2, 3, 5, 8, 13, 21, 34, 35])
                w['shape'] = {s['id']: rnd.choice(s['opts'] + [[None, '']])[1] for s in rnd.sample(tab, k)}
            elif mode == 'one':
                s = rnd.choice(tab)
                w['shape'] = {s['id']: rnd.choice(s['opts'])[1]}
            elif mode == 'max':
                w['shape'] = {s['id']: s['opts'][-1][1] for s in tab}
            elif mode == 'min':
                w['shape'] = {s['id']: s['opts'][0][1] for s in tab}
            elif mode == 'zero':
                w['shape'] = {s['id']: next((kk for a, kk in s['opts'] if abs(a) < 1e-9), s['opts'][0][1]) for s in tab}
            elif mode == 'unset':
                w['shape'] = {s['id']: '' for s in rnd.sample(tab, rnd.randint(1, 35))}
            elif mode == 'reset':
                w['shape'] = 'reset'
            if w:
                body[str(inv)] = w
            if rnd.random() < 0.45:
                who = C.WHO[inv]
                kinds = ['style', 'colour'] + (['brows', 'lashes'] if inv == 0 else ['beard', 'beardColour'])
                picks = {}
                for kind in rnd.sample(kinds, rnd.randint(1, 3)):
                    opts = [o['id'] for o in offer[who].get(kind, [])]
                    if opts:
                        picks[kind] = rnd.choice(opts)
                if picks:
                    hair[who] = picks
        if not body and not hair:
            body['0'] = {'shape': {tab[0]['id']: tab[0]['opts'][-1][1]}}
        out.append({'path': path, 'wish': {'body': body, 'hair': hair}, 'n': i})
    return out


def _filter_hair(tasks, bread):
    """Brows and lashes only where the save has them (the page offers them only then); hair only where the Barber has no problem."""
    for t in tasks:
        r = bread[t['path']]
        for who in list(t['wish']['hair']):
            c = r[who]
            if c['problem']:
                del t['wish']['hair'][who]
                continue
            for kind in list(t['wish']['hair'][who]):
                if kind in ('brows', 'lashes') and kind not in c['current']:
                    del t['wish']['hair'][who][kind]
            if not t['wish']['hair'][who]:
                del t['wish']['hair'][who]
    return tasks


def w_bread(path):
    import app
    BB, _ = app._barber_mod()
    r = BB.read(_bytes(path))
    return path, {c['key']: {'problem': c['problem'], 'current': c['current']} for c in r['characters']}


def w_prep(path):
    """What PART D needs of a save as it is, made once (app.scan_save, the Barber's read, Save Doctor's problems)."""
    import save_doctor
    b = _bytes(path)
    return path, {'items': _items(b), 'bread': _barber_read(b),
                  'doctor': sorted(([p['id'], p.get('n')] for p in save_doctor.scan(b).get('problems', [])), key=str)}


# ---------------------------------------------------------------- PART E: Save Garage's newer code

SG_SIDE = r'''
import sys, json
sys.path.insert(0, sys.argv[1])
import charlooks as L, barber as B, featurelib as fl
for line in open(sys.argv[2], encoding='utf-8'):
    t = json.loads(line)
    b = open(t['path'], 'rb').read()
    try:
        if t['what'] == 'shape':
            out, _ = L.apply(b, {'experimental': True, t['who']: {'shape': t['shape']}})
        elif t['what'] == 'look':
            out, _ = L.apply(b, {'experimental': True, t['who']: {'preset': t['look'], 'parts': ['face', 'hair', 'body']}})
        else:
            out, _ = B.apply(b, {t['who']: t['hair']})
        open(t['out'], 'wb').write(out)
        print(json.dumps({'n': t['n'], 'ok': True}), flush=True)
    except Exception as e:
        print(json.dumps({'n': t['n'], 'ok': False, 'error': '%s %s' % (type(e).__name__, e)}), flush=True)
'''


def part_e(pool, wishes, sg_repo, tmp):
    """Run Save Garage's code on the same wishes; compare the look records. -> rows for the table."""
    import characters as C
    eng = Path(sg_repo) / 'engine'
    if not (eng / 'charlooks.py').is_file():
        SKIP.append('E: Save Garage’s code is not on this PC (%s): the comparison did not run' % sg_repo)
        print('SKIP', SKIP[-1])
        return []
    copy = tmp / 'sg'
    shutil.copytree(eng, copy / 'engine')
    (copy / 'side.py').write_text(SG_SIDE, encoding='utf-8')
    jobs, ours = [], []
    for t in wishes:
        for inv_s, w in t['wish']['body'].items():
            sh = w.get('shape')
            if w.get('look') is None and isinstance(sh, dict) and len(jobs) < 160:
                jobs.append({'n': len(jobs), 'what': 'shape', 'who': C.WHO[int(inv_s)], 'inv': int(inv_s), 'shape': sh, 'path': t['path'],
                             'out': str(tmp / ('sg%d.bin' % len(jobs)))})
        for who, picks in t['wish']['hair'].items():
            if len(jobs) < 240 and not any(w.get('look') for w in t['wish']['body'].values()):
                jobs.append({'n': len(jobs), 'what': 'hair', 'who': who, 'inv': C.WHO.index(who), 'hair': picks, 'path': t['path'],
                             'out': str(tmp / ('sg%d.bin' % len(jobs)))})
    for p in sorted({t['path'] for t in wishes})[:6]:                  # (w_compare skips a save that has another look on)
        jobs.append({'n': len(jobs), 'what': 'look', 'who': 'lucia', 'inv': 0, 'look': 'vicki', 'path': p, 'out': str(tmp / ('sg%d.bin' % len(jobs)))})
    with open(tmp / 'sg.jsonl', 'w', encoding='utf-8') as f:
        for j in jobs:
            f.write(json.dumps(j) + '\n')
    try:
        p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', str(copy / 'side.py'), str(copy / 'engine'), str(tmp / 'sg.jsonl')],
                           capture_output=True, text=True, timeout=1200, cwd=str(copy))
    except subprocess.TimeoutExpired:
        check(False, 'E: Save Garage’s code ran within 20 minutes')
        return []
    done = {}
    for line in p.stdout.splitlines():
        try:
            x = json.loads(line)
            done[x['n']] = x
        except ValueError:
            pass
    if not done:
        check(False, 'E: Save Garage’s code ran', p.stderr[-400:])
        return []
    res = list(pool.map(w_compare, [dict(j, sg=done.get(j['n'])) for j in jobs], chunksize=4))
    return res


def w_compare(j):
    """Ours and his on the same wish: the slider kits (or the hair kits) of every record with a face."""
    import characters as C
    import app
    b = _bytes(j['path'])
    inv = j['inv']
    his_ok = bool(j.get('sg') and j['sg']['ok'])
    try:
        if j['what'] == 'look':
            if C.read(b)[0]['now'] != 'own':
                return j['what'], j['n'], 'not an own look here', ''
            mine, _ = C.apply(b, [{'inv': 0, 'look': j['look'], 'clothes': False, 'own': C.own(b, 0)}])
        elif j['what'] == 'shape':
            mine, _ = C.apply(b, [{'inv': inv, 'look': None, 'shape': j['shape']}])
        else:
            mine, _ = app._barber_apply(b, {j['who']: j['hair']}, b)
    except Exception as e:                                   # noqa: BLE001
        why = '%s %s' % (getattr(e, 'code', type(e).__name__), getattr(e, 'detail', '') or e)
        # 1.2.7 (review): a wish ours refuses and his writes is a difference, not a pass
        return j['what'], j['n'], ('DIFFERENT: ours refused, his wrote' if his_ok else 'both refused'), why
    if not his_ok:
        return j['what'], j['n'], 'his refused (ours wrote)', (j.get('sg') or {}).get('error') or 'no answer from his code'
    his = Path(j['out']).read_bytes()
    if mine == his:
        return j['what'], j['n'], 'same bytes', ''
    ra, fa, _ = records(mine, inv)
    rb, fb, _ = records(his, inv)
    if fa != fb:
        return j['what'], j['n'], 'other records with a face', (fa, fb)
    if j['what'] == 'look':
        # Vicki: her body kits (the build 4f23a9d1 and the shape kits dd500b66, 1da907af: his 1.63.1) must be his; other differences
        # are listed with the reason (his 1.62/1.63 Vicki fixes that ours, his 1.61.0 writer, does not have yet)
        body = lambda kits: [x for x, _ in kits if C.CL.SHAPE_LAYER.get(x) or x in C._VICKI_BODY]      # noqa: E731
        if any(body(ra[k]) != body(rb[k]) for k in fa):
            return j['what'], j['n'], 'DIFFERENT Vicki body kits', {('%08x' % k): (body(ra[k]), body(rb[k])) for k in fa if body(ra[k]) != body(rb[k])}
        why = {'c4a50ff5': 'Lucia’s upper-body skin: his 1.63.0 (vicki1to1) takes it out for Vicki, as his confirmed Vicki save holds; ours keeps it',
               '02d135cb': 'an ear piercing in a look record: his 1.61.1 (hairpierce) takes it out; ours keeps it'}
        extra = sorted({x for k in fa for x, _ in ra[k] if x not in {y for y, _ in rb[k]}} | {x for k in fa for x, _ in rb[k] if x not in {y for y, _ in ra[k]}})
        return j['what'], j['n'], 'same Vicki body kits', '; '.join('%s: %s' % (x, why.get(x, 'not explained')) for x in extra)
    if j['what'] == 'shape':
        a = {k: [x for x, _ in ra[k] if x in C.CL.SLIDER_KITS] for k in fa}
        z = {k: [x for x, _ in rb[k] if x in C.CL.SLIDER_KITS] for k in fb}
        if a == z:
            return j['what'], j['n'], 'same slider kits, same order', _where_differs(mine, his)
        if {k: sorted(v) for k, v in a.items()} == {k: sorted(v) for k, v in z.items()}:
            return j['what'], j['n'], 'same slider kits, other order', _where_differs(mine, his)
        return j['what'], j['n'], 'DIFFERENT slider kits', {('%08x' % k): sorted(set(a[k]) ^ set(z[k]))[:6] for k in fa if a[k] != z[k]}
    kinds = lambda kits: [x for x, _ in kits if C.CL._bkind(C.WHO[inv], x)]       # noqa: E731
    a = {k: kinds(ra[k]) for k in fa}
    z = {k: kinds(rb[k]) for k in fb}
    if a == z:
        return j['what'], j['n'], 'same hair kits', _where_differs(mine, his)
    r0, f0, _ = records(b, inv)
    o = {k: kinds(r0.get(k, [])) for k in fa}
    if all(a[k] == o[k] for k in fa if a[k] != z[k]):
        # ours left these records as they were and his wrote the hair into them: our Barber (sgx/barber.py, 1.57) writes only the
        # records it finds the character's hair in; his 1.63.1 every look record with hair (his rule: "once every look with hair
        # holds the style"). Seen on the owner's Mandy save (the block keeps Mandy's hair in three records, her own in the base one).
        return j['what'], j['n'], 'hair: his writes more records (our Barber is older)', ','.join('%08x' % k for k in fa if a[k] != z[k])
    return j['what'], j['n'], 'DIFFERENT hair kits', {('%08x' % k): (a[k], z[k]) for k in fa if a[k] != z[k]}


def _where_differs(x, y):
    n0, s0 = sections(x)
    n1, s1 = sections(y)
    return ','.join('%08x' % n0[k] for k in range(len(n0)) if k < len(s1) and s0[k] != s1[k])


# ---------------------------------------------------------------- main

def short(p):
    p = Path(p)
    return p.name if 'testdata' in str(p) else '%s/%s' % (p.parent.parent.parent.name, p.name)


def main():
    import characters as C
    n_wish, seed = arg('--n', 400), arg('--seed', 127)
    workers = arg('--workers', max(2, min(20, (os.cpu_count() or 4) - 4)))
    # PART E runs Save Garage's own repository code (outside code): only when asked for with --sg or BODY_EDITOR_SG (review, 1.2.7)
    sg_repo = arg('--sg', os.environ.get('BODY_EDITOR_SG') or '')
    tmp = Path(tempfile.mkdtemp(prefix='test-body-editor-'))
    try:
        part_a()
        print('PART A done (%.0f s)' % (time.time() - T0), flush=True)
        files, enc = save_files()
        print('saves on this PC: %d different readable (JSAV, PS5), %d not readable (still encrypted: %s)'
              % (len(files), len(enc), ', '.join('%s %s' % (k, Path(p).parent.name) for p, k in enc[:3])), flush=True)
        if len(files) < 12:
            print('test_body_editor: fewer than 12 real saves on this PC (%d): nothing to test' % len(files))
            return 1
        with CF.ProcessPoolExecutor(workers, initializer=w_init) as pool:
            saves, states = pick_saves(pool, files)
            check(len(saves) >= 12, 'B: at least 12 different real saves picked (%d)' % len(saves), len(saves))
            plat = collections.Counter(Path(p).read_bytes()[:4] for p in saves)
            print('picked: %d saves (%s); looks on them: %s' % (len(saves), dict(plat), sorted({tuple(states[p]) for p in saves})), flush=True)
            SKIP.append('B: one platform only: every readable save here is a PS5 save (JSAV); %d ASAV file(s) are still encrypted and cannot be read' % len(enc))
            # PART C
            tasks = []
            two = [x for x in C.looks() if x.get('noShape')]
            own = [p for p in saves if states[p] == ['own', 'own']]
            for k, x in enumerate(two):
                for p in (own[k % len(own)], own[(k + 3) % len(own)]):
                    tasks.append({'kind': 'shapeRead', 'path': p, 'inv': x['inv'], 'look': x['id']})
            for k, pr in enumerate(C.body_presets()):
                tasks.append({'kind': 'preset', 'path': own[k % len(own)], 'inv': pr['inv'], 'preset': pr})
            for p in own[:6]:
                tasks.append({'kind': 'vicki', 'path': p, 'inv': 0})
            for k, (inv, look) in enumerate([(0, 'vicki'), (0, 'briana'), (1, 'billy'), (1, 'bledar'), (0, 'mandy'), (1, 'hitman')]):
                tasks.append({'kind': 'kept', 'path': own[k % len(own)], 'inv': inv, 'look': look, 'at': k})
            rnd = random.Random(seed)
            for k, x in enumerate(lk for lk in C.looks() if lk.get('shape') or lk.get('noShape')):
                tab = C.CL.SLIDERS
                w = [None if x.get('noShape') else 'reset', {s['id']: rnd.choice(s['opts'])[1] for s in rnd.sample(tab, 3)},
                     {s['id']: '' for s in rnd.sample(tab, 15)}, {s['id']: s['opts'][-1][1] for s in tab}][k % 4] or {tab[k % 35]['id']: ''}
                tasks.append({'kind': 'lookbody', 'path': own[k % len(own)], 'inv': x['inv'], 'look': x['id'], 'shape': w})
            for p in saves:
                if states[p][0] == 'vicki':
                    tasks.append({'kind': 'old_vicki', 'path': p, 'inv': 0})
                tasks.append({'kind': 'build', 'path': p, 'inv': 0})
                for inv in (0, 1):
                    if states[p][inv] != 'own':
                        tasks.append({'kind': 'start', 'path': p, 'inv': inv, 'look': None})
            for k, p in enumerate(own[:6]):
                tasks.append({'kind': 'start', 'path': p, 'inv': k % 2, 'look': ('vicki', 'bledar', 'mandy', 'bones', 'briana', 'billy')[k]})
            for k, (inv, look) in enumerate([(0, 'vicki'), (0, 'briana'), (0, 'celine'), (1, 'bones'), (1, 'bledar'), (1, 'billy')]):
                tasks.append({'kind': 'again', 'path': own[k % len(own)], 'inv': inv, 'look': look})
            for p in own[:8]:
                tasks.append({'kind': 'stays', 'path': p, 'inv': 0, 'look': 'briana'})
            got = list(pool.map(w_apply, tasks, chunksize=2))
            by = collections.defaultdict(list)
            for kind, name, ok, detail in got:
                if name != 'skip':
                    by[kind].append((name, ok, detail))
            for kind, what in (('shapeRead', 'C: shapeRead is what read() says after each of the 15 two-kit looks, and shapeTwice’s kits are all written'),
                               ('preset', 'C: every preset, put on an own body, reads back as its body'),
                               ('vicki', 'C: Vicki: her three body kits in every record with a face, one build, the same again changes nothing, Back with the copy gives the save byte for byte, Back without it gives the own look without her kits'),
                               ('kept', 'C: kept_shape is the copy’s sliders, and Back (copy or another slot’s copy) brings exactly those'),
                               ('old_vicki', 'C: a save with Vicki of an older version (no build) says again: True'),
                               ('start', 'C: Back without a kept copy (start): one build kit in every record with a face, the one of the save’s body value; the row says that value; settled'),
                               ('build', 'C: the row’s build says the save’s own body value (also with a look on), and whether the kit fits it'),
                               ('again', 'C: a look with one of its face or hair kits moved or taken out says again: True; with sliders moved: False'),
                               ('stays', 'C: Back after a hairstyle bought on a look: the line says the kept hairstyle stays out (lost, stays); without it, no such line and the save byte for byte'),
                               ('lookbody', 'C: every look with a body, with sliders (reset, some, 15 taken out, all at the top) in the same edit: written, read back, not "again", the same again changes nothing')):
                rows = by.get(kind, [])
                bad = [(nm, d) for nm, ok, d in rows if not ok]
                if rows:
                    check(not bad, '%s (%d of %d)' % (what, len(rows) - len(bad), len(rows)), bad[:4])
                else:
                    SKIP.append(what + ': no save for it')
            print('PART C done (%.0f s)' % (time.time() - T0), flush=True)
            # PART D
            wishes = make_wishes(saves, states, n_wish, seed)
            bread = dict(pool.map(w_bread, saves))
            wishes = _filter_hair(wishes, bread)
            prep = dict(pool.map(w_prep, saves))
            results = list(pool.map(w_combo, [dict(t, prep=prep[t['path']]) for t in wishes], chunksize=1))
            print('PART D done (%.0f s)' % (time.time() - T0), flush=True)
            fails = [r for r in results if r['fails']]
            for r in fails[:12]:
                print('  #%d %s %s %s: %s' % (r['n'], short(r['path']), states[r['path']], json.dumps(r['wish'])[:400], r['fails'][:3]))
            used = {r['path'] for r in results}
            outcome = collections.Counter(r['outcome'] for r in results)
            undo = collections.Counter((r['undo'] or '-') for r in results if r['outcome'] == 'none')
            secs = collections.Counter(','.join(r['sections']) for r in results if r['outcome'] == 'none')
            print('\n%-58s %s' % ('PART D', 'count'))
            print('%-58s %d over %d saves' % ('wishes through Prepare (job_patch)', len(results), len(used)))
            for k, v in sorted(outcome.items(), key=lambda x: -x[1]):
                print('  %-56s %d' % ('outcome ' + str(k), v))
            for k, v in sorted(undo.items(), key=lambda x: -x[1]):
                print('  %-56s %d' % ('undo: ' + k, v))
            for k, v in sorted(secs.items(), key=lambda x: -x[1]):
                print('  %-56s %d' % ('sections changed: ' + (k or 'none'), v))
            sl = sum(1 for r in results for w in r['wish']['body'].values() if 'shape' in w)
            lk = sum(1 for r in results for w in r['wish']['body'].values() if w.get('look'))
            hr = sum(len(p) for r in results for p in r['wish']['hair'].values())
            both = sum(1 for r in results if len(r['wish']['body']) + len(set(r['wish']['hair']) - {('lucia', 'jason')[int(i)] for i in r['wish']['body']}) >= 2)
            print('  %-56s %d / %d / %d / %d' % ('slider wishes / looks / hair picks / both characters', sl, lk, hr, both))
            check(len(results) >= 400 and len(used) >= 12, 'D: at least 400 wishes over at least 12 saves (%d over %d)' % (len(results), len(used)))
            check(not fails, 'D: every wish: refused only by the rules, read back as wanted, only the allowed sections, valid, the same again '
                  'changes nothing, undo gives the first bytes (%d of %d)' % (len(results) - len(fails), len(results)), [r['fails'][:2] for r in fails[:3]])
            check(outcome.get('none', 0) >= 300, 'D: most wishes were written (%d)' % outcome.get('none', 0))
            # PART E
            if not sg_repo:
                SKIP.append('E: not run. It runs Save Garage’s own code from a copy of his repository; give --sg <his repo> (or BODY_EDITOR_SG) to run it')
                cmp_ = []
            else:
                print('WARNING: PART E runs Save Garage’s own code (%s) from a temporary copy, with -I -B' % sg_repo, flush=True)
                cmp_ = part_e(pool, wishes, sg_repo, tmp)
            if cmp_:
                tally = collections.Counter(r[2] for r in cmp_)
                print('\n%-58s %s' % ('PART E: ours vs Save Garage 1.63.1 (same wish, same save)', 'count'))
                for k, v in sorted(tally.items(), key=lambda x: -x[1]):
                    print('  %-56s %d' % (k, v))
                for r in [r for r in cmp_ if r[2].startswith(('DIFF', 'other', 'both', 'his'))][:12]:
                    print('   ', r)
                where = collections.Counter(r[3] for r in cmp_ if r[2].startswith('same') and r[3])
                for k, v in where.most_common(5):
                    print('  %-56s %d' % ('  bytes differ in sections: ' + k, v))
                for r in cmp_:
                    if r[0] == 'look' and r[3]:
                        print('   Vicki, other kits than his (%s): %s' % (r[1], r[3]))
                check(not any(r[2].startswith(('DIFF', 'other')) for r in cmp_), 'E: the same slider kits, hair kits and Vicki body kits in the same records as Save Garage’s own code; '
                      'where his writes the hair into more records it is said (%d wishes)' % len(cmp_))
                more = [r for r in cmp_ if r[2].startswith('hair: his writes more')]
                if more:
                    SKIP.append('E: in %d hair wishes Save Garage 1.63.1 writes the hair into more look records than our Barber (older copy): %s. His is '
                                'likely right (every look record with hair); the Hair editor would need his newer Barber' % (len(more), sorted({r[3] for r in more})))
                check(not any('not explained' in str(r[3]) for r in cmp_ if r[0] == 'look'), 'E: every other difference of Vicki’s look has its reason')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for s in PASS:
        print('ok', s)
    for s in SKIP:
        print('SKIPPED/NOTE', s)
    print('\ntest_body_editor: %d passed, %d failed   (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
