'use strict';
// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
//
// 2026-12-16 Easy sharing (Trial; the owner: "I want people to start engaging with my tool ... easily share outfit codes to
// my Discord, share car codes", "No, they copy it manually"). "Copy for Discord" beside "Copy code" of an own car or outfit:
// one small window with a name, the text as it will be pasted (drawn like a Discord message) and "Copy text". Nothing is
// posted by the editor: no webhook, no upload, no account, no network of its own. The user pastes it himself, under his own
// name. The text has no invite link (other servers take posts with invite links down); the picture of ui/share-pic.js carries
// our name and our Discord.
//
// window.SharePost:
//   text({name, kind, who, code, what}, words)  the text to paste, a pure function (kind 'outfit' | 'vehicle' | 'parts' | 'body')
//   open(h, {kind, who, name, what, code, key, pieces, facts, busy, el})  the window, for any page (Share codes, Outfits,
//       Garage, Body): h needs esc, icon, t, render, find, copy, toast, lang (app.js shareHost has them). code '' with busy:
//       the code is still made; update(h, {code} | {error}) gives it when it is there. el: the button (the keyboard goes back to it)
//   opened(), forKey(), html(h), key(event, h), action(name, el, h), input(el, h), change(el, h), close(h), word(h, k, vars)
// app.js draws html(h) through ShareCodes.dialog (#shc-root), so share.js asks opened(), key(), action() and the rest.
// A name given here is kept on this PC for that code (localStorage 'axo.postNames', 300 at most), so the next post of the
// same car or outfit has it again.
(() => {
  const MAX_NAME = 60, STORE = 'axo.postNames', KEEP = 300;
  // P: the open window, null when none is. mode 'post' | 'pic' (ui/share-pic.js draws that one in the same window)
  let P = null;
  const later = fn => { Promise.resolve().then(fn); };

  // ---- words (ui/share-post.locales.js; English for a word a language does not have) ----------------------------------------
  const lang = h => { try { return String(h?.lang?.() || 'en'); } catch { return 'en'; } };
  function words(l) { const C = window.SHARE_POST_COPY || {}; return {...(C.en || {}), ...(C[l] || {})}; }
  const fill = (s, v = {}) => String(s ?? '').replace(/\{(\w+)\}/g, (m, k) => Object.hasOwn(v, k) ? String(v[k]) : m);
  const word = (h, k, v) => fill(words(lang(h))[k] ?? k, v);

  // ---- the text ------------------------------------------------------------------------------------------------------------
  // a name as it can stand in a Discord message: one line, no Markdown that changes it, no @ (no one is called), no link, 60
  // characters at most
  function clean(s) {
    return String(s ?? '').replace(/https?:\/\/\S+|discord\.gg\/\S+/gi, ' ').replace(/[\u0000-\u001f\u007f\u200b-\u200f\u2028-\u202e\u2060\ufeff]/g, ' ')
      .replace(/[*_~`|<>#@\\[\]]/g, '').replace(/\s+/g, ' ').trim().slice(0, MAX_NAME).trim();
  }
  // a line of our own words: one line, nothing cut
  const line = s => String(s ?? '').replace(/\s+/g, ' ').trim();
  // what it is, in words: "Lucia outfit", the car's game name, "car parts", "body"
  function whatOf(o, w) {
    const own = clean(o.what);
    if (own) return own;
    const who = clean(o.who);
    if (o.kind === 'outfit') return clean(fill(who ? w.whatOutfit : w.whatOutfitAny, {who}));
    if (o.kind === 'parts') return clean(w.whatParts);
    if (o.kind === 'body') return clean(fill(who ? w.whatBody : w.whatBodyAny, {who}));
    return clean(w.whatCar);
  }
  // three lines: the name in bold with what it is, the code in a code box (one click selects it in Discord), how to use it
  function text(o = {}, w = words('en')) {
    const what = whatOf(o, w), name = clean(o.name) || what, code = String(o.code ?? '').replace(/[`\s]/g, '');
    const head = `**${name}**` + (what && what.toLowerCase() !== name.toLowerCase() ? ` (${what})` : '');
    return [head, '`' + code + '`', line(o.kind === 'body' ? w.postHowBody : w.postHow)].join('\n');
  }

  // ---- names kept on this PC, by code ---------------------------------------------------------------------------------------
  const hash = s => { let x = 2166136261; for (const ch of String(s)) x = Math.imul(x ^ ch.charCodeAt(0), 16777619) >>> 0; return x.toString(36); };
  function kept() { try { const v = JSON.parse(window.localStorage?.getItem(STORE) || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch { return {}; } }
  function keep(code, name) {
    if (!code) return;
    try {
      const all = kept(), k = hash(code);
      delete all[k]; if (name) all[k] = name;
      const list = Object.entries(all).slice(-KEEP);
      window.localStorage?.setItem(STORE, JSON.stringify(Object.fromEntries(list)));
    } catch { /* a page that may not keep anything: the name is there for this window only */ }
  }
  const keptName = code => { const v = code ? kept()[hash(code)] : ''; return typeof v === 'string' ? clean(v) : ''; };

  // ---- the window -----------------------------------------------------------------------------------------------------------
  const opened = () => !!P;
  const forKey = () => P?.key || '';
  function open(h, o = {}) {
    const kind = ['outfit', 'vehicle', 'parts', 'body'].includes(o.kind) ? o.kind : 'vehicle';
    const code = String(o.code || '');
    P = {mode:'post', kind, who:clean(o.who), whoN:o.whoN === 1 ? 1 : 0, what:clean(o.what), given:clean(o.name), name:'', code, busy:!code && !!o.busy, error:'',
      key:String(o.key || ''), el:o.el || null, pieces:(Array.isArray(o.pieces) ? o.pieces : []).map(clean).filter(Boolean).slice(0, 40),
      facts:(Array.isArray(o.facts) ? o.facts : []).map(clean).filter(Boolean).slice(0, 6), pic:null};
    P.name = keptName(code) || P.given;
    h.render();
    later(() => h.find?.('#spo-dlg')?.focus?.({preventScroll:true}));
  }
  // the code that was still made when the window opened ({error}: it could not be made; the window says so)
  function update(h, o = {}) {
    if (!P) return;
    if (o.code) { P.code = String(o.code); P.busy = false; P.error = ''; P.name = keptName(P.code) || P.name; }
    else { P.busy = false; P.error = String(o.error || 'request_failed').slice(0, 60); }
    h.render();
  }
  function close(h) {
    if (!P) return;
    const el = P.el, key = P.key;
    P = null; h.render();
    const back = el?.isConnected ? el : key ? h.find?.(`[data-action="shcPost"][data-key="${key}"]`) : null;
    back?.focus?.({preventScroll:true});
  }
  const esc = (h, s) => h.esc(String(s ?? ''));
  const trial = h => `<span class="tag trial">${esc(h, h.t('trialTag'))}</span>`;
  // the head of both windows: an icon, the title, what it is about, the Trial tag and the X
  function head(h, title, ico) {
    const sub = [P.name || P.given, whatOf(P, words(lang(h)))].filter((x, i, a) => x && a.indexOf(x) === i).join(' · ');
    return `<div class="shc-res-head shc-dlg-head spo-head"><span class="shc-res-ico spo-ico" aria-hidden="true">${h.icon(ico)}</span><div class="shc-res-t"><h2 id="spo-title">${esc(h, title)}</h2>${sub ? `<small>${esc(h, sub)}</small>` : ''}</div>${trial(h)}`
      + `<button type="button" class="shc-dlg-x" id="spo-x" data-action="shcPostClose" aria-label="${esc(h, word(h, 'close'))}" title="${esc(h, word(h, 'close'))}">${h.icon('x')}</button></div>`;
  }
  // the text drawn the way Discord shows it: the name in bold, the code in its box, the line under it
  function preview(h) {
    const w = words(lang(h)), what = whatOf(P, w), name = clean(P.name) || what;
    const code = P.busy ? `<span class="spo-wait">${esc(h, word(h, 'postMaking'))}</span>` : `<code class="spo-code" id="spo-code">${esc(h, P.code)}</code>`;
    return `<div class="spo-msg" aria-hidden="true"><span class="spo-ava">${h.icon('user')}</span><div class="spo-msg-b"><p class="spo-who"><b>${esc(h, word(h, 'you'))}</b><small>${esc(h, word(h, 'today'))}</small></p>`
      + `<p class="spo-line1"><b id="spo-pv-name">${esc(h, name)}</b>${what && what.toLowerCase() !== name.toLowerCase() ? ` <span>(${esc(h, what)})</span>` : ''}</p><p class="spo-line2">${code}</p><p class="spo-line3">${esc(h, line(P.kind === 'body' ? w.postHowBody : w.postHow))}</p></div></div>`;
  }
  function postHtml(h) {
    const off = P.busy || !P.code;
    const err = P.error ? `<p class="oe-check bad shc-err" role="alert">${h.icon('alert')}<span>${esc(h, h.t('shcErr_' + P.error) || word(h, 'postNoCode'))}</span></p>` : '';
    return `<section class="shc-dlg ecat-share spo-dlg" id="spo-dlg" role="dialog" aria-modal="true" aria-labelledby="spo-title" tabindex="-1">${head(h, word(h, 'postTitle'), 'discord')}`
      + `<div class="spo-body"><div class="spo-field"><label class="shc-label" for="spo-name">${esc(h, word(h, 'postName'))}</label><input id="spo-name" class="text-input spo-name" type="text" maxlength="${MAX_NAME}" autocomplete="off" spellcheck="false" value="${esc(h, P.name)}" placeholder="${esc(h, whatOf(P, words(lang(h))))}"></div>`
      + `<p class="shc-label spo-look">${esc(h, word(h, 'postLook'))}</p>${preview(h)}${err}</div>`
      + `<div class="shc-acts spo-acts"><button type="button" class="btn primary spo-copy" id="spo-copy" data-action="shcPostCopy"${off ? ' disabled' : ''}>${h.icon('discord')}<span>${esc(h, word(h, 'postCopy'))}</span></button>`
      + `${window.SharePic ? `<button type="button" class="btn ghost spo-to-pic" id="spo-to-pic" data-action="shcPostPic"${off ? ' disabled' : ''}>${h.icon('sparkle')}<span>${esc(h, word(h, 'postPic'))}</span></button>` : ''}</div>`
      + `<p class="muted small spo-tip">${esc(h, word(h, 'postTip'))}</p></section>`;
  }
  // what ui/share-pic.js uses of this window: its words, what it is, its head
  const kit = h => ({word:(k, v) => word(h, k, v), whatOf:() => P ? whatOf(P, words(lang(h))) : '', head:(t, i) => head(h, t, i)});
  function html(h) {
    if (!P) return '';
    const inner = P.mode === 'pic' && window.SharePic ? window.SharePic.html(h, P, kit(h)) : postHtml(h);
    // the keyboard stays in the window: after a draw that left it outside, it goes to the window itself
    later(() => { const a = document.activeElement, d = h.find?.('#spo-dlg'); if (d && (!a || !a.closest?.('#spo-dlg'))) d.focus?.({preventScroll:true}); });
    return `<div class="shc-dlg-layer spo-layer${P.mode === 'pic' ? ' spo-wide' : ''}"><div class="shc-dlg-scrim" data-action="shcPostClose"></div>${inner}</div>`;
  }
  // the text, copied. The toast says what to do next
  async function copy(h) {
    if (!P || P.busy || !P.code) return;
    keep(P.code, clean(P.name) !== P.given ? clean(P.name) : '');
    const t = text(P, words(lang(h)));
    try { await h.copy(t); h.toast(word(h, 'postCopied')); } catch { h.toast(word(h, 'postCopyFail'), 'error'); }
  }
  function key(event, h) {
    if (!P) return false;
    if (P.mode === 'pic' && window.SharePic?.nudge?.(event, h, P)) return true;
    if (event?.key === 'Escape') { event.preventDefault?.(); if (P.mode === 'pic') { P.mode = 'post'; h.render(); later(() => h.find?.('#spo-to-pic')?.focus?.({preventScroll:true})); } else close(h); }
    return true;
  }
  function action(name, el, h) {
    if (!P) return false;
    switch (name) {
      case 'shcPostClose': close(h); return true;
      case 'shcPostCopy': void copy(h); return true;
      case 'shcPostPic': if (window.SharePic && P.code) { keep(P.code, clean(P.name) !== P.given ? clean(P.name) : ''); P.mode = 'pic'; h.render(); } return true;
      case 'shcPostBack': P.mode = 'post'; h.render(); later(() => h.find?.('#spo-to-pic')?.focus?.({preventScroll:true})); return true;
      default: return /^shcPic/.test(name) && !!window.SharePic?.action(name, el, h, P);
    }
  }
  // typing a name: the preview follows in place, so the box keeps its caret (no new draw)
  function input(el, h) {
    if (!P) return false;
    if (el?.id === 'spo-name') {
      P.name = String(el.value || '').slice(0, MAX_NAME);
      const w = words(lang(h)), b = h.find?.('#spo-pv-name');
      if (b) b.textContent = clean(P.name) || whatOf(P, w);
      return true;
    }
    return !!window.SharePic?.input?.(el, h, P);
  }
  const change = (el, h) => !!P && !!window.SharePic?.change?.(el, h, P);
  const state = () => P;
  window.SharePost = Object.freeze({text, clean, open, update, close, opened, forKey, html, key, action, input, change, word, words, kit, state});
})();
