'use strict';
// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
//
// 2026-12-16 Easy sharing (Trial): "Make a picture" of the window of ui/share-post.js. A 1600 x 900 picture with the name,
// what it is, up to 6 pieces (or the car's facts), a QR code that holds the code as plain text (window.QR of ui/qr.js; this
// editor reads it back from a picture that is pasted or dropped on Share codes), the code in small type when it is 200
// characters or shorter, and one small line with our name and our Discord. The background is the user's own game screenshot
// (chosen, dropped or pasted with Ctrl+V; dragged to move it, the wheel or the slider zooms it) or, without one, a calm
// sunset of our own in the page's colours. No picture of the game, of Save Garage or of anyone else is used here.
// Nothing leaves this PC: the screenshot is never sent to the engine, the picture is saved or copied by the browser.
//
// window.SharePic: html(h, P, k) the window (P: SharePost's open window, P.pic its picture state; k: SharePost's words,
// whatOf and head), action/input/change for its controls, take(h, P, file) a screenshot, draw(ctx, model) the picture onto a
// 1600 x 900 canvas (model: {kind, name, what, who, code, list, more, side, img, x, y, zoom, foot, onCard}), model(P, word),
// image(file) a picture file as something a canvas can draw, pixels(file, max) its ImageData, find(file) the code of a QR
// code in a picture file (or null).
(() => {
  const W = 1600, H = 900, MAX_SHOT = 40 * 1024 * 1024, PAD = 88, ART = .64, SUN = 190;   // ART: where our sun stands; SUN: its size
  const FONT_D = '"Archivo Web", Bahnschrift, "Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI", "Yu Gothic UI", "Malgun Gothic", sans-serif';
  const FONT_T = '"Onest Web", "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", "Yu Gothic UI", "Malgun Gothic", sans-serif';
  const FONT_M = '"Cascadia Mono", "Cascadia Code", Consolas, "SF Mono", Menlo, monospace';
  const FOOT = ['Astra XO', ' by JazzBuzz', ' · discord.gg/vmpcVMerAN'];
  // the colours of a kind: Lucia pink, Jason blue (the Share page's who-l / who-j), a car cyan, a body violet
  const TINT = {l:['#ff4f9a', '#b06cff'], j:['#3fa9ff', '#7b6cff'], vehicle:['#2be4f0', '#8b6cff'], parts:['#2be4f0', '#8b6cff'], body:['#b79bff', '#ff4f9a']};
  const later = fn => { Promise.resolve().then(fn); };

  // ---- the picture state of the window --------------------------------------------------------------------------------------
  function st(P) { return P.pic || (P.pic = {img:null, iw:0, ih:0, x:0, y:0, zoom:1, side:'left', list:null, msg:'', busy:false, n:0}); }
  const tint = P => TINT[P.kind === 'outfit' ? (P.whoN === 1 ? 'j' : 'l') : P.kind] || TINT.vehicle;
  // what the picture shows. list: the pieces (an outfit) or the facts (a car), on by default without a screenshot
  function model(P, word) {
    const s = st(P), all = P.kind === 'outfit' ? P.pieces : P.facts, show = s.list === null ? !s.img : s.list;
    // the pill says what it is; when that is the name itself (a car named by its model), the kind: "Car"
    const what = word.whatOf(), name = P.name || P.given || what;
    const kind = word.word({outfit:'whatOutfitAny', parts:'whatParts', body:'whatBodyAny'}[P.kind] || 'whatCar');
    return {kind:P.kind, tint:tint(P), name, what:what && what.toLowerCase() !== name.toLowerCase() ? what : kind, code:P.code, list:show ? all.slice(0, 6) : [], more:show ? Math.max(0, all.length - 6) : 0,
      side:s.side, img:s.img, iw:s.iw, ih:s.ih, x:s.x, y:s.y, zoom:s.zoom, moreWord:n => word.word('picMore', {n}), onCard:word.word('picOnCard')};
  }

  // ---- drawing --------------------------------------------------------------------------------------------------------------
  function round(g, x, y, w, h, r) { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }
  // words into lines of at most width w (a word longer than a line is cut into pieces; Chinese and Japanese break anywhere)
  function lines(g, text, w) {
    const out = [], parts = String(text).split(/(\s+)/).flatMap(p => /[　-鿿가-힯＀-￯]/.test(p) ? [...p] : [p]);
    let cur = '';
    for (const p of parts) {
      const next = cur + p;
      if (!cur.trim() || g.measureText(next.trimEnd()).width <= w) { cur = next; continue; }
      out.push(cur.trim()); cur = p.trimStart();
      while (g.measureText(cur).width > w && cur.length > 1) { let k = cur.length; while (k > 1 && g.measureText(cur.slice(0, k)).width > w) k--; out.push(cur.slice(0, k)); cur = cur.slice(k); }
    }
    if (cur.trim()) out.push(cur.trim());
    return out;
  }
  function ellipsis(g, s, w) { s = String(s); if (g.measureText(s).width <= w) return s; while (s.length > 1 && g.measureText(s + '…').width > w) s = s.slice(0, -1); return s.trimEnd() + '…'; }
  // the code in a box of width w: cut anywhere (it has no spaces)
  function chunks(g, s, w) { const out = []; let cur = ''; for (const ch of String(s)) { if (cur && g.measureText(cur + ch).width > w) { out.push(cur); cur = ''; } cur += ch; } if (cur) out.push(cur); return out; }

  // a palm of our own: a bent trunk and its leaves, as the page's own background has them
  function palm(g, x, y, s, flip, col) {
    g.save(); g.translate(x, y); g.scale(flip ? -s : s, s); g.fillStyle = col; g.strokeStyle = col;
    g.beginPath(); g.moveTo(-9, 0); g.bezierCurveTo(-6, -120, 14, -230, 46, -318); g.lineTo(58, -314); g.bezierCurveTo(30, -226, 12, -118, 11, 0); g.closePath(); g.fill();
    const top = [52, -318];
    for (const [a, len, bend] of [[-168, 150, 36], [-142, 165, 44], [-112, 120, 30], [-70, 125, -30], [-38, 165, -44], [-12, 150, -36], [-92, 90, 0]]) {
      const r = a * Math.PI / 180, ex = top[0] + Math.cos(r) * len, ey = top[1] + Math.sin(r) * len + len * .38, mx = (top[0] + ex) / 2 + Math.sin(r) * bend, my = (top[1] + ey) / 2 - Math.abs(Math.cos(r)) * 34;
      g.beginPath(); g.moveTo(top[0], top[1]); g.quadraticCurveTo(mx, my - 14, ex, ey); g.quadraticCurveTo(mx, my + 12, top[0], top[1] + 6); g.closePath(); g.fill();
    }
    g.beginPath(); g.arc(top[0] - 4, top[1] + 8, 9, 0, Math.PI * 2); g.arc(top[0] + 8, top[1] + 10, 8, 0, Math.PI * 2); g.fill();
    g.restore();
  }
  // our own background: night sky, a striped sunset, the sea with its light, two palms, a soft grid. side: where the text is
  function scene(g, side) {
    const art = side === 'left' ? W * ART : W * (1 - ART), sky = g.createLinearGradient(0, 0, 0, H);
    sky.addColorStop(0, '#120830'); sky.addColorStop(.5, '#2a0f4a'); sky.addColorStop(.66, '#4b1450'); sky.addColorStop(.67, '#0b0620'); sky.addColorStop(1, '#07041a');
    g.fillStyle = sky; g.fillRect(0, 0, W, H);
    const glow = (x, y, r, c) => { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, c); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(0, 0, W, H); };
    glow(art, 520, 640, 'rgba(255,46,136,.30)'); glow(side === 'left' ? 120 : W - 120, 60, 560, 'rgba(110,70,255,.20)'); glow(art, 900, 700, 'rgba(43,228,240,.10)');
    // stars
    let x = 7; for (let i = 0; i < 90; i++) { x = (x * 1103515245 + 12345) >>> 0; const sx = x % W; x = (x * 1103515245 + 12345) >>> 0; const sy = x % 520; g.fillStyle = `rgba(255,245,250,${.15 + (x % 50) / 160})`; g.fillRect(sx, sy, x % 3 === 0 ? 2 : 1.4, x % 3 === 0 ? 2 : 1.4); }
    // the sun: warm on top, pink below, cut by the bands of the sky
    const cx = art, cy = 420, r = SUN, sun = g.createLinearGradient(0, cy - r, 0, cy + r);
    sun.addColorStop(0, '#ffe7a3'); sun.addColorStop(.45, '#ffb547'); sun.addColorStop(.75, '#ff4f9a'); sun.addColorStop(1, '#c02f8a');
    // its glow first, then the disc with the bands cut out of it (a path of strips, so the sky shows through the cuts)
    glow(cx, cy, r * 1.9, 'rgba(255,140,120,.28)');
    g.save(); g.beginPath(); g.rect(0, 0, W, 600); g.clip();
    g.beginPath(); let top = cy - r;
    for (let i = 0; i <= 7; i++) {
      const by = i < 7 ? cy + 26 + i * 22 + i * i * 1.6 : cy + r, bh = 3 + i * 1.7;
      g.rect(cx - r, top, 2 * r, by - top); top = by + bh;
    }
    g.clip();
    g.fillStyle = sun; g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.fill();
    g.restore();
    // the sea and the sun's light on it
    const sea = g.createLinearGradient(0, 600, 0, H); sea.addColorStop(0, '#24103f'); sea.addColorStop(1, '#07041a'); g.fillStyle = sea; g.fillRect(0, 600, W, H - 600);
    g.fillStyle = 'rgba(255,90,170,.9)'; g.fillRect(0, 598, W, 2);
    const shine = g.createLinearGradient(0, 600, 0, H); shine.addColorStop(0, 'rgba(255,120,170,.35)'); shine.addColorStop(1, 'rgba(255,120,170,0)');
    g.fillStyle = shine; g.beginPath(); g.moveTo(cx - r * .9, 600); g.lineTo(cx + r * .9, 600); g.lineTo(cx + r * 1.6, H); g.lineTo(cx - r * 1.6, H); g.closePath(); g.fill();
    for (let i = 0; i < 9; i++) { const ly = 608 + i * 12 + i * i * 2.2, lw = r * (1.5 - i * .1) * (.7 + ((i * 7) % 5) / 10); g.fillStyle = `rgba(255,${190 + i * 5},${170 + i * 6},${.42 - i * .04})`; round(g, cx - lw / 2 + ((i * 37) % 29) - 14, ly, lw, 2, 1); g.fill(); }
    // a soft grid on the water
    g.save(); g.strokeStyle = 'rgba(183,155,255,.10)'; g.lineWidth = 1.5;
    for (let i = 1; i < 9; i++) { const yy = 600 + i * i * 4.2; g.beginPath(); g.moveTo(0, yy); g.lineTo(W, yy); g.stroke(); }
    for (let i = -12; i <= 12; i++) { g.beginPath(); g.moveTo(cx + i * 40, 600); g.lineTo(cx + i * 240, H); g.stroke(); }
    g.restore();
    const out = side === 'left' ? 1 : -1;      // towards the card's side
    palm(g, art - out * 250, H + 10, 1.08, side !== 'left', 'rgba(10,4,24,.94)');
    palm(g, art + out * 190, H + 10, 1.42, side === 'left', '#0a0418');
  }
  // the screenshot, cut to fill the picture; x, y move it, zoom 1..3
  function shot(g, m) {
    const base = Math.max(W / m.iw, H / m.ih), s = base * m.zoom, w = m.iw * s, h = m.ih * s;
    const lim = (v, room) => Math.max(-room / 2, Math.min(room / 2, v));
    const x = lim(m.x, w - W), y = lim(m.y, h - H);
    g.fillStyle = '#07041a'; g.fillRect(0, 0, W, H);
    g.drawImage(m.img, (W - w) / 2 + x, (H - h) / 2 + y, w, h);
    // the text side gets a soft dark shade, so the words read over any screenshot; the bottom a little too
    const left = m.side === 'left', sh = g.createLinearGradient(left ? 0 : W, 0, left ? W : 0, 0);
    sh.addColorStop(0, 'rgba(7,4,20,.90)'); sh.addColorStop(.30, 'rgba(7,4,20,.72)'); sh.addColorStop(.52, 'rgba(7,4,20,.28)'); sh.addColorStop(.7, 'rgba(7,4,20,0)');
    g.fillStyle = sh; g.fillRect(0, 0, W, H);
    const bt = g.createLinearGradient(0, H - 260, 0, H); bt.addColorStop(0, 'rgba(7,4,20,0)'); bt.addColorStop(1, 'rgba(7,4,20,.62)'); g.fillStyle = bt; g.fillRect(0, H - 260, W, 260);
  }
  // the QR code of the code: window.QR.make (ui/qr.js) -> {size, rows}; a row is a string of '1'/'0' (or '#'), or an array
  function qrOf(code) {
    try { const q = window.QR?.make?.(code); if (q && Number(q.size) > 0 && Array.isArray(q.rows)) return q; } catch { /* drawn without it */ }
    return null;
  }
  const dark = (row, c) => { const v = typeof row === 'string' ? row[c] : row?.[c]; return v === true || v === 1 || v === '1' || v === '#'; };
  // the white card with the QR code, the code (200 characters or shorter) and one line how to use it. Returns its box
  function card(g, m, x0, bottom) {
    const q = qrOf(m.code), mods = q ? q.size + 8 : 0, px = q ? Math.max(3, Math.min(8, Math.floor(300 / mods))) : 0, qw = mods * px;
    const inner = Math.max(qw, 300), pad = 18, w = inner + pad * 2;
    g.font = `600 17px ${FONT_M}`;
    const code = String(m.code || ''), codeLines = !q ? chunks(g, code, inner).slice(0, 14) : code.length <= 200 ? chunks(g, code, inner) : [];
    g.font = `600 17px ${FONT_T}`;
    const hint = lines(g, m.onCard, inner).slice(0, 2);
    const hgt = pad + (q ? qw : 0) + (codeLines.length ? 10 + codeLines.length * 22 : 0) + 10 + hint.length * 22 + pad - 4;
    const x = m.side === 'left' ? W - PAD + 8 - w : PAD - 8, y = bottom - hgt;
    g.save(); g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = 40; g.shadowOffsetY = 12; g.fillStyle = '#ffffff'; round(g, x, y, w, hgt, 22); g.fill(); g.restore();
    let cy = y + pad;
    if (q) {
      const qx = Math.round(x + pad + (inner - qw) / 2), qy = Math.round(cy);
      g.fillStyle = '#0b0618';
      for (let r = 0; r < q.size; r++) for (let c = 0; c < q.size; c++) if (dark(q.rows[r], c)) g.fillRect(qx + (c + 4) * px, qy + (r + 4) * px, px, px);
      cy += qw;
    }
    if (codeLines.length) { cy += 10; g.fillStyle = '#1b0f33'; g.font = `600 17px ${FONT_M}`; g.textBaseline = 'top'; for (const l of codeLines) { g.fillText(l, x + pad, cy); cy += 22; } }
    cy += 10; g.fillStyle = '#5a4a7a'; g.font = `600 17px ${FONT_T}`; g.textBaseline = 'top';
    for (const l of hint) { g.fillText(l, x + pad + (inner - g.measureText(l).width) / 2, cy); cy += 22; }
    return {x, y, w, h:hgt};
  }
  // our name and our Discord, small, at the bottom of the text side
  function foot(g, m, x0) {
    const y = H - 62;
    const mark = g.createLinearGradient(x0, y - 20, x0 + 40, y + 20); mark.addColorStop(0, '#ff2e88'); mark.addColorStop(1, '#7b6cff');
    g.fillStyle = mark; round(g, x0, y - 20, 40, 40, 11); g.fill();
    g.fillStyle = '#fff'; g.font = `800 17px ${FONT_D}`; g.textBaseline = 'middle'; g.textAlign = 'center'; g.fillText('XO', x0 + 20, y + 1); g.textAlign = 'left';
    let x = x0 + 54;
    g.font = `800 24px ${FONT_D}`; g.fillStyle = '#ffffff'; g.fillText(FOOT[0], x, y); x += g.measureText(FOOT[0]).width;
    g.font = `500 22px ${FONT_T}`; g.fillStyle = 'rgba(255,245,250,.82)'; g.fillText(FOOT[1], x, y); x += g.measureText(FOOT[1]).width;
    g.fillStyle = 'rgba(138,244,251,.95)'; g.fillText(FOOT[2], x, y);
  }
  // the whole picture onto a 1600 x 900 canvas
  function draw(g, m) {
    g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); g.textBaseline = 'alphabetic'; g.textAlign = 'left';
    if (m.img && m.iw && m.ih) shot(g, m); else scene(g, m.side);
    const left = m.side === 'left', c = card(g, m, 0, H - 70);
    const x0 = left ? PAD : c.x + c.w + 70, maxW = left ? Math.min(780, c.x - 70 - PAD) : Math.min(780, W - PAD - x0);
    // what it is, in a small pill
    const [c1, c2] = m.tint || TINT.vehicle;
    g.font = `800 22px ${FONT_D}`; try { g.letterSpacing = '3px'; } catch { /* older browsers: no spacing */ }
    const pill = ellipsis(g, String(m.what || '').toUpperCase(), maxW - 40), pw = g.measureText(pill).width + 40, py = 92;
    const pg = g.createLinearGradient(x0, 0, x0 + pw, 0); pg.addColorStop(0, c1); pg.addColorStop(1, c2);
    g.fillStyle = pg; round(g, x0, py, pw, 44, 22); g.fill();
    g.fillStyle = '#0b0618'; g.textBaseline = 'middle'; g.fillText(pill, x0 + 20, py + 23);
    try { g.letterSpacing = '0px'; } catch { /* as above */ }
    // the name: as big as it fits on two lines (from 96 down to 46 pixels); longer still: the second line ends with …
    let size = 96, ls;
    for (; size >= 46; size -= 4) { g.font = `800 ${size}px ${FONT_D}`; ls = lines(g, m.name, maxW); if (ls.length <= 2) break; }
    if (ls.length > 2) { ls = [ls[0], ellipsis(g, ls.slice(1).join(' '), maxW)]; }
    g.textBaseline = 'alphabetic'; g.save(); g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 24; g.shadowOffsetY = 4; g.fillStyle = '#ffffff';
    let y = py + 64 + size * .92;
    for (const l of ls) { g.fillText(l, x0, y); y += size * 1.04; }
    g.restore();
    // a short line in the kind's colours
    const bar = g.createLinearGradient(x0, 0, x0 + 120, 0); bar.addColorStop(0, c1); bar.addColorStop(1, c2);
    g.fillStyle = bar; round(g, x0, y - size * .62 + 26, 120, 6, 3); g.fill();
    // the pieces or the facts, up to 6; on our own background they stop before the sun
    const listW = m.img ? maxW : Math.min(maxW, left ? W * ART - SUN - 40 - x0 : x0 + maxW - (W * (1 - ART) + SUN + 40));
    let ly = y - size * .62 + 76;
    const room = H - 130 - ly, rows = [...m.list, ...(m.more ? [m.moreWord(m.more)] : [])], step = Math.max(34, Math.min(46, room / Math.max(1, rows.length)));
    g.font = `500 ${step > 40 ? 30 : 26}px ${FONT_T}`; g.textBaseline = 'middle';
    rows.forEach((t, i) => {
      if (ly + step > H - 110) return;
      const more = m.more && i === rows.length - 1;
      if (!more) { g.fillStyle = i % 2 ? c2 : c1; round(g, x0, ly + step / 2 - 6, 12, 12, 4); g.fill(); }
      g.fillStyle = more ? 'rgba(255,245,250,.62)' : 'rgba(255,245,250,.94)';
      g.save(); g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 10; g.fillText(ellipsis(g, t, listW - 28), x0 + (more ? 0 : 28), ly + step / 2); g.restore();
      ly += step;
    });
    foot(g, m, x0);
    // a thin line in our colours along the bottom
    const edge = g.createLinearGradient(0, 0, W, 0); edge.addColorStop(0, '#ff2e88'); edge.addColorStop(.5, '#b79bff'); edge.addColorStop(1, '#2be4f0');
    g.fillStyle = edge; g.fillRect(0, H - 6, W, 6);
    g.restore();
  }

  // ---- pictures from files ---------------------------------------------------------------------------------------------------
  const isPic = f => !!f && /^image\//.test(String(f.type || '')) && Number(f.size || 0) <= MAX_SHOT;
  async function image(file) {
    if (!isPic(file)) throw new Error('not_picture');
    if (typeof createImageBitmap === 'function') return createImageBitmap(file);
    const url = URL.createObjectURL(file);
    try { const im = new Image(); im.decoding = 'async'; im.src = url; await im.decode(); return im; } finally { URL.revokeObjectURL(url); }
  }
  // the pixels of a picture file, its longer side at most max pixels
  async function pixels(file, max = 2400) {
    const im = await image(file), iw = im.width || im.naturalWidth, ih = im.height || im.naturalHeight, k = Math.min(1, max / Math.max(iw, ih));
    const cv = document.createElement('canvas'); cv.width = Math.max(1, Math.round(iw * k)); cv.height = Math.max(1, Math.round(ih * k));
    const g = cv.getContext('2d', {willReadFrequently:true}); g.drawImage(im, 0, 0, cv.width, cv.height);
    im.close?.();
    return g.getImageData(0, 0, cv.width, cv.height);
  }
  // the code a QR code in the picture holds, or null (no QR reader on the page, no picture, none found)
  async function find(file) {
    if (!isPic(file) || typeof window.QR?.read !== 'function') return null;
    try { const t = window.QR.read(await pixels(file)); return typeof t === 'string' && t.trim() ? t : null; } catch { return null; }
  }
  // the side where the screenshot is calmer gets the text: the differences between neighbours, on a small copy of it
  function calmSide(im, iw, ih) {
    try {
      const cv = document.createElement('canvas'); cv.width = 64; cv.height = 36;
      const g = cv.getContext('2d', {willReadFrequently:true}), s = Math.max(64 / iw, 36 / ih);
      g.drawImage(im, (64 - iw * s) / 2, (36 - ih * s) / 2, iw * s, ih * s);
      const d = g.getImageData(0, 0, 64, 36).data, L = i => d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11;
      let a = 0, b = 0;
      for (let y = 0; y < 35; y++) for (let x = 0; x < 63; x++) { const i = (y * 64 + x) * 4, e = Math.abs(L(i) - L(i + 4)) + Math.abs(L(i) - L(i + 256)); if (x < 26) a += e; else if (x > 37) b += e; }
      return a <= b ? 'left' : 'right';
    } catch { return 'left'; }
  }
  // a screenshot for the background: chosen, dropped or pasted
  async function take(h, P, file) {
    const s = st(P), n = ++s.n;
    if (!isPic(file)) { s.msg = 'picNotPic'; h.render(); return; }
    s.busy = true; s.msg = ''; h.render();
    try {
      const im = await image(file);
      if (s.n !== n || window.SharePost?.state?.() !== P) { im.close?.(); return; }
      const iw = im.width || im.naturalWidth, ih = im.height || im.naturalHeight;
      s.img?.close?.();
      Object.assign(s, {img:im, iw, ih, x:0, y:0, zoom:1, side:calmSide(im, iw, ih), busy:false, msg:''});
    } catch { if (s.n === n) Object.assign(s, {busy:false, msg:'picNotPic'}); }
    h.render();
  }

  // ---- the window ------------------------------------------------------------------------------------------------------------
  function html(h, P, k) {
    const s = st(P), esc = v => h.esc(String(v ?? '')), word = k.word, has = !!s.img, list = s.list === null ? !has : s.list;
    const msg = s.msg ? `<p class="oe-check ${s.msg === 'picCopied' || s.msg === 'picSaved' ? 'ok' : 'warn'} spi-msg" role="status">${h.icon(s.msg === 'picCopied' || s.msg === 'picSaved' ? 'check' : 'alert')}<span>${esc(word(s.msg))}</span></p>` : '';
    const btn = (action, label, cls, ico, more = '') => `<button type="button" class="btn ${cls}" data-action="${action}" ${more}>${ico ? h.icon(ico) : ''}<span>${esc(label)}</span></button>`;
    const listWord = word(P.kind === 'outfit' ? 'picPieces' : 'picFacts');
    later(() => paint(h, P, k));
    return `<section class="shc-dlg ecat-share spo-dlg spi-dlg" id="spo-dlg" role="dialog" aria-modal="true" aria-labelledby="spo-title" tabindex="-1">${k.head(word('picTitle'), 'sparkle')}`
      + `<div class="spi-stage${has ? ' has-shot' : ''}${s.busy ? ' busy' : ''}" id="spi-stage"><canvas id="spi-canvas" class="spi-canvas" width="${W}" height="${H}" role="img" aria-label="${esc(word('picAlt', {name:P.name || P.given || k.whatOf()}))}"${has ? ' tabindex="0"' : ''}></canvas>`
      + `${has ? `<span class="spi-move" aria-hidden="true">${esc(word('picDrag'))}</span>` : ''}</div>`
      + `<div class="spi-tools"><div class="spi-group"><input type="file" id="spo-shot" class="sr-only" accept="image/png,image/jpeg,image/webp,image/gif,image/bmp"><label class="btn small-btn${has ? ' ghost' : ' spi-add'}" for="spo-shot">${h.icon('plus')}<span>${esc(word(has ? 'picShotNew' : 'picShot'))}</span></label>`
      + `${has ? btn('shcPicNoShot', word('picShotOff'), 'ghost small-btn', 'x') : ''}${has ? `<label class="spi-zoom"><span>${esc(word('picZoom'))}</span><input type="range" id="spo-zoom" min="100" max="300" step="5" value="${Math.round(s.zoom * 100)}"></label>` : `<small class="muted spi-hint">${esc(word('picShotHint'))}</small>`}</div>`
      + `<div class="spi-group">${btn('shcPicFlip', word('picFlip'), 'ghost small-btn', 'swap')}<label class="spi-check"><input type="checkbox" id="spo-list"${list ? ' checked' : ''}><span>${esc(listWord)}</span></label></div></div>`
      + `${msg}<div class="shc-acts spo-acts spi-acts">${btn('shcPicSave', word('picSave'), 'primary', 'download', 'id="spi-save"')}${btn('shcPicCopy', word('picCopy'), 'ghost', 'swap', 'id="spi-copy"')}${btn('shcPostBack', word('picBack'), 'ghost', 'back', 'id="spi-back"')}</div>`
      + `<p class="muted small spo-tip">${esc(word('picTip'))}</p></section>`;
  }
  // the canvas on screen: drawn again only when what it shows changed; its mouse and wheel are bound once
  let fontsAsked = false;
  function paint(h, P, k) {
    const cv = h.find?.('#spi-canvas');
    if (!cv?.getContext || window.SharePost?.state?.() !== P || P.mode !== 'pic') return;
    bind(h, cv, P, k);
    const m = model(P, k), sig = JSON.stringify([m.name, m.what, m.code, m.list, m.more, m.side, m.x, m.y, m.zoom, m.onCard, P.pic.n, !!m.img, typeof window.QR?.make]);
    if (cv._spiSig === sig) return;
    cv._spiSig = sig;
    const g = cv.getContext('2d'); if (g) draw(g, m);
    if (!fontsAsked && document.fonts?.load) {      // the page's own display fonts: once they are there, drawn again with them
      fontsAsked = true;
      Promise.all([document.fonts.load(`800 96px "Archivo Web"`), document.fonts.load(`500 30px "Onest Web"`)]).then(() => { const c = h.find?.('#spi-canvas'); if (c) { c._spiSig = ''; paint(h, P, k); } }, () => {});
    }
  }
  function bind(h, cv, P, k) {
    if (cv._spiBound) return;
    cv._spiBound = true;
    let drag = null;
    const scale = () => W / Math.max(1, cv.getBoundingClientRect().width);
    cv.addEventListener('pointerdown', e => { const s = st(P); if (!s.img || e.button !== 0) return; drag = {px:e.clientX, py:e.clientY, x:s.x, y:s.y, k:scale()}; cv.setPointerCapture?.(e.pointerId); e.preventDefault(); });
    cv.addEventListener('pointermove', e => { if (!drag) return; const s = st(P); s.x = drag.x + (e.clientX - drag.px) * drag.k; s.y = drag.y + (e.clientY - drag.py) * drag.k; clamp(s); paint(h, P, k); });
    const end = () => { drag = null; };
    cv.addEventListener('pointerup', end); cv.addEventListener('pointercancel', end);
    cv.addEventListener('wheel', e => { const s = st(P); if (!s.img) return; e.preventDefault(); s.zoom = Math.max(1, Math.min(3, s.zoom * (1 - Math.sign(e.deltaY) * .08))); clamp(s); const z = h.find?.('#spo-zoom'); if (z) z.value = String(Math.round(s.zoom * 100)); paint(h, P, k); }, {passive:false});
  }
  function clamp(s) {
    if (!s.img) return;
    const base = Math.max(W / s.iw, H / s.ih) * s.zoom, rx = Math.max(0, s.iw * base - W) / 2, ry = Math.max(0, s.ih * base - H) / 2;
    s.x = Math.max(-rx, Math.min(rx, s.x)); s.y = Math.max(-ry, Math.min(ry, s.y));
  }
  // the arrows move the screenshot when the picture has the keyboard
  function nudge(event, h, P) {
    const s = st(P), d = {ArrowLeft:[-1, 0], ArrowRight:[1, 0], ArrowUp:[0, -1], ArrowDown:[0, 1]}[event?.key];
    if (!s.img || !d || event.target?.id !== 'spi-canvas') return false;
    event.preventDefault?.(); s.x += d[0] * 30; s.y += d[1] * 30; clamp(s); h.render(); return true;
  }
  // the finished picture as a PNG file
  function blob(P, k) {
    const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    draw(cv.getContext('2d'), model(P, k));
    return new Promise((ok, no) => cv.toBlob(b => b ? ok(b) : no(new Error('no_picture')), 'image/png'));
  }
  const fileName = P => 'astraxo-' + (String(P.name || P.given || P.kind).toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40) || 'share') + '.png';
  async function save(h, P, k) {
    const s = st(P);
    try {
      const b = await blob(P, k), url = URL.createObjectURL(b), a = document.createElement('a');
      a.href = url; a.download = fileName(P); a.rel = 'noopener'; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
      s.msg = 'picSaved';
    } catch { s.msg = 'picSaveNo'; }
    h.render();
  }
  async function copy(h, P, k) {
    const s = st(P);
    try {
      if (typeof window.ClipboardItem !== 'function' || !navigator.clipboard?.write) throw new Error('no_clipboard');
      await navigator.clipboard.write([new window.ClipboardItem({'image/png':blob(P, k)})]);
      s.msg = 'picCopied';
    } catch { s.msg = 'picCopyNo'; }
    h.render();
  }
  const kOf = h => window.SharePost.kit(h);
  function action(name, el, h, P) {
    const s = st(P), k = kOf(h);
    switch (name) {
      case 'shcPicFlip': s.side = s.side === 'left' ? 'right' : 'left'; s.msg = ''; h.render(); return true;
      case 'shcPicNoShot': s.img?.close?.(); Object.assign(s, {img:null, iw:0, ih:0, x:0, y:0, zoom:1, msg:'', n:s.n + 1}); h.render(); return true;
      case 'shcPicSave': void save(h, P, k); return true;
      case 'shcPicCopy': void copy(h, P, k); return true;
      default: return false;
    }
  }
  function input(el, h, P) {
    if (el?.id !== 'spo-zoom') return false;
    const s = st(P); s.zoom = Math.max(1, Math.min(3, Number(el.value) / 100 || 1)); clamp(s); paint(h, P, kOf(h));
    return true;
  }
  function change(el, h, P) {
    if (el?.id === 'spo-list') { st(P).list = !!el.checked; h.render(); return true; }
    if (el?.id === 'spo-shot') { const f = el.files?.[0]; el.value = ''; if (f) void take(h, P, f); return true; }
    return false;
  }
  window.SharePic = Object.freeze({html, action, input, change, take, nudge, draw, model, image, pixels, find, isPic, W, H});
})();
