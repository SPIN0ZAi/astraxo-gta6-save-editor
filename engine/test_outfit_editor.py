"""0.7.6 Outfit editor (Trial): Save Garage's Custom Outfit Editor (engine/sgx, by NotHGM, GPL-3.0) inside our engine.

Runs on the decrypted saves on this PC (read only: every change is made in memory and never written to a file):
  A. the package: every engine/sgx module imports, and none of them replaces one of ours (money stays ours);
  B. read: both characters, 11 outfit slots each, on every save;
  C. a real write: what the character wears now goes into a free outfit slot; Save Garage reads it back the same,
     our own modules (neon_outfits, money, Save Doctor) still read the save, and the same edit again changes nothing;
  D. refusals, nothing written: the other character's piece, a piece the PS5 drops, two pieces at one place, an outfit
     with clothes and no name, a game slot;
  E. the app: _oe_apply logs and counts, a refusal is outfit_refused with a plain sentence, no edit = no change.
  F. story garments (app._oe_guard): one the character lacks is refused on every app path, nothing written; owned ones
     still go; owned pieces = Save Garage's bytes, Save Doctor quiet. The flags: allowUntested and acknowledgeUnverified
     are refused everywhere; allowUnwritten (2026-12-11, Trial) is taken in an outfit slot's target only, and only as true.
     It lets costume pieces in and nothing else: story pieces, hideout watches, pieces that hide an outfit (body armour
     the character does not own too) or are deleted by the PS5 and the other character's stay refused.
  F3. hideout watches (app._oe_guard, 2026-12-11): one the character lacks is refused like a story piece (hideout_watch),
     nothing written; owned ones still go; refused when the wardrobe can't be read.
python engine/test_outfit_editor.py
"""
import glob
import os
import sys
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
import importlib
import pkgutil
import sgx
bad = []
for m in pkgutil.iter_modules(sgx.__path__):
    try:
        importlib.import_module('sgx.' + m.name)
    except Exception as e:                      # noqa: BLE001 - the test reports any failure
        bad.append((m.name, repr(e)[:120]))
check(not bad and len(list(pkgutil.iter_modules(sgx.__path__))) >= 80, 'A. every Save Garage module imports from engine/sgx', bad[:3])
import money
import neon_outfits
import save_doctor
check('sgx' not in money.__file__ and 'sgx' not in neon_outfits.__file__, 'A. our money and neon_outfits stay ours')
check(os.path.isfile(os.path.join(HERE, 'sgx', 'SOURCE.txt')) and 'NotHGM' in open(os.path.join(HERE, 'sgx', 'SOURCE.txt'), encoding='utf-8').read(),
      'A. engine/sgx/SOURCE.txt names Save Garage by NotHGM and its commit')
heads = [open(f, encoding='utf-8').readline() for f in glob.glob(os.path.join(HERE, 'sgx', '*.py')) if not f.endswith('__init__.py')]
check(heads and all('Save Garage module' in h and 'NotHGM' in h for h in heads), 'A. every copied module starts with the Save Garage line')

from sgx import outfiteditor as OE
from sgx import savedit
from sgx import garmentdrops

root = os.path.join(os.path.expanduser('~'), 'GTA6SaveEditor', 'consoles')
files, seen = [], set()
for f in sorted(glob.glob(os.path.join(root, '*', 'sessions', '*', 'dec', '*', '*')), reverse=True):
    if os.path.basename(f) != 'memory.dat' and not os.path.basename(f).startswith('SARC'):
        continue
    try:
        st = os.stat(f)
    except OSError:
        continue
    if (st.st_size, int(st.st_mtime)) in seen or st.st_size < 100000:
        continue
    seen.add((st.st_size, int(st.st_mtime)))
    files.append(f)
    if len(files) >= 12:
        break
check(len(files) >= 3, 'saves on this PC to test with', len(files))

# The place the game never lists (a1205245): Save Garage writes there, our app refuses it (hidden_place). 2026-12-13: on
# newer saves it was the first free one, so this test stopped at E and F never ran. C to F use a place the game lists now.
HIDDEN = '%08x' % neon_outfits.HIDDEN_SLOT
reads, wrote = 0, None
for f in files:
    b = open(f, 'rb').read()
    try:
        r = OE.read(b)
    except savedit.SaveError as e:
        print('  (skipped %s: %s)' % (os.path.basename(f), e))
        continue
    cs = r['characters']
    if [c['key'] for c in cs] == ['lucia', 'jason'] and all(len(c['slots']) == 11 for c in cs if not c['problem']):
        reads += 1
    if wrote is None:
        for n, c in enumerate(cs):
            if c['problem']:
                continue
            free = [s['slot'] for s in c['slots'] if s['empty'] and s['slot'] not in (c['current']['slot'], HIDDEN)]
            kits = [[k['id'], k['state']] for k in c['current']['kits'] if k['owned']]
            if free and kits:
                wrote = (f, b, c['key'], free[0], kits)
                break
