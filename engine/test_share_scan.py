# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
"""1.2.7 Trial, Easy sharing: every code in a pasted text (engine/sharescan.py, /api/share_scan). A plain script: PASS/FAIL
counts, exit 0 only when every check passes. No network, no PS5, no save read; every code here is made by our own engine.

  A shapes     45+ texts as players post them on Discord (names before, behind and above a code, markdown, quotes, code
               blocks, Discord headers, "(edited)", emoji, @names, packs, wrapped codes, phone dashes, invisible characters):
               each gives exactly the codes and names it should, in order, and never one name to two codes
  B same code  long and short code of one outfit or car, the same code twice: one item
  C refusals   empty, None, too long, a cut code, a code of a later version, a body code typed wrong, words about codes: an
               item with its reason or no item, never a traceback; random changes (fixed seed) never raise anything else
  D size       61+ codes: 60 read, the rest counted; a 32,000 character text in under 1 second (after the first read)
  E file       a share file's text gives its items
  F nothing written, and the route /api/share_scan on one OS-chosen 127.0.0.1 port

python -B engine/test_share_scan.py"""
import builtins, json, os, random, sys, threading, time
import urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(errors='replace')
import partscode as P  # noqa: E402
import sharecodes as S  # noqa: E402
import sharescan as SS  # noqa: E402
import vehiclecode as vc  # noqa: E402
from sgx import featurelib as fl  # noqa: E402
from sgx import outfitdata as od  # noqa: E402
from sgx import outfitshare as osh  # noqa: E402

passed = failed = 0
T0 = time.time()
R = random.Random(20261216)


def check(ok, name, info=''):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print('PASS' if ok else 'FAIL', name, '' if ok else str(info)[:600], flush=True)
    return ok


def code_of(fn, *a):
    try:
        fn(*a)
        return 'ok'
    except fl.FeatureError as e:
        return str(e)
    except Exception as e:  # noqa: BLE001 - that is what is tested
        return 'EXC %s' % type(e).__name__


# ---------------------------------------------------------------- our own codes
seen_labels, OUT = set(), []
for o in od.OUTFITS:
    if o['label'] in seen_labels or not o.get('kits'):
        continue
    seen_labels.add(o['label'])
    kits = [list(k) for k in o['kits']]
    OUT.append({'long': osh.encode_sg1(o['who'], kits, o['label'], o.get('flag', 0)), 'short': osh.encode(o['who'], kits, o['label'], o.get('flag', 0))})
    if len(OUT) >= 80:
        break
CARS = []
for x in S._builds():
    car = vc.decode(x['code'])
    CARS.append({'long': x['code'], 'short': S.short_car(car) or x['code']})
_car = vc.decode(CARS[0]['long'])
PARTS = P.encode('Street parts', _car['model'], [['', w] for w in _car['words'][:6]])
BODY_SG = 'SGBODY1-' + '.'.join('%08x' % R.getrandbits(32) for _ in range(5))
BODY_AX = 'AXBODY1-' + '-'.join(''.join(R.choice('0123456789ABCDEFGHJKMNPQRSTVWXYZ') for _ in range(4)) for _ in range(4))
L = [S.read(x['long'])['code'] for x in OUT[:12]]        # the code read() gives (the long one) of outfit i
C = [S.read(x['long'])['code'] for x in CARS[:4]]
o, c = OUT, CARS
check(len(OUT) >= 61 and len(CARS) >= 4 and S.read(PARTS)['kind'] == 'parts', 'our codes: %d outfits, %d cars, a parts code' % (len(OUT), len(CARS)))


def got(text):
    return [(i['title'], i['kind'], i['code']) for i in SS.scan(text)['items']]


def same(text, want, name):
    try:
        g = got(text)
    except Exception as e:  # noqa: BLE001
        g = 'EXC %r' % e
    return check(g == want, 'A ' + name, (g if isinstance(g, str) else [(a, b, x[:14]) for a, b, x in g], [(a, b, x[:14]) for a, b, x in want]))


