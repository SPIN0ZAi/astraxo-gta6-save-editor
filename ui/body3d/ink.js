// Body Editor (Trial, 2026-12-16): tattoos on the figure. Astra XO, GPL-3.0.
// The editor has a picture of most parlour tattoos (via Game8.co) and knows the body part, not the exact spot: the game's files
// do not say it. So a tattoo is drawn on that part at a place made for it, and the page says so. The picture stays a picture:
// what is ink in it is worked out here each time, nothing changed is stored.
//
//   const ink = new Ink(THREE, data, id => url)      // the three.js in use, core.js data, where a tattoo's picture is
//   ink.dress(geometry, 'lucia')                     // gives the body's geometry the points the ink sits on (its first shape,
//                                                    // which never changes: the ink moves and stretches with the skin)
//   material.onBeforeCompile = s => { ink.patch(s); … 'diffuseColor.rgb = inkOn(diffuseColor.rgb);' where the skin has its colour }
//   await ink.set('lucia', [{id, zone}])             // -> {drawn: [id], more: [id] (no room or no picture)}
//   ink.step(dt)                                     // true while a tattoo still fades in or out
//   ink.spot(id)                                     // {point (index), side}: where it is, for the camera
import {Shape} from './core.js';

const SIZE = 192, MOST = 24;
// The shop's marks in the pictures, found by comparing all 588 with each mark's form (2026-12-16): white arrows low on the left, a red
// $ low on the right, a yellow sign at the top left. They are no ink. The cyan corner at the top right is found by its colour.
const ARROWS = new Set(('092396e0 11071ba2 16aa589b 1828048e 1af9a087 1d0ac77c 20989039 230011e1 28191972 29ea2812 2eec8a83 318c5a7d 331e200d 35fd3442 '
  + '36d983ed 3b95c06b 3e49cb9b 40cb2e40 438efe82 443cd0c1 444bc268 44fc2032 4a020d97 4bfee705 515b6e97 5b396320 5d789e06 5f0f2930 '
  + '635a4b4c 66c6c720 67215a51 6c4b3bab 73bf50cd 748b7f50 78593818 7959dbfe 7c124c61 7fbee292 80c18d95 8531f3b2 89afc761 8ac4dcef '
  + '8bef110e 8cd09e38 933eb7b1 9511b635 95caf4d4 9bb799ea 9be5ebcd 9e99b663 9f099a9c a490da55 a4ab9d36 a66a80e2 ab3501b2 ac0e3a97 '
  + 'acb2c476 b28e41a5 b6cd7ece b7795155 babe3dba bc7563fb c08754ed c34a93fd cdf66351 d5bda4aa d874be51 e05f6c06 e8e8ae61 ec4b2478 '
  + 'ee273028 f19bcdc8 f2fb1fc8 faf7ed59 ff5b6947').split(' '));
const DOLLAR = new Set(('00694392 16ee21d2 2179cf81 29220527 2fa07e25 33b35372 35e91cde 41236719 4ea24b17 62712d77 95e2f56a a868059d a88efffb af20c631 '
  + 'c1b71f78 d52e8e5e f854f529').split(' '));
const YELLOW = new Set(['24d1f165']);

// Places on the body, the best first. limb: between two joints, t along it, turn around it (0 outside, 90 front, 180 inside,
// 270 back), w and h in decimetres. trunk: seen from turn (0 front, 180 back), x to the figure's left, y from the mark named.
const ARM = [['upperarm', 'lowerarm', .36, 12, 1.02, 1.25], ['lowerarm', 'hand', .36, 20, .78, 1.2], ['upperarm', 'lowerarm', .62, 92, .8, .95], ['lowerarm', 'hand', .42, 150, .7, 1.15],
  ['upperarm', 'lowerarm', .58, 262, .85, 1], ['lowerarm', 'hand', .36, 285, .7, 1.1], ['lowerarm', 'hand', .86, 30, .48, .5], ['upperarm', 'lowerarm', .8, 180, .6, .6]];
