"""Play as an NPC (Trial, 2026-12-10, engine/play_as.py): Lucia takes the look of "Mandy".
Uses saves on this PC read only; nothing is written back, nothing is sent anywhere.

On every distinct decrypted save found the way test_medals.py finds them: read() gives the Lucia row.
The write checks (on every 8th save, on every save whose third look record is filled or that has the look on, and on
every save with --all): apply() changes only PlayerAppearance, and in it only Lucia's entry and only the parts the
module names (the four look records, the third one when it is filled, the two outfit slots, the head data and the
timers), each exactly as the look's data holds it; Jason's entry, every other record and every other section keep
their bytes; the look reads as on afterwards; the same edit again changes nothing. The log line names the look and,
under 'replaced', the other look records that held kits and got the look's (compared with the save itself).
The heavy checks (on about 20 of those saves): money.scan shows the row 0 then 1, money.patch writes the same bytes as
apply(); the editor's own readers (neon_outfits read, outfits, outfit_list, wardrobe_list; Save Doctor) read the
changed save without an error, Jason's outfits and Lucia's clothes rows read exactly as before, Lucia's outfit reads
as her main outfit worn, and Save Doctor finds the same problems and score as before.
The row is only in a scan whose policy has 'playas' on (the owner build), and money.patch knows it only there.
The refusals: an unknown look, a save laid out another way, a stale row; the look in one edit with a saved outfit, a
saved outfit worn now, a single piece worn now or "wear the main outfit again" for the same character (either order);
and a saved outfit and each way of "wear it now" for a character who has the look on (playas_look_on), also "wear
it now" alone for an outfit she held before the look. Each of these
changes has the shape the page sends, and each has its control: the same change goes through on that save while the
look is off. Not refused, with the look on or in the same edit: an outfit for the game's outfit list (the look stays
byte for byte), clothes for the wardrobe, the other character's saved outfits.
The Outfit editor (Save Garage's; it rewrites the 11 slots of the game's outfit list, and Prepare applies it after the
other changes): an edit for Lucia and one for Jason on a save with the look, and before the look: taken, the look
keeps every byte and reads as on, the other character keeps the whole entry, both orders give the same sections.
The self-check is made to fail on purpose three ways (a flag changed in the section, another section changed, the
look not reading as on): each time apply() refuses with verify_failed.
Without the look's data (engine/play_as_looks.py left out of a source tree): no look, no row, apply refuses 'unknown'.
The editor's own path (engine/app.py, as test_api040.py drives it; the import stood in): a users' build has no row and
refuses the card's change by name (trial_not_allowed; money.patch has no such row there either); the owner's build has
the row and Prepare (job_patch) writes exactly what apply() writes, checks the file's size, and refuses saved outfits
for Lucia afterwards with the code the page has a text for; the look and an Outfit editor edit for Lucia in one
Prepare are both written, and the look reads as on in the file that is made; the owner's library editor (its copies can go to any PS5
user) has no row and refuses the change by name, with trials closed for users and with trials open for them.
No save file named config.json is ever opened while the saves of this PC are looked for.
The evidence, when the folder the owner received is on this PC (Documents/Mandy): the look's data is what the two
Mandy saves hold, byte for byte, and written into each one's twin it gives the Mandy save's own look records.

Run: python -I engine/test_play_as.py          (a few minutes)
     python -I engine/test_play_as.py --all    (the write checks on every save: about half an hour)"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import money  # noqa: E402
import play_as as P  # noqa: E402
from sgx import jsonedit as je  # noqa: E402

PASS, FAIL = [], []
ALL = '--all' in sys.argv[1:]
POL = {'playas': True}                           # the scan and patch policy that has the row (app.money_policy, owner build)
OPOL = dict(POL, presets=True, outfitwear=True, garments=True, preset_kinds=None, body_sets=True)    # ... and the outfits
CH = {'src': 'playas', 'inv': 0, 'idx': 0, 'value': 0, 'newValue': 1}
OUTFIT_SRC = {'presets': 'preset', 'outfitwear': 'outfitwear', 'named': 'named'}
T0 = time.time()
SEC_KEY = '$0x%08x' % P.SEC
FILLED = (P.BASE, P.LOOK2, P.BOTH, P.MAIN)


# 1.2.5 (money.worn_kits, Save Garage 1.58.0): All clothing leaves out the pieces of the outfit worn, so the wardrobe row's max
# follows the worn outfit, which a look changes. That row may differ by its max alone (and stay a wardrobe row of that character).
def ward_max_only(x, y):
    return x['kind'] == y['kind'] == 'wardrobe' and x.get('inv') == y.get('inv') and {k for k in set(x) | set(y) if x.get(k) != y.get(k)} <= {'max', 'idx'}


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:300])


def playas_rows(b, policy=POL):
    return [x for x in money.scan(b, policy)['items'] if x['kind'] == 'playas']


def raised(fn, *args):
    """The code of the SaveError fn(*args) raises, 'none' when it raises nothing, or the class name of anything else."""
    try:
        fn(*args)
    except money.SaveError as e:
        return str(e)
    except Exception as e:                       # noqa: BLE001
        return type(e).__name__
    return 'none'


def saves():
    """(sha1, path, bytes) of each distinct save on this PC, found the way test_medals.py finds them."""
    roots = [Path.home() / 'GTA6SaveEditor', Path.home() / 'Documents' / 'GTA VI Saves', HERE / 'testdata']
    seen = set()
    for root in roots:
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in sorted(fn):
                if f.lower() == 'config.json':   # never opened, whatever its size (it holds the owner's key)
                    continue
                p = Path(dp) / f
                try:
                    if p.stat().st_size < 100000 or p.open('rb').read(4) != b'JSAV':
                        continue
                    b = p.read_bytes()
                    money._load(b)
                except (OSError, money.SaveError):
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h not in seen:
                    seen.add(h)
                    yield h, p, b


def entries(b):
    ents, secs, *_ = money._load(b)
    return json.loads(secs[money._sec(ents, P.SEC)])[P.CODE][SEC_KEY][P.K_ENTS]


def kits(rec):
    return [int(k[P.K_KIT]['$data'], 16) for k in rec[P.K_KITS]]


def by_key(ent):
    return {int(r['$key'], 16): r for r in ent[P.K_RECS]}


# ---- the look's data ----
looks = P.looks()
check(len(looks) == 1 and looks[0]['id'] == 'mandy' and looks[0]['name'] == 'Mandy' and looks[0]['who'] == 0,
      'the data module (play_as_looks) holds one look: Mandy, for Lucia', [(x.get('id'), x.get('who')) for x in looks])
LK = looks[0] if looks else None
if LK is None:
    print('no look data: %d/%d passed' % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1)
check(len(LK['base']) == 48 and len(LK['worn']) == 14 and len(LK['both']) == 53, 'Mandy: 48 base kits, 14 worn, 53 in the joined record',
      (len(LK['base']), len(LK['worn']), len(LK['both'])))
check(len(set(LK['base'])) == 48 and len(set(LK['worn'])) == 14 and len(set(LK['both'])) == 53, 'Mandy: no kit twice in a record')
SHARED = set(LK['base']) & set(LK['worn'])
OWN = [k for k in LK['worn'] if k not in SHARED]
check(len(SHARED) == 8 and {0x806b7d17, 0x2d338191} <= SHARED and len(OWN) == 6,
      'Mandy: the worn outfit repeats 8 kits of the base look (the fr1 Hand and Feet among them) and has 6 of its own', (len(SHARED), len(OWN)))
check(0xec487e52 in OWN and LK['both'] == LK['base'] + [k for k in OWN if k != 0xec487e52],
      'Mandy: the joined record is the base look, then the outfit’s own kits less one (ec487e52), as in the source saves')
LUCIA_BODY = {0x07d27af3, 0x343c3d48, 0x492eee75, 0x144e6ee3, 0x5ba5864b, 0x9b098d4e}
check(not LUCIA_BODY & (set(LK['base']) | set(LK['worn'])), 'Mandy: none of Lucia’s six body kits is in the look')
import play_as_looks  # noqa: E402
check(isinstance(play_as_looks.LOOKS, tuple) and all(isinstance(x[k], tuple) for x in play_as_looks.LOOKS for k in ('base', 'both', 'worn'))
      and all(isinstance(x[k], bytes) for x in play_as_looks.LOOKS for k in ('head', 'timers')), 'the data module holds tuples of kits and the two texts as bytes')
check([dict(x, base=tuple(x['base']), worn=tuple(x['worn']), both=tuple(x['both'])) for x in looks] == [dict(x) for x in play_as_looks.LOOKS],
      'looks() gives the module’s looks, nothing added or dropped')
check(len(LK['head']) == 37679 and len(LK['timers']) == 449 and len(json.loads(LK['head'])) == 27 and len(json.loads(LK['timers'])) == 4
      and all(isinstance(x, dict) for x in json.loads(LK['head']) + json.loads(LK['timers'])),
      'Mandy: the head data (27 entries, 37,679 bytes) and the 4 timed entries (449 bytes) are JSON as the game wrote them',
      (len(LK['head']), len(LK['timers']), len(json.loads(LK['head'])), len(json.loads(LK['timers']))))
check(P.kits_text([0x9df06b83]) == b'[{"$0x65121749":{"$data":"0x9df06b83"},"$0x3eaddcd7":{"$data":"0x44e21c90"}}]'
      and P.kits_text([]) == b'[]' and P.STATE_BASE == money.joaat('base'), 'kits are written as the game writes them, at StateName BASE')
check(P.PEDS == (money.joaat('player_lucia'), money.joaat('player_jason')) and P.SEC == 0x9653b39d, 'the section and the two characters')

# ---- the evidence: the folder the owner received, when it is on this PC ----
MANDY = Path.home() / 'Documents' / 'Mandy'
PAIRS = (('SARC0012', 'SARC0002'), ('SARC0005', 'SARC0003'))      # (the Mandy save, the save it is "the same as")
have = all((MANDY / ('sdimg_SAVEDATA' + n) / n).is_file() for pair in PAIRS for n in pair)
if not have:
    print('note: %s is not on this PC: the checks against the two source saves are left out' % MANDY)
else:
    for mod, twin in PAIRS:
        mb, tb = ((MANDY / ('sdimg_SAVEDATA' + n) / n).read_bytes() for n in (mod, twin))
        me = next(e for e in entries(mb) if int(e['$key'], 16) == P.PEDS[0])
        recs = by_key(me)
        check(kits(recs[P.BASE]) == LK['base'] and kits(recs[P.LOOK2]) == LK['base'] and kits(recs[P.BOTH]) == LK['both']
              and kits(recs[P.MAIN]) == LK['worn'] and kits(recs[P.LOOK3]) == [], '%s: the look data is what this Mandy save holds' % mod)
        ents, secs, *_ = money._load(mb)
        txt = secs[money._sec(ents, P.SEC)]
        li = P._where(txt, 0)[0]
        check(je.get(txt, P._PATH + [li, P.K_HEAD]) == LK['head'] and je.get(txt, P._PATH + [li, P.K_TIMERS]) == LK['timers']
              and je.get(txt, P._PATH + [li, P.K_ACTIVE]) == b'{"$data":"0x%08x"}' % P.MAIN
              and je.get(txt, P._PATH + [li, P.K_PREF]) == b'{"$data":"0x%08x"}' % P.MAIN, '%s: head data, timers and both outfit slots, byte for byte' % mod)
        rows = P.read(mb)
        check(len(rows) == 1 and rows[0]['on'] and rows[0]['have'] == 48, '%s: read as having the look on' % mod, rows)
        out, log = P.apply(mb, ['mandy'])
        check(out == mb and log == [], '%s: writing the look into the Mandy save itself changes nothing' % mod, log)
        # the twin: after apply, the parts this writes are the Mandy save's own bytes
        rows = P.read(tb)
        check(len(rows) == 1 and not rows[0]['on'], '%s (the twin): read as not having the look' % twin, rows)
        out, log = P.apply(tb, ['mandy'])
        e2, s2, *_ = money._load(out)
        t2 = s2[money._sec(e2, P.SEC)]
        l2, _, r2 = P._where(t2, 0)
        rm = P._where(txt, 0)[2]
        same = all(je.get(t2, P._PATH + [l2, P.K_RECS, r2[k]]) == je.get(txt, P._PATH + [li, P.K_RECS, rm[k]]) for k in FILLED + (P.LOOK3,)) \
            and all(je.get(t2, P._PATH + [l2, f]) == je.get(txt, P._PATH + [li, f]) for f in (P.K_ACTIVE, P.K_PREF, P.K_HEAD, P.K_TIMERS))
        check(len(log) == 1 and same, '%s + the look = the look records, slots, head data and timers of %s, byte for byte' % (twin, mod))

# ---- every save on this PC ----
n_saves = n_rows = n_off = n_on = n_third = n_heavy = n_norow = n_write = n_gone = 0
GONE = {}                                        # look record -> saves where the look replaced the kits it held
sample_src = None
cands = []                                       # (path, save, the save with the look on) for the refusal checks below
for h, p, b in saves():
    n_saves += 1
    rows = P.read(b)
    if not rows:
        n_norow += 1
        check(raised(P.apply, b, ['mandy']) == 'layout', 'a save with no row: apply refuses it (layout)', p)
        check(not playas_rows(b), 'a save with no row: the scan has none either', p)
        continue
    n_rows += 1
    check(len(rows) == 1 and rows[0]['look'] == 'mandy' and rows[0]['inv'] == 0 and rows[0]['who'] == 'lucia'
          and rows[0]['all'] == 48 and 0 <= rows[0]['have'] <= 48, 'read: one row, Lucia as Mandy', (p, rows))
    r = rows[0]
    check(r['on'] == (r['have'] >= 0.9 * 48), 'read: on means the base look holds the look', (p, r))
    before = entries(b)
    third_now = bool(by_key(next(e for e in before if int(e['$key'], 16) == P.PEDS[0]))[P.LOOK3][P.K_KITS])
    if not (ALL or n_saves % 8 == 1 or third_now or r['on']):
        n_off += 1
        n_third += third_now
        continue                                 # the write checks: a sample, or every save with --all
    n_write += 1
    ents0, secs0, *_ = money._load(b)
    i_sec = money._sec(ents0, P.SEC)
    out, log = P.apply(b, ['mandy'])
    if not log:                                  # the save has every part of the look already
        check(out == b and r['on'], 'apply with nothing to do: the save comes back as it is', p)
        n_on += 1
        continue
    n_on += r['on']
    n_off += not r['on']
    check(len(log) == 1 and {k: v for k, v in log[0].items() if k != 'replaced'} == {'what': 'playas', 'look': 'mandy', 'name': 'Mandy', 'who': 'lucia', 'kits': 48, 'trial': True}
          and isinstance(log[0].get('replaced'), list), 'apply: the log line', (p, log))
    ents1, secs1, *_ = money._load(out)
    check(out[:4] == b'JSAV' and [e[0] for e in ents1] == [e[0] for e in ents0] and len(secs1) == len(secs0)
          and all(secs1[k] == secs0[k] for k in range(len(secs0)) if k != i_sec) and secs1[i_sec] != secs0[i_sec],
          'apply: only PlayerAppearance changes, every other section keeps its bytes', p)
    after = entries(out)
    check(len(after) == len(before) and all(a == o for a, o in zip(after, before) if int(o['$key'], 16) != P.PEDS[0]),
          'apply: Jason’s entry (every entry but Lucia’s) is unchanged', p)
    lo = next(e for e in before if int(e['$key'], 16) == P.PEDS[0])
    ln = next(e for e in after if int(e['$key'], 16) == P.PEDS[0])
    ro, rn = by_key(lo), by_key(ln)
    gone = ['%08x' % k for k in (P.BOTH, P.LOOK2, P.LOOK3) if ro[k][P.K_KITS] and ro[k][P.K_KITS] != rn[k][P.K_KITS]]
    check(log[0].get('replaced') == gone, 'apply: the log names the other look records that held kits and got the look’s (seen in the save itself)', (p, log[0].get('replaced'), gone))
    n_gone += bool(gone)
    for k in gone:
        GONE[k] = GONE.get(k, 0) + 1
    third = bool(ro[P.LOOK3][P.K_KITS])
    n_third += third
    touched = set(FILLED) | ({P.LOOK3} if third else set())
    check(list(rn) == list(ro) and all(rn[k] == ro[k] for k in ro if k not in touched), 'apply: every other look record is unchanged (same records, same order)', p)
    check(kits(rn[P.BASE]) == LK['base'] and kits(rn[P.LOOK2]) == LK['base'] and kits(rn[P.BOTH]) == LK['both'] and kits(rn[P.MAIN]) == LK['worn'],
          'apply: the four look records hold the look', p)
    check(kits(rn[P.LOOK3]) == (LK['base'] if third else []), 'apply: the third look record gets the base look only where the save had it filled', (p, third))
    check(all({m: v for m, v in rn[k].items() if m != P.K_KITS} == {m: v for m, v in ro[k].items() if m != P.K_KITS} for k in touched),
          'apply: in the records it fills, only the kits change', p)
    check(all(int(k[P.K_STATE]['$data'], 16) == P.STATE_BASE and set(k) == {P.K_KIT, P.K_STATE} for key in touched for k in rn[key][P.K_KITS]),
          'apply: every kit is {KitName, StateName BASE}', p)
    check(int(ln[P.K_ACTIVE]['$data'], 16) == P.MAIN and int(ln[P.K_PREF]['$data'], 16) == P.MAIN, 'apply: both outfit slots point at the main outfit', p)
    check(ln[P.K_HEAD] == json.loads(LK['head']) and ln[P.K_TIMERS] == json.loads(LK['timers']), 'apply: the head data and the timers are the look’s', p)
    check(list(ln) == list(lo) and all(ln[m] == lo[m] for m in lo if m not in (P.K_RECS, P.K_ACTIVE, P.K_PREF, P.K_HEAD, P.K_TIMERS)),
          'apply: Lucia’s other fields (armour, decals, RPG data ...) are unchanged, in the same order', p)
    check(not LUCIA_BODY & {k for key in touched for k in kits(rn[key])}, 'apply: none of Lucia’s body kits is left in the records it fills', p)
    r2 = P.read(out)
    check(len(r2) == 1 and r2[0]['on'] and r2[0]['have'] == 48, 'apply: the save reads as having the look on', (p, r2))
    again, log2 = P.apply(out, ['mandy'])
    check(again == out and log2 == [], 'apply twice: the second one changes nothing', p)
    _, _, gaps0, head0, tail0 = money._load(b)
    swapped = list(secs0)
    swapped[i_sec] = secs1[i_sec]
    check(out == money._rebuild(head0, [list(e) for e in ents0], swapped, gaps0, tail0),
          'apply: the file is the save rebuilt by the engine’s own writer with that one section replaced', p)
    if sample_src is None and not r['on'] and third:
        sample_src = (p, b)
    if len(cands) < 14 and not r['on']:
        cands.append((p, b, out))
    # the heavy checks: about 20 saves (the first 12 and the first ones with the third look record filled)
    if n_heavy < 12 or (third and n_heavy < 20):
        n_heavy += 1
        scan0 = money.scan(b, POL)['items']
        items = [x for x in scan0 if x['kind'] == 'playas']
        check(len(items) == 1 and items[0]['src'] == 'playas' and items[0]['name'] == 'Play as Mandy' and items[0]['look'] == 'mandy'
              and (items[0]['inv'], items[0]['idx'], items[0]['max']) == (0, 0, 1) and items[0]['value'] == (1 if r['on'] else 0)
              and (items[0]['have'], items[0]['all'], items[0]['who']) == (r['have'], 48, 'lucia'), 'scan: the Play as Mandy row', (p, items))
        if items and items[0]['value'] == 0:
            o2, l2 = money.patch(b, [CH], POL)
            check(o2 == out and l2 == log, 'money.patch: the row 0 -> 1 writes exactly what apply() writes', p)
            scan1 = money.scan(o2, POL)['items']
            it2 = [x for x in scan1 if x['kind'] == 'playas']
            check(len(it2) == 1 and it2[0]['value'] == 1 and it2[0]['have'] == 48, 'scan after: the row says 1', (p, it2))
            other, other2 = [x for x in scan0 if x['kind'] != 'playas'], [x for x in scan1 if x['kind'] != 'playas']
            diff = [(x['kind'], x.get('inv'), x.get('name')) for x, y in zip(other, other2) if x != y and not ward_max_only(x, y)]
            check(len(other) == len(other2) and all(d[0] in ('presets', 'outfitwear', 'named') and d[1] == 0 for d in diff),
                  'scan after: no other row changes but Lucia’s outfit rows', (p, diff[:6]))
            if n_heavy <= 4:                     # the row's edges, on a few saves (each call is a whole scan)
                check(not playas_rows(b, None) and not playas_rows(b, {'playas': False}) and not playas_rows(b, {'explore': True}),
                      'scan without the policy: no Play as row', p)
                check(raised(money.patch, b, [CH]) == 'stale_item' and raised(money.patch, b, [CH], {'playas': False}) == 'stale_item',
                      'money.patch without the policy: no such row (stale)', p)
                check(raised(money.patch, o2, [CH], POL) == 'stale_item', 'money.patch: the old row on the new save is stale', p)
                check(raised(money.patch, b, [dict(CH, newValue=2)], POL) == 'stale_item' and raised(money.patch, b, [dict(CH, value=1)], POL) == 'stale_item'
                      and raised(money.patch, b, [dict(CH, inv=1)], POL) == 'stale_item' and raised(money.patch, b, [dict(CH, idx=1)], POL) == 'stale_item',
                      'money.patch: a value that is not 0 or 1 or not the save’s, or another character or look, is stale', p)
                check(raised(money.patch, o2, [dict(CH, value=1, newValue=0)], POL) == 'none' and money.patch(o2, [dict(CH, value=1, newValue=0)], POL) == (o2, []),
                      'money.patch: 1 -> 0 writes nothing (there is no way back here)', p)
                o3, l3 = money.patch(b, [dict(CH, newValue=0)], POL)
                check(o3 == b and l3 == [], 'money.patch: 0 -> 0 writes nothing', p)
        import neon_outfits
        import save_doctor
        # the editor's own readers (what its pages show for this save): each reads the changed save as it read the save before
        for name, fn, more in (('neon_outfits.read', neon_outfits.read, ()), ('neon_outfits.outfits, Lucia', neon_outfits.outfits, (0,)),
                               ('neon_outfits.outfit_list, Lucia', neon_outfits.outfit_list, (0,)),
                               ('neon_outfits.wardrobe_list, Lucia', neon_outfits.wardrobe_list, (0,)), ('save_doctor.scan', save_doctor.scan, ())):
            check(raised(fn, out, *more) == raised(fn, b, *more) == 'none', '%s reads the changed save, as it read the save before' % name,
                  (p, raised(fn, out, *more), raised(fn, b, *more)))
        check(neon_outfits.outfits(out, 1) == neon_outfits.outfits(b, 1) and neon_outfits.outfit_list(out, 1) == neon_outfits.outfit_list(b, 1),
              'the editor reads Jason’s outfits exactly as before', p)
        check(neon_outfits.garments(out, 0) == neon_outfits.garments(b, 0), 'the editor reads Lucia’s clothes rows (her wardrobe) exactly as before', p)
        lo0, lo1 = neon_outfits.outfits(b, 0), neon_outfits.outfits(out, 0)
        check(lo1['ok'] == lo0['ok'] and lo1['main'] == lo0['main'] and lo1['active'] == lo1['preferred'] == '%08x' % P.MAIN,
              'the editor reads Lucia’s outfits after: the main outfit is the one she wears', (p, lo1['ok'], lo1['active'], lo1['preferred']))
        w0, w1 = neon_outfits.wardrobe_list(b, 0), neon_outfits.wardrobe_list(out, 0)
        check(len(w0) == len(w1) and all({k for k in set(x) | set(y) if x.get(k) != y.get(k)} <= {'worn'} for x, y in zip(w0, w1)),
              'the page’s wardrobe list for Lucia: the same rows; only "worn" marks may change', p)
        d0, d1 = save_doctor.scan(b), save_doctor.scan(out)
        ids = lambda d: sorted(str(f.get('id')) for f in d['problems'])      # noqa: E731
        check(d1['ok'] == d0['ok'] and ids(d1) == ids(d0) and d1['score'] == d0['score'],
              'Save Doctor: the same problems and the same score as before', (p, d0['score'], d1['score'], sorted(set(ids(d1)) ^ set(ids(d0)))))

print('saves %d: with the row %d (look off %d, on %d), no row %d; third look record filled %d; write checks on %d, heavy checks on %d   (%.0f s)'
      % (n_saves, n_rows, n_off, n_on, n_norow, n_third, n_write, n_heavy, time.time() - T0))
check(n_saves > 100 and n_off > 100 and n_write > (100 if ALL else 40), 'enough saves seen', (n_saves, n_off, n_write))
check(n_third > 0 and n_heavy >= 12, 'saves with the third look record filled were seen, and the heavy checks ran', (n_third, n_heavy))
print('the look replaced the kits of another look record in %d of %d saves written: %s'
      % (n_gone, n_write, ', '.join('%s %d' % kv for kv in sorted(GONE.items())) or 'none'))
check(0 < n_gone and all(k in ('13cbed55', '2750d0b2', 'a714bf1a') for k in GONE), 'saves where the look replaced a filled look record were seen', (n_gone, GONE))

# ---- refusals, on one real save ----
if sample_src:
    p, b = sample_src
    check(raised(P.apply, b, ['nobody']) == 'unknown' and raised(P.apply, b, ['mandy', 'nobody']) == 'unknown', 'an unknown look is refused')
    check(P.apply(b, []) == (b, []) and P.apply(b, ['mandy', 'mandy'])[0] == P.apply(b, ['mandy'])[0], 'no look: nothing; the same look twice: once')
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, P.SEC)

    def rebuilt(txt):
        s2 = list(secs)
        s2[i] = txt
        return money._rebuild(head, [list(e) for e in ents], s2, gaps, tail)
    li, ent, recs = P._where(secs[i], 0)
    cases = {
        'the third look record is missing': secs[i].replace(b'"$key":"0xa714bf1a"', b'"$key":"0xa714bf1b"'),
        'a look record has a label': je.put(secs[i], P._PATH + [li, P.K_RECS, recs[P.BASE], P.K_LABEL], b'{"$data":"0x12345678"}'),
        'a look record holds ped definitions': je.put(secs[i], P._PATH + [li, P.K_RECS, recs[P.MAIN], P.K_X], b'[1]'),
        'Lucia has no entry': secs[i].replace(b'"$key":"0xd058819f"', b'"$key":"0xd058819e"'),
        'the head data is not a list': je.put(secs[i], P._PATH + [li, P.K_HEAD], b'{}'),
    }
    for name, txt in cases.items():
        if txt == secs[i]:
            check(False, 'refusal case could be built: ' + name)
            continue
        bad = rebuilt(txt)
        check(P.read(bad) == [] and raised(P.apply, bad, ['mandy']) == 'layout'
              and not playas_rows(bad), 'laid out another way (%s): no row, apply refuses' % name)
        check(raised(money.patch, bad, [CH], POL) == 'stale_item', 'laid out another way (%s): money.patch has no such row (stale)' % name)

    # the self-check, made to fail on purpose: each time apply() refuses and gives nothing back
    real_put, real_rebuild, real_read = je.put, money._rebuild, P.read
    other_sec = next(k for k in range(len(secs)) if k != i and b'true' in secs[k])

    def put_and_flip_a_flag(txt, path, token):   # the edit also flips a flag in the first look record of the section
        return real_put(txt, path, token).replace(b'"$0xd690d968":0', b'"$0xd690d968":1', 1) if path[-1] == P.K_TIMERS else real_put(txt, path, token)

    def rebuild_other_section(head_, ents_, secs_, gaps_, tail_):
        secs_ = list(secs_)
        secs_[other_sec] = secs_[other_sec].replace(b'true', b'false', 1)
        return real_rebuild(head_, ents_, secs_, gaps_, tail_)
    for name, target, attr, fake in (('a flag changed in the section', je, 'put', put_and_flip_a_flag),
                                     ('another section changed', money, '_rebuild', rebuild_other_section),
                                     ('the look does not read as on', P, 'read', lambda b_: [])):
        setattr(target, attr, fake)
        try:
            code = raised(P.apply, b, ['mandy'])
        finally:
            je.put, money._rebuild, P.read = real_put, real_rebuild, real_read
        check(code == 'verify_failed', 'the self-check made to fail (%s): apply refuses with verify_failed' % name, code)
    check(P.apply(b, ['mandy'])[1] != [] and P.je.put is real_put and money._rebuild is real_rebuild and P.read is real_read,
          'after those: the real functions are back and apply works')

    # a source tree without the look's data (engine/play_as_looks.py): the feature is simply not there
    real_mod, real_data = sys.modules.get('play_as_looks'), dict(P._DATA)
    sys.modules['play_as_looks'] = None          # "import play_as_looks" now raises ImportError
    P._DATA.clear()
    try:
        gone = (P.looks() == [], P.read(b) == [], money.playas_items(b) == [], playas_rows(b) == [],
                raised(P.apply, b, ['mandy']) == 'unknown', raised(money.patch, b, [CH], POL) == 'stale_item')
    finally:
        sys.modules['play_as_looks'] = real_mod
        P._DATA.clear()
        P._DATA.update(real_data)
    check(real_mod is not None and all(gone), 'without the look’s data: no look, no row in read or scan, apply and patch refuse', gone)
    check([lk['id'] for lk in P.looks()] == ['mandy'] and len(playas_rows(b)) == 1, 'after that: the look and its row are back')
else:
    check(False, 'a sample save for the refusals was found')

# ---- the look and the outfits (saved outfits, "wear it now", the game's outfit list) ----
# Each change has the shape the page sends (ui/app.js): a saved outfit picked (pick [i]), picked and worn (wear i), single
# clothes worn now (pieces), the main outfit worn again (outfitwear 1 -> 0), an outfit added to the game's list (named,
# pick [n]). Each refusal has its control: the very same change goes through on that save while the look is off, under
# the same policy. Refused for a character with the look: saved outfits and every way of "wear it now". Not refused: the
# game's outfit list (it writes its own label slots only), clothes for the wardrobe, the other character's outfits.
import neon_outfits as NO  # noqa: E402
from sgx import outfitdata as OD, outfiteditor as OE, outfits as SO, savedit as SV  # noqa: E402


def row_of(save, kind, inv=0):
    return next((x for x in money.scan(save, OPOL)['items'] if x.get('inv') == inv and x['kind'] == kind), None)


def first_ok(save, changes):
    """(change, new bytes) of the first of `changes` money.patch takes on `save` under OPOL, else (None, None)."""
    for chg_ in changes:
        try:
            return chg_, money.patch(save, [chg_], OPOL)[0]
        except money.SaveError:
            continue
    return None, None


def look_part(save):
    """What the look wrote, as `save` holds it: Lucia's five look records, the two outfit slots, the head data, the times."""
    e = [x for x in entries(save) if int(x['$key'], 16) == P.PEDS[0]][0]
    recs = by_key(e)
    return [recs.get(k) for k in FILLED + (P.LOOK3,)], e[P.K_ACTIVE], e[P.K_PREF], e[P.K_HEAD], e[P.K_TIMERS]


