"""1.2.7 Parts from other characters (Trial, engine/look_parts.py). Part A needs no save: the offer (body, drawing data, no
sold kit, no kit an own-look save holds, the names our Characters page leaves out), the refusals, app.py's hooks. Part B runs
where the editor's downloads are on this PC (read only, copies in memory): at least 60 different real saves, both
characters, many parts and combinations. Each write is checked on its own (independent of the writer): only the planned
bytes change, put on twice = once, "Take off" with the kept copy gives the file back byte for byte, without a copy no
piece of the part is left, after the game changed the outfit the take-off still leaves exactly the change; with a whole
look, body sliders and a barber pick. Part C breaks the writer in five ways: each must make a check fail.
Run: python -I -B -X utf8 engine/test_look_parts.py"""
import glob, hashlib, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import characters as CH
import look_parts as LP
from sgx import barber as OB, charlooksdata as CD, featurelib as fl, guns
from sgx161 import charlooks as CL, barber as BB
import money

ok = bad = 0


def check(c, what, detail=''):
    global ok, bad
    if c:
        ok += 1
    else:
        bad += 1
        print('FAIL', what, str(detail)[:300])
    return c


def refused(fn, code=None):
    try:
        fn()
    except LP.PartsError as e:
        return e.code if code is None or e.code == code else 'other:' + e.code
    return None


W = '%08x' % CL.WORN
O = LP.offer()
E = {w: {e['id']: e for e in O[w]} for w in LP.WHO}

# ---------------------------------------------------------------- A. no save needed
for w in LP.WHO:
    inv = LP.WHO.index(w)
    sold = LP._sold()
    names = {x[3] for x in CH._TABLE if x[0] == inv}
    for e in O[w]:
        good = (all(k in CL.ALL_CACHE and k not in CD.OWN[w] and k not in sold and k not in CH._OWN_TOO[inv] for k in e['kits'])
                and e['kind'] in LP.KINDS[w] and e['names'] and set(e['names']) <= names and len(e['names']) == len(set(e['names']))
                and all(CL.PRESETS[(w, CH._SG[(inv, i)])].get('fit') in (None, LP.FIT[w]) for i in e['looks'])
                and not any(CH._NOT.search(n) for n in e['names']) and e['trial'] is True)
        if not check(good, 'offer entry is for the body, has drawing data, is not sold, not own, named after its wearers', e['id']):
            break
    check(len({tuple(e['kits']) + (e['kind'],) for e in O[w]}) == len(O[w]), '%s: a piece is one entry (doubles once)' % w)
    check(len({e['id'] for e in O[w]}) == len(O[w]), '%s: ids unique' % w)
check(all(sum(1 for e in O[w] if e['kind'] == k) > 0 for w in LP.WHO for k in LP.KINDS[w]), 'every kind has entries for its character')
raul = E['jason'].get('j-hair-f1eabab8')
check(raul and raul['names'][0] == 'Raul' and raul['colours'], "Raul's hair f1eabab8 is offered with his colours")
check(E['jason'].get('j-hair-f0ad9952') and 'Older Jason' in E['jason']['j-hair-f0ad9952']['names'], "Older Jason's hair f0ad9952 is offered")
billy = [e for e in O['jason'] if e['kind'] == 'tattoos' and set(e['kits']) == {'5159c02e', '45ab8e68', 'fff64253'}]
check(len(billy) == 1 and 'Billy' in billy[0]['names'], "Billy's three decals are one tattoo set")
older = CL.PRESETS[('jason', 'jason_old')]
check([k for k, _ in older['face'] if LP._role('jason', k) == 'brows'] == ['025f155a'] and not any(
    'Older Jason' in e['names'] for e in O['jason'] if e['kind'] == 'beard'), 'Older Jason has no beard kit of his own: none offered')
check(all(k not in {e['kits'][0] for e in O['jason'] if e['kind'] == 'beard'} for k in
          '6ce0ddaa 54c2f03c 7b5b5658 eac6dd23 6527af78 ca49803a d4d4a60c a2793f3a bd527351 29cc4614 9ce0fb76'.split()),
      'the beards the game keeps in own-look saves are not offered as parts')
