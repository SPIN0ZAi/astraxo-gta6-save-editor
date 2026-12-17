'use strict';
// Contains material from VIce Studio by Loomirr, GPL-3.0 (https://github.com/Loomirr/VIceStudio): the way a piece goes on
// with its drawing data, and the data (engine/npcwear.py, engine/npcwear_data.py). Who wears each piece: Save Garage by
// NotHGM (https://github.com/NotHGM/save-garage), GPL-3.0. The page is Astra XO's own.
// 2026-12-16 "Clothes of characters" (Trial), on the Clothes page: pieces of other characters that no shop sells (Dook's
// cross-patch jeans C3EEC7E4 first), each with a "Put it on", and Dook's outfits in one click. The picks go to /api/patch
// as 'npcWear' [{inv, kit, state}]; the engine refuses with words and writes nothing it cannot check.
//   POST /api/npcwear {slot}   {offers: {characters: {lucia, jason}, outfits, credit}, save: [{inv, problem, worn, free, on}]}
// app.js gives its helpers (ctx), draws block(n) under the Clothes page and codeCard(n, hex) in the code card, and sends body().
window.NpcWearTab = ctx => {
  const {esc, icon, t, tv} = ctx;
  const WHO = ['Lucia', 'Jason'], KEY = ['lucia', 'jason'];
  const S = {for:'', loading:false, error:'', data:null, open:false};   // open: its group of the Clothes page is the one shown
  const pick = [new Map(), new Map()];                       // per character: kit -> state
  const x = (k, v) => esc(v ? tv(k, v) : t(k));
  const trial = () => `<em class="trial-chip">${esc(t('trialTag'))}</em>`;

  function load() {                           // only while the Clothes page is open: every tab of the editor is drawn at once
    const slot = ctx.file();
    if (!slot || (S.for === slot && (S.loading || S.data || S.error))) return;
    S.for = slot; S.loading = true; S.error = ''; S.data = null;
    const done = (data, error) => { if (S.for !== slot) return; S.loading = false; S.data = data; S.error = error; ctx.render(); };
    if (ctx.MOCK) { Promise.resolve().then(()=>done(window.SaveDemoNpcWear?.() || null, window.SaveDemoNpcWear ? '' : t('nwCantRead'))); return; }
    ctx.request('npcwear', {slot}).then(d=>done(d, ''), e=>done(null, ctx.errorText(e) || t('nwCantRead')));
  }
  function fresh() { if (S.for && S.for !== ctx.file()) { S.for = ''; S.data = null; S.error = ''; clear(); } }
  const offers = n => S.data?.offers?.characters?.[KEY[n]] || [];
  const piece = kit => [0, 1].map(n=>offers(n).find(p=>p.kit === kit)).find(Boolean);
  const save = n => (S.data?.save || []).find(c=>c.inv === n) || null;
  const onNow = (n, kit) => (save(n)?.on || []).find(o=>o.kit === kit && o.record === 'same' && o.row === 'worn');
  // the empty places the picks still need (a piece already on keeps its own place)
  const needs = n => [...pick[n].keys()].filter(k=>!(save(n)?.on || []).some(o=>o.kit === k && o.record !== 'none')).length;
  const room = n => (save(n)?.free || 0) - needs(n);
  const why = n => { const c = save(n); return !c ? '' : c.problem ? t('nwCantRead') : !c.worn ? tv('nwNotWorn', {who:WHO[n]}) : ''; };

  function put(n, kit, state) {               // one piece per wardrobe slot: a pick for the same slot takes the other one's place
    const p = piece(kit);
    if (!p) return;
    for (const k of [...pick[n].keys()]) if (piece(k)?.slot === p.slot) pick[n].delete(k);
    if (!onNow(n, kit) || onNow(n, kit).state !== state) pick[n].set(kit, state);
  }
  function wornBy(p) {
    const w = p.wearers || [], first = w.includes('Dook') ? 'Dook' : w[0] || '';
    return w.length > 1 ? tv('nwMore', {who:first, n:w.length - 1}) : first;
  }
  function card(n, p, k) {
    const on = pick[n].has(p.kit), now = onNow(n, p.kit), stop = ctx.blocked() || !!why(n) || (!on && !now && room(n) < 1);
    const mark = [t('nwS' + (p.slotName || 'Piece')), tv('nwWornBy', {who:wornBy(p)}), p.seen ? t('nwSeen') : ''].filter(Boolean).join(' · ');
    const btn = now && !on ? `<span class="ch-tag">${x('nwOn')}</span>`
      : `<button type="button" class="row-btn tt-ch-btn${on ? '' : ' tt-add'}" data-action="nwPick" data-kit="${esc(p.kit)}" data-who="${n}" aria-pressed="${on}" aria-label="${esc(tv(on ? 'nwUnpick' : 'nwPickOne', {name:p.name}))}" ${stop && !on ? 'disabled' : ''}>${icon(on ? 'undo' : 'plus')}${x(on ? 'nwBack' : 'nwPut')}</button>`;
    return `<div class="ch-card tt-ch nw-card${on ? ' on' : ''}${now ? ' now' : ''}" style="--pc:${['#ff2e88','#2be4f0','#ffb547','#b46bff','#3df0b0','#ff5a4d'][k % 6]}">`
      + `<div class="nw-glyph" aria-hidden="true">${icon('shirt')}${on ? `<span class="ch-tick">${icon('check')}</span>` : ''}</div>`
      + `<span class="ch-name">${esc(p.name)}</span><span class="ch-mark">${esc(mark)}</span><span class="ch-mark mono">${x('nwCode', {code:p.kit.toUpperCase()})}</span>${btn}</div>`;
  }
  function outfits(n) {
    const list = (S.data?.offers?.outfits || []).filter(o=>o.inv === n);
    return list.map(o=>{
      const all = o.pieces.every(p=>pick[n].get(p.kit) === p.state || (onNow(n, p.kit)?.state === p.state && !pick[n].has(p.kit)));
      const name = t('nwO_' + o.id) || o.name;
      return `<button type="button" class="row-btn nw-fit${all ? ' on' : ''}" data-action="nwOutfit" data-id="${esc(o.id)}" data-who="${n}" aria-pressed="${all}" ${ctx.blocked() || why(n) ? 'disabled' : ''}>${icon(all ? 'check' : 'hanger')}<span>${esc(name)} <small>${x('nwPieces', {n:o.pieces.length})}${o.seen ? ' · ' + x('nwSeen') : ''}</small></span></button>`;
    }).join('');
  }
  // its group button among the Clothes page's groups (the page's own look: an icon, the name, how many pieces)
  function chip() {
    fresh();
    if (!S.data && ctx.file() && ctx.shown()) load();
    const all = [0, 1].reduce((a, n)=>a + offers(n).length, 0), n = count();
    return `<i class="cl-div" aria-hidden="true"></i><button type="button" class="bx-cat nw-cat${S.open ? ' on' : ''}" data-action="nwOpen" aria-pressed="${S.open}" title="${x('nwTitle')}">${icon('shirt')}<span>${x('nwTitle')} <b class="trial-chip">${esc(t('trialTag'))}</b></span><small>${n ? `<b class="nw-n">+${n}</b> ` : ''}${all}</small></button>`;
  }
  // the block of that group, for character n (only Jason has pieces: the page shows his)
  function block(n) {
    fresh();
    const head = `<div class="pk-head">${icon('shirt')}<h3>${x('nwTitle')}</h3>${trial()}<small class="muted">${x('nwCredit')}</small></div><p class="muted small nw-say">${x('nwSay')}</p>`;
    if (!ctx.file()) return '';
    if (!S.data) { if (ctx.shown()) load(); return `<section class="group tt outfit-card nw" id="npcwear">${head}<p class="muted small">${esc(S.error || t('nwLoading'))}</p></section>`; }
    const list = offers(n);
    if (!list.length) return `<section class="group tt outfit-card nw" id="npcwear">${head}<p class="muted small">${x('nwNone', {who:WHO[n]})}</p></section>`;
    const stop = why(n), left = room(n);
    const line = stop ? `<p class="inline-error nw-why">${esc(stop)}</p>` : `<p class="muted small nw-room">${esc(left > 0 ? tv('nwFree', {n:left}) : t('nwFull'))}</p>`;
    return `<section class="group tt outfit-card nw" id="npcwear">${head}${line}<div class="nw-fits">${outfits(n)}</div>`
      + `<div class="ch-grid tt-chs">${list.map((p, k)=>card(n, p, k)).join('')}</div></section>`;
  }
  // the code card of the Clothes page's search, for a code of one of these pieces ('' for any other code)
  function codeCard(n, hex) {
    const kit = String(hex || '').toLowerCase();
    if (!/^[0-9a-f]{8}$/.test(kit)) return '';
    if (!S.data) { if (ctx.shown()) load(); return ''; }
    const p = piece(kit);
    if (!p) return '';
    const mine = offers(n).some(o=>o.kit === kit), on = pick[n].has(kit), now = onNow(n, kit), stop = ctx.blocked() || !!why(n) || (!on && !now && room(n) < 1);
    const act = !mine ? `<p class="muted small">${x('nwSwitch', {who:WHO[1 - n]})}</p>`
      : now && !on ? `<p class="muted small">${x('nwOn')}</p>`
      : `<div class="code-row"><button type="button" class="row-btn${on ? '' : ' primary'}" data-action="nwPick" data-kit="${esc(kit)}" data-who="${n}" aria-pressed="${on}" ${stop && !on ? 'disabled' : ''}>${icon(on ? 'undo' : 'plus')}${x(on ? 'nwBack' : 'nwPut')}</button></div>${why(n) ? `<p class="inline-error">${esc(why(n))}</p>` : ''}`;
    return `<div class="code-card on nw-code"><span class="code-i" aria-hidden="true">${icon('shirt')}</span><div class="code-main"><b>${esc(p.name)} ${trial()}</b>`
      + `<small>${x('nwCode', {code:kit.toUpperCase()})} · ${esc(tv('nwWornBy', {who:wornBy(p)}))} · ${x('nwTitle')}</small><p class="small nw-say">${x('nwSay')}</p>${act}<small class="muted">${x('nwCredit')}</small></div></div>`;
  }
  function click(action, el) {
    if (action === 'nwOpen') { S.open = true; ctx.render(); return true; }
    if (/^ward(Group|Reset|Filter)$/.test(action)) { S.open = false; return false; }   // another group of the page: its own handler goes on
    if (action !== 'nwPick' && action !== 'nwOutfit') return false;
    const n = Number(el.dataset.who) === 0 ? 0 : 1;
    if (ctx.blocked() || !S.data) return true;
    if (action === 'nwPick') {
      const kit = el.dataset.kit;
      if (pick[n].has(kit)) pick[n].delete(kit);
      else if (!why(n) && (room(n) > 0 || onNow(n, kit))) put(n, kit, '44e21c90');
    } else {
      const o = (S.data.offers?.outfits || []).find(f=>f.id === el.dataset.id && f.inv === n);
      if (o && !why(n)) {
        const all = o.pieces.every(p=>pick[n].get(p.kit) === p.state || (onNow(n, p.kit)?.state === p.state && !pick[n].has(p.kit)));
        if (all) for (const p of o.pieces) pick[n].delete(p.kit);
        else for (const p of o.pieces) put(n, p.kit, p.state);
      }
    }
    ctx.render();
    return true;
  }
  const count = () => pick[0].size + pick[1].size;
  const body = () => [0, 1].flatMap(n=>[...pick[n]].map(([kit, state])=>({inv:n, kit, state})));
  function review() {
    return [0, 1].map(n=>pick[n].size ? `<li><span>${x('nwReview', {who:WHO[n]})} <small>· ${[...pick[n].keys()].map(k=>esc(piece(k)?.name || k.toUpperCase())).join(', ')} <span class="trial">${esc(t('reviewTrial'))}</span></small></span><span class="mono"><b>${pick[n].size}</b></span></li>`
      + (room(n) < 0 ? `<li class="basket-items tt-warn"><span>${esc(WHO[n])}: ${x('nwFull')}</span></li>` : '') : '').join('');
  }
  function clear() { pick[0].clear(); pick[1].clear(); }
  function reset() { clear(); S.for = ''; S.data = null; S.error = ''; S.loading = false; S.open = false; }
  return {chip, block, isOpen:()=>S.open, codeCard, click, count, body, review, clear, reset};
};
