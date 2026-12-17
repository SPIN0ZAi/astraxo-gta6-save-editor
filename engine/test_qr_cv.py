# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
"""1.2.7 Trial, Easy sharing: ui/qr.js (QR.make, QR.read; run in node) against others' QR code. A plain script: PASS/FAIL
counts, exit 0 only when every check passes. Needs node and OpenCV (cv2): without cv2 it says so and stops (exit 0, SKIP).
No network, no save, nothing written outside a temporary folder of its own.

  A make     220 random texts of 1 to 900 characters (alphanumeric, bytes, UTF-8) and 12 of 1,000 to 2,900 (level L,
             versions 25 to 40): OpenCV's reader reads every code QR.make makes, to the same text
  B read     codes made by engine/qr.py (versions 1 to 10, levels L and M) and by OpenCV's encoder (levels L, M, Q, H,
             alphanumeric, bytes, numeric): QR.read reads each one
  C pictures make -> a 1600 x 900 share picture over a screenshot-like background -> PNG, JPEG 70, WebP 75, 60% to 200%,
             turned -> QR.read. A table of the read rate against the text's length (--table: the full table, a few
             minutes; else a short one). A picture without a code: null.

python -B engine/test_qr_cv.py [--table]"""
import json, os, random, struct, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
QRJS = os.path.join(HERE, '..', 'ui', 'qr.js')
try:
    import cv2
    import numpy as np
except ImportError:
    print('SKIP: OpenCV (cv2) and numpy are not installed here')
    sys.exit(0)
import qr as engine_qr  # noqa: E402

passed = failed = 0
T0 = time.time()
R = random.Random(20261216)
FULL = '--table' in sys.argv
ALNUM = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:'
B62 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'


def check(ok, name, info=''):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print('PASS' if ok else 'FAIL', name, '' if ok else str(info)[:600], flush=True)
    return ok