check(reads >= len(files) - 1 and reads >= 3, 'B. read: Lucia and Jason, 11 outfit slots each', '%d of %d' % (reads, len(files)))

check(wrote is not None, 'C. a save with a free outfit slot and owned clothes worn')
if wrote:
    f, b, who, slot, kits = wrote
    edit = {who: {'slots': {slot: {'kits': kits, 'label': 'cbe62f7c'}}}}
    check(OE.check(b, edit) == {who: {slot: []}}, 'C. check: no problem with what she/he wears now, in a free slot')
    nb, olog = OE.apply(b, edit)
    check(nb != b and len(olog) >= 1 and olog[-1]['what'] == 'outfits', 'C. apply writes the slot and logs it')
    r2 = OE.read(nb)
    s2 = next(s for c in r2['characters'] if c['key'] == who for s in c['slots'] if s['slot'] == slot)
    check(not s2['empty'] and sorted([k['id'], k['state']] for k in s2['kits']) == sorted(kits) and s2['labelName'] == 'Outfit',
          'C. read back: the same pieces, named "Outfit"')
    others = lambda r: [(c['key'], s['slot'], s['kits']) for c in r['characters'] for s in c['slots'] if not (c['key'] == who and s['slot'] == slot)]
    check(others(r2) == others(OE.read(b)), 'C. every other outfit slot is unchanged')
    nb2, log2 = OE.apply(nb, edit)
    check(nb2 == nb and not log2, 'C. the same edit again changes nothing')
    o = neon_outfits.read(nb)
    check(len(o) == 2 and all(len(x['outfits']['slots']) == 31 for x in o), 'C. our neon_outfits still reads the save (31 slots each)')
    d, d0 = save_doctor.scan(nb), save_doctor.scan(b)
    kinds = lambda r: sorted(str(x.get('kind') or x.get('id')) for x in r['problems'])
    check(d['ok'] and kinds(d) == kinds(d0), 'C. Save Doctor finds nothing new after the edit', (kinds(d0), kinds(d)))

    # D. refusals (nothing written)
    def refused(e2):
        try:
            OE.apply(b, e2)
        except savedit.SaveError as e:
            return str(e)
        return ''
    other = 'jason' if who == 'lucia' else 'lucia'
    r0 = OE.read(b)
    theirs = next((g for c in r0['characters'] if c['key'] == other for g in c['owned']), None)
    if theirs:
        check(refused({who: {'slots': {slot: {'kits': kits + [[theirs, '44e21c90']], 'label': 'cbe62f7c'}}}}) in ('not_compatible', 'unverified_garment', 'unowned_garment', 'slot_clash'),
              'D. the other character\'s piece is refused')
    drop = '%08x' % sorted(garmentdrops.DROPPED)[0]
    check(refused({who: {'slots': {slot: {'kits': kits + [[drop, '44e21c90']], 'label': 'cbe62f7c'}}}}) in ('garment_dropped', 'unverified_garment', 'slot_clash'),
          'D. a garment the PS5 drops is refused')
    check(refused({who: {'slots': {slot: {'kits': kits}}}}) == 'unnamed_outfit', 'D. clothes with no name are refused')
    check(refused({who: {'slots': {'9d26590d': {'kits': kits, 'label': 'cbe62f7c'}}}}) == 'not_offered', 'D. a game slot (the main outfit) is refused')

    # E. the app
    import app
    logs = []
    real_log = app.log
    app.log = lambda m: logs.append(m)
    try:
        nb3, n3 = app._oe_apply(b, edit)
        check(nb3 == nb and n3 == 1 and any('Outfit editor (Trial, Save Garage by NotHGM)' in m for m in logs), 'E. _oe_apply: same bytes, 1 slot, a log line crediting Save Garage')
        check(app._oe_apply(b, None) == (b, 0), 'E. no outfit edit: nothing changes')
        try:
            app._oe_apply(b, {who: {'slots': {slot: {'kits': kits}}}})
            check(False, 'E. a refusal becomes outfit_refused')
        except app.Fail as e:
            check(e.code == 'outfit_refused' and 'needs a name' in e.detail, 'E. a refusal becomes outfit_refused with a plain sentence', e.detail)
        try:
            app._oe_apply(b, {who: {'slots': {HIDDEN: {'kits': kits, 'label': 'cbe62f7c'}}}})
            check(False, 'E. an outfit in the place the game never lists is refused')
        except app.Fail as e:
            check(e.code == 'outfit_refused' and 'never lists' in e.detail, 'E. an outfit in the place the game never lists is refused', e.detail)
    finally:
        app.log = real_log

