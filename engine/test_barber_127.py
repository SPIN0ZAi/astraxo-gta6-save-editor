"""1.2.7 package "barber" (Trial): the Hair editor writes hair and beards as the game's shops do. Each fault here fails on the
code before 1.2.7 and passes now; part A needs no save, part B runs on the real saves of this PC (read into memory only,
nothing is written; the maintainer's PC).
  1. the Hair editor ran Save Garage's 1.57.0 Barber (engine/sgx): a story hairstyle left Lucia's bought hairstyle row
     beside it, so the game could bring the old hair back. Now it runs the 1.61.0 one characters.py runs (engine/sgx161,
     the same module object), with our items shim (item_over takes who) and the words for its new refusals;
  2. thirteen beards the barbers sell were not offered as the game writes them: ten the game wears as other kits, three
     as story stubbles with the barber's row (barber_shop.py WORN, STUBBLES);
  3. two beards at once: on a save with Heavy Growth, Friendly Mutton Chops, Half Horseshoe & Chin Patch or Pencil
     Mustache & Chin Apron, another beard left the old pieces on."""
import collections, glob, hashlib, os, sys
import concurrent.futures as CF
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SAVES = os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec', 'sdimg_SAVEDATASARC*', 'SARC*')
PIECES = {'54c2f03c', 'eac6dd23', 'ca49803a', '29cc4614', 'bb2786a7', '9ce0fb76', 'b41b2c39', '5bb615ac', '7bf39ba2', '083f6dc5',
          'e8e55d0e', 'dcaad31f', 'ec4bd2de', 'cb7030aa'}


def files():
    seen = {}
    for f in sorted(glob.glob(SAVES)):
        with open(f, 'rb') as h:
            seen.setdefault(hashlib.sha256(h.read()).hexdigest(), f)
    return list(seen.values())


def survey(f):
    """(file, {'shop': the barber beard Jason's base look wears by its set or None, 'pieces': any shop piece in his looks,
    'luciaRow': her hairstyle rows, 'ok': both readable without a problem, 'now': Characters' reading})."""
    import app
    import barber_shop as BS
    import characters as C
    BB, FE = app._barber_mod()
    with open(f, 'rb') as h:
        b = h.read()
    try:
        r = BS.read(BB, b)
        ch = {c['key']: c for c in r['characters']}
        recs = BB._records(C._section(b), 'jason')
        base = next((x for x in recs if x['slot'] == BB.BASE_RECORD and not x['odd']), None)
        ws = BS.worn_set(base) if base else None
        pieces = sorted({'%08x' % k[0] for x in recs for k in x['kits'] if k and '%08x' % k[0] in PIECES})
        return f, {'shop': ws[0] if ws else None, 'pieces': pieces, 'luciaRow': ch['lucia']['rows'].get('style') or [],
                   'ok': not any(c['problem'] for c in ch.values()), 'now': [x['now'] for x in C.read(b)],
                   'beard': ch['jason']['current'].get('beard')}
    except Exception as e:                             # a save these readers can't read
        return f, {'err': repr(e)[:100]}