const LEG = {
  lucia: [['thigh', 'calf', .62, 18, 1.35, 1.75], ['calf', 'foot', .32, 12, .95, 1.6], ['thigh', 'calf', .7, 88, 1.15, 1.4], ['calf', 'foot', .3, 268, .95, 1.5], ['calf', 'foot', .42, 95, .7, 1.5], ['thigh', 'calf', .68, 272, 1.15, 1.4], ['calf', 'foot', .84, 10, .55, .6]],
  jason: [['calf', 'foot', .3, 12, 1.1, 1.8], ['thigh', 'calf', .8, 16, 1.4, 1.35], ['calf', 'foot', .3, 268, 1.1, 1.7], ['calf', 'foot', .42, 95, .8, 1.6], ['thigh', 'calf', .82, 88, 1.2, 1.2], ['thigh', 'calf', .8, 272, 1.2, 1.2], ['calf', 'foot', .84, 10, .6, .65]],
};
const TRUNK = {
  lucia: {torso: [[0, .42, 'waist', .12, 1.2, 1.15], [52, 1.2, 'waist', .55, 1, 1.3], [0, 0, 'neck', -1.02, 1.5, .62], [-52, -1.2, 'waist', .55, 1, 1.3], [0, -.72, 'waist', -.4, .75, .7], [0, 0, 'waist', .85, 1.1, .6]],
    back: [[180, 0, 'waist', -.12, 2.2, 1.15], [180, 0, 'neck', -.95, 1.9, 1.15], [180, -.85, 'waist', .75, 1, .8], [180, .85, 'waist', .75, 1, .8], [180, 0, 'waist', -1, 1.6, .6]]},
  jason: {torso: [[0, 1.02, 'tip', .25, 1.45, 1.35], [0, -1.02, 'tip', .25, 1.45, 1.35], [0, 0, 'waist', .25, 1.9, 1.7], [58, 1.6, 'waist', .85, 1.2, 1.7], [-58, -1.6, 'waist', .85, 1.2, 1.7], [0, 0, 'neck', -1.35, 1.2, .7]],
    back: [[180, 0, 'tip', .25, 3.2, 2.9], [180, 0, 'waist', -.1, 2.6, 1.5], [180, -1.25, 'neck', -1.3, 1.2, 1.1], [180, 1.25, 'neck', -1.3, 1.2, 1.1], [180, 0, 'neck', -.75, 1.4, .8]]},
};
const NECK = {lucia: [[78, .42, .58, .8], [282, .42, .58, .8], [180, .4, .8, .85], [0, .3, .5, .55]], jason: [[78, .45, .78, 1], [282, .45, .78, 1], [180, .4, 1, .95], [0, .02, .65, .6]]};

