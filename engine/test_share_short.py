"""2026-12-11 Trial: the short share codes of Save Garage 1.57.0 (SG2-L-/SG2-J- outfits, SGV2- cars; engine/sharecodes.py,
engine/vehiclecode.py, engine/sgx/sharecode2.py and sharecode2_data.py; Save Garage by NotHGM, GPL-3.0). A plain script:
PASS/FAIL counts, exit 0 only when every check passes. No network, no PS5; the real saves are read into memory only.
The long codes have their own test, engine/test_share_codes.py.

  A examples   the codes of his documentation and tests hold what they say there, long and short alike, and the short
               code made here is the very text he gives; his tables are unchanged
  B refusals   damaged, cut, too long, of another kind or version, forged behind a right checksum, a car preset (SGP):
               one known code each, fast, nothing else raised; a small fuzz (fixed seed); a text with more codes than one
  C same rules a short code of a forged car (tracker, marker, edition, held back, another car's part, hardly a car) gets
               exactly the answer its long code gets: no new way into a save
  D data       every build and outfit Save Garage has here: both codes read back exactly; the page's demo (ui/mock.js)
               holds the engine's own short codes
  E saves      each own car and each own outfit of the 8 real saves: its long and its short code read back the same, and
               the code of a car comes with what reading it will say (pickWhy, saveGarage)
  F writing    a short-code car through the phone list and a short-code outfit through the Outfit editor (the writers of
               today, with their own checks), read back from the new save; a save refuses an outfit only for a
               piece its code names (mayRefuse); nothing on disk changes

python engine/test_share_short.py"""
import base64, glob, hashlib, json, os, random, re, struct, sys, time, zlib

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
from sgx import garagelooks as gl  # noqa: E402
from sgx import outfitdata as od  # noqa: E402
from sgx import outfiteditor as OE  # noqa: E402
from sgx import outfitshare as osh  # noqa: E402
from sgx import sharecode2 as sc2  # noqa: E402
from sgx import sharecode2_data as D  # noqa: E402
from sgx import standoutdata as sd  # noqa: E402
from sgx import vehicleshare_data as vd  # noqa: E402

passed = failed = 0
T0 = time.time()
R = random.Random(20261211)
READ_ERR = set(S.ERRORS)
BASE, GENERIC = '44e21c90', 'cbe62f7c'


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


def long_outfit(code):
    """An SG1 code read here by the layout in Save Garage's documentation, apart from the engine's own reader."""
    raw = base64.urlsafe_b64decode(code[6:] + '=' * (-len(code[6:]) % 4))
    body, (crc,) = raw[:-4], struct.unpack('>I', raw[-4:])
    assert zlib.crc32(b'SG1' + code[4].encode() + body) == crc
    label, flag, ns = struct.unpack_from('>IHB', body, 0)
    st = struct.unpack_from('>%dI' % ns, body, 7)
    kits = [struct.unpack_from('>IB', body, 8 + 4 * ns + 5 * i) for i in range(body[7 + 4 * ns])]
    return {'character': {'L': 'lucia', 'J': 'jason'}[code[4]], 'label': '%08x' % label, 'flag': flag,
            'kits': [['%08x' % a, '%08x' % st[i]] for a, i in kits]}


def held(r):
    """What read() says an outfit code holds, in the same shape."""
    return {'character': r['who'], 'label': r['label'], 'flag': r['flag'], 'kits': [[k['item'], k['state']] for k in r['kits']]}


def v2_code(fields):
    """An SGV2 code of raw bit fields [(value, bits)] with the right checksum."""
    w = sc2.Writer()
    for x, n in fields:
        w.put(x, n)
    return 'SGV2-' + sc2.to_base62('SGV2', *w.bits())


def sg2_code(letter, fields):
    w = sc2.Writer()
    for x, n in fields:
        w.put(x, n)
    return 'SG2-%s-%s' % (letter, sc2.to_crockford('SG2' + letter, *w.bits()))


# ---------------------------------------------------------------------------------------------------------------- A
print('A. the examples of his documentation and tests', flush=True)
# docs/outfit-share.md and docs/vehicle-share.md of 1.57.0: the same outfit or car as a long and as a short code
L1, L2 = 'SG1-L-y-YvfAAAAUTiHJACXWG6WwDrKGmPAKUKekY', 'SG2-L-VD32B-G0G02-0GJF7-4'
J1 = 'SG1-J-9ZvCagAAAkTiHJD0-kD2CyoEMqYAmMRPMAADtJ4PAb37awUAa_vcGgCpbGSGAPY0P4cArXL7fgB4JMonAHs9wD0AyQbhyACvHFW5'
J2 = 'SG2-J-FAQDD-KGR0G-JXWM2-M11JM-RV5R0-V21XG-TW1F5-2MPRS-460TX-02F1A-X04R0-2H0'
V1, V2 = 'SGV1-FhhjRWW-kXhAAHHXYkngEbT_ZKfAAT5qFTVw6jm2oQ', 'SGV2-2ZAbMvKe0grHj068jSPNDSQ4YBNuPns'
# tests/test_outfit_share_chat.py of 1.57.0: ten outfit codes as they were posted in a chat, all Lucia's
CHAT = ['SG1-L-' + x for x in (
    'y-YvfAACA0TiHJACZZTNHi8INAfpG5bxAMz_zu8ADbYPrwDrCbyHABJRD0UAXfeMbgECwEmsAgNdYWs', 'WiO10AACAh4vCDRE4hyQB2Ap3-0AzP_O7wF5a6toAekblvEBEaG9zwFdYbpbATwbH5kBhKefNw',
    '6YFtdwAAAUTiHJAHJbrAiwBoquDSABAvLS4AzP_O7wDpG5bxAPu3h5oAqp3s7wAT4aYE', '5d5LTQAAA0TiHJDr_Vm1Hi8INAldYbpbABGhvc8AE3dOXgBGFfhsACbG8-UAzP_O7wAK4ll7AHlrq2gBbet7cAJTWjTq',
    'hFrWCQAAAkTiHJAeLwg0Bk9KEkYAd9pf-wBGFfhsAG3re3ABeWuraADM_87vALM67gg', 'bXkg-AAABETiHJAeLwg0yGGZVfioA0YK6RuW8QDM_87vAOV4PxABQzZyDAC2bbYeAEbDiAECpuRaxgAsHPsBABlvWk8AhglCAQMSmqwa',
    'y-YvfAABA0TiHJBMKB9yHi8INAdlOdtJAO4VbX4BvG_sZABt63twAsz_zu8AVL9fLAA2Z1K8AFeMrKE', 'y-YvfAAAAkTiHJAeLwg0CHlrq2gAutNmFAARob3PAEYV-GwAKSjGlABdYbpbAGOTtnQAbet7cAHBqAGq',
    '5d5LTQAAA0TiHJDr_Vm1Hi8INAoRob3PAEYV-GwAJsbz5QDM_87vAAriWXsAeWuraAFt63twApP3V5AAXWG6WwBIN61bAH55NsY', 'BQ9uNwAAAkTiHJDr_Vm1CRGhvc8AX7xbnwDM_87vAF1hulsAs0jFYgCqnezvAD7zLn0A6RuW8QB5a6toAfBZMb0')]
