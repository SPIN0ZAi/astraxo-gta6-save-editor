// Body Editor (Trial, 2026-12-16): the body itself, without any drawing. Astra XO, GPL-3.0.
// The two figures are made from MakeHuman's base mesh and shapes (CC0, makehumancommunity.org), dressed and reworked by
// tools/body3d; nothing here comes from the game's files. One shape for each of the game's 35 body sliders.
//
//   const data = await load(url)           body3d.bin: both figures, their sliders' shapes, bones, dots
//   const shape = new Shape(data, 'lucia') the figure in its rest pose, shaped by slider values
//     .set({name: value}, now)             where the sliders go to (-1..1; a name left out goes to 0); now: at once
//     .step(dt)                            moves there softly (critically damped springs); true while anything moves
//     .pos / .nor                          Float32Array: the rest pose's points (decimetres, y up, z to the front) and normals
//     .glow(name)                          Float32Array 0..1: how much each point is moved by that slider
//     .dot(name, right)                    the point (index) where that slider's dot sits, on its left or right side
export async function load(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error('body3d ' + r.status);
  return parse(await r.arrayBuffer());
}
const KIND = {u1: Uint8Array, u2: Uint16Array, i2: Int16Array};
export function parse(buf) {
  const v = new DataView(buf);
  if (v.getUint32(0, false) !== 0x41584231) throw new Error('body3d: not a body file');
  const n = v.getUint32(4, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, n))), from = 8 + n;
  const get = name => { const a = head.arrays[name]; return a ? new KIND[a[0]](buf, from + a[1], a[2]) : null; };
  const quad = get('quad'), nq = quad.length / 4, tri = new Uint16Array(nq * 6);
  for (let q = 0, t = 0; q < nq; q++, t += 6) { const a = quad[q * 4], b = quad[q * 4 + 1], c = quad[q * 4 + 2], d = quad[q * 4 + 3]; tri[t] = a; tri[t + 1] = b; tri[t + 2] = c; tri[t + 3] = a; tri[t + 4] = c; tri[t + 5] = d; }
  return {head, nb: head.nb, get, quad, tri, twin: get('twin'), bone: get('bone'), bonew: get('bonew'), bones: head.bones, parent: head.parent, order: head.order, bodies: head.bodies};
}

