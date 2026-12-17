"""Body codes (ui/body-code.js, 2026-12-16, Trial): our AXBODY1 code and Save Garage's SGBODY1 code, made and read by the page's own
file in Node against the engine's slider table. Nothing here reads a save.
  python -I -B -X utf8 engine/test_body_code.py"""
import json
import pathlib
import random
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import characters as C                                                     # noqa: E402

TABLE = [{'id': s['id'], 'name': s['name'], 'opts': [list(o) for o in s['opts']]} for s in C.CL.SLIDERS]
passed = failed = 0


def ok(what, good, more=''):
    global passed, failed
    if good:
        passed += 1
    else:
        failed += 1
        print('FAILED', what, str(more)[:400])


def node(calls, table=TABLE):
    """[[function, args...]] -> [answer], with the slider table as the last argument; a throw is {'threw': its text}."""
    js = ("const B = require(%s), {T, C} = JSON.parse(require('fs').readFileSync(0, 'utf8')), one = ([f, ...a]) => { try { return f === 'ORDER' ? B.ORDER : B[f](...a, T); } "
          "catch (e) { return {threw: String(e)}; } }; process.stdout.write(JSON.stringify(C.map(one)));" % json.dumps(str(HERE.parent / 'ui' / 'body-code.js')))
    r = subprocess.run([shutil.which('node'), '-e', js], input=json.dumps({'T': table, 'C': calls}), capture_output=True, text=True, encoding='utf-8', timeout=300)
    if r.returncode:
        raise SystemExit('node failed: ' + r.stderr[-1500:])
    return json.loads(r.stdout)


rnd = random.Random(20261216)
hex8 = lambda: '%08x' % rnd.randrange(1, 2 ** 32)
NAMES = ['', '', 'Summer', 'Für den Strand', '日本語の体', '💪 big arms 💪', 'a' * 60, 'ÄÖÜ' * 12, '  two   spaces ', 'x‮y\u0007z', '<img src=x onerror=alert(1)>', "');--", '${1}']


def body():
    many = rnd.choice([0, 1, 2, 5, 9, 20, 35])
    shape = {s['id']: rnd.choice(s['opts'])[1] for s in rnd.sample(TABLE, many)}
    hair = {k: hex8() for k in ('style', 'colour', 'beard', 'beardColour', 'brows', 'lashes') if rnd.random() < .4} if rnd.random() < .5 else None
    return {'shape': shape, 'who': rnd.choice([0, 1, None]), 'hair': hair, 'tattoos': [hex8() for _ in range(rnd.choice([0, 0, 1, 4, 64]))], 'name': rnd.choice(NAMES)}


# 1. the table the 35 bits stand for
order = node([['ORDER']])[0]
ok('every slider of the engine has its place in the code, and no other', sorted(order) == sorted(s['id'] for s in TABLE) and len(order) == 35, order)
ok('every amount fits: -1.0 to 1.0 in steps of 0.1, once for each slider', all(len({round(a * 10) for a, _ in s['opts']}) == len(s['opts']) and all(
    abs(a * 10 - round(a * 10)) < 1e-9 and -1 <= a <= 1 for a, _ in s['opts']) for s in TABLE))

# 2. there and back, 3,000 bodies
bodies = [body() for _ in range(3000)]
codes = node([['make', b] for b in bodies])
back = node([['read', c] for c in codes])


def clean(name):
    out = ''
    for ch in re.sub(r'\s+', ' ', re.sub('[\u0000-\u001f\u007f-\u009f​-‏ -‮⁦-⁩﻿]', ' ', name)).strip():
        if len((out + ch).encode()) > 32:
            break
        out += ch
    return out.strip()


bad = []
for b, c, r in zip(bodies, codes, back):
    if not b['shape'] and not b['hair'] and not b['tattoos']:
        bad += [] if c == '' and r == {'error': 'none'} else [(b, c, r)]
    elif not re.fullmatch(r'AXBODY1-[0-9A-HJKMNP-TV-Z]{1,4}(-[0-9A-HJKMNP-TV-Z]{1,4})*', c) or r != {'kind': 'ax', 'who': b['who'], 'shape': b['shape'], 'hair': b['hair'] or None, 'tattoos': b['tattoos'], 'name': clean(b['name'])}:
        bad.append((b, c, r))
ok('3,000 bodies with hair, tattoos and names come back the same', not bad, bad[:1])
full = {s['id']: s['opts'][-1][1] for s in TABLE}
whole, whole_sg = node([['make', {'shape': full, 'who': 0}], ['makeSG', full]])
ok('a body with all 35 sliders: at most 70 characters, Save Garage\'s code 322', len(whole) <= 70 and len(whole_sg) == 322, (len(whole), len(whole_sg), whole))

# 3. the format stays: these codes were made on 2026-12-16 and must always mean the same body
FIXED = json.loads((HERE / 'test_body_code.json').read_text(encoding='utf-8')) if (HERE / 'test_body_code.json').exists() else []
ok('the kept examples are there', len(FIXED) >= 6, len(FIXED))
for (want, code), got, made in zip(FIXED, node([['read', c] for _, c in FIXED]), node([['make', w] for w, _ in FIXED])):
    ok('a code of the first day means the same body: ' + code[:40], got == dict(want, kind='ax') and made == code, (got, made))