# tests/test_anime_akane_157.py: a car a player shared (an Akane with its anime wrap), its plate made neutral there
AKANE = ('SGV1-h3fuQ4NwrEUnUYAAAhiABOc2cJzIK6_YcCdAFkeJcebEMh_ggID-bUmaIJcxqptLhXLs-ohFF4_IBbGA3mlPIuBPgCYBj_yZ-sMBD4v'
         'Jwtn0miCw_SHnVhEnTZlaADNzig7XW1FQvIY6V8kBY0mGbkyZD-V45_PkEdkb_kHPExeDFoAQdP4yoo_fQLZVsQKv6qLioYBOX-yrc9vHfn3OBd'
         'DitV6rIZsL2RDeftA3HW_K_kJPlrIzeb_i7MNR7M-BBgO4FHiBcHpOVafckqo2_kfO9G9MYLqP5JPwmn0lKaNngxNbYvipjDxfNuqIjlA1z31CH'
         'kydk174XUPCbGM_oLyna2Py2MmPMcBIQobCDxgX4CKAHcsAqtFk94BRDwokFmuo6xAwDJFfp2gQ0ujpjCmfMpsGkAIWZC6itjVWz6K9JjQuoWDXg'
         'Y_3WdDcBUAHjHbJuHEwAHDQAFkAbjlhp9YH_g0ADCIMY0UqpJIihOb1G9d0lABUhAAYeADQGEAYPN3C7UodgAmOAAaOkttBUDGwAIHyyiJVSiQAx'
         'WSBUA')
r1, r2 = S.read(L1), S.read(L2)
check(r1 == r2 and held(r2) == {'character': 'lucia', 'label': GENERIC, 'flag': 0, 'kits': [['5d61ba5b', BASE], ['eb28698f', BASE]]}
      and r2['labelName'] == 'Outfit' and r2['code'] == L1 and r2['target'] == {'kits': [['5d61ba5b', BASE], ['eb28698f', BASE]], 'label': GENERIC, 'flag': 0},
      'A. docs, Lucia: two garments named "Outfit", the same answer for SG1 and SG2', r2)
r1, r2 = S.read(J1), S.read(J2)
check(r1 == r2 and held(r2) == long_outfit(J1) and (r2['who'], r2['nth'], r2['label'], r2['flag'], len(r2['kits'])) == ('jason', 1, 'f59bc26a', 0, 11)
      and r2['code'] == J1, 'A. docs, Jason: a look of 11 pieces, the same answer for SG1 and SG2', r2)
r1, r2, c2 = S.read(V1), S.read(V2), vc.decode2(V2)
check(r1 == r2 and c2 == vc.decode(V1) and (c2['model'], c2['preset'], c2['name'], c2['plate'], len(c2['words']), c2['words'][:3])
      == ('16186345', '00000000', ['18da80ad', 'f476ce8c'], 'GT3  RSS', 141, ['1135de7f', '240dea09', '6e9df9e4'])
      and c2['rows'] == [['53511513', '23c538be', False, 1], ['d543d54b', '9a854d5c', False, 1]]
      and (r2['id'], r2['plate'], r2['appName'], r2['n'], r2['rows'], r2['base'], r2['pickWhy']) == ('chavosxs', 'GT3  RSS', 'Dream Car', 141, 2, 'donor', None)
      and r2['pick'] == 'chavosxs|x=' + ''.join(c2['words']) and r2['code'] == V1,
      'A. docs, a car: Chavos XS "Dream Car", plate GT3  RSS, 141 parts, 2 rows, the same answer for SGV1 and SGV2', (r1 == r2, c2, r2))
check((S.short_outfit(L1), S.short_outfit(J1), S.short_car(vc.decode(V1))) == (L2, J2, V2), 'A. the short codes made here are the very texts of his documentation')
bad = []
for c in CHAT:
    o, s2 = long_outfit(c), S.short_outfit(c)
    if o['character'] != 'lucia' or held(S.read(c)) != o or not s2 or len(s2) >= len(c) or S.read(s2) != S.read(c) or S.read('My look\nCode: **%s**.' % s2) != S.read(c):
        bad.append(c[:20])
check(not bad and long_outfit(CHAT[1])['flag'] == 2 and long_outfit(CHAT[1])['label'] == '5a23b5d0',
      'A. his ten chat codes: read as written, and the same as short codes, in a chat message too', bad)
ak = vc.decode(AKANE)
s2 = S.short_car(ak)
check((ak['model'], ak['preset'], ak['name'], ak['plate'], len(ak['words']), len(ak['rows'])) == ('%08x' % (g.J('akane') & 0xffffffff), '06e1588a', ['00000000'] * 2, 'SGV  157', 156, 20)
      and '31c04842' in ak['words'] and vc.code_base(AKANE) is None and s2 and vc.decode2(s2) == ak and S.read(s2) == S.read(AKANE),
      'A. his shared Akane: preset 06e1588a, plate SGV  157, 156 parts with the anime wrap, 20 rows, the same as a short code', (ak['plate'], s2))
# the checksum his generator makes (tools/gen_sharecode2_data.py): numbers little-endian, the row items as text
crc = lambda v: zlib.crc32(b''.join(struct.pack('<I', x) if isinstance(x, int) else ('%08x%08x%s' % x).encode() for x in v)) & 0xffffffff
SET1 = {'garments': (12072, 0x70cd0d46), 'states': (84, 0xffe9078d), 'labels': (70, 0x54de4ba1), 'models': (334, 0x12774e0a), 'presets': (282, 0x957dbd50),
        'words': (1736, 0x0dafdc21), 'items': (1737, 0x45ec207b), 'suffixes': (7, 0x4bbe755f), 'rowitems': (7550, 0x5be8080b), 'pslots': (58, 0x1e2b4431), 'parts': (9931, 0x7a4ae2d7)}
got = {t: (len(v), crc(v) if t != 'suffixes' else zlib.crc32('\n'.join(v).encode())) for t, v in D.TABLES.items()}
check(got == SET1 and D.VERSIONS == ({t: n for t, (n, _) in SET1.items()},) and D.SET1_CRC == {t: c for t, (_, c) in SET1.items()} and sc2.SETS == 1, 'A. his tables: set 1 as he pins it (counts and checksums)', got)
heads = [open(os.path.join(HERE, 'sgx', f), encoding='utf-8').read(400) for f in ('sharecode2.py', 'sharecode2_data.py')]
src = open(os.path.join(HERE, 'sgx', 'SOURCE.txt'), encoding='utf-8').read()
# 2026-12-11: engine/sgx is the whole of 1.57.0 now; SOURCE.txt names its commit once for all the modules it copied
check(all('0962b68de5fd' in h and 'Save Garage module' in h for h in heads) and 'Commit: 0962b68de5fd36df0a4a9c74e8023f5398702651 Version 1.57.0' in src
      and '1ce831edcaab' not in src,
      'A. both files and engine/sgx/SOURCE.txt name Save Garage 1.57.0 and its commit', src[:300])

