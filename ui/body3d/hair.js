// Body Editor (Trial, 2026-12-16): hair, beards, brows and lashes as strands. Astra XO, GPL-3.0.
// Everything is grown here, on the figure's own head (core.js: MakeHuman CC0, reworked): no game file, no model of anyone else.
//
//   const maker = makeHair(THREE, data)
//   const h = await maker.buildAsync(who, 'hair' | 'beard' | 'brows' | 'lashes', {id, root: '#rrggbb', tip: '#rrggbb'})
//     grown in a worker (this same file): the page never waits. -> the result, null (bald, shaved off) or undefined (a newer
//     request for the same figure and kind came first). maker.build(...) does the same at once (blocks 50-300 ms).
//     Grown styles are kept: picking one again is instant. maker.prefetch(who, kind, ids), maker.warm(), maker.known(id).
//   result: {mesh, meshes, follow(shape), update(dt, t), recolor(root, tip), env(colour), dispose(), triangles, style, known, ms}
//   meshes are THREE.SkinnedMesh in the rest pose (decimetres), skinIndex/skinWeight in data.bones order: bind them to the
//   figure's skeleton. follow(shape) moves the hair with the body's sliders (a heavier back or bigger chest pushes hair out).
//   Dyed styles keep their own colours unless spec.ownColour is true. Only a style's own scalp design is compiled.
//
// How: a radial field of the head (rays from the skull's middle) for collisions and the scalp; the figure's own points
// (with normals) for neck, shoulders and back. Guide hairs grow step by step along a flow (parting, crown, gravity, gather
// points, curl), children follow their guide in clumps; tapered ribbons that face the camera, lit as hair (two shifted
// highlights along the strand). A scalp cap in the root colour hides skin where hair is dense and fades where it is shaved.
import {Shape, parse} from './core.js';
import {STYLES} from './hair-styles.js';

const PI = Math.PI, TAU = 2 * PI;
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const mix = (a, b, t) => a + (b - a) * t;
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
function rng(seed) { let a = seed >>> 0 || 1; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
// smooth value noise, -1..1
function hn(i, j, k) { let h = Math.imul(i, 374761393) + Math.imul(j, 668265263) + Math.imul(k, 2147483647) | 0; h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) & 0xffff) / 32767.5 - 1; }
function noise3(x, y, z) {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), u = x - i, v = y - j, w = z - k;
  const a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v), c = w * w * (3 - 2 * w);
  const x0 = mix(hn(i, j, k), hn(i + 1, j, k), a), x1 = mix(hn(i, j + 1, k), hn(i + 1, j + 1, k), a);
  const x2 = mix(hn(i, j, k + 1), hn(i + 1, j, k + 1), a), x3 = mix(hn(i, j + 1, k + 1), hn(i + 1, j + 1, k + 1), a);
  return mix(mix(x0, x1, b), mix(x2, x3, b), c);
}
const hyp = (a, b, c = 0) => Math.sqrt(a * a + b * b + c * c);          // Math.hypot is many times slower
const nrm = v => { const l = hyp(v[0], v[1], v[2]) || 1; v[0] /= l; v[1] /= l; v[2] /= l; return v; };
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const tang = (a, n) => { const d = dot(a, n); return [a[0] - n[0] * d, a[1] - n[1] * d, a[2] - n[2] * d]; };

// ------------------------------------------------------------------------------------------------ the head and body field
const NA = 144, NE = 72;
const LIMB = /^(lowerarm|hand|index|middle|ring|pinky|thumb|thigh|calf|foot|ball)/;
function makeField(data, who) {
  const sh = new Shape(data, who), n = sh.n, P = new Float32Array(sh.base), N = new Float32Array(sh.nor);
  const BO = data.bone, BW = data.bonew, names = data.bones, HEAD = names.indexOf('head'), NECK = names.indexOf('neck_01');
  const wh = new Float32Array(n), wn = new Float32Array(n), limb = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    let best = -1, bw = 0;
    for (let k = 0; k < 4; k++) { const b = BO[i * 4 + k], w = BW[i * 4 + k] / 255; if (b === HEAD) wh[i] += w; else if (b === NECK) wn[i] += w; if (w > bw) { bw = w; best = b; } }
    limb[i] = best >= 0 && LIMB.test(names[best]) ? 1 : 0;
  }
  const B = data.bodies[who], E = B.eye, eyeY = (E[0][1] + E[1][1]) / 2, top = B.mark.head, H = top - eyeY;
  let zF = -9, zB = 9, nose = [0, 0, -9], xMax = 0;
  for (let i = 0; i < n; i++) {
    if (wh[i] < 0.5) continue;
    const x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2];
    if (Math.abs(x) < 0.1 && Math.abs(y - (eyeY + 0.35 * H)) < 0.08) { zF = Math.max(zF, z); zB = Math.min(zB, z); }
    if (Math.abs(x) < 0.04 && z > nose[2]) nose = [x, y, z];
    if (x > xMax) xMax = x;
  }
  const C = [0, eyeY + 0.2 * H, (zF + zB) / 2];
  // the ear: the outermost points of the head between the eyes' height and the jaw
  let ear = [0, 0, 0], ne = 0, chinY = 99, jawZ = 0;
  for (let i = 0; i < n; i++) {
    if (wh[i] < 0.5) continue;
    const x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2];
    if (x > xMax - 0.1 && y > eyeY - 0.6 * H && y < eyeY + 0.3 * H) { ear[0] += x; ear[1] += y; ear[2] += z; ne++; }
    if (Math.abs(x) < 0.05 && z > C[2] + 0.5 && y < nose[1] && y < chinY) chinY = y;
  }
  ear = ear.map(v => v / (ne || 1));
  const mouthY = nose[1] - 0.42 * (nose[1] - chinY);
  for (let i = 0; i < n; i++) if (Math.abs(P[i * 3]) < 0.04 && Math.abs(P[i * 3 + 1] - mouthY) < 0.05) jawZ = Math.max(jawZ, P[i * 3 + 2]);
  // shoulders: the highest body points above the collar bones' ends
  let shoulderY = -99;
  for (let i = 0; i < n; i++) { const x = Math.abs(P[i * 3]); if (x > 1.0 && x < 1.5 && Math.abs(P[i * 3 + 2]) < 0.6 && !limb[i]) shoulderY = Math.max(shoulderY, P[i * 3 + 1]); }

  // radial field: for each direction from C, the outermost crossing of the head and neck surface
  const R = new Float32Array(NA * NE), tri = data.tri, d = [0, 0, 0];
  const dirOf = (i, j, o) => { const ph = -PI + (i + 0.5) * TAU / NA, th = (j + 0.5) * PI / NE; o[0] = Math.sin(th) * Math.sin(ph); o[1] = Math.cos(th); o[2] = Math.sin(th) * Math.cos(ph); return o; };
  const angOf = (x, y, z) => { const r = hyp(x, y, z) || 1; return [Math.atan2(x, z), Math.acos(clamp(y / r, -1, 1))]; };
  for (let t = 0; t < tri.length; t += 3) {
    const a = tri[t], b = tri[t + 1], c = tri[t + 2];
    if (wh[a] + wn[a] < 0.5 || wh[b] + wn[b] < 0.5 || wh[c] + wn[c] < 0.5) continue;
    const A = [P[a * 3] - C[0], P[a * 3 + 1] - C[1], P[a * 3 + 2] - C[2]], Bv = [P[b * 3] - C[0], P[b * 3 + 1] - C[1], P[b * 3 + 2] - C[2]], Cv = [P[c * 3] - C[0], P[c * 3 + 1] - C[1], P[c * 3 + 2] - C[2]];
    const ga = angOf(...A), gb = angOf(...Bv), gc = angOf(...Cv);
    let p0 = Math.min(ga[0], gb[0], gc[0]), p1 = Math.max(ga[0], gb[0], gc[0]);
    if (p1 - p0 > PI) { const f = v => v < 0 ? v + TAU : v; p0 = Math.min(f(ga[0]), f(gb[0]), f(gc[0])); p1 = Math.max(f(ga[0]), f(gb[0]), f(gc[0])); }
    const t0 = Math.min(ga[1], gb[1], gc[1]), t1 = Math.max(ga[1], gb[1], gc[1]);
    const i0 = Math.floor((p0 + PI) / TAU * NA - 0.5) - 1, i1 = Math.ceil((p1 + PI) / TAU * NA - 0.5) + 1;
    const j0 = Math.max(0, Math.floor(t0 / PI * NE - 0.5) - 1), j1 = Math.min(NE - 1, Math.ceil(t1 / PI * NE - 0.5) + 1);
    const e1 = [Bv[0] - A[0], Bv[1] - A[1], Bv[2] - A[2]], e2 = [Cv[0] - A[0], Cv[1] - A[1], Cv[2] - A[2]];
    for (let ii = i0; ii <= i1; ii++) {
      const i = ((ii % NA) + NA) % NA;
      for (let j = j0; j <= j1; j++) {
        dirOf(i, j, d);
        const pv = cross(d, e2), det = dot(e1, pv);
        if (Math.abs(det) < 1e-9) continue;
        const inv = 1 / det, tv = [-A[0], -A[1], -A[2]], u = dot(tv, pv) * inv;
        if (u < -1e-4 || u > 1 + 1e-4) continue;
        const q = cross(tv, e1), v = dot(d, q) * inv;
        if (v < -1e-4 || u + v > 1 + 1e-4) continue;
        const tt = dot(e2, q) * inv;
        if (tt > 0 && tt > R[j * NA + i]) R[j * NA + i] = tt;
      }
    }
  }
  for (let pass = 0; pass < 6; pass++) {                       // close the holes (eyes, mouth) from their neighbours
    for (let j = 0; j < NE * 0.72; j++) for (let i = 0; i < NA; i++) {
      if (R[j * NA + i]) continue;
      let s = 0, c = 0;
      for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const jj = j + dj; if (jj < 0 || jj >= NE) continue; const v = R[jj * NA + (i + di + NA) % NA]; if (v) { s += v; c++; } }
      if (c) R[j * NA + i] = -s / c;
    }
    for (let k = 0; k < R.length; k++) if (R[k] < 0) R[k] = -R[k];
  }
  function rad(ux, uy, uz) {
    const fi = (Math.atan2(ux, uz) + PI) / TAU * NA - 0.5, fj = Math.acos(clamp(uy, -1, 1)) / PI * NE - 0.5;
    const i0 = Math.floor(fi), j0 = clamp(Math.floor(fj), 0, NE - 2), a = fi - i0, b = clamp(fj - j0), ia = ((i0 % NA) + NA) % NA, ib = (ia + 1) % NA;
    return mix(mix(R[j0 * NA + ia], R[j0 * NA + ib], a), mix(R[(j0 + 1) * NA + ia], R[(j0 + 1) * NA + ib], a), b);
  }

  // the figure's points for neck, shoulders, chest and back: a grid of cells for the nearest point
  const yLow = B.mark.waist - 1.2, cs = 0.2, X0 = -7, Z0 = -4, nx = Math.ceil(14 / cs), ny = Math.ceil((top + 1 - yLow) / cs), nz = Math.ceil(8 / cs);
  const cell = (x, y, z) => { const i = Math.floor((x - X0) / cs), j = Math.floor((y - yLow) / cs), k = Math.floor((z - Z0) / cs); return i < 0 || j < 0 || k < 0 || i >= nx || j >= ny || k >= nz ? -1 : (j * nz + k) * nx + i; };
  const start = new Int32Array(nx * ny * nz + 1), list = [];
  for (let i = 0; i < n; i++) { if (limb[i] || P[i * 3 + 1] < yLow) continue; const c = cell(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]); if (c >= 0) { start[c + 1]++; list.push(i); } }
  for (let c = 0; c < nx * ny * nz; c++) start[c + 1] += start[c];
  const items = new Int32Array(list.length), fill = start.slice(0, -1);
  for (const i of list) items[fill[cell(P[i * 3], P[i * 3 + 1], P[i * 3 + 2])]++] = i;
  // nearest of the figure's points to (x, y, z), leaving out the head (the radial field does it better). Answers are kept
  // per small cell (4 mm): strands that follow each other ask about the same places again and again.
  const memo = new Map(), mc = 0.04, mnx = Math.ceil(14 / mc), mnz = Math.ceil(8 / mc);
  function nearest(x, y, z, skipHead = true) {
    if (!skipHead) return nearest0(x, y, z, false);
    const i = Math.floor((x - X0) / mc), j = Math.floor((y - yLow) / mc), k = Math.floor((z - Z0) / mc);
    if (i < 0 || j < 0 || k < 0 || i >= mnx || k >= mnz) return -1;
    const key = (j * mnz + k) * mnx + i;
    let v = memo.get(key);
    if (v === undefined) { v = nearest0(X0 + (i + 0.5) * mc, yLow + (j + 0.5) * mc, Z0 + (k + 0.5) * mc, true); memo.set(key, v); }
    return v;
  }
  function nearest0(x, y, z, skipHead, R = 1) {
    const i0 = Math.floor((x - X0) / cs), j0 = Math.floor((y - yLow) / cs), k0 = Math.floor((z - Z0) / cs);
    let best = -1, bd = 1e9;
    for (let j = j0 - R; j <= j0 + R; j++) { if (j < 0 || j >= ny) continue;
      for (let k = k0 - R; k <= k0 + R; k++) { if (k < 0 || k >= nz) continue;
        for (let i = i0 - R; i <= i0 + R; i++) { if (i < 0 || i >= nx) continue;
          const c = (j * nz + k) * nx + i;
          for (let q = start[c]; q < start[c + 1]; q++) { const v = items[q]; if (skipHead && wh[v] > 0.6) continue; const dx = P[v * 3] - x, dy = P[v * 3 + 1] - y, dz = P[v * 3 + 2] - z, dd = dx * dx + dy * dy + dz * dz; if (dd < bd) { bd = dd; best = v; } }
        } } }
    return best;
  }
  const nearestFar = (x, y, z) => nearest0(x, y, z, true, 3);
  return {who, data, P, N, n, wh, wn, limb, C, eyeY, top, H, nose, ear, chinY, mouthY, jawZ, shoulderY, rad, nearest, nearestFar, eye: E, mark: B.mark, HEAD, NECK,
    azEar: Math.atan2(ear[0] - C[0], ear[2] - C[2]) * 180 / PI, scale: H / 1.14};
}

// where on the scalp: az (degrees, 0 front, + the figure's left), yrel (0 at the eyes, 1 at the top of the head)
function scalpPoint(F, u) { const r = F.rad(u[0], u[1], u[2]); return [F.C[0] + u[0] * r, F.C[1] + u[1] * r, F.C[2] + u[2] * r]; }
const LINE = {    // the hairline: yrel above which hair grows, by |az| relative to the ear's az (e = azEar)
  lucia: [[0, .6], [20, .59], [38, .53], [50, .4], [58, .12], [64, -.1], [70, -.18], [-10, -.12], [-5, .14], [0, .2], [12, .2], [20, .02], [30, -.3], [50, -.62], [70, -.74], [80, -.76]],
  jason: [[0, .64], [18, .63], [34, .6], [46, .46], [56, .16], [62, -.12], [70, -.24], [-10, -.2], [-5, .12], [0, .18], [12, .18], [20, 0], [30, -.32], [50, -.66], [70, -.8], [80, -.82]],
};
function hairline(F, az) {
  const a = Math.abs(az), e = F.azEar, T = LINE[F.who] || LINE.lucia;
  const xs = T.map(([x], k) => k < 7 ? x : e + x);
  if (a <= xs[0]) return T[0][1];
  for (let k = 1; k < T.length; k++) if (a <= xs[k]) { const t = (a - xs[k - 1]) / (xs[k] - xs[k - 1] || 1); return mix(T[k - 1][1], T[k][1], t); }
  return T[T.length - 1][1];
}

// ------------------------------------------------------------------------------------------------ strands
// A guide: points (rest pose) and, per point, the bones it follows and the body point it moves with (follow).
class Strands {
  constructor(F, r) { this.F = F; this.r = r; this.guides = []; this.strands = []; this.time = {}; }
  guide(pts) { const g = {P: pts, n: pts.length / 3, id: this.guides.length}; this.guides.push(g); return g; }
  // kind: 0 hair, 1 braid/rope, 2 coil, 3 band; w: root width, tipW: tip width (dm); ao: 0..1
  add(g, pts, o) { this.strands.push({g, P: pts, w: o.w, tw: o.tw ?? o.w * 0.25, kind: o.kind || 0, seed: o.seed ?? this.r(), ao: o.ao ?? 1, rootW: o.rootW ?? 0.55, len: o.len || 0}); }
}

// grow one guide from a root along a flow; returns Float32Array of points
const TMP = new Float32Array(3 * 600);
const GP = [0, 0, 0], GU = [0, 0, 0], GW = [0, 0, 0];
let LASTR = 0;
function grow(F, root, dir0, o) {
  const C = F.C, h = o.step, maxN = Math.min(598, Math.ceil(o.len / h) + 1), a = o.bend ?? 0.3, flow = o.flow, off = o.off, body = o.body ?? true, bo = o.bodyOff ?? 0.03, hug = o.hug || 0;
  const p = GP, u = GU, want = GW;
  p[0] = root[0]; p[1] = root[1]; p[2] = root[2];
  let dx = dir0[0], dy = dir0[1], dz = dir0[2], l = hyp(dx, dy, dz) || 1; dx /= l; dy /= l; dz /= l;
  let n = 1, walked = 0;
  TMP[0] = p[0]; TMP[1] = p[1]; TMP[2] = p[2];
  for (let i = 1; i < maxN; i++) {
    const s = walked / o.len;
    u[0] = p[0] - C[0]; u[1] = p[1] - C[1]; u[2] = p[2] - C[2]; l = hyp(u[0], u[1], u[2]) || 1; u[0] /= l; u[1] /= l; u[2] /= l;
    flow(p, u, s, want);                                         // the wanted direction (not normalised)
    dx = mix(dx, want[0], a); dy = mix(dy, want[1], a); dz = mix(dz, want[2], a); l = hyp(dx, dy, dz) || 1; dx /= l; dy /= l; dz /= l;
    if (hug && walked > 0.03) {                                   // lying hair follows the head's curve instead of flying off it
      const rr = hyp(p[0] - C[0], p[1] - C[1], p[2] - C[2]), R = LASTR;
      const du = dx * u[0] + dy * u[1] + dz * u[2];
      if (R && rr < R + off(s) + 0.04 && du > 0) { dx -= u[0] * du * hug; dy -= u[1] * du * hug; dz -= u[2] * du * hug; l = hyp(dx, dy, dz) || 1; dx /= l; dy /= l; dz /= l; }
    }
    p[0] += dx * h; p[1] += dy * h; p[2] += dz * h;
    collide(F, p, off(s), body, bo);
    if (o.guard) o.guard(p);
    walked += h;
    TMP[n * 3] = p[0]; TMP[n * 3 + 1] = p[1]; TMP[n * 3 + 2] = p[2]; n++;
    if (o.stop && o.stop(p, s)) break;
    if (o.reachY != null && p[1] < o.reachY) break;
  }
  return TMP.slice(0, n * 3);
}
// pushes p out of the head (radial field + off) and out of the body (nearest point along its normal + bodyOff)
function collide(F, p, off, body = true, bodyOff = 0.03) {
  const C = F.C, vx = p[0] - C[0], vy = p[1] - C[1], vz = p[2] - C[2], r = hyp(vx, vy, vz) || 1e-6;
  const R = F.rad(vx / r, vy / r, vz / r);
  LASTR = R;
  let hit = false;
  if (R > 0 && r < R + off) { const k = (R + off) / r; p[0] = C[0] + vx * k; p[1] = C[1] + vy * k; p[2] = C[2] + vz * k; hit = true; }
  if (body && p[1] < F.chinY + 0.3) {
    const v = F.nearest(p[0], p[1], p[2]);
    if (v >= 0) {
      const P = F.P, N = F.N, dx = p[0] - P[v * 3], dy = p[1] - P[v * 3 + 1], dz = p[2] - P[v * 3 + 2], dd = dx * N[v * 3] + dy * N[v * 3 + 1] + dz * N[v * 3 + 2];
      if (dd < bodyOff) { const k = bodyOff - dd; p[0] += N[v * 3] * k; p[1] += N[v * 3 + 1] * k; p[2] += N[v * 3 + 2] * k; hit = true; }
    }
  }
  return hit;
}
// resample a polyline to k points evenly along its length
function resample(pts, k) {
  const n = pts.length / 3, L = new Float32Array(n);
  for (let i = 1; i < n; i++) L[i] = L[i - 1] + hyp(pts[i * 3] - pts[i * 3 - 3], pts[i * 3 + 1] - pts[i * 3 - 2], pts[i * 3 + 2] - pts[i * 3 - 1]);
  const out = new Float32Array(k * 3), tot = L[n - 1] || 1e-6;
  let j = 0;
  for (let i = 0; i < k; i++) {
    const t = tot * i / (k - 1);
    while (j < n - 2 && L[j + 1] < t) j++;
    const a = clamp((t - L[j]) / ((L[j + 1] - L[j]) || 1e-6));
    for (let c = 0; c < 3; c++) out[i * 3 + c] = mix(pts[j * 3 + c], pts[Math.min(n - 1, j + 1) * 3 + c], a);
  }
  return out;
}
// fewer points where a line is straight: a point is kept when leaving it out moves the line more than tol (Douglas-Peucker),
// and no piece is longer than maxL
function simplify(pts, tol, maxL) {
  const n = pts.length / 3, keep = new Uint8Array(n); keep[0] = keep[n - 1] = 1;
  const stack = [[0, n - 1]];
  while (stack.length) {
    const [a, b] = stack.pop(); if (b - a < 2) continue;
    const ax = pts[a * 3], ay = pts[a * 3 + 1], az = pts[a * 3 + 2], dx = pts[b * 3] - ax, dy = pts[b * 3 + 1] - ay, dz = pts[b * 3 + 2] - az, dl = dx * dx + dy * dy + dz * dz || 1e-9;
    let worst = -1, wd = 0;
    for (let i = a + 1; i < b; i++) {
      const px = pts[i * 3] - ax, py = pts[i * 3 + 1] - ay, pz = pts[i * 3 + 2] - az, t = (px * dx + py * dy + pz * dz) / dl;
      const ex = px - dx * t, ey = py - dy * t, ez = pz - dz * t, d = ex * ex + ey * ey + ez * ez;
      if (d > wd) { wd = d; worst = i; }
    }
    if (wd > tol * tol || dl > maxL * maxL) { const m = wd > tol * tol ? worst : (a + b) >> 1; keep[m] = 1; stack.push([a, m], [m, b]); }
  }
  let k = 0; for (let i = 0; i < n; i++) k += keep[i];
  const out = new Float32Array(k * 3); let j = 0;
  for (let i = 0; i < n; i++) if (keep[i]) { out[j++] = pts[i * 3]; out[j++] = pts[i * 3 + 1]; out[j++] = pts[i * 3 + 2]; }
  return out;
}
const lengthOf = pts => { let s = 0; for (let i = 3; i < pts.length; i += 3) s += hyp(pts[i] - pts[i - 3], pts[i + 1] - pts[i - 2], pts[i + 2] - pts[i - 1]); return s; };
// frames along a polyline (parallel transport); first normal leans to `up`
function frames(pts, up) {
  const k = pts.length / 3, T = new Float32Array(k * 3), Nn = new Float32Array(k * 3), Bn = new Float32Array(k * 3);
  for (let i = 0; i < k; i++) {
    const a = Math.max(0, i - 1), b = Math.min(k - 1, i + 1), t = nrm([pts[b * 3] - pts[a * 3], pts[b * 3 + 1] - pts[a * 3 + 1], pts[b * 3 + 2] - pts[a * 3 + 2]]);
    T.set(t, i * 3);
  }
  let nn = nrm(tang(up, [T[0], T[1], T[2]]));
  if (!isFinite(nn[0]) || hyp(...tang(up, [T[0], T[1], T[2]])) < 1e-4) nn = nrm(tang([1, 0, 0], [T[0], T[1], T[2]]));
  for (let i = 0; i < k; i++) {
    const t = [T[i * 3], T[i * 3 + 1], T[i * 3 + 2]];
    nn = nrm(tang(nn, t));
    const b = cross(t, nn);
    Nn.set(nn, i * 3); Bn.set(b, i * 3);
  }
  return {T, N: Nn, B: Bn};
}

