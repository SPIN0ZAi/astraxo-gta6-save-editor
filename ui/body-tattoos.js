'use strict';
// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
//
// 2026-12-16 Body Editor, its Tattoos tab (Trial; the owner: "add with it the hairs beards tattoos how they really work in
// game"). What a character wears, what the parlours sell, and the figure with all of it on: a tattoo picked here shows on the
// body at once, and with the mouse over a card it is tried on before it is picked.
//
// One truth: the picks are the Tattoo editor's (basket.tatAdd / tatOff, through the host), and so is the data (/api/tattoos,
// Save Garage's reading by NotHGM). Prepare changes sends them with the existing code. Nothing here keeps a copy.
// The pictures are Game8's ("via Game8.co" on each one, the link to its list on top). The body part is known, the exact spot is
// not in the game's files: the page says so (btSpot), ui/body3d/ink.js picks a place on that part.
//
//   window.BodyTattoos.tab(host, n, page)       the tab's HTML         .ink(host, n, saved)  what the figure shows: [{id, zone}]
//   .after(host, n)  ids worn after this edit   .count(host, n)        .rows(host, n)  lines for "Before -> after"
//   .drawn(r, page)  what ink.js could show     .action / .input(…) -> bool            .hook(root, page)  trying one on
// host: the app's bodyHost() (tats, loadTats, tatSnap, tatAll, tatNotes). page: ui/body-page.js's own helpers (PAGE).
(() => {
  const WHO_KEY = ['lucia', 'jason'], ZONES = ['head', 'torso', 'back', 'larm', 'rarm', 'lleg', 'rleg', 'legs', ''], STEP = 48;
  const CAMERA = {head: 'face', torso: 'upper', back: 'back', larm: 'arms', rarm: 'arms', lleg: 'legs', rleg: 'legs', legs: 'legs'};
  const S = {q: '', zone: 'all', show: STEP, tryOn: '', go: '', more: new Set()};
  let hooked = false, tryT = 0, cache = {d: null, m: null};

  const say = (host, key, vars) => window.BodyPage.words(host, key, vars), x = (host, key, vars) => host.esc(say(host, key, vars));
  const data = host => { const d = host.tats?.()?.data; return d && !d.problem && d.characters && Array.isArray(d.offer) ? d : null; };
  const me = (host, n) => { const c = data(host)?.characters[WHO_KEY[n]]; return c && !c.problem ? c : null; };
  const each = c => [...Object.entries(c?.have || {}), ...Object.entries(c?.otherHave || {})];
  const worn = c => each(c).filter(([, y]) => y.worn).map(([id]) => id), idle = c => each(c).filter(([, y]) => !y.worn).map(([id]) => id);
  function offer(host, n) {                                                           // id -> the parlour's tattoo, for one character
    const d = data(host); if (!d) return new Map();
    if (cache.d !== d) cache = {d, m: WHO_KEY.map(w => new Map(d.offer.filter(o => o.who === w && typeof o.id === 'string').map(o => [o.id, o])))};
    return cache.m[n];
  }
  const tat = (host, n, id) => offer(host, n).get(id) || {id, name: me(host, n)?.otherHave?.[id]?.name || null, style: null, zone: null};
  const full = (host, o) => (o.name || host.tv('ttNoName', {id: o.id})) + (o.style ? ` (${o.style})` : '');
  const zoneOf = o => ZONES.includes(o.zone) ? o.zone : '', place = (host, o) => host.t('ttZ' + (zoneOf(o) || 'none'));
  const pictured = o => !!(o && zoneOf(o) && o.pic && o.credit);
  function after(host, n) {                                                           // what is worn after this edit
    const c = me(host, n); if (!c) return [];
    const p = host.tatSnap(n), off = new Set(p.off);
    return [...new Set([...worn(c).filter(id => !off.has(id)), ...p.add])];
  }
  function ink(host, n, saved = false) {                                              // null: not read yet
    const c = me(host, n); if (!c) return null;
    const ids = saved ? worn(c) : after(host, n);
    if (!saved && S.tryOn && !ids.includes(S.tryOn)) ids.push(S.tryOn);
    return ids.map(id => tat(host, n, id)).filter(pictured).map(o => ({id: o.id, zone: o.zone}));
  }

  // ---- drawing
  const svg = d => `<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="${d}"/></svg>`;
  const EYE = 'M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12ZM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z';
  const pic = (host, o) => host.picBox('t', o) + (o.pic && o.credit ? `<span class="tt-credit">${host.esc(o.credit)}</span>` : '');
  function card(host, o, on, dis) {                                                   // one to add: the whole card is the button
    const name = full(host, o), id = host.esc(o.id);
    return `<button type="button" class="bd-hcard bt-card${on ? ' on' : ''}" id="bt-a-${id}" data-action="bdTat" data-id="${id}"${pictured(o) ? ` data-bt-try="${id}"` : ''} aria-pressed="${on}" aria-label="${host.esc(host.tv(on ? 'ttUnpick' : 'ttAddOne', {name}))}" ${dis ? 'disabled' : ''}>`
      + `<span class="bd-hpic bt-pic">${pic(host, o)}${on ? `<em class="bd-tag new">${host.esc(host.t('ttNew'))}</em>` : ''}</span><b>${host.esc(o.name || host.tv('ttNoName', {id: o.id}))}</b><small>${host.esc([o.style, place(host, o)].filter(Boolean).join(' · '))}</small></button>`;
  }
  // one the character has. state: '' worn, 'add' picked now, 'off' taken off now, 'idle' in the save but not on the body
  function row(host, n, id, state, dis) {
    const o = tat(host, n, id), name = full(host, o), i = host.esc(id), on = state === '' || state === 'add', can = !!me(host, n)?.have?.[id];
    const note = state === 'off' ? host.t('ttGone') : state === 'idle' ? host.t('ttNotWorn') : !pictured(o) ? say(host, 'btNoPic') : S.more.has(id) ? say(host, 'btNoRoom') : '';
    const btn = (action, word, label, key = 'm') => `<button type="button" class="ch-more bt-btn" id="bt-${key}-${i}" data-action="${action}" data-id="${i}" aria-label="${host.esc(label)}" ${dis ? 'disabled' : ''}>${host.esc(word)}</button>`;
    const main = state === 'add' ? btn('bdTat', host.t('ttBtnUndo'), host.tv('ttUnpick', {name})) : state === 'off' ? btn('bdTatOff', host.t('ttBtnUndo'), host.tv('ttKeep', {name})) : btn('bdTatOff', host.t('ttBtnRemove'), host.tv('ttTakeOff', {name}));
    return `<li class="bt-row${state ? ' is-' + state : ''}" id="bt-r-${i}"><span class="bt-mini" aria-hidden="true">${host.picBox('t', o)}</span><span class="bt-t"><b>${host.esc(name)}</b><small>${host.esc([place(host, o), state === 'add' ? host.t('ttNew') : ''].filter(Boolean).join(' · '))}</small>${note ? `<small class="bt-note">${host.esc(note)}</small>` : ''}</span>`
      + (on && pictured(o) && !S.more.has(id) ? `<button type="button" class="bd-ibtn small" id="bt-s-${i}" data-action="bdTatSee" data-id="${i}" aria-label="${x(host, 'btSee', {name})}" title="${x(host, 'btSee', {name})}">${svg(EYE)}</button>` : '')
      + (state === 'idle' && can ? btn('bdTatOn', host.t('ttBtnPut'), host.tv('ttPutOn', {name}), 'o') : '') + main + '</li>';
  }
  function tab(host, n) {
    const a = host.tats?.(), who = host.who[n], dis = host.blocked();
    const head = `<p class="muted small bd-credit">${host.esc(host.t('ttCredit'))} <button type="button" class="tt-src" data-action="openCredit" data-kind="t" data-id="game8">${host.esc(host.t('ttG8Link'))}</button></p>`;
    if (!a || (!a.data && !a.error)) { host.loadTats?.(); return head + `<p class="muted" role="status"><span class="bd-spin bt-spin" aria-hidden="true"></span> ${host.esc(host.t('ttLoading'))}</p>`; }
    const c = me(host, n);
    if (a.error || !c) return head + `<p class="bd-why">${host.esc(a.error || host.t('ttCantRead'))}</p>`;
    const p = host.tatSnap(n), add = new Set(p.add), off = new Set(p.off), has = worn(c), rest = idle(c).filter(id => !add.has(id)), own = new Set(each(c).map(([id]) => id));
    const notes = (host.tatNotes?.(n) || []).map(t => `<p class="bd-why small" role="note">${host.esc(t)}</p>`).join('');
    const on = has.map(id => row(host, n, id, off.has(id) ? 'off' : add.has(id) ? 'add' : '', dis)).concat([...add].filter(id => !has.includes(id)).map(id => row(host, n, id, 'add', dis))).join('');
    const wearing = `<section class="bd-sec" aria-labelledby="bt-w-h"><h3 id="bt-w-h">${host.esc(host.tv('ttWearing', {who}))} <small class="muted">${after(host, n).length}</small></h3>`
      + (on ? `<ul class="bt-rows">${on}</ul>` : `<p class="muted small">${host.esc(host.tv(rest.length ? 'ttNoneWorn' : 'ttNone', {who}))}</p>`)
      + (add.size + off.size > 1 ? `<button type="button" class="bd-link" id="bt-clear" data-action="bdTatClear" ${dis ? 'disabled' : ''}>${x(host, 'btUndoAll')}</button>` : '') + '</section>';
    const idles = rest.length ? `<section class="bd-sec" aria-labelledby="bt-i-h"><h3 id="bt-i-h">${host.esc(host.tv('ttIdle', {who}))}</h3><p class="muted small">${host.esc(host.t('ttIdleHow'))}</p><ul class="bt-rows">${rest.map(id => row(host, n, id, off.has(id) ? 'off' : 'idle', dis)).join('')}</ul></section>` : '';
    // the parlours' tattoos: by body part, by name; those with a picture first, then by name. A pick never moves a card
    const q = S.q.trim().toLowerCase(), all = [...offer(host, n).values()].filter(o => !own.has(o.id)), zones = ZONES.filter(z => all.some(o => zoneOf(o) === z));
    if (S.zone !== 'all' && !zones.includes(S.zone)) S.zone = 'all';
    const list = all.filter(o => (S.zone === 'all' || zoneOf(o) === S.zone) && (!q || full(host, o).toLowerCase().includes(q))).sort((r, s) => (pictured(s) ? 1 : 0) - (pictured(r) ? 1 : 0));
    const chip = (z, word) => `<button type="button" class="bd-chip${S.zone === z ? ' on' : ''}" id="bt-z-${z || 'none'}" data-action="bdTatZ" data-z="${z}" aria-pressed="${S.zone === z}">${host.esc(word)}</button>`;
    const search = `<input type="search" class="ch-q bd-q" id="bd-tat-q" maxlength="40" autocomplete="off" spellcheck="false" value="${host.esc(S.q)}" placeholder="${host.esc(host.t('ttSearch'))}" aria-label="${host.esc(host.t('ttSearch'))}">`;
    const chips = `<div class="bd-filters bt-zones" role="group" aria-label="${x(host, 'btPlace')}">${chip('all', say(host, 'btAll'))}${zones.map(z => chip(z, host.t('ttZ' + (z || 'none')))).join('')}</div>`;
    const cards = list.length ? `<div class="bd-hgrid">${list.slice(0, S.show).map(o => card(host, o, add.has(o.id), dis)).join('')}</div>${list.length > S.show ? `<button type="button" class="ch-more bt-more" id="bt-more" data-action="bdTatMore">${x(host, 'btMore', {n: Math.min(STEP, list.length - S.show)})}</button>` : ''}` : `<p class="muted small">${host.esc(host.t('ttNoMatch'))}</p>`;
    return head + `<p class="bd-note small">${x(host, 'btIntro')} ${x(host, 'btSpot')}</p>` + notes + wearing + idles
      + `<section class="bd-sec" aria-labelledby="bt-a-h"><h3 id="bt-a-h">${host.esc(host.tv('ttAdd', {who}))} <small class="muted">${list.length}</small></h3>${search}${chips}${cards}</section>`;
  }

  // ---- "Before -> after" and the numbers
  const count = (host, n) => { const p = host.tatSnap?.(n); return p ? p.add.length + p.off.length : 0; };
  function rows(host, n) {
    const p = host.tatSnap?.(n); if (!p) return [];
    return [...p.off.map(id => ['−', id]), ...p.add.map(id => ['+', id])].map(([mark, id]) => `<li><span>${x(host, 'btOne')}</span><span class="mono">${mark} ${host.esc(full(host, tat(host, n, id)))}</span></li>`);
  }

  // ---- changing: each is one step of the page's Undo
  function change(host, n, page, fn) {
    if (host.blocked() || !me(host, n)) return false;
    return page.step(host, n, () => {
      const p = host.tatSnap(n), add = new Set(p.add), off = new Set(p.off);
      if (fn(add, off) === false) return false;
      host.tatAll(n, {add: [...add], off: [...off]}); return true;
    });
  }
  function action(name, el, host, page) {
    const n = page.who(), id = el?.dataset?.id || '', c = me(host, n);
    switch (name) {
      case 'bdTat': {                                                                 // a card, or Undo of one picked now
        const now = new Set(host.tatSnap?.(n)?.add || []);
        if (!now.has(id) && !offer(host, n).has(id)) return true;
        const on = !now.has(id);
        if (change(host, n, page, (add, off) => { if (!add.delete(id)) { off.delete(id); add.add(id); } })) { S.go = on ? id : ''; S.tryOn = ''; page.soft(host); }
        return true;
      }
      case 'bdTatOff':                                                                // take off one that is worn (or back on)
        if (c && (c.have?.[id] || c.otherHave?.[id]) && change(host, n, page, (add, off) => { add.delete(id); if (!off.delete(id)) off.add(id); })) page.soft(host);
        return true;
      case 'bdTatOn':                                                                 // in the save, not on the body: put on
        if (c?.have?.[id] && change(host, n, page, (add, off) => { off.delete(id); add.add(id); })) { S.go = id; page.soft(host); }
        return true;
      case 'bdTatClear': if (change(host, n, page, (add, off) => { if (!add.size && !off.size) return false; add.clear(); off.clear(); })) page.soft(host); return true;
      case 'bdTatSee': page.stage()?.seeInk?.(id); return true;
      case 'bdTatZ': { const z = el.dataset.z; if (z !== 'all' && !ZONES.includes(z)) return true; S.zone = z; S.show = STEP; page.view(z === 'all' ? 'full' : CAMERA[z] || 'full'); page.redraw(host); return true; }
      case 'bdTatMore': S.show += STEP; page.redraw(host); return true;
      default: return false;
    }
  }
  function input(el, host, page) {
    if (el?.id !== 'bd-tat-q') return false;
    S.q = String(el.value).slice(0, 40); S.show = STEP; page.redraw(host); return true;
  }

  // ---- the figure: what ink.js could show (no room left, no picture), and the camera to a new one
  function drawn(r, page) {
    if (!r) return;                                                                   // a newer pick is on its way
    const more = new Set((Array.isArray(r.more) ? r.more : []).filter(id => id !== S.tryOn)), same = more.size === S.more.size && [...more].every(id => S.more.has(id));
    S.more = more;
    if (S.go) { const id = S.go; S.go = ''; if (r.drawn?.includes(id)) page.stage()?.seeInk?.(id); }
    if (!same) page.again();
  }
  // trying one on: the mouse stays a moment over a card (or the keyboard is on it). Never while the page is busy
  function tryIt(id, page) {
    clearTimeout(tryT);
    if (id === S.tryOn) return;
    tryT = setTimeout(() => { S.tryOn = id; page.feed(); }, id ? 110 : 60);
  }
  function hook(root, page) {
    if (hooked || !root?.addEventListener) return; hooked = true;
    const of = el => el?.closest?.('[data-bt-try]')?.dataset.btTry || '';
    root.addEventListener('pointerover', e => { if (e.pointerType === 'touch') return; const id = of(e.target); if (id || S.tryOn) tryIt(id, page); });
    root.addEventListener('focusin', e => { const id = e.target.matches?.(':focus-visible') ? of(e.target) : ''; if (id || S.tryOn) tryIt(id, page); });
    root.addEventListener('pointerleave', () => { if (S.tryOn || tryT) tryIt('', page); });
  }
  const reset = () => { clearTimeout(tryT); Object.assign(S, {q: '', zone: 'all', show: STEP, tryOn: '', go: '', more: new Set()}); };
  // another character or another tab: nothing is tried on, the list starts again
  const leave = () => { clearTimeout(tryT); Object.assign(S, {show: STEP, tryOn: '', go: ''}); };

  window.BodyTattoos = {tab, ink, after, count, rows, action, input, drawn, hook, reset, leave, has: (host, n, id) => offer(host, n).has(id), ready: host => !!data(host), name: (host, n, id) => full(host, tat(host, n, id))};
})();