# ---------------------------------------------------------------------------------------------------------------- B
print('B. refusals', flush=True)
flat = lambda c: c[:6] + c[6:].replace('-', '')
for same in (L2.lower(), flat(L2), L2[:6] + L2[6:].replace('-', ' '), L2.replace('0', 'O').replace('1', 'l'), '`%s`' % L2, '> ' + L2, '||%s||' % L2, '__%s__' % L2,
             '_%s_' % L2, '~~%s~~' % L2, L2[:12] + '\n' + L2[12:], L2 + '\nnice one, wear it', 'Code: %s.' % L2, L2.replace('-', '‐'), L2[:9] + '​' + L2[9:]):
    if code_of(S.read, same) != 'ok' or S.read(same) != S.read(L1):
        check(False, 'B. an outfit code as people paste it: %r' % same, code_of(S.read, same))
        break
else:
    check(True, 'B. an outfit code as people paste it: any case, with or without dashes, spaces, chat markup, a phone\'s dashes, words behind it')
for same in ('`%s`' % V2, '**%s**' % V2, '__%s__' % V2, '_%s_' % V2, V2[:14] + '\n' + V2[14:], V2[:9] + ' ' + V2[9:20] + '\n' + V2[20:] + '\nlook at this car',
             'my car: %s, enjoy' % V2, 'sgv2-' + V2[5:], V2.replace('-', '–')):
    if code_of(S.read, same) != 'ok' or S.read(same) != S.read(V1):
        check(False, 'B. a car code as people paste it: %r' % same, code_of(S.read, same))
        break
else:
    check(True, 'B. a car code as people paste it: chat markup, line breaks and spaces in it, words behind it')
want = {'share_checksum': [L2[:-1], L2 + '0', L2 + 'A', L2 + 'U', L2[:-1] + '5', L2.replace('SG2-L-', 'SG2-J-'), 'SG2-L-', 'SG2-L-0000', 'SG2-L-!', L2.replace('SG2-', 'SG1-'),
                           L1.replace('SG1-', 'SG2-'), V2[:-1], V2 + '0', V2[:20], V2[:12] + '_' + V2[13:], V2[:12] + '-' + V2[13:], 'SGV2-', 'SGV2-A', 'SGV2-0' + V2[5:],
                           'SGV2-' + 'Z' * 6, V2.replace('SGV2-', 'SGV1-'), V1.replace('SGV1-', 'SGV2-')],
        'share_version': [L2.replace('SG2-', 'SG3-'), L2.replace('SG2-', 'SG0-'), V2.replace('SGV2-', 'SGV3-'), 'SGV0-AAAA'],
        'share_bad_code': [L2.replace('SG2-L-', 'SG2-X-')],
        'share_not_code': ['hello', 'https://example.com/' + V2, 'x' + L2, 'SG2L' + L2[5:], 'SGV-AAAA', 'SGP-AAAA', 'a SGP3 preset'],
        'share_preset_code': ['SGP1-AAAAAAAAAAAAAAAAAAAA', 'SGP2-AAAAAAAAAAAAAAAAAAAA', 'SGP3-0AB12-CDE34-FGH56', 'my preset: **sgp3-0ab12-cde34**', '_SGP3-0AB12-CDE34_', 'SGP9-Z'],
        'share_too_long': ['SG2-L-' + 'A' * 2000, 'SGV2-' + 'A' * 9000, L2 * 1400],
        'share_empty': ['', '  \n', None]}
if os.path.exists(os.path.join(HERE, 'partscode.py')):      # an editor that reads the car parts codes too (its own module): the
    preset = want.pop('share_preset_code')                  # made-up ones above are damaged there, SGP9 is a newer version
    want['share_checksum'] += preset[:-1]
    want['share_version'] += preset[-1:]
bad = [(k, str(t)[:40], code_of(S.read, t)) for k, ts in want.items() for t in ts if code_of(S.read, t) != k]
check(not bad, 'B. damaged, cut, too long, another version or kind, a car preset (SGP): each with its own code (%d texts)' % sum(map(len, want.values())), bad)
check(S.read('SGP3-0AB12-CDE34 and the car ' + V2) == S.read(V1) and S.read('SGP3-0AB12-CDE34 and the look ' + L2) == S.read(L1),
      'B. a text with a car preset and a car or outfit code: the car or outfit is read')
# review 2026-12-11: more codes than one in a text. The first that can be read counts, in the order they stand there, and
# 'others' says how many more there are (before, a car code won over an outfit code without a word, and a cut code stopped
# the right one after it). The same car or outfit again, as its long and its short code, is no other code
cutV, cutL = V2[:-5], L2[:-2]
many = {'a car, then an outfit': ('my car %s and my outfit %s' % (V2, J2), V1, 1), 'an outfit, then a car': ('%s\n%s' % (L1, V1), L1, 1),
        'long codes, one chat line': ('**%s** / **%s** enjoy' % (V1, J1), V1, 1), 'a cut code, then the right one': (cutV + '\nsorry, this one: ' + V2, V1, 1),
        'a cut long code, then the right one': (V1[:-9] + ' ' + V1, V1, 1), 'a cut car, then an outfit': (cutV + ' ' + J1, J1, 1), 'the right one, then a cut one': (L2 + '\n' + cutV, L1, 1),
        'three codes': ('%s\n%s\n%s' % (J2, V2, L2), J1, 2), 'long and short of one car': ('long: %s\nshort: %s' % (V1, V2), V1, 0), 'long and short of one outfit': (L2 + ' = ' + L1, L1, 0),
        'the long code, then the car and an outfit': ('%s %s %s' % (V1, V2, L1), V1, 1), 'a word about codes': ('SGV2- is the new one, SG1-L- the old: ' + V2, V1, 0),
        'nine cut codes, then the right one': ('\n'.join([cutV] * 9 + [V2]), V1, 9)}
bad = [(k, code_of(S.read, t) if code_of(S.read, t) != 'ok' else (S.read(t)['kind'], S.read(t).get('others'))) for k, (t, one, n) in many.items()
       if code_of(S.read, t) != 'ok' or S.read(t) != (dict(S.read(one), others=n) if n else S.read(one))]
check(not bad, 'B. a text with more codes than one: the first that can be read, and how many others there are (%d texts)' % len(many), bad)
check([code_of(S.read, t) for t in (cutV + '\n' + cutL, 'SGV3-AAAAAAAAAAAA ' + cutL, cutL + ' SGV3-AAAAAAAAAAAA', '\n'.join([cutV] * 12 + [V2]))]
      == ['share_checksum', 'share_version', 'share_checksum', 'share_checksum'],
      'B. a text whose codes are all cut or too new gets the error of the first one; more than ten codes are not tried')
# 2026-12-11: Save Garage 1.57.0's own outfit reader (engine/sgx/outfitshare.py) reads both versions; the car readers stay apart
check(code_of(vc.decode, V2) == 'share_version' and code_of(vc.decode2, V1) == 'share_version' and osh.decode(L2) == osh.decode(L1)
      and code_of(vc.decode2, L2) == 'share_not_code' and code_of(vc.decode2, None) == 'share_empty',
      'B. the car readers of one version refuse the other: read() picks by the version in the code (Save Garage 1.57.0\'s outfit reader reads both)')