check(E['jason']['j-beard-a9fd96f8']['seen'] == 'deleted17' and E['jason']['j-beard-7c1cedde']['seen'] == 'hidden17',
      'the two beards tried records-only on a PS5 say what happened')
bones = [e for e in O['jason'] if 'Bones' in e['names'] and e['kind'] == 'tattoos']
check(bones and bones[0]['seen'] == 'bones312', "Bones's set says: chest and arm seen, head not")
beards, eyebrows, sure = LP._facial([(i, CL.PRESETS[('jason', sg)]) for inv, i, sg, _, _ in CH._TABLE if inv == 1])
check(not beards & eyebrows and 'eac6dd23' in beards, 'beards and eyebrows told apart, none both; eac6dd23 (a beard the game keeps) is a beard')
check(all(bool(e.get('guess')) == (e['kits'][0] not in sure) for e in O['jason'] if e['kind'] in ('beard', 'brows')), 'beards and brows told from the data say so (guess)')
check(not [e for e in O['lucia'] if e['kind'] == 'brows'], "Lucia: no brows (none of the other women's has drawing data)")
check(all(not k.startswith('beard') or 'beard' in m for e in O['jason'] for k, m in e['models'].items()), 'models: the beards\' model files')

# refusals of the request
lh = next(e['id'] for e in O['lucia'] if e['kind'] == 'hair')
jh = [e['id'] for e in O['jason'] if e['kind'] == 'hair'][:2]
for bad_choice, code, what in [
        ({}, 'bad_request', 'empty'), ({'mandy': {'on': []}}, 'bad_request', 'unknown character'),
        ({'jason': {'on': [{'id': 'nope'}]}}, 'not_offered', 'unknown part'),
        ({'jason': {'on': [{'id': lh}]}}, 'not_offered', "Lucia's hair on Jason"),
        ({'jason': {'on': [{'id': jh[0]}, {'id': jh[1]}]}}, 'bad_request', 'two hairs'),
        ({'jason': {'on': [{'id': jh[0], 'colour': 'pink'}]}}, 'bad_request', 'a colour that is not its or own'),
        ({'jason': {'on': [{'id': billy[0]['id'], 'colour': 'own'}]}}, 'bad_request', 'a colour for tattoos'),
        ({'jason': {'on': [{'id': jh[0]}], 'off': [jh[0]]}}, 'bad_request', 'on and off at once'),
        ({'jason': {'on': [{'id': jh[0], 'x': 1}]}}, 'bad_request', 'an unknown field'),
        ({'jason': {'on': []}}, 'bad_request', 'nothing asked')]:
    check(refused(lambda: LP._choice(bad_choice), code) == code, 'refused: ' + what)

# app.py's hooks
import app
src = open(os.path.join(HERE, 'app.py'), encoding='utf-8').read()
check("path == '/api/look_parts'" in src and src.count("lp = body.get('parts') or None") == 2
      and 'job_patch(slot, changes, oe, pk, cp, tr, tt, bb, lp)' in src and 'job_patch(LIBEDIT_FILE, changes, oe, pk, cp, tr, tt, bb, lp)' in src,
      'app: /api/look_parts and both /api/patch routes hand the parts on')
check(app._parts_apply(b'x', None, b'x', {}) == (b'x', 0, None), 'app: no parts asked, the save as it was')
try:
    app.job_patch(app.LIBEDIT_FILE, [], parts={'jason': {'on': [{'id': jh[0]}]}})
    e = None
except app.Fail as x:
    e = x.code
check(e == 'bad_request', 'app: parts for the library editor are refused, never dropped', e)
check(all(c in app.PARTS_SAY for c in ('bad_request', 'not_offered', 'layout', 'no_look', 'no_cache', 'not_on', 'verify_failed')),
      'app: every refusal has words')
BBm, _ = app._barber_mod()
check(0xf1eabab8 not in BBm.ALL_STYLES, 'app: the Hair editor is left as it is (a part hair is not taught to it: it would change looks it reads)')


