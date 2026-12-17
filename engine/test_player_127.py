"""1.2.7 Player & World (Trial): engine/player_world.py and its hooks in app.py.

A  no save needed: the places offered, the hooks (/api/player, both /api/patch routes, the library editor refuses it),
   the words of every refusal.
B  the fault: Save Garage 1.57.0's growth.py left a bar whose copies disagree out of read() without a word (Lucia's or
   Jason's health, stamina or Focus at 999 in the stats on this PC's saves); 1.63.1 shows it and Line them up fixes it.
   Fails on the old growth.py.
C  every part on real saves of this PC (copies in memory, nothing written to disk): what it writes, read back with Save
   Garage's own readers; a second run changes nothing; only the sections a part may touch change (player_world._step).
D  the missables against what the game itself writes: a save where the game gave the Rusty Anchor prize and the
   Delights Cap holds exactly what the edit writes (award count 1, the pieces at 15 in the same list, in order).
E  refusals: never a write, always a named part.

    python -I -B -X utf8 engine/test_player_127.py
"""
import glob, hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(errors='replace')
import player_world as pw  # noqa: E402

ok = bad = 0


def check(c, what, detail=''):
    global ok, bad
    if c:
        ok += 1
        print('PASS', what)
    else:
        bad += 1
        print('FAIL', what, detail)


def refused(fn):
    try:
        fn()
    except pw.PlayerError as e:
        return e
    return None


fl, growth, levels, newsapp, phonecontacts, shopintros, teleport, teleportdata, world = pw._sg()
from sgx import guns, challenges  # noqa: E402

# ---------------------------------------------------------------- A
sp = pw.spots()
check(len(sp) == 25 and all(s['z'] <= teleport.HIGH for s in sp), 'A: 25 save spots offered, none above 30 m', len(sp))
check({s['id'] for s in sp} == {x[0] for x in teleportdata.SPOTS if x[4] == 'save' and x[7] <= teleport.HIGH}
      and not any(s['id'].startswith('g') for s in sp), 'A: only where the game itself loaded a player in (no crime-record places)')
src = open(os.path.join(HERE, 'app.py'), encoding='utf-8').read()
check("path == '/api/player'" in src  # join-127: 'player' rides with takeout/radio (**more); the library route refuses it before job_patch
      and src.count("for k in ('takeout', 'radio', 'player') if body.get(k)}") == 1
      and 'job_patch(slot, changes, oe, pk, cp, tr, tt, bb, lp, **more))' in src
      and src.count("if body.get('takeout') or body.get('radio') or body.get('player'):") == 1
      and "or takeout or radio or player:   # these parts" in src and "data, pw_n = _player_apply(data, player)" in src
      and "{'kind': 'player', 'from': 0, 'to': pw_n}" in src, 'A: /api/player is there, both /api/patch routes hand it on, the library editor refuses it')
import app  # noqa: E402
e = None
try:
    app.job_patch(app.LIBEDIT_FILE, [], player={'news': True})
except app.Fail as x:
    e = x
check(e is not None and e.code == 'bad_request', 'A: Player & World for the library editor: bad_request, never dropped', e and e.code)
check(app._player_apply(b'x', None) == (b'x', 0) and app._player_apply(b'x', {}) == (b'x', 0), 'A: nothing asked: the save as it was, 0')
try:
    app._player_apply(b'x', {'mandy': 1})
    e = None
except app.Fail as x:
    e = x
check(e is not None and e.code == 'player_refused' and 'not understood' in e.detail, 'A: a part it does not know: player_refused, with words', e and e.detail)
codes = {'bad_request', 'not_offered', 'verify_failed', 'unlock_layout', 'shops_layout', 'awards_layout'}
check(codes <= set(app.PLAYER_SAY) and set(pw.PARTS) == set(app.PLAYER_PART), 'A: every refusal of this module and every part has words')

# ---------------------------------------------------------------- the saves of this PC (read only, copies in memory)
paths = sorted(glob.glob(os.path.expanduser('~/GTA6SaveEditor/consoles/*/sessions/*/dec/sdimg_SAVEDATASARC*/SARC*')))
if not paths:
    print('SKIP B-E: no downloaded saves on this PC')
    print('\n%d passed, %d failed' % (ok, bad))
    sys.exit(1 if bad else 0)
