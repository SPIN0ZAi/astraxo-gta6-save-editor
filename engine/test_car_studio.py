r"""Car Studio (owner's ask 2026-12-02): a phone-list car with its own rim, paint job and plate. A plain script, PASS/FAIL
counts, exit 0 only when every check passes. No network, no PS5: real decrypted saves from Documents\GTA VI Saves are only
read (edits stay in memory); the picture route runs on 127.0.0.1.

  A data      engine\rims\rims.json: 569 rims, each hash = joaat(its model name), each thumbnail a WEBP with its sha256; the
              20 families; paint jobs for 309 models; the source and its label
  B picks     pick_entry: a plain id is the catalog entry; a rim replaces the rim part(s); a paint job replaces the model's
              ones (or takes them out); 0.6.5: a new car took no plate (the game gives it its own when it is first
              delivered); 0.8.5 (owner: "i cant modify plates! i cant type inside"): a new car takes a plate typed in
              the game's layout (a Trial), one the game would not show as typed is refused; anything else (unknown rim, another car's paint job, an unknown or repeated key, a rim on a car
              with no rim part) is refused
  P plates    plate_bytes: 8 places as typed; two shorter pieces either side of the emblem (Save Garage 1.51.0 PLATES, and
              the shape of most plates in the game's saves); review 2 (0.8.9): one shorter piece from place 1 with spaces
              after, as the game's saves hold those; the rest refused. Review 3: every plate of the saves comes back byte
              for byte the way the page (app.js) sends it
  C write     on a save copy: the record holds exactly the customised part list; 0.8.5: a new car with a plate gets
              exactly that plate (never one the save has: plate_taken), a plate the game would not show is refused
  H owned    a car already on the list changed in place (tune_entry, tune_cars, money.patch 'tune'): its rim, paint job
              and parts, every other record and the inventory unchanged; bad tunes, closed trials and an off phone list
              refused. 0.6.5 plates: only on a car parked in a garage spot with a game-written garage-form record
              (plate_why None): the 8 bytes in the game's layout, the CRC and nothing else of the record changed; a car
              elsewhere refused (plate_not_editable), a bad layout or another car's plate (any spacing) refused.
              0.8.5: a car plate_trial lets through (1.2.6: no longer not parked; a street-form record, a record
              with no plate yet; one record of its own) changes the same way, a Trial; any other reason still refused
  D route     GET /pic/r/<rim>.webp serves the checked bytes as image/webp; an unknown rim 404; POST /api/studio lists
              the 569 rims; a rim's credit opens the source's wheels page
"""
import hashlib, json, os, sys, threading, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import money, neon_vehicles as nv, neon_learn as nl  # noqa: E402


def _plate_words():
    # 0.8.3 (car audit, Save Garage PLATE WORD): the game's plate_text words, read from the vendored data file itself
    import importlib.util
    sp = importlib.util.spec_from_file_location('gp_data', os.path.join(str(HERE), 'sgx', 'garageplates.py'))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return frozenset(mod.PLATE_TEXT_WORDS)


PLATE_WORDS = _plate_words()

PASSED, FAILED = [], []
J = lambda n: money.joaat(n) & 0xffffffff


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, ('-- ' + str(detail)[:300]) if detail != '' else '', flush=True)