# ---------------------------------------------------------------- B. real saves
def saves():
    seen, out = set(), []
    for f in sorted(glob.glob(os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec', 'sdimg_SAVEDATASARC*', 'SARC*'))):
        try:
            b = open(f, 'rb').read()
        except OSError:
            continue
        h = hashlib.sha1(b).digest()
        if h not in seen and b[:4] == b'JSAV':
            seen.add(h)
            out.append((f, b))
    return out


def ent(b, who):
    t = fl.Save(b).text(CL.LOOKS)
    d = json.loads(t)
    for e in d[fl.CODE][fl.key(CL.LOOKS)][CL.K_OUTFITS]:
        if e.get('$key') == '0x%08x' % CL.P.OUTFIT_KEY[who]:
            return d, e
    raise AssertionError('no entry')


def kits_of(r):
    return [(x[CL.K_KIT]['$data'][2:], x[CL.K_STATE]['$data'][2:]) for x in r[CL.K_KITS]]


def planned(b, out, who, ons):
    """Independent of the writer: what may differ between b and out after the parts ons [(entry, colour)] went on."""
    s0, s1 = fl.Save(b), fl.Save(out)
    li, ii = s0.index(CL.LOOKS), s0.index(money.SEC_INV)
    if len(s0.secs) != len(s1.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s1.secs)) if i not in (li, ii)):
        return 'another section changed'
    hair = [e for e, _ in ons if e['kind'] == 'hair']
    if s0.secs[ii] != s1.secs[ii]:
        if not hair or BB.style_row(s0.secs[ii], who)[0] is None:
            return 'inventory changed without a row to take out'
        if BB.style_row(s1.secs[ii], who)[0] is not None:
            return 'the row is still there'
    elif hair and BB.style_row(s0.secs[ii], who)[0] is not None and BB.style_row(s0.secs[ii], who)[0]['item'] not in hair[0]['kits']:
        return 'the hairstyle row stayed'
    d0, e0 = ent(b, who)
    d1, e1 = ent(out, who)
    # everything outside the character's records, cache and pointers is the same
    strip = lambda d, e: json.dumps([x for x in d[fl.CODE][fl.key(CL.LOOKS)][CL.K_OUTFITS] if x is not e], sort_keys=True)  # noqa: E731
    if strip(d0, e0) != strip(d1, e1) or json.dumps({k: v for k, v in d0.items() if k != fl.CODE}) != json.dumps({k: v for k, v in d1.items() if k != fl.CODE}):
        return 'the other character or the file changed'
    may = {CL.K_SAVED, CL.K_CACHE, CL.K_ACTIVE, CL.K_LAST}
    if {k: v for k, v in e0.items() if k not in may} != {k: v for k, v in e1.items() if k not in may}:
        return 'another field of the entry changed'
    r0 = {r['$key']: r for r in e0[CL.K_SAVED] if isinstance(r, dict)}
    r1 = {r['$key']: r for r in e1[CL.K_SAVED] if isinstance(r, dict)}
    if list(r0) != list(r1):
        return 'records added or gone'
    heads = {k for k, r in r0.items() if CL.K_KITS in r and int(k, 16) not in CL.OUTFIT_SLOTS and k != '0x' + W and any(CL.is_head(who, x) for x, _ in kits_of(r))}
    part = {k for e, c in ons for k in e['kits']}
    cols = {k for e, c in ons if c == 'its' for k in e['colours']}
    kinds = {e['kind'] for e, _ in ons}
    for k, r in r0.items():
        a, z = r, r1[k]
        if {x: v for x, v in a.items() if x != CL.K_KITS} != {x: v for x, v in z.items() if x != CL.K_KITS}:
            return 'a record field changed'
        if k in heads:
            ka, kz = kits_of(a), kits_of(z)
            if any(st != CL.BASE for x, st in kz if x in part | cols and (x, st) not in ka):
                return 'a part kit not at base state'
            new = [x for x, _ in kz if (x, _) not in ka]
            if set(new) - part - cols:
                return 'a kit that is no part went in: %s' % (set(new) - part - cols)
            if [x for x in part if [y for y, _ in kz].count(x) != 1 and any(LP._group(who, y) == LP._group(who, x) for y, _ in ka)]:
                return 'a part kit not once in a record with its group'
            for x, _ in ka:                       # what went out: only what a part of its kind replaces
                if (x, _) in kz:
                    continue
                g = LP._group(who, x)
                if not (('hair' in kinds and g == 'hair') or ({'beard', 'brows', 'lashes'} & kinds and g == 'face')
                        or ('hair' in kinds and CL.is_style_kit(who, x))):
                    return 'a kit went out that no part replaces: %s' % x
            if not any(CL.is_head(who, x) for x, _ in kz):
                return 'a record lost its head'
        elif k == '0x' + W:
            ka, kz = kits_of(a), kits_of(z)
            if any(x not in [y for y, _ in kz] for x in part):
                return 'a part is not in the outfit worn'
            if set(x for x, _ in kz) - set(x for x, _ in ka) - part and not (e1.get(CL.K_ACTIVE) == e1.get(CL.K_LAST) == {'$data': '0x' + W}):
                return 'kits went into the outfit worn that are no part'
        elif json.dumps(a) != json.dumps(z):
            return 'another record changed'
    if e1.get(CL.K_ACTIVE) != {'$data': '0x' + W} or e1.get(CL.K_LAST) != {'$data': '0x' + W}:
        return 'the pointers are not on the outfit worn'
    t1 = s1.secs[li]
    st = CL.worn_state(t1, who)
    have = {CL._kitid(x): x for x in st['cache'][1]}
    if any(have.get(k) != CL.ALL_CACHE[k] for k in part):
        return 'a part has not its drawing data in the cache'
    return None


