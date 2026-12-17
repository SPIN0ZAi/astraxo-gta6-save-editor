"""Clothes added by code (2026-12-04 Trial): neon_outfits.lookup tells what a typed code is (catalog / owned / other /
known / unknown, None for text that is no code); a 'garment' change with 'custom' [[item, slot]] writes exactly those
clothing rows (the given slot, quantity 1, not worn, under the wardrobe root), counts them in newValue, marks them as
trials, and undo takes them back; bad codes, bad slots, listed pieces, twice the same code and owned pieces are refused
with nothing written. On a sample of the saves on this PC (read only, edits in memory), through money.patch too.
Run: python engine/test_clothes_by_code.py"""
import hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import money as M
import neon_outfits as O
import npcindex as N

PASS, FAIL = [], []
def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, detail)

def saves():
    roots = [os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor'), os.path.join(os.path.expanduser('~'), 'Documents', 'GTA VI Saves')]
    seen = set()
    for root in roots:
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in fn:
                p = os.path.join(dp, f)
                try:
                    if os.path.getsize(p) < 100000:
                        continue
                    with open(p, 'rb') as fh:
                        if fh.read(4) != b'JSAV':
                            continue
                    b = open(p, 'rb').read()
                except OSError:
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h not in seen:
                    seen.add(h)
                    yield p, b

def refused(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except M.SaveError as e:
        return str(e) == code
    return False

slots = O.custom_slots()
check(len(slots) == 23 and len({s['slot'] for s in slots}) == 23 and len({s['label'] for s in slots}) == 23, 'custom_slots: the 23 wardrobe slots, labels unique')
ids = O.known_ids()
check(len([k for k in ids if k != -1]) == 23461, 'clothes_ids.json: 23,461 codes')
TOPS = next(s['slot'] for s in slots if s['group'] == 'Tops')
listed = {g['item'] for n in (0, 1) for g in O.garment_catalog(n)}
UNKNOWN = ['93338372', 'c0c41438', 'de83cfed']
UNKNOWN = [x for x in UNKNOWN if int(x, 16) not in listed and int(x, 16) not in ids and not N.is_npc(int(x, 16))]
# 2026-12-16: a six.mics.dev code that no NPC list has (an NPC piece is 'npc' now, and refused: below)
KNOWN = next('%08x' % k for k, v in ids.items() if k != -1 and k not in listed and v[3] and v[1] == 'fr1' and not N.is_npc(k))
NPC = 'c3eec7e4'                 # 2026-12-16: Dook's jeans, a piece only other characters wear
check(len(UNKNOWN) == 3, 'the three unknown codes are still in no list', UNKNOWN)

done = 0
for k, (p, b) in enumerate(saves()):
    if k % 15:
        continue
    try:
        ents, secs, gaps, head, tail = M._load(b)
        rows = {(r['src'], r['inv']): r for r in O.unlock_rows(ents, secs)}
    except M.SaveError:
        continue
    r = rows.get(('garment', 0))
    if r is None:
        continue
    gc = O.garment_catalog(0)
    own = {x['item'] for x in O.garments(b, 0)['rows'] if x['where'] == 'wardrobe'}
    # lookup
    check(O.lookup(b, 0, 'hello') is None and O.lookup(b, 0, '00000000') is None and O.lookup(b, 0, '0x123') is None, 'text that is no code: None', p)
    # a 'garment' pick: from the row's first on. One the engine may add: not a piece the game deletes at the next load
    # (garment_dropped; this line met one whenever the save owned the pieces before it), and 2026-12-10 not a Mud Club
    # stall piece, which stays locked before Thrillbillies (stall_locked; test_story_clothes.py covers that rule)
    piece = next(g for g in gc[r['first']:] if g['item'] not in own and not g['dropped']
                 and g['item'] not in M.STALL_GARMENTS[0] | M.STALL_GARMENTS[1])
    lk = O.lookup(b, 0, '0x%08X' % piece['item'])
    check(lk['state'] == 'catalog' and lk['i'] == piece['i'], 'a listed piece: catalog, with its index', p)
    if own:
        check(O.lookup(b, 0, '%08x' % next(iter(own)))['state'] == 'owned', 'an owned piece: owned', p)
    j = next(g for g in O.garment_catalog(1) if g['item'] not in {x['item'] for x in gc})
    check(O.lookup(b, 0, '%08x' % j['item'])['state'] == 'other', "Jason's piece asked for Lucia: other", p)
    kk = O.lookup(b, 0, KNOWN)
    check(kk['state'] == 'known' and kk['made'] == 'Lucia' and kk['suggest'] in {s['slot'] for s in slots} and kk['name'], 'a six.mics.dev code: known, with a name and a suggested slot', p)
    check(O.lookup(b, 0, UNKNOWN[0])['state'] == 'unknown', 'a code nobody knows: unknown', p)
    nk = O.lookup(b, 0, NPC)
    check(nk['state'] == 'npc' and nk['by'] == ['Dook', 'DWNPLY'] and nk['made'] == 'Jason' and nk['refused'] == 'npc_not_kept', '2026-12-16 an NPC code: npc, who wears it, refused', p)
    # write
    custom = [[UNKNOWN[0], TOPS], [KNOWN, kk['suggest']]]
    ch = {'src': 'garment', 'inv': 0, 'idx': 0, 'value': r['value'], 'newValue': r['value'] + 1 + 2, 'pick': [piece['i']], 'custom': custom}
    log, s2 = [], list(secs)
    rec = O.apply_changes(ents, s2, [ch], log)
    nb = M._rebuild(head, ents, s2, gaps, tail)
    rows_after = {x['item']: x for x in O.garments(nb, 0)['rows'] if x['where'] == 'wardrobe'}
    want = {int(UNKNOWN[0], 16): int(TOPS, 16), int(KNOWN, 16): int(kk['suggest'], 16), piece['item']: piece['slot']}
    check(all(i in rows_after and rows_after[i]['slot'] == sl for i, sl in want.items()), 'the codes are clothing rows in the given slots', p)
    check(log[-1]['added'] == 3 and log[-1]['custom'] == [UNKNOWN[0], KNOWN], 'the log names the codes', p)
    u = O.undo(nb, rec[0][0])
    check(O.garments(u, 0)['rows'] == O.garments(b, 0)['rows'], 'undo takes the rows back', p)
    check(('garment', 0, UNKNOWN[0], 'custom') in O.trial_picks([ch]), 'a code is a trial', p)
    # through money.patch: the same rows
    o2, l2 = M.patch(b, [ch], policy={'garments': True})
    r2 = {x['item']: x['slot'] for x in O.garments(o2, 0)['rows'] if x['where'] == 'wardrobe'}
    check(all(r2.get(i) == sl for i, sl in want.items()), 'money.patch writes them too', p)
    # refusals: nothing written
    bad = [
        ([[UNKNOWN[0], '12345678']], 'not_in_catalog', 'a slot that is not a wardrobe slot'),
        ([['%08x' % piece['item'], TOPS]], 'not_in_catalog', 'a listed piece by code'),
        ([[UNKNOWN[0], TOPS], [UNKNOWN[0], TOPS]], 'not_in_catalog', 'the same code twice'),
        ([['0x93338372', TOPS]], 'not_in_catalog', 'a code not as 8 hex'),
        ([['00000000', TOPS]], 'not_in_catalog', 'code 0'),
        ([[UNKNOWN[0]]], 'not_in_catalog', 'no slot'),
        ([['%08x' % (0x10000000 + x), TOPS] for x in range(51)], 'not_in_catalog', 'more than 50'),
        ([[NPC, TOPS]], 'npc_not_kept', '2026-12-16 a piece only other characters wear'),
        ([[UNKNOWN[0], TOPS], [NPC, TOPS]], 'npc_not_kept', '2026-12-16 an NPC piece among other codes: all refused'),
    ]
    for cu, code, why in bad:
        c = dict(ch, pick=[], custom=cu, newValue=r['value'] + len(cu))
        s3 = list(secs)
        check(refused(code, O.apply_changes, ents, s3, [c], []) and s3 == secs, 'refused: %s' % why, p)
    c = dict(ch, pick=[], custom=[[UNKNOWN[0], TOPS]], newValue=r['value'] + 2)
    check(refused('stale_item', O.apply_changes, ents, list(secs), [c], []), 'refused: newValue not value + picks + codes', p)
    ents2, secs2, *_ = M._load(nb)
    r_ = {(x['src'], x['inv']): x for x in O.unlock_rows(ents2, secs2)}[('garment', 0)]
    c = {'src': 'garment', 'inv': 0, 'idx': 0, 'value': r_['value'], 'newValue': r_['value'] + 1, 'custom': [[UNKNOWN[0], TOPS]]}
    check(refused('stale_item', O.apply_changes, ents2, list(secs2), [c], []), 'refused: a code the character already has', p)
    done += 1
check(done >= 10, 'at least 10 saves tested', done)
print('saves tested:', done)
print('%d passed, %d failed' % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