seen = {}
for p in paths:
    with open(p, 'rb') as f:
        b = f.read()
    if b[:4] == b'JSAV':
        seen.setdefault(hashlib.sha256(b).hexdigest(), p)
saves = sorted(seen.values())
print('%d distinct saves of %d files' % (len(saves), len(paths)))
load = lambda p: open(p, 'rb').read()


def find(pred, limit=1, pool=None):
    out = []
    for p in pool or saves:
        try:
            if pred(load(p)):
                out.append(p)
                if len(out) >= limit:
                    break
        except Exception:
            continue
    return out


def changed(a, c):
    h0, s0 = pw._sections(a)
    h1, s1 = pw._sections(c)
    return {h for h, x, y in zip(h0, s0, s1) if x != y} if h0 == h1 else None


# ---------------------------------------------------------------- B: the bars whose copies disagree
def oos(b):
    return any(c.get('outOfStep') for ch in growth.read(b)['characters'] for c in ch['capacities'].values())


bars = find(oos, 2)
check(bool(bars), 'B: a save of this PC has a bar whose four copies disagree (the stats at 999)')
for p in bars:
    b = load(p)
    r = growth.read(b)
    lu = {ch['key']: [q for q, c in ch['capacities'].items() if c.get('outOfStep')] for ch in r['characters']}
    lu = {k: v for k, v in lu.items() if v}
    check(all(len(ch['capacities']) == 4 for ch in r['characters']), 'B: all four bars of both characters are read (1.57.0 left them out)', p)
    out, log = pw.apply(b, {'lineUp': lu})
    r2 = growth.read(out)
    check(all(c['consistent'] and c['value'] == min(100, max(r['characters'][[x['key'] for x in r['characters']].index(ch['key'])]['capacities'][q]['copies']))
              for ch in r2['characters'] for q, c in ch['capacities'].items() if q in lu.get(ch['key'], ())),
          'B: Line them up: the four copies agree, at the highest one up to 100', p)
    check(changed(b, out) <= {growth.SEC, fl.STATS}, 'B: only the bars and the stats change', p)
    check(pw.apply(out, {'lineUp': lu})[0] == out, 'B: a bar already in line: nothing more to do (twice = once)', p)
    e = refused(lambda: pw.apply(b, {'lineUp': {r['characters'][0]['key']: ['speed']}}))
    check(e is not None and str(e) == 'not_offered' and e.part == 'lineUp', 'B: a bar that is not one is refused', e)

