"""0.8.4: Save Garage's standout vehicles on the phone list (engine/neon/standouts.json, tools/sg_standout_extract.py).
Offline, on copies in memory of testdata/vehicles (nothing is written to a save file).

A  the data: facts that check, the photos and their credit
B  the catalog: 20 new standouts (0.8.9: + 72 looks without a photo of their own), the others already offered once, each a trial with its own photo
C  an add: each standout goes in with its own parts (less plate words), preset, bits 32, a serial and number of its own
D  the picture route: only the photos standouts.json names, their bytes as pinned

    python engine/test_standouts.py
"""
import hashlib, json, re, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import money, neon_vehicles as nv, neon_learn as nl  # noqa: E402

PASSED, FAILED = [], []
M32 = 0xffffffff


def _plate_words():
    import importlib.util
    sp = importlib.util.spec_from_file_location('gp_data', str(HERE / 'sgx' / 'garageplates.py'))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return frozenset(mod.PLATE_TEXT_WORDS)


PLATE_WORDS = _plate_words()


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, ('-- ' + str(detail)[:300]) if detail != '' else '', flush=True)


def main():
    raw = json.loads((HERE / 'neon' / 'standouts.json').read_text('utf-8'))
    S, meta = raw['standouts'], raw['_meta']
    print('-- A data', flush=True)
    check(len(S) == 53 and [x['name'] for x in meta['skipped']] == ['Bourbon Windsor'],
          'A 53 of Save Garage 1.55.0\'s 54 standouts (the Bourbon Windsor: no build of its model here)', len(S))
    check(meta['source']['version'] == '1.55.0' and re.fullmatch(r'[0-9a-f]{40}', meta['source']['commit'] or '')
          and meta['source']['licence'] == 'GPL-3.0' and meta['credit'] == nv.SO_CREDIT == 'DKSus17 via Save Garage',
          'A source, commit, licence and the photo label recorded')
    check(all(x['spec'] == money.joaat(x['model_id'] + '_base_spec') & M32
              and x['item'] == money.joaat('vehiclespec_%s_base_spec_item' % x['model_id']) & M32
              and x['model'] == money.joaat(x['model_id']) & M32 for x in S),
          'A every model, spec and item = joaat of the model\'s own names')
    bad = nv.TRACKER_PARTS | nv.TRACKER_ROWS | {nv.OMITTED_PART, nv.MARKER_PART}
    check(all(x['parts'] and len(set(x['parts'])) == len(x['parts']) and not set(x['parts']) & bad for x in S),
          'A no tracker, omitted part or marker in any part list, no part twice')
    pics = [x['picture'] for x in S if x['picture']]
    files = {p.name for p in (HERE / 'standouts').glob('*.webp')}
    check(len(pics) == 52 and files == {p['stem'] + '.webp' for p in pics},
          'A 52 photos, exactly the files in engine/standouts', (len(pics), len(files)))
    ok = True
    for p in pics:
        b = (HERE / 'standouts' / (p['stem'] + '.webp')).read_bytes()
        ok &= hashlib.sha256(b).hexdigest() == p['sha256'] and len(b) == p['bytes'] and b[:4] == b'RIFF' and b[8:12] == b'WEBP'
    check(ok, 'A every photo: WebP, its pinned sha256 and size')
    cred = (HERE / 'standouts' / 'CREDITS.txt').read_text('utf-8')
    check('DKSus17' in cred and '"DKSus17 via Save Garage"' in cred and 'not under the GPL' in cred
          and all(p['stem'] + '.webp\t' in cred for p in pics), 'A CREDITS.txt: the label, the terms and a row per photo')
    notice = (HERE.parent / 'NOTICE.md').read_text('utf-8')
    check('engine/neon/standouts.json' in notice and 'DKSus17 via Save Garage' in notice, 'A NOTICE.md credits the data and the photos')

    print('-- B catalog', flush=True)
    cat = nv.catalog_data()
    so = {k: m for k, m in cat['offer'].items() if nv.SO_SEP in k}
    held = {k: v for k, v in cat['withheld'].items() if nv.SO_SEP in k}
    # 0.8.9: + 72 looks from Save Garage 1.56.0's garagevariants.py (car_looks.json, test_car_parts.py); they have no photo of
    # their own. 'own' = the 20 of standouts.json, which keep every check of 0.8.4
    own = {k: m for k, m in so.items() if m.get('so_pic')}
    check(len(own) == 20 and len(so) == 92 and len(held) == 161 and set(held.values()) == {'offered_already', 'standout'},
          'B 20 standouts and 72 other looks offered; the rest the list offers already (our unique cars)', (len(own), len(so), len(held)))
    others = [m for k, m in cat['offer'].items() if nv.SO_SEP not in k]
    have = {(m['hash'] & M32, (m.get('build') or {}).get('preset')) for m in others}
    check(not any((m['hash'] & M32, m['build']['preset']) in have for m in so.values()),
          'B no standout is the same model and preset as another car on the list')
    # 0.9.3: 12 plain cars of the list ARE a one-off (same model, preset and parts): they have its name, the old one still finds
    # them, and an owned car without the one-off's preset keeps the plain name. No name stands twice
    named = {k: (m['name'], m['plain_name']) for k, m in cat['offer'].items() if m.get('plain_name') and m.get('name_src') == 'savegarage'}
    check(len(named) == 12 and named.get('dominator') == ('Firebug Dominator', 'Dominator') and named.get('toros') == ('Charred Toros', 'Toros')
          and all(p in cat['offer'][k]['also'] for k, (n, p) in named.items()), 'B 12 plain cars that are a one-off have its name (Firebug Dominator)', named)
    dom = cat['offer']['dominator']
    check(nv._row_name(dom, dom['build']['preset']) == 'Firebug Dominator' and nv._row_name(dom, 5) == 'Dominator' == nv._row_name(dom, 0),
          "B an owned Dominator is the Firebug only with the Firebug's preset")
    low = [m['name'].lower() for m in cat['offer'].values()]
    check(not [n for n in {v[0].lower() for v in named.values()} if low.count(n) != 1], 'B no other car of the list has one of these names')
    check(all(m['class'] == m['group'] == 'Unique' and m['unique_of'] == m['base'] and nv.trial(m) == ('aircraft' if m['build'].get('air') else 'untried')
              and m['build']['sure'] is False for m in so.values()), 'B each one: class Unique, a trial (untried)')
    items = {x['id']: x for x in nv.catalog()['items']}
    check(all(items[k]['pk'] == 's' and items[k]['pic'] == m['so_pic'] and items[k]['credit'] == nv.SO_CREDIT
              and items[k]['standout'] for k, m in own.items()), 'B the page gets each one\'s own photo (pic kind s) and its label')
    check(not any(x['pk'] for k, x in items.items() if k not in own), 'B no other car changes its picture')

    print('-- C adds', flush=True)
    saves = sorted((HERE.parent / 'testdata' / 'vehicles').glob('save*.dat'))
    done = 0
    for k, m in sorted(so.items()):
        b = None
        for f in saves:
            data = f.read_bytes()
            try:
                if not any(x['id'] == m['base'] for x in nv.save_cars(data)):
                    new, log = nv.add_phone_cars(data, [k])
                    b = data
                    break
            except money.SaveError:
                continue
        if b is None:
            check(False, 'C %s: a test save takes it' % k)
            continue
        old = {r['key'] for r in nl.records(b)}
        rec = [r for r in nl.records(new) if r['key'] not in old]
        a = log['vehicles'][0] if isinstance(log, dict) else next(x for x in log if isinstance(x, dict) and x.get('vehicles'))['vehicles'][0]
        want = [p for p in m['build']['parts'] if p != nv.OMITTED_PART and p not in PLATE_WORDS]
        check(len(rec) == 1 and rec[0]['parts'] == want and rec[0]['model_hash'] == m['hash'] & M32
              and rec[0]['spec_hash'] == m['build']['spec'], 'C %s: its own parts (less plate words), spec and model' % k)
        st = nv._state(*[money._load(new)[1][money._sec(money._load(new)[0], s)] for s in (money.SEC_INV, nv.SEC_VEH)])
        r = st['row_keys'].index(a['key'])
        cols = st['cols']
        check((cols['preset'][r] & M32) == m['build']['preset'] and cols['bits'][r] == 32,
              'C %s: the row keeps the standout\'s preset, bits 32' % k, (cols['preset'][r], cols['bits'][r]))
        check(a['serial'] and a['serial'] != m['build']['config'] and a['number'] == (((a['key'] >> 16) ^ a['key']) & 0xffff or 1),
              'C %s: a serial and a record number of its own' % k)
        check(nv._own_version(m, st), 'C %s: reads back as owned (this very standout)' % k)
        done += 1
    check(done == 92, 'C all 92 added and read back', done)

    print('-- D pictures', flush=True)
    p = nv.standout_pics()
    check(len(p) == 52 and all(re.fullmatch(r'so_[0-9a-f]{8}_[0-9a-f]{8}', s) for s in p), 'D standout_pics: the 52 stems')
    import app
    check(app.SO_ROUTE.fullmatch('/pic/s/%s.webp' % next(iter(p))) is not None and app.SO_ROUTE.fullmatch('/pic/s/../x.webp') is None
          and app.SO_ROUTE.fullmatch('/pic/s/so_1_2.webp') is None, 'D the route takes only a standout stem')
    print('test_standouts.py: %d/%d passed' % (len(PASSED), len(PASSED) + len(FAILED)))
    return not FAILED


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
