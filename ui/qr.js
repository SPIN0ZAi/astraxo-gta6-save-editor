// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
'use strict';
// 1.2.7 Trial, "Easy sharing": QR codes for the picture with a share code (ui/share-pic.js), made and read here, with no
// library and nothing downloaded. Written fresh after ISO/IEC 18004; the layout (tables, block split, zig-zag, format and
// version bits) follows the way Project Nayuki's public QR generator lays it out, as engine/qr.py does.
//
//   QR.make(text) -> {size, rows: ['0101…', …] ('1' dark), version, level: 'M'|'L', mode: 'alnum'|'byte'} or null (too long).
//     Versions 1 to 40. Alphanumeric mode when every character is one of 0-9 A-Z space $ % * + - . / : (SG2 codes), else
//     bytes (UTF-8). Level M, or L when M would need a version over 24 (a car code of 900 characters still fits).
//   QR.read(imageData) -> text | null. imageData: {width, height, data: RGBA bytes} (a canvas's getImageData). Finds the
//     three finder patterns (any of the 4 turns), the alignment patterns, fits the grid to all of them, reads the format and
//     version bits, corrects errors with Reed-Solomon and reads numeric, alphanumeric and byte segments (UTF-8). No
//     perspective: a picture as it was saved, scaled or turned. A picture with no code gives null; the work is bounded
//     (three ways of looking, MAX_TRIES grids each, none started after MAX_MS), it never hangs. What it reads and where
//     it stops is measured in engine/test_qr_cv.py and ui/test_qr.cjs.
//   QR.matrix(text) -> the rows only (as engine/qr.py's matrix()).
// Drawing it: 4 white modules around it, and 3 pixels a module or more in the saved picture (a car code of 900 characters,
// version 24: a box of 400 pixels in a 1600 x 900 picture), so a copy shrunk to 60% (Discord, a phone) still reads. Measured
// (engine/test_qr_cv.py --table): at 2 pixels a module or more after JPEG 70, WebP and turns every code read; at 1.6 to
// 1.8 some do not; below 1.4 none.
// Draw the modules at whole pixels (Math.round of each edge) or as one path: squares filled one by one at fractional places
// leave light seams between dark modules. read() copes with them (it looks again at half size and with one threshold),
// other readers (phones) may not.
// A pasted picture is only ever looked at, never sent anywhere; the text read is a stranger's: the page reads it as a pasted
// code (/api/share_scan), it is never run or shown as HTML.
(() => {
  // ---------------------------------------------------------------- tables (index: version; 0 unused)
  const LEVELS = {L: 0, M: 1, Q: 2, H: 3};
  const FORMAT_BITS = [1, 0, 3, 2];                       // L M Q H
  const ECC = [
    [-1, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
    [-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28],
    [-1, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30, 28, 30, 30, 30, 30, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
    [-1, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28, 30, 24, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30]];
  const BLOCKS = [
    [-1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25],
    [-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49],
    [-1, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20, 23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43, 45, 48, 51, 53, 56, 59, 62, 65, 68],
    [-1, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25, 25, 34, 30, 32, 35, 37, 40, 42, 45, 48, 51, 54, 57, 60, 63, 66, 70, 74, 77, 81]];
  const ALNUM = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:';
  const MAX_M = 24;                                      // above this version level L is used (the plan of 1.2.7)
  const MAX_TRIES = 24;                                  // grids tried in one way of looking at a picture
  const MAX_MS = 4000;                                   // no new way of looking is started after this long (a slow PC)
  const MAX_TEXT = 4000;                                 // characters QR.make takes

  // ---------------------------------------------------------------- GF(256), polynomial 0x11D
  const EXP = new Uint8Array(512), LOG = new Uint8Array(256);
  for (let i = 0, x = 1; i < 255; i++) { EXP[i] = x; LOG[x] = i; x <<= 1; if (x & 0x100) x ^= 0x11D; }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
  const mul = (a, b) => (a && b ? EXP[LOG[a] + LOG[b]] : 0);
  const div = (a, b) => (a ? EXP[(LOG[a] + 255 - LOG[b]) % 255] : 0);

  const divisors = new Map();
  function divisor(n) {                                  // the generator polynomial of n ECC codewords, highest term left out
    if (divisors.has(n)) return divisors.get(n);
    const r = new Array(n).fill(0); r[n - 1] = 1;
    let root = 1;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) { r[j] = mul(r[j], root); if (j + 1 < n) r[j] ^= r[j + 1]; }
      root = mul(root, 2);
    }
    divisors.set(n, r);
    return r;
  }
  function remainder(data, div_) {
    const r = new Array(div_.length).fill(0);
    for (const b of data) {
      const f = b ^ r.shift(); r.push(0);
      for (let i = 0; i < div_.length; i++) r[i] ^= mul(div_[i], f);
    }
    return r;
  }

  // Reed-Solomon decoding of one block (codewords, highest power first): the corrected block, or null.
  function rsCorrect(block, nEcc) {
    const n = block.length, S = new Array(nEcc);
    let bad = false;
    for (let j = 0; j < nEcc; j++) {                    // S_j = r(alpha^j)
      let s = 0; const a = EXP[j];
      for (let i = 0; i < n; i++) s = mul(s, a) ^ block[i];
      S[j] = s; if (s) bad = true;
    }
    if (!bad) return block;
    let C = [1], B = [1], L = 0, m = 1, b = 1;         // Berlekamp-Massey: C(x) = 1 + C1 x + … (lowest term first)
    for (let k = 0; k < nEcc; k++) {
      let d = S[k];
      for (let i = 1; i <= L; i++) d ^= mul(C[i] || 0, S[k - i]);
      if (d === 0) { m++; continue; }
      const coef = div(d, b), T = C.slice(), need = B.length + m;
      while (C.length < need) C.push(0);
      for (let i = 0; i < B.length; i++) C[i + m] ^= mul(coef, B[i]);
      if (2 * L <= k) { L = k + 1 - L; B = T; b = d; m = 1; } else m++;
    }
    while (C.length > 1 && C[C.length - 1] === 0) C.pop();
    if (C.length - 1 !== L || 2 * L > nEcc) return null;
    const evalAt = (p, x) => { let y = 0; for (let i = p.length - 1; i >= 0; i--) y = mul(y, x) ^ p[i]; return y; };
    const pos = [];                                      // error at power p when C(alpha^-p) = 0
    for (let p = 0; p < n; p++) if (evalAt(C, EXP[(255 - p) % 255]) === 0) pos.push(p);
    if (pos.length !== L) return null;
    const O = new Array(nEcc).fill(0);                   // Omega = S(x) C(x) mod x^nEcc
    for (let i = 0; i < nEcc; i++) for (let j = 0; j <= i && j < C.length; j++) O[i] ^= mul(C[j], S[i - j]);
    const dC = [];                                       // C'(x)
    for (let i = 1; i < C.length; i++) dC.push(i & 1 ? C[i] : 0);
    const out = block.slice();
    for (const p of pos) {
      const X = EXP[p], Xi = EXP[(255 - p) % 255], den = evalAt(dC, Xi);
      if (!den) return null;
      out[n - 1 - p] ^= mul(X, div(evalAt(O, Xi), den));
    }
    for (let j = 0; j < nEcc; j++) {                    // the result must be a codeword
      let s = 0; const a = EXP[j];
      for (let i = 0; i < n; i++) s = mul(s, a) ^ out[i];
      if (s) return null;
    }
    return out;
  }

  // ---------------------------------------------------------------- the layout of a version
  const rawModules = v => {
    let n = (16 * v + 128) * v + 64;
    if (v >= 2) { const a = Math.floor(v / 7) + 2; n -= (25 * a - 10) * a - 55; if (v >= 7) n -= 36; }
    return n;
  };
  const dataCodewords = (v, l) => Math.floor(rawModules(v) / 8) - ECC[l][v] * BLOCKS[l][v];
  function alignPositions(v) {
    if (v === 1) return [];
    const size = v * 4 + 17, num = Math.floor(v / 7) + 2;
    const step = v === 32 ? 26 : Math.ceil((v * 4 + 4) / (num * 2 - 2)) * 2;
    const out = [6];
    for (let pos = size - 7; out.length < num; pos -= step) out.splice(1, 0, pos);
    return out;
  }
  const bch = (data, poly, deg) => { let r = data; for (let i = 0; i < deg; i++) r = (r << 1) ^ ((r >>> (deg - 1)) * poly); return r & ((1 << deg) - 1); };
  const formatWord = (lvl, mask) => { const d = FORMAT_BITS[lvl] << 3 | mask; return ((d << 10) | bch(d, 0x537, 10)) ^ 0x5412; };
  const versionWord = v => (v << 12) | bch(v, 0x1F25, 12);

  const layouts = new Map();
  function layout(v) {                                    // {size, fn: Uint8Array (1 = a function module), order: [[x, y]] of the data bits}
    if (layouts.has(v)) return layouts.get(v);
    const size = v * 4 + 17, fn = new Uint8Array(size * size);
    const set = (x, y) => { if (x >= 0 && y >= 0 && x < size && y < size) fn[y * size + x] = 1; };
    for (let i = 0; i < size; i++) { set(6, i); set(i, 6); }
    for (const [cx, cy] of [[3, 3], [size - 4, 3], [3, size - 4]]) for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) set(cx + dx, cy + dy);
    const al = alignPositions(v), na = al.length;
    for (let i = 0; i < na; i++) for (let j = 0; j < na; j++) {
      if ((i === 0 && j === 0) || (i === 0 && j === na - 1) || (i === na - 1 && j === 0)) continue;
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) set(al[i] + dx, al[j] + dy);
    }
    for (let i = 0; i < 9; i++) { set(8, i); set(i, 8); }
    for (let i = 0; i < 8; i++) { set(size - 1 - i, 8); set(8, size - 1 - i); }
    if (v >= 7) for (let i = 0; i < 18; i++) { const a = size - 11 + i % 3, b = Math.floor(i / 3); set(a, b); set(b, a); }
    const order = [];
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < size; vert++) for (let j = 0; j < 2; j++) {
        const x = right - j, y = ((right + 1) & 2) === 0 ? size - 1 - vert : vert;
        if (!fn[y * size + x]) order.push(y * size + x);
      }
    }
    const out = {size, fn, order, align: al};
    layouts.set(v, out);
    return out;
  }
  const MASKS = [
    (x, y) => (x + y) % 2 === 0, (x, y) => y % 2 === 0, x => x % 3 === 0, (x, y) => (x + y) % 3 === 0,
    (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0, (x, y) => x * y % 2 + x * y % 3 === 0,
    (x, y) => (x * y % 2 + x * y % 3) % 2 === 0, (x, y) => ((x + y) % 2 + x * y % 3) % 2 === 0];

  // ---------------------------------------------------------------- making
  const utf8 = s => (typeof TextEncoder !== 'undefined' ? Array.from(new TextEncoder().encode(s)) : Array.from(unescape(encodeURIComponent(s)), c => c.charCodeAt(0)));
  const countBits = (mode, v) => (mode === 'alnum' ? (v < 10 ? 9 : v < 27 ? 11 : 13) : (v < 10 ? 8 : 16));

  function bitsOf(text, mode, v) {
    const bits = [];
    const put = (val, n) => { for (let i = n - 1; i >= 0; i--) bits.push((val >>> i) & 1); };
    if (mode === 'alnum') {
      put(2, 4); put(text.length, countBits(mode, v));
      for (let i = 0; i + 1 < text.length; i += 2) put(ALNUM.indexOf(text[i]) * 45 + ALNUM.indexOf(text[i + 1]), 11);
      if (text.length % 2) put(ALNUM.indexOf(text[text.length - 1]), 6);
    } else {
      const b = utf8(text);
      put(4, 4); put(b.length, countBits(mode, v));
      for (const x of b) put(x, 8);
    }
    return bits;
  }

  function place(v, lvl, data) {                         // data codewords -> modules (before masking), with ECC and interleaving
    const nb = BLOCKS[lvl][v], ne = ECC[lvl][v], raw = Math.floor(rawModules(v) / 8);
    const short = nb - raw % nb, shortLen = Math.floor(raw / nb), blocks = [];
    for (let i = 0, k = 0; i < nb; i++) {
      const d = data.slice(k, k + shortLen - ne + (i < short ? 0 : 1)); k += d.length;
      const e = remainder(d, divisor(ne));
      if (i < short) d.push(0);
      blocks.push(d.concat(e));
    }
    const out = [];
    for (let i = 0; i < blocks[0].length; i++) for (let j = 0; j < nb; j++) if (i !== shortLen - ne || j >= short) out.push(blocks[j][i]);
    return out;
  }

  function penalty(m, size) {                       // the four penalty rules of ISO/IEC 18004 (finder-like runs as 1011101 with 4 light beside)
    let p = 0;
    for (let pass = 0; pass < 2; pass++) {
      for (let a = 0; a < size; a++) {
        let run = 0, last = -1, win = 0;
        for (let b = 0; b < size; b++) {
          const c = pass ? m[b * size + a] : m[a * size + b];
          if (c === last) run++; else { if (run >= 5) p += run - 2; run = 1; last = c; }
          win = ((win << 1) | c) & 0x7FF;
          if (b >= 10 && (win === 0x5D0 || win === 0x05D)) p += 40;
        }
        if (run >= 5) p += run - 2;
      }
    }
    for (let y = 0; y + 1 < size; y++) for (let x = 0; x + 1 < size; x++) {
      const i = y * size + x, c = m[i];
      if (c === m[i + 1] && c === m[i + size] && c === m[i + size + 1]) p += 3;
    }
    let dark = 0; for (let i = 0; i < m.length; i++) dark += m[i];
    const total = size * size;
    p += (Math.ceil(Math.abs(dark * 20 - total * 10) / total) - 1) * 10;
    return p;
  }

  function draw(v, lvl, codewords, mask) {
    const {size, fn, order, align} = layout(v), m = new Uint8Array(size * size);
    const set = (x, y, d) => { m[y * size + x] = d ? 1 : 0; };
    for (let i = 0; i < size; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
    for (const [cx, cy] of [[3, 3], [size - 4, 3], [3, size - 4]]) for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
      const x = cx + dx, y = cy + dy, d = Math.max(Math.abs(dx), Math.abs(dy));
      if (x >= 0 && y >= 0 && x < size && y < size) set(x, y, d !== 2 && d !== 4);
    }
    const na = align.length;
    for (let i = 0; i < na; i++) for (let j = 0; j < na; j++) {
      if ((i === 0 && j === 0) || (i === 0 && j === na - 1) || (i === na - 1 && j === 0)) continue;
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) set(align[i] + dx, align[j] + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
    }
    const f = formatWord(lvl, mask), bit = (w, i) => (w >>> i) & 1;
    for (let i = 0; i <= 5; i++) set(8, i, bit(f, i));
    set(8, 7, bit(f, 6)); set(8, 8, bit(f, 7)); set(7, 8, bit(f, 8));
    for (let i = 9; i < 15; i++) set(14 - i, 8, bit(f, i));
    for (let i = 0; i < 8; i++) set(size - 1 - i, 8, bit(f, i));
    for (let i = 8; i < 15; i++) set(8, size - 15 + i, bit(f, i));
    set(8, size - 8, 1);
    if (v >= 7) {
      const w = versionWord(v);
      for (let i = 0; i < 18; i++) { const a = size - 11 + i % 3, b = Math.floor(i / 3); set(a, b, bit(w, i)); set(b, a, bit(w, i)); }
    }
    const mk = MASKS[mask];
    for (let i = 0; i < order.length; i++) {
      const p = order[i], x = p % size, y = (p - x) / size;
      const d = i < codewords.length * 8 ? (codewords[i >>> 3] >>> (7 - (i & 7))) & 1 : 0;
      m[p] = d ^ (mk(x, y) ? 1 : 0);
    }
    void fn;
    return m;
  }

  function make(text) {
    text = String(text ?? '');
    if (text.length > MAX_TEXT) return null;
    let mode = 'byte';
    if (text.length && [...text].every(c => ALNUM.includes(c))) mode = 'alnum';
    const nData = mode === 'alnum' ? 11 * Math.floor(text.length / 2) + 6 * (text.length % 2) : 8 * utf8(text).length;
    let pick = null;
    for (const lvl of [LEVELS.M, LEVELS.L]) {
      for (let v = 1; v <= 40; v++) {
        if (lvl === LEVELS.M && v > MAX_M) break;
        if (4 + countBits(mode, v) + nData <= dataCodewords(v, lvl) * 8) { pick = {v, lvl, bits: bitsOf(text, mode, v)}; break; }
      }
      if (pick) break;
    }
    if (!pick) return null;
    const {v, lvl, bits} = pick, cap = dataCodewords(v, lvl) * 8;
    for (let i = 0; i < 4 && bits.length < cap; i++) bits.push(0);
    while (bits.length % 8) bits.push(0);
    const data = [];
    for (let i = 0; i < bits.length; i += 8) { let b = 0; for (let j = 0; j < 8; j++) b = b << 1 | bits[i + j]; data.push(b); }
    for (let pad = 0xEC; data.length < cap / 8; pad ^= 0xEC ^ 0x11) data.push(pad);
    const cw = place(v, lvl, data);
    let best = null, bestP = Infinity;
    for (let mask = 0; mask < 8; mask++) {
      const m = draw(v, lvl, cw, mask), p = penalty(m, v * 4 + 17);
      if (p < bestP) { best = m; bestP = p; }
    }
    const size = v * 4 + 17, rows = [];
    for (let y = 0; y < size; y++) { let r = ''; for (let x = 0; x < size; x++) r += best[y * size + x]; rows.push(r); }
    return {size, rows, version: v, level: lvl === LEVELS.M ? 'M' : 'L', mode};
  }

  // ---------------------------------------------------------------- reading the bits of a grid
  const FORMATS = []; for (let l = 0; l < 4; l++) for (let k = 0; k < 8; k++) FORMATS.push([formatWord(l, k), l, k]);
  const pop = x => { let c = 0; while (x) { x &= x - 1; c++; } return c; };
  const nearest = (w, list) => { let best = null, bd = 4; for (const e of list) { const d = pop(w ^ e[0]); if (d < bd) { bd = d; best = e; } } return best; };

  function readFormat(get, size) {
    let a = 0, b = 0;
    const g = (x, y, i, which) => { if (get(x, y)) { if (which) b |= 1 << i; else a |= 1 << i; } };
    for (let i = 0; i <= 5; i++) g(8, i, i, 0);
    g(8, 7, 6, 0); g(8, 8, 7, 0); g(7, 8, 8, 0);
    for (let i = 9; i < 15; i++) g(14 - i, 8, i, 0);
    for (let i = 0; i < 8; i++) g(size - 1 - i, 8, i, 1);
    for (let i = 8; i < 15; i++) g(8, size - 15 + i, i, 1);
    return nearest(a, FORMATS) || nearest(b, FORMATS);
  }
  const VERSIONS = []; for (let v = 7; v <= 40; v++) VERSIONS.push([versionWord(v), v]);
  function readVersion(get, size) {               // the version its bits name (either copy), or 0
    let a = 0, b = 0;
    for (let i = 0; i < 18; i++) { const p = size - 11 + i % 3, q = Math.floor(i / 3); if (get(p, q)) a |= 1 << i; if (get(q, p)) b |= 1 << i; }
    const e = nearest(a, VERSIONS) || nearest(b, VERSIONS);
    return e ? e[1] : 0;
  }

  function decodeBits(bytes, v) {                  // the data codewords -> text, or null
    let pos = 0;
    const left = () => bytes.length * 8 - pos;
    const take = n => { let x = 0; for (let i = 0; i < n; i++) { x = x << 1 | ((bytes[pos >>> 3] >>> (7 - (pos & 7))) & 1); pos++; } return x; };
    const parts = []; let raw = [];
    const flush = () => { if (raw.length) { parts.push(utf8Decode(raw)); raw = []; } };
    while (left() >= 4) {
      const mode = take(4);
      if (mode === 0) break;
      if (mode === 4) {
        const n = take(v < 10 ? 8 : 16); if (left() < n * 8) return null;
        for (let i = 0; i < n; i++) raw.push(take(8));
      } else if (mode === 2) {
        flush();
        let n = take(v < 10 ? 9 : v < 27 ? 11 : 13), s = '';
        if (left() < Math.floor(n / 2) * 11 + (n % 2) * 6) return null;
        for (; n >= 2; n -= 2) { const x = take(11); if (x >= 2025) return null; s += ALNUM[Math.floor(x / 45)] + ALNUM[x % 45]; }
        if (n) { const x = take(6); if (x >= 45) return null; s += ALNUM[x]; }
        parts.push(s);
      } else if (mode === 1) {
        flush();
        let n = take(v < 10 ? 10 : v < 27 ? 12 : 14), s = '';
        for (; n >= 3; n -= 3) { const x = take(10); if (x > 999) return null; s += String(x).padStart(3, '0'); }
        if (n === 2) { const x = take(7); if (x > 99) return null; s += String(x).padStart(2, '0'); } else if (n === 1) { const x = take(4); if (x > 9) return null; s += x; }
        parts.push(s);
      } else if (mode === 7) {                       // ECI: its number is passed over (UTF-8 is read either way)
        const f = take(8); if ((f & 0x80) && (f & 0x40)) take(16); else if (f & 0x80) take(8);
      } else if (mode === 3) { take(16); } else if (mode === 5) { /* FNC1 */ } else if (mode === 9) { take(8); } else return null;
    }
    flush();
    return parts.join('');
  }
  function utf8Decode(b) {
    try { return new TextDecoder('utf-8', {fatal: false}).decode(new Uint8Array(b)); } catch { return String.fromCharCode(...b); }
  }

  function decodeGrid(get, v) {                   // get(x, y): dark? -> text or null
    const {size, order} = layout(v);
    const f = readFormat(get, size);
    if (!f) return null;
    const [, lvl, mask] = f, mk = MASKS[mask];
    const raw = Math.floor(rawModules(v) / 8), cw = new Array(raw).fill(0);
    for (let i = 0; i < raw * 8; i++) {
      const p = order[i], x = p % size, y = (p - x) / size;
      if (get(x, y) ^ (mk(x, y) ? 1 : 0)) cw[i >>> 3] |= 1 << (7 - (i & 7));
    }
    const nb = BLOCKS[lvl][v], ne = ECC[lvl][v], short = nb - raw % nb, shortLen = Math.floor(raw / nb);
    const blocks = []; for (let j = 0; j < nb; j++) blocks.push(new Array(shortLen + 1).fill(0));
    let k = 0;                                       // the order make() sends them in (a short block has no codeword at shortLen - ne)
    for (let i = 0; i <= shortLen; i++) for (let j = 0; j < nb; j++) if (i !== shortLen - ne || j >= short) blocks[j][i] = cw[k++];
    const data = [];
    for (let j = 0; j < nb; j++) {
      const b = blocks[j];
      if (j < short) b.splice(shortLen - ne, 1);
      const fixed = rsCorrect(b, ne);
      if (!fixed) return null;
      for (let i = 0; i < b.length - ne; i++) data.push(fixed[i]);
    }
    return decodeBits(data, v);
  }

  // ---------------------------------------------------------------- finding a code in a picture
  function gray(img) {
    const {width: w, height: h, data} = img, g = new Uint8Array(w * h);
    for (let i = 0, j = 0; i < g.length; i++, j += 4) {
      const a = data[j + 3];
      const l = (data[j] * 77 + data[j + 1] * 150 + data[j + 2] * 29) >> 8;
      g[i] = a === 255 ? l : (l * a + 255 * (255 - a)) / 255 | 0;      // see-through counts as white
    }
    return g;
  }
  function threshold(g, w, h) {                     // a local threshold per 8x8 block (as ZXing's hybrid binarizer)
    const B = 8, bw = Math.ceil(w / B), bh = Math.ceil(h / B), avg = new Float32Array(bw * bh);
    for (let by = 0; by < bh; by++) {
      const y0 = by * B, y1 = Math.min(h, y0 + B);
      for (let bx = 0; bx < bw; bx++) {
        const x0 = bx * B, x1 = Math.min(w, x0 + B);
        let sum = 0, mn = 255, mx = 0;
        for (let y = y0; y < y1; y++) {
          for (let i = y * w + x0, e = y * w + x1; i < e; i++) { const p = g[i]; sum += p; if (p < mn) mn = p; if (p > mx) mx = p; }
        }
        let a = sum / ((y1 - y0) * (x1 - x0));
        if (mx - mn <= 24) {
          a = mn / 2;
          if (by > 0 && bx > 0) {
            const nb = (avg[(by - 1) * bw + bx] + 2 * avg[by * bw + bx - 1] + avg[(by - 1) * bw + bx - 1]) / 4;
            if (mn < nb) a = nb;
          }
        }
        avg[by * bw + bx] = a;
      }
    }
    const t = new Float32Array(bw * bh);
    for (let by = 0; by < bh; by++) for (let bx = 0; bx < bw; bx++) {
      let s = 0, n = 0;
      for (let yy = Math.max(0, by - 2); yy <= Math.min(bh - 1, by + 2); yy++) for (let xx = Math.max(0, bx - 2); xx <= Math.min(bw - 1, bx + 2); xx++) { s += avg[yy * bw + xx]; n++; }
      t[by * bw + bx] = s / n;
    }
    const bits = new Uint8Array(w * h);
    for (let y = 0; y < h; y++) {
      const row = (y >> 3) * bw;
      for (let x = 0, i = y * w; x < w; x++, i++) bits[i] = g[i] <= t[row + (x >> 3)] ? 1 : 0;
    }
    return {bits, t, bw};
  }

  function ratioOK(s) {
    const total = s[0] + s[1] + s[2] + s[3] + s[4];
    if (total < 7 || s.some(c => c === 0)) return false;
    const m = total / 7, v = m * 0.7;
    return Math.abs(m - s[0]) < v && Math.abs(m - s[1]) < v && Math.abs(3 * m - s[2]) < 3 * v && Math.abs(m - s[3]) < v && Math.abs(m - s[4]) < v;
  }

  function finders(bits, w, h) {
    const found = [];
    const dark = (x, y) => bits[y * w + x] === 1;
    const cross = (cx, cy, dx, dy, maxC, total0) => {    // the run through (cx, cy) along (dx, dy): its centre, or NaN
      const s = [0, 0, 0, 0, 0];
      let x = cx, y = cy;
      const ok = (x_, y_) => x_ >= 0 && y_ >= 0 && x_ < w && y_ < h;
      while (ok(x, y) && dark(x, y)) { s[2]++; x -= dx; y -= dy; }
      if (!ok(x, y)) return NaN;
      while (ok(x, y) && !dark(x, y) && s[1] <= maxC) { s[1]++; x -= dx; y -= dy; }
      if (!ok(x, y) || s[1] > maxC) return NaN;
      while (ok(x, y) && dark(x, y) && s[0] <= maxC) { s[0]++; x -= dx; y -= dy; }
      if (s[0] > maxC) return NaN;
      x = cx + dx; y = cy + dy;
      while (ok(x, y) && dark(x, y)) { s[2]++; x += dx; y += dy; }
      if (!ok(x, y)) return NaN;
      while (ok(x, y) && !dark(x, y) && s[3] <= maxC) { s[3]++; x += dx; y += dy; }
      if (!ok(x, y) || s[3] > maxC) return NaN;
      while (ok(x, y) && dark(x, y) && s[4] <= maxC) { s[4]++; x += dx; y += dy; }
      if (s[4] > maxC) return NaN;
      const total = s[0] + s[1] + s[2] + s[3] + s[4];
      if (5 * Math.abs(total - total0) >= 2 * total0 || !ratioOK(s)) return NaN;
      const end = dx ? x : y;
      return {c: end - s[4] - s[3] - s[2] / 2, total};
    };
    const add = (x, y, ms) => {
      for (const f of found) {
        if (Math.abs(f.y - y) <= ms && Math.abs(f.x - x) <= ms && Math.abs(f.ms - ms) <= Math.max(1, f.ms * 0.5)) {
          const n = f.n + 1;
          f.x = (f.x * f.n + x) / n; f.y = (f.y * f.n + y) / n; f.ms = (f.ms * f.n + ms) / n; f.n = n;
          return;
        }
      }
      if (found.length < 200) found.push({x, y, ms, n: 1});
    };
    for (let y = 0; y < h; y++) {
      const s = [0, 0, 0, 0, 0]; let cur = 0;
      const check = xEnd => {
        if (!ratioOK(s)) return false;
        const total = s[0] + s[1] + s[2] + s[3] + s[4];
        let cx = xEnd - s[4] - s[3] - s[2] / 2;
        const v = cross(Math.floor(cx), y, 0, 1, s[2], total);
        if (!v || Number.isNaN(v.c)) return false;
        const hz = cross(Math.floor(cx), Math.floor(v.c), 1, 0, s[2], total);
        if (!hz || Number.isNaN(hz.c)) return false;
        cx = hz.c;
        add(cx, v.c, (v.total + hz.total) / 14);           // places in picture units: pixel i covers [i, i + 1)
        return true;
      };
      for (let x = 0; x < w; x++) {
        if (bits[y * w + x]) { if (cur & 1) cur++; s[cur]++; }
        else if (!(cur & 1)) {
          if (cur === 4) {
            if (check(x)) { s.fill(0); cur = 0; continue; }
            s[0] = s[2]; s[1] = s[3]; s[2] = s[4]; s[3] = 1; s[4] = 0; cur = 3;
          } else s[++cur]++;
        } else s[cur]++;
      }
      if (cur === 4) check(w);
    }
    return found;
  }

  // a 2D affine map from grid (module) coordinates to the picture, fitted to points by least squares
  function fitAffine(pairs) {
    const solve = (k) => {                           // [a, b, c]: k-th picture coordinate = a*u + b*v + c
      const M = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], r = [0, 0, 0];
      for (const [u, v, X, Y] of pairs) {
        const row = [u, v, 1], t = k ? Y : X;
        for (let i = 0; i < 3; i++) { r[i] += row[i] * t; for (let j = 0; j < 3; j++) M[i][j] += row[i] * row[j]; }
      }
      const det = (A) => A[0][0] * (A[1][1] * A[2][2] - A[1][2] * A[2][1]) - A[0][1] * (A[1][0] * A[2][2] - A[1][2] * A[2][0]) + A[0][2] * (A[1][0] * A[2][1] - A[1][1] * A[2][0]);
      const D = det(M);
      if (Math.abs(D) < 1e-9) return null;
      return [0, 1, 2].map(i => det(M.map((row, ri) => row.map((x, ci) => (ci === i ? r[ri] : x)))) / D);
    };
    const a = solve(0), b = solve(1);
    return a && b ? (u, v) => [a[0] * u + a[1] * v + a[2], b[0] * u + b[1] * v + b[2]] : null;
  }

  function tryGrid(ctx, tl, tr, bl, dim) {
    const v = (dim - 17) / 4;
    if (!Number.isInteger(v) || v < 1 || v > 40) return null;
    const {g, w, h, t, bw} = ctx;
    const pairs = [[3.5, 3.5, tl.x, tl.y], [dim - 3.5, 3.5, tr.x, tr.y], [3.5, dim - 3.5, bl.x, bl.y]];
    let map = fitAffine(pairs);
    if (!map) return null;
    const ms = Math.hypot(...[0, 1].map(i => map(1, 0)[i] - map(0, 0)[i]));
    // the alignment patterns: each is looked for near where the grid puts it; those found make the fit better
    const al = layout(v).align, na = al.length;
    const lum = (x, y) => {                          // bilinear luminance
      if (x < 0 || y < 0 || x > w - 1 || y > h - 1) return 255;
      const x0 = Math.floor(x), y0 = Math.floor(y), x1 = Math.min(w - 1, x0 + 1), y1 = Math.min(h - 1, y0 + 1), fx = x - x0, fy = y - y0;
      return (g[y0 * w + x0] * (1 - fx) + g[y0 * w + x1] * fx) * (1 - fy) + (g[y1 * w + x0] * (1 - fx) + g[y1 * w + x1] * fx) * fy;
    };
    const thr = (x, y) => t[(Math.min(h - 1, Math.max(0, y | 0)) >> 3) * bw + (Math.min(w - 1, Math.max(0, x | 0)) >> 3)];
    const darkAt = (x, y) => lum(x - 0.5, y - 0.5) <= thr(x, y);   // lum: pixel i's value stands at i + 0.5
    if (na) {
      const fit = (u0, v0) => {                       // the best place for the pattern centred at module (u0, v0)
        const [px, py] = map(u0, v0), ux = map(u0 + 1, v0), uy = map(u0, v0 + 1);
        const ex = [ux[0] - px, ux[1] - py], ey = [uy[0] - px, uy[1] - py];
        let best = -1, sx = 0, sy = 0, n = 0;
        const R = Math.max(2, Math.ceil(ms * 1.5)), step = ms > 4 ? 1 : 0.5;
        for (let dy = -R; dy <= R; dy += step) for (let dx = -R; dx <= R; dx += step) {
          const cx = px + dx, cy = py + dy;
          let sc = darkAt(cx, cy) ? 1 : 0;
          for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) {
            const r = Math.max(Math.abs(a), Math.abs(b));
            if (!r) continue;
            const want = r === 2;
            if (darkAt(cx + a * ex[0] + b * ey[0], cy + a * ex[1] + b * ey[1]) === want) sc++;
          }
          if (sc > best) { best = sc; sx = cx; sy = cy; n = 1; } else if (sc === best) { sx += cx; sy += cy; n++; }
        }
        return best >= 22 ? [sx / n, sy / n] : null;
      };
      const more = [];
      for (let i = 0; i < na; i++) for (let j = 0; j < na; j++) {
        if ((i === 0 && j === 0) || (i === 0 && j === na - 1) || (i === na - 1 && j === 0)) continue;
        more.push([al[i], al[j]]);
      }
      // nearest to the finders first, so each fit helps the next
      more.sort((p, q) => Math.min(p[0], p[1]) - Math.min(q[0], q[1]));
      for (const [u, vv] of more) {
        const p = fit(u + 0.5, vv + 0.5);
        if (p) { pairs.push([u + 0.5, vv + 0.5, p[0], p[1]]); const m2 = fitAffine(pairs); if (m2) map = m2; }
      }
    }
    const cache = new Map();
    const get = (x, y) => {
      const k = y * dim + x;
      let r = cache.get(k);
      if (r === undefined) { const [px, py] = map(x + 0.5, y + 0.5); r = darkAt(px, py) ? 1 : 0; cache.set(k, r); }
      return r;
    };
    if (v >= 7) {
      const named = readVersion(get, dim);
      if (named && named !== v) return {retry: named * 4 + 17};
    }
    return {text: decodeGrid(get, v)};
  }

  function half(g, w, h) {                         // the picture at half its size (2 x 2 pixels averaged)
    const w2 = w >> 1, h2 = h >> 1, out = new Uint8Array(w2 * h2);
    for (let y = 0; y < h2; y++) for (let x = 0; x < w2; x++) {
      const i = 2 * y * w + 2 * x;
      out[y * w2 + x] = (g[i] + g[i + 1] + g[i + w] + g[i + w + 1] + 2) >> 2;
    }
    return out;
  }
  function otsu(g, w, h) {                         // one threshold for the whole picture (Otsu): for big modules with light seams
    const hist = new Float64Array(256);
    for (let i = 0; i < g.length; i++) hist[g[i]]++;
    let sum = 0; for (let i = 0; i < 256; i++) sum += i * hist[i];
    let sb = 0, wb = 0, best = 0, thr = 127;
    for (let i = 0; i < 256; i++) {
      wb += hist[i]; if (!wb) continue;
      const wf = g.length - wb; if (!wf) break;
      sb += i * hist[i];
      const mb = sb / wb, mf = (sum - sb) / wf, between = wb * wf * (mb - mf) * (mb - mf);
      if (between > best) { best = between; thr = i; }
    }
    const bw = Math.ceil(w / 8), t = new Float32Array(bw * Math.ceil(h / 8)).fill(thr), bits = new Uint8Array(w * h);
    for (let i = 0; i < g.length; i++) bits[i] = g[i] <= thr ? 1 : 0;
    return {bits, t, bw};
  }

  // the ways a picture is looked at, in order, until one gives a text: as it is (a local threshold), at half size (big
  // modules, and the light seams a canvas leaves between modules drawn at fractional places), with one threshold
  function read(img) {
    try {
      if (!img || !img.data || !(img.width > 20) || !(img.height > 20)) return null;
      const w = img.width | 0, h = img.height | 0;
      if (img.data.length < w * h * 4 || w * h > 40e6) return null;
      const g = gray(img), start = Date.now();
      const ways = [() => [g, w, h, threshold(g, w, h)], () => { const g2 = half(g, w, h); return [g2, w >> 1, h >> 1, threshold(g2, w >> 1, h >> 1)]; },
        () => [g, w, h, otsu(g, w, h)]];
      for (const way of ways) {
        if (Date.now() - start > MAX_MS) break;
        const [gg, ww, hh, bin] = way();
        if (ww < 21 || hh < 21) continue;
        const r = readWith(gg, ww, hh, bin);
        if (r !== null) return r;
      }
      return null;
    } catch {
      return null;
    }
  }

  function readWith(g, w, h, {bits, t, bw}) {
    {
      const ctx = {g, w, h, t, bw};
      let fs = finders(bits, w, h);
      fs.sort((a, b) => b.n - a.n);
      fs = fs.filter(f => f.n >= 2).slice(0, 12);
      const triples = [];
      for (let i = 0; i < fs.length; i++) for (let j = i + 1; j < fs.length; j++) for (let k = j + 1; k < fs.length; k++) {
        const p = [fs[i], fs[j], fs[k]], mss = p.map(f => f.ms);
        if (Math.max(...mss) > 1.5 * Math.min(...mss)) continue;
        const d = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
        const sides = [[d(p[1], p[2]), 0], [d(p[0], p[2]), 1], [d(p[0], p[1]), 2]].sort((a, b) => b[0] - a[0]);
        const [hyp, leg1, leg2] = sides, corner = p[hyp[1]];
        if (Math.abs(leg1[0] - leg2[0]) > 0.15 * leg1[0]) continue;
        if (Math.abs(hyp[0] ** 2 - leg1[0] ** 2 - leg2[0] ** 2) > 0.15 * hyp[0] ** 2) continue;
        const ms = (mss[0] + mss[1] + mss[2]) / 3;
        if (leg1[0] < 10 * ms) continue;
        let a = p[(hyp[1] + 1) % 3], c = p[(hyp[1] + 2) % 3];
        if ((c.x - corner.x) * (a.y - corner.y) - (c.y - corner.y) * (a.x - corner.x) < 0) [a, c] = [c, a];
        const score = Math.abs(leg1[0] - leg2[0]) / leg1[0] + Math.abs(Math.max(...mss) - Math.min(...mss)) / ms - 0.02 * (p[0].n + p[1].n + p[2].n);
        triples.push({tl: corner, tr: c, bl: a, ms, score});
      }
      triples.sort((x, y) => x.score - y.score);
      let tries = 0;
      for (const tp of triples) {
        const {tl, tr, bl} = tp;
        // the module size along each side, from the finders' own widths
        const est = (Math.hypot(tr.x - tl.x, tr.y - tl.y) + Math.hypot(bl.x - tl.x, bl.y - tl.y)) / 2 / tp.ms + 7;
        const dims = [];
        const base = Math.round((est - 17) / 4);
        for (const dv of [0, -1, 1, -2, 2]) { const v = base + dv; if (v >= 1 && v <= 40) dims.push(v * 4 + 17); }
        const tried = new Set();
        for (let q = 0; q < dims.length && tries < MAX_TRIES; q++) {
          const dim = dims[q];
          if (tried.has(dim)) continue;
          tried.add(dim); tries++;
          const r = tryGrid(ctx, tl, tr, bl, dim);
          if (r && r.retry && !tried.has(r.retry)) { dims.splice(q + 1, 0, r.retry); continue; }
          if (r && typeof r.text === 'string') return r.text;
        }
        if (tries >= MAX_TRIES) break;
      }
      return null;
    }
  }

  const QR = {make, read, matrix: text => make(text)?.rows || null, _rsCorrect: rsCorrect, _decodeGrid: decodeGrid};
  if (typeof window !== 'undefined') window.QR = QR;
  if (typeof module !== 'undefined' && module.exports) module.exports = QR;
})();
