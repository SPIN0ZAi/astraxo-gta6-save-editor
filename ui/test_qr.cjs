// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
'use strict';
// 1.2.7 Trial, Easy sharing: ui/qr.js (window.QR) on its own, in node, with no library. PASS/FAIL lines, exit 0 only when all pass.
//   A make     the version, level and mode rules; every version 1 to 40 is made; too long gives null
//   B errors   Reed-Solomon: up to half the ECC codewords of a block damaged is corrected; damaged modules in a picture still read
//   C read     make -> picture -> read for 220 random texts of 1 to 900 characters (and longer ones at level L), at 2 to 6 pixels a
//              module, the 4 turns, scaled down and up, light noise, on a busy background
//   D no code  pictures without a code: null, under half a second each; junk input: null, never an exception
// OpenCV's reader and encoder and engine/qr.py are checked against this file in engine/test_qr_cv.py.
// node ui/test_qr.cjs
const path = require('path');
const QR = require(path.join(__dirname, 'qr.js'));

let passed = 0, failed = 0;
const check = (ok, name, info = '') => { if (ok) passed++; else failed++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : ' ' + String(info).slice(0, 400))); return ok; };
let seed = 20261216;
const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const ri = n => Math.floor(rnd() * n);
const ALNUM = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:';
const B62 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';
const text = (n, set) => { let s = ''; for (let i = 0; i < n; i++) s += set[ri(set.length)]; return s; };

