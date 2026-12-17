"""Gold medals: shooting range (Trial, 2026-12-05, engine/neon_medals.py). Uses saves on this PC read only; nothing is
written back, nothing is sent anywhere.
Run: python engine/test_medals.py"""
import hashlib
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import money  # noqa: E402
import neon_medals as nm  # noqa: E402

PASS, FAIL = [], []
NT = Path.home() / 'Desktop' / 'neon-tide-main' / 'NeonTide files' / 'decrypted'
MEDAL = ('$0x456ae73c', 0x88b7a27f)


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:300])


def saves():
    roots = [Path.home() / 'GTA6SaveEditor', Path.home() / 'Documents' / 'GTA VI Saves', HERE / 'testdata']
    seen = set()
    for root in roots:
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in sorted(fn):
                p = Path(dp) / f
                try:
                    if p.stat().st_size < 100000 or p.open('rb').read(4) != b'JSAV':
                        continue
                    b = p.read_bytes()
                except OSError:
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h not in seen:
                    seen.add(h)
                    yield b


def stats(b):
    ents, secs, *_ = money._load(b)
    i = money._sec(ents, money.SEC_STAT)
    return ents, secs, i, nm._table(secs[i])


# 1. the data file
raw = json.loads((HERE / 'range_medals.json').read_text(encoding='utf-8'))
don = nm.donor()
medals = [k for k in don if (k[0], k[1]) == MEDAL]
check(len(raw['rows']) == 566 and len(don) == 566, 'range_medals.json: 566 stats', len(don))
check(len(medals) == 42 and all(nm._num(don[k]) == 4 for k in medals), 'range_medals.json: 42 medals, all gold (4)')
check(len(nm._challenges(don)) == 42 and len({k[3] for k in don}) == 15, 'the 42 challenges; 12 challenge owners + 2 ranges + the story')
check(all(nm._num(t) is not None for t in don.values()), 'every value is a number or true/false as the save writes it')

# 2. Neon Tide's own before/after copies of the owner's SARC0003, when on this PC
pair = sorted(NT.glob('SARC0003-*.jsav')) if NT.is_dir() else []
if len(pair) >= 2:
    before = next((p.read_bytes() for p in pair if nm.read(p.read_bytes())['state'] == 'locked'), None)
    after = next((p.read_bytes() for p in pair if nm.read(p.read_bytes())['state'] == 'open'), None)
    if before and after:
        tb, ta = stats(before)[3], stats(after)[3]
        nt_changed = {k for k in ta if ta[k][1] != tb[k][1]}
        check(len(nt_changed) == 532 and nt_changed <= set(don),
              'every stat Neon Tide\'s "Set all medals" changed is in our list (532)', len(nt_changed - set(don)))
        out, log = nm.apply(before, records=False)
        check(log == {'gold': 0, 'to': 42, 'stats': 540} and nm.read(out)['gold'] == 42,
              'the owner\'s SARC0003 before Neon Tide: 0 -> 42 gold, 540 stats written', log)
        out2, log2 = nm.apply(before)                  # 1.2.7: with the records and the range cheats (_records)
        check({k: log2[k] for k in ('gold', 'to', 'stats')} == log and set(log2) == {'gold', 'to', 'stats', 'records', 'cheats'},
              'the owner\'s SARC0003 before Neon Tide: the same 540 stats, then the records and the cheats', log2)