# F. 2026-12-10 story garments (app._oe_guard): an outfit naming a money.STORY_GARMENTS piece the character does not own
# is refused on every app path (check endpoint, _oe_apply, /api/patch's _patch_one), nothing written; owned ones still go
# through; the flags follow the rule above; owned pieces give the same bytes as OE.apply. Saves from
# C:\Users\<you>\Documents\GTA VI Saves (files starting JSAV), read into memory only.
import app
import hashlib
docs = os.path.join(os.path.expanduser('~'), 'Documents', 'GTA VI Saves')
GEN = 'cbe62f7c'
TB, HC = save_doctor.MISSION['thrillbillies'][0], save_doctor.MISSION['hiddencharges'][0]


def jsav_files():
    for dp, dn, fn in sorted(os.walk(docs)):
        dn.sort()
        for n in sorted(fn):
            p = os.path.join(dp, n)
            try:
                with open(p, 'rb') as fh:
                    if fh.read(4) == b'JSAV':
                        yield p
            except OSError:
                continue


def done_of(b):
    try:
        ents, secs = money._load(b)[:2]
        return save_doctor._done_ids(ents, secs)
    except Exception:                           # noqa: BLE001 - not a save we can test with
        return None


early = owned_story = None
for p in jsav_files():
    if early and owned_story:
        break
    b = open(p, 'rb').read()
    done = done_of(b)
    try:
        r = OE.read(b)
    except savedit.SaveError:
        continue
    for nth, c in enumerate(r['characters']):
        if c['problem'] or c['owned'] is None or nth > 1:
            continue
        own = {int(g, 16) for g in c['owned']}
        free = [s['slot'] for s in c['slots'] if s['empty'] and s['slot'] != c['current']['slot'] and s['listed']]
        kits = [[k['id'], k['state']] for k in c['current']['kits'] if k['owned']]
        if (early is None and done is not None and TB not in done and HC not in done and free and kits
                and len(save_doctor.SET['stall'][nth] - own) >= save_doctor.need(len(save_doctor.SET['stall'][nth]))
                and save_doctor.SET['ch4'][nth] - own):
            early = (p, b, c['key'], nth, free, kits, own)
        if owned_story is None and free:
            shown, model, guess, unt = c['shown'] or {}, c['modelStates'] or {}, c['guessStates'] or {}, set(c['untested'] or [])
            for g in sorted(own & money.STORY_GARMENTS):
                h = '%08x' % g
                st = (shown.get(h) or [None])[0] or model.get(h) or guess.get(h)
                if h in unt or not st:
                    continue
                e1 = {c['key']: {'slots': {free[0]: {'kits': [[h, st]], 'label': GEN}}}}
                try:
                    if OE.check(b, e1) == {c['key']: {free[0]: []}}:
                        owned_story = (p, b, c['key'], e1, h)
                        break
                except savedit.SaveError:
                    continue

check(early is not None, 'F. a save from before Thrillbillies (and Hidden Charges) with a free outfit slot and stall pieces not owned')


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def every_path(p, b, e2):
    """[(path, Fail code, detail)] for the three app paths, and whether anything was written (file, import, bytes)."""
    out, imported = [], []
    real = (app._find_slot, app._import_slot, app._check_size, app.stage, app.log)
    app._find_slot = lambda n: {'base': p} if n == 'F-test' else None
    app._import_slot = lambda *a, **k: imported.append(a)
    app._check_size = lambda *a, **k: None
    app.stage = lambda *a, **k: None
    app.log = lambda m: None
    h0 = sha(p)
    try:
        for name, run in (('check', lambda: app.outfit_editor_check('F-test', e2)), ('apply', lambda: app._oe_apply(b, e2)),
                          ('patch', lambda: app._patch_one({'base': p}, [], {'F-test': True}, e2))):
            try:
                run()
                out.append((name, None, ''))
            except app.Fail as e:
                out.append((name, e.code, e.detail))
    finally:
        app._find_slot, app._import_slot, app._check_size, app.stage, app.log = real
    return out, bool(imported) or sha(p) != h0


