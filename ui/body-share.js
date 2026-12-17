'use strict';
// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
//
// 2026-12-16 Body Editor, its codes (Trial; the owner: "we can add body codes for us and also should support Save Garage").
// Two boxes of the Saved tab: "My body code" (our AXBODY1 with the hair, the beard, the tattoos and a name when wanted, or Save
// Garage's SGBODY1, the body only) and "Use a body code" (both kinds, also in the middle of a pasted message). The formats are
// ui/body-code.js; nothing here reads or writes a save: the sliders go through Characters' body functions, the hair through the
// Hair editor's picks, the tattoos through the Tattoo editor's, as one step of the page's Undo.
//
// "Use this body" makes the body exactly the one of the code: a slider the code does not name goes back to "not set" (a body
// made of two would be neither). "Add to my body" changes only what the code names. Own tattoos always stay on.
//
//   window.BodyShare.html(host, n, page)   the two boxes         .make(host, n, {hair, ink, name})  a code of the body now
//   .use(host, n, got, how, page, take)    a read code put on    .about(host, got)  what is in one, in words
//   .take(text)  a code from elsewhere (the Share codes page): read at the next draw      .action / .input / .change -> bool
(() => {
  const WHO_KEY = ['lucia', 'jason'], KINDS = [['style', 'colour', 'brows', 'lashes'], ['style', 'colour', 'beard', 'beardColour']], LONG = 4000;
  const S = {hair: true, ink: true, name: '', text: '', got: null, err: '', stale: false, take: {body: true, hair: true, ink: true}, said: null};
  const say = (host, key, vars) => window.BodyPage.words(host, key, vars), x = (host, key, vars) => host.esc(say(host, key, vars));
  const api = host => host.ch()?.body || null, table = host => api(host)?.table() || [];

  // ---- what the character has after this edit
  const charOf = (host, n) => { const d = host.barber?.()?.data; return Array.isArray(d?.characters) ? d.characters.find(c => c.key === WHO_KEY[n]) || null : null; };
  const offer = (host, n, kind) => { const l = host.barber?.()?.data?.offer?.[WHO_KEY[n]]?.[kind]; return Array.isArray(l) ? l : []; };
  function shapeOf(host, n, T = table(host)) {                                        // {layer: kit}, and how many have no amount in the table
    const B = api(host), shape = {}; let odd = 0;
    for (const s of T) { const k = B.kit(n, s.id); if (!k) continue; if (s.opts.some(o => o[1] === k)) shape[s.id] = k; else odd++; }
    return {shape, odd};
  }
  function hairOf(host, n) {                                                          // only what the Hair editor can put on somebody else
    const c = charOf(host, n), m = host.hair(n), out = {}; if (!c) return null;
    for (const k of KINDS[n]) { const id = m?.get(k) || c.current?.[k]?.id || ''; if (id && offer(host, n, k).some(o => o.id === id)) out[k] = id; }
    return Object.keys(out).length ? out : null;
  }
  const inkOf = (host, n) => window.BodyTattoos ? window.BodyTattoos.after(host, n).filter(id => window.BodyTattoos.has(host, n, id)).slice(0, 64) : [];
  function make(host, n, o = {}) {
    if (!window.BodyCode || !api(host)) return '';
    const T = table(host);
    return window.BodyCode.make({shape: shapeOf(host, n, T).shape, who: n, hair: o.hair === false ? null : hairOf(host, n), tattoos: o.ink === false ? [] : inkOf(host, n), name: o.name || ''}, T);
  }
  const makeSG = (host, n) => { const T = table(host); return window.BodyCode && api(host) ? window.BodyCode.makeSG(shapeOf(host, n, T).shape, T) : ''; };

  // ---- a code as it was pasted
  const read = (host, text) => window.BodyCode ? window.BodyCode.read(text, table(host)) : {error: 'none'};
  function look(host) {                                                               // S.text was changed: what is in it
    S.stale = false; S.got = null; S.err = ''; S.take = {body: true, hair: true, ink: true};
    if (!S.text.trim()) return;
    const r = read(host, S.text);
    if (r.error) S.err = S.text.trim().length < 8 ? '' : r.error; else S.got = r;
  }
  const beard = got => !!(got.hair && (got.hair.beard || got.hair.beardColour)), justBeard = got => beard(got) && !got.hair.style && !got.hair.colour;
  const hairWord = (host, got) => say(host, justBeard(got) ? 'bdTab_beard' : beard(got) ? 'bcHairBeard' : 'bdTab_hair');
  function about(host, got) {                                                         // ['14 sliders', 'Hair', '3 tattoos']
    const k = window.BodyCode.count(got.shape), out = [];
    if (k) out.push(say(host, 'bcSliders', {n: k})); if (got.hair) out.push(hairWord(host, got)); if (got.tattoos?.length) out.push(say(host, 'bcTattoos', {n: got.tattoos.length}));
    return out;
  }
  // put on: one step of the page's Undo. {did, left: what stayed out, in words}
  function use(host, n, got, how, page, take = {body: true, hair: true, ink: true}) {
    const B = api(host), T = window.BodyTattoos, own = got.who === null || got.who === n, left = [], now = () => JSON.stringify(shapeOf(host, n).shape);
    let did = false;
    page.step(host, n, () => {
      if ((window.BodyCode.count(got.shape) || take.bare) && take.body) {              // bare: a kept body with no slider set is a body too
        const was = now(), put = () => B.set(n, got.shape, how !== 'add');
        if (page.off(host, n) || !(B.mute ? B.mute(put) : put())) left.push(say(host, 'bdTab_body')); else if (now() !== was) did = true;
      }
      if (own && got.hair && take.hair) {
        const c = charOf(host, n), m = new Map(host.hair(n) || []), was = JSON.stringify([...m].sort()), shut = !c || !!host.hairWhy(n);
        for (const [kind, id] of Object.entries(got.hair)) {
          if (shut || !KINDS[n].includes(kind) || !offer(host, n, kind).some(o => o.id === id)) { left.push(host.t('bbK' + kind) || kind); continue; }
          if (c.current?.[kind]?.id === id) m.delete(kind); else m.set(kind, id);
        }
        if (JSON.stringify([...m].sort()) !== was) { host.hairAll(n, [...m]); did = true; }
      }
      if (own && got.tattoos?.length && take.ink) {
        if (!T?.ready(host)) left.push(say(host, 'bdTab_tattoos'));
        else {
          const p = host.tatSnap(n), add = new Set(p.add), off = new Set(p.off), on = new Set(T.after(host, n)); let k = 0, no = 0;
          for (const id of got.tattoos) { if (on.has(id)) continue; if (off.delete(id)) k++; else if (T.has(host, n, id)) { add.add(id); k++; } else no++; }
          if (k) { host.tatAll(n, {add: [...add], off: [...off]}); did = true; }
          if (no) left.push(say(host, 'bcTattoos', {n: no}));
        }
      }
      return did;
    });
    return {did, left};
  }

  // ---- drawing
  const sw = (host, id, on, word, dis = false) => `<label class="ch-switch bc-sw"><input type="checkbox" id="${id}" ${on ? 'checked' : ''} ${dis ? 'disabled' : ''}><span>${host.esc(word)}</span></label>`;
  function html(host, n, page) {
    if (S.stale) look(host);
    const T = table(host), dis = host.blocked(), b = host.barber?.(), a = host.tats?.(), who = host.who[n];
    if (!b) host.loadBarber?.(); if (!a) host.loadTats?.();
    const wait = !b || b.loading || (window.BodyTattoos && (!a || a.loading)), hair = hairOf(host, n), ink = inkOf(host, n), odd = shapeOf(host, n, T).odd;
    const code = make(host, n, S), sg = makeSG(host, n), post = window.SharePost && host.find;
    const mine = `<section class="bd-sec bc-mine" aria-labelledby="bc-m-h"><h3 id="bc-m-h">${x(host, 'bcTitle')}</h3><p class="muted small">${x(host, 'bcNote')}</p>`
      + `<div class="bc-opts">${hair ? sw(host, 'bd-code-hair', S.hair, say(host, n === 1 && (hair.beard || hair.beardColour) ? 'bcWithHairBeard' : 'bcWithHair')) : ''}${ink.length ? sw(host, 'bd-code-ink', S.ink, say(host, 'bcWithInk', {n: ink.length})) : ''}</div>`
      + `<input type="text" class="ch-q" id="bd-code-name" maxlength="32" autocomplete="off" value="${host.esc(S.name)}" placeholder="${x(host, 'bcName')}" aria-label="${x(host, 'bcName')}">`
      + `<p class="bc-out mono${code ? '' : ' none'}" id="bc-out">${code ? host.esc(code) : x(host, wait ? 'bcWait' : 'bcEmpty')}</p>`
      + `<div class="bd-row"><button type="button" class="btn primary small-btn" id="bc-copy" data-action="bdCopy" data-how="ax" ${code ? '' : 'disabled'}>${x(host, 'bdCopy')}</button>`
      + (post ? `<button type="button" class="btn small-btn" id="bc-post" data-action="bdPost" ${code ? '' : 'disabled'}>${host.esc(window.SharePost.word(host, 'postBtn'))}</button>` : '')
      + `<button type="button" class="btn small-btn" id="bc-sg" data-action="bdCopy" data-how="sg" ${sg ? '' : 'disabled'}>${x(host, 'bcCopySG')}</button></div>`
      + (S.said?.at === 'mine' ? `<p class="bd-ok small" role="status">${host.esc(S.said.text)}</p>` : '') + (odd ? `<p class="bd-note small">${x(host, 'bcOdd', {n: odd})}</p>` : '')
      + `<p class="muted small">${x(host, 'bcSGNote')}</p></section>`;
    const g = S.got, own = g && (g.who === null || g.who === n), err = S.err ? `<p class="ch-held small" role="alert">${x(host, 'bcErr_' + S.err)}</p>` : '';
    let card = '';
    if (g) {
      const k = window.BodyCode.count(g.shape), parts = [k ? ['body', say(host, 'bcSliders', {n: k})] : null, own && g.hair ? ['hair', hairWord(host, g)] : null, own && g.tattoos.length ? ['ink', say(host, 'bcTattoos', {n: g.tattoos.length})] : null].filter(Boolean);
      const some = parts.some(([key]) => S.take[key]), name = g.name || say(host, g.who === null ? 'bcGot' : 'bcGotFor', {who: host.who[g.who ?? n]});
      const sub = [g.kind === 'sg' ? 'Save Garage' : 'Astra XO', g.name && g.who !== null ? host.who[g.who] : ''].filter(Boolean).join(' · ');
      card = `<div class="bc-got" id="bc-got"><p class="bc-got-h"><b>${host.esc(name)}</b> <small>${host.esc(sub)}</small></p>`
        + (parts.length > 1 ? `<div class="bc-opts" role="group" aria-label="${x(host, 'bcTake')}">${parts.map(([key, word]) => sw(host, 'bd-take-' + key, S.take[key], word)).join('')}</div>` : `<p class="small">${host.esc(parts[0]?.[1] || '')}</p>`)
        + (own ? '' : `<p class="bd-note small">${x(host, 'bcOther', {who: host.who[g.who]})} <button type="button" class="bd-link" id="bc-other" data-action="bdWho" data-who="${g.who}">${x(host, 'bcGoTo', {who: host.who[g.who]})}</button></p>`)
        + `<div class="bd-row"><button type="button" class="btn primary small-btn" id="bc-use" data-action="bdCodeUse" data-how="replace" ${dis || !some || wait ? 'disabled' : ''}>${x(host, 'bcUse')}</button>`
        + (k ? `<button type="button" class="btn small-btn" id="bc-add" data-action="bdCodeUse" data-how="add" ${dis || !some || wait ? 'disabled' : ''}>${x(host, 'bcAdd')}</button>` : '') + `</div><p class="muted small">${x(host, wait ? 'bcWait' : 'bcHow')}</p></div>`;
    }
    const said = S.said?.at === 'use' ? `<p class="bd-ok small" role="status">${host.esc(S.said.text)}</p>${S.said.left ? `<p class="bd-note small">${host.esc(S.said.left)}</p>` : ''}` : '';
    return mine + `<section class="bd-sec bc-use" aria-labelledby="bc-u-h"><h3 id="bc-u-h">${x(host, 'bcUseTitle')} <small class="muted">${host.esc(who)}</small></h3><p class="muted small">${x(host, 'bcUseNote')}</p>`
      + `<textarea class="text-input bc-in mono" id="bd-code-in" rows="2" maxlength="${LONG}" autocomplete="off" spellcheck="false" placeholder="AXBODY1-…  SGBODY1-…" aria-label="${x(host, 'bcUseNote')}">${host.esc(S.text)}</textarea>${err}${card}${said}</section>`;
  }

  // ---- the page's events
  function action(name, el, host, page) {
    const n = page.who();
    if (name === 'bdCopy') {
      const sg = el.dataset.how === 'sg', code = sg ? makeSG(host, n) : make(host, n, S); if (!code) return true;
      const done = () => { S.said = {at: 'mine', text: say(host, sg ? 'bcCopiedSG' : 'bcCopied')}; page.redraw(host); };
      Promise.resolve().then(() => host.copy(code)).then(done, () => { host.toast?.(host.t('shcCopyFail'), 'error'); });
      return true;
    }
    if (name === 'bdPost') { const code = make(host, n, S); if (code && window.SharePost && host.find) window.SharePost.open(host, {kind: 'body', who: host.who[n], name: S.name.trim(), code, key: 'body:' + n, el}); return true; }
    if (name === 'bdCodeUse') {
      const g = S.got; if (!g || host.blocked()) return true;
      const r = use(host, n, g, el.dataset.how, page, S.take);
      S.said = {at: 'use', text: say(host, r.did ? 'bcDone' : 'bcSame', {button: host.t('generate')}), left: r.left.length ? say(host, 'bcLeft', {list: [...new Set(r.left)].join(', ')}) : ''};
      if (r.did) { S.text = ''; S.got = null; S.err = ''; }
      page.soft(host); return true;
    }
    return false;
  }
  function input(el, host, page) {
    if (el?.id === 'bd-code-in') { S.text = String(el.value).slice(0, LONG); S.said = null; look(host); page.redraw(host); return true; }
    if (el?.id === 'bd-code-name') { S.name = String(el.value).slice(0, 32); page.redraw(host); return true; }
    return false;
  }
  function change(el, host, page) {
    const m = /^bd-(code|take)-(hair|ink|body)$/.exec(el?.id || ''); if (!m) return /^bd-code-(in|name)$/.test(el?.id || '');
    if (m[1] === 'code') S[m[2]] = !!el.checked; else S.take[m[2]] = !!el.checked;
    page.redraw(host); return true;
  }
  const take = text => { S.text = String(text || '').slice(0, LONG); S.said = null; S.stale = true; };
  const reset = () => Object.assign(S, {name: '', text: '', got: null, err: '', stale: false, take: {body: true, hair: true, ink: true}, said: null});
  const leave = () => { S.said = null; };

  window.BodyShare = {html, make, makeSG, read, use, about, take, action, input, change, reset, leave};
})();
