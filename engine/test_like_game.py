"""1.2.7 (barber, Trial): does the Hair editor write hair, beards and colours the way the game's own shops do? Every two saves
of one game on this PC where the game itself changed a character's hair (the save before and the save after, by play
time): our editor, given the same pick on the save before, must write the same kits in the same order in the base look
3db5f65a, and the same inventory rows for what it picked. The tattoos the game changed between the two go on and off
through the Tattoo editor too, as the player did, so the base look is compared whole for hair. Read only: every save is
read into memory, nothing is written. Runs only where the editor's own downloads are (the maintainer's PC).

The game changes the other look records (2750d0b2, 13cbed55, a714bf1a) the next time it writes them, our editor at once
(Save Garage's barber.py: "every look record changes at once"), so only the base look is held to the game's.
What may still differ is listed in EXPLAINED, each with why (the count is pinned, so a new difference fails)."""
import collections, glob, hashlib, os, sys
import concurrent.futures as CF
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

BASE = '3db5f65a'
KINDS = ('style', 'colour', 'beard', 'beardColour', 'shade', 'brows', 'lashes')
SAVES = os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec', 'sdimg_SAVEDATASARC*', 'SARC*')


def files():
    seen = {}
    for f in sorted(glob.glob(SAVES)):
        with open(f, 'rb') as h:
            b = h.read()
        seen.setdefault(hashlib.sha256(b).hexdigest(), f)
    return list(seen.values())


def _mods():
    import app
    import barber_shop
    BB, FE = app._barber_mod()
    return app, BB, FE, barber_shop


def look(BB, b, who):
    """{slot: ([kit], {kind: [kit]})} of a character's look records."""
    from sgx import featurelib as fl
    out = {}
    for r in BB._records(fl.Save(b).text(BB.LOOKS), who):
        if r['slot'] is None or r['odd']:
            continue
        out['%08x' % r['slot']] = (['%08x' % k[0] for k in r['kits']], {k: ['%08x' % r['kits'][i][0] for i in ix] for k, ix in r['by'].items()})
    return out


def scan(f):
    """(file, {who: {'game', 'play', 'own', 'hair': {kind: id}, 'tat': [worn]}}) or (file, None)."""
    app, BB, FE, BS = _mods()
    import characters as C
    import money                                       # the editor's own (play time), as scan.py
    with open(f, 'rb') as h:
        b = h.read()
    if b[:4] != b'JSAV':
        return f, None
    try:
        ents, secs, *_ = money._load(b)
        play = sum(i['value'] or 0 for i in money.playtime_items(secs[money._sec(ents, money.SEC_STAT)]))
        t = C._section(b)
        hb = {c['key']: c for c in BS.read(BB, b)['characters']}
        tt = app._tattoo_mod()[0].read(b)
        out = {}
        for inv, who in enumerate(C.WHO):
            s = C._state(t, inv)
            out[who] = {'game': C.game(b, inv), 'play': play, 'own': s['now'] == 'own', 'hair': {k: v['id'] for k, v in hb[who]['current'].items()},
                        'tat': sorted(k for k, v in tt['characters'][who]['have'].items() if v['worn'])}
        return f, out
    except Exception:                                  # a save these readers can't read is not one of the pairs
        return f, None


def pick_of(BB, who, kind, ca, cb, ra, rb):
    """The offer the player picked: the one that wears the kit now worn; of several, the one whose row is the game's new row
    (a barber's), else a story one when the row stayed (the story changed it, kits only)."""
    now = cb[kind]['id']
    cand = [o for o in BB.OFFER[who][kind] if o['source'] != 'more' and o['wears'] == now and (not cb[kind].get('shop') or o['id'] == cb[kind]['shop'])]
    if not cand:
        return None
    row = (rb.get(kind) or [None])[0]
    mine = [o for o in cand if o['row'] and (o.get('rowItem') or o['id']) == row]
    if mine:
        return mine[0]
    if (ra.get(kind) or None) == (rb.get(kind) or None):
        story = [o for o in cand if not o['row']]
        if story:
            return story[0]
    return cand[0]


def one(job):
    who, fa, fb = job
    app, BB, FE, BS = _mods()
    TT = app._tattoo_mod()[0]
    with open(fa, 'rb') as h:
        a = h.read()
    with open(fb, 'rb') as h:
        b = h.read()
    out = {'who': who, 'a': fa, 'b': fb}
    ca = {c['key']: c for c in BS.read(BB, a)['characters']}[who]
    cb = {c['key']: c for c in BS.read(BB, b)['characters']}[who]
    pick, nope = {}, {}
    for kind, v in cb['current'].items():
        if (ca['current'].get(kind) or {}).get('id') == v['id'] and (ca['current'].get(kind) or {}).get('shop') == v.get('shop'):
            continue
        o = pick_of(BB, who, kind, ca['current'], cb['current'], ca['rows'], cb['rows'])
        if o:
            pick[kind] = o['id']
        else:
            nope[kind] = v['id']
    out['notOffered'] = nope
    ta, tb = TT.read(a)['characters'][who], TT.read(b)['characters'][who]
    wa, wb = [k for k, v in ta['have'].items() if v['worn']], [k for k, v in tb['have'].items() if v['worn']]
    order = look(BB, b, who).get(BASE, ([], {}))[0]
    wb.sort(key=lambda k: order.index(k) if k in order else 99)
    add, rem = [k for k in wb if k not in wa], [k for k in wa if k not in wb]
    d = a
    try:
        if pick:
            d, _ = BS.apply(BB, d, {who: pick})
        if rem:
            d, _ = TT.apply(d, {'remove': [{'owner': who, 'item': x} for x in rem]})
        if add:
            d, _ = TT.apply(d, {'add': [{'owner': who, 'item': x} for x in add]})
    except FE as e:
        out['err'] = '%s %s' % (e, getattr(e, 'detail', '') or '')
        return out
    out['pick'] = pick
    ld, lb = look(BB, d, who).get(BASE), look(BB, b, who).get(BASE)
    bad = []
    if ld is None or lb is None:
        bad.append(('base look only in one',))
    else:
        for k in KINDS:
            x, y = ld[1].get(k), lb[1].get(k)
            if x != y:
                bad.append((k, x, y))
    rd = {c['key']: c for c in BS.read(BB, d)['characters']}[who]['rows']
    for k in pick:
        if (rd.get(k) or []) != (cb['rows'].get(k) or []):
            bad.append(('row ' + k, rd.get(k), cb['rows'].get(k)))
    out['bad'] = bad
    # the same picks again: nothing changes (the editor's own rule)
    if pick:
        again, _ = BS.apply(BB, d, {who: pick})
        out['again'] = again == d
    return out


