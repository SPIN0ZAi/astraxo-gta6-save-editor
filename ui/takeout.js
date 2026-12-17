'use strict';
// 1.2.7 "Take out" on the Clothes page (Trial; a user on Discord, 2026-12-15: "Option to get rid of some items in wardrobe").
// The engine says of every owned piece whether it can go: 'out' of /api/wardrobe_list is 'ok', or why it stays ('worn',
// 'outfit', 'story', 'other'; engine/take_out.py). This file draws that part of the page and keeps the picks. app.js gives
// its helpers (ctx), shows the filter and sends body() as /api/patch's 'takeout' {lucia: [8 hex, ...], jason: [...]}.
// The cards are the Clothes page's own (ui/clothes.css), with only the pieces the character owns on them: a click marks a
// piece (it goes out when the save is prepared), another click keeps it. Words: ui/takeout.locales.js; looks: ui/takeout.css.
window.TakeOut = ctx => {
  const {esc, icon, money, t, tv} = ctx, WORDS = window.TAKEOUT_COPY || {en:{}}, DOTS = 5, WIDE = 8;
  const say = (key, vars = {}) => String(WORDS[ctx.lang()]?.[key] ?? WORDS.en[key] ?? key).replace(/\{(\w+)\}/g, (all, k)=>vars[k] ?? all);
  const P = [new Set(), new Set()];                                                // the pieces that go out (item, 8 hex): Lucia's, Jason's
  const KEY = ['lucia', 'jason'], WHY = ['worn', 'outfit', 'story', 'other'];
  const can = x => x.out === 'ok', whyOf = x => WHY.includes(x.out) ? x.out : 'other';
  const once = x => can(x) && !!(x.more || x.locked || x.dropped);                 // it can go, but this page cannot add it again: our list lacks it, or holds it back
  const tag = x => can(x) ? once(x) ? say('w_once') : '' : say('w_' + whyOf(x));   // the word on a card, a dot and a line
  const mine = f => f.pieces.filter(x=>x.owned);                                   // of a garment, the colours this character has
  const full = x => x.famName ? `${x.famName} (${ctx.colour(x)})` : x.game ? String(x.game) : [x.name, ctx.text(x)].filter(Boolean).join(' · ');
  const trial = () => `<em class="trial-chip">${esc(ctx.trial())}</em>`;

  // ---- the picks
  const marked = n => ctx.list(n).some(x=>x.out);                                  // false: an engine or a wardrobe without it, the page then offers nothing
  const count = n => n === undefined ? P[0].size + P[1].size : P[n].size;
  const lines = () => (P[0].size ? 1 : 0) + (P[1].size ? 1 : 0);                   // one line of the Review each
  const body = () => Object.fromEntries([0, 1].filter(n=>P[n].size).map(n=>[KEY[n], [...P[n]]]));
  function put(n, list, on) {
    for (const x of list) if (!on) P[n].delete(x.item); else if (can(x)) { P[n].add(x.item); ctx.unwear(n, x); }
  }

  // ---- the page: what can go first (wardView of app.js made V and left only garments with an owned piece in it)
  const fits = (V, r, x) => x.owned && (V.hex ? x.item === V.hex : !V.q || ctx.fits(r, x, V.q));
  function view(V) {
    V.shown = V.shown.map(g=>[g.f.pieces.some(can) ? 0 : 1, g]).sort((a, b)=>a[0] - b[0]).map(x=>x[1]);
    const here = V.shown.flatMap(({r, f})=>f.pieces.filter(x=>fits(V, r, x)));     // with a search only the pieces that fit it themselves
    V.go = here.filter(can); V.stay = here.length - V.go.length;
    V.picked = {}; V.going = {};                                                   // the groups count what goes out here, not what was picked to add
    for (const x of ctx.list(V.n)) if (P[V.n].has(x.item)) { const k = ctx.group(x); V.going[k] = (V.going[k] || 0) + 1; }
  }
  function head(V) {
    // "Keep them all" and "Clear" would do the same when every pick is on the page: then only the first one stands here
    const n = V.n, who = ctx.who[n], left = V.go.filter(x=>!P[n].has(x.item)).length, off = ctx.blocked() ? 'disabled' : '';
    const all = V.go.length ? `<button type="button" class="cl-btn tk-all${left ? '' : ' on'}" data-action="tkAll" ${off}>${icon(left ? 'minus' : 'undo')}<span>${esc(say(left ? 'all' : 'keepAll'))} <b>${money(left || V.go.length)}</b></span></button>` : '';
    const clear = P[n].size && (left || P[n].size > V.go.length) ? `<button type="button" class="cl-btn quiet" data-action="tkClear" ${off}>${icon('x')}<span>${esc(t('catClear'))} <b>${money(P[n].size)}</b></span></button>` : '';
    return `<div class="bx-head cl-head tk-head"><h3>${esc(say('title',{who}))}</h3>${trial()}<small role="status">${esc([say('canGo',{n:money(V.go.length)}), V.stay ? say('stay',{n:money(V.stay)}) : ''].filter(Boolean).join(' · '))}</small><span class="cl-acts">${all}${clear}</span><p class="tk-lead">${esc(say('lead'))}</p></div>`;
  }
  const rgb = x => { const c = ctx.rgb(x); return c ? ` style="--sw:${c}"` : ''; };
  const plain = x => ctx.rgb(x) ? '' : ' plain';
  // a piece's own checkbox: ticked = it goes out. id: 'tp' on a card, 'tq' in the colours panel (both can show the same piece)
  function box(n, f, x, id, extra = '') {
    const on = P[n].has(x.item);
    return `<input type="checkbox" id="${id}-${n}-${x.item}" data-take="${n}:${x.item}" ${extra} aria-label="${esc(say('aria',{name:f.name, piece:ctx.colour(x)}) + (tag(x) && ` (${tag(x)})`))}" ${on ? 'checked' : ''} ${!can(x) || ctx.blocked() ? 'disabled' : ''}>`;
  }
  function card(V, {r, f}) {
    const n = V.n, O = mine(f), sel = P[n], go = O.filter(can), on = go.filter(x=>sel.has(x.item)).length, one = O.length === 1, pop = ctx.open(), open = pop?.key === f.key && pop.n === n, seen = ctx.seen(n, f);
    const cur = (V.hex && O.find(x=>x.item === V.hex)) || O.find(x=>x.i === seen) || go.filter(x=>sel.has(x.item)).pop() || (V.q && go.find(x=>fits(V, r, x))) || go[0] || O[0];
    const see = x => ` data-action="wardSee" data-piece="${x.i}" data-fam="${esc(f.key)}"`, is = sel.has(cur.item);
    const dot = x => { const has = sel.has(x.item);
      return `<label class="cl-dot${has ? ' on' : ''}${can(x) ? '' : ' off'}${x === cur && !one ? ' cur' : ''}${plain(x)}"${rgb(x)} title="${esc([ctx.colour(x), has ? say('goes') : '', tag(x)].filter(Boolean).join(' · '))}"${can(x) ? '' : see(x)}${one ? ' aria-hidden="true"' : ''}>${box(n, f, x, 'tp', one ? 'tabindex="-1"' : '')}<i aria-hidden="true"></i></label>`; };
    const dots = O.length > DOTS ? [...go, ...O.filter(x=>!can(x))].slice(0, DOTS - 1) : O;
    const more = O.length > dots.length ? `<button type="button" class="cl-more" data-action="wardColours" data-fam="${esc(f.key)}" aria-label="${esc(tv('wdShowAll',{n:O.length}))}">+${O.length - dots.length}</button>` : '';
    const colour = ctx.colour(cur), many = tv('wdColours',{n:O.length});
    const note = one ? is ? say('goes') : colour === f.name ? ctx.groupName(r.group) : colour : on ? say('some',{n:on, m:O.length}) : O.some(x=>x.i === seen) ? colour : many;
    const mark = `<span class="bx-mark ${on ? 'tk-mark' : go.length ? 'no' : 'tk-lock'}" aria-hidden="true">${icon(on || go.length ? 'minus' : 'lock')}</span>`;
    const id = `cb-${n}-${f.id}`, hit = one && can(cur)
      ? `<button type="button" class="bx-hit" id="${id}" data-action="tkPick" data-item="${cur.item}" aria-pressed="${is}" aria-label="${esc([say('aria',{name:f.name, piece:colour}), once(cur) ? say('y_once') : ''].filter(Boolean).join('. '))}" title="${esc([f.name, once(cur) ? say('y_once') : ''].filter(Boolean).join(' · '))}" ${ctx.blocked() ? 'disabled' : ''}></button>`
      : `<button type="button" class="bx-hit" id="${id}" data-action="wardColours" data-fam="${esc(f.key)}" aria-expanded="${open}" aria-label="${esc([f.name, one ? colour : many, tag(cur)].filter(Boolean).join(', '))}" title="${esc(f.name)}"></button>`;
    return `<div class="cl-cell${open ? ' cl-open' : ''}"><article class="bx-card cl-card tk-card${on ? ' on' : ''}${go.length ? '' : ' tk-stay'}"><div class="bx-pic">${ctx.art(n, cur)}${tag(cur) ? `<span class="bx-tag">${esc(tag(cur))}</span>` : ''}${mark}</div><b class="bx-name">${ctx.name(f)}</b><span class="bx-note${on ? ' on' : ''}">${esc(note)}</span><div class="cl-dots"${one ? '' : ` role="group" aria-label="${esc(f.name)}"`}>${dots.map(dot).join('')}${more}</div>${hit}</article>${open ? panel(n, f, O, go, cur, see) : ''}</div>`;
  }
  const wide = f => mine(f).length > WIDE;                                          // many colours: the panel has two columns
  function panel(n, f, O, go, cur, see) {
    const sel = P[n], left = go.filter(x=>!sel.has(x.item)).length;
    const line = x => { const has = sel.has(x.item), sub = [has ? say('goes') : '', tag(x), x.cut].filter(Boolean).join(' · ');
      return `<label class="cl-line${has ? ' on' : ''}${can(x) ? '' : ' off'}${x === cur ? ' cur' : ''}" title="${esc([ctx.colour(x), sub].filter(Boolean).join(' · '))}"${can(x) ? '' : see(x)}>${box(n, f, x, 'tq')}<i class="cl-sw${plain(x)}"${rgb(x)} aria-hidden="true"></i><span class="cl-line-t"><b>${esc(ctx.colour(x))}</b>${sub ? `<small>${esc(sub)}</small>` : ''}</span><span class="cl-line-s" aria-hidden="true">${icon(can(x) ? 'minus' : 'lock')}</span></label>`; };
    const all = go.length > 1 ? `<button type="button" class="cl-btn tk-all${left ? '' : ' on'}" data-action="tkFam" data-fam="${esc(f.key)}" ${ctx.blocked() ? 'disabled' : ''}>${icon(left ? 'minus' : 'undo')}<span>${esc(left ? say('fam',{n:left}) : say('keep'))}</span></button>` : '';
    const why = !tag(cur) ? '' : `<div class="cl-pop-f"><p class="cl-why">${icon(can(cur) ? 'info' : 'lock')}<span>${O.length > 1 ? `<b>${esc(ctx.colour(cur))}</b>` : ''}${esc(say(can(cur) ? 'y_once' : 'y_' + whyOf(cur),{who:ctx.who[n]}))}</span></p></div>`;
    return `<div class="cl-pop tk-pop${wide(f) ? ' wide' : ''}${ctx.open()?.right ? ' right' : ''}" role="group" tabindex="-1" aria-label="${esc(f.name)}"><div class="cl-pop-h"><span><b>${esc(f.name)}</b><small>${esc(O.length === 1 ? t('wdColour1') : tv('wdColours',{n:O.length}))}</small></span>${all}<button type="button" class="cl-x" data-action="wardColours" data-fam="${esc(f.key)}" aria-label="${esc(t('ostClose'))}">${icon('x')}</button></div><div class="cl-lines">${O.map(line).join('')}</div>${why}</div>`;
  }
  // the quiet line under the cards: why some pieces stay
  const info = (n, open) => `<button type="button" class="cl-info" data-action="wardInfo" aria-expanded="${open}" title="${esc(say('whyLong',{who:ctx.who[n]}))}">${icon('info')}<span>${esc(say('why'))}</span></button>${open ? `<p class="cl-info-t">${esc(say('whyLong',{who:ctx.who[n]}))}</p>` : ''}`;

  // ---- clicks. The card is drawn again and pops; "all" and "clear" draw the page again
  const pieceOf = (n, item) => ctx.list(n).find(x=>x.owned && x.item === item);
  function toggle(n, item, on, el) {
    const x = pieceOf(n, item); if (!x || ctx.blocked()) return;
    ctx.see(n, x); put(n, [x], on); ctx.paint(el); if (on) ctx.pop(el);
  }
  function click(action, el) {
    if (!/^tk[A-Z]/.test(action)) return false;
    const n = ctx.now();
    if (ctx.blocked()) return true;
    if (action === 'tkPick') toggle(n, el.dataset.item, !P[n].has(el.dataset.item), el);
    else if (action === 'tkFam') { const f = ctx.find(n, el.dataset.fam), go = f ? mine(f).filter(can) : [], on = go.some(x=>!P[n].has(x.item)), hit = el.closest?.('.cl-cell')?.querySelector?.('.bx-hit') || el; put(n, go, on); ctx.paint(el); if (on) ctx.pop(hit); }
    else if (action === 'tkAll') { const go = ctx.view()?.go || []; put(n, go, go.some(x=>!P[n].has(x.item))); ctx.paint(el, true); }
    else if (action === 'tkClear') { P[n].clear(); ctx.paint(el, true); }
    return true;
  }
  function change(el) {                                                             // a dot on a card, a line of the colours panel
    const m = /^([01]):([0-9a-f]{8})$/.exec(el?.dataset?.take || ''); if (!m) return false;
    toggle(Number(m[1]), m[2], !!el.checked, el); return true;
  }

  // ---- the Review list, the Upload step
  function review() {
    return [0, 1].filter(n=>P[n].size).map(n=>{ const names = [...P[n]].slice(0, 4).map(it=>{ const x = pieceOf(n, it); return x ? full(x) : it.toUpperCase(); }), far = ctx.list(n).filter(x=>P[n].has(x.item) && once(x)).length;
      return `<li><span>${esc(say('review',{who:ctx.who[n]}))} <small>· ${esc(names.join(', '))}${P[n].size > 4 ? ' …' : ''}${far ? ` · ${esc(say('far',{n:money(far)}))}` : ''} <span class="trial">${esc(ctx.trialTag())}</span></small></span><span class="mono"><b>−${money(P[n].size)}</b></span></li>`; }).join('');
  }
  // clothes that were to go and had to stay (the engine names them: slot.stayed), because the same Prepare wears or saves them
  function stayed(s) {
    const list = Array.isArray(s?.stayed) ? s.stayed : []; if (!list.length) return '';
    const text = list.slice(0, 20).map(x=>`${x.name} (${ctx.who[KEY.indexOf(x.who)] || x.who}, ${say('w_' + (WHY.includes(x.why) ? x.why : 'other'))})`).join(', ');
    return `<p class="muted small tk-stayed" role="note">${icon('info')}<span>${esc(say('stayed',{list:text}))}${list.length > 20 ? ' …' : ''}</span></p>`;
  }
  return {label:()=>say('label'), kind:()=>say('kind'), can:marked, count, lines, body, view, head, card, wide, info, click, change, review, stayed,
    keep:(n, x)=>P[n].delete(x.item),                                               // "Wear it now" on a piece that was to go: it stays
    clear:()=>{ P[0].clear(); P[1].clear(); }};
};
