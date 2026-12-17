"""0.8.9 Trial: share codes (engine/sharecodes.py, engine/vehiclecode.py, engine/sgx/outfitshare.py 1.56.0; Save Garage by
NotHGM, GPL-3.0). A plain script: PASS/FAIL counts, exit 0 only when every check passes. No network, no PS5: the real
saves on this PC are read into memory only (the glob of engine/test_car_looks.py); the HTTP checks use one OS-chosen
127.0.0.1 port and a temporary folder that is removed at the end.

  A decode      the owner's three codes (2026-12-10) decode to the expected car / outfit and encode back to the same text
  B refusals    empty, too long, wrong prefix, the other kind of code, a flipped character, another version, cut-off codes,
                forged bodies with a right checksum, random mutations (fixed seed): only the known error codes, fast;
                a tracker, an edition car, a held-back model: read, but no pick; a code in chat markup: read
  C saves       every car the reader reads: car_code, then decode gives the same car; every outfit slot: outfit_code, then
                decode gives the same kits, label and flag
  D paste       read() of both vehicle codes, its pick through the phone-list writer (its own verify), nothing on disk
  E preset      the Blue Fur Mascot preset (rims/outfits.json) written by the preset path, undo byte for byte
  F routes      /api/share_* and /pic/share/<stem>.webp (a wrong stem or a changed picture: 404)
  G Save Garage cross-check with Save Garage 1.56.0's own vehicleshare (only when SAVE_GARAGE_ENGINE names its engine
                folder; else SKIPPED, also in the last line): the codes, and its import's verdict on them

python -I engine/test_share_codes.py
SAVE_GARAGE_ENGINE=<Save Garage 1.56.0>/engine python -I engine/test_share_codes.py     with the cross-check"""
import base64, glob, hashlib, json, os, random, re, shutil, struct, subprocess, sys, tempfile, threading, time, zlib
import urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(errors='replace')
import money  # noqa: E402
import neon_outfits as NO  # noqa: E402
import neon_vehicles as nv  # noqa: E402
import build_kind  # noqa: E402
import sharecodes as S  # noqa: E402
import vehiclecode as vc  # noqa: E402
from sgx import featurelib as fl  # noqa: E402
from sgx import garage as g  # noqa: E402
from sgx import garagemods as gm  # noqa: E402
from sgx import outfiteditor as OE  # noqa: E402
from sgx import outfitshare as osh  # noqa: E402

passed = failed = 0
T0 = time.time()


def check(ok, name, info=''):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print('PASS' if ok else 'FAIL', name, '' if ok else str(info)[:400], flush=True)
    return ok


def code_of(fn, *a):
    """The FeatureError code fn raises, 'ok' when it returns, or 'EXC <type>' for any other exception."""
    try:
        fn(*a)
        return 'ok'
    except fl.FeatureError as e:
        return str(e)
    except Exception as e:  # noqa: BLE001 - that is what is tested
        return 'EXC %s' % type(e).__name__


def _sha(car):
    return hashlib.sha256(json.dumps(car, sort_keys=True).encode()).hexdigest()


# The owner's three codes (2026-12-10), read from the data files that carry them and pinned by their sha256
_SB = json.load(open(os.path.join(HERE, 'rims', 'shared_builds.json'), encoding='utf-8'))['builds']
BIKE = next(x['code'] for x in _SB if x['id'] == 'energy_drink_sanchez')
CAR = next(x['code'] for x in _SB if x['id'] == 'noose_comet')
OUTFIT = next(x['code'] for x in json.load(open(os.path.join(HERE, 'rims', 'outfits.json'), encoding='utf-8'))['presets']
              if x['id'] == 'jason_blue_fur_mascot')
CODE_SHA = ('06b95490b202aa61fbfa2089dd82d1d158edfd9bf4a3b543852a57ce7f131ffe', '3a9376821afacd77e20fb183fc010d88834c3c4f268ccf8bea7f7666be27ed0d', '904e28613e4a9443f8a42dd00f79360edb719408db6f359dcbf4053d2cd7a86c')
OUTFIT_KITS = [[x, '44e21c90'] for x in ('6324c736', '8580b9d6', '37d14207', '8459f6c8', '5e478c3c', 'ecd49679', 'f8d36144', 'e97fe5f6')]
# Save Garage 1.56.0's own decode of the two vehicle codes (sha256 of the car dict as JSON, sorted keys)
BIKE_SHA = 'f6ad94db9476d196952008427dac42795007b2bab2c4b18d812c6e748787e109'
CAR_SHA = '2268e7a0367465c8eca40266cd1058d881920cf1729d3ef602e9bf5e1c1623e6'
VC_ERR = set(vc.ERRORS)
OSH_ERR = {'share_empty', 'share_too_long', 'share_not_code', 'share_version', 'share_checksum', 'share_bad_code'}
READ_ERR = set(S.ERRORS)

# ---------------------------------------------------------------------------------------------------------------- A
print('A. the three codes', flush=True)
check(tuple(hashlib.sha256(x.encode()).hexdigest() for x in (BIKE, CAR, OUTFIT)) == CODE_SHA, 'A. the data files carry the owner\'s three codes unchanged')
cb, cc = vc.decode(BIKE), vc.decode(CAR)
check(cb['model'] == '2ef89e46' and cb['preset'] == '00000000' and cb['name'] == ['00000000', '00000000']
      and cb['plate'] == 'BOB  RU\x00' and len(cb['words']) == 122 and len(cb['rows']) == 6 and _sha(cb) == BIKE_SHA,
      'A. bike: Sanchez 2ef89e46, no preset or name, the placeholder plate, 122 words, 6 rows, as Save Garage decodes it')
check(vc.base_key(BIKE) == (3, 0xcd340ca1, 0x5f5e) and vc.code_base(BIKE) == 'build', 'A. bike: written against build cd340ca1 (fingerprint 5f5e)')
check(cc['model'] == 'c189e231' and cc['plate'] == '447  07G' and len(cc['words']) == 204 and len(cc['rows']) == 3 and _sha(cc) == CAR_SHA,
      "A. car: '88 Comet c189e231, plate 447  07G, 204 words, 3 rows, as Save Garage decodes it")
check(vc.base_key(CAR) == (3, 0x8dd6ff61, 0x624c), 'A. car: written against look 8dd6ff61 (fingerprint 624c)')
check(vc.encode(cb) == BIKE and vc.encode(cc) == CAR, 'A. both encode back to exactly the same text')
check(nv._model_id(0x2ef89e46) == 'sanchez' and nv._model_id(0xc189e231) == 'cometretro', 'A. both models are in our catalog')
o = osh.decode(OUTFIT)
check(o == {'character': 'jason', 'label': 'cbe62f7c', 'flag': 0, 'kits': OUTFIT_KITS}, 'A. outfit: Jason, label cbe62f7c, flag 0, the 8 kits', o)
# 2026-12-11: engine/sgx is Save Garage 1.57.0, whose encode writes the short SG2 code; its encode_sg1 writes the SG1 code
# of 1.52.0 to 1.56.0, which the codes we hand out stay (engine/sharecodes.py, engine/lookcodes.py)
_o2 = osh.encode('jason', o['kits'], o['label'], o['flag'])
check(osh.encode_sg1('jason', o['kits'], o['label'], o['flag']) == OUTFIT and _o2.startswith('SG2-J-') and osh.decode(_o2) == o,
      'A. outfit: encodes back to the same text (SG1); Save Garage 1.57.0\'s own encode writes SG2, which reads back the same', _o2)
rb, rc, ro = S.read(BIKE), S.read(CAR), S.read(OUTFIT)
check(rb['kind'] == 'vehicle' and rb['id'] == 'sanchez' and rb['n'] == 122 and rb['rows'] == 6 and rb['placeholder'] and rb['plate'] is None
      and rb['pick'] == 'sanchez|x=' + ''.join(cb['words']) and rb['notCarried'] == {'rows': 6, 'plate': True, 'plateWords': 1, 'name': False, 'preset': False}
      and [w for w in cb['words'] if int(w, 16) in nv.PLATE_TEXT_WORDS] == ['0ae1da74']
      and rb['trial'] is True and rb['code'] == BIKE,
      'A. read(bike): the pick, 6 rows not carried, no plate bytes but 1 plate text word (0ae1da74): its plate is not carried', rb)
check(rc['kind'] == 'vehicle' and rc['id'] == 'cometretro' and rc['n'] == 204 and rc['plate'] == '447  07G'
      and rc['notCarried'] == {'rows': 3, 'plate': True, 'plateWords': 0, 'name': False, 'preset': False} and rc['pick'] == 'cometretro|x=' + ''.join(cc['words'])
      and nv.look_parts(rc['parts']) == [int(w, 16) for w in cc['words']], 'A. read(car): the pick, its plate and 3 rows not carried', rc)
check(ro['kind'] == 'outfit' and ro['who'] == 'jason' and ro['nth'] == 1 and ro['label'] == 'cbe62f7c' and ro['flag'] == 0
      and [[k['item'], k['state']] for k in ro['kits']] == OUTFIT_KITS and ro['target'] == {'kits': OUTFIT_KITS, 'label': 'cbe62f7c', 'flag': 0}
      and ro['unknown'] == 3 and [k['item'] for k in ro['kits'] if not k['known']] == ['5e478c3c', 'f8d36144', 'e97fe5f6'],
      'A. read(outfit): kits, the Outfit editor target, the 3 pieces in no list', ro)
# 2026-12-11: Save Garage's own verdict on the two cars (read()'s saveGarage). Its import refuses the Comet: four of its
# parts are body parts of another model (share_wrong_part, the first of them ea9e88a1); the bike passes. The verdict comes
# from its vehicleshare when engine/sgx carries one (its 1.56.0 and later), else it is None. The file decides here, not
# the import: a vehicleshare.py that does not load, or that fails on these cars, must fail this check. Part G asks Save
# Garage 1.56.0 itself
SG_BIKE, SG_CAR = {'refused': None, 'detail': None}, {'refused': 'share_wrong_part', 'detail': 'ea9e88a1'}
SG_HERE = os.path.isfile(os.path.join(HERE, 'sgx', 'vehicleshare.py'))
check((rb['saveGarage'], rc['saveGarage']) == ((SG_BIKE, SG_CAR) if SG_HERE else (None, None)) and 'saveGarage' not in ro
      and rb['pick'] and rc['pick'] and rb['pickWhy'] is None and rc['pickWhy'] is None,
      'A. saveGarage: ' + ('Save Garage\'s own verdict (the bike passes, the Comet has a part of another car); both keep their pick' if SG_HERE
                           else 'None for both cars, this engine/sgx has no vehicleshare (part G asks Save Garage itself)'),
      (rb['saveGarage'], rc['saveGarage']))
# 2026-12-11 (the lead's review of 80edcfd, F1): the parts check of a pasted car (read()'s partsCheck; part B forges codes).
# The bike passes. The Comet holds four body parts Save Garage's lists know for other cars only: any other code like that
# gets no pick, the Comet keeps its own because it is a ready build of ours (the lead: "leave it as it is for now").
# 'merged' (2026-12-12, MERGED CARS): since 1.2.7 on in every build (MERGED_USERS True): the Comet's four count as merged,
# and 'others' names them
_pb, _pc = rb['partsCheck'], rc['partsCheck']
check((_pb['n'], _pb['wrong'], _pb['merged'], _pb['refused'], _pb['detail'], _pb['ready']) == (121, 0, 0, None, None, True)
      and _pb['tied'] >= 60 and _pb['unknown'] <= 24
      and (_pc['n'], _pc['wrong'], _pc['merged'], _pc['refused'], _pc['detail'], _pc['ready']) == (204, 4, 4, None, 'ea9e88a1', True)
      and [o['word'] for o in _pc['others']][:1] == ['ea9e88a1'] and len(_pc['others']) == 4 and _pb['others'] == []
      and _pc['tied'] >= 60 and (_pb['wrongSg'], _pc['wrongSg']) == (0, 4) and _pb['only'] >= 1 and _pc['only'] >= 1
      and set(_pb) == set(_pc) == {'n', 'tied', 'only', 'unknown', 'wrong', 'wrongSg', 'merged', 'refused', 'detail', 'ready', 'others'}
      and S.merged_on() and S.MERGED_USERS is True
      and rc['pick'] and rc['pickWhy'] is None,
      'A. partsCheck: the bike passes (121 words, %d tied to the Sanchez, %d in no table); the Comet has 4 body parts of another car '
      '(the first: ea9e88a1) and keeps its pick as a ready build of ours' % (_pb['tied'], _pb['unknown']), (_pb, _pc))


class _FakeVS:
    """Stands in for Save Garage's vehicleshare: catalogue_check passes, or raises what it is given."""

    def __init__(self, exc=None):
        self.exc, self.seen = exc, []

    def catalogue_check(self, car):
        self.seen.append(json.loads(json.dumps(car)))
        if self.exc is not None:
            raise self.exc
        return {'model': car['model']}


_f0, _f1 = _FakeVS(), _FakeVS(fl.FeatureError('share_wrong_part', 'ea9e88a1'))
check(S._sg_verdict(cc, _f0) == SG_BIKE and S._sg_verdict(cc, _f1) == SG_CAR and _f0.seen == [cc] == _f1.seen and cc == vc.decode(CAR),
      'A. _sg_verdict: a car that passes, a refusal with its detail; the check gets the decoded car and does not change it')
check(S._sg_verdict(cb, _FakeVS(fl.FeatureError('share_tracker'))) == {'refused': 'share_tracker', 'detail': None}
      and S._sg_verdict(cb, _FakeVS(fl.FeatureError('x' * 90, 'y' * 90))) == {'refused': 'x' * 40, 'detail': 'y' * 60}
      and S._sg_verdict(cb, _FakeVS(fl.FeatureError('share_foreign_row', 5))) == {'refused': 'share_foreign_row', 'detail': '5'},
      'A. _sg_verdict: a refusal without a detail, a long one (cut to 40 and 60 characters), a detail that is no text')


