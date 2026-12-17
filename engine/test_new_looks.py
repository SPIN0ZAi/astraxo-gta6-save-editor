"""More characters and the barber's colour rows (Characters, Trial, 2026-12-16: engine/new_looks.py with new_looks_data.py,
colour_rows.py, and what characters.py does with them). Uses the 8 real saves of testdata/learn read only (or the folder given
with --saves); with --all also every save on this PC (config.json and .secrets folders are never opened). Nothing is written
back or sent.

PART 1, the data: the generated file is what tools/gen_new_looks.py makes from VIce Studio's list (where that list is on this
  PC); every drawing record has its checksum; no look has one of the child heads, a name the list leaves out, or a piece that is
  the player's own (they would come off with every look); register() a second time changes nothing; the looks the page gets.
PART 2, the colour rows on the 8 saves: read; the same values again give the same bytes; another colour and back give the bytes
  back, with a number no other row has; nothing else in the inventories differs; ok() takes every real row and no broken one.
PART 3, looks on the 8 saves: every new look (with and without its clothes) and every fifth of the looks put right, on one save each (its
  place in the list says which), the alien on all 8, with and without its own body: it is on, reads as that look, the same again
  changes nothing; "back" with the kept copy gives the WHOLE save back byte for byte (with the zero bytes at its end as the game
  writes them, as test_characters.py compares it); "back" without one gives the start look and
  the start colours. The barber's row has the look's colour (or stays); no kit is in a record twice that was not; Jason's beard
  stands after the body sliders; a character without hair has no hairstyle row and no other hair in the records or the outfit
  worn; with 'ownBody' the player's clothes go only when asked.
PART 4, a look that the game took off ('fell'): none on the 8 saves; one made as the game makes it (the start look back, the cache
  as it was) says which look, a copy kept before stays the way back (own_looks.with_copies), and the look goes on again. With
  --all: what every save on this PC says (the owner's saves where the game took a look off), and no save with the own look says one.

Run: python -B engine/test_new_looks.py           (some minutes)
     python -B engine/test_new_looks.py --all     (also every save on this PC)"""
import collections
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import characters as C  # noqa: E402
import colour_rows as CR  # noqa: E402
import money  # noqa: E402
import new_looks as N  # noqa: E402
import new_looks_data as D  # noqa: E402
import own_looks  # noqa: E402
import play_as as PA  # noqa: E402
from sgx import guns, items, jsonedit as je  # noqa: E402
from sgx161 import barber as BB, charlooks as CL  # noqa: E402

PASS, FAIL = [], []
T0 = time.time()
CHILD = {'2aeb9589', '802d1754', '383870c5', 'c645e647', 'd3167a24', '144e6ee3'}      # the heads of children: never a look
VICE = Path.home() / 'Desktop' / 'Astra XO' / 'playable-npc-research' / 'vice-studio-2026-12-16'


def check(ok, name, detail=''):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print('FAIL', name, str(detail)[:400], flush=True)


def learn():
    """The 8 real saves: --saves <folder>, testdata/learn here, else the main tree's (a worktree has no testdata)."""
    at = [Path(sys.argv[sys.argv.index('--saves') + 1])] if '--saves' in sys.argv else []
    for d in at + [HERE / 'testdata' / 'learn', Path.home() / 'Desktop' / 'gta6-save-editor-main' / 'engine' / 'testdata' / 'learn']:
        got = sorted(d.glob('save0[1-8].dat')) if d.is_dir() else []
        if len(got) == 8:
            return got
    return []


def kits_of(b, inv):
    """{record: [(kit, state)]} of a character, by this test's own reading of the save."""
    ents, secs, *_ = money._load(b)
    t = secs[money._sec(ents, PA.SEC)]
    ent = next(e for e in json.loads(t)[PA.CODE]['$0x%08x' % PA.SEC][PA.K_ENTS] if int(e['$key'], 16) == PA.PEDS[inv])
    return {int(r['$key'], 16): [(k[PA.K_KIT]['$data'][2:], k[PA.K_STATE]['$data'][2:]) for k in r[PA.K_KITS]] for r in ent[PA.K_RECS]}, ent


def rows(b, who):
    return {k: v['item'] for k, v in CR.rows(C._text_of(b, C.INV), who).items()}


