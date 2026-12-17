'use strict';
// Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
// additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
// Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
// Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
// NotHGM does not make, check or support it. See NOTICE.md.
// 1.2.7 Player & World (Trial): one category, calm groups that open one by one (engine/player_world.py).
//   POST /api/player {slot}       every part of the page, read when the category opens (nothing is written)
// app.js gives its helpers (ctx), draws pane() in the category and sends body() as /api/patch's 'player' (player_world's
// choice). What each part offers follows Save Garage's World and Guns tabs by NotHGM; the missables are this editor's own.
window.PlayerPage = ctx => {
  const {esc, icon, t, tv, money, render} = ctx;
  const x = (key, vars) => esc(tv(key, vars));
  const trial = () => `<em class="trial-chip">${esc(t('trialTag'))}</em>`;
  const WHO = {lucia:'Lucia', jason:'Jason'};
  const LV = ['muscle', 'cardio', 'focus'];
  const LV_KEY = {muscle:'pwStrength', cardio:'pwCardio', focus:'pwFocus'};
  const BARS = ['healthmax', 'staminamax', 'meleestaminamax', 'specialabilitymax'];
  const FOLDS = ['body', 'bars', 'place', 'phone', 'miss', 'guns'];
  const fresh = () => ({for:'', loading:false, error:'', D:null, P:{}});
  let S = fresh();
  const ui = {open:new Set(), q:''};

  function reset() { S = fresh(); }                                     // another save, or this one read again
  function clear() { S.P = {}; }                                        // Undo all: the picks only
  async function load() {
    const ask = S = Object.assign(fresh(), {for:ctx.file(), loading:true, P:S.for === ctx.file() ? S.P : {}});
    if (!ask.for) { ask.loading = false; ask.error = 'no save'; return; }
    try { ask.D = ctx.MOCK ? JSON.parse(JSON.stringify(window.PlayerDemoData ?? null)) : await ctx.request('player', {slot:ask.for}); if (!ask.D) throw new Error('demo'); }   // the demo has no engine: data a test puts there
    catch (e) { ask.error = String(e?.message || e?.code || e || 'error'); }
    if (S !== ask) return;                                              // an answer for a save that is not open any more
    ask.loading = false; render();
  }

  // ---- what is picked
  const P = () => S.P;
  const ok = part => S.D?.[part] && !S.D[part].problem;
  const lvNow = (who, a) => { const c = (S.D?.levels?.characters || []).find(c=>c.key === who); return a === 'weight' ? c?.weight?.value : c?.levels?.[a]?.value; };
  const lvWant = (who, a) => P().levels?.[who]?.[a] ?? lvNow(who, a);
  const topOf = (who, a) => a === 'weight' ? S.D?.levels?.weightMax ?? 3 : S.D?.levels?.charMax?.[who]?.[a] ?? 3;
  function setLevel(who, a, v) {
    const L = P().levels = P().levels || {}, c = L[who] = L[who] || {};
    if (v === lvNow(who, a)) delete c[a]; else c[a] = v;
    if (a === 'muscle' && lvWant(who, 'muscle') === topOf(who, 'muscle') && c.weight) delete c.weight;   // the top keeps the lowest weight
    if (!Object.keys(c).length) delete L[who];
    if (!Object.keys(L).length) delete P().levels;
  }
  const arr = k => P()[k] || [];
  function toggle(list, key, on) { const s = new Set(arr(list)); if (on) s.add(key); else s.delete(key); if (s.size) P()[list] = [...s]; else delete P()[list]; }
  function count() {
    const p = P(); let n = 0;
    for (const c of Object.values(p.levels || {})) n += Object.keys(c).length;
    for (const q of Object.values(p.lineUp || {})) n += q.length;
    n += (p.repair ? 1 : 0) + (p.time ? 1 : 0) + (p.teleport ? 1 : 0) + arr('contacts').length
      + (p.news ? 1 : 0) + (p.intros ? 1 : 0) + arr('missables').length;
    n += Object.keys(p.weapons?.standout || {}).length + Object.values(p.weapons?.extra || {}).reduce((a, l)=>a + l.length, 0);
    return S.for === ctx.file() ? n : 0;
  }
  function body() { return JSON.parse(JSON.stringify(P())); }

  // ---- the page
  const btn = (label, action, data = {}, cls = '', off = false) => `<button type="button" class="btn cx-btn ${cls}" data-action="${action}" ${Object.entries(data).map(([k, v])=>`data-${k}="${esc(v)}"`).join(' ')} ${off || ctx.blocked() ? 'disabled' : ''}>${label}</button>`;
  const warn = html => `<div class="cx-warn">${icon('alert')}<div>${html}</div></div>`;
  const check = (id, on, label, sub, data, off = false) => `<label class="cx-check" for="${id}"><input type="checkbox" id="${id}" ${Object.entries(data).map(([k, v])=>`data-${k}="${esc(v)}"`).join(' ')} ${on ? 'checked' : ''} ${off || ctx.blocked() ? 'disabled' : ''}><span>${label}${sub ? `<small>${sub}</small>` : ''}</span></label>`;
  const nothing = () => `<p class="cx-note">${x('pwNothing')}</p>`;
  const cant = part => `<p class="cx-note">${x('pwCant')}${S.D?.[part]?.problem ? ` <span class="mono">(${esc(S.D[part].problem)})</span>` : ''}</p>`;
  function fold(key, ic, title, state, picked, draw, his = true) {   // his: the part runs Save Garage's code (its credit beside it)
    const open = ui.open.has(key);
    return `<section class="cx-fold${open ? ' open' : ''}${picked ? ' on' : ''}"><button type="button" class="cx-fold-h" id="pw-f-${key}" data-action="pwFold" data-k="${key}" aria-expanded="${open}" ${open ? `aria-controls="pw-p-${key}"` : ''}><span class="cx-ic" aria-hidden="true">${icon(ic)}</span><span class="cx-fold-t"><b>${x(title)}</b>${trial()}</span>${picked ? `<span class="cx-fold-p">${icon('check')}${x('pwPicked')}</span>` : ''}<span class="cx-fold-s">${state}</span><span class="cx-chev" aria-hidden="true">${icon('chevron')}</span></button>${open ? `<div class="cx-fold-b" id="pw-p-${key}">${draw()}${his ? `<p class="cx-why pw-credit">${x('pwCredit')}</p>` : ''}</div>` : ''}</section>`;
  }
  const pad = n => String(n).padStart(2, '0');

  // Body and levels: strength, cardio, focus and weight, both copies, the body as the game writes it (levels.py); Repair body
  function levelSelect(who, a) {
    const top = topOf(who, a), now = lvNow(who, a), want = lvWant(who, a), lock = !!P().repair || (a === 'weight' && lvWant(who, 'muscle') === topOf(who, 'muscle'));
    const shown = a === 'muscle' ? 4 + 1 : a === 'weight' ? top + 1 : top + 1;   // the game's own count: five strength levels
    const opts = Array.from({length:top + 1}, (_, v)=>`<option value="${v}" ${v === want ? 'selected' : ''}>${x('pwLevelOf', {n:v + 1, of:shown})}${v === now ? ' · ' + x('pwNowS') : ''}</option>`).join('');
    return `<label class="pw-lv${want !== now ? ' on' : ''}" for="pw-${who}-${a}"><span>${x(a === 'weight' ? 'pwWeight' : LV_KEY[a])}</span><select id="pw-${who}-${a}" data-pw="lv" data-who="${who}" data-a="${a}" ${lock || ctx.blocked() || now == null ? 'disabled' : ''}>${opts}</select></label>`;
  }
  function bodyPart() {
    const L = S.D.levels;
    if (!ok('levels')) return cant('levels');
    const stuck = (L.characters || []).filter(c=>c.body?.needsRepair);
    const cards = (L.characters || []).map(c=>{ const who = c.key, top = lvWant(who, 'muscle') === topOf(who, 'muscle');
      return `<div class="pw-char"><b>${esc(WHO[who] || c.name)}</b>${LV.map(a=>levelSelect(who, a)).join('')}${c.weight ? levelSelect(who, 'weight') : ''}
        ${who === 'jason' ? `<small class="cx-why">${x('pwJasonTop', {n:topOf('jason', 'muscle') + 1})}</small>` : ''}${top && c.weight ? `<small class="cx-why">${x('pwTopWeight')}</small>` : ''}</div>`; }).join('');
    const repair = L.repair ? `${warn(`<p>${stuck.map(c=>x('pwStuck', {who:WHO[c.key]})).join(' ') || x('pwStuckAny')}</p>`)}
      ${check('pw-repair', !!P().repair, x('pwRepair'), x('pwRepairD') + ' ' + x('pwRepairOr'), {pw:'repair'}, !!P().levels)}` : '';
    return `${repair}<div class="pw-chars">${cards}</div><p class="cx-note">${x('pwBodyNote')}</p>`;
  }
  // Bars whose four copies disagree (growth.py 1.63.1 OUT OF STEP): Line them up
  const oosBars = () => (S.D?.growth?.characters || []).flatMap(c=>BARS.filter(q=>c.capacities?.[q]?.outOfStep && c.capacities[q].canLineUp).map(q=>({who:c.key, q, c:c.capacities[q]})));
  function barsPart() {
    const list = oosBars();
    if (!list.length) return nothing();
    return `<div class="pw-list">${list.map(({who, q, c})=>{ const to = Math.min(c.max || 100, Math.max(...c.copies)), on = (P().lineUp?.[who] || []).includes(q);
      return check(`pw-bar-${who}-${q}`, on, x('pwLineUp', {bar:t('pwBar_' + q), who:WHO[who], n:to}), x('pwBarCopies', {copies:c.copies.join(', ')}), {pw:'bar', who, q}); }).join('')}</div>`;
  }
  // Time of day (world.py: the clock and its two copies, the date stays) and where the save loads in (teleport.py's save spots)
  function placePart() {
    const C = S.D.clock, T = S.D.teleport, out = [];
    if (ok('clock')) {
      const w = P().time || {hour:C.hour, minute:C.minute}, mins = [...new Set([...Array.from({length:12}, (_, i)=>i * 5), C.minute, w.minute])].sort((a, b)=>a - b);
      out.push(`<div class="pw-row"><b>${x('pwTime')}</b><div class="pw-time"><select id="pw-hour" aria-label="${x('pwHour')}" data-pw="time" data-k="hour" ${ctx.blocked() ? 'disabled' : ''}>${Array.from({length:24}, (_, h)=>`<option value="${h}" ${h === w.hour ? 'selected' : ''}>${pad(h)}</option>`).join('')}</select><span>:</span><select id="pw-minute" aria-label="${x('pwMinute')}" data-pw="time" data-k="minute" ${ctx.blocked() ? 'disabled' : ''}>${mins.map(m=>`<option value="${m}" ${m === w.minute ? 'selected' : ''}>${pad(m)}</option>`).join('')}</select>${P().time ? btn(x('pwUndo'), 'pwUndoTime', {}, 'quiet') : ''}</div><small class="cx-why">${x('pwTimeNow', {time:pad(C.hour) + ':' + pad(C.minute)})}</small></div>`);
    } else out.push(cant('clock'));
    if (ok('teleport')) {
      const areas = [...new Set(T.spots.map(s=>s.area))];
      const name = s => `${t('pwSpot')}${s.what ? ': ' + s.what : ''}${s.n ? ' ' + s.n : ''}`;
      out.push(`<div class="pw-row"><b>${x('pwPlace')}</b><select id="pw-place" data-pw="place" ${ctx.blocked() ? 'disabled' : ''}><option value="">${x('pwPlaceKeep')}</option>${areas.map(a=>`<optgroup label="${esc(a)}">${T.spots.filter(s=>s.area === a).map(s=>`<option value="${esc(s.id)}" ${P().teleport === s.id ? 'selected' : ''}>${esc(name(s))}</option>`).join('')}</optgroup>`).join('')}</select>
        <small class="cx-why">${x('pwPlaceNow', {area:T.area, who:WHO[T.character] || T.character})} ${x('pwPlaceNote', {who:WHO[T.character] || T.character})}</small></div>`);
    } else out.push(cant('teleport'));
    return out.join('');
  }
  // Phone and shops (newsapp.py, shopintros.py, phonecontacts.py; 1.2.7: the radio is not on this page)
  function phonePart() {
    const D = S.D, rows = [];
    if (ok('news') && D.news.unread > 0) rows.push(check('pw-news', !!P().news, x('pwNews', {n:money(D.news.unread)}), '', {pw:'news'}));
    if (ok('intros') && D.intros.missing > 0) rows.push(check('pw-intros', !!P().intros, x('pwIntros', {n:money(D.intros.missing)}), x('pwIntrosD'), {pw:'intros'}));
    if (ok('contacts')) for (const c of D.contacts.restore || []) rows.push(check(`pw-c-${c.id}`, arr('contacts').includes(c.id), x('pwContact', {name:c.name}), x('pwContactD'), {pw:'contact', id:c.id}));
    return rows.length ? `<div class="pw-list">${rows.join('')}</div>` : nothing();
  }
  // Missed for good: the Rusty Anchor prize, the Delights Cap, the Key Lento yard sale (this editor's own, issue 433's PS5 test)
  const MISS = [['rustyAnchor', 'pwRusty', 'pwRustyD'], ['delightsCap', 'pwCap', 'pwCapD'], ['keyLento', 'pwLento', 'pwLentoD']];
  function missPart() {
    if (!ok('missables')) return cant('missables');
    const M = S.D.missables;
    return `<p class="cx-note">${x('pwMissD')}</p><div class="pw-list">${MISS.map(([k, n, d])=>{ const m = M[k] || {}, done = !!m.given;
      return m.problem ? `<p class="cx-note">${x(n)}: ${x('pwCant')}</p>` : check(`pw-m-${k}`, done || arr('missables').includes(k), x(n), done ? x('pwGiven') : x(d), {pw:'miss', k}, done); }).join('')}</div>`;
  }
  // Weapons (guns.py: his one Standout weapons list, and the Molotov, the Flash Grenade and five shop guns)
  function standoutRows() {
    const so = P().weapons?.standout || {}, q = ui.q.trim().toLowerCase();
    const list = S.D.weapons.standout.filter(w=>!q || (w.label + ' ' + (w.gunLabel || '')).toLowerCase().includes(q));
    return list.map(w=>check(`pw-w-${w.id}`, !!so[w.id], `${esc(w.label)}${w.ps5Tested ? ` <span class="cx-pill good">${x('pwPs5')}</span>` : ''}`, `${esc(w.gunLabel || '')} · ${x('pwFor_' + w.way)}${w.withGun?.length ? ' · ' + x('pwWithGun') : ''}`, {pw:'standout', id:w.id, way:w.way})).join('');
  }
  function gunsPart() {
    if (!ok('weapons')) return cant('weapons');
    const W = S.D.weapons, rows = standoutRows();
    const ex = ['lucia', 'jason'].map(who=>{ const l = W.extra?.[who] || []; return l.length ? `<div class="pw-char"><b>${esc(WHO[who])}</b>${l.map(g=>check(`pw-x-${who}-${g.id}`, (P().weapons?.extra?.[who] || []).includes(g.id), esc(g.label || g.id), '', {pw:'extra', who, id:g.id})).join('')}</div>` : ''; }).join('');
    return `<h4>${x('pwStandout')}</h4><p class="cx-note">${x('pwStandoutD', {n:money(W.standoutOwned || 0)})}</p>
      ${W.standout.length ? `<label class="cx-search pw-search"><input type="search" id="pw-q" data-pw="q" value="${esc(ui.q)}" placeholder="${x('pwSearch')}" aria-label="${x('pwSearch')}"></label><div class="pw-list" id="pw-standout">${rows || nothing()}</div>` : nothing()}
      <h4>${x('pwExtra')}</h4>${ex ? `<p class="cx-note">${x('pwExtraD')}</p><div class="pw-chars">${ex}</div>` : nothing()}`;
  }

  function pane() {
    const file = ctx.file();
    if (S.for !== file || (!S.D && !S.error)) { if (!S.loading || S.for !== file) void load(); return `<div class="cx pw" id="player"><p class="cx-note" role="status">${x('pwLoading')}</p>${ctx.skeleton(4)}</div>`; }
    if (!S.D) return `<div class="cx pw" id="player">${warn(`<p>${x('pwLoadBad')}</p><p class="mono">${esc(S.error)}</p>`)}${btn(x('pwRetry'), 'pwRetry', {}, 'quiet', false)}</div>`;
    const p = P(), D = S.D, n = k => Object.keys(p[k] || {}).length;
    const lvN = Object.values(p.levels || {}).reduce((a, c)=>a + Object.keys(c).length, 0) + (p.repair ? 1 : 0);
    const stuck = (D.levels?.characters || []).some(c=>c.body?.needsRepair);
    const phoneN = (D.news?.unread > 0 ? 1 : 0) + (D.intros?.missing > 0 ? 1 : 0) + (D.contacts?.restore?.length || 0);
    const missN = ['rustyAnchor', 'delightsCap', 'keyLento'].filter(k=>D.missables?.[k] && !D.missables[k].given && !D.missables[k].problem).length;
    const gunN = (D.weapons?.standout?.length || 0) + (D.weapons?.extra?.lucia?.length || 0) + (D.weapons?.extra?.jason?.length || 0);
    const bars = oosBars().length;
    return `<div class="cx pw" id="player"><p class="cx-note">${x('pwTrialNote')}</p><div class="cx-folds">
      ${fold('body', 'heart', 'pwBodyH', stuck ? x('pwStuckShort') : x('pwBodyS'), lvN > 0, bodyPart)}
      ${bars ? fold('bars', 'pulse', 'pwBarsH', x('pwBarsS', {n:bars}), n('lineUp') > 0, barsPart) : ''}
      ${fold('place', 'clock', 'pwTimeH', ok('clock') ? x('pwTimeNow', {time:pad(D.clock.hour) + ':' + pad(D.clock.minute)}) : '', !!(p.time || p.teleport), placePart)}
      ${fold('phone', 'phone', 'pwPhoneH', phoneN ? x('pwCanN', {n:phoneN}) : x('pwNothingS'), !!(p.news || p.intros || p.contacts), phonePart)}
      ${fold('miss', 'star', 'pwMissH', missN ? x('pwCanN', {n:missN}) : x('pwNothingS'), !!p.missables, missPart, false)}
      ${fold('guns', 'weapon', 'pwGunsH', gunN ? x('pwCanN', {n:gunN}) : x('pwNothingS'), !!p.weapons, gunsPart)}</div></div>`;
  }

  // ---- Review: one line per group, with what goes in
  function review() {
    const p = P(), D = S.D || {}, out = [];
    const add = (title, what) => out.push(`<li><span>${x('pwTab')}: ${x(title)} <small>· ${what.filter(Boolean).map(esc).join(', ')} <span class="trial">${esc(t('reviewTrial'))}</span></small></span><span class="mono"><b>+${Math.max(1, what.length)}</b></span></li>`);
    const lv = Object.entries(p.levels || {}).flatMap(([who, c])=>Object.entries(c).map(([a, v])=>`${WHO[who]} ${tv(a === 'weight' ? 'pwWeight' : LV_KEY[a])} ${v + 1}`));
    if (p.repair) lv.push(t('pwRepair'));
    if (lv.length) add('pwBodyH', lv);
    const bars = Object.entries(p.lineUp || {}).flatMap(([who, q])=>q.map(k=>`${WHO[who]} ${t('pwBar_' + k)}`));
    if (bars.length) add('pwBarsH', bars);
    const tp = [p.time ? `${t('pwTime')} ${pad(p.time.hour)}:${pad(p.time.minute)}` : '', p.teleport ? `${t('pwPlace')}: ${(D.teleport?.spots || []).find(s=>s.id === p.teleport)?.area || ''}` : ''];
    if (p.time || p.teleport) add('pwTimeH', tp);
    const ph = [p.news ? tv('pwNews', {n:money(D.news?.unread || 0)}) : '',
      p.intros ? tv('pwIntros', {n:money(D.intros?.missing || 0)}) : '', ...arr('contacts').map(id=>(D.contacts?.restore || []).find(c=>c.id === id)?.name || id)];
    if (ph.some(Boolean)) add('pwPhoneH', ph);
    if (arr('missables').length) add('pwMissH', arr('missables').map(k=>t(MISS.find(m=>m[0] === k)?.[1] || k)));
    const gs = [...Object.keys(p.weapons?.standout || {}).map(id=>(D.weapons?.standout || []).find(w=>w.id === id)?.label || id),
      ...Object.entries(p.weapons?.extra || {}).flatMap(([who, l])=>l.map(id=>`${(D.weapons?.extra?.[who] || []).find(g=>g.id === id)?.label || id} (${WHO[who]})`))];
    if (gs.length) add('pwGunsH', gs);
    return out.join('');
  }

  // ---- clicks and changes
  const ACTS = {
    pwFold(d) { if (ui.open.has(d.k)) ui.open.delete(d.k); else ui.open.add(d.k); render(); },
    pwRetry() { reset(); render(); },
    pwUndoTime() { delete P().time; render(); },
  };
  const FREE = new Set(['pwFold']);
  function click(action, el) {
    if (!Object.hasOwn(ACTS, action)) return false;
    if (FREE.has(action) || !ctx.blocked()) ACTS[action](el.dataset);
    return true;
  }
  function change(el) {
    const what = el.dataset?.pw, d = el.dataset || {};
    if (!what) return false;
    if (what === 'q') return input(el);
    if (ctx.blocked() || !S.D) { render(); return true; }
    const p = P();
    if (what === 'lv') { const v = Number(el.value); if (Number.isInteger(v) && v >= 0 && v <= topOf(d.who, d.a)) setLevel(d.who, d.a, v); }
    else if (what === 'repair') { if (el.checked && !p.levels) p.repair = true; else delete p.repair; }
    else if (what === 'bar') { const L = p.lineUp = p.lineUp || {}, s = new Set(L[d.who] || []); if (el.checked) s.add(d.q); else s.delete(d.q); if (s.size) L[d.who] = [...s]; else delete L[d.who]; if (!Object.keys(L).length) delete p.lineUp; }
    else if (what === 'time') { const C = S.D.clock, w = p.time || {hour:C.hour, minute:C.minute}, v = Number(el.value);
      if (Number.isInteger(v)) w[d.k === 'hour' ? 'hour' : 'minute'] = v;
      if (w.hour === C.hour && w.minute === C.minute) delete p.time; else p.time = {hour:w.hour, minute:w.minute}; }
    else if (what === 'place') { if (el.value && (S.D.teleport?.spots || []).some(s=>s.id === el.value)) p.teleport = el.value; else delete p.teleport; }
    else if (what === 'news' || what === 'intros') { if (el.checked) p[what] = true; else delete p[what]; }
    else if (what === 'contact') toggle('contacts', d.id, el.checked);
    else if (what === 'miss') toggle('missables', d.k, el.checked);
    else if (what === 'standout' || what === 'extra') {
      const W = p.weapons = p.weapons || {};
      if (what === 'standout') { const s = W.standout = W.standout || {}; if (el.checked) s[d.id] = d.way; else delete s[d.id]; if (!Object.keys(s).length) delete W.standout; }
      else { const e = W.extra = W.extra || {}, s = new Set(e[d.who] || []); if (el.checked) s.add(d.id); else s.delete(d.id); if (s.size) e[d.who] = [...s]; else delete e[d.who]; if (!Object.keys(e).length) delete W.extra; }
      if (!Object.keys(W).length) delete p.weapons;
    }
    render();
    return true;
  }
  function input(el) {                                                  // the weapon search changes its list in place
    if (el.dataset?.pw !== 'q') return false;
    ui.q = el.value.slice(0, 60);
    const box = ctx.root.querySelector('#pw-standout');
    if (box && ok('weapons')) box.innerHTML = standoutRows() || nothing();
    return true;
  }
  return {reset, clear, count, body, review, pane, click, change, input};
};