// ------------------------------------------------------------------------------------------------ styles: numbers to growth
const REACH = {ear: 'ear', chin: 'chin', neck: 'neck', shoulder: 'shoulder', chest: 'chest', midback: 'midback', waist: 'waist'};
function reachY(F, w) {
  const m = F.mark;
  switch (w) {
    case 'ear': return F.ear[1] - 0.25 * F.scale;
    case 'chin': return F.chinY - 0.05;
    case 'neck': return mix(F.chinY, F.shoulderY, 0.6);
    case 'shoulder': return F.shoulderY - 0.25;
    case 'chest': return m.tip[1] + 0.1;
    case 'midback': return mix(m.under, m.waist, 0.45);
    case 'waist': return m.waist;
    default: return null;
  }
}
// the part line on the unit sphere around C: from the front hairline at az to the crown
function partLine(F, part) {
  const az = {none: 0, middle: 0, left: 24, right: -24, deepleft: 42, deepright: -42}[part] ?? 0;
  const ph = az * PI / 180, th = 0.62;                             // front: about 36 degrees from the top
  const front = nrm([Math.sin(th) * Math.sin(ph), Math.cos(th), Math.sin(th) * Math.cos(ph)]);
  const crown = nrm([0, Math.cos(0.75), -Math.sin(0.75)]);
  const pts = [];
  for (let i = 0; i <= 16; i++) { const t = i / 16; pts.push(nrm([mix(front[0], crown[0] * 0.6 + front[0] * 0.4, t), mix(front[1], crown[1], t * t * 0.4 + t * 0.2 + 0.0) + 0.25 * Math.sin(PI * t), mix(front[2], crown[2], t)])); }
  return {pts, front, crown, az, none: part === 'none' || !part};
}
function awayFromPart(pl, u, out) {
  let best = 0, bd = -2;
  const L = pl.none ? [pl.crown] : pl.pts;
  for (let i = 0; i < L.length; i++) { const d = dot(L[i], u); if (d > bd) { bd = d; best = i; } }
  const q = L[best], a = tang([u[0] - q[0], u[1] - q[1], u[2] - q[2]], u);
  const l = hyp(...a);
  if (l < 1e-4) { out[0] = 0; out[1] = 0; out[2] = -1; return out; }
  out[0] = a[0] / l; out[1] = a[1] / l; out[2] = a[2] / l;
  return out;
}

// the style record (hair-styles.js) made complete, lengths in decimetres
function prep(st, who) {
  const s = Object.assign({family: 'crew', top: 3, sides: 2, back: 2, reach: null, fringe: 'none', part: 'none', flow: 'down', curl: 0, volume: 0.4, fade: 0, neat: 0.5, gather: null, rows: null, strands: null, design: null}, st);
  s.top /= 10; s.sides /= 10; s.back /= 10;
  if (s.gather) s.gather = Object.assign({type: 'pony', at: 'mid', length: 25, loose: 0}, s.gather);
  return s;
}

// ------------------------------------------------------------------------------------------------ the builders
function scalpHair(S, F, st, opts = {}) {
  const r = S.r, C = F.C, Hn = F.H;
  const avg = Math.max(st.top, st.sides, st.back);
  const long = st.reach && st.reach !== 'ear' ? 1 : 0;
  const rY = st.reach ? reachY(F, st.reach) : null;
  const shortStyle = !long && avg < 0.75 && !st.spiky, short = shortStyle;
  // how many strands and how fine
  const nStr = opts.count || (avg < 0.15 ? 8500 : short ? (st.curl > 0.3 ? 7000 : 10000) : long ? 3900 : 6000);
  const perGuide = st.spiky ? 9 : 7;
  const width = opts.width || (avg < 0.15 ? 0.013 : short ? (st.curl > 0.3 ? 0.02 : 0.016) : long ? 0.03 : 0.026);
  const pl = partLine(F, st.part), down = [0, -1, 0];
  const maxFloat = S.maxFloat = 0.07 + 0.16 * st.volume + (st.flow === 'messy' ? 0.1 : 0) + st.curl * 0.15;
  const G = opts.gatherAt || null;                                // gather point (pony, bun ...): strands go there (or opts.gatherFor(root))
  // roots: an even spread over the sphere, kept where the scalp has hair
  const roots = [], ga = PI * (3 - Math.sqrt(5)), M = Math.round(nStr / 0.42);
  for (let i = 0; i < M; i++) {
    const y = 1 - 2 * (i + 0.5) / M, rr = Math.sqrt(1 - y * y), ph = i * ga;
    const u = nrm([rr * Math.sin(ph) + (r() - 0.5) * 0.012, y + (r() - 0.5) * 0.012, rr * Math.cos(ph) + (r() - 0.5) * 0.012]);
    if (u[1] < -0.75) continue;
    const Sp = scalpPoint(F, u), az = Math.atan2(u[0], u[2]) * 180 / PI, yrel = (Sp[1] - F.eyeY) / Hn, hl = hairline(F, az);
    let m = sstep(hl - 0.02, hl + 0.09, yrel);
    if (opts.mask) m *= opts.mask(u, az, yrel, hl);
    if (m <= 0.02 || r() > m) continue;
    roots.push({u, S: Sp, az, yrel, hl, m});
  }
  // each root's class, fixed before any guide is chosen: 0 lying or hanging hair, 1 fringe, 2 loose (out of a gathered style),
  // 3 gathered. A child only follows a guide of its own class: a fringe hair never follows a long guide over the face.
  const gatherStyle = !!(G || opts.gatherFor);
  for (const R0 of roots) {
    const front = R0.u[2] > 0.25 && Math.abs(R0.az) < 55 && R0.yrel < R0.hl + 0.32;
    R0.fr = st.fringe !== 'none' && front && !opts.noFringe ? st.fringe : null;
    R0.free = gatherStyle && !R0.fr && !!(opts.loose && opts.loose(R0));
    R0.cls = R0.fr ? 1 : R0.free ? 2 : gatherStyle ? 3 : 0;
    if (!shortStyle && R0.cls === 0 && st.fade) {                 // faded sides and back of a longer style: grown hair by hair (no lace of clumps)
      const sideW = sstep(0.42, 0.85, Math.abs(R0.u[0])), backW = sstep(0.0, -0.6, R0.u[2]) * (1 - sstep(0.5, 0.85, R0.u[1])), wS = sideW * (1 - 0.5 * backW), wT = Math.max(0, 1 - wS - backW);
      let L = (st.top * wT + st.sides * wS + st.back * backW) / (wT + wS + backW || 1);
      const fl = st.fadeLine ?? 0.3; L *= mix(1, st.fadeMin ?? 0.06, st.fade * (1 - sstep(fl, fl + 0.25, R0.yrel)) * (1 - wT * 0.7));
      if (opts.lenFn) L = opts.lenFn(R0, L);
      R0.solo = L < 0.28;
    }
  }
  const faceX = y => F.ear[0] * mix(0.62, 0.9, sstep(F.chinY, F.eyeY, y));
  // keeps hanging hair off the face: below the eyes and in front of the ears it slides out to the face's side
  const guard = (p) => {
    if (p[1] > F.eyeY + 0.05 || p[1] < F.chinY - 0.6 || p[2] < F.C[2] + 0.05) return;
    const xf = faceX(p[1]) * sstep(F.C[2] + 0.05, F.C[2] + 0.35, p[2]), ax = Math.abs(p[0]);
    if (ax < xf) p[0] = (p[0] >= 0 ? 1 : -1) * xf;
  };
  // one root's path
  function plan(R0, asGuide) {
    const short = shortStyle || R0.solo;                          // short hair (or a faded part of a longer style): its own hair, no clumps
    const u = R0.u, Sp = R0.S;
    const sideW = sstep(0.42, 0.85, Math.abs(u[0])), backW = sstep(0.0, -0.6, u[2]) * (1 - sstep(0.5, 0.85, u[1]));
    const wS = sideW * (1 - 0.5 * backW), wB = backW, wT = Math.max(0, 1 - wS - wB);
    let L = (st.top * wT + st.sides * wS + st.back * wB) / (wT + wS + wB);
    const fl = st.fadeLine ?? 0.3, lower = 1 - sstep(fl, fl + 0.25, R0.yrel);
    if (st.fade) L *= mix(1, st.fadeMin ?? 0.06, st.fade * lower * (1 - wT * 0.7));
    if (opts.lenFn) L = opts.lenFn(R0, L);
    L *= 0.9 + 0.2 * r();
    const fr = R0.fr;
    const Gt = opts.gatherFor ? opts.gatherFor(R0) : G;
    const gathered = R0.cls === 3;
    const framing = R0.free && opts.frame;                         // a loose piece by the face: short, down the side of the face
    if (framing) L = Math.min(L, opts.frame) * (0.75 + 0.35 * r());
    const layer = r(), vol = st.volume, neat = st.neat;
    // layers stand off the scalp by the style's volume: swept-back hair has body (1-2 cm), not a painted helmet
    const body = !short && st.flow === 'back' && L > 0.6 ? 1.5 : 1;
    const rise = short || gathered ? 0 : vol * 0.09;                // hair has body from the root on: not painted on the skull
    const off = s => 0.005 + rise * sstep(0, 0.12, s * L) + layer * (0.015 + vol * (short ? 0.05 : 0.16) * body) * clamp(s * 4) + (st.offAdd || 0);
    let lift = (short ? (0.12 + 0.35 * vol) * (1 - 0.5 * neat) : (L < 1 ? 0.2 + 0.5 * (1 - L) : 0.06 + 0.1 * vol)) * (body > 1 ? 1.6 : 1);
    if (fr) lift *= 0.5;
    const upFlow = st.flow === 'up' && L < 1.0 && (st.family === 'buzz' || st.family === 'crew' || st.family === 'spiky' || u[1] > 0.35 + 0.25 * (st.fade || 0));
    const isUp = upFlow || !!(opts.up && opts.up(R0));
    if (isUp) lift = opts.upLift ?? 1.6;
    if (gathered) lift = 0.05;
    const grav = gathered ? 0 : clamp((L - 0.35) / 1.2) * (st.flow === 'up' ? 0.3 : 1);
    const nAmp = (1 - neat) * (short ? 0.5 : 0.9) + (st.flow === 'messy' ? 0.8 : 0);
    const seed = r() * 100, nseed = 17.3 + r() * 0.6;
    let stopY = long && !fr && !framing ? rY - (r() * 0.25 * (st.layers ?? 0.5)) : null;
    if (fr === 'blunt' || fr === 'wispy' || fr === 'messy') stopY = F.eyeY + (st.fringeY ?? 0.2) * F.scale + (fr === 'blunt' ? 0 : r() * 0.1);
    // a fringe is never longer than the forehead and a little more (blunt, wispy, messy: cut at the brows; side and
    // curtain: they reach the cheekbone and join the side hair; up: a short lift)
    const frLen = fr === 'side' || fr === 'curtain' ? (long ? L : Math.min(L, 1.6)) : fr ? Math.min(clamp(L * 1.5, 0.3, 2.5), 1.25) : 0;
    const len = gathered ? hyp(Gt[0] - Sp[0], Gt[1] - Sp[1], Gt[2] - Sp[2]) * 1.6 + 0.1 : fr ? frLen : (stopY != null ? (L >= 2.5 ? 9 : L * 1.25) : L);
    const sx = u[0] >= 0 ? 1 : -1;
    const flow = (p, uu, s, out) => {
      let c = [0, 0, 0];
      if (gathered) { c = nrm([Gt[0] - p[0], Gt[1] - p[1], Gt[2] - p[2]]); }
      else if (framing) c = nrm(tang([sx * 0.45, -1, -0.3], uu));
      else if (fr) {
        const side = st.part === 'left' || st.part === 'deepleft' ? -1 : st.part === 'right' || st.part === 'deepright' ? 1 : (u[0] >= 0 ? 1 : -1);
        // the fringe lies on the forehead: across it (side), parted to both sides (curtain) or straight down (blunt)
        if (fr === 'side') c = nrm(tang([side * 0.9, -0.55 - s * 0.6, 0.15], uu));
        else if (fr === 'curtain') c = nrm(tang([Math.sign(u[0] || 1) * 0.75, -0.8, 0.1], uu));
        else if (fr === 'up') c = nrm([uu[0] * 0.8, uu[1] * 0.8 + 0.5, uu[2] * 0.8 - 0.35]);
        else c = nrm(tang([u[0] * 0.2, -1, 0.15], uu));
      } else if (opts.comb && opts.comb(R0, p, uu, s, c)) {
      } else switch (st.flow) {
        // swept back: over the crown and behind the ears, then down; the sides keep to their side (no tail at the nape)
        case 'back': { const side = (u[0] * 0.6 + uu[0] * 0.5) * (1 - sstep(-0.1, -0.55, uu[2])); c = nrm(tang([side, -0.1 - 0.9 * s, -1 + 0.5 * s], uu)); break; }
        case 'forward': c = nrm(tang([u[0] * 0.3, -0.25, 1], uu)); break;
        case 'up': c = upFlow ? nrm([uu[0], uu[1] * 0.7 + 0.35, uu[2] - 0.45]) : nrm(tang([u[0] * 0.15, 0.05, -1], uu)); break;
        case 'left': case 'right': { const sd = st.flow === 'left' ? 1 : -1; c = nrm(tang([sd, -0.25, 0.35], uu)); break; }
        default: {
          if (pl.none && !long && !R0.free) { awayFromPart(pl, uu, c); break; }   // short hair with no part: a whorl from the crown
          const px = Math.sin(pl.az * PI / 180) * Math.max(0, uu[2]) * 1.1, sg = (uu[0] - px) >= 0 ? 1 : -1;
          const fw = sstep(0.15, 0.75, uu[2]), bw = sstep(0.05, -0.3, uu[2]);
          c = nrm(tang([sg * (1 - bw), -0.9, -0.2 - 1.3 * fw], uu));
        }
      }
      if (st.tuck && Math.abs(uu[0]) > 0.55 && p[1] < F.eyeY + 0.35 && p[1] > F.ear[1] - 0.5) c[2] -= 0.9 * st.tuck;
      const walked = s * len, cw = gathered ? 1 : 1 - (1 - 0.35 * neat) * sstep(0.15, 0.9, walked);
      const g = grav * sstep(0.0, 0.45, s) * (fr ? 0.6 : 1), lf = lift * Math.pow(1 - s, 1.5), nz = nAmp * (short ? 0.6 : 0.3), k = short ? 5 : 0.9;
      out[0] = c[0] * cw + down[0] * g * 2 + uu[0] * lf + nz * noise3(p[0] * k + nseed, p[1] * k, p[2] * k);
      out[1] = c[1] * cw + down[1] * g * 2 + uu[1] * lf + nz * noise3(p[0] * k, p[1] * k + nseed, p[2] * k);
      out[2] = c[2] * cw + down[2] * g * 2 + uu[2] * lf + nz * noise3(p[0] * k, p[1] * k, p[2] * k + nseed);
      if (st.tipIn && s > 0.7) { const w = (s - 0.7) * 6 * st.tipIn; out[0] -= p[0] * w; out[2] -= (p[2] - C[2] + 0.2) * w; }
    };
    const t0 = [0, 0, 0]; flow(Sp, u, 0, t0); nrm(t0);
    const dir0 = [t0[0] + u[0] * (0.3 + lift), t0[1] + u[1] * (0.3 + lift), t0[2] + u[2] * (0.3 + lift)];
    const stepL = clamp(len / (short ? 6 : 12), 0.006, gathered ? 0.04 : 0.05);
    const tieR = Gt ? (opts.tieR || 0.12) : 0;
    const pts = grow(F, [Sp[0] + u[0] * 0.003, Sp[1] + u[1] * 0.003, Sp[2] + u[2] * 0.003], dir0, {
      step: stepL, len: Math.max(len, 0.02), flow, off: gathered ? (s => 0.008 + layer * 0.03) : off, hug: short || lift > 0.6 ? 0 : 0.85, bend: gathered ? 0.5 : (short ? 0.4 : L < 0.6 ? 0.35 : 0.22),
      reachY: stopY, guard: gathered ? null : guard, stop: gathered ? (p => hyp(p[0] - Gt[0], p[1] - Gt[1], p[2] - Gt[2]) < tieR * (0.6 + 0.4 * layer)) : opts.stop ? (p => opts.stop(p, R0)) : null,
    });
    const glen = lengthOf(pts);
    if (glen < 0.004) return null;
    if (!gathered && !isUp && !st.spiky && !floatOK(F, pts, maxFloat)) return null;   // a stray loop off the scalp
    const wl = st.curl < 0.6 ? mix(1.4, 0.55, st.curl / 0.6) : mix(0.45, 0.16, (st.curl - 0.6) / 0.4), segL = st.curl > 0.05 ? Math.min(0.1, wl / 9) : (long ? 0.1 : short ? 0.03 : 0.045);
    const K = gathered ? clamp(Math.round(glen / 0.06) + 2, 3, 10) : clamp(Math.round(glen / segL) + 2, 2, short ? 7 : st.curl > 0.05 ? 64 : long ? 20 : 14);
    // straight hair: points only where it bends (the hanging part needs few), so more hairs fit in the same triangles
    let gp = !gathered && !(st.curl > 0.05) && !short && glen > 0.6 ? simplify(pts, 0.004, 0.3) : resample(pts, K);
    let curl = null;
    if (st.curl > 0.05 && !gathered && glen > 0.12) {          // hair under about 1 cm (faded sides) stays straight: no specks
      if (short) { gp = curlify(F, gp, st.curl, seed, glen, true, null, 1, glen * 0.18 * sstep(0.12, 0.4, glen)); for (let i = 3; i < gp.length; i += 3) { const q = [gp[i], gp[i + 1], gp[i + 2]]; guard(q); gp[i] = q[0]; } }
      else curl = curlSpec(st.curl * (framing ? 0.4 : 1), noise3(Sp[0] * 0.55 + 5.1, Sp[1] * 0.55, Sp[2] * 0.55) * PI * 1.1 + r() * 0.8, framing ? 1.3 : 0.9 + 0.2 * r());
    }
    return {P: gp, len: glen, layer, seed, up: isUp || !!st.spiky, curl};
  }
  if (!opts.noBaby && !st.spiky) babyHairs(S, F, st, pl);
  if (short) {                                                    // every hair grown on its own: no tufts
    for (const R0 of roots) {
      const pl = plan(R0); if (!pl) continue;
      const g = S.guide(pl.P); g.layer = pl.layer;
      S.add(g, pl.P, {w: width * (0.75 + 0.5 * r()), tw: width * 0.3, seed: pl.seed, rootW: 0.8});
    }
    return {roots};
  }
  // guides: an even subset; children: each root to its nearest guide, in clumps
  const gs = [], byCls = [[], [], [], []], soloW = width * 0.6;
  for (const R0 of roots) {
    if (!R0.solo) { byCls[R0.cls].push(R0); continue; }
    if (r() > 0.75) continue;
    const pl = plan(R0); if (!pl) continue;
    const g = S.guide(pl.P); g.layer = pl.layer;
    S.add(g, pl.P, {w: soloW * (0.75 + 0.5 * r()), tw: soloW * 0.3, seed: pl.seed, rootW: 0.8});
  }
  for (const list of byCls) {
    if (!list.length) continue;
    const stp = Math.max(1, Math.min(perGuide, Math.floor(list.length / 6)));
    for (let i = 0; i < list.length; i += stp) { const R0 = list[i], pl = plan(R0); if (!pl) continue; const g = S.guide(pl.P); g.layer = pl.layer; g.len = pl.len; g.cls = R0.cls; g.up = pl.up; g.curl = pl.curl; R0.g = g; gs.push(R0); }
  }
  S.guard = guard;
  // a grid of guides by direction for the nearest search
  const GN = 24, cellOf = u => { const a = Math.floor((Math.atan2(u[0], u[2]) + PI) / TAU * GN) % GN, b = Math.min(GN - 1, Math.floor(Math.acos(clamp(u[1], -1, 1)) / PI * GN)); return b * GN + a; };
  const cells = Array.from({length: GN * GN}, () => []);
  for (const R0 of gs) cells[cellOf(R0.u)].push(R0);
  // the budget: about 95,000 points in all; fewer, wider children when the guides need many points (curls)
  let pts = 0; for (const R0 of gs) pts += R0.g.n;
  const avgK = pts / Math.max(1, gs.length), allowed = Math.min(roots.length, Math.max(gs.length, Math.round((st.curl > 0.3 ? 80000 : 95000) / avgK)));
  const keep = allowed / roots.length, wk = Math.min(1.8, Math.sqrt(1 / keep));
  for (const R0 of roots) {
    if (R0.solo || (!R0.g && r() > keep)) continue;
    const c0 = cellOf(R0.u), a0 = c0 % GN, b0 = (c0 / GN) | 0;
    let best = null, bd = -2;
    for (let ring = 1; ring <= 3 && !best; ring++)
      for (let db = -ring; db <= ring; db++) for (let da = -ring; da <= ring; da++) { const b = b0 + db; if (b < 0 || b >= GN) continue; for (const R1 of cells[b * GN + (a0 + da + GN) % GN]) { if (R1.cls !== R0.cls) continue; const d = dot(R1.u, R0.u); if (d > bd) { bd = d; best = R1; } } }
    if (!best) continue;
    child(S, F, best.g, R0.S, {w: width * (best.free ? 0.6 : wk) * (0.75 + 0.5 * r()), clump: st.clump ?? (st.spiky ? 0.85 : 0.25 + 0.35 * (1 - st.neat) + st.curl * 0.3), curl: st.curl, cut: st.layers ?? 0.15, up: best.g.up});
  }
  return {roots, guides: gs};
}
// a wave or curl: wave length and size (dm). Waves: long and open; loose curls: ringlets of 2-3 cm; coils: tight, 1 cm
function curlSpec(curl, ph, wlk = 1) {
  if (curl < 0.6) { const t = curl / 0.6; return {wl: mix(1.25, 0.62, t) * wlk, amp: mix(0.025, 0.085, t), helix: false, ph, c: curl}; }
  const t = (curl - 0.6) / 0.4;
  return {wl: mix(0.42, 0.15, t) * wlk, amp: mix(0.13, 0.05, t), helix: true, ph, c: curl};
}
// adds curl/wave to a strand: a helix (curly) or a wave in the surface's plane
function curlify(F, pts, curl, seed, len, guide, phase = null, wlk = 1, ampMax = 1) {
  const k = pts.length / 3, fr = frames(pts, [pts[0] - F.C[0], pts[1] - F.C[1], pts[2] - F.C[2]]);
  const out = new Float32Array(pts);
  const wl = (curl < 0.6 ? mix(1.4, 0.55, curl / 0.6) : mix(0.45, 0.16, (curl - 0.6) / 0.4)) * wlk;     // wavelength (dm)
  const amp = Math.min(ampMax, curl < 0.6 ? mix(0.02, 0.085, curl / 0.6) : mix(0.07, 0.04, (curl - 0.6) / 0.4));
  const helix = curl >= 0.6, ph0 = phase ?? noise3(pts[0] * 0.55 + 5.1, pts[1] * 0.55, pts[2] * 0.55) * PI * 1.1 + (seed % 1) * 0.2;
  for (let i = 1; i < k; i++) {
    const s = i / (k - 1), a = amp * sstep(0, 0.25, s * len) * (0.85 + 0.3 * noise3(seed, s * 3, 0)), ph = s * len / wl * TAU + ph0;
    const cN = helix ? Math.cos(ph) * a : 0, cB = Math.sin(ph) * a;
    for (let c = 0; c < 3; c++) out[i * 3 + c] += fr.N[i * 3 + c] * cN + fr.B[i * 3 + c] * cB;
  }
  for (let i = 1; i < k; i++) { const p = [out[i * 3], out[i * 3 + 1], out[i * 3 + 2]]; collide(F, p, 0.008); out.set(p, i * 3); }
  return out;
}
// false when a strand rises off the scalp (above the ears) further than maxF: a stray loop
function floatOK(F, pts, maxF) {
  const C = F.C, lim = F.ear[1];
  for (let i = 3; i < pts.length; i += 3) {
    const y = pts[i + 1]; if (y < lim) continue;
    const vx = pts[i] - C[0], vy = y - C[1], vz = pts[i + 2] - C[2], r = hyp(vx, vy, vz) || 1, R = F.rad(vx / r, vy / r, vz / r);
    if (R > 0 && r - R > maxF) return false;
  }
  return true;
}
// fine short hairs along the front hairline and the temples: a soft hairline instead of a sharp edge
function babyHairs(S, F, st, pl) {
  const r = S.r, g = S.guide(new Float32Array(F.C)), n = 320, len0 = clamp(Math.max(st.top, st.sides) * 0.4, 0.04, 0.1);
  for (let k = 0; k < n; k++) {
    const az = (r() * 2 - 1) * (F.azEar + 8), u0 = hairlineDir(F, az, -0.015 + r() * 0.05), Sp = shell(F, u0, 0.002);
    if (Math.abs(az) > F.azEar - 4 && r() < 0.6) continue;
    // lying down, along the way the hair goes there: away from the part on top, down and back at the temples
    const side = Math.abs(az) > 40 ? Math.sign(az) : (pl.none ? Math.sign(az || 1) : Math.sign(Math.sin((az - pl.az) * PI / 180)) || 1);
    const want = Math.abs(az) > 40 ? [side * 0.2, -1, -0.6] : [side * 0.6, 0.8, -0.7];          // into the hair: they lie back, never hang on the forehead
    const d = nrm(tang(want, u0)), L = len0 * (0.35 + 0.65 * r()), K = 4, P = new Float32Array(K * 3), sd = r() * 100;
    for (let i = 0; i < K; i++) { const f = i / (K - 1), lift = 0.12 * Math.sin(PI * f) * L; for (let q = 0; q < 3; q++) P[i * 3 + q] = Sp[q] + u0[q] * (0.002 + lift) + d[q] * L * f; const p = [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]]; collide(F, p, 0.003, false); P.set(p, i * 3); }
    S.add(g, P, {w: 0.004 + 0.002 * r(), tw: 0.0018, seed: sd, rootW: 0.7, ao: 0.85});
  }
}
// a child strand: its guide's path, moved by the root's offset, clumping towards the tip
function child(S, F, g, root, o) {
  const r = S.r, k = g.n, P = g.P;
  const fr = g.fr || (g.fr = frames(P, [P[0] - F.C[0], P[1] - F.C[1], P[2] - F.C[2]]));
  const o0 = [root[0] - P[0], root[1] - P[1], root[2] - P[2]];
  const oN = dot(o0, [fr.N[0], fr.N[1], fr.N[2]]), oB = dot(o0, [fr.B[0], fr.B[1], fr.B[2]]), oT = dot(o0, [fr.T[0], fr.T[1], fr.T[2]]);
  const cut = 1 - r() * (o.cut ?? 0.15);
  const kk = Math.max(2, Math.round((k - 1) * cut) + 1);
  const out = new Float32Array(kk * 3), seed = r() * 100, jit = 0.012 + 0.02 * (o.curl || 0);
  const tw = (o.curl || 0) > 0.45 ? 0 : 0;
  // the guide's curl, shared by its clump (a little out of step per hair): ringlets and waves in clumps, not noodles
  const cu = g.curl, len = g.len || lengthOf(P), cph = cu ? cu.ph + (r() - 0.5) * (0.5 + 0.6 * (1 - (o.clump ?? 0.5))) : 0, ca = cu ? cu.amp * (0.8 + 0.4 * r()) : 0;
  for (let i = 0; i < kk; i++) {
    const s = i / (k - 1), cl = 1 - (o.clump ?? 0.5) * sstep(0.1, 1, s), back = 1 - sstep(0, 0.2, s);
    const jx = (Math.sin(s * 7.3 + seed) * 0.6 + Math.sin(s * 3.1 + seed * 1.7) * 0.4) * jit * s, jy = (Math.sin(s * 6.1 + seed * 2.3) * 0.6 + Math.sin(s * 2.7 + seed * 0.7) * 0.4) * jit * s;
    let cN = 0, cB = 0;
    if (cu) { const a = ca * sstep(0, 0.25, s * len), ph = s * len / cu.wl * TAU + cph; cN = cu.helix ? Math.cos(ph) * a : Math.sin(ph * 2 + 1) * a * 0.25; cB = Math.sin(ph) * a; }
    for (let c = 0; c < 3; c++) out[i * 3 + c] = P[i * 3 + c] + fr.N[i * 3 + c] * (oN * cl + jx + cN) + fr.B[i * 3 + c] * (oB * cl + jy + cB) + fr.T[i * 3 + c] * oT * back;
  }
  out[0] = root[0]; out[1] = root[1]; out[2] = root[2];
  const gd = g.cls !== 3 && g.cls != null ? S.guard : null;
  for (let i = 1; i < kk; i++) { const p = [out[i * 3], out[i * 3 + 1], out[i * 3 + 2]]; collide(F, p, 0.006 + (g.layer || 0) * 0.01, true, 0.025); if (gd) gd(p); out.set(p, i * 3); }
  if (S.maxFloat && g.cls != null && g.cls !== 3 && !o.up && !floatOK(F, out, S.maxFloat + 0.04)) return;
  S.add(g, out, {w: o.w, tw: o.tw, kind: o.kind || 0, seed, ao: 1});
}

