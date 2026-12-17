'use strict';
// Clothing codes on the Clothes page (2026-12-04 Trial; 2026-12-16 its own file, the words in ui/codes.locales.js).
// Uses data from Save Garage by NotHGM (https://github.com/NotHGM/save-garage, GPL-3.0): the NPC pieces of its 1.63.1
// (engine/sgx163) and the list of garments a PS5 deletes. Based on Save Garage by NotHGM. Also data from Kerosene (MIT,
// ACDevkit and the Kerosene contributors; notice in engine/npcindexdata.py) and six.mics.dev (Mic Scripts).
//   card(n)  a code typed into the search: what it is (POST /api/wardrobe_lookup). A code no list knows can still be added
//            by hand into a place the user picks ("Add code", Trial), now with the warning that the game deleted every such
//            code we have seen. A piece only other characters wear ('npc', Dook's jeans C3EEC7E4) gets an honest card and no
//            button: who wears it, for which body, no shop sells it, what a console showed; the game deletes such a
//            wardrobe row at its next save.
//   worn(n)  a name typed into the search ("Dook", "Mandy", "police"): a short list "Worn by Dook" under the normal results
//            (POST /api/npc_pieces): each piece with its code, its kind, a copy button and the same badge. Display only.
// app.js gives its helpers (ctx) and the Clothes page's state (wardUi), draws card(n) and worn(n), and asks click() first.
window.CodesCard = ctx => {
  const {esc, icon, t, tv, button, picBox, wardUi, wardCode} = ctx;
  const x = (key, vars) => esc(tv(key, vars));
  const trial = () => `<em class="trial-chip">${esc(t('trialTag'))}</em>`;
  // a text with one part in bold: the part is put in after the words are escaped
  const bold = (key, vars, part, value) => x(key, {...vars, [part]:'\u0001'}).replace('\u0001', `<b>${esc(value)}</b>`);
  const who = n => ctx.who[n];

  // ---- the code card
  async function lookup(n, hex) {
    const key = `${ctx.selected()}:${n}:${hex}`;
    if (wardUi.code.key === key) return;
    wardUi.code = {key, hex, n, res:null, loading:true, err:'', slot:''};
    ctx.paint();
    try {
      const r = ctx.MOCK ? (window.SaveDemoCodes?.lookup(n, hex) || window.SaveDemo.lookup(n, hex)) : (await ctx.request('wardrobe_lookup',{slot:ctx.selected(),inv:n,q:hex})).result;
      if (wardUi.code.key !== key) return;
      wardUi.code.res = r || null; wardUi.code.slot = r?.suggest || '';
    } catch (error) { if (wardUi.code.key === key) wardUi.code.err = ctx.errors()[error.code] || error.code || 'failed'; }
    if (wardUi.code.key === key) { wardUi.code.loading = false; ctx.paint(); }
  }
  // what a console showed of an NPC piece, in a few words (badge) or a sentence (card); a try-on costume piece with no report
  // of its own (mascot heads, suits ...): players' reports on these differ, so never "nobody reported it"
  const seen = (c, long, tryon) => !c ? (tryon ? t(long ? 'cdNpcTryon' : 'cdTryonS') : long ? t('cdNpcUntested') : '') : c.seen === 'shown' ? (long ? tv('cdNpcShown', {platform:c.platform, ref:c.ref}) : tv('cdShownS', {platform:c.platform}))
    : (long ? tv('cdNpcNotShown', {platform:c.platform, ref:c.ref}) : tv('cdNotShownS', {platform:c.platform}));
  const bodyWord = p => p.made ? tv('cdBody', {who:p.made}) : p.other ? t('cdBodyOther') : '';
  function npcCard(n, r, H) {
    const by = (r.by || []).length ? tv('cdNpcBy', {names:r.by.join(', ') + (r.more ? ' ' + tv('cdMore', {n:r.more}) : '')}) : t('cdNpcByOthers');
    const body = r.made ? tv('cdNpcBody', {who:r.made}) + (r.made !== who(n) ? ' ' + tv('cdNpcNotHers', {who:who(n)}) : '') : r.other ? t('cdNpcBodyOther') : '';
    // outfitSeen: real saves hold it in Lucia's or Jason's saved outfits, so "the game swaps it out" is not said for it
    const lines = [by, body, t('cdNpcNoShop'), seen(r.console, true, r.tryon), t('cdNpcNoRow'), r.outfitSeen ? tv('cdNpcOutfitSeen', {who:r.outfitSeen}) : t('cdNpcOutfit')].filter(Boolean);
    const pic = r.pic ? `<span class="type-pic">${picBox('g', {pic:r.pic, credit:'via six.mics.dev (Mic Scripts)', square:true})}</span>` : `<span class="code-i" aria-hidden="true">${icon('lock')}</span>`;
    return `<div class="code-card on code-npc">${pic}<div class="code-main"><b>${esc(r.name || tv('cdCode', {code:H}))} <em class="code-npc-tag">${esc(t('cdNpcTag'))}</em> ${trial()}</b><small>${x('cdCodeOf', {code:H})}</small>`
      + `<ul class="code-facts">${lines.map(l=>`<li>${esc(l)}</li>`).join('')}</ul>`
      /* npcwear */
      + `<small class="code-trial">${esc(t('cdNpcTrial'))} ${esc(t('cdCredit'))}</small></div></div>`;
  }
  function card(n) {
    const hex = wardCode(wardUi.q), c = wardUi.code, mine = wardUi.custom[n];
    const picked = mine.size ? `<div class="code-picked"><b>${esc(t('cdPicked'))}</b> ${[...mine].map(([h, v])=>`<span class="code-chip">${esc(v.name || tv('cdCode', {code:h.toUpperCase()}))} <small>${esc(v.label)}</small><button type="button" class="code-x" data-action="wardCodeDel" data-code="${esc(h)}" aria-label="${x('cdRemove', {code:h})}" ${ctx.blocked() ? 'disabled' : ''}>×</button></span>`).join('')}</div>` : '';
    if (!hex) return picked;
    { const nw = ctx.npcWear?.(n, hex); if (nw) return picked + nw; }   // a piece of Clothes of characters (ui/npcwear.js): its own card, Put it on
    const say = (text, ic = 'info', extra = '') => picked + `<div class="code-card"><span class="code-i" aria-hidden="true">${icon(ic)}</span><p>${text}</p>${extra}</div>`;
    const H = hex.toUpperCase();
    if (c.key !== `${ctx.selected()}:${n}:${hex}`) { Promise.resolve().then(()=>lookup(n, hex)); return say(x('cdLooking', {code:H}), 'search'); }
    if (c.loading) return say(x('cdLooking', {code:H}), 'search');
    if (c.err) return picked + `<div class="code-card"><p class="inline-error">${esc(c.err)}</p></div>`;
    const r = c.res;
    if (!r) return say(x('cdOff'));
    // 2026-12-11: named as the list below names it ("Cross Trainers, White & Cream"); the lookup has the short name ("Sneakers")
    const y = r.state === 'catalog' && (wardUi.data[ctx.wardKey(n)] || []).find(z=>z.i === r.i);
    if (r.state === 'catalog') return say(bold('cdCatalog', {code:H}, 'name', y?.famName ? `${y.famName}, ${ctx.colourText(y)}` : r.name || t('cdAPiece')), 'check');
    if (r.state === 'owned') return say(x('cdOwned', {who:who(n), code:H}), 'check');
    if (r.state === 'other') return say(x('cdOther', {code:H, other:who(1 - n)}));
    if (r.state === 'dropped') return say(x('cdDropped', {code:H}), 'lock');
    if (r.state === 'layout') return say(x('cdLayout'), 'lock');
    if (r.state === 'npc') return picked + npcCard(n, r, H);
    if (mine.has(hex)) return say(x('cdIsPicked', {code:H}), 'check');
    const opts = (r.slots || []).map(z=>`<option value="${esc(z.slot)}" ${c.slot === z.slot ? 'selected' : ''}>${esc(z.label)}${z.slot === r.suggest ? ' ' + esc(t('cdSuggested')) : ''}</option>`).join('');
    const known = r.state === 'known';
    const about = known ? x('cdKnown', {made:r.made}) + (r.made !== who(n) ? ' ' + x('cdNotBody', {who:who(n)}) : '') : x('cdUnknown');
    const pic = known && r.pic ? `<span class="type-pic">${picBox('g', {pic:r.pic, credit:'via six.mics.dev (Mic Scripts)', square:true})}</span>` : `<span class="code-i" aria-hidden="true">${icon('hanger')}</span>`;
    return picked + `<div class="code-card on">${pic}<div class="code-main"><b>${esc(known && r.name ? r.name : tv('cdCode', {code:H}))} ${trial()}</b><small>${known && r.name ? x('cdCodeOf', {code:H}) + ' · ' : ''}${about}</small>
      <p class="code-warn">${icon('alert')}<span>${x('cdWarn')}</span></p>
      <div class="code-row"><select class="text-input code-slot" id="ward-code-slot" aria-label="${x('cdWhere')}">${c.slot ? '' : `<option value="" selected>${x('cdPickWhere')}</option>`}${opts}</select>${button(t('cdAdd'),'wardCodeAdd','row-btn primary',ctx.blocked() || !c.slot)}</div></div></div>`;
  }

  // ---- "Worn by": a character's name in the search
  const found = new Map();                 // words -> the answer (null: being asked), the last few
  const wornQ = () => { const q = String(wardUi.q || '').trim(); return !wardCode(q) && q.replace(/\s+/g, '').length >= 3 && q.length <= 60 ? q : ''; };
  async function ask(q) {
    found.set(q, null);
    if (found.size > 24) found.delete(found.keys().next().value);
    let r;
    try { r = ctx.MOCK ? window.SaveDemoCodes?.npcPieces(q) ?? null : (await ctx.request('npc_pieces', {who:q})).result; }
    catch { r = {failed:true}; }
    found.set(q, r || {none:true});
    if (wornQ() === q) ctx.paint();
  }
  const GROUPS = ['tops', 'full', 'bottoms', 'feet', 'under', 'acc', 'other'];
  function row(p) {
    const H = p.id.toUpperCase(), badge = [t('cdNpcTag'), bodyWord({made:p.body === 'lucia' ? who(0) : p.body === 'jason' ? who(1) : '', other:p.body === 'other'}), seen(p.console, false, p.tryon)].filter(Boolean).join(' · ');
    return `<li class="cw-row"><code class="cw-code">${esc(H)}</code><span class="cw-t"><b>${esc(p.kind)}</b><small>${esc(t('cdGroup_' + (GROUPS.includes(p.group) ? p.group : 'other')))} · ${esc(badge)}</small></span><button type="button" class="cw-copy" data-action="codeCopy" data-code="${esc(H)}" aria-label="${x('cdCopy', {code:H})}" title="${x('cdCopy', {code:H})}">${esc(t('cdCopyBtn'))}</button></li>`;
  }
  function worn() {
    const q = wornQ();
    if (!q) return '';
    if (!found.has(q)) { Promise.resolve().then(()=>{ if (!found.has(q)) void ask(q); }); return ''; }
    const r = found.get(q);
    if (!r || r.none || r.failed || !r.people?.length) return '';
    const people = r.people.map(w=>`<section class="cw-who"><h4>${x('cdWornBy', {name:w.name})} <small>${esc(tv('cdPieces', {n:w.count}))}</small></h4><ul class="cw-list">${w.pieces.map(row).join('')}</ul></section>`).join('');
    const more = [r.more ? tv('cdWornMore', {n:r.more}) : '', r.cut ? tv('cdWornCut', {n:r.cut}) : ''].filter(Boolean).join(' ');
    return `<div class="cw" id="npc-worn"><div class="cw-head"><h3>${esc(t('cdWornHead'))} ${trial()}</h3><p>${esc(t('cdWornNote'))}</p></div>${people}${more ? `<p class="cw-more">${esc(more)}</p>` : ''}<small class="code-trial">${esc(t('cdCredit'))}</small></div>`;
  }
  async function copyCode(code) {
    let ok = false;
    try { await navigator.clipboard.writeText(code); ok = true; }
    catch {
      try {
        const ta = document.createElement('textarea'); ta.value = code; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
        document.body.appendChild(ta); ta.select(); try { ok = document.execCommand('copy') !== false; } finally { ta.remove(); }
      } catch { ok = false; }
    }
    ctx.toast(tv(ok ? 'cdCopied' : 'cdCopyFail', {code}), ok ? 'ok' : 'error');
  }
  function click(action, el) {
    if (action !== 'codeCopy') return false;
    if (/^[0-9A-F]{8}$/.test(el.dataset.code || '')) void copyCode(el.dataset.code);
    return true;
  }
  return {card, worn, click};
};