bad = []
for c in (L2, J2, V2, S.short_car(ak)[:400]):            # every place of a code: another character, one left out, two swapped
    k, abc = (6, sc2.CROCKFORD) if c.startswith('SG2') else (5, sc2.BASE62)
    c = flat(c) if k == 6 else c
    for i in range(k, len(c)):
        for t in (c[:i] + abc[(abc.index(c[i]) + 1 + R.randrange(len(abc) - 1)) % len(abc)] + c[i + 1:], c[:i] + c[i + 1:],
                  c[:i] + c[i + 1:i + 2] + c[i] + c[i + 2:]):
            if t != c and code_of(S.read, t) != 'share_checksum':
                bad.append((c[:8], i, code_of(S.read, t)))
check(not bad, 'B. a typo at any place of a code (changed, left out, swapped): share_checksum', bad[:5])
# a right checksum over content that is no outfit or car (what Save Garage's own tests forge)
Lw = lambda t: sc2.ref_width(t, 1)
gi = sc2.index('garments', 1)
st, lab = (sc2.index('states', 1)[int(BASE, 16)], Lw('states')), (sc2.index('labels', 1)[int(GENERIC, 16)], Lw('labels'))
kn, ng = next(iter(gi)), D.VERSIONS[0]['garments']
hd = [(1, 1), (1, 1), (0, 1)]
ok2 = hd + [lab, (0b010, 3), st, (1, 6), (gi[kn], Lw('garments'))]
forged = {'bits left over': ok2 + [(0, 5)], 'a 1 in the padding': ok2 + [(1, 1)], 'short': ok2[:-1], 'a garment place past the table': ok2[:-1] + [(ng + 1, Lw('garments'))],
          'a known garment written whole': ok2[:-1] + [(ng, Lw('garments')), (kn, 32)], 'garment 0': ok2[:-1] + [(ng, Lw('garments')), (0, 32)],
          'a garment twice': hd + [lab, (0b010, 3), st, (2, 6), (gi[kn], Lw('garments')), (gi[kn], Lw('garments'))],
          '61 garments': hd + [lab, (0b010, 3), st, (61, 6)] + [(i, Lw('garments')) for i in range(61)],
          'a flag over 999': [(1, 1), (1, 1), (1, 1), lab, (1000, 10), (0b010, 3), st, (1, 6), (gi[kn], Lw('garments'))],
          'garments without a name': [(1, 1), (0, 1), (0, 1), (0b010, 3), st, (1, 6), (gi[kn], Lw('garments'))]}
bad = [(k, code_of(S.read, sg2_code('L', f))) for k, f in forged.items() if code_of(S.read, sg2_code('L', f)) != 'share_bad_code']
check(code_of(S.read, sg2_code('L', ok2)) == 'ok' and held(S.read(sg2_code('L', ok2)))['kits'] == [['%08x' % kn, BASE]] and not bad,
      'B. forged outfit codes behind a right checksum: share_bad_code (%d ways)' % len(forged), bad)
mh = g.J('chavosxs') & 0xffffffff
mod = (sc2.index('models', 1)[mh], Lw('models'))
one = [(0, 2), (1, 1), (0b111, 3), (0x12345678, 32), (1, 1)]
hv = [(1, 1), mod, (0, 1), (0, 1), (0, 2)]
T = vc._v2(1)
ib = len(T[3]).bit_length()
donor = next(ws for kind, _, ws in vc.bases(mh) if kind == vc.BASE_DONOR)
forged = {'bits left over': hv + one + [(0, 1)], 'short': hv + one[:-1], 'plate kind 3': [(1, 1), mod, (0, 1), (0, 1), (3, 2)] + one,
          'name 120': [(1, 1), mod, (0, 1), (1, 1), (120, 7), (1, 7), (0, 2)] + one, 'a name of no word': [(1, 1), mod, (0, 1), (1, 1), (0, 7), (0, 7), (0, 2)] + one,
          'a model place past the table': [(1, 1), (D.VERSIONS[0]['models'] + 1, Lw('models')), (0, 1), (0, 1), (0, 2)] + one,
          'a word twice': hv + [(0, 2), (0b010, 3), (0b111, 3), (0x12345678, 32), (0b111, 3), (0x12345678, 32), (1, 1)],
          'word 0': hv + [(0, 2), (1, 1), (0b111, 3), (0, 32), (1, 1)],
          'a garage slot': hv + [(0, 2), (1, 1), (0b111, 3), (0x12345678, 32), (0b010, 3), (0b111, 3), (g.S_GARAGE, 32), (T[2][vd.ITEMS[0]], ib), (0, 1), (0, 1)],
          'an item place past the table': hv + [(0, 2), (1, 1), (0b111, 3), (0x12345678, 32), (0b010, 3), (0b10, 2), (len(T[3]) + 1, ib), (0, 1), (0, 1)]}
bad = [(k, code_of(S.read, v2_code(f))) for k, f in forged.items() if code_of(S.read, v2_code(f)) != 'share_bad_code']
check(not bad and code_of(vc.decode2, v2_code(hv + one)) == 'ok', 'B. forged car codes behind a right checksum: share_bad_code (%d ways)' % len(forged), bad)
check(code_of(S.read, v2_code([(1, 1), (D.VERSIONS[0]['models'], Lw('models')), (0x01020304, 32), (0, 1), (0, 1), (0, 2)] + one)) == 'share_unknown_model'
      and code_of(S.read, v2_code([(1, 1), mod, (0, 1), (0, 1), (0, 2), (2, 2), (vc._fingerprint(donor) ^ 1, 16), (0, 1), (len(donor), 8)])) == 'share_base_changed',
      'B. a car model nobody knows: share_unknown_model; parts written against a build we have differently: share_base_changed')
# a later Save Garage's tables grew (set 2): its codes that need them are share_version, all others read as today
w = sc2.Writer()
w.gamma(sc2.SETS)
newer = [sg2_code('L', [(w.v, w.n), (0, 2), (0, 1), (0, 6)]), v2_code([(w.v, w.n), mod, (0, 1), (0, 1), (0, 2)] + one)]
keep = (D.VERSIONS, D.TABLES['garments'], sc2.SETS)
try:
    D.VERSIONS, D.TABLES['garments'], sc2.SETS = keep[0] + (dict(keep[0][0], garments=ng + 1),), keep[1] + (0x0badf00d,), 2
    sc2._IDX.clear()
    grown = (S.read(L2) == S.read(L1), S.read(J2) == S.read(J1), S.short_outfit(L1) == L2)
    newer.append(sc2.encode_outfit('L', [(0x0badf00d, int(BASE, 16))], int(GENERIC, 16), 0))
    grown += (held(S.read(newer[-1]))['kits'] == [['0badf00d', BASE]],)
finally:
    D.VERSIONS, D.TABLES['garments'], sc2.SETS = keep
    sc2._IDX.clear()