def pick(who, rnd):
    """A random combination for one character: (choice, ons)."""
    by = {}
    for e in O[who]:
        by.setdefault(e['kind'], []).append(e)
    ons = []
    for kind in LP.KINDS[who]:
        if rnd.random() < (0.8 if kind == 'hair' else 0.6):
            if kind in LP.SETS:
                for e in rnd.sample(by[kind], rnd.choice([1, 1, 2])):
                    ons.append((e, None))
            else:
                e = rnd.choice(by[kind])
                ons.append((e, rnd.choice(['its', 'own']) if kind == 'hair' else None))
    if not ons:
        ons = [(rnd.choice(by['hair']), 'own')]
    return {who: {'on': [{'id': e['id'], **({'colour': c} if c else {})} for e, c in ons]}}, ons


def copies(new):
    out = {}
    for n, (w, c) in enumerate(new):
        out.setdefault(w, []).append(dict(c, slot='s', game='g', at=1000, who=w))
    return out


def gone_everywhere(b, who, e):
    t = fl.Save(b).text(CL.LOOKS)
    take = set(e['kits'])
    st = CL.worn_state(t, who)
    return (not any(k in take for _, _, ks in CL.records(t, who) for k, _ in ks) and not any(k in take for k, _ in st['kits'][1])
            and not any(CL._kitid(x) in take for x in st['cache'][1]))