// a busy background: gradients, blocks, lines, stripes (a game screenshot has many hard edges)
function background(w, h) {
  const d = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 4; d[i] = 40 + y / 6; d[i + 1] = 60 + x / 10; d[i + 2] = 120 - y / 8; d[i + 3] = 255; }
  for (let k = 0; k < 120; k++) {
    const x0 = ri(w), y0 = ri(h), bw = 4 + ri(160), bh = 4 + ri(90), c = [ri(256), ri(256), ri(256)];
    for (let y = y0; y < Math.min(h, y0 + bh); y++) for (let x = x0; x < Math.min(w, x0 + bw); x++) { const i = (y * w + x) * 4; d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; }
  }
  for (let y = 0; y < h; y += 6) for (let x = Math.floor(w * 0.7); x < Math.floor(w * 0.9); x++) for (let t = 0; t < 2 && y + t < h; t++) { const i = ((y + t) * w + x) * 4; d[i] = d[i + 1] = d[i + 2] = 0; }
  return {width: w, height: h, data: d};
}
// the code in a white box, `px` pixels a module (a fraction: drawn as a canvas scales it, the edge pixels grey)
function paint(img, q, px, ox, oy) {
  const n = q.size + 8, W = Math.ceil(n * px);
  for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {
    let dark = 0, s = 0;
    for (let sy = 0; sy < 3; sy++) for (let sx = 0; sx < 3; sx++) {
      const mx = Math.floor((x + (sx + 0.5) / 3) / px) - 4, my = Math.floor((y + (sy + 0.5) / 3) / px) - 4;
      s++; if (mx >= 0 && my >= 0 && mx < q.size && my < q.size && q.rows[my][mx] === '1') dark++;
    }
    const v = 255 - Math.round(255 * dark / s), i = ((oy + y) * img.width + ox + x) * 4;
    if (oy + y < img.height && ox + x < img.width) { img.data[i] = img.data[i + 1] = img.data[i + 2] = v; }
  }
  return img;
}
// as a canvas draws it with one fillRect a module at fractional places: each module is smoothed on its own, so two dark
// modules side by side leave a light seam between them (about 64 of 255 where each covers half a pixel)
function paintSeams(img, q, px, ox, oy) {
  const n = q.size + 8, W = Math.ceil(n * px);
  for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) { const i = ((oy + y) * img.width + ox + x) * 4; img.data[i] = img.data[i + 1] = img.data[i + 2] = 255; }
  const val = new Float32Array(W * W).fill(1);
  for (let my = 0; my < q.size; my++) for (let mx = 0; mx < q.size; mx++) {
    if (q.rows[my][mx] !== '1') continue;
    const x0 = (mx + 4) * px, y0 = (my + 4) * px, x1 = x0 + px, y1 = y0 + px;
    for (let y = Math.floor(y0); y < Math.ceil(y1); y++) for (let x = Math.floor(x0); x < Math.ceil(x1); x++) {
      const cov = (Math.min(x1, x + 1) - Math.max(x0, x)) * (Math.min(y1, y + 1) - Math.max(y0, y));
      val[y * W + x] *= 1 - cov;
    }
  }
  for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) { const i = ((oy + y) * img.width + ox + x) * 4; img.data[i] = img.data[i + 1] = img.data[i + 2] = Math.round(255 * val[y * W + x]); }
  return img;
}
function rotate(img, turns) {
  let cur = img;
  for (let t = 0; t < turns; t++) {
    const {width: w, height: h, data} = cur, out = new Uint8ClampedArray(data.length);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const s = (y * w + x) * 4, d = (x * h + (h - 1 - y)) * 4; for (let k = 0; k < 4; k++) out[d + k] = data[s + k]; }
    cur = {width: h, height: w, data: out};
  }
  return cur;
}
function resample(img, f) {                     // area average down, bilinear up
  const w = Math.max(1, Math.round(img.width * f)), h = Math.max(1, Math.round(img.height * f)), out = new Uint8ClampedArray(w * h * 4);
  const src = img.data, W = img.width, H = img.height;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const o = (y * w + x) * 4;
    if (f < 1) {
      const x0 = x / f, x1 = (x + 1) / f, y0 = y / f, y1 = (y + 1) / f; let r = 0, g = 0, b = 0, n = 0;
      for (let yy = Math.floor(y0); yy < Math.min(H, Math.ceil(y1)); yy++) for (let xx = Math.floor(x0); xx < Math.min(W, Math.ceil(x1)); xx++) {
        const wt = (Math.min(x1, xx + 1) - Math.max(x0, xx)) * (Math.min(y1, yy + 1) - Math.max(y0, yy)), i = (yy * W + xx) * 4;
        r += src[i] * wt; g += src[i + 1] * wt; b += src[i + 2] * wt; n += wt;
      }
      out[o] = r / n; out[o + 1] = g / n; out[o + 2] = b / n;
    } else {
      const sx = Math.min(W - 1.001, Math.max(0, (x + 0.5) / f - 0.5)), sy = Math.min(H - 1.001, Math.max(0, (y + 0.5) / f - 0.5));
      const ix = Math.floor(sx), iy = Math.floor(sy), fx = sx - ix, fy = sy - iy;
      for (let k = 0; k < 3; k++) {
        const a = src[(iy * W + ix) * 4 + k], b = src[(iy * W + ix + 1) * 4 + k], c = src[((iy + 1) * W + ix) * 4 + k], d = src[((iy + 1) * W + ix + 1) * 4 + k];
        out[o + k] = (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy;
      }
    }
    out[o + 3] = 255;
  }
  return {width: w, height: h, data: out};
}
function noise(img, amp) { const d = img.data; for (let i = 0; i < d.length; i += 4) { const n = ri(2 * amp + 1) - amp; d[i] += n; d[i + 1] += n; d[i + 2] += n; } return img; }