# ---------------------------------------------------------------- A shapes
print('-- A shapes', flush=True)
s0, s1, s2, s3 = (x['short'] for x in OUT[:4])
SHAPES = [
    ('one code alone', s0, [('', 'outfit', L[0])]),
    ('one long code alone', o[0]['long'], [('', 'outfit', L[0])]),
    ('Outfit Name / Code lines', 'Outfit Name: Noir (Female)\nCode: %s' % s0, [('Noir (Female)', 'outfit', L[0])]),
    ('bold name above, code in backticks', '**Black Cat**\n`%s`' % s0, [('Black Cat', 'outfit', L[0])]),
    ('name before on the line, colon', 'Street King (Jason): %s' % s0, [('Street King (Jason)', 'outfit', L[0])]),
    ('name before, dash', 'Beach Day (Lucia) - %s' % s1, [('Beach Day (Lucia)', 'outfit', L[1])]),
    ('name behind with <-', '%s  <- Biker' % s2, [('Biker', 'outfit', L[2])]),
    ('name behind in brackets', '%s (Night Run)' % s2, [('Night Run', 'outfit', L[2])]),
    ('name behind with a dash', '%s - Gym day' % s3, [('Gym day', 'outfit', L[3])]),
    ('pack of four with a heading', 'Pack 1\nStreet King (Jason): %s\nBeach Day (Lucia) - %s\n%s  <- Biker\n%s' % (s0, s1, s2, s3),
     [('Street King (Jason)', 'outfit', L[0]), ('Beach Day (Lucia)', 'outfit', L[1]), ('Biker', 'outfit', L[2]), ('', 'outfit', L[3])]),
    ('Discord header and BODY CODE label', 'CoolUser  OP Original Poster — 12/14/26, 11:45 PM\nBODY CODE : %s' % BODY_SG, [('', 'body', BODY_SG)]),
    ('Discord header above a code: no name', 'CoolUser — Yesterday at 6:26 PM\n%s' % s0, [('', 'outfit', L[0])]),
    ('header, name, code', 'CoolUser — Today at 6:26 PM\nRed Dress\n%s' % s1, [('Red Dress', 'outfit', L[1])]),
    ('a chat sentence before the code is no name', 'here is outfit code , so i want fur black jacket ... %s' % s0, [('', 'outfit', L[0])]),
    ('code block with three backticks', 'Black Cat\n```\n%s\n```' % s0, [('Black Cat', 'outfit', L[0])]),
    ('code block with a language', '**Ghost**\n```txt\n%s\n```' % s1, [('Ghost', 'outfit', L[1])]),
    ('quoted with >', '> Shadow\n> %s' % s0, [('Shadow', 'outfit', L[0])]),
    ('quoted with >>>', '>>> Shadow\n%s' % s0, [('Shadow', 'outfit', L[0])]),
    ('heading #', '# Summer fit\n%s' % s2, [('Summer fit', 'outfit', L[2])]),
    ('(edited) behind the code', '%s (edited)' % s0, [('', 'outfit', L[0])]),
    ('(edited) behind a name', 'Cowboy (edited)\n%s' % s0, [('Cowboy', 'outfit', L[0])]),
    ('emoji codes and @names around a name', ':fire: Hot Rod :fire: @Mike\n%s' % c[0]['short'], [('Hot Rod', 'vehicle', C[0])]),
    ('custom emoji', '<:sg:123456789012> Chrome Queen\n%s' % s0, [('Chrome Queen', 'outfit', L[0])]),
    ('car code with a name before', 'My Sanchez: %s' % c[0]['long'], [('My Sanchez', 'vehicle', C[0])]),
    ('short car code, name above', '__Comet__\n%s' % c[1]['short'], [('Comet', 'vehicle', C[1])]),
    ('car code broken over two lines', 'Long car\n%s\n%s' % (c[2]['long'][:300], c[2]['long'][300:]), [('Long car', 'vehicle', C[2])]),
    ('phone dashes in the code', 'Dash fit\n%s' % s0.replace('-', '–'), [('Dash fit', 'outfit', L[0])]),
    ('zero width spaces in the code', 'Thin fit\n%s' % ('​'.join(s0)), [('Thin fit', 'outfit', L[0])]),
    ('a file name above is no name', 'outfit_pack.json\n%s' % s0, [('', 'outfit', L[0])]),
    ('a picture name above is no name', 'shot_01.png 2.1 MB\n%s' % s0, [('', 'outfit', L[0])]),
    ('a label alone above is no name', 'Outfit code:\n%s' % s0, [('', 'outfit', L[0])]),
    ('label then name above', 'Night Owl\nCode:\n%s' % s0, [('Night Owl', 'outfit', L[0])]),
    ('two codes, one name above: only the first gets it', 'Twins\n%s\n%s' % (s0, s1), [('Twins', 'outfit', L[0]), ('', 'outfit', L[1])]),
    ('two codes on one line, names before each', 'A: %s B: %s' % (s0, s1), [('A', 'outfit', L[0]), ('B', 'outfit', L[1])]),
    ('a name between two codes goes to the one below', '%s\nBiker\n%s' % (s0, s1), [('', 'outfit', L[0]), ('Biker', 'outfit', L[1])]),
    ('parts code', 'Street parts set\n%s' % PARTS, [('Street parts set', 'parts', S.read(PARTS)['code'])]),
    ('our body code', 'Strong body - %s' % BODY_AX, [('Strong body', 'body', BODY_AX)]),
    ('outfit, car and body in one message', 'Fit: %s\nCar: %s\nBody: %s' % (s0, c[3]['short'], BODY_SG),
     [('Fit', 'outfit', L[0]), ('Car', 'vehicle', C[3]), ('Body', 'body', BODY_SG)]),
    ('two Discord messages', 'Ann — Today at 1:00 PM\nRed\n%s\nBob — Today at 1:05 PM\nBlue\n%s' % (s0, s1), [('Red', 'outfit', L[0]), ('Blue', 'outfit', L[1])]),
    ('bullet list', '- Red: %s\n- Blue: %s\n* Green: %s' % (s0, s1, s2), [('Red', 'outfit', L[0]), ('Blue', 'outfit', L[1]), ('Green', 'outfit', L[2])]),
    ('numbered list', '1. Red %s\n2) Blue %s' % (s0, s1), [('Red', 'outfit', L[0]), ('Blue', 'outfit', L[1])]),
    ('name in quotes', '"Golden Hour"\n%s' % s0, [('Golden Hour', 'outfit', L[0])]),
    ('spoiler bars', '||Secret fit||\n%s' % s0, [('Secret fit', 'outfit', L[0])]),
    ('long name cut at 60', ('N' * 90) + '\n' + s0, [('N' * 60, 'outfit', L[0])]),
    ('CRLF line ends', 'Win fit\r\n%s\r\n' % s0, [('Win fit', 'outfit', L[0])]),
    ('blank lines between name and code', 'Far name\n\n\n%s' % s0, [('Far name', 'outfit', L[0])]),
    ('a wrapped code piece above is no name', '%s\n%s\n%s' % (c[2]['long'][:300], c[2]['long'][300:], s0), [('', 'vehicle', C[2]), ('', 'outfit', L[0])]),
    ('lower case short code', 'Low\n%s' % s0.lower(), [('Low', 'outfit', L[0])]),
    ('a link is no code', 'see https://x.test/SG2-L-ABCDE-FGHIJ-KLMNO\n%s' % s0, [('', 'outfit', L[0])]),
    ('a sentence before the code: the line above is no name either', 'nice\nhere is outfit code , so i want fur black jacket ... %s' % s0, [('', 'outfit', L[0])]),
    ('a label before the code: the line above names it', 'Neon Rider\nOutfit code: %s' % s0, [('Neon Rider', 'outfit', L[0])]),
    ('a line of an earlier message is no name', 'Ann — Today at 1:00 PM\nNice one, love it\nBob — Today at 1:02 PM\n%s' % s0, [('', 'outfit', L[0])]),
    ('Name - X form', 'Name - Velvet\n%s' % s1, [('Velvet', 'outfit', L[1])]),
    ('mention only above', '@Mike\n%s' % s0, [('', 'outfit', L[0])]),
    ('a question above is no name', 'where do i put this code?\n%s' % s0, [('', 'outfit', L[0])]),
]
for name, text, want in SHAPES:
    same(text, want, name)