def faces(inv, recs):
    return [k for k in recs if k not in CL.OUTFIT_SLOTS and k != PA.MAIN and any(CL.is_head(C.WHO[inv], x) for x, _ in recs[k])]


# ---- PART 1 ----

def part1():
    if (VICE / 'assets' / 'native-story-npcs.json').is_file():
        out = Path(tempfile.mkdtemp()) / 'new_looks_data.py'
        try:
            r = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', str(HERE.parent / 'tools' / 'gen_new_looks.py'), '--vice', str(VICE), '--out', str(out)],
                               capture_output=True, text=True, timeout=600)
            check(r.returncode == 0 and out.read_bytes() == (HERE / 'new_looks_data.py').read_bytes(),
                  'new_looks_data.py is exactly what tools/gen_new_looks.py makes from VIce Studio’s list', r.stderr[-300:])
        finally:
            shutil.rmtree(out.parent, ignore_errors=True)
        check(hashlib.sha256((VICE / 'assets' / 'native-story-npcs.json').read_bytes()).hexdigest() == D.SOURCE_SHA, 'The list on this PC is the one the file names')
    else:
        print('(VIce Studio’s list is not on this PC: the generated file is not made again here)')
    recs = N.records()
    check(len(recs) == len(D.DRAW_SHA) == 206 and all(r.startswith(b'{') for r in recs.values()), 'The 206 drawing records are whole, each with its checksum')
    check(len(D.NEW) == 26 and len({x[1] for x in D.NEW}) == 26, '26 new looks, each id once')
    looks = {(x['inv'], x['id']): x for x in C.looks()}
    every = {k for (w, i), p in CL.PRESETS.items() if (C.WHO.index(w), i) in C._OURS for g in (*CL.GROUPS, 'outfit', 'worn') for k, _ in p.get(g) or ()}
    check(not every & CHILD, 'No look the page offers has the head of a child', sorted(every & CHILD))
    check(not any(C._NOT.search(x[2]) or C._NOT.search(x[3] or '') for x in D.NEW), 'No new look has a name the list leaves out')
    # the player's own pieces that his table does not name (gen_new_looks.UNNAMED): a look that had one would take it off for good
    sys.path.insert(0, str(HERE.parent / 'tools'))
    try:
        import gen_new_looks as G
    finally:
        sys.path.remove(str(HERE.parent / 'tools'))
    for inv, who in enumerate(C.WHO):
        bad = sorted({(i, k) for (w, i), p in CL.PRESETS.items() if w == who and i != 'own' and (inv, i) in C._OURS
                      for g in CL.GROUPS for k, _ in p[g] if k in G.UNNAMED[who]})
        check(not bad, '%s: no look takes the player’s own pieces off that no table names' % who, bad[:6])
    snap = json.dumps([{'%s/%s' % k: v for k, v in CL.PRESETS.items()}, CL.ROLES, sorted(CL.WORN_KITS), {k: v for k, v in CL._PRESET_KITS.items()}], sort_keys=True, default=str)
    N.register()
    check(json.dumps([{'%s/%s' % k: v for k, v in CL.PRESETS.items()}, CL.ROLES, sorted(CL.WORN_KITS), {k: v for k, v in CL._PRESET_KITS.items()}], sort_keys=True, default=str) == snap,
          'register() a second time changes nothing')
    mon = sorted(i for (inv, i), x in looks.items() if x['kind'] == 'monster')
    check(len(mon) == 16 and {'alien', 'demon_boss', 'demon_slow', 'demon_exploder', 'demon_fast', 'farm_monster', 'ghost', 'ghost_2', 'ghost_3', 'mister_mangrove', 'merman',
                              'kyle_monster', 'beelzebub', 'the_destroyer', 'firewitch', 'swamp_witch'} == set(mon), 'The page gets 16 monsters', mon)
    own_body = sorted(i for (inv, i), x in looks.items() if x.get('ownBody'))
    check(own_body == ['alien', 'demon_boss', 'demon_exploder', 'demon_slow'] and all(looks[(1, i)]['clothes'] and looks[(1, i)]['try'] for i in own_body),
          'A body of its own: the alien and three demons, each with a switch for it, as clothes nobody has tried', own_body)
    check(all(looks[(1, i)]['body'] is False for i in ('ghost', 'ghost_2', 'ghost_3', 'kent_paul')) and 'extraterrestrial' in (looks[(1, 'alien')].get('aka') or '').lower(),
          'The ghosts and Kent Paul are a face and hair; the alien can be found by other words too')
    check([x[1] for x in C._TABLE[33:59]] == [x[1] for x in D.NEW] and len(C._TABLE) == len({x[:2] for x in C._TABLE}) and all(C._TABLE[k][1] == C._TABLE[k][2] for k in range(33, 59)),
          'Every look once in the table; the new ones after the first 33, by their own ids')


