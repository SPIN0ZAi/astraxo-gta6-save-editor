'use strict';
// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// Astra XO (JazzBuzz), 2026-12-16. Part of the GTA VI Save Editor (GPL-3.0, see NOTICE.md). Based on Save Garage by NotHGM:
// the rim size names (cmn_statmod_rim_size_increase_NN) and the handling heights ("Lower 0.05", fSuspensionRaise) are from
// Save Garage's data (engine/garage.py, tools/gen_studiohandling.py; the handling idea by expcodes); this card is new.
//
// The Car Editor's Stance card (Trial; the owner: "a slider ... you can make the car go high, up or down. We can lower the car
// on the ground"). What each stance word does is read from its own name: a word is joaat("cmn_statmod_<place>_<lower|raise|
// increase|decrease>_<NN>") (tools/stance_data.py, engine/neon/stance.json). Height: 1 step = 1 cm, proven by the game's
// handling data for the words in PROVEN. Wheel steps: the game's amount is not known; the 3D view draws them with ASSUMED and
// says "not checked in the game". Rim size "Sizing: N" = 7 + the step (its place in the shop list, not inches).
//
// API (no global state): CarStance.html(ctx) and CarStance.wire(root, ctx). ctx = {car: {hash, name, kind}, words: {place:
// [own words]}, factory: {place: word}, now: {place: word}, set(place, word) ('' = back to factory), preview?(place, word)
// (while dragging, for the 3D view), mayNot?(word) (why a word of another car may not go on, or ''), gap?: cm between the
// lowest body point and the ground (Car3D), lang?: 'en' ..}. CarStance.amounts(now, factory) gives the 3D view what to draw.
(function () {
  function joaat(s) {
    let h = 0;
    for (const c of new TextEncoder().encode(String(s).toLowerCase())) { h = (h + c) >>> 0; h = (h + (h << 10)) >>> 0; h = (h ^ (h >>> 6)) >>> 0; }
    h = (h + (h << 3)) >>> 0; h = (h ^ (h >>> 11)) >>> 0; return (h + (h << 15)) >>> 0;
  }
  const hex = n => (n >>> 0).toString(16).padStart(8, '0');
  const KINDS = ['size', 'rim_size', 'width', 'spacing', 'camber', 'rim_offset'];
  const PLACES = ['suspension', 'suspension_front', 'suspension_rear', ...KINDS.flatMap(k => ['', '_front', '_rear'].map(a => 'wheel_' + k + a))];
  // the words whose height the game's handling data gives ("Lower 0.05"): 1 step = 1 cm is proven for them
  const PROVEN = new Set('01e6ad410572ec750944b4cd0fb100f1103049d41732d1ad17e3914e1ae61ffd1bf8da35203b4013204d6a0e270fb8502754539d28eb751e2aa636d32e337eaa31c205c733513931355b942e3606166737106dbd3ab998ba3cd35b354271d8de45f7ed764bef977b4c773c354efcff88502a439b513e0ddc51ef8e1357fdba73597180f75a0338fa5a7a34905aa020a05aac579b5afc18da5c9124765d36de105e2790355f0091fb602d2a8e6a52d3b96a7e78436bf6e3896d067daf6d6a8447707a34da7097352873b70ab4756154f67b444a827c2c21ca7efde95b85048f0085658fbe8602af4b87d10eb58d21ee3d8fb548dc92a38f7e93642bbf960c977896b2ac789e9e4c8da0dd2bf1a43dc78ea49b3495a4beac5ea66ea0d6a78cd40caa2fded6ae72c718b6a20f91b7e8db30bb4905e6bcb963a5c17465c9c418738fc725b7bcd1793dc2d32f48abd58a3a68da9cdeaaddff275cdf853ea8e0bac66be4605870e46beb24e777de43e85b7a27e9de354ced21c475ee3c3f60ee496188f1c5f2dff4554a3af5a5d6a5f7d65294f865130efa1183d2'.match(/.{8}/g));
  // what one wheel step is drawn with. The game's amount per word is in its fitment records, which we do not have. expcodes'
  // fork of Save Garage (ui/app.js, "THE GAME'S OWN WHEEL NUMBERS") reads those records: their numbers are metres or radians
  // added to the car's own ("Camber · 0.03", "Tyre width · 0.03"), and wheel_size is the tyre's radius. With the height
  // words (lower_05 = 0.05 m) that makes 1 step = 0.01 likely, not proven: radius, width, spacing, offset 1 cm, camber
  // 0.01 rad. The rim size is the rim as a share of the tyre: drawn as 1 % of the tyre per step (a guess, so said)
  const ASSUMED = {size: 0.01, rim_size: 0.01, width: 0.01, spacing: 0.01, camber: 0.01, rim_offset: 0.01};
  const UNIT = {size: ['1', 'u_cmRadius'], rim_size: ['1', 'u_pctTyre'], width: ['1', 'u_cm'], spacing: ['1', 'u_cm'], camber: ['0.57', 'u_deg'], rim_offset: ['1', 'u_cm']};
  // the stance words of the game (engine/neon/stance.json steps; a test checks they are the same)
  const REAL = new Set('01058a0401a0029e01e6ad410572ec75069598c407ebdfb6081e1ab5088a841d0944b4cd099bf61f0f980df80fb100f10fecef13103049d412b9085912cf46aa1732d1ad17dd206117e3914e1975123919d7be281a8104d41ae61ffd1b70dccf1bf8da351c0387811c80385e1dc5eed71fad9e5e1fcbc1c6203b4013204d6a0e2067135123094527232151db24fe64cb25ef9e6e261a9a5826324684263d836e270fb8502754539d283708f928eb751e2aa636d32d7d91fa2e337eaa2e3edbdb30f7ca2931c205c733224fee335139313356e64f3459b82d355b942e35e8f0c63606166736093a2736d8f82a37106dbd3848278338557c433923f4723ab998ba3b64a1243cd35b353ecc34974184558b4271d8de447d8b29452e252245f7ed7649914a154b6c956f4b9685f44bef977b4c773c354e3e15214efcff884fa56d6d502a439b502df2ea50caf167513e0ddc51a7029851ef8e1351f996f652a0f7c453f75b3d541d7c3557fdba73597180f75a0338fa5a7a34905aa020a05aac579b5abd88095afc18da5be2eeb85c9124765d36de105d4808b65db347025df8d6b75e2790355f0091fb602d2a8e633f15f7638896e26440f2dc648f539a65596cf5673638156a52d3b96a7e78436b2024666bf1b3da6bf6e3896d067daf6d6a84476dd879c26f4bacb96fcafa5b707a34da70895fa870973528720d736c73b70ab4756154f67675f76776cf98057955c0d179644556797b916479f3dd907a3e8f427b444a827c2c21ca7cfc481a7d1bd9817d32f8fb7efde95b7f8f4e9781b0f2288284384a828d90b68344f0328436fb7085048f0085658fbe8589da198602af4b879ee1cb87d10eb589143c8e89c9630b8b0e94b18b6535378bd065c28c12b92f8d21ee3d8e76c7538ef97d3c8fb548dc91fbc50d92a38f7e93642bbf938009e194ca445995bd798e96084a7d960c977896b2ac789836bc08991c346599aa01759af2952e9bee07589bf86b3a9e9e4c8da0dd2bf1a40b962aa43dc78ea49b3495a4beac5ea588c9a6a66ea0d6a78cd40ca79069e5a7caee02a8d86101a904d169aa2fded6abf42764acc57803ad145442addf454eae01f3f1ae72c718b12b006ab20cc6fab2993345b3faba82b4b9c8bcb5988c46b5c195e8b61c6acdb6a20f91b7e8db30bae3c59bbaf0805bbb4905e6bcb963a5c0e04fd3c17465c9c209ae78c25ab7fec418738fc58a5a90c5ab96f1c5d6f358c6756c33c725b7bccc31e837cc46be7ccdaf25d8cef6ec00d1793dc2d31fd988d32f48abd4cb3530d58a3a68d590aa80d750fe1dd7f30f36d9255cafda9cdeaadaaa5020dc839befdcbf0794ddff275cde31dd23de9bf080deefe3cedf853ea8df8d5d2edf8e8ef0e0bac66be0f0ec50e2d213c8e35e7121e37716cde3b226b4e4605870e46beb24e5a62741e6ba1cefe777de43e7aa82a1e85b7a27e8b5738ee9de354ceb9aa54bed21c475ee3c3f60ee496188ef6dea75f0a1ff57f0a5b11ef12aeccff1c5f2dff4554a3af5614b12f5a5d6a5f5a93b31f748095ff7d65294f7fdef5af865130ef8d7a4fbf96c40eefa1183d2fdf15b32fe6f8534fed69bc0'.match(/.{8}/g));
  // word -> [place, signed step] for every name of the pattern that is a word of the game (one has no '_' before its number)
  const STEPS = new Map();
  for (const p of PLACES) {
    const subj = p.replace('wheel_rim_', 'rim_'), dirs = p.startsWith('suspension') ? [['lower', -1], ['raise', 1]] : [['decrease', -1], ['increase', 1]];
    for (const [d, s] of dirs) for (let k = 0; k <= 40; k++) for (const sep of ['_', '']) {
      const w = hex(joaat(`cmn_statmod_${subj}_${d}${sep}${String(k).padStart(2, '0')}`));
      if (REAL.has(w) && !STEPS.has(w)) STEPS.set(w, [p, s * k || 0]);
    }
  }
  const stepOf = w => (w && STEPS.get(String(w).toLowerCase())) || null;
  const valueOf = w => { const s = stepOf(w); return s ? s[1] : 0; };
  // the words of a place that can be offered: the car's own, and of other cars those with a known meaning (heights: proven only)
  const offered = p => [...STEPS].filter(([w, [q]]) => q === p && (!p.startsWith('suspension') || PROVEN.has(w))).map(([w]) => w);
  const axleOf = p => (/_front$/.test(p) ? 'front' : /_rear$/.test(p) ? 'rear' : '');

  // ---- what the 3D view draws: {front, rear: {raise (m, absolute), size, rim, width, spacing, offset (m), camber (rad)}}
  // Height is absolute (the game adds fSuspensionRaise to the car's own handling; the 3D files are the car without it).
  // Wheel steps count from the factory word of the same place (the 3D files show the factory wheels).
  function amounts(now, factory) {
    now = now || {}; factory = factory || {};
    const out = {}, notes = new Set();
    for (const a of ['front', 'rear']) {
      const both = valueOf(now.suspension), one = valueOf(now['suspension_' + a]);
      if (now.suspension && now['suspension_' + a]) notes.add('both');
      const x = out[a] = {raise: (both + one) / 100};
      for (const k of KINDS) {
        const p = ['wheel_' + k + '_' + a, 'wheel_' + k].find(q => now[q] || factory[q]) || '';
        const d = p ? valueOf(now[p]) - valueOf(factory[p]) : 0;
        x[k === 'rim_size' ? 'rim' : k === 'rim_offset' ? 'offset' : k] = d * ASSUMED[k];
        if (d) notes.add('assumed');
      }
    }
    return Object.assign(out, {notes: [...notes]});
  }

  // ---- a slider's choices: [{v, w, own, other, factory}] sorted by v; v = cm (height) or steps from factory (wheels)
  function choices(ctx, p, withOthers) {
    const own = new Set(((ctx.words || {})[p] || []).filter(w => stepOf(w) && stepOf(w)[0] === p)), fw = (ctx.factory || {})[p] || '', height = p.startsWith('suspension');
    const fv = height ? valueOf(fw) : 0, base = height ? 0 : valueOf(fw), list = new Map();
    list.set(fv, {v: fv, w: '', own: true, other: false, factory: true});
    const add = (w, mine) => {
      if (w === fw) return;
      const v = valueOf(w) - base;
      if (list.has(v) && (list.get(v).own || !mine)) return;
      list.set(v, {v, w, own: mine, other: !mine, factory: false});
    };
    for (const w of own) add(w, true);
    const now = (ctx.now || {})[p];
    if (now && stepOf(now)) add(now, own.has(now));
    if (withOthers) for (const w of offered(p)) if (!own.has(w) && !(ctx.mayNot && ctx.mayNot(w))) add(w, false);
    return [...list.values()].sort((a, b) => a.v - b.v);
  }
  // the choice nearest to v (a tie goes the way the slider moved: dir +1 / -1)
  function snap(list, v, dir) {
    let best = list[0];
    for (const c of list) { const d = Math.abs(c.v - v), b = Math.abs(best.v - v); if (d < b || (d === b && dir && Math.sign(c.v - best.v) === Math.sign(dir))) best = c; }
    return best;
  }
  const nextOf = (list, cur, dir) => { const i = list.findIndex(c => c.v === cur.v) + dir; return list[Math.max(0, Math.min(list.length - 1, i))]; };
  // "On the ground": the lowest choice that does not go through the ground (gap cm), or the lowest there is
  function ground(list, gap) {
    if (!(gap > 0)) return null;
    const ok = list.filter(c => c.v >= -gap), c = ok.length ? ok[0] : list[0];
    return c && c.v < 0 ? c : null;                 // a list with no lower step has no ground step
  }
  // the body's tilt in 3D for front and rear heights (m) at the axles' z (m): radians about the side axis, + = nose down
  const tilt = (yf, yr, zf, zr) => (zf === zr ? 0 : -Math.atan((yf - yr) / (zf - zr)));

  // ---- words
  const LANG = ctx => { const all = (typeof window !== 'undefined' && window.CARSTANCE_COPY) || {}; return k => ((all[ctx.lang] || {})[k] ?? (all.en || {})[k] ?? k); };
  const fill = (s, v) => String(s).replace(/\{(\w+)\}/g, (m, x) => (x in v ? v[x] : m));
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const DIR = {size: ['smaller', 'bigger'], rim_size: ['smaller', 'bigger'], width: ['narrower', 'wider'], spacing: ['narrower', 'wider'], camber: ['out', 'in'], rim_offset: ['in', 'out']};
  function label(T, p, c) {
    if (p.startsWith('suspension')) return c.v === 0 ? T('noChange') : fill(T(c.v < 0 ? 'cmLower' : 'cmHigher'), {n: Math.abs(c.v)});
    const k = kindOf(p), n = Math.abs(c.v);
    let s = c.v === 0 ? T('factoryStep') : fill(T(n === 1 ? 'step1' : 'stepsN'), {n, dir: T(DIR[k][c.v < 0 ? 0 : 1])});
    if (p === 'wheel_rim_size') { const w = c.w || ''; const st = stepOf(w); if (st) s += ' · ' + fill(T('sizing'), {n: 7 + st[1]}); }
    return s;
  }
  const kindOf = p => p.replace(/^wheel_/, '').replace(/_(front|rear)$/, '');
  function placeText(T, p) {
    if (p === 'suspension') return T('height');
    if (p === 'suspension_front') return T('frontHeight');
    if (p === 'suspension_rear') return T('rearHeight');
    const a = axleOf(p);
    const t = fill(T(a ? a + 'Of' : 'bothOf'), {x: T('k_' + kindOf(p))});
    return t.charAt(0).toUpperCase() + t.slice(1);
  }
  function current(ctx, p, list) {
    const w = (ctx.now || {})[p] || '', fw = (ctx.factory || {})[p] || '';
    return list.find(c => (w && w !== fw ? c.w === w : c.factory)) || list.find(c => c.factory);
  }

  function rowHtml(ctx, T, p, list, extra) {
    const c = current(ctx, p, list), lo = list[0].v, hi = list[list.length - 1].v, height = p.startsWith('suspension');
    const min = height ? lo : -Math.max(1, Math.abs(lo), Math.abs(hi)), max = height ? hi : -min, span = Math.max(1, max - min), at = v => ((v - min) / span * 100).toFixed(2);
    const id = 'cs-' + p, ticks = list.map(x => `<i class="cs-tick${x.other ? ' other' : ''}${x.factory ? ' fac' : ''}" style="left:${at(x.v)}%" title="${esc(x.factory ? T('factory') : x.other ? T('otherStep') : '')}"></i>`).join('');
    const marks = [`<b class="cs-mark fac" style="left:${at(list.find(x => x.factory).v)}%">${esc(T('factory'))}</b>`];
    if (extra && extra.ground) marks.push(`<b class="cs-mark gnd" style="left:${at(extra.ground.v)}%">${esc(T('onGround'))}</b>`);
    return `<div class="cs-row" data-p="${esc(p)}">
      <label class="cs-head" for="${id}"><span>${esc(placeText(T, p))}</span><output aria-live="polite">${esc(label(T, p, c))}${c.other ? ` <em class="cs-other">${esc(T('otherStep'))}</em>` : ''}</output></label>
      <div class="cs-track"><input id="${id}" type="range" min="${min}" max="${max}" step="1" value="${c.v}" aria-valuetext="${esc(label(T, p, c))}">
        <div class="cs-ticks" aria-hidden="true">${ticks}</div><div class="cs-marks" aria-hidden="true">${marks.join('')}</div></div>
      <div class="cs-ctl">${height ? `<input id="cs-${esc(p)}-num" class="cs-num" type="number" inputmode="numeric" min="${lo}" max="${hi}" step="1" value="${c.v}" aria-label="${esc(T('inCm'))}"><span class="cs-unit">cm</span>` : ''}
        ${height && p === 'suspension' ? `<button type="button" id="cs-${esc(p)}-ground" data-cs="ground"${extra && extra.ground ? '' : ' disabled'}>${esc(T('onGround'))}</button>` : ''}
        <button type="button" id="cs-${esc(p)}-factory" data-cs="factory">${esc(T('factory'))}</button>
        <button type="button" id="cs-${esc(p)}-top" data-cs="${height ? 'highest' : 'max'}">${esc(T(height ? 'highest' : 'most'))}</button></div>
      ${extra && extra.note ? `<p class="cs-note">${esc(extra.note)}</p>` : ''}
    </div>`;
  }

  function rows(ctx, others) {
    const T = LANG(ctx), out = [];
    const kind = (ctx.car && ctx.car.kind) || '', own = p => ((ctx.words || {})[p] || []).some(w => stepOf(w) && stepOf(w)[0] === p) || !!stepOf((ctx.now || {})[p]) || !!stepOf((ctx.factory || {})[p]);
    for (const p of PLACES) {
      if (!own(p) && !others) continue;
      const list = choices(ctx, p, others);
      if (list.length < 2) continue;
      const extra = {};
      if (p === 'suspension') {
        extra.ground = ground(list, ctx.gap);
        extra.note = !(ctx.gap > 0) ? T('noGround') : !extra.ground ? T('noLower') : extra.ground && extra.ground.v > -ctx.gap ? fill(T('groundFar'), {n: Math.round(ctx.gap), m: Math.abs(extra.ground.v)}) : fill(T('groundAt'), {n: Math.round(ctx.gap)});
      } else if (!p.startsWith('suspension')) {
        const u = UNIT[kindOf(p)];
        extra.note = fill(T('assumed'), {n: u[0] + (u[1] === 'u_deg' ? '' : ' ') + T(u[1])});
      }
      out.push({p, list, extra});
    }
    return {T, out, kind};
  }

  function html(ctx) {
    const others = !!(ctx && ctx.others);
    if (!rows(ctx || {}, true).out.length && !rows(ctx || {}, false).out.length) return '';
    const {T, out} = rows(ctx || {}, others), h = out.filter(r => r.p.startsWith('suspension')), w = out.filter(r => !r.p.startsWith('suspension'));
    const body = [
      h.length ? h.map(r => rowHtml(ctx, T, r.p, r.list, r.extra)).join('') : `<p class="cs-note">${esc(T(!others ? 'noHeight' : w.length ? 'noHeightAll' : 'noneKnown'))}</p>`,
      h.length ? `<p class="cs-note">${esc(T('heightProof'))}</p>` : '',
      h.some(r => r.p !== 'suspension') ? `<p class="cs-note">${esc(T('tiltNote'))}</p>` : '',
      w.length ? `<h4>${esc(T('wheels'))}</h4>${w.map(r => rowHtml(ctx, T, r.p, r.list, r.extra)).join('')}` : '',
      `<label class="cs-check"><input type="checkbox" id="cs-others" data-cs="others"${others ? ' checked' : ''}> ${esc(T('showOthers'))}</label>`,
      others ? `<p class="cs-note">${esc(T('otherNote'))}</p>` : ''];
    return `<section class="cs" data-cs-card aria-label="${esc(T('title'))}"><h3>${esc(T('title'))} <i class="trial-chip">${esc(T('trial'))}</i></h3>${body.join('')}</section>${STYLE}`;
  }

  // the card's events; ctx.others is the "other cars' steps" switch (the card is drawn again with it)
  function wire(root, ctx) {
    const card = root.querySelector('[data-cs-card]') || root;
    card.__cs = 1;
    let down = false;
    card.addEventListener('pointerdown', () => { down = true; });
    for (const ev of ['pointerup', 'pointercancel']) card.ownerDocument.addEventListener(ev, () => { down = false; });
    const redraw = () => {
      const at = card.parentNode; if (!at) return;
      const a = card.ownerDocument.activeElement, id = a && card.contains(a) ? a.id : '';
      const tmp = card.ownerDocument.createElement('div'); tmp.innerHTML = html(ctx);
      if (!tmp.firstElementChild) return;
      at.replaceChild(tmp.firstElementChild, card); wire(root, ctx);
      const back = id && card.ownerDocument.getElementById(id); if (back) back.focus({preventScroll: true});
    };
    // a pick the page does not keep (too many parts): the old step comes back on the slider and in 3D
    const sets = (p, c, show, old) => {
      const was = (ctx.now ||= {})[p];
      ctx.now[p] = c.w || (ctx.factory || {})[p] || '';
      if (ctx.set(p, c.w) === false) { ctx.now[p] = was; if (old && show) show(old, true); }
    };
    for (const row of card.querySelectorAll('.cs-row')) {
      const p = row.dataset.p, list = choices(ctx, p, !!ctx.others), range = row.querySelector('input[type=range]'), num = row.querySelector('.cs-num'), out = row.querySelector('output'), T = LANG(ctx);
      let was = Number(range.value);
      const show = (c, live) => {
        range.value = c.v; if (num) num.value = c.v; was = c.v;
        const text = label(T, p, c);
        out.innerHTML = esc(text) + (c.other ? ` <em class="cs-other">${esc(T('otherStep'))}</em>` : '');
        range.setAttribute('aria-valuetext', text);
        if (live && ctx.preview) ctx.preview(p, c.w);
      };
      range.addEventListener('input', () => { const v = Number(range.value); show(snap(list, v, Math.sign(v - was)), true); });
      const before = () => current(ctx, p, list);
      range.addEventListener('pointerdown', () => { range.__old = before(); });
      range.addEventListener('change', () => { const c = snap(list, Number(range.value)); show(c); sets(p, c, show, range.__old || before()); range.__old = null; });
      range.addEventListener('keydown', e => {
        const c = snap(list, Number(range.value)), k = e.key, step = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 5, PageDown: -5}[k];
        let to = null;
        if (step) { to = c; for (let i = 0; i < Math.abs(step); i++) to = nextOf(list, to, Math.sign(step)); } else if (k === 'Home') to = list[0]; else if (k === 'End') to = list[list.length - 1];
        if (!to) return;
        e.preventDefault();
        if (to.v !== c.v) { const old = before(); show(to, true); sets(p, to, show, old); }
      });
      if (num) num.addEventListener('change', () => {
        const t = String(num.value).trim(), old = before();
        if (t === '' || !Number.isFinite(Number(t))) { num.value = old.v; return; }     // empty or no number: nothing changes
        const c = snap(list, Number(t)); show(c, true); sets(p, c, show, old);
      });
      for (const b of row.querySelectorAll('button[data-cs]')) b.addEventListener('click', () => {
        const k = b.dataset.cs, c = k === 'ground' ? ground(list, ctx.gap) : k === 'factory' ? list.find(x => x.factory) : list[list.length - 1];
        if (c) { const old = before(); show(c, true); sets(p, c, show, old); }
      });
    }
    // the ground is measured when the 3D car is there: the card is drawn again once it is (ctx.gap may be a getter)
    if (!(ctx.gap > 0) && 'gap' in ctx) { let n = 0; const t = setInterval(() => { if (!card.isConnected || ++n > 40) return clearInterval(t); if (ctx.gap > 0 && !down) { clearInterval(t); redraw(); } }, 1000); }
    const o = card.querySelector('[data-cs=others]');
    if (o) o.addEventListener('change', () => { ctx.others = o.checked; redraw(); });
  }

  const STYLE = `<style>
.cs{margin:8px 0 12px;padding:12px 12px 6px;border:1px solid var(--line,rgba(255,255,255,.12));border-radius:14px;background:var(--tile,rgba(255,255,255,.04))}
.cs h3{margin:0 0 8px;font-size:15px}.cs h4{margin:12px 0 6px;font-size:13px;color:var(--muted,#aab)}
.cs-row{margin:0 0 12px}.cs-head{display:flex;justify-content:space-between;gap:8px;font-size:14px;font-weight:700}.cs-head output{font-weight:400;color:var(--muted,#aab);text-align:right}
.cs-other{font-style:normal;font-size:11px;color:#FFC48A}
.cs-track{position:relative;padding:4px 0 18px}.cs-track input[type=range]{width:100%;height:32px;margin:0;accent-color:#ff8a55;touch-action:pan-y;cursor:pointer}
.cs-ticks{position:absolute;left:10px;right:10px;top:31px;height:6px;pointer-events:none}.cs-tick{position:absolute;width:2px;height:6px;margin-left:-1px;background:var(--muted,#99a);opacity:.7}
.cs-tick.other{background:#FFC48A}.cs-tick.fac{background:#7DE8B5;height:9px;opacity:1}
.cs-marks{position:absolute;left:10px;right:10px;top:38px;height:14px;pointer-events:none}.cs-mark{position:absolute;transform:translateX(-50%);font-size:10.5px;font-weight:600;white-space:nowrap;color:#7DE8B5}.cs-mark.gnd{color:#FFC48A;top:0}
.cs-ctl{display:flex;flex-wrap:wrap;align-items:center;gap:6px}.cs-ctl button{min-height:36px;padding:6px 11px;border:1px solid var(--line,rgba(255,255,255,.18));border-radius:10px;background:var(--tile-2,rgba(255,255,255,.07));color:inherit;font:inherit;font-size:13px;cursor:pointer}
.cs-ctl button:disabled{opacity:.45;cursor:default}.cs-ctl button:focus-visible,.cs-track input:focus-visible,.cs-num:focus-visible{outline:2px solid #ff8a55;outline-offset:2px}
.cs-num{width:72px;min-height:36px;padding:4px 8px;border:1px solid var(--line,rgba(255,255,255,.18));border-radius:10px;background:var(--field,rgba(0,0,0,.25));color:inherit;font:inherit}.cs-unit{font-size:13px;color:var(--muted,#aab)}
.cs-note{margin:4px 0 8px;color:var(--muted,#aab);font-size:12.5px;line-height:1.45}.cs-check{display:flex;align-items:center;gap:8px;min-height:36px;font-size:13px;cursor:pointer}
@media (max-width:480px){.cs{padding:10px 9px 4px}.cs-ctl button{flex:1 1 auto}}
</style>`;

  const API = {REAL, rows: (ctx, others) => rows(ctx, others).out.map(r => r.p), html, wire, amounts, choices, snap, ground, tilt, stepOf, valueOf, joaat, STEPS, PROVEN, PLACES, ASSUMED, label: (p, c, lang) => label(LANG({lang}), p, c)};
  if (typeof window !== 'undefined') window.CarStance = API;
  if (typeof module !== 'undefined' && module.exports) module.exports = API;
})();