check(len(SHAPES) >= 45, 'A %d shapes' % len(SHAPES))

# one name is never given to two codes: in many random packs of the shapes' pieces, each non-empty name appears once per scan
dup = []
for k in range(40):
    parts = R.sample(SHAPES, 5)
    text = '\n'.join(p[1] for p in parts)
    titles = [i['title'] for i in SS.scan(text)['items'] if i['title']]
    if len(titles) != len(set(titles)):
        dup.append((k, titles))
check(not dup, 'A 40 random packs of the shapes: no name given to two codes', dup[:3])

# ---------------------------------------------------------------- B the same code
print('-- B same code', flush=True)
r = SS.scan('%s\n%s\nagain: %s' % (o[0]['long'], o[0]['short'], o[0]['short']))
check(r['n'] == 1 and r['items'][0]['code'] == L[0] and r['items'][0]['title'] == 'again', 'B the long and short code of one outfit, and again: one item, the first name found', r)
r = SS.scan('%s\nsame car: %s' % (c[1]['long'], c[1]['short']))
check(r['n'] == 1 and r['items'][0]['kind'] == 'vehicle', 'B the long and short code of one car: one item', r)
r = SS.scan('%s %s' % (BODY_SG, BODY_SG.upper().replace('SGBODY1', 'SGBODY1')))
check(r['n'] == 1, 'B one body code twice: one item', r)
check(SS.scan(s0)['items'][0]['read'] == S.read(s0), 'B an item holds exactly what /api/share_read gives for its code')

