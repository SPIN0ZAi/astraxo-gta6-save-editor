'use strict';
// 2026-12-16 Outfit Studio 2, the "Fitting room" (Trial; the owner: "make it even more advanced ... I need everything to fit
// perfect on the body ... have a clean message, so the user doesn't get confused ... nice categories, nice catalogs"). It grew
// out of the Outfit editor of 2026-12-11 and the Outfit studio of 2026-12-10: the file, the ost* names and
// window.OutfitStudio stay. Astra XO by JazzBuzz, GPL-3.0.
//
// One page, three steps: pick an outfit, change its clothes, save (Outfits, Create has the Lucia/Jason switch). The data comes
// from POST /api/outfit_studio (engine/outfit_builder.py, read only). The picked outfit IS the look: every tap goes at once into
// the Outfit editor's basket (basket.oedit; the same as the save's own outfit takes it out again), the Outfit editor's own check
// (POST /api/outfit_editor_check) says by itself whether it can be saved, and Prepare changes writes it as 'outfitEditor'.
// Nothing here writes a save or decides what may be written. "Wear it now" is the Clothing tab's single-piece path.
//
// What answers the user: one line (#ost-say) says what every tap did, with Undo and Redo; the Save card names what can't be
// saved and has the button that fixes it; without either the line says what to do next.
//
// The parts beside it: ui/outfit-catalog.js (categories, colours, search, Surprise me: no page in it), ui/stage3d.js (the 3D
// figure), ui/outfit-stage.js (the flat board without 3D), ui/outfit-studio.locales.js (its new words).
//
// app.js hands in a host object (studioHost there) and calls embed(h, who), action(name, el, h), input(el, h),
// change(el, h) and after(root, h). No timers, no network of its own, no pictures but the page's picBox. A click draws only
// the parts that changed (h.redraw). The steps, the categories, the crop of the pictures and the words of the share line
// follow Save Garage 1.57.0's Outfit editor, the vest, head and photo tips its 1.61.0 (its ui/app.js and outfits.py,
// Copyright (C) 2026 NotHGM, github.com/NotHGM/save-garage, GPL-3.0 with the additional terms in NOTICE-SaveGarage), changed.
(() => {
  const PAGE = 36, DOTS = 9, MAX_LOOK = 60;                           // 36: whole rows of 2, 3, 4 and 6 cards
  const GENERIC = 'cbe62f7c', NONE = '00000000', BASE = '44e21c90';   // the name "Outfit", no name, the usual way of wearing
  const BRA = '3edc3c10', TOP = '025dd593', SWIM = '2d09b655';        // Lucia never wears a bra with a top in 145 game-written outfits (data)
  const HEX8 = /^[0-9a-f]{8}$/, WHO_KEY = ['lucia', 'jason'], CREDIT = 'via six.mics.dev (Mic Scripts)';
  const OC = window.OutfitCatalog, CATS = OC?.CATS || ['all'], FAV = 'astra.outfit.favs';
  // what belongs to one save: another save (reset) starts it again
  const blank = () => ({data:[null, null], cata:[null, null], sel:['now', 'now'], hist:[[], []], redo:[[], []], pick:[new Map(), new Map()], checks:new Map(), run:null, hide:[new Set(), new Set()], strict:new Set(),
    paste:{text:'', busy:false, res:null}, msg:null, say:null, place:null, pop:null, menu:'', cols:'', peek:'', lit3d:'', cmp:false, left:[], copied:null});
  const S = {n:0, cat:'all', sub:'', q:'', col:'', fam:'', group:'', owned:false, costume:false, favOn:false, every:false, tray:'', page:1, adv:false, how:false, notes:false, big:false, want:null, seek:null, wish:'', then:'', forSave:null, h:null, root:null,
    stage:null, stage3d:null, el3d:null, failed3d:false, key3d:'', hid3d:'', names3d:new Map(), miss3d:[], sim3d:[], bad3d:[], thumbs:new Map(), seen3d:null, favs:null, keys:false,
    box:new Map(), bare:new Set(), lit:null, bar:null, barSize:null, head:null, sur:false, ...blank()};
  // the page's line icons by category and kind; by body place for the flat board
  const CAT_ICON = {all:'grid', tops:'shirt', jackets:'jacket', bottoms:'trousers', full:'onepiece', shoes:'shoe', hats:'cap', masks:'cap', glasses:'glasses', jewellery:'gem', gloves:'glove', gear:'shield', under:'briefs', npc:'users', looks:'hanger'};
  const SUB_ICON = {jackets:'jacket', gilets:'jacket', hoodies:'jacket', socks:'sock', wrist:'clock', armour:'shield', badges:'star', bags:'folder'};
  const PLACE_ICON = {head:'cap', face:'glasses', top:'shirt', under:'briefs', hands:'glove', legs:'trousers', feet:'shoe', extras:'sparkle'};
  const PLACE_CAT = {head:'hats', face:'glasses', top:'tops', under:'under', hands:'jewellery', legs:'bottoms', feet:'shoes', extras:'gear'};
  const CAT_VIEW = {all:'full', looks:'full', full:'full', under:'full', tops:'top', jackets:'top', bottoms:'legs', shoes:'feet', hats:'face', masks:'face', glasses:'face', gloves:'hands'};
  const SUB_VIEW = {ears:'face', neck:'top', neckwear:'top', wrist:'hands', gloves:'hands', bags:'back', belts:'legs', holsters:'legs', armour:'top'};
  const iconOf = x => SUB_ICON[x?.sub] || CAT_ICON[x?.cat] || PLACE_ICON[x?.place] || 'hanger';
  const GLYPH = {eye:'<path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z"/><circle cx="12" cy="12" r="2.8"/>',
    copy:'<rect x="8.5" y="8.5" width="12" height="12" rx="2.5"/><path d="M15.5 8.5V6A2.5 2.5 0 0 0 13 3.5H6A2.5 2.5 0 0 0 3.5 6v7A2.5 2.5 0 0 0 6 15.500h2.5"/>', code:'<path d="M9 7l-5 5 5 5M15 7l5 5-5 5"/>',
    redo:'<path d="M15 14l5-5-5-5"/><path d="M20 9H10a6 6 0 0 0 0 12h3"/>', camera:'<path d="M4.500 8h3L9 5.500h6L16.500 8h3A1.500 1.500 0 0 1 21 9.500v8a1.500 1.500 0 0 1-1.500 1.500h-15A1.500 1.500 0 0 1 3 17.500v-8A1.500 1.500 0 0 1 4.500 8z"/><circle cx="12" cy="13.200" r="3.400"/>',
    big:'<path d="M9 4H4v5M15 4h5v5M9 20H4v-5M15 20h5v-5"/>', small:'<path d="M4 9h5V4M20 9h-5V4M4 15h5v5M20 15h-5v5"/>', compare:'<path d="M12 3.500v17"/><path d="M8.500 8L4.500 12l4 4M15.500 8l4 4-4 4"/>',
    mask:'<path d="M4 7.200c3.200-1.700 12.800-1.700 16 0 .4 6.300-2.700 10.800-8 12.800-5.300-2-8.400-6.500-8-12.800z"/><path d="M7.300 11.300c1.200-.9 2.700-.9 3.700.2M13 11.500c1-1.100 2.500-1.100 3.700-.2M9.800 15.600c1.400.8 3 .8 4.400 0"/>',
    bag:'<path d="M5.500 9.500h13L17.500 20h-11z"/><path d="M8.700 9.500V8a3.300 3.300 0 0 1 6.600 0v1.500M9.500 14h5"/>', heart:'<path d="M12 19.500S4.500 15 4.500 9.600A3.900 3.900 0 0 1 12 8a3.900 3.900 0 0 1 7.500 1.600C19.500 15 12 19.500 12 19.500z"/>'};
  const glyph = k => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${GLYPH[k]}</svg>`;
  const catIcon = (h, id) => id === 'masks' ? glyph('mask') : id === 'gear' ? glyph('bag') : h.icon(CAT_ICON[id]);

  // ---- drawing ----------------------------------------------------------------------------------------------------------
  // parts: [[selector, html], ...]; none: the whole editor. rest() gives the parts that follow right after the next picture,
  // so the clicked card answers at once, on a slow PC too. What also changes the page outside keeps h.render()
  const draw = (h, parts, rest) => h.redraw ? h.redraw(parts || [['#ost-app', page(h)]], rest) : h.render();
  const ready = h => { const d = dataOf(h, S.n)?.d; return d && !d.problem ? d : null; };
  const boardPart = h => use3d(h) ? [] : [['#ost-board', board(h, S.n)]];   // the 3D stage draws itself (after)
  const drawSay = h => { const d = ready(h); if (d && h.find('#ost-say')) draw(h, [['#ost-say', sayLine(h, S.n, d)]]); };
  function pickParts(h) {   // the categories, the cards and the flat board, which lights the open place
    const d = ready(h), V = d && view(h, S.n, d);
    return d ? [['#ost-areas', areas(h, S.n, V)], ['#ost-main', main(h, S.n, d, V)], ...boardPart(h)] : [];
  }
  function sideParts(h) {   // what follows from a change of the picked outfit
    const n = S.n, d = ready(h);
    return d ? [['#ost-outfits', outfits(h, n, d)], ['#ost-code', codeLine(h, n, d)], ['#ost-tools', tools(h, n, d)], ['#ost-look', lookPanel(h, n, d)], ['#ost-save', saveCard(h, n, d)], ['#ost-areas', areas(h, n, view(h, n, d))],
      ['#ost-adv', advanced(h, n, d)], ['#ost-space', space(h, n, d)], ['#ost-say', sayLine(h, n, d)], ...boardPart(h)] : [];
  }
  // a tap that changes the outfit: first the line that answers it and the cards that went on or off (no element comes or goes
  // there), then everything that follows from it, and the page's bar at the bottom (h.bar). also: ids of more pieces whose
  // cards changed; quiet: no answer, the line says what to do next (another outfit was picked)
  function tap(h, act, also = [], quiet = false) {
    const n = S.n, d = ready(h); if (!d) return;
    const looks = S.cat === 'looks' ? d.looks || [] : [], old = shot(h, n), was = new Set(old.kits.map(k=>k[0])), had = looks.filter(l=>lookOn(h, n, l));
    S.say = null; S.cmp = false; S.left = []; S.copied = null; S.head = null; S.sur = false;
    act();
    const a = quiet ? null : answer(h, n, old), same = old.sel === S.sel[n];
    if (a && S.head) a.head = S.head;
    if (!S.say) S.say = a; else if (S.say.step) { S.say.body = same && a?.head ? [a.head] : []; S.say.pic = same && a?.pic || ''; }   // Undo, Redo: what it took back, while it stays in the same outfit
    const now = new Set(ids(h, n)), ix = index(h, n), parts = [], add = (id, html) => { if (h.find('#' + id)) parts.push(['#' + id, html()]); };
    const gone = [...was].filter(x=>!now.has(x)), came = [...now].filter(x=>!was.has(x));
    add('ost-say', ()=>sayLine(h, n, d));
    for (const t of new Set([...gone, ...came, ...also].map(x=>ix.get(x)?.t).filter(Boolean))) add(cardId(n, t), ()=>card(h, n, t, now));
    for (const l of looks) if (had.includes(l) !== lookOn(h, n, l)) add(lookId(n, l), ()=>lookCard(h, n, l));
    const rest = () => { if (!ready(h)) return []; S.then = S.lead || 'row'; S.lead = ''; return h.bar?.() ? [] : sideParts(h); };
    if (parts.length) { draw(h, parts, rest); return; }
    const more = rest(); if (more.length) draw(h, more);
  }
  // the new row of the outfit is in view in its own list; the page itself never moves
  function toRow(h) {
    const r = h.find('.ost-look-row.pop'), l = r?.parentNode?.parentNode;
    if (!l || typeof r.offsetTop !== 'number' || typeof l.scrollTop !== 'number' || l.scrollHeight <= l.clientHeight) return;
    const a = r.getBoundingClientRect(), b = l.getBoundingClientRect();
    if (a.top < b.top) l.scrollTop += a.top - b.top - 6; else if (a.bottom > b.bottom) l.scrollTop += a.bottom - b.bottom + 6;
  }
  // another category, filter or search starts at its first card, also when the old list was scrolled far down
  const scroller = h => S.big ? h.find('#ost-app') : window;
  function toTop(h) {
    const y = h.find('#ost-main')?.getBoundingClientRect?.().top, bar = h.find('#ost-top');
    if (typeof y !== 'number' || !bar) return;
    const top = S.big ? h.find('#ost-app')?.getBoundingClientRect?.().top || 0 : 0, stick = (parseFloat(getComputedStyle(bar).top) || 0) + top;
    if (y < stick - 1) scroller(h)?.scrollBy?.(0, y - stick);
  }
  // where the categories do not all fit (a low window) the open one comes into view
  function toTab(h) {
    const row = h.find('#ost-areas'), on = row?.querySelector?.('.ost-tab.on');
    if (!on || (S.lit?.row === row && S.lit.cat === S.cat)) return;
    const a = row.getBoundingClientRect?.(), b = on.getBoundingClientRect?.(); if (!a || !b) return;
    S.lit = {row, cat:S.cat};
    if (b.top < a.top || b.bottom > a.bottom) row.scrollTop += b.top - a.top - (a.height - b.height) / 2;
  }
  // how much of the window the page's bar at the bottom covers (its rows differ by window and language): the parts that stay
  // in view end above it. On <html>, so a redraw of the page leaves it there
  function foot(root) {
    const bar = root?.querySelector?.('.action-bar') || null, css = document.documentElement?.style;
    if (bar === S.bar || typeof ResizeObserver !== 'function' || !css?.setProperty) return;
    S.barSize?.disconnect(); S.bar = bar; S.barSize = null;
    if (!bar) { css.removeProperty('--ost-foot'); return; }
    S.barSize = new ResizeObserver(()=>{ if (bar.isConnected) css.setProperty('--ost-foot', `${Math.round(bar.offsetHeight) + 28}px`); });
    S.barSize.observe(bar);
  }

  // ---- the answer line ----------------------------------------------------------------------------------------------------
  // 2026-12-16 (the owner: "have a clean message, so the user doesn't get confused"): one line that answers every tap, always in
  // view over the figure. S.say: {n, kind: on | off | ok | info | bad | step, head, body, pic, way, fix, full}; head, body and the
  // buttons' words are functions of the host, never finished text, so a switch of the language says them anew. Nothing to
  // answer: what to do next (guide)
  const tell = (n, kind, head, body = [], more = {}) => { S.say = {n, kind, head, body, ...more}; return false; };
  const tellNow = (h, ...x) => { tell(S.n, ...x); drawSay(h); };
  const shot = (h, n) => ({sel:S.sel[n], kits:cur(h, n).t.kits.map(k=>[k[0], k[1]])});
  const nameOf = (h, n, id) => { const i = info(h, n, id); return noName(i) ? `${kindText(h, i)} ${i.id}` : i.own || i.name; };
  // a costume or mission piece: nobody owns it, the place's "allow" lets it in (Trial)
  const costume = (h, n, id) => { const v = vOf(h, n, id); return v ? !!v.allow : S.data[n]?.d?.pieces?.[id]?.allow === true; };
  const noModel = (h, n, id) => use3d(h) && window.Stage3D?.hasModel?.(WHO_KEY[n], id3(info(h, n, id))) === false;
  function answer(h, n, was) {
    const now = shot(h, n), a = new Map(was.kits), b = new Map(now.kits), ix = index(h, n), left = S.left, to = S.copied, body = [];
    const came = [...b.keys()].filter(id=>!a.has(id)), gone = [...a.keys()].filter(id=>!b.has(id) && !left.includes(id)), turned = [...b.keys()].filter(id=>a.has(id) && a.get(id) !== b.get(id));
    const list = all => h=>listText(h, all.map(id=>info(h, n, id).name)), say = (kind, head, pic = '', way = '') => ({n, kind, head, body, pic, way});
    if (left.length) body.push(h=>h.tv('ostSayLoose', {list:list(left)(h)}));
    if (to) body.push(h=>h.tv('ostCopiedTo', {place:placeText(h, S.data[n].d, to), who:h.who[n]}));
    if (cur(h, n).wait) body.push(h=>h.t('ostSayPick'));
    if (!came.length && !gone.length && !turned.length) return body.length ? say(to ? 'ok' : 'info', null) : null;
    const one = came[0], old = gone[0];
    if (came.length === 1 && gone.length < 3) {
      const same = gone.length === 1 && !!ix.get(one) && ix.get(old)?.t === ix.get(one).t;   // another colour of the same style
      if (gone.length && !same) body.unshift(h=>h.tv('ostSayTook', {name:list(gone)(h)}));
      if (costume(h, n, one) && cur(h, n).t.allow) body.push(h=>h.t('ostSayCostume')); else if (vOf(h, n, one)?.proof === 'kind') body.push(h=>h.t('ostSayKind'));
      if (noModel(h, n, one)) body.push(h=>h.t('ostSayNo3d'));
      return say('on', same ? h=>{ const i = info(h, n, one); return h.tv('ostSayTone', {name:noName(i) ? nameOf(h, n, one) : i.name, tone:i.tone || i.own || h.t('ostNew')}); } : h=>h.tv('ostSayOn', {name:nameOf(h, n, one)}), one, one);
    }
    if (!came.length && gone.length === 1) return say('off', h=>h.tv('ostSayOff', {name:nameOf(h, n, old)}), old);
    if (!came.length && !gone.length) return say('on', h=>h.tv('ostSayWay', {name:nameOf(h, n, turned[0]), way:wayName(h, n, b.get(turned[0]))}), turned[0], turned[0]);
    if (!came.length) return say('off', h=>h.tv('ostSayOffN', {n:gone.length}));
    return say('on', h=>h.tv('ostSayMany', {on:came.length, off:gone.length}));
  }
  function guide(h, n, d) {
    const c = cur(h, n), who = h.who[n], tip = (text, fix = [], kind = 'tip', cls = '') => ({n, kind, body:[()=>text], fix, cls});
    if (S.cmp) return tip(h.t('ostSayBefore'), [{act:'ostCompare', label:h=>h.t('ostAfter')}], 'info');
    if (c.wait) return tip(h.t('ostSayPick'), [{act:'ostPlaceNo', label:h=>h.t('ostCancel')}], 'ask');
    if (isHid(c)) return tip(h.t('ostHidOnly'), hidFix(h, n, d, c), 'info', 'ost-hid');
    if (c.o?.lock === 'unknown') return tip(h.t('ostUnreadable'), [], 'info');
    if (c.o?.lock === 'worn') return tip(h.tv('ostTipLocked', {who}), [], 'info');
    if (!c.o) return tip(h.tv(freePlace(h, n) ? 'ostTipNow' : 'ostTipNowFull', {who}));
    if (!c.t.kits.length) return tip(h.tv('ostTipFree', {place:placeText(h, d, c.o)}), S.cat === 'looks' ? [] : [{act:'ostCat', data:{cat:'looks'}, label:h=>catName(h, 'looks')}]);
    return tip(h.t('ostTipEdit'));
  }
  const SAY_ICON = {on:'check', ok:'check', off:'x', bad:'alert', ask:'hanger', undo:'undo', tip:'sparkle'};
  function sayLine(h, n, d) {
    const X = S.say?.n === n ? S.say : guide(h, n, d), off = h.blocked(), pic = X.pic ? info(h, n, X.pic) : null;
    const head = X.head ? X.head(h) : '', body = (X.body || []).map(f=>f(h)).filter(Boolean).join(' ');
    const fix = (X.way ? wayChips(h, n, X.way, off) : '') + (X.fix || []).map(f=>`<button type="button" class="btn ghost small-btn" data-action="${f.act}"${Object.entries(f.data || {}).map(([k, v])=>` data-${k}="${h.esc(v)}"`).join('')} ${off ? 'disabled' : ''}>${h.esc(f.label(h))}</button>`).join('');
    const step = (action, label, ic, on) => `<button type="button" class="ost-back" data-action="${action}" title="${h.esc(label)}" aria-label="${h.esc(label)}" ${off || !on ? 'disabled' : ''}>${ic}<span>${h.esc(label)}</span></button>`;
    return `<div class="ost-say is-${X.kind}${pic ? ' pic' : ''}${X.cls ? ' ' + X.cls : ''}" id="ost-say">${pic ? `<span class="ost-look-pic" aria-hidden="true">${pict(h, n, pic)}</span>` : h.icon(SAY_ICON[X.kind] || 'info')}<p class="ost-say-t" role="status" title="${h.esc([head, body].filter(Boolean).join(' '))}">${head ? `<b>${h.esc(head)}</b> ` : ''}${h.esc(body)}</p>`
      + (fix ? `<span class="ost-say-fix">${fix}</span>` : '') + `<span class="ost-say-h">${step('ostUndo', h.tv('ozUndo'), h.icon('undo'), S.place?.n === n || S.hist[n].length)}${step('ostRedo', h.t('ostRedo'), glyph('redo'), S.redo[n].length)}</span></div>`;
  }
  // how a piece is worn, as chips (hood up, hood down): only the ways the game or this save shows for it
  function wayList(h, n, id, st) {
    const own_ = cur(h, n).o?.kits.find(k=>k[0] === id)?.[1], all = new Set([...(S.data[n]?.d?.ways?.[id] || []), ...(st ? [st] : []), ...(own_ ? [own_] : [])]);
    return [...all].sort((a, b)=>(b === BASE ? 1 : 0) - (a === BASE ? 1 : 0));
  }
  function wayName(h, n, s, i = 0) { return s === BASE ? h.t('ostWayUsual') : h.t('ostWay_' + s) || (S.data[n]?.d?.states || []).find(x=>x.id === s)?.name || h.tv('ostWayN', {n:i + 1}); }
  function wayChips(h, n, id, off) {
    const st = cur(h, n).t.kits.find(k=>k[0] === id)?.[1], list = st ? wayList(h, n, id, st) : [];
    return list.length < 2 ? '' : `<span class="ost-way-c" role="group" aria-label="${h.esc(h.t('ostWays'))}">${list.map((s, i)=>`<button type="button" class="bx-chip${s === st ? ' on' : ''}" data-action="ostWay" data-id="${h.esc(id)}" data-way="${h.esc(s)}" aria-pressed="${s === st}" ${off ? 'disabled' : ''}>${h.esc(wayName(h, n, s, i))}</button>`).join('')}</span>`;
  }

  // ---- data -------------------------------------------------------------------------------------------------------------
  function dataOf(h, n) { const d = S.data[n]; return d && d.for === h.selected() ? d : null; }
  async function load(h, n, force) {
    const cur = S.data[n], sel = h.selected();
    if (!force && cur && cur.for === sel && (cur.loading || cur.d || cur.error)) return;
    // 2026-12-11 review (page-logic-1): the answer belongs to the save (and the ask) it was asked for: one that comes after
    // the save changed (reset, a newer ask) is dropped, never stored under the save chosen meanwhile
    const mine = S.data[n] = {for:sel, loading:true, d:null, error:''}; S.cata[n] = null;
    await null;   // asked while the page draws: the answer draws after that
    try {
      const d = h.MOCK ? h.demo(n) : await h.request('outfit_studio', {slot:sel, who:n});
      if (S.data[n] !== mine) return;
      for (const t of d?.tiles || []) if (t.pic) for (const v of t.v) v.pic = t.pic;   // the picture all of its colours share stands on the style once
      S.data[n] = {for:sel, loading:false, d, error:''};
    } catch (e) { if (S.data[n] !== mine) return; S.data[n] = {for:sel, loading:false, d:null, error:String(e?.detail || e?.code || e)}; }
    const wish = !!S.want; draw(h);
    if (wish && !S.want && !h.bar?.()) { const d = ready(h); if (d) draw(h, [['#ost-save', saveCard(h, S.n, d)]]); }   // show() put an outfit in: the page's bar counts it
  }
  // the catalog of one answer (ui/outfit-catalog.js): map id -> {t, v} (a style and one of its colours), the fixed order, the
  // search. It knows the words of the page's language, so another language opens it anew. tone: the colour each card shows
  // for what is searched and filtered now
  const NOMAP = new Map();
  function cata(h, n) {
    const d = S.data[n]?.d, lang = h.lang?.() || h.t('ostCat_tops'), X = S.cata[n];
    if (!d) return null;
    if (X?.d === d && X.lang === lang) return X;
    const cat = {}, sub = {}, col = {};
    for (const id of [...CATS, ...(d.cats || []).map(c=>c.id)]) cat[id] = catName(h, id);
    for (const s of Object.values(d.subs || {}).flat()) sub[s.id] = subName(h, s.id);
    for (const c of d.collections || []) col[c.id] = colName(h, n, c.id);
    return S.cata[n] = {d, lang, C:OC.open(d, {cat, sub, col}, {pic:v=>hasPic(h, n, v)}), tone:NOMAP};
  }
  const index = (h, n) => cata(h, n)?.C.map || NOMAP;
  const cardId = (n, t) => `ost-c${n}-${S.cata[n].C.pos.get(t)}`, vOf = (h, n, id) => index(h, n).get(id)?.v || null;
  // what the picker shows in a category, with the filters that are on. count: every category under the same filters
  const favs = n => {
    if (!S.favs) { let j = null; try { j = JSON.parse(localStorage.getItem(FAV) || 'null'); } catch { /* none kept, or no storage */ } S.favs = WHO_KEY.map(k=>new Set((Array.isArray(j?.[k]) ? j[k] : []).filter(x=>typeof x === 'string').slice(0, 2000))); }
    return S.favs[n];
  };
  const filtered = () => S.owned || S.costume || S.favOn || !!S.col || !!S.fam;
  function view(h, n, d, cat = S.cat) {
    const X = cata(h, n), C = X.C, open = cat === S.cat; if (!C.cos) S.costume = false;   // no costume piece in this save: no chip, so no filter either
    const ask = (c, sub) => C.query({q:S.q, cat:c, sub, col:S.col, fam:S.fam, owned:S.owned, costume:S.costume, every:S.every, fav:S.favOn ? favs(n) : null});
    let V = ask(cat, open ? S.sub : '');
    if (open && !V.cats.includes(S.cat)) { S.cat = 'all'; S.sub = ''; V = ask('all', ''); }
    if (open && S.sub && !V.subs.some(s=>s.id === S.sub)) { S.sub = ''; V = ask(S.cat, ''); }
    return V;
  }
  function info(h, n, id) {
    const C = cata(h, n)?.C, x = C?.map.get(id), d = S.data[n]?.d;
    if (x) { const p = C.place(x.t); return {id, name:x.t.name, own:x.v.name || null, tone:x.v.tone || null, slot:x.t.slot || null, place:x.t.place || 'extras', cat:p.cat, sub:x.t.sub, lay:x.v.lay || null, pic:x.v.pic || null, sg:!!x.v.sg, code:x.v.code || null, v:x.v, t:x.t}; }
    const p = d?.pieces?.[id] || d?.others?.[id];
    return {id, name:p?.name || `Piece ${id}`, tone:p?.tone || null, slot:p?.slot || null, place:p?.place || 'extras', cat:p ? OC.place({cat:p.cat, sub:p.sub}).cat : 'gear', sub:p?.sub || 'more', lay:p?.lay || null, pic:p?.pic || null, sg:!!p?.sg, code:null, v:null, t:null};
  }
  const catName = (h, id) => h.t('ostCat_' + id) || h.t('oec_' + id) || S.data[S.n]?.d?.cats?.find(c=>c.id === id)?.n || id;
  const subName = (h, id) => h.t('oes_' + id) || id;
  const colName = (h, n, id) => h.t('ostCol_' + id) || S.data[n]?.d?.collections?.find(c=>c.id === id)?.n || id;
  const famName = (h, id) => h.t('ostFam_' + id) || id;
  const kindText = (h, x) => x.sub && x.sub !== 'more' ? subName(h, x.sub) : catName(h, x.cat);
  const num = (h, x) => { try { return Number(x).toLocaleString(h.lang?.() || 'en'); } catch { return String(x); } };
  const piecesText = (h, n) => n === 1 ? h.t('ostPieceOne') : h.tv('ostPieces', {n});
  // 2026-12-11 (the owner: "i see couple of things there?"): a piece the game has no name for comes as 'Piece <its code>'
  const bareName = s => !s || /^(piece )?[0-9a-f]{8}$/i.test(s), noName = x => bareName(x.name);
  const bareText = (h, n) => n === 1 ? h.t('ostBareOne') : h.tv('ostBareMany', {n});
  const listText = (h, names) => {   // "Pendant necklace, Smartwatch + 10 more pieces without a name"
    const named = names.filter(s=>!bareName(s)).join(', '), n = names.filter(bareName).length;
    return !n ? named : named ? `${named} ${bareText(h, n)}` : piecesText(h, n);
  };

  // ---- the picked outfit ------------------------------------------------------------------------------------------------
  const kitsEq = (a, b) => a.length === b.length && a.every(([id, st])=>b.some(k=>k[0] === id && k[1] === st));
  const full = x => ({kits:x?.kits || [], label:x?.label || NONE, flag:x?.flag || 0, allow:!!x?.allow});
  const lean = t => ({kits:t.kits, label:t.label, ...(t.flag ? {flag:t.flag} : {}), ...(t.allow ? {allow:true} : {})});
  const copied = kits => kits.map(k=>[...k]);
  const own = (d, slot) => (d?.outfits || []).find(o=>o.slot === slot) || null;
  // what a place holds now, the changes counted: one ticked Remove in My wardrobe holds nothing (h.gone)
  const holds = (h, n, o) => full(h.oedit[n].get(o.slot) || (h.gone?.(n, o.slot) ? null : o));
  // the second round of the Outfits rules: a place holds an outfit (t: full()) as the engine counts it (neon_outfits._vacant,
  // Save Garage's own count): pieces, or none but the name "Outfit" (a naked outfit the player saved: the game lists it), or
  // no name and a flag. Such a place is never free; it counts, it can be emptied
  const busy = t => t.kits.length > 0 || t.label === GENERIC || (t.label === NONE && !!t.flag);
  // what a place holds, in words: its name and pieces, an outfit with none ("Outfit · 0 pieces"), or Free
  const holdText = (h, d, t, o, sep) => t.kits.length ? [labelName(d, t, o), piecesText(h, t.kits.length)].filter(Boolean).join(sep)
    : busy(t) ? [o?.name || h.t('ozOne'), piecesText(h, 0)].join(sep) : h.tv('ozFree');
  // what is on the page: o its place in the save (null: Wearing now), x its change, gone: it will be emptied, t what it holds
  // now. wait: the look that has no place yet (S.place, the page asks which one): it is what the page shows till then
  function cur(h, n) {
    const d = S.data[n]?.d, o = S.sel[n] === 'now' ? null : own(d, S.sel[n]), P = S.place, wait = P?.n === n && P.from === (o ? o.slot : 'now') ? P : null;
    if (!o) { S.sel[n] = 'now'; return {o:null, x:null, gone:false, locked:true, wait, t:wait ? wait.t : {kits:d?.now?.kits || [], label:GENERIC, flag:0, allow:false}}; }
    const x = h.oedit[n].get(o.slot) || null;
    return {o, x, gone:!x && !!h.gone?.(n, o.slot), locked:!!o.lock, wait, t:wait ? wait.t : holds(h, n, o)};
  }
  const ids = (h, n) => cur(h, n).t.kits.map(k=>k[0]);
  // the number of a place: among the ten the game lists, in the save's order (the hidden one has none), as My wardrobe says it
  const numOf = (d, o) => d.outfits.filter(x=>x.listed !== false).indexOf(o) + 1;
  const placeText = (h, d, o) => !o ? h.t('ostKind_worn') : o.listed === false ? h.tv('ozHidden') : h.tv('ozPlace', {n:numOf(d, o)});
  const labelName = (d, t, o) => t.label === GENERIC || t.label === NONE ? '' : (d.labels || []).find(l=>l.hash === t.label)?.name || (o?.label === t.label ? o.name : '') || '';
  const takenBy = (h, n) => h.taken?.(n) || new Map();   // place -> the outfit picked on the Outfits page that goes into it
  function freePlace(h, n) {   // the first listed place that holds nothing and that no outfit picked on the Outfits page goes into
    const taken = takenBy(h, n);
    return S.data[n].d.outfits.find(o=>!o.lock && o.listed !== false && !taken.has(o.slot) && !busy(holds(h, n, o))) || null;
  }
  const target = (h, n) => { const c = cur(h, n); return c.o && !c.locked && c.o.listed !== false ? c.o : freePlace(h, n); };   // where a pasted code goes
  // an outfit picked on the Outfits page goes into this place, or the list has no room for one more: why nothing changed
  const noRoom = (h, n, slot, word) => { const name = takenBy(h, n).get(slot); return tell(n, 'bad', null, [h=>name ? h.tv('ostTaken', {name}) : h.t(word)]); };
  // 2026-12-11 (the owner: every outfit must show in the game). The place the game hides (listed false) is only emptied or
  // moved out, never given pieces (the engine refuses a record there: hidden_place). And the game shows 10 outfits: a step
  // that would make one more (the hidden one counted, and the outfits picked on the Outfits page) is not done, unless the
  // save had more already: then never more than it had (Save Garage's rule; the engine's list_full is the same). The answer
  // line says why; while the hidden place holds an outfit it offers to empty that one first and then do the step (S.say.full,
  // the button ostHidOut)
  const isHid = c => !!c.o && c.o.listed === false && !c.locked;
  const hidFix = (h, n, d, c) => { const to = c.t.kits.length ? freePlace(h, n) : null; return to ? [{act:'ostHidMove', data:{slot:to.slot}, label:h=>h.tv('ostMoveTo', {place:placeText(h, d, to)})}] : []; };
  const hidNo = (h, n) => tell(n, 'info', null, [h=>h.t('ostHidOnly')], {fix:hidFix(h, n, S.data[n].d, cur(h, n)), cls:'ost-hid'});
  const listedOf = d => d.outfits.filter(o=>o.listed !== false).length;   // 10
  // how many places may hold an outfit (busy) after a step: 10, or what the save holds as it is when that is more
  const most = d => Math.max(listedOf(d), d.outfits.filter(o=>busy(full(o))).length);
  const hasOne = (h, n, taken) => x => busy(holds(h, n, x)) || taken.has(x.slot);   // with the outfits picked on the Outfits page
  function oneMore(h, n, o, t) {
    const d = S.data[n].d, has = hasOne(h, n, takenBy(h, n));
    return busy(t) && !has(o) && d.outfits.filter(has).length >= most(d);
  }
  const hidOut = (h, n, d) => { const o = d.outfits.find(x=>x.listed === false); return o && !o.lock && busy(holds(h, n, o)) ? o : null; };   // the hidden outfit, when it can make room
  const edOf = (h, n, slot) => JSON.stringify(h.oedit[n].get(slot) || null);
  // into the changes at once; the save's own outfit again takes it out of them, an emptied place is ticked Remove where the
  // list can do that (h.empty). stay: the picked outfit stays picked
  function set(h, n, slot, next, stay) {
    const d = S.data[n].d, o = own(d, slot), was = h.snap(n, slot), from = S.sel[n];
    const t = next.kits.length ? {...next, label:!next.label || next.label === NONE ? GENERIC : next.label, allow:!!next.allow && next.kits.some(([id])=>{ const v = vOf(h, n, id); return !v || !!v.allow; })} : full(null);
    const same = kitsEq(t.kits, o.kits) && (t.label === o.label || (o.label === NONE && t.label === GENERIC)) && t.flag === (o.flag || 0);
    if (!same && t.kits.length && o.listed === false) return hidNo(h, n);
    if (oneMore(h, n, o, t)) { const max = listedOf(d), hid = !!hidOut(h, n, d); return tell(n, 'bad', null, [h=>h.tv(hid ? 'ostListFullHid' : 'ostListFull', {max})], {full:{slot, next, stay:!!stay}, cls:'ost-full', fix:hid ? [{act:'ostHidOut', label:h=>h.t('ostFullGo')}] : []}); }
    if (same) { if (h.back(n, slot, {ed:null, gone:false, out:''})) return noRoom(h, n, slot, 'ozKeepNo'); }
    else if (t.kits.length || !h.empty(n, slot)) { if (h.fill(n, slot)) return noRoom(h, n, slot, 'ozFreeFull'); h.oedit[n].set(slot, lean(t)); }
    S.hist[n].push({slot, was, now:edOf(h, n, slot), sel:from}); if (S.hist[n].length > 80) S.hist[n].shift();
    S.redo[n] = []; if (!stay) S.sel[n] = slot;
    S.place = null; h.syncPicks(); check(h, n, slot); return true;
  }
  // a look that has no place yet: the page shows it and asks for the place. Steps taken meanwhile add up, Undo takes them back
  function waitFor(h, n, name, t) {
    const c = cur(h, n), from = c.o ? c.o.slot : 'now';
    S.place = {n, from, name, t, past:c.wait ? [...c.wait.past, {name:c.wait.name, t:c.wait.t}] : []}; S.redo[n] = []; S.lead = '#ost-outfits';
    return true;
  }
  // 'loose' (the engine): the pieces of an outfit that can't be saved once it is changed, and why; those the place's "allow"
  // lets in stay
  const letIn = (h, n, id, code) => costume(h, n, id) || (code === 'look_garment' && !vOf(h, n, id));
  // fn(pieces) -> the new pieces, or null for no change. What is worn now can't be changed: its copy goes into a free place.
  // None free (the owner, 2026-12-12: "when i press X to remove i cant ... it should automatically lead u where to go!"): the
  // page asks which place takes it. In that first copy the pieces that can't be saved stay out, and the answer names them.
  // 2026-12-16: a costume or mission piece sets the place's "allow" by itself (Trial; the answer and the Save card say so),
  // unless the user took it off in More options (S.strict)
  function edit(h, n, fn) {
    const c = cur(h, n), d = S.data[n].d;
    if (h.blocked()) return false;
    if (isHid(c)) return hidNo(h, n);   // the place the game hides: Empty or Move to, no pieces
    const to = c.o && !c.locked ? c.o : freePlace(h, n), first = to !== c.o && !c.wait; let kits = fn(c.t.kits); if (!kits) return false;
    if (first) {
      const bad = (c.o ? c.o.loose : d.now?.loose) || {}, had = new Set(c.t.kits.map(k=>k[0])), no = kits.filter(([id])=>had.has(id) && bad[id] && !letIn(h, n, id, bad[id]));
      if (no.length && no.length < kits.length) { kits = kits.filter(k=>!no.includes(k)); S.left = no.map(k=>k[0]); }
    }
    const k = n + (to ? to.slot : '');   // Allow taken off by hand (S.strict) stays off: only its own button turns it on again
    const t = {...(to && to === c.o || c.wait ? c.t : {label:GENERIC, flag:0, allow:false}), kits}; if (!S.strict.has(k) && kits.some(([id])=>costume(h, n, id))) t.allow = true;
    if (!to) return waitFor(h, n, c.wait ? c.wait.name : h=>placeText(h, d, c.o), t);
    if (!set(h, n, to.slot, t)) { S.left = []; return false; }
    if (to !== c.o) S.copied = to;
    return true;
  }
  // one piece per wardrobe place (only tights may go under underwear: lay, the engine's own rule): a new one takes the old
  // one's line in the list
  function put(h, n, id, state, slot) {
    const lay = info(h, n, id).lay, same = k => { const i = info(h, n, k[0]); return i.slot === slot && !(lay && i.lay && lay !== i.lay); };
    return edit(h, n, kits=>{
      if (kits.some(k=>k[0] === id)) return null;
      const at = slot ? kits.findIndex(same) : -1, next = slot ? kits.filter(k=>!same(k)) : kits.slice(), max = S.data[n].d.maxKits || MAX_LOOK;
      if (next.length >= max) { tell(n, 'bad', null, [h=>h.tv('ostTooMany', {n:max})]); return null; }
      next.splice(at < 0 ? next.length : Math.min(at, next.length), 0, [id, state]);
      return next; });
  }
  // Undo and Redo take whole steps: the hidden outfit emptied for a step goes back and comes again with it (pair). A step whose
  // place another page changed meanwhile can't be taken back any more: both lists end there, and the line says so
  const stepTell = (n, word, far) => tell(n, 'undo', h=>h.t(word), [], {step:true, far});
  const stepGone = n => { S.hist[n] = []; S.redo[n] = []; return tell(n, 'info', null, [h=>h.t('ostSayUndoGone')]); };
  const stepTo = (h, n, sel) => { S.sel[n] = sel === 'now' || own(S.data[n].d, sel) ? sel : 'now'; };
  // each place as its snapshot says, all or none: the first that can't be done puts the others back as they are now
  function putBack(h, n, list) {
    const now = list.map(y=>h.snap(n, y.slot));
    for (const [i, y] of list.entries()) if (h.back(n, y.slot, y.to)) { for (let j = i - 1; j >= 0; j--) h.back(n, list[j].slot, now[j]); return y.slot; }
    return '';
  }
  function undo(h, n) {
    const P = S.place?.n === n ? S.place : null;
    if (P) { const last = P.past.pop(); if (last) Object.assign(P, last); else S.place = null; return stepTell(n, 'ostSayUndo'); }
    const H = S.hist[n], x = H.at(-1); if (!x) return false;
    const group = x.pair && H.at(-2)?.slot === x.pair ? [x, H.at(-2)] : [x], far = S.sel[n] !== x.slot;
    if (group.some(y=>edOf(h, n, y.slot) !== y.now)) return stepGone(n);   // changed on another page meanwhile: those steps are over
    const then = group.map(y=>h.snap(n, y.slot)), no = putBack(h, n, group.map(y=>({slot:y.slot, to:y.was})));
    if (no) return noRoom(h, n, no, 'ozKeepNo');   // an outfit picked or pasted meanwhile needs the room: the step waits
    H.length -= group.length; S.redo[n].push({group, then, sel:S.sel[n], left:group.map(y=>edOf(h, n, y.slot))});
    stepTo(h, n, x.sel); h.syncPicks(); for (const y of group) check(h, n, y.slot);
    return stepTell(n, 'ostSayUndo', far);
  }
  function redo(h, n) {
    const r = S.redo[n].at(-1); if (!r) return false;
    const at = r.group.map((y, i)=>i).reverse(), far = S.sel[n] !== r.group[0].sel && S.sel[n] !== r.group[0].slot;   // the hidden place first, as the step did it
    if (r.group.some((y, i)=>edOf(h, n, y.slot) !== r.left[i])) return stepGone(n);
    const no = putBack(h, n, at.map(i=>({slot:r.group[i].slot, to:r.then[i]})));
    if (no) return noRoom(h, n, no, 'ozKeepNo');
    if (r.then[0].out) h.room?.(n, r.group[0].slot, r.then[0].out);
    S.redo[n].pop(); S.place = null; S.hist[n].push(...at.map(i=>r.group[i]));
    stepTo(h, n, r.sel); h.syncPicks(); for (const y of r.group) check(h, n, y.slot);
    return stepTell(n, 'ostSayRedo', far);
  }
  // a ready outfit, whole. apart: into a free place (another page's "Change it"); none free: the page asks which one to
  // replace. One of the game's own goes as the game wrote it (the engine knows those); another with costume pieces sets "allow"
  function useLook(h, n, l, apart) {
    const d = S.data[n].d, c = cur(h, n), to = !apart && c.o && !c.locked && c.o.listed !== false ? c.o : freePlace(h, n);   // never into the one the game hides
    const t = {kits:copied(l.kits), label:(d.labels || []).find(x=>x.name === l.name)?.hash || GENERIC, flag:0, allow:l.kind !== 'game' && l.kind !== 'preset' && l.kits.some(([id])=>costume(h, n, id))};
    S.pop = {id:l.id, at:Date.now()};
    if (!to) { waitFor(h, n, ()=>l.name, t); return true; }
    if (!set(h, n, to.slot, t)) return false;
    if (to !== c.o) S.copied = to;
    return true;
  }
  // the hidden place emptied first, then step(): when that step can't be done after all, the hidden one stays as it was
  function hidFirst(h, n, hid, step) {
    const was = h.snap(n, hid.slot);
    if (!set(h, n, hid.slot, full(null), true)) return false;
    if (step()) { const x = S.hist[n].at(-1); if (x && x.slot !== hid.slot) x.pair = hid.slot; return true; }
    if (!h.back(n, hid.slot, was)) { if (S.hist[n].at(-1)?.slot === hid.slot) S.hist[n].pop(); h.syncPicks(); check(h, n, hid.slot); }
    return false;
  }
  // "Move to": the hidden place's outfit into a place the game shows (emptied there first, then copied: never one outfit more)
  function moveOut(h, n, to) {
    const d = S.data[n].d, hid = cur(h, n).o, t = hid && holds(h, n, hid);
    if (!hid || hid.listed !== false || hid.lock || !t.kits.length || !to || to.listed === false || to.lock) return;
    if (hidFirst(h, n, hid, ()=>set(h, n, to.slot, {...t, kits:copied(t.kits), flag:0}))) tell(n, 'ok', h=>h.tv('ostMovedDone', {place:placeText(h, d, to)}));
  }

  // ---- the check: by itself after every tap, one at a time, for what the place holds then ---------------------------------
  const why = (h, n, code) => h.t('ostWhy_' + code) ? h.tv('ostWhy_' + code, {who:h.who[n]}) : h.tv('ostWhy_other', {code});
  // 2026-12-11 review (save-safety-2): a piece a saved outfit may not hold: the outfit gives the character every piece in it,
  // so an unowned story piece, locked piece or hideout watch would come early (the engine refuses these too)
  const barred = v => !!v && !v.owned && !!(v.story || v.watch || v.why === 'story_garment' || v.why === 'stall_locked' || v.why === 'hideout_watch');
  // what the data says already, so the piece is named at once. A costume piece is the engine's to say: a whole outfit of the
  // game may hold it; and so is a piece the save's own outfit has the same way
  function known(h, n, slot, t) {
    const had = new Set((own(S.data[n].d, slot)?.kits || []).map(k=>k.join()));
    return t.kits.flatMap(([id, st])=>{
      const v = vOf(h, n, id), code = v?.why || (barred(v) ? (v.story ? 'story_garment' : 'hideout_watch') : '');
      if (barred(v)) return [{id, code}];
      if (!code || code === 'unowned_garment' || code === 'unverified_garment' || had.has(`${id},${st}`) || st !== v.state) return [];
      return [{id, code}]; });
  }
  const body = t => t.kits.length ? {kits:t.kits, label:t.label, ...(t.flag ? {flag:t.flag} : {}), ...(t.allow ? {allowUnwritten:true} : {})} : null;   // as Prepare sends it (app.js oeBody)
  function check(h, n, slot) {
    const x = h.oedit[n].get(slot), k = n + slot;
    if (!x || !x.kits.length) { S.checks.delete(k); return; }
    const sig = JSON.stringify(x); if (S.checks.get(k)?.sig === sig) return;
    const bad = known(h, n, slot, full(x));
    S.checks.set(k, {n, slot, sig, bad, wait:!bad.length, busy:!bad.length});
    if (!bad.length) void run(h);
  }
  const ask = async (h, route, b) => h.MOCK ? demo(h, route, b) : h.request(route, b);
  async function run(h) {
    if (S.run) return;
    const me = S.run = {};
    await null;
    while (S.run === me) {
      const c = [...S.checks.values()].find(x=>x.wait); if (!c) break;
      const sel = h.selected(), mine = S.data[c.n], x = h.oedit[c.n].get(c.slot);
      c.wait = false;
      if (!x || JSON.stringify(x) !== c.sig) { if (S.checks.get(c.n + c.slot) === c) S.checks.delete(c.n + c.slot); continue; }
      const bad = await says(h, c, sel, full(x));
      // 2026-12-11 review (page-logic-2): an answer for another save, an older revision or an older look is dropped
      if (S.run !== me || h.selected() !== sel || S.data[c.n] !== mine || S.checks.get(c.n + c.slot) !== c) continue;
      c.busy = false; c.bad = bad;
      const d = S.n === c.n && h.find('#ost-save') && ready(h);
      if (!h.bar?.() && d) draw(h, [['#ost-save', saveCard(h, S.n, d)], ['#ost-outfits', outfits(h, S.n, d)]]);
    }
    if (S.run === me) S.run = null;
  }
  // the engine's answer as [{id, code, text}]: what must change before this outfit can be saved; [] when nothing does
  const ALLOWED = ['unwritten_garment', 'untested_state'];   // no refusal where the place allows costume pieces (outfiteditor.py ALLOWED_CODES)
  // it names one piece at a time. The other pieces of this outfit it refused already while it read the save ('loose': the same
  // rules) are named with it, so nobody has to find them one by one
  function withOthers(h, c, t, list) {
    const d = S.data[c.n]?.d, o = own(d, c.slot), at = [d?.now, ...(d?.outfits || [])].filter(x=>x?.loose), on = new Set(list.map(p=>p.id)), is = ([id, st]) => k => k[0] === id && k[1] === st;
    if (!list[0]?.id) return list;
    return [...list, ...t.kits.filter(k=>!on.has(k[0])).flatMap(k=>{
      const mine = o?.kits.some(x=>x[0] === k[0]), code = (mine ? [o] : at).find(x=>x.loose?.[k[0]] && x.kits?.some(is(k)))?.loose[k[0]];   // a piece of the place's own outfit: only what that one says
      return code && !(t.allow && letIn(h, c.n, k[0], code)) ? [{id:k[0], code}] : []; })];
  }
  async function says(h, c, sel, t) {
    const who = WHO_KEY[c.n];
    try {
      const r = await ask(h, 'outfit_editor_check', {slot:sel, edit:{[who]:{slots:{[c.slot]:body(t)}}}, soft:true}), f = r?.refused;
      if (f) return withOthers(h, c, t, [{id:HEX8.test(f.piece || '') ? f.piece : null, code:String(f.code || ''), text:String(f.text || '')}]);
      const list = r?.problems?.[who]?.[c.slot];
      if (!Array.isArray(list)) return [{id:null, code:'', text:''}];   // no clear answer is not a yes
      return [...new Set(list)].filter(p=>!t.allow || !ALLOWED.includes(p)).flatMap(code=>{ const at = t.kits.filter(([id])=>vOf(h, c.n, id)?.why === code); return at.length ? at.map(([id])=>({id, code})) : [{id:null, code}]; });
    } catch (e) {   // a refusal in words (an engine without 'soft'): its piece by name, not only its code
      const raw = String(e?.detail || e?.code || e), plain = /^[a-z_]+$/.test(raw) && !h.t('ostWhy_' + raw), id = /\bPiece ([0-9a-f]{8})\b/i.exec(raw)?.[1].toLowerCase() || null;
      return [{id, code:id && vOf(h, c.n, id)?.why || '', text:plain ? '' : raw.replace(/\b([0-9a-f]{8})\b/g, (m, p)=>{ const i = info(h, c.n, p); return noName(i) ? m : `${i.name} (${p})`; })}];
    }
  }
  const faults = (h, n, slot) => { const x = h.oedit[n].get(slot), c = x && S.checks.get(n + slot); return c && c.sig === JSON.stringify(x) ? c : null; };
  // a check still runs for an outfit in the changes: the page's Prepare changes waits for it (busy). Before the page drew
  // the editor (no host yet) every running check counts
  const checking = h => [...S.checks.values()].some(y=>y.busy && (!h || h.oedit[y.n].has(y.slot)));
  // the outfits in the changes that can't be saved as they are: [{who, slot, name}] (Prepare would refuse them)
  function blockedOutfits(h) {
    return [0, 1].flatMap(n=>[...h.oedit[n].keys()].filter(s=>faults(h, n, s)?.bad.length).map(slot=>{ const d = S.data[n]?.d, o = own(d, slot); return {who:n, slot, name:o ? placeText(h, d, o) : ''}; }));
  }
  // the demo (?mock=1) has no engine: the same answers for its made-up pieces
  function demo(h, route, b) {
    if (route === 'outfit_editor_check') {
      const [who, e] = Object.entries(b.edit)[0], [slot, x] = Object.entries(e.slots)[0], m = WHO_KEY.indexOf(who), p = (x?.kits || []).find(([id])=>/^un(owned|verified)_/.test(vOf(h, m, id)?.why || '') && !x.allowUnwritten);
      return {problems:{[who]:{[slot]:[]}}, refused:p ? {code:vOf(h, m, p[0]).why, piece:p[0], who, slot, text:''} : null}; }
    const n = b.who === 1 ? 1 : 0;
    if (route === 'share_kits_code') { const code = `SG1-${n ? 'J' : 'L'}-${b.kits.map(k=>k[0]).join('')}`; return {code, length:code.length}; }
    const text = String(b.text || ''), c = /\bSG1-([LJ])-([0-9a-f]{8,480})/i.exec(text), p = /\b0x([0-9a-f]{8})\b/i.exec(text), st = id => vOf(h, n, id)?.state || BASE;
    if (c) { const m = /j/i.test(c[1]) ? 1 : 0, kits = c[2].toLowerCase().match(/.{8}/g).map(id=>[id, st(id)]); return {kind:'outfit', who:m, other:m !== n, name:'Outfit', pieces:kits.length, target:{kits, label:GENERIC, flag:0, allow:false}, left:[], notes:[], problems:[]}; }
    if (p) return {kind:'piece', id:p[1].toLowerCase(), name:info(h, n, p[1].toLowerCase()).name, who:[WHO_KEY[n]], state:st(p[1].toLowerCase()), why:null};
    throw {code:text.trim() ? 'share_not_code' : 'share_empty', detail:''};
  }

  // ---- "Wear it now" ------------------------------------------------------------------------------------------------------
  // 2026-12-11 review (save-safety-1): what it may send: a catalogue piece the character owns, or one with no reason against
  // it. Never an unowned story piece, locked piece or hideout watch: the 0.6.5 rule of the "all" buttons (owning one early can
  // stop a mission, or a hideout's watch from counting). One can still be ticked by hand in Clothing.
  const wearable = v => !!v && (v.owned || (!v.why && !v.story && !v.watch));
  // why a piece is left out of "Wear it now": 'story' (a story or locked piece), 'watch' (a hideout watch), 'other'
  function leftOut(v) {
    if (wearable(v)) return '';
    return v && (v.why === 'story_garment' || v.why === 'stall_locked' || (v.story && !v.why)) ? 'story' : v && (v.why === 'hideout_watch' || v.watch) ? 'watch' : 'other';
  }
  function leftTag(h, v) {   // its small tag in the list, so the user sees it before pressing (the texts of the cards' own tags)
    const k = leftOut(v);
    if (!v || !k) return '';
    if (v.why === 'stall_locked') return `<span class="tag warn">${h.icon('lock')}${h.esc(h.t('ostLocked'))}</span>`;
    if (k === 'story') return `<span class="tag story">${h.esc(h.t('ostStory'))}</span>`;
    if (k === 'watch') return `<span class="tag">${h.esc(h.t('ostWatch'))}</span>`;
    if (v.allow) return `<span class="tag trial costume">${h.esc(costumeTag(h))}</span>`;   // 2026-12-13 (Trial): the card's own words
    return v.why === 'unknown_state' || v.why === 'untested_state' ? `<span class="tag">${h.esc(h.t('ostNotTested'))}</span>` : '';
  }
  // 2026-12-11 review (save-safety-3): "Wear it now" goes on top of what the character wears now (the single-piece path keeps
  // every worn piece whose body slot no new piece takes). The worn pieces that stay on: those that are not in the outfit and
  // whose slot no piece in 'over' (ids that go on) uses. A piece with no slot always stays.
  function staysOn(h, n, over) {
    const on = new Set(ids(h, n)), used = new Set(over.map(id=>info(h, n, id).slot).filter(Boolean));
    return (S.data[n]?.d?.now?.kits || []).map(([id])=>info(h, n, id)).filter(i=>!on.has(i.id) && !(i.slot && used.has(i.slot)));
  }
  const staysText = (h, list) => list.length ? h.tv('ostStaysOn', {list:listText(h, list.map(i=>i.name)), wear:h.t('ostWear')}) : '';
  async function wear(h) {
    // the answer says what was left out and why (the page's studioWear leaves out a story piece or hideout watch its Clothing
    // list marks, too)
    const n = S.n, rows = ids(h, n).map(id=>info(h, n, id)), go = rows.filter(i=>wearable(i.v)).map(i=>i.id), left = {story:0, watch:0};
    for (const i of rows) { const k = leftOut(i.v); if (k === 'story' || k === 'watch') left[k]++; }
    S.say = null; S.cmp = false;
    try {
      const r = await h.wearPieces(n, go);
      const added = r?.added || 0, story = left.story + (r?.story || 0), watch = left.watch + (r?.watch || 0), skipped = rows.length - added - story - watch;
      const stay = added ? staysOn(h, n, Array.isArray(r?.ids) ? r.ids : go) : [];   // save-safety-3: what stays on
      tell(n, added ? 'ok' : 'bad', added ? h=>h.tv('ostWearDone', {n:added, button:h.t('generate')}) : h=>h.t('ostWearNone'), [story ? h=>h.tv('ostWearStory', {n:story}) : null, watch ? h=>h.tv('ostWearWatch', {n:watch}) : null,
        added && skipped > 0 ? h=>h.tv('ostWearSkip', {n:skipped}) : null, stay.length ? h=>staysText(h, stay) : null].filter(Boolean), {wear:true});
    } catch (e) { tell(n, 'bad', null, [()=>String(e?.detail || e?.code || e)], {wear:true}); }
    h.render();
  }

  // ---- codes --------------------------------------------------------------------------------------------------------------
  const errText = (h, e) => h.t('shcErr_' + e?.code) || e?.detail || h.tv('shcErrOther', {code:e?.code || '?'});
  const nOf = x => x === 1 || x === 'jason' ? 1 : x === 0 || x === 'lucia' ? 0 : -1;
  const codeSay = (h, res) => { S.paste = {...S.paste, busy:false, res}; const d = ready(h); draw(h, d ? [['#ost-code', codeLine(h, S.n, d)]] : null); };
  // a pasted code (an outfit, an outfit file, one piece) goes into the picked outfit, or into a free place. The engine reads it
  // and gives back only what may go into this place of this save; names in it come from other people (esc, always)
  // 2026-12-11 (the lead): the answer belongs to the place it was asked for. After another place, Lucia/Jason, closing, another
  // page or another save it adds nothing and says nothing; the text stays in the box (run: the ask that is out)
  const leave = () => { if (S.paste.run) { S.paste = {...S.paste, busy:false, run:null}; S.h?.bar?.(); } };   // Prepare waited for it (busy)
  async function apply(h, pick) {
    const n = S.n, d = ready(h), text = S.paste.text.trim(), bad = (text, more) => codeSay(h, {kind:'bad', text, ...more});
    if (!d || h.blocked() || S.paste.busy) return;
    if (!text) { bad(h.t('shcErr_share_empty')); h.find('#ost-code-in')?.focus?.(); return; }
    const to = target(h, n); if (!to) { bad(h.tv('ostNoFree', {who:h.who[n]})); return; }
    const sel = h.selected(), mine = S.data[n], was = S.sel[n], had = h.oedit[n].get(to.slot), gone = h.gone?.(n, to.slot), me = {};
    S.paste = {...S.paste, busy:true, res:null, run:me}; draw(h, [['#ost-code', codeLine(h, n, d)]]); h.bar?.();   // Prepare changes waits for the answer (busy)
    let r; try { r = await ask(h, 'share_apply', {slot:sel, who:n, outfit:to.slot, text, ...(Number.isInteger(pick) ? {pick} : {})}); } catch (e) { r = {error:e}; }
    if (S.paste.run !== me) return;
    S.paste = {...S.paste, busy:false, run:null}; h.bar?.();
    if (h.selected() !== sel || S.data[n] !== mine || S.n !== n || S.sel[n] !== was || !h.find('#ost-code')) return;
    if (h.blocked()) { bad(h.t('shcWait')); return; }   // a job runs by now (Prepare, a download): it would come too late for it
    if (h.oedit[n].get(to.slot) !== had || h.gone?.(n, to.slot) !== gone) { bad(h.t('shcOeMoved')); return; }   // the same place, changed meanwhile: the newer change stays
    if (r?.error) { bad(errText(h, r.error)); return; }
    if (r?.kind === 'vehicle') { bad(h.t('ostIsCar')); return; }
    const piece = r?.kind === 'piece', for_ = piece ? (Array.isArray(r.who) && r.who.length && !r.who.some(w=>nOf(w) === n) ? nOf(r.who[0]) : n) : r?.other ? nOf(r.who) : n;
    if (for_ !== n && for_ >= 0) { codeSay(h, {kind:'ask', go:for_, text:h.tv(piece ? 'ostPieceOf' : 'ostOther', {who:h.who[for_]})}); return; }
    const good = k => Array.isArray(k) && HEX8.test(k[0]) && HEX8.test(k[1]), kits = piece ? [] : (r?.target?.kits || []).filter(good).map(k=>[k[0], k[1]]);
    if (piece ? !HEX8.test(r.id) : !kits.length) { const p = (Array.isArray(r?.problems) ? r.problems : []).find(x=>h.t('ostWhy_' + x)); bad(p && !r?.left?.length ? why(h, n, p) : h.t('ostNothingFits'), {left:r?.left}); return; }
    const left = S.paste.text.trim() === text ? '' : S.paste.text;   // what was typed meanwhile stays
    const no = () => S.say?.n === n && S.say.kind !== 'on' ? [S.say.head, ...S.say.body].filter(Boolean).map(f=>f(h)).join(' ') : '';   // why nothing went on: the line by the figure says it too, with its button
    tap(h, ()=>{
      if (piece) {
        const x = index(h, n).get(r.id), name = x?.t.name || String(r.name || r.id), on = ids(h, n).includes(r.id);
        if (!put(h, n, r.id, HEX8.test(r.state || '') ? r.state : x?.v.state || BASE, info(h, n, r.id).slot)) { S.paste = {...S.paste, text:on ? left : S.paste.text, res:{kind:on ? 'tip' : 'bad', text:no() || h.t('ostNothingFits')}}; return; }
        S.pop = {id:r.id, at:Date.now()}; S.paste = {text:left, busy:false, res:{kind:'ok', text:h.tv('ostPutOn', {name, place:placeText(h, d, to)})}};
      } else {
        if (!set(h, n, to.slot, {kits, label:r.target.label, flag:Number(r.target.flag) || 0, allow:r.target.allow === true})) { S.paste = {...S.paste, res:{kind:'bad', text:no() || h.t('ozFreeFull')}}; return; }
        if (was !== to.slot) S.copied = to;
        S.paste = {text:left, busy:false, res:{kind:'ok', text:h.tv('ostApplied', {place:placeText(h, d, to), pieces:piecesText(h, kits.length)}), left:r.left, notes:r.notes, file:Array.isArray(r.outfits) && r.outfits.length > 1 ? {text, at:r.pick, list:r.outfits} : null}};
      }
    });
  }
  async function applyOther(h, m) {   // "Switch to Jason and apply"
    if (m !== 0 && m !== 1) return;
    h.setWho(m); turn(m);
    if (!dataOf(h, m)?.d) await load(h, m); else h.render();
    if (S.n === m && ready(h)) await apply(h);
  }
  async function copyCode(h, text, done) {
    try { await h.copy(text); tellNow(h, 'ok', null, [h=>h.t(done)]); }
    catch { leave(); S.paste = {text, busy:false, res:{kind:'bad', text:h.t('shcCopyFail')}}; const d = ready(h); draw(h, d ? [['#ost-code', codeLine(h, S.n, d)]] : null); }
  }
  async function shareOut(h) {
    const n = S.n, t = cur(h, n).t, no = e => tellNow(h, 'bad', null, [h=>errText(h, e)]);
    if (!t.kits.length) { no({code:'share_empty_outfit'}); return; }
    try { const r = await ask(h, 'share_kits_code', {who:n, kits:t.kits, label:t.label, flag:t.flag}); const code = r?.code; if (typeof code !== 'string' || !code) throw {code:'request_failed'}; await copyCode(h, code, 'ostCodeCopied'); }
    catch (e) { no(e); }
  }
  async function fileIn(h, f) {   // an outfit file, opened or dropped
    if (!f) return;
    if (f.size > 65536) { codeSay(h, {kind:'bad', text:h.t('shcErr_share_too_long')}); return; }
    leave(); const at = S.paste, text = await f.text().catch(()=>''); if (S.paste !== at) return;
    S.paste = {text:String(text).trim(), busy:false, res:null}; await apply(h);
  }

  // ---- pictures -----------------------------------------------------------------------------------------------------------
  // x: {id, pic, sg}. Save Garage's picture of this colour where this build may show it (state.sgPics), else our own (this
  // colour's or its style's), else one drawn from its 3D model, else the icon
  const sgOf = (n, x) => x.sg ? `${WHO_KEY[n]}/${x.id}` : '';
  const hasPic = (h, n, x) => !!x.pic || (!!x.sg && h.sgPic?.(sgOf(n, x)) === true);
  const id3 = x => x?.item3d || x?.v?.item3d || x?.id;   // item3d only in the demo data, whose ids are made up
  function pict(h, n, x, mark) {
    if (hasPic(h, n, x)) return crop(h.picBox('g', {pic:x.pic || '', credit:CREDIT, icon:iconOf(x), sg:sgOf(n, x)}, '', '', true));
    const on = use3d(h), k = WHO_KEY[n] + ':' + id3(x), url = on ? S.thumbs.get(k) : undefined;
    if (url && url !== 'x') return window.Stage3D.thumbImg(url, 'ost-card-3d') + (mark ? simMark(h, WHO_KEY[n], id3(x)) : '');
    return `<span class="ost-card-ph" aria-hidden="true"${on && url === undefined ? ` data-t3="${h.esc(id3(x))}"${mark ? ' data-mark="1"' : ''}` : ''}>${h.icon(iconOf(x))}</span>`;
  }
  // Save Garage's tb3: the pictures frame a ring or a glove with a lot of empty space, so each is zoomed to what it shows. When
  // one has loaded, the box of its pixels is found once and kept (S.box); the picture is then drawn larger in the same square.
  // Two things far apart (gloves, earrings) show one of them
  const boxKey = s => String(s || '').replace(/\?.*$/, '');
  function crop(html) {
    const tag = /<image\b[^>]*>/.exec(html)?.[0]; if (!tag) return html;
    const sg = /data-sg="([^"]+)"/.exec(tag)?.[1], k = sg ? `pic/sg/${sg}.webp` : boxKey(/href="([^"]+)"/.exec(tag)?.[1]), b = S.box.get(k);
    if (b === undefined) return html.replace('class="pic-box', 'class="ost-wait pic-box');
    return b ? html.replace(tag, tag.replace('width="160" height="160"', `x="${b.x}" y="${b.y}" width="${b.w}" height="${b.w}"`)) : html;
  }
  let pad = null;
  function boxOf(im) {   // {x, y, w} in the picture's 160 units, or null: it fills its square already (or can't be read)
    try {
      const N = 96; if (!pad) { const c = document.createElement('canvas'); c.width = c.height = N; pad = c.getContext('2d', {willReadFrequently:true}); }
      pad.clearRect(0, 0, N, N); pad.drawImage(im, 0, 0, N, N);
      const px = pad.getImageData(0, 0, N, N).data, col = new Uint16Array(N), parts = [];
      for (let p = 0; p < N * N; p++) if (px[p * 4 + 3] > 12) col[p % N]++;
      for (let x = 0, gap = N; x < N; x++) { if (!col[x]) { gap++; continue; } if (gap > N * .3) parts.push({a:x, z:x, n:0}); const r = parts.at(-1); r.z = x; r.n += col[x]; gap = 0; }
      if (!parts.length) return null;
      const r = parts.reduce((a, b)=>b.n > a.n * 1.15 ? b : a); let y0 = N, y1 = -1;
      for (let y = 0; y < N; y++) for (let x = r.a; x <= r.z; x++) if (px[(y * N + x) * 4 + 3] > 12) { if (y < y0) y0 = y; y1 = y; break; }
      const x0 = r.a / N, x1 = (r.z + 1) / N, t = y0 / N, b = (y1 + 1) / N, side = Math.min(1, Math.max((x1 - x0) * 1.2, (b - t) * 1.2, 1 / 3.5));
      if (side >= .92 && parts.length < 2) return null;
      const at = (lo, hi, l, g) => l && !g ? lo : g && !l ? hi - side : (lo + hi) / 2 - side / 2, w = 160 / side, f = v => Math.round(v * 10) / 10;   // a side the picture cut stays at the edge
      return {x:f(-at(x0, x1, x0 <= 0, x1 >= 1) * w), y:f(-at(t, b, t <= 0, b >= 1) * w), w:f(w)};
    } catch { return null; }
  }
  function fit(im) {
    const box = im?.closest?.('.pic-box'), k = boxKey(im?.getAttribute?.('href')); if (!box || !k) return;
    if (!S.box.has(k)) S.box.set(k, boxOf(im));
    const b = S.box.get(k); if (b) for (const [a, v] of [['x', b.x], ['y', b.y], ['width', b.w], ['height', b.w]]) im.setAttribute(a, v);
    box.classList.remove('ost-wait');
  }

  // ---- stage (2026-12-10, the owner: "i want real lucia and jason body"): the real 3D body (ui/stage3d.js, Save Garage's
  // models) is the dummy. Where 3D is not on (not chosen yet, off, offline, failed) the stage's place shows a card with the
  // character's portrait and one button, beside the piece board (ui/outfit-stage.js, no drawn body): the page works
  // without 3D too.
  // THE DEFAULT of the users' build: 'ask' (a big button the first time; one click turns it on for good) or 'on' (on from
  // the start). The owner build is always 'on' (his PC, his wish). A user's own choice (on / off) is kept by stage3d.js.
  const USERS_3D = 'ask';
  const has3d = () => typeof window.Stage3D?.create === 'function';
  function on3d(h) {
    if (!has3d()) return false;
    const c = window.Stage3D.choice?.();
    return c === true || (c == null && (h.owner?.() === true || USERS_3D === 'on'));
  }
  const use3d = h => !S.failed3d && on3d(h);
  const W3 = () => window.Stage3D?.words?.() || {};
  const fill3 = (s, o) => String(s || '').replace(/\{(\w+)\}/g, (m, k)=>k in o ? o[k] : m);
  // the pieces the stage draws: the picked outfit; with "Wearing now" also the hat or glasses worn on top of it. Before
  // (S.cmp): the place as the save has it, or what is worn now
  function stagePieces(h, n) {
    const c = cur(h, n), d = S.data[n]?.d, kits = S.cmp ? (c.o ? c.o.kits : d?.now?.kits || []) : c.t.kits;
    const now = !c.o ? (d?.now?.over || []).map(x=>[x.id, BASE]) : [];
    return [...kits, ...now].map(([id, state])=>{ const i = info(h, n, id); return {id, item:id3(i), code:i.code, slot:i.slot, place:i.place, name:i.name, pic:i.pic, shown:hasPic(h, n, i), state}; });
  }
  function stage(h) {
    if (!S.stage && window.OutfitStage) S.stage = window.OutfitStage.create({pic:(stem, x)=>pict(S.h || h, S.n, info(S.h || h, S.n, x.id)), esc:h.esc, label:p=>h.t('ostPlace_' + p) || p,
      art:p=>h.icon(PLACE_ICON[p] || 'hanger'), center:who=>card3d(h, who === 'jason' ? 1 : 0)});
    return S.stage;
  }
  // the card in the stage's place while 3D is not on: portrait, one line, one big button
  function card3d(h, n) {
    const W = W3(), who = h.who[n], failed = S.failed3d && on3d(h);
    const line = !has3d() ? '' : failed ? W.failed : fill3(W.askNote, {who});
    const btn = !has3d() ? '' : `<button type="button" class="btn primary ost-3d-go" data-action="ost3d" data-go="1">${h.esc(failed ? W.retry || 'Try again' : fill3(W.show, {who}))}</button>`;
    return `<div class="ost-3d-card${failed ? ' failed' : ''}${line ? '' : ' bare'}"><span class="ost-3d-face">${h.face(n)}</span><span class="ost-fig-who">${h.esc(who)}</span>`
      + (line ? `<small class="ost-3d-line"${failed ? ' role="status"' : ''}>${h.esc(line)}</small>` : '') + btn + `</div>`;
  }
  // 2026-12-11 review (real-data-2): the pieces drawn with a stand-in (the nearest model of their kind, the 'ready' event's
  // similar list) are named beside the missing ones, so a look-alike is not taken for the real piece. 2026-12-16: the stage
  // writes no note of its own (notes: false); the files that did not load this time get a Try again
  const simWord = () => String(W3().similar || 'similar model');
  function missNote(h) {
    if (!S.miss3d.length && !S.sim3d.length && !S.bad3d.length) return '';
    const miss = S.miss3d.length ? fill3(W3().missingList || '{list}', {list:listText(h, S.miss3d)}) : '', w = simWord();
    const sim = S.sim3d.length ? `${w.charAt(0).toUpperCase() + w.slice(1)}: ${listText(h, S.sim3d)}` : '';
    const bad = S.bad3d.length ? h.tv('ostLoadBad', {list:listText(h, S.bad3d)}) : '';
    return `<p class="muted small ost-3d-miss" id="ost-3d-miss" role="status">${h.icon('info')}<span>${[miss, sim, bad].filter(Boolean).map(h.esc).join('<br>')}</span>${bad ? `<button type="button" class="btn ghost small-btn" data-action="ost3dAgain">${h.esc(h.t('ostRetry'))}</button>` : ''}</p>`;
  }
  // a card picture drawn from a stand-in model gets a small mark (Stage3D.isSimilar, when the 3D stage has it)
  const simMark = (h, who, id) => window.Stage3D?.isSimilar?.(who, id) === true ? `<span class="ost-card-sim">${h.esc(simWord())}</span>` : '';
  function board(h, n) {
    if (use3d(h)) return `<div class="ost-board d3" id="ost-board"><div class="ost-stage-host" id="ost-stage-host" data-who="${WHO_KEY[n]}"></div>${missNote(h)}</div>`;
    const st = stage(h);
    if (!st) return '<div class="ost-board" id="ost-board"></div>';
    st.setLook(WHO_KEY[n], stagePieces(h, n)); st.setFocus(Object.keys(PLACE_CAT).find(p=>PLACE_CAT[p] === S.cat) || '');
    return `<div class="ost-board" id="ost-board">${st.html()}</div>`;
  }
  function drop3d() {
    try { S.stage3d?.dispose?.(); } catch { /* gone */ }
    S.stage3d = null; S.el3d = null; S.key3d = S.hid3d = ''; S.miss3d = []; S.sim3d = [];
    stopThumbs(true);
  }
  // the card pictures still waiting go (another category, a search, paging, Lucia/Jason, closing); close also frees the
  // hidden picture viewer (its WebGL context)
  function stopThumbs(close) {
    S.seen3d?.disconnect?.(); S.seen3d = null;
    for (const [k, v] of S.thumbs) if (v === '') S.thumbs.delete(k);
    try { if (close) window.Stage3D?.thumbClose?.(); else window.Stage3D?.thumbCancel?.(); } catch { /* gone */ }
  }
  // after the page drew: a 3D stage lives in one element of its own, moved into the new host each time; the look is
  // sent again only when it changed (a page redraw is not a new look). Full screen holds the page behind it still
  function after(root, h) {
    const top = document.documentElement;
    if (!root?.querySelector?.('#ost-app')) { leave(); top?.classList?.remove('ost-full'); if (S.stage3d && !root?.querySelector?.('.oz')) drop3d(); return; }   // another page: the 3D stage, its WebGL context and the pictures are freed; the other tabs of Outfits keep it
    S.h = h; listen(root); foot(root); toTab(h); top?.classList?.toggle('ost-full', S.big);
    const then = S.then; S.then = '';
    if (then === 'top') toTop(h); else if (then === 'row') toRow(h); else if (then.startsWith('#')) h.find(then)?.scrollIntoView?.({block:'center'});
    if (!use3d(h)) return;
    const host = root?.querySelector?.('#ost-stage-host');
    if (!host) return;
    try {
      if (!S.stage3d) {
        if (window.Stage3D.choice?.() == null) window.Stage3D.setEnabled(true);   // on by default here: kept like a click
        S.stage3d = window.Stage3D.create({tier:'face', notes:false});
        S.stage3d.on?.('failed', ()=>{ S.failed3d = true; drop3d(); (S.h || h).render(); });
        S.stage3d.on?.('ready', d=>{
          const H = S.h || h, name = m => { const k = m && typeof m === 'object' ? m.item : m; return S.names3d.get(k) || String(k); };
          S.miss3d = (d?.missing || []).map(name); S.sim3d = (d?.similar || []).map(name); S.bad3d = (d?.failed || []).map(name);
          const el = H.find('#ost-3d-miss'), html = missNote(H);
          if (el) { if (html) el.outerHTML = html; else el.remove(); } else if (html) H.find('#ost-stage-host')?.insertAdjacentHTML?.('afterend', html);
        });
        S.el3d = document.createElement('div'); S.el3d.className = 'ost-3d'; S.stage3d.mount(S.el3d);
      }
      if (S.el3d && S.el3d.parentNode !== host) host.appendChild(S.el3d);
      // the pieces the eye hides are left out on the stage only (an older stage without hide(): they are not sent)
      const can = typeof S.stage3d.hide === 'function', all = stagePieces(h, S.n), off = all.filter(p=>S.hide[S.n].has(p.id)), pieces = can ? all : all.filter(p=>!off.includes(p));
      const key = WHO_KEY[S.n] + '|' + pieces.map(p=>p.item + ':' + p.state).join(','), hid = off.map(p=>p.item).join(',');
      if (key !== S.key3d) { S.key3d = key; S.names3d = new Map(all.map(p=>[p.item, p.name])); S.stage3d.setLook(WHO_KEY[S.n], pieces.map(({id, ...p})=>p)); S.hid3d = ''; }
      if (can && hid !== S.hid3d) { S.hid3d = hid; S.stage3d.hide(off.map(p=>p.item)); }
    } catch { S.failed3d = true; drop3d(); h.render(); return; }
    thumbs3d(root, h);
  }
  // pieces without a picture: one drawn from the piece's 3D model, only for those on screen, one at a time (Stage3D.thumb
  // queues them after an idle moment); kept for this page visit
  function thumbs3d(root, h) {
    if (typeof IntersectionObserver !== 'function' || typeof window.Stage3D.thumb !== 'function') return;
    S.seen3d?.disconnect();
    const who = WHO_KEY[S.n];
    S.seen3d = new IntersectionObserver(list=>{
      for (const e of list) {
        if (!e.isIntersecting) continue;
        const ph = e.target, id = ph.dataset.t3, k = who + ':' + id;
        S.seen3d.unobserve(ph);
        if (S.thumbs.has(k)) continue;
        S.thumbs.set(k, '');
        // asked only while its card is still on the page and in view (checked again just before the download starts)
        const alive = ()=>{ if (!ph.isConnected) return false; const b = ph.getBoundingClientRect?.(); return !b || (b.bottom > -120 && b.top < (window.innerHeight || 0) + 120); };
        window.Stage3D.thumb(who, id, 192, {alive}).then(url=>{
          S.thumbs.set(k, url);
          if (ph.isConnected && use3d(h)) ph.outerHTML = window.Stage3D.thumbImg(url, 'ost-card-3d') + (ph.dataset.mark ? simMark(h, who, id) : '');
        }, e=>{ if (e?.code === 'none' || e?.code === 'bad') S.thumbs.set(k, 'x'); else S.thumbs.delete(k); });   // no model: the icon stays, never asked again
      }
    }, {rootMargin:'120px'});
    for (const ph of root.querySelectorAll('.ost-card-ph[data-t3]')) S.seen3d.observe(ph);
  }
  // pointing at a colour shows it on its card, at a row its piece on the stage; a loaded picture is zoomed to its piece; Enter in
  // the code box and a dropped file apply it; arrow keys move along the categories; Esc closes full screen. Once for the page:
  // root stays, what is in it is redrawn
  function listen(root) {
    if (!S.keys) {   // Esc anywhere on the page (the focus may be outside the studio); not in a dialog: that one closes itself
      S.keys = true;
      document.addEventListener('keydown', e=>{ if (e.key === 'Escape' && S.big && S.h && !e.defaultPrevented && !e.target?.closest?.('dialog') && S.root?.querySelector?.('#ost-app')) { e.preventDefault(); S.big = false; draw(S.h); } });
    }
    if (!root?.addEventListener || S.root === root) return;
    S.root = root;
    const here = fn => e => { if (S.h && e.target?.closest?.('#ost-app')) fn(e, e.target); };
    root.addEventListener('pointerover', e=>{ if (S.h && e.pointerType !== 'touch') point(S.h, e.target); });
    root.addEventListener('load', here((e, el)=>fit(el)), true);
    root.addEventListener('keydown', here((e, el)=>{
      if (e.key === 'Enter' && el.id === 'ost-code-in') { e.preventDefault(); void apply(S.h); return; }
      const tab = el.closest?.('.ost-tab');
      if (tab && /^(Arrow(Up|Down|Left|Right)|Home|End)$/.test(e.key)) {   // the categories: one stop for Tab, the arrows move along them
        const all = [...tab.parentNode.querySelectorAll('.ost-tab')], i = all.indexOf(tab), j = e.key === 'Home' ? 0 : e.key === 'End' ? all.length - 1 : (i + (/Up|Left/.test(e.key) ? -1 : 1) + all.length) % all.length;
        e.preventDefault(); all[j]?.focus?.();
      }
    }));
    root.addEventListener('dragover', here((e, el)=>{ if (el.closest('#ost-code')) e.preventDefault(); }));
    root.addEventListener('drop', here((e, el)=>{ if (!el.closest('#ost-code')) return; e.preventDefault(); const f = e.dataTransfer?.files?.[0], text = e.dataTransfer?.getData?.('text/plain');
      if (f) void fileIn(S.h, f); else if (text) { leave(); S.paste = {text:text.trim(), busy:false, res:null}; void apply(S.h); } }));
  }
  function point(h, el) {
    const n = S.n, id = el?.closest?.('.ost-card .ost-swatch')?.dataset.id || '', row = el?.closest?.('.ost-look-row')?.dataset.id || '';
    if (row !== S.lit3d) { S.lit3d = row; try { S.stage3d?.glow?.(row ? id3(info(h, n, row)) : null); } catch { /* the stage's own problem */ } }
    if (id === S.peek) return;
    const was = S.peek; S.peek = id;
    if (!ready(h)) return;
    const ix = index(h, n), on = new Set(ids(h, n)), parts = [...new Set([was, id].map(x=>ix.get(x)?.t).filter(Boolean))].filter(t=>h.find('#' + cardId(n, t))).map(t=>['#' + cardId(n, t), card(h, n, t, on)]);
    if (parts.length) draw(h, parts);
  }

  // ---- extras: Surprise me, a photo of the look ------------------------------------------------------------------------
  // a photo (1080 x 1350, the stage's own camera) in a window of its own, made here: Save, Copy, Close
  async function photo(h) {
    const st = S.stage3d, n = S.n; if (!st?.photo) { tellNow(h, 'bad', null, [h=>h.t('ostPhotoNo')]); return; }
    let blob; try { blob = await st.photo({w:1080, h:1350, caption:`${h.who[n]} · Astra XO by JazzBuzz`}); } catch { tellNow(h, 'bad', null, [h=>h.t('ostPhotoNo')]); return; }
    const url = URL.createObjectURL(blob), dlg = document.createElement('dialog'), im = document.createElement('img'), bar = document.createElement('div');
    dlg.className = 'ost-photo'; im.src = url; im.alt = h.t('ostPhoto'); bar.className = 'ost-photo-b';
    const btn = (label, fn, cls = 'btn ghost') => { const b = document.createElement('button'); b.type = 'button'; b.className = cls; b.textContent = label; b.addEventListener('click', fn); bar.append(b); return b; };
    btn(h.t('ostPhotoSave'), ()=>{ const a = document.createElement('a'); a.href = url; a.download = `${h.who[n]}-outfit.png`; document.body.append(a); a.click(); a.remove(); }, 'btn primary');
    if (navigator.clipboard?.write && typeof ClipboardItem === 'function') btn(h.t('ostPhotoCopy'), async e=>{ const b = e.currentTarget; try { await navigator.clipboard.write([new ClipboardItem({'image/png':blob})]); b.textContent = h.t('ostPhotoDone'); } catch { b.textContent = h.t('ostPhotoNo'); } });
    btn(h.t('ostClose'), ()=>dlg.close());
    dlg.append(im, bar); dlg.addEventListener('close', ()=>{ URL.revokeObjectURL(url); dlg.remove(); });
    dlg.addEventListener('click', e=>{ if (e.target === dlg) dlg.close(); });   // a click beside the picture closes it
    document.body.append(dlg); dlg.showModal();
  }

  // ---- markup -----------------------------------------------------------------------------------------------------------
  const popped = id => !!S.pop && S.pop.id === id && Date.now() - S.pop.at < 420;   // just put on: the short pop plays once
  const pill = (cls, text) => `<em class="ost-pill ${cls}">${text}</em>`;
  const waitName = (h, P) => typeof P?.name === 'function' ? P.name(h) : String(P?.name || '');
  // up to four of an outfit's pieces, the big ones first
  const BIG = ['full', 'tops', 'jackets', 'bottoms', 'shoes', 'hats', 'masks', 'under', 'gear', 'glasses', 'jewellery', 'gloves'];
  const bigOf = x => { const i = BIG.indexOf(x.cat); return i < 0 ? BIG.length : i; };
  function mosaic(h, n, kits) {
    const list = kits.map(([id])=>info(h, n, id)).sort((a, b)=>(hasPic(h, n, b) ? 1 : 0) - (hasPic(h, n, a) ? 1 : 0) || bigOf(a) - bigOf(b)).slice(0, 4);
    return `<span class="ost-mosaic n${list.length}" aria-hidden="true">${list.map(x=>`<span>${pict(h, n, x)}</span>`).join('') || h.icon('plus')}</span>`;
  }
  // step 1: what is worn now and the places of the save, ten in the game's list; the one it hides comes last, and only while it
  // holds something or is open. Small tiles: two rows on a wide page, one row that scrolls on a phone
  function outfits(h, n, d) {
    const sel = S.sel[n], dis = h.blocked() ? 'disabled' : '', asks = S.place?.n === n;
    const one = (id, o, t, name, line, pills) => { const on = sel === (o ? o.slot : 'now'), no = asks && !!o && (!!o.lock || o.listed === false), label = [name, line].filter(Boolean).join(', ');   // while the page asks for a place: not this one
      return `<div class="ost-of${on ? ' on' : ''}${busy(full(t)) ? '' : ' free'}${no ? ' no' : ''}" id="ost-o${n}-${id}"><button type="button" class="bx-hit" data-action="ostPick" data-slot="${o ? h.esc(o.slot) : 'now'}" aria-pressed="${on}" aria-label="${h.esc(label)}" title="${h.esc(label)}" ${no ? 'disabled' : dis}></button>${mosaic(h, n, t.kits)}<span class="ost-of-t"><b>${o?.listed === false ? h.icon('eyeoff') : ''}${h.esc(name)}</b><small>${h.esc(line)}</small><span class="ost-pills">${pills}</span></span></div>`; };
    const now = d.now?.kits || [], taken = takenBy(h, n), open = on => on ? pill('open', h.esc(h.t('ostEditing'))) : '';
    const place = o => { const t = holds(h, n, o), x = h.oedit[n].has(o.slot), bad = x && faults(h, n, o.slot)?.bad.length;
      const line = taken.has(o.slot) ? h.tv('ostTakenBy', {name:taken.get(o.slot)}) : t.kits.length ? holdText(h, d, t, o, ' · ') : o.lock === 'unknown' ? h.t('ostUnreadable')
        : !x && h.gone?.(n, o.slot) ? `${h.tv('ozFree')} · ${h.tv('ozInstead', {name:o.name || h.t('ozOne')})}` : holdText(h, d, t, o, ' · ');
      return one(d.outfits.indexOf(o), o, t, placeText(h, d, o), line, open(sel === o.slot) + (bad ? pill('bad', h.icon('alert') + h.esc(h.t('ostNotReady'))) : x || h.gone?.(n, o.slot) ? pill('ch', h.esc(h.t('ostChangedTag'))) : '') + (o.lock === 'worn' ? pill('', h.esc(h.tv('ozWornTag'))) : '')); };
    const p = asks ? `<div class="ost-ask" role="status">${h.icon('hanger')}<span>${h.esc(h.tv('ostPlaceAsk', {name:waitName(h, S.place)}))}</span>${h.button(h.t('ostCancel'), 'ostPlaceNo', 'ghost small-btn')}</div>` : '';
    const list = d.outfits.filter(o=>o.listed !== false), hid = d.outfits.filter(o=>o.listed === false && (busy(holds(h, n, o)) || sel === o.slot));
    return `<div class="ost-outfits${p ? ' asking' : ''}" id="ost-outfits" role="group" aria-label="${h.esc(h.t('ostStepOutfit'))}">${p}${one('now', null, {kits:now}, h.t('ostKind_worn'), piecesText(h, now.length), sel === 'now' ? pill('', h.esc(h.t('ostLookOnly'))) : '')}${[...list, ...hid].map(place).join('')}</div>`;
  }
  // the code box: an outfit code, an outfit file or one piece's number goes into the picked outfit (or a free place)
  function codeLine(h, n, d) {
    const to = target(h, n), P = S.paste, off = h.blocked(), R = P.res;
    const where = to ? h.tv('ostApplyTo', {place:placeText(h, d, to)}) : h.t('ostApply');
    const leftOut_ = Array.isArray(R?.left) && R.left.length ? `<p>${h.esc(h.t('ostLeft'))}</p><ul>${R.left.slice(0, 60).map(x=>`<li><b>${h.esc(bareName(x?.name) ? h.tv('ostBareId', {id:String(x?.id || '?')}) : x.name)}</b> ${h.esc(why(h, n, String(x?.why || '')))}</li>`).join('')}</ul>` : '';
    const notes = (Array.isArray(R?.notes) ? R.notes : []).filter(k=>h.t('ostNote_' + k)).map(k=>`<p>${h.esc(h.t('ostNote_' + k))}</p>`).join('');
    const many = R?.file ? `<p class="ost-filemany"><span>${h.esc(h.t('ostFileMany'))}</span>${R.file.list.slice(0, 24).map((x, i)=>i === R.file.at ? '' : `<button type="button" class="bx-chip" data-action="ostFilePick" data-i="${i}" ${off ? 'disabled' : ''}>${h.esc([x?.name || 'Outfit', h.who[nOf(x?.who)] || ''].filter(Boolean).join(' · '))} <small>${Number(x?.pieces) || 0}</small></button>`).join('')}</p>` : '';
    const res = !R ? '' : `<div class="ost-res ${R.kind}" role="status">${h.icon({ok:'check', ask:'user', tip:'info'}[R.kind] || 'alert')}<div><b>${h.esc(R.text)}</b>${leftOut_}${notes}${many}</div>${R.kind === 'ask' ? h.button(h.tv('ostOtherGo', {who:h.who[R.go]}), 'ostOtherGo', 'primary small-btn', off, `data-who="${R.go}"`) : ''}<button type="button" class="ost-x" data-action="ostResX" aria-label="${h.esc(h.t('ostClose'))}">${h.icon('x')}</button></div>`;
    return `<div class="ost-code" id="ost-code"><div class="ost-code-in">${glyph('code')}<input id="ost-code-in" type="text" maxlength="70000" placeholder="${h.esc(h.tv('ozPaste'))}" aria-label="${h.esc(h.tv('ozPaste'))}" autocomplete="off" spellcheck="false" value="${h.esc(P.text)}" ${off ? 'disabled' : ''}><label class="ost-file" title="${h.esc(h.t('ostFile'))}">${h.icon('folder')}<input id="ost-file" type="file" accept=".txt,.json,.code,text/plain,application/json" aria-label="${h.esc(h.t('ostFile'))}" ${off ? 'disabled' : ''}></label></div>`
      + h.button(P.busy ? h.t('ostChecking') : where, 'ostApply', 'primary small-btn ost-apply', off || P.busy || !to) + `${res}</div>`;
  }
  // the small words on a card's picture, never over its name. 2026-12-13 (Trial; the owner: "add the missing pieces to the
  // studio outfit"): a costume or mission piece (the engine's allow: nobody can own it, the place's "Allow it" lets it in)
  // says so, "Costume · Trial", where it said "Trial" only; every other card as before
  const costumeTag = h => `${h.t('ostCostumeTag')} · ${h.t('trialTag')}`, costumeHow = (h, n) => h.tv('ostCostumeHow', {who:h.who[n], button:h.t('ostAllow')});
  function marks(h, v) {
    const tag = (cls, text) => `<span class="bx-tag ${cls}">${text}</span>`;
    return tag('wearing', h.icon('check') + h.esc(h.t('ostWorn')))   // always there, shown while it is on: a click adds no element
      + (v.why === 'stall_locked' ? tag('warn', h.icon('lock') + h.esc(h.t('ostLocked'))) : v.story && !v.owned ? tag('story', h.esc(h.t('ostStory')))
        : v.watch && !v.owned ? tag('', h.esc(h.t('ostWatch'))) : '')   // 2026-12-11 review (save-safety-2): the Clothing tab's Hideout watch tag
      + (v.why === 'unknown_state' || v.why === 'untested_state' ? tag('', h.esc(h.t('ostNotTested'))) : '')
      + (v.allow ? tag('trial costume', h.esc(costumeTag(h))) : v.trial ? tag('trial', h.esc(h.t('trialTag'))) : '');
  }
  // the colours of a style: round dots under the name; "+8" opens all of them over the card
  function dots(h, n, t, cur, on, dis) {
    if (t.v.length < 2) return '';
    const open = S.cols === t.v[0].id, few = open || t.v.length <= DOTS + 1, list = few ? t.v : t.v.slice(0, DOTS);
    if (!list.includes(cur)) list[DOTS - 1] = cur;   // the shown colour always has its dot
    const dot = v => `<button type="button" class="ost-swatch${v.id === cur.id ? ' on' : ''}${v.why && !v.allow ? ' off' : ''}${on.has(v.id) ? ' worn' : ''}" style="--sw:${OC.colour(v)}" data-action="ostPut" data-id="${h.esc(v.id)}" title="${h.esc(v.allow ? [v.name, v.tone, costumeTag(h)].filter(Boolean).join(' · ') : v.tone || t.name)}" aria-label="${h.esc([t.name, v.name, v.tone, v.allow && costumeTag(h)].filter(Boolean).join(', '))}" aria-pressed="${on.has(v.id)}" ${dis}></button>`;
    const n_ = h.esc(h.tv('ostColours', {n:t.v.length}));
    const more = few && !open ? '' : `<button type="button" class="ost-sw-more" data-action="ostCols" data-id="${h.esc(t.v[0].id)}" aria-expanded="${open}" aria-label="${n_}">${open ? h.icon('x') : '+' + (t.v.length - DOTS)}</button>`;
    return `<div class="ost-sw${open ? ' open' : ''}" role="group" aria-label="${n_}">${open ? more : ''}${list.map(dot).join('')}${open ? '' : more}</div>`;
  }
  // one style: the whole card is the button (bx-hit), its dots and heart stand above it. It shows the colour that is on, the
  // one pointed at, picked last or searched for, else the first that can be saved
  function card(h, n, t, on) {
    const X = S.cata[n], worn = t.v.find(v=>on.has(v.id)), vs = S.costume ? t.v.filter(v=>v.allow) : t.v, fav = favs(n).has(t.k);   // the filter: the card never goes to a normal colour, but to the one that is on
    const cur = worn || vs.find(v=>v.id === S.pick[n].get(t.k)) || vs.find(v=>v.id === X.tone.get(t)) || (S.costume && vs[0]) || t.v.find(v=>!v.why) || t.v.find(v=>v.allow) || t.v[0];
    const v = t.v.find(x=>x.id === S.peek) || cur, off = t.v.every(x=>x.why && !x.allow), dis = h.blocked() ? 'disabled' : '', x = {...v, cat:X.C.place(t).cat, sub:t.sub, place:t.place};
    const by = t.by?.length ? h.tv('ostByWho', {list:t.by.join(', ')}) : '';   // a costume piece: how it is saved, then who wears it
    const label = [t.name, v.name, v.tone, worn ? h.t('ostWorn') : v.owned ? h.t('ostOwned') : ''].filter(Boolean).join(', '), tip = v.why && !v.allow ? why(h, n, v.why) : v.allow ? [costumeHow(h, n), by].filter(Boolean).join(' ') : by;
    const heart = `<button type="button" class="ost-fav${fav ? ' on' : ''}" data-action="ostFav" data-k="${h.esc(t.k)}" aria-pressed="${fav}" aria-label="${h.esc(h.tv(fav ? 'ostFavDel' : 'ostFavAdd', {name:t.name}))}" title="${h.esc(h.tv(fav ? 'ostFavDel' : 'ostFavAdd', {name:t.name}))}">${glyph('heart')}</button>`;
    return `<div class="ost-card bx-card${worn ? ' on' : ''}${off ? ' off' : ''}${worn && popped(worn.id) ? ' pop' : ''}" id="${cardId(n, t)}"><button type="button" class="ost-card-main bx-hit" data-action="ostPut" data-id="${h.esc(cur.id)}" aria-pressed="${!!worn}" aria-label="${h.esc(label)}" ${dis}${tip ? ` title="${h.esc(tip)}"` : ''}></button>`
      + `<span class="ost-card-pic bx-pic">${pict(h, n, x, true)}<span class="ost-card-marks">${marks(h, v)}</span>${v.owned ? `<span class="bx-mark ok" title="${h.esc(h.t('ostOwned'))}" aria-hidden="true">${h.icon('check')}</span>` : ''}<span class="ost-off" aria-hidden="true">${h.esc(h.t('ostTapOff'))}</span></span>${heart}`
      + `<b class="bx-name">${h.esc(t.name)}</b><small class="bx-note${v.name ? ' own' : ''}"><span>${h.esc([v.name, v.tone].filter(Boolean).join(' · ') || kindText(h, x))}</span>${t.v.length > 1 ? `<i>${h.esc(h.tv('ostColours', {n:t.v.length}))}</i>` : ''}</small>${dots(h, n, t, cur, on, dis)}</div>`;
  }
  // ready outfits: the game's own, the ready-made ones, uniforms and costumes, the story missions' and modded looks, by name
  // (and mission). A lock says how many of a look's pieces can't be saved
  const LOOK_KINDS = ['game', 'preset', 'costume', 'story', 'modded'];
  const LOOK_WORD = {game:'ostLk_game', preset:'ozReady', costume:'ozUniform', story:'ozStory', modded:'ozModded'};
  const lookKindName = (h, k) => LOOK_WORD[k] ? h.tv(LOOK_WORD[k]) : '';
  function looksOf(n) {
    const w = OC.norm(S.q).split(' ').filter(Boolean);
    return (S.data[n]?.d?.looks || []).filter(l=>LOOK_KINDS.includes(l.kind) && w.every(x=>OC.norm(`${l.name} ${l.group || ''}`).includes(x)));
  }
  const lookId = (n, l) => `ost-l${n}-${S.data[n].d.looks.indexOf(l)}`;
  const lookOn = (h, n, l) => kitsEq(cur(h, n).t.kits, l.kits);
  function lookCard(h, n, l) {   // one tap puts all of it into the picked place
    const on = lookOn(h, n, l), no = l.kits.filter(([id])=>{ const v = vOf(h, n, id); return !!v && !!v.why && !v.allow; }).length, lock = no ? h.tv('ostLookLocked', {n:no}) : '';
    return `<div class="ost-lookcard bx-card${on ? ' on' : ''}${on && popped(l.id) ? ' pop' : ''}${no ? ' part' : ''}" id="${lookId(n, l)}"><button type="button" class="bx-hit" data-action="ostLook" data-id="${h.esc(l.id)}" aria-pressed="${on}" aria-label="${h.esc([l.name, piecesText(h, l.kits.length), lock].filter(Boolean).join(', '))}" ${h.blocked() ? 'disabled' : ''}></button>`
      + `<span class="bx-pic">${mosaic(h, n, l.kits)}<span class="ost-card-marks"><span class="bx-tag wearing">${h.icon('check')}${h.esc(h.t('ostOnNow'))}</span>${no ? `<span class="bx-tag warn">${h.icon('lock')}${h.esc(lock)}</span>` : ''}</span></span>`
      + `<b class="bx-name">${h.esc(l.name)}</b><small class="bx-note"><span>${h.esc([lookKindName(h, l.kind), piecesText(h, l.kits.length)].filter(Boolean).join(' · '))}</span></small></div>`;
  }
  // the categories: tiles beside the cards (above them on a narrow page), each with how many styles it holds that can be saved
  // and, while the outfit has one of its pieces, that piece's picture. One stop for Tab; the arrows move along them
  const catsOf = (n, V) => V.cats.includes('looks') || !looksOf(n).length ? V.cats : [...V.cats, 'looks'];
  function areas(h, n, V) {
    const mine = ids(h, n).map(id=>info(h, n, id));
    const one = id => { const on = id === S.cat, has = id === 'all' || id === 'npc' || id === 'looks' ? [] : mine.filter(x=>x.cat === id), x = has.find(y=>hasPic(h, n, y)) || has[0], c = id === 'looks' ? looksOf(n).length : V.count[id] || 0;
      return `<button type="button" role="tab" class="ost-tab${on ? ' on' : ''}${c ? '' : ' none'}${x ? ' has' : ''}" data-action="ostCat" data-cat="${id}" aria-selected="${on}" tabindex="${on ? 0 : -1}" title="${h.esc(catName(h, id))}">${catIcon(h, id)}<span><b>${h.esc(catName(h, id))}</b><small>${h.esc(num(h, c))}</small></span><i class="ost-tab-pic" aria-hidden="true">${x ? pict(h, n, x) : ''}</i></button>`; };
    return `<div class="ost-areas" id="ost-areas" role="tablist" aria-orientation="vertical" aria-label="${h.esc(h.t('ostAdd'))}">${catsOf(n, V).map(one).join('')}</div>`;
  }
  function main(h, n, d, V) {
    const looks = S.cat === 'looks', on = new Set(ids(h, n)), shown = S.page * PAGE, find = h.t(looks ? 'ostFindLook' : 'ostSearch'), X = S.cata[n], C = X.C;
    const head = (name, count) => `<div class="bx-head"><h4>${h.esc(name)}</h4><small class="ost-count" role="status">${h.esc(count)}</small></div>`, styles = c => c === 1 ? h.t('ostStyleOne') : h.tv('ostCount', {n:num(h, c)});
    const chip = (action, isOn, inner, more = '', cls = '') => `<button type="button" class="bx-chip${cls}${isOn ? ' on' : ''}" data-action="${action}" aria-pressed="${!!isOn}" ${more}>${inner}</button>`;
    const cnt = c => ` <small>${h.esc(num(h, c))}</small>`, chev = h.icon('chevron');
    const wrap = html => `<div class="ost-main" id="ost-main">${html}</div>`, more = left => left > 0 ? h.moreBtn(h.tv('ostShowMore', {n:num(h, left)}), 'ostMore') : '';
    const grid = html => `<div class="ost-grid bx-grid">${html}</div>`;
    const search = `<label class="bx-search">${h.icon('search')}<input class="ost-q" id="ost-q" type="search" placeholder="${h.esc(find)}" aria-label="${h.esc(find)}" autocomplete="off" spellcheck="false" value="${h.esc(S.q)}"></label>`;
    if (looks) {   // the ready outfits, by kind
      const all = looksOf(n), kinds = LOOK_KINDS.filter(k=>all.some(l=>l.kind === k)), kind = kinds.includes(S.group) ? S.group : '', list = kind ? all.filter(l=>l.kind === kind) : all;
      const row = kinds.length > 1 ? `<div class="ost-subs" role="group" aria-label="${h.esc(catName(h, 'looks'))}">${chip('ostLookKind', !kind, h.esc(h.t('ostAll')) + cnt(all.length), 'data-kind=""')}${kinds.map(k=>chip('ostLookKind', kind === k, h.esc(lookKindName(h, k)) + cnt(all.filter(l=>l.kind === k).length), `data-kind="${k}"`)).join('')}</div>` : '';
      const top = `<div class="bx-top ost-top" id="ost-top"><div class="ost-filters">${search}</div>${row}</div>`;
      const none = `<div class="ost-none bx-none">${h.icon('search')}<b>${h.esc(h.t('ostNoneTitle'))}</b><span>${h.esc(h.t('ostNone'))}</span>${S.q ? h.button(h.t('ostReset'), 'ostReset', 'row-btn') : ''}</div>`;
      return wrap(top + (list.length ? `<p class="muted small ost-hint">${h.esc(h.t('ostLooksHint'))}</p>${head(kind ? lookKindName(h, kind) : catName(h, 'looks'), num(h, list.length))}${grid(list.slice(0, shown).map(l=>lookCard(h, n, l)).join(''))}${more(list.length - shown)}` : none));
    }
    // the filters: Owned only, Favourites, Colour and Theme (each opens its row of chips), Costume pieces (Trial), Clear
    const famOf = id => OC.FAMILIES.find(f=>f.id === id), sw = f => `<i class="ost-fam" style="--sw:${f.css}" aria-hidden="true"></i>`;
    const tray = (id, word, name) => chip('ostTray', S.tray === id || !!name, `${h.esc(name || h.t(word))}${chev}`, `data-tray="${id}" aria-expanded="${S.tray === id}"`, ' ost-trayb');
    const filters = `<div class="ost-filters">${search}`
      + chip('ostOwned', S.owned, `<i class="ost-ok" aria-hidden="true">${h.icon('check')}</i>${h.esc(h.t('ostOwnedOnly'))}`, '', ' ost-own')
      + chip('ostFavs', S.favOn, `${glyph('heart')}${h.esc(h.t('ostFavs'))}`, '', ' ost-favs')
      + tray('fam', 'ostByColour', S.fam ? famName(h, S.fam) : '') + (V.cols.length || S.col ? tray('col', 'ostByTheme', S.col ? colName(h, n, S.col) : '') : '')
      // 2026-12-13 (Trial): "Costume pieces", when the save has one: only the styles with a costume or mission piece
      + (C.cos ? chip('ostCostume', S.costume, `${h.esc(h.t('ostAllowAll'))}<em class="trial-chip">${h.esc(h.t('trialTag'))}</em>`, '', ' ost-cos') : '')
      + (filtered() || S.q || S.sub ? chip('ostReset', false, `${h.icon('x')}${h.esc(h.t('ostReset'))}`, '', ' ost-clear') : '') + `</div>`;
    const trayRow = S.tray === 'fam' ? `<div class="ost-tray" role="group" aria-label="${h.esc(h.t('ostByColour'))}">${V.fams.map(x=>{ const f = famOf(x.id); return f ? chip('ostFam', S.fam === x.id, sw(f) + h.esc(famName(h, x.id)) + cnt(x.n), `data-fam="${x.id}"`) : ''; }).join('')}</div>`
      : S.tray === 'col' ? `<div class="ost-tray" role="group" aria-label="${h.esc(h.t('ostByTheme'))}">${V.cols.map(x=>chip('ostCol', S.col === x.id, h.esc(colName(h, n, x.id)) + cnt(x.n), `data-col="${h.esc(x.id)}"`)).join('')}</div>` : '';
    const subRow = V.subs.length > 1 ? `<div class="ost-subs" role="group" aria-label="${h.esc(h.t('ostLayers'))}">${chip('ostSub', !S.sub, h.esc(h.t('ostAll')) + cnt(V.subs.reduce((a, s)=>a + s.n, 0)), 'data-sub=""')}${V.subs.map(s=>chip('ostSub', S.sub === s.id, h.esc(subName(h, s.id)) + cnt(s.n), `data-sub="${h.esc(s.id)}"`, s.n ? '' : ' none')).join('')}</div>` : '';
    const how = S.costume ? `<p class="muted small ost-hint ost-cos-how" id="ost-cos-how">${h.esc(costumeHow(h, n))}</p>` : '';
    const said = V.said ? `<p class="muted small ost-said">${h.icon('search')}<span>${h.esc(h.tv('ostSaid', {said:V.said}))}</span></p>` : '';
    const hidden = S.every ? `<p class="ost-hidden-n">${h.icon('eyeoff')}<span>${h.esc(h.t('ostHiddenOn'))}</span>${h.button(h.t('ostHiddenHide'), 'ostEvery', 'ghost small-btn')}</p>`
      : V.hidden ? `<p class="ost-hidden-n">${h.icon('lock')}<span>${h.esc(h.tv('ostHiddenN', {n:num(h, V.hidden)}))}</span>${h.button(h.t('ostHiddenShow'), 'ostEvery', 'ghost small-btn')}</p>` : '';
    const top = `<div class="bx-top ost-top" id="ost-top">${filters}${trayRow}${subRow}</div>${how}${said}`;
    // a search looks in every category: the open one first, what the others hold under it
    const other = catsOf(n, V).filter(id=>id !== S.cat && id !== 'all' && id !== 'npc' && id !== 'looks' && V.count[id]);
    const rest = V.words.length && S.cat !== 'all' && S.cat !== 'npc' ? other : [];
    if (rest.length) { const tone = new Map(V.tone); for (const id of rest) for (const [t, v] of view(h, n, d, id).tone) tone.set(t, v); X.tone = tone; } else X.tone = V.tone;
    const found = [[S.sub ? subName(h, S.sub) : catName(h, S.cat), V.list], ...rest.map(id=>[catName(h, id), view(h, n, d, id).list])].filter(x=>x[1].length);
    const none = () => `<div class="ost-none bx-none">${h.icon('search')}<b>${h.esc(h.t('ostNoneTitle'))}</b><span>${h.esc(h.t('ostNone'))}</span>`
      + (V.words.length && other.length ? `<p class="ost-else"><span>${h.esc(h.t('ostElse'))}</span>${other.map(id=>`<button type="button" class="bx-chip" data-action="ostCat" data-cat="${id}">${catIcon(h, id)}${h.esc(catName(h, id))}${cnt(V.count[id])}</button>`).join('')}</p>` : '')
      + (V.words.length || filtered() || S.sub ? h.button(h.t('ostReset'), 'ostReset', 'row-btn') : '') + `</div>`;
    let left = shown;
    const groups = found.map(([name, of])=>{ const part = of.slice(0, left); left -= part.length;
      return part.length ? `<section class="ost-group">${head(name, styles(of.length))}${grid(part.map(t=>card(h, n, t, on)).join(''))}</section>` : ''; }).join('');
    return wrap(top + (groups ? groups + more(found.reduce((a, x)=>a + x[1].length, 0) - shown) : none()) + hidden);
  }
  function picker(h, n, d) { const V = view(h, n, d); return `<div class="ost-pick"><div class="ost-pickin">${areas(h, n, V)}${main(h, n, d, V)}</div></div>`; }
  // what is in the outfit. 2026-12-11 (the owner: "i see couple of things there?"): named pieces first, those the game has no
  // name for in one line that opens (by kind when none has a name). 2026-12-16: the whole row opens what can be done with the
  // piece (its colours, how it is worn, where it is in the catalog, its code); the eye and the x stay on the row
  const ORDER = ['hats', 'masks', 'glasses', 'jackets', 'full', 'tops', 'under', 'jewellery', 'gloves', 'gear', 'bottoms', 'shoes'];
  const ord = x => { const i = ORDER.indexOf(x.cat); return i < 0 ? ORDER.length : i; };
  function rowMenu(h, n, x, off) {
    const t = x.t, dis = off ? 'disabled' : '', many = t ? t.v.length : 0;
    const cols = many > 1 ? `<span class="ost-row-cols" role="group" aria-label="${h.esc(h.tv('ostColours', {n:many}))}">${t.v.slice(0, 30).map(v=>`<button type="button" class="ost-swatch${v.id === x.id ? ' on worn' : ''}${v.why && !v.allow ? ' off' : ''}" style="--sw:${OC.colour(v)}" data-action="ostPut" data-id="${h.esc(v.id)}" title="${h.esc(v.name || v.tone || t.name)}" aria-label="${h.esc([t.name, v.name, v.tone].filter(Boolean).join(', '))}" aria-pressed="${v.id === x.id}" ${dis}></button>`).join('')}${many > 30 ? `<small>+${many - 30}</small>` : ''}</span>` : '';
    const b = (action, ic, label) => `<button type="button" class="btn row-btn" data-action="${action}" data-id="${h.esc(x.id)}">${ic}${h.esc(label)}</button>`;
    return `<div class="ost-menu">${cols}${wayChips(h, n, x.id, off)}<span class="ost-menu-b">${t ? b('ostShowIn', h.icon('search'), h.t('ostShowIn')) : ''}${b('ostPieceCode', glyph('copy'), h.tv('ostPieceCode', {code:'0x' + x.id.toUpperCase()}))}</span></div>`;
  }
  function lookPanel(h, n, d) {
    const c = cur(h, n), who = h.who[n], off = h.blocked() || isHid(c), eye = use3d(h), had = c.x || c.gone || c.wait ? new Map(c.o ? c.o.kits : d.now?.kits || []) : null;   // the hidden place: no piece off or back
    const rows = c.t.kits.map(([id])=>info(h, n, id)).sort((a, b)=>ord(a) - ord(b)), bare = rows.filter(noName), named = rows.filter(x=>!noName(x));
    const isNew = x => !!had && had.size > 0 && !had.has(x.id), inNow = new Set(rows.map(x=>x.id)), gone = had ? [...had.keys()].filter(id=>!inNow.has(id)).map(id=>info(h, n, id)) : [];
    const text = x => [x.own, x.tone, kindText(h, x)].filter(Boolean).join(' · ');
    const b = (action, x, label, ic, cls = '', more = '') => `<button type="button" class="ost-x ${cls}" data-action="${action}" data-id="${h.esc(x.id)}" aria-label="${h.esc(label)}" title="${h.esc(label)}" ${more}>${ic}</button>`;
    const row = x => { const no = noName(x), hid = S.hide[n].has(x.id), open = S.menu === x.id, nm = nameOf(h, n, x.id);
      return `<li class="ost-look-row${no ? ' bare' : ''}${popped(x.id) ? ' pop' : ''}${hid ? ' hid' : ''}${open ? ' open' : ''}" data-id="${h.esc(x.id)}"><button type="button" class="ost-row-hit" data-action="ostMenu" data-id="${h.esc(x.id)}" aria-expanded="${open}" aria-label="${h.esc(h.tv('ostMoreFor', {name:nm}))}" title="${h.esc(h.tv('ostMoreFor', {name:nm}))}"></button>`
        + `<span class="ost-look-pic">${pict(h, n, x)}</span><span class="ost-look-t"><b>${h.esc(no ? kindText(h, x) : x.name)}</b><small${x.own ? ' class="own"' : ''}>${isNew(x) ? `<em class="ost-new">${h.esc(h.t('ostNew'))}</em>` : ''}${h.esc(no ? h.tv('ostBareId', {id:x.id}) : text(x))}</small>${leftTag(h, x.v)}</span>`   // 2026-12-12: its tag under the name, so the buttons keep their line
        + (eye ? b('ostEye', x, h.tv(hid ? 'ostEyeShow' : 'ostEyeHide', {name:nm}), hid ? h.icon('eyeoff') : glyph('eye'), hid ? 'lit' : '', `aria-pressed="${hid}"`) : '')
        + b('ostDel', x, h.tv('ostRemove', {name:nm}), h.icon('x'), 'del', off ? 'disabled' : '')
        + (open ? rowMenu(h, n, x, off) : '') + `</li>`; };
    const fold = (key, label, x, list) => { const open = S.bare.has(key);
      return `<li class="ost-look-more${open ? ' open' : ''}"><button type="button" data-action="ostBare" data-key="${key}" aria-expanded="${open}"><span class="ost-look-pic"><span class="ost-card-ph" aria-hidden="true">${h.icon(iconOf(x))}</span></span><span>${h.esc(label)}</span>${h.icon('chevron')}</button></li>${open ? list.map(row).join('') : ''}`; };
    const rest = !bare.length ? '' : named.length ? fold('all', bareText(h, bare.length), {cat:'looks'}, bare)
      : [...new Set(bare.map(x=>x.cat))].map(id=>{ const list = bare.filter(x=>x.cat === id); return fold(id, `${catName(h, id)} · ${piecesText(h, list.length)}`, {cat:id}, list); }).join('');
    const over = c.o ? '' : (d.now?.over || []).map(({id})=>{ const x = info(h, n, id); return `<li class="ost-look-row over" data-id="${h.esc(id)}"><span class="ost-look-pic">${pict(h, n, x)}</span><span class="ost-look-t"><b>${h.esc(nameOf(h, n, id))}</b><small>${h.esc(h.t('ostOnTop'))}</small></span></li>`; }).join('');
    const back = gone.length ? `<h5 class="ost-look-sub">${h.esc(h.t('ostTakenOff'))} <small>${gone.length}</small></h5><ul class="ost-look off">${gone.map(x=>`<li class="ost-look-row gone" data-id="${h.esc(x.id)}"><span class="ost-look-pic">${pict(h, n, x)}</span><span class="ost-look-t"><b>${h.esc(noName(x) ? kindText(h, x) : x.name)}</b><small>${h.esc(noName(x) ? h.tv('ostBareId', {id:x.id}) : text(x))}</small></span>${h.button(h.t('ostPutBack'), 'ostBack', 'row-btn', off, `data-id="${h.esc(x.id)}"`)}</li>`).join('')}</ul>` : '';
    const list = rows.length || over ? `<ul class="ost-look">${named.map(row).join('')}${rest}${over}</ul>` : `<div class="ost-look-empty">${h.icon('hanger')}<span>${h.esc(h.t('ostEmptyLook'))}</span></div>`;
    const cmp = had ? h.tv('ostCompared', {on:rows.filter(x=>!had.has(x.id)).length, off:gone.length}) : !c.o ? h.tv('ostNoteWorn', {who}) : '';
    const adv = `<button type="button" class="ost-advb" data-action="ostAdv" aria-expanded="${S.adv}" title="${h.esc(h.t('ostAdv'))}">${h.icon('edit')}<span>${h.esc(h.t('ostAdv'))}</span></button>`;
    return `<section class="ost-lookbox" id="ost-look" aria-label="${h.esc(h.tv('ostWearing', {who}))}"${S.adv ? ' hidden' : ''}><div class="ost-lookhead"><b>${h.esc(h.tv('ostWearing', {who}))}</b>${rows.length ? `<span class="ost-num">${rows.length}</span>` : ''}${cmp ? `<small>${h.esc(cmp)}</small>` : ''}${adv}</div><div class="ost-lookscroll">${list}${back}</div></section>`;
  }
  // what the outfit says before it is saved, beside "ready": pairs the game never wears together, a top or bottoms missing,
  // the pieces the save gets with it (and whether its list has room for them), costume pieces, what the game does by itself
  function soft(h, n, d, c) {
    const t = c.t, out = [], line = (text, fix = '', cls = 'warn', ic = 'info') => { if (text) out.push(`<p class="oe-check ${cls}">${h.icon(ic)}<span>${h.esc(text)}</span>${fix}</p>`); };
    const at = t.kits.map(([id])=>info(h, n, id)), slots = new Set(at.map(i=>i.slot)), cats = new Set(at.map(i=>i.cat)), tips = d.tips || {}, has = k => t.kits.some(([id])=>(tips[k] || []).includes(id));
    if (d.fit) { for (const r of [...(d.fit.never || []), ...(d.fit.maybe || [])]) if (slots.has(r.a) && slots.has(r.b)) line(h.t(r.k === 'braTop' ? 'ostWarnBra' : 'ostFit_' + r.k)); }
    else if (n === 0 && slots.has(BRA) && slots.has(TOP)) line(h.t('ostWarnBra'));   // an older engine
    if (t.kits.length && !cats.has('full') && !cats.has('under')) { if (!cats.has('tops') && !cats.has('jackets')) line(h.tv('ostNoTop', {who:h.who[n]})); if (!cats.has('bottoms')) line(h.tv('ostNoBottom', {who:h.who[n]})); }
    if (c.x && c.o?.once) line(h.t('ostOnce'));
    const adds = at.filter(i=>i.v && !i.v.owned && !i.v.allow).length;
    if (adds) line(adds === 1 ? h.tv('ostAddsOne', {who:h.who[n]}) : h.tv('ostAddsN', {n:adds, who:h.who[n]}), '', 'info', 'plus');
    const cl = d.space?.clothes, all = new Set();
    for (const [, y] of h.oedit[n]) for (const [id] of y.kits || []) { const v = vOf(h, n, id); if (v && !v.owned && !v.allow) all.add(id); }
    if (cl && cl.max > 0 && all.size && cl.used + all.size > cl.max) line(h.tv('ostAddsOver', {who:h.who[n], n:num(h, all.size), max:num(h, cl.max)}), S.owned ? '' : h.button(h.t('ostOwnedOnly'), 'ostOwnedGo', 'row-btn', h.blocked()), 'bad', 'alert');
    if (t.allow && t.kits.some(([id])=>costume(h, n, id))) line(h.tv('ostCostumeIn', {who:h.who[n]}), '', 'info', 'sparkle');
    if (has('mask') || has('trunk')) line(h.t('ostTipMask'));
    if (has('vest')) line(h.t('ostTipVest')); else if (has('armour')) line(h.t('ostTipArmour'));
    if (has('head')) line(h.t('ostTipHead'));
    if ((tips.photoLabels || tips.photo || []).includes(t.label)) line(h.t('ostTipPhoto'));
    if (t.kits.length > (d.warnPieces || 11)) line(h.tv('ostWarnMany', {n:d.warnPieces || 11}));
    return out.join('');
  }
  // step 3: ready, or what is wrong and the button that fixes it. 2026-12-12 (the owner: "why we have prepare changes here and
  // there!"): Prepare changes is only the page's own, in its bar at the bottom (data-action "patch"; the card had a second
  // one). That one waits while an outfit here is checked or can't be saved (OutfitStudio.busy, blocked); this card says where
  // it is when it can be pressed. 2026-12-16: pieces refused for one reason stand in one row with one button
  function saveCard(h, n, d) {
    const c = cur(h, n), off = h.blocked(), x = c.x, f = x && faults(h, n, c.o.slot), bad = f?.bad || [], busy_ = !!f?.busy, total = h.oedit[0].size + h.oedit[1].size + (h.outs?.() || 0), others = blockedOutfits(h).filter(o=>o.who !== n || o.slot !== c.o?.slot), wait = checking(h);
    const state = c.wait ? ['none', 'hanger', h.t('ostSayPick')] : busy_ ? ['busy', '', h.t('ostChecking')] : bad.length ? ['bad', 'alert', h.t('ostNotReady')] : x || c.gone ? ['ok', 'check', h.t('ostReady')] : total ? (others.length ? ['bad', 'alert', h.t('ostNotReady')] : ['ok', 'check', h.tv('ostInChanges', {n:total})]) : ['none', '', h.t('ostNothing')];
    const press = state[0] === 'ok' && !off && !wait && !others.length && (h.canPatch ? h.canPatch() : true);   // the bar's Prepare changes is on
    const lineOf = p => p.text && (!p.code || !h.t('ostWhy_' + p.code)) ? p.text : p.code ? why(h, n, p.code) : h.t('ostNoAnswer');
    // 2026-12-12 (Trial): look_garment, a piece of another character's look the character has on (engine app._oe_look): the
    // engine says it only when "Allow" lets it in; such a piece mostly has no tile, and set() keeps allow for one without
    const can = p => { const v = p.id ? vOf(h, n, p.id) : null; return !c.t.allow && (p.code === 'look_garment' ? !v || !!v.allow : p.id ? !!v?.allow && (!p.code || p.code === 'unowned_garment' || p.code === 'unverified_garment') : ALLOWED.includes(p.code) && c.t.kits.some(([id])=>costume(h, n, id))); };
    const fix = p => { const i = p.id ? info(h, n, p.id) : null, name = i ? (noName(i) ? `${kindText(h, i)} ${i.id}` : [i.name, i.own, i.tone].filter(Boolean).join(', ')) : '';
      return `<li class="ost-bad">${i ? `<span class="ost-look-pic">${pict(h, n, i)}</span>` : h.icon('alert')}<span class="ost-look-t">${name ? `<b>${h.esc(name)}</b>` : ''}<small>${h.esc(lineOf(p))}</small></span><span class="ost-fix">${can(p) ? h.button(`${h.t('ostAllow')} · ${h.t('trialTag')}`, 'ostAllow', 'row-btn', off) : ''}${p.id ? h.button(h.t('ostTakeItOff'), 'ostDel', 'row-btn primary', off, `data-id="${h.esc(p.id)}"`) : p.code === 'unknown_label' || p.code === 'bad_label' ? h.button(h.t('ostUsePlain'), 'ostPlain', 'row-btn primary', off) : h.button(h.t('ostRetry'), 'ostRecheck', 'row-btn', off)}</span></li>`; };
    const groups = []; for (const p of bad) { const g = p.id && p.code ? groups.find(y=>y.code === p.code && y.list[0].id) : null; if (g) g.list.push(p); else groups.push({code:p.code, list:[p]}); }
    const many = g => { const list = g.list.map(p=>info(h, n, p.id)), p = g.list[0];
      return `<li class="ost-bad many"><span class="ost-bad-pics">${list.slice(0, 3).map(i=>`<span class="ost-look-pic">${pict(h, n, i)}</span>`).join('')}</span><span class="ost-look-t"><b>${h.esc(listText(h, list.map(i=>i.name)))}</b><small>${h.esc(lineOf(p))}</small></span><span class="ost-fix">${can(p) ? h.button(`${h.t('ostKeepThem')} · ${h.t('trialTag')}`, 'ostAllow', 'row-btn', off) : ''}${h.button(h.t('ostTakeThemOff'), 'ostDelAll', 'row-btn primary', off, `data-ids="${h.esc(g.list.map(y=>y.id).join(' '))}"`)}</span></li>`; };
    const go = others.map(o=>`<button type="button" class="bx-chip" data-action="ostGoto" data-who="${o.who}" data-slot="${h.esc(o.slot)}">${h.icon('alert')}${h.esc(`${h.who[o.who]} · ${o.name}`)}</button>`).join('');
    const warn = (x || c.wait) && !bad.length ? soft(h, n, d, c) : '';
    const list = c.t.kits.map(([id])=>info(h, n, id)), go1 = list.filter(i=>wearable(i.v)).map(i=>i.id), wearOn = !!c.o && !c.wait && h.canWear(n);
    const b = (label, action, ic, no) => `<button type="button" class="btn ghost small-btn" data-action="${action}" ${no ? 'disabled' : ''}>${ic}${h.esc(label)}</button>`;
    // 2026-12-12 (audit): an outfit saved into a place is not worn when the save loads: how to wear it in the game (the place's
    // number, as My wardrobe says it). With another character's look "Wear it now" is there, but off, with why; that look
    // stays on when the save loads (and, where the page knows it, the way out)
    const wearNo = !!c.o && !wearOn && h.wearOff ? h.wearOff(n) : '', stays = h.lookStays?.(n) || '', first = stays ? h.ownFirst?.(n) || '' : '', at = c.o && c.x?.kits.length && c.o.listed !== false ? numOf(d, c.o) : 0;
    // the page's own wear line (.wear-how): not an .oe-check (those are what the outfit's checks say), not .ost-how (the How box)
    const how = at > 0 && h.wearText ? `<p class="wear-how ost-wear-how" id="ost-wear-how" role="note">${h.icon('shirt')}<span>${h.esc(h.wearText([at]))}</span></p>` : '';
    const keep = wearNo || stays ? `<p class="oe-check warn ost-look-keep" id="ost-look-keep" role="note">${h.icon('info')}<span>${h.esc([wearNo, stays].filter(Boolean).join(' '))}${first ? ` <b>${h.esc(first)}</b>` : ''}</span></p>` : '';
    const wearBtn = wearOn ? b(h.t('ostWear'), 'ostWear', h.icon('shirt'), off || !go1.length) : wearNo ? `<button type="button" class="btn ghost small-btn" data-action="ostWear" disabled title="${h.esc(wearNo)}">${h.icon('shirt')}${h.esc(h.t('ostWear'))}</button>` : '';
    const room = c.wait ? '' : c.o && !c.locked ? b(h.t('ostEmpty'), 'ostEmpty', h.icon('trash'), off || !busy(c.t)) : freePlace(h, n) && c.t.kits.length ? b(h.t('ostCopyFree'), 'ostCopyNow', h.icon('plus'), off) : '';
    return `<section class="ost-save ${state[0]}" id="ost-save"><div class="ost-save-h"><i class="ost-no">3</i><b>${h.esc(h.t('ostStepSave'))}</b><span class="ost-state" role="status">${state[1] ? h.icon(state[1]) : ''}<span>${h.esc(state[2])}</span></span></div>`
      + (groups.length ? `<ul class="ost-bads">${groups.map(g=>g.list.length > 1 ? many(g) : fix(g.list[0])).join('')}</ul>` : '') + (go ? `<p class="ost-others"><span>${h.esc(h.t('ostAlsoNot'))}</span>${go}</p>` : '') + warn
      // wave 3a: this save is prepared, but the page holds no picks for it (the page's rule, app.js picksWarnOn)
      + ((w => w ? `<p class="ost-picks-warn" role="note">${h.icon('alert')}<span>${h.esc(w)}</span></p>` : '')(h.picksWarn ? h.picksWarn() : ''))
      + (press ? `<p class="ost-save-how" id="ost-save-how" role="note" title="${h.esc(h.t('ostSaveSub'))}">${h.icon('save')}<span>${h.esc(h.tv('ostSaveHint', {button:h.t('generate')}))}</span></p>` : '')
      + `<div class="ost-acts">${b(h.t('shcCopy'), 'ostCopy', glyph('copy'), off || !c.t.kits.length)}${wearBtn}${room}</div>` + how + keep
      // 2026-12-11 review (save-safety-3): before pressing, which worn pieces Wear it now leaves on (not again under its answer)
      + (wearOn && list.length && !(S.say?.n === n && S.say.wear) ? (t => t ? `<p class="muted small ost-stays">${h.esc(t)}</p>` : '')(staysText(h, staysOn(h, n, go1))) : '') + `</section>`;
  }
  // "More options": what few need, in the list's place while it is open. The place the game hides: no other name, way of
  // wearing or costume piece there; its "Copy to" is a move (it is emptied, never one outfit more)
  function advanced(h, n, d) {
    if (!S.adv) return '<section class="ost-adv" id="ost-adv" hidden></section>';
    const c = cur(h, n), hidden = isHid(c), keep = h.blocked() || !c.o || c.locked || !!c.wait, off = keep || hidden;
    const head = `<div class="ost-adv-h"><b>${h.icon('edit')}${h.esc(h.t('ostAdv'))}</b><button type="button" class="btn ghost small-btn" data-action="ostAdv" aria-expanded="true">${h.icon('x')}${h.esc(h.t('ostClose'))}</button></div>`;
    const labels = d.labels || [], at = c.t.label === NONE ? GENERIC : c.t.label, names = labels.some(l=>l.hash === at) ? labels : [{hash:at, name:labelName(d, c.t, c.o) || 'Outfit'}, ...labels];
    const field = (label, html, hint = '') => `<div class="ost-field"><b>${h.esc(label)}</b>${hint ? `<small>${h.esc(hint)}</small>` : ''}${html}</div>`;
    const ways = c.t.kits.map(([id, st])=>({i:info(h, n, id), st, list:wayList(h, n, id, st)})).filter(x=>x.list.length > 1);
    const waysUi = ways.length ? `<ul class="ost-ways">${ways.map(({i, st, list})=>`<li><span>${h.esc(noName(i) ? `${kindText(h, i)} ${i.id}` : i.name)}</span><select id="ost-way-${h.esc(i.id)}" aria-label="${h.esc(i.name)}" ${off ? 'disabled' : ''}>${list.map((s, k)=>`<option value="${h.esc(s)}" ${s === st ? 'selected' : ''}>${h.esc(wayName(h, n, s, k))}</option>`).join('')}</select></li>`).join('')}</ul>` : `<small>${h.esc(h.t('ostWaysNone'))}</small>`;
    const places = d.outfits.filter(o=>o.listed !== false && !o.lock && o !== c.o), b = (label, action, no = off, style = 'ghost small-btn', more = '') => h.button(label, action, style, no, more), to = h.t(hidden ? 'ostMoveAny' : 'ostCopyTo');
    const copy = places.length ? `<span class="ost-inline"><select id="ost-to" aria-label="${h.esc(to)}">${places.map(o=>`<option value="${h.esc(o.slot)}">${h.esc(`${placeText(h, d, o)} · ${holdText(h, d, holds(h, n, o), o, ', ')}`)}</option>`).join('')}</select>${b(h.t(hidden ? 'ostMoveGo' : 'ostCopyGo'), 'ostCopyTo', h.blocked() || !c.t.kits.length || !!c.wait)}</span>` : '';
    return `<section class="ost-adv open" id="ost-adv">${head}<div class="ost-fields">`
      + field(h.t('ostLabel'), `<select id="ost-label" aria-label="${h.esc(h.t('ostLabel'))}" ${off || !c.t.kits.length ? 'disabled' : ''}>${names.map(l=>`<option value="${h.esc(l.hash)}" ${l.hash === at ? 'selected' : ''}>${h.esc(l.name)}</option>`).join('')}</select>`)
      + field(h.t('ostWays'), waysUi) + (copy ? field(to, copy) : '')
      + field(h.t('ostAllowAll'), `<button type="button" class="bx-chip${c.t.allow ? ' on' : ''}" data-action="ostAllow" aria-pressed="${c.t.allow}" ${off || !c.t.kits.some(([id])=>{ const v = vOf(h, n, id); return v ? v.allow : c.t.allow; }) ? 'disabled' : ''}>${h.esc(h.t('ostAllow'))} <em class="trial-chip">${h.esc(h.t('trialTag'))}</em></button>`, h.t('ostAllowSub'))
      + `<div class="ost-field wide"><span class="ost-inline">${d.bare ? b(h.t('ostBareAll'), 'ostBareAll', off && !(freePlace(h, n) && !h.blocked())) : ''}${b(h.t('ostEmptyThis'), 'ostEmpty', (h.blocked() || !c.o || c.o.lock === 'worn' || !!c.wait) || !busy(c.t))}${b(h.t('ostOrig'), 'ostOrig', keep || !(c.x || c.gone))}</span>${d.bare ? `<small>${h.esc(h.t('ostBareTip'))}</small>` : ''}</div></div></section>`;
  }
  // the room the save has: outfits as the game lists them (the hidden one, when it holds one, makes the list full sooner),
  // the character's list of things and the size of the save
  function space(h, n, d) {
    const s = d.space || {}, list = d.outfits.filter(o=>o.listed !== false), has = hasOne(h, n, takenBy(h, n)), used = list.filter(has).length, all = d.outfits.filter(has).length, hid = d.outfits.some(o=>o.listed === false && has(o));
    const m = (label, a, b, text, isFull) => { const p = b > 0 ? Math.min(100, Math.round(a / b * 100)) : 0; return `<div class="ost-meter${(isFull ?? p >= 95) ? ' full' : ''}"><span><b>${h.esc(label)}</b><em>${h.esc(text)}</em></span><i aria-hidden="true"><u style="width:${p}%"></u></i></div>`; };
    const of = (a, b) => h.tv('ostOf', {n:num(h, a), max:num(h, b)}), c = s.clothes;
    let mb = ''; if (Number(s.bytes) > 0) { try { mb = (s.bytes / 1048576).toLocaleString(h.lang?.() || 'en', {minimumFractionDigits:1, maximumFractionDigits:1}) + ' MB'; } catch { mb = (s.bytes / 1048576).toFixed(1) + ' MB'; } }
    return `<section class="ost-space" id="ost-space"><h4>${h.esc(h.t('ostSpace'))}</h4><div class="ost-meters">${m(h.t('ostSpaceOutfits'), used, list.length, of(used, list.length) + (hid ? ` · ${h.tv('ozHidden')}` : ''), all >= most(d))}${c && c.max > 0 ? m(h.tv('ostSpaceItems', {who:h.who[n]}), c.used, c.max, of(c.used, c.max)) : ''}${mb ? `<div class="ost-meter size"><span><b>${h.esc(h.t('ostSpaceSize'))}</b><em>${h.esc(mb)}</em></span></div>` : ''}</div></section>`;
  }
  // the tools over the figure: Surprise me, Before, a photo, 3D off, full screen
  function tools(h, n, d) {
    const off = h.blocked(), c = cur(h, n), on3 = use3d(h), b = (action, label, ic, more = '', cls = '') => `<button type="button" class="ost-tool${cls}" data-action="${action}" title="${h.esc(label)}" ${more}>${ic}<span>${h.esc(label)}</span></button>`;
    const can = !off && !isHid(c) && c.o?.lock !== 'unknown', cmp = S.cmp, was = !!(c.x || c.gone || c.wait);
    return `<div class="ost-tools" id="ost-tools" role="toolbar" aria-label="${h.esc(h.t('ostStepClothes'))}">`
      + b('ostSurprise', h.t(S.sur ? 'ostAgain' : 'ostSurprise'), h.icon('sparkle'), can ? '' : 'disabled')
      + b('ostCompare', h.t(cmp ? 'ostAfter' : 'ostBefore'), glyph('compare'), `aria-pressed="${cmp}" ${was || cmp ? '' : 'disabled'}`, cmp ? ' on' : '')
      + (on3 ? b('ostPhoto', h.t('ostPhoto'), glyph('camera')) : '')
      + (on3 ? `<button type="button" class="ost-3d-switch on" data-action="ost3d" data-go="0" aria-pressed="true"><span class="ost-3d-knob" aria-hidden="true"></span><b>${h.esc(W3().switchLabel || '3D')}</b></button>` : '')
      + b('ostBig', h.t(S.big ? 'ostBigX' : 'ostBig'), glyph(S.big ? 'small' : 'big'), `aria-pressed="${S.big}"`, S.big ? ' on' : '') + `</div>`;
  }

  function page(h) {
    if (S.forSave !== h.selected()) { reset(); S.forSave = h.selected(); }
    if (S.wish) { leave(); S.paste = {text:S.wish, busy:false, res:{kind:'tip', text:h.t('ozPieceCode')}}; S.wish = ''; S.then = '#ost-code'; }
    wanted(h);
    const n = S.n, x = dataOf(h, n), trial = `<em class="trial-chip">${h.esc(h.t('trialTag'))}</em>`; let k = 0;
    if (!x) void load(h, n);
    const step = (title, tail = '') => `<h3 class="ost-step"><i class="ost-no">${++k}</i><span>${h.esc(title)}</span>${tail}</h3>`;
    const how = `<button type="button" class="ost-howb" data-action="ostHow" aria-expanded="${S.how}">${h.icon('info')}<span>${h.esc(h.t('ostHow'))}</span>${h.icon('chevron')}</button>`;
    const howBox = S.how ? `<ol class="ost-how">${[h.t('ostHowA'), h.t('ostHowB'), h.t('ostHowC'), h.tv('ostHowD', {button:h.t('generate')})].map(s=>`<li>${h.esc(s)}</li>`).join('')}</ol>` : '';
    // full screen: the page's own Lucia/Jason switch is behind it, so it has its own, and a way out
    const bigBar = S.big ? `<div class="ost-bigbar"><span class="ost-bigwho" role="group" aria-label="${h.esc(h.t('ostWho'))}">${[0, 1].map(m=>`<button type="button" class="bx-chip${m === n ? ' on' : ''}" data-action="ostWho" data-who="${m}" aria-pressed="${m === n}">${h.esc(h.who[m])}</button>`).join('')}</span></div>` : '';   // its way out: the tools' own button (Esc too)
    const wrap = html => `<div class="ost embed ${n ? 'who-j' : 'who-l'}${S.big ? ' big' : ''}" id="ost-app">${bigBar}${howBox}${html}</div>`;   // no title: the first step says Trial
    if (!x || x.loading) return wrap(`<div class="ost-loading" role="status">${h.skeleton(3)}<span class="muted small">${h.esc(h.tv('ostLoading', {who:h.who[n]}))}</span></div>`);
    // 2026-12-16: what went wrong in words first, the engine's own words small under it
    if (x.error) return wrap(`<div class="inline-error ost-err" role="alert">${h.icon('alert')}<span><b>${h.esc(h.tv('ostLoadErr', {who:h.who[n]}))}</b> ${h.esc(h.t('ostLoadErrTip'))}<small>${h.esc(x.error)}</small></span>${h.button(h.t('ostRetry'), 'ostRetry', 'row-btn')}</div>`);
    if (x.d.problem || !Array.isArray(x.d.outfits)) return wrap(`<p class="inline-error">${h.esc(h.tv('ostProblem', {who:h.who[n]}))}</p>`);
    const d = x.d, c = cur(h, n); if (c.x) check(h, n, c.o.slot);   // a change another page made is checked when it is opened here
    const pick = picker(h, n, d);   // first: it settles which category is open, the flat board lights it
    const one = `<section class="ost-sec ost-sec1"><div class="ost-sec-h">${step(h.t('ostStepOutfit'), trial)}${codeLine(h, n, d)}${how}</div>${outfits(h, n, d)}</section>`;
    const two = `<section class="ost-sec ost-sec2"><div class="ost-sec-h">${step(h.t('ostStepClothes'))}${tools(h, n, d)}</div><div class="ost-body"><div class="ost-left-col">${board(h, n)}<div class="ost-side">${lookPanel(h, n, d)}${advanced(h, n, d)}${saveCard(h, n, d)}</div></div>${pick}${sayLine(h, n, d)}</div></section>`;
    return wrap(`${one}${two}${space(h, n, d)}<p class="muted small ost-foot">${h.esc(h.t('ostFoot'))}</p>`);
  }
  // the open editor, for the Outfits page, whose own Lucia/Jason switch it follows: who 0 or 1
  function embed(h, who) {
    if (!window.OutfitStage || !OC) return '';
    const n = who === 1 ? 1 : 0; if (n !== S.n && !S.seek) turn(n);
    return page(h);
  }
  function turn(n) { leave(); stopThumbs(); S.n = n; S.say = null; S.page = 1; S.cols = S.menu = S.peek = ''; S.place = null; S.cmp = false; S.sur = false; }
  // 2026-12-11: another page's "Change it": the editor on character n (0 Lucia, 1 Jason) with one outfit, id as
  // /api/outfit_studio names it: 'worn', 's<place>' (that outfit is picked), 'n<k>', 'b<id>', 'p<i>' (it goes into a free
  // place). Only a wish: the caller draws, the draw does it (wanted), once the clothes are there. It goes with the save it was
  // made for. The page's own switch must stand on n too
  // place: the place itself, whatever is in it now
  function show(n, id, place) { S.want = {n:n === 1 ? 1 : 0, id:String(id ?? ''), sel:null, place:!!place}; }
  // a code that only the editor can put on (a piece's number 0x...): the text stands in the box, Apply puts it on
  function paste(text) { S.wish = String(text || '').slice(0, 200).trim(); }
  // 2026-12-16: another page's search ("Find it in Create", the Clothing tab): the studio on character n, all categories,
  // the filters off and what can't be saved shown too, searching for words. The caller opens the page
  function find(n, words) { S.seek = {n:n === 1 ? 1 : 0, q:String(words || '').slice(0, 40)}; S.h?.setWho?.(S.seek.n); }
  function wanted(h) {
    const k = S.seek;
    if (k) { S.seek = null; if (k.n !== S.n) { turn(k.n); h.setWho?.(k.n); } stopThumbs(); Object.assign(S, {cat:'all', sub:'', q:k.q, owned:false, costume:false, favOn:false, col:'', fam:'', tray:'', every:true, group:'', page:1}); S.then = 'top'; }
    const w = S.want, sel = h.selected();
    if (!w) return;
    if (w.sel !== null && w.sel !== sel) { S.want = null; return; }
    w.sel = sel;
    const x = dataOf(h, w.n), d = x && !x.loading ? x.d : null;
    if (w.n !== S.n) turn(w.n);
    if (!x || x.loading) return;   // its clothes are still asked for
    S.want = null;
    if (!d || d.problem) return;   // the page says so itself
    // the same clothes may stand in the list under another name only: the engine names such a double on the one that stays (also)
    const l = w.place ? null : (d.looks || []).find(y=>y.id === w.id || (Array.isArray(y.also) && y.also.includes(w.id))), id = l?.id || w.id;
    let o = id[0] === 's' ? own(d, id.slice(1)) : null;
    if (o && l && l.id !== w.id && !kitsEq(holds(h, w.n, o).kits, l.kits)) o = null;   // that place is changed by now: the outfit asked for goes into a free one
    S.say = null;
    if (id === 'worn' || o) { S.sel[w.n] = o ? o.slot : 'now'; S.hide[w.n].clear(); }
    else if (l) { if (!h.blocked()) useLook(h, w.n, l, true); }
    else tell(w.n, 'bad', null, [h=>h.t('ostCantOpen')]);   // more pieces than the editor takes, or not in this save
  }

  // ---- events -----------------------------------------------------------------------------------------------------------
  function action(name, el, h) {
    if (!name || !name.startsWith('ost')) return false;
    const n = S.n, d = ready(h), id = el.dataset?.id, off = h.blocked(), side = () => { if (d) draw(h, [['#ost-look', lookPanel(h, n, d)]]); };
    // another category, kind or filter; a pressed tile lights up at once, its cards follow
    const go = (to, tile) => { stopThumbs(); Object.assign(S, to); S.page = 1; S.cols = S.peek = ''; const rest = () => { S.then = 'top'; return pickParts(h); };
      if (tile && d) draw(h, [['#ost-areas', areas(h, n, view(h, n, d))]], rest); else draw(h, d ? rest() : null); };
    const cat = (c, sub = '') => { const to = CAT_VIEW[c] || SUB_VIEW[sub]; go({cat:c, sub, tray:''}, true); try { if (to) S.stage3d?.view?.(to); } catch { /* the stage's own problem */ } };
    const pickOut = s => { leave(); S.sel[n] = s; S.menu = ''; S.hide[n].clear(); };
    const c = d ? cur(h, n) : null, mine = c?.o && !c.locked && !isHid(c) && !c.wait && !off;   // the picked place can be changed itself
    switch (name) {
      case 'ost3d': {   // the big button (on, or Try again) and the small switch (off); the choice is kept
        const on = el.dataset.go === '1';
        window.Stage3D?.setEnabled?.(on);
        S.failed3d = false;
        if (!on) drop3d();
        h.render(); return true;
      }
      case 'ost3dAgain': S.key3d = ''; S.bad3d = []; h.find('#ost-3d-miss')?.remove?.(); if (S.root) after(S.root, h); return true;   // the files that did not load are asked again
      case 'ostHow': S.how = !S.how; draw(h); return true;
      case 'ostAdv': S.adv = !S.adv; if (d) draw(h, [['#ost-look', lookPanel(h, n, d)], ['#ost-adv', advanced(h, n, d)]]); if (!S.adv) h.find('.ost-advb')?.focus?.(); return true;
      case 'ostRetry': void load(h, n, true); draw(h); return true;
      case 'ostBig': S.big = !S.big; draw(h); return true;
      case 'ostWho': { const m = Number(el.dataset.who) === 1 ? 1 : 0; if (m !== n) { h.setWho(m); turn(m); h.render(); } return true; }
      case 'ostPick': {   // an outfit; while the page asks where a changed look goes, its place
        const slot = el.dataset.slot || 'now', o = d && slot !== 'now' ? own(d, slot) : null;
        if (!d || (slot !== 'now' && !o)) return true;
        if (S.place?.n === n && o) { if (o.lock || o.listed === false || off) return true; const t = S.place.t; tap(h, ()=>{ if (set(h, n, slot, t)) tell(n, 'ok', h=>h.tv('ostCopiedDone', {place:placeText(h, d, o)})); }); return true; }
        if (S.place?.n === n && slot === 'now') { tap(h, ()=>{ S.place = null; pickOut('now'); }, [], true); return true; }   // "Wearing now" while it asks: it stops asking
        tap(h, ()=>{ pickOut(slot); if (o) check(h, n, slot); }, [], true); return true;
      }
      case 'ostPlaceNo': if (d) tap(h, ()=>{ S.place = null; }, [], true); return true;
      case 'ostGoto': { const w = Number(el.dataset.who) === 1 ? 1 : 0, slot = el.dataset.slot; if (w !== n) { h.setWho(w); turn(w); } leave(); S.say = null; if (own(S.data[w]?.d, slot)) S.sel[w] = slot; if (w !== n) h.render(); else draw(h); return true; }
      case 'ostCat': cat(CATS.includes(el.dataset.cat) ? el.dataset.cat : 'all'); return true;
      case 'ostPlace': cat(PLACE_CAT[el.dataset.place] || 'all'); return true;
      case 'ostSub': { const s = el.dataset.sub || ''; go({sub:s}); try { if (SUB_VIEW[s]) S.stage3d?.view?.(SUB_VIEW[s]); } catch { /* the stage's own problem */ } return true; }
      case 'ostOwned': go({owned:!S.owned, costume:false}); return true;
      case 'ostOwnedGo': go({owned:true, costume:false}); return true;   // the save's list has no room for new pieces: the owned ones
      case 'ostCostume': go({costume:!S.costume, owned:false}); return true;   // nobody owns a costume piece: one filter or the other
      case 'ostFavs': go({favOn:!S.favOn}); return true;
      case 'ostTray': { const t = el.dataset.tray === 'col' ? 'col' : 'fam'; S.tray = S.tray === t ? '' : t; draw(h, d ? pickParts(h) : null); return true; }
      case 'ostFam': { const f = el.dataset.fam || ''; go({fam:S.fam === f ? '' : f, tray:''}); return true; }
      case 'ostCol': { const k = el.dataset.col || ''; go({col:S.col === k ? '' : k, tray:''}); return true; }
      case 'ostEvery': go({every:!S.every}); return true;
      case 'ostLookKind': go({group:el.dataset.kind || ''}); return true;
      case 'ostMore': stopThumbs(); S.page++; draw(h, d ? pickParts(h) : null); return true;
      case 'ostReset': go({q:'', owned:false, costume:false, favOn:false, col:'', fam:'', tray:'', sub:'', every:false}); return true;
      case 'ostFav': {   // a heart on a card: kept on this PC (localStorage), for each character
        const k = el.dataset.k, f = k && favs(n); if (!f) return true;
        if (f.has(k)) f.delete(k); else f.add(k);
        try { localStorage.setItem(FAV, JSON.stringify({lucia:[...S.favs[0]], jason:[...S.favs[1]]})); } catch { /* not kept: this visit only */ }
        const t = d && cata(h, n).C.order.find(x=>x.k === k);
        if (S.favOn) draw(h, d ? pickParts(h) : null); else if (t && h.find('#' + cardId(n, t))) draw(h, [['#' + cardId(n, t), card(h, n, t, new Set(ids(h, n)))]]);
        return true;
      }
      case 'ostCols': {   // all colours of one card, over the card; a second press closes them
        const was = S.cols, ix = d ? index(h, n) : null, on = d && new Set(ids(h, n));
        if (!ix?.has(id)) return true;
        S.cols = was === id ? '' : id;
        const parts = [...new Set([id, was].map(x=>ix.get(x)?.t).filter(Boolean))].filter(t=>h.find('#' + cardId(n, t))).map(t=>['#' + cardId(n, t), card(h, n, t, on)]);
        if (parts.length) draw(h, parts); return true;
      }
      case 'ostPut': {   // a piece goes on; the whole card of one that is on takes it off
        const x = d && !off ? index(h, n).get(id) : null;
        if (!x) return true;
        const main_ = String(el.getAttribute?.('class') || '').includes('ost-card-main'), has = ids(h, n).includes(id);
        if (has && main_ && (window.event?.detail || 0) >= 2) return true;   // the second click of a double click: the piece just went on, it stays on
        const cols = S.cols, menu = S.menu; S.cols = ''; S.pop = null;
        tap(h, ()=>{
          S.pick[n].set(x.t.k, id);
          if (has && main_) edit(h, n, kits=>kits.filter(k=>k[0] !== id));
          else if (has) tell(n, 'info', h=>h.tv('ostSayAlready', {name:nameOf(h, n, id)}), [], {pic:id, way:id});
          else if (put(h, n, id, x.v.state, x.t.slot)) { S.pop = {id, at:Date.now()}; if (menu && index(h, n).get(menu)?.t === x.t) S.menu = id; }   // the open row follows its piece's new colour
        }, [id, cols]); return true;
      }
      case 'ostDel': if (d && !off) tap(h, ()=>{ if (S.menu === id) S.menu = ''; S.hide[n].delete(id); edit(h, n, kits=>kits.filter(k=>k[0] !== id)); }); return true;
      case 'ostDelAll': { const list = String(el.dataset.ids || '').split(' ').filter(x=>HEX8.test(x)); if (d && !off && list.length) tap(h, ()=>{ S.menu = ''; for (const x of list) S.hide[n].delete(x); edit(h, n, kits=>kits.filter(k=>!list.includes(k[0]))); }); return true; }
      case 'ostBack': { const k = c?.o?.kits.find(x=>x[0] === id) || d?.now?.kits.find(x=>x[0] === id); if (k && !off) tap(h, ()=>{ if (put(h, n, k[0], k[1], info(h, n, id).slot)) S.pop = {id, at:Date.now()}; }); return true; }
      case 'ostWay': {   // how a piece is worn (hood up, hood down): only the ways the game or this save shows for it
        const w = el.dataset.way, st = c?.t.kits.find(k=>k[0] === id)?.[1];
        if (!st || off || !HEX8.test(w || '') || w === st || !wayList(h, n, id, st).includes(w)) return true;
        tap(h, ()=>edit(h, n, kits=>kits.map(k=>k[0] === id ? [id, w] : k))); return true;
      }
      case 'ostEmpty': if (c?.o && c.o.lock !== 'worn' && !c.wait && !off) tap(h, ()=>{ S.hide[n].clear(); S.head = h=>h.t('ostSayEmpty'); set(h, n, c.o.slot, full(null)); }); return true;
      case 'ostHidOut': {   // one outfit too many: the hidden one is emptied, then the step is done. It comes back when that outfit goes out again
        const f = d && S.say?.n === n ? S.say.full : null, hid = f && !off ? hidOut(h, n, d) : null;
        if (hid) tap(h, ()=>{ if (hidFirst(h, n, hid, ()=>set(h, n, f.slot, f.next, f.stay))) h.room?.(n, f.slot, hid.slot); }); return true;
      }
      case 'ostHidMove': { const to = c && isHid(c) && !off ? own(d, el.dataset.slot) : null; if (to) tap(h, ()=>moveOut(h, n, to)); return true; }   // the hidden place's outfit into a free place the game shows
      case 'ostOrig': if ((c?.x || c?.gone) && !c.wait && !off) tap(h, ()=>{ S.head = h=>h.t('ostSayOrig'); set(h, n, c.o.slot, full(c.o)); }); return true;
      case 'ostBareAll': if (d?.bare && !off) tap(h, ()=>useLook(h, n, {id:'bare', name:h.t('ostBareAll'), kits:d.bare.kits})); return true;
      case 'ostCopyNow': if (d && !off) tap(h, ()=>edit(h, n, kits=>copied(kits))); return true;
      case 'ostCopyTo': { const to = d && own(d, h.find('#ost-to')?.value); if (to && !to.lock && to.listed !== false && !off && !c.wait) { const t = c.t;
        if (isHid(c)) tap(h, ()=>moveOut(h, n, to));   // from the place the game hides: a move
        else tap(h, ()=>{ if (set(h, n, to.slot, {...t, kits:copied(t.kits), flag:0}, true)) tell(n, 'ok', h=>h.tv('ostCopiedDone', {place:placeText(h, d, to)})); }); } return true; }
      case 'ostAllow': {   // costume pieces in this outfit, or not (Trial); taken off by hand, a new costume piece does not set it again
        if (!mine) return true;
        const k = n + c.o.slot, on = !c.t.allow; if (on) S.strict.delete(k); else S.strict.add(k);
        tap(h, ()=>{ if (set(h, n, c.o.slot, {...c.t, allow:on})) tell(n, on ? 'ok' : 'info', h=>h.t(on ? 'ostSayAllowOn' : 'ostSayAllowOff')); }); return true;
      }
      case 'ostPlain': if (mine) tap(h, ()=>set(h, n, c.o.slot, {...c.t, label:GENERIC})); return true;
      case 'ostRecheck': if (c?.x) { S.checks.delete(n + c.o.slot); check(h, n, c.o.slot); draw(h, [['#ost-save', saveCard(h, n, d)]]); h.bar?.(); } return true;   // the bar's Prepare waits for it
      case 'ostUndo': if (d && !off) tap(h, ()=>undo(h, n)); return true;
      case 'ostRedo': if (d && !off) tap(h, ()=>redo(h, n)); return true;
      case 'ostLook': { const l = (d?.looks || []).find(x=>x.id === id); if (l && !off) tap(h, ()=>{ S.head = h=>h.tv('ostSayLook', {name:l.name}); useLook(h, n, l); }); return true; }
      case 'ostSurprise': {   // a whole outfit from what can be saved (owned only while that filter is on); press again for another
        if (!d || off || isHid(c) || c.o?.lock === 'unknown') return true;
        const kits = OC.surprise(cata(h, n).C, {owned:S.owned});
        tap(h, ()=>{ if (!kits.length) { tell(n, 'bad', null, [h=>h.t('ostNothingFits')]); return; } if (edit(h, n, ()=>kits)) { S.sur = true; S.head = h=>h.tv('ostSaySurprise', {n:kits.length}); } });
        return true;
      }
      case 'ostCompare': if (d) { S.cmp = !S.cmp; S.say = null; draw(h, [['#ost-tools', tools(h, n, d)], ['#ost-say', sayLine(h, n, d)], ...boardPart(h)]); } return true;
      case 'ostPhoto': if (d && use3d(h)) void photo(h); return true;
      case 'ostBare': { const k = el.dataset.key; if (S.bare.has(k)) S.bare.delete(k); else S.bare.add(k); side(); return true; }   // the pieces without a name
      case 'ostMenu': S.menu = S.menu === id ? '' : id; side(); return true;
      case 'ostEye': if (S.hide[n].has(id)) S.hide[n].delete(id); else S.hide[n].add(id); side(); return true;   // on the stage only, nothing is saved
      case 'ostPieceCode': if (HEX8.test(id || '')) void copyCode(h, '0x' + id.toUpperCase(), 'shcCopied'); return true;
      case 'ostShowIn': {   // the piece's own card, with all its colours
        const t = d && index(h, n).get(id)?.t; if (!t) return true;
        const v = vOf(h, n, id);
        S.menu = ''; stopThumbs(); Object.assign(S, {cat:cata(h, n).C.place(t).cat, sub:'', q:'', owned:false, costume:false, favOn:false, col:'', fam:'', tray:'', cols:'', peek:'', every:S.every || !!(v?.why && !v.allow)});
        const at = view(h, n, d).list.indexOf(t); S.page = Math.max(1, Math.ceil((at + 1) / PAGE)); S.then = '#' + cardId(n, t);
        draw(h, [['#ost-look', lookPanel(h, n, d)], ...pickParts(h)]); return true;
      }
      case 'ostApply': void apply(h); return true;
      case 'ostOtherGo': void applyOther(h, Number(el.dataset.who)); return true;
      case 'ostFilePick': { const f = S.paste.res?.file; if (f) { S.paste.text = f.text; void apply(h, Number(el.dataset.i)); } return true; }   // another outfit of the same file
      case 'ostResX': S.paste.res = null; if (d) draw(h, [['#ost-code', codeLine(h, n, d)]]); return true;
      case 'ostCopy': if (d) void shareOut(h); return true;
      case 'ostWear': if (d && !off && S.sel[n] !== 'now') void wear(h); return true;
      default: return false;
    }
  }
  function input(el, h) {
    if (el?.id === 'ost-code-in') { S.paste.text = String(el.value || '').slice(0, 70000); return true; }   // kept here: a redraw writes it back
    if (el?.id !== 'ost-q') return true;
    S.q = String(el.value || '').slice(0, 40); S.page = 1; S.cols = S.peek = ''; stopThumbs(); S.then = 'top'; draw(h, ready(h) ? pickParts(h) : null);
    const i = h.find('#ost-q'); if (i && i !== document.activeElement) { i.focus?.(); i.setSelectionRange?.(i.value.length, i.value.length); }
    return true;
  }
  function change(el, h) {
    const n = S.n, d = ready(h), c = d && cur(h, n), can = c?.o && !c.locked && !isHid(c) && !c.wait && !h.blocked(), k = /^ost-way-([0-9a-f]{8})$/.exec(el?.id || '')?.[1];
    if (el?.id === 'ost-file') { const f = el.files?.[0]; void fileIn(h, f); return true; }
    if (el?.id === 'ost-label') { if (can && (d.labels || []).some(l=>l.hash === el.value)) tap(h, ()=>set(h, n, c.o.slot, {...c.t, label:el.value})); return true; }
    if (k) { if (can && wayList(h, n, k, c.t.kits.find(x=>x[0] === k)?.[1]).includes(el.value)) tap(h, ()=>set(h, n, c.o.slot, {...c.t, kits:c.t.kits.map(x=>x[0] === k ? [k, el.value] : x)})); return true; }
    return el?.id === 'ost-to';
  }
  // a different save: everything of the old one goes (its pieces and places belong to that save)
  function reset() { stopThumbs(); Object.assign(S, blank()); S.then = ''; S.page = 1; S.bare.clear(); }
  // 2026-12-11 review (page-logic-3): the save was read again (a new revision after a download, another PSN user): its data is
  // asked again when the editor draws; the page emptied its changes with it, so the checks and the undo steps go too
  function reload() { S.data = [null, null]; S.cata = [null, null]; S.checks = new Map(); S.run = null; S.hist = [[], []]; S.redo = [[], []]; S.place = null; S.say = null; S.paste = {text:S.paste.text, busy:false, res:null}; }
  // 2026-12-11 (third review, N3): "Undo all" (the bar's, or My wardrobe's for one character) ends Create's steps. Its Undo is off
  // then and never brings back what "Undo all" took away (an "Empty" is a Remove tick, which the steps' own check can't see)
  function forget(n) { for (const k of n === 0 || n === 1 ? [n] : [0, 1]) { S.hist[k] = []; S.redo[k] = []; if (S.place?.n === k) S.place = null; } }
  window.OutfitStudio = Object.freeze({embed, show, paste, find, action, input, change, after, reset, reload, blocked:()=>S.h ? blockedOutfits(S.h) : [], busy:()=>!!S.paste.run || checking(S.h), leave, forget, _state:S, _look:n=>S.h && S.data[n]?.d ? ids(S.h, n) : []});
})();
