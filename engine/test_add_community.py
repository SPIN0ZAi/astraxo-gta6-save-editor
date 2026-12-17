"""2026-12-11: tools/add_community.py, the tool that adds a shared outfit or car to the ready-made ones every user gets. A plain
script: PASS/FAIL counts, exit 0 only when every check passes. No network, no PS5, no save. Everything is done on a copy in a
temporary folder (--engine), removed at the end; the last check is that the real files are as they were.

  A dry run   says what the code holds and writes nothing
  B outfit    the entry and its picture are added, the old entries keep their place and their bytes, the editor offers it
  C car       the same for a car
  D twice     the same outfit or car again, under any name, is refused; so is an id that is taken
  E later     an outfit without a picture gets one later; a new picture replaces the old one
  F refused   a bad code, name, id or picture; a piece of the other character's; nothing written by any of them
  G tested    a car the owner has tried on his PS5 (no trial any more) gets its picture later and stays a tested car
python -I -B engine/test_add_community.py"""
import hashlib
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, '..', 'tools')
sys.path[:0] = [HERE, TOOLS]
sys.stdout.reconfigure(errors='replace')
try:
    from PIL import Image
    import add_community as T
except ImportError as e:
    print('NOTE skipped: %s (the tool and Pillow are on the owner\'s PC; the tool is not part of the public source)' % e)
    sys.exit(0)
import lookcodes as L  # noqa: E402
import neon_outfits as NO  # noqa: E402
import sharecodes as S  # noqa: E402
import vehiclecode as vc  # noqa: E402

passed = failed = 0


def check(ok, name, info=''):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print('PASS' if ok else 'FAIL', name, '' if ok else str(info)[:700], flush=True)
    return ok


def files(d):
    return {os.path.relpath(os.path.join(dp, f), d).replace('\\', '/'): hashlib.sha256(open(os.path.join(dp, f), 'rb').read()).hexdigest()
            for dp, _, fs in os.walk(d) for f in fs}