def main():
    print('-- A data', flush=True)
    d = json.load(open(HERE / 'rims' / 'rims.json', encoding='utf-8'))
    rims = d['rims']
    check(len(rims) == 569 and len({r['hash'] for r in rims}) == 569, 'A 569 rims, all different')
    check(all(r['hash'] == J(r['m']) and r['m'].startswith('rim_') for r in rims), 'A each hash = joaat(its rim model name)')
    good = 0
    for r in rims:
        b = (HERE / 'rims' / 'thumbs' / (r['m'] + '.webp')).read_bytes()
        good += b[:4] == b'RIFF' and b[8:12] == b'WEBP' and hashlib.sha256(b).hexdigest() == r['sha256']
    check(good == 569, 'A every thumbnail is a WEBP with its sha256', good)
    check(len(d['families']) == 20 and all(r['family'] in d['families'] for r in rims), 'A 20 families, each rim in one')
    check(len(d['liveries']) == 309, 'A paint jobs for 309 models', len(d['liveries']))
    check(d['source'].get('label') == 'via six.mics.dev (Mic Scripts)' and 'permission' in d['source'], 'A the source, label and permission')

    print('-- B picks', flush=True)
    rd = nv.rims_data()
    off = nv.catalog_data()['offer']
    car = next(i for i, m in off.items() if '_u_' not in i and nv.studio_info(m)['rim'] and nv.studio_info(m)['paints'])
    m = off[car]; info = nv.studio_info(m)
    other = next(r for r in rims if r['m'] != info['rim'])
    hx = '%08x' % other['hash']
    check(nv.pick_entry(car) is m, 'B a plain id is the catalog entry itself')
    e = nv.pick_entry('%s|r=%s' % (car, hx))
    check(e is not None and other['hash'] in e['build']['parts'] and not any(p in rd['rims'] and p != other['hash'] for p in e['build']['parts'])
          and len(e['build']['parts']) == len(m['build']['parts']) and e['build']['sure'] is False and m['build']['parts'] != e['build']['parts'],
          'B a rim replaces the rim part(s), nothing else changes in number')
    pj = info['paints'][-1]
    e = nv.pick_entry('%s|l=%s' % (car, pj))
    allowed = rd['liveries'][m['id']]
    check(e is not None and int(pj, 16) in e['build']['parts'] and sum(p in allowed for p in e['build']['parts']) == 1,
          'B a paint job replaces the model\'s paint jobs (exactly one left)')
    e = nv.pick_entry('%s|l=00000000' % car)
    check(e is not None and not any(p in allowed for p in e['build']['parts']), 'B 00000000 takes the paint jobs out')
    e = nv.pick_entry('%s|r=%s|l=%s' % (car, hx, pj))
    check(e is not None and e['custom'] == {'rim': other['m'], 'paint': int(pj, 16)}, 'B rim and paint job together', e and e.get('custom'))
    typed = [(x, pl, nv.pick_entry('%s%s|p=%s' % (car, x, pl))) for x in ('', '|r=' + hx) for pl in ('MY CAR', 'NZT EST', 'X 123')]
    check(all(e is not None and e['custom'].get('plate') == nv.plate_bytes(pl).decode('ascii') and len(e['custom']['plate']) == nv.PLATE_LEN
              and (not x or e['custom'].get('rim') == other['m']) for x, pl, e in typed),
          'B 0.8.5: a new car takes a plate typed in the game layout (a Trial), alone or with a rim', [(pl, e and e.get('custom')) for x, pl, e in typed])
    check(all(nv.pick_entry('%s%s|p=%s' % (car, x, pl)) is None for x in ('', '|r=' + hx) for pl in ('my car', 'TOOLONG1 X', 'A B C', 'AB1 ', '', 'AB-123')),     # 0.8.9: AB1 and AB  CD are plates (P)
          'B 0.8.5: a plate the game would not show as typed (or an empty one) is refused')
    check(nv.pick_entry('%s|p=MY CAR|p=NZT EST' % car) is None, 'B 0.8.5: a plate given twice is refused')

    print('-- P plates', flush=True)
    import collections, re, shutil, subprocess, tempfile
    # two shorter pieces either side of the emblem, the first from place 1, the second ending at place 8 (0.6.5 to 0.8.8, and
    # again since review 3: the census below). One shorter piece ends at place 8 too. 2026-12-14, the owner's PS5: 'MAGIC' was
    # saved as 'MAGIC   ' (the 0.8.9 rule, from place 1) and the game did not show it; Save Garage's PS5 tests say the same: a
    # plate whose last place is blank is dropped. So this test pins the new rule, not the 0.8.9 one
    good = {'NZTEST': b'NZT  EST', 'MAGIC': b'MA   GIC', 'NZT EST': b'NZT  EST', 'NZT  EST': b'NZT  EST', 'AB CDE': b'AB   CDE', 'ABCDE': b'AB   CDE',
            'A1 B2C': b'A1   B2C', 'MY CAR': b'MY   CAR', 'X 123': b'X    123', '9Z9 000': b'9Z9  000'}
    check(all(nv.plate_bytes(k) == v for k, v in good.items()), 'P the game\'s layout: either side of the emblem, typed in one piece or in two',
          {k: nv.plate_bytes(k) for k in good if nv.plate_bytes(k) != good[k]})
    check(all(len(v) == 8 and v[3:5] == b'  ' and v[7:8] != b' ' for k, v in good.items())
          and all(v.replace(b' ', b'') == k.replace(' ', '').encode() for k, v in good.items()),
          'P 8 bytes: places 4 and 5 stay blank, the last place never is, and no character is lost')
    import itertools
    many = [''.join(x) for n in range(1, 8) for x in itertools.product('A7', repeat=n)]
    check(all(len(nv.plate_bytes(x)) == 8 and nv.plate_bytes(x)[-1:] != b' ' and nv.plate_bytes(x).replace(b' ', b'') == x.encode() for x in many),
          'P no shorter plate ends in a blank (the game drops those): 1 to 7 characters, %d plates' % len(many))
    # review 3, the census (2026-12-11, the testdata saves and Documents\GTA VI Saves on the owner's PC): 417 different plates
    # besides the placeholder. 312 have the shape 'xxx  xxx' (two pieces either side of the emblem) and 2 'xxx xxx ' (review 2
    # counted copies of those 2 plates and took that shape for the common one); 4 are one piece from place 1 ('xxxxx   ',
    # 'xxxxxx  '), none one piece set to the right; 16 start with a blank (' xx xxx ' 13), 68 have no space
    plates = set()
    saves = [HERE / 'testdata' / d / ('save%02d.dat' % k) for d, n in (('vehicles', 10), ('learn', 8)) for k in range(1, n + 1)]
    for f in saves + sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('SARC*')):
        try:
            _, s, _, _, _, i, v = nv._sections(f.read_bytes())
        except Exception:
            continue
        for x in nv._state(s[i], s[v]).get('recs') or ():
            raw = nv._plate_raw(x['blob'])
            if raw and raw.strip(b' ') and b' '.join(raw.split()) != b' '.join(nv.PLATE_PLACEHOLDER.split()):
                plates.add(raw.decode('ascii', 'replace'))
    n = collections.Counter(re.sub('[A-Z0-9]', 'x', p) for p in plates)
    one = [p for p in plates if len(p.split()) == 1 and p[:1] != ' ' and p[-1:] == ' ']
    right = [p for p in plates if len(p.split()) == 1 and p[:1] == ' ' and p[-1:] != ' ']
    check(len(plates) >= 400 and n['xxx  xxx'] > 10 * max(1, n['xxx xxx ']) and len(one) >= 4 and not right,
          'P the saves on this PC: %d different plates; two pieces either side of the emblem %d, left-aligned %d; one piece from place 1 %d, set to the right %d'
          % (len(plates), n['xxx  xxx'], n['xxx xxx '], len(one), len(right)), right[:3])
    # the page's own plate rule (ui/app.js plateLay ... plateKeep) on every one of them
    node = shutil.which('node')
    check(node is not None, 'P node is on this PC (it runs the page\'s plate rule)')
    if node:
        js = (HERE.parent / 'ui' / 'app.js').read_text('utf-8')
        a = js.index('  const plateLay = ')
        z = js.index('\n', js.index('  const plateKeep = ')) + 1
        src = 'const esc = s => String(s);\n' + js[a:z] + ("const L = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));\n"
                                                         "process.stdout.write(JSON.stringify(L.map(p => [plateKeep(p), plateSend(plateKey(p)), plateLay(plateKey(p))])));\n")
        order = sorted(plates)
        with tempfile.TemporaryDirectory(prefix='car_studio_') as td:
            (Path(td) / 'p.cjs').write_text(src, 'utf-8')
            (Path(td) / 'p.json').write_text(json.dumps(order), 'utf-8')
            out = subprocess.run([node, str(Path(td) / 'p.cjs'), str(Path(td) / 'p.json')], capture_output=True, timeout=120)
        page = dict(zip(order, json.loads(out.stdout))) if out.returncode == 0 else {}
        # 2026-12-14: one piece with a blank at the end is the one kind the page lays out again (the game does not show it)
        lost = {p for p in page if len(p.split()) == 1 and p[-1:] == ' '}
        kept = [p for p, (keep, _, _) in page.items() if nv.plate_bytes(keep) != (nv.plate_bytes(p.strip()) if p in lost else p.encode())]
        check(0 < len(lost) < 20 and all(nv.plate_bytes(page[p][0])[-1:] != b' ' for p in lost), 'P kept, a one-piece plate with a blank at the end gets one the game shows (%d)' % len(lost), sorted(lost))
        check(len(page) == len(plates) and not kept, 'P every plate of the saves comes back byte for byte when the page keeps it (its 8 places, my_cars plate8; but those: %d)'
              % len(page), (kept[:5], out.stderr[-300:]))
        typed = [p for p, (_, sent, lay) in page.items() if lay == p]
        differ = [p for p, (_, sent, lay) in page.items() if lay and nv.plate_bytes(sent) != lay.encode()]
        differ += [p for p in ('PARTYGR', 'MAGIC') if nv.plate_bytes(p)[-1:] == b' ']
        check(len(typed) >= 300 and not differ and all(nv.plate_bytes(page[p][1]) == p.encode() for p in typed),
              'P typed with one space, %d of them come back as the save holds them, and the page and the engine lay every typed one out alike' % len(typed),
              differ[:5])
    # 0.8.9 (the owner's PLATES report): the old list held plates the game itself writes or keeps: 8 places are taken as they
    # are ('VBFIGHTR', 'QNL 1737', ' XC 223 ' are in game saves)
    eight = ['TOOLONGX', 'ABCD EFG', ' ABC DEF', 'ABC DEF ', 'AB CD EF', 'QNL 1737', 'VBFIGHTR', '42742892', ' XC 223 ', 'J26 4B7 ', 'N9C  T4M']
    check(all(nv.plate_bytes(x) == x.encode() for x in eight), 'P 0.8.9: 8 places are written exactly as typed', [x for x in eight if nv.plate_bytes(x) != x.encode()])
    short = {'A': b'       A', 'ABC': b'A     BC', 'AB': b'A      B', 'ABCD': b'A    BCD', 'ABCDEFG': b' ABCDEFG', 'AX1': b'A     X1', 'ABC DE': b'ABC   DE', 'AB  CD': b'AB    CD',
             'J26 4B7': b'J26  4B7', 'ABCD EF': b'ABCD  EF', 'AB CDEF': b'AB  CDEF'}
    check(all(nv.plate_bytes(k) == v for k, v in short.items()), 'P shorter plates: every one ends at place 8',
          {k: nv.plate_bytes(k) for k in short})
    badp = ['ab cde', 'TOOLONGXY', ' ABC', 'ABC ', 'A B C', 'BOB RU', 'BOB  RU', 'AB-CDE', '', '        ', 'ÄBC DEF', None, 12]
    check(all(nv.plate_bytes(x) is None for x in badp), 'P every plate the game would not show as typed is refused (%d kinds)' % len(badp),
          [x for x in badp if nv.plate_bytes(x) is not None])
    foreign = next(h for k, v in rd['liveries'].items() if k != m['id'] for h in v if h not in allowed)
    no_rim = next((i for i, x in off.items() if not nv.studio_info(x)['rim']), None)
    bad = ['%s|r=deadbeef' % car, '%s|r=%s' % (car, hx.upper()[:7]), '%s|l=%08x' % (car, foreign), '%s|p=ab' % car,
           '%s|p=TOOLONGPL' % car, '%s|p= LEAD' % car, '%s|p=TRAIL ' % car, '%s|x=1' % car, '%s|r=%s|r=%s' % (car, hx, hx),
           '%s|r' % car, 'nope|r=%s' % hx]
    if no_rim:
        bad.append('%s|r=%s' % (no_rim, hx))
    check(all(nv.pick_entry(x) is None for x in bad), 'B every bad choice is refused (%d kinds)' % len(bad),
          [x for x in bad if nv.pick_entry(x) is not None])

    print('-- C write', flush=True)
    src = None
    for f in sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('SARC*')):
        b = f.read_bytes()
        try:
            cat = nv.catalog(b)
        except Exception:
            continue
        free = [x['id'] for x in cat['items'] if x['id'] == car and not x['owned']]
        if free:
            try:
                nv.add_phone_cars(b, [car])
                src = b
                break
            except money.SaveError:
                continue
    if src is None:
        print('    SKIP: no save with room for %s' % car)
    else:
        pick = '%s|r=%s|l=%s' % (car, hx, pj)
        new, log = nv.add_phone_cars(src, [pick])
        old = {r['key'] for r in nl.records(src)}
        rec = [r for r in nl.records(new) if r['key'] not in old]
        want = [p for p in nv.pick_entry(pick)['build']['parts'] if p != nv.OMITTED_PART and p not in PLATE_WORDS]   # 0.8.3: no plate word
        check(len(rec) == 1 and rec[0]['parts'] == want and (rec[0]['plate'] or '').startswith(nv.PLATE_PREFIX),
              'C the record: the custom parts and the editor\'s own plate', rec and (rec[0]['plate'], len(rec[0]['parts'])))
        try:                                            # 0.8.5: a plate the game would not show is refused (nothing written)
            nv.add_phone_cars(src, ['%s|r=%s|p=A B C' % (car, hx)])
            check(False, 'C 0.8.5: a new car with a plate the game would not show is refused')
        except money.SaveError as e:
            check(str(e) == 'not_in_catalog', 'C 0.8.5: a new car with a plate the game would not show is refused', e)
        have = {(r['plate'] or '').strip() for r in nl.records(src)}
        for pl in ('MY CAR', 'NZT EST'):                # 0.8.5 (a Trial): a new car with a typed plate gets exactly that plate
            want_pl = nv.plate_bytes(pl).decode('ascii')
            if want_pl.strip() in have:
                continue
            new2, _ = nv.add_phone_cars(src, ['%s|r=%s|l=%s|p=%s' % (car, hx, pj, pl)])   # the pick above, with a plate
            rec2 = [r for r in nl.records(new2) if r['key'] not in old]
            check(len(rec2) == 1 and (rec2[0]['plate'] or '').strip() == want_pl.strip() and rec2[0]['parts'] == want,
                  'C 0.8.5: a new car with plate %r gets exactly it (%r), the custom parts as without one' % (pl, want_pl),
                  rec2 and (rec2[0]['plate'], len(rec2[0]['parts'])))
        taken = next((x for x in sorted(have) if x and nv.plate_bytes(x) is not None and nv.plate_bytes(x).decode('ascii').strip() == x), None)
        if taken is None:
            print('    SKIP: no plate in this save in the game layout to try twice')
        else:
            try:
                nv.add_phone_cars(src, ['%s|r=%s|p=%s' % (car, hx, taken.replace('   ', ' ').replace('  ', ' '))])
                check(False, 'C 0.8.5: a new car with a plate the save already has is refused')
            except money.SaveError as e:
                check(str(e) == 'plate_taken', 'C 0.8.5: a new car with a plate the save already has is refused (plate_taken)', e)

    print('-- H owned cars', flush=True)
    owned_cars()
    tune_removed_car()

    print('-- D route', flush=True)
    import app
    srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    # E mods (2026-12-03): mod parts proven by name in real saves, one per slot
    mods = json.load(open(HERE / 'rims' / 'mods.json', encoding='utf-8'))['mods']
    check(len(mods) == 167 and all(J(n[0]) == int(h, 16) and n[0].startswith(mid) and not n[0].endswith('_hi')
                                   for mid, sl in mods.items() for o in sl.values() for h, n in o.items()),
          'E mods.json: 167 cars; every part name (no _hi) hashes to its id and names its car')
    check(all(len(o) >= 1 for sl in mods.values() for o in sl.values()), 'E every slot offers at least one part')
    seen = {J('thrax_bonnet_01'), J('thrax_bonnet_02'), J('toros_spoiler_02'), J('italirsx_splitter_02')}
    check(seen <= {int(h, 16) for sl in mods.values() for o in sl.values() for h in o}, 'E parts proven in saves are in it')
    mid = next(i for i in mods if i in off and any(len(o) >= 2 for o in mods[i].values()))
    slot, opts = next((s, o) for s, o in mods[mid].items() if len(o) >= 2)
    hs = list(opts)
    e = nv.pick_entry('%s|m=%s' % (mid, hs[0]))
    members = {int(h, 16) for h in hs}
    check(e is not None and int(hs[0], 16) in e['build']['parts'] and sum(p in members for p in e['build']['parts']) == 1,
          'E a mod part replaces its slot (exactly one of the slot left)')
    check(nv.pick_entry('%s|m=%s,%s' % (mid, hs[0], hs[1])) is None and nv.pick_entry('%s|m=deadbeef' % mid) is None
          and nv.pick_entry('%s|m=' % mid) is None, 'E two parts of one slot, an unknown part or nothing: refused')
    other = next((i for i in off if i not in mods and '_u_' not in i and '|' not in i), None)
    check(other is None or nv.pick_entry('%s|m=%s' % (other, hs[0])) is None, 'E another car\'s mod part: refused')

    def get(path, data=None):
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=data, headers={'Content-Type': 'application/json'})
        try:
            with op.open(r, timeout=20) as f:
                return f.status, f.headers.get('Content-Type'), f.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get('Content-Type'), e.read()
    try:
        c, t, b = get('/pic/r/%s.webp' % rims[0]['m'])
        check(c == 200 and t == 'image/webp' and hashlib.sha256(b).hexdigest() == rims[0]['sha256'], 'D a rim picture: its checked bytes', (c, t))
        check(get('/pic/r/rim_nope_999.webp')[0] == 404 and get('/pic/r/../app.py')[0] in (403, 404), 'D an unknown rim or path: 404')
        c, t, b = get('/api/studio', b'{}')
        s = json.loads(b or b'{}')
        check(c == 200 and s.get('ok') and len(s.get('rims') or []) == 569 and s.get('label') == 'via six.mics.dev (Mic Scripts)',
              'D /api/studio: 569 rims and the label', (c, len(s.get('rims') or [])))
        named = {r['l']: r['n'] for r in s.get('rims') or [] if 'n' in r}       # 2026-12-11: the game's own name, beside ours
        check(len(named) == 475 and all(isinstance(n, str) and n.strip() for n in named.values()) and named.get('Race 008') == 'Sakiyama Cup Hero Rims'
              and 'Retro 001' not in named, 'D /api/studio: the game\'s name of 475 rims, none made up for the others', len(named))
        check(app.credit_url('r', rims[0]['m']) == 'https://six.mics.dev/vehicles/wheels' and app.credit_url('r', 'rim_nope') is None,
              'D a rim\'s credit opens the source\'s wheels page')
        # F pictures (2026-12-03): a car's picture and a car with one tuning part, served only as listed (sha256)
        cars = nv.cars_data()['cars']
        c, t, b = get('/pic/c/buffalo.webp')
        check('buffalo' in cars and c == 200 and t == 'image/webp' and hashlib.sha256(b).hexdigest() == cars['buffalo'],
              'F a car picture: its checked bytes', (c, t))
        check(get('/pic/c/nope.webp')[0] == 404 and get('/pic/c/../app.py')[0] in (403, 404), 'F an unknown car picture or path: 404')
        # G the body-paint layer and the measured rim boxes (map shots, 2026-12-03)
        cd = nv.cars_data()
        c, t, b = get('/pic/c/buffalo_body.webp')
        check('buffalo' in cd['body'] and c == 200 and t == 'image/webp' and hashlib.sha256(b).hexdigest() == cd['body']['buffalo'],
              'G a body layer: its checked bytes', (c, t))
        nob = next((k for k in sorted(cd['cars']) if k not in cd['body']), None)
        check(get('/pic/c/nope_body.webp')[0] == 404 and (nob is None or get('/pic/c/%s_body.webp' % nob)[0] == 404),
              'G no body layer listed: 404', nob)
        check(all(nv._box(v) for v in list(cd['rf'].values()) + list(cd['rr'].values())) and not nv._box([50, 50, 40, 60])
              and not nv._box([0, 0, 101, 5]) and not nv._box('x'), 'G rim boxes: real boxes in % only')
        bm = next(x for x in json.load(open(HERE / 'neon' / 'vehicles.json', encoding='utf-8'))['models'] if x['id'] == 'buffalo')
        bc = (nv.studio_info(bm) or {}).get('car') or {}
        check(bc.get('body') is True and bc.get('rf') == cd['rf'].get('buffalo') and bc.get('rr') == cd['rr'].get('buffalo'),
              'G studio_info gives the car its body layer and rim boxes', bc)
        check(bc.get('pv') == cd['cars']['buffalo'][:12] and bc.get('bv') == cd['body']['buffalo'][:12],
              'G each picture has its own fingerprint for its address (never a cached old picture)', (bc.get('pv'), bc.get('bv')))
        mp =nv.modpics_data()['pics']
        check(len(mp) >= 1 and set(mp) <= {n[0] for sl in mods.values() for o in sl.values() for n in o.values()},
              'F modpics.json: only parts mods.json offers', len(mp))
        part = sorted(mp)[0]
        c, t, b = get('/pic/m/%s.webp' % part)
        check(c == 200 and t == 'image/webp' and hashlib.sha256(b).hexdigest() == mp[part], 'F a part picture: its checked bytes', (part, c))
        check(get('/pic/m/nope_spoiler_01.webp')[0] == 404, 'F an unknown part picture: 404')
        car = next(k for k in sorted(cars, key=len, reverse=True) if part.startswith(k + '_'))
        check(app.credit_url('m', part) == 'https://six.mics.dev/vehicles?item=' + car and app.credit_url('m', 'nope_x_01') is None,
              'F a part picture\'s credit opens its car on the source')
        m = next(x for x in json.load(open(HERE / 'neon' / 'vehicles.json', encoding='utf-8'))['models'] if x['id'] == car)
        info = nv.studio_info(m)
        check(any(part in d['pics'] for d in info['mods'].values()) and all(set(d['pics']) <= {o[1] for o in d['opts']} for d in info['mods'].values()),
              'F studio_info marks which parts have a picture (only its own options)')
        sp = nv.modpics_data()['spots']
        check(set(sp) <= set(mp) and len(sp) >= .95 * len(mp)
              and all(0 <= b[0] < b[2] <= 100 and 0 <= b[1] < b[3] <= 100 and (b[2] - b[0]) * (b[3] - b[1]) <= 6500 for b in sp.values()),
              'F part spots: for 95%% or more of the part pictures, inside the picture, never most of it (%d of %d)' % (len(sp), len(mp)))
        check(all(set(d['spots']) <= set(d['pics']) for d in info['mods'].values()) and any(d['spots'] for d in info['mods'].values()),
              'F studio_info gives each slot the spots of its own pictures')
    finally:
        srv.shutdown()