def ped(save, inv):
    """The character's whole entry of PlayerAppearance, parsed (0 Lucia, 1 Jason)."""
    return [x for x in entries(save) if int(x['$key'], 16) == P.PEDS[inv]][0]


def oe_why(x, oe, guard=None):
    """'' when the Outfit editor's own check (and `guard`, the app's, when given) takes the edit on save `x` and leaves no
    code in its lists (apply() refuses the codes that check() only lists); otherwise the refusal's code, or the first
    code left in a list. A refusal is the editor's own error class, the one the app catches (app._oe()). Any other error
    is not caught here: the editor broke, and the caller reports it (2026-12-11, review 6)."""
    try:
        if guard:
            guard(x, oe)
        rep = OE.check(x, oe)
    except SV.SaveError as e:
        return str(e) or 'refused'
    left = [c for slots in rep.values() for codes in slots.values() for c in codes]
    return left[0] if left else ''


def oe_edit(bs, who, guard=None, seen=None):
    """An Outfit editor edit that is fine (oe_why gives '') on every save in `bs`: the garments of one filled slot of the
    character's outfit list written into another slot that is not worn in any of them; where the list has no such pair,
    one of the editor's bundled outfits written into an empty slot. None when there is none. `seen`, a dict, gets under
    'look_only' the code of every edit that is fine on the first save (before the look) and not on a later one (with
    the look)."""
    ents = [ped(x, ('lucia', 'jason').index(who)) for x in bs]
    recs = OE._recs(ents[0])
    worn = {int(e[k]['$data'], 16) for e in ents for k in (P.K_ACTIVE, P.K_PREF)}
    empty = [x for x in SO.OUTFIT_ORDER if x != SO.HIDDEN and not recs[x][0] and not recs[x][1] and x not in worn]

    def cands():
        for a in (x for x in SO.OUTFIT_ORDER if recs[x][0]):
            for t in SO.OUTFIT_ORDER:
                if t != a and t not in worn and recs[t] != recs[a]:
                    k, lab, flg = recs[a]
                    yield t, {'kits': [['%08x' % g, '%08x' % st] for g, st in k], 'label': '%08x' % lab, 'flag': flg}
        for o in OD.OUTFITS if empty else ():
            if o['who'] == who:
                yield empty[0], {'kits': [list(k) for k in o['kits']], 'label': o['label'], 'flag': o['flag']}
    for t, slot in cands():
        oe = {who: {'slots': {'%08x' % t: slot}}}
        if oe_why(bs[0], oe, guard):
            continue
        why = [w for w in (oe_why(x, oe, guard) for x in bs[1:]) if w]
        if not why:
            return oe
        if seen is not None:
            seen['look_only'].append(why[0])
    return None


