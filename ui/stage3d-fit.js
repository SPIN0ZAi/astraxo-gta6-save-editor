'use strict';
// How the clothes sit on the 3D figure (Outfit Studio 2, 2026-12-16). Astra XO, GPL-3.0. The owner: "I need everything to
// fit perfect on the body". Load as a classic script after ui/stage3d.js (<script defer src="stage3d-fit.js">); the stage
// uses window.Stage3DFit when it is there and draws as before when it is not.
//
// What it does, each against a fault the fit audit measured (research outfit-studio-2026-12-16\fit\NOTES.md):
//   cull(v, opt)     the game's layer masks, as viewer3d.js cull() applies them, with four changes: a piece the masks take
//                    away whole no longer cuts the skin under it (bare feet cut open under trousers, fault B); shoes and
//                    boots are never taken away whole; the triangles another piece covers (cover) and hair under a hat
//                    (hats) are not drawn; the kept triangles go to the front of the mesh's own index (draw range), so no
//                    new buffer is made on the graphics card per change.
//   cover(v, run)    clothes over clothes where the masks stop short (fault E): per vertex, 1 where another worn piece's
//                    surface lies over it. In small slices (never a long task); cached per pair of files.
//   layers(v)        each piece drawn a little deeper for every layer of clothing over it, the skin one step more (fault D;
//                    the stage turns the metres into a depth offset for the camera's distance)
//   hats(v, opt)     strand hair (and mesh hair) under hats, helmets and masks is not drawn (fault A)
//   heels(who, files) Lucia's stand in mid and high heels: the game's heels idle for the legs (fault G)
//   standIn(v, THREE, need)  never bare: a plain grey vest and shorts drawn on the body where nothing covers chest or hips
//   bare(v, opt)     which of chest and hips nothing drawn covers (by slot, by the masks, by the cover pass)
//
// cover(), layers() and the heels data come from Save Garage by NotHGM (https://github.com/NotHGM/save-garage), GPL-3.0 with
// the terms in NOTICE-SaveGarage, changed: ui/wardrobe/viewer.js coverAll / shellOf / covered and layering() of 1.63.1
// (here on our viewer3d.js 1.56, which has no sgCover in its cull, and with a depth offset instead of a shader inset), and
// ui/wardrobe/viewer-stances.js HEELS and the heels idle's leg bones (made by its tools/gen_wardrobe_stances.py from the
// game's own clip). ui/sg3d/viewer3d.js stays byte for byte as Save Garage wrote it.
(function () {
  if (window.Stage3DFit) return;

  const meshesOf = root => { const out = []; if (root && root.traverse) root.traverse(o => { if (o.isMesh) out.push(o); }); return out; };
  // a garment's layer mask: 64 hex digits, bit n-1 for region n (as viewer3d's maskBits)
  const bitsCache = new Map();
  function maskBits(mask) {
    let out = bitsCache.get(mask);
    if (out) return out;
    out = new Uint8Array(256);
    if (typeof mask === 'string' && /^[0-9a-f]{1,64}$/i.test(mask)) {
      for (let n = 1; n < 256; n++) {
        const bit = n - 1, i = bit >> 2;
        if (i < mask.length && (parseInt(mask[mask.length - 1 - i], 16) >> (bit & 3)) & 1) out[n] = 1;
      }
    }
    if (bitsCache.size < 4096) bitsCache.set(mask, out);
    return out;
  }
  const realMask = h => Array.isArray(h) && typeof h[1] === 'string' && /[1-9a-f]/i.test(h[1]);
  // each vertex's body region (COLOR_1's first byte), read once per attribute
  function regions(g) {
    const reg = g.getAttribute('color_1');
    if (!reg) return null;
    const U = g.userData || (g.userData = {});
    if (U.s3dReg && U.s3dReg.v === reg.version && U.s3dReg.a === reg) return U.s3dReg.r;
    const r = new Uint8Array(reg.count);
    for (let i = 0; i < reg.count; i++) r[i] = Math.round(reg.getX(i) * 255);
    U.s3dReg = {a: reg, v: reg.version, r};
    return r;
  }

  // ---- the cull. opt.whole(key) false: that piece is never taken away whole (shoes and boots). Answers {gone: [keys]}
  function cull(THREE, v, opt = {}) {
    const whole = typeof opt.whole === 'function' ? opt.whole : () => true;
    const owners = [];
    if (v.base && v.base.root) owners.push({root: v.base.root, base: true, hides: [], meshes: null});
    for (const [k, s] of v.slots) if (!s.hidden) owners.push({root: s.root, key: k, hides: Array.isArray(s.hides) ? s.hides.filter(Array.isArray) : [], meshes: null});
    // the grey stand-in hangs under the body but is not skin: standIn() alone shows or hides it (a cull after a pose or a
    // body shape change showed it again under the clothes, review 2026-12-16)
    for (const o of owners) o.meshes = meshesOf(o.root).filter(m => m.geometry && m.geometry.index && !m.userData.s3dStandIn);
    const maskFor = (own, layer, from) => {
      let hide = null;
      for (const x of from) if (x !== own && !(skip.has(x) && skip.get(x).has(own))) for (const h of x.hides) if (h[0] === layer && realMask(h)) {
        const b = maskBits(h[1]);
        hide ||= new Uint8Array(256);
        for (let n = 1; n < 256; n++) hide[n] |= b[n];
      }
      return hide;
    };
    // two pieces that mask each other (boots and trousers: the boots' shaft under the trousers, the trousers' leg under the
    // boots): both masks together cut a hole through both, and the skin shows (fit audit C, Jason's tactical outfit). The
    // game draws one over the other; here the one the other hides more of is the inner one and cuts nothing of the outer
    const skip = new Map();                     // owner -> the owners its masks leave alone
    const share = (x, y) => {                   // the share of y's triangles x's masks hide
      let all = 0, hid = 0;
      for (const o of y.meshes) {
        const layer = o.userData.sgLayer, r = layer ? regions(o.geometry) : null, list = o.userData.sgIndex || o.geometry.index.array;
        all += list.length / 3;
        const hide = r ? maskFor(y, layer, [x]) : null;
        if (hide) for (let t = 0; t < list.length; t += 3) if (hide[r[list[t]]] && hide[r[list[t + 1]]] && hide[r[list[t + 2]]]) hid++;
      }
      return all ? hid / all : 0;
    };
    const layersOf = x => new Set(x.meshes.map(o => o.userData.sgLayer).filter(Boolean));
    const names = (x, y) => { const L = layersOf(y); return x.hides.some(h => L.has(h[0]) && realMask(h)); };
    const pieces = owners.filter(o => !o.base);
    for (let i = 0; i < pieces.length; i++) for (let j = i + 1; j < pieces.length; j++) {
      const a = pieces[i], b = pieces[j];
      if (!names(a, b) || !names(b, a)) continue;
      const ab = share(a, b), ba = share(b, a), inner = ba > ab ? a : b, outer = inner === a ? b : a;
      if (!skip.has(inner)) skip.set(inner, new Set());
      skip.get(inner).add(outer);
    }
    // pass 1: the share of each piece's triangles the others' masks leave; a piece left under half in every mesh is gone
    for (const own of owners) {
      if (own.base || !own.meshes.length || !whole(own.key)) continue;
      let left = 0;
      for (const o of own.meshes) {
        const layer = o.userData.sgLayer, r = layer ? regions(o.geometry) : null, hide = r ? maskFor(own, layer, owners) : null;
        if (!hide) { left++; continue; }
        const all = o.userData.sgIndex || o.geometry.index.array;
        let byMask = 0;
        for (let t = 0; t < all.length; t += 3) if (hide[r[all[t]]] && hide[r[all[t + 1]]] && hide[r[all[t + 2]]]) byMask++;
        if ((all.length / 3 - byMask) * 3 >= all.length * 0.5) left++;
      }
      own.gone = left === 0;
    }
    // pass 2: the masks of the pieces still drawn only (a piece that is gone cuts nothing), and what is covered
    const from = owners.filter(o => !o.gone), gone = [];
    for (const own of owners) {
      for (const o of own.meshes) {
        const g = o.geometry, U = o.userData, layer = U.sgLayer;
        if (!U.sgIndex) U.sgIndex = g.index.array.slice();
        const all = U.sgIndex;
        if (g.index.array.length !== all.length) g.setIndex(new THREE.BufferAttribute(all.slice(), 1));   // an older cull's short index
        const r = layer ? regions(g) : null, hide = r ? maskFor(own, layer, from) : null;
        const c1 = U.s3dCover instanceof Uint8Array && U.s3dCover.length === g.getAttribute('position').count ? U.s3dCover : null;
        const c2 = U.s3dHat instanceof Uint8Array && U.s3dHat.length === g.getAttribute('position').count ? U.s3dHat : null;
        o.visible = U.sgHidden !== true && !own.gone;
        if (!hide && !c1 && !c2) {
          if (U.s3dCount != null) { g.index.array.set(all); g.index.needsUpdate = true; g.setDrawRange(0, Infinity); U.s3dCount = null; }
          continue;
        }
        const keep = g.index.array, cov = c1 && c2 ? c1.map((x, i) => x | c2[i]) : c1 || c2;
        let k = 0, byMask = 0;
        for (let t = 0; t < all.length; t += 3) {
          const a = all[t], b = all[t + 1], c = all[t + 2];
          if (hide && hide[r[a]] && hide[r[b]] && hide[r[c]]) { byMask++; continue; }
          if (cov && cov[a] && cov[b] && cov[c]) continue;
          keep[k++] = a; keep[k++] = b; keep[k++] = c;
        }
        g.index.needsUpdate = true;
        g.setDrawRange(0, k);
        U.s3dCount = k;
        // viewer3d hides each mesh the masks leave under half of; here only a whole piece goes (pass 1): one part of a piece
        // taken away (a knee patch, a pocket of Jason's tactical trousers under boots) left a hole to the skin. What is left
        // of a part lies under the outer piece's depth (layers) and its cover
      }
      if (own.gone) gone.push(own.key);
    }
    return {gone};
  }

  // ---- clothes over clothes (Save Garage 1.63.1 ui/wardrobe/viewer.js, changed): the vertices of a piece or of the body
  // that lie under the surface of a piece covering it (as the layer masks say who covers whom) are found in the files'
  // shared bind space: the nearest vertex of the outer piece within 3 cm, the inner one at most 2 cm under its surface or
  // anywhere above it, both surfaces facing the same way (not a lining facing the body), and not at the outer piece's edge
  // (a hem, a cuff, an open front). A triangle with all three covered isn't drawn (cull). See-through outer pieces never
  // hide. Changed here: the face and head (layer HEAD) are never covered (Save Garage marks them in its own body files;
  // ours have no such mark), and hair is left to hats().
  const COVER = Object.freeze({cell: 0.02, near: 0.03, side: 0.012, under: 0.02, facing: 0.5});
  const HEAD = 'c31870ed';
  const coverCache = new Map();
  const ids = new WeakMap();
  let idNext = 0;
  const aid = a => { let x = ids.get(a); if (!x) ids.set(a, x = ++idNext); return x; };
  const hk = (x, y, z) => (Math.imul(x, 73856093) ^ Math.imul(y, 19349663) ^ Math.imul(z, 83492791)) | 0;
  const seeThrough = m => [].concat(m.material || []).some(x => x && (x.transparent || x.alphaTest > 0 || x.opacity < 1));
  // a pause in a long job, so no task runs much over a frame. Not a timer: a page in the background gets its timers only once
  // a second (or a minute), and the job would stand still there
  const pause = (() => {
    if (typeof scheduler !== 'undefined' && scheduler && typeof scheduler.yield === 'function') return () => scheduler.yield();
    if (typeof MessageChannel === 'function') {
      const ch = new MessageChannel(), waiting = [];
      ch.port1.onmessage = () => { const r = waiting.shift(); if (r) r(); };
      return () => new Promise(r => { waiting.push(r); ch.port2.postMessage(0); });
    }
    return () => new Promise(r => setTimeout(r, 0));
  })();
  function shellOf(THREE, m, Rinv) {
    const g = m.geometry, mm = new THREE.Matrix4().multiplyMatrices(Rinv, m.matrixWorld), key = mm.elements.map(x => x.toFixed(5)).join(',');
    const pos = g.getAttribute('position');
    if (pos.s3dShell && pos.s3dShell.key === key) return pos.s3dShell;
    const nor = g.getAttribute('normal'), n = pos.count, P = new Float32Array(n * 3), N = new Float32Array(n * 3);
    const p = new THREE.Vector3(), q = new THREE.Vector3(), nm = new THREE.Matrix3().getNormalMatrix(mm);
    const weld = new Map(), id = new Int32Array(n);
    for (let i = 0; i < n; i++) {
      p.fromBufferAttribute(pos, i).applyMatrix4(mm); P[i * 3] = p.x; P[i * 3 + 1] = p.y; P[i * 3 + 2] = p.z;
      if (nor) { q.fromBufferAttribute(nor, i).applyMatrix3(nm).normalize(); N[i * 3] = q.x; N[i * 3 + 1] = q.y; N[i * 3 + 2] = q.z; }
      const k = `${Math.round(p.x * 1e4)},${Math.round(p.y * 1e4)},${Math.round(p.z * 1e4)}`;
      let w = weld.get(k); if (w == null) weld.set(k, w = weld.size); id[i] = w;
    }
    const all = m.userData.sgIndex || g.index.array, edges = new Map();
    for (let t = 0; t < all.length; t += 3) for (let e = 0; e < 3; e++) {
      const a = id[all[t + e]], b = id[all[t + (e + 1) % 3]], k = a < b ? a * 4194304 + b : b * 4194304 + a;
      edges.set(k, (edges.get(k) || 0) + 1);
    }
    const open = new Uint8Array(weld.size);
    for (const [k, c] of edges) if (c === 1) { open[Math.floor(k / 4194304)] = 1; open[k % 4194304] = 1; }
    const cells = new Map(), C = COVER.cell;
    for (let i = 0; i < n; i++) {
      const h = hk(Math.floor(P[i * 3] / C), Math.floor(P[i * 3 + 1] / C), Math.floor(P[i * 3 + 2] / C));
      let l = cells.get(h); if (!l) cells.set(h, l = []); l.push(i);
    }
    const edge = new Uint8Array(n);
    for (let i = 0; i < n; i++) edge[i] = open[id[i]];
    return (pos.s3dShell = {key, P, N, edge, cells, normals: !!nor});
  }
  function covered(S, x, y, z, nx, ny, nz) {
    const C = COVER.cell, cx = Math.floor(x / C), cy = Math.floor(y / C), cz = Math.floor(z / C);
    let best = -1, d2 = COVER.near * COVER.near;
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (let k = -1; k <= 1; k++) {
      const l = S.cells.get(hk(cx + i, cy + j, cz + k));
      if (l) for (const v of l) { const e = (S.P[v * 3] - x) ** 2 + (S.P[v * 3 + 1] - y) ** 2 + (S.P[v * 3 + 2] - z) ** 2; if (e < d2) { d2 = e; best = v; } }
    }
    if (best < 0 || S.edge[best] || !S.normals) return false;
    const dx = x - S.P[best * 3], dy = y - S.P[best * 3 + 1], dz = z - S.P[best * 3 + 2];
    const d = dx * S.N[best * 3] + dy * S.N[best * 3 + 1] + dz * S.N[best * 3 + 2];
    if (nx * S.N[best * 3] + ny * S.N[best * 3 + 1] + nz * S.N[best * 3 + 2] < COVER.facing) return false;
    return d > -COVER.under && d2 - d * d < COVER.side * COVER.side;
  }
  // run.alive(): false when a newer look came (the job stops). Answers true when what is covered changed
  // the inner meshes and, for each, the meshes over it and the cache key of that pair (cover and coverNow share it)
  function coverPlan(THREE, v) {
    const roots = new Set([...v.slots.values()].map(x => x.root));
    const under = (root, skipHair) => {
      const out = [];
      const walk = o => { if (o !== root && roots.has(o)) return; if (o.isMesh && o.geometry && o.geometry.index && !o.geometry.isInstancedBufferGeometry && !o.userData.s3dStandIn) out.push(o); for (const c of o.children) walk(c); };
      if (!skipHair) walk(root);
      return out;
    };
    const pieces = [...v.slots.values()].filter(x => !x.hidden && x.layer).map(x => ({layer: x.layer, hides: (x.hides || []).filter(realMask).map(h => h[0]), meshes: under(x.root, x.hair)}));
    const inner = [...pieces.flatMap(pc => pc.meshes.map(m => ({m, layer: pc.layer, self: pc}))),
      ...under(v.base.root).map(m => ({m, layer: m.userData.sgLayer, self: null, body: true}))];
    for (const it of inner) {
      it.outers = it.layer && !(it.body && it.layer === HEAD)
        ? pieces.filter(pc => pc !== it.self && pc.hides.includes(it.layer)).flatMap(pc => pc.meshes).filter(m => m.visible !== false && !seeThrough(m)) : [];
      it.key = it.outers.length ? `${aid(it.m.geometry.getAttribute('position'))}|${it.body ? 'b' : ''}|${it.outers.map(m => aid(m.geometry.getAttribute('position'))).sort().join(',')}` : '';
    }
    return inner;
  }
  // 2026-12-16 review (must-fix): at once, before a picture is drawn: each mesh gets the cover of what is over it NOW where
  // that pair is cached, else none. Old marks of a piece taken off or hidden never cut holes while cover() works it out
  function coverNow(THREE, v) {
    if (!v.base || !v.base.root) return;
    for (const it of coverPlan(THREE, v)) it.m.userData.s3dCover = it.key && coverCache.get(it.key) || null;
  }
  async function cover(THREE, v, run = {}) {
    const alive = typeof run.alive === 'function' ? run.alive : () => true;
    if (!v.base || !v.base.root) return false;
    const roots = new Set([...v.slots.values()].map(x => x.root));
    const under = (root, skipHair) => {
      const out = [];
      const walk = o => { if (o !== root && roots.has(o)) return; if (o.isMesh && o.geometry && o.geometry.index && !o.geometry.isInstancedBufferGeometry && !o.userData.s3dStandIn) out.push(o); for (const c of o.children) walk(c); };
      if (!skipHair) walk(root);
      return out;
    };
    v.base.root.updateMatrixWorld(true);
    const Rinv = v.base.root.matrixWorld.clone().invert();
    const pieces = [...v.slots.values()].filter(x => !x.hidden && x.layer).map(x => ({layer: x.layer, hides: (x.hides || []).filter(realMask).map(h => h[0]), meshes: under(x.root, x.hair)}));
    const inner = [...pieces.flatMap(pc => pc.meshes.map(m => ({m, layer: pc.layer, self: pc}))),
      ...under(v.base.root).map(m => ({m, layer: m.userData.sgLayer, self: null, body: true}))];
    const p = new THREE.Vector3(), mm = new THREE.Matrix4(), nv = new THREE.Vector3();
    let changed = false, t0 = performance.now();
    const put = (m, c) => { if (m.userData.s3dCover !== c) { m.userData.s3dCover = c; changed = true; } };
    const breathe = async () => { if (performance.now() - t0 > 12) { await pause(); t0 = performance.now(); } return alive(); };
    for (const it of inner) {
      const outers = it.layer && !(it.body && it.layer === HEAD)
        ? pieces.filter(pc => pc !== it.self && pc.hides.includes(it.layer)).flatMap(pc => pc.meshes).filter(m => m.visible !== false && !seeThrough(m)) : [];
      if (!outers.length) { put(it.m, null); continue; }
      const g = it.m.geometry, key = `${aid(g.getAttribute('position'))}|${it.body ? 'b' : ''}|${outers.map(m => aid(m.geometry.getAttribute('position'))).sort().join(',')}`;
      let cov = coverCache.get(key);
      if (!cov) {
        const shells = [];
        for (const m of outers) { shells.push(shellOf(THREE, m, Rinv)); if (!(await breathe())) return false; }
        const pos = g.getAttribute('position'), nor = g.getAttribute('normal');
        if (!nor) { put(it.m, null); continue; }
        cov = new Uint8Array(pos.count);
        mm.multiplyMatrices(Rinv, it.m.matrixWorld);
        const nm = new THREE.Matrix3().getNormalMatrix(mm);
        for (let i = 0; i < pos.count; i++) {
          p.fromBufferAttribute(pos, i).applyMatrix4(mm);
          nv.fromBufferAttribute(nor, i).applyMatrix3(nm).normalize();
          for (const S of shells) if (covered(S, p.x, p.y, p.z, nv.x, nv.y, nv.z)) { cov[i] = 1; break; }
          if ((i & 1023) === 1023 && !(await breathe())) return false;
        }
        if (coverCache.size > 96) coverCache.delete(coverCache.keys().next().value);
        coverCache.set(key, cov);
      }
      put(it.m, cov);
    }
    return changed;
  }

  // ---- clothes over clothes, the depth (Save Garage 1.63.1 layering(), changed): each piece shown is drawn INSET further
  // from the camera for every layer of clothing over it (a piece covers another when it gives a mask for that one's
  // layer), at most INSET_MAX; the body one step under the deepest piece that covers its layer. Answers Map(material ->
  // metres); Save Garage moves the vertices in a shader, here the stage gives each material a depth offset
  const INSET = 0.006, INSET_MAX = 0.015;
  function layers(v, opt = {}) {
    const step = opt.inset || INSET, most = opt.most || INSET_MAX, out = new Map();
    const list = [];
    for (const s of v.slots.values()) if (!s.hidden && s.layer) list.push({s, layer: s.layer, hides: (s.hides || []).filter(realMask).map(h => h[0]), up: 0});
    const covers = (a, layer) => a.hides.includes(layer);
    for (let n = 0; n < list.length; n++) {
      let moved = false;
      for (const a of list) for (const b of list) if (a !== b && covers(a, b.layer) && b.up < a.up + 1) { b.up = Math.min(a.up + 1, 3); moved = true; }
      if (!moved) break;
    }
    const set = (m, x) => { if (m && (!out.has(m) || out.get(m) < x)) out.set(m, x); };
    for (const x of list) if (x.up) x.s.root.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material || [])) set(m, Math.min(most, x.up * step)); });
    const roots = new Set([...v.slots.values()].map(s => s.root));
    const walk = o => {
      if (roots.has(o)) return;
      const layer = o.isMesh && o.userData.sgLayer;
      if (layer) {
        let up = -1;
        for (const x of list) if (covers(x, layer)) up = Math.max(up, x.up);
        if (up >= 0) for (const m of [].concat(o.material || [])) set(m, Math.min(most, (up + 1) * step));
      }
      for (const c of o.children) walk(c);
    };
    if (v.base && v.base.root) walk(v.base.root);
    return out;
  }

  // ---- hair under hats (fault A: strand hair through every cap, 12-14 % of its points under caps and bucket hats). The
  // game hides hair under a hat in its own way (no layer mask names the hair). Here: seen from the middle of the head,
  // the hat's crown (its surfaces that face away from the head, not a brim or a visor) gives, per direction, how far out
  // it reaches; a hair point in a direction the crown covers and not more than OUT beyond it is under the hat. A strand
  // segment with a point under the hat is not drawn; mesh hair gets the same per vertex (s3dHat, used by cull()).
  // opt: {hats: [piece roots], hoods: [roots of tops that may have a hood], hair: [hair roots], centre: THREE.Vector3 in the
  // body's space or null}. Answers how many hair points were taken away.
  // Review 2026-12-16: a hood up (a top, not a hat) let the hair through, and under a helmet or a cap the ponytail came out
  // through the back of the shell. Now a top counts as a hat when it has a crown over the head (hoodUp above the middle of
  // the head; then its surfaces from hoodLow up count, never its shoulders or a hood lying down), and when the crown closes
  // the back of the head (back: half of the directions behind, down to 25 degrees under the middle), a strand that goes
  // under it and hangs behind the head is not drawn at all, as the game's short hair under hats has none there
  // az x el directions of 4 degrees (7 mm at 10 cm from the middle of the head), the crown sampled every 4 mm; a direction
  // the samples missed takes its neighbours' reach (near the top of the head a direction is narrow and easily missed)
  const HAT = Object.freeze({az: 90, el: 45, reach: 0.3, facing: 0.55, out: 0.03, step: 0.004, hoodUp: 0.06, hoodLow: -0.08, back: 0.5});
  function hats(THREE, v, opt = {}) {
    const hatRoots = (opt.hats || []).filter(Boolean), hoodRoots = (opt.hoods || []).filter(Boolean), hairRoots = (opt.hair || []).filter(Boolean);
    if (!v.base || !v.base.root || !hairRoots.length) return 0;
    v.base.root.updateMatrixWorld(true);
    const Rinv = v.base.root.matrixWorld.clone().invert(), c = opt.centre;
    const lines = [], meshes = [];
    for (const r of hairRoots) r.traverse(o => { if (o.isLineSegments2 && o.geometry.getAttribute('instanceStart')) lines.push(o); else if (o.isMesh && o.geometry && o.geometry.index && !o.geometry.isInstancedBufferGeometry) meshes.push(o); });
    // the crown, per direction: the farthest point of a surface facing away from the head
    let R = null, closed = false;
    if (c && (hatRoots.length || hoodRoots.length)) {
      const P = new THREE.Vector3(), Q = new THREE.Vector3(), S = new THREE.Vector3(), N = new THREE.Vector3(), E = new THREE.Vector3(), X = new THREE.Vector3(), mm = new THREE.Matrix4();
      R = new Float32Array(HAT.az * HAT.el);
      let any = false;
      for (const root of [...hatRoots, ...hoodRoots]) {
        const hood = !hatRoots.includes(root), mine = hood ? new Float32Array(HAT.az * HAT.el) : R;
        let up = !hood;
        for (const o of meshesOf(root)) {
          if (!o.geometry || !o.geometry.index) continue;
          const pos = o.geometry.getAttribute('position'), all = o.userData.sgIndex || o.geometry.index.array;
          mm.multiplyMatrices(Rinv, o.matrixWorld);
          for (let t = 0; t + 2 < all.length; t += 3) {
            P.fromBufferAttribute(pos, all[t]).applyMatrix4(mm); Q.fromBufferAttribute(pos, all[t + 1]).applyMatrix4(mm); S.fromBufferAttribute(pos, all[t + 2]).applyMatrix4(mm);
            if (hood && Math.max(P.y, Q.y, S.y) - c.y < HAT.hoodLow) continue;      // a top's body and sleeves: quick no
            N.subVectors(Q, P).cross(E.subVectors(S, P));
            const area2 = N.length();
            if (!(area2 > 0)) continue;
            N.multiplyScalar(1 / area2);
            const k = Math.min(40, Math.ceil(Math.max(P.distanceTo(Q), Q.distanceTo(S), S.distanceTo(P)) / HAT.step));
            for (let i = 0; i <= k; i++) for (let j = 0; j <= k - i; j++) {
              const u = k ? i / k : 1 / 3, w = k ? j / k : 1 / 3;
              X.copy(P).multiplyScalar(1 - u - w).addScaledVector(Q, u).addScaledVector(S, w).sub(c);
              const d = X.length();
              if (!(d > 0.02) || d > HAT.reach) continue;
              if (Math.abs(N.dot(X) / d) < HAT.facing) continue;          // a brim, a visor, a strap: not the crown
              if (hood && X.y < HAT.hoodLow) continue;
              if (X.y > HAT.hoodUp) up = true;
              const b = bin(X.x / d, X.y / d, X.z / d);
              if (mine[b] < d) { mine[b] = d; if (!hood) any = true; }
            }
          }
        }
        if (hood && up) for (let b = 0; b < mine.length; b++) if (mine[b] > R[b]) { R[b] = mine[b]; any = true; }
      }
      if (!any) R = null;
      else for (let pass = 0; pass < 2; pass++) {
        const was = R.slice();
        for (let e = 0; e < HAT.el; e++) {
          const lat = Math.cos((e + 0.5) / HAT.el * Math.PI - Math.PI / 2), w = Math.min(HAT.az >> 1, Math.ceil(1 / Math.max(0.05, lat)));
          for (let a = 0; a < HAT.az; a++) {
            if (was[e * HAT.az + a] > 0) continue;
            let best = 0, n = 0;
            for (let de = -1; de <= 1; de++) {
              const ee = e + de;
              if (ee < 0 || ee >= HAT.el) continue;
              for (let da = -w; da <= w; da++) { const x = was[ee * HAT.az + (a + da + HAT.az) % HAT.az]; if (x > 0) { n++; if (x > best) best = x; } }
            }
            if (n >= 3) R[e * HAT.az + a] = best;    // inside the crown, not past its edge (an edge has neighbours on one side only)
          }
        }
      }
      if (R) {                                    // the back of the head, from the middle down to 25 degrees: closed?
        const e0 = Math.floor((Math.PI / 2 - 25 * Math.PI / 180) / Math.PI * HAT.el), e1 = Math.floor(HAT.el / 2), wa = Math.round(HAT.az * 40 / 360);
        let all = 0, on = 0;
        for (let e = e0; e < e1; e++) for (let a = -wa; a < wa; a++) { all++; if (R[e * HAT.az + (a + HAT.az) % HAT.az] > 0) on++; }
        closed = all > 0 && on >= all * HAT.back;
      }
    }
    const under = (x, y, z) => {
      const dx = x - c.x, dy = y - c.y, dz = z - c.z, d = Math.hypot(dx, dy, dz);
      if (!(d > 0)) return false;
      const r = R[bin(dx / d, dy / d, dz / d)];
      return r > 0 && d < r + HAT.out;
    };
    const p = new THREE.Vector3(), mm = new THREE.Matrix4();
    let taken = 0;
    for (const l of lines) {
      const g = l.geometry, a = g.getAttribute('instanceStart'), data = a.data, U = l.userData;
      if (!U.s3dPos || U.s3dPos.length !== data.array.length) {
        U.s3dPos = data.array.slice();
        const ca = g.getAttribute('instanceColorStart');
        U.s3dCol = ca ? ca.data.array.slice() : null;
      }
      const ca = g.getAttribute('instanceColorStart'), src = U.s3dPos, col = U.s3dCol, stride = data.stride, segs = src.length / stride;
      if (!R) {                                   // no hat: every strand again
        if (U.s3dKept != null) { data.array.set(src); data.needsUpdate = true; if (ca && col) { ca.data.array.set(col); ca.data.needsUpdate = true; } g.instanceCount = Infinity; U.s3dKept = null; }
        continue;
      }
      mm.multiplyMatrices(Rinv, l.matrixWorld);
      const dst = data.array, cd = ca && col ? ca.data.array : null, cs = ca ? ca.data.stride : 0, eo = g.getAttribute('instanceEnd').offset;
      const gone = new Uint8Array(segs);
      for (let s = 0; s < segs; s++) {
        const o = s * stride;
        p.set(src[o + a.offset], src[o + a.offset + 1], src[o + a.offset + 2]).applyMatrix4(mm);
        let hide = under(p.x, p.y, p.z);
        if (!hide) { p.set(src[o + eo], src[o + eo + 1], src[o + eo + 2]).applyMatrix4(mm); hide = under(p.x, p.y, p.z); }
        gone[s] = hide ? 1 : 0;
      }
      if (closed) {                               // a strand: segments in a row, each starting where the one before ended
        for (let s0 = 0; s0 < segs;) {
          let s1 = s0 + 1;
          while (s1 < segs && src[s1 * stride + a.offset] === src[(s1 - 1) * stride + eo] && src[s1 * stride + a.offset + 1] === src[(s1 - 1) * stride + eo + 1]
            && src[s1 * stride + a.offset + 2] === src[(s1 - 1) * stride + eo + 2]) s1++;
          let touch = false, behind = false;
          for (let s = s0; s < s1; s++) {
            if (gone[s]) { touch = true; continue; }
            const o = s * stride;
            p.set(src[o + eo], src[o + eo + 1], src[o + eo + 2]).applyMatrix4(mm);
            if (p.z < c.z) behind = true;
          }
          if (touch && behind) gone.fill(1, s0, s1);
          s0 = s1;
        }
      }
      let k = 0;
      for (let s = 0; s < segs; s++) {
        const o = s * stride;
        if (gone[s]) { taken++; continue; }
        if (k !== s || U.s3dKept != null) {        // from the kept copy: an earlier hat left other strands here
          dst.set(src.subarray(o, o + stride), k * stride);
          if (cd) cd.set(col.subarray(s * cs, s * cs + cs), k * cs);
        }
        k++;
      }
      data.needsUpdate = true;
      if (cd) ca.data.needsUpdate = true;
      g.instanceCount = k;
      U.s3dKept = k;
    }
    for (const m of meshes) {
      if (!R) { if (m.userData.s3dHat) m.userData.s3dHat = null; continue; }
      const pos = m.geometry.getAttribute('position'), cov = new Uint8Array(pos.count);
      mm.multiplyMatrices(Rinv, m.matrixWorld);
      for (let i = 0; i < pos.count; i++) { p.fromBufferAttribute(pos, i).applyMatrix4(mm); if (under(p.x, p.y, p.z)) { cov[i] = 1; taken++; } }
      m.userData.s3dHat = cov;
    }
    return taken;
  }
  function bin(x, y, z) {
    const az = Math.min(HAT.az - 1, Math.floor((Math.atan2(x, z) + Math.PI) / (2 * Math.PI) * HAT.az));
    const el = Math.min(HAT.el - 1, Math.max(0, Math.floor((Math.asin(Math.max(-1, Math.min(1, y))) + Math.PI / 2) / Math.PI * HAT.el)));
    return el * HAT.az + az;
  }
  // the middle of the head in the body's space: the head bone, a little up and forward (where the skull's middle is)
  function headCentre(THREE, v) {
    const b = v.base && v.base.bones && v.base.bones.get('SKEL_Head');
    if (!b) return null;
    v.base.root.updateMatrixWorld(true);
    const p = b.getWorldPosition(new THREE.Vector3()).applyMatrix4(v.base.root.matrixWorld.clone().invert());
    return p.add(new THREE.Vector3(0, HEAD_UP, HEAD_FWD));
  }
  const HEAD_UP = 0.07, HEAD_FWD = 0.015;

  // ---- heels (Save Garage 1.63.1 ui/wardrobe/viewer-stances.js, changed): the feet models (the drawable's id in the
  // model's file name) with a mid or a high heel, and the leg bones of Lucia's heels idle from the game's own clip
  // (gameplay@locomotion@female_character@lucia@normal@standing_heels@idle, frame by Save Garage's generator): r is the
  // turn from the rest pose (posed = rest x r). Only the legs: the stage's own relaxed arms stay
  const HEELS = Object.freeze({mid: ['1acd5dd3', '8f060446', 'fab5de32'], high: ['1e16c225', '4aa6edb4', '6255fc16', '7e82764eaed2740f', '8d9aa1eef77da673', '9604d300',
    '99757c688c35dead', 'b9185725', 'bd413dc59f6608bb', 'dd815cab', 'e8a6b03e', 'f85a9129fb75bf7e']});
  const HEEL_LEGS = Object.freeze({
    SKEL_L_Thigh: [-0.23385, 0.01702, 0.15054, 0.9604], SKEL_L_Calf: [-0.01041, 0.01691, -0.01725, 0.99965], SKEL_L_Foot: [0.0889, 0.0097, 0.07899, 0.99286], SKEL_L_Toe0: [-0.01896, -0.02312, 0.00004, 0.99955],
    SKEL_R_Thigh: [0.11269, 0.18252, 0.07857, 0.97356], SKEL_R_Calf: [-0.00349, -0.13833, 0.01714, 0.99023], SKEL_R_Foot: [0.07619, 0.00799, 0.08764, 0.9932], SKEL_R_Toe0: [0.01896, -0.02312, 0.00018, 0.99955]});
  const HEEL_SET = new Set([...HEELS.mid, ...HEELS.high]);
  const guidOf = file => (/(?:^|[_/])([0-9a-f]{8,16})\.[a-z0-9.]*glb$/i.exec(String(file || '')) || [])[1] || '';
  // who, the model files of the worn feet pieces -> {bones: {name: [x, y, z, w]}} (a turn from rest) or null
  function heels(who, files) {
    if (who !== 'lucia' || !Array.isArray(files) || !files.some(f => HEEL_SET.has(guidOf(f).toLowerCase()))) return null;
    return {bones: HEEL_LEGS};
  }

  // ---- never bare: a plain grey vest and shorts, made from the body's own skin meshes (the same skeleton, so they follow
  // the pose and a body shape), drawn a little in front of the skin. need {chest, hips}: which of the two to show. Made
  // once per body, then only shown or hidden. Answers true when one is shown
  // by place in the body's own space (measured on both bodies: the pelvis bone, the upper arm's joint): the vest from a hand
  // under the breasts to the shoulders, inside the arm joints; the shorts from the waist to the upper thigh. Never the arms,
  // hands, neck or head (a vertex goes by the bone that moves it most)
  const BAND = {never: /Arm|Hand|Finger|Thumb|Neck|Head|Calf|Foot|Toe/i, chestLow: 0.19, chestTop: 0.005, chestIn: 0.01, hipsLow: 0.21, hipsTop: 0.12, hipsX: 0.26};
  // the skin's triangles of the two bands, once per body: [{o: skin mesh, chest: [index triples], hips: [...]}], or null
  function bands(THREE, v) {
    const base = v.base && v.base.root;
    if (!base) return null;
    if (base.userData.s3dBands !== undefined) return base.userData.s3dBands;
    const roots = new Set([...v.slots.values()].map(s => s.root)), skin = [];
    const walk = o => { if (roots.has(o) || o.userData.s3dStandIn) return; if (o.isSkinnedMesh && o.userData.sgLayer && o.userData.sgLayer !== HEAD && o.geometry && o.geometry.index) skin.push(o); for (const c of o.children) walk(c); };
    walk(base);
    base.updateMatrixWorld(true);
    const Rinv = base.matrixWorld.clone().invert(), at = n => { const b = v.base.bones.get(n); return b ? b.getWorldPosition(new THREE.Vector3()).applyMatrix4(Rinv) : null; };
    const pelvis = at('SKEL_Pelvis'), arm = at('SKEL_L_UpperArm') || at('SKEL_R_UpperArm');
    if (!pelvis || !arm) return (base.userData.s3dBands = null);
    const chest = [pelvis.y + BAND.chestLow, arm.y - BAND.chestTop, Math.abs(arm.x) - BAND.chestIn], hips = [pelvis.y - BAND.hipsLow, pelvis.y + BAND.hipsTop, BAND.hipsX];
    const out = [];
    for (const o of skin) {
      const g = o.geometry, si = g.getAttribute('skinIndex'), sw = g.getAttribute('skinWeight'), pos = g.getAttribute('position');
      if (!si || !sw || !pos) continue;
      const mm = new THREE.Matrix4().multiplyMatrices(Rinv, o.matrixWorld), p = new THREE.Vector3();
      const part = new Int8Array(pos.count);           // 1 chest, 2 hips, 0 neither
      for (let i = 0; i < pos.count; i++) {
        let best = 0, w = -1;
        for (let k = 0; k < 4; k++) { const x = sw.getComponent(i, k); if (x > w) { w = x; best = si.getComponent(i, k); } }
        const name = (o.skeleton.bones[best] && o.skeleton.bones[best].name) || '';
        if (BAND.never.test(name)) continue;
        p.fromBufferAttribute(pos, i).applyMatrix4(mm);
        const x = Math.abs(p.x);
        part[i] = p.y >= chest[0] && p.y <= chest[1] && x <= chest[2] ? 1 : p.y >= hips[0] && p.y < hips[1] && x <= hips[2] ? 2 : 0;
      }
      const all = o.userData.sgIndex || g.index.array, one = {o, chest: [], hips: []};
      for (let t = 0; t < all.length; t += 3) {
        const n = part[all[t]];
        if (n && part[all[t + 1]] === n && part[all[t + 2]] === n) one[n === 1 ? 'chest' : 'hips'].push(all[t], all[t + 1], all[t + 2]);
      }
      if (one.chest.length || one.hips.length) out.push(one);
    }
    return (base.userData.s3dBands = out);
  }
  function standIn(THREE, v, need = {}) {
    const base = v.base && v.base.root;
    if (!base) return false;
    let made = base.userData.s3dStandIn;
    if (!made && (need.chest || need.hips)) {
      const list = bands(THREE, v);
      if (!list) return false;
      made = base.userData.s3dStandIn = {chest: [], hips: []};
      const mat = new THREE.MeshStandardMaterial({color: 0x8a8a94, roughness: 0.92, metalness: 0, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -6});
      mat.userData.s3dStandIn = true;
      for (const one of list) for (const key of ['chest', 'hips']) {
        const o = one.o, g = o.geometry;
        if (!one[key].length) continue;
        const g2 = new THREE.BufferGeometry();
        for (const a of ['position', 'normal', 'skinIndex', 'skinWeight']) if (g.getAttribute(a)) g2.setAttribute(a, g.getAttribute(a));
        g2.setIndex(one[key]);
        const m = new THREE.SkinnedMesh(g2, mat);
        m.bind(o.skeleton, o.bindMatrix);
        m.position.copy(o.position); m.quaternion.copy(o.quaternion); m.scale.copy(o.scale);
        m.frustumCulled = false; m.castShadow = true; m.receiveShadow = true; m.visible = false;
        m.userData.s3dStandIn = key;
        o.parent.add(m);
        made[key].push(m);
      }
    }
    if (!made) return false;
    let on = false;
    for (const key of ['chest', 'hips']) for (const m of made[key]) { m.visible = !!need[key]; on ||= m.visible; }
    return on;
  }
  // what covers chest and hips: the slots of the stage's index (top, outer and full the chest; bottom and full the hips)
  const COVERS = {chest: new Set(['top', 'outer', 'full']), hips: new Set(['bottom', 'full'])};
  // which of chest and hips is bare (review 2026-12-16: by the slot name alone a teddy, a bustier or a fishnet top in the
  // index slot 'accessory' left the chest "bare", and the grey vest went over them). opt: {pieces: [{slot, s}] drawn now
  // (s: the viewer's slot), parts: ['chest', 'hips'] to look at}. A part is covered when a drawn piece's slot is one of
  // COVERS, or when the drawn pieces' masks (and the cover pass) together take away at least BARE_MIN of the skin there
  const BARE_MIN = 0.05;
  function bare(THREE, v, opt = {}) {
    const out = {chest: false, hips: false}, pieces = Array.isArray(opt.pieces) ? opt.pieces : [];
    const want = (Array.isArray(opt.parts) ? opt.parts : ['chest', 'hips']).filter(p => COVERS[p] && !pieces.some(x => COVERS[p].has(x.slot)));
    if (!want.length) return out;
    const list = v.base && v.base.root ? bands(THREE, v) : null;
    const hides = pieces.flatMap(x => (x.s && Array.isArray(x.s.hides) ? x.s.hides : []).filter(realMask));
    for (const part of want) {
      let all = 0, hid = 0;
      for (const one of list || []) {
        const tri = one[part], o = one.o, g = o.geometry, layer = o.userData.sgLayer, r = layer ? regions(g) : null;
        if (!tri.length) continue;
        all += tri.length / 3;
        let hide = null;
        if (r) for (const h of hides) if (h[0] === layer) { const b = maskBits(h[1]); hide ||= new Uint8Array(256); for (let n = 1; n < 256; n++) hide[n] |= b[n]; }
        const cov = o.userData.s3dCover instanceof Uint8Array && o.userData.s3dCover.length === g.getAttribute('position').count ? o.userData.s3dCover : null;
        if (!hide && !cov) continue;
        for (let t = 0; t < tri.length; t += 3) {
          const a = tri[t], b = tri[t + 1], c = tri[t + 2];
          if ((hide && hide[r[a]] && hide[r[b]] && hide[r[c]]) || (cov && cov[a] && cov[b] && cov[c])) hid++;
        }
      }
      out[part] = !(all && hid >= all * BARE_MIN);
    }
    return out;
  }

  window.Stage3DFit = Object.freeze({cull, cover, coverNow, layers, hats, headCentre, heels, standIn, bare, guidOf, COVERS, BARE_MIN, HEELS, COVER, HAT, INSET, INSET_MAX,
    _maskBits: maskBits, _bin: bin});
})();