def main():
    import app
    import barber_shop as BS
    import barber_more
    import characters as C
    from sgx import featurelib as fl, money as sg_money, barberdata as BD
    ok = bad = 0

    def check(c, what, detail=''):
        nonlocal ok, bad
        if c:
            ok += 1
            print('PASS', what)
        else:
            bad += 1
            print('FAIL', what, str(detail)[:400])

    def refused(fn):
        try:
            fn()
        except app.Fail as e:
            return e
        return None

    # ---------------------------------------------------------------- A. no save needed
    BB, FE = app._barber_mod()
    check(BB is C.BB and BB.__name__ == 'sgx161.barber', '1: the Hair editor runs the Barber characters.py runs (sgx161, the same module)')
    check(BB.items.item_over(1, 1, 'lucia') is False and BB.items.item_over(1, 1) is False and BB.items.ITEMS is __import__('sgx.items').items.ITEMS,
          '1: the items shim takes who as the newer Barber passes it, and is the items module otherwise')
    check(0x49ac91c5 in BB.ALL_STYLES and getattr(BB, '_more_beards', False), '1: Vicki’s bun is still read as hair, and the more beards are still added')
    for code in ('barber_look_hair', 'barber_look_face'):
        check(code in (BB.__doc__ or '') and code in app.BARBER_SAY and app.BARBER_SAY[code][0].islower(), '1: the newer Barber’s %s has plain words' % code)
    app._barber_mod()
    offer = BB.OFFER['jason']['beard']
    shop = [o for o in offer if o['source'] == 'barber']
    order = [i for i, _ in BD.BEARDS]
    check(len(shop) == 19 and [o['id'] for o in shop] == sorted((o['id'] for o in shop), key=order.index)
          and offer.index(shop[-1]) < min(n for n, o in enumerate(offer) if o['source'] == 'story'),
          '2: 19 barber beards (6 + the 13 of barber_shop.py), in the shop’s order, before the story beards (asked twice: once)', [o['name'] for o in shop])
    check(all(BB.BY_ID['jason']['beard'][s]['pieces'] == list(k) and BB.BEARD_WORN[s] == k[0] and BB.BY_ID['jason']['beard'][s]['row'] for s, k in BS.WORN.items()),
          '2: each of the thirteen: the shop’s row, the kits the game wears, the first as its worn kit')
    check(all(int(k, 16) in BB.BEARD_KITS and int(k, 16) in C.CL._BEARD and BB._kind('jason', int(k, 16)) == 'beard'
              and C.CL._bkind('jason', k) in C.CL.GROOM_FIRST and C.CL.group_of('jason', k) == 'face' for k in BS.PIECES),
          '3: every piece is one of Jason’s beard kits (Barber, Character looks, the body sliders’ GROOM_FIRST)')
    worn = {k for o in shop for k in o.get('pieces') or [o['wears']]}
    more = [o for o in offer if o['source'] == 'more']
    check(not worn & {o['id'] for o in more} and len(more) == 51 and len(offer) == 78
          and set(barber_more.BEARDS) & worn == {'54c2f03c', '29cc4614', 'ca49803a', 'bb2786a7', '9ce0fb76'},
          '2: the 5 kits a barber beard wears are no longer offered again as a "more" beard: 51 more, 78 beards in all')
    check(BB.name(0x54c2f03c) == 'Royale' and BB.name(0xeac6dd23) == 'Heavy Growth' and BB.name(0xe8e55d0e) == 'Friendly Mutton Chops'
          and BB.name(0x1f9f4954) == 'Short stubble' and BB.name(0x8580b9d6) == 'Prologue stubble',
          '2: a worn piece reads by the barber’s name; a story stubble keeps its story name (the barber’s only with his row)')
    pic = app._barber_pics({'offer': BB.OFFER})['offer']['jason']['beard']
    by = {o['id']: o for o in pic}
    check(len(BS.PICS) == 8 and all(by[s].get('pic') == p and by[s].get('credit') == 'via Game8.co' and p in app.hair_pics() for s, p in BS.PICS.items())
          and all('pic' not in by[s] for s in ('33f2e31e', '195a26f5', '6f655a02', '96ca28cb', 'b90973e9')) and 'pic' not in by['1f9f4954'],
          '2: Game8’s pictures for 8 of the thirteen, a plain tile for Royale, Heavy Growth, Garibaldi, Half Horseshoe & Chin Patch and Untrimmed Growth')
    shown = app._barber_visible({'offer': BB.OFFER})['offer']['jason']['beard']
    check(len(shown) == 27 and {o['id'] for o in shown} >= set(BS.WORN), '2: the page shows the 27 barber and story beards, the thirteen among them')

    # the page's words (ui/barber-127.locales.js): every language of ui/locales.js, the same keys, loaded before app.js
    import re
    ui = os.path.join(os.path.dirname(HERE), 'ui')
    words = open(os.path.join(ui, 'barber-127.locales.js'), encoding='utf-8').read()
    langs = re.findall(r"^\s{4}'?([a-zA-Z-]+)'?: \{", words, re.M)
    keys = [sorted(re.findall(r'(bb[A-Za-z]+):', block)) for block in re.split(r"^\s{4}'?[a-zA-Z-]+'?: \{", words, flags=re.M)[1:]]
    html = open(os.path.join(ui, 'index.html'), encoding='utf-8').read()
    check(langs == ['en', 'zh', 'zh-TW', 'ja', 'ko', 'es', 'pt-BR', 'de', 'fr', 'ru'] and all(k == ['bbLookFace', 'bbPieces'] for k in keys)
          and 0 < html.index('barber-127.locales.js') < html.index('src="app.js') and "tv('bbLookFace'" in open(os.path.join(ui, 'app.js'), encoding='utf-8').read(),
          'the page says barber_look_face and a beard\u2019s pieces in all 10 languages (ui/barber-127.locales.js, loaded before app.js)', (langs, keys))

    # ---------------------------------------------------------------- B. real saves
    F = files()
    if not F:
        print('no real saves in this home folder: part B is for the maintainer’s PC')
        print('%d passed, %d failed' % (ok, bad))
        return 1 if bad else 0
    with CF.ProcessPoolExecutor(8) as ex:
        S = dict(ex.map(survey, F, chunksize=4))
    good = {f: s for f, s in S.items() if 'err' not in s}
    print('%d distinct saves, %d readable' % (len(S), len(good)))
    load = lambda f: open(f, 'rb').read()
    cur = lambda b, who='jason': {c['key']: c for c in BS.read(BB, b)['characters']}[who]
    base = lambda b: [('%08x' % k[0]) for k in next(x for x in BB._records(C._section(b), 'jason') if x['slot'] == BB.BASE_RECORD)['kits']]
    looks = lambda b: [[('%08x' % k[0]) for k in x['kits'] if k] for x in BB._records(C._section(b), 'jason') if x['by'].get('style') and not x['odd']]

    # 1. Lucia's bought hairstyle row: a story style takes it out (the 1.57.0 Barber left it in every one of these)
    rows = sorted(f for f, s in good.items() if s['ok'] and len(s['luciaRow']) == 1 and s['now'][0] == 'own')
    left = []
    for f in rows[::max(1, len(rows) // 40)]:
        new, n = app._barber_apply(load(f), {'lucia': {'style': 'a187dec1'}})
        if n != 1 or cur(new, 'lucia')['rows'].get('style') or cur(new, 'lucia')['current']['style']['id'] != 'a187dec1':
            left.append(os.path.basename(f))
    check(len(rows) >= 200 and not left, '1: a story style for Lucia takes her bought hairstyle row out (%d of %d saves with one tried)' % (len(rows[::max(1, len(rows) // 40)]), len(rows)), left[:4])
    # ... and a barber style on a save without a row adds one (the items shim: no TypeError)
    norow = sorted(f for f, s in good.items() if s['ok'] and not s['luciaRow'] and s['now'][0] == 'own')
    added = []
    for f in norow[:4]:
        new, n = app._barber_apply(load(f), {'lucia': {'style': 'e5b081a3'}})
        added.append(n == 1 and cur(new, 'lucia')['rows'].get('style') == ['e5b081a3'])
    check(norow and all(added), '1: a barber style where she has no row: the row is added (%d saves)' % len(added), added)

    # 3. two beards: every save whose looks wear a shop piece (98 on 2026-12-16), another beard picked takes them all out
    wearing = sorted(f for f, s in good.items() if s['ok'] and s['pieces'] and s['now'][1] == 'own')
    stay, named = [], collections.Counter()
    for f in wearing:
        b = load(f)
        for pick in ('b5a160bd', 'dd236196'):
            new, n = app._barber_apply(b, {'jason': {'beard': pick}})
            left_on = {k for L in looks(new) for k in L} & PIECES
            if left_on or cur(new)['current']['beard']['id'] != BB.BY_ID['jason']['beard'][pick]['wears']:
                stay.append((os.path.basename(f), pick, sorted(left_on)))
        if good[f]['shop']:
            named[good[f]['shop']] += 1
    check(len(wearing) >= 98 and not stay, '3: another beard over a shop beard takes every piece out (%d saves, 2 picks each)' % len(wearing), stay[:4])
    multi = {s for s, k in BS.WORN.items() if len(k) > 1}
    check(multi <= set(named) and all(good[f]['beard']['name'] == dict(BD.BEARDS)[good[f]['shop']] for f in wearing if good[f]['shop']),
          '2: each several-piece beard is on some save here and reads by its whole set (%s)' % dict(named))
    stuck = [f for f in wearing if good[f]['shop'] in multi and (cur(load(f)).get('beardStuck') or [x for x in cur(load(f)).get('doubled') or [] if x['kind'] == 'beard'])]
    check(not stuck, '2: a several-piece beard is no "two beards" (doubled, beardStuck)', stuck[:3])

    # 2. each of the thirteen on saves: the shop's row, the set right after the first in every look the Barber changed, read back
    plain = sorted(f for f, s in good.items() if s['ok'] and s['now'] == ['own', 'own'] and not s['pieces'])
    from_set = {s: next((f for f in wearing if good[f]['shop'] == s), None) for s in multi}
    wrong = []
    tried = 0
    for f in plain[:3] + [x for x in from_set.values() if x]:
        b = load(f)
        for s, kits in BS.WORN.items():
            new, n = app._barber_apply(b, {'jason': {'beard': s}})
            c = cur(new)
            L = looks(new)
            together = all(L_[L_.index(kits[0]):L_.index(kits[0]) + len(kits)] == list(kits) and not set(L_) & (PIECES - set(kits))
                           and sum(BB._kind('jason', int(k, 16)) == 'beard' for k in L_) == len(kits) for L_ in L if kits[0] in L_)
            if (c['rows'].get('beard') != [s] or c['current']['beard'].get('name') != dict(BD.BEARDS)[s] or not together
                    or not any(kits[0] in L_ for L_ in L) or c.get('beardStuck')):
                wrong.append((os.path.basename(f), s, c['rows'].get('beard'), c['current'].get('beard'), together))
                continue
            again, n2 = app._barber_apply(new, {'jason': {'beard': s}})
            back, n3 = app._barber_apply(new, {'jason': {'beard': 'dd236196'}})
            if again != new or n2 != 0 or {k for L_ in looks(back) for k in L_} & PIECES:
                wrong.append((os.path.basename(f), s, 'again' if again != new else 'back'))
            s0, s1 = fl.Save(b), fl.Save(new)
            keep = {s0.index(BB.LOOKS), s0.index(sg_money.SEC_INV)}
            if len(s0.secs) != len(s1.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s1.secs)) if i not in keep):
                wrong.append((os.path.basename(f), s, 'another section changed'))
            tried += 1
    check(tried >= 78 and not wrong, '2: each of the thirteen on %d saves: the shop’s row, its kits together in every look, read back by name, twice = once, the story beard takes them out, nothing but looks and items change' % (tried // 13), wrong[:4])

    # the own body sliders stay before the first hair or beard kit (GROOM_FIRST), with a several-piece beard on
    f = from_set.get('96ca28cb') or next(iter(x for x in from_set.values() if x), None)
    if f:
        rec = [(k, 0x44e21c90) for k in base(load(f))]
        sl = next(s for s in C.CL.SLIDERS)
        kit = next(k for k, v in C.CL.SLIDER_KITS.items() if v == sl['id'])
        out = C.CL.body_shape('jason', rec, {sl['id']: kit})
        at, first = [k for k, _ in out].index(kit), min(i for i, (k, _) in enumerate(out) if C.CL._bkind('jason', k) in C.CL.GROOM_FIRST)
        check(at < first, '3: a body slider goes in before the first hair or beard kit of a look with a several-piece beard', (at, first))

    # Beard reset keeps a several-piece beard whole; the Characters page still reads the own look; Niko and back
    resets, niko = [], []
    for s, f in from_set.items():
        if not f:
            continue
        b = load(f)
        new, n = app._barber_apply(b, {'jason': {'beardReset': True}})
        if {k for L_ in looks(new) for k in L_} & PIECES != {k for L_ in looks(b) for k in L_} & PIECES or cur(new)['current']['beard'].get('shop') != s:
            resets.append((os.path.basename(f), s))
        him = C.apply(b, [{'inv': 1, 'look': 'hitman', 'own': C.own(b, 1)}])[0]
        whole = lambda new_, old: new_ == old or len(old) % 16 != 0 and new_ == sg_money.repad(old)
        back = C.apply(him, [{'inv': 1, 'look': 'own', 'own': C.own(b, 1)}])[0]
        e = refused(lambda: app._barber_apply(him, {'jason': {'beard': s}}))
        if [x['now'] for x in C.read(him)][1] != 'hitman' or not whole(back, b) or e is None:
            niko.append((os.path.basename(f), s))
    # the Items rule (app._barber_items_rule, as for tattoos): a barber style where Lucia has no row adds one; on the owner's
    # saves she carries 7,164+ Items, past Save Garage's stop (5,792), which refused it; the policy's most still refuses
    many = [f for f in sorted(good) if good[f]['ok'] and not good[f]['luciaRow'] and app._items_of(load(f))[0] > app.ITEMS_MAX][:2]
    over = []
    for f in many:
        b = load(f)
        new, n = app._barber_apply(b, {'lucia': {'style': 'e5b081a3'}})
        e = refused(lambda: app._barber_apply(b, {'lucia': {'style': 'e5b081a3'}}, None, {'items': {'max': app.ITEMS_MAX}}))
        over.append(n == 1 and cur(new, 'lucia')['rows'].get('style') == ['e5b081a3'] and e is not None and 'Items' in e.detail)
    check(many and all(over), '1: a barber style past Save Garage’s Items stop goes on (trials open), the policy’s most refuses it (%d saves)' % len(many), over)
    check(not resets, '3: Beard reset leaves a several-piece beard whole (it is one beard)', resets)
    check(not niko, '3: with a several-piece beard: Niko Bellic on, hair refused while he is, and back: the whole save as before', niko)
    # join-127 review: Characters knows the shop beards from the start (characters.py runs barber_shop.extend at import), not
    # only after the Hair page was opened: in a fresh process that never calls app._barber_mod, a look on and the own look back
    # on a save with a several-piece beard gives the whole save back, no piece left behind (no two beards)
    import subprocess
    threes = [(s, f) for s, f in from_set.items() if f and len(BS.WORN[s]) == 3]
    child = (
        "import sys; sys.path.insert(0, sys.argv[1]); import characters as C, barber_shop as BS\n"
        "from sgx import money as M\n"
        "assert getattr(C.BB, '_shop_beards', False) and set(BS.PIECES) <= {'%08x' % k for k in C.BB.BEARD_KITS}, 'not extended'\n"
        "b = open(sys.argv[2], 'rb').read()\n"
        "him = C.apply(b, [{'inv': 1, 'look': 'hitman', 'own': C.own(b, 1)}])[0]\n"
        "back = C.apply(him, [{'inv': 1, 'look': 'own', 'own': C.own(b, 1)}])[0]\n"
        "print('whole' if back == b or (len(b) % 16 and back == M.repad(b)) else 'changed')\n")
    fresh = []
    for s, f in threes:
        r = subprocess.run([sys.executable, '-X', 'utf8', '-c', child, HERE, f], capture_output=True, text=True, timeout=600)
        fresh.append((s, r.returncode, (r.stdout.strip() or r.stderr.strip()[-200:])))
    check(threes and all(rc == 0 and out == 'whole' for _, rc, out in fresh),
          'join-127: a fresh process (no Hair page): Characters knows the shop beards; Niko on and the own look back on a 3-piece beard: the whole save (%d sets)' % len(threes), fresh)
    sel = {o['id']: o for o in BB.OFFER['jason']['beard'] if o.get('source') == 'barber'}
    check(all((sel[s].get('tested') is False) == (len(k) > 1) for s, k in BS.WORN.items() if s in sel) and len([s for s in sel if sel[s].get('tested') is False]) == 5,
          'join-127: the five several-piece beards (one game only) say "not tested", the others do not')
    print('%d passed, %d failed' % (ok, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