def both_ways(save, chg_):
    """The codes of money.patch for the change with the look in one edit, in either order."""
    return raised(money.patch, save, [chg_, CH], OPOL), raised(money.patch, save, [CH, chg_], OPOL)


WITH = ('playas_with_outfits', 'playas_with_outfits')
NEED = ('lucia_off', 'pick_with', 'pick_on', 'wear_with', 'wear_on', 'main_with', 'wear_held', 'pieces_with', 'pieces_on',
        'named_with', 'named_on', 'jason_with', 'jason_on', 'garment_on', 'oedit_lucia', 'oedit_jason')
done = dict.fromkeys(NEED, False)
n_oe, OE_EDITS, oe_seen = 0, 16, {'look_only': [], 'none': 0}
for p, b, out in cands:
    lp, lp1 = row_of(b, 'presets'), row_of(out, 'presets')
    # a saved outfit for Lucia, picked, then picked and worn, then the main outfit again
    if lp and lp1 and lp['max'] > lp['value'] and not all(done[k] for k in ('pick_with', 'pick_on', 'wear_with', 'wear_on', 'main_with', 'wear_held')):
        chg, got = first_ok(b, ({'src': 'preset', 'inv': 0, 'idx': 0, 'value': lp['value'], 'newValue': lp['value'] + 1, 'pick': [i]}
                                for i in range(56)))
        if chg:
            i = chg['pick'][0]
            check(got != b and not P.read(got)[0]['on'], 'control: a saved outfit for Lucia goes through while the look is off (policy with Play as)', p)
            done['lucia_off'] = True
            check(both_ways(b, chg) == WITH, 'the look in one edit with a saved outfit for Lucia: refused whole, in either order', (p, both_ways(b, chg)))
            done['pick_with'] = True
            on_chg = dict(chg, value=lp1['value'], newValue=lp1['value'] + 1)
            check(raised(money.patch, out, [on_chg], OPOL) == 'playas_look_on', 'Lucia has the look on: a saved outfit for her is refused (playas_look_on)',
                  (p, raised(money.patch, out, [on_chg], OPOL)))
            done['pick_on'] = True
            worn = dict(chg, wear=i)
            try:
                bw = money.patch(b, [worn], OPOL)[0]
            except money.SaveError:
                bw = None
            if bw is not None:
                check(both_ways(b, worn) == WITH, 'the look in one edit with a saved outfit worn now ("Wear it now"): refused whole, in either order', (p, both_ways(b, worn)))
                done['wear_with'] = True
                codes = [raised(money.patch, out, [c], OPOL) for c in (dict(on_chg, wear=i), dict(on_chg, newValue=lp1['value'], pick=[], wear=i))]
                check(codes == ['playas_look_on'] * 2, 'Lucia has the look on: "Wear it now" is refused, with a new outfit and alone', (p, codes))
                done['wear_on'] = True
                ow, pr = row_of(bw, 'outfitwear'), playas_rows(bw, OPOL)
                if ow and ow['value'] == 1 and len(pr) == 1 and pr[0]['value'] == 0:
                    main = {'src': 'outfitwear', 'inv': 0, 'idx': 0, 'value': 1, 'newValue': 0}
                    check(raised(money.patch, bw, [main], OPOL) == 'none', 'control: "wear the main outfit again" goes through while the look is off', p)
                    check(both_ways(bw, main) == WITH, 'the look in one edit with "wear the main outfit again": refused whole, in either order', (p, both_ways(bw, main)))
                    done['main_with'] = True
                    # "Wear it now" alone, for an outfit she holds: the outfit put and worn (bw), then the main outfit
                    # worn again (bm: the outfit stays in its slot), then the wear-only change the page sends for it
                    try:
                        bm = money.patch(bw, [main], OPOL)[0]
                    except money.SaveError:
                        bm = None
                    pm = row_of(bm, 'presets') if bm is not None else None
                    only = pm and {'src': 'preset', 'inv': 0, 'idx': 0, 'value': pm['value'], 'newValue': pm['value'], 'pick': [], 'wear': i}
                    if only and not done['wear_held'] and raised(money.patch, bm, [only], OPOL) == 'none':   # the control: it goes through
                        check(both_ways(bm, only) == WITH, 'the look in one edit with "Wear it now" alone, for an outfit Lucia holds: refused whole, in either order '
                              '(the same change goes through while the look is off)', (p, both_ways(bm, only)))
                        bm_on = P.apply(bm, ['mandy'])[0]
                        pm1 = row_of(bm_on, 'presets')
                        code = raised(money.patch, bm_on, [dict(only, value=pm1['value'], newValue=pm1['value'])], OPOL) if pm1 else 'no row'
                        check(code == 'playas_look_on', 'Lucia has the look on: "Wear it now" alone, for the outfit she held before the look, is refused', (p, code))
                        done['wear_held'] = True
    # single clothes worn now (the page sends them on the saved-outfits row, with 'pieces')
    if lp and lp1 and not (done['pieces_with'] and done['pieces_on']):
        own = [x for x in NO.wardrobe_list(b, 0) if x.get('owned') and not x.get('worn') and x.get('slot') and x.get('item')][:12]
        chg, got = first_ok(b, ({'src': 'preset', 'inv': 0, 'idx': 0, 'value': lp['value'], 'newValue': lp['value'] + extra, 'pick': [], 'pieces': [x['item']]}
                                for x in own for extra in (1, 0)))
        if chg:
            check(got != b, 'control: a single piece worn now goes through for Lucia while the look is off', p)
            check(both_ways(b, chg) == WITH, 'the look in one edit with a single piece worn now: refused whole, in either order', (p, both_ways(b, chg)))
            done['pieces_with'] = True
            on_chg = dict(chg, value=lp1['value'], newValue=lp1['value'] + chg['newValue'] - chg['value'])
            check(raised(money.patch, out, [on_chg], OPOL) == 'playas_look_on', 'Lucia has the look on: a single piece worn now is refused (playas_look_on)',
                  (p, raised(money.patch, out, [on_chg], OPOL)))
            done['pieces_on'] = True
    # the game's outfit list: its own label slots only, so it is not refused, and the look stays whole
    ln, ln1 = row_of(b, 'named'), row_of(out, 'named')
    if ln and ln1 and ln['max'] > ln['value'] and not (done['named_with'] and done['named_on']):
        # 2026-12-11: one that brings no clothes (new rows get random numbers, so two writes of it are never the same bytes)
        offer = [x['n'] for x in (NO.outfit_list(b, 0, True, None).get('named') or {}).get('items') or [] if x.get('have') is None and not x.get('add')][:12]
        chg, got = first_ok(b, ({'src': 'named', 'inv': 0, 'idx': 0, 'value': ln['value'], 'newValue': ln['value'] + 1, 'pick': [n]} for n in offer))
        if chg:
            try:
                one, two = money.patch(b, [chg, CH], OPOL)[0], money.patch(b, [CH, chg], OPOL)[0]
                r = P.read(one)[0]
                check(one == two == P.apply(got, ['mandy'])[0] and r['on'] and r['have'] == 48 and row_of(one, 'named')['value'] == ln['value'] + 1
                      and look_part(one) == look_part(out),
                      'the look in one edit with an outfit for the game’s list (Lucia): both are written, the same as one after the other', p)
            except money.SaveError as e:
                check(False, 'the look in one edit with an outfit for the game’s list goes through', (p, e))
            done['named_with'] = True
            try:
                o_on = money.patch(out, [dict(chg, value=ln1['value'], newValue=ln1['value'] + 1)], OPOL)[0]
                r = P.read(o_on)[0]
                check(o_on != out and r['on'] and r['have'] == 48 and look_part(o_on) == look_part(out) and row_of(o_on, 'named')['value'] == ln1['value'] + 1,
                      'Lucia has the look on: an outfit for the game’s list goes through, and the look stays exactly as it was', p)
            except money.SaveError as e:
                check(False, 'Lucia has the look on: an outfit for the game’s list is not refused', (p, e))
            done['named_on'] = True
    # controls: Jason's saved outfits are not what this refuses, with the look in the same edit or on already
    for src_save, extra, flag in ((b, [CH], 'jason_with'), (out, [], 'jason_on')):
        if done[flag]:
            continue
        jp = row_of(src_save, 'presets', 1)
        if not jp or jp['max'] <= jp['value']:
            continue
        for pick in range(56):
            chg = {'src': 'preset', 'inv': 1, 'idx': 0, 'value': jp['value'], 'newValue': jp['value'] + 1, 'pick': [pick]}
            try:
                o4, l4 = money.patch(src_save, [chg] + extra, OPOL)
            except money.SaveError as e:
                if str(e).startswith('playas_'):
                    check(False, 'a saved outfit for Jason is not refused because of Lucia’s look', (p, pick, e))
                    break
                continue
            jl = [e for e in entries(o4) if int(e['$key'], 16) == P.PEDS[1]][0]
            jo = [e for e in entries(src_save) if int(e['$key'], 16) == P.PEDS[1]][0]
            check(P.read(o4)[0]['on'] and jl != jo, 'a saved outfit for Jason goes through (%s): Lucia has the look, Jason has his outfit'
                  % ('the look in the same edit' if extra else 'the look on already'), p)
            done[flag] = True
            break
    # control: clothes for Lucia's wardrobe (kind garments) are not refused while she has the look on
    if not done['garment_on']:
        g = row_of(out, 'garments')
        if g and g['max'] > g['value'] and 'first' in g:
            try:
                o5, _ = money.patch(out, [{'src': 'garment', 'inv': 0, 'idx': 0, 'value': g['value'], 'newValue': g['value'] + 1, 'pick': [g['first']]}], OPOL)
                check(P.read(o5)[0]['on'] and P.read(o5)[0]['have'] == 48 and look_part(o5) == look_part(out),
                      'a piece of clothing for Lucia’s wardrobe goes through while she has the look on, and the look stays as it was', p)
                done['garment_on'] = True
            except money.SaveError as e:
                check(not str(e).startswith('playas_'), 'clothes for the wardrobe are not refused because of the look', (p, e))
    # 2026-12-11 the Outfit editor (Save Garage's, 0.7.6): it rewrites only the 11 slots of the game's outfit list, and
    # Prepare applies it after the other changes. On a save with the look, and before the look, for each character:
    # taken, the look keeps every byte and reads as on, the other character keeps the whole entry, and both orders give
    # the same sections. Until OE_EDITS edits ran (two a save where both characters have one) and one for each character
    for who, inv, flag in (('lucia', 0, 'oedit_lucia'), ('jason', 1, 'oedit_jason')):
        if n_oe >= OE_EDITS and done[flag]:
            continue
        mine = {'look_only': []}
        try:
            oe = oe_edit((b, out), who, seen=mine)
        except Exception as e:  # noqa: BLE001  (not a refusal: the editor's check, or this helper, broke on this save)
            check(False, 'looking for an Outfit editor edit for %s on the save, before the look and with it, raises nothing (the editor’s check runs)'
                  % who.capitalize(), (p, repr(e)[:200]))
            continue
        oe_seen['look_only'] += [(str(p), who, c) for c in mine['look_only']]      # review 7: the save and the character too
        if not oe:
            oe_seen['none'] += 1
            continue
        n_oe += 1
        try:
            a1, a2 = OE.apply(out, oe)[0], P.apply(OE.apply(b, oe)[0], ['mandy'])[0]
            r, r2 = P.read(a1)[0], P.read(a2)[0]
            check(a1 != out and r['on'] and r['have'] == 48 and look_part(a1) == look_part(out) and ped(a1, 1 - inv) == ped(out, 1 - inv)
                  and ped(a1, inv) != ped(out, inv) and r2['on'] and money._load(a1)[1] == money._load(a2)[1],
                  'the Outfit editor’s edit for %s on a save with the look: taken, the look keeps every byte and reads as on, the other '
                  'character keeps the whole entry, and the edit first and the look after it give the same sections' % who.capitalize(), p)
        except Exception as e:  # noqa: BLE001
            check(False, 'the Outfit editor’s edit for %s and the look go together' % who.capitalize(), (p, repr(e)[:200]))
        done[flag] = True
    if all(done.values()) and n_oe >= OE_EDITS:
        break
