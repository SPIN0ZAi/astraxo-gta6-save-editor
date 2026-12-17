'use strict';
// Car Studio in 3D (Trial, 2026-12-13). Astra XO, GPL-3.0. The car of the Car Studio as a real 3D model: turn it, zoom, look
// inside, open the doors. Every pick of the Studio (wheels, paint job, body parts, steering wheel ...) shows on it at once.
//
// Built on Save Garage by NotHGM (https://github.com/NotHGM/save-garage, GPL-3.0 with the additional terms in
// NOTICE-SaveGarage): ui/sg3d/viewer3d.js (v1.56.0, unchanged) opens and draws the models, ui/sg3d/garage3d.js (v1.60.1,
// unchanged) works out which files make up a car with the picked parts. MODIFIED from its v1.60.1 ui/viewer3d.js and written
// anew here: the car paint and glass materials (dress) and how wheels and parts of another car are put on this car's own
// spots (place, wheels). This is a modified version, not the official Save Garage. See NOTICE.md.
//
// THE MODELS are Save Garage's, exported from the game's files and hosted at https://savegarage.dev/assets3d/. They are never
// part of this app. Nothing is fetched while the 3D switch (ui/stage3d.js, the same one as the Outfit studio's) is off; the
// page asks this editor's own server (GET /api/stage3d/..., engine/stage3d.py), which fetches only files the list names.
//
// Load as a classic script after stage3d.js. API (window.Car3D):
//   on(h)                          is the Car Studio drawn with the 3D stage (the user's choice; never chosen: on in the owner's
//                                  build only; not for a car without a model, not while the models can't be had)
//   html(h) / after(root, h)       the stage's place in the Car Studio as text (or the line and the button beside the normal
//                                  picture), and after each page draw what the stage shows. h: ui/app.js car3dHost
//   action(name, el, h)            a click on one of its buttons (car3d...)
//   mount(el, {lang}) -> stage     one stage in el (tools/car3d_test.html): .show(look), .view(name), .dispose() ...
//   plan(G, v, words, pick, rims, stand)  which files a car with these parts and picks is made of (the page test reads it)
(function () {
  if (window.Car3D) return;
  const S3 = () => window.Stage3D;
  const T = () => (S3() && S3().tools) || null;
  const HEX = /^[0-9a-f]{8}$/, NONE = '00000000';
  const VKEY = 'astra.car3d.view';

  function words(lang) {
    const all = window.CAR3D_COPY || {}, t = S3();
    const id = lang || (t && t.lang ? t.lang() : 'en');
    return Object.assign({}, t && t.words ? t.words(id) : {}, all.en || {}, all[id] || {});
  }
  const fill = (s, o) => String(s || '').replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  const REDUCED = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const lowEnd = () => typeof matchMedia === 'function' && matchMedia('(max-width: 720px), (pointer: coarse)').matches;
  const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

  // ---- the view settings, kept in this browser
  const CHOICES = {light: ['studio', 'soft', 'neon'], quality: ['normal', 'sharp']};
  // the sharp car files (about 5 MB a car, the small ones about 1 MB) on a PC; the small ones on a phone, with little memory,
  // when the browser saves data, and after a load that the page did not survive (MARK stays in the browser then)
  const MARK = VKEY + '-loading';
  const roomy = () => { const n = typeof navigator === 'object' && navigator || {}; return !lowEnd() && !(n.deviceMemory <= 4) && !(n.connection && n.connection.saveData); };
  function mark(on) { try { if (on) localStorage.setItem(MARK, '1'); else localStorage.removeItem(MARK); } catch { /* storage off */ } }
  function settings() {
    const out = {light: 'studio', quality: roomy() ? 'sharp' : 'normal', room: false, spin: false};
    try {
      const j = JSON.parse(localStorage.getItem(VKEY) || 'null') || {};
      for (const k of Object.keys(CHOICES)) if (CHOICES[k].includes(j[k])) out[k] = j[k];
      for (const k of ['room', 'spin']) if (typeof j[k] === 'boolean') out[k] = j[k];
    } catch { /* storage off, or not ours */ }
    return out;
  }
  function keep(x) { try { localStorage.setItem(VKEY, JSON.stringify(x)); } catch { /* this page only */ } }
  try { if (localStorage.getItem(MARK)) { mark(false); keep(Object.assign(settings(), {quality: 'normal'})); } } catch { /* storage off */ }
  window.addEventListener?.('pagehide', () => mark(false));

  // ---- the modules and the data
  let MODS = null;
  function modules() {
    const t = T();
    return MODS ||= Promise.all([t.modules(), import(t.BASE + 'sg3d/garage3d.js')]).then(([m, G]) => {
      const x = {THREE: m.THREE, V: m.V, G};
      x.Room = makeRoom(x);
      return x;
    }).catch(e => { MODS = null; throw t.failure('module', {cause: e}); });
  }
  const filesAt = () => T().API + 'file/';
  const fileOf = src => src.url.slice(filesAt().length);
  const cars = new Map(), donors = new Map();          // our car id (or a model hash) -> its 3D data; part -> a car that has it
  // no signal goes in: the answer is kept for every later ask of the same car or part, and a click while it is still on its
  // way takes back only the asker (show()), not the request the next one waits for too
  function carOf(id) {
    if (!cars.has(id)) {
      const p = T().api('car/' + id, null, 'json', true).then(async j => {
        const {G} = await modules();
        const v = j && j.format === 'astra-car3d/1' ? G.readGarage(j.manifest, filesAt())[j.hash] : null;
        if (!v || !Object.keys(v.configs).length) throw T().failure('none');
        realPaint(v);
        const partly = {};                            // part -> body nodes it takes only some triangles of (stage3d.py hides_partly)
        for (const [w, m] of Object.entries(((j.manifest.vehicles || {})[j.hash] || {}).mods || {})) if (HEX.test(w) && Array.isArray(m && m.hides_partly)) partly[w] = m.hides_partly.filter(n => typeof n === 'string').slice(0, 60);
        return {id, hash: j.hash, partly, words: (j.words || []).filter(w => HEX.test(w)), stand: (j.stand || []).filter(x => Array.isArray(x) && HEX.test(x[1]) && (!x[2] || HEX.test(x[2]))), v, room: j.room || null};
      });
      cars.set(id, p);
      p.catch(() => { if (cars.get(id) === p) cars.delete(id); });
    }
    return cars.get(id);
  }
  // Pure magenta is the game's mark for "no colour set here" (the P-996 LAZER, the 015A airliner, the Lombike, some builds of the
  // Street Blazer and the Alvino): such a build gets the colour most of the vehicle's own colour lists begin with
  function realPaint(v) {
    const n = new Map();
    for (const l of v.palettes || []) if (l && l[0]) n.set(l[0], (n.get(l[0]) || 0) + 1);
    const top = [...n].sort((a, b) => b[1] - a[1])[0];
    for (const c of Object.values(v.configs)) if (/^#ff00ff$/i.test(c.paint || '')) c.paint = top ? top[0] : '#9a9ca3';
  }
  // another car that has a model of this part: {v, hash, slot}, or null when no car has one
  function donorOf(part) {
    if (!donors.has(part)) {
      const p = T().api('part/' + part, null, 'json').then(async j => {
        const {G} = await modules(), v = G.readGarage(j.manifest, filesAt())[j.hash];
        return v && G.hasModel(v, part) ? {v, hash: j.hash, slot: (v.mods[part] || {}).slot || ''} : null;
      }).catch(e => { if (e && e.code === 'none') return null; if (donors.get(part) === p) donors.delete(part); throw e; });
      donors.set(part, p);
    }
    return donors.get(part);
  }

  // ---- what a car is made of. words: the part words on the car (8 hex digits each); pick: the Studio's picks {x: a shared
  // build's words in one text, r: rim, l: paint job ('00000000': none), m: {slot: part}}; rims: every rim word there is.
  // -> {n: the game's configuration closest to the car, mods: {slot: part} that differ from it, clear: slots whose own part
  // comes off, other: [{part, wheel}] parts this car has no model of (another car may), picked: the parts of pick, differs:
  // the places where the car looks different from the game: its own hood or bumper is in no file, and a part like it stands in
  // for it, or nothing does (stand: [[our place, slot, part or '']], engine/stage3d.py STAND)}
  // now: what is on the car now {m: {our place: part}, l: paint job}: a steering wheel, a seat, an aerial that only another
  // car's set has is drawn from there (quiet: no word when no set has it); a paint job without a file is named (bare)
  const WHEELY = /^(rims|tyres|brakediscs|calipers|chassis|bodyshell)/;       // never taken off without another one in its place
  const RIMS = /^rims(_front|_rear)?$/;
  const UNSEEN = /^(respray|boost$|transmission|engine$|suspension|wheel_rim_size|tyres_|plate_front|plate_position|exhaust_vfx|light_tint)/;
  // no files of their own: how a panel is finished, and how high the car stands (Room.finish, Room.ride)
  const LOOKS = /^(respray_|suspension$)/;
  // a finish by its English name in our lists ("22K Brushed Gold (2)") -> how it looks: {c: colour, m: metal, r: rough, coat,
  // weave: 1 twill, 2 plain, 3 forged, big}, {body: true} (the car's own colour), or null (the normal one, or no name we know).
  // The colours are our own reading of the names, not the game's numbers
  const HUES = {black: '#111214', blue: '#1646b8', green: '#1f8a3b', 'dark green': '#0f4a26', lime: '#86c81a', orange: '#e0661a', pink: '#e76a9f', 'hot pink': '#ec2a86', purple: '#5d2a9c', red: '#b5161c',
    yellow: '#e8bd16', white: '#eceded', gray: '#74787d', beige: '#c9b48f', brown: '#5b3a22', cream: '#e9dfc4', maroon: '#5a1420', wine: '#561226', taupe: '#8a7b6c', violet: '#7a4bc0'};
  const METALS = {'12k': ['#d9c08a', 0.16], '18k': ['#e0b254', 0.15], '18k rose': ['#dd9c82', 0.15], '22k': ['#e6a935', 0.15], '24k': ['#f0a51c', 0.14], chrome: ['#eef1f4', 0.05], 'satin chrome': ['#d5d9dd', 0.32],
    'stainless steel': ['#c2c6ca', 0.26], aluminum: ['#cdd0d3', 0.36], brass: ['#c9a24a', 0.22], copper: ['#c4703f', 0.2], titanium: ['#9a958d', 0.32], 'plain steel': ['#9a9ea3', 0.42], 'black steel': ['#26282c', 0.3],
    'black metal': ['#1d1f22', 0.36], 'black coated': ['#17181a', 0.5], galvanized: ['#a9b0b5', 0.5], 'galvanized steel': ['#a9b0b5', 0.5], 'galvanized black': ['#2b2e31', 0.5]};
  function finishOf(name) {
    const n = String(name || '').toLowerCase().replace(/ \(\d+\)$/, '').trim();
    if (n === 'body color') return {body: true};
    if (/carbon$/.test(n)) { const gloss = /gloss/.test(n); return {c: '#24262a', m: 0.15, r: gloss ? 0.35 : 0.55, coat: gloss ? 1 : 0.12, weave: /forged/.test(n) ? 3 : /plain/.test(n) ? 2 : 1, big: /^large/.test(n)}; }
    const g = /^(\d\dk(?: rose)?) (brushed |turned )?gold$/.exec(n);
    if (g && METALS[g[1]]) return {c: METALS[g[1]][0], m: 1, r: g[2] ? 0.36 : METALS[g[1]][1], coat: 0};
    if (METALS[n]) return {c: METALS[n][0], m: 1, r: METALS[n][1], coat: 0};
    const a = /^(anodized|gloss|satin) (.+)$/.exec(n);
    if (a && HUES[a[2]]) return a[1] === 'anodized' ? {c: HUES[a[2]], m: 1, r: 0.27, coat: 0.25} : {c: HUES[a[2]], m: 0, r: a[1] === 'gloss' ? 0.4 : 0.5, coat: a[1] === 'gloss' ? 1 : 0};
    if (n === 'black plastic') return {c: '#17181a', m: 0, r: 0.78, coat: 0};
    if (n === 'shiny black plastic') return {c: '#0f1012', m: 0, r: 0.3, coat: 0.8};
    if (n === 'vinyl roof') return {c: '#151517', m: 0, r: 0.88, coat: 0};
    if (HUES[n]) return {c: HUES[n], m: 0, r: 0.4, coat: 0.7};
    return null;
  }
  // "Lowered 03" -> -0.03, "Raised 14" -> 0.14: the number in the part's name, read as centimetres
  function rideOf(name) { const m = /^(lower|rais)\w* 0*(\d+)$/i.exec(String(name || '')); return m ? (/^l/i.test(m[1]) ? -1 : 1) * Math.min(30, Number(m[2])) / 100 : 0; }
  // what a finish goes on: the slots of the pieces that have a file of their own, else the shapes of the body that hang on
  // these bones (bake's c3Region); rest: every shape of the piece, not its painted ones alone. Not here, so named in the note:
  // trim, stitching and the bed liner, which no file marks
  // the game's paint finishes as our own materials: the names are the game's, the looks our reading of them
  const COATS = [[/chrome/i, {metalness: 1, roughness: 0.05, clearcoat: 0.3}], [/brushed/i, {metalness: 1, roughness: 0.38, clearcoat: 0}], [/flip|shift/i, {metalness: 0.7, roughness: 0.3, iridescence: 1, iridescenceIOR: 1.9}],
    [/pearl/i, {metalness: 0.5, roughness: 0.32, iridescence: 0.6, iridescenceIOR: 1.5}], [/glitter/i, {metalness: 0.8, roughness: 0.35}], [/matte metallic/i, {metalness: 0.7, roughness: 0.62, clearcoat: 0}],
    [/matte/i, {metalness: 0, roughness: 0.85, clearcoat: 0}], [/satin metallic/i, {metalness: 0.7, roughness: 0.45, clearcoat: 0.25, clearcoatRoughness: 0.4}], [/satin/i, {metalness: 0.1, roughness: 0.5, clearcoat: 0.3, clearcoatRoughness: 0.45}],
    [/metallic/i, {metalness: 0.7, roughness: 0.34}], [/gloss/i, {metalness: 0, roughness: 0.4}]];
  const PANELS = {
    respray_ext_bonnet: {slots: /^bonnet$/, region: 'bonnet'}, respray_ext_bumper_f: {slots: /^bumper_f$/, region: 'bumper_f'}, respray_ext_bumper_r: {slots: /^bumper_r$/, region: 'bumper_r'},
    respray_ext_mirrors: {slots: /^wing_mirrors?/, region: 'mirror'}, respray_ext_roof: {slots: /^roof$/, region: 'roof'}, respray_ext_spoiler_body: {slots: /^(roof_)?spoiler/, region: 'spoiler'},
    respray_eng_exh_tips: {slots: /^exhaust/, region: 'exhaust', rest: true}, respray_wheel_brake_caliper: {slots: /^calipers/, rest: true}};
  const REGION = [[/^bonnet(_mesh)?$/, 'bonnet'], [/^bumper_f$/, 'bumper_f'], [/^bumper_r$/, 'bumper_r'], [/^mirror_[lr]$/, 'mirror'], [/^exhaust_(pipe|tip)/, 'exhaust'], [/^(boot_)?spoiler/, 'spoiler'], [/^mirrorglass|_glass$/, 'glass']];
  const regionOfName = n => (REGION.find(([re]) => re.test(n)) || ['', ''])[1];
  function plan(G, v, base, pick, rims, stand, now) {
    pick = pick || {};
    const list = typeof pick.x === 'string' && pick.x ? pick.x.match(/[0-9a-f]{8}/g) || [] : base || [];
    const n = G.closestConfig(v, list);
    if (n == null) return null;
    const cfg = v.configs[n], name = sl => v.slotNames[sl] || '', has = new Set(list);
    const mods = G.modsFromWords(v, n, list), clear = new Set(), other = [];
    for (const [sl, p] of Object.entries(cfg.slots)) {
      if (!mods[sl] && cfg.parts.includes(p) && !has.has(p) && !WHEELY.test(name(sl))) clear.add(sl);
    }
    const put = (part, wheel) => {
      const m = v.mods[part];
      if (m) { mods[m.slot] = part; clear.delete(m.slot); } else other.push({part, wheel: !!wheel});
    };
    const rim = HEX.test(pick.r || '') ? pick.r : rims ? list.find(w => rims.has(w)) : '';
    if (rim && (pick.r || !v.mods[rim])) put(rim, true);
    if (pick.l === NONE) {
      for (const sl of new Set([...Object.keys(cfg.slots), ...Object.keys(mods)])) if (name(sl) === 'livery') { delete mods[sl]; clear.add(sl); }
    } else if (HEX.test(pick.l || '')) put(pick.l);
    for (const [place, h] of Object.entries(pick.m || {})) if (HEX.test(h || '') && !LOOKS.test(place)) put(h);
    if (!pick.x) for (const [place, part] of Object.entries((now && now.m) || {})) {
      if (!HEX.test(part || '') || (pick.m || {})[place] || UNSEEN.test(place) || LOOKS.test(place) || v.mods[part] || cfg.parts.includes(part)) continue;
      other.push({part, quiet: true, place});
    }
    const picked = [pick.r, pick.l === NONE ? '' : pick.l, ...Object.values(pick.m || {})].filter(h => HEX.test(h || '')), differs = [];
    for (const [place, sl, part] of stand || []) {
      if (mods[sl] || (cfg.slots[sl] && !clear.has(sl))) continue;             // a part of the car's lists is there
      if (part && (v.mods[part] || {}).slot === sl) { mods[sl] = part; clear.delete(sl); }
      differs.push(place);
    }
    const worn = (now && now.l) || '', bare = !pick.x && !pick.l && HEX.test(worn) && worn !== NONE && !G.hasModel(v, worn) ? [worn] : [];
    return {n, mods, clear: [...clear], other, picked, differs, bare};
  }

  // the files of a plan: {files: [{key, file, size, role, siren, part, fit}], spots: the car's own wheel files {file, rim: the
  // rim that came off} (the places of another car's wheels), hidden, paint, missing: [part]}. others: Map part ->
  // {v, hash, slot} | null (donorOf). guide: a part of this car's own for the same place. A few cars (Dubsta, '70 Ganado,
  // Tempesta) have the steering wheel's bone only in the files of their own steering wheels, not in the body's
  // the body triangles a part in slot sl replaces: the own option of that slot that hides least says which (its hides_partly
  // nodes, and of them the triangles on the joints hdcar.hides names); with no such option the body's triangles on the panel's
  // own joint (CarFit.PANEL_BONES). The same rule as tools/car_fit_data.mjs panelOf. hd: the HD body, whose node names are others
  function joaat(s) {
    let h = 0;
    for (const c of new TextEncoder().encode(String(s).toLowerCase())) { h = (h + c) >>> 0; h = (h + (h << 10)) >>> 0; h = (h ^ (h >>> 6)) >>> 0; }
    h = (h + (h << 3)) >>> 0; h = (h ^ (h >>> 11)) >>> 0; return ((h + (h << 15)) >>> 0).toString(16).padStart(8, '0');
  }
  // 2026-12-16 (join, review of cars-fit item 3): the rule is CarFit.panelOf (ui/carfit.js, tested by tools/test_carfit.mjs);
  // without carfit.js no panel is hidden
  const panelOf = (v, sl, w, partly, hd) => (window.CarFit && window.CarFit.panelOf ? window.CarFit.panelOf(v, sl, w, partly, hd) : null);
  function filesFor(G, car, p, others, tier) {
    const v = car.v, mods = Object.assign({}, p.mods), clear = new Set(p.clear), missing = [], far = [];
    for (const {part, wheel, quiet} of p.other) {
      const d = others.get(part);
      if (!d) { if (!quiet) missing.push(part); continue; }
      const off = wheel ? Object.keys(Object.assign({}, v.configs[p.n].slots, mods)).filter(sl => RIMS.test(v.slotNames[sl] || '')) : [];
      for (const sl of new Set([d.slot, ...off])) if (sl) { delete mods[sl]; clear.add(sl); }
      far.push({part, wheel, d});
    }
    // the whole-car high-detail file is never used: a swapped part would load the car a second time
    const own = Object.assign({}, v, {configs: Object.assign({}, v.configs, {[p.n]: Object.assign({}, v.configs[p.n], {hd: null})})});
    const asm = G.assemble(own, p.n, tier, {mods, clear: [...clear], words: far.map(f => f.part)});
    if (!asm) return null;
    const of = new Map();                                                  // a file's address -> the picked part it belongs to
    for (const part of Object.values(mods)) {
      for (const s of G.partFiles(v, part)) of.set(s.url, part);
      const pc = v.tiers.web.pieces;
      for (const k of (v.mods[part] || {}).pieces || []) if (pc[k] && pc[k].hd) of.set(pc[k].hd.url, part);
      const dc = v.decals[part];
      if (dc) { of.set(dc.src.url, part); if (dc.hd) of.set(dc.hd.url, part); }
    }
    const slotOf = new Map();                                              // a file's address -> the place it stands in ('bonnet')
    for (const [sl, part] of Object.entries(Object.assign({}, v.configs[p.n].slots, mods))) {
      const pc = v.tiers.web.pieces;
      for (const k of (v.mods[part] || {}).pieces || []) if (pc[k]) { slotOf.set(pc[k].src.url, v.slotNames[sl] || sl); if (pc[k].hd) slotOf.set(pc[k].hd.url, v.slotNames[sl] || sl); }
    }
    const files = [], spots = [];
    for (const f of asm.files) {
      const file = fileOf(f.src);
      if (f.role === 'wheel') spots.push({file, rim: !!f.ref});
      if (f.ref) continue;
      files.push({key: file, file, size: f.src.size, role: f.role, siren: f.siren, part: of.get(f.src.url) || '', slot: slotOf.get(f.src.url) || ''});
    }
    for (const {part, wheel, d} of far) {
      const mine = wheel ? null : Object.values(v.mods).find(m => m.slot === d.slot && (m.pieces || []).some(k => v.tiers.web.pieces[k]));
      const guide = mine ? fileOf(v.tiers.web.pieces[mine.pieces.find(k => v.tiers.web.pieces[k])].src) : '';
      for (const f of G.foreignFiles(d.v, part, tier, asm.parts)) {
        const file = fileOf(f.src), w = wheel || f.role === 'wheel';
        files.push({key: file + (w ? '|wheel' : '|fit'), file, size: f.src.size, role: w ? 'wheel' : f.role, siren: false, part, slot: wheel ? 'rims' : d.v.slotNames[d.slot] || '', fit: w ? 'wheel' : 'bones', guide});
      }
    }
    // 2026-12-16 (fit check): the factory panels inside the body that a part of another place replaces (panelsOf)
    const panels = [];
    // only for parts of OTHER cars (join, review item 3): the car's own options are drawn as the game's files have them
    for (const {wheel, d} of far) if (!wheel && d.slot) panels.push(panelOf(v, d.slot, '', car.partly, asm.hdBody));
    return {files, spots, hidden: asm.hidden, paint: asm.paint, tier: asm.tier, hash: car.hash, panels: panels.filter(x => x && (x.bones.size || (x.nodes && x.nodes.size) || x.whole.size)),
      missing: [...p.bare, ...p.picked.filter(x => missing.includes(x) || asm.missing.includes(x))], bytes: files.reduce((a, f) => a + (f.size || 0), 0)};
  }

  // ---- the viewer: Save Garage's Showroom with plain shapes instead of skinned ones, so a wheel of another car can be moved,
  // a door opened and a panel given its own finish
  // what swings open: the bone, and everything that hangs on it
  const SWING = {door_dside_f: 'door', door_pside_f: 'door', door_dside_r: 'door', door_pside_r: 'door', bonnet: 'lid', boot: 'lid',
    boot_2: 'lid', trunk: 'lid', tailgate: 'lid'};
  const FOV = 30;
  const TYRE = {bicycle: [0.085, 0.085], motorcycle: [0.22, 0.3]};
  const CORNER = /@wheel_([lr](?:f|r|m\d*))(?:_inr)?/;
  const GLASS = /glass|window|windscreen|screen_[fr]/i, LAMP = /#lamp|#siren/;
  const shaderOf = n => (/shader\d+_([0-9a-f]{8})/.exec(n) || [])[1] || '';
  const matName = m => String((m && m.name) || '');

  function makeRoom({THREE, V}) {
    // file -> its shapes, ready to be copied, newest last; as many as fit in this much graphics memory (a car takes 25 to 50 MB,
    // in the sharp picture several times that). What is on the stage is never thrown out
    const KEPT = new Map(), KEEP_BYTES = (lowEnd() ? 140 : 420) << 20;
    let kept = 0;
    const each = (root, fn) => root.traverse(o => { if (o.isMesh) fn(o); });
    const mats = o => [].concat(o.material || []);
    function freeRec(r) {
      each(r.obj, o => { o.geometry.dispose(); for (const m of mats(o)) { for (const x of Object.values(m)) if (x && x.isTexture) x.dispose(); m.dispose(); } });
    }
    function forget() { for (const r of KEPT.values()) freeRec(r); KEPT.clear(); kept = 0; }

    // the places of a car's bones, from its body: {at: name -> world matrix, up: name -> the name above it}
    function rigOf(objs) {
      const at = new Map(), up = new Map();
      for (const obj of objs) {
        obj.updateMatrixWorld(true);
        obj.traverse(o => {
          if (o.isMesh || !o.name || at.has(o.name)) return;
          at.set(o.name, o.matrixWorld.clone());
          if (o.parent && o.parent.name && o.parent !== obj) up.set(o.name, o.parent.name);
        });
      }
      return {at, up};
    }
    // which bones a file's shapes hang on
    function usedBones(obj) {
      const used = new Set();
      each(obj, o => {
        const si = o.isSkinnedMesh && o.geometry.attributes.skinIndex, sw = o.geometry.attributes.skinWeight;
        if (!si) return;
        const seen = new Set();
        for (let i = 0; i < si.count; i++) for (let k = 0; k < 4; k++) if (!sw || sw.getComponent(i, k) > 0.01) seen.add(si.getComponent(i, k));
        for (const k of seen) if (o.skeleton.bones[k]) used.add(o.skeleton.bones[k]);
      });
      return used;
    }
    // a file's skinned shapes as plain ones. rig: the car's bones; fit: a part of another car, each of its bones put where
    // this car's bone of that name is (a bone this car has not: where its parent went; the first one a part hangs on: the
    // car's own middle, 'chassis', as the game does). What hangs on a door or a lid gets a group of its own (SWING)
    function bake(obj, rig, fit) {
      obj.updateMatrixWorld(true);
      const place = new Map(), used = fit ? usedBones(obj) : null, mid = fit ? rig.at.get('chassis') : null;
      const topUsed = n => { if (!used.has(n)) return false; for (let q = n.parent; q; q = q.parent) if (used.has(q)) return false; return true; };
      const where = n => {
        if (!fit) return n.matrixWorld;
        let m = place.get(n);
        if (m) return m;
        m = rig.at.get(n.name) || (mid && topUsed(n) ? mid : n.parent && n.parent !== obj ? new THREE.Matrix4().multiplyMatrices(where(n.parent), n.matrix) : n.matrixWorld);
        place.set(n, m);
        return m;
      };
      const swingOf = node => {
        for (let n = node, i = 0; n && i < 60; n = n.parent, i++) {
          if (SWING[n.name] && rig.at.has(n.name)) return n.name;
          let up = rig.up.get(n.name);
          if (up) { for (let j = 0; up && j < 60; up = rig.up.get(up), j++) if (SWING[up]) return up; return ''; }
        }
        return '';
      };
      const regionOf = node => {
        for (let n = node, i = 0; n && i < 60; n = n.parent, i++) {
          let name = regionOfName(n.name);
          if (name) return name;
          if (rig.up.has(n.name)) { for (let up = rig.up.get(n.name), j = 0; up && j < 60; up = rig.up.get(up), j++) if ((name = regionOfName(up))) return name; return ''; }
        }
        return '';
      };
      const out = new THREE.Group(), swings = new Map(), corners = {}, list = [];
      const inSwing = name => {
        if (!name) return out;
        let g = swings.get(name);
        if (!g) {
          g = new THREE.Group();
          const at = new THREE.Vector3().setFromMatrixPosition(rig.at.get(name)), inner = new THREE.Group();
          g.position.copy(at); inner.position.copy(at).negate();
          g.userData.c3Swing = name; g.add(inner); out.add(g);
          swings.set(name, g);
        }
        return g.children[0];
      };
      each(obj, o => list.push(o));
      const v = new THREE.Vector3(), nm = new THREE.Matrix3();
      for (const o of list) {
        const a = o.geometry.attributes, count = a.position.count, pos = new Float32Array(count * 3), nor = a.normal ? new Float32Array(count * 3) : null;
        const skin = !!(o.isSkinnedMesh && a.skinIndex && a.skinWeight), nodes = [];
        let bone = null, names = [];
        if (skin) {
          const M = o.skeleton.bones.map((b, i) => new THREE.Matrix4().multiplyMatrices(where(b), o.skeleton.boneInverses[i]).multiply(o.bindMatrix).elements);
          const si = a.skinIndex, sw = a.skinWeight;
          bone = new Uint16Array(count); names = o.skeleton.bones.map(b => b.name); nodes.push(...o.skeleton.bones);
          for (let i = 0; i < count; i++) {
            const px = a.position.getX(i), py = a.position.getY(i), pz = a.position.getZ(i);
            const nx = nor ? a.normal.getX(i) : 0, ny = nor ? a.normal.getY(i) : 0, nz = nor ? a.normal.getZ(i) : 0;
            let x = 0, y = 0, z = 0, u = 0, w = 0, q = 0, sum = 0, top = -1;
            for (let k = 0; k < 4; k++) {
              const g = sw.getComponent(i, k);
              if (!g) continue;
              const b = si.getComponent(i, k), e = M[b];
              if (!e) continue;
              if (g > top) { top = g; bone[i] = b; }
              sum += g;
              x += g * (e[0] * px + e[4] * py + e[8] * pz + e[12]);
              y += g * (e[1] * px + e[5] * py + e[9] * pz + e[13]);
              z += g * (e[2] * px + e[6] * py + e[10] * pz + e[14]);
              if (nor) {
                u += g * (e[0] * nx + e[4] * ny + e[8] * nz); w += g * (e[1] * nx + e[5] * ny + e[9] * nz); q += g * (e[2] * nx + e[6] * ny + e[10] * nz);
              }
            }
            const s = sum || 1;
            pos[i * 3] = x / s; pos[i * 3 + 1] = y / s; pos[i * 3 + 2] = z / s;
            if (nor) { const l = Math.hypot(u, w, q) || 1; nor[i * 3] = u / l; nor[i * 3 + 1] = w / l; nor[i * 3 + 2] = q / l; }
          }
        } else {
          const W = where(o);
          nm.getNormalMatrix(W);
          for (let i = 0; i < count; i++) {
            v.fromBufferAttribute(a.position, i).applyMatrix4(W).toArray(pos, i * 3);
            if (nor) v.fromBufferAttribute(a.normal, i).applyMatrix3(nm).normalize().toArray(nor, i * 3);
          }
        }
        const ix = o.geometry.index ? o.geometry.index.array : Uint32Array.from({length: count}, (_, i) => i);
        // the triangles of each door and lid apart, and of each panel that can have a finish of its own
        const swing = (skin ? nodes : [o]).map(n => swingOf(n) + '|' + regionOf(n)), by = new Map();
        for (let t = 0; t + 2 < ix.length; t += 3) {
          const k = skin ? swing[bone[ix[t]]] : swing[0];
          let l = by.get(k);
          if (!l) by.set(k, l = []);
          l.push(ix[t], ix[t + 1], ix[t + 2]);
        }
        const node = []; for (let n = o; n && n !== obj; n = n.parent) if (n.name) node.push(n.name);
        const corner = (CORNER.exec(node.join(' ')) || [])[1] || '';
        const P = new THREE.BufferAttribute(pos, 3), N = nor ? new THREE.BufferAttribute(nor, 3) : null, C = plainColour(a.color);
        for (const [both, tri] of by) {
          const [k, region] = both.split('|');
          const g = new THREE.BufferGeometry();
          g.setAttribute('position', P);
          if (N) g.setAttribute('normal', N);
          for (const x of ['uv', 'uv1', 'uv2']) if (a[x]) g.setAttribute(x, a[x]);
          if (C) g.setAttribute('color', C);
          g.setIndex(new THREE.BufferAttribute(count > 65535 ? Uint32Array.from(tri) : Uint16Array.from(tri), 1));
          g.userData = {sgCached: true, bone, names};
          const m = new THREE.Mesh(g, o.material);
          m.name = o.name;
          m.userData = {c3Node: node, c3Corner: corner, c3Region: region};
          inSwing(k).add(m);
          tight(g, corner ? (corners[corner] ||= new THREE.Box3()) : null);
        }
        for (const m of mats(o)) for (const x of Object.values(m)) if (x && x.isTexture) x.userData.sgCached = true;
      }
      return {obj: out, corners};
    }
    // a shape's box from the points its triangles use (several shapes share one list of points)
    function tight(g, also) {
      const p = g.attributes.position.array, ix = g.index.array, b = new THREE.Box3(), v = new THREE.Vector3();
      for (let i = 0; i < ix.length; i++) b.expandByPoint(v.set(p[ix[i] * 3], p[ix[i] * 3 + 1], p[ix[i] * 3 + 2]));
      g.boundingBox = b; g.boundingSphere = b.getBoundingSphere(new THREE.Sphere());
      if (also && !b.isEmpty()) also.union(b);
    }
    // the part colours the files hold, without the fourth number (one of the game's masks, not see-through)
    function plainColour(c) {
      if (!c || c.itemSize !== 4) return c || null;
      const out = new c.array.constructor(c.count * 3);
      for (let i = 0; i < c.count; i++) for (let k = 0; k < 3; k++) out[i * 3 + k] = c.array[i * 4 + k];
      return new THREE.BufferAttribute(out, 3, c.normalized);
    }
    // a copy with the same shapes and pictures and materials of its own (one for each of the file's, so few to draw)
    function copy(rec) {
      const c = rec.obj.clone(true), made = new Map();
      each(c, o => { const one = m => { if (!made.has(m)) made.set(m, m.clone()); return made.get(m); }; o.material = Array.isArray(o.material) ? o.material.map(one) : one(o.material); });
      return c;
    }
    const dropMats = root => { const seen = new Set(); each(root, o => { for (const m of mats(o)) if (!seen.has(m)) { seen.add(m); m.dispose(); } if (!o.geometry.userData.sgCached) o.geometry.dispose(); }); };

    // the light a car stands in: a dark hall with long soft lamps over and beside it, which the paint and the glass mirror
    const HALLS = {
      studio: {wall: 0x15161b, floor: 0x0c0c10, lamps: [[4.6, 8.5, 0, 5.2, 0, 0xffffff, 2.8], [0.5, 9, -6.4, 2.5, 0, 0xfff1e2, 8], [0.5, 9, 6.4, 2.5, 0, 0xe2eaff, 7], [6, 0.5, 0, 2.2, -9, 0xffffff, 5], [6, 0.7, 0, 3.0, 9, 0xffe9dc, 5]],
        env: 0.82, key: [0xffffff, 1.0], fill: [0xe4ecff, 0.28], rim: [0xd2deff, 0.6]},
      soft: {wall: 0x8d8f97, floor: 0x55565c, lamps: [[8, 12, 0, 5.6, 0, 0xffffff, 3.4]],
        env: 0.95, key: [0xfff6ec, 0.9], fill: [0xffffff, 0.45], rim: [0xffffff, 0.4]},
      neon: {wall: 0x08060f, floor: 0x06040c, lamps: [[0.5, 10, -6.2, 2.1, 0, 0xff2e88, 15], [0.5, 10, 6.2, 2.1, 0, 0x2be4f0, 12], [2.2, 8, 0, 5.2, 0, 0xfff0ff, 3.2], [6, 0.4, 0, 2.4, 9, 0xff8a3c, 10]],
        env: 0.95, key: [0xfff0ff, 0.7], fill: [0xff4d9c, 0.6], rim: [0x46e2ff, 1.2]},
    };

    class Room extends V.Showroom {
      constructor(host, {quality} = {}) {
        super(host, {quality, backdrop: 'garage'});
        this.kids = new Map();                 // key -> {obj, file entry} on the stage
        this.carId = ''; this.rig = null; this.primary = new Set(); this.envs = new Map();
        this.open = 0; this.openTo = 0; this.lightKind = ''; this.mirrorOn = false; this.wantRoom = false; this.roomSrc = null; this.glow = null;
        const c = this.controls;
        c.enableDamping = true; c.dampingFactor = 0.09; c.rotateSpeed = 0.7; c.zoomSpeed = 0.9; c.minPolarAngle = 0.12; c.maxPolarAngle = Math.PI / 2 - 0.015;
        this.renderer.shadowMap.enabled = !lowEnd() && this.quality !== 'simple';
        this.renderer.shadowMap.autoUpdate = false;
        this.key.castShadow = this.renderer.shadowMap.enabled;
        this.built = true;
        this.hall('studio');
      }
      // ---- the constructor above us calls these before our own part is ready
      tick() { if (!this.built) return; this.run(); }
      resize() { this.free(); super.resize(); }
      // the picture's middle goes to the middle of what the buttons leave free: above and below (CSS pixels) are covered
      free(above, below) {
        if (above !== undefined) this.covered = [above, below];
        const w = Math.max(1, this.host.clientWidth), h = Math.max(1, this.host.clientHeight), [a, b] = this.covered || [0, 0];
        this.freeShare = Math.max(0.4, (h - a - b) / h);
        if (a || b) this.camera.setViewOffset(w, h, 0, Math.round((b - a) / 2), w, h); else this.camera.clearViewOffset();
      }
      stage() { if (this.built) this.floorDraw(); }
      bdButton() { /* our own settings panel has the switch */ }
      bdCheckSpeed() { /* the user picks the room */ }

      // ---- files
      keyOf(f, carId) { return f.key + (this.quality === 'simple' ? '|s' : '') + (f.fit === 'bones' ? '|' + carId : ''); }
      has(p, carId) { return p.files.every(f => KEPT.has(this.keyOf(f, carId))); }
      async rec(f, stats, signal) {
        const key = this.keyOf(f, this.nextId);
        let r = KEPT.get(key);
        if (r) { KEPT.delete(key); KEPT.set(key, r); return r; }
        const buf = await T().bytesOf(f.file, stats, signal, f.role === 'body');
        r = KEPT.get(key);
        if (r) return r;
        const obj = await this.parse(buf, {meshopt: true});
        return {raw: obj, key};
      }
      keepRec(r) {
        if (KEPT.has(r.key)) return KEPT.get(r.key);
        const seen = new Set();
        r.size = 0;
        each(r.obj, o => {
          r.size += o.geometry.index.count * 4 + (seen.has(o.geometry.attributes.position) ? 0 : o.geometry.attributes.position.count * 36);
          seen.add(o.geometry.attributes.position);
          for (const m of mats(o)) for (const x of Object.values(m)) if (x && x.isTexture && x.image && !seen.has(x.image)) { seen.add(x.image); r.size += (x.image.width || 0) * (x.image.height || 0) * 5.34; }
        });
        KEPT.set(r.key, r); kept += r.size;
        return r;
      }
      // the oldest shapes nobody looks at go when there are too many
      trim(inUse) {
        for (const [k, x] of KEPT) { if (kept <= KEEP_BYTES) break; if (inUse.has(x)) continue; KEPT.delete(k); kept -= x.size; freeRec(x); }
      }
      // a car (or the same one with other parts) on the stage. p: filesFor's answer; carId: which car it is
      async put(p, carId, {signal, onProgress, stats, kind}) {
        this.nextId = carId;
        const far = p.files.some(f => f.fit === 'wheel');
        const all = [...p.files, ...(far ? p.spots : []).filter(s => !p.files.some(f => f.file === s.file)).map(s => ({key: s.file, file: s.file, role: 'wheel', spot: true}))];
        const total = all.length;
        let done = 0;
        const recs = new Map();
        onProgress?.(0, total);
        // 2026-12-16: at most 6 files at a time, and a file whose request was refused is asked again twice (a busy PC: the engine's
        // queue of connections is short, and 40 requests at once ended in "The 3D view is not available right now")
        const once = async f => {
          for (let i = 0; ; i++) {
            try { return await this.rec(f, stats, signal); } catch (e) {
              if (signal.aborted || (e && (e.name === 'AbortError' || e.code === 'none' || e.code === 'missing')) || i >= 2) throw e;
              await new Promise(ok => setTimeout(ok, 500 * (i + 1) * (i + 1)));
            }
          }
        };
        const queue = [...all];
        await Promise.all(Array.from({length: Math.min(6, queue.length)}, async () => { while (queue.length) { const f = queue.shift(); recs.set(f, await once(f)); onProgress?.(++done, total); } }));
        if (signal.aborted) throw Object.assign(new Error('aborted'), {name: 'AbortError'});
        const same = this.carId === carId && this.vehicle && this.tierNow === p.tier;
        // the body first: the others hang on its bones
        const bodies = all.filter(f => f.role === 'body'), raw = bodies.filter(f => recs.get(f).raw);
        let rig = same ? this.rig : null;
        if (!rig) { const b0 = recs.get(bodies[0]); rig = (b0 && b0.rig) || rigOf(bodies.map(f => recs.get(f).raw).filter(Boolean)); }
        // a bone another car's part hangs on that the body has not: from this car's own part for the same place (filesFor's guide)
        for (const f of all) {
          const r = recs.get(f);
          if (!f.guide || !r.raw || [...usedBones(r.raw)].every(b => rig.at.has(b.name))) continue;
          const obj = await this.parse(await T().bytesOf(f.guide, stats, signal), {meshopt: true}), g = rigOf([obj]);
          for (const [k, m] of g.at) if (!rig.at.has(k)) { rig.at.set(k, m); if (g.up.has(k)) rig.up.set(k, g.up.get(k)); }
          freeRec({obj});
          if (signal.aborted) throw Object.assign(new Error('aborted'), {name: 'AbortError'});
        }
        // 2026-12-16 (fit check): a joint the part hangs on that neither the body nor the guide has: from engine/neon/car_geometry.json
        // (where any own part file of this car has it); none there either: drawn at the car's middle (chassis) as the game's rule
        // says (Save Garage viewer3d.js fitForeign), and the fit check names it (noMount)
        const J = ((((window.CarFit || {}).geo || {}).cars || {})[p.hash] || {}).J || {}, lost = new Set();
        this.lostJoints = new Map();
        for (const f of all) {
          const r = recs.get(f);
          if (f.fit !== 'bones') continue;
          if (!r.raw) { if (r.lostJ && r.lostJ.length) { lost.add(f.part); this.lostJoints.set(f.part, r.lostJ); } continue; }
          const used = usedBones(r.raw);
          r.lostJ = [];
          for (const b of used) {
            let up = b.parent, top = true;
            for (; up; up = up.parent) if (used.has(up)) { top = false; break; }
            if (!top || rig.at.has(b.name)) continue;
            const j = J[b.name];
            if (j) { const m = new THREE.Matrix4(); if (j.length >= 12) m.set(j[3], j[6], j[9], j[0] / 100, j[4], j[7], j[10], j[1] / 100, j[5], j[8], j[11], j[2] / 100, 0, 0, 0, 1); else m.makeTranslation(j[0] / 100, j[1] / 100, j[2] / 100); rig.at.set(b.name, m); }
            else { lost.add(f.part); r.lostJ.push(b.name); this.lostJoints.set(f.part, [...(this.lostJoints.get(f.part) || []), b.name]); }
          }
          // where the part sits on its own car (the fit check's "made for the middle" test)
          if (!r.home) { const h = bake(r.raw, {at: new Map(), up: new Map()}, false), bx = new THREE.Box3(); h.obj.traverse(o => { if (o.isMesh) { bx.union(o.geometry.boundingBox); o.geometry.dispose(); } }); r.home = bx.isEmpty() ? null : [bx.min.x, bx.min.y, bx.min.z, bx.max.x, bx.max.y, bx.max.z]; }
        }
        this.noMount = [...lost];
        for (const f of [...raw, ...all.filter(x => x.role !== 'body')]) {
          const r = recs.get(f);
          if (!r.raw) continue;
          Object.assign(r, bake(r.raw, rig, f.fit === 'bones'));
          delete r.raw;
          if (f.role === 'body') r.rig = rig;
          recs.set(f, this.keepRec(r));
        }
        // the wheel places of this car: its own rims' boxes, else its tyres' (the biggest of the wheel's pieces)
        const spots = {}, rimFiles = new Set(p.spots.filter(s => s.rim).map(s => s.file));
        for (const f of all) if (!f.fit && f.role === 'wheel') for (const [c, b] of Object.entries(recs.get(f).corners || {})) {
          const s = spots[c] ||= {rim: null, all: new THREE.Box3()};
          s.all.union(b);
          if (rimFiles.has(f.file)) s.rim = (s.rim || new THREE.Box3()).union(b);
        }
        // the change itself: what stays stays, what is new comes in, what is gone goes. Until it is ready to draw the last picture stays
        this.warming = (this.warming || 0) + 1;
        try {
        const car = same ? this.vehicle.root : new THREE.Group();
        if (!same) { car.name = 'vehicle'; this.emptyStage(); this.root.add(car); this.vehicle = {root: car, paint: ['#paint'], colour: null}; this.carId = carId; this.rig = rig; this.tierNow = p.tier; this.primary = primaryOf(bodies.map(f => recs.get(f).obj)); }
        this.unfinish();
        const want = new Map(p.files.map(f => [f.key, f])), fresh = [];
        for (const [k, x] of [...this.kids]) if (!want.has(k)) { car.remove(x.obj); dropMats(x.obj); this.kids.delete(k); }
        for (const [k, f] of want) {
          if (this.kids.has(k)) { this.kids.get(k).f = f; continue; }
          const r = recs.get(f), obj = f.fit === 'wheel' ? this.wheels(r, spots) : copy(r);
          obj.userData.sgRole = f.role; obj.userData.sgSiren = !!f.siren; obj.userData.c3Part = f.part;
          this.dressUp(obj, f.role);
          car.add(obj);
          this.kids.set(k, {obj, f, home: r.home || null});
          fresh.push(obj);
        }
        this.trim(new Set(recs.values()));
        this.hideNodes(p.hidden);
        this.hidePanels(p.panels);
        this.unseen = this.finish(p.finish);
        this.coat(p.coat); if (this.alone) this.only(true);
        this.setPaint(this.colour || p.paint, false);
        this.carPaint = p.paint;
        this.swing();
        this.thin(kind);
        this.stance(p.stance, p.ride);
        this.filter(car);
        if (this.renderer.shadowMap.enabled) this.renderer.shadowMap.needsUpdate = true;
        this.findSirens();
        this.measure();
        this.floorDraw();
        await this.warm(car);
        return {same, fresh};
        } finally { this.warming--; if (!this.warming) this.render(); }
      }
      // 2026-12-14: the materials and pictures of what came in go to the graphics card bit by bit, before the first picture of them:
      // all at once the page stood still for up to a second with every new car
      async warm(car) {
        const r = this.renderer, gone = () => !r || this.renderer !== r || this.lost, rest = () => new Promise(ok => setTimeout(ok, 0));
        if (gone()) return;
        try { await Promise.race([r.compileAsync(this.scene, this.camera), new Promise(ok => setTimeout(ok, 5000))]); } catch { /* drawn without it, only slower */ }
        const seen = this.sentUp ||= new WeakSet(); let t0 = performance.now();
        const all = []; each(car, o => { for (const m of mats(o)) for (const x of Object.values(m)) if (x && x.isTexture && x.image && !seen.has(x)) { seen.add(x); all.push(x); } });
        for (const x of all) {
          if (gone()) return;
          r.initTexture(x);
          if (performance.now() - t0 > 6) { await rest(); t0 = performance.now(); }
        }
      }
      emptyStage() { this.unfinish(); this.setSirens(false); for (const x of this.kids.values()) dropMats(x.obj); this.kids.clear(); for (const c of [...this.root.children]) this.root.remove(c); this.clear(); }
      // A bike's wheels: the files have the game's shared tyre and rim models in one size for all sides, as wide as a car's (a BMX
      // tyre 38 cm). The game makes them narrow with the bike's own wheel size, which the files don't name, so they get the
      // width such a wheel has on a real bike, as a share of its height: TYRE[kind] = [front, rear]
      thin(kind) {
        const T = TYRE[kind], all = {};
        if (!T) return;
        for (const {obj} of this.kids.values()) obj.traverse(o => { if (o.isMesh && o.userData.c3Corner) (all[o.userData.c3Corner] ||= []).push(o); });
        if (!all.lf && !all.lr || Object.keys(all).some(c => c[0] !== 'l')) return;        // two wheels, one behind the other
        for (const [c, list] of Object.entries(all)) {
          const tyre = new THREE.Box3();                                   // the tallest piece is the tyre; a wide hub is not
          let h = 0;
          for (const o of list) { const b = o.geometry.boundingBox, t = Math.max(b.max.y - b.min.y, b.max.z - b.min.z); if (!o.userData.c3Far && t > h) { h = t; tyre.copy(b); } }
          const w = tyre.max.x - tyre.min.x;
          if (!(h > 0.05 && w > 0)) continue;
          const want = T[c === 'lf' ? 0 : 1] * (w / h > 0.45 && kind === 'motorcycle' ? 0.72 : 1), f = Math.min(1, want / (w / h)), cx = (tyre.max.x + tyre.min.x) / 2;
          const done = new Set();
          for (const o of list) {
            const far = o.userData.c3Far;
            if (far) { if (!done.has(far)) { done.add(far); far.scale.x = far.userData.c3X * f; } } else { o.scale.x = f; o.position.x = cx * (1 - f); }
          }
        }
      }
      // ---- how high the car stands: everything but the wheels goes down or up
      ride(y) { this.stance(null, y); }
      // ---- the stance (2026-12-16, Trial; ui/car-stance.js amounts): s = {front, rear: {raise, size, rim, width, spacing, offset
      // (metres; size = the tyre's radius, rim = the rim as a share of the tyre), camber (radians, + = the top of the wheel in)}}.
      // Each wheel grows, widens, moves out and leans about the spot where it stands on the ground, so it stays on the ground;
      // the body goes up or down by each axle's height and by how much its wheels grew, and tilts when front and rear differ.
      // Without s: y metres for the whole body, as before. The wheels' own pieces keep their place (position, scale: thin) under
      // this: each one's matrix is the stance's times its own
      stance(s, y) {
        const car = this.vehicle && this.vehicle.root;
        if (!car) return;
        const S = s || {front: {raise: y || 0}, rear: {raise: y || 0}}, axle = c => (c[1] === 'f' ? 'front' : 'rear');
        const corners = {}, M4 = () => new THREE.Matrix4(), V3 = (a, b, c) => new THREE.Vector3(a, b, c), X = V3(1, 0, 0);
        for (const {obj, f} of this.kids.values()) {
          obj.position.set(0, 0, 0); obj.quaternion.identity();
          if (f.role !== 'wheel') continue;
          const rim = /^rims/.test(f.slot || '') || f.fit === 'wheel';
          obj.traverse(o => {
            const c = o.isMesh && o.userData.c3Corner;
            if (!c) return;
            const t = o.userData.c3Far || o;                              // another car's wheel moves as its group
            const k = corners[c] ||= {list: new Map(), all: new THREE.Box3(), rim: new THREE.Box3()};
            if (!k.list.has(t)) { t.matrixAutoUpdate = false; t.matrix.compose(t.position, t.quaternion, t.scale); k.list.set(t, rim); }
            k.meshes = (k.meshes || []).concat([[o, rim]]);
          });
        }
        car.updateMatrixWorld(true);
        const inv = car.matrixWorld.clone().invert(), b = new THREE.Box3();
        for (const k of Object.values(corners)) for (const [o, rim] of k.meshes) {
          b.copy(o.geometry.boundingBox).applyMatrix4(M4().multiplyMatrices(inv, o.matrixWorld));
          k.all.union(b); if (rim) k.rim.union(b);
        }
        // the lowest point of the body over the lowest of the wheels, both at the car's own height: how far it can go down
        let low = Infinity, ground = Infinity;
        for (const {obj, f} of this.kids.values()) if (f.role !== 'wheel' && f.role !== 'decal') obj.traverse(o => { if (o.isMesh && o.visible && o.geometry.boundingBox) { b.copy(o.geometry.boundingBox).applyMatrix4(M4().multiplyMatrices(inv, o.matrixWorld)); low = Math.min(low, b.min.y); } });
        for (const k of Object.values(corners)) ground = Math.min(ground, k.all.min.y);
        this.gap = Number.isFinite(low) && Number.isFinite(ground) && low > ground ? low - ground : null;
        const lift = {front: [], rear: []}, at = {front: [], rear: []};
        for (const [c, k] of Object.entries(corners)) {
          if (k.all.isEmpty()) continue;
          const a = S[axle(c)] || {}, C = k.all.getCenter(V3()), R = (k.all.max.y - k.all.min.y) / 2, W = Math.max(k.all.max.x - k.all.min.x, 1e-3), side = Math.sign(C.x);
          const kk = Math.max(0.3, (R + (a.size || 0)) / Math.max(R, 1e-3)), kw = Math.max(0.3, (W + (a.width || 0)) / W);
          const Dr = k.rim.isEmpty() ? 0 : k.rim.max.y - k.rim.min.y, kr = Dr && a.rim ? THREE.MathUtils.clamp((Dr + (a.rim || 0) * 2 * R) / Dr, 0.3, 2 * R * 0.97 / Dr) : 1;
          const up = R * (kk - 1), out = side * ((a.spacing || 0) + (a.offset || 0)), lean = side * (a.camber || 0), P = V3(C.x, k.all.min.y, C.z);
          lift[axle(c)].push(up); at[axle(c)].push(C.z);
          for (const [t, rim] of k.list) {
            const m = M4().makeTranslation(-C.x, -C.y, -C.z);
            m.premultiply(M4().makeScale(kw, kk * (rim ? kr : 1), kk * (rim ? kr : 1))).premultiply(M4().makeTranslation(C.x, C.y + up, C.z));
            m.premultiply(M4().makeTranslation(-P.x, -P.y, -P.z)).premultiply(M4().makeRotationZ(lean)).premultiply(M4().makeTranslation(P.x + out, P.y, P.z));
            t.matrix.compose(t.position, t.quaternion, t.scale).premultiply(m);
          }
        }
        const mean = l => (l.length ? l.reduce((x, v) => x + v, 0) / l.length : 0);
        const zf = at.front.length ? mean(at.front) : mean(at.rear), zr = at.rear.length ? mean(at.rear) : zf;
        const yf = (S.front?.raise || 0) + mean(lift.front.length ? lift.front : lift.rear), yr = (S.rear?.raise || 0) + mean(lift.rear.length ? lift.rear : lift.front);
        const phi = zf === zr ? 0 : -Math.atan((yf - yr) / (zf - zr)), zm = (zf + zr) / 2, q = new THREE.Quaternion().setFromAxisAngle(X, phi);
        const P = V3(0, 0, zm), pos = P.clone().sub(P.clone().applyQuaternion(q)).add(V3(0, (yf + yr) / 2, 0));
        for (const {obj, f} of this.kids.values()) if (f.role !== 'wheel') { obj.quaternion.copy(q); obj.position.copy(pos); }
        this.rideY = (yf + yr) / 2; this.stanceNow = S;
        car.updateMatrixWorld(true);
      }
      // ---- the finishes. list: [{place, part, name, picked}] (car3dHost). What was picked and can't be drawn comes back: [part]
      finish(list) {
        this.unfinish();
        const old = this.finishWas = new Map(), made = this.finishMade = new Map(), at = this.finishAt = new Map(), not = [];
        for (const {place, part, name, picked} of list || []) {
          const look = finishOf(name), how = PANELS[place];
          if (!look) { if (picked && !/^painted$/i.test(name)) not.push(part); continue; }          // the normal one, or a name we can't read
          const on = how ? this.panel(how) : [];
          if (!on.length) { if (picked) not.push(part); continue; }
          const lit = new Set(); at.set(part, lit);
          for (const {o, i} of on) {
            if (!old.has(o)) old.set(o, o.material);
            const src = [].concat(o.material)[i], key = place + JSON.stringify(look) + (look.body ? '' : src.alphaTest > 0 ? src.uuid : '');
            if (!made.has(key)) made.set(key, finishMat(look, src));
            lit.add(made.get(key));
            if (Array.isArray(o.material)) { o.material = o.material.slice(); o.material[i] = made.get(key); } else o.material = made.get(key);
          }
        }
        return not;
      }
      unfinish() {
        this.unshine();
        for (const [o, m] of this.finishWas || []) o.material = m;
        for (const m of (this.finishMade || new Map()).values()) m.dispose();
        this.finishWas = this.finishMade = this.finishAt = null;
      }
      // the shapes a finish goes on: [{o: shape, i: which of its materials}]
      panel(how) {
        const all = [], body = [];
        const solid = m => m && m.isMeshStandardMaterial && !m.transparent && !m.userData.sgGlass && !LAMP.test(matName(m));
        for (const {obj, f} of this.kids.values()) each(obj, o => {
          if (f.role === 'decal' || !shown(o, obj)) return;
          const r = o.userData.c3Region;
          if (how.slots.test(f.slot || '')) mats(o).forEach((m, i) => { if (solid(m)) all.push({o, i}); });
          else if (f.role === 'body' && r && r === how.region) mats(o).forEach((m, i) => { if (solid(m)) body.push({o, i}); });
        });
        if (how.region === 'roof' && !all.length) return this.roofOf();
        const list = all.length ? all : body, painted = list.filter(x => mats(x.o)[x.i].userData.sgPaint);
        return how.rest || !painted.length ? list : painted;
      }
      // the roof has no bone of its own: the body's painted faces that look up, in the top 14 cm of where most of them end
      roofOf() {
        const list = [], out = [], flat = [];
        for (const {obj, f} of this.kids.values()) if (f.role === 'body') each(obj, o => { if (!Array.isArray(o.material) && o.material.userData.sgPaint && !o.userData.c3Region && shown(o, obj) && !list.some(x => x.geometry === o.geometry)) list.push(o); });
        const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), e = new THREE.Vector3(), n = new THREE.Vector3(), faces = new Map();
        let low = Infinity, high = -Infinity;
        for (const o of list) {
          const p = o.geometry.attributes.position, ix = o.geometry.index.array, fs = [];
          for (let t = 0; t + 2 < ix.length; t += 3) {
            a.fromBufferAttribute(p, ix[t]); b.fromBufferAttribute(p, ix[t + 1]); c.fromBufferAttribute(p, ix[t + 2]);
            n.crossVectors(b.sub(a), e.copy(c).sub(a));
            const area = n.length(), y = (a.y * 3 + b.y + e.y) / 3, up = area > 0 ? n.y / area : 0;
            low = Math.min(low, y); high = Math.max(high, y);
            fs.push([y, up]); if (up > 0.55) flat.push([y, n.y]);
          }
          faces.set(o, fs);
        }
        flat.sort((x, y) => y[0] - x[0]);
        const top = flat.filter(x => x[0] > low + (high - low) * 0.62), sum = top.reduce((s, x) => s + x[1], 0);
        if (!(sum > 0.3)) return [];                             // twice the area in m²: an open car has no roof
        let seen = 0, from = 0;
        for (const x of top) { seen += x[1]; if (seen > sum * 0.03) { from = x[0] - 0.14; break; } }
        for (const o of list) {
          const fs = faces.get(o), g = o.geometry, ix = g.index.array, yes = [], no = [];
          fs.forEach(([y, up], t) => { (up > 0.4 && y > from ? yes : no).push(ix[t * 3], ix[t * 3 + 1], ix[t * 3 + 2]); });
          if (!yes.length) continue;
          // the roof's faces first in the list, so one shape can wear two materials
          g.index.array.set(yes); g.index.array.set(no, yes.length); g.index.needsUpdate = true;
          g.clearGroups(); g.addGroup(0, yes.length, 0); g.addGroup(yes.length, no.length, 1);
          (this.finishWas).set(o, o.material);
          o.material = [o.material, o.material];
          out.push({o, i: 0});
        }
        return out;
      }
      // body shapes this car leaves out (their names as the file wrote them)
      hideNodes(list) {
        const off = new Set((list || []).map(n => THREE.PropertyBinding.sanitizeNodeName(String(n))));
        for (const {obj, f} of this.kids.values()) if (f.role === 'body') each(obj, o => { o.visible = !o.userData.c3Node.some(n => off.has(n)); });
      }
      // 2026-12-16 (fit check): the factory panel a new part replaces, where it is part of the body: its triangles go (filesFor
      // panels; the manifest's hides_partly and hdcar.hides). this.panelBox: {place: the box of what went}, the car's own panel
      hidePanels(list) {
        this.panelBox = {};
        for (const {obj, f} of this.kids.values()) if (f.role === 'body') each(obj, o => {
          const g0 = o.userData.c3Full || o.geometry;
          if (o.userData.c3Full) { o.geometry.dispose(); o.geometry = g0; delete o.userData.c3Full; }
          const hit = (list || []).filter(P => P.whole.size && o.userData.c3Node.some(n => P.whole.has(n)) || (P.nodes ? o.userData.c3Node.some(n => P.nodes.has(n)) : P.any));
          if (!hit.length || !g0.index) return;
          const ix = g0.index.array, bone = g0.userData.bone, names = g0.userData.names || [], keep = [], pos = g0.attributes.position;
          const hashOf = new Map(), hb = b => { let x = hashOf.get(b); if (x === undefined) hashOf.set(b, x = joaat(names[b] || '')); return x; };
          const v = new THREE.Vector3();
          for (let t = 0; t + 2 < ix.length; t += 3) {
            const P = hit.find(Q => !Q.bones.size || (bone && Q.bones.has(hb(bone[ix[t]]))));
            if (!P) { keep.push(ix[t], ix[t + 1], ix[t + 2]); continue; }
            const b = this.panelBox[P.slot] ||= new THREE.Box3();
            for (let k = 0; k < 3; k++) b.expandByPoint(v.fromBufferAttribute(pos, ix[t + k]));
          }
          if (keep.length === ix.length) return;
          const g = new THREE.BufferGeometry();
          for (const [k, a] of Object.entries(g0.attributes)) g.setAttribute(k, a);
          g.setIndex(new THREE.BufferAttribute(g0.index.count > 65535 || pos.count > 65535 ? Uint32Array.from(keep) : Uint16Array.from(keep), 1));
          g.userData = Object.assign({}, g0.userData, {sgCached: false});
          if (keep.length) tight(g); else { g.boundingBox = g0.boundingBox.clone(); g.boundingSphere = g0.boundingSphere.clone(); }
          o.userData.c3Full = g0; o.geometry = g;
        });
      }
      // the triangles of what is shown, in car space (metres, 9 numbers a triangle): kids -> Float32Array (the fit check)
      trisOf(kids) {
        const car = this.vehicle.root, list = [];
        car.updateMatrixWorld(true);
        let n = 0;
        for (const {obj} of kids) obj.traverse(o => { if (o.isMesh && o.geometry.index && shown(o, car)) { list.push(o); n += o.geometry.index.count; } });
        const out = new Float32Array(n * 3), v = new THREE.Vector3();
        let k = 0;
        for (const o of list) { const ix = o.geometry.index.array, P = o.geometry.attributes.position; for (let i = 0; i < ix.length; i++) { v.fromBufferAttribute(P, ix[i]).applyMatrix4(o.matrixWorld); out[k++] = v.x; out[k++] = v.y; out[k++] = v.z; } }
        return out;
      }
      // another car's wheels on this car's wheel places: each corner's own side, moved there and made as big
      wheels(r, spots) {
        const out = new THREE.Group(), have = Object.keys(r.corners), V3 = () => new THREE.Vector3();
        for (const [c, s] of Object.entries(spots)) {
          const from = [c, c[0] + 'f', c[0] + 'r'].find(x => r.corners[x]) || have[0], to = s.rim || s.all;
          if (!from || !to || to.isEmpty()) continue;
          const a = r.corners[from], as = a.getSize(V3()), bs = to.getSize(V3()), turn = from[0] !== c[0];
          const k = Math.max(bs.y, bs.z) * (s.rim ? 1 : 0.74) / Math.max(as.y, as.z, 1e-3), kx = THREE.MathUtils.clamp(bs.x / Math.max(as.x, 1e-3), k * 0.55, k * 1.7);
          const g = new THREE.Group(), inner = new THREE.Group();
          inner.position.copy(a.getCenter(V3())).negate();
          g.add(inner); g.scale.set(kx, k, k); g.position.copy(to.getCenter(V3())); g.userData.c3X = kx;
          if (turn) g.rotation.y = Math.PI;
          r.obj.traverse(o => { if (o.isMesh && o.userData.c3Corner === from) { const m = o.clone(); m.material = Array.isArray(o.material) ? o.material.map(x => x.clone()) : o.material.clone(); m.userData = Object.assign({}, o.userData, {c3Corner: c, c3Far: g}); inner.add(m); } });
          out.add(g);
        }
        return out;
      }
      // the materials: lacquered paint, glass that mirrors, chrome, rubber, stickers over the paint
      dressUp(root, role) {
        const made = new Map();
        each(root, o => {
          const glassy = GLASS.test(o.name);
          const one = m => { const k = m.uuid + (glassy ? 'g' : ''); if (!made.has(k)) made.set(k, dressOne(m, role, glassy, this.primary)); return made.get(k); };
          o.material = Array.isArray(o.material) ? o.material.map(one) : one(o.material);
          o.castShadow = role !== 'decal' && !mats(o).some(m => m.userData.sgGlass);
          o.receiveShadow = false;
          if (role === 'decal') o.renderOrder = 2;
        });
      }
      // ---- the light, the floor, the room
      hall(kind) {
        if (kind === this.lightKind || !HALLS[kind]) return;
        this.lightKind = kind;
        const H = HALLS[kind];
        if (!this.envs.has(kind)) {
          const s = new THREE.Scene(), box = (w, h, d, x, y, z, col, k, side) => {
            const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({color: new THREE.Color(col).multiplyScalar(k || 1), side: side || THREE.FrontSide}));
            m.position.set(x, y, z); s.add(m);
          };
          box(15, 8, 24, 0, 3.2, 0, H.wall, 1, THREE.BackSide);
          box(15, 0.1, 24, 0, -0.75, 0, H.floor, 1);
          for (const [w, d, x, y, z, col, k] of H.lamps) box(w, w > 3 && d > 1 ? 0.1 : 0.55, d, x, y, z, col, k);
          const pm = new THREE.PMREMGenerator(this.renderer);
          this.envs.set(kind, pm.fromScene(s, 0.02).texture);
          s.traverse(o => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } });
          pm.dispose();
        }
        this.lightsNow();
      }
      lightsNow() {
        const H = HALLS[this.lightKind];
        if (!H || this.bd?.on) return;
        this.scene.environment = this.envs.get(this.lightKind);
        this.scene.environmentIntensity = H.env;
        for (const k of ['key', 'fill', 'rim']) { this[k].color.setHex(H[k][0]); this[k].intensity = H[k][1]; this[k].visible = true; }
        if (this.bd) this.bd.colours = [this.key.color.clone(), this.fill.color.clone(), this.rim.color.clone()];
      }
      measure() {
        const car = this.vehicle.root;
        car.updateMatrixWorld(true);
        const b = new THREE.Box3(), x = new THREE.Box3();
        const turned = this.open > 0;
        if (turned) { const was = this.open; this.open = 0; this.swing(); car.updateMatrixWorld(true); this.open = was; }
        // 2026-12-16 (fit check): the floor is the lowest point of the car's own tyres, as in the game and Save Garage's Showroom
        // (viewer3d.js ground): a part that hangs lower goes through the floor, it no longer pulls the floor down under the car
        let ground = Infinity;
        for (const {obj, f} of this.kids.values()) if (f.role !== 'decal') obj.traverse(o => {
          if (!o.isMesh || !shown(o, car)) return;
          x.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld);
          b.union(x);
          if (f.role === 'wheel' && x.min.y < ground) ground = x.min.y;
        });
        if (turned) { this.swing(); car.updateMatrixWorld(true); }
        if (Number.isFinite(ground) && !b.isEmpty()) b.min.y = ground;
        this.ground = Number.isFinite(ground) ? ground : null;
        this.box = b;
        this.size = b.getSize(new THREE.Vector3()); this.centre = b.getCenter(new THREE.Vector3());
      }
      floorDraw() {
        for (const c of [...this.floor.children]) { this.floor.remove(c); c.geometry?.dispose(); if (c.material && c.material.map !== this.shadowTex) c.material.map?.dispose?.(); c.material?.dispose(); }
        if (!this.vehicle || !this.box || this.box.isEmpty()) return;
        const s = this.size, c = this.centre, y = this.box.min.y, flat = (geo, mat, dy, order) => { const m = new THREE.Mesh(geo, mat); m.rotation.x = -Math.PI / 2; m.position.set(c.x, y + dy, c.z); m.renderOrder = order; this.floor.add(m); return m; };
        const r = Math.max(s.x, s.z);
        const room = !!this.bd?.on;
        if (!room) {
          const disc = flat(new THREE.CircleGeometry(r * 1.9, 72), new THREE.MeshBasicMaterial({map: floorPicture(this.lightKind), transparent: true, depthWrite: false, toneMapped: false}), -0.004, -3);
          disc.userData.c3Disc = true;
          const ring = flat(new THREE.RingGeometry(r * 0.665, r * 0.672, 128), new THREE.MeshBasicMaterial({color: this.lightKind === 'neon' ? 0xff4d9c : 0xff8a55, transparent: true, opacity: this.lightKind === 'neon' ? 0.75 : 0.34, depthWrite: false, toneMapped: false}), -0.003, -2);
          ring.userData.c3Disc = true;
        }
        flat(new THREE.PlaneGeometry(s.x * 1.42, s.z * 1.16), new THREE.MeshBasicMaterial({map: this.shadowTex, transparent: true, depthWrite: false, toneMapped: false}), 0.002, -1);
        if (this.renderer.shadowMap.enabled) {
          const shade = flat(new THREE.CircleGeometry(r * 1.5, 48), new THREE.ShadowMaterial({opacity: 0.38, depthWrite: false}), 0.003, -1);
          shade.receiveShadow = true;
          const k = this.key, e = r * 0.85, cam = k.shadow.camera;
          if (k.shadow.map && k.shadow.map.width !== 1024) { k.shadow.dispose(); k.shadow.map = k.shadow.mapPass = null; }   // made bigger by the viewer below: a new size in an old map draws the shadow small and beside the car
          k.shadow.mapSize.set(1024, 1024); k.shadow.bias = -0.0004; k.shadow.normalBias = 0.02; k.shadow.radius = 5;
          Object.assign(cam, {left: -e, right: e, top: e, bottom: -e, near: 0.1, far: r * 6});
          cam.updateProjectionMatrix();
        }
        this.key.position.set(c.x + s.z * 0.45, y + s.z * 1.7, c.z - s.z * 0.5);
        this.key.target.position.copy(c); this.key.target.updateMatrixWorld();
        this.fill.position.set(c.x - s.z, y + s.z * 0.5, c.z - s.z * 0.4);
        this.rim.position.set(c.x - s.z * 0.4, y + s.z * 0.9, c.z + s.z * 1.2);
        this.renderer.shadowMap.needsUpdate = true;
        if (this.bd?.root) this.bdPlace();
      }
      // the game's mod shop around the car (2 MB, loaded the first time it is wanted); any trouble: the studio stays
      async roomOn(on, src) {
        this.wantRoom = !!on; this.roomSrc = src || this.roomSrc;
        if (!on) { if (this.bd.on) { this.bdShow(false); this.lightsNow(); this.floorDraw(); } this.run(); return true; }
        if (!this.roomSrc || this.quality === 'simple') return false;
        if (!this.bd.root) {
          if (this.bd.state === 'loading') return true;
          this.bd.state = 'loading';
          try {
            const obj = await this.parse(await T().bytesOf(this.roomSrc.file, {bytes: 0}), {meshopt: true});
            if (!this.renderer) return false;
            this.bdAdopt(obj);
            this.bd.state = 'ready';
          } catch { this.bd.state = 'idle'; return false; }
        }
        if (this.wantRoom && this.vehicle && !this.bd.on) { this.bdPlace(); this.scene.environment = this.envs.get('studio') || this.scene.environment; this.bdShow(true); this.floorDraw(); this.run(); }
        return true;
      }
      get bdSrc() { return this.roomSrc ? {url: this.roomSrc.file, lights: this.roomSrc.lights} : null; }
      bdSync() { /* roomOn does it */ }
      bdSchedule() { /* roomOn does it */ }
      bdPlace() {
        const r = this.bd.root;
        if (!r || !this.box) return;
        r.position.set(this.centre.x, this.box.min.y, this.centre.z); r.rotation.set(0, Math.PI, 0); r.updateMatrixWorld(true);
      }

      // ---- doors and lids
      swing() {
        const car = this.vehicle && this.vehicle.root;
        if (!car || !this.rig) return;
        const how = this.swings ||= new Map();
        if (how.car !== this.carId) { how.clear(); how.car = this.carId; }
        car.traverse(g => {
          const n = g.userData.c3Swing;
          if (!n) return;
          if (!how.has(n)) how.set(n, this.swingWay(n));
          const w = how.get(n);
          g.rotation.set(w.x * this.open, w.y * this.open, 0);
        });
      }
      // which way a door or a lid goes: from where it lies beside its hinge
      swingWay(name) {
        const at = new THREE.Vector3().setFromMatrixPosition(this.rig.at.get(name)), b = new THREE.Box3();
        for (const {obj, f} of this.kids.values()) if (f.role === 'body' || f.role === 'part') obj.traverse(g => { if (g.userData.c3Swing === name) g.traverse(o => { if (o.isMesh) b.union(o.geometry.boundingBox); }); });
        if (b.isEmpty()) return {x: 0, y: 0};
        const c = b.getCenter(new THREE.Vector3()).sub(at);
        if (SWING[name] === 'door') return {x: 0, y: (at.x < (this.centre ? this.centre.x : 0) ? -1 : 1) * (c.z >= 0 ? 1 : -1) * 1.05};
        return {x: (c.z >= 0 ? -1 : 1) * 0.85, y: 0};
      }
      get canOpen() { let n = 0; this.vehicle?.root.traverse(g => { if (g.userData.c3Swing) n++; }); return n > 0; }
      setOpen(on) { this.openTo = on ? 1 : 0; if (REDUCED()) { this.open = this.openTo; this.swing(); } this.run(); }

      // ---- the camera. d: the way from the car to the eye. Every view but the inside one has the same lens (FOV)
      fitDist(box, d, pad = 1.07) {
        const c = box.getCenter(new THREE.Vector3()), full = Math.tan(THREE.MathUtils.degToRad(FOV) / 2), tv = full * (this.freeShare || 1), th = full * this.camera.aspect;
        const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), d).normalize(), up = new THREE.Vector3().crossVectors(d, right), p = new THREE.Vector3();
        let far = 0.05;
        for (let i = 0; i < 8; i++) {
          p.set(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).sub(c);
          far = Math.max(far, p.dot(d) + Math.abs(p.dot(right)) / th * pad, p.dot(d) + Math.abs(p.dot(up)) / tv * pad);
        }
        return {target: c, dist: far};
      }
      viewOf(name) {
        const V3 = (x, y, z) => new THREE.Vector3(x, y, z).normalize(), b = this.box;
        if (!b || b.isEmpty()) return null;
        if (name === 'wheels') {
          const w = this.wheelBox();
          if (w) { const d = V3(-1, 0.16, -0.34), f = this.fitDist(w, d, 1.9); return {target: f.target, position: f.target.clone().addScaledVector(d, f.dist), fov: FOV}; }
        }
        if (name === 'inside') {
          const sw = this.boneAt(['steeringwheel', 'steeringcolumn', 'steering']), seat = this.boneAt(['seat_base_lf', 'seat_dside_f', 'seat_back_lf', 'seat_base_rf']);
          if (sw || seat) {
            const at = sw || seat.clone().add(new THREE.Vector3(0, 0.3, -0.45)), side = at.x < this.centre.x ? 1 : -1;
            const eye = at.clone().add(new THREE.Vector3(side * 0.07, 0.24, 0.62)), to = at.clone().add(new THREE.Vector3(side * 0.16, -0.04, -0.25));
            return {target: to, position: eye, fov: 62, inside: true};
          }
        }
        const D = {front: V3(-0.62, 0.3, -1), side: V3(-1, 0.14, 0.001), back: V3(0.66, 0.32, 1), top: V3(-0.02, 1, -0.22)}[name] || V3(-0.62, 0.3, -1);
        const f = this.fitDist(b, D, name === 'side' ? 1.07 : name === 'top' ? 1.04 : 0.9);          // slanted: the box's corners reach past the car
        return {target: f.target, position: f.target.clone().addScaledVector(D, f.dist), fov: FOV};
      }
      get hasWheels() { return !!this.wheelBox(); }
      get hasInside() { return !!this.viewOf('inside')?.inside; }
      boneAt(names) { for (const n of names) { const m = this.rig && this.rig.at.get(n); if (m) return new THREE.Vector3().setFromMatrixPosition(m).add(new THREE.Vector3(0, this.rideY || 0, 0)); } return null; }
      wheelBox() {
        const b = new THREE.Box3(), x = new THREE.Box3();
        for (const {obj, f} of this.kids.values()) if (f.role === 'wheel') { obj.updateMatrixWorld(true); obj.traverse(o => { if (o.isMesh && o.userData.c3Corner === 'lf') b.union(x.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld)); }); }
        return b.isEmpty() ? null : b;
      }
      // the camera for a part just put on: its own box, seen from outside the car
      viewOfPart(part) {
        const b = new THREE.Box3(), x = new THREE.Box3();
        let wheel = false, decal = false;
        for (const {obj, f} of this.kids.values()) if (f.part === part) { if (f.role === 'wheel') wheel = true; if (f.role === 'decal') decal = true; obj.updateMatrixWorld(true); obj.traverse(o => { if (o.isMesh) b.union(x.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld)); }); }
        if (b.isEmpty() || decal) return null;
        if (wheel) return this.viewOf('wheels');
        const c = b.getCenter(new THREE.Vector3()), s = b.getSize(new THREE.Vector3()), o = c.clone().sub(this.centre), S = this.size;
        const nx = o.x / (S.x / 2), nz = o.z / (S.z / 2), ny = o.y / (S.y / 2), wide = s.x > S.x * 0.5;
        const d = new THREE.Vector3(wide ? -0.55 : nx < 0 ? -1 : nx > 0.15 ? 1 : -0.6, 0.28 + Math.max(0, ny) * 0.45, Math.abs(nz) < 0.3 ? (nz < 0 ? -0.35 : 0.35) : nz < 0 ? -1 : 1).normalize();
        const grown = b.clone().expandByScalar(Math.max(0.16, s.length() * 0.2)), f = this.fitDist(grown, d, 1.15);
        return {target: f.target, position: f.target.clone().addScaledVector(d, Math.max(f.dist, S.z * 0.34)), fov: FOV};
      }
      // to a view, from wherever the camera is now (in place: at once)
      go(to, ms = 760) {
        if (!to) return;
        const c = this.controls, cam = this.camera, S = this.size ? this.size.length() : 5;
        cam.near = to.inside ? 0.02 : 0.05; cam.far = S * 14;
        c.minDistance = to.inside ? 0.12 : S * 0.14; c.maxDistance = to.inside ? 0.9 : S * (this.bd?.on ? 1.25 : 2.2);
        c.maxPolarAngle = to.inside ? Math.PI - 0.2 : Math.PI / 2 - 0.015;
        this.isInside = !!to.inside;
        if (ms && !REDUCED()) {
          const sp = v => new THREE.Spherical().setFromVector3(v), a = sp(cam.position.clone().sub(c.target)), b = sp(to.position.clone().sub(to.target)), t0 = c.target.clone(), f0 = cam.fov, start = performance.now();
          let dt = b.theta - a.theta; dt = Math.atan2(Math.sin(dt), Math.cos(dt));
          const off = new THREE.Vector3(), s = new THREE.Spherical();
          this.tween = now => {
            const k = Math.min(1, (now - start) / ms), e = ease(k);
            c.target.lerpVectors(t0, to.target, e);
            s.set(a.radius + (b.radius - a.radius) * e, a.phi + (b.phi - a.phi) * e, a.theta + dt * e);
            cam.position.copy(c.target).add(off.setFromSpherical(s));
            cam.fov = f0 + (to.fov - f0) * e; cam.updateProjectionMatrix(); cam.lookAt(c.target);
            if (k >= 1) { this.tween = null; c.update(); }
          };
        } else { c.target.copy(to.target); cam.position.copy(to.position); cam.fov = to.fov; cam.updateProjectionMatrix(); this.tween = null; c.update(); }
        this.home = {target: to.target.clone(), position: to.position.clone()};
        this.run();
      }
      frame() { if (this.built) this.go(this.viewOf('front'), 0); }

      // ---- a part just put on shines for a moment
      // only: these materials, not all of the objects' (a finish goes on one of a shape's materials)
      shine(objs, only) {
        this.unshine();
        const list = new Set(only || []);
        for (const o of objs) each(o, m => { for (const x of mats(m)) if (x.emissive && !x.userData.sgGlass) list.add(x); });
        if (!list.size || REDUCED()) return;
        const was = new Map([...list].map(m => [m, [m.emissive.clone(), m.emissiveIntensity, m.emissiveMap]])), start = performance.now(), col = new THREE.Color(0xff7a45);
        for (const m of list) { m.emissiveMap = null; m.emissiveIntensity = 1; m.needsUpdate = true; }
        const back = () => { for (const [m, [c, i, map]] of was) { m.emissive.copy(c); m.emissiveIntensity = i; m.emissiveMap = map; m.needsUpdate = true; } };
        this.glow = now => {
          const k = (now - start) / 950;
          if (k >= 1) { back(); this.glow = null; return; }
          const a = Math.pow(1 - k, 2) * 0.55;
          for (const [m, [c]] of was) m.emissive.copy(c).lerp(col, a);
        };
        this.glow.back = back;
        this.run();
      }
      unshine() { if (this.glow) { this.glow.back(); this.glow = null; } }

      // ---- drawing: only while something moves
      run() {
        if (!this.built || this.loopId || !this.renderer || this.lost) return;
        let still = 0, last = performance.now();
        const step = now => {
          this.loopId = 0;
          if (!this.renderer || this.lost) return;
          if (document.visibilityState === 'hidden') return;             // 'visibilitychange' starts it again (tick)
          const dt = Math.min(0.05, (now - last) / 1000); last = now;
          this.quiet = true;                                             // one picture a step, whatever asks for one
          let busy = false;
          if (this.tween) { this.tween(now); busy = true; }
          else if (this.controls.update(dt)) busy = true;
          if (this.open !== this.openTo) { const d = dt / 0.75; this.open = this.openTo > this.open ? Math.min(this.openTo, this.open + d) : Math.max(this.openTo, this.open - d); this.swingEase(); this.renderer.shadowMap.needsUpdate = true; busy = true; }
          if (this.glow) { this.glow(now); busy = true; }
          if (this.spin) busy = true;
          if (this.sirens.on) { if (!REDUCED()) this.lightUp(Math.floor((now - this.sirens.t0) / 160) % 4 < 2 ? 0 : 1); busy = true; }
          this.quiet = false;
          this.render();
          still = busy ? 0 : still + 1;
          if (still < 8) this.loopId = requestAnimationFrame(step);
        };
        this.loopId = requestAnimationFrame(step);
      }
      swingEase() { const was = this.open; this.open = ease(was); this.swing(); this.open = was; }
      setSpin(on) { this.spin = !!on; this.controls.autoRotate = this.spin && !this.isInside; this.run(); }
      render() {
        if (this.quiet || !this.built || this.warming) return;
        const r = this.renderer;
        if (!r || this.lost) return;
        if (this.bd?.on) { super.render(); return; }
        const car = this.vehicle?.root;
        // the car mirrored in the floor, then the floor over it, then the car
        if (car && this.mirrorOn && this.box && this.camera.position.y > this.box.min.y + 0.05 && !this.isInside) {
          const y = this.box.min.y;
          r.autoClear = false;
          r.clear();
          car.scale.y = -1; car.position.y = 2 * y; this.floor.visible = false; car.updateMatrixWorld(true);
          const sh = r.shadowMap.needsUpdate; r.shadowMap.needsUpdate = false;
          r.render(this.scene, this.camera);
          car.scale.y = 1; car.position.y = 0; this.floor.visible = true; car.updateMatrixWorld(true);
          r.shadowMap.needsUpdate = sh;
          r.clearDepth();
          r.render(this.scene, this.camera);
          r.autoClear = true;
          return;
        }
        super.render();
      }
      dispose() {
        this.unshine();
        cancelAnimationFrame(this.loopId); this.loopId = 0; this.tween = null;
        for (const x of this.kids.values()) dropMats(x.obj);
        this.kids.clear();
        for (const t of this.envs.values()) t.dispose();
        this.built = false;
        super.dispose();
      }
    }
    function shown(o, top) { for (let p = o; p && p !== top; p = p.parent) if (!p.visible) return false; return true; }
    const pictures = new Map();
    function floorPicture(kind) {
      const c = document.createElement('canvas'); c.width = c.height = 256;
      const g = c.getContext('2d'), r = g.createRadialGradient(128, 128, 0, 128, 128, 128);
      const L = kind === 'neon' ? ['rgba(30,14,44,.9)', 'rgba(18,9,32,.86)', 'rgba(10,5,20,0)'] : kind === 'soft' ? ['rgba(92,84,108,.86)', 'rgba(52,44,70,.82)', 'rgba(20,14,34,0)'] : ['rgba(62,54,78,.86)', 'rgba(30,24,46,.84)', 'rgba(12,8,24,0)'];
      r.addColorStop(0, L[0]); r.addColorStop(0.42, L[1]); r.addColorStop(1, L[2]);
      g.fillStyle = r; g.fillRect(0, 0, 256, 256);
      const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
      pictures.set(kind, t);
      return t;
    }
    // which of a body's paint shaders is the main colour (the one most of its panels have); the others keep theirs
    function primaryOf(objs) {
      const n = {};
      for (const obj of objs) if (obj) each(obj, o => { for (const m of mats(o)) if (matName(m).endsWith('#paint')) { const s = shaderOf(matName(m)); n[s] = (n[s] || 0) + 1; } });
      const top = Math.max(0, ...Object.values(n));
      return new Set(Object.keys(n).filter(k => n[k] === top));
    }
    // a finish as a material. src: the material the panel had. Carbon is drawn by place on the car, in 4 mm (big: 9 mm) threads
    function finishMat(look, src) {
      if (look.body) { const p = new THREE.MeshPhysicalMaterial({metalness: 0.35, roughness: 0.42, specularIntensity: 0.3, clearcoat: 1, clearcoatRoughness: 0.035}); p.userData = {sgPaint: true, sgBase: new THREE.Color(0x9a9ca3)}; return p; }
      const p = new THREE.MeshPhysicalMaterial({color: look.c, metalness: look.m, roughness: look.r, clearcoat: look.coat, clearcoatRoughness: 0.04, envMapIntensity: look.m ? 1.15 : 0.9});
      if (src.alphaTest > 0) Object.assign(p, {map: src.map, alphaTest: src.alphaTest, side: src.side});       // a mesh with holes keeps its holes
      p.name = 'c3finish';
      if (look.weave) {
        const size = (look.big ? 0.009 : 0.004).toFixed(4), kind = look.weave;
        p.onBeforeCompile = sh => {
          sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vC3p; varying vec3 vC3n;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvC3p = position; vC3n = normal;');
          sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vC3p; varying vec3 vC3n;
float c3hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float c3weave(vec2 p) {
${kind === 3 ? `  vec2 g = p / ${size} / 2.6, c = floor(g); float best = 9.0, v = 0.5;
  for (int i = -1; i < 2; i++) for (int j = -1; j < 2; j++) { vec2 q = c + vec2(float(i), float(j)); vec2 d = q + vec2(c3hash(q), c3hash(q + 7.3)) - g; float l = dot(d, d); if (l < best) { best = l; v = c3hash(q + 3.1); } }
  return v;` : `  vec2 g = p / ${size}, c = floor(g); float over = mod(c.x + ${kind === 1 ? 'floor(c.y)' : 'c.y'}, ${kind === 1 ? '4.0' : '2.0'}) < ${kind === 1 ? '2.0' : '1.0'} ? 1.0 : 0.0;
  vec2 f = fract(g) - 0.5; return over > 0.5 ? 0.95 - abs(f.y) * 0.7 : 0.3 - abs(f.x) * 0.3;`}
}`).replace('#include <color_fragment>', `#include <color_fragment>
{ vec3 an = abs(vC3n); vec2 q = an.y > an.x && an.y > an.z ? vC3p.xz : an.x > an.z ? vC3p.zy : vC3p.xy;
  float far = clamp(length(fwidth(q)) / ${size} * 0.9 - 0.25, 0.0, 1.0);
  diffuseColor.rgb *= mix(0.35 + 1.9 * c3weave(q), 1.2, far); }`);
        };
        p.customProgramCacheKey = () => 'c3-weave' + kind + size;
      }
      return p;
    }
    // one material of a file as the showroom wants it (MODIFIED from Save Garage 1.60.1's Showroom.dress)
    function dressOne(m, role, glassy, primary) {
      if (!m || !m.isMeshStandardMaterial) return m;
      const n = matName(m), cut = m.alphaTest > 0 && !m.transparent;
      if (n.endsWith('#paint') && role !== 'decal' && (!primary.size || primary.has(shaderOf(n)) || !shaderOf(n))) {
        const p = new THREE.MeshPhysicalMaterial();
        THREE.MeshStandardMaterial.prototype.copy.call(p, m);
        p.defines = {STANDARD: '', PHYSICAL: ''};
        Object.assign(p, {metalness: 0.35, roughness: 0.42, specularIntensity: 0.3, clearcoat: 1, clearcoatRoughness: 0.035, envMapIntensity: 1, side: THREE.FrontSide});
        const im = p.map && p.map.image;                  // a strip of trim colours, not a picture for the paint
        if (im && Math.min(im.width || 0, im.height || 0) <= 32 && Math.max(im.width || 0, im.height || 0) >= 128) p.map = null;
        p.userData = {sgPaint: true, sgBase: p.color.clone()};
        m.dispose();
        return p;
      }
      const c = m;                                         // copy() gave the stage its own already
      c.side = cut ? THREE.DoubleSide : THREE.FrontSide;
      if (role === 'decal') {
        Object.assign(c, {transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4});
        if ('clearcoat' in c) Object.assign(c, {clearcoat: 1, clearcoatRoughness: 0.03});
      } else if ((m.transparent && !LAMP.test(n)) || glassy) {
        Object.assign(c, {transparent: true, opacity: Math.min(c.opacity, 0.35), roughness: 0.02, metalness: 0, envMapIntensity: 1.2, depthWrite: false});
        if (!c.map) c.color.set(0x20262c);
        c.userData.sgGlass = {opacity: c.opacity, colour: c.color.clone()};
        // what glass mirrors stays bright, however clear the glass is
        c.onBeforeCompile = sh => {
          sh.fragmentShader = sh.fragmentShader.replace('#include <opaque_fragment>',
            'diffuseColor.a = clamp(max(diffuseColor.a, dot(reflectedLight.directSpecular + reflectedLight.indirectSpecular, vec3(0.3333)) * 1.8), 0.0, 1.0);\n#include <opaque_fragment>');
        };
        c.customProgramCacheKey = () => 'c3-glass';
      } else if (m.transparent) Object.assign(c, {opacity: Math.min(c.opacity, 0.7), roughness: 0.05, depthWrite: false});
      else if (c.metalness >= 0.75) Object.assign(c, {metalness: 1, roughness: Math.min(c.roughness, 0.18), envMapIntensity: 1.1});
      else if (role === 'wheel' && c.roughness >= 0.7) Object.assign(c, {metalness: 0, roughness: 0.92, envMapIntensity: 0.4});
      else c.envMapIntensity = 0.9;
      if (c.color) c.userData.sgBase = c.color.clone();
      return c;
    }
    // 1.2.0 Car Editor: how the paint shines (COATS, by the finish's name) and the parts alone without the body
    Room.prototype.coat = function (name) {
      this.coatNow = name || '';
      const c = COATS.find(([re]) => re.test(this.coatNow));
      for (const {obj} of this.kids.values()) each(obj, o => { for (const m of mats(o)) if (m.userData.sgPaint) {
        Object.assign(m, {metalness: 0.35, roughness: 0.42, clearcoat: 1, clearcoatRoughness: 0.035, iridescence: 0, iridescenceIOR: 1.3}, c ? c[1] : {});
        m.needsUpdate = true;
      } });
      this.run();
    };
    Room.prototype.only = function (on) {
      this.alone = !!on;
      for (const {obj, f} of this.kids.values()) obj.visible = !on || (f.role !== 'body' && !!f.part);
      if (this.renderer.shadowMap.enabled) this.renderer.shadowMap.needsUpdate = true;
      this.run();
    };
    Room.forget = forget;
    Room.kept = () => ({n: KEPT.size, bytes: kept});
    return Room;
  }

  // ---- the stage: the viewer with its buttons
  const svg = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const ICONS = {
    front: svg('<path d="M4 17.5v-5l2-5.2A2.4 2.4 0 0 1 8.3 5.8h7.4A2.4 2.4 0 0 1 18 7.3l2 5.2v5"/><path d="M4 12.5h16M4 17.5h16M5.5 17.5v1.7M18.5 17.5v1.7M9.8 15.2h4.4"/><circle cx="6.8" cy="15" r=".9"/><circle cx="17.2" cy="15" r=".9"/>'),
    side: svg('<path d="M2.8 16.4v-3.1l3.4-1.2L9 8.2h6l3.6 3.7 2.6 1v3.5h-2"/><path d="M9.2 16.4h5.6M2.8 16.4h1.8M11.8 8.2v3.9M6.2 12.1h12.4"/><circle cx="6.9" cy="16.5" r="2.1"/><circle cx="17" cy="16.5" r="2.1"/>'),
    back: svg('<path d="M4 17.5v-5l2-5.2A2.4 2.4 0 0 1 8.3 5.8h7.4A2.4 2.4 0 0 1 18 7.3l2 5.2v5"/><path d="M4 12.5h16M4 17.5h16M5.5 17.5v1.7M18.5 17.5v1.7M4.2 14.8h3.2M16.6 14.8h3.2M10 13.8h4v2h-4z"/>'),
    top: svg('<rect x="7.2" y="3" width="9.6" height="18" rx="3.6"/><path d="M8 9.2c2.6-1 5.4-1 8 0M8.4 16.4c2.4.8 4.8.8 7.2 0M7.2 8.2 5.8 9.3M16.8 8.2l1.4 1.1"/>'),
    wheels: svg('<circle cx="12" cy="12" r="8.4"/><circle cx="12" cy="12" r="5.6"/><circle cx="12" cy="12" r="1.3"/><path d="M12 6.4v4.3M17.3 10.3l-4.1 1.3M15.3 16.5l-2.5-3.4M8.7 16.5l2.5-3.4M6.7 10.3l4.1 1.3"/>'),
    inside: svg('<circle cx="12" cy="12" r="8.2"/><circle cx="12" cy="12" r="2.2"/><path d="M4.2 10.6c2.5-.6 4-.6 5.7.6M19.8 10.6c-2.5-.6-4-.6-5.7.6M12 14.2v5.9"/>'),
    doors: svg('<path d="M5 20.2V9.8l4.2-6h8.6v16.4z"/><path d="M5 11.4h12.8M14 14.6h1.8"/>'),
    spin: svg('<path d="M20 12.2c0 2.3-3.6 4.1-8 4.1s-8-1.8-8-4.1 3.6-4.1 8-4.1c2 0 3.9.4 5.3 1"/><path d="M17.9 5.9l-.4 3.3-3.3-.3"/>'),
    lamp: svg('<path d="M7 17.5v-4.6a5 5 0 0 1 10 0v4.6z"/><path d="M5.2 20.3h13.6M12 3.2v1.6M4.9 6.1l1.2 1.1M19.1 6.1l-1.2 1.1M12 11.6v2.6"/>'),
    settings: svg('<path d="M4 7h9M17.5 7H20M4 17h2.5M11 17h9"/><circle cx="15.2" cy="7" r="2.3"/><circle cx="8.8" cy="17" r="2.3"/>'),
    big: svg('<path d="M3.8 9V3.8H9M15 3.8h5.2V9M20.2 15v5.2H15M9 20.2H3.8V15"/><path d="M3.8 3.8l5.6 5.6M20.2 3.8l-5.6 5.6M20.2 20.2l-5.6-5.6M3.8 20.2l5.6-5.6"/>'),
    close: svg('<path d="M6 6l12 12M18 6 6 18"/>'),
    info: svg('<circle cx="12" cy="12" r="8.6"/><path d="M12 11.2v5M12 7.9v.1"/>')};
  const VIEWS = ['front', 'side', 'back', 'top', 'wheels', 'inside'];
  const bigOk = () => { try { return typeof document.createElement('dialog').showModal === 'function'; } catch { return false; } };

  function style() {
    T().style();
    if (document.getElementById('c3d-style')) return;
    const s = document.createElement('style');
    s.id = 'c3d-style';
    s.textContent = `
.c3d{min-height:0}
.c3d .s3d-top button[hidden],.c3d .s3d-cams button[hidden]{display:none}
.c3d .s3d-top button[aria-pressed="true"]{background:linear-gradient(120deg,#ff8a55,#ff4d9c);color:#1a0b1e;box-shadow:0 8px 22px -10px rgba(255,90,140,.9)}
.c3d .s3d-veil p{font-size:13px}
.c3d.is-more .s3d-bar{opacity:.9}
.c3d.is-more .s3d-wait{display:none}
.c3d .s3d-cams{bottom:14px}
.c3d .s3d-cams button{width:72px;height:60px}
.c3d .c3-cols{position:absolute;left:50%;bottom:88px;transform:translateX(-50%);z-index:4;display:flex;align-items:center;gap:8px;max-width:calc(100% - 24px);padding:7px 12px;border-radius:999px;
  background:rgba(16,8,30,.72);box-shadow:inset 0 0 0 1px rgba(255,255,255,.08);opacity:0;transition:opacity .4s ease}
.c3d.is-shown .c3-cols{opacity:1}
.c3-cols>small{flex:none;font-size:11.5px;font-weight:600;line-height:1.2;color:rgba(255,240,249,.72);display:flex;align-items:center;gap:5px;max-width:170px}
.c3-cols>small svg{width:15px;height:15px;flex:none}
.c3-cols>div{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding:3px}
.c3-cols>div::-webkit-scrollbar{display:none}
.c3-cols button{all:unset;box-sizing:border-box;flex:none;width:24px;height:24px;border-radius:50%;cursor:pointer;background:var(--c,#888);box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.34),inset 0 3px 5px rgba(255,255,255,.18);transition:transform .12s ease}
.c3-cols button:hover{transform:scale(1.14)}
.c3-cols button[aria-pressed="true"]{box-shadow:0 0 0 2px #120a20,0 0 0 4px #ff8a55}
.c3-cols button:focus-visible{outline:2px solid #2be4f0;outline-offset:2px}
.c3-cols label{position:relative;flex:none;width:24px;height:24px;border-radius:50%;cursor:pointer;background:conic-gradient(#ff4d4d,#ffd21a,#4ee06a,#2be4f0,#5a6bff,#ff4fb0,#ff4d4d);box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.34)}
.c3-cols label.on{box-shadow:0 0 0 2px #120a20,0 0 0 4px #ff8a55}
.c3-cols input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}
.c3d .s3d-note{top:auto;bottom:146px;left:50%;transform:translateX(-50%);max-width:calc(100% - 32px);text-align:center}
.c3d.is-big .s3d-note{top:auto}
.c3d.is-wide .s3d-note{left:18px;bottom:18px;transform:none;max-width:calc(50% - 300px);text-align:left}
.c3d .s3d-hint{bottom:146px}
.c3d .s3d-credit{right:14px;bottom:14px}
.c3d:not(.is-wide) .s3d-credit{bottom:auto;top:58px}
.c3d:not(.is-wide) .s3d-note:not(:empty)~.s3d-hint{display:none}
.c3d.is-narrow .s3d-cams button{width:54px;height:50px;font-size:10px}
.c3d.is-narrow .c3-cols{bottom:66px;padding:5px 9px;gap:6px}
.c3d.is-narrow .c3-cols>small span{display:none}
.c3d.is-narrow .s3d-note,.c3d.is-narrow .s3d-hint{bottom:112px;max-width:calc(100% - 20px)}
.c3d.is-low .c3-cols>small span{display:none}
.c3d.is-low .s3d-cams button{height:46px;gap:3px}
.c3d.is-low .c3-cols{bottom:70px}
.c3d.is-low .s3d-note,.c3d.is-low .s3d-hint{bottom:116px}
.c3-ask{height:100%;min-height:220px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;padding:22px;text-align:center}
.c3-ask .c3-pic{width:min(340px,86%)}
.c3-ask small{max-width:430px;font-size:12px;line-height:1.45;opacity:.76}
.c3-off{all:unset;cursor:pointer;font-size:12px;font-weight:600;text-decoration:underline;text-underline-offset:3px;opacity:.8}
.c3-off:hover{opacity:1}`;
    document.head.append(s);
  }

  class Stage {
    constructor(el, {lang} = {}) {
      style();
      this.el = el; this.W = words(lang); this.opt = settings();
      this.seq = 0; this.subs = {}; this.noSharp = new Set();
      this.root = document.createElement('div');
      this.root.className = 's3d c3d';
      this.root.tabIndex = 0;
      this.root.setAttribute('role', 'group');
      this.root.setAttribute('aria-label', this.W.stage);
      this.root.innerHTML = '<div class="s3d-canvas"></div><div class="s3d-veil"><div><div class="s3d-ring"></div><p></p></div></div>'
        + '<div class="s3d-bar"><i></i></div><div class="s3d-wait" aria-hidden="true"></div><div class="s3d-note" role="status"></div><div class="s3d-hint"></div><div class="s3d-credit"></div>'
        + '<div class="s3d-top s3d-tl"></div><div class="s3d-top"></div><div class="c3-cols" role="group"></div><div class="s3d-cams" role="toolbar"></div><div class="s3d-set" role="group" hidden></div>';
      this.root.__stage = this;
      this.$ = sel => this.root.querySelector(sel);
      this.$('.s3d-veil p').textContent = this.W.loading;
      this.$('.s3d-hint').textContent = this.W.hint;
      this.$('.s3d-credit').textContent = this.W.credit;
      this.buttons();
      this.root.addEventListener('keydown', e => this.key(e));
      el.append(this.root);
      this.ready = this.start();
    }
    on(name, fn) { (this.subs[name] ||= []).push(fn); return this; }
    emit(name, d) { for (const fn of this.subs[name] || []) { try { fn(d || {}); } catch { /* the page's own */ } } }
    fail(reason) {
      if (this.failed || this.disposed) return;
      this.failed = reason;
      mark(false);
      if (reason === 'webgl' && this.v && this.opt.quality === 'sharp') keep(Object.assign({}, this.opt, {quality: 'normal'}));   // the graphics memory ran out: the small files from now on
      if (this.isBig) { try { this.big(false); } catch { /* back in the page */ } }
      queueMicrotask(() => this.emit('failed', {reason}));
    }
    async start() {
      try {
        const m = await modules();
        if (this.disposed) return false;
        this.m = m;
        this.v = new m.Room(this.$('.s3d-canvas'), {quality: this.opt.quality === 'sharp' && !lowEnd() ? 'hd' : 'web'});
        const v = this.v, c = v.controls, gone = () => this.$('.s3d-hint').classList.add('is-gone');
        v.mirrorOn = !lowEnd() && v.quality !== 'simple';
        v.hall(this.opt.light);
        c.addEventListener('start', () => { v.tween = null; gone(); this.pressed(''); if (v.spin) this.set({spin: false}); v.run(); });
        this.root.addEventListener('wheel', () => { v.tween = null; gone(); v.run(); }, {passive: true});
        this.ro = new ResizeObserver(() => this.sized());
        this.ro.observe(this.root);
        this.sized();
        return true;
      } catch (e) { this.fail(e && e.code === 'webgl' ? 'webgl' : 'module'); return false; }
    }
    sized() {
      const w = this.root.clientWidth, h = this.root.clientHeight, was = this.wide;
      this.root.classList.toggle('is-narrow', w > 0 && w < 560); this.root.classList.toggle('is-tiny', w > 0 && w < 380); this.root.classList.toggle('is-low', h > 0 && h < 420); this.root.classList.toggle('is-wide', w >= 1000);
      this.wide = w && h ? w / h : was;
      this.room();
      // the same view again when the stage got another shape
      if (this.v && this.v.vehicle && was && Math.abs(this.wide / was - 1) > 0.04 && this.viewName) { clearTimeout(this.reT); this.reT = setTimeout(() => { if (!this.disposed && this.viewName) this.v.go(this.v.viewOf(this.viewName), 0); }, 60); }
    }

    // what the buttons cover above and below the car
    room() {
      if (!this.v || !this.root.clientHeight) return;
      const h = this.root.clientHeight, top = Math.min(h, ...['.s3d-cams', '.c3-cols', this.root.classList.contains('is-wide') ? '' : '.s3d-note:not(:empty)'].filter(Boolean).map(x => this.$(x)).filter(e => e && e.offsetHeight).map(e => e.offsetTop)), below = Math.round(h - top) + (top < h ? 6 : 0), above = h < 420 ? 10 : 52;
      if (this.v.covered && this.v.covered[0] === above && this.v.covered[1] === below) return;
      this.v.free(above, below);
      this.v.camera.updateProjectionMatrix();
      this.v.run();
    }

    // look: {id: a car of our list or a model hash, kind: 'bicycle' | 'motorcycle' | any other class, words: the parts on an owned car (else our own build's), pick: the
    // Studio's picks {x, r, l, m}, rims: Set of every rim word, colour: '#rrggbb' | '' (a preview), focus: a part, names: word -> its name,
    // place: one of our slots -> its name, whole: several parts changed at once, the camera shows the whole car}
    async show(look) {
      const n = ++this.seq;
      this.look = look;
      this.ctl?.abort();
      const ctl = this.ctl = new AbortController(), signal = ctl.signal, stats = {bytes: 0}, t0 = performance.now();
      const mine = () => n === this.seq && !this.disposed && !this.failed;
      if (!await this.ready || !mine()) return {ok: false};
      let gone = false, want = null;                                // gone: this car has no model at all; want: what it should wear
      clearTimeout(this.slowT);
      this.slowT = setTimeout(() => { if (mine()) this.root.classList.add('is-slow'); }, this.shown ? 280 : 0);
      try {
        const {G} = this.m, car = await carOf(look.id).catch(e => { gone = !!e && e.code === 'none'; throw e; });
        if (!mine()) return {ok: false};
        const p = plan(G, car.v, look.words && look.words.length ? look.words : car.words, look.pick, look.rims, car.stand, look.now);
        if (!p) { gone = true; throw T().failure('none'); }
        want = p;
        const others = new Map();
        await Promise.all(p.other.map(async o => others.set(o.part, await donorOf(o.part))));
        if (!mine()) return {ok: false};
        // the small files first, then the sharp ones in their place; at once the sharp ones when this car has them on the stage
        // or in memory already
        const ask = tier => { const f = filesFor(G, car, p, others, tier); return f && Object.assign(f, {finish: look.finish || [], ride: rideOf(look.ride), stance: look.stance && window.CarStance ? window.CarStance.amounts(look.stance.now, look.stance.factory) : null, coat: look.coat || ''}); }, idOf = tier => car.hash + (car.v.hdcar && tier === 'hd' ? 'h' : '');
        const sharp = this.opt.quality === 'sharp' && !this.noSharp.has(car.hash) ? ask('hd') : null, on = this.carNow === car.hash;
        const steps = !sharp ? [ask('web')] : (on && this.v.tierNow === 'hd') || this.v.has(sharp, idOf('hd')) ? [sharp] : [ask('web'), sharp];
        if (!on) { this.root.classList.toggle('is-shown', false); this.shown = false; this.$('.s3d-veil p').textContent = this.W.loading; }
        this.v.colour = this.colour = /^#[0-9a-f]{6}$/i.test(look.colour || '') ? look.colour : on ? this.colour : '';
        let d = null;
        for (const [i, f] of steps.entries()) {
          const again = this.carNow === car.hash, lights = this.v.sirens.on;
          if (f === sharp) mark(true);
          let r;
          try { r = await this.v.put(f, idOf(f.tier), {signal, stats, kind: look.kind || '', onProgress: (a, b) => { if (mine()) this.busy(a, b); }}); }
          catch (e) {
            if (!i || !mine() || (e && e.name === 'AbortError')) throw e;
            this.noSharp.add(car.hash); break;                       // no sharp files to be had: the small ones stay
          } finally { if (f === sharp) mark(false); }
          if (!mine()) return {ok: false};
          this.carNow = car.hash; this.car = car; this.planNow = p;
          if (!again) { this.v.open = this.v.openTo = 0; this.v.swing(); this.colours(G.swatches(car.v, p.n, 26), look.fixed); this.room(); this.view(this.viewName || 'front', 0); this.v.setSpin(this.opt.spin); void this.v.roomOn(this.opt.room, car.room); }
          else if (!r.same && lights) this.v.setSirens(true);        // the same car, sharper: the camera, the colour, the doors and the lights stay
          const dressed = !i && again && look.focus && this.v.finishAt ? this.v.finishAt.get(look.focus) : null;
          const lit = !i && again && look.focus ? [...this.v.kids.values()].filter(x => x.f.part === look.focus).map(x => x.obj) : [];
          if (dressed) this.v.shine([], dressed);
          else if (lit.length) { const to = this.v.viewOfPart(look.focus); if (to) { this.pressed(to.fov > 40 ? 'inside' : ''); this.v.go(to); } this.v.shine(lit); }
          else if (!i && again && look.whole && this.viewName !== 'front') this.view('front');
          this.marks();
          this.note([...f.missing, ...this.v.unseen], look.names, p.differs, look.place);
          void this.fitCheck(car, f);
          this.shown = true;
          this.root.classList.add('is-shown');
          this.root.classList.toggle('is-more', i + 1 < steps.length);   // the sharp one is on its way: only the thin line shows it
          this.v.run();
          d = {ok: true, id: look.id, hash: car.hash, config: p.n, tier: f.tier, files: f.files.length, missing: f.missing, bytes: stats.bytes, seconds: (performance.now() - t0) / 1000};
          this.emit('ready', d);
        }
        return d;
      } catch (e) {
        if (!mine() || (e && e.name === 'AbortError')) return {ok: false};
        // a car without a model, or the site not there: the page's own picture. Files of a pick, a code or Reset that did not
        // come: the car on the stage stays as it was, and the note names the parts it does not show
        const reason = e && e.code === 'none' && !gone ? 'bad' : (e && e.code) || 'bad';
        if (reason !== 'webgl' && this.shown && this.car && this.car.id === look.id) {
          const had = new Set(Object.values((this.planNow || {}).mods || {}));
          this.note(look.focus ? [look.focus] : want ? [...Object.values(want.mods), ...want.other.map(o => o.part)].filter(x => !had.has(x)) : [], look.names);
          return {ok: false, reason};
        }
        this.why = e;
        this.fail(reason);
        return {ok: false, reason};
      } finally { if (n === this.seq) { clearTimeout(this.slowT); this.root.classList.remove('is-slow', 'is-more'); } }
    }
    // 2026-12-16 (fit check, Trial): where each part of another car on the stage really sits (ui/carfit.js), after it is drawn,
    // one part at a time with a pause between, never in the way of the page. Emits 'fit' {hash, id, parts: [{part, place, j, m}]};
    // the verdicts are kept on this PC (localStorage astra.carfit.v1, CarFit.remember)
    async fitCheck(car, files) {
      const CF = window.CarFit, v = this.v, n = this.fitSeq = (this.fitSeq || 0) + 1;
      if (!CF || !v || !v.vehicle) return;
      const kids = [...v.kids.values()], parts = new Map(), out = [], rest = () => new Promise(ok => setTimeout(ok, 0));
      for (const k of kids) if (k.f.fit === 'bones' && !(v.noMount || []).includes(k.f.part)) { if (!parts.has(k.f.part)) parts.set(k.f.part, []); parts.get(k.f.part).push(k); }
      const slotOf = w => (((files && files.files) || []).find(x => x.part === w) || {}).slot || '';
      // not drawn: no mount when the joints this car is known to have lack them all, else not known (its files are not here)
      for (const w of v.noMount || []) { const js = (v.lostJoints && v.lostJoints.get(w)) || [], no = js.length > 0 && js.every(n => CF.lacks && CF.lacks(car.hash, n)); out.push({part: w, place: slotOf(w), j: no ? {v: 'off', why: 'noMount'} : {v: 'unknown', why: 'notChecked'}, joints: js}); }
      if (parts.size) {
        await rest();
        if (n !== this.fitSeq || this.disposed) return;
        const body = {tris: v.trisOf(kids.filter(k => k.f.role !== 'wheel' && k.f.role !== 'decal' && k.f.fit !== 'bones'))}, ride = v.rideY || 0;
        const geoP = ((((CF.geo || {}).cars || {})[car.hash] || {}).P) || {};
        for (const [w, list] of parts) {
          await rest();
          if (n !== this.fitSeq || this.disposed) return;
          const place = list[0].f.slot || '', pb = (v.panelBox || {})[place], gp = geoP[place];
          const own = pb && !pb.isEmpty() ? [pb.min.x, pb.min.y + ride, pb.min.z, pb.max.x, pb.max.y + ride, pb.max.z] : gp ? gp.map((x, i) => x / 100 + (i % 3 === 1 ? ride : 0)) : null;
          const home = list.find(k => k.home)?.home || null;
          const m = CF.measure({pts: v.trisOf(list), place, home: home && home.map((x, i) => x + (i % 3 === 1 ? ride : 0))}, body, own ? {box: own} : null, {ground: v.ground});
          out.push({part: w, place, m, j: CF.judge(m)});
        }
      }
      if (n !== this.fitSeq || this.disposed) return;
      for (const x of out) CF.remember?.(car.hash, x.part, x.j);
      this.fit = out;
      this.emit('fit', {hash: car.hash, id: car.id, parts: out, focus: (this.look && this.look.focus) || ''});
    }
    busy(done, total) {
      this.$('.s3d-bar i').style.width = `${Math.round(100 * done / Math.max(1, total))}%`;
      if (!this.shown) this.$('.s3d-veil p').textContent = fill(this.W.loadingN, {n: done, m: total});
    }
    // under the car: picked parts no file has, and the places where the car looks different from the game (plan: differs). At most
    // four names (the newest picks), then how many more: a long list would cover the car. The whole list is its tooltip
    note(parts, names, differs, place) {
      const say = (list, fn, text, all) => { const l = [...new Set((list || []).map(p => (typeof fn === 'function' ? fn(p) : '') || ''))].filter(Boolean); const more = all ? 0 : Math.max(0, l.length - 4); return l.length ? fill(text, {list: l.slice(more).join(', ') + (more ? ` +${more}` : '')}) : ''; };
      const text = all => [say(parts, names, this.W.notDrawn, all), say(differs, place, this.W.standIn, all)].filter(Boolean).join(' · '), el = this.$('.s3d-note');
      el.textContent = text(false); el.title = text(true);
      this.room();
    }
    paint(hex) {
      this.colour = hex || '';
      if (this.v) { this.v.colour = this.colour; this.v.setPaint(this.colour || this.v.carPaint, false); this.v.run(); }
      this.markColours();
      this.emit('colour', {colour: this.colour});
    }
    view(name, ms) {
      if (!this.v || !this.v.vehicle) { this.viewName = name; return; }
      const to = this.v.viewOf(name);
      if (!to) return;
      this.pressed(to.inside || name !== 'inside' ? name : 'front');
      if (ms !== 0) this.$('.s3d-hint').classList.add('is-gone');
      this.v.go(to, ms);
      this.v.setSpin(this.opt.spin);
    }
    pressed(name) { this.viewName = name; for (const b of this.camBtns) b.setAttribute('aria-pressed', String(b.dataset.view === name)); }

    buttons() {
      const W = this.W, make = (cls, html, label) => {
        const b = document.createElement('button');
        b.type = 'button'; b.className = cls; b.innerHTML = html;
        if (label) { b.setAttribute('aria-label', label); b.title = label; }
        return b;
      };
      const cams = this.$('.s3d-cams'), word = {front: W.front, side: W.side, back: W.behind, top: W.above, wheels: W.wheels, inside: W.inside};
      cams.setAttribute('aria-label', W.camera);
      this.camBtns = VIEWS.map(v => {
        const b = make('', ICONS[v] + '<span></span>');
        b.dataset.view = v; b.querySelector('span').textContent = word[v];
        b.setAttribute('aria-pressed', String(v === 'front'));
        b.addEventListener('click', () => this.view(v));
        cams.append(b);
        return b;
      });
      const top = this.$('.s3d-top:not(.s3d-tl)'), tog = (icon, label, tip, fn) => { const b = make('', ICONS[icon] + '<b></b>', tip); b.querySelector('b').textContent = label; b.addEventListener('click', fn); return b; };
      this.sirenBtn = tog('lamp', W.siren, W.sirenTip, () => { this.v?.setSirens(!this.v.sirens.on); this.marks(); });
      this.doorBtn = tog('doors', W.doors, W.doorsTip, () => { this.v?.setOpen(!this.v.openTo); this.marks(); });
      this.setBtn = tog('settings', W.settings, W.settings, () => this.panel(!this.panelOpen));
      this.sirenBtn.hidden = this.doorBtn.hidden = true;
      top.append(this.sirenBtn, this.doorBtn, this.setBtn);
      if (bigOk()) { this.bigBtn = make('s3d-bigb', '', W.bigTip); this.bigBtn.addEventListener('click', () => this.big(!this.isBig)); top.append(this.bigBtn); this.bigMark(); }
      this.away = e => { if (this.panelOpen && !this.$('.s3d-set').contains(e.target) && !this.setBtn.contains(e.target)) this.panel(false); };
    }
    marks() {
      if (this.sirenBtn) { this.sirenBtn.hidden = !this.v?.hasSirens; this.sirenBtn.setAttribute('aria-pressed', String(!!this.v?.sirens.on)); }
      if (this.doorBtn) { this.doorBtn.hidden = !this.v?.canOpen; this.doorBtn.setAttribute('aria-pressed', String(!!this.v?.openTo)); }
      const have = {wheels: !this.v?.vehicle || this.v.hasWheels, inside: !this.v?.vehicle || this.v.hasInside};
      for (const b of this.camBtns || []) if (b.dataset.view in have) b.hidden = !have[b.dataset.view];
      for (const b of this.root.querySelectorAll('.s3d-set [data-set]')) {
        const k = b.dataset.set, sw = b.getAttribute('role') === 'switch';
        b.setAttribute(sw ? 'aria-checked' : 'aria-pressed', String(sw ? !!this.opt[k] : this.opt[k] === b.dataset.v));
      }
    }
    // the colours the game has for this car, and one of your own: only to look at
    colours(list, fixed) {
      const box = this.$('.c3-cols'), W = this.W, row = document.createElement('div'), note = document.createElement('small');
      if (fixed) {        // 1.1.0: an aircraft keeps its own colour: no colours to try, one line why
        box.textContent = ''; box.setAttribute('aria-label', W.colour); note.className = 'c3-fixed';
        note.innerHTML = ICONS.info + '<span></span>'; note.querySelector('span').textContent = fixed;
        box.append(note); this.colourList = [];
        return;
      }
      box.textContent = ''; box.setAttribute('aria-label', W.colour);
      note.innerHTML = ICONS.info + '<span></span>'; note.querySelector('span').textContent = W.colourNote; note.title = W.colourTip;
      for (const c of list) {
        const b = document.createElement('button');
        b.type = 'button'; b.style.setProperty('--c', c); b.dataset.c = c; b.title = c; b.setAttribute('aria-label', `${W.colour} ${c}`);
        b.addEventListener('click', () => this.paint(c === list[0] ? '' : c));
        row.append(b);
      }
      const own = document.createElement('label'), inp = document.createElement('input');
      own.title = W.colourOwn; inp.type = 'color'; inp.value = list[0] || '#888888'; inp.setAttribute('aria-label', W.colourOwn);
      inp.addEventListener('input', () => this.paint(inp.value));
      own.append(inp);
      box.append(row, own, note);
      this.colourList = list;
      this.markColours();
    }
    markColours() {
      const now = this.colour || (this.colourList || [])[0], own = !!this.colour && !(this.colourList || []).includes(this.colour);
      for (const b of this.root.querySelectorAll('.c3-cols button')) b.setAttribute('aria-pressed', String(b.dataset.c === now));
      this.root.querySelector('.c3-cols label')?.classList.toggle('on', own);
    }
    panel(open) {
      this.panelOpen = !!open;
      const P = this.$('.s3d-set'), W = this.W;
      this.setBtn.setAttribute('aria-expanded', String(this.panelOpen));
      if (open) {
        P.textContent = ''; P.setAttribute('aria-label', W.settings);
        const group = (title, key, list, note) => {
          const d = document.createElement('div'), h = document.createElement('h6'), s = document.createElement('div');
          h.textContent = title; s.className = 's3d-seg'; s.setAttribute('role', 'group'); s.setAttribute('aria-label', title);
          for (const [v, label] of list) { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.dataset.set = key; b.dataset.v = v; b.addEventListener('click', () => this.set({[key]: v})); s.append(b); }
          d.append(h, s);
          if (note) { const n = document.createElement('small'); n.textContent = note; d.append(n); }
          P.append(d);
        };
        const line = (key, label) => { const b = document.createElement('button'), t = document.createElement('span'), k = document.createElement('span'); b.type = 'button'; b.className = 's3d-line'; b.setAttribute('role', 'switch'); b.dataset.set = key; t.textContent = label; k.className = 's3d-tog'; b.append(t, k); b.addEventListener('click', () => this.set({[key]: !this.opt[key]})); P.append(b); };
        group(W.light, 'light', [['studio', W.lightStudio], ['soft', W.lightSoft], ['neon', W.lightNeon]]);
        group(W.sharpness, 'quality', [['normal', W.sharpNormal], ['sharp', W.sharpHigh]], W.sharpNote);
        if (this.car?.room) line('room', W.workshop);
        line('spin', W.spin);
        const off = document.createElement('button'); off.type = 'button'; off.className = 'c3-off'; off.textContent = W.turnOff; off.addEventListener('click', () => this.emit('off')); P.append(off);
        this.marks();
      }
      P.hidden = !open;
      try { document[open ? 'addEventListener' : 'removeEventListener']('pointerdown', this.away, true); } catch { /* no page */ }
    }
    set(x) {
      const was = this.opt, now = this.opt = Object.assign({}, was);
      for (const k of Object.keys(CHOICES)) if (CHOICES[k].includes(x[k])) now[k] = x[k];
      for (const k of ['room', 'spin']) if (typeof x[k] === 'boolean') now[k] = x[k];
      keep(now);
      this.marks();
      const v = this.v;
      if (!v || this.disposed) return now;
      if (now.light !== was.light) { v.hall(now.light); v.floorDraw(); v.run(); }
      if (now.spin !== was.spin) v.setSpin(now.spin);
      if (now.room !== was.room) void v.roomOn(now.room, this.car?.room).then(ok => { if (!ok && now.room && !this.disposed) this.note([]); });
      if (now.quality !== was.quality) { this.noSharp.clear(); v.setQuality(now.quality === 'sharp' ? 'hd' : 'web'); if (this.look) void this.show(this.look); }
      return now;
    }
    bigMark() {
      const b = this.bigBtn, W = this.W, on = !!this.isBig;
      b.innerHTML = (on ? ICONS.close : ICONS.big) + '<b></b>';
      b.querySelector('b').textContent = on ? W.bigClose : W.big;
      b.setAttribute('aria-label', on ? W.bigCloseTip : W.carBigTip); b.title = on ? W.bigCloseTip : W.carBigTip;
    }
    // the stage over the whole window and back (a modal <dialog>, as the Outfit studio's big view)
    big(on) {
      on = !!on;
      if (on === !!this.isBig || (on && (this.disposed || this.failed || !this.bigBtn))) return;
      const was = this.dlg;
      if (on) {
        const d = document.createElement('dialog');
        d.className = 's3d-full'; d.setAttribute('aria-label', this.W.carBigTip);
        d.addEventListener('close', () => { if (this.dlg === d) this.big(false); });
        d.addEventListener('cancel', e => { if (this.dlg !== d) return; e.preventDefault(); this.big(false); });
        d.addEventListener('wheel', e => { if (!e.target?.closest?.('.s3d-set,.c3-cols')) e.preventDefault(); }, {passive: false});
        (document.body || document.documentElement).append(d);
        d.append(this.root);
        this.dlg = d; this.isBig = true;
        try { d.showModal(); } catch { this.dlg = null; this.isBig = false; this.el.append(this.root); d.remove(); return; }
      } else {
        this.dlg = null; this.isBig = false;
        if (this.root.parentNode !== this.el) this.el.append(this.root);
        if (was) { try { if (was.open) was.close(); } catch { /* closed already */ } was.remove(); }
      }
      this.root.classList.toggle('is-big', on);
      this.bigMark();
      if (!this.disposed) { try { this.bigBtn.focus({preventScroll: true}); } catch { /* fine without */ } }
      if (this.v) { this.v.resize(); this.sized(); this.v.run(); }
    }
    key(e) {
      if (e.key === 'Escape' && this.panelOpen) { this.panel(false); this.setBtn.focus?.(); e.preventDefault(); e.stopPropagation(); return; }
      if (e.key === 'Escape' && this.isBig) { this.big(false); e.preventDefault(); e.stopPropagation(); return; }
      if (!this.v || !this.shown || e.altKey || e.ctrlKey || e.metaKey || e.target?.closest?.('.s3d-set,.c3-cols')) return;
      const k = e.key;
      if (/^[1-6]$/.test(k)) { this.view(VIEWS[Number(k) - 1]); e.preventDefault(); return; }
      if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '=', '-', '_'].includes(k)) return;
      e.preventDefault();
      this.v.tween = null; this.pressed('');
      if (k === 'ArrowLeft' || k === 'ArrowRight') this.v.rotate(k === 'ArrowLeft' ? -0.2 : 0.2);
      else if (k === 'ArrowUp' || k === 'ArrowDown') this.v.rotate(0, k === 'ArrowUp' ? 0.12 : -0.12);
      else this.v.zoom(k === '+' || k === '=' ? 0.88 : 1.14);
      this.v.run();
    }
    dispose() {
      this.disposed = true; this.seq++;
      this.ctl?.abort();
      clearTimeout(this.slowT); clearTimeout(this.reT);
      if (this.panelOpen) this.panel(false);
      if (this.isBig) { try { this.big(false); } catch { /* the rest goes all the same */ } }
      this.ro?.disconnect();
      try { this.v?.dispose(); } catch { /* gone */ }
      this.v = null;
      this.root.remove();
    }
  }

  // ---- the Car Studio's page (ui/app.js studioView): one stage, in an element of its own that goes into each new drawing
  const P = {stage: null, el: null, car: '', key: '', tab: '', slot: '', pick: null, none: new Set(), down: false, idle: 0, h: null};
  // a paired phone has no 3D: the engine gives the models to this PC only (engine/stage3d.py local_caller)
  const has3d = () => !!T() && typeof S3().choice === 'function' && !document.documentElement?.classList?.contains?.('phone');
  // the switch is the Outfit studio's too, whose text once spoke of clothes only: a user's cars wait for the click here, under
  // the text that names cars
  const ASKED = 'astra.car3d.ok';
  let asked = false;
  const agreed = () => { try { return asked || localStorage.getItem(ASKED) === '1'; } catch { return asked; } };
  const chosen = h => { const c = S3().choice(); return (c === true && (h.owner === true || agreed())) || (c == null && h.owner === true); };
  const on = h => !!h && has3d() && chosen(h) && !P.none.has(h.id) && !P.down;
  function html(h) {
    if (!h || !has3d()) return '';
    if (on(h)) return '<div class="c3-host" id="c3-host"></div>';
    const W = words(h.lang), btn = label => `<button type="button" class="btn primary small-btn" id="c3-on" data-action="car3dOn">${h.esc(label)}</button>`;
    if (chosen(h)) return `<div class="c3-line" role="status"><small>${h.esc(P.none.has(h.id) ? W.noModel : W.failed)}</small>${P.none.has(h.id) ? '' : btn(W.retry)}</div>`;
    return `<div class="c3-line">${btn(W.show)}<small>${h.esc(W.askNote)}</small></div>`;
  }
  function drop() {
    try { P.stage?.dispose(); } catch { /* gone */ }
    Object.assign(P, {stage: null, el: null, car: '', key: '', tab: '', slot: '', pick: null, h: null});
    // the shapes stay for a moment: the next car is often the same one
    clearTimeout(P.idle);
    P.idle = setTimeout(() => { if (!P.stage) window.Car3D.forget(); }, 120000);
  }
  // what the last click changed: {part: the one part that was picked ('' when one was taken back), whole: several at once (a
  // code, Surprise me, Reset), so the camera shows the whole car}
  function newPick(was, now) {
    if (!was) return {part: '', whole: false};
    const a = Object.assign({'': was.r, '-': was.l}, was.m), b = Object.assign({'': now.r, '-': now.l}, now.m);
    const changed = [...new Set([...Object.keys(a), ...Object.keys(b)])].filter(k => (a[k] || '') !== (b[k] || ''));
    const whole = changed.length > 1 || (was.x || '') !== (now.x || '');
    return {part: whole || !changed.length ? '' : b[changed[0]] || '', whole};
  }
  // the paint jobs that can be seen on the car wear a small "3D" in the list: most of the game's paint jobs have no file
  function badges() {
    const car = P.stage && P.stage.car, G = P.stage && P.stage.m && P.stage.m.G, box = P.el && P.el.closest('.studio');
    if (!car || !G || !box) return;
    const no = words(P.h && P.h.lang).no3d;
    for (const b of box.querySelectorAll('.st-paint[data-h]')) {
      const job = HEX.test(b.dataset.h) && b.dataset.h !== NONE, has = job && G.hasModel(car.v, b.dataset.h);
      b.classList.toggle('in3d', has);
      const sw = b.querySelector('.st-swatch');
      if (sw && job && !has) sw.dataset.no3d = no; else if (sw) delete sw.dataset.no3d;
    }
  }
  // where to look for a group of parts, and for one place of the car (its name in our list: 'bumper_r', 'Roof', 'steering' ...)
  const TABS = {rims: 'wheels', interior: 'inside', plate: 'back', ride: 'side'};
  const PLACES = [[/^suspension|caliper$/i, 'side'], [/seat|interior|steering|stitching|shift|gauge|doorcard|rollcage|roll cage|dash|plaque|stitch|scanner/i, 'inside'], [/^(rims?|tyres?|wheels?|brake|calipers?)(_|$| (?!arch))|wheel_brake/i, 'wheels'],
    [/spoiler|exhaust|exh_tips|diffuser|bumper_r|_rear|rear|trunk|boot|tail|drag.?chute|wheelie|bedliner|towing$|plate/i, 'back'], [/skirt|doors|side.?step|arch|mirror|window|wing_[lr]|mudflap/i, 'side']];
  const placeView = name => (PLACES.find(([re]) => re.test(name)) || [0, 'front'])[1];
  function after(root, h) {
    const host = h && on(h) ? root?.querySelector?.('#c3-host') : null;
    if (!host) { if (P.stage) drop(); return; }
    P.h = h;
    if (!P.stage) {
      clearTimeout(P.idle);
      if (S3().choice() == null) S3().setEnabled(true);                // on from the start here: kept like a click
      P.el = document.createElement('div');
      P.el.className = 'c3-stage';
      host.append(P.el);
      const st = P.stage = new Stage(P.el, {lang: h.lang});
      st.on('failed', d => { if (P.stage !== st) return; const at = P.h; if (d.reason === 'none' || d.reason === 'missing') P.none.add(at.id); else P.down = true; drop(); at.render(); });
      st.on('off', () => { if (P.stage !== st) return; const at = P.h; S3().setEnabled(false); drop(); at.render(); });
      st.on('colour', d => P.h && P.h.setColour(d.colour));
      st.on('ready', () => { if (P.stage === st) badges(); });
    }
    if (P.el.parentNode !== host) host.append(P.el);
    const car = h.id + '|' + h.own, pick = {x: h.pick.x || '', r: h.pick.r || '', l: h.pick.l || '', m: Object.assign({}, h.pick.m)}, same = P.car === car;
    const key = JSON.stringify([car, pick, h.rims ? 1 : 0]);
    if (key !== P.key) {
      const last = newPick(same ? P.pick : null, pick);
      Object.assign(P, {key, car, pick});
      void P.stage.show({id: h.id, kind: h.cls, words: h.words, pick, rims: h.rims, now: h.now, finish: h.finish, ride: h.ride, colour: h.colour, fixed: h.fixed, focus: last.part, whole: last.whole, names: h.names, place: h.place});
    }
    // another group of parts, or one place opened: the camera goes there
    const tab = h.tab, slot = h.slot || '';
    if (!same) Object.assign(P, {tab, slot});
    else if (slot !== P.slot || tab !== P.tab) {
      const was = P.stage.viewName;
      if (slot) P.stage.view(placeView(slot));
      else if (tab !== P.tab) { if (TABS[tab]) P.stage.view(TABS[tab]); else if (was !== 'front' && was !== 'side' && was !== 'top') P.stage.view('front'); }
      Object.assign(P, {tab, slot});
    }
    badges();
  }
  function action(name, el, h) {
    if (name !== 'car3dOn') return false;
    P.down = false; P.none.clear();
    S3()?.setEnabled?.(true);
    asked = true;
    try { localStorage.setItem(ASKED, '1'); } catch { /* this page only */ }
    h?.render();
    return true;
  }

  window.Car3D = {words, plan, filesFor, finishOf, rideOf, modules, carOf, donorOf, settings, on, has3d, html, after, action, placeView, newPick, _page: P, _show: Stage.prototype.show,
    mount(el, opts) { return new Stage(el, opts); },
    // the Stance card (ui/car-stance.js): its picks on the car at once while a slider moves, and how far the body can go down (cm)
    stance(stage, now, factory) { const v = stage && stage.v; if (!v || !v.vehicle || !window.CarStance) return false; v.stance(window.CarStance.amounts(now, factory)); v.measure(); v.floorDraw(); if (v.renderer && v.renderer.shadowMap.enabled) v.renderer.shadowMap.needsUpdate = true; v.render(); return true; },
    groundGap(stage, hash) { const g = stage && stage.v && stage.v.gap; return g > 0 && (!hash || stage.carNow === hash) && stage.v.carId && String(stage.v.carId).startsWith(stage.carNow) ? Math.round(g * 100) : null; },
    forget() { cars.clear(); donors.clear(); if (MODS) MODS.then(m => m.Room.forget(), () => {}); }};
})();