# ---- PART 2 ----

def part2(saves):
    for f in saves:
        b = f.read_bytes()
        t = C._text_of(b, C.INV)
        for who in C.WHO:
            r = CR.rows(t, who)
            check(set(r) <= set(CR.KINDS[who]) and (not r or CR.ok(r, who)), '%s %s: the rows read, and ok() takes them' % (f.name, who), r)
            check(CR.put(t, who, r) == t, '%s %s: the same values again: the same bytes' % (f.name, who))
            for kind, v in r.items():
                pool = [o['id'] for o in (BB.OFFER[who][kind] if kind in BB.OFFER[who] else BB.OFFER['jason'][kind]) if o['id'] != v['item']]
                other = pool[len(f.name) % len(pool)]
                t2 = CR.put(t, who, {kind: {'item': other, 'guid': None}})
                r2 = CR.rows(t2, who)
                guids = [g for x in guns._inventories(t2)[1] for g in items._column(x[guns.LISTS[0]][items.G])]
                check(r2[kind]['item'] == other and r2[kind]['guid'] != v['guid'] and guids.count(int(r2[kind]['guid'])) == 1
                      and {k: x for k, x in r2.items() if k != kind} == {k: x for k, x in r.items() if k != kind},
                      '%s %s %s: another colour, with a number of its own' % (f.name, who, kind), (r, r2))
                check(CR.put(t2, who, {kind: v}) == t, '%s %s %s: and back, byte for byte' % (f.name, who, kind))
    good = {'colour': {'item': BB.OFFER['lucia']['colour'][0]['id'], 'guid': '12'}}
    check(CR.ok(good, 'lucia') and CR.ok(dict(good, beardColour={'item': '0f893530', 'guid': '-3'}), 'jason'), 'ok(): whole rows')
    for bad, why in (({}, 'none'), ({'style': good['colour']}, 'a kind it does not keep'), ({'colour': {'item': '12345678', 'guid': '1'}}, 'not a barber colour'),
                     ({'colour': {'item': 'ZZ', 'guid': '1'}}, 'not an id'), ({'colour': {'item': good['colour']['item'], 'guid': '1x'}}, 'not a number'),
                     ({'colour': {'item': good['colour']['item'], 'guid': str(1 << 63)}}, 'too big'), ({'colour': dict(good['colour'], more=1)}, 'more than it has'),
                     ({'beardColour': {'item': '0f893530', 'guid': '1'}}, 'a beard on Lucia')):
        check(not CR.ok(bad, 'lucia'), 'ok() refuses a kept row: %s' % why)


# ---- PART 3 ----

