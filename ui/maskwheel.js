'use strict';
// 2026-12-16 Mask wheel (Trial): mascot heads and masks on the item wheel's mask list (engine/maskwheel.py), a block under
// the Outfits page. The names of the game's clothes come from Save Garage's data (Based on Save Garage by NotHGM,
// https://github.com/NotHGM/save-garage, GPL-3.0); the code is ours.
//   POST /api/maskwheel {slot}   each character's 3 rows, what is on now, what may be put on (read only)
// app.js gives its helpers (ctx), draws pane() under the Outfits page, counts count() as changes, lists review() in the
// review, and sends body() as /api/patch's 'maskWheel': [{inv, put | out}], each character's picks in the order they were
// picked (Lucia's first, then Jason's; the two lists do not touch each other). A row marked 'kept' holds a piece the game
// kept on the wheel after it left the wardrobe: it is not offered, so once taken off and prepared it cannot be put back.
window.MaskWheel = ctx => {
  const {esc, t, tv} = ctx;
  const WHO = ['lucia', 'jason'], NAME = {lucia:'Lucia', jason:'Jason'};
  const empty = () => ({lucia:[], jason:[]});
  let S = {for:'', loading:false, error:'', data:null, picks:empty(), who:'jason'};
  const trial = () => `<em class="trial-chip">${esc(t('trialTag'))}</em>`;
  const file = () => ctx.file() || '';

  async function load() {
    const f = file();
    if (!f || S.loading || (S.for === f && (S.data || S.error))) return;
    if (ctx.MOCK) { S = {...S, for:f, loading:false, error:'', data:window.SaveDemo.maskWheel()}; return; }
    const ask = S = {...S, for:f, loading:true, error:'', data:null, picks:empty()};
    await null;
    let got;
    try { got = {data:await ctx.request('maskwheel', {slot:f}), error:''}; }
    catch (e) { got = {data:null, error:e?.detail || e?.code || String(e)}; }
    if (S !== ask) return;                 // an answer for a save that is not open any more is dropped
    S = {...S, ...got, loading:false}; ctx.render();
  }
  const char = who => S.data?.characters?.[who] || null;
  const offerOf = (who, id) => (char(who)?.offer || []).find(o=>o.id === id);
  const nameOf = (who, id) => { const o = offerOf(who, id) || (char(who)?.rows || []).find(r=>r.item === id) || {}; const k = o.ours;
    return k ? t('mwHead_' + k) : (o.name || id); };
  // the rows as they will be after the picks, worked out as the engine does it: out empties the row, put fills the first empty one
  function after(who) {
    const rows = (char(who)?.rows || []).map(r=>({...r, was:r.item, keptWas:!!r.kept && !!r.item}));
    for (const p of S.picks[who]) {
      if (p.out) rows.forEach(r=>{ if (r.item === p.out) r.item = ''; });
      else if (!rows.some(r=>r.item === p.put)) { const r = rows.find(x=>!x.item); if (r) r.item = p.put; }
    }
    return rows;
  }
  function put(who, id) {
    const l = S.picks[who], i = l.findIndex(p=>p.out === id);
    if (i >= 0) l.splice(i, 1); else if (after(who).some(r=>!r.item) && !after(who).some(r=>r.item === id)) l.push({put:id});
  }
  function out(who, id) {
    const l = S.picks[who], i = l.findIndex(p=>p.put === id);
    if (i >= 0) l.splice(i, 1); else l.push({out:id});
  }
  const count = () => file() ? S.picks.lucia.length + S.picks.jason.length : 0;
  function body() {
    if (!count()) return null;
    return WHO.flatMap(who=>S.picks[who].map(p=>p.put ? {inv:who, put:p.put} : {inv:who, out:p.out}));
  }
  function review() {
    return WHO.map(who=>{ const l = S.picks[who]; if (!l.length) return '';
      return `<li><span>${esc(tv('mwReview', {who:NAME[who]}))} <small>· ${l.map(p=>p.put ? '+ ' + esc(nameOf(who, p.put)) : '− ' + esc(nameOf(who, p.out))).join(', ')} <span class="trial">${esc(t('reviewTrial'))}</span></small></span><span class="mono"><b>${l.length}</b></span></li>`; }).join('');
  }

  function rowHtml(who, r) {
    const id = r.item, gone = r.was && r.was !== id, added = id && id !== r.was;
    const label = id ? esc(nameOf(who, id)) : `<span class="muted">${esc(t('mwEmpty'))}</span>`;
    const marks = [id && r.on && !added ? `<em class="mw-chip">${esc(t('mwOnNow'))}</em>` : '', added ? `<em class="mw-chip mw-new">${esc(t('mwAdded'))}</em>` : '',
      gone ? `<small class="muted">${esc(tv('mwWas', {name:nameOf(who, r.was)}))}</small>` : '',
      r.keptWas && (gone || !added) ? `<small class="mw-kept">${esc(t('mwKept'))}</small>` : ''].join(' ');
    const btn = id ? `<button type="button" class="mw-btn" data-action="mwOut" data-who="${who}" data-id="${esc(id)}" id="mw-out-${who}-${r.row}">${esc(added ? t('mwUndo') : t('mwTakeOff'))}</button>`
      : gone ? `<button type="button" class="mw-btn" data-action="mwPut" data-who="${who}" data-id="${esc(r.was)}" id="mw-back-${who}-${r.row}">${esc(t('mwUndo'))}</button>` : '';
    return `<li class="mw-row${id ? '' : ' mw-free'}"><span class="mw-n">${r.row + 1}</span><span class="mw-name">${label} <small class="mono muted">${esc(id || '')}</small> ${marks}</span>${btn}</li>`;
  }
  function offerHtml(who, list, full) {
    const on = new Set(after(who).map(r=>r.item).filter(Boolean));
    return list.filter(o=>!on.has(o.id)).map(o=>`<li class="mw-offer"><span class="mw-name">${esc(o.ours ? t('mwHead_' + o.ours) : (o.name || o.id))} <small class="mono muted">${esc(o.id)}</small>${o.clips ? ` <em class="mw-chip mw-warn">${esc(t('mwClips'))}</em>` : ''}</span>`
      + `<button type="button" class="mw-btn" data-action="mwPut" data-who="${who}" data-id="${esc(o.id)}" id="mw-put-${who}-${esc(o.id)}"${full ? ' disabled' : ''}>${esc(t('mwPutOn'))}</button></li>`).join('');
  }
  function pane() {
    if (!file()) return '';
    void load();
    const head = `<div class="pk-head"><h3>${esc(t('mwTitle'))}</h3>${trial()}<small class="muted">${esc(t('mwCredit'))}</small></div>`
      + `<p class="small">${esc(t('mwWhat'))}</p><p class="small mw-tip"><b>${esc(t('mwTipHead'))}</b> ${esc(t('mwTip'))}</p>`;
    const wrap = x => `<section class="group mw" id="mask-wheel">${head}${x}</section>`;
    if (S.loading || (!S.data && !S.error)) return wrap(`<p class="muted small">${esc(t('mwLoading'))}</p>`);
    if (S.error || !S.data || S.data.problem) return wrap(`<p class="muted small">${esc(t('mwCantRead'))}${S.error ? ` (${esc(S.error)})` : ''}</p>`);
    const who = S.who, c = char(who);
    const sw = `<div class="mw-who" role="group">${WHO.map(w=>`<button type="button" class="mw-btn${w === who ? ' on' : ''}" data-action="mwWho" data-who="${w}" id="mw-who-${w}" aria-pressed="${w === who}">${esc(NAME[w])}${S.picks[w].length ? ` · ${S.picks[w].length}` : ''}</button>`).join('')}</div>`;
    if (!c || c.problem === 'layout_changed') return wrap(sw + `<p class="muted small">${esc(t('mwCantRead'))}</p>`);
    if (c.problem === 'no_mask_list') return wrap(sw + `<p class="small mw-none">${esc(tv('mwNoList', {who:NAME[who]}))}</p>`);
    const rows = after(who), full = !rows.some(r=>!r.item);
    const ours = (c.offer || []).filter(o=>o.ours), own = (c.offer || []).filter(o=>o.own);
    const oursHtml = offerHtml(who, ours, full), ownHtml = offerHtml(who, own, full);
    return wrap(sw + `<h4>${esc(tv('mwListOf', {who:NAME[who]}))}</h4><ol class="mw-rows">${rows.map(r=>rowHtml(who, r)).join('')}</ol>`
      + (full ? `<p class="small mw-full">${esc(t('mwFull'))}</p>` : '')
      + (oursHtml ? `<h4>${esc(t('mwOurs'))}</h4>${who === 'lucia' ? `<p class="small muted">${esc(t('mwLuciaNote'))}</p>` : ''}<ul class="mw-list">${oursHtml}</ul>` : '')
      + (ownHtml ? `<h4>${esc(t('mwOwn'))}</h4><ul class="mw-list">${ownHtml}</ul>` : ''));
  }
  function click(action, el) {
    if (!/^mw[A-Z]/.test(action)) return false;
    const who = el.dataset.who === 'lucia' ? 'lucia' : 'jason', id = el.dataset.id || '';
    if (action === 'mwWho') S.who = who;
    else if (action === 'mwPut' && id) put(who, id);
    else if (action === 'mwOut' && id) out(who, id);
    ctx.render();
    return true;
  }
  const clear = () => { S = {for:'', loading:false, error:'', data:null, picks:empty(), who:S.who}; };
  return {pane, count, body, review, click, clear, reset:clear, after:who=>after(who)};
};