const OMEGA = 17;                                                                    // how fast a slider's shape follows: about 0.25 s
export class Shape {
  constructor(data, who) {
    const b = data.bodies[who], n = data.nb, raw = data.get(who + '.pos');
    this.data = data; this.who = who; this.info = b; this.n = n;
    this.base = new Float32Array(n * 3); for (let i = 0; i < n * 3; i++) this.base[i] = raw[i] * b.scale;
    this.sum = new Float32Array(n * 3); this.pos = new Float32Array(this.base); this.nor = new Float32Array(n * 3);
    const lim = data.get(who + '.limit'); this.inv = new Float32Array(n); for (let i = 0; i < n; i++) this.inv[i] = 128 / lim[i];
    this.names = Object.keys(b.shape); this.at = new Map(); this.glows = new Map();
    for (const name of this.names) this.at.set(name, {x: 0, to: 0, v: 0, side: b.shape[name].map(s => s && {i: data.get(s[0] + '.i'), d: data.get(s[0] + '.d'), k: s[1]})});
    this.dirty = 0; this.finish();
  }
  value(name) { return this.at.get(name)?.to ?? 0; }
  set(values, now = false) {
    for (const [name, s] of this.at) { const v = Number(values?.[name]) || 0; s.to = Math.max(-1, Math.min(1, v)); if (now) { s.x = s.to; s.v = 0; } }
    if (now) { this.rebuild(); this.finish(); }
  }
  // adds k times a slider's shape (both halves: the right half's points are the left half's twins)
  add(side, k) {
    if (!side || !k) return;
    const {i, d} = side, s = side.k * k, S = this.sum, T = this.data.twin;
    for (let a = 0, p = 0; a < i.length; a++, p += 3) {
      const v = i[a], t = T[v], x = d[p] * s, y = d[p + 1] * s, z = d[p + 2] * s;
      S[v * 3] += x; S[v * 3 + 1] += y; S[v * 3 + 2] += z;
      if (t !== v) { S[t * 3] -= x; S[t * 3 + 1] += y; S[t * 3 + 2] += z; }
    }
  }
  rebuild() { this.sum.fill(0); for (const s of this.at.values()) if (s.x) this.add(s.side[s.x > 0 ? 0 : 1], Math.abs(s.x)); this.dirty = 0; }
  step(dt) {
    let moving = false, changed = false;
    dt = Math.min(dt, 0.05);
    const e = Math.exp(-OMEGA * dt);
    for (const s of this.at.values()) {
      if (s.x === s.to && !s.v) continue;
      const was = s.x, y = s.x - s.to, j = s.v + OMEGA * y;
      s.x = s.to + (y + j * dt) * e; s.v = (s.v - OMEGA * j * dt) * e;
      if (Math.abs(s.x - s.to) < 4e-4 && Math.abs(s.v) < 4e-3) { s.x = s.to; s.v = 0; } else moving = true;
      if (was > 0 && s.x > 0) this.add(s.side[0], s.x - was); else if (was < 0 && s.x < 0) this.add(s.side[1], was - s.x);
      else { if (was) this.add(s.side[was > 0 ? 0 : 1], -Math.abs(was)); if (s.x) this.add(s.side[s.x > 0 ? 0 : 1], Math.abs(s.x)); }
      changed = true;
    }
    if (!changed) return false;
    if (!moving) this.rebuild();                                                     // at rest the sum is made anew: no rounding is left over
    this.finish();
    return true;
  }
  finish() {
    const n = this.n, B = this.base, S = this.sum, P = this.pos, I = this.inv;
    for (let i = 0, p = 0; i < n; i++, p += 3) {
      const x = S[p], y = S[p + 1], z = S[p + 2], q = x * x + y * y + z * z;
      let k = 1;
      if (q > 1e-8) { const u = q * I[i] * I[i]; k = 1 / Math.sqrt(Math.sqrt(1 + u * u)); }   // many sliders on one place bend off softly
      P[p] = B[p] + x * k; P[p + 1] = B[p + 1] + y * k; P[p + 2] = B[p + 2] + z * k;
    }
    this.normals();
  }
  normals() {
    const P = this.pos, N = this.nor, Q = this.data.quad, m = Q.length;
    N.fill(0);
    for (let q = 0; q < m; q += 4) {
      const a = Q[q] * 3, b = Q[q + 1] * 3, c = Q[q + 2] * 3, d = Q[q + 3] * 3;
      const ux = P[c] - P[a], uy = P[c + 1] - P[a + 1], uz = P[c + 2] - P[a + 2], vx = P[d] - P[b], vy = P[d + 1] - P[b + 1], vz = P[d + 2] - P[b + 2];
      const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
      N[a] += x; N[a + 1] += y; N[a + 2] += z; N[b] += x; N[b + 1] += y; N[b + 2] += z; N[c] += x; N[c + 1] += y; N[c + 2] += z; N[d] += x; N[d + 1] += y; N[d + 2] += z;
    }
    for (let p = 0; p < N.length; p += 3) { const l = 1 / (Math.sqrt(N[p] * N[p] + N[p + 1] * N[p + 1] + N[p + 2] * N[p + 2]) || 1); N[p] *= l; N[p + 1] *= l; N[p + 2] *= l; }
  }
  glow(name) {
    let g = this.glows.get(name);
    if (g) return g;
    g = new Float32Array(this.n); const s = this.at.get(name), side = s && (s.side[0] || s.side[1]);
    if (side) {
      let top = 0; const {i, d} = side, T = this.data.twin;
      for (let a = 0, p = 0; a < i.length; a++, p += 3) { const l = Math.hypot(d[p], d[p + 1], d[p + 2]); g[i[a]] = l; g[T[i[a]]] = l; if (l > top) top = l; }
      for (let k = 0; k < g.length; k++) g[k] = Math.min(1, g[k] / (top * 0.6 || 1));
    }
    this.glows.set(name, g);
    return g;
  }
  dot(name, right = false) { return this.info.dot[name]?.[right ? 1 : 0] ?? -1; }
}