check(all(grown) and [code_of(S.read, c) for c in newer] == ['share_version'] * 3, 'B. codes that need a newer table set: share_version, never another outfit or car', (grown, [code_of(S.read, c) for c in newer]))
slow = []
b62, crock = (lambda n: ''.join(R.choice(sc2.BASE62) for _ in range(n))), (lambda n: ''.join(R.choice(sc2.CROCKFORD) for _ in range(n)))
for t in ('SGV2-Z' + b62(7900), 'SGV2-Z' + b62(6000) + ' abc' * 5000, 'SGV2-' + ' Z' * 13000, 'SG2-L-' + crock(1400), 'SG2-L-' + crock(1200) + ' AB' * 9000, 'SG2-L-' + ' A' * 12000,
          'SG2-L- ' * 4500, 'SGV2- ' * 5000, ('SGV2-Z' + b62(2500) + ' ') * 12, ('SGV1-' + 'A' * 40 + '\n' + ' b' * 900 + '\n') * 16, ('SG2-L-' + crock(1200) + ' ') * 26, 'SGP3- ' * 5000, '_' * 31900 + 'SGP3-', '_' * 31900 + V2):
    t1 = time.perf_counter()
    c = code_of(S.read, t)
    if c not in READ_ERR | {'ok'} or time.perf_counter() - t1 > 1:
        slow.append((t[:12], c, time.perf_counter() - t1))
check(not slow, 'B. the worst long texts are refused within a second each', slow)
bad, n_ok = [], 0
t1 = time.time()
for k in range(1200):
    base = R.choice((L2, J2, V2, s2, flat(J2)))
    if k % 3 == 0:                                      # characters changed, cut, added, parts of two codes joined
        t = list(base)
        for _ in range(R.randint(1, 4)):
            i = R.randrange(len(t))
            t[i:i + R.randint(0, 2)] = R.choice(('', 'A', '0', '-', '_', ' ', '\n', 'Z9', R.choice((L2, V2))[:R.randint(1, 30)]))
        t = ''.join(t)
    elif k % 3 == 1:                                    # random bits behind a right checksum
        n = R.randint(1, 600)
        t = v2_code([(R.getrandbits(n), n)]) if k % 2 else sg2_code(R.choice('LJ'), [(R.getrandbits(n), n)])
    else:                                               # a real code's bits with a few changed, checksum put right
        head, v, n = ('SGV2',) + sc2.from_base62('SGV2', R.choice((V2, s2))[5:]) if k % 2 else ('SG2J',) + sc2.from_crockford('SG2J', J2[6:])
        for _ in range(R.randint(1, 3)):
            v ^= 1 << R.randrange(n)
        t = 'SGV2-' + sc2.to_base62(head, v, n) if k % 2 else 'SG2-J-' + sc2.to_crockford(head, v, n)
    c = code_of(S.read, t)
    if c == 'ok':
        n_ok += 1
        r = S.read(t)
        if S.read(r['code']) != r or (r['pick'] if r['kind'] == 'vehicle' else None) and nv.pick_entry(r['pick']) is None:
            bad.append((t[:40], 'reads, but not as its long code does'))
    elif c not in READ_ERR:
        bad.append((t[:60], c))
check(not bad and time.time() - t1 < 60, 'B. fuzz: 1,200 changed and forged short codes, only known answers (%d of them still read, each as its long code does)' % n_ok, bad[:4])

# ---------------------------------------------------------------------------------------------------------------- C
print('C. the same rules as a long code', flush=True)
bike = vc.decode([x for x in S._builds() if x['id'] == 'energy_drink_sanchez'][0]['code'])
other = next(w for w, ms in vc.body_owners().items() if int(bike['model'], 16) not in ms and w not in vc.own_words(int(bike['model'], 16))
             and w not in S._tied_words(int(bike['model'], 16)))
off = {m['hash'] for m in nv.catalog_data()['offer'].values()}
cars = {'as it is': bike, 'a tracker word': dict(bike, words=bike['words'] + ['%08x' % sorted(g.TRACKER_WORDS)[0]]),
        'the non-spawnable marker': dict(bike, words=bike['words'] + ['%08x' % vc.MARKER]), 'a part of another car': dict(bike, words=bike['words'] + ['%08x' % other]),
        'hardly a car': dict(bike, words=bike['words'][:3] + ['0f0f0f0%d' % i for i in range(9)]),
        'mostly made-up words': dict(bike, words=bike['words'][:40] + ['0f0f%04x' % i for i in range(90)]),
        'only a plate word': dict(bike, words=['%08x' % sorted(nv.PLATE_TEXT_WORDS)[0]]), 'rows of a property': dict(bike, rows=[['00000001', '00000002', False, 1]]),
        # 1.2.7 (Save Garage a3a4db66, #425): not the Elegy, whose model the story's '90 Elegy shares (refused only with the GTA+ kit)
        'an edition car': dict(bike, model='%08x' % next(m for m in sorted(g.EDITIONS) if m in off and m != g.J('elegy') & 0xffffffff)),
        'a model held back': dict(bike, model='%08x' % next((m for m in sorted(g.HELD_BACK) if m in off), int(bike['model'], 16)))}
res = {k: (S.read(vc.encode(c)), S.read(vc.encode2(c))) for k, c in cars.items()}
whys = {k: b['pickWhy'] for k, (a, b) in res.items()}
# 1.2.7: a part of another car is a merged car in every build (sharecodes.MERGED_USERS): pick and no reason, long and short alike
check(all(a == b for a, b in res.values()) and all((b['pick'] is None) == (b['pickWhy'] is not None) for _, b in res.values())
      and {k: whys[k] for k in ('as it is', 'a tracker word', 'the non-spawnable marker', 'a part of another car', 'hardly a car', 'only a plate word', 'an edition car')}
      == {'as it is': None, 'a tracker word': 'share_tracker', 'the non-spawnable marker': 'share_tracker', 'a part of another car': None,
          'hardly a car': 'share_not_this_car', 'only a plate word': 'look_refused', 'an edition car': 'share_edition_car'},
      'C. a forged car as a short code gets exactly the answer of its long code, and no pick but the merged car (%d cars)' % len(cars), whys)
# MERGED CARS (sharecodes.merged_on, 2026-12-12): in the owner build a car of its model with one body part of another car
# keeps its pick, as a short code too; one more than MERGED_MAX such parts does not. This tree (a users' build): as above
_bm = int(bike['model'], 16)
many = [w for w, ms in sorted(vc.body_owners().items()) if _bm not in ms and w not in S._tied_words(_bm) and w not in g.TRACKER_WORDS
        and w not in nv.TRACKER_PARTS and w not in nv.PLATE_TEXT_WORDS and w not in (vc.MARKER, nv.OMITTED_PART)][:S.MERGED_MAX + 1]
_ob = build_kind.OWNER_BUILD
try:
    build_kind.OWNER_BUILD = True
    mo = {k: (S.read(vc.encode(c)), S.read(vc.encode2(c))) for k, c in
          (('one', cars['a part of another car']), ('many', dict(bike, words=bike['words'] + ['%08x' % w for w in many])))}
finally:
    build_kind.OWNER_BUILD = _ob