if early:
    p, b, who, nth, free, kits, own = early
    b0 = bytes(b)
    stall = sorted(save_doctor.SET['stall'][nth] - own)
    # the hole, shown on Save Garage's own apply: every stall piece the character lacks, spread over the free slots
    plan = {}
    # (the way each is worn: 44e21c90, else one the game itself wears the piece in. Save Garage 1.56.0 knows more of those
    # and refuses 44e21c90 on some pieces, 'unknown_state', which 1.52.0 let through)
    from sgx import wearstates
    for g in stall:
        ways = ['44e21c90'] + ['%08x' % x for x in (wearstates.GAME[who].get(g) or (0, ()))[1]]
        for s, way in ((s, way) for s in free for way in ways):
            t2 = dict(plan)
            t2[s] = plan.get(s, []) + [['%08x' % g, way]]
            try:
                bad = OE.check(b, {who: {'slots': {k: {'kits': v, 'label': GEN} for k, v in t2.items()}}})
            except savedit.SaveError:
                continue
            if not any(x not in OE.ALLOWED_CODES for x in bad[who][s]):
                plan = t2
                break
    check(len(plan) and sum(map(len, plan.values())) >= len(stall) - 1, 'F. control: (nearly) every stall piece can be put in by Save Garage',
          (len(stall), {k: len(v) for k, v in plan.items()}))
    hole = {who: {'slots': {k: {'kits': v, 'label': GEN} for k, v in plan.items()}}}
    nbh = OE.apply(b, hole)[0]
    st = [(x.get('kind'), x.get('set')) for x in save_doctor.scan(nbh)['problems']]
    check(('story', 'stall') in st and ('story', 'stall') not in [(x.get('kind'), x.get('set')) for x in save_doctor.scan(b)['problems']],
          'F. control: Save Garage\'s apply alone writes the stall pieces and Save Doctor reports the stall softlock', st)
    res, wrote_any = every_path(p, b, hole)
    check(all(c == 'outfit_refused' and 'story piece' in d for _, c, d in res) and not wrote_any and b == b0,
          'F. the stall pieces are refused on the check, apply and /api/patch paths; nothing written', res)
    one = {who: {'slots': {free[0]: {'kits': kits + [['%08x' % stall[0], '44e21c90']], 'label': GEN}}}}
    res, wrote_any = every_path(p, b, one)
    check(all(c == 'outfit_refused' and ('%08x' % stall[0]) in d for _, c, d in res) and not wrote_any,
          'F. one stall piece mixed with owned clothes: refused on every path, naming the piece', res)
    big = next((g for g in stall if g >= 1 << 31), None)   # a piece whose id is negative as a signed 32-bit number
    for form, why in ((big, 'story piece'), ('0x%08X' % (big or 0), 'story piece'), ((big or 0) - (1 << 32), 'bad_hash')):
        if big is None:
            print('NOTE F. no unowned stall piece with an id above 0x7fffffff: id-form checks skipped')
            break
        try:
            app._oe_apply(b, {who: {'slots': {free[0]: {'kits': [[form, '44e21c90']], 'label': GEN}}}})
            ok, d = False, ''
        except app.Fail as e:
            ok, d = e.code == 'outfit_refused' and why in e.detail, e.detail
        check(ok, 'F. the stall piece written as %r is refused (%s)' % (form, why), d)
    ch4 = sorted(save_doctor.SET['ch4'][nth] - own)
    e4 = {who: {'slots': {free[0]: {'kits': [['%08x' % ch4[0], '44e21c90']], 'label': GEN}}}}
    raw_ok = True
    try:
        OE.apply(b, e4)
    except savedit.SaveError:
        raw_ok = False
    res, wrote_any = every_path(p, b, e4)
    check(raw_ok and all(c == 'outfit_refused' and 'story piece' in d for _, c, d in res) and not wrote_any,
          'F. a ch4 story piece (Hidden Charges set) not owned: Save Garage would write it, every app path refuses it', res)
    # the flags (ui/app.js oeBody). Two are never sent by the page: refused wherever they stand, whatever they say. The third,
    # allowUnwritten (2026-12-11, a share code's costume pieces), only as true and only in an outfit slot's target
    plain = {'kits': kits, 'label': GEN}
    put = lambda x, **c: {who: dict({'slots': {free[0]: x}}, **c)}
    for flag, e2 in (('allowUntested on the character', put(plain, allowUntested=True)),
                     ('allowUntested: false on the character', put(plain, allowUntested=False)),
                     ('allowUntested in a slot', put(dict(plain, allowUntested=True))),
                     ('acknowledgeUnverified on the character', put(plain, acknowledgeUnverified=True)),
                     ('acknowledgeUnverified: false on the character', put(plain, acknowledgeUnverified=False)),
                     ('acknowledgeUnverified in a slot', put(dict(plain, acknowledgeUnverified=True))),
                     ('allowUnwritten on the character', put(plain, allowUnwritten=True)),
                     ('allowUnwritten: false in a slot', put(dict(plain, allowUnwritten=False))),
                     ('allowUnwritten: 1 in a slot', put(dict(plain, allowUnwritten=1))),
                     ('allowUnwritten: "true" in a slot', put(dict(plain, allowUnwritten='true'))),
                     ('allowUnwritten: null in a slot', put(dict(plain, allowUnwritten=None))),
                     ('allowUntested next to allowUnwritten', put(dict(plain, allowUnwritten=True), allowUntested=True)),
                     ('acknowledgeUnverified next to allowUnwritten', put(dict(plain, allowUnwritten=True), acknowledgeUnverified=True))):
        res, wrote_any = every_path(p, b, e2)
        check(all(c == 'outfit_refused' and 'not understood' in d for _, c, d in res) and not wrote_any,
              'F. an edit carrying %s is refused on every path' % flag, res)
    # what allowUnwritten lets in: costume pieces, nothing else
    from sgx import equip, featurelib as _fl, items, money as _sgm, tryonpieces
    import lookcodes
    _s = _fl.Save(b)
    EV = OE._Evidence(_s.text(OE.SEC), _s.text(_sgm.SEC_INV), who)
    other = 'jason' if who == 'lucia' else 'lucia'
    ALLOW = dict(plain, allowUnwritten=True)
    _quiet, app.log, _find = app.log, (lambda m: None), app._find_slot
    app._find_slot = lambda n: {'base': p}
    try:
        got, n6 = app._oe_apply(b, put(ALLOW))
        check(got == OE.apply(b, put(plain))[0] and n6 == 1, 'F. allowUnwritten on an outfit of owned clothes: the same bytes as without it')
        costume = next(([g, st] for o in OE.BUNDLED[who] for g, st in o['kits'] if EV.garment(int(g, 16), int(st, 16)) == ['unowned_garment']
                        and equip._kit_slot(int(g, 16), EV.rowmap) is None), None)
        check(costume is not None, 'F. a costume piece %s can not be given' % who)
        # 2026-12-16: the Blue Fur Mascot's 5e478c3c is in a list now (Kerosene: beltattachmentnovelty_mr1_000, Jason's body;
        # engine/npcindex.py), so the piece of no list is another code no list has (checked below); 5e478c3c: further down
        NOLIST = 0x93338372
        check(NOLIST not in items.ITEMS and lookcodes.body_of(NOLIST) is None and not __import__('npcindex').is_npc(NOLIST), 'F. 93338372 is in no list')
        for what, k in (('a costume piece of the game\'s own outfits', costume), ('a piece of no list', ['93338372', '44e21c90'])):
            e6 = put(dict(ALLOW, kits=kits + [k]))
            res, wrote_any = every_path(p, b, put(dict(plain, kits=kits + [k])))
            check(all(c == 'outfit_refused' and k[0] in d for _, c, d in res) and not wrote_any, 'F. %s without allowUnwritten: refused on every path' % what, res)
            pr = app.outfit_editor_check('F-test', e6)
            got, n6 = app._oe_apply(b, e6)
            back = next(x for c in OE.read(got)['characters'] if c['key'] == who for x in c['slots'] if x['slot'] == free[0])
            check(pr == {'problems': {who: {free[0]: ['unwritten_garment']}}} and n6 == 1 and got == OE.apply(b, e6)[0]
                  and [[x['id'], x['state']] for x in back['kits']] == kits + [k],
                  'F. %s with allowUnwritten: the check names it (unwritten_garment), the slot holds exactly the outfit' % what, pr)
            check(set(next(c for c in OE.read(got)['characters'] if c['key'] == who)['owned']) == {'%08x' % g for g in EV.owned},
                  'F. %s is not added to the wardrobe' % what)
        # 2026-12-16: a piece made for the other character's body (npcindex) stays out with allowUnwritten too; on its own body it goes in
        fur = ['5e478c3c', '44e21c90']
        res, wrote_any = every_path(p, b, put(dict(ALLOW, kits=kits + [fur])))
        if lookcodes.body_of(0x5e478c3c) not in (None, who):
            check(all(c == 'outfit_refused' and 'not_compatible' in d for _, c, d in res) and not wrote_any, 'F. the Blue Fur Mascot\'s 5e478c3c (Jason\'s body) on %s with allowUnwritten: not_compatible on every path' % who, res)
        else:
            check(app.outfit_editor_check('F-test', put(dict(ALLOW, kits=kits + [fur]))) == {'problems': {who: {free[0]: ['unwritten_garment']}}}, 'F. 5e478c3c on its own body with allowUnwritten: unwritten_garment')
        watch = next(('%08x' % w for w in sorted(money.LUXURY_WATCHES) if w not in own and EV.catalog(w) == 'mine'), None)
        hides = '%08x' % sorted(equip.HIDES[who])[0]
        drop = next('%08x' % g for g in sorted(garmentdrops.DROPPED) if g not in tryonpieces.DROPPED_OK and EV.garment(g, OE.BASE, True) == ['garment_dropped'])
        theirs = next('%08x' % g for g in sorted(items.ITEMS) if EV.catalog(g) == 'other' and EV.garment(g, OE.BASE, True) == ['not_compatible'])
        # a costume piece whose model is made for the other body (its name says so): no catalogue entry. Save Garage 1.56.0
        # took it with allowUnwritten (unwritten_garment); 1.57.0 refuses it itself (OTHER BODY: not_compatible)
        body = next('%08x' % int(g, 16) for o in OE.D.OUTFITS if o['who'] == other for g, _ in o['kits']
                    if lookcodes.body_of(int(g, 16)) == other and int(g, 16) not in items.ITEMS
                    and EV.garment(int(g, 16), OE.BASE, True) == ['not_compatible'])
        # body armour: an item of the game's list nobody can be given here; worn unowned it hid whole outfits (Save Garage 1.57.0)
        vest = next('%08x' % v for v in sorted(items.VEST_GARMENTS) if v not in own and lookcodes.body_of(v) in (None, who) and lookcodes.needs_owning(v, who))
        for what, g, say in (('a stall piece not owned', '%08x' % stall[0], 'story piece'), ('a Hidden Charges story piece not owned', '%08x' % ch4[0], 'story piece'),
                             ('a hideout watch not owned', watch, 'hideout watch'), ('a piece that hides an outfit', hides, 'disappear'),
                             ('a piece the PS5 deletes', drop, 'deleted by the PS5'), ('the other character\'s piece', theirs, 'other character'),
                             ('a costume piece made for the other body', body, 'other character'),
                             ('body armour not owned', vest, 'disappear')):
            res, wrote_any = every_path(p, b, put(dict(ALLOW, kits=[[g, '44e21c90']])))
            check(all(c == 'outfit_refused' and g in d and say in d for _, c, d in res) and not wrote_any,
                  'F. allowUnwritten does not let in %s (%s): refused on every path' % (what, g), res)
        e7 = put(dict(ALLOW, kits=[[body, '44e21c90']]))
        try:
            OE.check(b, e7)
            c7 = 'ok'
        except _fl.FeatureError as e:
            c7 = (str(e), getattr(e, 'detail', None))
        check(c7[0] == 'not_compatible', 'F. control: Save Garage 1.57.0 alone refuses the costume piece made for the other body too (not_compatible)', c7)
        # a save where this character has it on record already (as Save Garage 1.56.0 wrote it, with allowUnwritten): that
        # outfit can still be changed. Written here as its apply wrote the record, without its 1.57.0 check
        (free_i, (k7, l7, f7)), = OE._norm(e7)[who][0].items()
        s7 = _fl.Save(b)
        t7 = s7.text(OE.SEC)
        a7, z7 = OE.O._layout(t7)[who][free_i]
        r7 = OE.O.record_text(free_i, k7, l7, f7)
        t7b = t7[:a7] + r7 + t7[z7:]
        OE.O._verify(t7, t7b, {who: {free_i: r7}})
        s7.set_text(OE.SEC, t7b)
        held = s7.build()
        check(any((g & 0xffffffff) == int(body, 16) for g, _ in OE._Evidence(_fl.Save(held).text(OE.SEC), _fl.Save(held).text(_sgm.SEC_INV), who).recs[free_i][0]),
              'F. the save made for the next check holds the costume piece in that place')
        try:
            app._oe_guard(OE, held, put(dict(ALLOW, kits=[[body, '44e21c90']] + kits)))
            ok7 = True
        except savedit.SaveError as e:
            ok7 = str(e)
        check(ok7 is True, 'F. the same piece already in this character\'s own record: not refused', ok7)
    finally:
        app.log, app._find_slot = _quiet, _find
    # owned pieces: exactly Save Garage's bytes, and Save Doctor finds nothing new
    e5 = {who: {'slots': {free[0]: {'kits': kits, 'label': GEN}}}}
    want = OE.apply(b, e5)[0]
    real_log = app.log
    app.log = lambda m: None
    try:
        got, n5 = app._oe_apply(b, e5)
    finally:
        app.log = real_log
    kinds = lambda r: sorted(str(x.get('kind') or x.get('id')) for x in r['problems'])
    check(got == want and got != b and n5 == 1, 'F. owned pieces: the same bytes as Save Garage\'s apply, 1 slot')
    check(kinds(save_doctor.scan(got)) == kinds(save_doctor.scan(b)), 'F. Save Doctor finds nothing new after the owned edit')