def one(path, inv, look, clothes, full):
    """One look on one save, and back: [] or what failed."""
    b = Path(path).read_bytes()
    who, p, bad = C.WHO[inv], C._preset(inv, look), []
    own = C.own(b, inv)
    if not own:
        return ['%s: no own look on %s' % (look, Path(path).name)]
    out, log = C.apply(b, [{'inv': inv, 'look': look, 'clothes': clothes, 'own': own}])
    r = C.read(out)
    if (r[inv]['now'], r[inv]['again'], r[inv]['fell']) != (look, False, None):
        bad.append(('reads', r[inv]['now'], r[inv]['again'], r[inv]['fell']))
    if r[1 - inv] != C.read(b)[1 - inv]:
        bad.append('the other one changed')
    if C.apply(out, [{'inv': inv, 'look': look, 'clothes': clothes, 'own': own}]) != (out, []):
        bad.append('the same again changes something')
    want, had, got = C._rows_of(inv, look, log[0]['clothes']), rows(b, who), rows(out, who)
    if any(got.get(k) != want.get(k, v) for k, v in had.items()):
        bad.append(('rows', had, got, want))
    recs, ent = kits_of(out, inv)
    recs0 = kits_of(b, inv)[0]
    for k in recs:
        n0 = collections.Counter(x for x, _ in recs0.get(k, []))
        twice = [x for x, n in collections.Counter(x for x, _ in recs[k]).items() if n > max(1, n0[x])]
        if twice:
            bad.append(('twice', '%08x' % k, twice[:4]))
    for k in faces(inv, recs):
        ks = [x for x, _ in recs[k]]
        sl = [n for n, x in enumerate(ks) if CL.SHAPE_LAYER.get(x) in CL.SLIDER_LAYERS]
        bd = [n for n, x in enumerate(ks) if who == 'jason' and (x in N.BEARDS or CL._bkind(who, x) in ('beard', 'beardColour', 'shade'))]
        if sl and bd and not p.get('cw') and min(bd) < max(sl):
            bad.append(('beard before a slider', '%08x' % k))
        if 'colour' in want and not p.get('cw') and k == PA.BASE and (want['colour'] not in ks or sum(CL._bkind(who, x) == 'colour' for x in ks) != 1):
            bad.append(('the colour kit', want['colour']))
    if p.get('hidden'):
        hair = {(x, s) for k in (*faces(inv, recs), PA.MAIN) for x, s in recs[k] if CL.is_style_kit(who, x)}
        if hair != {N.HIDDEN[who]} or C._row(out, who) is not None:
            bad.append(('hair', sorted(hair), C._row(out, who)))
    if p.get('ownBody'):
        bare = all(CL.group_of(who, x) for x, _ in recs[PA.MAIN])
        if bare != clothes or log[0]['clothes'] != clothes:
            bad.append(('own body', bare, clothes))
    back, _ = C.apply(out, [{'inv': inv, 'look': 'own', 'own': own}])
    ents, secs, gaps, head, tail = money._load(b)
    whole = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)    # the zero bytes at the end as the game writes them (save08 has others)
    if back != whole:
        bad.append('back with the copy is not the same save')
    if full:
        st, _ = C.apply(out, [{'inv': inv, 'look': 'own'}])
        rs = C.read(st)[inv]
        if (rs['now'], rs['fell']) != ('own', None):
            bad.append(('back without a copy', rs['now'], rs['fell']))
        g = rows(st, who)
        if any(g[k] != (CR.START[who][k] if k in want else had[k]) for k in g):
            bad.append(('start rows', g, want, had))
    return bad