# ---------------------------------------------------------------- C refusals
print('-- C refusals', flush=True)
check([code_of(SS.scan, x) for x in (None, '', '   \n', 5, ['x'], 'x' * (S.MAX_TEXT + 1))] ==
      ['share_empty'] * 5 + ['share_too_long'], 'C empty, not text, too long', [code_of(SS.scan, x) for x in (None, '', '   \n', 5, ['x'], 'x' * (S.MAX_TEXT + 1))])
r = SS.scan('no codes here, just chat about SG2 codes and SGV2- is new')
check(r['n'] == 0 and r['items'] == [] and r['more'] == 0, 'C words about codes: no item', r)
cut = s1[:-4]
r = SS.scan('Good: %s\nCut: %s\nGood too: %s' % (s0, cut, s2))
check([(i['title'], i['kind']) for i in r['items']] == [('Good', 'outfit'), ('Cut', 'bad'), ('Good too', 'outfit')] and r['items'][1]['problem'] in S.ERRORS
      and r['items'][1]['code'] == cut, 'C a cut code in a pack: its own row with the reason, the others read', r['items'][1])
r = SS.scan('Later: SG9-L-ABCDE-FGHIJ-KLMNO-PQRST\nCar later: SGV9-AAAAAAAAAAAAAAAAAAAAAAAAA')
check([i['kind'] for i in r['items']] == ['bad', 'bad'] and all(i['problem'] for i in r['items']), 'C codes of a later version: rows with a reason',
      [(i['kind'], i['problem']) for i in r['items']])
r = SS.scan('Broken body: SGBODY1-12345678.zz')
check(r['items'] and r['items'][0]['kind'] == 'bad' and r['items'][0]['detail'] == 'body', 'C a body code typed wrong: a row with a reason', r)
r = SS.scan('SGBODY9-12345678.12345678')
check(r['items'] and r['items'][0]['problem'] == 'share_version', 'C a body code of a later version', r)
txt = 'Pack\n%s\n%s\n%s\n%s' % (s0, c[0]['short'], PARTS, BODY_SG)
odd, AL = [], 'SG2-LVJP_*`>#:() \n–​'
for k in range(400):
    t = list(txt)
    for _ in range(R.randint(1, 12)):
        t[R.randrange(len(t))] = R.choice(AL + 'abcXYZ019')
    res = code_of(SS.scan, ''.join(t))
    if res not in ('ok', 'share_empty'):
        odd.append(res)
check(not odd, 'C 400 random changes of a pack: never anything raised', odd[:5])
big = '_' * 31000 + s0
t1 = time.time()
r = SS.scan(big)
check(time.time() - t1 < 1 and r['n'] == 1 and r['items'][0]['code'] == L[0] and r['items'][0]['at'] == 31000 and S.read(big)['code'] == L[0],
      'C 31,000 underscores before a code: fast (%.2f s), read as /api/share_read reads it' % (time.time() - t1), r['n'])
r = SS.scan('word__' + s0)
check(r['n'] == 0 and code_of(S.read, 'word__' + s0) != 'ok', 'C markup underscores after a word: no code, as /api/share_read', r)
r = SS.scan('\u200b\u200b' + s0)
check(r['n'] == 1 and r['items'][0]['at'] == 2, "C 'at' is the place in the pasted text (invisible characters counted)", r['items'][:1])

# ---------------------------------------------------------------- D size and speed
print('-- D size', flush=True)
many = '\n'.join('Fit %d: %s' % (i, x['short']) for i, x in enumerate(OUT[:70]))
r = SS.scan(many)
check(r['n'] == 60 and r['more'] == 10 and [i['title'] for i in r['items']] == ['Fit %d' % i for i in range(60)] and all(i['kind'] == 'outfit' for i in r['items']),
      'D 70 codes: 60 read, in order, with their names, 10 more counted', (r['n'], r['more']))
SS.scan(c[1]['short'])
filler = 'Ann — Today at 1:00 PM\nlook at this, what do you think about the jacket, any ideas for shoes?\n'


def chat(every):
    """A chat of exactly MAX_TEXT characters with a code in every `every`-th message (a car in every third of those)."""
    text, k = '', 0
    while True:
        code = ('Car %d: %s\n' % (k, c[k % len(c)]['short']) if k % 3 == 0 else 'Fit %d: %s\n' % (k, OUT[k % len(OUT)]['short'])) if k % every == 0 else ''
        add = filler + code
        if len(text) + len(add) > S.MAX_TEXT:
            break
        text, k = text + add, k + 1
    return text + ' ' * (S.MAX_TEXT - len(text))