if owned_story:
    p, b, who, e1, h = owned_story
    real_log = app.log
    app.log = lambda m: None
    try:
        got, n1 = app._oe_apply(b, e1)
    finally:
        app.log = real_log
    check(got == OE.apply(b, e1)[0] and n1 == 1, 'F. a story piece the character owns (%s, %s) is still accepted, same bytes' % (h, who))
else:
    print('NOTE F. no save here has a character owning a story piece that fits an outfit: the owned-story check was skipped')

# F2. 2026-12-10 (the second review): a slot the game filled can hold a story piece its character does not own (one save
# of 411 on this PC, sha1 ba1e37c6...: Lucia's Peep Toe Stilettos in a saved outfit, from before Thrillbillies). The page
# sends all of a slot's pieces when the user changes anything in it (ui/app.js oeBody), and Save Garage's apply then adds
# that piece to the wardrobe: 0.7.6-0.8.6 did. Now every app path refuses and names the piece; with the piece taken off
# the edit goes through as before and nothing is added.
kept = None
for p in jsav_files():
    try:
        raw = open(p, 'rb').read()
    except OSError:
        continue
    if not hashlib.sha1(raw).hexdigest().startswith('ba1e37c6'):
        continue
    for c in OE.read(raw)['characters']:
        for s in c['slots']:
            story = [k for k in s['kits'] if int(k['id'], 16) in money.STORY_GARMENTS and k.get('owned') is False]
            other = [k for k in s['kits'] if k not in story]
            if kept is None and story and other and s.get('listed') and s['slot'] != c['current']['slot']:
                kept = (p, raw, c['key'], s, story, other)
    break