def owned_cars():
    check(nv.tune_entry('0000a1b2|r=12345678|p=AB 1') == (0xa1b2, {'r': '12345678', 'p': 'AB 1'}), 'H a tune: key and options')
    check(all(nv.tune_entry(t) is None for t in ('0000a1b2', 'xyz|r=12345678', '0000a1b2|q=1', '0000a1b2|r=1|r=2', 5)),
          'H bad tunes do not parse (no option, bad key, unknown or repeated option, not text)')
    rd = nv.rims_data()
    found = None
    for f in sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('memory.dat')):
        b = f.read_bytes()
        try:
            _, secs, _, _, _, ii, iv = nv._sections(b)
            st = nv._state(secs[ii], secs[iv])
        except Exception:
            continue
        if st['why'] == 'layout':
            continue
        for m in nv.catalog_data()['offer'].values():
            if m.get('base'):
                continue
            info = nv.studio_info(m)
            for c in nv.own_copies(st, m):
                if c['rim'] and info['paints'] and any(d['opts'] for d in info['mods'].values()) and len(st['recs']) > 1:
                    found = (b, st, m, info, c)
                    break
            if found:
                break
        if found:
            break
    if not found:
        print('    SKIP: no save with an owned car that has a rim, paint jobs and parts')
        return
    b, st, m, info, c = found
    rim = next(h for h, x in sorted(rd['rims'].items()) if x['m'] != c['rim'])
    lv = next(p for p in info['paints'] if p != c['paint'])
    slot, d = next((s, d) for s, d in info['mods'].items() if d['opts'])
    part = next(o[0] for o in d['opts'] if o[0] != c['mods'].get(slot))
    t = '%s|r=%08x|l=%s|m=%s' % (c['k'], rim, lv, part)
    new, log = nv.tune_cars(b, [t])
    _, s2, _, _, _, i2, v2 = nv._sections(new)
    st2 = nv._state(s2[i2], s2[v2])
    c2 = next(x for x in nv.own_copies(st2, m) if x['k'] == c['k'])
    check(c2['rim'] == rd['rims'][rim]['m'] and c2['paint'] == lv and c2['mods'].get(slot) == part and c2['plate'] == c['plate'],
          'H the owned car now has the new rim, paint job and part; its plate as it was', (c2, t))
    k = int(c['k'], 16)
    old_p, new_p = nv._parts_of(st['by_key'][k]['blob']), nv._parts_of(st2['by_key'][k]['blob'])
    members = set(rd['rims']) | rd['liveries'].get(m['id'], set()) | set(rd['mods'][m['id']][slot])
    check([p for p in old_p if p not in members] == [p for p in new_p if p not in members],
          'H every other part of the car stays, in its order')
    check([r['key'] for r in st2['recs']] == [r['key'] for r in st['recs']]
          and all(a['blob'] == b2['blob'] for a, b2 in zip(st['recs'], st2['recs']) if a['key'] != k),
          'H every other record is byte for byte the same')
    # 0.8.9: the inventory was unchanged up to 0.8.8, so the row of the old bought part stayed (C-review 2). Now only such rows
    # under this car may differ: another item and guid, or gone; the car's own row and every other row stay as they were
    ra, rz = (nv._rows_under(x, next(r for r in range(x['rows']) if x['row_keys'][r] == k))[1] for x in (st, st2))
    mainrows = lambda x: [(r[money.K_GUID], r[money.K_ITEM], r[money.K_SLOT], r[money.K_QTY], r[money.K_FLAG]) for r in money._rows(x['invs'][0], money.K_MAIN)]
    mine = {x[4] for x in (ra or []) + (rz or [])}
    check([x for x in mainrows(st) if x[0] not in mine] == [x for x in mainrows(st2) if x[0] not in mine] and len(rz or []) <= len(ra or [])
          and {f: v for f, v in st2['cols'].items() if f != 'parent'} == {f: v for f, v in st['cols'].items() if f != 'parent'},
          'H the inventory: only part rows under this car may differ')
    check(log['what'] == 'tunecars' and log['tuned'] == 1 and log['cars'][0]['key'] == c['k'], 'H the log names the car', log)

    def refused(code, tunes, why):
        try:
            nv.tune_cars(b, tunes)
            check(False, why)
        except money.SaveError as e:
            check(str(e) == code, why + ' (%s)' % code, e)
    refused('not_in_catalog', ['ffffffff|p=AB'], 'H an unknown car is refused')
    refused('not_in_catalog', [c['k'] + '|p=AB', c['k'] + '|p=CD'], 'H the same car twice is refused')
    refused('not_in_catalog', [c['k'] + '|r=00000001'], 'H a rim that is not a rim is refused')
    other = next((p for mid, s in rd['liveries'].items() if mid != m['id'] for p in s if p not in rd['liveries'].get(m['id'], set())), None)
    refused('not_in_catalog', [c['k'] + '|l=%08x' % other], 'H another car\'s paint job is refused')
    refused('not_in_catalog', [c['k'] + '|p=lower'], 'H a bad plate is refused')
    owned_plates()
    _, secs, _, _, _, ii, iv = nv._sections(b)
    for pol, code in (({'phone': True, 'phone_trials': False}, 'trial_not_allowed'), ({'phone': False, 'phone_trials': True}, 'phone_not_enabled')):
        try:
            nv.patch_tune(secs[ii], secs[iv], [t], pol)
            check(False, 'H patch_tune refuses: ' + code)
        except money.SaveError as e:
            check(str(e) == code, 'H patch_tune refuses: ' + code, e)
    # through money.patch: a 'tune' on the phone list's row, whose count stays
    pol = {'phone': True, 'phone_rule': 'cars', 'phone_trials': True, 'items_max': None, 'items_max_new': None, 'allow_trial': True}
    row = next((x for x in money.scan(b, pol)['items'] if x['kind'] == 'phonecars'), None)
    if row is None:
        check(False, 'H money.scan has the phone list row')
        return
    ch = {'src': row.get('src'), 'inv': row['inv'], 'idx': row['idx'], 'value': row['value'], 'newValue': row['value'], 'pick': [], 'tune': [t]}
    out, plog = money.patch(b, [ch], pol)
    check(out == new and any(x.get('what') == 'tunecars' for x in plog), 'H money.patch writes the tune (the same bytes as tune_cars)', plog)
    try:
        money.patch(b, [dict(ch, tune=[])], pol)
        check(False, 'H money.patch: a phone change with neither picks nor tunes is stale')
    except money.SaveError as e:
        check(str(e) == 'stale_item', 'H money.patch: a phone change with neither picks nor tunes is stale', e)
    cat = nv.catalog(b)
    e = next(x for x in cat['items'] if x['id'] == m['id'])
    check(e['owned'] and any(x['k'] == c['k'] for x in e['own']), 'H the catalog lists the owned copy for the Car Studio')