check(all(done[k] for k in NEED), 'every outfit check really ran, each with its control (a save was found for each)', sorted(k for k in NEED if not done[k]))
lo = oe_seen['look_only']       # (save, character, code), one for every candidate edit: many a save
check(not lo, 'an Outfit editor edit that a save takes before the look is taken with the look too (the look does not make the editor refuse it)',
      sorted(set(lo))[:6])
print('Outfit editor with the look: %d edits ran; no edit taken for a character on a save: %d times; candidate edits fine before the look and '
      'refused with it: %d, on %d saves%s' % (n_oe, oe_seen['none'], len(lo), len({x[0] for x in lo}),
                                              ' (%s)' % ', '.join(sorted({x[2] for x in lo})) if lo else ''))
print('outfit checks ran: %s; not run: %s' % (', '.join(k for k, v in done.items() if v) or 'none', ', '.join(k for k, v in done.items() if not v) or 'none'))

# ---- the editor's own path (engine/app.py): the build's policy, the scan, Prepare (job_patch) with the import stood in ----
# As test_api040.py does it: a data folder under testdata that is removed at the end, no network, no PS5.
import shutil  # noqa: E402

import app  # noqa: E402

SAVE = HERE.parent / 'testdata' / 'page' / 'save02.dat'
TMP = HERE.parent / 'testdata' / 'play_as' / ('tmp-%d' % os.getpid())
if not SAVE.is_file():
    check(False, 'the save copy testdata\\page\\save02.dat is there')