// ---------------------------------------------------------------- A make
console.log('-- A make');
{
  const a = QR.make('SG2-L-18KFK-G0R0C-JG3SG-2Q044'), b = QR.make('SGV2-1e3NjE8kBrmalqdL'), e = QR.make('Ünïcödé ✓');
  check(a.mode === 'alnum' && a.level === 'M' && b.mode === 'byte' && e.mode === 'byte' && a.size === a.version * 4 + 17 && a.rows.length === a.size && a.rows.every(r => /^[01]+$/.test(r) && r.length === a.size),
    'A alphanumeric for an SG2 code, bytes for mixed case and UTF-8; rows of 0 and 1', JSON.stringify([a.mode, b.mode, e.mode]));
  const big = QR.make(text(900, B62)), alnumBig = QR.make(text(900, ALNUM));
  check(big.level === 'M' && big.version <= 24 && alnumBig.level === 'M', 'A 900 characters of a car code: level M, version ' + big.version + ' (alphanumeric: ' + alnumBig.version + ')');
  const lvlL = QR.make(text(1300, B62));
  check(lvlL && lvlL.level === 'L' && lvlL.version > 24, 'A 1,300 bytes: level L (M would need a version over 24), version ' + (lvlL && lvlL.version));
  // the byte capacities of the standard's table: level M for versions 1 to 24, L for 25 to 40 (the rule of make)
  const CAP_M = [0, 14, 26, 42, 62, 84, 106, 122, 152, 180, 213, 251, 287, 331, 362, 412, 450, 504, 560, 624, 666, 711, 779, 857, 911];
  const CAP_L = {25: 1273, 26: 1367, 27: 1465, 28: 1528, 29: 1628, 30: 1732, 31: 1840, 32: 1952, 33: 2068, 34: 2188, 35: 2303, 36: 2431, 37: 2563, 38: 2699, 39: 2809, 40: 2953};
  const off = [];
  for (let v = 1; v <= 40; v++) {
    const cap = v <= 24 ? CAP_M[v] : CAP_L[v], lvl = v <= 24 ? 'M' : 'L', q = QR.make('a'.repeat(cap)), q2 = QR.make('a'.repeat(cap + 1));
    if (!q || q.version !== v || q.level !== lvl) off.push([v, 'full', q && q.version, q && q.level]);
    if (v < 24 && (!q2 || q2.version !== v + 1 || q2.level !== 'M')) off.push([v, '+1', q2 && q2.version]);
    if (v >= 25 && v < 40 && (!q2 || q2.version !== v + 1)) off.push([v, '+1', q2 && q2.version]);
  }
  const after24 = QR.make('a'.repeat(912));
  check(!off.length && after24.level === 'L' && after24.version === 21 && QR.make('a'.repeat(2954)) === null && QR.make('A'.repeat(4297)) === null,
    'A every version 1 to 40 holds exactly the bytes of the standard\'s table (M to 24, then L: 912 bytes is version 21 L); longer than 40 L: null', JSON.stringify(off.slice(0, 5)));
  check(QR.make('') && QR.make('').version === 1 && QR.matrix('x').length === 21, 'A an empty text and QR.matrix');
}