def one_save(args):
    """Every check of part B on one save: [(ok, what, detail)]."""
    f, b, seed = args
    rnd = random.Random(seed)
    res = []
    add = lambda c, w, d='': res.append((bool(c), w, d))      # noqa: E731
    r = LP.read(b)
    for c in r['characters']:
        who = c['who']
        if c['problem']:
            continue
        if c['look'] == 'own':
            add(not c['on'], 'own look: no part read as on', c['on'])
        cases = [pick(who, rnd) for _ in range(3)]
        e1 = E['jason']['j-hair-f1eabab8'] if who == 'jason' else next(x for x in O['lucia'] if x['kind'] == 'hair' and x['seen'])
        cases.append(({who: {'on': [{'id': e1['id'], 'colour': 'own'}]}}, [(e1, 'own')]))
        for choice, ons in cases:
            label = '%s %s' % (who, [e['id'] for e, _ in ons])
            try:
                out, log, new = LP.apply(b, choice)
            except LP.PartsError as x:
                add(x.code == 'no_cache', 'refused only when the cache cannot take it: ' + label, '%s %s %s' % (x.code, x.detail, choice))
                continue
            why = planned(b, out, who, ons)
            add(why is None, 'only the planned bytes: ' + label, why)
            got = {x['id'] for x in next(x for x in LP.read(out)['characters'] if x['who'] == who)['on']}
            add({e['id'] for e, _ in ons} <= got, 'read back as on: ' + label, got)
            again = LP.apply(out, choice)
            add(again[0] == out and not again[1], 'twice = once: ' + label)
            kept = copies(new)
            ids = [e['id'] for e, _ in ons]
            back = LP.apply(out, {who: {'off': ids}}, kept)[0]
            add(back == b, 'take off with the copy: the same bytes: ' + label)
            rev = LP.apply(out, {who: {'off': list(reversed(ids))}}, kept)[0]
            add(rev == b, 'take off in any order: the same bytes: ' + label)
            if len(ids) > 1:                      # one by one, oldest first (the second one then not exactly)
                x = out
                for i in ids:
                    x = LP.apply(x, {who: {'off': [i]}}, kept)[0]
                add(all(gone_everywhere(x, who, e) for e, _ in ons) and planned(b, x, who, []) in (None, 'the pointers are not on the outfit worn'),
                    'take off one by one: nothing of them left: ' + label, planned(b, x, who, []))
            nocopy = LP.apply(out, {who: {'off': ids}})[0]
            t = fl.Save(nocopy).text(CL.LOOKS)
            add(all(gone_everywhere(nocopy, who, e) for e, _ in ons) and all(any(CL.is_head(who, k) for k, _ in ks) for _, _, ks in CL.records(t, who)),
                'take off without a copy: none of it left, every look keeps its head: ' + label)
            if any(e['kind'] == 'hair' for e, _ in ons):
                add(all(any(CL.is_style_kit(who, k) for k, _ in ks) for _, _, ks in CL.records(t, who)
                        if any(CL.group_of(who, k) == 'hair' for k, _ in ks)), 'without a copy the hair is the own again: ' + label)
            # the game changed the outfit worn since (a new piece of clothing at its end): take off leaves just that change
            have = {k for k, _ in CL.worn_state(fl.Save(out).text(CL.LOOKS), who)['kits'][1]}
            tee = (next(k for k in (['afec22c6', 'c8c73da0', 'b2024167'] if who == 'jason' else ['33355c07', 'bc6fec64', 'e6c064f9']) if k not in have), CL.BASE)

            def plus(x):
                tt = fl.Save(x).text(CL.LOOKS)
                st = CL.worn_state(tt, who)
                sp, ks = st['kits']
                s = fl.Save(x)
                s.set_text(CL.LOOKS, tt[:sp[0]] + CL._text(ks + [tee]) + tt[sp[1]:])
                return s.build()
            later = LP.apply(plus(out), {who: {'off': ids}}, kept)[0]
            want = plus(LP.apply(out, {who: {'off': ids}}, kept)[0])
            dl, dw = ent(later, who)[1], ent(want, who)[1]
            add([kits_of(r) for r in dl[CL.K_SAVED] if isinstance(r, dict) and CL.K_KITS in r] ==
                [kits_of(r) for r in dw[CL.K_SAVED] if isinstance(r, dict) and CL.K_KITS in r],
                'after the game changed the outfit: take off gives the records back with only that change: ' + label)
    return res