def part3(saves):
    jobs = []
    new = [(inv, i) for inv, i, *_ in C._TABLE if C._preset(inv, i).get('new')]
    fixed = sorted(k for k in D.FIXED)
    fixed = [(C.WHO.index(k.split('/')[0]), C._OURS[C.WHO.index(k.split('/')[0]), k.split('/')[1]]) for k in fixed[::max(1, len(fixed) // 48)]
             if (C.WHO.index(k.split('/')[0]), k.split('/')[1]) in C._OURS]
    for n, (inv, i) in enumerate(new + fixed):
        p = C._preset(inv, i)
        for cl in ((True, False) if C._worn_too(inv, i) or p.get('ownBody') else (False,)):
            jobs.append((str(saves[n % len(saves)]), inv, i, cl, n % 2 == 0))
    jobs += [(str(f), 1, 'alien', cl, True) for f in saves for cl in (False, True)]
    with ProcessPoolExecutor(max_workers=max(2, min(4, (os.cpu_count() or 4) // 4))) as ex:
        for job, bad in zip(jobs, ex.map(one, *zip(*jobs))):
            check(not bad, '%s on %s %s (%s)' % (job[2], C.NAME[job[1]], 'with its clothes' if job[3] else 'without', Path(job[0]).name), bad)
    print('PART 3: %d looks on the saves' % len(jobs), flush=True)


# ---- PART 4 ----

def fallen(b, inv, look):
    """The save as the game leaves it when it takes a look off: the look on, then the start look back, with the cache as it was."""
    on, _ = C.apply(b, [{'inv': inv, 'look': look, 'clothes': False}])
    st, _ = C.apply(on, [{'inv': inv, 'look': 'own'}])
    t, s = C._section(st), C._state(C._section(st), inv)
    cache = je.get(C._section(on), PA._PATH + [C._state(C._section(on), inv)['li'], PA.K_HEAD])
    return C._file(st, C._write(t, s['li'], [([PA.K_HEAD], cache)]))


def part4(saves):
    for f in saves:
        b = f.read_bytes()
        check(all(r['fell'] is None for r in C.read(b)) and money.npc_look_items(b)[0]['fell'] is None, '%s: no look was taken off' % f.name)
    b = saves[0].read_bytes()
    for inv, look in ((1, 'alien'), (1, 'kent_paul'), (0, 'raina')):
        who = C.WHO[inv]
        fake = fallen(b, inv, look)
        r = C.read(fake)[inv]
        check(r['fell'] == look and r['now'] in ('own', 'mixed') and C.fell(fake, inv) == look and money.npc_look_items(fake)[inv]['fell'] == look,
              '%s taken off as the game does it: the save says which look' % look, r)
        own = C.own(b, inv)
        tmp = Path(tempfile.mkdtemp())
        try:
            own_looks.keep(tmp, 'acc', 'slot1', [(inv, own)])
            change = {'src': 'characters', 'inv': inv, 'look': look, 'clothes': False}
            got, new = own_looks.with_copies(tmp, 'acc', 'slot1', fake, [change])
            check(got[0]['own'] == own and got[0]['here'] is True and not any(x[0] == inv and x[1].get('records') for x in new),
                  '%s: the copy kept before it stays the way back; the start face is not kept as the own look' % look, new)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        again, log = C.apply(fake, [{'inv': inv, 'look': look, 'clothes': False, 'own': own}])
        ra = C.read(again)[inv]
        check(log and (ra['now'], ra['fell'], ra['again']) == (look, None, False), '%s: put on again, it reads as that look' % look, ra)
        back, _ = C.apply(again, [{'inv': inv, 'look': 'own', 'own': own}])
        rb = C.read(back)[inv]
        check((rb['now'], rb['fell'], rb['own']) == ('own', None, C.mark(own)) and rows(back, who) == rows(b, who),
              '%s: back with the copy of before: that very own look and its colours' % look, (rb['now'], rb['fell']))


def every_save():
    """--all: what read() says of every distinct save on this PC: which look the game took off."""
    seen, got, own_fell = set(), collections.Counter(), []
    for root in (Path.home() / 'GTA6SaveEditor', Path.home() / 'Documents', HERE / 'testdata'):
        for dp, _, fn in os.walk(root):
            if '.secrets' in dp:
                continue
            for f in fn:
                p = Path(dp) / f
                try:
                    if f.lower() == 'config.json' or p.stat().st_size < 100000 or p.open('rb').read(4) != b'JSAV':
                        continue
                    b = p.read_bytes()
                    money._load(b)
                except (OSError, money.SaveError):
                    continue
                h = hashlib.sha1(b).hexdigest()
                if h in seen:
                    continue
                seen.add(h)
                for r in C.read(b):
                    got[(r['who'], r['now'] if r['now'] in ('own', 'mixed', None) else 'a look', r['fell'] or '-')] += 1
                    if r['now'] == 'own' and r['fell']:
                        own_fell.append(h[:6])
    for k, n in sorted(got.items(), key=str):
        print('   %5d  %s' % (n, k))
    check(not own_fell, '--all: no save with the own look says a look was taken off', own_fell[:6])
    check(sum(n for k, n in got.items() if k[2] != '-') >= 7, '--all: the owner’s saves where the game took a look off are found', got)


if __name__ == '__main__':
    saves = learn()
    part1()
    if saves:
        part2(saves)
        part4(saves)
        part3(saves)
    else:
        print('(the 8 saves of testdata/learn are not on this PC: parts 2 to 4 are not run)')
    if '--all' in sys.argv:
        every_save()
    print('%d passed, %d failed (%d s)' % (len(PASS), len(FAIL), time.time() - T0))
    sys.exit(1 if FAIL else 0)