export class Ink {
  constructor(THREE, data, url) {
    this.T = THREE; this.data = data; this.url = url; this.who = ''; this.list = []; this.pics = new Map(); this.places = new Map(); this.bases = new Map(); this.run = 0;
    this.tex = new THREE.DataArrayTexture(new Uint8Array(SIZE * SIZE * 4 * MOST).fill(255), SIZE, SIZE, MOST);
    Object.assign(this.tex, {format: THREE.RGBAFormat, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true});
    const v4 = () => Array.from({length: MOST}, () => new THREE.Vector4());
    this.uniforms = {inkT: {value: this.tex}, inkN: {value: 0}, inkC: {value: v4()}, inkU: {value: v4()}, inkR: {value: v4()}, inkZ: {value: v4()}, inkK: {value: new Array(MOST).fill(0)}};
  }
  base(who) {                                                        // the figure's first shape: its points (decimetres) and normals
    if (!this.bases.has(who)) { const s = new Shape(this.data, who); this.bases.set(who, {P: s.base, N: s.nor}); }
    return this.bases.get(who);
  }
  dress(geometry, who) { geometry.setAttribute('inkAt', new this.T.BufferAttribute(this.base(who).P, 3)); }
  static none(s) { s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvec3 inkOn(vec3 skin) { return skin; }'); }      // a body without this layer
  patch(s) {
    Object.assign(s.uniforms, this.uniforms);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 inkAt; varying vec3 vInk;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvInk = inkAt;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vInk;
uniform highp sampler2DArray inkT; uniform int inkN; uniform vec4 inkC[${MOST}], inkU[${MOST}], inkR[${MOST}], inkZ[${MOST}]; uniform float inkK[${MOST}];
vec3 inkOn(vec3 skin) {
  vec3 gx = dFdx(vInk), gy = dFdy(vInk);
  for (int i = 0; i < ${MOST}; i++) {
    if (i >= inkN) break;
    vec3 d = vInk - inkC[i].xyz;
    if (dot(d, d) > inkC[i].w) continue;
    float R = inkZ[i].w, a = R + dot(d, inkZ[i].xyz), u = atan(dot(d, inkR[i].xyz), a) * R * inkR[i].w, v = dot(d, inkU[i].xyz) * inkU[i].w;
    if (a < R * .3 || abs(u) >= .5 || abs(v) >= .5) continue;                        // the far side of the body is not under it
    vec3 t = textureGrad(inkT, vec3(u + .5, v + .5, float(i)), vec2(dot(gx, inkR[i].xyz) * inkR[i].w, dot(gx, inkU[i].xyz) * inkU[i].w), vec2(dot(gy, inkR[i].xyz) * inkR[i].w, dot(gy, inkU[i].xyz) * inkU[i].w)).rgb;
    skin = mix(skin, skin * pow(t, vec3(2.7)) + vec3(.004, .007, .011) * (1. - t), inkK[i]);       // ink under the skin: never fully black, a little blue
  }
  return skin;
}`);
  }

  // ---- where ------------------------------------------------------------------------------------------------------------------
  // the skin seen from outside along a line towards an axis: the point, how far it is from the axis, and the way out
  hit(P, from, dir, far, up) {                                       // from: on the axis; the outermost point near the ray
    let best = -1, top = -1e9;
    for (let i = 0; i < P.length; i += 3) {
      const x = P[i] - from[0], y = P[i + 1] - from[1], z = P[i + 2] - from[2], a = x * dir[0] + y * dir[1] + z * dir[2];
      if (a < 0 || a > far) continue;
      const ox = x - a * dir[0], oy = y - a * dir[1], oz = z - a * dir[2], off = ox * ox + oy * oy + oz * oz;
      if (off > .05) continue;
      const s = a - off * 6;
      if (s > top) { top = s; best = i; }
    }
    if (best < 0) return null;
    const c = [P[best], P[best + 1], P[best + 2]], a = (c[0] - from[0]) * dir[0] + (c[1] - from[1]) * dir[1] + (c[2] - from[2]) * dir[2];
    return {c: from.map((f, k) => f + a * dir[k]), R: a, point: best / 3, n: dir, up};
  }
  slots(who, zone) {                                                 // every place of that body part, worked out once
    const key = who + zone;
    if (this.places.has(key)) return this.places.get(key);
    const {P, N} = this.base(who), b = this.data.bodies[who], J = n => b.joint[this.data.bones.indexOf(n)], out = [], unit = v => { const l = Math.hypot(...v) || 1; return v.map(x => x / l); };
    const dot = (a, c) => a[0] * c[0] + a[1] * c[1] + a[2] * c[2], cross = (a, c) => [a[1] * c[2] - a[2] * c[1], a[2] * c[0] - a[0] * c[2], a[0] * c[1] - a[1] * c[0]];
    const limb = (side, [from, to, t, turn, w, h]) => {
      const A = J(from + side), B = J(to + side), up = unit(A.map((x, i) => x - B[i])), s = side === '_l' ? 1 : -1;
      let out0 = [s, 0, 0], k = dot(out0, up); out0 = unit(out0.map((x, i) => x - k * up[i]));
      let front = [0, 0, 1]; k = dot(front, up); front = front.map((x, i) => x - k * up[i]); k = dot(front, out0); front = unit(front.map((x, i) => x - k * out0[i]));
      const r = turn * Math.PI / 180, dir = out0.map((x, i) => x * Math.cos(r) + front[i] * Math.sin(r));
      const p = this.hit(P, A.map((x, i) => x + (B[i] - x) * t), dir, 1.6, up);
      if (p) out.push({...p, w, h, side: s});
    };
    const mark = {...b.mark, neck: J('neck_01')[1], tip: b.mark.tip[1]};
    const trunk = ([turn, x, at, dy, w, h]) => {
      const r = turn * Math.PI / 180, y = mark[at] + dy, flat = Math.abs(turn) === 180 || !turn;
      const p = this.hit(P, flat ? [x, y, 0] : [0, y, 0], [Math.sin(r), 0, Math.cos(r)], 3.4, [0, 1, 0]);
      if (!p) return;
      const n = [0, 0, 0];                                           // the trunk is no cylinder: it faces the way the skin around the place does
      for (let i = 0; i < P.length; i += 3) if ((P[i] - p.c[0]) ** 2 + (P[i + 1] - p.c[1]) ** 2 + (P[i + 2] - p.c[2]) ** 2 < .3) for (let k = 0; k < 3; k++) n[k] += N[i + k];
      const out1 = unit(n), k = out1[1], up = unit([-k * out1[0], 1 - k * k, -k * out1[2]]);
      out.push({...p, n: out1, up, R: who === 'jason' ? 2.3 : 1.7, w, h, side: Math.sign(x)});
    };
    if (zone === 'larm' || zone === 'rarm') for (const a of ARM) limb(zone[0] === 'l' ? '_l' : '_r', a);
    else if (zone === 'lleg' || zone === 'rleg') for (const a of LEG[who]) limb(zone[0] === 'l' ? '_l' : '_r', a);
    else if (zone === 'legs') { for (const a of LEG[who].slice(0, 3)) { limb('_l', a); limb('_r', a); } }
    else if (zone === 'torso' || zone === 'back') TRUNK[who][zone].forEach(trunk);
    else if (zone === 'head') {
      const A = J('neck_01'), H = J('head'), up = unit(H.map((x, i) => x - A[i]));
      for (const [turn, t, w, h] of NECK[who]) {
        const r = turn * Math.PI / 180; let dir = [Math.sin(r), 0, Math.cos(r)]; const k = dot(dir, up); dir = unit(dir.map((x, i) => x - k * up[i]));
        const p = this.hit(P, A.map((x, i) => x + (H[i] - x) * t), dir, 1.4, up);
        if (p) out.push({...p, w, h, side: Math.sign(Math.sin(r))});
      }
    }
    for (const p of out) p.right = cross(p.up, p.n);
    this.places.set(key, out);
    return out;
  }

  // ---- what is ink ------------------------------------------------------------------------------------------------------------
  // the picture is a drawing on paper, with the shop's marks on it (a cyan corner, white arrows low on the left, a red $ low on
  // the right). Paper = 1 (no ink). Gives the texture's bytes and the drawing's own box
  async pic(id) {
    if (this.pics.has(id)) return this.pics.get(id);
    const job = (async () => {
      const im = new Image(); im.decoding = 'async'; im.src = this.url(id); await im.decode();
      const n = SIZE, c = new OffscreenCanvas(n, n), g = c.getContext('2d', {willReadFrequently: true});
      g.imageSmoothingQuality = 'high'; g.drawImage(im, 0, 0, n, n);
      const p = g.getImageData(0, 0, n, n).data, T = new Float32Array(n * n * 3), at = (x, y) => (y * n + x) * 4;
      // the paper: a plane for each colour through the bright, paper coloured points
      const paper = [0, 1, 2].map(k => {
        const v = []; for (let y = 8; y < n - 8; y += 4) for (let x = 8; x < n - 8; x += 4) v.push(p[at(x, y) + k]);
        const med = v.sort((a, b) => a - b)[Math.floor(v.length * .62)];
        let s = [0, 0, 0, 0, 0, 0, 0, 0, 0];
        for (let y = 8; y < n - 8; y += 3) for (let x = 8; x < n - 8; x += 3) {
          const q = p[at(x, y) + k]; if (Math.abs(q - med) > 16) continue;
          const X = x / n - .5, Y = y / n - .5; s[0]++; s[1] += X; s[2] += Y; s[3] += X * X; s[4] += X * Y; s[5] += Y * Y; s[6] += q; s[7] += X * q; s[8] += Y * q;
        }
        const [m, sx, sy, xx, xy, yy, q, xq, yq] = s, D = m * (xx * yy - xy * xy) - sx * (sx * yy - xy * sy) + sy * (sx * xy - xx * sy);
        if (m < 60 || Math.abs(D) < 1e-6) return [med, 0, 0];
        return [(q * (xx * yy - xy * xy) - sx * (xq * yy - xy * yq) + sy * (xq * xy - xx * yq)) / D, (m * (xq * yy - yq * xy) - q * (sx * yy - xy * sy) + sy * (sx * yq - xq * sy)) / D, (m * (xx * yq - xq * xy) - sx * (sx * yq - xq * sy) + q * (sx * xy - xx * sy)) / D];
      });
      for (let y = 0, i = 0; y < n; y++) for (let x = 0; x < n; x++, i++) for (let k = 0; k < 3; k++) {
        const q = p[i * 4 + k] / Math.max(40, paper[k][0] + paper[k][1] * (x / n - .5) + paper[k][2] * (y / n - .5));
        T[i * 3 + k] = Math.min(1, Math.max(0, (q - .06) / .86));    // what is as bright as the paper is no ink; the darkest line is black
      }
      // the shop's marks: where the drawing goes on around one, its box takes the drawing's other side (mirrored), else it is paper
      const wipe = (x0, y0, x1, y1) => {
        const a = Math.floor(x0 * n), b = Math.floor(y0 * n), c1 = Math.ceil(x1 * n), d = Math.ceil(y1 * n), low = i => Math.min(T[i * 3], T[i * 3 + 1], T[i * 3 + 2]);
        let m = 0, dark = 0;
        for (let y = b - 5; y < d + 5; y++) for (let x = a - 5; x < c1 + 5; x++) if (y < b || y >= d || x < a || x >= c1) { m++; if (low(y * n + x) < .7) dark++; }
        for (let y = b; y < d; y++) for (let x = a; x < c1; x++) for (let k = 0; k < 3; k++) T[(y * n + x) * 3 + k] = dark > m * .3 ? T[(y * n + n - 1 - x) * 3 + k] : 1;
      };
      for (let y = 0; y < n * .3; y++) for (let x = Math.floor(n * .66); x < n; x++) { const i = at(x, y); if (p[i + 2] > p[i] + 24 && p[i + 1] > p[i] + 12) for (let b = -3; b <= 3; b++) for (let a = -3; a <= 3; a++) { const X = x + a, Y = y + b; if (X >= 0 && X < n && Y >= 0 && Y < n) T.fill(1, (Y * n + X) * 3, (Y * n + X) * 3 + 3); } }
      if (ARROWS.has(id)) wipe(.07, .63, .28, .955);
      if (DOLLAR.has(id)) wipe(.655, .62, .885, .935);
      if (YELLOW.has(id)) wipe(.08, .07, .27, .25);
      // a drawing in thin pale lines gets darker lines: its darkest hundredth is made dark
      const hist = new Uint32Array(256); for (let y = 12; y < n - 12; y++) for (let x = 12; x < n - 12; x++) { const i = (y * n + x) * 3; hist[Math.floor(Math.min(T[i], T[i + 1], T[i + 2]) * 255)]++; }
      let d0 = 0, seen = 0; while (d0 < 255 && (seen += hist[d0]) < n * n * .01) d0++;
      const low0 = Math.min(.6, Math.max(0, d0 / 255 - .12)); if (low0 > .02) for (let i = 0; i < T.length; i++) T[i] = Math.max(0, 1 - (1 - T[i]) / (1 - low0));
      // the picture's own edge is no ink; then the drawing's box
      const e = Math.round(n * .045); let x0 = n, y0 = n, x1 = -1, y1 = -1;
      const row = new Uint16Array(n), col = new Uint16Array(n);
      for (let y = 0, i = 0; y < n; y++) for (let x = 0; x < n; x++, i++) {
        const b = Math.min(x, y, n - 1 - x, n - 1 - y);
        if (b < e * 2) { const k = Math.min(1, Math.max(0, (b - e * .7) / e)); for (let j = 0; j < 3; j++) T[i * 3 + j] = 1 - (1 - T[i * 3 + j]) * k; }
        for (let j = 0; j < 3; j++) { const t = T[i * 3 + j]; T[i * 3 + j] = t > .9 ? 1 : t * t * (3 - 2 * t) * .35 + t / .9 * .65; }     // paper grain goes, lines get a little crisper
        if (Math.min(T[i * 3], T[i * 3 + 1], T[i * 3 + 2]) < .72) { row[y]++; col[x]++; }
      }
      for (let k = 0; k < n; k++) { if (col[k] > 1) { x0 = Math.min(x0, k); x1 = Math.max(x1, k); } if (row[k] > 1) { y0 = Math.min(y0, k); y1 = Math.max(y1, k); } }
      if (x1 - x0 < n * .08 || y1 - y0 < n * .08) return null;
      x0 = Math.max(0, x0 - 5); y0 = Math.max(0, y0 - 5); x1 = Math.min(n, x1 + 6); y1 = Math.min(n, y1 + 6);
      // the box fills the whole texture (its form goes into the size on the body), a thin rim of paper around it
      const a = g.createImageData(n, n); for (let i = 0; i < n * n; i++) { for (let k = 0; k < 3; k++) a.data[i * 4 + k] = Math.sqrt(T[i * 3 + k]) * 255; a.data[i * 4 + 3] = 255; }
      g.putImageData(a, 0, 0);
      const o = new OffscreenCanvas(n, n), q = o.getContext('2d', {willReadFrequently: true}); q.fillStyle = '#fff'; q.fillRect(0, 0, n, n); q.imageSmoothingQuality = 'high';
      q.translate(0, n); q.scale(1, -1); q.drawImage(c, x0, y0, x1 - x0, y1 - y0, 3, 3, n - 6, n - 6);      // the texture's first row is its lowest
      const bytes = new Uint8Array(q.getImageData(0, 0, n, n).data.buffer);
      for (let k = 0; k < n; k++) for (const i of [k, (n - 1) * n + k, k * n, k * n + n - 1]) bytes.fill(255, i * 4, i * 4 + 4);
      return {bytes, w: x1 - x0, h: y1 - y0};
    })().catch(() => null);
    this.pics.set(id, job);
    return job;
  }

  // ---- put on, take off -------------------------------------------------------------------------------------------------------
  async set(who, list) {
    const run = ++this.run, want = [], used = {}, more = [];
    for (const x of list) { const s = this.slots(who, x.zone), k = used[x.zone] || 0, both = x.zone === 'legs' ? 2 : 1; if (k + both > s.length || want.length + both > MOST) { more.push(x.id); continue; } for (let j = 0; j < both; j++) want.push({id: x.id, zone: x.zone, at: s[k + j]}); used[x.zone] = k + both; }
    const pics = await Promise.all(want.map(x => this.pic(x.id)));
    if (run !== this.run) return null;                               // a newer pick is on its way
    const old = new Map(this.list.map(x => [x.key, x.k])), drawn = [], same = this.who === who, U = this.uniforms, n = SIZE * SIZE * 4;
    this.who = who; const next = [];
    want.forEach((x, i) => { const p = pics[i]; if (!p) { if (!more.includes(x.id)) more.push(x.id); return; } const key = x.id + '/' + x.at.point; next.push({...x, p, key, k: same && old.has(key) ? old.get(key) : 0}); if (!drawn.includes(x.id)) drawn.push(x.id); });
    next.forEach((x, i) => {
      const s = Math.min(x.at.w / x.p.w, x.at.h / x.p.h), w = x.p.w * s, h = x.p.h * s, a = x.at;
      U.inkC.value[i].set(...a.c, (w * w + h * h) * .34 + .12); U.inkU.value[i].set(...a.up, 1 / h); U.inkR.value[i].set(...a.right, 1 / w); U.inkZ.value[i].set(...a.n, a.R);
      if (this.list[i]?.id !== x.id) { this.tex.image.data.set(x.p.bytes, i * n); this.tex.addLayerUpdate?.(i); this.tex.needsUpdate = true; }
      U.inkK.value[i] = x.k;
    });
    U.inkN.value = next.length; this.list = next;
    return {drawn, more};
  }
  step(dt) {
    let moving = false;
    this.list.forEach((x, i) => { if (x.k >= .94) return; x.k = Math.min(.94, x.k + dt * 3.4); this.uniforms.inkK.value[i] = x.k; moving = true; });
    return moving;
  }
  spot(id) { const x = this.list.find(y => y.id === id); return x ? {point: x.at.point, side: x.at.side, out: x.at.n} : null; }
  dispose() { this.run++; this.tex.dispose(); this.list = []; this.pics.clear(); }
}