check(all(a == b for a, b in mo.values()) and len(many) == S.MERGED_MAX + 1 and S.merged_on()
      and mo['one'][1]['pick'] and (mo['one'][1]['pickWhy'], mo['one'][1]['partsCheck']['merged']) == (None, 1)
      and (mo['many'][1]['pick'], mo['many'][1]['pickWhy'], mo['many'][1]['partsCheck']['merged']) == (None, 'share_wrong_part', 0)
      and res['a part of another car'][1]['partsCheck']['merged'] == 1 and res['a part of another car'][1]['pick'] == mo['one'][1]['pick'],
      'C. MERGED CARS in the owner build, as a short code too: one body part of another car keeps the pick, %d do not; since '
      '1.2.7 a users\' build answers the same (MERGED_USERS)' % len(many), {k: (b['pickWhy'], b['partsCheck']['merged']) for k, (a, b) in mo.items()})

# ---------------------------------------------------------------------------------------------------------------- D
print('D. every build and outfit Save Garage has here', flush=True)
n = 0
bad, l1, l2 = [], [], []
for mh_ in sorted(g.MODELS):
    for kind, key, ws in vc.bases(mh_, True):
        ws = list(dict.fromkeys(ws))
        if not ws:
            continue
        rows, seen = [], set()
        for it, sl, eq in ((sd.RECIPES.get((mh_, key)) or gl.LOOKS.get((mh_, key)) or {}).get('children') or ()) if kind == vc.BASE_BUILD else ():
            if sl not in seen and sl not in vc.NEVER_SLOTS:
                seen.add(sl)
                rows.append(['%08x' % it, '%08x' % sl, bool(eq), 1])
        car = {'model': '%08x' % mh_, 'preset': '%08x' % (key if kind == vc.BASE_BUILD else 0), 'name': ['00000000'] * 2, 'plate': 'BOB  RU\x00',
               'words': ['%08x' % x for x in ws], 'rows': rows}
        more = [car]
        if len(ws) > 10:                                    # as a player's car would be: a name, a plate, a few parts changed
            x = ws[:3] + ws[5:]
            x.insert(len(x) // 2, 0x0f0f0f0f)
            more.append(dict(car, name=['18da80ad', 'f476ce8c'], plate='GT3  RSS', words=['%08x' % y for y in x],
                             rows=rows + [['5eed5eed', '0badc0de', True, 7], ['%08x' % vd.ITEMS[3], '%08x' % g.S_TRUNK, False, 1]]))
        for c in more:
            if code_of(vc.check_car, c) != 'ok':
                continue
            a, b = vc.encode(c), vc.encode2(c)
            n += 1
            l1.append(len(a))
            l2.append(len(b))
            if vc.decode(a) != c or vc.decode2(b) != c or not re.fullmatch(r'SGV2-[0-9A-Za-z]+', b) or len(b) > len(a) + 2:
                bad.append(('%08x' % mh_, kind, key))
check(not bad and n >= 500 and sum(l2) < sum(l1), 'D. %d cars: both codes read back to the same car; short codes %d characters on average, long %d'
      % (n, sum(l2) // max(n, 1), sum(l1) // max(n, 1)), bad[:4])
new = {k: v for k, v in vc.NEW_RECIPES.items()}
(nm, nk), nr = next(iter(new.items()))
c = {'model': '%08x' % nm, 'preset': '%08x' % nk, 'name': ['00000000'] * 2, 'plate': 'BOB  RU ', 'words': ['%08x' % x for x in nr['parts']], 'rows': []}
# 2026-12-11: engine/sgx's standoutdata is 1.57.0's, so it holds that build too (the same parts)
check(len(new) == 1 and list(sd.RECIPES.get((nm, nk), {}).get('parts') or ()) == list(nr['parts']) and len(nr['parts']) == 122 and vc.encode2(c) == 'SGV2-1e3NjE8kBrmalqdL' and S.read('SGV2-1e3NjE8kBrmalqdL')['pickWhy'] is None
      and vc.base_key(vc.encode(c))[1] != nk and [x for x in vc.bases(nm) if x[1] == nk] == [],
      'D. the one build 1.57.0 added (a Sanchez): its short code reads here; the long code is never written against it (1.56.0 could not read that)', vc.encode2(c))
bad, l1, l2 = [], [], []
story = [(w, o) for w in ('lucia', 'jason') for o in OE.STORY.get(w, ()) if o.get('kits') and len(o['kits']) <= 60]
for who, o in [(o['who'], o) for o in od.OUTFITS] + story:
    want_ = {'character': who, 'label': o['label'], 'flag': o.get('flag', 0), 'kits': [list(k) for k in o['kits']]}
    a = osh.encode_sg1(who, want_['kits'], want_['label'], want_['flag'])   # the long code (1.57.0's encode writes SG2)
    b = S.short_outfit(a)
    l1.append(len(a))
    l2.append(len(b or ''))
    if held(S.read(a)) != want_ or not b or held(S.read(b)) != want_ or len(b) >= len(a) \
            or b != osh.encode(who, want_['kits'], want_['label'], want_['flag']):   # the very text Save Garage 1.57.0 writes
        bad.append((who, o.get('name') or o['label']))
big = [['%08x' % (0x70000001 + 977 * i), '%08x' % (0x60000001 + 911 * i)] for i in range(60)]
b = S.short_outfit(osh.encode_sg1('jason', big, GENERIC, 999))
check(not bad and len(l1) >= 100 and sum(l2) < 0.7 * sum(l1) and b and len(b) <= S.MAX_SG2 and held(S.read(b))['kits'] == big,
      'D. %d outfits: both codes read back to the same outfit, the short one %d characters on average, the long one %d; 60 pieces nobody knows: %d'
      % (len(l1), sum(l2) // max(len(l2), 1), sum(l1) // max(len(l1), 1), len(b or '')), bad[:4])

# the page's demo reads three short codes (ui/mock.js SaveDemoShare SHORT, used by ui/selftest.cjs): the engine's own short
# codes of the same three long ones, and the engine reads them to the same car and outfit
_mock = open(os.path.join(HERE, '..', 'ui', 'mock.js'), encoding='utf-8').read()
_demo = {k: json.loads(re.search(r'^  const %s = (\{.*\});$' % k, _mock, re.M).group(1)) for k in ('SANCHEZ', 'COMET', 'MASCOT', 'SHORT')}
bad = []
for k in ('SANCHEZ', 'COMET', 'MASCOT'):
    long_, short = _demo[k]['code'], _demo['SHORT'].get(k)
    own = S.short_outfit(long_) if k == 'MASCOT' else S.short_car(vc.decode(long_))
    if not short or own != short or S.read(short) != S.read(long_) or S.read(short)['code'] != long_:
        bad.append((k, own, short))
check(sorted(_demo['SHORT']) == ['COMET', 'MASCOT', 'SANCHEZ'] and not bad, 'D. the three short codes in the page\'s demo are the engine\'s own, and read to the same as their long codes', bad[:2])

# ---------------------------------------------------------------------------------------------------------------- E
print('E. the real saves', flush=True)
LEARN = next((d for d in (os.path.join(HERE, 'testdata', 'learn'), os.path.expanduser('~/Desktop/gta6-save-editor-main/engine/testdata/learn'))
              if glob.glob(os.path.join(d, 'save*.dat'))), None)
files = sorted(glob.glob(os.path.join(LEARN, 'save*.dat'))) if LEARN else []
SAVES = [(f, open(f, 'rb').read()) for f in files]
disk = {f: hashlib.sha256(b).hexdigest() for f, b in SAVES}
check(len(SAVES) >= 8, 'E. the 8 real saves are there (%s)' % (LEARN or 'not found'), files)
cars_, outs_, worn_, bad, why, per, plain = [], [], [], [], {}, [], 0
for si, (f, b) in enumerate(SAVES):
    _, secs, _, _, _, i_inv, i_veh = nv._sections(b)
    st_ = nv._state(secs[i_inv], secs[i_veh])
    nc = no = 0
    for c in nv.my_cars(st_):
        if not c.get('k'):
            continue
        try:
            r = S.car_code(b, c['k'])
        except fl.FeatureError as e:
            why[str(e)] = why.get(str(e), 0) + 1
            if str(e) not in READ_ERR:
                bad.append((si, c['k'], str(e)))
            continue
        rec = next(x for x in st_['recs'] if x['key'] == int(c['k'], 16))
        words = [w for w in g.record_words(rec['blob']) if w not in g.TRACKER_WORDS and w != vc.MARKER
                 and not (r['car']['plate'] not in vc.PLACEHOLDERS and w in nv.PLATE_TEXT_WORDS)]
        sh = S.short_car(r['car'])                         # 'short' offers it only where it saves characters
        if vc.decode_any(r['code']) != r['car'] or not sh or vc.decode2(sh) != r['car'] or S.read(sh) != S.read(r['code']) \
                or [int(w, 16) for w in r['car']['words']] != words or r['car']['model'] != '%08x' % rec['model'] \
                or r['short'] != (sh if len(sh) < len(r['code']) else None):
            bad.append((si, c['k'], 'not the same car'))
        plain += r['short'] is None
        cars_.append((si, dict(r, short=sh)))
        nc += 1
    for ch in OE.read(b)['characters']:
        for s in (() if ch.get('problem') else ch.get('slots') or ()):
            if not s.get('kits'):
                continue
            x, r = OE.export(b, ch['key'], s['slot']), S.outfit_code(b, ch['key'], s['slot'])
            want_ = {'character': ch['key'], 'label': x['label'], 'flag': x['flag'], 'kits': x['kits']}
            if held(S.read(r['code'])) != want_ or not r['short'] or held(S.read(r['short'])) != want_ or len(r['short']) >= len(r['code']):
                bad.append((si, ch['key'], s['slot']))
            outs_.append((si, ch['key'], r))
            no += 1
        # what the character has on (outfit 'worn'): its outfit place when a saved outfit is worn, else the look itself, which
        # has no name in the save, under the game's own "Outfit"
        cur = ch.get('current') or {}
        if not ch.get('problem') and cur.get('kits'):
            r = S.outfit_code(b, ch['key'], S.WORN)
            place = next((s for s in ch['slots'] if s['slot'] == cur['slot']), None)
            want_ = {'character': ch['key'], 'label': place['label'] if place else 'cbe62f7c', 'flag': place['flag'] if place else 0, 'kits': [[k['id'], k['state']] for k in cur['kits']]}
            if r['slot'] != cur['slot'] or held(S.read(r['code'])) != want_ or held(S.read(r['short'])) != want_ or len(r['short']) >= len(r['code']) \
                    or (place and r != S.outfit_code(b, ch['key'], place['slot'])) or (not place and r['labelName'] != 'Outfit'):
                bad.append((si, ch['key'], 'worn'))
            worn_.append((si, ch['key'], bool(place), r))
    per.append((nc, no))
check(not bad and len(cars_) >= 40 and len(outs_) >= 8 and plain * 5 <= len(cars_),
      'E. each own car (%d) and each own outfit (%d) of the %d saves: the long and the short code read back to the same one (cars refused: %s); '
      'no short code is offered for %d cars, where it would be the longer one' % (len(cars_), len(outs_), len(SAVES), why or 'none', plain), bad[:5])
check(len(worn_) >= 12 and any(x[2] for x in worn_) and any(not x[2] for x in worn_) and not [x for x in bad if x[-1] == 'worn'],
      'E. what each character has on (%d, of them %d in no outfit place): the long and the short code read back to the same pieces' % (len(worn_), sum(1 for x in worn_ if not x[2])))
# review 2026-12-11: a code can be right and still not work for everyone. The answer says so when the code is made: for a car
# what reading this very code says (pickWhy, saveGarage), also for a car the editor's own car list leaves out (a save can
# have one: a Caddy, a Taco van)
odd = [(si, r['key'], r['pickWhy'], r['saveGarage']) for si, r in cars_ if (r['pickWhy'], r['saveGarage']) != tuple(S.read(r['code'])[x] for x in ('pickWhy', 'saveGarage'))]
no = [(si, r['name'], r['pickWhy'], (r['saveGarage'] or {}).get('refused')) for si, r in cars_ if r['pickWhy'] or (r['saveGarage'] or {}).get('refused')]
(si0, r0), keep = cars_[0], nv.catalog_data
try:
    nv.catalog_data = lambda: dict(keep(), offer={k: v for k, v in keep()['offer'].items() if v['hash'] != int(r0['model'], 16)}, withheld=dict(keep()['withheld'], **{r0['id']: 'no_wheels'}))
    r1, w1 = S.car_code(SAVES[si0][1], r0['key']), code_of(S.read, r0['code'])
finally:
    nv.catalog_data = keep
check(not odd and (no or S._sg_module() is None) and (r1['code'], r1['pickWhy'], r1['saveGarage']) == (r0['code'], 'share_unknown_model', r0['saveGarage']) and w1 == 'share_unknown_model',
      'E. the code of a car comes with what reading it says: %d of %d are refused somewhere (%s)' % (len(no), len(cars_), no), (odd[:3], r1['pickWhy'], w1))
odd = []
for x in ('WORN', 'worn ', 'Worn', 'current', '', None, 0, ['worn']):
    try:
        S.outfit_code(SAVES[0][1], 'lucia', x)
        odd.append(x)
    except fl.FeatureError as e:
        if str(e) != 'bad_request':
            odd.append((x, str(e)))
check(not odd, 'E. any other word than "worn" in place of an outfit place: bad_request', odd)
_pics = [k['pic'] for *_, r in worn_ for k in S.read(r['code'])['kits']]
check(sum(1 for x in _pics if x) * 2 > len(_pics) and all(x is None or NO.pics().get(x) for x in _pics),
      'E. a read outfit names our picture of each piece, where we have one (%d of %d pieces)' % (sum(1 for x in _pics if x), len(_pics)))
print('   cars and outfits per save: %s; car codes %d characters on average, short %d; outfit codes %d, short %d' % (
    per, sum(len(r['code']) for _, r in cars_) // max(len(cars_), 1), sum(len(r['short']) for _, r in cars_) // max(len(cars_), 1),
    sum(len(r['code']) for *_, r in outs_) // max(len(outs_), 1), sum(len(r['short']) for *_, r in outs_) // max(len(outs_), 1)), flush=True)

# ---------------------------------------------------------------------------------------------------------------- F
print('F. through the writers of today', flush=True)
wrote, bad, refused = 0, [], {}
for si, (f, b) in enumerate(SAVES):                         # the two documented cars and one car of another save into each save
    have = {c['id'] for c in nv.save_cars(b)}
    mine = next((r['short'] for sj, r in cars_ if sj != si and r['id'] not in have and S.read(r['short'])['pick']), None)
    for code in [V2, 'SGV2-1e3NjE8kBrmalqdL'] + ([mine] if mine else []):
        r = S.read(code)
        if r['id'] in have:
            continue
        try:
            nb, log = nv.add_phone_cars(b, [r['pick']])         # its own check (_verify_add) runs inside: a refusal raises
        except money.SaveError as e:
            refused[str(e)] = refused.get(str(e), 0) + 1
            continue
        after = nv.save_cars(nb)
        new_ = [c for c in after if c['id'] == r['id']]
        want_ = nv.look_hex([p for p in nv.look_parts(r['parts']) if p not in nv.PLATE_TEXT_WORDS])
        if log['added'] != [r['id']] or len(new_) != 1 or len(after) != len(have_cars := nv.save_cars(b)) + 1 or nv.car_look(nb, new_[0]['look'])['parts'] != want_ \
                or {c['k'] for c in have_cars if c.get('k')} - {c['k'] for c in after if c.get('k')}:
            bad.append((si, r['id']))
        else:
            wrote += 1
            # the new car shared again, as a user would do it: its code holds the very parts of the pasted one
            k = next(c['k'] for c in nv.my_cars(nv._state(*[nv._sections(nb)[1][i] for i in nv._sections(nb)[5:7]])) if c.get('id') == r['id'])
            if ''.join(vc.decode2(S.car_code(nb, k)['short'])['words']) != want_:
                bad.append((si, r['id'], 'shared again'))
check(wrote >= 6 and not bad, 'F. short-code cars through the phone list: one car more each time, with exactly the shared parts, and shared again the same (%d times; refused: %s)' % (wrote, refused or 'none'), bad[:4])
import app  # noqa: E402
wrote, bad, refused = 0, [], {}
for si, (f, b) in enumerate(SAVES):                         # an own outfit, as a short code, into a free place of the same character
    for ch in OE.read(b)['characters']:
        if ch.get('problem'):
            continue
        worn = (ch.get('current') or {}).get('slot')
        src_ = next((r for sj, who, r in outs_ if sj == si and who == ch['key']), None) or next((r for sj, who, _, r in worn_ if sj == si and who == ch['key']), None)
        dst = next((s for s in ch.get('slots') or () if not s.get('kits') and s.get('listed') is not False and s['slot'] != worn), None)
        if not src_ or not dst:
            continue
        r = S.read(src_['short'])
        fitted, _ = osh.fit({'kits': r['target']['kits'], 'label': r['label'], 'flag': r['flag']}, [x['hash'] for x in ch.get('labels') or ()], 0)
        edit = {r['who']: {'slots': {dst['slot']: {'kits': fitted['kits'], 'label': fitted['label']}}}}
        try:
            app._oe_guard(OE, b, edit)
            OE.check(b, edit)
            nb, n_ = app._oe_apply(b, edit)
        except Exception as e:  # noqa: BLE001 - a refusal of the Outfit editor (app.Fail or a SaveError)
            refused[str(getattr(e, 'detail', '') or e)[:60]] = refused.get(str(getattr(e, 'detail', '') or e)[:60], 0) + 1
            continue
        x = OE.export(nb, r['who'], dst['slot'])
        again = S.outfit_code(nb, r['who'], dst['slot'])
        if n_ != 1 or x['kits'] != r['target']['kits'] or held(S.read(again['short']))['kits'] != r['target']['kits'] or nb == b:
            bad.append((si, ch['key'], dst['slot']))
        else:
            wrote += 1
check(wrote >= 8 and not bad, 'F. a short-code outfit (a saved one, else what is worn) through the Outfit editor (its guard, its check, its writer): the same pieces in a free place, and shared again the same (%d times; refused: %s)'
      % (wrote, refused or 'none'), bad[:4])
# review 2026-12-11: ... and for an outfit the pieces for which some saves refuse it ('mayRefuse'). Each saved outfit and each
# other look that is worn here goes into a free place of every other save (the guard and the check of the page's Add): an
# outfit with no such piece is refused nowhere, and a piece a save refuses is always one the code names
bad, tried, marked, hits, t1 = [], 0, 0, 0, time.time()
todo = outs_ + [(sj, who, r) for sj, who, place, r in worn_ if not place]
chars = [{c['key']: c for c in OE.read(b)['characters'] if not c.get('problem')} for _, b in SAVES]
for sj, who, r in todo:
    x, hit, may = S.read(r['code']), 0, {k['item']: k['name'] for k in r['mayRefuse']}
    if any(may.get(y['item'], y['name']) != y['name'] for y in x['kits']) or not set(may) <= {y['item'] for y in x['kits']}:
        bad.append((sj, who, r['slot'], 'not a piece of it, or not its name', may))
    for si, (f, b) in enumerate(SAVES):
        ch = chars[si].get(who)
        dst = next((s for s in (ch or {}).get('slots') or () if not s.get('kits') and s.get('listed') is not False and s['slot'] != (ch.get('current') or {}).get('slot')), None)
        if si == sj or not dst:
            continue
        fitted, _ = osh.fit({'kits': x['target']['kits'], 'label': x['label'], 'flag': x['flag']}, [y['hash'] for y in ch.get('labels') or ()], 0)
        edit = {who: {'slots': {dst['slot']: {'kits': fitted['kits'], 'label': fitted['label']}}}}
        no = {k for k, v in OE.check_pieces(b, edit)[who][dst['slot']].items() if v}
        try:
            app._oe_guard(OE, b, edit)
            refused = bool(OE.check(b, edit)[who][dst['slot']])
        except Exception as e:  # noqa: BLE001 - a refusal of the Outfit editor (app.Fail or a SaveError), its detail the piece
            refused = True
            no.add(str(getattr(e, 'detail', ''))[:8])
        tried += 1
        hit += refused
        if refused != bool(no) or not no <= set(may):
            bad.append((sj, who, r['slot'], 'into save', si, sorted(no), sorted(may)))
    marked += bool(may)
    hits += bool(hit)
check(not bad and tried >= 100 and len(todo) - marked >= 10 and hits >= 3, 'F. mayRefuse: %d outfits into every other save (%d times, %d s): the %d whose code names no piece go in everywhere; '
      '%d of the %d others are refused by some save, each time for a piece the code names' % (len(todo), tried, time.time() - t1, len(todo) - marked, hits, marked), bad[:5])
check(all(hashlib.sha256(open(f, 'rb').read()).hexdigest() == h for f, h in disk.items()), 'F. the save files on disk did not change')
_PRIV = re.compile('scratch' + 'pad|claude[\\\\/\', ]+s[\\\\/\', ]+\\d', re.I)
check(not [f for f in ('test_share_short.py', os.path.join('sgx', 'sharecode2.py'), os.path.join('sgx', 'sharecode2_data.py'), os.path.join('sgx', 'SOURCE.txt'))
           if _PRIV.search(open(os.path.join(HERE, f), encoding='utf-8').read())], 'F. no file of the short codes names a session work folder')

print('\n%d passed, %d failed (%d s)' % (passed, failed, time.time() - T0))
sys.exit(1 if failed else 0)