# 4. typed wrong: every other character at every place, and every two neighbours swapped, is refused
ABC = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'
wrong, n = [], 0
for c in [whole] + [c for c in codes if 30 < len(c) < 90][:6]:
    head, t = c[:8], c[8:]
    tries = [t[:i] + x + t[i + 1:] for i, ch in enumerate(t) if ch != '-' for x in ABC if x != ch]
    plain = t.replace('-', '')
    tries += [plain[:i] + plain[i + 1] + plain[i] + plain[i + 2:] for i in range(len(plain) - 1) if plain[i] != plain[i + 1]]
    tries += [plain[:i] + plain[i + 1:] for i in range(len(plain))] + [plain[:k] for k in range(len(plain))]
    n += len(tries)
    wrong += [(x, r) for x, r in zip(tries, node([['read', head + x] for x in tries])) if 'error' not in r and not plain.startswith(x.replace('-', '') + '#')]
ok('%d wrong copies are all refused' % n, not wrong, wrong[:2])

# 5. how people paste
c = codes[next(i for i, b in enumerate(bodies) if len(b['shape']) == 9 and not b['tattoos'])]
want = node([['read', c]])[0]
pastes = [c.lower(), '  ' + c + '\n', 'my Lucia: `' + c + '` enjoy', '**' + c + '**', c + '.', c + ', thanks', '(' + c + ')', 'AXBODY1- ' + c[8:].replace('-', ' '), c[:8] + c[8:].replace('-', ''),
          c.replace('0', 'O').replace('AXBODY', 'AXBODY').replace('AXBOOY', 'AXBODY'), c[:8] + c[8:].replace('1', 'l'), c + ' ' + whole, c + '\n' + whole_sg]
for p, r in zip(pastes, node([['read', p] for p in pastes])):
    ok('pasted as ' + p[:60], r == want, r)
junk = {'': 'none', 'hello': 'none', 'AXBODY1-': 'bad', 'AXBODY1': 'bad', 'AXBODY2-ABCD': 'newer', 'SGBODY2-%s' % TABLE[0]['opts'][0][1]: 'newer', 'AXBODY1-UUUU-UUUU-UUUU-UUUU': 'bad', 'AXBODY1-ABCD': 'bad',
        'AXBODY1-' + '0' * 40: 'typo', 'SG2-abc': 'none', 'AXBODY1-' + 'Z' * 100000: 'typo', 'SGBODY1-' + 'a' * 100000: 'bad'}
for p, r in zip(junk, node([['read', p] for p in junk])):
    ok('not a code: ' + p[:40], r == {'error': junk[p]}, r)
ok('no text at all never throws', node([['read', x] for x in (None, 5, {}, [], True)]) == [{'error': 'none'}] * 5)

# 6. Save Garage's code: made as he makes it, read as strictly as he reads it
cv, wb = next(s for s in TABLE if s['name'] == 'Chest: volume'), next(s for s in TABLE if s['name'] == 'Weight: belly')
a, b, b2 = cv['opts'][3][1], wb['opts'][4][1], wb['opts'][5][1]
sg = {'SGBODY1-%s.%s' % (a, b): {cv['id']: a, wb['id']: b}, 'sgbody1-%s' % a.upper(): {cv['id']: a}, 'try `SGBODY1-%s.%s`!' % (a, b): {cv['id']: a, wb['id']: b}, 'SGBODY1-%s.' % a: {cv['id']: a},
      'SGBODY1-%s.%s' % (b, b2): 'bad', 'SGBODY1-%s.12345678' % a: 'newer', 'SGBODY1-%s' % cv['id']: 'newer', 'SGBODY1-': 'bad', 'SGBODY1-%s..%s' % (a, b): 'bad', 'SGBODY1-%s,%s' % (a, b): 'bad',
      'SGBODY1-%s' % a[:7]: 'bad', 'SGBODY1-%sz' % a: 'bad', 'SGBODY1-%s.%s' % (a, b[:7]): 'bad', 'SGBODY1-' + '.'.join([a] * 40): 'bad', 'SGBODY1-__proto__': 'bad'}
for (p, w), r in zip(sg.items(), node([['read', p] for p in sg])):
    ok('his code ' + p[:60], r == ({'error': w} if isinstance(w, str) else {'kind': 'sg', 'who': None, 'shape': w, 'hair': None, 'tattoos': [], 'name': ''}), r)
made = node([['makeSG', x['shape']] for x in bodies])
ok('his code of 3,000 bodies comes back the same', all((m == '' and not x['shape']) or (r.get('shape') == x['shape'] and r['kind'] == 'sg') for x, m, r in zip(bodies, made, node([['read', m] for m in made]))))
ok('his code has his table\'s order', all(m == '' or m == 'SGBODY1-' + '.'.join(x['shape'][s['id']] for s in TABLE if s['id'] in x['shape']) for x, m in zip(bodies, made)))

# 7. an older or newer table: what it does not know is said, never guessed
old = [s for s in TABLE if s['name'] != 'Chest: volume']
r = node([['read', whole], ['read', whole_sg], ['make', {'shape': {cv['id']: a}}], ['makeSG', {cv['id']: a}]], old) + node([['read', whole]], None)
ok('a slider this editor does not have', r == [{'error': 'newer'}, {'error': 'bad'}, '', '', {'error': 'newer'}] or r == [{'error': 'newer'}, {'error': 'newer'}, '', '', {'error': 'newer'}], r)

print('%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