# 3. saves on this PC
tried = gold_kept = 0
missing = 0
# 2026-12-08: the saves that already have a gold medal first (3 of 400+ on the owner's PC), so the 12 tried include them
_all = [(b, nm.read(b)) for b in saves()]
_all.sort(key=lambda x: not (x[1]['state'] == 'locked' and x[1].get('gold', 0) > 0))
for b, r in _all:
    if r['state'] == 'missing':
        missing += 1
        check(not money.medal_items(b), 'a save lacking a range stat gets no row')
        try:
            nm.apply(b)
            check(False, 'apply refuses a save lacking a range stat')
        except nm.MedalError as e:
            check(str(e) == 'missing', 'apply refuses a save lacking a range stat (missing)', e)
        continue
    if r['state'] != 'locked' or tried >= 12:
        continue
    tried += 1
    ents, secs, i, t0 = stats(b)
    out, log = nm.apply(b, records=False)              # the stats alone, as before 1.2.7: every check of 1.2.6 below
    full, flog = nm.apply(b)                           # 1.2.7: then Save Garage's whole-line write (records, cheats)
    e2, s2, i2, t1 = stats(out)
    check([e[0] for e in e2] == [e[0] for e in ents] and all(s2[n] == secs[n] for n in range(len(secs)) if n != i),
          'save %d: every other section keeps its bytes' % tried)
    check(set(t1) == set(t0) and all(t1[k] == t0[k] for k in t0 if k not in don),
          'save %d: stats outside the list unchanged, none added or moved' % tried)
    gold0 = {c for c in nm._challenges(don) if nm._num(t0[(MEDAL[0], MEDAL[1], c[1], c[0])][1]) >= 4}
    bad = []
    for k, tok in don.items():
        c = (k[3], k[2])
        if c in set(nm._challenges(don)) - gold0:
            if t1[k][1] != tok:
                bad.append(('gold run', k))
        elif c in gold0:
            if t1[k][1] != t0[k][1]:
                bad.append(('gold kept', k))
        elif nm._num(t1[k][1]) != max(nm._num(t0[k][1]), nm._num(tok)):
            bad.append(('raised', k))
    check(not bad, 'save %d: below-gold challenges get the gold run, gold ones keep theirs, totals raised never lowered' % tried, bad[:3])
    gold_kept += bool(gold0)
    check(nm.read(out) == {'state': 'open', 'gold': 42, 'all': 42} and log['gold'] == r['gold'] and log['to'] == 42,
          'save %d: read again, all 42 gold' % tried, log)
    check(nm.apply(out, records=False) == (out, {'gold': 42, 'to': 42, 'stats': 0}), 'save %d: a second run changes nothing' % tried)
    _e, _s, _g, _h, _t = money._load(out)
    check(money._rebuild(_h, _e, _s, _g, _t) == out, 'save %d: the result round-trips' % tried)
    # 1.2.7, the whole write: besides the stats only the range pools, the challenge section and the two unlock lists may
    # change; in the stats only the overall 100% figure his write works out again; it round-trips; once more changes
    # nothing; the three range cheats are unlocked (all counters read 42, over 25); all 42 still gold
    fe, fs, fi, tf = stats(full)
    may = {money.SEC_STAT & 0xffffffff, 0xba7a26ca, 0x3000010d, 0x6df5d2cf, 0x7f587594}
    check([e[0] for e in fe] == [e[0] for e in ents] and all(fs[n] == secs[n] for n, e in enumerate(ents) if e[0] & 0xffffffff not in may),
          'save %d: the whole write changes only stats, range pools, challenges and the unlock lists' % tried)
    moved = [k for k in t1 if tf[k] != t1[k]]
    check(set(tf) == set(t1) and len(moved) <= 1, 'save %d: its stats are the stats-only write\'s, but the overall figure' % tried, moved[:3])
    _e, _s, _g, _h, _t = money._load(full)
    check(money._rebuild(_h, _e, _s, _g, _t) == full and nm.apply(full)[0] == full, 'save %d: the whole write round-trips, and a second run changes nothing' % tried)
    from sgx import activities2 as _a2
    srl = next(l for l in _a2.read(full)['lines'] if l['key'] == 'shootingranges')
    ch = (srl.get('cheats') or {}).get('items') or []
    check(nm.read(full)['gold'] == 42 and (not ch or all(c['unlocked'] for c in ch)) and set(flog) >= {'records', 'cheats'},
          'save %d: the whole write: 42 gold, the range cheats unlocked' % tried, (ch, flog))
    row = [x for x in money.scan(out)['items'] if x['kind'] == 'medals']
    check(row and row[0]['value'] == row[0]['max'] == 42, 'save %d: money.scan shows 42 of 42' % tried, row)
    # through money.patch (what the page sends)
    it = next(x for x in money.scan(b)['items'] if x['kind'] == 'medals')
    money._RNG = random.Random(5)
    pb, plog = money.patch(b, [{'src': 'medals', 'inv': 0, 'idx': 0, 'value': it['value'], 'newValue': 42}])
    check(pb == full and any(x.get('what') == 'medals' and x.get('trial') for x in plog),
          'save %d: money.patch writes the same bytes as the whole write and logs it as a trial' % tried, plog)
    if it['value'] + 1 < 42:
        try:
            money.patch(b, [{'src': 'medals', 'inv': 0, 'idx': 0, 'value': it['value'], 'newValue': it['value'] + 1}])
            check(False, 'save %d: a part of the 42 is refused' % tried)
        except money.SaveError as e:
            check(str(e) == 'stale_item', 'save %d: a part of the 42 is refused (stale_item)' % tried, e)
check(tried >= 5, 'at least 5 saves with medals to give', tried)
check(gold_kept >= 1, 'at least 1 save that already had a gold medal (kept as it was)', gold_kept)
print('  (%d saves tried, %d lacking a stat)' % (tried, missing))

# 4. no data file: no row, apply refuses
keep = dict(nm._DONOR)
nm._DONOR.clear()
nm._DONOR[None] = None
try:
    check(nm.read(b)['state'] == 'nodata', 'without range_medals.json: no row')
    try:
        nm.apply(b)
        check(False, 'without range_medals.json: apply refuses')
    except nm.MedalError as e:
        check(str(e) == 'nodata', 'without range_medals.json: apply refuses (nodata)')
finally:
    nm._DONOR.clear()
    nm._DONOR.update(keep)

# 5. the build, the credit and the page
ps = (ROOT / 'update_app.ps1').read_text(encoding='utf-8-sig')
cb = (ROOT / 'tools' / 'compare_build.py').read_text(encoding='utf-8')
check(r"'engine\range_medals.json;engine'" in ps and "'engine/range_medals.json'" in cb,
      'update_app.ps1 bundles engine/range_medals.json and compare_build.py checks it')
notice = (ROOT / 'NOTICE.md').read_text(encoding='utf-8')
check('engine/neon_medals.py' in notice and 'Set all medals' in notice, 'NOTICE.md says where the idea comes from')
js = (ROOT / 'ui' / 'app.js').read_text(encoding='utf-8')
check("{id:'medals',name:'Gold medals: shooting range',icon:'star',kinds:['medals'],trial:true}" in js,
      'the page lists Gold medals as a Trial')
# 2026-12-10: the list also names the six exploration pack Trials (engine/test_explore_trials.py, ui/selftest.cjs)
# 2026-12-11: and 'playas' (Play as Mandy, Trial, the owner's build): Max everything never turns a look on
check("const MAX_LEAVE_OUT = ['medals','uniquecars','stunts','waink','activities','fishing','explore','playas'];" in js
      and '!MAX_LEAVE_OUT.includes(f.id)' in js,
      'Max everything leaves the medals out (0.8.5: the tiers are gone)')
check("if (id === 'medals' && !pack.on.has(id) && !window.confirm(MEDAL_WARN)) return;" in js and 'The Shootist' in js
      and 'cannot be taken back' in js, 'turning it on asks first: the trophy The Shootist cannot be taken back')

print('%d passed, %d failed' % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
