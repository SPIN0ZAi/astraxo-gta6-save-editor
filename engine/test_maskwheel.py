"""2026-12-16 Mask wheel (Trial): engine/maskwheel.py and its route through the app.

Part A needs no save: the refusals have words, a wrong request is refused as maskwheel_refused and never dropped, the library
editor refuses it, both /api/patch routes hand it on, /api/maskwheel is there, the pieces the game drops are never offered.
Part B runs where real saves are on this PC (the editor's downloads, dec folders, and engine/testdata), read only, copies in
memory, and prints no path: on EVERY distinct save, read never fails; a head put into a free row changes only section
e20d2759 and in it only that row's item, written as the game writes it; the same put again changes nothing; taking it out
gives the save before, byte for byte; a full list and a missing list are refused with no change; a named row is replaced;
the other character's rows and the selected rows stay; Save Doctor and Inspect save read the result as they read the save
before. Run: python -I -B -X utf8 engine/test_maskwheel.py"""
import glob, hashlib, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import money as M
import maskwheel as W

ok = bad = 0


def check(c, what, detail=''):
    global ok, bad
    if c:
        ok += 1
    else:
        bad += 1
        print('FAIL', what, str(detail)[:300])
    return c


def refused(fn):
    try:
        fn()
    except W.MaskWheelError as e:
        return e.code
    return None


# ------------------------------------------------------------------------------------------------------------- A
check(set(W.SAY) == {'bad_request', 'layout_changed', 'no_mask_list', 'not_offered', 'wheel_full', 'verify_failed'}
      and all(c in W.__doc__ for c in W.SAY), 'every refusal has words and is named in the module text')
check('Put any mask on the wheel in the game once' in W.MaskWheelError('no_mask_list', 'jason').words()
      and W.MaskWheelError('wheel_full', 'lucia').words().startswith("Lucia's"), 'the words name the character and say what to do')
for bad_want in (None, [], {}, [{}], [{'inv': 'lucia'}], [{'inv': 'mandy', 'put': 'b6f2da7a'}], [{'inv': 'jason', 'put': 'b6f2da7'}],
                 [{'inv': 'jason', 'put': 'b6f2da7a', 'out': 'b6f2da7a'}], [{'inv': 'jason', 'put': '00000000'}],
                 [{'inv': 'jason', 'put': 'b6f2da7a', 'row': 3}], [{'inv': 'jason', 'out': 'b6f2da7a', 'row': 0}],
                 [{'inv': 'jason', 'put': 'b6f2da7a', 'more': 1}], [{'inv': 'jason', 'put': 'b6f2da7a'}] * 13,
                 [{'inv': True, 'put': 'b6f2da7a'}], [{'inv': 'jason', 'put': 0xb6f2da7a}]):
    check(refused(lambda: W.apply(b'JSAV', bad_want)) == 'bad_request', 'a wrong request is refused as bad_request', bad_want)
never = ['764295ab', 'ed18ae9d', '1a63cd8e', '5424b945', 'd33c31b3', '07e75ff4', '6515cecd', '23a0040f', '8c896b7a']
check(set(never) == set(W.NOT_OFFERED) and not set(never) & set(W.OURS), 'eagle, the 073 set and the pink suit are never offered')
ours_j = [o['id'] for o in W.offer('jason', {})]
ours_l = W.offer('lucia', {'lucia': ['764295ab']})
check(ours_j == ['b6f2da7a', 'c69879c5', 'f253ef95', '6fa0a94b'], 'Jason: the three heads and the black surgical mask', ours_j)
check([o['id'] for o in ours_l] == ['b6f2da7a', 'c69879c5', 'f253ef95'] and all(o['clips'] for o in ours_l),
      'Lucia: the three heads, each marked "may clip"; no surgical mask; an owned eagle is still not offered', ours_l)

import app
e = None
try:
    app._maskwheel_apply(b'JSAV', [{'inv': 'mandy', 'put': 'b6f2da7a'}])
except app.Fail as x:
    e = x
check(e is not None and e.code == 'maskwheel_refused' and e.detail == 'Mask wheel: the change was not understood.',
      'the app refuses a wrong request as maskwheel_refused, with words', e and (e.code, e.detail))
check(app._maskwheel_apply(b'x', None) == (b'x', 0) and app._maskwheel_apply(b'x', []) == (b'x', 0), 'no mask wheel asked: the save as it was, 0')
e = None
try:
    app.job_patch(app.LIBEDIT_FILE, [], maskwheel=[{'inv': 'jason', 'put': 'b6f2da7a'}])