def _verdict(car, vs):
    try:
        return S._sg_verdict(car, vs)
    except Exception as e:  # noqa: BLE001 - that is what is tested
        return 'EXC %s' % type(e).__name__


_vf = [_verdict(cb, _FakeVS(e)) for e in (KeyError('model'), RecursionError(), ValueError('x'), MemoryError())]
check(_vf == [None] * 4, 'A. _sg_verdict: their check failing on a stranger\'s car is "not known" (None), never a traceback and never a refusal', _vf)
# second review 2026-12-11: a Save Garage module that is there but does not load (any error, not only "not there") is
# "not known" too, and it is asked once. Else every car code would be read as share_bad_code, on every read


class _NoLoad:
    asked = 0

    @classmethod
    def find_spec(cls, name, path=None, target=None):
        if name == 'sgx.vehicleshare':
            cls.asked += 1
            raise RuntimeError('their module does not load')
        return None


_sgx = sys.modules['sgx']
_kept = (S._SG[:], sys.modules.pop('sgx.vehicleshare', None), _sgx.__dict__.pop('vehicleshare', None))
S._SG[:] = []
sys.meta_path.insert(0, _NoLoad)
try:
    _nl = ([_verdict(cb, None), _verdict(cb, None)], S._SG[:], _NoLoad.asked)
finally:
    sys.meta_path.remove(_NoLoad)
    S._SG[:] = _kept[0]
    if _kept[1] is not None:
        sys.modules['sgx.vehicleshare'] = _kept[1]
    if _kept[2] is not None:
        _sgx.vehicleshare = _kept[2]
check(_nl == ([None, None], [None], 1),
      'A. _sg_verdict: a Save Garage module that does not load is "not known" (None) and is asked once, never a traceback', _nl)
# read() carries the verdict as it is. The ready Comet, which Save Garage refuses for a part of another car, keeps its pick
# (the owner asked for the Comet; the page says what Save Garage says). 2026-12-11: only as a ready build of ours; part B
# has the same refusal on a code that is not one
_keep = list(S._SG)
try:
    S._SG[:] = [_f1]
    _r1 = S.read(CAR)
    S._SG[:] = [_FakeVS(KeyError('x'))]
    try:
        _r0 = S.read(CAR)
    except Exception as _e:  # noqa: BLE001 - that is what is tested
        _r0 = {'saveGarage': 'EXC %s' % _e, 'pick': None}
finally:
    S._SG[:] = _keep
check(_r1['saveGarage'] == SG_CAR and _r1['pick'] == rc['pick'] and _r1['pickWhy'] is None and _r0['saveGarage'] is None
      and _r0['pick'] == rc['pick'] and {k: v for k, v in _r1.items() if k != 'saveGarage'} == {k: v for k, v in rc.items() if k != 'saveGarage'}
      and len(_keep) == 1 and S._SG == _keep and S.read(CAR) == rc,
      'A. read(): the verdict is carried as it is; the ready Comet, which Save Garage refuses for a part of another car, keeps its pick')
# the demo's fixed answers (ui/mock.js, SaveDemoShare) are what the engine reads from the same codes. Compared: every field
# that does not come from a name list (car and piece names change with the lists; the rest cannot). 2026-12-11: the demo
# said the bike's plate is carried over when the engine no longer did
_mock = open(os.path.join(HERE, '..', 'ui', 'mock.js'), encoding='utf-8').read()


def _demo(const):
    m = re.search(r'^  const %s = (\{.*\});\r?$' % const, _mock, re.M)
    return json.loads(m.group(1)) if m else None


def _plain(a):
    x = {k: v for k, v in a.items() if k not in ('name', 'game', 'class', 'labelName', 'kits', 'unknown', 'saveGarage', 'partsCheck')}
    if 'kits' in a:
        x['kits'] = [[k['item'], k['state']] for k in a['kits']]
    return json.loads(json.dumps(x))


for _const, _r in (('SANCHEZ', rb), ('COMET', rc), ('MASCOT', ro)):
    _d = _demo(_const)
    check(_d is not None and _plain(_d) == _plain(_r), 'A. the demo answer %s in ui/mock.js is what the engine reads from that code' % _const,
          None if _d is None else sorted(k for k in set(_plain(_d)) | set(_plain(_r)) if _plain(_d).get(k) != _plain(_r).get(k)))
# saveGarage in the demo: what Save Garage 1.56.0 says about the two cars (the engine's own answer when engine/sgx has its
# vehicleshare, checked above; part G asks Save Garage itself). The outfit has none
check((_demo('SANCHEZ') or {}).get('saveGarage') == SG_BIKE and (_demo('COMET') or {}).get('saveGarage') == SG_CAR
      and 'saveGarage' not in (_demo('MASCOT') or {'saveGarage': 0}),
      'A. the demo answers in ui/mock.js carry Save Garage 1.56.0\'s verdict on the two cars',
      [(_demo(c) or {}).get('saveGarage') for c in ('SANCHEZ', 'COMET')])
# partsCheck in the demo (2026-12-11): the counts tied and unknown come from the part lists and change with them, like the
# names; the rest is fixed and compared
_pk = lambda a: {k: (a or {}).get(k, '-') for k in ('n', 'wrong', 'wrongSg', 'merged', 'refused', 'detail', 'ready')}   # noqa: E731
check(_pk((_demo('SANCHEZ') or {}).get('partsCheck')) == _pk(rb['partsCheck']) and _pk((_demo('COMET') or {}).get('partsCheck')) == _pk(rc['partsCheck'])
      and set((_demo('SANCHEZ') or {}).get('partsCheck') or ()) == set((_demo('COMET') or {}).get('partsCheck') or ()) == set(rb['partsCheck'])
      and 'partsCheck' not in (_demo('MASCOT') or {'partsCheck': 0}) and 'partsCheck' not in ro,
      'A. the demo answers in ui/mock.js carry the parts check of the two cars (words, parts of another car, the reason, ready)',
      [(_demo(c) or {}).get('partsCheck') for c in ('SANCHEZ', 'COMET')])
# review 2026-12-11: the demo also holds hand copies of the note and source of the two ready builds it shows. A car added
# later (tools/add_community.py) is not in the demo and needs no copy there
_two = [b for b in _SB if b['id'] in ('energy_drink_sanchez', 'noose_comet')]
check(_demo('NOTE') == {b['id']: b['note'] for b in _two} and _demo('SOURCE') == {b['id']: b['source'] for b in _two} and len(_two) == 2,
      'A. the demo\'s copies of its two ready builds\' notes and sources (ui/mock.js NOTE, SOURCE) are the data file\'s',
      [k for k in ('NOTE', 'SOURCE') if _demo(k) != {b['id']: b[k.lower()] for b in _two}])
# the piece names are for display only (engine/test_garment_names.py pins who may read them): with no names at all, and
# with other names, the same codes give the same kits, the same Outfit editor target and the same picks
_names_fn, _other_name = money.garment_names, '<b>other</b> "name"'
try:
    money.garment_names = lambda: {}
    n0 = (S.read(BIKE), S.read(CAR), S.read(OUTFIT))
    money.garment_names = lambda: {k['item']: _other_name for k in ro['kits']}
    n1 = (S.read(BIKE), S.read(CAR), S.read(OUTFIT))
finally:
    money.garment_names = _names_fn


def _no_names(a):
    return {**{k: v for k, v in a.items() if k not in ('kits', 'unknown')},
            'kits': [{k: v for k, v in x.items() if k not in ('name', 'src', 'known')} for x in a['kits']]}


check(n0[:2] == (rb, rc) == n1[:2] and _no_names(n0[2]) == _no_names(ro) == _no_names(n1[2])
      and all(k['name'] == _other_name and k['src'] == 'game' for k in n1[2]['kits'])
      and not any(k['src'] == 'game' for k in n0[2]['kits']) and money.garment_names is _names_fn and S.read(OUTFIT) == ro,
      'A. piece names are display only: no names, or other names, give the same kits, target and picks',
      [(k['item'], k['name'], k['src']) for k in n0[2]['kits']])

# ---------------------------------------------------------------------------------------------------------------- B
print('B. refusals', flush=True)
check(code_of(vc.decode, '') == 'share_empty' and code_of(vc.decode, ' \n\t ') == 'share_empty' and code_of(vc.decode, None) == 'share_empty',
      'B. empty -> share_empty')
check(code_of(vc.decode, 'A' * 40000) == 'share_too_long' and code_of(vc.decode, 'SGV1-' + 'A' * 8000) == 'share_too_long'
      and code_of(S.read, 'x' * (S.MAX_TEXT + 1)) == 'share_too_long', 'B. too long -> share_too_long (before any work)')
check(code_of(vc.decode, 'XYZ1-' + BIKE[5:]) == 'share_not_code' and code_of(vc.decode, 'hello') == 'share_not_code'
      and code_of(S.read, 'hello there') == 'share_not_code', 'B. wrong prefix -> share_not_code')
check(code_of(vc.decode, OUTFIT) == 'share_outfit_code' and code_of(osh.decode, BIKE) == 'share_not_code',
      'B. an outfit code as a vehicle -> share_outfit_code; a vehicle code as an outfit -> share_not_code')
# 2026-12-11: Save Garage 1.57.0 reads SG2 outfit codes too, so SG3 is the outfit version it does not know; an SG1 body
# behind the SG2 head fails SG2's own checksum
check(code_of(vc.decode, 'SGV2-' + BIKE[5:]) == 'share_version' and code_of(S.read, 'SGV9-' + CAR[5:]) == 'share_version'
      and code_of(osh.decode, 'SG3-J-' + OUTFIT[6:]) == 'share_version' and code_of(S.read, 'SG3-J-' + OUTFIT[6:]) == 'share_version'
      and code_of(osh.decode, 'SG2-J-' + OUTFIT[6:]) == 'share_checksum', 'B. another version -> share_version')
flip = lambda c, i: c[:i] + ('A' if c[i] != 'A' else 'B') + c[i + 1:]
check(all(code_of(vc.decode, flip(c, i)) == 'share_checksum' for c in (BIKE, CAR) for i in range(5, len(c), 3)),
      'B. a flipped character anywhere -> share_checksum')
cut = [code_of(vc.decode, c[:k]) for c in (BIKE, CAR) for k in range(0, len(c))]
check(set(cut) <= VC_ERR and 'share_checksum' in cut, 'B. every cut-off code: a known refusal', sorted(set(cut)))


def forge(body, prefix=b'SGV1', head='SGV1-'):
    return head + base64.urlsafe_b64encode(body + struct.pack('>I', zlib.crc32(prefix + body) & 0xffffffff)).decode().rstrip('=')


def body_of(code):
    d = code.split('-', 1)[1] if code.startswith('SGV') else code.split('-', 2)[2]
    return base64.urlsafe_b64decode(d + '=' * (-len(d) % 4))[:-4]


bb, cbody = body_of(BIKE), body_of(CAR)
check(forge(bb) == BIKE and forge(cbody) == CAR, 'B. the test forges a code as the encoder writes it')
check(code_of(vc.decode, forge(bb[:-3])) == 'share_bad_code' and code_of(vc.decode, forge(bb + b'\x00\x00')) == 'share_bad_code',
      'B. a body cut short or with bytes left over (checksum right) -> share_bad_code')
check(code_of(vc.decode, forge(b'\x12\x34\x56\x78' + bb[4:])) == 'share_unknown_model', 'B. a model Save Garage does not know -> share_unknown_model')
x = bytearray(bb)     # bits: model 32, preset 1, name 1, plate kind 2, base kind 2, key 32, then the fingerprint 16 (bits 70-85)
x[9] ^= 0x01
check(code_of(vc.decode, forge(bytes(x))) == 'share_base_changed', 'B. a changed fingerprint -> share_base_changed', code_of(vc.decode, forge(bytes(x))))
chat = 'my bike: **' + BIKE[:31] + '\n' + BIKE[31:] + '** enjoy!'
check(S.read(chat)['id'] == 'sanchez' and S.read('`' + CAR + '`.')['id'] == 'cometretro'
      and S.read('Blue Fur Mascot\nCode: ' + OUTFIT + ' thanks')['who'] == 'jason'
      and S.read(CAR.replace('-', '–', 1).replace('W', '​W', 1))['id'] == 'cometretro',
      'B. codes pasted from a chat (markdown, line breaks, words after, a phone dash, an invisible character) read')