def best(text, n=3):
    """The least CPU time of n scans (time.process_time: on this busy PC the clock also counts other programs' turns)."""
    times, r = [], None
    for _ in range(n):
        t1 = time.process_time()
        r = SS.scan(text)
        times.append(time.process_time() - t1)
    return min(times), r


few = chat(25)
t_few, r = best(few)
check(len(few) == S.MAX_TEXT and t_few < 1.0 and 8 <= r['n'] <= 20, 'D a 32,000 character chat with %d codes: %.2f s of CPU time' % (r['n'], t_few), t_few)
full = chat(1)
t_full, r = best(full)
one = []
for x in [i['code'] for i in r['items']]:
    t1 = time.process_time()
    S.read(x)
    one.append(time.process_time() - t1)
reads = sum(one) * 60 / max(len(one), 1)
check(r['n'] + r['more'] > 60 and t_full < 1.0 and t_full < reads * 1.5 + 0.5,
      'D a 32,000 character chat with %d codes, 60 read: %.2f s of CPU time; the 60 reads alone (/api/share_read\'s work) take %.2f s here, scan adds the rest'
      % (r['n'] + r['more'], t_full, reads), (t_full, reads))

# ---------------------------------------------------------------- E a share file
print('-- E file', flush=True)
fx = json.dumps({'format': osh.FILE_FORMAT, 'version': 1, 'outfits': []})
try:
    import sharefiles as F
    o0 = osh.decode(o[0]['long'])
    ftext = osh.export_file([{'name': 'From file', 'character': o0['character'], 'label': o0['label'], 'flag': o0['flag'], 'kits': o0['kits']}]) \
        if hasattr(osh, 'export_file') else None
except Exception as e:  # noqa: BLE001
    ftext = None
if ftext is None:                                # the file as Save Garage writes it (sharefiles reads it; the test of sharefiles has the shapes)
    o0 = osh.decode(o[0]['long'])
    ftext = json.dumps({'format': osh.FILE_FORMAT, 'version': 1, 'outfits': [{'name': 'From file', 'character': o0['character'], 'label': o0['label'],
                                                                              'flag': o0['flag'], 'kits': o0['kits']}]})
try:
    F.read(ftext)
    r = SS.scan(ftext)
    check(r.get('file') and r['n'] == 1 and r['items'][0]['kind'] == 'outfit' and r['items'][0]['code'] == L[0], 'E a share file\'s text: its outfit', r)
except fl.FeatureError as e:
    check(False, 'E a share file (the shape this test writes is not one sharefiles reads: %s)' % e)
check(SS.scan('{"a": 1}\n' + s0)['items'][0]['code'] == L[0], 'E JSON that is no share file: its codes are found as in any text')

# ---------------------------------------------------------------- F nothing written; the route
print('-- F route', flush=True)
wrote, real_open = [], builtins.open


def spy(f, mode='r', *a, **k):
    if any(x in str(mode) for x in 'wax+'):
        wrote.append(f)
    return real_open(f, mode, *a, **k)


builtins.open = spy
try:
    for name, text, want in SHAPES:
        SS.scan(text)
    SS.scan(many)
finally:
    builtins.open = real_open
check(not wrote, 'F nothing written while scanning', wrote[:3])

from http.server import ThreadingHTTPServer  # noqa: E402
import app  # noqa: E402
app.STATE.update(console={'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}, user={'id': 'ABCD1234', 'name': 'user'}, slots=[])
srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
try:
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def post(path, body):
        q = urllib.request.Request('http://127.0.0.1:%d%s' % (srv.server_address[1], path), data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        try:
            with op.open(q, timeout=60) as fh:
                return fh.status, json.loads(fh.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b'{}')
    text = SHAPES[9][1]
    s_, j = post('/api/share_scan', {'text': text})
    check(s_ == 200 and j == json.loads(json.dumps(SS.scan(text))), 'F POST /api/share_scan', (s_, str(j)[:200]))
    check([post('/api/share_scan', {'text': x}) for x in (None, '', 'x' * (S.MAX_TEXT + 1))] ==
          [(409, {'error': 'share_empty', 'detail': ''}), (409, {'error': 'share_empty', 'detail': ''}), (409, {'error': 'share_too_long', 'detail': ''})], 'F its refusals')
finally:
    srv.shutdown()
    srv.server_close()

print('%.1f s' % (time.time() - T0))
print('%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
