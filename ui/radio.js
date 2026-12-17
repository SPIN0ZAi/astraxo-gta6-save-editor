'use strict';
// 1.2.7 Radio (Trial; a user on Discord, 2026-12-15: "Be able to inject radio stations"). A save only says WHICH music is
// open; the music itself is in the game's files, so no song or station of one's own can go in. What can be done: switch on
// the three parts the game keeps locked (engine/radio_unlock.py, read its docstring):
//   vault   The Vault Radio, a station on the radio wheel (one poster in The Vault)
//   sniper  The Sniper of La Perle, a playlist under On Demand (four flyers around town)
//   songs   the songs the story opens later, in the stations this save lists
//   POST /api/radio {slot}   -> {vault, sniper, songs, stations (22), story, early}; read when the page is opened, once per save
// app.js gives its helpers (ctx), draws pane() in <section class="ecat-pane ecat-radio"> and sends body() as /api/patch's
// 'radio' {vault:true, ...}. Words: ui/radio.locales.js; looks: ui/radio.css.
window.RadioTab = ctx => {
  const {esc, icon, money} = ctx, WORDS = window.RADIO_COPY || {en:{}}, PARTS = ['vault', 'sniper', 'songs'];
  const word = key => { const v = WORDS[ctx.lang()]?.[key] ?? WORDS.en[key] ?? key; return v && typeof v === 'object' ? v.other : v; };
  const say = (key, vars = {}) => String(word(key)).replace(/\{(\w+)\}/g, (all, k)=>vars[k] ?? all);
  // a text with a number in it: {one, few, many, other}, the plural forms of Intl for the language ('other' when one is missing)
  const plural = (key, n, vars = {}) => {
    let form = 'other'; try { form = new Intl.PluralRules(ctx.lang()).select(n); } catch { /* an unknown language id: other */ }
    const v = WORDS[ctx.lang()]?.[key] ?? WORDS.en[key], text = v && typeof v === 'object' ? v[form] ?? v.other : v ?? key;
    vars = {n:money(n), ...vars};
    return String(text).replace(/\{(\w+)\}/g, (all, k)=>vars[k] ?? all);
  };
  const trial = () => `<em class="trial-chip">${esc(ctx.trial())}</em>`;
  const off = () => ctx.blocked() ? ' disabled' : '';

  // ---- state: the read data and the picks belong to one save
  const fresh = () => ({for:'', loading:false, error:'', R:null, P:new Set()});
  let S = fresh();
  const part = k => S.R?.[k] || null;
  const usable = k => { const p = part(k); return !!p && !p.problem && !p.on && !!p.can; };   // can be switched on here
  const open = () => PARTS.filter(usable);

  async function load() {
    const file = ctx.file();
    if (!file || S.for === file && (S.loading || S.R || S.error)) return;
    const me = S = {...fresh(), for:file, loading:true};
    await Promise.resolve();                                                       // never draw inside a draw
    try {
      const R = await (ctx.MOCK ? window.SaveDemo.radio() : ctx.request('radio', {slot:file}));
      if (!R || typeof R !== 'object' || !Array.isArray(R.stations)) throw new Error(say('loadBad'));
      me.R = R;
    } catch (e) { me.R = null; me.error = String(e?.detail || e?.code || e?.message || e || ''); }
    me.loading = false;
    if (S === me) ctx.render();
  }

  // ---- the picks
  const count = () => S.R ? [...S.P].filter(usable).length : 0;
  const body = () => Object.fromEntries([...S.P].filter(usable).map(k=>[k, true]));
  function pick(k) { if (!usable(k)) return; if (S.P.has(k)) S.P.delete(k); else S.P.add(k); }
  function all() { const o = open(); if (o.length && o.every(k=>S.P.has(k))) S.P.clear(); else o.forEach(k=>S.P.add(k)); }

  // ---- drawn pieces (inline SVG, colours from radio.css)
  const ART = {
    vault:'<svg viewBox="0 0 48 48" aria-hidden="true"><circle class="rd-a1" cx="24" cy="24" r="17"/><circle class="rd-a2" cx="24" cy="24" r="9.5"/><circle class="rd-a3" cx="24" cy="24" r="3.2"/><path class="rd-a1" d="M24 3v5M24 40v5M3 24h5M40 24h5"/></svg>',
    sniper:'<svg viewBox="0 0 48 48" aria-hidden="true"><path class="rd-a1" d="M9 30v-5a15 15 0 0 1 30 0v5"/><rect class="rd-a2" x="6" y="28" width="9" height="13" rx="3.5"/><rect class="rd-a2" x="33" y="28" width="9" height="13" rx="3.5"/><path class="rd-a3" d="M20 21v9M24 18v15M28 22v7"/></svg>',
    songs:'<svg viewBox="0 0 48 48" aria-hidden="true"><path class="rd-a1" d="M18 34V12l20-5v22"/><circle class="rd-a2" cx="13" cy="34" r="5.5"/><circle class="rd-a2" cx="33" cy="29" r="5.5"/><path class="rd-a3" d="M18 18l20-5"/></svg>'};
  const eq = () => `<span class="rd-eq" aria-hidden="true">${'<i></i>'.repeat(5)}</span>`;
  // the tuner scale of the head: its needle moves one step for every part that is on or picked
  function dial(lit) {
    const ticks = Array.from({length:31}, (_, i)=>`<path d="M${8 + i * 8} ${i % 5 ? 30 : 24}V36"/>`).join('');
    return `<span class="rd-dial" aria-hidden="true" style="--lit:${lit}"><svg viewBox="0 0 256 44" preserveAspectRatio="none"><g class="rd-ticks">${ticks}</g><path class="rd-band" d="M8 40H248"/></svg><i class="rd-needle"></i></span>`;
  }

  // ---- one card: a switch (picked = lit), or calm (already on), or locked (a problem)
  function card(k) {
    const p = part(k), name = k === 'songs' ? say('t_songs') : p?.name || k, id = `rd-${k}`;
    const state = !p || p.problem ? 'bad' : p.on ? 'done' : !p.can ? 'done' : S.P.has(k) ? 'on' : 'off';
    const lit = state === 'on' || state === 'done';
    let how = say(k === 'songs' ? 'h_story' : 'h_' + k), extra = '';
    if (k === 'songs' && p && !p.problem) {
      how = p.on || !p.locked ? (p.total ? plural('songsAll', p.total) : say('songsNone')) : state === 'on' ? plural('songsPick', p.total) : plural('h_songs', p.locked, {total:money(p.total)});
      const share = p.total ? (state === 'off' ? (p.total - p.locked) / p.total : 1) : 1;
      extra = `<span class="rd-bar" aria-hidden="true"><i style="--share:${share.toFixed(3)}"></i></span>`;
    }
    if (k === 'sniper' && p && !p.problem) {
      const of = Math.max(1, Math.min(8, Number(p.of) || 4)), found = Math.max(0, Math.min(of, Number(p.found) || 0));
      const marks = Array.from({length:of}, (_, i)=>`<i class="${i < found ? 'got' : lit ? 'new' : ''}"></i>`).join('');
      extra = `<span class="rd-flyers" id="${id}-x"><span class="rd-marks" aria-hidden="true">${marks}</span><span>${esc(say('flyers', {n:money(found), of:money(of)}))}</span></span>`;
    }
    if (k === 'vault' && p && !p.problem && !p.on && (p.station || p.poster)) extra = `<span class="rd-half" id="${id}-x">${icon('info')}<span>${esc(say(p.station ? 'halfStation' : 'halfPoster'))}</span></span>`;
    const status = {off:say('s_off'), on:say('s_pick'), done:say('s_done'), bad:say('s_bad')}[state];
    const mark = state === 'done' ? `<span class="rd-tick">${icon('check')}<b>${esc(say('done'))}</b></span>`
      : state === 'bad' ? `<span class="rd-tick rd-lock">${icon('lock')}<b>${esc(say('locked'))}</b></span>`
      : `<span class="rd-switch" aria-hidden="true"><i>${icon('check')}</i></span>`;
    const inner = `<span class="rd-top"><span class="rd-art">${ART[k]}${eq()}</span>${mark}</span>
      <span class="rd-kind">${esc(say('k_' + k))}</span><b class="rd-name" id="${id}-n">${esc(name)}</b>
      <span class="rd-how" id="${id}-d">${esc(how)}</span>${extra}
      <span class="rd-state">${icon(state === 'on' ? 'check' : state === 'done' ? 'check' : state === 'bad' ? 'alert' : 'lock')}<span>${esc(status)}</span></span>`;
    const cls = `rd-card rd-${k} is-${state}`;
    if (state === 'on' || state === 'off')
      return `<button type="button" class="${cls}" id="${id}" data-action="rdPick" data-part="${k}" aria-pressed="${state === 'on'}" aria-labelledby="${id}-n" aria-describedby="${id}-d${extra.includes(`id="${id}-x"`) ? ` ${id}-x` : ''} ${id}-s"${off()}>${inner.replace('class="rd-state"', `class="rd-state" id="${id}-s"`)}</button>`;
    return `<div class="${cls}" id="${id}" role="group" aria-labelledby="${id}-n">${inner}</div>`;
  }

  // ---- the 22 stations that every player has, and last the songs that come later in none of them (songs.elsewhere): the
  // save has them only in a list without a name we know
  function stations() {
    const R = S.R, list = R.stations || [], songsOn = S.P.has('songs') && usable('songs');
    const row = (s, i) => { const n = Number(s.locked) || 0;
      const note = n ? `<small class="rd-late${songsOn ? ' open' : ''}">${icon(songsOn ? 'check' : 'clock')}<span>${esc(plural(songsOn ? 'open' : 'late', n))}</span></small>` : '';
      return `<li class="rd-st${n ? ' has-late' : ''}${n && songsOn ? ' is-open' : ''}"><span class="rd-pre" aria-hidden="true">${i < 0 ? icon('list') : String(i + 1).padStart(2, '0')}</span><span class="rd-st-t"><b>${esc(s.name)}</b>${note}</span></li>`; };
    return `<section class="rd-always" aria-labelledby="rd-always-h"><header class="rd-sub"><h4 id="rd-always-h">${icon('radio')}<span>${esc(say('alwaysH'))}</span><em>${money(list.length)}</em></h4><p>${esc(say('alwaysP', {n:money(list.length)}))}</p></header><ul class="rd-grid">${list.map(row).join('')}${R.songs?.elsewhere > 0 ? row({name:say('lists'), locked:R.songs.elsewhere}, -1) : ''}</ul></section>`;
  }

  function pane() {
    const file = ctx.file();
    if (!file) return `<div class="rd" id="radio"><p class="rd-note">${icon('info')}<span>${esc(say('noSave'))}</span></p></div>`;
    if (S.for !== file || (!S.R && !S.error)) { if (!S.loading || S.for !== file) void load(); return `<div class="rd" id="radio" aria-busy="true"><p class="rd-loading" role="status">${icon('radio')}<span>${esc(say('loading'))}</span></p>${ctx.skeleton(3)}</div>`; }
    if (!S.R) return `<div class="rd" id="radio"><div class="rd-error" role="alert">${icon('alert')}<div><p><b>${esc(say('loadBad'))}</b></p>${S.error ? `<p class="mono">${esc(S.error)}</p>` : ''}<button type="button" class="rd-btn" data-action="rdAgain"${off()}>${icon('refresh')}<span>${esc(say('again'))}</span></button></div></div></div>`;
    const R = S.R, o = open(), every = o.length && o.every(k=>S.P.has(k)), lit = PARTS.filter(k=>part(k)?.on || S.P.has(k) && usable(k)).length;
    const btn = o.length ? `<button type="button" class="rd-btn rd-all${every ? ' back' : ''}" data-action="rdAll"${off()}>${icon(every ? 'undo' : 'bolt')}<span>${esc(say(every ? 'back' : 'all'))}</span>${every ? '' : `<b>${money(o.filter(k=>!S.P.has(k)).length)}</b>`}</button>`
      : PARTS.every(k=>part(k)?.on) ? `<span class="rd-allon">${icon('check')}<span>${esc(say('allOn'))}</span></span>` : '';
    const story = Number(R.story), early = R.early && R.vault && !R.vault.on && !R.vault.problem
      ? `<p class="rd-early" role="note">${icon('alert')}<span>${esc(say('early', {n:Number.isFinite(story) ? story.toLocaleString(ctx.lang(), {maximumFractionDigits:1}) : '?', name:R.vault.name || 'The Vault Radio'}))}</span></p>` : '';
    return `<div class="rd" id="radio">
      <header class="rd-head"><span class="rd-ic">${icon('radio')}</span><div class="rd-title"><h3>${esc(say('name'))}${trial()}</h3><p>${esc(say('lead'))}</p></div>${dial(lit)}</header>
      ${early}
      <div class="rd-bar-line"><p class="rd-count" role="status">${o.length ? esc(say('picked', {n:money(count()), of:money(o.length)})) : ''}</p>${btn}</div>
      <div class="rd-cards">${PARTS.map(card).join('')}</div>
      ${stations()}
      <div class="rd-foot"><div class="rd-qa">${icon('headphones')}<div><p class="rd-q">${esc(say('q'))}</p><p class="rd-a">${esc(say('a'))}</p></div></div>
      <p class="rd-honest">${icon('info')}<span>${esc(say('honest'))}</span></p></div>
    </div>`;
  }

  // ---- clicks: rd + a capital letter
  function click(action, el) {
    if (!/^rd[A-Z]/.test(action)) return false;
    if (ctx.blocked()) return true;
    if (action === 'rdPick') { pick(el?.dataset?.part); ctx.changed(); }
    else if (action === 'rdAll') { all(); ctx.changed(); }
    else if (action === 'rdAgain') { const file = S.for; S = fresh(); S.for = file; ctx.render(); }
    return true;
  }

  // ---- the Review list
  function review() {
    return PARTS.filter(k=>S.P.has(k) && usable(k)).map(k=>{ const p = part(k), name = k === 'songs' ? say('t_songs') : p.name;
      const more = k === 'songs' ? plural('rvSongs', p.locked) + ' ' : '';
      return `<li><span>${esc(say('name'))}: ${esc(name)} <small>· ${esc(more)}<span class="trial">${esc(ctx.trialTag())}</span></small></span><span class="mono"><b>${esc(say('on'))}</b></span></li>`; }).join('');
  }

  return {name:()=>say('name'), hint:()=>say('hint'), pane, count, body, review, click,
    clear:()=>{ S.P.clear(); },
    reset:()=>{ S = fresh(); }};
};