RIMS = os.path.join(HERE, 'rims')
PARTS = ('outfits.json', 'shared_builds.json', 'outfits', 'shared')
real = lambda: {k: v for k, v in files(RIMS).items() if k.split('/')[0] in PARTS}
BEFORE = real()
TMP = tempfile.mkdtemp(prefix='add-community-')
try:
    ENG = os.path.join(TMP, 'engine')
    os.makedirs(os.path.join(ENG, 'rims'))
    for x in PARTS:
        (shutil.copytree if os.path.isdir(os.path.join(RIMS, x)) else shutil.copy2)(os.path.join(RIMS, x), os.path.join(ENG, 'rims', x))
    PIC, WIDE, NOPIC = (os.path.join(TMP, x) for x in ('cat.png', 'car.jpg', 'no.png'))
    Image.linear_gradient('L').resize((720, 1378)).convert('RGB').save(PIC)
    Image.linear_gradient('L').resize((1600, 900)).convert('RGB').save(WIDE)
    open(NOPIC, 'wb').write(b'\x89PNG\r\n\x1a\nnot a picture')

    def tool(*a, write=False):
        """(exit code, everything it said, {file: 'new' or 'changed'}) of one call on the copy."""
        said, was = [], files(ENG)
        rc = T.main([*a, '--engine', ENG] + (['--write'] if write else []), say=said.append)
        now = files(ENG)
        return rc, '\n'.join(said), {k: 'new' if k not in was else 'changed' if k in now else 'gone' for k in set(was) | set(now) if was.get(k) != now.get(k)}

    def load(f):
        raw = open(os.path.join(ENG, 'rims', f), 'rb').read()
        return raw, json.loads(raw.decode('utf-8'))

    # two outfits nobody has (three clothes of each body part) and a car (the ready Sanchez less one part word)
    def outfit(nth, skip):
        out, at = [], set()
        for g in NO.garment_catalog(nth):
            s = L.items.ITEMS.get(g['item'] & 0xffffffff)
            if not s or s['l'] != 4 or s.get('cat') in at or s.get('cat') not in ('tops', 'bottoms', 'shoes') or g['item'] in NO.catalog()['story'] or g['item'] in NO.catalog()['watch'] or g['item'] in NO.catalog()['dropped']:
                continue
            if skip:
                skip -= 1
                continue
            at.add(s['cat'])
            out.append(['%08x' % (g['item'] & 0xffffffff), '44e21c90'])
        return L.kits_code(nth, out)['code']
    CAT, TWO = outfit(0, 5), outfit(1, 3)
    car = vc.decode(S.picks()[0]['code'])
    CAR = vc.encode(dict(car, words=car['words'][:-1]))
    OLD = load('outfits.json'), load('shared_builds.json')
    FIRST = len(NO.catalog()['presets']) - len(OLD[0][1]['presets'])

    # ---- A
    rc, t, w = tool('--code', 'look at this\n**%s**' % CAT, '--name', 'Test Cat', '--pic', PIC)
    check(rc == 0 and not w and 'id        lucia_test_cat (outfit %d)' % (FIRST + len(OLD[0][1]['presets'])) in t and 'Nothing was written' in t and '360 x 689' in t and 'LOOK AT THE CUT' not in t, 'A. an outfit: says its id, number, pieces and picture, writes nothing', (rc, t, w))
    rc, t, w = tool('--code', CAR, '--name', 'Test Dirt Bike', '--pic', WIDE)
    check(rc == 0 and not w and 'id        test_dirt_bike' in t and 'car       Sanchez (motorcycle)' in t and '640 x 360' in t, 'A. a car: the same', (rc, t, w))

    # ---- B
    rc, t, w = tool('--code', CAT, '--name', 'Test Cat', '--pic', PIC, write=True)
    raw, d = load('outfits.json')
    e, old = d['presets'][-1], OLD[0]
    check(rc == 0 and w == {'rims/outfits.json': 'changed', 'rims/outfits/lucia_test_cat.webp': 'new'} and d['presets'][:-1] == old[1]['presets'] and {k: v for k, v in d.items() if k != 'presets'} == {k: v for k, v in old[1].items() if k != 'presets'},
          'B. one entry, last, and one picture; every other entry as it was', (rc, t, w))
    head = len(os.path.commonprefix([raw, old[0]]))
    check(raw.endswith(old[0][head:]) and len(raw) > len(old[0]) and json.loads(b'[{' + raw[head:len(raw) - len(old[0]) + head].split(b'{', 1)[1].rsplit(b'}', 1)[0] + b'}]') == [e],
          'B. the file keeps its form, byte for byte: the difference is the new entry alone')
    img = Image.open(os.path.join(ENG, 'rims', 'outfits', 'lucia_test_cat.webp'))
    check((e['id'], e['name'], e['character_index'], e['trial'], e['code'], 'adult' in e, e['pic']) == ('lucia_test_cat', 'Test Cat', 0, True, CAT, False, 'lucia_test_cat') and len(e['kits']) == 3
          and (img.format, img.size) == ('WEBP', (360, 689)) and 'Not tested on a PS5 yet' in e['note'], 'B. the entry: a trial with its code, pieces, picture and a note that says it', e)
    keep = NO._engine_dir
    NO._engine_dir = lambda: ENG
    NO._CAT.clear()
    try:
        i = FIRST + len(d['presets']) - 1
        offered = next((p for p in NO.preset_offer(0) if p['i'] == i), {})
        check(offered.get('name') == 'Test Cat' and L.code(0, 'p%d' % i)['code'] == CAT and [p['i'] for p in NO.catalog()['presets']] == list(range(i + 1)),
              'B. the editor offers it as "Wear now" outfit %d; its share code is the one that came in; no number moved' % i, offered)
        check(not any(o['n'] == 1000 + i for o in NO.named_offer(0)), 'B. a trial is not offered for the game\'s own outfit list')
    finally:
        NO._engine_dir = keep
        NO._CAT.clear()

    # ---- C
    rc, t, w = tool('--code', CAR, '--name', 'Test Dirt Bike', '--pic', WIDE, '--note', 'A bike. Not tested on a PS5 yet.', write=True)
    raw, d = load('shared_builds.json')
    e = d['builds'][-1]
    img = Image.open(os.path.join(ENG, 'rims', 'shared', 'test_dirt_bike.webp'))
    check(rc == 0 and w == {'rims/shared_builds.json': 'changed', 'rims/shared/test_dirt_bike.webp': 'new'} and d['builds'][:-1] == OLD[1][1]['builds'] and (e['id'], e['kind'], e['name'], e['code'], e['trial'], e['note'], img.size)
          == ('test_dirt_bike', 'vehicle', 'Test Dirt Bike', CAR, True, 'A bike. Not tested on a PS5 yet.', (640, 360)), 'C. a car: one entry, last, and one picture', (rc, t, w, e))

    # ---- D
    for what, a, say in (('the same outfit under another name', ('--code', CAT, '--name', 'Another Cat'), 'there already: Test Cat'), ('the same car under another name', ('--code', CAR, '--name', 'Another Bike'), 'there already: Test Dirt Bike'),
                         ('an outfit of ours', ('--code', next(x['code'] for x in OLD[0][1]['presets'] if x['id'] == 'jason_blue_fur_mascot'), '--name', 'Fur'), 'there already'),
                         ('an id that is taken', ('--code', TWO, '--name', 'Blue Fur Mascot'), 'the id jason_blue_fur_mascot is taken')):
        rc, t, w = tool(*a, write=True)
        check(rc == 1 and not w and 'REFUSED' in t and say in t and 'Nothing was written' in t, 'D. %s: refused, nothing written' % what, (rc, t, w))

    # ---- E
    rc, t, w = tool('--code', TWO, '--name', 'Test Two', '--adult', write=True)
    raw1, d1 = load('outfits.json')
    check(rc == 0 and w == {'rims/outfits.json': 'changed'} and 'pic' not in d1['presets'][-1] and d1['presets'][-1]['adult'] is True and '--id jason_test_two --pic' in t, 'E. an outfit without a picture: added, with the line that gives it one later', (rc, t, w))
    rc, t, w = tool('--id', 'jason_test_two', '--pic', WIDE, '--crop', '0,0,470,900', write=True)
    raw2, d2 = load('outfits.json')
    e1, e2 = d1['presets'][-1], d2['presets'][-1]
    pic = open(os.path.join(ENG, 'rims', 'outfits', 'jason_test_two.webp'), 'rb').read()
    check(rc == 0 and w == {'rims/outfits.json': 'changed', 'rims/outfits/jason_test_two.webp': 'new'} and {k: v for k, v in e2.items() if k not in ('pic', 'pic_sha256')} == e1 and e2['pic'] == 'jason_test_two'
          and e2['pic_sha256'] == hashlib.sha256(pic).hexdigest() and d2['presets'][:-1] == d1['presets'][:-1], 'E. its picture later: only the picture is added', (rc, t, w))
    rc, t, w = tool('--id', 'jason_test_two', '--pic', PIC, write=True)
    check(rc == 0 and w == {'rims/outfits.json': 'changed', 'rims/outfits/jason_test_two.webp': 'changed'} and 'it replaces the one that is there' in t, 'E. another picture replaces it', (rc, t, w))

    # ---- G (2026-12-12): a car the owner has tried on his PS5 is no trial any more (the Schutzen, the Gauntlet Hellfire); its
    # picture, sent later, goes in all the same, and the car stays a tested one. The tool refused it: its check wanted a trial.
    path = os.path.join(ENG, 'rims', 'shared_builds.json')
    d0 = T.Data(T.Path(path))
    tested = {k: v for k, v in d0.d['builds'][-1].items() if k not in ('pic', 'pic_sha256')}   # the Test Dirt Bike of C
    tested.update(trial=False, note='A bike. Tested on a PS5.', source=dict(tested['source'], picture='none yet'))
    d0.d['builds'][-1] = tested
    open(path, 'wb').write(d0.bytes())
    img.close()   # C's picture: Windows deletes no file that is still open
    os.remove(os.path.join(ENG, 'rims', 'shared', 'test_dirt_bike.webp'))
    raw0, before = load('shared_builds.json')
    rc, t, w = tool('--id', 'test_dirt_bike', '--pic', WIDE, write=True)
    raw1, d1 = load('shared_builds.json')
    e1 = d1['builds'][-1]
    pic = open(os.path.join(ENG, 'rims', 'shared', 'test_dirt_bike.webp'), 'rb').read() if rc == 0 else b''
    check(rc == 0 and w == {'rims/shared_builds.json': 'changed', 'rims/shared/test_dirt_bike.webp': 'new'}
          and {k: v for k, v in e1.items() if k not in ('pic', 'pic_sha256', 'source')} == {k: v for k, v in tested.items() if k != 'source'}
          and (e1['trial'], e1['note'], e1['pic'], e1['pic_sha256']) == (False, 'A bike. Tested on a PS5.', 'test_dirt_bike', hashlib.sha256(pic).hexdigest())
          and e1['source']['given'] == tested['source']['given'] and 'sent by the owner' in e1['source']['picture'] and d1['builds'][:-1] == before['builds'][:-1],
          'G. a car the owner has tested gets its picture later: added, and it stays a tested car', (rc, t, w))

    # ---- F
    new = outfit(0, 9)
    vest = L.kits_code('lucia', [['aa9decef', '44e21c90']])['code']
    for what, a, say in (('a wrong character in the code', ('--code', new[:-3] + ('A' if new[-3] != 'A' else 'B') + new[-2:], '--name', 'X'), 'a character of the code is wrong'),
                         ('a text without a code', ('--code', 'hello', '--name', 'X'), 'no share code'), ('no name', ('--code', new), '--name'), ('an empty name', ('--code', new, '--name', '  '), 'the name is empty'),
                         ('a name of 61 characters', ('--code', new, '--name', 'x' * 61), '61 characters'), ('a name with a tag', ('--code', new, '--name', '<b>x'), 'not plain text'),
                         ('an id of another kind', ('--code', new, '--name', 'X', '--id', '../x'), 'an id is made of'), ('an id without the character', ('--code', new, '--name', 'X', '--id', 'cat'), 'starts with lucia_'),
                         ('a file that is no picture', ('--code', new, '--name', 'X', '--pic', NOPIC), 'is not a picture'), ('a file that is not there', ('--code', new, '--name', 'X', '--pic', os.path.join(TMP, 'none.png')), 'there is no file'),
                         ('a cut outside the picture', ('--code', new, '--name', 'X', '--pic', PIC, '--crop', '0,0,9000,10'), 'not a part of this picture'), ('--adult for a car', ('--code', CAR, '--name', 'X', '--adult'), 'is for outfits'),
                         ('a piece made for the other body', ('--code', L.kits_code('lucia', [['6df7e091', '44e21c90']])['code'], '--name', 'X'), 'is a piece of Jason'),
                         ('a picture for nobody', ('--id', 'lucia_nobody', '--pic', PIC), 'no outfit or car of ours')):
        rc, t, w = tool(*a, write=True)
        check(rc == 1 and not w and 'REFUSED' in t and say in t, 'F. %s: refused, nothing written' % what, (rc, t, w))
    rc, t, w = tool('--code', vest, '--name', 'Vest only')
    check(rc == 0 and not w and 'CAREFUL: who does not own it may not see the outfit' in t, 'F. body armour: said, as the game can hide that outfit', t)
finally:
    shutil.rmtree(TMP, ignore_errors=True)
check(real() == BEFORE, 'the real lists and pictures are as they were')
print('%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