# one node for all reads: frames of u32 width, u32 height, RGBA -> one JSON line {text, cpu}
SERVER = r'''
const QR = require(process.argv[1]); let buf = Buffer.alloc(0);
process.stdin.on('data', d => { buf = Buffer.concat([buf, d]);
  for (;;) { if (buf.length < 8) return; const w = buf.readUInt32LE(0), h = buf.readUInt32LE(4), n = 8 + w * h * 4; if (buf.length < n) return;
    const data = new Uint8ClampedArray(buf.buffer.slice(buf.byteOffset + 8, buf.byteOffset + n)); buf = buf.subarray(n);
    const c0 = process.cpuUsage(), t0 = Date.now(), text = QR.read({width: w, height: h, data}), c = process.cpuUsage(c0);
    process.stdout.write(JSON.stringify({text, cpu: (c.user + c.system) / 1000, ms: Date.now() - t0}) + '\n'); } });
'''
srv = subprocess.Popen(['node', '-e', SERVER, os.path.abspath(QRJS)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def node_read(img):
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    rgba = cv2.cvtColor(img, cv2.COLOR_BGR2RGBA)
    h, w = rgba.shape[:2]
    srv.stdin.write(struct.pack('<II', w, h) + rgba.tobytes())
    srv.stdin.flush()
    return json.loads(srv.stdout.readline())


def make_many(texts):
    p = subprocess.run(['node', '-e', 'const Q=require(process.argv[1]);const t=JSON.parse(require("fs").readFileSync(0,"utf8"));'
                        'process.stdout.write(JSON.stringify(t.map(x=>Q.make(x))))', os.path.abspath(QRJS)],
                       input=json.dumps(texts), capture_output=True, text=True, encoding='utf-8')
    return json.loads(p.stdout)


def image(rows, px, quiet=4):
    m = np.array([[c == '1' for c in r] for r in rows], np.uint8)
    img = np.pad(np.where(m, 0, 255).astype(np.uint8), quiet, constant_values=255)
    return cv2.resize(img, None, fx=px, fy=px, interpolation=cv2.INTER_NEAREST)


DETECTORS = [cv2.QRCodeDetector()] + ([cv2.QRCodeDetectorAruco()] if hasattr(cv2, 'QRCodeDetectorAruco') else [])


def cv_read(rows):
    """OpenCV's reading of a code (its detector misses some large clean codes at one size: a few sizes and both detectors)."""
    for d in DETECTORS:
        for px in (8, 5, 3, 10):
            try:
                t, _, _ = d.detectAndDecode(image(rows, px))
            except cv2.error:
                t = ''
            if t:
                return t
    return ''


def same_text(got, want):
    # OpenCV gives the bytes of a code without an ECI as Latin-1 text: the same bytes count as the same text
    return got == want or got == want.encode('utf-8').decode('latin-1')


# ---------------------------------------------------------------- A make -> OpenCV
print('-- A make, read by OpenCV', flush=True)
texts = []
for i in range(220):
    n = 1 + int(R.random() ** 1.5 * 900)
    k = i % 4
    t = ''.join(R.choice(ALNUM if k == 0 else B62 if k == 1 else B62 + '-_.~') for _ in range(n))
    texts.append(t + ('é✓' if k == 3 and i % 8 == 3 else ''))
longs = [''.join(R.choice(B62) for _ in range(n)) for n in range(1000, 2901, 170)]
made = make_many(texts + longs)
bad = [(m['version'], m['level'], m['mode'], len(t)) for t, m in zip(texts + longs, made) if not same_text(cv_read(m['rows']), t)]
vers = sorted({m['version'] for m in made})
check(not bad, 'A %d codes of QR.make read by OpenCV %s to the same text: versions %d to %d, levels %s, modes %s'
      % (len(made), cv2.__version__, vers[0], vers[-1], sorted({m['level'] for m in made}), sorted({m['mode'] for m in made})), bad[:6])
check(vers[-1] == 40 and any(m['level'] == 'L' for m in made) and all(m['level'] == 'M' for m in made[:220]), 'A 1 to 900 characters at level M; longer at L, up to version 40')

# ---------------------------------------------------------------- B others' codes -> QR.read
print('-- B others\' codes, read by QR.read', flush=True)
bad, n = [], 0
for ecl in ('L', 'M'):
    for ver_len in (1, 10, 25, 50, 80, 120, 160, 200, 230):
        t = ''.join(R.choice(B62 + ' :/') for _ in range(ver_len))
        try:
            rows = engine_qr.matrix(t, ecl)
        except Exception:  # noqa: BLE001 - longer than its version 10 holds
            continue
        n += 1
        got = node_read(cv2.cvtColor(image(rows, 4), cv2.COLOR_GRAY2BGR))['text']
        if got != t:
            bad.append(('engine/qr.py', ecl, len(rows), ver_len, got))
check(n >= 16 and not bad, 'B %d codes of engine/qr.py (versions 1 to 10, L and M): read' % n, bad[:4])
enc_n, bad, broken = 0, [], []
LV = {'L': cv2.QRCodeEncoder_CORRECT_LEVEL_L, 'M': cv2.QRCodeEncoder_CORRECT_LEVEL_M, 'Q': cv2.QRCodeEncoder_CORRECT_LEVEL_Q, 'H': cv2.QRCodeEncoder_CORRECT_LEVEL_H}
MODES = {'auto': cv2.QRCodeEncoder_MODE_AUTO, 'byte': cv2.QRCodeEncoder_MODE_BYTE, 'alnum': cv2.QRCodeEncoder_MODE_ALPHANUMERIC, 'numeric': cv2.QRCodeEncoder_MODE_NUMERIC}
for lv in LV:
    for mode in MODES:
        for size in (5, 40, 150, 400):
            chars = '0123456789' if mode == 'numeric' else ALNUM if mode == 'alnum' else B62 + '-_'
            t = ''.join(R.choice(chars) for _ in range(size))
            p = cv2.QRCodeEncoder_Params()
            p.correction_level, p.mode = LV[lv], MODES[mode]
            try:
                q = cv2.QRCodeEncoder_create(p).encode(t)
            except cv2.error:
                continue
            if q is None or not q.size:
                continue
            enc_n += 1
            img = cv2.resize(q, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
            img = np.pad(img, 16, constant_values=255)
            got = node_read(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))['text']
            if got != t:
                # OpenCV 5.0's encoder can put more bytes into a version than the version holds (400 bytes at level H into
                # version 20, which holds 382): such a code is broken, and OpenCV's own reader does not read it either
                own = [d.detectAndDecode(cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_NEAREST))[0] for d in DETECTORS for f in (1, 2)]
                (broken if t not in own else bad).append(('opencv', lv, mode, size, (q.shape[0] - 8 - 17) // 4, got and got[:20]))
check(enc_n >= 50 and not bad and len(broken) <= 4, 'B %d codes of OpenCV\'s encoder (levels L, M, Q, H; auto, byte, alphanumeric, numeric): read, but %d that '
      'OpenCV\'s own reader cannot read either (its encoder overfilled the version: %s)' % (enc_n - len(broken), len(broken), broken), (bad[:6], broken))


# ---------------------------------------------------------------- C pictures
print('-- C pictures', flush=True)


def background(kind, seed):
    r = np.random.default_rng(seed)
    if kind == 'photo':                          # a real photo, as large as a screenshot (ui/ps5-real.webp, scaled up)
        src = cv2.imread(os.path.join(HERE, '..', 'ui', 'ps5-real.webp'))
        img = cv2.resize(src, (1600, 900), interpolation=cv2.INTER_CUBIC)
        return cv2.add(img, r.integers(0, 18, img.shape, dtype=np.uint8))
    img = np.zeros((900, 1600, 3), np.uint8)    # 'busy': a game-like scene with many hard edges
    for y in range(900):
        img[y] = (40 + y // 8, 60 + y // 12, 120 - y // 10)
    for _ in range(260):
        c = tuple(int(x) for x in r.integers(0, 255, 3))
        x, y, k = int(r.integers(0, 1600)), int(r.integers(0, 900)), r.integers(0, 4)
        if k == 0:
            cv2.rectangle(img, (x, y), (x + int(r.integers(4, 200)), y + int(r.integers(4, 120))), c, -1)
        elif k == 1:
            cv2.circle(img, (x, y), int(r.integers(3, 60)), c, -1)
        elif k == 2:
            cv2.line(img, (x, y), (int(r.integers(0, 1600)), int(r.integers(0, 900))), c, int(r.integers(1, 5)))
        else:
            cv2.putText(img, 'MISSION PASSED', (x, y), cv2.FONT_HERSHEY_SIMPLEX, float(r.uniform(0.5, 2)), c, 2)
    for y in range(0, 900, 6):
        img[y:y + 2, 1200:1500] = 0
    img = cv2.GaussianBlur(img, (3, 3), 0)
    return cv2.add(img, r.integers(0, 25, img.shape, dtype=np.uint8))


def picture(q, box, bg):
    """A share picture: a soft dark side with the name, the code in a white box `box` pixels wide (quiet zone 4 modules)."""
    img = bg.copy()
    img[:, :700] = (img[:, :700] * np.linspace(0.35, 1, 700)[None, :, None]).astype(np.uint8)
    cv2.putText(img, 'Black Cat', (60, 160), cv2.FONT_HERSHEY_DUPLEX, 3, (255, 255, 255), 4)
    x0, y0 = 1600 - 60 - box, 900 - 60 - box - 40
    cv2.rectangle(img, (x0 - 12, y0 - 12), (x0 + box + 12, y0 + box + 52), (255, 255, 255), -1)
    m = np.array([[c == '1' for c in r] for r in q['rows']], np.uint8)
    qi = np.pad(np.where(m, 0, 255).astype(np.uint8), 4, constant_values=255)
    qi = cv2.resize(qi, (box, box), interpolation=cv2.INTER_AREA)      # as a canvas draws it scaled: soft edges
    img[y0:y0 + box, x0:x0 + box] = cv2.cvtColor(qi, cv2.COLOR_GRAY2BGR)
    cv2.putText(img, 'Astra XO by JazzBuzz', (x0, y0 + box + 34), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (40, 40, 40), 1)
    return img, box / (q['size'] + 8)


def enc(img, ext, q):
    _, b = cv2.imencode(ext, img, q)
    return cv2.imdecode(b, cv2.IMREAD_COLOR)


def scale(img, f):
    return cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)


J70, WEBP = [cv2.IMWRITE_JPEG_QUALITY, 70], [cv2.IMWRITE_WEBP_QUALITY, 75]
CHANGES = [('PNG', lambda i: i), ('JPEG70', lambda i: enc(i, '.jpg', J70)), ('WebP75', lambda i: enc(i, '.webp', WEBP)),
           ('60%', lambda i: scale(i, 0.6)), ('60%+JPEG70', lambda i: enc(scale(i, 0.6), '.jpg', J70)), ('75%+WebP', lambda i: enc(scale(i, 0.75), '.webp', WEBP)),
           ('150%', lambda i: scale(i, 1.5)), ('200%+JPEG70', lambda i: enc(scale(i, 2.0), '.jpg', J70)),
           ('turn90', lambda i: cv2.rotate(i, cv2.ROTATE_90_CLOCKWISE)), ('turn180+WebP', lambda i: enc(cv2.rotate(i, cv2.ROTATE_180), '.webp', WEBP)),
           ('turn270+JPEG70', lambda i: enc(cv2.rotate(i, cv2.ROTATE_90_COUNTERCLOCKWISE), '.jpg', J70))]


def code_text(n, alnum):
    if alnum:                                    # an SG2 outfit code's shape
        return 'SG2-L-' + '-'.join(''.join(R.choice('0123456789ABCDEFGHJKMNPQRSTVWXYZ') for _ in range(5)) for _ in range(max(1, (n - 6) // 6)))
    return 'SGV2-' + ''.join(R.choice(B62) for _ in range(n - 5))   # an SGV2 car code's shape


LENGTHS = [(40, True), (120, True), (120, False), (300, False), (500, False), (700, False), (900, False)] if FULL else [(40, True), (300, False), (900, False)]
BOXES = (220, 300, 400) if FULL else (400,)
PER = 3 if FULL else 1
table, cpu, wrong = [], [], 0
for box in BOXES:
    for n, aln in LENGTHS:
        ts = [code_text(n, aln) for _ in range(PER)]
        qs = make_many(ts)
        cells, mods = {c[0]: 0 for c in CHANGES}, []
        for k, (t, q) in enumerate(zip(ts, qs)):
            img, mod = picture(q, box, background('busy' if k % 2 == 0 else 'photo', k + n + box))
            mods.append(mod)
            for name, fn in CHANGES:
                r = node_read(fn(img))
                cpu.append(r['cpu'])
                cells[name] += r['text'] == t
                wrong += r['text'] is not None and r['text'] != t
        table.append((box, len(ts[0]), 'alnum' if aln else 'bytes', qs[0]['version'], sum(mods) / len(mods), cells))
print('QR box (px) | characters | mode  | version | px a module | ' + ' | '.join(c[0] for c in CHANGES))
for box, n, mode, v, mod, cells in table:
    print('%11d | %10d | %-5s | %7d | %11.2f | ' % (box, n, mode, v, mod) + ' | '.join('%d/%d' % (cells[c[0]], PER) for c in CHANGES), flush=True)
reads = [r for row in table for r in row[5].values()]
want_all = [row for row in table if row[0] >= 400]
check(wrong == 0, 'C never a wrong text (%d pictures read)' % (len(reads) * PER))
check(all(v == PER for row in want_all for v in row[5].values()), 'C a 400 px QR box: every length up to 900 characters read after every change (60% of a 900 character code: about 2 px a module)',
      [(r[1], {k: v for k, v in r[5].items() if v < PER}) for r in want_all])
nulls = []
for k in range(4):
    bg = background('busy' if k % 2 == 0 else 'photo', 900 + k)
    for name, fn in (CHANGES[0], CHANGES[1], CHANGES[7]):
        r = node_read(fn(bg))
        nulls.append((r['text'], r['cpu'], r['ms'], name))
big_cpu = max(x[1] for x in nulls if x[3] != '200%+JPEG70')
check(all(x[0] is None for x in nulls) and big_cpu < 500, 'C screenshots without a code: null; 1600 x 900 at most %.0f ms of CPU time (3200 x 1800: %.0f ms; by the clock at most %.0f ms on this busy PC)'
      % (big_cpu, max(x[1] for x in nulls if x[3] == '200%+JPEG70'), max(x[2] for x in nulls)), nulls)
print('read CPU time with a code: median %.0f ms, slowest %.0f ms' % (sorted(cpu)[len(cpu) // 2], max(cpu)))
srv.stdin.close()
srv.wait()
print('%.1f s' % (time.time() - T0))
print('%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