# What may still differ from the game's base look (pinned; each with why). Key: (character, kind) -> how many pairs. 14 pairs of
# 157 on 2026-12-16 (before 1.2.7: 27 in the base look alone, 15 of them Jason's beards the Hair editor didn't offer or wrote
# beside the old pieces). In each the game took something OFF or put rows back to the start's, which no pick of a barber
# does (the Hair editor has no "take off"), so the editor can't be given that pick:
#   Jason, beard colour 9 (and its four shades 2): the game took the beard colour kits off. 6 pairs are the story giving
#     Jason his own look back (style and colour rows to cce8414e and ca00e972, Short stubble 1f9f4954), 2 more put his beard
#     colour row back to the start's Dark Chestnut Brown 0f893530 without a kit (20261209-171807), 1 came with Heavy Growth
#     (20261128-073016, a single purchase: not enough to say the game always does that);
#   Jason, hair colour 2: the colour kit and its row went with White Dotted Faux Hawk 4471cc0f and Surf Center Part d7c5362a
#     (20261208-115107, 20261208-230315); in other saves Surf Center Part has a colour, so no rule is known;
#   Jason, beard row 1: 20261128-014146, the row of Medium Growth df1c327e with the story stubble 1f9f4954 (the story's kit
#     over a purchase): the editor writes 5 O'Clock Shadow's row with that kit, as the game's barber does in 5 other pairs;
#   Lucia, brows and lashes 1: 20261207-191307, the game's next save holds no brows or lashes in her base look at all;
#   Lucia, colour row 1: 20261209-171807, Story dark b9691420 with the row of Intense Dark Brown afa8b4c2 (the story's
#     colour; the row the game put back), where the editor keeps her row as it was.
EXPLAINED = {('jason', 'beardColour'): 9, ('jason', 'shade'): 2, ('jason', 'colour'): 2, ('jason', 'row beard'): 1,
             ('lucia', 'brows'): 1, ('lucia', 'lashes'): 1, ('lucia', 'row colour'): 1}


def main():
    ok = bad = 0

    def check(c, what, detail=''):
        nonlocal ok, bad
        if c:
            ok += 1
            print('PASS', what)
        else:
            bad += 1
            print('FAIL', what, detail)
    F = files()
    if not F:
        print('no real saves in this home folder: this test is for the maintainer’s PC')
        return 0
    with CF.ProcessPoolExecutor(8) as ex:
        S = dict(x for x in ex.map(scan, F, chunksize=4) if x[1])
    jobs = []
    for who in ('lucia', 'jason'):
        G = collections.defaultdict(list)
        for f, w in S.items():
            if w[who]['own']:
                G[w[who]['game']].append((w[who]['play'], f, w[who]))
        for L in G.values():
            L.sort(key=lambda x: (x[0], x[1]))
            for x, y in zip(L, L[1:]):
                if x[0] != y[0] and (x[2]['hair'] != y[2]['hair'] or x[2]['tat'] != y[2]['tat']):
                    jobs.append((who, x[1], y[1]))
    with CF.ProcessPoolExecutor(8) as ex:
        O = list(ex.map(one, jobs, chunksize=2))
    print('%d readable saves, %d pairs where the game changed hair or tattoos' % (len(S), len(O)))
    err = [o for o in O if 'err' in o]
    good = [o for o in O if 'bad' in o]
    for o in O:
        if o.get('bad') or o.get('err') or o.get('notOffered'):
            print('  ', o['who'], os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(o['a'])))), '->', os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(o['b'])))),
                  'pick', o.get('pick'), 'err', o.get('err'), 'notOffered', o.get('notOffered'), 'bad', o.get('bad'))
    check(len(O) >= 150, 'at least 150 pairs of one game on this PC (157 on 2026-12-16)', len(O))
    check(not err, 'none of the game’s own picks is refused', [o['err'] for o in err][:5])
    no = collections.Counter((o['who'], k) for o in O for k in o.get('notOffered') or {})
    check(not no, 'every hair, beard and colour the game put on is one the Hair editor offers (the ten barber beards with other kits too)', dict(no))
    got = collections.Counter((o['who'], x[0]) for o in good for x in o['bad'])
    check(dict(got) == EXPLAINED, 'the base look and the rows as the game wrote them, but the differences explained in EXPLAINED', dict(got))
    same = sum(1 for o in good if not o['bad'])
    print('the same as the game in the base look and the rows: %d of %d' % (same, len(O)))
    check(all(o.get('again', True) for o in good), 'the same picks again change nothing', [o['b'] for o in good if o.get('again') is False][:3])
    beards = collections.Counter(o['pick']['beard'] for o in good if 'beard' in o.get('pick', {}))
    print('beards picked as the game did:', dict(beards))
    print('%d passed, %d failed' % (ok, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