def tune_removed_car():
    """2026-12-09 (a user's Prepare stopped: "A pick is not in the editor's list"): a car tuned in the Car Studio (a rim or a
    plate) and also taken out (Garage planner Remove) in one Prepare. The car goes, its tune is skipped (logged), nothing
    refused; a tune on a car that stays is still written."""
    rd = nv.rims_data()
    pol = {'phone': True, 'phone_rule': 'cars', 'phone_trials': True, 'items_max': None, 'items_max_new': None,
           'allow_trial': True, 'replace': True}
    for f in sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('memory.dat')):
        b = f.read_bytes()
        try:
            _, secs, _, _, _, ii, iv = nv._sections(b)
            st = nv._state(secs[ii], secs[iv])
        except Exception:
            continue
        if st['why'] == 'layout':
            continue
        rows = money._rows(money._invs(secs[ii])[0], money.K_CAR_LIST)
        cars = []                           # (tune, guid) of owned cars with a rim, one list row each
        for m in nv.catalog_data()['offer'].values():
            if m.get('base'):
                continue
            for c in nv.own_copies(st, m):
                xs = [x for x in range(st['rows']) if st['row_keys'][x] == int(c['k'], 16)]
                if c['rim'] and len(xs) == 1:
                    rim = next(h for h, x in sorted(rd['rims'].items()) if x['m'] != c['rim'])
                    cars.append(('%s|r=%08x' % (c['k'], rim), str(rows[xs[0]][money.K_GUID])))
        if len(cars) < 2:
            continue
        items = money.scan(b, pol)['items']
        phone = next(x for x in items if x['kind'] == 'phonecars')
        gm = next(x for x in items if x.get('src') == 'garagemove')
        (t1, g1), (t2, _) = cars[0], cars[1]

        def chs(tunes):
            return [{'src': phone.get('src'), 'inv': phone['inv'], 'idx': phone['idx'], 'value': phone['value'],
                     'newValue': phone['value'], 'pick': [], 'tune': tunes},
                    {'src': 'garagemove', 'inv': gm['inv'], 'idx': gm['idx'], 'value': gm['value'], 'newValue': 1,
                     'moves': [], 'swap': [g1]}]
        only_rm, _ = money.patch(b, chs([])[1:], pol)
        try:
            out, plog = money.patch(b, chs([t1]), pol)
            check(out == only_rm and any(x.get('what') == 'tunes_skipped' and x.get('cars') == 1 for x in plog),
                  'H a car tuned and also removed: removed, its tune skipped (logged), nothing else written', plog)
        except money.SaveError as e:
            check(False, 'H a car tuned and also removed: Prepare goes on (its tune skipped)', e)
        try:
            out, plog = money.patch(b, chs([t1, t2]), pol)
            check(out != only_rm and any(x.get('what') == 'tunecars' and x.get('tuned') == 1 for x in plog),
                  'H ... a tune on a car that stays is still written', plog)
        except money.SaveError as e:
            check(False, 'H ... a tune on a car that stays is still written', e)
        return
    print('    SKIP: no save with two owned cars that have rims')