if kept:
    p, raw, who, s, story, other = kept
    sid = story[0]['id']
    owned_now = lambda bb: set(next(c for c in OE.read(bb)['characters'] if c['key'] == who)['owned'])
    body = lambda kits: {who: {'slots': {s['slot']: {'kits': [[k['id'], k['state']] for k in kits], 'label': s['label']}}}}
    e_keep = body([k for k in s['kits'] if k is not other[0]])       # the user takes one other piece off the outfit
    try:
        added = sid in owned_now(OE.apply(raw, e_keep)[0])
    except savedit.SaveError as e:
        added = 'Save Garage refuses: %s' % e
    check(added is True and sid not in owned_now(raw),
          'F2. control: Save Garage\'s apply alone takes that edit and adds the story piece %s to the wardrobe' % sid, added)
    res, wrote_any = every_path(p, raw, e_keep)
    check(all(c == 'outfit_refused' and sid in d and 'Take it off this outfit first' in d for _, c, d in res) and not wrote_any,
          'F2. the edit is refused on the check, apply and /api/patch paths, naming the piece; nothing written', res)
    name = story[0].get('label') or story[0].get('name')
    check(bool(name) and all('%s (%s)' % (sid, name) in d for _, _, d in res), 'F2. the refusal gives the piece\'s name too (%s)' % name, res)
    e_off = body(other)                                               # the user takes the story piece off as well
    try:
        want = OE.apply(raw, e_off)[0]
    except savedit.SaveError as e:
        want = None
        check(False, 'F2. Save Garage takes the outfit without the story piece', e)
    if want is not None:
        real_log = app.log
        app.log = lambda m: None
        try:
            got, n2 = app._oe_apply(raw, e_off)
        finally:
            app.log = real_log
        check(got == want and got != raw and n2 == 1 and sid not in owned_now(got),
              'F2. with the story piece taken off: accepted, the same bytes as Save Garage\'s apply, and the piece is still not owned')