// ------------------------------------------------------------------------------------------------ geometry and shaders
const GLSL_COMMON = `
varying vec3 vT; varying vec3 vO; varying vec3 vV; varying vec4 vH; varying vec3 vS; varying float vFade; varying vec3 vSide; varying float vPx; varying float vLen;`;
const VERT = `
#include <common>
#include <skinning_pars_vertex>
#ifndef DEPTH
#include <shadowmap_pars_vertex>
#endif
attribute vec4 aH; attribute vec3 aS; attribute vec3 aOut; attribute float aG;
varying vec3 vRest;
uniform highp sampler2D uDelta; uniform float uPx; uniform float uTime; uniform float uSway;
${GLSL_COMMON}
void main() {
  vec3 objectNormal = normal;
  vec3 transformed = position;
  vRest = position;
  int gi = int(aG + 0.5); int W = textureSize(uDelta, 0).x;
  transformed += texelFetch(uDelta, ivec2(gi % W, gi / W), 0).xyz;
  float sw = uSway * aS.y * aS.y;
  transformed.x += sw * sin(uTime * 1.1 + aH.z * 6.0 + position.y * 1.7) * 0.03;
  transformed.z += sw * sin(uTime * 0.9 + aH.z * 4.0 + position.y * 1.3) * 0.02;
  #include <skinbase_vertex>
  #include <skinnormal_vertex>
  vec3 outv = aOut;
  #ifdef USE_SKINNING
  outv = (skinMatrix * vec4(outv, 0.0)).xyz;
  #endif
  #include <skinning_vertex>
  vec4 mv = modelViewMatrix * vec4(transformed, 1.0);
  vec3 T = normalize(normalMatrix * objectNormal), O = normalize(normalMatrix * outv);
  vec3 V = projectionMatrix[3][3] > 0.5 ? vec3(0.0, 0.0, 1.0) : normalize(-mv.xyz);
  vec3 side = cross(T, V); float sl = length(side); side = sl > 1e-4 ? side / sl : normalize(cross(O, T) + vec3(1e-4));
  float w = aH.x;
  float px = projectionMatrix[3][3] > 0.5 ? w * projectionMatrix[1][1] * 0.5 * uPx : w * projectionMatrix[1][1] * 0.5 * uPx / max(-mv.z, 1e-3);
  float fade = 1.0;
  // a hair thinner than a pixel is drawn one pixel wide and fainter; a hair shorter than a few pixels fades out (the scalp's
  // own shade shows instead): fine and short hair does not shimmer while the figure turns
  if (px < 1.0) { fade = px; w *= 1.0 / max(px, 1e-5); }
  float hl = floor(aH.z) / 1000.0, pxL = px / max(aH.x, 1e-5) * hl;
  fade *= smoothstep(1.5, 6.0, pxL);
  vec3 off = side * (w * 0.5 * aS.x);
  mv.xyz += off;
  vT = T; vO = O; vV = mv.xyz; vH = vec4(aH.xy, fract(aH.z), aH.w); vS = aS; vFade = fade; vSide = side; vPx = max(px, 1.0); vLen = hl;
  gl_Position = projectionMatrix * mv;
  #ifndef DEPTH
  vec4 worldPosition = modelMatrix * vec4(transformed, 1.0);
  worldPosition.xyz += (vec4(off, 0.0) * viewMatrix).xyz;
  vec3 transformedNormal = O;
  #include <shadowmap_vertex>
  #endif
}`;
// light loop shared by the hair and the cap: calls LIT(L, colour) for every light
const LIGHTS = `
  float sh = 1.0; vec3 lv; float ld; vec3 L; float att;
  #if NUM_DIR_LIGHTS > 0
  DirectionalLight dL;
  #if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
  DirectionalLightShadow dS;
  #endif
  #pragma unroll_loop_start
  for (int i = 0; i < NUM_DIR_LIGHTS; i++) {
    dL = directionalLights[i]; sh = 1.0;
    #if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_DIR_LIGHT_SHADOWS )
    dS = directionalLightShadows[i];
    sh = getShadow(directionalShadowMap[i], dS.shadowMapSize, dS.shadowIntensity, dS.shadowBias, dS.shadowRadius, vDirectionalShadowCoord[i]);
    #endif
    acc += LIT(dL.direction, dL.color * sh);
  }
  #pragma unroll_loop_end
  #endif
  #if NUM_SPOT_LIGHTS > 0
  SpotLight sL;
  #if defined( USE_SHADOWMAP ) && NUM_SPOT_LIGHT_SHADOWS > 0
  SpotLightShadow sS;
  #endif
  #pragma unroll_loop_start
  for (int i = 0; i < NUM_SPOT_LIGHTS; i++) {
    sL = spotLights[i];
    lv = sL.position - vV; ld = length(lv); L = lv / ld;
    att = getSpotAttenuation(sL.coneCos, sL.penumbraCos, dot(L, sL.direction)) * getDistanceAttenuation(ld, sL.distance, sL.decay);
    sh = 1.0;
    #if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
    sS = spotLightShadows[i];
    sh = getShadow(spotShadowMap[i], sS.shadowMapSize, sS.shadowIntensity, sS.shadowBias, sS.shadowRadius, vSpotLightCoord[i]);
    #endif
    acc += LIT(L, sL.color * att * sh);
  }
  #pragma unroll_loop_end
  #endif
  #if NUM_POINT_LIGHTS > 0
  PointLight pL;
  #pragma unroll_loop_start
  for (int i = 0; i < NUM_POINT_LIGHTS; i++) {
    pL = pointLights[i];
    lv = pL.position - vV; ld = length(lv);
    acc += LIT(lv / ld, pL.color * getDistanceAttenuation(ld, pL.distance, pL.decay));
  }
  #pragma unroll_loop_end
  #endif
  vec3 amb = ambientLightColor + uEnv;
  #if NUM_HEMI_LIGHTS > 0
  #pragma unroll_loop_start
  for (int i = 0; i < NUM_HEMI_LIGHTS; i++) { amb += getHemisphereLightIrradiance(hemisphereLights[i], AMBN); }
  #pragma unroll_loop_end
  #endif
`;
const FRAG = `
#include <common>
#include <packing>
#include <lights_pars_begin>
#include <shadowmap_pars_fragment>
uniform vec3 uRoot; uniform vec3 uTip; uniform vec3 uEnv; uniform float uSpec; uniform float uTipFrom; uniform vec3 uAcc; uniform vec3 uC; uniform vec4 uDesign; uniform vec3 uDCol;
varying vec3 vRest;
${GLSL_COMMON}
${'DESIGN'}
vec3 gT; vec3 gO; vec3 gV; vec3 gBase; float gSeed; float gGlint; float gAO;
// hair light: a Kajiya-Kay diffuse that the hair's own volume shadows (a light from behind lights only the edges, as on
// skin), a white primary highlight shifted to the root and a coloured secondary one shifted to the tip (Marschner's R and
// TRT, simplified), and a little light through the hair at the edges, coloured by the hair itself
vec3 LIT(vec3 L, vec3 lc) {
  lc = mix(vec3(dot(lc, vec3(0.3, 0.5, 0.2))), lc, 0.25);          // coloured studio lights tint hair less than skin (it kept drifting to pink)
  lc *= 1.0 - 0.45 * smoothstep(0.0, -0.6, dot(L, gV));               // and lights from behind reach only its edges
  float TL = dot(gT, L), NL = dot(gO, L);
  float sinTL = sqrt(max(0.0, 1.0 - TL * TL));
  float face = smoothstep(-0.3, 0.55, NL);
  float diff = mix(0.3, 1.0, sinTL) * face;
  vec3 H = normalize(L + gV);
  vec3 T1 = normalize(gT + gO * 0.08), T2 = normalize(gT - gO * 0.14);
  float a = dot(T1, H), b = dot(T2, H);
  float s1 = pow(sqrt(max(0.0, 1.0 - a * a)), 110.0);
  float s2 = pow(sqrt(max(0.0, 1.0 - b * b)), 34.0) * (0.85 + 0.3 * fract(gSeed * 13.7));
  float rim = pow(clamp(1.0 - abs(dot(gO, gV)), 0.0, 1.0), 3.0) * smoothstep(0.0, 0.6, -dot(L, gV));
  vec3 spec = (vec3(0.035) * s1 * gGlint + gBase * 0.3 * s2) * uSpec * face * gAO;
  return lc * (gBase * diff * RECIPROCAL_PI + spec + gBase * gBase * rim * 0.35);
}
void main() {
  float u = vS.x, s = vS.y, kind = vH.w;
  gSeed = vH.z;
  gT = normalize(vT); gV = normalize(-vV); gO = normalize(vO);
  if (dot(gO, gV) < -0.2) gO = normalize(gO + gV * 0.6);
  float tipT = smoothstep(uTipFrom, 1.0, s) * smoothstep(0.06, 0.3, vLen);       // a very short hair (faded sides) keeps the root colour
  float streak = step(0.82, fract(gSeed * 7.31)) * 0.5;
  vec3 base = mix(uRoot, uTip, clamp(tipT + streak * step(0.01, distance(uRoot, uTip)), 0.0, 1.0));
  float shortH = 1.0 - smoothstep(0.08, 0.2, vLen);                               // buzz, stubble: calm, no glints (no shimmer)
  base *= 0.93 + 0.14 * fract(gSeed * 3.17) * (1.0 - 0.7 * shortH);
  float fine = smoothstep(2.0, 6.0, vPx);                                         // fine patterns only where they are pixels wide
  float fib = mix(0.9, 0.82 + 0.18 * abs(sin(u * 4.7 + gSeed * 40.0)), fine);    // a ribbon is a few hairs side by side
  float alpha = 1.0 - smoothstep(0.55, 1.0, abs(u));
  if (kind > 0.5 && kind < 1.5) {                   // rope / braid: round, with chevrons along it
    gO = normalize(gO * sqrt(max(0.0, 1.0 - u * u)) + normalize(vSide) * u);
    float f = 0.85 / max(vH.x, 0.01), pat = kind - 1.0;
    float ch = pat < 0.1 ? fract(vS.z * f + abs(u) * 0.55 + gSeed) : pat < 0.3 ? fract(vS.z * f * 0.8 + u * 0.45 + gSeed) : 0.5 + 0.3 * sin(vS.z * f * 2.0 + gSeed * 20.0) * sin(u * 2.5 + vS.z * 9.0);
    fib = pat < 0.3 ? 0.5 + 0.5 * smoothstep(0.0, 0.3, ch) * (1.0 - smoothstep(0.65, 1.0, ch)) : 0.6 + 0.5 * ch;
    fib = mix(0.78, fib, (1.0 - smoothstep(0.25, 0.5, fwidth(vS.z * f))) * fine);
    alpha = 1.0 - smoothstep(0.82, 1.0, abs(u));
  } else if (kind > 1.5 && kind < 2.5) {           // coils: crinkled
    fib = mix(0.85, 0.7 + 0.3 * sin(vS.z * 160.0 + u * 3.0 + gSeed * 30.0), (1.0 - smoothstep(0.15, 0.35, fwidth(vS.z * 25.0))) * fine);
  } else if (kind > 2.5) {                          // a band or tie (dark), or fabric (kind 4: the accessory's colour)
    base = kind > 3.5 ? uAcc * (0.9 + 0.1 * sin(vS.z * 260.0) * sin(u * 9.0)) : vec3(0.025, 0.02, 0.022); fib = 1.0;
    gO = normalize(gO * sqrt(max(0.0, 1.0 - u * u)) + normalize(vSide) * u);
    alpha = 1.0 - smoothstep(0.85, 1.0, abs(u));
  }
  #if DTYPE > 0
  { float dk = design(normalize(vRest - uC)); if (uDesign.z > 0.5) { if (dk > 0.5) discard; } else base = mix(base, gDC, dk); }
  #endif
  float ao = vH.y;
  gBase = base * fib * ao;
  gAO = ao * ao * (1.0 - 0.75 * shortH);
  { float x = vS.z * 11.0 + gSeed * 31.0, i = floor(x), f = fract(x);                                               // the shine breaks up along the hair
    gGlint = 0.45 + 1.1 * mix(fract(sin(i * 12.9898) * 43758.5), fract(sin((i + 1.0) * 12.9898) * 43758.5), f * f * (3.0 - 2.0 * f)); }
  if (kind < 0.5) alpha *= mix(0.3, 1.0, smoothstep(0.0, 0.06, vS.z));                                               // soft roots: a soft hairline
  vec3 acc = vec3(0.0);
  #define AMBN gO
  ${LIGHTS}
  amb = mix(vec3(dot(amb, vec3(0.3, 0.5, 0.2))), amb, 0.25);
  vec3 col = acc * mix(0.55, 1.0, ao) + amb * gBase * RECIPROCAL_PI;
  gl_FragColor = vec4(col, alpha * vFade);
  if (gl_FragColor.a < 0.04) discard;
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;
const DEPTH_FRAG = `
#include <common>
#include <packing>
${GLSL_COMMON}
void main() { if (abs(vS.x) > 0.8) discard; gl_FragColor = packDepthToRGBA(gl_FragCoord.z); }`;

const CAP_VERT = `
#include <common>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
attribute float aM; attribute vec3 aRest;
varying vec3 vN; varying vec3 vV; varying float vM; varying vec3 vR;
void main() {
  vec3 objectNormal = normal;
  vec3 transformed = position;
  #include <skinbase_vertex>
  #include <skinnormal_vertex>
  #include <skinning_vertex>
  vec4 mv = modelViewMatrix * vec4(transformed, 1.0);
  vN = normalize(normalMatrix * objectNormal); vV = mv.xyz; vM = aM; vR = aRest;
  gl_Position = projectionMatrix * mv;
  vec4 worldPosition = modelMatrix * vec4(transformed, 1.0);
  vec3 transformedNormal = vN;
  #include <shadowmap_vertex>
}`;
const CAP_FRAG = `
#include <common>
#include <packing>
#include <lights_pars_begin>
#include <shadowmap_pars_fragment>
uniform vec3 uRoot; uniform vec3 uEnv; uniform float uCover; uniform float uStub; uniform vec3 uC; uniform vec4 uRows; uniform vec4 uDesign; uniform vec3 uDCol;
varying vec3 vN; varying vec3 vV; varying float vM; varying vec3 vR;
vec3 gN; vec3 gBase;
vec3 LIT(vec3 L, vec3 lc) { lc = mix(vec3(dot(lc, vec3(0.3, 0.5, 0.2))), lc, 0.25); return lc * gBase * max(dot(gN, L), 0.0) * RECIPROCAL_PI; }
${'DESIGN'}
void main() {
  gN = normalize(vN);
  vec3 d = vR - uC; vec3 u = normalize(d);
  float az = atan(u.x, u.z), el = acos(clamp(u.y, -1.0, 1.0));
  float m = vM;
  // fine stubble: dots that face the eye
  float dots = mix(0.45, smoothstep(0.35, 0.75, vnoise(vR * 260.0)), 1.0 - smoothstep(0.25, 0.7, length(fwidth(vR * 260.0))));   // no sub-pixel speckle
  float cover = clamp(m * uCover, 0.0, 1.0);
  float a = cover * mix(1.0, 0.45 + 0.55 * dots, uStub);
  vec3 base = uRoot * mix(0.55, 0.8, dots);
  #if ROWS
  {                                                  // box partings: skin between the rows
    float lam = asin(clamp(u.x, -1.0, 1.0));
    float zig = uRows.z * (abs(fract(el * 2.2) - 0.5) - 0.25);
    float k = (lam + zig) / uRows.y * uRows.x * 0.5 + 0.5;
    float row = abs(fract(k) - 0.5);
    float aa = 1.0 - smoothstep(0.08, 0.2, fwidth(k));                                // a parting finer than a pixel is not drawn
    float part = uRows.w > 0.5 ? smoothstep(0.455, 0.49, row) : smoothstep(0.30, 0.44, row);
    a *= mix(1.0, uRows.w > 0.5 ? 0.78 : 0.12, part * aa * m);                     // box partings: only a little lighter, never below the hairline
    if (uRows.w > 0.5) { float e2 = el * uRows.x * 0.55 + 0.5 * step(0.5, fract(k * 0.5)), k2 = abs(fract(e2) - 0.5); a *= mix(1.0, 0.78, smoothstep(0.455, 0.49, k2) * (1.0 - smoothstep(0.08, 0.2, fwidth(e2))) * m); }
  }
  #endif
  float dk = 0.0;
  #if DTYPE > 0
  dk = design(u);
  #endif
  if (uDesign.z > 0.5) a *= 1.0 - dk * 0.96; else { base = mix(base, gDC * mix(0.8, 1.0, dots), dk); a = max(a, dk * 0.95 * step(0.02, m)); }
  gBase = base;
  vec3 acc = vec3(0.0);
  #define AMBN gN
  ${LIGHTS}
  amb = mix(vec3(dot(amb, vec3(0.3, 0.5, 0.2))), amb, 0.25);
  gl_FragColor = vec4(acc + amb * gBase * RECIPROCAL_PI, a);
  if (a < 0.004) discard;
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;
// scalp designs (dyed or shaved patterns on short hair): uDesign = (type, scale, shaved, seed); uDCol = the dye
const DESIGN = `
float h31(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float vnoise(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(h31(i), h31(i + vec3(1,0,0)), f.x), mix(h31(i + vec3(0,1,0)), h31(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(h31(i + vec3(0,0,1)), h31(i + vec3(1,0,1)), f.x), mix(h31(i + vec3(0,1,1)), h31(i + vec3(1,1,1)), f.x), f.y), f.z); }
vec3 gCell;
float cellD(vec2 p) { vec2 i = floor(p), f = fract(p); float d = 9.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 g = vec2(x, y), o = vec2(h31(vec3(i + g, 3.1)), h31(vec3(i + g, 7.7))); float e = length(g + o - f); if (e < d) { d = e; gCell = vec3(i + g, 0.0); } } return d; }
float cellE(vec2 p) { vec2 i = floor(p), f = fract(p); float d1 = 9.0, d2 = 9.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 g = vec2(x, y), o = vec2(h31(vec3(i + g, 3.1)), h31(vec3(i + g, 7.7))); float d = length(g + o - f); if (d < d1) { d2 = d1; d1 = d; } else d2 = min(d2, d); } return d2 - d1; }
float heart(vec2 g) { g.y = -g.y + 0.1; float x = abs(g.x), y = g.y; return smoothstep(0.04, -0.02, x * x + pow(y - sqrt(x) * 0.62, 2.0) - 0.16); }
float starR(vec2 g, float r0) { float th = atan(g.y, g.x); return r0 * (0.5 + 0.5 * pow(abs(cos(th * 2.5)), 3.0)); }
float seg(vec2 p, vec2 a, vec2 b) { vec2 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0); return length(pa - ba * h); }
float ln(float d, float w) { return smoothstep(w, w * 0.4, d); }
vec3 hue(float h) { return clamp(abs(fract(h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
vec3 gDC;
// how much of a scalp design covers the direction u (from the head's middle): 0..1; gDC: its colour there.
// sp: the side of the head seen from the side (+x to the back, +y up, 1 = about the head's radius, 1 dm); a cut line is ~4 mm.
float design(vec3 u) {
  gDC = uDCol;
#if DTYPE == 0
  return 0.0;
#else
  float n = mod(uDesign.w, 100.0), sc = uDesign.y; bool rb = uDesign.w >= 100.0;
  float side = smoothstep(0.42, 0.66, abs(u.x)), back = smoothstep(-0.25, -0.6, u.z);
  vec2 sp = vec2(-u.z * sign(u.x), u.y);
  float az = atan(u.x, u.z), el = acos(clamp(u.y, -1.0, 1.0));
  vec2 q = vec2(az * 2.6, el * 3.2) * sc;
  float W = 0.02, k = 0.0;
  if (rb) gDC = hue(vnoise(vec3(q * 0.8, 9.0)) * 1.4);
#if DTYPE == 1
  {                                                          // leopard: rosettes (rings round a lighter middle)
    float c = cellD(q * 1.15); k = smoothstep(0.36, 0.3, c) * (1.0 - 0.75 * smoothstep(0.2, 0.13, c));
    if (rb) gDC = hue(h31(gCell + 4.0));
    if (n == 2.0) { vec2 g = fract(q * 0.5) - 0.5; float hh = heart(g * 2.2) * step(0.5, h31(vec3(floor(q * 0.5), 2.0))); if (hh > k) { k = hh; } }
  }
#elif DTYPE == 2
  {                                                   // tiger, zebra: wavy stripes
    float w = vnoise(vec3(q * 1.3, 1.0)), f = abs(fract(az * 3.2 * sc + w * 0.9 + el * 0.4) - 0.5);
    k = smoothstep(0.035, 0.0, f - 0.06 - 0.05 * sin(el * 9.0 + w * 4.0)) * clamp(0.2 + side + back, 0.0, 1.0);
  }
#elif DTYPE == 3
  {                                                   // flames rising from above the ear
    float w = vnoise(vec3(sp.x * 4.0, 1.0, 2.0)), f = fract(sp.x * 4.0 + w * 0.6), tongue = pow(max(0.0, 1.0 - abs(f - 0.5) * 2.0), 1.6) * (0.32 + 0.3 * w);
    k = side * smoothstep(0.025, -0.01, sp.y + 0.1 - tongue) * smoothstep(-0.55, -0.4, sp.x) * smoothstep(0.75, 0.6, sp.x);
  }
#elif DTYPE == 4
  {                                                   // a spider web round the ear: spokes and sagging rings
    vec2 p = sp - vec2(-0.02, -0.12); float r = length(p), th = atan(p.y, p.x), N = 9.0, f = fract(th / 6.2831853 * N) - 0.5;
    float d1 = abs(f) * 6.2831853 / N * r, rr = r * cos(f * 6.2831853 / N) + 0.018 * (1.0 - 4.0 * f * f), d2 = abs(fract(rr / 0.1 + 0.5) - 0.5) * 0.1;
    k = max(ln(d1, W * 0.75), ln(d2, W * 0.65)) * smoothstep(0.62, 0.55, r) * step(0.05, r) * side;
  }
#elif DTYPE == 5
  {                                                   // hearts
    if (n == 1.0) k = back * heart((vec2(u.x, u.y) - vec2(0.0, 0.18)) * 2.6);
    else if (n == 2.0) k = side * max(heart((sp - vec2(0.02, 0.16)) * 3.6), heart((sp - vec2(0.28, 0.05)) * 4.2));
    else { vec2 g = fract(q * 0.7) - 0.5; k = heart(g * 2.0) * step(0.35, h31(vec3(floor(q * 0.7), 5.0))) * (0.5 + 0.5 * side); }
  }
#elif DTYPE == 6
  {                                                   // stars: a field of 2 cm stars, outlines, a shooting star, a long star
    if (n == 1.0) { vec2 g = fract(q * 0.9) - 0.5, id = floor(q * 0.9); g += (vec2(h31(vec3(id, 1.0)), h31(vec3(id, 2.0))) - 0.5) * 0.3;
      k = smoothstep(0.03, -0.01, length(g) - starR(g, 0.28)) * step(0.3, h31(vec3(id, 6.0))); }
    else if (n == 2.0) { for (int i = 0; i < 3; i++) { vec2 c = vec2(-0.12 + float(i) * 0.2, 0.18 - float(i) * 0.08), p = sp - c; k = max(k, ln(abs(length(p) - starR(p, 0.09 - float(i) * 0.015)), W * 0.7)); } k *= side; }
    else if (n == 3.0) { vec2 p = sp - vec2(-0.1, 0.16); k = ln(abs(length(p) - starR(p, 0.13)), W);
      for (int i = 0; i < 3; i++) { float y = 0.1 + float(i) * 0.05; k = max(k, ln(seg(sp, vec2(0.02, y + 0.02), vec2(0.5, y - 0.12)), W * 0.8)); } k *= side; }
    else { vec2 p = (sp - vec2(0.05, 0.1)) * vec2(0.55, 1.0); k = side * ln(abs(length(p) - starR(p, 0.13)), W * 0.6); }
  }
#elif DTYPE == 7
  {                                                   // cut lines along the side
    float x = sp.x, y = sp.y, curve = 0.1 * x * x + 0.05 * x, along = smoothstep(-0.5, -0.4, x) * smoothstep(0.62, 0.5, x);
    if (n <= 4.0) { for (int i = 0; i < 4; i++) { if (float(i) >= n) break; k = max(k, ln(abs(y - 0.2 + float(i) * 0.065 - curve), W)); } k *= along; }
    else if (n == 11.0) k = along * ln(abs(y - 0.16 - curve), W) * step(0.3, fract(x * 5.0));
    else if (n == 12.0) k = max(ln(abs(y - 0.14 - curve), W) * along, ln(seg(sp, vec2(-0.2, -0.05), vec2(0.3, 0.35)), W));
    else if (n == 13.0) { for (int i = 0; i < 5; i++) { float a = -0.35 + float(i) * 0.2; k = max(k, ln(seg(sp, vec2(-0.35, 0.0), vec2(-0.35, 0.0) + vec2(cos(a), sin(a)) * 0.75), W * 0.7)); } }
    else { float x2 = u.x - 0.28 + 0.06 * u.z * u.z; k = ln(abs(x2) * 1.0, W) * smoothstep(0.1, 0.3, u.y); }
    k *= (n == 14.0 ? 1.0 : side);
  }
#elif DTYPE == 8
  {                                                   // mosaic, shards, graffiti: cracks; kitsch: coloured blotches
    if (n == 2.0) { float c = cellD(q * 1.2); k = smoothstep(0.38, 0.3, c) * step(0.25, h31(gCell + 3.0)); gDC = hue(h31(gCell + 8.0)); }
    else { float e = cellE(q * 1.4); k = smoothstep(0.09, 0.035, e) * (0.3 + 0.7 * side); }
  }
#elif DTYPE == 9
  {
    if (n == 2.0) { vec2 g = q * vec2(2.4, 3.2); g.x += 0.5 * mod(floor(g.y), 2.0); vec2 f = abs(fract(g) - 0.5); k = smoothstep(0.08, 0.03, abs(f.x + f.y * 1.2 - 0.48)) * (0.4 + 0.6 * side); }
    else if (n == 3.0) { vec2 p = sp - vec2(0.05, 0.1); k = side * ln(abs(abs(p.x) * 0.8 + abs(p.y) - 0.17), W); }
    else { vec2 p = sp - vec2(0.05, 0.1); float z = abs(fract(p.x * 3.5) - 0.5) * 0.22;      // angular: two zigzags and a long slash
      k = side * smoothstep(0.6, 0.5, abs(p.x)) * max(max(ln(abs(p.y - 0.08 - z), W), ln(abs(p.y + 0.06 + z), W)), ln(seg(sp, vec2(-0.3, -0.1), vec2(0.45, 0.32)), W)); }
  }
#elif DTYPE == 11
  { float z = abs(fract(sp.x * 5.0) - 0.5) * 0.16; k = side * smoothstep(0.62, 0.5, abs(sp.x)) * max(ln(abs(sp.y - 0.17 - z), W * 1.1), ln(abs(sp.y - 0.03 - z), W * 0.8));
  }
#elif DTYPE == 12
  { float w = vnoise(vec3(q * 2.2, 4.0)); k = smoothstep(0.035, 0.012, abs(w - 0.5)) * (0.5 + 0.5 * side);
  }
#elif DTYPE == 13
  { vec2 p = vec2(u.x, u.y - 0.2); k = back * max(ln(abs(p.x - p.y) * 0.7, W), ln(abs(p.x + p.y) * 0.7, W)) * smoothstep(0.45, 0.38, length(p));
  }
#elif DTYPE == 14
  {                                                  // emblems on the side, about 7 cm: cobra, jackal, scorpion, rose, 69
    vec2 p = sp - vec2(0.08, 0.1);
    if (n == 1.0) { float r = length(p), th = atan(p.y, p.x), tt = (r - 0.02) / 0.06 - th / 6.2831853; k = ln(abs(fract(tt) - 0.5) * 0.06, W * 0.7) * step(r, 0.25);
      k = max(k, ln(seg(p, vec2(0.24, 0.0), vec2(0.3, 0.2)), W)); k = max(k, smoothstep(0.045, 0.03, length((p - vec2(0.31, 0.23)) * vec2(1.0, 1.6)))); }
    else if (n == 2.0) { vec2 a[9] = vec2[9](vec2(-0.27, -0.02), vec2(-0.06, 0.1), vec2(-0.03, 0.32), vec2(0.06, 0.13), vec2(0.15, 0.31), vec2(0.19, 0.08), vec2(0.14, -0.18), vec2(-0.13, -0.09), vec2(-0.27, -0.02));
      float d = 9.0; for (int i = 0; i < 8; i++) d = min(d, seg(p, a[i], a[i + 1])); k = max(ln(d, W), smoothstep(0.03, 0.015, length(p - vec2(-0.05, 0.04)))); }
    else if (n == 3.0) { vec2 a[8] = vec2[8](vec2(-0.3, 0.06), vec2(-0.24, -0.04), vec2(-0.12, -0.06), vec2(0.04, -0.06), vec2(0.16, -0.01), vec2(0.23, 0.12), vec2(0.18, 0.24), vec2(0.1, 0.2));
      float d = 9.0; for (int i = 0; i < 7; i++) d = min(d, seg(p, a[i], a[i + 1]));
      for (int i = 0; i < 4; i++) { float x = -0.1 + float(i) * 0.045; d = min(d, seg(p, vec2(x, -0.06), vec2(x - 0.03, -0.16))); }
      d = min(d, seg(p, vec2(-0.24, -0.04), vec2(-0.32, -0.1))); k = ln(d, W); }
    else if (n == 4.0) { float r = length(p), th = atan(p.y, p.x), tt = r / 0.035 - th / 6.2831853; k = max(ln(abs(fract(tt) - 0.5) * 0.035, W * 0.6) * step(r, 0.13), smoothstep(0.14, 0.12, r) * 0.55);
      k = max(k, ln(seg(p, vec2(0.0, -0.13), vec2(0.06, -0.38)), W * 0.8)); k = max(k, smoothstep(0.03, 0.0, length((p - vec2(0.07, -0.25)) * vec2(1.0, 2.2)) - 0.05)); if (n == 4.0 && !rb) gDC = uDCol; }
    else { float d = min(abs(length(p - vec2(-0.1, -0.02)) - 0.075), seg(p, vec2(-0.175, -0.02), vec2(-0.08, 0.2)));
      d = min(d, min(abs(length(p - vec2(0.12, 0.1)) - 0.075), seg(p, vec2(0.195, 0.1), vec2(0.1, -0.12)))); k = ln(d, W); }
    k *= side;
  }
#elif DTYPE == 15
  { vec2 g = fract(q * 1.8) - 0.5; k = smoothstep(0.17, 0.12, length(g)) * smoothstep(0.5, 0.8, abs(u.x)) * smoothstep(0.35, 0.1, u.y);
  }
#elif DTYPE == 16
  { k = step(0.0, u.x) * ln(seg(sp, vec2(-0.48, 0.3), vec2(-0.36, 0.38)), W); }
#endif
  return clamp(k, 0.0, 1.0);
#endif
}`;

// ------------------------------------------------------------------------------------------------ arrays (no three.js: a worker can make them)
// all strands as ribbons: two vertices per strand point
function strandArrays(S, F, extra = {}) {
  const st = S.strands, G = S.guides;
  let nv = 0, ni = 0, ng = 0;
  for (const s of st) { const k = s.P.length / 3; nv += k * 2; ni += (k - 1) * 6; }
  for (const g of G) { g.base = ng; ng += g.n; }
  const T0 = performance.now();
  const pos = new Float32Array(nv * 3), nor = new Int8Array(nv * 4), aOut = new Int8Array(nv * 4), aH = new Float32Array(nv * 4), aS = new Float32Array(nv * 3), aG = new Float32Array(nv);
  const sI = new Uint8Array(nv * 4), sW = new Uint8Array(nv * 4), idx = new Uint32Array(ni);
  // per guide point: bones and the body point it moves with
  skinGuides(F, G);
  const T1 = performance.now();
  const ao = densityAO(F, st, extra.aoK ?? 0.022);
  const T2 = performance.now();
  let v = 0, t = 0, q = 0;
  const C = F.C;
  for (const s of st) {
    const P = s.P, k = P.length / 3, g = s.g, sl = Math.min(9000, Math.floor(lengthOf(P) * 1000));     // its length in 0.1 mm, with the seed
    let arc = 0;
    for (let i = 0; i < k; i++) {
      const a = Math.max(0, i - 1), b = Math.min(k - 1, i + 1);
      const tx = P[b * 3] - P[a * 3], ty = P[b * 3 + 1] - P[a * 3 + 1], tz = P[b * 3 + 2] - P[a * 3 + 2], tl = 127 / (hyp(tx, ty, tz) || 1);
      if (i) arc += hyp(P[i * 3] - P[i * 3 - 3], P[i * 3 + 1] - P[i * 3 - 2], P[i * 3 + 2] - P[i * 3 - 1]);
      const sp = i / (k - 1), gidx = Math.min(g.n - 1, i);
      // outward: from the head's middle, or from the body's axis lower down
      const low = P[i * 3 + 1] < F.chinY, ox = P[i * 3] - C[0], oy = low ? 0 : P[i * 3 + 1] - C[1], oz = P[i * 3 + 2] - C[2] * (low ? 0.3 : 1), ol = 127 / (hyp(ox, oy, oz) || 1);
      const taper = sp < 0.08 ? mix(s.rootW, 1, sp / 0.08) : sp > 0.6 ? mix(1, s.tw / s.w, Math.pow((sp - 0.6) / 0.4, 1.3)) : 1;
      const w = s.w * taper, aoV = (s.ao * ao[q + i]) * mix(sl < 150 ? 0.75 : 0.55, 1, sstep(0, Math.min(0.12, sl / 1000 * 0.6), arc));
      const ts = [Math.round(tx * tl), Math.round(ty * tl), Math.round(tz * tl)], os = [Math.round(ox * ol), Math.round(oy * ol), Math.round(oz * ol)];
      for (let side = -1; side <= 1; side += 2) {
        pos[v * 3] = P[i * 3]; pos[v * 3 + 1] = P[i * 3 + 1]; pos[v * 3 + 2] = P[i * 3 + 2];
        nor[v * 4] = ts[0]; nor[v * 4 + 1] = ts[1]; nor[v * 4 + 2] = ts[2];
        aOut[v * 4] = os[0]; aOut[v * 4 + 1] = os[1]; aOut[v * 4 + 2] = os[2];
        aH[v * 4] = w; aH[v * 4 + 1] = aoV; aH[v * 4 + 2] = sl + Math.min(0.999, s.seed % 1); aH[v * 4 + 3] = s.kind;
        aS[v * 3] = side; aS[v * 3 + 1] = sp; aS[v * 3 + 2] = arc;
        aG[v] = g.base + gidx;
        for (let c = 0; c < 4; c++) { sI[v * 4 + c] = g.bi[gidx * 4 + c]; sW[v * 4 + c] = g.bw8[gidx * 4 + c]; }
        v++;
      }
      if (i < k - 1) { const b0 = v - 2; idx[t++] = b0; idx[t++] = b0 + 1; idx[t++] = b0 + 2; idx[t++] = b0 + 1; idx[t++] = b0 + 3; idx[t++] = b0 + 2; }
    }
    q += k;
  }
  const anchor = new Int32Array(ng).fill(-1);
  for (const g of G) anchor.set(g.anchor, g.base);
  S.time.skin = T1 - T0; S.time.ao = T2 - T1; S.time.arrays = performance.now() - T2;
  return {pos, nor, aOut, aH, aS, aG, sI, sW, idx, ng, anchor, tris: ni / 3};
}
// which bones each guide point follows, and which body point it moves with
function skinGuides(F, G) {
  const data = F.data, nb = data.bones.length, BO = data.bone, BW = data.bonew, P = F.P, N = F.N;
  const w = new Float32Array(nb), top = [];
  for (const g of G) {
    g.bi = new Uint8Array(g.n * 4); g.bw8 = new Uint8Array(g.n * 4); g.anchor = new Int32Array(g.n).fill(-1);
    w.fill(0); w[F.HEAD] = 1;
    let anchor = -1;
    for (let i = 0; i < g.n; i++) {
      const x = g.P[i * 3], y = g.P[i * 3 + 1], z = g.P[i * 3 + 2];
      if (y < F.chinY + 0.15) {
        let v = F.nearest(x, y, z);
        if (v < 0 && y < F.shoulderY) v = F.nearestFar(x, y, z);       // hair hanging in the air in front of the chest: it moves with the chest
        if (v >= 0) {
          const dist = (x - P[v * 3]) * N[v * 3] + (y - P[v * 3 + 1]) * N[v * 3 + 1] + (z - P[v * 3 + 2]) * N[v * 3 + 2];
          if (dist < 0.7) anchor = v;
          if (dist < 0.3) {
            const k = 0.45 * (1 - clamp(dist / 0.3));
            for (let b = 0; b < nb; b++) w[b] *= 1 - k;
            for (let c = 0; c < 4; c++) w[BO[v * 4 + c]] += k * BW[v * 4 + c] / 255;
          }
        }
      }
      g.anchor[i] = anchor;
      // the four strongest, as bytes that sum to 255
      top.length = 0;
      for (let b = 0; b < nb; b++) if (w[b] > 0.004) top.push(b);
      top.sort((a, b) => w[b] - w[a]);
      let s = 0;
      for (let c = 0; c < 4 && c < top.length; c++) s += w[top[c]];
      let left = 255;
      for (let c = 0; c < 4; c++) {
        const b = top[c], q = b === undefined ? 0 : c === Math.min(3, top.length - 1) ? left : Math.round(w[b] / s * 255);
        g.bi[i * 4 + c] = b === undefined ? 0 : b; g.bw8[i * 4 + c] = q; left -= q;
      }
    }
  }
}
// soft shadow inside the hair: how much hair lies between a point and the outside
function densityAO(F, st, aoK = 0.022) {
  const C = F.C, cs = 0.07, X0 = C[0] - 3, Y0 = F.mark.waist - 1, Z0 = C[2] - 3, nx = Math.ceil(6 / cs), ny = Math.ceil((F.top + 2 - Y0) / cs), nz = Math.ceil(6 / cs);
  const grid = new Float32Array(nx * ny * nz);
  const id = (x, y, z) => { const i = Math.floor((x - X0) / cs), j = Math.floor((y - Y0) / cs), k = Math.floor((z - Z0) / cs); return i < 0 || j < 0 || k < 0 || i >= nx || j >= ny || k >= nz ? -1 : (j * nz + k) * nx + i; };
  let total = 0;
  for (const s of st) { const P = s.P, wgt = s.w / 0.03; total += P.length / 3; for (let i = 0; i < P.length; i += 3) { const c = id(P[i], P[i + 1], P[i + 2]); if (c >= 0) grid[c] += wgt; } }
  const out = new Float32Array(total);
  let q = 0;
  for (const s of st) {
    const P = s.P;
    for (let i = 0; i < P.length; i += 3) {
      let ox = P[i] - C[0], oy = P[i + 1] < F.chinY ? 0.25 : P[i + 1] - C[1], oz = P[i + 2] - C[2];
      const ol = hyp(ox, oy, oz) || 1; ox /= ol; oy /= ol; oz /= ol;
      let sum = 0;
      for (let k = 1; k <= 4; k++) { const c = id(P[i] + ox * cs * k, P[i + 1] + oy * cs * k, P[i + 2] + oz * cs * k); if (c >= 0) sum += grid[c] / k; }
      out[q++] = Math.exp(-aoK * sum);
    }
  }
  return out;
}
// the scalp cap: the head's own triangles where hair grows, a hair's breadth out, painted in the root colour
function capArrays(F, maskFn, o = {}) {
  const data = F.data, P = F.P, N = F.N, tri = data.tri, n = F.n;
  const m = new Float32Array(n).fill(-1), map = new Int32Array(n).fill(-1);
  const C = F.C;
  for (let i = 0; i < n; i++) {
    if (F.wh[i] + F.wn[i] < (o.all ? 0.15 : 0.4)) continue;
    const u = nrm([P[i * 3] - C[0], P[i * 3 + 1] - C[1], P[i * 3 + 2] - C[2]]);
    const az = Math.atan2(u[0], u[2]) * 180 / PI, yrel = (P[i * 3 + 1] - F.eyeY) / F.H;
    m[i] = maskFn(u, az, yrel, i);
  }
  const keep = [];
  for (let t = 0; t < tri.length; t += 3) {
    const a = tri[t], b = tri[t + 1], c = tri[t + 2];
    if (m[a] < 0 || m[b] < 0 || m[c] < 0) continue;
    let on = Math.max(m[a], m[b], m[c]) > 0.003;
    if (!on && o.subdiv) { const p = [0, 1, 2].map(q => (P[a * 3 + q] + P[b * 3 + q] + P[c * 3 + q]) / 3), u = nrm([p[0] - C[0], p[1] - C[1], p[2] - C[2]]); on = maskFn(u, Math.atan2(u[0], u[2]) * 180 / PI, (p[1] - F.eyeY) / F.H, -1, p) > 0.003; }
    if (on) keep.push(a, b, c);
  }
  if (!keep.length) return null;
  if (o.subdiv) return capFine(F, maskFn, o, keep);
  const verts = [];
  for (const i of keep) if (map[i] < 0) { map[i] = verts.length; verts.push(i); }
  const k = verts.length, pos = new Float32Array(k * 3), nor = new Float32Array(k * 3), rest = new Float32Array(k * 3), aM = new Float32Array(k), sI = new Uint8Array(k * 4), sW = new Uint8Array(k * 4);
  const lift = o.lift ?? 0.006;
  verts.forEach((i, j) => {
    for (let c = 0; c < 3; c++) { pos[j * 3 + c] = P[i * 3 + c] + N[i * 3 + c] * lift; nor[j * 3 + c] = N[i * 3 + c]; rest[j * 3 + c] = P[i * 3 + c]; }
    aM[j] = clamp(m[i]);
    for (let c = 0; c < 4; c++) { sI[j * 4 + c] = data.bone[i * 4 + c]; sW[j * 4 + c] = data.bonew[i * 4 + c]; }
  });
  const idx = new Uint32Array(keep.length); keep.forEach((i, j) => { idx[j] = map[i]; });
  const tv = new Int32Array(k * 3), tw = new Float32Array(k * 3);
  verts.forEach((i, j) => { tv[j * 3] = tv[j * 3 + 1] = tv[j * 3 + 2] = i; tw[j * 3] = 1; });
  return {pos, nor, rest, aM, sI, sW, idx, tv, tw, lift, cover: o.cover ?? 1, stub: o.stub ?? 0.3, rows: o.rows || [0, 1, 0, 0], design: o.design || [0, 1, 0, 0], dcol: o.dcol || '#ff2e88', tris: keep.length / 3};
}
// a finer cap (beards: the moustache and the soul patch are smaller than the head's own triangles): every kept triangle cut
// into 4^level, each new point kept as three weights on its triangle's corners (follow() moves it with them)
function capFine(F, maskFn, o, keep) {
  const data = F.data, P = F.P, N = F.N, C = F.C, L = 1 << o.subdiv, per = (L + 1) * (L + 2) / 2, nt = keep.length / 3;
  const k = nt * per, pos = new Float32Array(k * 3), nor = new Float32Array(k * 3), rest = new Float32Array(k * 3), aM = new Float32Array(k), sI = new Uint8Array(k * 4), sW = new Uint8Array(k * 4);
  const tv = new Int32Array(k * 3), tw = new Float32Array(k * 3), idx = [], lift = o.lift ?? 0.006;
  let v = 0;
  for (let t = 0; t < nt; t++) {
    const a = keep[t * 3], b = keep[t * 3 + 1], c = keep[t * 3 + 2], base = v, at = [];
    for (let i = 0; i <= L; i++) for (let j = 0; j <= L - i; j++) {
      const wb = i / L, wc = j / L, wa = 1 - wb - wc;
      const p = [0, 1, 2].map(q => P[a * 3 + q] * wa + P[b * 3 + q] * wb + P[c * 3 + q] * wc), nn = nrm([0, 1, 2].map(q => N[a * 3 + q] * wa + N[b * 3 + q] * wb + N[c * 3 + q] * wc));
      const u = nrm([p[0] - C[0], p[1] - C[1], p[2] - C[2]]);
      aM[v] = clamp(maskFn(u, Math.atan2(u[0], u[2]) * 180 / PI, (p[1] - F.eyeY) / F.H, -1, p));
      for (let q = 0; q < 3; q++) { rest[v * 3 + q] = p[q]; nor[v * 3 + q] = nn[q]; pos[v * 3 + q] = p[q] + nn[q] * lift; }
      tv[v * 3] = a; tv[v * 3 + 1] = b; tv[v * 3 + 2] = c; tw[v * 3] = wa; tw[v * 3 + 1] = wb; tw[v * 3 + 2] = wc;
      const src = wa >= wb && wa >= wc ? a : wb >= wc ? b : c;
      for (let q = 0; q < 4; q++) { sI[v * 4 + q] = data.bone[src * 4 + q]; sW[v * 4 + q] = data.bonew[src * 4 + q]; }
      at.push([i, j]); v++;
    }
    const id = (i, j) => base + at.findIndex(e => e[0] === i && e[1] === j);
    for (let i = 0; i < L; i++) for (let j = 0; j < L - i; j++) {
      idx.push(id(i, j), id(i + 1, j), id(i, j + 1));
      if (j < L - i - 1) idx.push(id(i + 1, j), id(i + 1, j + 1), id(i, j + 1));
    }
  }
  return {pos, nor, rest, aM, sI, sW, idx: Uint32Array.from(idx), tv, tw, lift, cover: o.cover ?? 1, stub: o.stub ?? 0.3, rows: o.rows || [0, 1, 0, 0], design: o.design || [0, 1, 0, 0], dcol: o.dcol || '#ff2e88', tris: idx.length / 3};
}
// the typed arrays of a plan (to hand over from the worker without copying)
function buffersOf(Pl) {
  const out = [];
  for (const part of [Pl.strands, Pl.cap]) if (part) for (const v of Object.values(part)) if (ArrayBuffer.isView(v)) out.push(v.buffer);
  return out;
}

// ------------------------------------------------------------------------------------------------ the plan of one style (no three.js)
// fields: one per figure; plans: the arrays of a style, kept (a few) so picking a style again is instant
export function makePlanner(data) { return planner(data); }   // for tests (node): the arrays without three.js
function planner(data) {
  const fields = {};
  const field = who => fields[who] || (fields[who] = makeField(data, who));
  function plan(who, kind, id) {
    const t0 = performance.now();
    let raw = STYLES[id];
    if (raw && (raw.kind || 'hair') !== kind) raw = null;
    const known = !!raw;
    raw = raw || (kind === 'hair' ? STYLES['default.' + who] : STYLES['default.' + kind]);
    if (!raw) return {none: true, known};
    const st = prep(raw, who);
    if (st.family === 'bald' || st.family === 'none') return {none: true, known};
    const F = field(who);
    const S = new Strands(F, rng(hash(who + kind + id)));
    const t1 = performance.now();
    const R = BUILD[kind];
    const res = R ? R(null, S, F, st) : null;
    S.time.field = t1 - t0; S.time.grow = performance.now() - t1 - (S.time.cap || 0);
    const cap = res?.cap || null, extra = res?.extra || {};
    let segs = 0; for (const s of S.strands) segs += s.P.length / 3 - 1;
    const MAXT = 196000 - (cap ? cap.tris : 0);                // all of it, the cap too, stays under about 200,000 triangles
    if (segs * 2 > MAXT) {                                    // too many: drop some at random, the rest a little wider
      const keep = MAXT / (segs * 2), wk = Math.min(1.5, Math.sqrt(1 / keep)), r = rng(segs);
      const thin = s => s.kind === 0 || s.kind === 2;
      S.strands = S.strands.filter(s => !thin(s) || r() < keep);
      for (const s of S.strands) if (thin(s)) { s.w *= wk; s.tw *= wk; }
    }
    const strands = S.strands.length ? strandArrays(S, F, extra) : null;
    if (!strands && !cap) return {none: true, known};
    const style = {family: st.family, name: st.name, who: st.who, reach: st.reach, gather: st.gather, dye: st.dye || null};
    return {who, kind, id, known, C: F.C.slice(), style, extra: {spec: extra.spec, tipFrom: extra.tipFrom, sway: extra.sway, design: extra.design || null, dcol: extra.dcol || null, acc: extra.acc || null},
      strands, cap, nStrands: S.strands.length, nGuides: S.guides.length, triangles: (strands ? strands.tris : 0) + (cap ? cap.tris : 0),
      time: Object.assign({}, S.time, {all: performance.now() - t0})};
  }
  return {field, plan};
}

// ------------------------------------------------------------------------------------------------ meshes (three.js) from a plan
function strandMesh(THREE, A, Pl) {
  const geo = new THREE.BufferGeometry(), X = Pl.extra;
  geo.setAttribute('position', new THREE.BufferAttribute(A.pos, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(A.nor, 4, true));
  geo.setAttribute('aOut', new THREE.BufferAttribute(A.aOut, 4, true));
  geo.setAttribute('aH', new THREE.BufferAttribute(A.aH, 4));
  geo.setAttribute('aS', new THREE.BufferAttribute(A.aS, 3));
  geo.setAttribute('aG', new THREE.BufferAttribute(A.aG, 1));
  geo.setAttribute('skinIndex', new THREE.BufferAttribute(A.sI, 4));
  geo.setAttribute('skinWeight', new THREE.BufferAttribute(A.sW, 4, true));
  geo.setIndex(new THREE.BufferAttribute(A.idx, 1));
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(...Pl.C), 12);
  // follow: a texture of moves, one texel per guide point
  const TW = 1024, TH = Math.max(1, Math.ceil(A.ng / TW)), dd = new Float32Array(TW * TH * 4);
  const tex = new THREE.DataTexture(dd, TW, TH, THREE.RGBAFormat, THREE.FloatType);
  tex.needsUpdate = true;
  const uniforms = THREE.UniformsUtils.merge([THREE.UniformsLib.lights, {
    uRoot: {value: new THREE.Color()}, uTip: {value: new THREE.Color()}, uEnv: {value: new THREE.Color(0.32, 0.3, 0.36)}, uSpec: {value: X.spec ?? 1}, uTipFrom: {value: X.tipFrom ?? 0.3},
    uDelta: {value: null}, uPx: {value: 800}, uTime: {value: 0}, uSway: {value: X.sway ?? 0},
    uAcc: {value: new THREE.Color(X.acc || '#333333')}, uC: {value: new THREE.Vector3(...Pl.C)}, uDesign: {value: new THREE.Vector4(...(X.design || [0, 1, 0, 1]))}, uDCol: {value: new THREE.Color(X.dcol || '#ff2e88')},
  }]);
  uniforms.uDelta.value = tex;
  // only the style's own design is compiled (a small shader compiles fast; all designs at once took many seconds on some PCs)
  const defines = {DTYPE: X.design ? X.design[0] | 0 : 0};
  const mat = new THREE.ShaderMaterial({uniforms, defines, vertexShader: VERT, fragmentShader: FRAG.replace('DESIGN', DESIGN), lights: true, side: THREE.DoubleSide, alphaToCoverage: true});
  const depth = new THREE.ShaderMaterial({uniforms, vertexShader: '#define DEPTH\n' + VERT, fragmentShader: DEPTH_FRAG, side: THREE.DoubleSide});
  const mesh = new THREE.SkinnedMesh(geo, mat);
  mesh.customDepthMaterial = depth; mesh.castShadow = true; mesh.receiveShadow = true; mesh.frustumCulled = false;
  mesh.name = 'hair-strands'; mesh.renderOrder = 2;
  const vp = new THREE.Vector4();
  mesh.onBeforeRender = (renderer) => { renderer.getCurrentViewport(vp); uniforms.uPx.value = vp.w || 800; };
  return {mesh, tex, uniforms};
}
function capMeshOf(THREE, A, Pl) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(A.pos), 3));     // its own copy: follow() moves it
  geo.setAttribute('normal', new THREE.BufferAttribute(A.nor, 3));
  geo.setAttribute('aRest', new THREE.BufferAttribute(A.rest, 3));
  geo.setAttribute('aM', new THREE.BufferAttribute(A.aM, 1));
  geo.setAttribute('skinIndex', new THREE.BufferAttribute(A.sI, 4));
  geo.setAttribute('skinWeight', new THREE.BufferAttribute(A.sW, 4, true));
  geo.setIndex(new THREE.BufferAttribute(A.idx, 1));
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(...Pl.C), 12);
  const uniforms = THREE.UniformsUtils.merge([THREE.UniformsLib.lights, {
    uRoot: {value: new THREE.Color()}, uEnv: {value: new THREE.Color(0.32, 0.3, 0.36)}, uCover: {value: A.cover}, uStub: {value: A.stub},
    uC: {value: new THREE.Vector3(...Pl.C)}, uRows: {value: new THREE.Vector4(...A.rows)}, uDesign: {value: new THREE.Vector4(...A.design)}, uDCol: {value: new THREE.Color(A.dcol)},
  }]);
  const mat = new THREE.ShaderMaterial({uniforms, defines: {DTYPE: A.design[0] | 0, ROWS: A.rows[0] > 0.5 ? 1 : 0}, vertexShader: CAP_VERT, fragmentShader: CAP_FRAG.replace('DESIGN', DESIGN), lights: true, transparent: true, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2});
  const mesh = new THREE.SkinnedMesh(geo, mat);
  mesh.name = 'hair-cap'; mesh.renderOrder = 1; mesh.frustumCulled = false; mesh.receiveShadow = true;
  return {mesh, uniforms};
}
function realize(THREE, Pl, spec, t0) {
  const parts = Pl.strands ? strandMesh(THREE, Pl.strands, Pl) : null, cap = Pl.cap ? capMeshOf(THREE, Pl.cap, Pl) : null;
  const meshes = [];
  if (cap) meshes.push(cap.mesh);
  if (parts) meshes.push(parts.mesh);
  // the style's own colours (dyed styles) unless the caller asks for its own (spec.ownColour)
  const dye = Pl.style.dye && !spec.ownColour ? Pl.style.dye : null;
  let root = dye ? dye[0] : spec.root, tip = dye ? (dye[1] || dye[0]) : spec.tip;
  const out = {
    mesh: parts ? parts.mesh : cap.mesh, meshes, triangles: Pl.triangles, strands: Pl.nStrands, guides: Pl.nGuides, style: Pl.style, known: Pl.known, time: Pl.time,
    recolor(r, t) {
      root = r; tip = t;
      const a = new THREE.Color(r || '#2a1d16'), b = new THREE.Color(t || r || '#2a1d16');
      if (parts) { parts.uniforms.uRoot.value.copy(a); parts.uniforms.uTip.value.copy(b); }
      if (cap) cap.uniforms.uRoot.value.copy(a).multiplyScalar(0.85);
    },
    follow(shape) {
      if (!shape || shape.who !== Pl.who) return;
      followPlan(Pl, shape, parts, cap);
    },
    update(dt, t) { if (parts) parts.uniforms.uTime.value = t; },
    env(color) { if (parts) parts.uniforms.uEnv.value.set(color); if (cap) cap.uniforms.uEnv.value.set(color); },
    dispose() { for (const m of meshes) { m.geometry.dispose(); m.material.dispose(); m.customDepthMaterial?.dispose(); } parts?.tex.dispose(); },
  };
  out.recolor(root, tip);
  out.ms = performance.now() - t0;
  return out;
}
// moves hair with the body's sliders: every guide point by its body point's move, and out of a bigger body along its normal
function followPlan(Pl, shape, parts, cap) {
  const sp = shape.pos, sb = shape.base, sn = shape.nor;
  if (parts) {
    const A = Pl.strands, d = parts.tex.image.data, an = A.anchor, rest = A.rest;
    for (let g = 0; g < A.ng; g++) {
      const a = an[g], o = g * 4; if (a < 0) continue;
      let dx = sp[a * 3] - sb[a * 3], dy = sp[a * 3 + 1] - sb[a * 3 + 1], dz = sp[a * 3 + 2] - sb[a * 3 + 2];
      // how far over the body this point lay at rest; when the body grows past it, it goes out along the new normal
      const px = rest[g * 4] + dx, py = rest[g * 4 + 1] + dy, pz = rest[g * 4 + 2] + dz, keep = rest[g * 4 + 3];
      const h = (px - sp[a * 3]) * sn[a * 3] + (py - sp[a * 3 + 1]) * sn[a * 3 + 1] + (pz - sp[a * 3 + 2]) * sn[a * 3 + 2];
      if (h < keep) { const k = keep - h; dx += sn[a * 3] * k; dy += sn[a * 3 + 1] * k; dz += sn[a * 3 + 2] * k; }
      d[o] = dx; d[o + 1] = dy; d[o + 2] = dz;
    }
    parts.tex.needsUpdate = true;
  }
  if (cap) {
    const A = cap.mesh.geometry.attributes.position, P = A.array, V = Pl.cap.tv, Wt = Pl.cap.tw, lift = Pl.cap.lift, n = V.length / 3;
    for (let j = 0; j < n; j++) {
      const a = V[j * 3], b = V[j * 3 + 1], c = V[j * 3 + 2], wa = Wt[j * 3], wb = Wt[j * 3 + 1], wc = Wt[j * 3 + 2];
      for (let q = 0; q < 3; q++) P[j * 3 + q] = sp[a * 3 + q] * wa + sp[b * 3 + q] * wb + sp[c * 3 + q] * wc + (sn[a * 3 + q] * wa + sn[b * 3 + q] * wb + sn[c * 3 + q] * wc) * lift;
    }
    A.needsUpdate = true;
  }
}
// ------------------------------------------------------------------------------------------------ the maker
// build(): at once (blocks while it grows: 50-250 ms); buildAsync(): grown in a worker, the page never waits. Plans are kept,
// so a style picked again comes at once either way.
export function makeHair(THREE, data, opts = {}) {
  const P = planner(data), cache = new Map(), MAXB = 96e6, shapes = {};
  const restShape = who => shapes[who] || (shapes[who] = new Shape(data, who));          // the figure at rest: no head field needed here
  const keyOf = (who, kind, id) => who + '|' + kind + '|' + (id || '');
  function keep(key, Pl) {
    cache.delete(key); cache.set(key, Pl);
    let bytes = 0; for (const v of cache.values()) bytes += v.bytes || (v.bytes = buffersOf(v).reduce((s, b) => s + b.byteLength, 0));
    for (const [k, v] of cache) { if (bytes <= MAXB || cache.size <= 1) break; cache.delete(k); bytes -= v.bytes; }
  }
  function prepPlan(Pl) {                                       // the rest heights for follow(), once per plan
    if (Pl.strands && !Pl.strands.rest) {
      const A = Pl.strands, R = A.rest = new Float32Array(A.ng * 4), done = new Uint8Array(A.ng);
      const base = restShape(Pl.who), BP = base.base, BN = base.nor;
      for (let v = 0; v < A.aG.length; v += 2) {
        const g = A.aG[v] | 0; if (done[g]) continue; done[g] = 1;
        const x = A.pos[v * 3], y = A.pos[v * 3 + 1], z = A.pos[v * 3 + 2], a = A.anchor[g];
        R[g * 4] = x; R[g * 4 + 1] = y; R[g * 4 + 2] = z;
        R[g * 4 + 3] = a >= 0 ? Math.max(0.02, (x - BP[a * 3]) * BN[a * 3] + (y - BP[a * 3 + 1]) * BN[a * 3 + 1] + (z - BP[a * 3 + 2]) * BN[a * 3 + 2]) : 0;
      }
    }
    return Pl;
  }
  function planOf(who, kind, id) {
    const key = keyOf(who, kind, id);
    let Pl = cache.get(key);
    if (!Pl) { Pl = P.plan(who, kind, id); keep(key, Pl); } else { cache.delete(key); cache.set(key, Pl); }
    return Pl;
  }
  function build(who, kind, spec = {}) {
    const t0 = performance.now();
    const Pl = planOf(who, kind, spec.id || '');
    if (Pl.none) return null;
    return realize(THREE, prepPlan(Pl), spec, t0);
  }
  // ---- the worker: the same file, run as a module worker
  let W = null, wBroken = !!opts.noWorker, n = 0;
  const pending = new Map(), latest = new Map();
  function worker() {
    if (W || wBroken) return W;
    try {
      W = new Worker(new URL(import.meta.url), {type: 'module', name: 'hair'});
      const buf = data.quad.buffer;
      W.postMessage({type: 'init', buf: buf.slice(0)});
      W.onmessage = e => { const m = e.data, p = pending.get(m.n); if (!p) return; pending.delete(m.n); if (m.error) { p.fail(m.error); return; } keep(p.key, m.plan); p.done(m.plan); };
      W.onerror = e => { e.preventDefault?.(); wBroken = true; W = null; for (const p of pending.values()) p.fail('worker'); pending.clear(); };
    } catch (e) { wBroken = true; W = null; }
    return W;
  }
  function planAsync(who, kind, id) {
    const key = keyOf(who, kind, id), have = cache.get(key);
    if (have) { cache.delete(key); cache.set(key, have); return Promise.resolve(have); }
    for (const p of pending.values()) if (p.key === key) return p.promise;
    const w = worker();
    if (!w) return new Promise(res => setTimeout(() => res(planOf(who, kind, id)), 0));
    const k = ++n; let done, fail;
    const promise = new Promise((a, b) => { done = a; fail = b; });
    pending.set(k, {key, promise, done, fail: why => { wBroken = true; W?.terminate(); W = null; try { done(planOf(who, kind, id)); } catch (e) { fail(e); } }});
    w.postMessage({type: 'plan', n: k, who, kind, id});
    return promise;
  }
  // resolves to the result, null (bald, shaved off), or undefined when a newer request for the same figure and kind came first
  async function buildAsync(who, kind, spec = {}) {
    const t0 = performance.now(), slot = who + '|' + kind, mine = {};
    latest.set(slot, mine);
    const Pl = await planAsync(who, kind, spec.id || '');
    if (latest.get(slot) !== mine) return undefined;
    if (Pl.none) return null;
    return realize(THREE, prepPlan(Pl), spec, t0);
  }
  // grows styles ahead (for example the ones next to the picked one), without showing them
  function prefetch(who, kind, ids) { for (const id of [].concat(ids)) planAsync(who, kind, id).catch(() => {}); }
  function warm() { worker(); }
  return {build, buildAsync, prefetch, warm, field: P.field, styles: STYLES, known: id => !!STYLES[id],
    dispose() { W?.terminate(); W = null; cache.clear(); }};
}
// in a worker: plans on request
if (typeof WorkerGlobalScope !== 'undefined' && typeof self !== 'undefined' && self instanceof WorkerGlobalScope) {
  let PL = null;
  self.onmessage = e => {
    const m = e.data;
    if (m.type === 'init') { PL = planner(parse(m.buf)); return; }
    if (m.type === 'plan') {
      try { const plan = PL.plan(m.who, m.kind, m.id); self.postMessage({n: m.n, plan}, buffersOf(plan)); }
      catch (err) { self.postMessage({n: m.n, error: String(err && err.stack || err)}); }
    }
  };
}