else:
    shutil.rmtree(TMP, ignore_errors=True)
    (TMP / 'data').mkdir(parents=True)
    keep = (app.DATA, app.OWNER_BUILD, app._import_slot, app._check_size, dict(app.STATE), app.tested_doc)
    app.DATA = TMP / 'data'
    made, sized = [], []
    app._import_slot = lambda s, data, changes, *a, **k: made.append((s, data, changes))
    real_size = app._check_size
    app._check_size = lambda slot_, data: (sized.append(len(data)), real_size(slot_, data))[1]

    def slot_of(path, mp):
        return {'file': 'sdimg_SAVEDATASARC0001', 'inner': path.name, 'dir': str(path.parent), 'items': app.scan_save(path.read_bytes(), mp)['items'],
                'locked': False, 'modified': False, 'changes': [], 'policySig': app.policy_sig(mp), 'account': '00',
                'subtitle': '', 'revision': '', 'ledger': None, 'garageFree': 0}

    def job(slot, changes, oe=None):
        """The Fail code of app.job_patch on `slot` (with the Prepare's Outfit editor part `oe`), or 'none'."""
        app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=str(TMP),
                         user={'id': 'ABCD1234', 'name': 'user'}, slots=[slot])
        try:
            app.job_patch(slot['file'], changes, oe)
        except app.Fail as e:
            return e.code
        return 'none'
    try:
        sb = SAVE.read_bytes()
        want_out = P.apply(sb, ['mandy'])[0]
        check(want_out != sb and not P.read(sb)[0]['on'], 'the save copy can take the look (it is off there)')
        check(app._playas_change(CH) and not app._playas_change({'src': 'preset'}) and not app._playas_change('playas'), 'app._playas_change knows the row’s change')
        # the users' build: no row, and the card's change is refused by name (app.check_changes, 2026-12-11)
        app.OWNER_BUILD = False
        pol = app.policy_now()
        mp = app.money_policy(pol)
        check(pol['owner'] is False and mp['playas'] is False and app.money_policy(dict(pol, owner=None))['playas'] is False
              and app.money_policy({k: v for k, v in pol.items() if k != 'owner'})['playas'] is False, 'a users’ build: the policy keeps Play as off', mp.get('playas'))
        us = slot_of(SAVE, mp)
        check(not [x for x in us['items'] if x['kind'] == 'playas'], 'a users’ build: the scan has no Play as row')
        code = job(us, [CH])
        check(code == 'trial_not_allowed' and not made and SAVE.read_bytes() == sb, 'a users’ build: Prepare with the card’s change is refused by name (trial_not_allowed), nothing made', code)
        code = raised(money.patch, sb, [CH], mp)     # and the writer itself has no such row there (the gate above is not the only one)
        check(code == 'stale_item', 'a users’ build: money.patch does not know the card’s change either (stale_item)', code)
        # the owner's build: the row, and Prepare writes what apply() writes
        app.OWNER_BUILD = True
        pol = app.policy_now()
        mp = app.money_policy(pol)
        check(pol['owner'] is True and mp['playas'] is True, 'the owner’s build: the policy turns Play as on', mp.get('playas'))
        ow = slot_of(SAVE, mp)
        rows = [x for x in ow['items'] if x['kind'] == 'playas']
        check(len(rows) == 1 and rows[0]['value'] == 0 and rows[0]['name'] == 'Play as Mandy', 'the owner’s build: the scan has the Play as Mandy row, off', rows)
        del sized[:]
        code = job(ow, [CH])
        check(code == 'none' and len(made) == 1 and made[0][1] == want_out and made[0][2] == [{'kind': 'playas', 'from': 0, 'to': 1}],
              'the owner’s build: Prepare writes exactly what apply() writes and names the change', (code, made and made[0][2]))
        check(sized == [len(want_out)], 'Prepare checks the new file’s size against the save slot (the look adds about 24 KB)', (sized, len(want_out) - len(sb)))
        check(SAVE.read_bytes() == sb, 'the save copy on disk is unchanged')
        # 2026-12-11 the look and an Outfit editor edit for Lucia in one Prepare (the editor's part is applied after the
        # look, and nothing reads the look again after it): nothing is refused, the file that is made is the look with
        # that edit on top, the look reads as on in it and keeps every byte
        mine = {'look_only': []}
        try:
            oe1 = oe_edit((sb, want_out), 'lucia', lambda x, oe: app._oe_guard(OE, x, oe), mine)
        except Exception as e:  # noqa: BLE001  (not a refusal: the editor's check, or this helper, broke)
            oe1 = None
            check(False, 'looking for an Outfit editor edit on the save copy, before the look and with it, raises nothing (the editor’s check runs)', repr(e)[:200])
        check(oe1 is not None, 'the save copy takes an Outfit editor edit for Lucia, with the look and without (an outfit of her list copied, or a bundled one)',
              ('fine before the look, refused with it', sorted(set(mine['look_only']))[:6]) if mine['look_only'] else '')
        if oe1 is not None:
            del made[:]
            code = job(ow, [CH], oe1)
            got = made[0][1] if len(made) == 1 else b''
            rg = P.read(got)[0] if got else {}
            check(code == 'none' and got == OE.apply(want_out, oe1)[0] and got != want_out and rg.get('on') and rg.get('have') == 48
                  and look_part(got) == look_part(want_out) and ped(got, 1) == ped(sb, 1) and [c['kind'] for c in made[0][2]] == ['playas', 'outfit_editor'],
                  'the owner’s build: the look and an Outfit editor edit for Lucia in one Prepare: both are written, and in the file '
                  'that is made the look reads as on and keeps every byte', (code, made and made[0][2]))
            check(SAVE.read_bytes() == sb, 'the save copy on disk is still unchanged')
        # a save that has the look: saved outfits for Lucia are refused with the code the page has a text for
        (TMP / 'on').mkdir()
        (TMP / 'on' / SAVE.name).write_bytes(want_out)
        on = slot_of(TMP / 'on' / SAVE.name, mp)
        r1 = [x for x in on['items'] if x['kind'] == 'playas']
        pr = next((x for x in on['items'] if x['kind'] == 'presets' and x.get('inv') == 0), None)
        check(len(r1) == 1 and r1[0]['value'] == 1 and pr is not None, 'the prepared save: the row says on, and Lucia has a saved-outfits row', (r1, pr))
        # the control first: a saved outfit for Lucia that Prepare takes on this save while the look is off
        pr0 = next((x for x in ow['items'] if x['kind'] == 'presets' and x.get('inv') == 0), None)
        pick = None
        for k in range(56) if pr0 is not None and pr0['max'] > pr0['value'] else ():
            del made[:]
            if job(ow, [{'src': 'preset', 'inv': 0, 'idx': 0, 'value': pr0['value'], 'newValue': pr0['value'] + 1, 'pick': [k]}]) == 'none' and len(made) == 1:
                pick = k
                break
        check(pick is not None, 'control: Prepare takes a saved outfit for Lucia on that save while the look is off', pr0)
        if pr is not None and pick is not None:
            del made[:]
            code = job(on, [{'src': 'preset', 'inv': 0, 'idx': 0, 'value': pr['value'], 'newValue': pr['value'] + 1, 'pick': [pick]}])
            check(code == 'save_playas_look_on' and not made, 'the prepared save: Prepare with that saved outfit for Lucia is refused (save_playas_look_on)', code)
        code = job(on, [CH])
        check(code == 'save_stale_item', 'the prepared save: the card’s old change is stale', code)
        # the owner's library editor edits with the policy without Test mode (policy_now(test=False)): its copies can go
        # to any PS5 user by Save Swap, so it gets no Play as row and refuses the change as a trial, by name
        app.tested_doc = lambda: {}                  # nothing released, trials locked for users (as tested.json is today)
        lp = app.policy_now(test=False)
        lmp = app.money_policy(lp)
        check(lp['owner'] is True and lp['trials'] is False and lmp['playas'] is False and app.money_policy(app.policy_now())['playas'] is True,
              'the owner’s library editor: its policy keeps Play as off, while his normal saves keep it on', (lp['trials'], lmp.get('playas')))
        lib = dict(slot_of(SAVE, lmp), file=app.LIBEDIT_FILE, account=None,
                   library={'mode': 'new', 'user': 'u', 'subtitle': 's', 'file': SAVE.name, 'progress': None, 'name': '', 'saved': None, 'savedName': None})
        check(not [x for x in lib['items'] if x['kind'] == 'playas'] and [x for x in lib['items'] if x['kind'] == 'bank'],
              'the owner’s library editor: the scan has no Play as row (and has the money rows)')
        check(app._trial_picks([CH]) == ['play as look'] and app._trial_picks([{'src': 'bank', 'inv': 0, 'idx': 0, 'value': 1, 'newValue': 2}]) == [],
              'the card’s change counts as a trial pick, a money change does not', app._trial_picks([CH]))
        app.STATE.update(libedit=lib, session=str(TMP))
        del made[:]
        try:
            app.job_patch(app.LIBEDIT_FILE, [CH])
            code = ('none', '')
        except app.Fail as e:
            code = (e.code, str(e.detail))
        check(code == ('trial_not_allowed', 'play as look') and not made and SAVE.read_bytes() == sb and not (TMP / 'mod').exists(),
              'the owner’s library editor: the card’s change is refused as a trial, by name, and nothing is made', code)
        # the day the owner opens trials for users (tested.json trials_for_users): still not in the library editor, whose
        # trial check is off then, so check_changes refuses the change by name itself (review 3)
        app.tested_doc = lambda: {'trials_for_users': True}
        lp = app.policy_now(test=False)
        lmp = app.money_policy(lp)
        check(lp['trials'] is True and lmp['playas'] is False and app.money_policy(app.policy_now())['playas'] is True,
              'with trials open for users, the library editor’s policy still has no Play as; his normal saves keep it', (lp['trials'], lmp.get('playas')))
        lib = dict(slot_of(SAVE, lmp), file=app.LIBEDIT_FILE, account=None,
                   library={'mode': 'new', 'user': 'u', 'subtitle': 's', 'file': SAVE.name, 'progress': None, 'name': '', 'saved': None, 'savedName': None})
        check(not [x for x in lib['items'] if x['kind'] == 'playas'], 'with trials open for users, the library editor’s scan still has no Play as row')
        app.STATE.update(libedit=lib, session=str(TMP))
        del made[:]
        try:
            app.job_patch(app.LIBEDIT_FILE, [CH])
            code = ('none', '')
        except app.Fail as e:
            code = (e.code, str(e.detail))
        check(code == ('trial_not_allowed', 'play as look') and not made and SAVE.read_bytes() == sb and not (TMP / 'mod').exists(),
              'with trials open for users, the library editor still refuses the card’s change by name, and nothing is made', code)
        app.tested_doc = keep[5]
        # a build without the card (a users' build): the change is refused by name before anything is made
        app.OWNER_BUILD = False
        up = app.policy_now()
        try:
            app.check_changes({}, [CH], up)
            code = ('none', '')
        except app.Fail as e:
            code = (e.code, str(e.detail))
        check(up['owner'] is False and app.money_policy(up)['playas'] is False and code == ('trial_not_allowed', 'play as look'),
              'a users’ build: no Play as in its policy, and the change is refused by name', (up['owner'], code))
        try:
            app.check_changes({}, [{'src': 'bank', 'inv': 0, 'idx': 0, 'value': 1, 'newValue': 2}], up)
            code = ('none', '')
        except app.Fail as e:
            code = (e.code, str(e.detail))
        check(code == ('none', ''), 'control: a users’ build still takes a money change through the same gate', code)
        app.OWNER_BUILD = True
    finally:
        app.DATA, app.OWNER_BUILD, app._import_slot, app._check_size = keep[:4]
        app.tested_doc = keep[5]
        app.STATE.clear()
        app.STATE.update(keep[4])
        shutil.rmtree(TMP, ignore_errors=True)
        try:
            TMP.parent.rmdir()                   # testdata\play_as, when no other run uses it
        except OSError:
            pass

print('%d/%d passed   (%.0f s)' % (len(PASS), len(PASS) + len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