def mixed_cases(f, b):
    """With a whole look, body sliders and a barber pick (on one save)."""
    res = []
    add = lambda c, w, d='': res.append((bool(c), w, d))      # noqa: E731
    billy_id = billy[0]['id']
    # a whole look first (Raul on Jason), then Billy's tattoos: the look's pieces read as the look's
    try:
        look, _ = CH.apply(b, [{'inv': 1, 'look': 'raul', 'clothes': False}])
    except CH.PlayAsError as x:
        add(False, 'Raul look written', x)
        return res
    r = next(x for x in LP.read(look)['characters'] if x['who'] == 'jason')
    add(r['on'] and all(x['look'] for x in r['on']), 'with a whole look on, its pieces belong to the look', r['on'])
    out, log, new = LP.apply(look, {'jason': {'on': [{'id': billy_id}]}})
    add(planned(look, out, 'jason', [(E['jason'][billy_id], None)]) is None, 'a part on a whole look: only the planned bytes')
    add(LP.apply(out, {'jason': {'off': [billy_id]}}, copies(new))[0] == look, 'a part on a whole look comes off exactly')
    # body sliders before and after a part
    sl = CL.SLIDERS[0]
    slid, _ = CH.apply(b, [{'inv': 1, 'look': None, 'shape': {sl['id']: sl['opts'][-1][1]}}])
    out, log, new = LP.apply(slid, {'jason': {'on': [{'id': 'j-hair-f1eabab8', 'colour': 'its'}]}})
    add(planned(slid, out, 'jason', [(E['jason']['j-hair-f1eabab8'], 'its')]) is None, 'a part after body sliders: only the planned bytes')
    add(LP.apply(out, {'jason': {'off': ['j-hair-f1eabab8']}}, copies(new))[0] == slid, 'and comes off exactly')
    out2, _ = CH.apply(out, [{'inv': 1, 'look': None, 'shape': {sl['id']: sl['opts'][0][1]}}])
    t = fl.Save(out2).text(CL.LOOKS)
    add(all('f1eabab8' in [k for k, _ in ks] for _, _, ks in CL.records(t, 'jason') if any(CL.group_of('jason', k) == 'hair' for k, _ in ks)),
        'body sliders after a part keep the part')
    off = LP.apply(out2, {'jason': {'off': ['j-hair-f1eabab8']}}, copies(new))[0]
    add(gone_everywhere(off, 'jason', E['jason']['j-hair-f1eabab8']), 'after sliders the part still comes off')
    # a barber beard colour, then a beard part
    bc = OB.OFFER['jason']['beardColour'][0]['id']
    try:
        bar, _ = OB.apply(b, {'jason': {'beardColour': bc}})
    except Exception as x:
        add(True, 'barber pick not possible on this save', x)
        return res
    be = next(e for e in O['jason'] if e['kind'] == 'beard' and not e.get('guess'))
    out, log, new = LP.apply(bar, {'jason': {'on': [{'id': be['id']}]}})
    add(planned(bar, out, 'jason', [(be, None)]) is None, 'a beard part after a barber pick: only the planned bytes')
    add(LP.apply(out, {'jason': {'off': [be['id']]}}, copies(new))[0] == bar, 'and comes off exactly')
    try:
        OB.read(out)
        add(True, 'the Hair editor still reads the save')
    except Exception as x:
        add(False, 'the Hair editor still reads the save', x)
    return res


def app_round(f, b):
    """app.py's _parts_apply on a real save: the copy is kept on disk (a folder of its own), Take off with it gives the
    save back byte for byte; a Hair editor pick of the same kind in the same upload is refused."""
    import tempfile
    from pathlib import Path
    res = []
    add = lambda c, w, d='': res.append((bool(c), w, d))      # noqa: E731
    with tempfile.TemporaryDirectory() as d:
        old = app.DATA
        app.DATA = Path(d)
        try:
            slot = {'account': 'test', 'file': 'sdimg_SAVEDATASARC0001'}
            out, n, keep = app._parts_apply(b, {'jason': {'on': [{'id': 'j-hair-f1eabab8'}, {'id': billy[0]['id']}]}}, b, slot)
            add(n == 2 and keep is not None and out != b, 'app: two parts put on')
            keep()
            got = app._parts_kept(LP, slot, b)[0]['jason']
            add({c['id'] for c in got} == {'j-hair-f1eabab8', billy[0]['id']}, 'app: both copies kept on disk and read back', [c['id'] for c in got])
            back, n2, keep2 = app._parts_apply(out, {'jason': {'off': ['j-hair-f1eabab8', billy[0]['id']]}}, out, slot)
            add(back == b and n2 == 2, 'app: Take off with the kept copies gives the same bytes')
            keep2()
            add(not app._parts_kept(LP, slot, b)[0]['jason'], 'app: the copies of parts taken off are gone')
            try:
                app._parts_apply(b, {'jason': {'on': [{'id': 'j-hair-f1eabab8'}]}}, b, slot, {'jason': {'style': 'x'}})
                add(False, 'app: a hair part with a Hair editor hairstyle in one upload is refused')
            except app.Fail as e:
                add(e.code == 'parts_refused' and 'Hair editor' in e.detail, 'app: a hair part with a Hair editor hairstyle in one upload is refused', e.detail)
        finally:
            app.DATA = old
    return res