rnd = random.Random(20261210)
ALPH = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_ \n.*`'


def mutate(c):
    k = rnd.randrange(7)
    i = rnd.randrange(len(c))
    if k == 0:
        return c[:i] + rnd.choice(ALPH) + c[i + 1:]
    if k == 1:
        return c[:i] + c[i + 1:]
    if k == 2:
        return c[:i] + rnd.choice(ALPH) + c[i:]
    if k == 3:
        return c[:i]
    if k == 4:
        j = rnd.randrange(len(c))
        return c[:min(i, j)] + c[max(i, j):] + c[min(i, j):max(i, j)]
    if k == 5:
        return c + ''.join(rnd.choice(ALPH) for _ in range(rnd.randrange(1, 40)))
    return ''.join(rnd.choice(ALPH) for _ in range(rnd.randrange(0, 200)))


def mutate_body(b):
    x = bytearray(b)
    k = rnd.randrange(4)
    if k == 0 or not x:
        for _ in range(rnd.randrange(1, 9)):
            if x:
                x[rnd.randrange(len(x))] ^= 1 << rnd.randrange(8)
    elif k == 1:
        x = x[:rnd.randrange(len(x))]
    elif k == 2:
        x += bytes(rnd.randrange(256) for _ in range(rnd.randrange(1, 20)))
    else:
        i = rnd.randrange(len(x))
        x[i:] = bytes(rnd.randrange(256) for _ in range(len(x) - i))
    return bytes(x)


t = time.time()
bad, n = {}, 0
for _ in range(10000):
    c = mutate(rnd.choice((BIKE, CAR)))
    r = code_of(vc.decode, c)
    n += 1
    if r != 'ok' and r not in VC_ERR:
        bad.setdefault(r, c)
for _ in range(6000):
    c = forge(mutate_body(rnd.choice((bb, cbody))))
    r = code_of(vc.decode, c)
    n += 1
    if r != 'ok' and r not in VC_ERR:
        bad.setdefault(r, c)
ob = body_of(OUTFIT)
for _ in range(3000):
    c = mutate(OUTFIT) if rnd.random() < 0.5 else forge(mutate_body(ob), b'SG1J', 'SG1-J-')
    r = code_of(osh.decode, c)
    n += 1
    if r != 'ok' and r not in OSH_ERR:
        bad.setdefault(r, c)
for _ in range(2000):
    c = rnd.choice((mutate(rnd.choice((BIKE, CAR, OUTFIT))), forge(mutate_body(rnd.choice((bb, cbody)))),
                    'hi ' + mutate(rnd.choice((BIKE, OUTFIT))) + ' ok'))
    r = code_of(S.read, c)
    n += 1
    if r != 'ok' and r not in READ_ERR:
        bad.setdefault(r, c)
el = time.time() - t
check(n >= 20000 and not bad, 'B. %d random mutations (seed 20261210): only the known error codes, never another exception' % n, bad)
check(el < 60, 'B. the mutations run fast (%.1f s)' % el)
t = time.time()
slow = ['SGV1-' + ' '.join('a' * 1 for _ in range(15000)), 'SG1-J-' + ' a' * 15000, 'SGV1-' + 'A' * 7990 + ' x' * 10000]
codes = [code_of(S.read, x) for x in slow]
check(set(codes) <= READ_ERR and time.time() - t < 10, 'B. long texts of many pieces: refused quickly (%.1f s)' % (time.time() - t), codes)
# second review 2026-12-11: a long run of underscores with no code head after it. LEAD tried every underscore of the run
# as a start (quadratic): 4.5 s for 32,000 of them, with the whole editor waiting. Now a run is tried from its first only
under = ['_' * 32000, ('_' * 100 + 'x') * 300, '_' * 31990 + 'SG1', '_' * 31000 + 'SGV1 x', 'a' + '_' * 31990 + ' SG1-']
t = time.time()
codes = [code_of(S.read, x) for x in under]
el = time.time() - t
check(set(codes) <= READ_ERR and el < 2, 'B. long runs of underscores with no code after them: refused quickly (%.2f s)' % el, codes)
# review 2026-12-11: a stranger's code with Save Garage's non-spawnable marker word (vc.MARKER) or a tracker word gets no
# pick (the phone-list writer would write the marker into the new car; Save Garage's import refuses both: share_tracker)
_tw = sorted(g.TRACKER_WORDS)[0]
_rx = [S.read(vc.encode(dict(cb, words=cb['words'] + [_h]))) for _h in ('%08x' % vc.MARKER, '%08x' % _tw)]
check([(x['pick'], x['pickWhy']) for x in _rx] == [(None, 'share_tracker')] * 2 and all(x['kind'] == 'vehicle' and x['n'] == 123 for x in _rx),
      'B. a code with the marker word 41c9fac3 or a tracker word: read, but no pick (pickWhy share_tracker)', [(x['pick'] and x['pick'][:20], x['pickWhy']) for x in _rx])
TRACKED = [x['code'] for x in _rx]
# review 2026-12-11: a code whose words are all plate text words. The phone-list writer leaves those words out (a new car
# gets a plate of its own), so its pick would add a car record with no parts at all, which no other pick can do: read, but
# no pick. A real car's parts next to them keep the pick, and the writer then writes those parts alone (part D writes the
# real codes). 2026-12-11: ONE real part next to them is no car of that model either (the parts check, share_not_this_car)
_pw = ['%08x' % w for w in sorted(nv.PLATE_TEXT_WORDS)[:2]]
_po, _p1 = S.read(vc.encode(dict(cc, words=_pw, rows=[]))), S.read(vc.encode(dict(cc, words=_pw + [cc['words'][0]], rows=[])))
_p2 = S.read(vc.encode(dict(cb, words=_pw + cb['words'], rows=[])))               # the two plate words, then the whole real bike
_bw = [w for w in cb['words'] if int(w, 16) not in nv.PLATE_TEXT_WORDS]
check(len(_pw) == 2 and (_po['pick'], _po['pickWhy'], _po['n'], _po['notCarried']['plateWords'], _po['id']) == (None, 'look_refused', 2, 2, 'cometretro')
      and nv._no_plate_words(nv.look_parts(_po['parts'])) == []
      and (_p1['pick'], _p1['pickWhy'], _p1['notCarried']['plateWords']) == (None, 'share_not_this_car', 2)
      and nv._no_plate_words(nv.look_parts(_p1['parts'])) == [int(cc['words'][0], 16)]
      and (_p2['pick'], _p2['pickWhy'], _p2['notCarried']['plateWords']) == ('sanchez|x=' + ''.join(_pw + cb['words']), None, 3)
      and nv._no_plate_words(nv.look_parts(_p2['parts'])) == [int(w, 16) for w in _bw] and len(_bw) == 121,
      'B. a code whose words are all plate text words (its pick would add a car with no parts): read, but no pick (look_refused); '
      'one real part next to them is no car either (share_not_this_car); a whole real car next to them keeps the pick, and its '
      'parts alone are what is written', (_po['pick'], _po['pickWhy'], _p1['pickWhy'], _p2['pick'] and _p2['pick'][:30], _p2['pickWhy']))
# 2026-12-11: a car of a game edition, or a held-back model. Save Garage's import refuses both, and no tool makes such a
# code (car_code refuses them, like Save Garage's export), so one that arrives is hand-made: read, but no pick. An edition
# model this editor does not list is share_unknown_model like any other
EDITION = [vc.encode(dict(cb, model='%08x' % _mh)) for _mh in sorted(g.EDITIONS)]
_er = []
for _c in EDITION:
    try:
        _x = S.read(_c)
        _er.append((_x['id'], _x['pick'], _x['pickWhy'], _x['kind'], _x['n']))
    except fl.FeatureError as _e:
        _er.append((None, None, str(_e), 'vehicle', 122))
# 1.2.7 (Save Garage a3a4db66, #425): the '90 Elegy shares its model with the GTA+ Elegy; a code is the GTA+ one only when
# the edition's kit is among its rows. So the Elegy code here (the bike's parts on it) is no edition car, and gets no pick for
# its parts (share_not_this_car); with the kit row it is refused as the edition car
_el = g.J('elegy') & 0xffffffff
_kit = g.EDITIONS[_el]['kit'] & 0xffffffff
_ek = S.read(vc.encode(dict(cb, model='%08x' % _el, rows=cb['rows'] + [['%08x' % _kit, '%08x' % (g.J('slotid_vmod_elegy_base_kits') & 0xffffffff), True, 1]])))
check(len(EDITION) >= 3 and all(x[1:] in ((None, 'share_edition_car', 'vehicle', 122), (None, 'share_unknown_model', 'vehicle', 122)) for x in _er if x[0] != 'elegy')
      and {'dominatorbuggy', 'stanier55'} <= {x[0] for x in _er if x[2] == 'share_edition_car'}
      and [x[1:3] for x in _er if x[0] == 'elegy'] == [(None, 'share_not_this_car')]
      and (_ek['id'], _ek['pick'], _ek['pickWhy']) == ('elegy', None, 'share_edition_car'),
      'B. a code for a car of a game edition (%s): read, but no pick (pickWhy share_edition_car); 1.2.7: an Elegy only with the GTA+ kit among its rows' % ', '.join(sorted(x[0] for x in _er if x[0])),
      [(x[0], x[1] and x[1][:20], x[2]) for x in _er] + [(_ek['id'], _ek['pickWhy'])])
_mhb = int(cb['model'], 16)
check(_mhb not in g.HELD_BACK and S.g is g, 'B. the bike\'s model is not held back (the next check holds it back for a moment)')
try:
    g.HELD_BACK[_mhb] = 'held back for this check'
    _rh = S.read(BIKE)
    _rh2 = S.read(TRACKED[0])
finally:
    g.HELD_BACK.pop(_mhb, None)
check((_rh['pick'], _rh['pickWhy']) == (None, 'model_held_back') and (_rh2['pick'], _rh2['pickWhy']) == (None, 'model_held_back')
      and {k: v for k, v in _rh.items() if k not in ('pick', 'pickWhy', 'saveGarage')} == {k: v for k, v in rb.items() if k not in ('pick', 'pickWhy', 'saveGarage')}
      and _mhb not in g.HELD_BACK and S.read(BIKE) == rb,
      'B. a held-back model: read, but no pick (pickWhy model_held_back, also before a tracker, as Save Garage\'s import orders them)',
      (_rh['pick'], _rh['pickWhy'], _rh2['pickWhy']))
# 2026-12-11 (the lead's review of 80edcfd, F1): the parts of a pasted car are a stranger's. No pick for a code with a
# body part of another car (Save Garage's own rule, ported: vehiclecode.wrong_parts), and none for a code that is no car
# of its model at all (too few words our lists tie to the model, or too many that no table holds). What the rules cannot
# do is said in engine/sharecodes.py: real cars hold many words no list knows, so a few made-up words next to a real car's
# parts cannot be told from a real car. That limit is pinned here too, so nobody reads more into the rules than they do
_mb = int(cb['model'], 16)
_tied, _known = S._tied_words(_mb), S._known_words()
# the test's own reading of Save Garage's lists (garagemods.MODS): the models whose body slots hold a word. The ported
# lists must be exactly that, and no build Save Garage holds for a model may have a wrong part on that model
_shared_slots = {'rims', 'livery', 'aerials', 'aerial_mounts', 'towing'} | set(getattr(gm, 'SHARED', ()))
# 2026-12-11: as Save Garage 1.57.0's _body_owners, not the upgrades' words (garage.UPGRADES, the same on every vehicle
# class; its induction slot offers the turbo, 03b0dbd7)
_upgrades = {u['word'] for u in g.UPGRADES.values()}
_owners = {}
for _mh, _sl in gm.MODS.items():
    for _s, (_op, _st, _) in _sl.items():
        if _s not in _shared_slots:
            for _w in gm.words(_op) + gm.words(_st):
                if _w not in _upgrades:
                    _owners.setdefault(_w, set()).add(_mh)
_cat = sorted({m['hash'] for m in nv.catalog_data()['offer'].values()})
_inv = [(nv._model_id(h), '%08x' % w[0]) for h in _cat for _, _, b in vc.bases(h) for w in [vc.wrong_parts(h, list(b))] if w]
_own_bad = [nv._model_id(h) for h in _cat if not all(set(b) <= vc.own_words(h) for _, _, b in vc.bases(h))
            or not all(set(x['options']) | set(x['stock']) <= vc.own_words(h) for x in gm.slots(h).values())]
check(vc.SHARED_SLOTS == _shared_slots and vc.body_owners() == _owners and len(_owners) > 1000 and not _inv and not _own_bad,
      'B. the ported lists (vehiclecode.body_owners, own_words) are Save Garage\'s garagemods as it stands here (%d body part words '
      'of %d models); no build Save Garage holds for a model has a wrong part on that model' % (len(_owners), len(gm.MODS)),
      (_inv[:3], _own_bad[:3]))
# our own catalog: every build passes with its own parts. A word of a catalog build of ours ties to that model here, also
# where Save Garage's lists give the word to other cars only (the Walton holds one, 609e6d36: its import refuses a code
# of such a car, this editor does not, and partsCheck.wrongSg says how many it counts)
_cb = []
for _mid, _m in sorted(nv.catalog_data()['offer'].items()):
    _ps = [p & 0xffffffff for p in (_m.get('build') or {}).get('parts') or ()]
    if _ps and _m['hash'] not in g.HELD_BACK and _m['hash'] not in g.EDITIONS:
        _x = S._parts_check({'model': '%08x' % _m['hash'], 'words': ['%08x' % p for p in _ps]})
        _cb.append((_mid, _x['refused'], _x['wrong'], _x['wrongSg'], _x['unknown'], _x['tied'] == _x['n']))
_cbad, _csg = [x for x in _cb if x[1] is not None or x[2] or x[4] or not x[5]], [x[0] for x in _cb if x[3]]
check(len(_cb) >= 300 and not _cbad and 'walton' in _csg and len(_csg) * 20 <= len(_cb),
      'B. every car of our own catalog passes the parts check with its own build (%d builds: every word tied, none unknown, no '
      'wrong part, a word of its own model alone). Builds with a word Save Garage\'s lists give to other cars only: %d (%s)'
      % (len(_cb), len(_csg), ', '.join(_csg[:5])),
      _cbad[:4])
_wal = next(m for i, m in sorted(nv.catalog_data()['offer'].items()) if i == 'walton')
_wr = S.read(vc.encode({'model': '%08x' % _wal['hash'], 'preset': '00000000', 'name': ['00000000', '00000000'], 'plate': 'BOB  RU\x00',
                        'words': ['%08x' % (p & 0xffffffff) for p in _wal['build']['parts'] if p != nv.OMITTED_PART], 'rows': []}))
check(_wr['id'] == 'walton' and _wr['pick'] and _wr['pickWhy'] is None and (_wr['partsCheck']['wrong'], _wr['partsCheck']['wrongSg']) == (0, 1)
      and not _wr['partsCheck']['ready'],
      'B. a code of our catalog\'s Walton: read with its pick (its one word Save Garage\'s lists give to another car is on our own '
      'Walton build)', (_wr['pick'] and _wr['pick'][:20], _wr['pickWhy'], _wr['partsCheck']))
_never = set(nv.PLATE_TEXT_WORDS) | set(g.TRACKER_WORDS) | set(nv.TRACKER_PARTS) | {vc.MARKER, nv.OMITTED_PART}
_rnd, _fake = random.Random(20261211), []
while len(_fake) < 120:
    _w = _rnd.getrandbits(32)
    if _w not in _known and _w not in _never and '%08x' % _w not in _fake:
        _fake.append('%08x' % _w)
_real = [w for w in cb['words'] if int(w, 16) not in nv.PLATE_TEXT_WORDS]          # the bike's 121 part words
_rd = lambda words, base=cb: S.read(vc.encode(dict(base, words=list(words), rows=[])))   # noqa: E731
_pk5 = lambda r: (r['pick'] and r['pick'][:10], r['pickWhy'], r['partsCheck']['refused'], r['partsCheck']['detail'])   # noqa: E731
_pcn = lambda r: tuple(r['partsCheck'][k] for k in ('n', 'tied', 'unknown', 'wrong', 'ready'))   # noqa: E731
_f1 = _rd(_fake[:50])
check(_pk5(_f1) == (None, 'share_not_this_car', 'share_not_this_car', None) and _pcn(_f1) == (50, 0, 50, 0, False)
      and _f1['id'] == 'sanchez' and _f1['n'] == 50 and _f1['kind'] == 'vehicle',
      'B. FORGED, a Sanchez of 50 made-up words: read, but no pick (share_not_this_car: not one word is a part our lists tie to '
      'the Sanchez)', (_pk5(_f1), _f1['partsCheck']))
_f2 = _rd(cc['words'])
_w2 = vc.wrong_parts(_mb, [int(w, 16) for w in cc['words']])
check(_pk5(_f2) == (None, 'share_wrong_part', 'share_wrong_part', '%08x' % (_w2 or [0])[0]) and len(_w2) >= 4
      and _f2['partsCheck']['wrong'] == len(_w2) and not _f2['partsCheck']['ready'] and _f2['id'] == 'sanchez' and _f2['n'] == 204,
      'B. FORGED, a Sanchez with the 204 words of the Comet: read, but no pick (share_wrong_part: %d of them are body parts of '
      'other cars only)' % len(_w2), (_pk5(_f2), _f2['partsCheck']))
_foreign = next('%08x' % w for w in sorted(_owners) if _mb not in _owners[w] and w not in vc.own_words(_mb) and w not in _never)
_rim = next('%08x' % w for mh_ in sorted(gm.MODS) for s_ in sorted(gm.MODS[mh_]) if s_ in vc.SHARED_SLOTS
            for w in gm.words(gm.MODS[mh_][s_][0]) if w not in _owners and w not in _tied and w not in _never)
_f3, _f4 = _rd(_real + [_foreign]), _rd(_real + [_rim])
check(_f3['pick'] == 'sanchez|x=' + ''.join(_real + [_foreign]) and _f3['pickWhy'] is None and _f3['partsCheck']['refused'] is None
      and _f3['partsCheck']['detail'] == _foreign and _f3['partsCheck']['wrong'] == _f3['partsCheck']['merged'] == 1
      and [o['word'] for o in _f3['partsCheck']['others']] == [_foreign]
      and _f4['pick'] == 'sanchez|x=' + ''.join(_real + [_rim]) and _f4['pickWhy'] is None and _f4['partsCheck']['refused'] is None
      and _f4['partsCheck']['wrong'] == 0,
      'B. the real bike with ONE body part of another car (%s): since 1.2.7 a merged car in every build, its pick keeps the part and '
      'partsCheck names it (others). With a part of a slot the game '
      'shares between cars (rims, liveries, aerials, tow hitches) from another car\'s list (%s): the pick stays' % (_foreign, _rim),
      (_pk5(_f3), _pk5(_f4)))
_f5 = _rd(list(cc['words']) + ['%08x' % _tw])
check((_f5['pick'], _f5['pickWhy'], _f5['partsCheck']['refused']) == (None, 'share_tracker', 'share_wrong_part'),
      'B. a tracker word AND parts of another car: the reason is the tracker (Save Garage\'s order); partsCheck still names the parts',
      (_f5['pickWhy'], _f5['partsCheck']))
_t = [w for w in _real if int(w, 16) in _tied]                                    # the bike's words our lists tie to the Sanchez
_o = ['%08x' % w for w in sorted(_known) if w not in _owners and w not in _tied and w not in _never][:80]   # in a table, not tied
_only = S._only_words(_mb)
_to = [w for w in _t if int(w, 16) in _only]                                      # ... and know for the Sanchez alone
_ts = [w for w in _t if int(w, 16) not in _only]                                  # ... and for other cars too
_t8 = _to[:1] + _ts[:7]
_l7, _l8, _s80, _s72 = _rd(_t8[:7]), _rd(_t8), _rd(_t8 + _o), _rd(_t8 + _o[:72])
check(len(_t) >= 29 and len(_to) >= 1 and len(_ts) >= 16 and len(_o) == 80 and (S.TIED_MIN, S.TIED_SHARE) == (8, 0.10)
      and (_l7['pick'], _l7['pickWhy'], _pcn(_l7)) == (None, 'share_not_this_car', (7, 7, 0, 0, False)) and _l8['pick'] and _l8['pickWhy'] is None
      and (_s80['pick'], _s80['pickWhy'], _pcn(_s80)) == (None, 'share_not_this_car', (88, 8, 0, 0, False))
      and _s72['pick'] and _s72['pickWhy'] is None and _pcn(_s72) == (80, 8, 0, 0, False),
      'B. the limits of "a car of this model": under 8 words our lists tie to it (7 words), or under 10% of the words (8 of 88), is '
      'no pick (share_not_this_car); 8 words, and 8 of 80, keep it (real cars here: 29 words and 21% at the lowest)',
      (_pk5(_l7), _pk5(_l8), _pk5(_s80), _pcn(_s80), _pk5(_s72), _pcn(_s72)))
# 2026-12-11, the review of the parts check: the words tied to a model are mostly words many models share, so the two
# limits above let another car's whole parts list through for one model in three. A car of the model holds at least one
# word our lists know for that model ALONE (sharecodes.ONLY_MIN)
_n8, _n9, _nb = _rd(_ts[:8]), _rd(_ts[:8] + _to[:1]), _rd([w for w in _real if int(w, 16) not in _only])
_po = lambda r: tuple(r['partsCheck'][k] for k in ('n', 'tied', 'only', 'refused'))   # noqa: E731
check(S.ONLY_MIN == 1 and _po(_n8) == (8, 8, 0, 'share_not_this_car') and _n8['pick'] is None and _n8['pickWhy'] == 'share_not_this_car'
      and _po(_n9) == (9, 9, 1, None) and _n9['pick'] and _n9['pickWhy'] is None
      and _po(_nb) == (_pb['n'] - len(_to), _pb['tied'] - len(_to), 0, 'share_not_this_car') and _nb['pick'] is None
      and _pb['only'] == len(set(_to)) and _po(_l8)[2] == 1,
      'B. "a car of this model" holds a word our lists know for that model alone: 8 words the Sanchez shares with other cars are no '
      'pick (share_not_this_car), with one of its own they are; the whole real bike less its %d own words is no pick either'
      % len(_to), (_po(_n8), _po(_n9), _po(_nb), _pb))
_f6 = _rd(['%08x' % w for w in (int(x, 16) for x in cc['words']) if w not in set(_w2)])
_p6 = _f6['partsCheck']
check(_pk5(_f6) == (None, 'share_not_this_car', 'share_not_this_car', None) and (_p6['wrong'], _p6['only']) == (0, 0)
      and _p6['tied'] >= S.TIED_MIN and _p6['tied'] >= S.TIED_SHARE * _p6['n'] and _p6['unknown'] <= S.UNKNOWN_SHARE * _p6['n'],
      'B. FORGED, a Sanchez with the words of the Comet LESS the %d that Save Garage\'s lists name: no pick (share_not_this_car). '
      '%d of its %d words are tied to the Sanchez too, so the other limits pass it; not one is the Sanchez\'s alone'
      % (len(_w2), _p6['tied'], _p6['n']), (_pk5(_f6), _p6))
# the whole build of every other catalog car, as a Sanchez and as a Comet: none gets a pick
_xp = []
for _th in (_mb, int(cc['model'], 16)):
    for _mid, _m in sorted(nv.catalog_data()['offer'].items()):
        _ps = ['%08x' % (p & 0xffffffff) for p in (_m.get('build') or {}).get('parts') or () if p != nv.OMITTED_PART]
        if _ps and _m['hash'] != _th:
            _x = S._parts_check({'model': '%08x' % _th, 'words': _ps})
            _xp.append((nv._model_id(_th), _mid, _x['refused'], _x['only'],
                        not _x['wrong'] and _x['tied'] >= S.TIED_MIN and _x['tied'] >= S.TIED_SHARE * _x['n']
                        and _x['unknown'] <= S.UNKNOWN_SHARE * _x['n']))
_xo = [x for x in _xp if x[4]]
check(len(_xp) >= 600 and all(x[2] for x in _xp) and not any(x[3] for x in _xp) and len(_xo) >= 20,
      'B. the whole build of every other catalog car as a Sanchez and as a Comet (%d pastes): none gets a pick. %d of them pass '
      'every other rule (their words are tied to many cars) and are refused only for holding no word of that model alone'
      % (len(_xp), len(_xo)), [x for x in _xp if not x[2] or x[3]][:4])
# KNOWN LIMIT, pinned so that nobody takes the check for more than it is: a REAL car of the model with another car's whole
# build ADDED keeps its pick wherever Save Garage's lists do not name a part of that build (a real car alone holds words
# our lists know for one other model only, up to 24 on the owner's saves, so no limit tells the two apart)
_xm = []
for _mid, _m in sorted(nv.catalog_data()['offer'].items()):
    _ps = ['%08x' % (p & 0xffffffff) for p in (_m.get('build') or {}).get('parts') or () if p != nv.OMITTED_PART]
    if _ps and _m['hash'] != _mb:
        _xm.append((_mid, S._parts_check({'model': cb['model'], 'words': _real + _ps})['refused']))
_xk = [x[0] for x in _xm if x[1] is None]
check(len(_xm) >= 300 and len(_xk) >= 1 and all(x[1] in (None, 'share_wrong_part') for x in _xm),
      'B. KNOWN LIMIT: the real bike with the whole build of another catalog car ADDED keeps its pick for %d of %d cars tried '
      '(%s...); the others hold a body part Save Garage\'s lists name' % (len(_xk), len(_xm), ', '.join(_xk[:3])),
      [x for x in _xm if x[1] not in (None, 'share_wrong_part')][:3])
# KNOWN LIMIT, pinned (the second look of the review, 2026-12-11): the check stops mistakes and mix-ups, NOT a code forged on
# purpose. ONE word of the model alone, put into any parts list Save Garage's lists name no word of, passes "a car of this
# model"; and a list of only 8 words passes too (_l8 above; the smallest real car on the owner's saves has 43 words)
_xa = []
for _mid, _m in sorted(nv.catalog_data()['offer'].items()):
    _ps = ['%08x' % (p & 0xffffffff) for p in (_m.get('build') or {}).get('parts') or () if p != nv.OMITTED_PART]
    if _ps and _m['hash'] != _mb:
        _xa.append((_mid, S._parts_check({'model': cb['model'], 'words': _ps + _to[:1]})['refused']))
_xb = [x[0] for x in _xa if x[1] is None]
check(len(_xa) >= 300 and len(_xb) >= 1 and all(x[1] in (None, 'share_wrong_part', 'share_not_this_car') for x in _xa)
      and _l8['pick'] and _l8['partsCheck']['n'] == 8,
      'B. KNOWN LIMIT: a forged code is not stopped. The whole build of another catalog car with ONE word of the Sanchez alone '
      'added gets a pick for %d of %d cars tried (the others: a part Save Garage\'s lists name, or too few words tied to the '
      'Sanchez); so does a list of only 8 words' % (len(_xb), len(_xa)),
      [x for x in _xa if x[1] not in (None, 'share_wrong_part', 'share_not_this_car')][:3])
# 2026-12-11: Save Garage 1.57.0's car lists know every one of the bike's own words (3 were in no table with 1.56.0's), so
# 80 made-up words are 80 of 201, under 40%: the rule is the same, the count is the first one over it (_m), and one fewer
# keeps the pick
_m = next(m for m in range(1, len(_fake) + 1) if _pb['unknown'] + m > S.UNKNOWN_SHARE * (_pb['n'] + m))
_u5, _u80, _u79 = _rd(_real + _fake[:5]), _rd(_real + _fake[:_m]), _rd(_real + _fake[:_m - 1])
check(S.UNKNOWN_SHARE == 0.40 and _u5['pick'] == 'sanchez|x=' + ''.join(_real + _fake[:5]) and _u5['pickWhy'] is None
      and _u5['partsCheck']['unknown'] == _pb['unknown'] + 5 and _pb['unknown'] + 5 <= 0.40 * 126
      and 60 <= _m <= 100 and (_u80['pick'], _u80['pickWhy']) == (None, 'share_unknown_parts') and _u80['partsCheck']['unknown'] == _pb['unknown'] + _m
      and _u80['partsCheck']['unknown'] > 0.40 * (_pb['n'] + _m) and _u80['partsCheck']['tied'] == _pb['tied']
      and _u79['pick'] == 'sanchez|x=' + ''.join(_real + _fake[:_m - 1]) and _u79['pickWhy'] is None,
      'B. the real bike with %d made-up words next to its parts: no pick (share_unknown_parts: over 40%%%% of the words are in no table); '
      'with %d it keeps its pick. KNOWN LIMIT: with 5 made-up words it keeps its pick, as in Save Garage (real cars hold such words too: '
      '%%d of the bike\'s own %%d)' % (_m, _m - 1) % (_pb['unknown'], _pb['n']), (_m, _pk5(_u5), _pk5(_u80), _pk5(_u79), _u80['partsCheck']))
# Save Garage's own word table of the code format (vehicleshare_data.WORDS: the words of the real cars it was made from)
# counts as known. Without it a stranger's real car with parts our catalog has never seen would look made up (the break
# run of 2026-12-11 showed that no check failed when the table was left out)
_kw = set(S.gm.LOOSE_SLOT)
for _sl in S.gm.MODS.values():
    for _op, _st, _ in _sl.values():
        _kw.update(S.gm.words(_op))
        _kw.update(S.gm.words(_st))
for _h in {m['hash'] for m in nv.catalog_data()['offer'].values() if isinstance(m.get('hash'), int)}:
    _kw.update(S._tied_words(_h))
_vw = ['%08x' % w for w in sorted(set(S.vd.WORDS) - _kw) if w not in _never][:_m]
_v80 = _rd(_real + _vw)
check(len(_vw) == _m and _v80['pick'] == 'sanchez|x=' + ''.join(_real + _vw) and _v80['pickWhy'] is None
      and _v80['partsCheck']['unknown'] == _pb['unknown'] and _v80['partsCheck']['wrong'] == 0
      and S._known_words() >= set(S.vd.WORDS) | _kw,
      'B. words of Save Garage\'s own word table count as known: the real bike with %d of them that no other list of ours holds '
      'keeps its pick (%d made-up words do not)' % (_m, _m), (_pk5(_v80), _v80['partsCheck'], len(_vw)))
_c1, _c2 = _rd(cc['words'][:-1], cc), S.read(vc.encode(dict(cc, plate='BOB  RU\x00', rows=[])))
# 2026-12-12 (the owner: "add them to community cars!", "all these to community cars"): tools/add_community.py puts more
# ready builds behind the Sanchez and the Comet. The ready parts are exactly those of the data file's cars, one each
_rb = [x for x in json.load(open(os.path.join(HERE, 'rims', 'shared_builds.json'), encoding='utf-8'))['builds'] if x.get('kind') == 'vehicle']
_rp = {(d['model'], tuple(d['words'])) for d in (vc.decode(x['code']) for x in _rb)}
check(rc['partsCheck']['ready'] and rc['pick'] and (_c1['pick'], _c1['pickWhy'], _c1['partsCheck']['ready']) == ('cometretro|x=' + ''.join(cc['words'][:-1]), None, False)
      and _c1['partsCheck']['merged'] == _c1['partsCheck']['wrong'] >= 3
      and _c2['pick'] == rc['pick'] and _c2['pickWhy'] is None and _c2['partsCheck']['ready'] and _c2['partsCheck']['refused'] is None
      and S._ready_parts() == _rp and len(_rp) == len(_rb) >= 2
      and {(cb['model'], tuple(cb['words'])), (cc['model'], tuple(cc['words']))} <= _rp,
      'B. the Comet less one word is no ready build of ours (since 1.2.7 a merged car with its pick, in every build); the Comet\'s '
      'parts with no plate and no rows are still the ready build', (_pk5(_c1), _pk5(_c2)))
# MERGED CARS (2026-12-12, sharecodes.merged_on): in the OWNER BUILD (build_kind.OWNER_BUILD, as tools\build_editor.ps1
# -Kind owner writes it) a car of its model with up to MERGED_MAX body parts of other cars, and at most MERGED_SHARE of its
# words, keeps its pick (players merge such parts onto a car in the game). Every answer above is this tree's, a users'
# build: the same as before. The free build does not merge either; MERGED_USERS (False until the owner's PS5 test) gives
# it to every build
_fs = [w for w in ('%08x' % x for x in sorted(_owners)) if _mb not in _owners[int(w, 16)] and int(w, 16) not in _tied
       and int(w, 16) not in _never][:S.MERGED_MAX + 1]
_pm = lambda r: tuple(r['partsCheck'][k] for k in ('n', 'wrong', 'merged', 'refused'))   # noqa: E731
# FREE_BUILD is put back as it was: the GitHub source's build_kind.py says FREE_BUILD = True (part F imports app after this)
_NO = object()
_ob0, _fb0, _mo, _mu0 = build_kind.OWNER_BUILD, getattr(build_kind, 'FREE_BUILD', _NO), {}, S.MERGED_USERS
_mu = [w for w in ('%08x' % (0x5eed0000 + i) for i in range(4000)) if int(w, 16) not in _known and int(w, 16) not in _never
       and int(w, 16) not in _owners and int(w, 16) not in _tied][:90]                    # made-up words: in no table
try:
    build_kind.OWNER_BUILD = True
    _mo['on'] = S.merged_on()
    _mo['comet'], _mo['one'] = S.read(CAR), _rd(_real + [_foreign])
    _mo['max'], _mo['over'] = _rd(_real + _fs[:S.MERGED_MAX]), _rd(_real + _fs)
    _mo['k2'], _mo['k3'] = _rd(_t8 + _fs[:2]), _rd(_t8 + _fs[:3])
    _mo['forged'], _mo['less'] = _rd(cc['words']), _rd(cc['words'][:-1], cc)
    _mo['mix'] = [S._parts_check({'model': cb['model'], 'words': _real + _ps})['refused'] for _ps in (
        ['%08x' % (p & 0xffffffff) for p in (_m.get('build') or {}).get('parts') or () if p != nv.OMITTED_PART]
        for _mid, _m in sorted(nv.catalog_data()['offer'].items()) if _m['hash'] != _mb) if _ps]
    # what the rule must not let in (the review, N5): a tracker or the marker word next to merged-size parts (read()'s own
    # rule comes first), an edition or a held-back model, and merged-size parts with too many words in no table
    _mo['tracker'] = [_rd(_real + [_foreign, '%08x' % _x]) for _x in (_tw, vc.MARKER)]
    _mo['unknown'] = _rd(_real + _fs[:2] + _mu)
    _mo['edition'] = []
    for _c in EDITION:
        try:
            _x = S.read(_c)
            _mo['edition'].append((_x['id'], _x['pick'], _x['pickWhy'], _x['kind'], _x['n']))
        except fl.FeatureError as _e:
            _mo['edition'].append((None, None, str(_e), 'vehicle', 122))
    g.HELD_BACK[_mhb] = 'held back for this check'
    try:
        _mo['held'] = _rd(_real + [_foreign])
    finally:
        g.HELD_BACK.pop(_mhb, None)
    build_kind.OWNER_BUILD, build_kind.FREE_BUILD = False, True
    _mo['free'] = (S.merged_on(), _rd(_real + [_foreign]))
    S.MERGED_USERS = False                  # 1.2.7: the switch still turns it off where it is not the owner build
    _mo['users'] = (S.merged_on(), _rd(_real + [_foreign]))
finally:
    build_kind.OWNER_BUILD, S.MERGED_USERS = _ob0, _mu0
    if _fb0 is _NO:
        build_kind.__dict__.pop('FREE_BUILD', None)
    else:
        build_kind.FREE_BUILD = _fb0
_mix_on = sum(1 for x in _mo['mix'] if x is None)
check(_mo['on'] is True and S.merged_on() and _mu0 is True and S.MERGED_USERS is True and build_kind.OWNER_BUILD is _ob0 and getattr(build_kind, 'FREE_BUILD', _NO) is _fb0
      and len(_mo['tracker']) == 2 and all((x['pick'], x['pickWhy']) == (None, 'share_tracker') and x['partsCheck']['merged'] >= 1
                                           for x in _mo['tracker'])
      and len(_mu) == 90 and _mo['unknown']['partsCheck']['unknown'] >= 90
      and (_mo['unknown']['pick'], _mo['unknown']['pickWhy'], _pm(_mo['unknown'])[1:]) == (None, 'share_wrong_part', (2, 0, 'share_wrong_part'))
      and _mo['edition'] == _er and (_mo['held']['pick'], _mo['held']['pickWhy']) == (None, 'model_held_back') and _mhb not in g.HELD_BACK
      and (S.MERGED_MAX, S.MERGED_SHARE) == (16, 0.20) and len(_fs) == S.MERGED_MAX + 1
      and (_mo['comet']['pick'], _mo['comet']['pickWhy'], _pm(_mo['comet'])) == (rc['pick'], None, (204, 4, 4, None))
      and _mo['one']['pick'] == 'sanchez|x=' + ''.join(_real + [_foreign]) and _mo['one']['pickWhy'] is None and _pm(_mo['one']) == (122, 1, 1, None)
      and _mo['max']['pick'] == 'sanchez|x=' + ''.join(_real + _fs[:S.MERGED_MAX]) and _pm(_mo['max']) == (137, 16, 16, None)
      and (_mo['over']['pick'], _mo['over']['pickWhy'], _pm(_mo['over'])) == (None, 'share_wrong_part', (138, 17, 0, 'share_wrong_part'))
      and _mo['k2']['pick'] == 'sanchez|x=' + ''.join(_t8 + _fs[:2]) and _pm(_mo['k2']) == (10, 2, 2, None)
      and (_mo['k3']['pick'], _mo['k3']['pickWhy'], _pm(_mo['k3'])) == (None, 'share_wrong_part', (11, 3, 0, 'share_wrong_part'))
      and (_mo['forged']['pick'], _pm(_mo['forged'])[2:]) == (None, (0, 'share_wrong_part'))
      and _mo['less']['pick'] == 'cometretro|x=' + ''.join(cc['words'][:-1]) and _mo['less']['pickWhy'] is None
      and _mo['less']['partsCheck']['merged'] == _mo['less']['partsCheck']['wrong'] >= 3 and not _mo['less']['partsCheck']['ready']
      and len(_mo['mix']) == len(_xm) and _mix_on >= len(_xk)
      and _mo['free'][0] is True and _mo['free'][1]['pick'] == _mo['one']['pick'] and _pm(_mo['free'][1]) == (122, 1, 1, None)
      and _mo['users'][0] is False and _mo['users'][1]['pick'] is None and _pm(_mo['users'][1]) == (122, 1, 0, 'share_wrong_part')
      and (_f3['pick'], _f3['partsCheck']['merged']) == (_mo['one']['pick'], 1) and _c1['partsCheck']['merged'] >= 3,
      'B. MERGED CARS in the owner build: the Comet and the real bike with one body part of another car keep their pick (merged 4 '
      'and 1); 16 such parts keep it, 17 do not; 2 of 10 words keep it, 3 of 11 do not; the Comet\'s words as a Sanchez (no car '
      'of that model) stay share_wrong_part; the Comet less one word is a merged car; a tracker or the marker word, an edition '
      'or a held-back model, or too many words in no table next to such parts: no pick. The price, KNOWN LIMIT: the real bike with '
      'another car\'s whole build added keeps its pick for %d of %d builds there (%d here). Since 1.2.7 the free build and this '
      'tree (users) merge too (MERGED_USERS True); MERGED_USERS False still turns it off outside the owner build' % (_mix_on, len(_mo['mix']), len(_xk)),
      ({k: _pm(v) for k, v in _mo.items() if isinstance(v, dict)}, _mo['on'], _pm(_mo['free'][1]), _pm(_mo['users'][1]), _mix_on))
FORGED_R = [_f1, _f2, _f3, _f4, _u5, _u80, _c1]
FORGED = [x['code'] for x in FORGED_R]
# F4 of the same review: neon_vehicles.look_parts itself refuses Save Garage's marker word (before, read() alone did), so no
# '|x=' pick can carry it, whichever page or file it comes from
_mk8 = '%08x' % vc.MARKER
check(vc.MARKER == nv.MARKER_PART and nv.look_parts(''.join(_real)) == [int(w, 16) for w in _real]
      and nv.look_parts(''.join(_real) + _mk8) is None and nv.look_parts(_mk8 + ''.join(_real)) is None and nv.look_parts(_mk8) is None
      and nv.pick_entry('sanchez|x=' + ''.join(_real)) is not None and nv.pick_entry('sanchez|x=' + ''.join(_real) + _mk8) is None,
      'B. neon_vehicles.look_parts refuses a parts list with the marker word 41c9fac3, so pick_entry gives no entry for such a pick')
# 2026-12-11: a code set in chat markup. _italic_, __underline__ and ___both___ put underscores right before the code's
# head, where the head's own rule lets none stand. They are taken out only when the text has no head as it is, and never
# after a letter, a digit, '/' or '-' (a word, a link)
_wraps = ('_%s_', '__%s__', '___%s___', '**__%s__**', '__**%s**__', 'look at this __%s__ nice', 'a\n__%s__\nb', '||_%s_||', '> __%s__',
          '~~__%s__~~', '__\u200b%s__', '\u200b_%s_', '_ %s _', '(__%s__)')
_three = (('bike', BIKE, rb), ('car', CAR, rc), ('outfit', OUTFIT, ro))
_mk = [(w, k, code_of(S.read, w % c)) for w in _wraps for k, c, r in _three if code_of(S.read, w % c) != 'ok' or S.read(w % c) != r]
check(not _mk, 'B. a code in chat markup (%d ways, the three codes): read as the plain code' % len(_wraps), _mk[:6])
_glued = [code_of(S.read, w % c) for w in ('x__%s__', 'see http://a.b/__%s', 'a-__%s__', '9_%s_') for _, c, _ in _three]
check(_glued == ['share_not_code'] * 12, 'B. underscores after a letter, a digit, a link or a dash stay: such a text is still no code', _glued)
_dec = [(x, code_of(S.read, x)) for x, _ in (('__SGV1-xx ' + BIKE, rb), ('__SG1-J-xx ' + OUTFIT, ro), ('__SGV1-xx__ and ' + OUTFIT, ro))]
check([c for _, c in _dec] == ['ok'] * 3 and [S.read(x) for x, _ in _dec] == [rb, ro, ro],
      'B. a text that has a code head as it is is never touched: underscores before another "code" in it stay', [c for _, c in _dec])
# review 2026-12-11: an outfit code in a long chat message (outfitshare.candidates alone stops at 4,000 characters)
_long = ['hey look at this ' * 600 + OUTFIT + ' nice!', 'x' * 10000 + '\n' + OUTFIT[:30] + '\n' + OUTFIT[30:] + '\n' + 'bye ' * 200]
_lr = [code_of(S.read, x) for x in _long]
check(all(len(x) > 10000 for x in _long) and _lr == ['ok', 'ok'] and all(S.read(x)['code'] == OUTFIT for x in _long),
      'B. an outfit code inside a 10,000+ character message (also wrapped over lines): read', _lr)
check(code_of(S.read, 'hey ' * 3000) == 'share_too_long' and code_of(S.read, 'hey ' * 3000 + 'SG1-J-AAAA') in READ_ERR - {'ok'},
      'B. a long message with no code, or a broken one: a known refusal')

# ---------------------------------------------------------------------------------------------------------------- saves
files, seen = [], set()
for f in sorted(glob.glob(os.path.expanduser('~/GTA6SaveEditor/consoles/*/sessions/*/dec/*/SARC*')), key=os.path.getmtime, reverse=True):
    st_ = os.stat(f)
    if (st_.st_size, int(st_.st_mtime)) in seen or st_.st_size < 100000:
        continue
    seen.add((st_.st_size, int(st_.st_mtime)))
    files.append(f)
SAVES = []
for f in files[:14]:
    b = open(f, 'rb').read()
    try:
        _, secs, _, _, _, i_inv, i_veh = nv._sections(b)
        st = nv._state(secs[i_inv], secs[i_veh])
    except Exception:  # noqa: BLE001 - a save this editor cannot read is skipped
        st = None
    SAVES.append((f, b, st))
print('saves on this PC: %d' % len(SAVES), flush=True)
check(len(SAVES) >= 5, 'saves on this PC to test with (at least 5)', len(SAVES))

# ---------------------------------------------------------------------------------------------------------------- C
print('C. codes of the open save', flush=True)
car_saves, cars_ok, cars_bad, refusals, MADE = 0, 0, [], {}, []
for si, (f, b, st) in enumerate(SAVES):
    if not st or st.get('why') == 'layout' or not st.get('cols'):
        continue
    done = 0
    for c in nv.my_cars(st):
        k = c.get('k')
        if not k:
            continue
        try:
            res = S.car_code(b, k)
        except fl.FeatureError as e:
            refusals[str(e)] = refusals.get(str(e), 0) + 1
            if str(e) not in READ_ERR:
                cars_bad.append((si, k, 'refusal ' + str(e)))
            continue
        except Exception as e:  # noqa: BLE001
            cars_bad.append((si, k, 'EXC %r' % e))
            continue
        back = vc.decode_any(res['code'])          # 1.2.7: a police-spec car's code is SGV2 (vc.encode_any)
        rec = next(x for x in st['recs'] if x['key'] == int(k, 16))
        want = [w for w in g.record_words(rec['blob']) if w not in g.TRACKER_WORDS and w != vc.MARKER
                and not (res['car']['plate'] not in vc.PLACEHOLDERS and w in nv.PLATE_TEXT_WORDS)]
        ok = back == res['car'] and vc.encode_any(back) == res['code'] and [int(w, 16) for w in back['words']] == want \
            and back['model'] == '%08x' % rec['model'] and res['id'] == nv._model_id(rec['model'])
        if ok:
            cars_ok += 1
            done += 1
            MADE.append((si, k, res['code'], res['car']))
        else:
            cars_bad.append((si, k, 'round trip'))
    car_saves += bool(done)
check(car_saves >= 5 and cars_ok >= 20 and not cars_bad, 'C. car_code then decode: the same car, words as the record less tracker, '
      'marker and held-plate words (%d cars on %d saves; refused: %s)' % (cars_ok, car_saves, refusals), cars_bad[:5])
# 2026-12-11 (F1): the codes of real cars keep their pick. The one rule a real car here can meet is Save Garage's own (a
# body part its lists know for other cars only): measured on the owner's saves, 4 of 271 real cars did
_mr = [(si, k, S.read(code)) for si, k, code, _ in MADE]
# 2026-12-12: a real car here can be one of our ready builds: the owner added the Schutzen and the Gauntlet Hellfire from
# Community cars to his save and downloaded it again. Such a car is ours (sharecodes._ready_parts): it keeps its pick,
# with no pickWhy, whatever the parts rules say (merged parts give share_wrong_part); every other car as before
_ours = [(si, k, r) for si, k, r in _mr if r['partsCheck']['ready']]
_odd = [(si, k, r['pickWhy'], r['partsCheck']) for si, k, r in _mr if not r['partsCheck']['ready']
        and (r['partsCheck']['refused'] not in (None, 'share_wrong_part')
             or bool(r['pick']) != (r['partsCheck']['refused'] is None) or r['pickWhy'] != r['partsCheck']['refused'])]
_odd += [(si, k, r['pickWhy'], r['partsCheck']) for si, k, r in _ours
         if not r['pick'] or r['pickWhy'] is not None or r['partsCheck']['refused'] not in (None, 'share_wrong_part')]
_wp = [(si, k, r['partsCheck']['detail']) for si, k, r in _mr if r['partsCheck']['refused'] == 'share_wrong_part' and not r['partsCheck']['ready']]
check(len(_mr) >= 20 and not _odd and len(_wp) * 10 <= len(_mr),
      'C. the code of every real car here (%d) reads back with its pick, but for %d with a body part Save Garage\'s lists know for '
      'other cars only (share_wrong_part); none meets the limits of "a car of this model"; %d of them are ready builds of ours and '
      'keep their pick' % (len(_mr), len(_wp), len(_ours)), (_odd[:3], _wp[:5]))
# MERGED CARS (sharecodes.merged_on; the review of sg-merged, S3): as the owner build, the code of every real car here keeps
# its pick, the ones with such a part too (merged == wrong, everything else of the parts check the same), and every other
# one reads exactly as above
_ob1 = build_kind.OWNER_BUILD
try:
    build_kind.OWNER_BUILD = True
    _mo2 = [S.read(code) for _, _, code, _ in MADE]
finally:
    build_kind.OWNER_BUILD = _ob1
_pc0 = lambda r: {k: v for k, v in r['partsCheck'].items() if k not in ('merged', 'refused')}   # noqa: E731
_bad2 = [(si, k, r['pickWhy'], r['partsCheck']) for (si, k, r0), r in zip(_mr, _mo2)
         if (r['pick'], r['pickWhy'], r['partsCheck']) != (r0['pick'], r0['pickWhy'], r0['partsCheck'])
         and not (r0['partsCheck']['refused'] == 'share_wrong_part' and r['pick'] and r['pickWhy'] is None
                  and r['partsCheck']['refused'] is None and r['partsCheck']['merged'] == r['partsCheck']['wrong'] >= 1
                  and _pc0(r) == _pc0(r0))]
check(len(_mo2) == len(_mr) >= 20 and not _bad2 and all(r['pick'] for r in _mo2) and S.merged_on(),     # 1.2.7: merged cars are on in every build (MERGED_USERS)
      'C. MERGED CARS in the owner build: the code of every real car here (%d) keeps its pick, the %d with a body part of another '
      'car too (merged == wrong); the others read exactly as here' % (len(_mo2), len(_wp)), _bad2[:3])
# where this engine/sgx carries Save Garage's own vehicleshare, its catalogue_check and the ported rule give the same
# answer, and name the same word, on every one of these codes and on the forged ones of part B (rows left out: its rules
# for rows are not ported, and no row of a code is written here)
if S._sg_module() is not None:
    _par, _oth = [], {}
    for _c in [BIKE, CAR] + [code for _, _, code, _ in MADE] + FORGED:
        _car = {k_: v_ for k_, v_ in dict(vc.decode_any(_c), rows=[]).items() if k_ != 'spec'}    # 1.2.7: 1.57.0 knows no spec
        _v, _p = S._sg_verdict(_car), ['%08x' % w for w in vc.wrong_parts(int(_car['model'], 16), [int(x, 16) for x in _car['words']])]
        if _v is not None and _v['refused'] not in (None, 'share_wrong_part'):
            _oth[_v['refused']] = _oth.get(_v['refused'], 0) + 1
        elif _v is None or (_v['refused'] == 'share_wrong_part') != bool(_p) or (_p and _v['detail'] != _p[0]):
            _par.append((_c[:16], _v, _p[:2]))
    check(not _par and sum(_oth.values()) * 10 <= len(MADE),
          'C. the ported rule and Save Garage\'s own catalogue_check (engine/sgx/vehicleshare.py) agree on every code here, word for '
          'word (%d codes; it refuses %s for another reason first)' % (2 + len(MADE) + len(FORGED), _oth or 'none'), _par[:4])
else:
    print('   (no engine/sgx/vehicleshare.py here: part G compares the ported rule with Save Garage 1.56.0 itself)', flush=True)
# F4: a record that holds Save Garage's marker word. Its saved look leaves the word out (no real record of the owner's
# saves holds it, so the record's parts are given the word here)
_lrec = next((r for _, _, st in SAVES if st for r in st.get('recs') or () if nv.car_look_rec(r)), None)
_lk0, _keep_po = nv.car_look_rec(_lrec) if _lrec else None, nv._parts_of
try:
    nv._parts_of = lambda blob: list(_keep_po(blob)) + [vc.MARKER]
    _lk1 = nv.car_look_rec(_lrec) if _lrec else None
    _lkm = vc.MARKER in nv._parts_of(_lrec['blob']) if _lrec else False
finally:
    nv._parts_of = _keep_po
check(_lk0 is not None and _lkm and _lk1 == _lk0 and vc.MARKER not in _lk1['parts'] and nv.look_parts(nv.look_hex(_lk1['parts'])) == _lk1['parts'],
      'C. a car record with the marker word 41c9fac3: its saved look leaves the word out (and so passes look_parts)',
      (_lk0 and len(_lk0['parts']), _lk1 and len(_lk1['parts'])))
check(code_of(S.car_code, SAVES[0][1], 'ffffffff') == 'stale_item' and code_of(S.car_code, SAVES[0][1], 'zz') == 'bad_request'
      and code_of(S.car_code, SAVES[0][1], None) == 'bad_request', 'C. car_code: no such car -> stale_item, a bad key -> bad_request')

out_saves, outs_ok, outs_bad, empties = 0, 0, [], 0
for si, f in enumerate(files[:80]):           # the newest saves often hold no outfit: up to 80, until 8 saves with outfits
    if out_saves >= 8:
        break
    b = open(f, 'rb').read()
    try:
        r = OE.read(b)
    except Exception:  # noqa: BLE001 - a save the Outfit editor cannot read is skipped
        continue
    done = 0
    for ch in r['characters']:
        if ch.get('problem'):
            continue
        for s in ch.get('slots') or ():
            try:
                x = OE.export(b, ch['key'], s['slot'])
            except fl.FeatureError:
                continue
            if not x['kits']:
                empties += code_of(S.outfit_code, b, ch['key'], s['slot']) == 'share_empty_outfit'
                continue
            try:
                res = S.outfit_code(b, ch['key'], s['slot'])
                back = osh.decode(res['code'])
                ok = back['kits'] == x['kits'] and back['label'] == x['label'] and back['flag'] == x['flag'] \
                    and back['character'] == ch['key'] and res['nth'] == S.WHO.index(ch['key'])
            except Exception as e:  # noqa: BLE001
                ok = False
                res = repr(e)
            if ok:
                outs_ok += 1
                done += 1
            else:
                outs_bad.append((si, ch['key'], s['slot'], res))
    out_saves += bool(done)
check(out_saves >= 5 and outs_ok >= 20 and not outs_bad, 'C. outfit_code then decode: the same kits, label and flag (%d outfits on %d saves)'
      % (outs_ok, out_saves), outs_bad[:3])
check(empties >= 1, 'C. an empty outfit slot -> share_empty_outfit (%d)' % empties)
# an outfit name (label) from another save. A code carries the name of the sharer's own outfit place; the Outfit editor's
# check refuses a name this save does not use (bad_label), so ui/share.js gives such an outfit the game's own "Outfit" name
# before the check, as Save Garage's outfitshare.fit does. Here on the real saves: one of the save's own outfits into a free
# place of the same character, under a foreign name (refused) and under the fitted name (clean), the pieces unchanged
FOREIGN = '5a23b5d0'
fit_saves, fit_ok, fit_bad = 0, 0, []
for si, f in enumerate(files[:80]):
    if fit_saves >= 5:
        break
    b = open(f, 'rb').read()
    try:
        r = OE.read(b)
    except Exception:  # noqa: BLE001
        continue
    done = 0
    for ch in r['characters']:
        if ch.get('problem'):
            continue
        labels = [x['hash'] for x in ch.get('labels') or ()]
        worn = (ch.get('current') or {}).get('slot')
        src = next((s for s in ch.get('slots') or () if s.get('kits')), None)
        dst = next((s for s in ch.get('slots') or () if not s.get('kits') and s.get('listed') is not False and s['slot'] != worn), None)
        if not src or not dst or FOREIGN in labels:
            continue
        kits = [[k['id'], k['state']] for k in src['kits']]
        edit = lambda label: {ch['key']: {'slots': {dst['slot']: {'kits': kits, 'label': label}}}}   # noqa: E731
        fitted, notes = osh.fit({'kits': kits, 'label': FOREIGN, 'flag': 2}, labels, 0)
        try:
            clean = OE.check(b, edit(fitted['label']))[ch['key']][dst['slot']]
        except fl.FeatureError as e:
            clean = [str(e)]
        if clean:                  # this outfit does not pass under any name (a piece the check does not take): not a name case
            continue
        ok = code_of(OE.check, b, edit(FOREIGN)) == 'bad_label' and fitted['label'] == osh.GENERIC and fitted['flag'] == 0 \
            and fitted['kits'] == kits and {n['what'] for n in notes} == {'label', 'flag'}
        fit_ok += ok
        done += ok
        if not ok:
            fit_bad.append((si, ch['key'], dst['slot'], code_of(OE.check, b, edit(FOREIGN)), fitted['label']))
    fit_saves += bool(done)
check(fit_ok >= 3 and not fit_bad, 'C. an outfit name from another save: the Outfit editor refuses it (bad_label), the fitted name '
      '("Outfit", flag 0, same pieces) passes (%d outfits on %d saves)' % (fit_ok, fit_saves), fit_bad[:3])
check(code_of(S.outfit_code, SAVES[0][1], 'nobody', '00000000') == 'bad_request' and code_of(S.outfit_code, SAVES[0][1], 1, 'xyz') == 'bad_request'
      and code_of(S.outfit_code, SAVES[0][1], 'jason', '12345678') in ('not_offered', 'bad_request'), 'C. outfit_code: a bad character or slot is refused')

# ---------------------------------------------------------------------------------------------------------------- D
print('D. a pasted code through the phone list', flush=True)
PW = nv.PLATE_TEXT_WORDS
# 2026-12-12 (the owner: "all these to community cars people can grab them to there app"): every other ready build of
# the data file (tools/add_community.py; the merged Schutzen and Gauntlet among them) goes in the same way, in this build
_more = [(x['code'], 'ready build ' + x['id']) for x in json.load(open(os.path.join(HERE, 'rims', 'shared_builds.json'), encoding='utf-8'))['builds']
         if x.get('kind') == 'vehicle' and x['code'] not in (BIKE, CAR)]
for code, label in ((BIKE, 'bike'), (CAR, 'car'), *_more):
    r = S.read(code)
    ids = (r['id'], r['id'] + nv.POLICE_SUFFIX)   # 2026-12-12: a police build (the Vice Beach Police Buffalo) is listed as '<id>_police'
    added = None
    for si, (f, b, st) in enumerate(SAVES):
        try:
            cars = nv.save_cars(b)
        except Exception:  # noqa: BLE001
            continue
        if any(c['id'] in ids for c in cars):
            continue
        disk = hashlib.sha256(open(f, 'rb').read()).hexdigest()
        try:
            nb, log = nv.add_phone_cars(b, [r['pick']])           # its own check (_verify_add) runs inside: a refusal raises
        except money.SaveError:
            continue
        added = (si, f, b, nb, log, cars, disk)
        break
    if not check(added is not None, 'D. %s: its pick goes into a save without that model (the writer and its verify pass)' % label):
        continue
    si, f, b, nb, log, cars, disk = added
    after = nv.save_cars(nb)
    was, now = ({(c['id'], c['plate'], c['where'], c['look']) for c in x} for x in (cars, after))
    new = [c for c in after if (c['id'], c['plate'], c['where'], c['look']) not in was]
    want = nv.look_hex([p for p in nv.look_parts(r['parts']) if p not in PW])
    looks = [nv.car_look(nb, c['look']) for c in new if c['look']]
    check(len(after) == len(cars) + 1 and was <= now and len(new) == 1 and new[0]['id'] in ids and log['added'] == [r['id']],
          'D. %s: one car more, nothing else gone' % label, (log.get('added'), [(c['id'], c['where']) for c in new]))
    check(any(x and x['parts'] == want for x in looks), 'D. %s: the new car has exactly the shared words (less any plate word)' % label)
    check(hashlib.sha256(open(f, 'rb').read()).hexdigest() == disk and not any(c['id'] in ids for c in nv.save_cars(open(f, 'rb').read())),
          'D. %s: nothing was written to disk (a fresh load has no such car)' % label)

# ---------------------------------------------------------------------------------------------------------------- E
print('E. the Blue Fur Mascot preset', flush=True)
own = [p for p in NO.catalog()['presets'] if p.get('own') and p.get('pic') == 'jason_blue_fur_mascot']
P = own[0] if len(own) == 1 else None
check(P and P['i'] == 60 and P['nth'] == 1 and P['name'] == 'Blue Fur Mascot' and P['ownTrial'] is True and P['note']
      and P['kits'] == [(int(a, 16), int(s, 16)) for a, s in OUTFIT_KITS] and NO.own_pic('jason_blue_fur_mascot') == P['picSha']
      and hashlib.sha256(open(os.path.join(HERE, 'rims', 'outfits', 'jason_blue_fur_mascot.webp'), 'rb').read()).hexdigest() == P['picSha'],
      'E. preset 60: Jason, the code\'s kits in the code\'s order and states, trial, a note, its picture checked', P and P['i'])
raw = json.load(open(os.path.join(HERE, 'rims', 'outfits.json'), encoding='utf-8'))
ent = next((x for x in raw['presets'] if x['id'] == 'jason_blue_fur_mascot'), {})
check(ent.get('code') == OUTFIT and ent.get('trial') is True and 'given3' in raw['source'], 'E. outfits.json keeps the code, trial and its source line')
wrote = 0
for si, (f, b, st) in enumerate(SAVES):
    if wrote >= 3:
        break
    try:
        nb, rec = NO.apply(b, 1, presets=[60])
    except money.SaveError:
        continue
    lst = NO.outfit_list(nb, 1)
    it = next((x for x in lst['items'] if x['i'] == 60), None)
    ub = NO.undo(nb, rec)
    ub = ub[0] if isinstance(ub, tuple) else ub
    if check(nb != b and it and it['have'] and it['ownTrial'] is True and it['note'] and ub == b,
             'E. save %d: preset 60 written (the list says have, trial, its note), undo gives the same bytes' % si, it):
        wrote += 1
check(wrote >= 3, 'E. the preset on at least 3 real saves (%d)' % wrote)

# ---------------------------------------------------------------------------------------------------------------- F
print('F. routes', flush=True)
builds = json.load(open(os.path.join(HERE, 'rims', 'shared_builds.json'), encoding='utf-8'))['builds']
check([x['id'] for x in builds[:2]] == ['energy_drink_sanchez', 'noose_comet'] and [x['code'] for x in builds[:2]] == [BIKE, CAR]
      and all(x['trial'] is True and x['kind'] == 'vehicle' and x['note'] for x in builds[:2]), 'F. shared_builds.json: the first two builds, trial')
# 2026-12-11 (the owner: "we need community made cars"): tools/add_community.py puts more behind them: every entry is checked
for x in builds:
    _r = S.read(x['code'])
    _p = x.get('pic')
    _b = open(os.path.join(HERE, 'rims', 'shared', x['id'] + '.webp'), 'rb').read() if _p else b''
    check(re.fullmatch('[a-z0-9_]{1,48}', x['id']) and x['kind'] == 'vehicle' and isinstance(x['trial'], bool) and 0 < len(x['name']) <= 60
          and 0 < len(x['note']) <= 400 and x['source'].get('given') and x['source'].get('picture'), 'F. ready build %s: its id, kind, trial mark, name, note and source' % x['id'], x)
    check(_r['kind'] == 'vehicle' and _r['code'] == x['code'] and _r['id'] == x['model'] and _r['pick'] and _r['partsCheck']['ready'] is True,
          'F. ready build %s: its code reads as its model, and it can be added' % x['id'], (_r.get('id'), _r.get('pickWhy')))
    check(('pic' in x) == ('pic_sha256' in x) and (not _p or _p == x['id'] and hashlib.sha256(_b).hexdigest() == x['pic_sha256'] and S.pic_bytes(_p) == _b),
          'F. ready build %s: its picture is there with the sha256 the file names (or it has none yet)' % x['id'], _p)
check(len({x['id'] for x in builds}) == len(builds) == len({(y['model'], tuple(sorted(re.findall('.{8}', y['parts'])))) for y in (S.read(x['code']) for x in builds)})
      and set(os.listdir(os.path.join(HERE, 'rims', 'shared'))) == {x['pic'] + '.webp' for x in builds if x.get('pic')},
      'F. ready builds: no id twice, no car twice; rims/shared holds exactly the pictures the file names')
_root = os.path.dirname(HERE)
_ps = open(os.path.join(_root, 'update_app.ps1'), encoding='utf-8-sig').read()
check('engine\\rims\\shared_builds.json;engine\\rims' in _ps and 'engine\\rims\\shared\\*.webp;engine\\rims\\shared' in _ps
      and 'engine\\rims\\outfits\\*.webp;engine\\rims\\outfits' in _ps, 'F. update_app.ps1 bundles shared_builds.json and its pictures')
_nt = open(os.path.join(_root, 'NOTICE.md'), encoding='utf-8').read()
check('`engine/vehiclecode.py`, a MODIFIED version' in _nt and '`engine/sgx/vehicleshare_data.py`' in _nt
      and 'vehicleshare_data.py' in open(os.path.join(HERE, 'sgx', 'SOURCE.txt'), encoding='utf-8').read()
      and 'MODIFIED part of Save Garage 1.56.0' in open(os.path.join(HERE, 'vehiclecode.py'), encoding='utf-8').read(),
      'F. NOTICE.md, sgx/SOURCE.txt and the file\'s header say what was taken from Save Garage 1.56.0 and that it is modified')
pk = S.picks()
check([(p['id'], p['problem'], p['pic'], p['read']['id']) for p in pk[:2]] == [('energy_drink_sanchez', None, 'energy_drink_sanchez', 'sanchez'),
                                                                                ('noose_comet', None, 'noose_comet', 'cometretro')], 'F. picks(): both read', pk[:2])
check([(p['id'], p['name'], p['note'], p['trial'], p['problem'], p['pic'], (p['read'] or {}).get('id')) for p in pk]
      == [(x['id'], x['name'], x['note'], x['trial'], None, x.get('pic'), x['model']) for x in builds], 'F. picks(): every ready build, in the file\'s order, read')
from http.server import ThreadingHTTPServer  # noqa: E402
import app  # noqa: E402
TMP = tempfile.mkdtemp(prefix='share-codes-')
srv = None
try:
    def _has_outfit(bx):
        try:
            return any(s.get('kits') for ch in OE.read(bx)['characters'] if not ch.get('problem') for s in ch.get('slots') or ())
        except Exception:  # noqa: BLE001
            return False
    fs, bs, sts = next((s for s in SAVES if s[2] and s[2].get('cols') and any(c.get('k') for c in nv.my_cars(s[2])) and _has_outfit(s[1])),
                       SAVES[0])
    inner = 'SARC0000'
    open(os.path.join(TMP, inner), 'wb').write(bs)
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, session=TMP,
                     user={'id': 'ABCD1234', 'name': 'user'}, slots=[{'file': 'sdimg_SAVEDATASARC0000', 'inner': inner, 'dir': TMP, 'items': [], 'locked': False, 'modified': False,
                             'changes': []}])
    srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(path):
        try:
            with op.open(urllib.request.Request('http://127.0.0.1:%d%s' % (port, path)), timeout=30) as fh:
                return fh.status, fh.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def post(path, body):
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        try:
            with op.open(r, timeout=60) as fh:
                return fh.status, json.loads(fh.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b'{}')

    for x in (x for x in builds if x.get('pic')):
        s_, data = get('/pic/share/%s.webp' % x['pic'])
        check(s_ == 200 and hashlib.sha256(data).hexdigest() == x['pic_sha256'] and data[:4] == b'RIFF' and data[8:12] == b'WEBP',
              'F. GET /pic/share/%s.webp: its checked bytes' % x['pic'], s_)
    s_, data = get('/pic/o/jason_blue_fur_mascot.webp')
    check(s_ == 200 and hashlib.sha256(data).hexdigest() == P['picSha'], 'F. GET /pic/o/jason_blue_fur_mascot.webp: its checked bytes', s_)
    check(all(get(p)[0] == 404 for p in ('/pic/share/nope.webp', '/pic/share/Noose_comet.webp', '/pic/share/noose_comet.png',
                                          '/pic/share/..%2fshared_builds.webp', '/pic/share/noose-comet.webp', '/pic/share/.webp',
                                          '/pic/share/jason_blue_fur_mascot.webp')), 'F. a wrong stem: 404')
    alt = os.path.join(TMP, 'engine')
    os.makedirs(os.path.join(alt, 'rims', 'shared'))
    shutil.copy(os.path.join(HERE, 'rims', 'shared_builds.json'), os.path.join(alt, 'rims'))
    pic = open(os.path.join(HERE, 'rims', 'shared', 'noose_comet.webp'), 'rb').read()
    open(os.path.join(alt, 'rims', 'shared', 'noose_comet.webp'), 'wb').write(pic[:-1] + bytes([pic[-1] ^ 1]))
    shutil.copy(os.path.join(HERE, 'rims', 'shared', 'energy_drink_sanchez.webp'), os.path.join(alt, 'rims', 'shared'))
    real_dir = S._engine_dir
    S._engine_dir = lambda: alt
    try:
        check(get('/pic/share/noose_comet.webp')[0] == 404 and S.pic_bytes('noose_comet') is None
              and get('/pic/share/energy_drink_sanchez.webp')[0] == 200, 'F. a changed picture: 404 (the unchanged one still 200)')
    finally:
        S._engine_dir = real_dir
    s_, j = post('/api/share_read', {'text': CAR})
    check(s_ == 200 and j['kind'] == 'vehicle' and j['id'] == 'cometretro' and j['pick'] == rc['pick'], 'F. POST /api/share_read: a car', (s_, j))
    s_, j = post('/api/share_read', {'text': OUTFIT})
    check(s_ == 200 and j['kind'] == 'outfit' and j['target']['kits'] == OUTFIT_KITS, 'F. POST /api/share_read: an outfit', s_)
    check([post('/api/share_read', {'text': t})[1].get('error') for t in (flip(BIKE, 20), '', 'SGV7-AAAA', None, 'x' * 40000)]
          == ['share_checksum', 'share_empty', 'share_version', 'share_empty', 'share_too_long'], 'F. POST /api/share_read: refusals 409 {error}')
    s_, j = get('/api/share_picks')
    s2, j2 = post('/api/share_picks', {})
    check(s_ == 200 and s2 == 200 and json.loads(j)['picks'] == j2['picks'] and [x['id'] for x in j2['picks']] == [x['id'] for x in builds],
          'F. GET and POST /api/share_picks')
    k = next(c['k'] for c in nv.my_cars(sts) if c.get('k') and code_of(S.car_code, bs, c['k']) == 'ok')
    s_, j = post('/api/share_car_code', {'slot': 'sdimg_SAVEDATASARC0000', 'key': k})
    check(s_ == 200 and vc.decode(j['code']) == j['car'] and j['key'] == k, 'F. POST /api/share_car_code: a code that decodes to the car', (s_, j))
    check(post('/api/share_car_code', {'slot': 'sdimg_SAVEDATASARC0000', 'key': 'nothex'})[1].get('error') == 'bad_request'
          and post('/api/share_car_code', {'slot': 'nope', 'key': k})[1].get('error') == 'bad_slot'
          and post('/api/share_car_code', {'slot': 'sdimg_SAVEDATASARC0000', 'key': 'ffffffff'})[1].get('error') == 'stale_item',
          'F. POST /api/share_car_code: bad key, bad slot, no such car')
    rr = OE.read(bs)
    who, sl = next(((ch['key'], s['slot']) for ch in rr['characters'] if not ch.get('problem') for s in ch.get('slots') or ()
                    if s.get('kits')), (None, None))
    s_, j = post('/api/share_outfit_code', {'slot': 'sdimg_SAVEDATASARC0000', 'who': who, 'outfit': sl})
    check(s_ == 200 and osh.decode(j['code'])['kits'] == OE.export(bs, who, sl)['kits'], 'F. POST /api/share_outfit_code', (s_, j))
    check(post('/api/share_outfit_code', {'slot': 'sdimg_SAVEDATASARC0000', 'who': 'bob', 'outfit': sl})[1].get('error') == 'bad_request',
          'F. POST /api/share_outfit_code: a bad character -> bad_request')
    check(open(os.path.join(TMP, inner), 'rb').read() == bs, 'F. the routes wrote nothing')
finally:
    if srv:
        srv.shutdown()
        srv.server_close()
    shutil.rmtree(TMP, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------------------- G
# review 2026-12-11: the files of this change name no work folder of a session (they go into the GitHub export)
import re  # noqa: E402
_PRIV = re.compile('scratch' + 'pad|claude[\\\\/\', ]+s[\\\\/\', ]+\\d', re.I)
_mine = ['sharecodes.py', 'vehiclecode.py', 'test_share_codes.py', os.path.join('sgx', 'vehicleshare_data.py'), os.path.join('sgx', 'outfitshare.py'),
         os.path.join('rims', 'shared_builds.json'), os.path.join('rims', 'outfits.json')]
_hits = [f for f in _mine if _PRIV.search(open(os.path.join(HERE, f), encoding='utf-8').read())]
check(not _hits, 'G. no file of the share codes names a session work folder', _hits)
# the cross-check runs only where SAVE_GARAGE_ENGINE names Save Garage 1.56.0's engine folder; else it is SKIPPED (said again
# in the last line, so a run without it is never mistaken for a full one)
SG = os.environ.get('SAVE_GARAGE_ENGINE') or ''
G_SKIPPED = not (SG and os.path.isfile(os.path.join(SG, 'vehicleshare.py')))
if G_SKIPPED:
    print('G. SKIPPED: Save Garage 1.56.0 engine folder not given (set SAVE_GARAGE_ENGINE to run the cross-check)', flush=True)
else:
    print('G. cross-check with Save Garage 1.56.0 itself (a separate python -I -B process)', flush=True)
    CHILD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import vehicleshare as VS
import featurelib as FL
job = json.loads(sys.stdin.read())
out = {'codes': [], 'cars': [], 'export': [], 'verdict': [], 'wrong': [], 'made': []}
for c in job['verdict']:
    try:
        VS.catalogue_check(VS.decode(c))
        out['verdict'].append([None, None])
    except FL.FeatureError as e:
        d = getattr(e, 'detail', None)
        out['verdict'].append([str(e), None if d is None else str(d)])
    except Exception as e:
        out['verdict'].append(['EXC %s' % type(e).__name__, str(e)[:200]])
for c in job['codes']:
    car = VS.decode(c)
    out['codes'].append({'car': car, 'again': VS.encode(car)})
    # every word its import calls a body part of another car (catalogue_check itself stops at the first one)
    mh = int(car['model'], 16)
    owners, own = VS._body_owners(), VS._own_words(mh)
    out['wrong'].append(['%08x' % w for w in (int(x, 16) for x in car['words'])
                         if w in owners and mh not in owners[w] and w not in own])
for c in job.get('made') or []:
    car = VS.decode(c)
    mh = int(car['model'], 16)
    owners, own = VS._body_owners(), VS._own_words(mh)
    out['made'].append(['%08x' % w for w in (int(x, 16) for x in car['words'])
                        if w in owners and mh not in owners[w] and w not in own])
for code, car in job['cars']:
    try:
        out['cars'].append({'enc': VS.encode(car), 'dec': VS.decode(code)})
    except Exception as e:
        out['cars'].append({'error': '%s %s' % (type(e).__name__, e)})
for path, keys in job['saves']:
    b = open(path, 'rb').read()
    for k in keys:
        try:
            r = VS.export(b, k)
            out['export'].append([path, k, r['code']])
        except Exception as e:
            out['export'].append([path, k, 'refused %s' % e])
print(json.dumps(out))
'''
    d = tempfile.mkdtemp(prefix='sg-cross-')
    try:
        sp = os.path.join(d, 'sg_cross.py')
        open(sp, 'w', encoding='utf-8').write(CHILD)
        by_save = {}
        for si, k, code, car in MADE:
            by_save.setdefault(SAVES[si][0], []).append(k)
        # a tracker stored under the car (a row, not a word): the pick here drops every row, Save Garage refuses the code
        _tslot = '%08x' % (vc.J('slotid_vmod_%s_base_tracker' % g.MODELS[int(cb['model'], 16)]['name']) & 0xffffffff)
        _trow = vc.encode(dict(cb, rows=cb['rows'] + [['%08x' % sorted(g.TRACKER_ITEMS)[0], _tslot, False, 1]]))
        VERDICT = [BIKE, CAR] + EDITION + TRACKED + [_trow] + [code for _, _, code, _ in MADE]
        job = {'codes': [BIKE, CAR], 'cars': [[code, car] for _, _, code, car in MADE],
               'saves': [[p, ks] for p, ks in by_save.items()], 'verdict': VERDICT,
               'made': [code for _, _, code, _ in MADE] + FORGED}
        p = subprocess.run([sys.executable, '-I', '-B', sp, SG], input=json.dumps(job), capture_output=True, text=True, timeout=900, cwd=d)
        res = json.loads(p.stdout) if p.returncode == 0 else None
        check(res is not None, 'G. Save Garage\'s vehicleshare runs', p.stderr[-600:])
        if res:
            check([x['car'] for x in res['codes']] == [cb, cc] and [x['again'] for x in res['codes']] == [BIKE, CAR],
                  'G. the two codes: Save Garage decodes the same cars and encodes the same text')
            diff = [i for i, (x, (_, _, code, car)) in enumerate(zip(res['cars'], MADE)) if x.get('enc') != code or x.get('dec') != car]
            check(not diff, 'G. every car code made here (%d): Save Garage encodes our car to the same code and decodes our code to the same car'
                  % len(MADE), [res['cars'][i] for i in diff[:3]])
            ours = {(SAVES[si][0], k): code for si, k, code, _ in MADE}
            same = [x for x in res['export'] if not x[2].startswith('refused')]
            differ = [(x[1], x[2][:40], ours[(x[0], x[1])][:40]) for x in same if x[2] != ours[(x[0], x[1])]]
            why = {}
            for x in res['export']:
                if x[2].startswith('refused'):
                    why[x[2]] = why.get(x[2], 0) + 1
            check(same and not differ, 'G. Save Garage\'s own export of the same cars: the same codes (%d equal; %d it refuses: %s)'
                  % (len(same) - len(differ), len(res['export']) - len(same), why), differ[:3])
            # its import's verdict (catalogue_check) on the codes of this test
            vd = dict(zip(VERDICT, (tuple(x) for x in res['verdict'])))
            as_sg = lambda v: {'refused': v[0], 'detail': v[1]}   # noqa: E731
            check(len(res['verdict']) == len(VERDICT) and as_sg(vd[BIKE]) == SG_BIKE and as_sg(vd[CAR]) == SG_CAR,
                  'G. Save Garage\'s import on the two codes: the bike passes, the Comet is refused (share_wrong_part ea9e88a1), as the demo and part A say',
                  (vd[BIKE], vd[CAR]))
            # the Comet's note for users names how many (second review 2026-12-11): the number is Save Garage's own tables'
            _cn = next(x['note'] for x in builds if x['id'] == 'noose_comet')
            _w = res.get('wrong') or [None, None]
            check(_w[0] == [] and isinstance(_w[1], list) and len(_w[1]) == 4 and _w[1][0] == SG_CAR['detail']
                  and 'Four of its parts are parts of another car' in _cn,
                  'G. the Comet\'s note says "Four of its parts are parts of another car": Save Garage\'s tables give four such '
                  'part words (the first is the one its import names); the bike has none', (_w, _cn[:70]))
            ported = [(c[:14], vd[c][0], S.read(c)['pickWhy'], bool(S.read(c)['pick'])) for c in EDITION + TRACKED]
            check([x[1] for x in ported] == ['share_edition_car'] * len(EDITION) + ['share_tracker'] * len(TRACKED)
                  and all(x[1] == x[2] and not x[3] for x in ported),
                  'G. an edition car, a tracker word, the marker word: Save Garage refuses each, and read() gives no pick for the same reason', ported)
            _rt = S.read(_trow)
            check(vd[_trow][0] == 'share_tracker' and _rt['pick'] == rb['pick'] and _rt['notCarried']['rows'] == rb['notCarried']['rows'] + 1,
                  'G. a tracker stored under the car: Save Garage refuses the code (share_tracker); the pick here leaves every stored item out, the tracker too',
                  (vd[_trow], _rt['pickWhy'], _rt['notCarried']))
            made = [vd[code] for _, _, code, _ in MADE]
            mwhy = {}
            for v in made:
                mwhy[v[0] or 'passes'] = mwhy.get(v[0] or 'passes', 0) + 1
            exc = [v for v in made if (v[0] or '').startswith('EXC')]
            held = [(code[:14], vd[code][0], S.read(code)['pickWhy']) for _, _, code, _ in MADE
                    if vd[code][0] in ('model_held_back', 'share_edition_car', 'share_tracker') and S.read(code)['pick']]
            check(made and not exc and not held, 'G. Save Garage\'s import on every car code made here (%d): %s; none it refuses as an edition car, '
                  'a held-back model or a tracker has a pick here' % (len(made), ', '.join('%s %d' % kv for kv in sorted(mwhy.items()))), (exc[:2], held[:3]))
            # 2026-12-11 (F1): the ported rule (vehiclecode.wrong_parts) against Save Garage 1.56.0's own lists, word for
            # word, on every car code made here and on the forged ones of part B. The same words where this engine/sgx
            # has the lists of that generation (garagemods.SHARED: 1.55.0 and later); with older lists a few codes may
            # differ, and the forged ones must still get the same yes or no
            _gc = [c for _, _, c, _ in MADE] + FORGED
            _ow = [['%08x' % w for w in vc.wrong_parts(int(x['model'], 16), [int(y, 16) for y in x['words']])] for x in map(vc.decode, _gc)]
            _th = res.get('made') or []
            _new = hasattr(gm, 'SHARED')
            _df = [(c[:14], a[:2], b[:2]) for c, a, b in zip(_gc, _ow, _th) if (a != b if _new else bool(a) != bool(b))]
            # with older lists the ported rule may miss a word Save Garage 1.56.0 refuses; it never names one 1.56.0 accepts
            _more = [(c[:14], sorted(set(a) - set(b))[:2]) for c, a, b in zip(_gc, _ow, _th) if set(a) - set(b)]
            check(len(_th) == len(_gc) and (not _df if _new else len(_df) * 50 <= len(_gc)) and not _more
                  and [bool(x) for x in _th[len(MADE):]] == [bool(x['partsCheck']['wrongSg']) for x in FORGED_R],
                  'G. a body part of another car: the ported rule and Save Garage 1.56.0\'s own lists %s on every car code made here '
                  'and every forged one (%d codes; %d with such a part; %d differ); it names no word that 1.56.0 accepts'
                  % ('name the same words' if _new else 'give the same yes or no (older lists here: up to 2% may differ)',
                     len(_gc), sum(1 for x in _th if x), len(_df)), (_df[:3], _more[:3]))
    finally:
        shutil.rmtree(d, ignore_errors=True)

print('%d passed, %d failed (%.0f s)%s' % (passed, failed, time.time() - T0,
                                           '; G SKIPPED (no Save Garage cross-check: set SAVE_GARAGE_ENGINE)' if G_SKIPPED else ''))
sys.exit(1 if failed else 0)
