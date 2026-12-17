'use strict';
// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// Wraps & stickers (Trial, 2026-12-16). Astra XO, GPL-3.0. The Car Editor's panel for everything painted or stuck on a car: body
// colours, the paint type, wraps (place livery), paint designs (place 46268fee), company writing (place 080c1e2a), stickers,
// badges and signs. Every one is a part word of the car record, as the game stores it (engine/wraps.py); the save holds no free
// text or picture of its own on a car except the 8 plate characters. Data: engine/neon/wraps.json (tools/make_wraps.py).
//
// API (window.CarWraps), no state of its own outside the element it draws:
//   html(ctx)        the panel as text, to put anywhere (the lead puts it at the top of the Car Editor's Paint tab)
//   wire(root, ctx)  makes it work inside root (the element html() went into); returns {refresh(), dispose()}
//   fetch(model, more)  Promise of the /api/wraps answer for a model (8 hex); nothing is kept
//   _test            the pure parts (ui/selftest)
// ctx: {car: {model, name}, data: the /api/wraps answer, now: {place: word} the car as saved, chosen: {place: word} the picks
//   ('00000000' = none), finish: the picked paint type (8 hex) or '', finishNow: the car's own, set(place, word|null) a pick
//   (null = back to the car as saved; place 'finish' = the paint type), shot(place, word) optional: Promise of a picture url of
//   the car with that word from our own 3D view, cache: optional Map kept by the host for the session, lang}
(function () {
  if (window.CarWraps) return;
  const HEX = /^[0-9a-f]{8}$/, NONE = '00000000', PAGE = 48;
  const GROUPS = ['color', 'type', 'wrap', 'design', 'writing', 'sticker', 'badge'];
  const KINDS = ['Racing', 'Camo', 'Flames', 'Stripes', 'Company', 'Art', 'Plain', 'Other'];
  const PLACE_WORD = {livery: 'Wrap', livery_roof: 'Roof wrap', '46268fee': 'Design', '080c1e2a': 'Writing', paint1_colour: 'Color', paint2_colour: 'Color',
    paint3_colour: 'Color', manufacturer_paint: 'Color', badges: 'Badge', badges_sticker: 'Badge sticker', sign_mesh: 'Sign'};
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const fill = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (o && k in o ? o[k] : m));
  const tr = (ctx, k, o) => { const all = window.CARWRAPS_COPY || {}, s = ((all[ctx && ctx.lang] || {})[k]) ?? ((all.en || {})[k]) ?? k; return o ? fill(s, o) : s; };

  // ---- the pure parts
  // rows of a place: [{w, name, src, kind, sw, d3, seen, other}], the car's own first, then (when asked) other cars'
  function rows(pl, withOther) {
    const mk = other => r => ({w: r[0], name: r[1] || '', src: r[2] || '', kind: r[3] || 'Other', sw: r[4] || '', d3: !!r[5], seen: r[6] || 0, other});
    return (pl[3] || []).map(mk(false)).concat(withOther ? (pl[4] || []).map(mk(true)) : []);
  }
  // the name shown: the game's, the code name's, ours, or "<Wrap> <n>" (its number in the car's own list) for a word with none
  function label(ctx, place, r, i) { const k = PLACE_WORD[place] || 'Sticker'; return r.name || tr(ctx, 'unnamed', {place: tr(ctx, 'w_' + k.replace(/ /g, '_')) || k, n: i + 1}); }
  const placeLabel = (ctx, p) => { const t = tr(ctx, 'p_' + p[0]); return t === 'p_' + p[0] ? p[2] : t; };
  // the list a place offers: its rows the host does not refuse (ctx.mayNot), with the word on the car first when no list names it
  // (a shared shop livery, Save Garage LOOSE: shown as what is on the car, never as a second active one). index: the numbers of
  // unnamed words, counted in the car's own list without that row
  function listOf(ctx, S, pl) {
    const ok = r => typeof ctx.mayNot !== 'function' || !ctx.mayNot(r.w);
    const list = rows(pl, S.other).filter(ok), own = rows(pl, false).filter(ok), index = new Map(own.map((r, i) => [r.w, i]));
    const on = (ctx.now || {})[pl[0]];
    if (on && on !== NONE && !list.some(r => r.w === on)) list.unshift({w: on, name: tr(ctx, 'shop'), src: '', kind: 'Other', sw: '', d3: false, seen: 0, other: false});
    return {list, index};
  }
  function filtered(list, kind, q) {
    const s = String(q || '').trim().toLowerCase();
    return list.filter(r => (!kind || r.kind === kind) && (!s || r.name.toLowerCase().includes(s) || r.w.startsWith(s)));
  }
  // the word after (dir 1) or before (dir -1) `cur` in `list`, round; from nothing: the first or the last
  function step(list, cur, dir) {
    if (!list.length) return null;
    const i = list.findIndex(r => r.w === cur);
    return list[i < 0 ? (dir > 0 ? 0 : list.length - 1) : (i + dir + list.length) % list.length].w;
  }
  function places(data) { return (data && data.places || []).filter(p => (p[3] || []).length); }
  function summary(data) {
    const by = {};
    for (const p of places(data)) by[p[1]] = (by[p[1]] || 0) + p[3].length;
    return by;
  }
  const _test = {rows, filtered, step, places, summary, label};

  // ---- the look (one style element, the page's colours)
  function style() {
    if (document.getElementById('cw-style')) return;
    const s = document.createElement('style');
    s.id = 'cw-style';
    s.textContent = `
.cw{--cwa:var(--ce1,#FF5A36);--cwb:var(--ce2,#FFB03D);border:1px solid var(--line-2,rgba(255,255,255,.14));border-radius:16px;padding:14px;margin:0 0 14px;background:var(--tile,rgba(255,255,255,.035));color:var(--ink,#fff)}
.cw-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin-bottom:8px}
.cw-head h3{margin:0;font:800 18px/1.2 var(--font-display,inherit);letter-spacing:.01em}
.cw-has{color:var(--muted,#bbb);font-size:13px;flex:1 1 220px}
.cw-tabs,.cw-sub,.cw-kinds{display:flex;gap:6px;overflow-x:auto;padding:2px 0 6px;scrollbar-width:thin}
.cw button{font:inherit;color:inherit;cursor:pointer}
.cw-tab,.cw-chip{flex:0 0 auto;border:1px solid var(--line-2,rgba(255,255,255,.14));background:var(--tile-2,rgba(255,255,255,.06));border-radius:999px;padding:8px 14px;min-height:40px;font-weight:700;font-size:14px}
.cw-chip{padding:6px 12px;min-height:34px;font-size:13px;font-weight:600}
.cw-tab[aria-pressed=true],.cw-chip[aria-pressed=true]{background:linear-gradient(135deg,var(--cwa),var(--cwb));color:#1b0714;border-color:transparent}
.cw-tab small{opacity:.8;font-weight:600;margin-left:4px}
.cw-flip{display:grid;grid-template-columns:48px 1fr 48px;align-items:center;gap:8px;margin:6px 0 10px;padding:10px;border-radius:14px;background:var(--tile-2,rgba(255,255,255,.06));outline:none}
.cw-flip:focus-visible{box-shadow:0 0 0 2px var(--cwb)}
.cw-arrow{width:48px;height:48px;border-radius:50%;border:1px solid var(--line-3,rgba(255,255,255,.24));background:var(--tile-3,rgba(255,255,255,.09));font-size:22px!important;line-height:1}
.cw-arrow:disabled{opacity:.35;cursor:default}
.cw-cur{text-align:center;min-width:0}
.cw-cur b{display:block;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cw-cur span{color:var(--muted,#bbb);font-size:12.5px}
.cw-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px}
.cw-tools input[type=search]{flex:1 1 160px;min-width:0;min-height:38px;border-radius:10px;border:1px solid var(--line-2,rgba(255,255,255,.14));background:var(--field,rgba(0,0,0,.25));color:inherit;padding:0 12px;font:inherit}
.cw-tools label{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--muted,#bbb);cursor:pointer}
.cw-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.cw-card{position:relative;display:flex;flex-direction:column;text-align:left;border:1px solid var(--line,rgba(255,255,255,.08));border-radius:12px;background:var(--tile,rgba(255,255,255,.035));padding:0;overflow:hidden;min-height:44px}
.cw-card:hover{border-color:var(--line-3,rgba(255,255,255,.24))}
.cw-card:focus-visible{outline:2px solid var(--cwb);outline-offset:2px}
.cw-card[aria-pressed=true]{border-color:var(--cwb);box-shadow:0 0 0 2px var(--cwb) inset}
.cw-pic{aspect-ratio:16/10;display:grid;place-items:center;background:radial-gradient(circle at 50% 35%,rgba(255,255,255,.10),rgba(0,0,0,.25));font-size:28px;color:var(--muted,#bbb)}
.cw-pic img{width:100%;height:100%;object-fit:cover;display:block}
.cw-sw{width:100%;height:100%;border-radius:0}
.cw-txt{padding:8px 10px 10px;display:flex;flex-direction:column;gap:4px}
.cw-txt b{font-size:13.5px;line-height:1.25;word-break:break-word}
.cw-tags{display:flex;flex-wrap:wrap;gap:4px}
.cw-tag{font-size:11px;padding:2px 6px;border-radius:6px;background:var(--tile-3,rgba(255,255,255,.09));color:var(--ink-2,#ddd)}
.cw-tag.on{background:rgba(255,176,61,.18);color:var(--cwb)}
.cw-tag.warn{background:rgba(255,90,54,.16);color:#ffb3a3}
.cw-note{color:var(--muted,#bbb);font-size:12.5px;margin:8px 0 0;line-height:1.4}
.cw-more{margin-top:10px;width:100%;min-height:42px;border-radius:10px;border:1px dashed var(--line-3,rgba(255,255,255,.24));background:none}
.cw-empty{color:var(--muted,#bbb);padding:14px 4px}
@media (max-width:480px){.cw{padding:10px;border-radius:12px}.cw-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.cw-head h3{font-size:16px}.cw-txt b{font-size:12.5px}}
@media (prefers-reduced-motion:reduce){.cw *{transition:none!important}}`;
    document.head.appendChild(s);
  }

  // ---- drawing
  function first(ctx) {
    const by = summary(ctx.data);
    const g = ['wrap', 'design', 'writing', 'sticker', 'badge', 'color'].find(x => by[x]) || (ctx.data && ctx.data.finishes && ctx.data.finishes.length ? 'type' : 'color');
    return {group: g, place: '', kind: '', q: '', other: false, shown: PAGE};
  }
  function inner(ctx, S) {
    const data = ctx.data;
    if (!data || !data.ok) return `<div class="cw-empty">${esc(tr(ctx, data && data.ok === false && data.error ? 'unavailable' : 'none_car'))}${data && data.error && typeof ctx.retry === 'function' ? ` <button type="button" class="cw-chip" data-cw-retry>${esc(tr(ctx, 'again'))}</button>` : ''}</div>`;
    const by = summary(data), all = places(data), fin = data.finishes || [];
    const air = /^(plane|helicopter)$/.test((ctx.car && ctx.car.kind) || '');        // an aircraft keeps its paint type (car_editor AIR)
    // the paint type only where t= can be written (careditor's Finish row: no aircraft, no Pay 'n' Spray row, all three type words);
    // a car with a Pay 'n' Spray row keeps its colour too (engine paint_pns)
    const typeOk = fin.length && !air && ctx.canFinish !== false && !ctx.spray;
    if (ctx.spray) delete by.color;
    const counts = GROUPS.filter(g => g === 'type' ? typeOk : by[g]);
    if (!counts.includes(S.group)) Object.assign(S, {group: counts.find(g => g !== 'color' && g !== 'type') || counts[0] || 'wrap', place: '', kind: ''});
    const has = GROUPS.filter(g => by[g]).map(g => `${by[g]} ${tr(ctx, 'g_' + g).toLowerCase()}`).join(', ');
    let h = `<div class="cw-head"><h3>${esc(tr(ctx, 'title'))} <span class="trial-chip">${esc(tr(ctx, 'trial'))}</span></h3>
      <span class="cw-has">${has ? esc(tr(ctx, 'has', {list: has})) : esc(tr(ctx, 'none_car'))}</span></div>`;
    if (!by.wrap && has) h += `<p class="cw-note">${esc(tr(ctx, 'no_wrap'))}</p>`;
    if (ctx.spray) h += `<p class="cw-note">${esc(tr(ctx, 'spray_note'))}</p>`;
    h += `<div class="cw-tabs" role="toolbar" aria-label="${esc(tr(ctx, 'title'))}">${counts.map(g => `<button type="button" class="cw-tab" data-cw-g="${g}" aria-pressed="${S.group === g}">${esc(tr(ctx, 'g_' + g))}<small>${g === 'type' ? fin.length : by[g]}</small></button>`).join('')}</div>`;
    if (S.group === 'type' && typeOk) return h + typeHtml(ctx, fin);
    const mine = all.filter(p => p[1] === S.group);
    if (!mine.length) return h + `<div class="cw-empty">${esc(tr(ctx, 'nothing'))}</div>`;
    const pl = mine.find(p => p[0] === S.place) || mine[0];
    S.place = pl[0];
    if (mine.length > 1) h += `<div class="cw-sub">${mine.map(p => `<button type="button" class="cw-chip" data-cw-p="${esc(p[0])}" aria-pressed="${p[0] === pl[0]}">${esc(placeLabel(ctx, p))} <small>${p[3].length}</small></button>`).join('')}</div>`;
    return h + placeHtml(ctx, S, pl);
  }
  function pickOf(ctx, place) {
    const c = (ctx.chosen || {})[place];
    return HEX.test(c || '') ? c : (ctx.now || {})[place] || '';
  }
  function placeHtml(ctx, S, pl) {
    const place = pl[0], more = (pl[4] || []).length, {list, index} = listOf(ctx, S, pl);
    const kinds = KINDS.filter(k => list.some(r => r.kind === k));
    if (S.kind && !kinds.includes(S.kind)) S.kind = '';
    const shown = filtered(list, S.kind, S.q), cur = pickOf(ctx, place), now = (ctx.now || {})[place] || '';
    const at = shown.findIndex(r => r.w === cur), curRow = list.find(r => r.w === cur);
    const curName = cur === NONE ? tr(ctx, 'off') : curRow ? label(ctx, place, curRow, index.has(cur) ? index.get(cur) : list.indexOf(curRow)) : tr(ctx, 'as_is');
    let h = `<div class="cw-flip" tabindex="0" data-cw-flip aria-label="${esc(tr(ctx, 'keys'))}">
      <button type="button" class="cw-arrow" data-cw-step="-1" aria-label="${esc(tr(ctx, 'prev'))}"${shown.length ? '' : ' disabled'}>&#8249;</button>
      <div class="cw-cur" aria-live="polite"><b>${esc(curName)}</b><span>${at >= 0 ? esc(tr(ctx, 'count', {i: at + 1, n: shown.length})) : esc(placeLabel(ctx, pl))}</span></div>
      <button type="button" class="cw-arrow" data-cw-step="1" aria-label="${esc(tr(ctx, 'next'))}"${shown.length ? '' : ' disabled'}>&#8250;</button></div>`;
    h += `<div class="cw-tools"><input type="search" data-cw-q value="${esc(S.q)}" placeholder="${esc(tr(ctx, 'search'))}" aria-label="${esc(tr(ctx, 'search'))}">
      ${offChip(ctx, place, cur, now)}
      <button type="button" class="cw-chip" data-cw-back aria-pressed="${!HEX.test((ctx.chosen || {})[place] || '')}">${esc(tr(ctx, 'as_is'))}</button>
      <button type="button" class="cw-chip" data-cw-rnd>${esc(tr(ctx, 'surprise'))}</button>
      ${more ? `<label><input type="checkbox" data-cw-other${S.other ? ' checked' : ''}> ${esc(tr(ctx, place === '46268fee' ? 'other_drop' : 'other', {n: more}))}</label>` : ''}</div>`;
    if (kinds.length > 1) h += `<div class="cw-kinds">${[''].concat(kinds).map(k => `<button type="button" class="cw-chip" data-cw-k="${k}" aria-pressed="${S.kind === k}">${esc(k ? tr(ctx, 'k_' + k) : tr(ctx, 'all'))}</button>`).join('')}</div>`;
    if (!shown.length) h += `<div class="cw-empty">${esc(tr(ctx, 'nothing'))}</div>`;
    else {
      h += `<div class="cw-grid" role="list">${shown.slice(0, S.shown).map(r => card(ctx, place, r, index.has(r.w) ? index.get(r.w) : list.indexOf(r), cur, now)).join('')}</div>`;
      if (shown.length > S.shown) h += `<button type="button" class="cw-more" data-cw-more>${esc(tr(ctx, 'more', {n: shown.length - S.shown}))}</button>`;
    }
    const notes = [tr(ctx, 'keys')];
    if (/colour|manufacturer/.test(place)) notes.push(tr(ctx, 'color_note'));
    if (place === '46268fee' || place === 'livery') notes.push(tr(ctx, 'design_note'));
    if (S.other) notes.push(tr(ctx, place === '46268fee' ? 'drop_warn' : 'other_warn'));
    notes.push(tr(ctx, 'trial_note'));
    return h + notes.map(n => `<p class="cw-note">${esc(n)}</p>`).join('');
  }
  // None takes a word off: a wrap always (l=00000000); another place only where the factory has no word there (d=). Where the
  // factory has one, the chip is "Factory" (back to it), and it is off while the factory's own word is on the car
  function offChip(ctx, place, cur, now) {
    const fac = (ctx.factory || {})[place] || '';
    if (place === 'livery' || !fac) return `<button type="button" class="cw-chip" data-cw-off aria-pressed="${cur === NONE}">${esc(tr(ctx, 'off'))}</button>`;
    const on = (cur || now) === fac;
    return `<button type="button" class="cw-chip" data-cw-fac aria-pressed="${on}"${on ? ' disabled' : ''} title="${esc(tr(ctx, 'factory_tip'))}">${esc(tr(ctx, 'factory_btn'))}</button>`;
  }
  function card(ctx, place, r, i, cur, now) {
    const name = label(ctx, place, r, i), colour = /colour|manufacturer/.test(place);
    const pic = colour && r.sw ? `<span class="cw-sw" style="background:${esc(r.sw)}"></span>`
      : r.sw && place === 'livery' && !r.d3 ? `<span class="cw-sw" style="background:${esc(r.sw)}"></span>`
      : `<span aria-hidden="true">${{Racing: '&#127937;', Camo: '&#127795;', Flames: '&#128293;', Stripes: '&#9776;', Company: '&#127970;', Art: '&#127912;', Plain: '&#9632;'}[r.kind] || '&#10022;'}</span>`;
    const tags = [];
    if (r.w === now) tags.push(`<span class="cw-tag on">${esc(tr(ctx, 'now'))}</span>`);
    if (r.w === cur && r.w !== now) tags.push(`<span class="cw-tag on">${esc(tr(ctx, 'picked'))}</span>`);
    if (r.other) tags.push(`<span class="cw-tag warn" title="${esc(tr(ctx, 'other_warn'))}">${esc(tr(ctx, 'other_tag'))}</span>`);
    if (!r.d3 && !colour) tags.push(`<span class="cw-tag">${esc(tr(ctx, 'not3d'))}</span>`);
    if (r.kind && r.kind !== 'Other' && !colour) tags.push(`<span class="cw-tag">${esc(tr(ctx, 'k_' + r.kind))}</span>`);
    const why = !r.name ? tr(ctx, 'noname') : r.src === 'o' ? tr(ctx, 'ours') : r.src === 'i' ? tr(ctx, 'internal') : '';
    return `<button type="button" class="cw-card" role="listitem" data-cw-w="${r.w}" aria-pressed="${r.w === cur}" title="${esc(why || name)}">
      <span class="cw-pic" data-cw-pic="${r.d3 && !colour ? r.w : ''}">${pic}</span>
      <span class="cw-txt"><b>${esc(name)}</b><span class="cw-tags">${tags.join('')}</span></span></button>`;
  }
  function typeHtml(ctx, fin) {
    const cur = ctx.finish || ctx.finishNow || '';
    return `<div class="cw-tools"><button type="button" class="cw-chip" data-cw-fback aria-pressed="${!ctx.finish}">${esc(tr(ctx, 'as_is'))}</button></div><div class="cw-grid" role="list">${fin.map(f => `<button type="button" class="cw-card" role="listitem" data-cw-f="${esc(f[0])}" aria-pressed="${f[0] === cur}">
      <span class="cw-pic"><span class="cw-sw" style="background:${f[2] ? 'linear-gradient(135deg,#7a3cff,#2be4f0,#ffb03d)' : /chrome|metal/i.test(f[1]) ? 'linear-gradient(135deg,#888,#eee,#777)' : /matte/i.test(f[1]) ? '#555' : 'linear-gradient(135deg,#333,#777)'}"></span></span>
      <span class="cw-txt"><b>${esc(f[1])}</b><span class="cw-tags">${f[0] === ctx.finishNow ? `<span class="cw-tag on">${esc(tr(ctx, 'now'))}</span>` : ''}</span></span></button>`).join('')}</div>
      <p class="cw-note">${esc(tr(ctx, 'type_note'))}</p><p class="cw-note">${esc(tr(ctx, 'trial_note'))}</p>`;
  }

  function html(ctx) {
    const k = ctx.state, S = k && k.group && k.model === (ctx.car && ctx.car.model) ? k : first(ctx);
    return `<section class="cw" data-cw aria-label="${esc(tr(ctx, 'title'))}">${inner(ctx, Object.assign({}, S))}</section>`;
  }

  function wire(root, ctx) {
    style();
    const box = root.matches && root.matches('[data-cw]') ? root : root.querySelector('[data-cw]') || root;
    // ctx.state: an object the host keeps (the host redraws the panel after each pick): where the user is stays the same
    const model = ctx.car && ctx.car.model, keep = ctx.state && typeof ctx.state === 'object' ? ctx.state : {};
    const S = keep.model === model && keep.group ? keep : Object.assign(keep, first(ctx), {model});
    const cache = ctx.cache instanceof Map ? ctx.cache : new Map();
    let obs = null, queue = [], busy = false, gone = false;
    // the control that had the focus, found again after a redraw (the host redraws the panel after each pick: S keeps it)
    const selOf = el => {
      if (!el || !box.contains(el)) return '';
      for (const a of ['data-cw-w', 'data-cw-f', 'data-cw-k', 'data-cw-g', 'data-cw-p', 'data-cw-step']) if (el.hasAttribute(a)) return `[${a}="${el.getAttribute(a)}"]`;
      for (const a of ['data-cw-q', 'data-cw-flip', 'data-cw-off', 'data-cw-fac', 'data-cw-back', 'data-cw-rnd', 'data-cw-fback', 'data-cw-other', 'data-cw-more']) if (el.hasAttribute(a)) return `[${a}]`;
      return '';
    };
    const refocus = () => {
      const f = S.focus; S.focus = '';
      const el = f && box.querySelector(f);
      if (!el) return;
      el.focus({preventScroll: true});
      if (f === '[data-cw-q]') el.setSelectionRange(el.value.length, el.value.length);
    };
    const draw = keepFocus => {
      if (keepFocus && !S.focus) S.focus = selOf(document.activeElement);
      box.innerHTML = inner(ctx, S);
      refocus();
      pictures();
    };
    // pictures of cards from our own 3D view: made when a card comes into view, one at a time, kept for the session
    function pictures() {
      if (obs) obs.disconnect();
      queue = [];
      if (typeof ctx.shot !== 'function') return;
      const els = [...box.querySelectorAll('[data-cw-pic]')].filter(el => el.dataset.cwPic);
      for (const el of els) { const k = S.place + ':' + el.dataset.cwPic; if (cache.has(k)) put(el, cache.get(k)); }
      if (typeof IntersectionObserver !== 'function') return;
      obs = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { obs.unobserve(e.target); want(e.target.dataset.cwPic); } }, {root: null, rootMargin: '80px'});
      els.forEach(el => { if (!cache.has(S.place + ':' + el.dataset.cwPic)) obs.observe(el); });
    }
    const put = (el, url) => { if (url && el) el.innerHTML = `<img alt="" src="${esc(url)}">`; };
    function want(w) { if (!queue.includes(w)) queue.push(w); pump(); }
    function pump() {
      if (busy || gone || !queue.length) return;
      const w = queue.shift(), place = S.place, k = place + ':' + w;
      if (cache.has(k)) { pump(); return; }
      busy = true;
      Promise.resolve().then(() => ctx.shot(place, w)).then(url => { cache.set(k, url || ''); if (!gone && place === S.place) put(box.querySelector(`[data-cw-pic="${w}"]`), url); })
        .catch(() => cache.set(k, '')).then(() => { busy = false; pump(); });
    }
    const listNow = () => {
      const pl = places(ctx.data).find(p => p[0] === S.place);
      return pl ? filtered(listOf(ctx, S, pl).list, S.kind, S.q) : [];
    };
    const choose = (place, w) => { S.focus = selOf(document.activeElement); ctx.set(place, w); draw(true); };
    const flip = dir => { const w = step(listNow(), pickOf(ctx, S.place), dir); if (w) { choose(S.place, w); if (typeof ctx.shot === 'function') want(w); } };
    const onClick = e => {
      const t = e.target.closest('button,input');
      if (!t || !box.contains(t)) return;
      const d = t.dataset;
      if (d.cwG) { Object.assign(S, {group: d.cwG, place: '', kind: '', q: '', shown: PAGE}); draw(); }
      else if (d.cwP) { Object.assign(S, {place: d.cwP, kind: '', q: '', shown: PAGE}); draw(); }
      else if (d.cwK != null && t.classList.contains('cw-chip')) { S.kind = d.cwK; S.shown = PAGE; draw(); }
      else if (d.cwStep) flip(Number(d.cwStep));
      else if ('cwOff' in d) choose(S.place, NONE);
      else if ('cwFac' in d) choose(S.place, '');
      else if ('cwFback' in d) { S.focus = selOf(t); ctx.set('finish', null); draw(true); }
      else if ('cwRetry' in d) { if (typeof ctx.retry === 'function') ctx.retry(); }
      else if ('cwBack' in d) choose(S.place, null);
      else if ('cwRnd' in d) { const l = listNow(); if (l.length) choose(S.place, l[Math.floor(Math.random() * l.length)].w); }
      else if ('cwMore' in d) { S.shown += PAGE * 2; draw(); }
      else if (d.cwW) choose(S.place, d.cwW);
      else if (d.cwF) { S.focus = selOf(t); ctx.set('finish', d.cwF); draw(true); }
      else if ('cwOther' in d) { S.other = t.checked; S.shown = PAGE; draw(); }
    };
    const onInput = e => { if (e.target.matches('[data-cw-q]')) { S.q = e.target.value; S.shown = PAGE; draw(true); } };
    const onKey = e => {
      if (e.target.matches('input[type=search]') || e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        if (!e.target.closest('[data-cw-flip],.cw-grid')) return;
        e.preventDefault();
        flip(e.key === 'ArrowRight' ? 1 : -1);
        S.focus = '[data-cw-flip]';
        if (box.isConnected) refocus();
      }
    };
    box.addEventListener('click', onClick);
    box.addEventListener('input', onInput);
    box.addEventListener('keydown', onKey);
    draw();
    refocus();
    return {
      refresh(next) { if (next) Object.assign(ctx, next); draw(true); },
      dispose() { gone = true; if (obs) obs.disconnect(); box.removeEventListener('click', onClick); box.removeEventListener('input', onInput); box.removeEventListener('keydown', onKey); },
      _state: S,
    };
  }

  function fetchData(model, more, kind, factory) {
    return fetch('/api/wraps', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({model, more: !!more, kind: kind || 'car', factory: factory || []})}).then(r => r.json());
  }

  window.CarWraps = {html, wire, fetch: fetchData, _test};
})();