except app.Fail as x:
    e = x
check(e is not None and e.code == 'bad_request', 'the library editor\'s save: refused as bad_request, never dropped', e and e.code)
e = None
try:
    app.maskwheel_read('no such slot')
except app.Fail as x:
    e = x
check(e is not None and e.code == 'bad_slot', '/api/maskwheel for a slot that is not there: bad_slot', e and e.code)
src = open(os.path.join(HERE, 'app.py'), encoding='utf-8').read()
check("path == '/api/maskwheel'" in src and src.count("maskwheel=body['maskWheel']") == 2
      and "job_patch(slot, changes, oe, pk, cp, tr, tt, bb, lp, maskwheel=body['maskWheel'], **more)" in src   # f200: with 1.2.8's parts and the others (**more), none dropped
      and 'job_patch(LIBEDIT_FILE, changes, oe, pk, cp, tr, tt, bb, lp, maskwheel=' in src
      and "+ ([{'kind': 'maskwheel', 'from': 0, 'to': mw_n}] if mw_n else [])" in src, 'both /api/patch routes hand maskWheel on; History names it')

# ------------------------------------------------------------------------------------------------------------- B
def real_saves():
    roots = glob.glob(os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec')) + [os.path.join(HERE, 'testdata')]
    seen, out = set(), []
    for root in roots:
        for dp, _dn, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in sorted(fn):
                p = os.path.join(dp, f)
                if f.lower() in ('config.json', 'community_login.bin'):
                    continue
                try:
                    with open(p, 'rb') as fh:
                        if fh.read(4) != b'JSAV':
                            continue
                    b = open(p, 'rb').read()
                except OSError:
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h not in seen:
                    seen.add(h)
                    out.append(b)
    return out


def sections(b):
    ents, secs, _g, _h, _t = M._load(b)
    return [e[0] for e in ents], secs


def rows_of(b):
    hs, secs = sections(b)
    return W._parse(secs[hs.index(W.SEC)])


def canonical(b):
    """The save as our writers write it unchanged: the same bytes for a save the game wrote (its own zero bytes at the end)."""
    e, s, g, h, t = M._load(b)
    return M._rebuild(h, [list(x) for x in e], s, g, t)


def readers(b):
    """What Save Doctor and Inspect save say of a save (their verdicts, not the sizes and hashes that follow the bytes)."""
    d = save_doctor.scan(b, None)
    r = inspect_save.report(b, None)
    return (d.get('ok'), d.get('count'), sorted(str(p.get('id') or p.get('kind')) for p in d.get('problems') or []),
            r.get('ok'), r.get('missing'), json.dumps(r.get('clothes'), sort_keys=True, default=str))


import save_doctor, inspect_save
SAVES = real_saves()
KINDS = set()
READERS = 3                             # Save Doctor and Inspect save take about 35 s a save: before and after on 3 saves
print('real saves found: %d' % len(SAVES))
t0 = time.time()
stats = {'read': 0, 'put': 0, 'full': 0, 'nolist': 0, 'replace': 0, 'readers': 0, 'repadded': 0, 'lucia_clip': 0, 'kept': 0}
for n, b in enumerate(SAVES, 1):
    tag = 'save #%d' % n
    try:
        r = W.read(b)
    except Exception as x:          # read must never fail
        check(False, '%s: read raised %s' % (tag, type(x).__name__))
        continue
    stats['read'] += 1
    if not check(r['problem'] is None and set(r['characters']) == {'lucia', 'jason'}, '%s: read gives both characters' % tag, r['problem']):
        continue
    hs, secs = sections(b)
    rows, sel = W._parse(secs[hs.index(W.SEC)])
    canon = canonical(b)
    # the byte-level checks run on every save; the longer ones (fill, replace, owned masks, mixed wants) once per distinct
    # wheel section and owned masks, since they depend on nothing else
    kind = hashlib.sha1(secs[hs.index(W.SEC)] + json.dumps(r, sort_keys=True).encode()).hexdigest()
    deep = kind not in KINDS
    KINDS.add(kind)
    game_padded = canon == b
    for who, c in r['characters'].items():
        other = 'lucia' if who == 'jason' else 'jason'
        if c['problem'] == 'no_mask_list':
            stats['nolist'] += 1
            check(refused(lambda: W.apply(b, [{'inv': who, 'put': 'b6f2da7a'}])) == 'no_mask_list', '%s %s: no list -> no_mask_list' % (tag, who))
            check(refused(lambda: W.apply(b, [{'inv': who, 'out': 'b6f2da7a'}])) == 'no_mask_list',
                  '%s %s: no list, take off -> refused, no change' % (tag, who))
            continue
        if not check(c['problem'] is None and len(c['rows']) == 3, '%s %s: three rows' % (tag, who), c):
            continue
        check(refused(lambda: W.apply(b, [{'inv': who, 'put': '764295ab'}])) == 'not_offered', '%s %s: the eagle is refused' % (tag, who))
        if who == 'lucia':
            check(refused(lambda: W.apply(b, [{'inv': who, 'put': '6fa0a94b'}])) == 'not_offered', '%s: the surgical mask is not offered to Lucia' % tag)
        # a piece the game kept on the wheel after it left the wardrobe (artist masks): read marks it 'kept', since once taken
        # off in a prepared save it is not offered any more; in one change, out and then put gives the save back byte for byte
        offered = {o['id'] for o in c['offer']}
        check(all(x.get('kept') is (bool(x['item']) and x['item'] not in offered) for x in c['rows']),
              '%s %s: a row is marked kept exactly when its piece is not offered' % (tag, who), c['rows'])
        for x in [x for x in c['rows'] if x['item'] and x['item'] not in offered]:
            stats['kept'] += 1
            gone, _ = W.apply(b, [{'inv': who, 'out': x['item']}])
            check(refused(lambda: W.apply(gone, [{'inv': who, 'put': x['item']}])) == 'not_offered',
                  '%s %s: a kept piece taken off in a prepared save cannot be put back (why the page warns)' % (tag, who))
            try:
                same = W.apply(b, [{'inv': who, 'out': x['item']}, {'inv': who, 'put': x['item']}])
            except W.MaskWheelError as e:
                same = e.code
            check(same == (b, []), '%s %s: a kept piece out and back in one change = the save before, byte for byte' % (tag, who), same if isinstance(same, str) else '')
        # any piece out and back in one change goes back to its own row, also when an earlier row is empty
        for x in [x for x in c['rows'] if x['item'] and x['item'] in offered]:
            check(W.apply(b, [{'inv': who, 'out': x['item']}, {'inv': who, 'put': x['item']}]) == (b, []),
                  '%s %s: out and back in one change = the save before (its own row)' % (tag, who))
        heads = [h for h in ('b6f2da7a', 'c69879c5', 'f253ef95') if h not in [x['item'] for x in c['rows']]]
        if c['free']:
            h = heads[0]
            new, lg = W.apply(b, [{'inv': who, 'put': h}])
            stats['put'] += 1
            stats['lucia_clip'] += who == 'lucia'
            hs1, secs1 = sections(new)
            changed = [i for i in range(len(secs)) if secs[i] != secs1[i]]
            check(hs1 == hs and changed == [hs.index(W.SEC)], '%s %s: only section e20d2759 changes' % (tag, who), changed)
            rows1, sel1 = W._parse(secs1[hs.index(W.SEC)])
            diff = [i for i in range(len(rows)) if rows[i] != rows1[i]]
            first = next(x['row'] for x in c['rows'] if not x['item'])
            idx = [i for i, x in enumerate(rows) if x[W.K_INV] == W.INV[who] and x[W.K_CAT] == W.FACE]
            want = int(h, 16) - (1 << 32) if int(h, 16) & 0x80000000 else int(h, 16)
            check(diff == [idx[first]] and rows1[idx[first]][W.K_ITEM] == want and sel1 == sel, '%s %s: only the first empty row changes, signed, selected rows kept' % (tag, who), diff)
            check(('"$0x063fa3f2":%d}' % want).encode() in secs1[hs.index(W.SEC)] and secs1[hs.index(W.SEC)].replace(('"$0x063fa3f2":%d}' % want).encode(), b'"$0x063fa3f2":0}', 1) == secs[hs.index(W.SEC)],
                  '%s %s: the text is the old one with only that 0 replaced (key order, spacing)' % (tag, who))
            check(all(rows1[i] == rows[i] for i, x in enumerate(rows) if x[W.K_INV] == W.INV[other]), '%s %s: the other character\'s rows untouched' % (tag, who))
            back = W.read(new)['characters'][who]
            check(back['rows'][first]['item'] == h and back['rows'][first]['ours'] == W.OURS[h][0] and lg == [dict(lg[0], who=who, op='put', item=h, row=first, was='')],
                  '%s %s: read back on the wheel, the log says so' % (tag, who), lg)
            check(W.apply(new, [{'inv': who, 'put': h}]) == (new, []), '%s %s: the same put twice = once (no change)' % (tag, who))
            out, lg2 = W.apply(new, [{'inv': who, 'out': h}])
            if game_padded:
                check(out == b and len(lg2) == 1, '%s %s: taken out again = the save before, byte for byte' % (tag, who))
            else:
                stats['repadded'] += 1
                check(out == canon and sections(out) == sections(b) and out.rstrip(b'\0') == b.rstrip(b'\0'),
                      '%s %s: taken out again = the save before (one not padded by the game gets only the game\'s zero bytes at the end)' % (tag, who))
            check(W.apply(out, [{'inv': who, 'out': h}]) == (out, []), '%s %s: out twice = once' % (tag, who))
            if stats['readers'] < READERS:
                check(readers(new) == readers(b), '%s %s: Save Doctor and Inspect save read it as before' % (tag, who))
                stats['readers'] += 1
            if not deep:
                continue
            # fill the list, then one more
            fill = [{'inv': who, 'put': x} for x in heads[:c['free']]]
            full, _ = W.apply(b, fill)
            fr = W.read(full)['characters'][who]
            if check(fr['free'] == 0 and [x['item'] for x in fr['rows'] if x['item'] in heads] == heads[:c['free']], '%s %s: free rows filled in order' % (tag, who), fr):
                spare = [x for x in heads if x not in [y['item'] for y in fr['rows']]]
                more = spare[0] if spare else '6fa0a94b' if who == 'jason' else None
                if more:
                    check(refused(lambda: W.apply(full, [{'inv': who, 'put': more}])) == 'wheel_full', '%s %s: full list -> wheel_full' % (tag, who))
                    rep, lg3 = W.apply(full, [{'inv': who, 'put': more, 'row': 2}])
                    check(W.read(rep)['characters'][who]['rows'][2]['item'] == more and lg3[0]['was'] == fr['rows'][2]['item']
                          and [x['item'] for x in W.read(rep)['characters'][who]['rows'][:2]] == [x['item'] for x in fr['rows'][:2]],
                          '%s %s: a named row is replaced, the others stay' % (tag, who))
                    stats['full'] += 1
                    stats['replace'] += 1
        else:
            stats['full'] += 1
            spare = [x for x in heads]
            check(refused(lambda: W.apply(b, [{'inv': who, 'put': spare[0]}])) == 'wheel_full', '%s %s: a game-full list -> wheel_full' % (tag, who))
        if not deep:
            continue
        # an owned face cover (what the game itself puts there), when one is offered and not on the list
        own = [o['id'] for o in c['offer'] if o.get('own') and o['id'] not in [x['item'] for x in c['rows']]]
        if own and c['free']:
            new, _ = W.apply(b, [{'inv': who, 'put': own[0]}])
            check(W.read(new)['characters'][who]['rows'][next(x['row'] for x in c['rows'] if not x['item'])]['item'] == own[0], '%s %s: an owned mask goes on too' % (tag, who))
    # a mixed want: Jason out + put in one go, in order
    j = r['characters']['jason']
    if deep and j['problem'] is None and any(x['item'] for x in j['rows']):
        sim = [x['item'] for x in j['rows']]
        gone = next(x for x in sim if x and x != 'b6f2da7a')  if any(x and x != 'b6f2da7a' for x in sim) else None
        if gone:
            sim = ['' if x == gone else x for x in sim]
            if 'b6f2da7a' not in sim:
                sim[sim.index('')] = 'b6f2da7a'
            two, lg = W.apply(b, [{'inv': 'jason', 'out': gone}, {'inv': 'jason', 'put': 'b6f2da7a'}])
            check([x['item'] for x in W.read(two)['characters']['jason']['rows']] == sim and lg[0]['op'] == 'out', '%s: out, then put, in order' % tag, lg)
stats['distinct wheels'] = len(KINDS)
print('stats', stats, '%.0f s' % (time.time() - t0))
check(len(SAVES) == 0 or stats['put'] > 0 and stats['full'] > 0 and stats['nolist'] > 0 and stats['kept'] > 0,
      'the real saves had free, full, missing lists and kept pieces to test')
print('%s: %d passed, %d failed' % ('PASS' if not bad else 'FAIL', ok, bad))
sys.exit(1 if bad else 0)