def run_b(pool_map):
    all_ = saves()
    good = [(f, b) for f, b in all_ if not any(c['problem'] for c in LP.read(b)['characters'])]
    if not good:
        print('B: no saves on this PC: skipped')
        return 0
    step = max(1, len(good) // 64)
    use = good[::step]
    early = sorted(good, key=lambda x: len(x[1]))[:6]               # the shortest files: the earliest in the story
    use = list({hashlib.sha1(b).digest(): (f, b) for f, b in use + early}.values())
    print('B: %d different saves on this PC, %d used (%d early)' % (len(good), len(use), len(early)))
    n = 0
    for res in pool_map(one_save, [(f, b, i) for i, (f, b) in enumerate(use)]):
        n += 1
        for c, w, d in res:
            check(c, w, d)
    for f, b in use[:3]:
        for c, w, d in mixed_cases(f, b) + app_round(f, b):
            check(c, w, d)
    check(n >= 60, 'at least 60 real saves', n)
    return use


# ---------------------------------------------------------------- C. the writer broken five ways: a check must fail
def broken(use):
    import contextlib
    from unittest import mock
    def fit(b):                            # a save with Jason's hairstyle row and his pointers on another outfit
        try:
            t = fl.Save(b).text(CL.LOOKS)
            st = CL.worn_state(t, 'jason')
            return BB.style_row(fl.Save(b).text(money.SEC_INV), 'jason')[0] and any(v != W for _, v in st['ptr'].values())
        except Exception:
            return False
    f, b = next(x for x in use if fit(x[1]))
    e = E['jason']['j-hair-f1eabab8']
    tat = billy[0]

    def fails(choice, ons, who='jason'):
        try:
            out, log, new = LP.apply(b, choice)
        except LP.PartsError:
            return True
        if planned(b, out, who, ons) is not None:
            return True
        return LP.apply(out, {who: {'off': [x['id'] for x, _ in ons]}}, copies(new))[0] != b
    ch1 = ({'jason': {'on': [{'id': e['id'], 'colour': 'own'}, {'id': tat['id']}]}}, [(e, 'own'), (tat, None)])
    real_put, real_drawn, real_snap, real_cut = LP._put, LP._drawn, LP._snap, BB.cut_style
    ways = {
        'a part written in another state': mock.patch.object(LP, '_put', lambda *a, **k: [(x, 'ffffffff' if x == e['kits'][0] else s) for x, s in real_put(*a, **k)]),
        'the outfit worn left out': mock.patch.object(LP, '_worn', lambda who, kits, ons: list(kits)),
        'no drawing data': mock.patch.object(LP, '_drawn', lambda who, kits: [x for x in real_drawn(who, kits) if x[0] not in e['kits']]),
        'the hairstyle row left in': mock.patch.object(BB, 'cut_style', lambda t, who, keep=(): (t, None, 'none')),
        'the copy without the pointers': mock.patch.object(LP, '_snap', lambda *a: dict(real_snap(*a), ptr={})),
    }
    for what, p in ways.items():
        with p:
            check(fails(*ch1), 'broken writer is caught: ' + what)


if __name__ == '__main__':
    import concurrent.futures as cf
    with cf.ProcessPoolExecutor(max_workers=max(2, min(8, (os.cpu_count() or 2) - 2))) as ex:
        use = run_b(lambda fn, xs: ex.map(fn, xs, chunksize=1))
    if use:
        broken(use)
    print('look_parts: %d passed, %d failed' % (ok, bad))
    sys.exit(1 if bad else 0)