// ------------------------------------------------------------------------------------------------ gathered hair, braids, rows, ropes
const dirPA = (pol, az) => { const p = pol * PI / 180, a = az * PI / 180; return [Math.sin(p) * Math.sin(a), Math.cos(p), Math.sin(p) * Math.cos(a)]; };
const shell = (F, u, e = 0) => { const r = F.rad(u[0], u[1], u[2]) + e; return [F.C[0] + u[0] * r, F.C[1] + u[1] * r, F.C[2] + u[2] * r]; };
const DOWN = [0, -1, 0];
// where a ponytail, bun or braid is tied: on the scalp, the direction out of it
function tiePoint(F, at, side = 0) {
  const sd = side || 1;
  const u = nrm(side ? ({high: dirPA(36, 68 * sd), top: dirPA(30, 62 * sd), mid: dirPA(80, 112 * sd), low: dirPA(108, 128 * sd), side: dirPA(100, 118 * sd)}[at] || dirPA(80, 112 * sd))
    : ({top: dirPA(14, 180), high: dirPA(38, 180), mid: dirPA(80, 180), low: dirPA(116, 180), side: dirPA(104, 130)}[at] || dirPA(80, 180)));
  return {u, G: shell(F, u, 0.015)};
}
// a band around a tie: dark rings
function band(S, F, c, axis, rad, k = 3) {
  const e1 = nrm(cross(axis, Math.abs(axis[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), e2 = cross(axis, e1);
  const g = S.guide(new Float32Array([c[0], c[1], c[2]]));
  for (let j = 0; j < k; j++) {
    const pts = new Float32Array(25 * 3), off = (j - (k - 1) / 2) * 0.022;
    for (let i = 0; i < 25; i++) { const a = i / 24 * TAU; for (let q = 0; q < 3; q++) pts[i * 3 + q] = c[q] + axis[q] * off + (e1[q] * Math.cos(a) + e2[q] * Math.sin(a)) * rad; }
    S.add(g, pts, {w: 0.03, tw: 0.03, kind: 3, rootW: 1});
  }
}
// a hanging ponytail from a tie point
function ponytail(S, F, st, G, uG, at, o = {}) {
  const r = S.r, len = o.len, rMax = o.rMax ?? (0.17 + st.volume * 0.2 + st.curl * 0.06), tieR = o.tieR ?? 0.1;
  const d0 = nrm(o.d0 || ({top: [uG[0], uG[1] + 0.8, uG[2] - 0.2], high: [uG[0] * 0.8, uG[1] * 0.8 + 0.45, uG[2] * 0.8 - 0.35], mid: [uG[0], uG[1] - 0.2, uG[2] - 0.2], low: [uG[0] * 0.5, -1, uG[2] * 0.4], side: [uG[0] * 0.6, -1, 0.35]}[at] || uG));
  const T0 = [G[0] + uG[0] * 0.04, G[1] + uG[1] * 0.04, G[2] + uG[2] * 0.04];
  const stiff = o.stiff ?? (at === 'high' || at === 'top' ? 1.1 : 0.7);
  const radius = s => mix(tieR, rMax, sstep(0, 0.25, s * len)) * mix(1, 0.45, sstep(0.45, 1, s));
  const cpts = grow(F, T0, d0, {step: 0.03, len, bend: 0.2, body: true, bodyOff: rMax * 0.7,
    flow: (p, u, s, out) => { const k = stiff * Math.pow(1 - clamp(s * len / 0.6), 2); out[0] = d0[0] * k + u[0] * 0.05; out[1] = d0[1] * k - 1; out[2] = d0[2] * k + u[2] * 0.05; },
    off: s => radius(s) * 0.85});
  const clen = lengthOf(cpts), K = clamp(Math.round(clen / (st.curl > 0.05 ? 0.05 : 0.11)) + 2, 4, 64), C = resample(cpts, K), fr = frames(C, uG);
  const nT = o.guides ?? 46, tw = (r() - 0.5) * 1.5, out = [];
  for (let t = 0; t < nT; t++) {
    const a = r() * TAU, rho = Math.sqrt(r()) * (0.6 + 0.4 * r()), P = new Float32Array(K * 3), sd = r() * 100;
    for (let i = 0; i < K; i++) {
      const s = i / (K - 1), rr = radius(s) * rho, aa = a + tw * s;
      const nx = noise3(sd, s * 3, 0) * 0.04 * s, ny = noise3(0, sd, s * 3) * 0.04 * s;
      for (let q = 0; q < 3; q++) P[i * 3 + q] = C[i * 3 + q] + fr.N[i * 3 + q] * (Math.cos(aa) * rr + nx) + fr.B[i * 3 + q] * (Math.sin(aa) * rr + ny);
    }
    // every guide its own phase and a slightly different wave length: a full tail, not one wiggling ribbon with stripes
    const gp = P;
    for (let i = 1; i < K; i++) { const p = [gp[i * 3], gp[i * 3 + 1], gp[i * 3 + 2]]; collide(F, p, 0.01, true, 0.03); gp.set(p, i * 3); }
    const g = S.guide(gp); g.layer = rho; g.len = clen; out.push(g);
    if (st.curl > 0.05 || o.curl) g.curl = curlSpec(Math.max(st.curl, o.curl || 0) * 0.6, r() * TAU, 0.85 + 0.3 * r());
  }
  const per = Math.max(4, Math.round((o.strands ?? 1500) / nT)), w = o.width ?? (st.curl > 0.4 ? 0.04 : 0.032);
  for (const g of out) for (let c = 0; c < per; c++) {
    const P0 = [g.P[0] + (r() - 0.5) * 0.03, g.P[1] + (r() - 0.5) * 0.03, g.P[2] + (r() - 0.5) * 0.03];
    child(S, F, g, P0, {w: w * (0.75 + 0.5 * r()), clump: 0.3 + 0.3 * (1 - st.neat) + st.curl * 0.3, curl: st.curl, cut: 0.25});
  }
  band(S, F, T0, d0, tieR * 0.95);
  return {center: C, frames: fr};
}
// a three-strand braid along a path (points, resampled); up: the side that faces out at the start
function braid(S, F, path, up, W, o = {}) {
  const r = S.r, len = lengthOf(path), K = clamp(Math.round(len / 0.028) + 2, 6, 180), C = resample(path, K), fr = frames(C, up);
  const period = o.period ?? W * 2.6, per = o.strands ?? 34, wid = o.width ?? Math.max(0.012, W * 0.16);
  const Wf = o.Wf || (s => W * mix(1, 0.55, sstep(0.6, 1, s)));
  for (let k = 0; k < 3; k++) {
    const g = S.guide(C.slice(0, 3));
    for (let j = 0; j < per; j++) {
      const a = r() * TAU, rho = Math.sqrt(r()), P = new Float32Array(K * 3), ph0 = k * TAU / 3, sd = r();
      for (let i = 0; i < K; i++) {
        const s = i / (K - 1), w = Wf(s), t = s * len / period * TAU + ph0;
        const lat = Math.sin(t) * w * 0.42, dep = Math.sin(2 * t) * w * 0.16 + (o.raise ?? 0) * w;
        const sr = w * 0.3 * rho, aa = a + t * 0.5;
        for (let q = 0; q < 3; q++) P[i * 3 + q] = C[i * 3 + q] + fr.B[i * 3 + q] * (lat + Math.cos(aa) * sr) + fr.N[i * 3 + q] * (dep + Math.sin(aa) * sr * 0.7);
      }
      if (o.collide !== false) for (let i = 1; i < K; i++) { const p = [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]]; collide(F, p, o.off ?? 0.008, true, 0.02); P.set(p, i * 3); }
      S.add(g, P, {w: wid * (0.8 + 0.4 * r()), tw: wid * 0.6, seed: sd, rootW: 0.8});
    }
  }
  if (o.tie !== false) {
    const e = K - 1 - Math.round(K * 0.05), c = [C[e * 3], C[e * 3 + 1], C[e * 3 + 2]], t = [fr.T[e * 3], fr.T[e * 3 + 1], fr.T[e * 3 + 2]];
    band(S, F, c, t, Wf(1) * 0.35, 2);
    // the tuft below the tie
    const g = S.guide(new Float32Array(c));
    for (let j = 0; j < 40; j++) {
      const a = r() * TAU, l = 0.12 + r() * 0.2, P = new Float32Array(6 * 3), spread = 0.04 + r() * 0.05;
      for (let i = 0; i < 6; i++) { const s = i / 5; for (let q = 0; q < 3; q++) P[i * 3 + q] = c[q] + t[q] * l * s + (fr.N[e * 3 + q] * Math.cos(a) + fr.B[e * 3 + q] * Math.sin(a)) * spread * s; P[i * 3 + 1] -= 0.04 * s * s; }
      S.add(g, P, {w: wid, tw: wid * 0.2});
    }
  }
  return {C, fr, K};
}
// a path on the scalp through directions (great-circle pieces), lifted by e
function scalpPath(F, dirs, e, n = 40) {
  const pts = [], segs = dirs.length - 1;
  for (let i = 0; i <= n; i++) {
    const t = i / n * segs, k = Math.min(segs - 1, Math.floor(t)), f = t - k, a = dirs[k], b = dirs[k + 1];
    const om = Math.acos(clamp(dot(a, b), -1, 1)), so = Math.sin(om) || 1e-6;
    const u = om < 1e-4 ? a : nrm([0, 1, 2].map(q => (Math.sin((1 - f) * om) * a[q] + Math.sin(f * om) * b[q]) / so));
    pts.push(...shell(F, u, e));
  }
  return new Float32Array(pts);
}
// a bun: a coiled rope of hair around the tie
function bun(S, F, st, G, uG, o = {}) {
  const r = S.r, rb = o.size ?? (0.28 + 0.12 * st.volume), messy = o.messy ?? clamp(1 - st.neat), Bc = [G[0] + uG[0] * rb * 0.5, G[1] + uG[1] * rb * 0.5, G[2] + uG[2] * rb * 0.5];
  const e1 = nrm(cross(uG, Math.abs(uG[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), e2 = cross(uG, e1), turns = 2.3, M = 160, cl = [];
  for (let i = 0; i < M; i++) {
    const t = i / (M - 1), th = t * turns * TAU, rho = rb * mix(0.85, 0.22, t), h = rb * (0.1 + 0.55 * t);
    for (let q = 0; q < 3; q++) cl.push(Bc[q] + (e1[q] * Math.cos(th) + e2[q] * Math.sin(th)) * rho + uG[q] * (h - rb * 0.3));
  }
  const C = new Float32Array(cl), fr = frames(C, uG), g = S.guide(new Float32Array(G));
  const n = o.strands ?? 520, wid = o.width ?? 0.03;
  for (let j = 0; j < n; j++) {
    const t0 = r() * 0.5, t1 = Math.min(1, t0 + 0.35 + r() * 0.5), i0 = Math.floor(t0 * (M - 1)), i1 = Math.floor(t1 * (M - 1)), k = Math.max(3, Math.round((i1 - i0) / 3));
    const a = r() * TAU, rho = Math.sqrt(r()), sd = r() * 100, P = new Float32Array(k * 3), loop = messy * (r() < 0.25 ? 0.12 : 0.03);
    for (let i = 0; i < k; i++) {
      const s = i / (k - 1), ii = Math.round(mix(i0, i1, s)), t = ii / (M - 1), rt = rb * 0.5 * mix(1, 0.6, t) * rho, aa = a + t * 7;
      const bump = loop * Math.sin(PI * s) * (0.5 + noise3(sd, s * 2, 0));
      for (let q = 0; q < 3; q++) P[i * 3 + q] = C[ii * 3 + q] + fr.N[ii * 3 + q] * (Math.cos(aa) * rt + bump) + fr.B[ii * 3 + q] * (Math.sin(aa) * rt);
    }
    for (let i = 0; i < k; i++) { const p = [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]]; collide(F, p, 0.012, false); P.set(p, i * 3); }
    S.add(g, P, {w: wid * (0.75 + 0.5 * r()), tw: wid * 0.5, seed: sd});
  }
  // stray hairs out of a messy bun
  for (let j = 0; j < messy * 60; j++) {
    const i = Math.floor(r() * M), dir = nrm([fr.N[i * 3] + (r() - 0.5), fr.N[i * 3 + 1] + (r() - 0.5), fr.N[i * 3 + 2] + (r() - 0.5)]), l = 0.1 + r() * 0.25, P = new Float32Array(5 * 3);
    for (let k = 0; k < 5; k++) { const s = k / 4; for (let q = 0; q < 3; q++) P[k * 3 + q] = C[i * 3 + q] + dir[q] * l * s; P[k * 3 + 1] -= 0.06 * s * s; }
    S.add(g, P, {w: 0.012, tw: 0.004});
  }
  return {Bc, rb};
}
// rows on the scalp (cornrows): braids from the front hairline back to the nape (or to a knot)
function hairlineDir(F, az, extra = 0.05) {
  let lo = 0, hi = PI * 0.95;
  for (let it = 0; it < 22; it++) { const m = (lo + hi) / 2, u = dirPA(m * 180 / PI, az), Sp = shell(F, u), y = (Sp[1] - F.eyeY) / F.H; if (y > hairline(F, az) + extra) lo = m; else hi = m; }
  return dirPA(lo * 180 / PI, az);
}
function rows(S, F, st, o) {
  const r = S.r, n = o.count, W = o.W ?? clamp(1.9 / n, 0.08, 0.2), paths = [], spread = o.spread ?? Math.min(80, F.azEar - 14);
  for (let k = 0; k < n; k++) {
    const f = n === 1 ? 0 : k / (n - 1) * 2 - 1, az = f * spread;
    const a = hairlineDir(F, az, 0.04);
    // over the top, above the ear (never round it), to the nape or to a knot
    const knot = o.knots ? o.knots[f >= 0 ? 0 : 1] : o.knot;
    const end = knot || hairlineDir(F, 180 - f * 38, 0.12);
    const azEnd = Math.atan2(end[0], end[2]) * 180 / PI, azM = az + ((azEnd - az + 540) % 360 - 180) * 0.5;
    let mid = nrm(dirPA(mix(12, 62, Math.abs(f)), azM));
    if (o.zig) mid = nrm([mid[0] + 0.12 * (k % 2 ? 1 : -1), mid[1], mid[2]]);
    const pts = scalpPath(F, o.zig ? [a, nrm([a[0] * 0.6 + mid[0] * 0.4 + 0.08, a[1] * 0.6 + mid[1] * 0.4, a[2] * 0.6 + mid[2] * 0.4]), mid, nrm([mid[0] * 0.6 + end[0] * 0.4 - 0.08, mid[1] * 0.6 + end[1] * 0.4, mid[2] * 0.6 + end[2] * 0.4]), end] : [a, mid, end], W * 0.25, 48);
    const up = nrm([pts[0] - F.C[0], pts[1] - F.C[1], pts[2] - F.C[2]]);
    braid(S, F, pts, up, W, {strands: o.strands ?? 16, width: W * 0.22, tie: false, off: 0.004, period: W * 2.2, Wf: s => W * mix(0.7, 1, sstep(0, 0.15, s)) * (knot ? mix(1, 0.6, sstep(0.75, 1, s)) : 1), raise: 0.12});
    paths.push({pts, end: [pts[pts.length - 3], pts[pts.length - 2], pts[pts.length - 1]], u: end});
  }
  return paths;
}
// ropes: box braids, twists, locs, hanging from the scalp
function ropes(S, F, st, o) {
  const r = S.r, kind = {box: 1.0, twists: 1.2, locs: 1.4}[o.type] ?? 1.0, rad = o.rad, rY = st.reach ? reachY(F, st.reach) : F.shoulderY - 0.5;
  const n = o.count, ga = PI * (3 - Math.sqrt(5)), M = Math.round(n / 0.4);
  const pl = partLine(F, st.part);
  for (let i = 0; i < M; i++) {
    const y = 1 - 2 * (i + 0.5) / M, rr = Math.sqrt(1 - y * y), ph = i * ga, u = nrm([rr * Math.sin(ph), y, rr * Math.cos(ph)]);
    if (u[1] < -0.7) continue;
    const Sp = shell(F, u), az = Math.atan2(u[0], u[2]) * 180 / PI, yrel = (Sp[1] - F.eyeY) / F.H;
    if (yrel < hairline(F, az) + 0.06) continue;
    if (o.top && u[1] < 0.55) continue;
    const layer = r(), sd = r() * 100, toG = o.G && (!o.half || (yrel > 0.42 && u[2] > -0.35));
    const flow = (p, uu, s, out) => {
      const c = [0, 0, 0];
      if (toG) { const v = [o.G[0] - p[0], o.G[1] - p[1], o.G[2] - p[2]]; const l = hyp(...v); if (l > 1e-4) { c[0] = v[0] / l; c[1] = v[1] / l; c[2] = v[2] / l; } }
      else { const sg = uu[0] >= 0 ? 1 : -1, fw = sstep(0.1, 0.7, uu[2]), w = 1 - sstep(0.1, 0.8, s * len); const v = nrm(tang([sg * 0.8, -0.6, -0.3 - 1.4 * fw], uu)); c[0] = v[0] * w; c[1] = v[1] * w; c[2] = v[2] * w; }
      const g = toG ? 0 : 1.1 * sstep(0, 0.5, s * len);
      out[0] = c[0] * 0.7; out[1] = c[1] * 0.7 - g; out[2] = c[2] * 0.7;
    };
    const len = toG ? 3 : 9;
    const pts = grow(F, [Sp[0] + u[0] * rad, Sp[1] + u[1] * rad, Sp[2] + u[2] * rad], [u[0] * 0.2, -0.6, u[2] * 0.2 - 0.2], {step: 0.04, len, bend: 0.3, flow, off: () => rad * 0.9 + layer * rad * 1.2, bodyOff: rad * 1.2,
      hug: toG ? 0 : 0.9, reachY: toG ? null : rY - r() * 0.2, stop: toG ? (p => hyp(p[0] - o.G[0], p[1] - o.G[1], p[2] - o.G[2]) < 0.15) : null});
    const L = lengthOf(pts); if (L < 0.05) continue;
    const K = clamp(Math.round(L / 0.06) + 2, 3, 70);
    const P = resample(pts, K);
    const g = S.guide(P);
    S.add(g, P, {w: rad * 2 * (0.85 + 0.3 * r()), tw: rad * (o.type === 'locs' ? 1.6 : 1.0), kind, seed: sd, rootW: 0.7});
  }
}
// an afro or coils: a round mass of tight curls
function afro(S, F, st, o = {}) {
  const r = S.r, size = Math.min(o.size ?? (st.top / 1.0), 1.0), C = F.C;      // never wider than the head and about 8 cm
  const Ca = [C[0], C[1] + 0.15 + size * 0.15, C[2] - 0.08], Rx = 1.0 + size * 0.75, Ry = 0.95 + size * 0.65, Rz = 1.02 + size * 0.7;
  const roots = [], ga = PI * (3 - Math.sqrt(5)), n = o.count ?? 9000, M = Math.round(n / 0.42);
  for (let i = 0; i < M; i++) {
    const y = 1 - 2 * (i + 0.5) / M, rr = Math.sqrt(1 - y * y), ph = i * ga, u = nrm([rr * Math.sin(ph), y, rr * Math.cos(ph)]);
    if (u[1] < -0.75) continue;
    const Sp = shell(F, u), az = Math.atan2(u[0], u[2]) * 180 / PI, yrel = (Sp[1] - F.eyeY) / F.H, hl = hairline(F, az);
    const m = sstep(hl - 0.02, hl + 0.1, yrel); if (r() > m) continue;
    roots.push({u, Sp, yrel, hl});
  }
  const g0 = S.guide(new Float32Array(C));
  const wid = 0.026;
  for (const R0 of roots) {
    const u = R0.u, Sp = R0.Sp, sd = r() * 100;
    // the outer surface along this direction (an ellipsoid round Ca), less near the face and the nape
    const d = nrm([Sp[0] - Ca[0], Sp[1] - Ca[1] + 0.1, Sp[2] - Ca[2]]);
    const k = 1 / Math.sqrt((d[0] / Rx) ** 2 + (d[1] / Ry) ** 2 + (d[2] / Rz) ** 2);
    const face = sstep(0.2, 0.75, u[2]) * (1 - sstep(0.2, 0.7, u[1])), low = 1 - sstep(R0.hl, R0.hl + 0.5, R0.yrel);
    const out = [Ca[0] + d[0] * k, Ca[1] + d[1] * k, Ca[2] + d[2] * k];
    let L = hyp(out[0] - Sp[0], out[1] - Sp[1], out[2] - Sp[2]) * (1 - 0.55 * face) * (1 - 0.5 * low) * (0.75 + 0.3 * r());
    L = Math.max(0.05, L);
    const K = clamp(Math.round(L / 0.045) + 2, 3, 18), P = new Float32Array(K * 3);
    const dir = nrm([d[0] * 0.7 + u[0] * 0.5, d[1] * 0.7 + u[1] * 0.5, d[2] * 0.7 + u[2] * 0.5]);
    const amp = 0.035 + 0.03 * r();
    for (let i = 0; i < K; i++) {
      const s = i / (K - 1), j = s * L, z = amp * sstep(0, 0.1, j);
      const p = [Sp[0] + dir[0] * j + z * noise3(sd, j * 9, 0), Sp[1] + dir[1] * j + z * noise3(j * 9, sd, 0), Sp[2] + dir[2] * j + z * noise3(0, j * 9, sd)];
      collide(F, p, 0.008, true, 0.03);
      P.set(p, i * 3);
    }
    S.add(g0, P, {w: wid * (0.8 + 0.4 * r()), tw: wid * 0.5, kind: 2, seed: sd, rootW: 0.8});
  }
}

// ------------------------------------------------------------------------------------------------ the families
function hairMask(F, st) {
  return (u, az, yrel) => { const hl = hairline(F, az); return sstep(hl - 0.04, hl + 0.1, yrel); };
}
const FAMILY = {
  // a strip of long hair on top, short or shaved sides
  fauxhawk: st => {
    const sw = st.strip ?? 0.28, inStrip = R0 => Math.abs(R0.u[0]) < sw + 0.05 && R0.u[1] > -0.1, up = st.flow === 'up';
    return {lenFn: (R0, L) => { const w = 1 - sstep(sw, sw + 0.12, Math.abs(R0.u[0])); return mix(st.sides, st.top * mix(0.3, 1, sstep(-0.55, 0.25, R0.u[2])), w); },
      up: R0 => up && inStrip(R0) && R0.u[2] > -0.45, upLift: 1.0,
      comb: (R0, p, uu, s, c) => { if (!up || !inStrip(R0)) return false; const v = nrm([-p[0] * 1.5, 1.0 - s * 0.6, -0.45 - s * 0.6]); c[0] = v[0]; c[1] = v[1]; c[2] = v[2]; return true; }};
  },
  quiff: st => ({up: R0 => R0.u[2] > 0.25 && R0.u[1] > 0.3 && Math.abs(R0.u[0]) < 0.55, upLift: 0.7,
    comb: (R0, p, uu, s, c) => { if (!(R0.u[2] > 0.0 && Math.abs(R0.u[0]) < 0.6)) return false; const v = nrm([R0.u[0] * 0.3, 0.7 - s * 2.0, 0.2 - s * 1.8]); c[0] = v[0]; c[1] = v[1]; c[2] = v[2]; return true; },
    lenFn: (R0, L) => L * mix(0.75, 1.05, sstep(-0.2, 0.5, R0.u[2]))}),
  flattop: st => ({up: () => true, upLift: 2.2, stop: (p) => p[1] > F_TOP.y, comb: (R0, p, uu, s, c) => { c[0] = uu[0] * 0.2; c[1] = 1; c[2] = uu[2] * 0.2; return true; }}),
};
let F_TOP = {y: 0};
const BUILD = {
  hair(THREE, S, F, st) {
    const fam = st.family, r = S.r;
    const mask = hairMask(F, st);
    let cover = 1, stub = 0.25, rowsU = null, capCover = null;
    const avg = Math.max(st.top, st.sides, st.back);
    if (avg < 0.12) { cover = 0.9; stub = 0.7; }
    const ga = st.gather, rw = st.rows;
    const tieR = 0.1;
    if ((fam === 'afro' || fam === 'coils') && !(st.reach && st.reach !== 'ear' && st.top > 1.2)) {
      afro(S, F, st, {size: fam === 'coils' ? Math.min(0.5, st.top) : st.top});
      stub = 0.1;
    } else if (rw && (rw.type === 'cornrows')) {
      const n = clamp(rw.count || 8, 3, 16);
      let knot = null, hang = null, knots = null;
      if (ga && (ga.type === 'bun' || ga.type === 'knot' || ga.type === 'pony')) { const t = tiePoint(F, ga.at); knot = t.u; hang = t; }
      if (ga && (ga.type === 'twobraids' || ga.type === 'braid' || ga.type === 'dutch')) knots = ga.type === 'braid' ? [tiePoint(F, 'low').u, tiePoint(F, 'low').u] : [nrm(dirPA(112, 150)), nrm(dirPA(112, -150))];
      const paths = rows(S, F, st, {count: n, knot, knots, zig: st.zig});
      const rY = st.reach && !['ear', 'chin'].includes(st.reach) ? reachY(F, st.reach) : null;
      if (hang) {
        if (ga.type === 'pony') ponytail(S, F, st, hang.G, hang.u, ga.at, {len: ga.length / 10, rMax: 0.14});
        else bun(S, F, st, hang.G, hang.u, {size: 0.24 + st.volume * 0.1});
      } else if (knots) {                                           // the rows meet in one or two braids that hang down the back
        for (const u of ga.type === 'braid' ? [knots[0]] : knots) {
          const e = shell(F, u, 0.06), d0 = nrm([u[0] * 0.4, -1, Math.min(0, u[2]) * 0.3]);
          const pts = grow(F, e, d0, {step: 0.04, len: (ga.length || 40) / 10, bend: 0.25, flow: (q, uu, s, out) => { out[0] = uu[0] * 0.08; out[1] = -1.2; out[2] = Math.min(0, uu[2]) * 0.1; }, off: () => 0.1, reachY: rY, bodyOff: 0.09});
          braid(S, F, pts, u, 0.22, {strands: 40});
        }
      } else if (rY != null) {
        for (const p of paths) {                                    // the rows go on as hanging braids, from the nape
          const e = p.end, u = nrm([e[0] - F.C[0], e[1] - F.C[1], e[2] - F.C[2]]);
          const pts = grow(F, [e[0] + u[0] * 0.05, e[1] + u[1] * 0.05, e[2] + u[2] * 0.05], [u[0] * 0.3, -1, Math.min(0, u[2]) * 0.3], {step: 0.04, len: 8, bend: 0.25, flow: (q, uu, s, out) => { out[0] = uu[0] * 0.1; out[1] = -1; out[2] = Math.min(0, uu[2]) * 0.1; }, off: () => 0.08, reachY: rY - r() * 0.15, bodyOff: 0.07});
          braid(S, F, pts, u, clamp(1.9 / n, 0.08, 0.16) * 0.8, {strands: 14, period: 0.16});
        }
      }
      rowsU = null; cover = 0.5; stub = 0.6;                       // between the rows: the scalp, a little shaded (no painted stripes)
    } else if (rw && (rw.type === 'box' || rw.type === 'twists' || rw.type === 'locs')) {
      const n = clamp((rw.count || 90) * 2.6, 110, 240);
      let G = null;
      if (ga && ga.type !== 'none') { const t = tiePoint(F, ga.at); G = t.G; bun(S, F, st, t.G, t.u, {size: 0.3, strands: 300, width: 0.05}); }
      ropes(S, F, st, {type: rw.type, count: n, rad: rw.type === 'locs' ? 0.045 : rw.type === 'twists' ? 0.034 : (rw.count || 90) < 60 ? 0.028 : 0.034, G, half: ga && ga.type === 'halfup'});
      rowsU = [Math.round(Math.sqrt(n) * 1.2), 1.65, 0, 1]; cover = 0.95; stub = 0.4;
    } else if (ga && ['pony', 'bun', 'knot', 'braid', 'twoponies', 'twobuns', 'twobraids', 'halfup'].includes(ga.type)) {
      const two = ga.type.startsWith('two');
      const sides = two ? [1, -1] : [0];
      const ties = sides.map(sd => tiePoint(F, ga.type === 'halfup' ? 'high' : (ga.type === 'twobuns' && ga.at === 'mid' ? 'high' : ga.at), sd));
      // loose pieces: by the temples and in front of the ears only (framing the face), or the lower half of a half-up style
      const halfup = ga.type === 'halfup', azE = F.azEar;
      const loose = halfup ? (R0 => !(R0.yrel > 0.42 && R0.u[2] > -0.35))
        : (R0 => ga.loose > 0 && Math.abs(R0.az) > azE - 32 && Math.abs(R0.az) < azE + 6 && R0.yrel < R0.hl + 0.3 && r() < clamp(ga.loose * 1.3, 0, 0.5));
      const gatherFor = two ? (R0 => ties[R0.u[0] >= 0 ? 0 : 1].G) : (() => ties[0].G);
      const st2 = halfup ? Object.assign({}, st, {reach: st.reach || 'shoulder', flow: 'down'}) : Object.assign({}, st, {flow: st.flow === 'up' || st.flow === 'down' ? 'back' : st.flow});
      scalpHair(S, F, st2, {gatherFor, loose, tieR, frame: halfup ? 0 : 1.3, count: halfup ? 6400 : 5200});
      ties.forEach((t, k) => {
        const L = ga.length / 10;
        if (ga.type === 'pony' || ga.type === 'twoponies' || ga.type === 'halfup') ponytail(S, F, st, t.G, t.u, ga.type === 'halfup' ? 'mid' : ga.at, {len: ga.type === 'halfup' ? Math.min(L, 1.2) : L, strands: two ? 900 : 1500, guides: two ? 30 : 46});
        else if (ga.type === 'bun' || ga.type === 'knot' || ga.type === 'twobuns') bun(S, F, st, t.G, t.u, {size: (two ? 0.3 : 0.27) + st.volume * 0.12 + (ga.type === 'knot' ? -0.04 : 0), strands: two ? 420 : 520});
        else {                                                          // braid(s) from the tie, hanging
          const d0 = nrm([t.u[0] * 0.5, -1, t.u[2] * 0.3 + (two ? 0.25 : -0.1)]);
          const pts = grow(F, t.G, d0, {step: 0.04, len: L, bend: 0.2, flow: (q, uu, s, out) => { out[0] = d0[0] * (1 - s); out[1] = -1.2; out[2] = d0[2] * (1 - s); }, off: () => 0.09, bodyOff: 0.08});
          braid(S, F, pts, t.u, two ? 0.2 : 0.26, {strands: two ? 34 : 46});
          band(S, F, t.G, t.u, 0.08, 2);
        }
      });
    } else if (ga && ga.type === 'dutch') {                         // two braids lying on the scalp, then hanging
      const W = 0.22, paths = [];
      for (const sd of [1, -1]) {
        const a = hairlineDir(F, 22 * sd, 0.03), m = nrm(dirPA(40, 70 * sd)), b = nrm(dirPA(100, 140 * sd));
        paths.push({sd, pts: scalpPath(F, [a, m, b], W * 0.3, 40), b});
      }
      scalpHair(S, F, st, {gatherFor: R0 => { const p = paths[R0.u[0] >= 0 ? 0 : 1].pts; let best = 0, bd = 1e9; for (let i = 0; i < p.length; i += 3) { const d = (p[i] - R0.S[0]) ** 2 + (p[i + 1] - R0.S[1]) ** 2 + (p[i + 2] - R0.S[2]) ** 2 - i * 0.0004; if (d < bd) { bd = d; best = i; } } const j = Math.min(p.length - 3, best + 9); return [p[j], p[j + 1], p[j + 2]]; }, tieR: 0.09, count: 4200});
      for (const pth of paths) {
        const e = pth.pts.length - 3, end = [pth.pts[e], pth.pts[e + 1], pth.pts[e + 2]];
        const hang = grow(F, end, [pth.b[0] * 0.3, -1, 0.15], {step: 0.04, len: (ga.length || 30) / 10, bend: 0.2, flow: (q, uu, s, out) => { out[0] = uu[0] * 0.1; out[1] = -1.2; out[2] = 0.1; }, off: () => 0.1, bodyOff: 0.09});
        const all = new Float32Array(pth.pts.length + hang.length - 3); all.set(pth.pts); all.set(hang.subarray(3), pth.pts.length);
        const up = nrm([pth.pts[0] - F.C[0], pth.pts[1] - F.C[1], pth.pts[2] - F.C[2]]);
        braid(S, F, all, up, W, {strands: 44, raise: 0.1});
      }
    } else {
      if ((fam === 'quiff' || fam === 'pompadour') && st.flow === 'up') st.flow = 'back';
      const fk = {pompadour: 'quiff', mohawk: 'fauxhawk'}[fam] || fam;
      const fo = FAMILY[fk] ? (F_TOP.y = F.top + (st.top - 0.1) * 0.6, FAMILY[fk](st)) : {};
      scalpHair(S, F, st, fo);
    }
    const design = st.design ? [st.design.type, st.design.scale || 1, st.design.shaved ? 1 : 0, st.design.n || 1] : null;
    const tc = performance.now();
    const cap = capArrays(F, (u, az, yrel) => {
      let m = mask(u, az, yrel);
      if (st.fade) { const fl = st.fadeLine ?? 0.3, lower = 1 - sstep(fl - 0.1, fl + 0.3, yrel); const sideish = sstep(0.3, 0.7, Math.abs(u[0])) + sstep(-0.1, -0.6, u[2]); m *= 1 - 0.85 * st.fade * lower * clamp(sideish); }
      if (fam === 'mohawk') m *= mix(0.25, 1, 1 - sstep(0.22, 0.32, Math.abs(u[0])));
      return m;
    }, {cover: cover * 0.97, stub, design, dcol: st.design?.color, rows: rowsU});
    S.time.cap = performance.now() - tc;
    if (st.acc && (st.acc.type === 'band' || st.acc.type === 'knot')) headband(S, F, st);
    return {cap, extra: {design, dcol: st.design?.color, acc: st.acc?.color}};
  },
};

// ------------------------------------------------------------------------------------------------ beards, brows, lashes
// the face's own measures: the mouth line and half width, the cheek line from the sideburn to the mouth corner
function face(F) {
  if (F.face) return F.face;
  const yM = F.nose[1] - 0.36 * (F.nose[1] - F.chinY), mw = 0.25 * F.scale;
  F.face = {yM, mw};
  return F.face;
}
// how much beard grows at a point of the face (0..1), by the beard's areas
function beardMask(F, st, x, y, z, u) {
  const {yM, mw} = face(F), az = Math.abs(Math.atan2(u[0], u[2]) * 180 / PI), ax = Math.abs(x), s = F.scale;
  if (z < F.ear[2] - 0.05 && y > F.chinY - 0.1) return 0;                        // behind the ears: no beard
  if (u[1] > 0.05 && az < 60) return 0;
  // lips
  const lip = sstep(1.15, 0.9, hyp(x / (mw * 1.08), (y - yM + 0.01) / (0.095 * s)));
  // moustache: over the upper lip, under the nose
  const mo = (st.moustache ?? 0) * sstep(mw * 1.5, mw * 1.15, ax) * sstep(yM + 0.01 * s, yM + 0.05 * s, y) * sstep(F.nose[1] - 0.03 * s, F.nose[1] - 0.09 * s, y) * sstep(F.jawZ - 0.45, F.jawZ - 0.25, z);
  // the corners down to the chin (a horseshoe/goatee joins them)
  const corner = sstep(mw * 1.5, mw * 1.2, ax) * sstep(mw * 0.85, mw * 1.05, ax) * sstep(yM + 0.06 * s, yM - 0.02 * s, y) * sstep(F.chinY - 0.05, F.chinY + 0.1, y);
  // chin: under the lower lip down round the chin
  const chinW = 0.42 * s * (0.75 + 0.5 * (st.chin ?? 0));
  const ch = (st.chin ?? 0) * sstep(chinW * 1.15, chinW * 0.85, ax) * sstep(yM - 0.05 * s, yM - 0.12 * s, y) * sstep(F.chinY - 0.45 * s, F.chinY - 0.1 * s, y) * sstep(F.C[2] + 0.1, F.C[2] + 0.45, z);
  // jaw and cheeks: from the sideburn down to the chin, under the cheek line
  const sideburnY = F.ear[1] + 0.12 * s, cornerY = yM + 0.12 * s + (st.cheek ?? 0.4) * 0.22 * s;
  const t = clamp((az - 20) / (F.azEar - 14 - 20)), cheekY = mix(cornerY, sideburnY, t) + (st.cheek ?? 0.4) * 0.14 * s * Math.sin(PI * t);
  const jw = (st.jaw ?? 0) * sstep(cheekY + 0.04, cheekY - 0.04, y) * sstep(F.azEar - 6, F.azEar - 16, az) * sstep(mw * 0.9, mw * 1.3, ax) * sstep(F.chinY - 0.55 * s, F.chinY - 0.15 * s, y);
  // the neck: under the jaw down to the neck line
  const nk = (st.neck ?? 0) * sstep(F.chinY + 0.05, F.chinY - 0.1, y) * sstep(F.chinY - 0.25 * s - (st.neck ?? 0) * 0.45 * s, F.chinY - 0.15 * s - (st.neck ?? 0) * 0.35 * s, y) * sstep(-0.2, 0.15, u[2]);
  // sideburns always join the hair
  const sb = Math.max(st.jaw ?? 0, st.cheek ?? 0) > 0.2 ? sstep(F.azEar - 4, F.azEar - 14, az) * sstep(F.azEar - 34, F.azEar - 22, az) * sstep(F.ear[1] - 0.25 * s, F.ear[1] - 0.1 * s, y) * sstep(F.ear[1] + 0.45 * s, F.ear[1] + 0.3 * s, y) : 0;
  let m = Math.max(mo, ch, jw, nk, sb, Math.min(1, (st.chin ?? 0) + (st.moustache ?? 0)) > 1.2 ? corner : corner * Math.min(st.chin ?? 0, st.moustache ?? 0) * 1.5);
  const fam = st.family;
  // a goatee (and a circle beard): moustache, chin and the mouth's corners joining them; the cheeks and jaw stay clean
  if (fam === 'goatee' || fam === 'vandyke' || fam === 'soulpatch' || fam === 'chinstrip' || fam === 'circle') m = Math.max(mo, ch, corner * Math.min(st.chin ?? 0, st.moustache ?? 0) * 1.5);
  // a horseshoe: the moustache goes down past the mouth's corners to the jaw line; light growth elsewhere
  if (fam === 'horseshoe') {
    const leg = sstep(mw * 1.55, mw * 1.25, ax) * sstep(mw * 0.85, mw * 1.05, ax) * sstep(yM + 0.06 * s, yM - 0.02 * s, y) * sstep(F.chinY - 0.25 * s, F.chinY - 0.05 * s, y);
    m = Math.max(mo, leg, 0.35 * Math.max(jw, ch, nk));
  }
  // mutton chops: sideburns down the cheeks and jaw, joined to the moustache; the chin stays clean
  if (fam === 'mutton') m = Math.max(mo, sb, jw * sstep(mw * 1.2, mw * 1.6, ax), corner * 0.8 * sstep(yM - 0.15 * s, yM - 0.05 * s, y));
  // a soul patch: a small dense patch (about 1.5 x 2 cm) just under the lower lip
  if (fam === 'soulpatch') m = sstep(0.11 * s, 0.075 * s, ax) * sstep(yM - 0.05 * s, yM - 0.09 * s, y) * sstep(yM - 0.3 * s, yM - 0.22 * s, y) * sstep(F.C[2] + 0.35, F.C[2] + 0.6, z);
  if (st.family === 'chinstrip') m = Math.max(m * 0, (st.chin ?? 1) * sstep(0.08 * s, 0.05 * s, ax) * sstep(yM - 0.06 * s, yM - 0.1 * s, y) * sstep(F.chinY - 0.2, F.chinY, y));
  return clamp(m * (1 - lip * 0.98));
}
function beard(THREE, S, F, st) {
  const r = S.r, s = F.scale, mm = (st.length ?? 3) / 100;      // mm -> dm
  const C = F.C, dens = st.density ?? 0.8, stub = mm < 0.08;
  const n = stub ? 26000 : mm < 0.25 ? 14000 : 7000, M = Math.round(n / 0.12), ga = PI * (3 - Math.sqrt(5));
  const g0 = S.guide(new Float32Array(F.nose));
  const width = stub ? 0.007 : mm < 0.25 ? 0.01 : 0.016;
  let made = 0;
  for (let i = 0; i < M && made < n; i++) {
    const y = 1 - 2 * (i + 0.5) / M; if (y > 0.25 || y < -0.97) continue;
    const rr = Math.sqrt(1 - y * y), ph = i * ga, u = nrm([rr * Math.sin(ph) + (r() - 0.5) * 0.004, y + (r() - 0.5) * 0.004, rr * Math.cos(ph) + (r() - 0.5) * 0.004]);
    if (u[2] < -0.35) continue;
    const Sp = shell(F, u); if (!F.rad(u[0], u[1], u[2])) continue;
    const m = beardMask(F, st, Sp[0], Sp[1], Sp[2], u);
    if (m <= 0.02 || r() > m * dens) continue;
    made++;
    // length by place and shape
    const {yM} = face(F), below = clamp((yM - Sp[1]) / (0.6 * s));
    let L = mm * (0.75 + 0.5 * r());
    if (st.shape === 'pointed') L *= 0.7 + 0.9 * below * sstep(0.35 * s, 0, Math.abs(Sp[0]));
    else if (st.shape === 'square') L *= 0.85 + 0.35 * below;
    else if (st.shape === 'round') L *= 0.8 + 0.4 * below * (1 - 0.3 * Math.abs(Sp[0]));
    if (Sp[1] > yM && Math.abs(Sp[0]) < 0.4 * s) L = Math.min(L, 0.06 + 0.5 * mm);             // the moustache stays short
    const sx = Sp[0] >= 0 ? 1 : -1, mo = Sp[1] > yM - 0.02 && Math.abs(Sp[0]) < 0.35 * s;
    const want = mo ? [sx * 0.55, -1, 0.15] : [sx * 0.15, -1, 0.25 + 0.3 * below];
    const curl = st.curl ?? 0, sd = r() * 100;
    if (stub) {                                                      // stubble: one short segment lying on the skin
      const d = nrm(tang(want, u)), l = Math.max(0.006, L), lift = 0.35;
      const P = new Float32Array([Sp[0] + u[0] * 0.002, Sp[1] + u[1] * 0.002, Sp[2] + u[2] * 0.002, Sp[0] + (d[0] + u[0] * lift) * l, Sp[1] + (d[1] + u[1] * lift) * l, Sp[2] + (d[2] + u[2] * lift) * l]);
      S.add(g0, P, {w: width, tw: width * 0.5, seed: sd, rootW: 1});
      continue;
    }
    const pts = grow(F, [Sp[0] + u[0] * 0.002, Sp[1] + u[1] * 0.002, Sp[2] + u[2] * 0.002], [want[0] + u[0] * 0.8, want[1] + u[1] * 0.8, want[2] + u[2] * 0.8], {
      step: clamp(L / 5, 0.006, 0.04), len: L, bend: 0.3, body: true, bodyOff: 0.01,
      flow: (p, uu, ss, out) => { const tt = nrm(tang(want, uu)); const nz = curl * 1.2; out[0] = tt[0] + uu[0] * 0.25 * (1 - ss) + nz * noise3(p[0] * 30 + sd, p[1] * 30, p[2] * 30); out[1] = tt[1] - ss * L * 2 + nz * noise3(p[0] * 30, p[1] * 30 + sd, p[2] * 30); out[2] = tt[2] + uu[2] * 0.25 * (1 - ss) + nz * noise3(p[0] * 30, p[1] * 30, p[2] * 30 + sd); },
      off: ss => 0.003 + ss * L * 0.25});
    const K = clamp(Math.round(lengthOf(pts) / 0.02) + 2, 2, 12);
    S.add(g0, resample(pts, K), {w: width * (0.8 + 0.4 * r()), tw: width * 0.3, seed: sd, kind: curl > 0.5 ? 2 : 0, rootW: 0.9});
  }
  const cap = capArrays(F, (u, az, yrel, i, p) => p ? beardMask(F, st, p[0], p[1], p[2], u) : beardMask(F, st, F.P[i * 3], F.P[i * 3 + 1], F.P[i * 3 + 2], u), {subdiv: 2, cover: clamp(0.35 + dens * 0.5 + (stub ? 0 : 0.15)), stub: stub ? 0.85 : 0.4, lift: 0.004, all: true});
  return {cap, extra: {tipFrom: 0.6, spec: 0.6, aoK: 0.006}};
}
// brows: short strands lying on the brow ridge, inner ones up, the rest out to the temple
function brows(THREE, S, F, st) {
  const r = S.r, s = F.scale, th = 0.05 + 0.06 * (st.thickness ?? 0.5), len = 0.5 + 0.35 * (st.length ?? 0.5), arch = st.arch ?? 0.45;
  const g0 = S.guide(new Float32Array(F.nose));
  for (const e of F.eye) {
    const sx = e[0] >= 0 ? 1 : -1, x0 = e[0] - sx * 0.2 * s, x1 = e[0] + sx * (0.18 + 0.2 * len) * s;
    const n = Math.round(420 * (0.6 + (st.thickness ?? 0.5)));
    for (let k = 0; k < n; k++) {
      const t = r(), x = mix(x0, x1, t), angled = st.shape === 'angled';
      const peak = angled ? 0.62 : 0.5, bump = angled ? (t < peak ? t / peak : 1 - (t - peak) / (1 - peak) * 1.3) : Math.sin(PI * Math.min(1, t * 0.95));
      const yc = e[1] + (0.24 + 0.08 * arch * bump - 0.04 * Math.max(0, t - 0.8) * 3) * s;
      const thick = th * s * mix(1.15, 0.45, Math.pow(t, 1.4)), yy = yc + (r() - 0.5) * thick;
      const u = nrm([x - F.C[0], yy - F.C[1], e[2] + 0.1 - F.C[2]]), Sp = shell(F, u);
      const up = t < 0.2 ? 1 - t / 0.2 : 0, toward = (yc - yy) / (thick + 1e-3) * 0.7;
      const want = nrm(tang([sx * (0.5 + 0.5 * (1 - up)), up * 0.9 + toward * (1 - up) + 0.12, 0], u));
      const L = (0.04 + 0.03 * r()) * s * (t < 0.2 ? 0.7 : 1) * (1 - 0.3 * sstep(0.85, 1, t));
      const P = new Float32Array(9);
      for (let i = 0; i < 3; i++) { const f = i / 2, lift = 0.25 * Math.sin(PI * f) * L; for (let q = 0; q < 3; q++) P[i * 3 + q] = Sp[q] + u[q] * (0.003 + lift) + want[q] * L * f; }
      S.add(g0, P, {w: 0.007, tw: 0.003, seed: r(), rootW: 1});
    }
  }
  return {extra: {tipFrom: 0.9, spec: 0.35}};
}
// lashes along the upper lids (and a few short ones below)
function lashes(THREE, S, F, st) {
  const r = S.r, s = F.scale, L0 = (0.07 + 0.05 * (st.length ?? 0.45)) * s, curl = st.curl ?? 0.4, flick = st.flick ?? 0.1, dens = st.density ?? 0.55;
  const g0 = S.guide(new Float32Array(F.nose));
  for (const e of F.eye) {
    const sx = e[0] >= 0 ? 1 : -1, R = e[3] * 1.1, E = [e[0], e[1], e[2]];
    for (const lower of [0, 1]) {
      const n = Math.round((lower ? 30 : 80) * (0.6 + dens));
      for (let k = 0; k < n; k++) {
        const t = r(), ph = mix(-0.95, 1.0, t) * sx, el = lower ? -(0.3 * Math.cos(ph * 1.2) - 0.02) : 0.26 * Math.cos(ph * 1.25) + 0.0;
        const n0 = [Math.cos(el) * Math.sin(ph + 0.12 * sx), Math.sin(el), Math.cos(el) * Math.cos(ph + 0.12 * sx)];
        const root = [E[0] + n0[0] * R, E[1] + n0[1] * R, E[2] + n0[2] * R];
        const outer = sstep(0.4, 1, t), L = (lower ? 0.4 : 1) * L0 * (0.75 + 0.4 * r()) * (1 + flick * 0.9 * outer) * (0.8 + 0.25 * Math.sin(PI * t));
        const up = lower ? -1 : 1, P = new Float32Array(4 * 3);
        for (let i = 0; i < 4; i++) {
          const f = i / 3, bend = (0.25 + curl * 1.1) * f * f * up;
          const d = nrm([n0[0] + sx * flick * outer * 0.8 * f, n0[1] * 0.3 + bend, n0[2]]);
          for (let q = 0; q < 3; q++) P[i * 3 + q] = (i ? P[(i - 1) * 3 + q] : root[q]) + (i ? d[q] * L / 3 : 0);
        }
        S.add(g0, P, {w: 0.0045, tw: 0.0015, seed: r(), rootW: 1});
      }
    }
  }
  return {extra: {tipFrom: 2, spec: 0.5}};
}
BUILD.beard = beard;
BUILD.brows = brows;
BUILD.lashes = lashes;

// a fabric headband over the head, behind the ears (wide: about 5 cm)
function headband(S, F, st) {
  const e = 0.035 + st.volume * 0.07, wide = st.acc.wide ? 0.5 : 0.28, n = st.acc.wide ? 12 : 7;
  const path = scalpPath(F, [dirPA(98, 112), dirPA(40, 70), dirPA(24, 0), dirPA(40, -70), dirPA(98, -112)], e, 60);
  const fr = frames(path, [0, 1, 0]), K = path.length / 3, g = S.guide(path.slice(0, 3));
  for (let j = 0; j < n; j++) {
    const o = (j / (n - 1) - 0.5) * wide, P = new Float32Array(K * 3);
    for (let i = 0; i < K; i++) {
      const t = i / (K - 1), ww = o * (0.55 + 0.45 * Math.sin(PI * t));
      // across the band: along the head's surface, perpendicular to the path
      const u = nrm([path[i * 3] - F.C[0], path[i * 3 + 1] - F.C[1], path[i * 3 + 2] - F.C[2]]), side = nrm(cross([fr.T[i * 3], fr.T[i * 3 + 1], fr.T[i * 3 + 2]], u));
      const p = [path[i * 3] + side[0] * ww, path[i * 3 + 1] + side[1] * ww, path[i * 3 + 2] + side[2] * ww];
      collide(F, p, e, false); P.set(p, i * 3);
    }
    S.add(g, P, {w: wide / n * 1.6, tw: wide / n * 1.6, kind: 4, rootW: 1});
  }
}