else:
    print('NOTE F2. the save with a story piece in a saved outfit (sha1 ba1e37c6...) is not on this PC: the check was skipped')

# F3. 2026-12-11 review (save-safety-2): a hideout watch (money.LUXURY_WATCHES) the character does not own is refused the
# way an unowned story piece is (app._oe_guard: code hideout_watch, the piece and its name, the outfit), on every app path,
# nothing written, though Save Garage's apply alone would add it. An owned watch still goes through with Save Garage's
# bytes. A story piece is still story_garment. When the wardrobe can't be read, a watch is refused too (fail closed).
from sgx import featurelib, money as sgmoney


def guard_error(b, e2, oe=OE):
    try:
        app._oe_guard(oe, b, e2)
    except savedit.SaveError as e:
        return e
    return None


class _NoWardrobe:
    """Save Garage's OE with a wardrobe that can't be read (raises) or does not show what is owned (inv_ok False)."""

    def __init__(self, raises):
        self.raises = raises

    def __getattr__(self, k):
        return getattr(OE, k)

    def _Evidence(self, t, inv, who):
        if self.raises:
            raise KeyError('wardrobe')
        ev = OE._Evidence(t, inv, who)
        ev.inv_ok = False
        return ev


watch_no = watch_yes = None
for p in jsav_files():
    if watch_no and watch_yes:
        break
    b = open(p, 'rb').read()
    try:
        r = OE.read(b)
    except savedit.SaveError:
        continue
    for c in r['characters'][:2]:
        if c['problem'] or c['owned'] is None:
            continue
        own = {int(g, 16) for g in c['owned']}
        free = [s['slot'] for s in c['slots'] if s['empty'] and s['slot'] != c['current']['slot'] and s['listed']]
        if not free:
            continue
        shown, model, guess, unt = c['shown'] or {}, c['modelStates'] or {}, c['guessStates'] or {}, set(c['untested'] or [])
        for w in sorted(money.LUXURY_WATCHES):
            if (watch_yes if w in own else watch_no) is not None:
                continue
            h = '%08x' % w
            st = (shown.get(h) or [None])[0] or model.get(h) or guess.get(h)
            if h in unt or not st:
                continue
            e1 = {c['key']: {'slots': {free[0]: {'kits': [[h, st]], 'label': GEN}}}}
            try:
                if OE.check(b, e1) != {c['key']: {free[0]: []}}:
                    continue
                want = OE.apply(b, e1)[0]           # Save Garage's apply alone takes it (no item limit in this save)
            except savedit.SaveError:
                continue
            x = (p, b, c['key'], free[0], e1, h, st, want)
            if w in own:
                watch_yes = x
            else:
                watch_no = x