# ---------------------------------------------------------------- C: every part on real saves
sample = saves[::max(1, len(saves) // 10)][:10]
for p in sample:
    b = load(p)
    r = pw.read(b)
    check(set(r) == {'levels', 'growth', 'clock', 'teleport', 'contacts', 'news', 'intros', 'missables', 'weapons'}
          and all('problem' in v for v in r.values()), 'C: read() has every part, each with its problem field', p)
    # levels: what is written is what a game-written save holds (body value = 4 x strength + weight, the weight 0 at the top)
    lv = r['levels']
    if not lv.get('problem') and all(c.get('body') for c in lv['characters']):
        ch = {'lucia': {'muscle': 2, 'cardio': 1, 'focus': 2, 'weight': 1}, 'jason': {'muscle': 3, 'weight': 2}}
        out, log = pw.apply(b, {'levels': ch})
        r2 = levels.read(out)
        good = True
        for c in r2['characters']:
            want = ch[c['key']]
            body = c['body']
            top = levels.CHAR_MAX[c['key']]['muscle']
            w = 0 if want['muscle'] == top else want['weight']
            good &= c['levels']['muscle']['value'] == c['levels']['muscle']['stat'] == want['muscle']
            good &= all(c['levels'][a]['value'] == c['levels'][a]['stat'] == want[a] for a in ('cardio', 'focus') if a in want)
            good &= c['weight']['value'] == w and body['value'] == 4 * want['muscle'] + w and not body['problems']
        check(good, 'C: levels: both copies, body value 4 x strength + weight, Jason at his top with weight 0, no body problem', p)
        check(changed(b, out) <= {levels.SEC, fl.STATS, growth.SEC}, 'C: levels: only the physique, stats and attribute sections', p)
        check(pw.apply(out, {'levels': ch})[0] == out, 'C: levels: twice = once', p)
    # time of day: the three copies, the date as it was
    if not r['clock'].get('problem'):
        out, _ = pw.apply(b, {'time': {'hour': 14, 'minute': 30}})
        c0, c1 = pw._clock(b), pw._clock(out)
        node = lambda x, h: json.loads(pw._sections(x)[1][pw._sections(x)[0].index(h)])[world.CODE]['$0x%08x' % h]
        per = node(out, world.PERSIST)
        import calendar
        spawn = json.loads(pw._sections(out)[1][pw._sections(out)[0].index(world.SPAWN)])
        last = spawn[world.SCRIPT]['$0x%08x' % world.SPAWN]['$0x45a134ec'][world.SPAWN_DATA][world.LAST_TIME]
        check(c1['hour'] == 14 and c1['minute'] == 30 and (c0['day'], c0['month'], c0['year']) == (c1['day'], c1['month'], c1['year'])
              and per[world.K['hour']] == 14 and per[world.K['minute']] == 30
              and last == calendar.timegm((c1['year'], c1['month'], c1['day'], 14, 30, 0)),
              'C: time of day: clock, its copy and the spawn time agree at 14:30, the date stays', p)
        check(changed(b, out) <= {world.SIMPLE, world.PERSIST, world.SPAWN}, 'C: time: only its three sections', p)
    # teleport: both positions at the spot, the character as before
    if not r['teleport'].get('problem'):
        s = sp[3]
        out, _ = pw.apply(b, {'teleport': s['id']})
        st0, st1 = teleport._state(fl.Save(b)), teleport._state(fl.Save(out))
        x = teleport.SPOTS[s['id']]
        check(st1['ped'] == st1['spawn'] and abs(st1['ped'][0] - x[5]) < 1e-3 and abs(st1['ped'][2] - x[7]) < 1e-3
              and st1['character'] == st0['character'], 'C: teleport: both copies at the spot, the same character', p)
        check(changed(b, out) <= {teleport.PED, teleport.SPAWN}, 'C: teleport: only the two position sections', p)
    # news, intros (1.2.7: no radio part on this page; another part of the update has the radio)
    if r['news'].get('unread'):
        out, _ = pw.apply(b, {'news': True})
        check(newsapp.read(out)['unread'] == 0 and changed(b, out) == {newsapp.SEC}, 'C: news: every article read, only its section', p)
    if r['intros'].get('missing'):
        out, _ = pw.apply(b, {'intros': True})
        check(shopintros.read(out)['missing'] == 0 and changed(b, out) == {shopintros.SEC}, 'C: intros: every mod shop intro seen, only its section', p)

# contacts the story took off: put back
cs = find(lambda x: bool(phonecontacts.read(x).get('restore')), 2)
for p in cs:
    b = load(p)
    ids = [x['id'] for x in phonecontacts.read(b)['restore']]
    out, _ = pw.apply(b, {'contacts': ids})
    check(not phonecontacts.read(out)['restore'] and changed(b, out) <= {phonecontacts.SEC, phonecontacts.SEC_E},
          'C: contacts: put back on the phones (%d), only the phone sections' % len(ids), p)
check(bool(cs), 'C: a save of this PC has a contact the story took off')

# Repair body: every save of the sample where it is offered
rep = find(lambda x: bool(levels.read(x).get('repair')), 4)
check(bool(rep), 'C: a save of this PC needs Repair body')
for p in rep:
    b = load(p)
    out, log = pw.apply(b, {'repair': True})
    r2 = levels.read(out)
    check(r2['repair'] is None and all(not (c['body'] or {}).get('problems') for c in r2['characters']) and log,
          'C: Repair body: nothing left to repair, every body as a game-written save holds it', p)
    check(pw.apply(out, {'repair': True})[0] == out, 'C: Repair body: twice = once', p)

# weapons: a standout weapon the save offers, and the Molotov for Lucia
wp = sample[2]
b = load(wp)
wr = pw.read(b)['weapons']
if not wr.get('problem') and wr['standout']:
    w = next((x for x in wr['standout'] if x['way'] == 'both'), wr['standout'][0])
    extra = {'lucia': [x['id'] for x in wr['extra']['lucia'] if x['id'] == 'weaponspec_thrown_molotov_default']}
    out, log = pw.apply(b, {'weapons': dict({'standout': {w['id']: w['way']}}, **({'extra': extra} if extra['lucia'] else {}))})
    w2 = pw.read(out)['weapons']
    check(not any(x['id'] == w['id'] for x in w2['standout']) and w2['standoutOwned'] > wr['standoutOwned'],
          'C: weapons: the standout weapon is there for everyone the way names', wp)
    check(not extra['lucia'] or not any(x['id'] == 'weaponspec_thrown_molotov_default' for x in w2['extra']['lucia']),
          'C: weapons: the Molotov is there for Lucia', wp)
    guns.check_kept(guns.held_weapons(b), guns.held_weapons(out), strict=False)
    check(True, 'C: weapons: nothing a character held is lost (guns.check_kept)')
    check(pw.apply(out, {'weapons': {'standout': {w['id']: w['way']}}})[0] == out, 'C: weapons: twice = once', wp)

# ---------------------------------------------------------------- D: the missables, as the game writes them
def awards_of(b):
    _, invs = guns._inventories(fl.Save(b).text(guns.SEC))
    return {who: guns._award_ids(invs[n], missing_ok=True) for who, _, n in guns.CHARACTERS}


def unl(b):
    return pw._unlock_lists(fl.Save(b))[0]


game = find(lambda x: pw._missables_read(x)['rustyAnchor']['given'] and pw._missables_read(x)['delightsCap']['given'], 3)
check(bool(game), 'D: a game-written save of this PC holds both awards')
plain = find(lambda x: not pw._missables_read(x)['rustyAnchor']['award'] and not pw._missables_read(x)['delightsCap']['award'], 3)
check(bool(plain), 'D: a save without either award')
for p in plain:
    b = load(p)
    out, log = pw.apply(b, {'missables': ['rustyAnchor', 'delightsCap', 'keyLento']})
    a0, a1 = awards_of(b), awards_of(out)
    check(a1['jason'][0] == a0['jason'][0] + [0x0C8C65DA] and a1['jason'][1] == a0['jason'][1] + [1]
          and a1['lucia'][0] == a0['lucia'][0] + [0x0067D469] and a1['lucia'][1] == a0['lucia'][1] + [1],
          'D: each award appended once, count 1, as the game holds it', p)
    u0, u1 = unl(b), unl(out)
    for g in game:
        ug = unl(load(g))
        check(all(u1[i][0] == ug[i][0] and u1[i][2] == ug[i][2] == 15 for i in (0xC459682E, 0x5D1A200E, 0xFF5E50AA, 0x771890C7)),
              'D: the four pieces in the same list and at the same state (15) as in the game-written save', g)
    for i in (0xC459682E, 0x5D1A200E):
        n, pos, _ = u1[i]
        lst = sorted((v[1], k) for k, v in u1.items() if v[0] == n)
        prev, nxt = lst[pos - 1][1], lst[pos + 1][1] if pos + 1 < len(lst) else None
        check(i not in u0 and (prev & 0xffff) <= (i & 0xffff) and (nxt is None or (i & 0xffff) < (nxt & 0xffff)),
              'D: %08x inserted at its place by the low 16 bits' % i, p)
    check(set(u1) == set(u0) | {0xC459682E, 0x5D1A200E}
          and all(u1[k][2] == u0[k][2] for k in u0 if k not in (0xFF5E50AA, 0x771890C7)), 'D: no other unlock state moves', p)
    t0, t1 = fl.Save(b).text(pw.SHOPS), fl.Save(out).text(pw.SHOPS)
    r0, r1 = [x[0] for x in pw._disabled(t0)[1]], [x[0] for x in pw._disabled(t1)[1]]
    row = b'{"$0xe30a73b2":{"$data":"0x903454c4"}},'
    check(r1 == [x for x in r0 if x != pw.KEY_LENTO] and pw.PORT_GELLHORN in r1 and t1 == t0.replace(row, b'', 1),
          'D: Key Lento yard sale: only its row leaves the list (Port Gellhorn stays)', p)
    check(changed(b, out) <= {guns.SEC, pw.SHOPS} | set(pw.UNLOCK), 'D: only the inventory, the shops and the unlock lists', p)
    m = pw._missables_read(out)
    check(m['rustyAnchor']['given'] and m['delightsCap']['given'] and m['keyLento']['given'], 'D: read back: all three given', p)
    check(pw.apply(out, {'missables': ['rustyAnchor', 'delightsCap', 'keyLento']})[0] == out, 'D: twice = once', p)
for g in game:
    b = load(g)
    check(pw.apply(b, {'missables': ['rustyAnchor', 'delightsCap']})[0] == b, 'D: a save where the game gave both: nothing changes', g)
check(all(0 <= (k & 0xffff) <= pw.LIST0_TOP if v[0] == 0 else (k & 0xffff) >= pw.LIST1_LOW for p in saves[::25] for k, v in unl(load(p)).items()),
      'D: in the saves of this PC list 0 holds the low 16 bits up to 88cf and list 1 from 88fb')

# ---------------------------------------------------------------- E: refusals
b = load(sample[0])
for what, ch, code, part in (
        ('Jason strength 4', {'levels': {'jason': {'muscle': 4}}}, 'out_of_range', 'levels'),
        ('a level that is not one', {'levels': {'lucia': {'speed': 1}}}, 'bad_request', 'levels'),
        ('time 24:00', {'time': {'hour': 24, 'minute': 0}}, 'bad_request', 'time'),
        ('a crime-record place', {'teleport': next(x[0] for x in teleportdata.SPOTS if x[4] == 'ground')}, 'not_offered', 'teleport'),
        ('a save spot high up', {'teleport': next(x[0] for x in teleportdata.SPOTS if x[4] == 'save' and x[7] > teleport.HIGH)}, 'not_offered', 'teleport'),
        ('the radio (not a part of this page)', {'radio': {'music': True}}, 'bad_request', None),
        ('a contact to add (left out)', {'contacts': ['86199a43']}, 'not_offered', 'contacts'),
        ('Port Gellhorn yard sale', {'missables': ['portGellhorn']}, 'bad_request', 'missables'),
        ('a weapon way not offered', {'weapons': {'standout': {'00000000': 'both'}}}, 'not_offered', 'weapons'),
        ('a gun that is not one of the extras', {'weapons': {'extra': {'lucia': ['weaponspec_pistol_civilian_default']}}}, 'not_offered', 'weapons'),
        ('Repair body with levels', {'repair': True, 'levels': {'lucia': {'cardio': 1}}}, 'bad_request', 'repair'),
        ('a part it does not know', {'speed': True}, 'bad_request', None)):
    e = refused(lambda: pw.apply(b, ch))
    check(e is not None and str(e) == code and e.part == part, 'E: %s: refused (%s)' % (what, code), e and (str(e), e.part))

# ---------------------------------------------------------------- F: the page, in node, with what read() gives
import shutil, subprocess  # noqa: E402
node = shutil.which('node')
check(bool(node), 'F: node is there to drive the page')
for p in ([sample[0]] + bars[:1] + rep[:1]) if node else []:
    r = subprocess.run([node, os.path.join(HERE, 'test_player_127_page.cjs')], input=json.dumps(pw.read(load(p))).encode('utf-8'),
                       capture_output=True, timeout=300)
    tail = r.stdout.decode('utf-8', 'replace').strip().splitlines()[-1:] or ['']
    check(r.returncode == 0, 'F: the page in ten languages, its picks and its Review (%s)' % tail[0], p + ' ' + r.stdout.decode('utf-8', 'replace')[-800:])

print('\n%d passed, %d failed' % (ok, bad))
sys.exit(1 if bad else 0)
