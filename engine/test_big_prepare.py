"""The big Prepare (0.8.10): Completion picks, the older cards and trophies by name in ONE /api/patch job, on real saves.

app._patch_one applies them in this order: the Completion picks first (they mark what is left AND raise its counter),
then the older cards, re-based on the save as the picks left it, then the Outfit editor and the pocket items, and the
trophies by name last (what another change did already stays as it is). Each part has its own test; this one checks
that they work TOGETHER, through the app's own function:
  A  one Prepare with all three: it goes through, the History names them in that order, the result is read by every
     reader (money.scan, Completion, trophies, Save Doctor);
  B  no 100% line is shorter than with the Completion picks alone, and every picked trophy reads done (The Goodtime
     State: ready, the game gives it when the last area is walked);
  C  the things the editor leaves to the game stay left: Wyman's cars, their 15 wrecks, the watches of gang hideouts
     not cleared, the WAiNK scans while their gate is shut (the Collectibles row's own 'held' numbers);
  D  the same picks give the same save byte for byte, and the trophies are really part of it;
  E  a refusal of one part stops the whole Prepare: nothing is written;
  F  the Items rule holds for the Completion picks too: a pick that takes a character over the most a save is known to
     load (the Gym memberships add 5 to 8 Items) is refused under the rule 'new' and noted under 'warn' (the rule of
     every real Prepare while trials are always open, in both builds: pinned too);
  G  the History names what was written, in the order it was applied: the Completion picks first, then only the older
     cards that still had work to do (with the value they started from after the picks), the trophies last;
  H  the library editor's save takes none of the parts that are for a PS5 user's own save: each is refused, none dropped.

Saves are read from engine/testdata/vehicles and changed in memory only. No network, no PS5.
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import app  # noqa: E402
import completion as C  # noqa: E402
import money  # noqa: E402
import save_doctor  # noqa: E402
import trophies as T  # noqa: E402
from sgx import activities2, reapply  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
SAVES = {p.stem: p for p in sorted((HERE / 'testdata' / 'vehicles').glob('*.dat'))}
POL = app.money_policy()
ACTS = ['races', 'racechallenges', 'shootingranges', 'videogames', 'pool', 'minigolf', 'drones']
OLD_CARDS = ('trophyset', 'collect', 'stunts', 'activities', 'medals', 'explore')


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('    FAIL', name, '--', str(detail)[:500], flush=True)
    return bool(ok)


def lines(b):
    from sgx import checklist
    return {x['key']: x for x in checklist.read(b, items=False)['lines']}


def findings(b):
    d = save_doctor.scan(b, None)
    assert d['ok'] and d['checks'], d.get('error')
    return sorted(str(x.get('id') or x.get('key')) for x in d['problems'])


def completion_pick(b):
    """The picks test_completion.together uses: challenges, stunts, cheats, three collectible kinds, the activities."""
    rows = {x['key']: x for x in activities2.read(b)['lines']}
    level = {k: 'full' if rows[k].get('confidence') in ('verified', 'tested', 'experimental') or reapply._can_raise(rows[k])
             else 'counter' for k in ACTS}
    return {'challenges': {'categories': 'all'}, 'stunts': {'groups': ['jumps', 'base', 'bridges']}, 'cheats': {'cheats': 'all'},
            'collectibles': {'categories': ['magazines', 'cards', 'watches'], 'card_items': 'skip', 'watch_items': 'skip'},
            'activities2': {'lines': list(ACTS), 'level': level, 'unverified_ok': any(
                level[k] == 'full' and rows[k].get('confidence') not in ('verified', 'tested') for k in ACTS)}}


def old_cards(b):
    """The older cards for the same things, each to its most (what Max everything and the record sets send)."""
    return [{'src': x['src'], 'inv': x['inv'], 'idx': x['idx'], 'value': x['value'], 'newValue': x['max']}
            for x in money.scan(b, POL)['items'] if x.get('src') in OLD_CARDS and type(x.get('max')) is int
            and x['value'] < x['max'] and not x.get('locked')]


def trophy_ids(b):
    """Every trophy the page offers a button for on this save (2026-12-12: one the save marks as given too, when its
    progress is not done: the mark alone is not proof)."""
    return [r['id'] for r in T.read(b)['trophies'] if r.get('settable') and not r.get('blocked')
            and r.get('state') not in ('done', 'unknown')]


def held(b):
    row = next((x for x in money.scan(b, POL)['items'] if x.get('src') == 'collect'), None) or {}
    return {k: row.get(k) for k in ('held', 'heldScans', 'heldShells', 'heldWatches')}


def prepare(name, b, changes, **parts):
    """One Prepare through app._patch_one, the save and the upload step stubbed: (new bytes, History list) or the Fail."""
    made = []
    slot = {'file': 'sdimg_SAVEDATASARC0001', 'dir': str(SAVES[name].parent), 'inner': SAVES[name].name, 'items': [], 'accountId': '0'}
    keep = app._import_slot, app._find_slot, app._check_size
    app._import_slot = lambda s, data, ch, *a, **k: made.append((data, ch))
    app._find_slot = lambda n: slot if n == slot['file'] else None
    app._check_size = lambda s, d: None
    try:
        app._patch_one(slot, changes, **parts)
    except app.Fail as e:
        return e, made
    finally:
        app._import_slot, app._find_slot, app._check_size = keep
    return made[0] if len(made) == 1 else None, made


ran, DROPPED = 0, []
for name in ('save05', 'save06', 'save08', 'save01', 'save03'):
    if name not in SAVES:
        continue
    b = SAVES[name].read_bytes()
    print('%s  (%.0f s)' % (name, time.time() - T0), flush=True)
    pick, cards, ids = completion_pick(b), old_cards(b), trophy_ids(b)
    if 'the_goodtime_state' in ids and any(c['src'] == 'fog' for c in cards):
        cards = [c for c in cards if c['src'] != 'fog']          # the map card and that trophy exclude each other (the page says so)
    got, made = prepare(name, b, cards, completion=pick, trophies=ids)
    if not check(isinstance(got, tuple), '%s A: Completion picks, %d older cards and %d trophies go through in one Prepare'
                 % (name, len(cards), len(ids)), getattr(got, 'args', got)):
        continue
    ran += 1
    out, hist = got
    kinds = [h['kind'] for h in hist]
    # G. the History: what was written, in the order it was applied
    left = app._after_completion(b, app._completion_apply(b, pick)[0], [dict(c) for c in cards], app.money_policy()) if cards else []
    want = [(app.SRC_KIND.get(c['src']) or c['src'], c['value'], int(c['newValue'])) for c in left if int(c['newValue']) != c['value']]
    told = [(h['kind'], h['from'], h['to']) for h in hist if h['kind'] not in ('completion', 'trophies', 'swap')]
    DROPPED.append(len(cards) - len(want))
    check(kinds[0] == 'completion' and kinds.count('completion') == 1 and kinds.count('trophies') <= 1
          and ('trophies' not in kinds or kinds[-1] == 'trophies') and told == want,
          '%s G: the History has the Completion picks first, then the %d of %d older cards that still had work, the trophies last'
          % (name, len(want), len(cards)), (kinds[:3], len(told), len(want)))
    check(len(made) == 1 and out != b and 'completion' in kinds
          and (not ids or kinds[-1] == 'trophies' or 'trophies' not in kinds), '%s A: one upload; the History names the parts, trophies last' % name, kinds)
    try:
        after = T.read(out)
        C.read(out)
        money.scan(out, POL)
        readable = True
    except Exception as e:                                       # any reader failing is the finding
        readable, after = False, repr(e)
    if not check(readable, '%s A: every reader still reads the result' % name, after):
        continue
    f0, f1 = findings(b), findings(out)
    # an older card may also repair something (Explore everything shows hidden clothes), so fewer findings are fine: no NEW one
    check(set(f1) <= set(f0), '%s A: Save Doctor finds nothing new (%d before, %d after)' % (name, len(f0), len(f1)), sorted(set(f1) - set(f0)))
    # B. the lines and the trophies
    alone = lines(app._completion_apply(b, pick)[0])
    now = lines(out)
    short = {k: (now[k].get('value'), alone[k].get('value')) for k in alone if (now[k].get('percent') or 0) < (alone[k].get('percent') or 0) - 0.01}
    check(not short, '%s B: no 100%% line is shorter than with the Completion picks alone' % name, short)
    state = {r['id']: r for r in after['trophies']}
    bad = {i: (state[i].get('state'), state[i].get('blocked')) for i in ids
           if state[i].get('state') not in ('done', 'ready') or (state[i].get('state') == 'ready' and i != 'the_goodtime_state')}
    check(not bad, '%s B: all %d picked trophies read done (The Goodtime State: ready)' % (name, len(ids)), bad)
    # C. what the editor leaves to the game
    h0, h1 = held(b), held(out)
    check(all((h1[k] or 0) >= (h0[k] or 0) for k in ('heldShells', 'heldWatches')) and (h1['heldScans'] or 0) >= (h0['heldScans'] or 0)
          and (h1['held'] or 0) >= (h0['heldShells'] or 0) + (h0['heldWatches'] or 0),
          '%s C: the wrecks, the hideout watches and the locked scans are still left for the game' % name, (h0, h1))
    # D. the same picks give the same save
    again, _ = prepare(name, b, cards, completion=pick, trophies=ids)
    check(isinstance(again, tuple) and again[0] == out, '%s D: the same Prepare twice gives the same save, byte for byte' % name)
    if ids:                                                       # and the trophies really are part of it
        without, _ = prepare(name, b, cards, completion=pick)
        check(isinstance(without, tuple) and (without[0] != out) == ('trophies' in kinds),
              '%s D: without the trophies the save differs exactly when the History names them' % name)
    # E. one refusal stops everything
    for label, parts in (('an unknown trophy', dict(completion=pick, trophies=ids + ['nope'])),
                         ('a Completion part that does not exist', dict(completion=dict(pick, tasks={'count': 1}), trophies=ids))):
        e, wrote = prepare(name, b, cards, **parts)
        check(isinstance(e, app.Fail) and not wrote, '%s E: %s refuses the whole Prepare, nothing is written' % (name, label), e)

check(ran >= 3, 'the big Prepare ran on %d real saves' % ran)
check(any(n > 0 for n in DROPPED), 'G: on at least one save the Completion picks did an older card\'s work, so the History check is a real one', DROPPED)

print('F. the Items rule  (%.0f s)' % (time.time() - T0), flush=True)
GYM = {'gyms': {'gyms': 'all'}}


def items_with_gyms(b):
    try:
        return app._items_of(b), app._items_of(C.apply(b, GYM)[0])
    except Exception:                                # a save the pick does not fit is no case for this part
        return None, None


over = under = None
for name in ['save01'] + [n for n in sorted(SAVES) if n != 'save01']:
    b = SAVES[name].read_bytes()
    before, after = items_with_gyms(b)
    if before is None or after == before:
        continue
    if over is None and any(a <= app.ITEMS_MAX < c for a, c in zip(before, after)):
        over = (name, b, before, after)
    if under is None and all(c <= app.ITEMS_MAX for c in after):
        under = (name, b, before, after)
    if over and under:
        break
check(over is not None, 'F: a real save where the Gym memberships pick takes a character over %d Items' % app.ITEMS_MAX)
check(under is not None, 'F: a real save where the same pick stays within %d Items' % app.ITEMS_MAX)
strict = dict(app.policy_now(), items={'rule': 'new', 'max': app.ITEMS_MAX})
warn = dict(app.policy_now(), items={'rule': 'warn', 'max': None})
if over:
    name, b, before, after = over
    e, wrote = prepare(name, b, [], pol=strict, completion=GYM)
    check(isinstance(e, app.Fail) and e.code == 'completion_refused' and not wrote and str(max(after)) in str(e.detail),
          'F: %s, rule new: %s Items would become %s, refused with the numbers, nothing is written' % (name, before, after),
          (getattr(e, 'code', e), getattr(e, 'detail', '')))
    got, made = prepare(name, b, [], pol=warn, completion=GYM)
    check(isinstance(got, tuple) and len(made) == 1 and app._items_of(got[0]) == after,
          'F: %s, rule warn (trials open): the same pick goes through with the note' % name, getattr(got, 'args', got))
    # 2026-12-11, review 5: what a real Prepare does today. Its policy is policy_now(), and while trials are always open
    # (TRIALS_ALWAYS_OPEN, both builds) that gives the rule 'warn': the pick is NOT refused in either build, users'
    # included, only noted in Show details. Stated here so that nobody reads the refusal above as what users get, and so
    # that a change of the rule (the owner's to decide) cannot pass without this part saying so.
    for owner in (False, True):
        keep_build, keep_log, said = app.OWNER_BUILD, app.log, []
        app.OWNER_BUILD, app.log = owner, said.append
        try:
            rule = app.policy_now()['items']
            got, made = prepare(name, b, [], completion=GYM)
        finally:
            app.OWNER_BUILD, app.log = keep_build, keep_log
        build = 'the owner build' if owner else "the users' build"
        check((rule.get('rule'), rule.get('max')) == ('warn', None), 'F: %s, trials always open: a real Prepare has the Items rule warn' % build, rule)
        check(isinstance(got, tuple) and len(made) == 1 and app._items_of(got[0]) == after,
              'F: %s, %s, a real Prepare today: %s -> %s Items is not refused' % (name, build, before, after), getattr(got, 'args', got))
        lines_f = [str(l) for l in said if 'Items' in str(l)]
        check(len(lines_f) == 2 and lines_f[0].startswith('Items after the Completion picks: ') and str(max(after)) in lines_f[0]
              and lines_f[1] == app._items_note(' after the Completion picks') and str(app.ITEMS_MAX) in lines_f[1] and 'Test mode' not in lines_f[1],
              'F: %s, %s: Show details names the step and the numbers, and the note names no Test mode' % (name, build), lines_f)
    # a Completion pick and a new garment kind in one Prepare: two Items lines, each with its own name (never two alike)
    check(app._items_note() != app._items_note(' after the Completion picks') and app._items_note().startswith('note: above %d Items,' % app.ITEMS_MAX),
          'F: the note of the Completion step and the note of the final count are told apart', (app._items_note(), app._items_note(' x')))
    e, wrote = prepare(name, b, [], pol=dict(strict, items={'rule': 'new', 'max': max(after)}), completion=GYM)
    check(isinstance(e, tuple), 'F: %s, rule new with room for the new Items: it goes through (the rule counts, not the pick)' % name,
          getattr(e, 'args', e))
if under:
    name, b, before, after = under
    got, made = prepare(name, b, [], pol=strict, completion=GYM)
    check(isinstance(got, tuple) and len(made) == 1, 'F: %s, rule new: %s -> %s Items stays within the most, it goes through'
          % (name, before, after), getattr(got, 'args', got))

print('H. the library editor\'s save  (%.0f s)' % (time.time() - T0), flush=True)
for label, part in (('the Outfit editor', dict(oe={'lucia': {'slots': {}}})), ('pocket items', dict(pocket={'lucia': 'all'})),
                    ('Completion picks', dict(completion=GYM)), ('trophies', dict(trophies=['stick_fiddler'])),
                    ('tattoos', dict(tattoos={'add': [{'owner': 'lucia', 'item': '9744fa41'}]})),
                    ('hair', dict(barber={'jason': {'beard': 'dd236196'}})),
                    ('clothes of characters', dict(npcwear=[{'inv': 1, 'kit': 'c3eec7e4'}]))):     # 2026-12-16
    try:
        app.job_patch(app.LIBEDIT_FILE, [], **part)
        check(False, 'H: %s for the library editor\'s save' % label)
    except app.Fail as e:
        check(e.code == 'bad_request', 'H: %s for the library editor\'s save: bad_request, not dropped' % label, e.code)
src = (HERE / 'app.py').read_text('utf-8')
check('job_patch(LIBEDIT_FILE, changes, oe, pk, cp, tr, tt, bb, lp)' in src, 'H: the library route hands all six parts on (2026-12-14: hair), so job_patch can refuse them')
lib = src[src.index("if path == '/api/patch' and body.get('slot') == LIBEDIT_FILE:"):src.index('job_patch(LIBEDIT_FILE, changes')]
after = lib.split('if nw:', 1)[1].split('\n', 2) if 'if nw:' in lib else []          # the rest of that line (its comment), then the next line
check("body.get('npcWear') or None" in lib and len(after) > 1 and after[1].strip() == "raise Fail('bad_request')",
      'H: the library route refuses clothes of characters itself (2026-12-16), like Take out, the radio and Player & World: never dropped')
print('%d passed, %d failed (%.0f s)' % (len(PASS), len(FAIL), time.time() - T0))
sys.exit(1 if FAIL else 0)