check(watch_no is not None, 'F3. a save with a hideout watch not owned that Save Garage\'s apply alone would add')
if watch_no:
    p, b, who, slot, e1, h, st, want = watch_no
    b0 = bytes(b)
    owned_now = lambda bb: set(next(c for c in OE.read(bb)['characters'] if c['key'] == who)['owned'])
    check(h not in owned_now(b) and h in owned_now(want), 'F3. control: Save Garage\'s apply alone adds the watch %s (%s) to the wardrobe' % (h, who))
    s = featurelib.Save(b)
    x = OE._Evidence(s.text(OE.SEC), s.text(sgmoney.SEC_INV), who).component(int(h, 16), int(st, 16))
    name = x.get('label') or x.get('name')
    e = guard_error(b, e1)
    check(bool(name) and e is not None and str(e) == 'hideout_watch' and getattr(e, 'detail', None) == '%s (%s)' % (h, name)
          and getattr(e, 'part', None) == 'outfitEditor' and getattr(e, 'field', None) == '%s:%s' % (who, slot),
          'F3. _oe_guard: hideout_watch, with the piece, its name (%s) and the outfit' % name,
          (str(e) if e else None, getattr(e, 'detail', None), getattr(e, 'part', None), getattr(e, 'field', None)))
    try:
        res, wrote_any = every_path(p, b, e1)
    except Exception as ex:                     # noqa: BLE001 - a path that did not refuse went on past every_path's stubs
        res, wrote_any = [('a path went on', repr(ex)[:80], '')], True
    check(all(c == 'outfit_refused' and '%s (%s)' % (h, name) in d for _, c, d in res) and not wrote_any and b == b0,
          'F3. the watch not owned is refused on the check, apply and /api/patch paths, naming it; nothing written', res)
    e_on = {who: {'slots': {slot: dict(e1[who]['slots'][slot], allowUnwritten=True)}}}
    res_on, wrote_any = every_path(p, b, e_on)
    check(all(c == 'outfit_refused' and '%s (%s)' % (h, name) in d for _, c, d in res_on) and not wrote_any and str(guard_error(b, e_on)) == 'hideout_watch',
          'F3. the same with allowUnwritten in the slot: still refused on every path', res_on)
    # 2026-12-11 repair round (reviewer): the user reads a plain sentence (app.OE_SAY), never only the code hideout_watch.
    # Round 2 of the Outfits work (review point 4, the lead's decision): the code also goes in the brackets at the start,
    # where the page finds it and says it in the user's language; the sentence after the colon has no code
    check(all('hideout watch' in d and d.endswith(' %s.' % app.OE_SAY['hideout_watch']) and d.split('):', 1)[0].endswith(', hideout_watch')
              and 'hideout_watch' not in d.split('):', 1)[1] for _, c, d in res),
          'F3. the refusal says in words that it is a hideout watch; its code only in the brackets, for the page', res[:1])
check(watch_yes is not None, 'F3. a save with an owned hideout watch that fits a free outfit')
if watch_yes:
    p, b, who, slot, e1, h, st, want = watch_yes
    real_log = app.log
    app.log = lambda m: None
    try:
        got, n1 = app._oe_apply(b, e1)
    finally:
        app.log = real_log
    check(guard_error(b, e1) is None and got == want and got != b and n1 == 1,
          'F3. a hideout watch the character owns (%s, %s) is still accepted, the same bytes as Save Garage\'s apply' % (h, who))
    for raises in (True, False):                # the wardrobe can't be read, or doesn't show ownership: refused, as a story piece is
        e = guard_error(b, e1, _NoWardrobe(raises))
        check(e is not None and str(e) == 'hideout_watch' and getattr(e, 'detail', None) == h and getattr(e, 'field', None) == '%s:%s' % (who, slot),
              'F3. wardrobe %s: even an owned watch is refused (hideout_watch), nothing shows it is owned' % ('cannot be read' if raises else 'not shown'),
              (str(e) if e else None, getattr(e, 'detail', None)))
if early:
    p, b, who, nth, free, kits, own = early
    g = '%08x' % sorted(save_doctor.SET['stall'][nth] - own)[0]
    e = guard_error(b, {who: {'slots': {free[0]: {'kits': [[g, '44e21c90']], 'label': GEN}}}})
    check(e is not None and str(e) == 'story_garment' and str(getattr(e, 'detail', '')).startswith(g) and getattr(e, 'field', None) == '%s:%s' % (who, free[0]),
          'F3. a story piece not owned is still story_garment (%s)' % g, (str(e) if e else None, getattr(e, 'detail', None)))

print('%d passed, %d failed (%.0f s)' % (passed, failed, time.time() - t0))
sys.exit(1 if failed else 0)