// ---------------------------------------------------------------- B errors
console.log('-- B errors');
{
  let ok = 0, n = 0, wrongWhenTooMany = 0;
  for (let t = 0; t < 300; t++) {
    const k = 10 + ri(20), data = Array.from({length: 5 + ri(100)}, () => ri(256));
    // a codeword as make() writes it: data then the remainder (the test uses make's own maths through a version 1 grid below)
    const cw = data.concat(rsEncode(data, k)), bad = cw.slice(), errs = ri(Math.floor(k / 2) + 1), at = new Set();
    while (at.size < errs) at.add(ri(cw.length));
    for (const p of at) bad[p] ^= 1 + ri(255);
    const r = QR._rsCorrect(bad, k);
    n++; if (r && r.join() === cw.join()) ok++;
    const worse = cw.slice(), at2 = new Set(); while (at2.size < Math.floor(k / 2) + 2) at2.add(ri(cw.length));
    for (const p of at2) worse[p] ^= 1 + ri(255);
    const r2 = QR._rsCorrect(worse, k);
    if (r2 && r2.join() === cw.join()) wrongWhenTooMany += 0; else if (r2) wrongWhenTooMany++;
  }
  check(ok === n, `B ${ok} of ${n} blocks with up to ECC/2 damaged codewords corrected`);
  check(wrongWhenTooMany <= 3, `B more damage than ECC/2: a wrong block given back in ${wrongWhenTooMany} of 300 (a codeword nearer to another one; the read text is then the page's to refuse)`);
  // damaged modules in a picture: 1% of the modules flipped (at level M a code corrects about 15% of its codewords, 1.9% of its modules at worst)
  let good = 0;
  for (let t = 0; t < 20; t++) {
    const s = text(60 + ri(300), B62), q = QR.make(s), rows = q.rows.map(r => r.split(''));
    for (let k = 0; k < Math.floor(q.size * q.size * 0.01); k++) { const x = 9 + ri(q.size - 18), y = 9 + ri(q.size - 18); rows[y][x] = rows[y][x] === '1' ? '0' : '1'; }
    const img = paint(background(Math.ceil((q.size + 8) * 4) + 40, Math.ceil((q.size + 8) * 4) + 40), {size: q.size, rows: rows.map(r => r.join(''))}, 4, 20, 20);
    if (QR.read(img) === s) good++;
  }
  check(good >= 18, `B 1% of the modules flipped: ${good} of 20 read`);
}
function rsEncode(data, k) {                       // the ECC of data: through make() of a known layout would need the internals, so plain maths
  const EXP = [], LOG = []; for (let i = 0, x = 1; i < 255; i++) { EXP[i] = x; LOG[x] = i; x <<= 1; if (x & 256) x ^= 0x11D; }
  const mul = (a, b) => (a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0);
  let gen = [1];
  for (let i = 0; i < k; i++) { const ng = new Array(gen.length + 1).fill(0); for (let j = 0; j < gen.length; j++) { ng[j] ^= gen[j]; ng[j + 1] ^= mul(gen[j], EXP[i]); } gen = ng; }
  const r = data.concat(new Array(k).fill(0));
  for (let i = 0; i < data.length; i++) { const c = r[i]; if (c) for (let j = 1; j < gen.length; j++) r[i + j] ^= mul(gen[j], c); }
  return r.slice(data.length);
}

// ---------------------------------------------------------------- C read
console.log('-- C read');
{
  const rows = {};
  let total = 0, good = 0, slow = 0;
  const fails = [];
  for (let t = 0; t < 220; t++) {
    const len = 1 + Math.floor(rnd() ** 1.4 * 900), kind = t % 4;
    const s = kind === 0 ? text(len, ALNUM) : kind === 1 ? text(len, B62) : kind === 2 ? text(len, B62 + '-_') : text(len, B62) + (t % 8 === 3 ? ' é✓' : '');
    const q = QR.make(s);
    const px = [3, 3.5, 4, 6][t % 4], side = Math.ceil((q.size + 8) * px);
    let img = paint(background(side + 120, side + 90), q, px, 60, 30);
    const change = t % 6;                          // 0 as made, 1-3 turned, 4 scaled to 65%, 5 to 180% with noise
    if (change >= 1 && change <= 3) img = rotate(img, change);
    if (change === 4) img = resample(img, 0.65);
    if (change === 5) img = noise(resample(img, 1.8), 6);
    const t0 = Date.now(), r = QR.read(img), ms = Date.now() - t0;
    if (ms > 3000) slow++;
    const key = `${['as made', 'turned 90', 'turned 180', 'turned 270', '65%', '180%+noise'][change]}`;
    rows[key] = rows[key] || [0, 0]; rows[key][1]++; total++;
    if (r === s) { rows[key][0]++; good++; } else fails.push([len, q.version, px, key, r === null ? 'null' : 'WRONG']);
  }
  for (const [k, [a, b]] of Object.entries(rows)) console.log(`     ${k}: ${a}/${b}`);
  check(good >= total * 0.97 && !fails.some(f => f[4] === 'WRONG'), `C ${good} of ${total} random texts of 1 to 900 characters read back , never a wrong text (3 to 6 px a module as drawn: 2 px and more after the changes)`, JSON.stringify(fails.slice(0, 6)));
  check(slow === 0, 'C no read took over 3 seconds', slow);
  // where reading stops: a clean picture at 1.6 and 1.4 px a module (engine/test_qr_cv.py measures JPEG, WebP and scaling)
  for (const [px, want] of [[1.6, 9], [1.4, 6]]) {
    let ok = 0;
    for (let k = 0; k < 10; k++) { const s = text(50 + ri(850), B62), q = QR.make(s), S = Math.ceil((q.size + 8) * px) + 20; if (QR.read(paint(background(S, S), q, px, 10, 10)) === s) ok++; }
    check(ok >= want, `C ${px} px a module, as made: ${ok} of 10 read (${want} or more expected)`);
  }
  // light seams between modules (a canvas drawing one square a module at fractional places), small and big modules
  let seams = 0; const seamFails = [];
  for (const [n, px, f] of [[35, 9.09, 1], [35, 9.09, 2], [35, 12.12, 2.5], [300, 5.19, 1], [300, 5.19, 2], [850, 3.42, 1], [850, 3.42, 0.7], [18, 7.3, 3]]) {
    const s = text(n, n === 35 ? ALNUM : B62), q = QR.make(s), side = Math.ceil((q.size + 8) * px);
    let img = paintSeams(background(side + 60, side + 60), q, px, 30, 30);
    if (f !== 1) img = resample(img, f);
    if (QR.read(img) === s) seams++; else seamFails.push([n, px, f]);
  }
  check(seams === 8, `C light seams between modules (drawn at fractional places), 3.4 to 30 px a module: ${seams} of 8 read`, JSON.stringify(seamFails));
  const s = text(1300, B62), q = QR.make(s), img = paint(background((q.size + 8) * 3 + 40, (q.size + 8) * 3 + 40), q, 3, 20, 20);
  check(QR.read(img) === s, `C 1,300 bytes at level L, version ${q.version}, 3 px a module: read`);
}