def owned_plates():
    """0.6.5: a plate changed on an owned car (plate_why None) and refused everywhere else. 0.8.5: also on a car whose
    why plate_trial lets through (a Trial), still refused for any other why."""
    found, elsewhere, trial, outside = None, None, None, None
    for f in sorted((Path.home() / 'Documents' / 'GTA VI Saves').rglob('memory.dat')):
        b = f.read_bytes()
        try:
            _, secs, _, _, _, ii, iv = nv._sections(b)
            st = nv._state(secs[ii], secs[iv])
        except Exception:
            continue
        if st['why'] == 'layout' or not st.get('cols'):
            continue
        for r in range(st['rows']):
            k = st['row_keys'][r]
            rec = st['by_key'].get(k) if k else None
            if rec is None or not nv._tunable(rec, set(st['row_keys'])) or not nv._model_id(rec['model']):
                continue
            why = nv.plate_why(st, r)
            if why == 'not_parked' and outside is None and nv._where(st['invs'][0], st)[r][0] in ('personal', 'pool'):
                outside = (b, st, r, k)                # 1.2.6: a car outside the garages (personal or phone list)
            if why is None and found is None:
                found = (b, st, r, k)
            elif why and not nv.plate_trial(st, r) and elsewhere is None:
                elsewhere = (b, st, r, k, why)
            elif why and nv.plate_trial(st, r) and trial is None:
                trial = (b, st, r, k, why)
        if found and elsewhere and trial and outside:
            break
    if not found:
        check(False, 'H plates: a save with a car parked in a garage spot whose plate can change')
        return
    b, st, r, k = found
    rec = st['by_key'][k]
    check(tuple(rec['layout']) == nv.GARAGE_FORM and nv._plate_raw(rec['blob']).rstrip(b' ') != nv.PLATE_PLACEHOLDER,
          'H plates: the car found is parked, in the garage form, with a real plate')
    plates = {nv._plate_raw(x['blob']) for x in st['recs']}
    # typed with one space, a plate is laid out either side of the emblem, as most plates in the game's saves (P census)
    mine = next(p for p in ('QQ9  ZZ1', 'QZ8  Z7Q', 'ZQ7  QQZ') if p.encode() not in plates)
    new, log = nv.tune_cars(b, ['%08x|p=%s' % (k, mine.replace('  ', ' '))])
    _, s2, _, _, _, i2, v2 = nv._sections(new)
    st2 = nv._state(s2[i2], s2[v2])
    a, z = st['by_key'][k]['blob'], st2['by_key'][k]['blob']
    at = a.index(nv._plate_raw(a)[:3], 26)
    check(nv._plate_raw(z) == mine.encode() and len(a) == len(z) and a[:at] == z[:at] and a[at + 8:] == z[at + 8:],
          'H plates: exactly the 8 plate bytes change, in the game layout (%s)' % mine, (nv._plate_raw(z), len(a), len(z)))
    check(st2['by_key'][k]['sound'] and all(x['blob'] == y['blob'] for x, y in zip(st['recs'], st2['recs']) if x['key'] != k)
          and s2[i2] == nv._sections(b)[1][nv._sections(b)[5]], 'H plates: the record reads sound (CRC), every other record and the inventory as they were')
    check(log['cars'][0].get('plate') == mine, 'H plates: the log names the plate as the game shows it', log)
    def refused(code, tunes, why, save=b):
        try:
            nv.tune_cars(save, tunes)
            check(False, why)
        except money.SaveError as e:
            check(str(e) == code, why + ' (%s)' % code, e)
    for bad in ('A B C', 'TOOLONGXY', 'abc', ' ABC'):           # 0.8.9: the old four are plates now (P)
        refused('not_in_catalog', ['%08x|p=%s' % (k, bad)], 'H plates: %r (the game would not show it) is refused' % bad)
    other = next((x for x in st['recs'] if x['key'] != k and nv._plate_raw(x['blob']) and nv._plate_raw(x['blob'])[3:5] == b'  '
                  and nv.plate_bytes(nv._plate_raw(x['blob']).decode('ascii')) == nv._plate_raw(x['blob'])), None)
    if other is not None:
        p = nv._plate_raw(other['blob']).decode('ascii')
        refused('plate_taken', ['%08x|p=%s' % (k, p.replace('   ', ' ').replace('  ', ' '))], 'H plates: another car\'s plate, written with one space, is refused')
    else:           # review 2: no silent skip
        check(False, 'H plates: the save has another car with a plate either side of the emblem')
    if elsewhere:
        b2, _, _, k2, why = elsewhere
        refused('plate_not_editable', ['%08x|p=QQ9 ZZ1' % k2], 'H plates: a car whose why no Trial covers is refused (%s)' % why, b2)
    else:
        check(False, 'H plates: a save with a car whose plate cannot change')
    # 1.2.6 (Save Garage's PLATE_EDIT): a car outside the garages never gets a typed plate, not even as a Trial: the game
    # puts its own plate back (a user's plate went back to BOB  RU on a car parked outside his house)
    check(nv.PLATE_TRIAL_WHY == ('street_record', 'no_plate'), 'H plates 1.2.6: not_parked is no Trial reason', nv.PLATE_TRIAL_WHY)
    if outside:
        b4, st4, r4, k4 = outside
        check(not nv.plate_trial(st4, r4), 'H plates 1.2.6: a personal or phone-list car is no plate Trial')
        refused('plate_not_editable', ['%08x|p=QQ9 ZZ1' % k4], 'H plates 1.2.6: a typed plate on a car outside the garages is refused', b4)
    else:
        check(False, 'H plates 1.2.6: a save with a personal or phone-list car that has a record')
    if trial:                                           # 0.8.5: a Trial, exactly the 8 plate bytes as for a parked car
        b3, st3, r3, k3, why3 = trial
        check(why3 in nv.PLATE_TRIAL_WHY, 'H plates 0.8.5: plate_trial only lets through its own reasons', why3)
        plates3 = {nv._plate_raw(x['blob']) for x in st3['recs']}
        mine3 = next(p for p in ('QQ9  ZZ1', 'QZ8  Z7Q', 'ZQ7  QQZ') if p.encode() not in plates3)
        new3, log3 = nv.tune_cars(b3, ['%08x|p=%s' % (k3, mine3.replace('  ', ' '))])
        _, s3, _, _, _, i3, v3 = nv._sections(new3)
        st3b = nv._state(s3[i3], s3[v3])
        a, z = st3['by_key'][k3]['blob'], st3b['by_key'][k3]['blob']
        d = [i for i, (x, y) in enumerate(zip(a, z)) if x != y]
        ra, rz = st3['by_key'][k3], st3b['by_key'][k3]
        rest = all(x['blob'] == y['blob'] for x, y in zip(st3['recs'], st3b['recs']) if x['key'] != k3)
        same = all(ra[f] == rz[f] for f in ('model', 'spec', 'layout', 'parked', 'footer'))
        drop = log3['cars'][0].get('plateWordDropped')
        if drop:   # 0.8.3: a plate word among its parts would show instead of the typed plate, so the tune drops it
            check(nv._plate_raw(z) == mine3.encode() and rz['sound'] and rest and same
                  and nv._parts_of(z) == nv._no_plate_words(nv._parts_of(a)) and len(nv._parts_of(a)) - len(nv._parts_of(z)) == drop,
                  'H plates 0.8.5 (Trial): a car %s takes the plate; only its plate word(s) leave its parts, the record sound, every other record as it was' % why3,
                  (nv._plate_raw(z), len(a), len(z), drop))
        else:
            check(nv._plate_raw(z) == mine3.encode() and len(a) == len(z) and d and d[-1] - d[0] < 8 and rz['sound'] and rest and same,
                  'H plates 0.8.5 (Trial): a car %s takes exactly its 8 plate bytes, the record sound, every other record as it was' % why3,
                  (nv._plate_raw(z), len(a), len(z), d[:3]))
    else:
        check(False, 'H plates 0.8.5: a save with a car whose plate a Trial may change')
    cars = nv.my_cars(st)
    check(any(x['plateWhy'] is None for x in cars) and all('plateWhy' in x for x in cars), 'H plates: my_cars says which plates can change')
    check(all('plateTrial' in x and (not x['plateTrial'] or x['plateWhy'] in nv.PLATE_TRIAL_WHY) for x in cars)
          and not any(x['plateTrial'] and x['plateWhy'] is None for x in cars),
          'H plates 0.8.5: my_cars says which other plates a Trial may change (only its own reasons)')


if __name__ == '__main__':
    main()
    print('car studio: %d passed, %d failed' % (len(PASSED), len(FAILED)))
    sys.exit(1 if FAILED else 0)
