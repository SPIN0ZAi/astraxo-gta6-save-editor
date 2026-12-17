'use strict';
// 2026-12-11 The Garage page, the first tab of Vehicles. The owner, with four pictures of Save Garage's Garage tab (by NotHGM):
// "i love his garage look ... make it same but in our theme and font and make it also looks better with nice cars frame around
// it ... but the concept". The same way through it: 1 pick a garage, 2 pick a car or a free spot, 3 change it, 4 Prepare changes.
//
//   the street   one line of garages, each with its name on a neon sign and its first car behind a roller door
//   the hall     the parked cars of the picked garage (or of all), each in its own lit frame with its number plate
//   the card     a click opens the car on the spot (ui/popcard.js): Car Studio, upgrades, move, swap, remove
//
// This file only draws and keeps what is picked to look at (S). What changes in the save stays where it was: the planner, the
// swaps, the upgrades and their rules are app.js's (h, garageHost there), and Prepare changes sends them as before.
// Every text from the save goes through esc(). Looks: ui/garage-page.css. Words: ui/garage-page.locales.js.
(() => {
  const UPS = ['turbo', 'transmission', 'nitrous'], FIRST = 12, MORE = 24, TONES = 6;
  const S = {};
  // at: the picked garage ('' all of them, 'out' the cars that are not in one); f: free | up | new; q: the search; n: how many
  // frames are drawn; wide: the street as a grid; pop: the car in the card; ask: the car whose Remove was pressed once;
  // to: the car whose card asks for its new place
  const reset = () => Object.assign(S, {at:'', f:'', q:'', n:FIRST, wide:false, pop:'', ask:'', to:'', save:null, order:[], ends:'none', undo:false, line:null});
  const still = () => !!window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;     // less movement, asked for
  reset();

  const tx = (h, k, vars = {}) => { const C = window.GARAGE_COPY || {}; return String(C[h.lang]?.[k] ?? C.en?.[k] ?? k).replace(/\{(\w+)\}/g, (m, v)=>Object.hasOwn(vars, v) ? String(vars[v]) : m); };
  const te = (h, k, vars) => h.esc(tx(h, k, vars));
  const tone = i => 'gx-c' + (i % TONES);
  const ID = s => String(s).replace(/[^A-Za-z0-9_-]/g, '_');

  // ---- what there is: every spot of every garage, and the cars that stand in none of them
  function read(h) {
    const names = h.names(), L = h.layout(), spots = [], byKey = new Map((h.upRow()?.cars || []).map(c=>[c.key, c]));
    const base = h.base(); base.forEach((G, i)=>(L.get(G.g) || []).forEach((tok, k)=>spots.push({G:G.g, i, k, tok, name:names.get(G.g) || ''})));
    const placed = new Set(spots.map(s=>s.tok).filter(Boolean)), gone = new Set(h.gone());
    const out = h.mine().filter(c=>!placed.has(c.g) && !gone.has(c.g)).map((c, k)=>({G:'out', i:base.length + k, k:-1, tok:c.g, name:''}));
    const upOf = c => (c?.k && byKey.get(c.k)) || null;
    return {base, names, spots, out, gone:[...gone], upOf};
  }
  const carOf = (h, s) => !s.tok ? null : s.tok.startsWith('new:') ? h.copyOf(s.tok.slice(4)) : h.mineOf(s.tok);
  const isNew = s => s.tok.startsWith('new:');
  // the list's entry of a car (its pictures, class and maker)
  const entry = (h, s) => { const c = carOf(h, s); return !c ? null : isNew(s) ? h.copyPic(c) : h.vehById(c.id); };
  const nameOf = (h, s) => { const c = carOf(h, s); return !c ? tx(h, 'car') : isNew(s) ? h.carName(c) : h.scName(c); };
  const plateOf = (h, c) => String(h.newPlate(c) || c?.plate || '').trim();
  const placeText = (h, s) => s.G === 'out' ? tx(h, 'pl_' + h.placeOf(h.mineOf(s.tok) || {})) : s.name;
  const canAdd = (h, M, s) => { const c = s.tok && !isNew(s) ? h.mineOf(s.tok) : null, u = M.upOf(c); return !!u && h.upFree(u).length > 0 && !h.swapOf(c.g); };
  const changed = (h, M, s) => { if (!s.tok) return false; if (isNew(s)) return true; const c = h.mineOf(s.tok); return !!c && (h.moved(c.g) || !!h.swapOf(c.g) || h.tuned(c) || (c.k && (h.upPick.get(c.k)?.size || 0) > 0)); };

  // ---- a car's picture. A one-off shows its own photo; every other car is the cut-out of its model, so it can stand in the
  // room (its wheels on the floor line, its mirror image below); without one its photo, else a drawn sign
  function cutOf(h, it) {
    if (!it || it.pk === 's') return null;
    for (const x of [it, h.vehById(h.famOf(it))]) { const c = x?.studio?.car; if (c && h.okStem(c.pic) && Array.isArray(c.b) && c.b.length === 4 && c.b.every(Number.isFinite)) return c; }
    return null;
  }
  // where the cut-out stands in a room of W x H (in parts of the room's width): its outline box fills `fill` of the width and
  // `tall` of the height at most, its lowest point stands on `floor`; --my, --ma: the mirror line through the wheels
  function place(c, href, {H = 64, floor = .83, fill = .8, tall = .62} = {}) {
    const [l, t, r, b] = c.b, w = Math.max(.1, (r - l) / 100), hh = Math.max(.1, (b - t) / 100);
    const s = Math.min(fill * 100 / w, tall * H / hh), x = 50 - s * (l + r) / 200, y = floor * H - s * b / 100;
    const two = a => Array.isArray(a) && a.length >= 2 && a.every(Number.isFinite), box = a => Array.isArray(a) && a.length === 4 && a.every(Number.isFinite);
    let a = 0, k = b / 100;
    if (two(c.w) && two(c.w2) && Math.abs(c.w[0] - c.w2[0]) > 12) {
      const hf = box(c.rf) ? c.rf[3] - c.rf[1] : 11, hr = box(c.rr) ? c.rr[3] - c.rr[1] : hf * .85, yf = c.w[1] + hf * .78, yr = c.w2[1] + hr * .78;
      a = (yf - yr) / (c.w[0] - c.w2[0]); k = (yf - a * c.w[0]) / 100;
    }
    const n = (v, d = 2) => Number(v).toFixed(d);
    return `--s:${n(s)};--x:${n(x)};--y:${n(y)};--my:${n(200 * k, 1)}%;--ma:${n(2 * a, 3)};--m0:${n(100 - b - 2, 1)}%;--m1:${n(100 - b + 34, 1)}%;--car:url('${href}')`;
  }
  function picture(h, it, room = {}, mirror = true) {
    const c = cutOf(h, it);
    if (!c || !h.ver) return {ride:'', back:`<span class="gx-photo${it?.pic ? '' : ' none'}">${h.picBox('v', it || {cls:'car'}, '', '')}</span>`};
    const href = `pic/c/${c.pic}.webp?v=${h.ver}${/^[0-9a-f]{12}$/.test(c.pv || '') ? '&p=' + c.pv : ''}`, at = place(c, href, room);
    const img = `<svg class="gx-cut" viewBox="0 0 400 400" aria-hidden="true" focusable="false"><image href="${h.esc(href)}" width="400" height="400"/></svg>`;
    return {ride:`<span class="gx-ride" style="${at}">${img}<i class="gx-lit"></i><i class="gx-shine"></i></span>`, back:mirror ? `<span class="gx-mirror" style="${at}">${img}</span>` : ''};
  }

  // ---- small parts
  const plate = (h, text, cls = '') => text ? `<span class="gx-plate${cls}"><small>Leonida</small><b>${h.esc(text)}</b></span>` : `<span class="gx-plate none${cls}"><small>Leonida</small><b>${te(h, 'noPlate')}</b></span>`;
  const UP_ICON = {turbo:'<path d="M12 8.6a3.4 3.4 0 1 1-3.4 3.4"/><path d="M12 5a7 7 0 1 1-7 7c0-4.6 3.2-7 7-7h8v5h-4.2"/>', transmission:'<circle cx="12" cy="12" r="3.1"/><path d="M12 3.4v3M12 17.6v3M3.4 12h3M17.6 12h3M5.9 5.9l2.2 2.2M15.9 15.9l2.2 2.2M18.1 5.9l-2.2 2.2M8.1 15.9l-2.2 2.2"/>', nitrous:'<path d="M8.6 9.4a3.4 3.4 0 0 1 6.8 0v9.2a2 2 0 0 1-2 2h-2.8a2 2 0 0 1-2-2zM12 6V3.4M9.8 3.4h4.4M8.6 13h6.8"/>'};
  const upIcon = u => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${UP_ICON[u]}</svg>`;
  // have: in the save; best: another part is in its place; studio: the Car Studio has a pick for that place; go: picked here
  const upState = (h, c, u, k) => u.installed.includes(k) ? 'have' : u.blocked.includes(k) ? 'best' : !u.canAdd.includes(k) ? 'no' : !h.upFree(u).includes(k) ? 'studio' : h.upPick.get(c.k)?.has(k) ? 'go' : 'can';
  const upWhy = (h, u, k, st) => { const s = st === 'best' || st === 'studio' ? h.upTip(u, k) : ''; return s ? ` title="${h.esc(s)}"` : ''; };
  // the three lamps right of a car's name. 2026-12-12 (the owner: "these green bottom make them look like they are clickable!
  // they look plain"): real = buttons, one per part: a press opens the car's card at that part (gxPart). A button can't be inside
  // the frame's own button, so in the frame the lamps only keep their place (unseen) and the buttons lie over it (bay(): .gx-over)
  const lampKey = st => st === 'can' ? 'lampAdd' : st === 'go' ? 'lampGo' : 'lampSee';
  const lamps = (h, c, u, real = false) => !u ? '' : `<span class="gx-lamps"${real ? '' : ' aria-hidden="true"'}>${UPS.map(k=>{ const st = upState(h, c, u, k);
    if (!real) return `<span class="gx-lamp is-${st}">${upIcon(k)}</span>`;
    const tip = te(h, lampKey(st), {part:tx(h, k), state:tx(h, 'up_' + st)});
    return `<button type="button" class="gx-lamp is-${st}" id="gx-l-${ID(c.g)}-${k}" data-action="gxPart" data-tok="${h.esc(c.g)}" data-up="${k}" aria-haspopup="dialog" title="${tip}" aria-label="${tip}">${upIcon(k)}</button>`; }).join('')}</span>`;
  const tag = (cls, text) => `<span class="gx-tag ${cls}">${text}</span>`;
  const trial = h => tag('trial', h.esc(h.t('trialTag')));
  function tagsOf(h, M, s) {
    if (isNew(s)) return tag('new', te(h, 'tagNew')) + trial(h);
    const c = h.mineOf(s.tok); if (!c) return '';
    const n = c.k ? h.upPick.get(c.k)?.size || 0 : 0;
    return h.swapOf(c.g) ? tag('swap', te(h, 'tagSwap')) + trial(h) : h.moved(c.g) ? tag('move', te(h, 'tagMoved')) + trial(h) : n ? tag('go', te(h, 'tagUps', {n})) + trial(h) : h.tuned(c) ? tag('go', te(h, 'tagChanged')) : c.pending ? tag('', te(h, 'tagNoBuild')) : '';
  }

  // ---- 2026-12-12 (the owner: "remove tracker please put it somewhere next to the car card and make it look like remove
  // tracker"): the switch "Remove car trackers" (app.js FEATURES 'tracker'; its row under the garages stays as it was) is also a
  // button under each car whose tracker it takes out, and in that car's card. One switch: both say the same and turn it on and
  // off (toggleFeature). The engine's row names those cars (money.tracker_items carNames, the names my_cars gives them too)
  // and takes the tracker out of all of them at once (save_doctor.untrack_all), so the button says "all n cars".
  // may: a car Save Doctor can take one out of (one of your own out in the world, or parked in a garage of a property, with a
  // record). A name more such cars have than the row lists: which of them has the tracker is not known, so none says so (the
  // switch under the garages still does it). On every save of this PC the names find exactly the cars (620 of 620)
  const may = x => !!x && !x.pending && (x.where === 'personal' || (x.where === 'garage' && !!x.prop));
  function trkOf(h, c) {
    const T = h.tracker?.(); if (!T || !T.n || !may(c)) return null;
    const k = T.names.filter(n=>n === c.name).length;
    return k && h.mine().filter(x=>may(x) && x.name === c.name).length <= k ? T : null;
  }
  const TRK = '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="1.8"/><path d="M8.6 8.6a4.8 4.8 0 0 0 0 6.8M15.4 8.6a4.8 4.8 0 0 1 0 6.8M5.7 5.7a8.9 8.9 0 0 0 0 12.6M18.3 5.7a8.9 8.9 0 0 1 0 12.6M3.6 3.6l16.8 16.8"/></svg>';
  function trkBtn(h, T, id) {
    const one = T.n === 1, sub = T.on ? tx(h, one ? 'trkOnOne' : 'trkOnAll', {n:T.n, button:h.t('generate')}) : tx(h, one ? 'trkOne' : 'trkAll', {n:T.n});
    return `<button type="button" class="gx-trk${T.on ? ' on' : ''}" id="${id}" data-action="toggleFeature" data-feature="tracker" aria-pressed="${T.on}" ${h.blocked() || (!T.open && !T.on) ? 'disabled' : ''}>`
      + `<span class="gx-trk-i">${T.on ? h.icon('check') : TRK}</span><span class="gx-trk-t"><span class="gx-trk-h"><b>${te(h, T.on ? 'trkOn' : 'trkRemove')}</b>${trial(h)}</span><small>${h.esc(sub)}</small></span>${T.on ? `<span class="gx-trk-x">${h.icon('undo')}<span>${te(h, 'trkUndo')}</span></span>` : ''}</button>`;
  }

  // the outline of a car on a free spot: drawn here, side view
  const OUTLINE = '<svg class="gx-outline" viewBox="0 0 240 92" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M37 72H20c-6 0-9-3-9-9 0-9 8-14 27-18 14-3 22-6 33-12 18-10 34-16 60-16 25 0 40 6 57 20 24 2 41 7 41 22v6c0 5-3 7-8 7h-13M79 72h88"/><path d="M84 41c11-9 21-14 37-15l3 15zM133 26c15 1 25 5 36 15h-33z"/><circle cx="58" cy="71" r="16"/><circle cx="58" cy="71" r="7"/><circle cx="188" cy="71" r="16"/><circle cx="188" cy="71" r="7"/></svg>';

  // ---- one frame: a parked car, or a free spot. one: the hall shows a single garage (its name stands above the frames); else
  // every frame carries the name of its garage, or where the car is
  function bay(h, M, s, i, one = false) {
    const id = s.G === 'out' ? 'gx-b-' + ID(s.tok) : `gx-b-${ID(s.G)}-${s.k}`, at = s.G === 'out' ? '' : ` data-to="${h.esc(s.G)}" data-k="${s.k}"`;
    const no = `<em class="gx-no"><b>${h.esc(one ? tx(h, 'spot', {n:s.k + 1}) : placeText(h, s))}</b>${one || s.G === 'out' ? '' : `<i title="${te(h, 'spot', {n:s.k + 1})}">${s.k + 1}</i>`}</em>`, room = `<i class="gx-arch"></i><i class="gx-floor"></i>`, off = h.blocked();
    if (!s.tok) return `<button type="button" class="gx-bay free ${tone(s.i)}" id="${id}" style="--i:${i % FIRST}" data-action="gpSpot"${at} ${off ? 'disabled' : ''}><span class="gx-scene">${room}</span>${no}<span class="gx-ghost" aria-hidden="true">${OUTLINE}<i>${h.icon('plus')}</i></span><span class="gx-cap"><b>${te(h, 'freeSpot')}</b><small>${h.esc(one ? s.name : `${s.name} · ${tx(h, 'spot', {n:s.k + 1})}`)}</small></span><span class="gx-cta">${h.icon('plus')}${te(h, 'addHere')}</span></button>`;
    const c = carOf(h, s), it = entry(h, s), pic = picture(h, it), name = nameOf(h, s), mine = !isNew(s), u = mine ? M.upOf(c) : null, sw = mine && c ? h.swapOf(c.g) : null;
    const sub = [it?.cls ? h.clsWord(it.cls) : '', it?.maker || ''].filter(Boolean).join(' · ') || placeText(h, s);
    const drag = mine && s.G !== 'out' && !sw && !off ? ' draggable="true"' : '';
    // a car whose tracker the switch takes out: the frame and the button under it (a button can't be inside the frame's own)
    const T = mine && !sw ? trkOf(h, c) : null, twin = html => T ? `<div class="gx-twin" style="--i:${i % FIRST}">${html}${trkBtn(h, T, 'gx-t-' + ID(s.tok))}</div>` : html;
    // its lamps as buttons, over the frame in a copy of its build (the same scene, plate and caption, unseen; the caption's two
    // lines are one line high, as the name's): they stand exactly where the frame keeps their place, and move with it (garage-page.css)
    const lit = mine && u ? lamps(h, c, u, true) : '', over = html => lit ? `<div class="gx-car">${html}<span class="gx-over" style="--i:${i % FIRST}"><span class="gx-scene"></span><span class="gx-plate"></span><span class="gx-cap"><b>\u200b</b><small>\u200b</small>${lit}</span></span></div>` : html;
    return twin(over(`<button type="button" class="gx-bay car ${tone(s.i)}${changed(h, M, s) ? ' changed' : ''}${sw ? ' going' : ''}${mine ? '' : ' new'}${h.landed(s.tok) ? ' land' : ''}" id="${id}" style="--i:${i % FIRST}" data-action="${s.G === 'out' ? 'gxOpen' : 'gpSpot'}"${at}${mine ? ` data-g="${h.esc(s.tok)}"` : ''} data-tok="${h.esc(s.tok)}"${drag} aria-haspopup="dialog" aria-label="${h.esc([name, placeText(h, s), s.G === 'out' ? '' : tx(h, 'spot', {n:s.k + 1})].filter(Boolean).join(', '))}">`
      + `<span class="gx-scene">${room}${pic.back}</span>${pic.ride}${no}<span class="gx-tags">${tagsOf(h, M, s)}</span>${plate(h, mine ? plateOf(h, c) : '', mine ? '' : ' wait')}<span class="gx-cap"><b>${h.esc(name)}</b><small>${h.esc(sub)}</small>${lamps(h, c, u)}</span><span class="gx-cta">${h.icon(mine ? 'edit' : 'info')}${te(h, mine ? 'change' : 'look')}</span></button>`));
  }

  // ---- the street: one line of garages
  function door(h, key, i, {name, first, spots = null, on, n = 0, cls = ''}) {
    const used = spots ? spots.filter(s=>s.tok).length : n, free = spots ? spots.length - used : 0, hole = spots ? spots.find(s=>!s.tok) : null;
    const ride = first ? picture(h, entry(h, first), {H:56, floor:.86, fill:.78, tall:.66}, false) : {ride:'', back:''};
    const foot = !spots ? `<b>${te(h, n === 1 ? 'oneCar' : 'nCars', {n})}</b>` : `<span class="gx-dots" aria-hidden="true">${spots.map(s=>`<i class="${s.tok ? 'on' : ''}"></i>`).join('')}</span><em class="${free ? 'free' : ''}">${free ? te(h, 'nFree', {n:free}) : te(h, 'full')}</em>`;
    return `<button type="button" class="gx-door ${tone(i)}${on ? ' on' : ''}${first ? '' : ' empty'}${cls}" id="gx-d-${ID(key || 'all')}" data-action="gxAt" data-at="${h.esc(key)}"${hole ? ` data-to="${h.esc(hole.G)}" data-k="${hole.k}"` : ''} aria-pressed="${on}"><span class="gx-sign"><b>${h.esc(name)}</b></span><span class="gx-hole">${ride.back}${ride.ride}<i class="gx-roll"></i></span><span class="gx-foot">${foot}</span></button>`;
  }
  const found = (h, M, s, q) => { const c = carOf(h, s), it = entry(h, s); return !q || h.matches(' ' + h.normText([s.tok ? nameOf(h, s) : tx(h, 'freeSpot'), c?.name || '', c?.game || '', it?.cls ? h.clsWord(it.cls) : '', it?.maker || '', c ? plateOf(h, c) : '', placeText(h, s)].join(' ')) + ' ', q); };
  function doors(h, M) {
    const q = S.q.trim(), here = key => !S.f && !q && S.at === key, all = M.spots.filter(s=>s.tok).length + M.out.length;
    const list = M.base.map((G, i)=>({G, i, spots:M.spots.filter(s=>s.G === G.g)})).filter(x=>!q || x.spots.some(s=>found(h, M, s, q)));
    return (q ? '' : door(h, '', 3, {name:tx(h, 'all'), first:M.spots.find(s=>s.tok) || M.out[0], on:here(''), n:all, cls:' all'}) + (M.out.length ? door(h, 'out', 1, {name:tx(h, 'out'), first:M.out[0], on:here('out'), n:M.out.length, cls:' road'}) : ''))
      + list.map(x=>door(h, x.G.g, x.i, {name:M.names.get(x.G.g) || '', first:x.spots.find(s=>s.tok), spots:x.spots, on:here(x.G.g)})).join('');
  }

  // ---- the hall: what is shown for the picked garage, the filter or the search
  function shown(h, M) {
    const q = S.q.trim(), all = [...M.spots.filter(s=>s.tok), ...M.out, ...M.spots.filter(s=>!s.tok)];
    if (q) return all.filter(s=>found(h, M, s, q));
    if (S.f === 'free') return M.spots.filter(s=>!s.tok);
    if (S.f === 'up') return M.spots.filter(s=>canAdd(h, M, s));
    if (S.f === 'new') return all.filter(s=>changed(h, M, s));
    return S.at === 'out' ? M.out : S.at ? M.spots.filter(s=>s.G === S.at) : all;
  }
  function hall(h, M) {
    const list = shown(h, M), one = S.at && S.at !== 'out' && !S.f && !S.q.trim() ? M.base.findIndex(G=>G.g === S.at) : -1, few = one >= 0 && list.length <= 3;
    const cut = few ? list : list.slice(0, S.n), left = list.length - cut.length, up = upLeft(h, M), upAll = up.n > 0 && up.picked === up.n;
    S.order = cut.filter(s=>s.tok).map(s=>s.tok);
    const name = S.q.trim() ? tx(h, 'found', {n:list.length}) : S.f ? tx(h, 'f_' + S.f) : one >= 0 ? M.names.get(S.at) || '' : tx(h, S.at === 'out' ? 'out' : 'all');
    const full = one >= 0 && list.length > 0 && list.every(s=>s.tok);
    const more = left > 0 ? h.moreBtn(tx(h, 'more', {n:left}), 'gxMore') : '';
    const none = !cut.length ? `<p class="gx-none">${h.icon('search')}<span>${te(h, S.f === 'free' ? 'noneFree' : S.f === 'up' ? 'noneUp' : S.f === 'new' ? 'noneNew' : 'none')}</span></p>` : '';
    const ups = up.n ? `<button type="button" class="gx-btn gx-upall${upAll ? ' on' : ''}" data-action="upAll" ${h.blocked() ? 'disabled' : ''}>${h.icon(upAll ? 'check' : 'bolt')}<span>${te(h, upAll ? 'upClear' : 'upAll')}</span><small>${up.n}</small></button>` : '';
    return `<header class="gx-h gx-hall-h"><span class="gx-n">2</span><h4>${te(h, 'step2')}</h4><b class="gx-neon ${tone(one >= 0 ? one : 3)}">${h.esc(name)}</b>${ups || '<span></span>'}</header>`
      + `<div class="gx-bays${few ? ' few' : ''}" style="--n:${Math.max(1, cut.length)}">${cut.map((s, i)=>bay(h, M, s, i, one >= 0)).join('')}</div>${none}${more}${full ? `<p class="gx-note">${h.icon('lock')}<span>${te(h, 'fullNote')}</span></p>` : ''}`;
  }
  const upLeft = (h, M) => { const row = h.upRow(); let n = 0, picked = 0, cars = 0; for (const c of row?.cars || []) { const can = h.upFree(c).length; if (can) cars++; n += can; picked += h.upPick.get(c.key)?.size || 0; } return {n, picked, cars}; };

  // ---- the page
  function stat(h, f, big, word, sub, bar = null) {
    const on = !S.q.trim() && !S.at && S.f === f;
    return `<button type="button" class="gx-stat${on ? ' on' : ''}${f === 'new' && Number(big) ? ' hot' : ''}" data-action="gxShow" data-f="${f}" aria-pressed="${on}"><b>${h.esc(String(big))}</b><span>${h.esc(word)}</span><small>${h.esc(sub)}</small>${bar === null ? '' : `<i class="gx-bar"><i style="transform:scaleX(${bar.toFixed(3)})"></i></i>`}</button>`;
  }
  function pane(h) {
    if (S.save !== h.selected()) { const keep = S.save === null; S.save = h.selected(); if (!keep) Object.assign(S, {at:'', f:'', q:'', n:FIRST, pop:'', ask:'', to:''}); }
    const M = read(h); if (S.at && S.at !== 'out' && !M.base.some(G=>G.g === S.at)) S.at = '';
    const used = M.spots.filter(s=>s.tok).length, free = M.spots.length - used, up = upLeft(h, M), picked = h.changes(), all = used + M.out.length;
    const undo = h.undoable ? h.undoable() : picked; if (!undo) S.undo = false;       // what Undo all takes back (not the Car Studio builds)
    S.line = {picked:picked > 0, filtered:!!(S.at || S.f || S.q.trim())};
    const now = picked ? 4 : S.pop ? 3 : S.at || S.f || S.q.trim() ? 2 : 1, step = (n, word) => `<li class="${now === n ? 'now' : now > n ? 'done' : ''}"${now === n ? ' aria-current="step"' : ''}><i>${n}</i><span>${h.esc(word)}</span></li>`;
    const stats = stat(h, '', all, tx(h, 'sCars'), tx(h, 'sCarsSub', {n:used})) + stat(h, 'free', free, tx(h, 'sFree'), tx(h, 'sFreeSub', {u:used, n:M.spots.length}), M.spots.length ? used / M.spots.length : 0)
      + (h.upRow() ? stat(h, 'up', up.n - up.picked, tx(h, 'sUp'), tx(h, 'sUpSub', {n:up.cars})) : '') + stat(h, 'new', picked, tx(h, 'sNew'), tx(h, picked ? 'sNewSub' : 'sNewNone', {button:h.t('generate')}));
    const gone = M.gone.map(g=>h.mineOf(g)).filter(Boolean);
    const leaving = gone.length ? `<section class="gx-gone"><h4>${h.icon('x')}<span>${te(h, 'gone')}</span>${trial(h)}</h4><ul>${gone.map(c=>`<li>${h.picBox('v', h.vehById(c.id) || {cls:'car'}, '', '')}<span><b>${h.esc(h.scName(c))}</b>${plateOf(h, c) ? `<small>${h.esc(plateOf(h, c))}</small>` : ''}</span><button type="button" class="gx-btn" data-action="scKeep" data-g="${h.esc(c.g)}">${h.icon('undo')}<span>${te(h, 'keep')}</span></button></li>`).join('')}</ul></section>` : '';
    return `<section class="gx" id="gx"><header class="gx-head"><div class="gx-title"><h3>${te(h, 'title')}</h3><p>${te(h, 'lead')}</p></div><div class="gx-stats">${stats}</div></header>`
      + `<div class="gx-line"><ol class="gx-steps" id="gx-steps" tabindex="-1">${step(1, tx(h, 'step1')) + step(2, tx(h, 'step2')) + step(3, tx(h, 'step3')) + step(4, h.t('generate'))}</ol>${!undo ? '' : S.undo ? `<span class="gx-sure" role="group" aria-label="${te(h, 'undoAll')}"><button type="button" class="gx-btn warn" data-action="gxUndoGo" title="${te(h, 'undoNote')}" ${h.blocked() ? 'disabled' : ''}>${h.icon('check')}<span>${te(h, 'undoYes', {n:undo})}</span></button><button type="button" class="gx-btn" data-action="gxUndoNo">${h.icon('x')}<span>${te(h, 'undoNo')}</span></button></span>` : `<button type="button" class="gx-btn" data-action="gxUndo" title="${te(h, 'undoNote')}" ${h.blocked() ? 'disabled' : ''}>${h.icon('undo')}<span>${te(h, 'undoAll')}</span></button>`}</div>`
      + `<section class="gx-street"><header class="gx-h"><span class="gx-n">1</span><h4>${te(h, 'step1')}</h4><label class="gx-find">${h.icon('search')}<input id="gx-q" type="search" placeholder="${te(h, 'search')}" aria-label="${te(h, 'search')}" autocomplete="off" spellcheck="false" maxlength="60" value="${h.esc(S.q)}"></label><button type="button" class="gx-btn" data-action="gxWide" aria-pressed="${S.wide}">${h.icon('grid')}<span>${te(h, S.wide ? 'oneLine' : 'showAll')}</span></button></header>`
      + `<div class="gx-row ${S.wide ? 'wide' : 'at-' + S.ends}" id="gx-row"><button type="button" class="gx-arrow prev" data-action="gxSlide" data-d="-1" aria-label="${te(h, 'prev')}" tabindex="-1">${h.icon('chevron')}</button><div class="gx-doors" id="gx-doors">${doors(h, M)}</div><button type="button" class="gx-arrow next" data-action="gxSlide" data-d="1" aria-label="${te(h, 'next')}" tabindex="-1">${h.icon('chevron')}</button></div></section>`
      + `<section class="gx-hall" id="gx-hall">${hall(h, M)}</section>${leaving}<p class="gx-trial">${trial(h)}<span>${te(h, 'trialNote')}</span></p></section>`;
  }
  // only the street and the hall (typing keeps the search box as it is)
  function parts(h) { const M = read(h); h.paint('gx-doors', doors(h, M)); h.paint('gx-hall', hall(h, M)); measure(); }

  // ---- the Upgrades tab: every parked car with its three upgrades, the ones that can take one first
  const count = (h, n) => `<small class="gx-count">${n}</small>`;
  function ups(h) {
    const row = h.upRow(); if (!row) return '';
    const M = read(h), up = upLeft(h, M), all = up.n > 0 && up.picked === up.n, at = new Map();
    for (const s of [...M.spots, ...M.out]) { const c = s.tok && !isNew(s) ? h.mineOf(s.tok) : null; if (c?.k) at.set(c.k, s); }
    const card = (u, i) => {
      const s = at.get(u.key), c = s ? h.mineOf(s.tok) : null, pic = picture(h, (c && h.vehById(c.id)) || null, {H:62, floor:.84, fill:.84, tall:.66}), n = h.upPick.get(u.key)?.size || 0, text = c ? plateOf(h, c) : u.plate || '';
      const where = c ? [placeText(h, s), s.G === 'out' ? '' : tx(h, 'spot', {n:s.k + 1})] : [u.place];
      const chip = k => { const st = upState(h, {k:u.key}, u, k), body = `${upIcon(k)}<span><b>${te(h, k)}</b><small>${te(h, 'up_' + st)}</small></span>`;
        return st === 'can' || st === 'go' ? `<button type="button" class="up-chip pick${st === 'go' ? ' on' : ''}" data-action="upPick" data-key="${h.esc(u.key)}" data-up="${k}" aria-pressed="${st === 'go'}" ${h.blocked() ? 'disabled' : ''}>${body}</button>` : `<span class="up-chip ${st === 'have' ? 'have' : st === 'no' ? 'never' : 'blocked'}"${upWhy(h, u, k, st)}>${body}</span>`; };
      return `<li class="up-row gx-tune ${tone(s ? s.i : i)}${n ? ' changed' : ''}${h.upFree(u).length ? '' : ' done'}" id="gx-u-${ID(u.key)}"><span class="gx-bit"><i class="gx-arch"></i><i class="gx-floor"></i>${pic.back}${pic.ride}</span><span class="gx-who"><b>${h.esc(c ? h.scName(c) : u.name)}</b><small>${h.esc(where.filter(Boolean).join(' · '))}</small>${text ? `<em>${h.esc(text)}</em>` : ''}</span><span class="up-chips">${UPS.map(chip).join('')}</span></li>`; };
    const can = row.cars.filter(u=>h.upFree(u).length), done = row.cars.filter(u=>!h.upFree(u).length), group = (word, list) => list.length ? `<section class="gx-hall"><header class="gx-h"><h4>${te(h, word)}</h4>${count(h, list.length)}</header><ul class="gx-tunes">${list.map(card).join('')}</ul></section>` : '';
    const cta = up.n ? `<button type="button" class="gx-btn gx-upall gx-big${all ? ' on' : ''}" data-action="upAll" ${h.blocked() ? 'disabled' : ''}>${h.icon(all ? 'check' : 'bolt')}<span>${te(h, all ? 'upClear' : 'upAll')}</span><small>${up.n}</small></button>` : '';
    return `<section class="gx" id="up-panel"><header class="gx-head gx-slim"><div class="gx-title"><h3>${te(h, 'tabUps')}</h3><p>${te(h, 'upsLead')} ${trial(h)}</p></div>${cta}</header>${group('upsReady', can)}${group('upsDone', done)}</section>`;
  }

  // ---- the More garages tab: the garages the save does not have yet (a press opens the door: it comes in), then the ones it has
  function props(h) {
    const row = h.propRow(); if (!row) return '';
    const M = read(h), lack = row.garages.filter(g=>!g.owned && !g.wait), mine = row.garages.filter(g=>g.owned), all = lack.length > 0 && lack.every(g=>h.propPick.has(g.id)), money = n => Number(n).toLocaleString('en-US');
    const card = (g, i) => {   // g.wait (the engine): not given yet, its line says what comes first
      const on = h.propPick.has(g.id), G = M.base.find(x=>x.prop && x.prop === g.id), first = G ? M.spots.find(s=>s.G === G.g && s.tok) : null;
      const ride = first ? picture(h, entry(h, first), {H:56, floor:.86, fill:.78, tall:.66}, false) : {ride:'', back:''}, n = Math.max(0, Math.min(12, Number(g.spots) || 0));
      const body = `<span class="gx-sign"><b>${h.esc(g.name)}</b></span><span class="gx-hole">${ride.back}${ride.ride}<i class="gx-roll"></i>${g.owned || g.wait ? '' : `<span class="gx-key">${h.icon(on ? 'check' : 'plus')}${te(h, on ? 'adding' : 'add')}</span>`}</span>`
        + `<span class="gx-foot">${n ? `<span class="gx-dots" aria-hidden="true">${'<i class="on"></i>'.repeat(n)}</span><span>${te(h, n === 1 ? 'oneSpot' : 'nSpots', {n})}</span>` : ''}<em class="${g.owned ? 'prop-own free' : ''}">${te(h, g.owned ? 'owned' : 'how_' + (['buy', 'story', 'reward', 'bonus'].includes(g.how) ? g.how : 'unknown'))}</em></span><span class="gx-info"><b>${h.esc(g.area || '')}</b><small>${h.esc(g.get || '')}</small></span>`;
      return `<li class="prop-row${g.owned ? ' owned' : ''}${on ? ' on' : ''}">${g.owned ? `<span class="gx-door mine ${tone(G ? M.base.indexOf(G) : i)}">${body}</span>` : `<button type="button" class="gx-door prop-pick ${tone(i)}${on ? ' on' : ' empty'}" data-action="propPick" data-id="${h.esc(g.id)}" aria-pressed="${on}" ${h.blocked() || g.wait ? 'disabled' : ''}>${body}</button>`}</li>`; };
    const group = (word, list) => list.length ? `<section class="gx-hall"><header class="gx-h"><h4>${te(h, word)}</h4>${count(h, list.length)}</header><ul class="gx-props">${list.map(card).join('')}</ul></section>` : '';
    const cta = lack.length ? `<button type="button" class="gx-btn gx-upall gx-big${all ? ' on' : ''}" data-action="propAll" data-feature="properties" ${h.blocked() ? 'disabled' : ''}>${h.icon(all ? 'check' : 'plus')}<span>${te(h, all ? 'propsClear' : 'propsAll')}</span><small>${lack.length}</small></button>` : '';
    const full = row.max > 0 ? Math.min(1, row.value / row.max) : 1;
    return `<section class="gx" id="prop-panel"><header class="gx-head gx-slim"><div class="gx-title"><h3>${te(h, 'tabProps')}</h3><p>${te(h, 'propsLead', {u:money(row.value), n:money(row.max)})} ${trial(h)}</p><i class="gx-bar"><i style="transform:scaleX(${full.toFixed(3)})"></i></i></div>${cta}</header>${group('propsNew', row.garages.filter(g=>!g.owned))}${group('propsMine', mine)}</section>`;
  }

  // ---- the card of one car
  const act = (h, cls, action, ic, title, sub = '', data = '', off = false) => `<button type="button" class="oz-act ${cls}" data-action="${action}" ${data} ${off || h.blocked() ? 'disabled' : ''}>${h.icon(ic)}<span><b>${h.esc(title)}</b>${sub ? `<small>${h.esc(sub)}</small>` : ''}</span></button>`;
  const line = (h, kind, ic, text) => `<p class="oz-state ${kind}" role="status">${h.icon(ic)}<span>${h.esc(text)}</span></p>`;
  function upTiles(h, c, u) {
    if (!u) return '';
    return `<section class="gx-ups"><h4>${te(h, 'upTitle')} ${trial(h)}</h4><div>${UPS.map(k=>{ const st = upState(h, c, u, k), body = `${upIcon(k)}<b>${te(h, k)}</b><small>${te(h, 'up_' + st)}</small>`;
      return st === 'can' || st === 'go' ? `<button type="button" class="gx-up is-${st}" data-action="upPick" data-key="${h.esc(c.k)}" data-up="${k}" aria-pressed="${st === 'go'}" ${h.blocked() ? 'disabled' : ''}>${body}</button>` : `<span class="gx-up is-${st}" data-up="${k}"${upWhy(h, u, k, st)}>${body}</span>`; }).join('')}</div></section>`;
  }
  // Move: where the car can go is shown in its card, so the page behind stays where it is. The free spots first, then the cars
  // it can trade places with; its own garage first in both
  function whereTo(h, M, s) {
    // 1.2.7 (Save Garage MOVING CARS, a car lost in a PS5 swap between two garages): only spots of its own garage, never one
    // another car still names (garage_map held)
    const held = x => (M.base.find(G=>G.g === x.G)?.held || []).includes(x.k);
    const near = (a, b) => (b.G === s.G) - (a.G === s.G), other = M.spots.filter(x=>x !== s && x.G === s.G && (x.tok || !held(x))), free = other.filter(x=>!x.tok).sort(near), cars = other.filter(x=>x.tok && !isNew(x) && !h.swapOf(x.tok)).sort(near);
    const slot = x => { const pic = x.tok ? picture(h, entry(h, x), {H:62, floor:.86, fill:.88, tall:.72}, false) : null;
      return `<button type="button" class="gx-slot ${tone(x.i)}${x.tok ? '' : ' free'}" data-action="gxTo" data-to="${h.esc(x.G)}" data-k="${x.k}" ${h.blocked() ? 'disabled' : ''}><span class="gx-bit"><i class="gx-arch"></i><i class="gx-floor"></i>${pic ? pic.back + pic.ride : OUTLINE}<em class="gx-no"><b>${te(h, 'spot', {n:x.k + 1})}</b></em></span><span class="gx-slot-t"><b>${h.esc(x.tok ? nameOf(h, x) : x.name)}</b>${x.tok ? `<small>${h.esc(x.name)}</small>` : ''}</span></button>`; };
    const group = (word, list) => list.length ? `<h4>${te(h, word)} <small class="gx-count">${list.length}</small></h4><div class="gx-slots">${list.map(slot).join('')}</div>` : '';
    return `<section class="gx-to" id="gx-to"><div class="gx-to-h"><p>${te(h, free.length ? 'movingSub' : 'movingFull')} ${te(h, 'moveOwn')}</p><button type="button" class="gx-btn" data-action="gxMove" data-g="${h.esc(s.tok)}">${h.icon('x')}<span>${te(h, 'cancel')}</span></button></div>${group('f_free', free)}${group('trade', cars)}</section>`;
  }
  function pop(H) {
    const h = H.garage ? H.garage() : H, M = read(h), s = [...M.spots, ...M.out].find(x=>x.tok && x.tok === S.pop); if (!s) return null;
    const c = carOf(h, s), it = entry(h, s), mine = !isNew(s), name = nameOf(h, s), i = S.order.indexOf(S.pop); if (!c) return null;
    const room = picture(h, it, {H:86, floor:.8, fill:.84, tall:.6}), where = [placeText(h, s), s.G === 'out' ? '' : tx(h, 'spot', {n:s.k + 1})].filter(Boolean).join(' · ');
    const sub = [mine && c.app ? c.game || c.name : '', it?.cls ? h.clsWord(it.cls) : '', it?.maker || ''].filter(Boolean).join(' · ');
    const scene = `<div class="gx-show ${tone(s.i)}"><div class="gx-set"><i class="gx-arch"></i><i class="gx-floor"></i>${room.back}${room.ride}${plate(h, mine ? plateOf(h, c) : '', mine ? ' big' : ' big wait')}</div></div>`;
    let body = '';
    if (!mine) body = line(h, 'ok', 'check', tx(h, 'newNote', {button:h.t('generate')})) + `<div class="oz-acts">${act(h, '', 'gpUnNew', 'undo', tx(h, 'takeOut'), '', `data-tok="${h.esc(s.tok)}"`)}</div>`;
    else {
      const R = h.rules(c), sw = h.swapOf(c.g), g = `data-g="${h.esc(c.g)}"`, moved = h.moved(c.g), T = trkOf(h, c);
      const studio = R.studio ? act(h, 'main', 'carEditor', 'sparkle', tx(h, h.tuned(c) ? 'studioOn' : 'studio'), tx(h, 'studioSub'), `data-id="${h.esc(c.id)}" data-own="${h.esc(c.k)}"`) : '';
      if (S.to === c.g && R.move) body = whereTo(h, M, s);
      else if (sw) body = h.swapStrip(c.g) + line(h, 'warn', 'swap', tx(h, 'swapNote', {button:h.t('generate')})) + `<div class="oz-acts">${act(h, '', 'rpUndo', 'undo', tx(h, 'undoSwap'), '', g)}</div>`;
      else body = (moved ? line(h, 'ok', 'check', tx(h, 'movedNote', {button:h.t('generate')})) : '') + `<div class="oz-acts">${studio}</div>` + (T ? trkBtn(h, T, 'gx-tc-' + ID(c.g)) : '') + upTiles(h, c, M.upOf(c))
        + `<div class="gx-acts">${moved ? act(h, '', 'gpBack', 'undo', tx(h, 'moveBack'), '', g) : ''}${R.move ? act(h, '', 'gxMove', 'swap', tx(h, 'move'), tx(h, 'moveSub'), g) : ''}${R.here ? act(h, '', 'rpOpen', 'car', tx(h, 'swapHere'), tx(h, 'swapHereSub'), g + ' data-way="garage"') : ''}${R.app ? act(h, '', 'rpOpen', 'phone', tx(h, 'swapApp'), tx(h, 'swapAppSub'), g + ' data-way="phone"') : ''}${h.canShare(c.k) ? act(h, '', 'shcShareCar', 'share', h.t('shcShare'), h.t('shcShareTitle'), `data-k="${h.esc(c.k)}"`) : ''}${R.remove ? act(h, S.ask === c.g ? 'bad sure' : 'bad', S.ask === c.g ? 'scGo' : 'gxAsk', S.ask === c.g ? 'alert' : 'trash', tx(h, S.ask === c.g ? 'sure' : 'remove'), tx(h, 'removeSub'), g) : ''}</div>`
        + (R.why ? `<p class="gx-why">${h.icon('lock')}<span>${te(h, 'why_' + R.why)}</span></p>` : '')
        + (R.moveWhy ? `<p class="gx-why">${h.icon('lock')}<span>${te(h, 'mvWhy_' + R.moveWhy)}</span></p>` : '');   // 1.2.7
    }
    return {id:ID(S.pop), label:name, cls:'gx-pop ' + tone(s.i) + (S.to === S.pop ? ' to' : ''), pic:scene, prev:!S.to && i > 0 ? S.order[i - 1] : '', next:!S.to && i >= 0 && i < S.order.length - 1 ? S.order[i + 1] : '',
      body:`<p class="oz-eyebrow gx-eyebrow">${h.icon(s.G === 'out' ? 'map' : 'folder')}<span>${h.esc(where)}</span></p><h3>${h.esc(name)}</h3>${sub ? `<p class="oz-sub">${h.esc(sub)}</p>` : ''}${body}`};
  }
  const go = id => { S.pop = id; S.ask = ''; S.to = ''; marks(); };
  // the card opened or closed (then only the card is drawn): the steps line follows, without drawing the page again
  function marks() {
    const ol = document.getElementById?.('gx-steps'), L = S.line; if (!ol || !L) return;
    const now = L.picked ? 4 : S.pop ? 3 : L.filtered ? 2 : 1;
    [...ol.children || []].forEach((li, k)=>{ const n = k + 1; li.setAttribute?.('class', now === n ? 'now' : now > n ? 'done' : ''); li.setAttribute?.('aria-current', now === n ? 'step' : 'false'); });
  }
  const closed = () => go('');
  function open(tok, h, el) { go(tok); window.PopCard?.open(api, h, el); if (!window.PopCard) h.render(); }
  // the card shows something else now: from its top, and the keyboard stays in it
  function top() { const b = document.getElementById?.('pop-body'), c = document.getElementById?.('pop-card'); if (b) b.scrollTop = 0; if (c) { c.scrollTop = 0; c.focus?.({preventScroll:true}); } }
  // the card at one part (a lamp of the frame was pressed): the part is brought into view, and its button there gets the
  // keyboard; a part with no button in the card (fitted, or another part in its place) leaves the keyboard on the card
  function partIn(k) {
    const c = document.getElementById?.('pop-card'), b = c?.querySelector?.(`[data-action="upPick"][data-up="${k}"]`), at = b || c?.querySelector?.(`.gx-up[data-up="${k}"]`);
    at?.scrollIntoView?.({block:'center', behavior:still() ? 'auto' : 'smooth'});
    if (b && !b.disabled) b.focus?.({preventScroll:true});
  }
  // another window opens in its place: that draw takes the card away
  function shut() { if (window.PopCard?.by() === api) { window.PopCard.reset(); closed(); } }
  // a new car stands in its garage: that garage is the picked one, and the car is brought into view if it is not
  const show = G => Object.assign(S, {at:String(G), f:'', q:'', n:FIRST});
  function reveal(tok) {
    const el = [...document.querySelectorAll?.('.gx-bay') || []].find(x=>x.dataset.tok === tok), r = el?.getBoundingClientRect?.();
    if (r && (r.top < 70 || r.bottom > (window.innerHeight || 0) - 80)) el.scrollIntoView?.({block:'center', behavior:still() ? 'auto' : 'smooth'});
  }

  // ---- the street slides; which arrows show is kept in S, so a redraw does not lose it
  function measure() {
    const row = document.getElementById?.('gx-doors'), box = document.getElementById?.('gx-row');
    if (!row || !box || S.wide || typeof row.scrollLeft !== 'number' || !(row.clientWidth > 0)) return;
    const l = row.scrollLeft > 6, r = row.scrollLeft + row.clientWidth < row.scrollWidth - 6, ends = l && r ? 'mid' : l ? 'end' : r ? 'start' : 'none';
    if (ends !== S.ends) { box.classList?.remove?.('at-' + S.ends); box.classList?.add?.('at-' + ends); S.ends = ends; }
  }
  document.addEventListener?.('scroll', e=>{ if (e.target?.id === 'gx-doors') measure(); }, {capture:true, passive:true});
  window.addEventListener?.('resize', measure, {passive:true});

  function action(name, el, h) {
    if (!/^gx[A-Z]/.test(name || '')) return false;
    const d = el.dataset || {};
    if (S.undo && !/^gxUndo/.test(name)) S.undo = false;        // the question of Undo all goes with any other click here
    if (name === 'gxAt') { S.at = S.at === d.at && !S.f && !S.q ? '' : String(d.at || ''); S.f = ''; S.q = ''; S.n = FIRST; h.render(); return true; }
    if (name === 'gxShow') { const f = ['free', 'up', 'new'].includes(d.f) ? d.f : ''; S.f = S.f === f ? '' : f; S.at = ''; S.q = ''; S.n = FIRST; h.render(); return true; }
    if (name === 'gxMore') { S.n += MORE; h.render(); return true; }
    if (name === 'gxWide') { S.wide = !S.wide; h.render(); return true; }
    if (name === 'gxSlide') { const row = h.find('#gx-doors'); row?.scrollBy?.({left:(Number(d.d) < 0 ? -1 : 1) * Math.max(200, row.clientWidth * .82), behavior:still() ? 'auto' : 'smooth'}); return true; }
    if (name === 'gxOpen') { open(String(d.tok || ''), h, el); return true; }
    if (name === 'gxPart') { open(String(d.tok || ''), h, el); if (UPS.includes(d.up)) partIn(d.up); return true; }   // a lamp: the card, at that part
    if (name === 'gxAsk') { S.ask = String(d.g || ''); h.render(); return true; }
    if (name === 'gxMove') { S.to = S.to === d.g || h.blocked() ? '' : String(d.g || ''); S.ask = ''; h.render(); top(); return true; }
    if (name === 'gxTo') { const g = S.to; S.to = ''; if (g && g === S.pop) h.place(g, String(d.to || ''), Number(d.k)); h.render(); top(); return true; }
    if (name === 'gxUndo') { if (!h.blocked()) { S.undo = true; h.render(); h.find('[data-action="gxUndoGo"]')?.focus?.({preventScroll:true}); } return true; }   // asks first (review)
    if (name === 'gxUndoGo') { S.undo = false; if (h.blocked()) h.render(); else { h.undo(); h.find('#gx-steps')?.focus?.({preventScroll:true}); } return true; }   // both buttons are gone then: the keyboard stays on the steps line
    if (name === 'gxUndoNo') { S.undo = false; h.render(); h.find('[data-action="gxUndo"]')?.focus?.({preventScroll:true}); return true; }
    return false;
  }
  function input(el, h) { if (el.id !== 'gx-q') return false; S.q = el.value; S.n = FIRST; parts(h); if (S.line) { S.line.filtered = !!(S.at || S.f || S.q.trim()); marks(); } return true; }

  const api = Object.freeze({pane, ups, props, pop, go, closed, open, shut, show, reveal, action, input, measure, reset, at:()=>S.at, picture, tone, tx, upIcon, plate, UPS});
  window.GaragePage = api;
})();