// ---------------------------------------------------------------- D no code, junk
console.log('-- D no code');
{
  // the work is measured as CPU time (process.cpuUsage): on a busy PC the clock also counts the time other programs run
  let worst = 0, wall = 0, all = true;
  for (let k = 0; k < 6; k++) {
    const img = noise(background(1600, 900), 10);
    const c0 = process.cpuUsage(), t0 = Date.now(), r = QR.read(img), c = process.cpuUsage(c0);
    worst = Math.max(worst, (c.user + c.system) / 1000); wall = Math.max(wall, Date.now() - t0);
    all = all && r === null;
  }
  check(all && worst < 500 && wall < 3000, `D 6 screenshot-like pictures of 1600 x 900 without a code: null, slowest ${worst.toFixed(0)} ms of CPU time (${wall} ms by the clock)`, worst);
  const junk = [null, undefined, {}, {width: 10, height: 10, data: new Uint8ClampedArray(400)}, {width: 100, height: 100, data: new Uint8ClampedArray(10)},
    {width: -5, height: 3, data: []}, {width: 50, height: 50, data: new Uint8ClampedArray(50 * 50 * 4)}, {width: 50, height: 50, data: new Uint8ClampedArray(50 * 50 * 4).fill(255)}, 'text', 42];
  let threw = 0; const got = junk.map(j => { try { return QR.read(j); } catch { threw++; return 'threw'; } });
  check(!threw && got.every(x => x === null), 'D junk, all black, all white, too small: null, never an exception', JSON.stringify(got));
  // a picture with only finder-like squares (three of them, as on a code) and noise inside: null
  const q = QR.make(text(200, B62)), rowsNoise = q.rows.map((r, y) => r.split('').map((c, x) => ((x < 9 && y < 9) || (x >= q.size - 8 && y < 9) || (x < 9 && y >= q.size - 8) ? c : (ri(2) ? '1' : '0'))).join(''));
  const fake = paint(background((q.size + 8) * 4 + 40, (q.size + 8) * 4 + 40), {size: q.size, rows: rowsNoise}, 4, 20, 20);
  const t0 = Date.now(), r = QR.read(fake);
  check(r === null && Date.now() - t0 < 3000, `D finder squares with noise between them: null in ${Date.now() - t0} ms`, r);
}

console.log(`${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
