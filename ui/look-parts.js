'use strict';
// Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
// additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
// Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage; NotHGM does not
// make, check or support it. See NOTICE.md.
//
// 1.2.7 Parts from other characters (Trial; engine/look_parts.py): one hair, beard, brows or lashes, or a character's
// tattoo set, on Lucia or Jason, while face and body stay their own. A closed area "From other characters" in the Hair
// editor (hairTab in app.js), and the same area for any page that calls it:
//   window.LookParts.html(n, host)        the area for character n (0 Lucia, 1 Jason) as HTML
//   window.LookParts.click(el, host)      a click on an element with data-action="lp..." (true: handled)
//   window.LookParts.input(el, host)      typing in its search (true: handled)
//   window.LookParts.body()               /api/patch's 'parts', or null
//   window.LookParts.count(), review(host), reset()
// host: {t, tv, esc, icon, blocked, slot, request, render}. All state is here; text from the engine goes through esc().
(() => {
  const WHO = ['lucia', 'jason'], NAMES = ['Lucia', 'Jason'], SHOW = 24;
  const S = {for:null, data:null, loading:false, error:'', q:'', kind:['hair', 'hair'], open:false, more:0,
    on:[new Map(), new Map()], off:[new Set(), new Set()]};
  function reset() { S.for = null; S.data = null; S.loading = false; S.error = ''; S.q = ''; S.more = 0; S.on.forEach(m=>m.clear()); S.off.forEach(s=>s.clear()); }

  async function load(h) {
    if (S.loading || (S.for === h.slot && (S.data || S.error))) return;
    if (S.for !== h.slot) { reset(); }
    S.for = h.slot; S.loading = true;
    const ask = h.slot;
    let data = null, error = '';
    try { data = await h.request('look_parts', {slot:ask}); } catch (e) { error = e.detail || e.code || String(e); }
    if (S.for !== ask) return;                     // another save was opened meanwhile
    S.loading = false; S.data = data; S.error = error; h.render();
  }
  const entries = n => S.data?.offer?.[WHO[n]] || [];
  const byId = (n, id) => entries(n).find(e=>e.id === id);
  const charOf = n => (S.data?.characters || []).find(c=>c.who === WHO[n]);
  // "Raul's hair and 3 others"
  function title(h, e) {
    const base = h.tv('lpOf' + e.kind, {name:e.names[0]});
    return e.names.length > 1 ? h.tv('lpOthers', {what:base, n:e.names.length - 1}) : base;
  }
  function seen(h, e) {
    if (e.seen === 'look') return h.tv('lpSeenLook', {name:e.seenWith});
    if (e.seen) return h.t('lpSeen_' + e.seen);
    return h.t('lpNotTried');
  }
  function card(h, n, e, state, now) {
    const on = S.on[n].has(e.id), off = S.off[n].has(e.id), dis = h.blocked() ? 'disabled' : '';
    const marks = [h.t('lpK' + e.kind), e.kits.length > 1 ? h.tv('lpPieces', {n:e.kits.length}) : '', seen(h, e), e.guess ? h.t('lpGuess') : '']
      .filter(Boolean).join(' · ');
    const model = Object.values(e.models || {})[0];
    let btn = '';
    if (state === 'look') btn = `<small class="muted">${h.esc(h.t('lpOfLook'))}</small>`;
    else if (state === 'now') btn = `<button type="button" class="row-btn tt-ch-btn" data-action="lpOff" data-n="${n}" data-id="${h.esc(e.id)}" aria-pressed="${off}" ${dis}>${h.esc(off ? h.t('lpUndo') : h.t('lpTakeOff'))}</button>`;
    else btn = `<button type="button" class="row-btn tt-ch-btn${on ? '' : ' tt-add'}" data-action="lpPick" data-n="${n}" data-id="${h.esc(e.id)}" aria-pressed="${on}" ${dis}>${h.esc(on ? h.t('lpUndo') : h.t('lpPick'))}</button>`;
    const colour = state !== 'now' && on && e.kind === 'hair' && (e.colours || []).length
      ? `<div class="segmented lp-col" role="group">${['its', 'own'].map(c=>`<button type="button" class="seg ${S.on[n].get(e.id) === c ? 'on' : ''}" data-action="lpColour" data-n="${n}" data-id="${h.esc(e.id)}" data-colour="${c}" aria-pressed="${S.on[n].get(e.id) === c}" ${dis}>${h.esc(c === 'its' ? h.tv('lpColIts', {name:e.colourOf || e.names[0]}) : h.t('lpColOwn'))}</button>`).join('')}</div>` : '';
    const tag = state === 'now' ? `<span class="ch-tag">${h.esc(off ? h.t('lpGoing') : h.t('lpWearing'))}</span>` : on ? `<span class="ch-tag tt-tag-new">${h.esc(h.t('lpNew'))}</span>` : '';
    return `<div class="ch-card tt-ch lp-ch${on || off ? ' on' : ''}">${tag}<span class="ch-name">${h.esc(title(h, e))}</span>`
      + `<span class="ch-mark">${h.esc(marks)}</span>${model ? `<small class="muted mono lp-model">${h.esc(model)}</small>` : ''}`
      + (now && now.copy === false && state === 'now' ? `<small class="muted">${h.esc(h.t('lpNoCopy'))}</small>` : '')
      + (state === 'now' && e.kind === 'hair' ? `<small class="muted">${h.esc(h.t('lpHairNote'))}</small>` : '')
      + colour + btn + `</div>`;
  }
  function list(h, n) {
    const q = S.q.trim().toLowerCase(), kind = S.kind[n];
    const wearing = new Set((charOf(n)?.on || []).map(x=>x.id));
    const all = entries(n).filter(e=>!wearing.has(e.id) && (q ? e.names.some(x=>x.toLowerCase().includes(q)) || Object.values(e.models || {}).some(m=>m.includes(q)) : e.kind === kind));
    const top = all.filter(e=>S.on[n].has(e.id)).concat(all.filter(e=>!S.on[n].has(e.id)));
    const shown = top.slice(0, SHOW + S.more);
    if (!shown.length) return `<p class="muted small">${h.esc(h.t('lpNone'))}</p>`;
    return `<div class="ch-grid lp-grid">${shown.map(e=>card(h, n, e, '')).join('')}</div>`
      + (top.length > shown.length ? `<button type="button" class="row-btn" data-action="lpMore">${h.esc(h.tv('lpMoreN', {n:top.length - shown.length}))}</button>` : '');
  }
  function html(n, h) {
    const head = `<summary class="pk-head">${h.icon('user')}<h3>${h.esc(h.t('lpTitle'))}</h3><em class="trial-chip">${h.esc(h.t('trialTag'))}</em><small class="muted">${h.esc(h.t('lpCredit'))}</small></summary>`;
    const wrap = inner => `<details class="group tt lp" id="look-parts" ${S.open ? 'open' : ''}>${head}${inner}</details>`;
    if (!h.slot) return '';
    if (S.for !== h.slot || (!S.data && !S.error)) { void load(h); return wrap(`<p class="muted small">${h.esc(h.t('lpLoading'))}</p>`); }
    if (S.error || !S.data) return wrap(`<p class="muted small">${h.esc(S.error || h.t('lpCantRead'))}</p>`);
    const c = charOf(n);
    const about = `<p class="muted small car-note">${h.esc(h.tv('lpAbout', {who:NAMES[n]}))}</p>`;
    if (!c || c.problem) return wrap(about + `<p class="muted small">${h.esc(h.t('lpCantRead'))}</p>`);
    const nowCards = (c.on || []).map(x=>{ const e = byId(n, x.id); return e ? card(h, n, e, x.look ? 'look' : 'now', x) : ''; }).join('');
    const now = nowCards ? `<h4 class="tt-h">${h.esc(h.tv('lpNow', {who:NAMES[n]}))}</h4><div class="ch-grid lp-grid">${nowCards}</div>` : '';
    const kinds = (S.data.kinds?.[WHO[n]] || []).map(k=>`<button type="button" class="seg ${S.kind[n] === k && !S.q ? 'on' : ''}" data-action="lpKind" data-n="${n}" data-kind="${k}" aria-pressed="${S.kind[n] === k}">${h.esc(h.t('lpK' + k))}</button>`).join('');
    const search = `<div class="gf-search">${h.icon('search')}<input class="text-input" id="lp-search" type="search" placeholder="${h.esc(h.t('lpSearch'))}" aria-label="${h.esc(h.t('lpSearch'))}" autocomplete="off" spellcheck="false" value="${h.esc(S.q)}"></div>`;
    return wrap(about + now + `<h4 class="tt-h">${h.esc(h.tv('lpAdd', {who:NAMES[n]}))}</h4>${search}<div class="segmented" role="group">${kinds}</div><div id="lp-list">${list(h, n)}</div>`
      + `<div class="pk-foot"><small class="muted">${h.esc(h.t('lpTrial'))}</small></div>`);
  }
  function click(el, h) {
    const a = el.dataset.action;
    if (!a || !a.startsWith('lp')) return false;
    const n = Number(el.dataset.n), id = el.dataset.id;
    if (a === 'lpMore') S.more += SHOW;
    else if (a === 'lpKind') { S.kind[n] = el.dataset.kind; S.q = ''; S.more = 0; }
    else if (h.blocked()) return true;
    else if (a === 'lpPick') {
      const e = byId(n, id);
      if (!e) return true;
      if (S.on[n].has(id)) S.on[n].delete(id);
      else {
        if (['hair', 'beard', 'brows', 'lashes'].includes(e.kind)) for (const k of [...S.on[n].keys()]) if (byId(n, k)?.kind === e.kind) S.on[n].delete(k);
        S.on[n].set(id, e.kind === 'hair' ? 'its' : null);
      }
    } else if (a === 'lpColour') { if (S.on[n].has(id)) S.on[n].set(id, el.dataset.colour === 'own' ? 'own' : 'its'); }
    else if (a === 'lpOff') { if (S.off[n].has(id)) S.off[n].delete(id); else S.off[n].add(id); }
    h.render();
    return true;
  }
  function input(el, h) {
    if (el.id !== 'lp-search') return false;
    S.q = el.value; S.more = 0;
    const box = document.getElementById('lp-list'), n = Number(h.who ?? 0);
    if (box) box.innerHTML = list(h, n); else h.render();
    return true;
  }
  function body() {
    const out = {};
    [0, 1].forEach(n=>{
      const on = [...S.on[n]].map(([id, c])=>c ? {id, colour:c} : {id}), off = [...S.off[n]];
      if (on.length || off.length) out[WHO[n]] = {...(on.length ? {on} : {}), ...(off.length ? {off} : {})};
    });
    return Object.keys(out).length ? out : null;
  }
  const count = () => [0, 1].reduce((a, n)=>a + S.on[n].size + S.off[n].size, 0);
  function review(h) {
    return [0, 1].map(n=>{
      if (!S.on[n].size && !S.off[n].size) return '';
      const words = [...S.on[n].keys()].map(id=>'+ ' + (byId(n, id) ? title(h, byId(n, id)) : id)).concat([...S.off[n]].map(id=>'− ' + (byId(n, id) ? title(h, byId(n, id)) : id)));
      return `<li><span>${h.esc(h.tv('lpReview', {who:NAMES[n]}))} <small>· ${h.esc(words.join(', '))} <span class="trial">${h.esc(h.t('reviewTrial'))}</span></small></span><span class="mono"><b>${S.on[n].size + S.off[n].size}</b></span></li>`;
    }).join('');
  }
  // the area opens and closes by itself (details); remember it, so a new drawing keeps it as it was
  document.addEventListener('toggle', ev=>{ if (ev.target?.id === 'look-parts') S.open = ev.target.open; }, true);
  window.LookParts = {html, click, input, body, count, review, reset, kinds:n=>[...S.on[n].keys()].map(id=>byId(n, id)?.kind).filter(Boolean)};
})();
