'use strict';
// 2026-12-11 Car parts codes and share files (Trial): the part of Share codes (ui/share.js) for Save Garage's parts codes
// SGP1, SGP2 and SGP3 and for its files with several outfits or cars (the formats: Save Garage by NotHGM, GPL-3.0; how they
// work is told in engine/partscode.py and engine/sharefiles.py).
//
// A parts code holds a name, the car it was made on and parts: no plate, no owner. POST /api/share_parts_fit says for every
// car of the open save which of the parts go on. "Put on this car" puts those into that car's own Car Studio choices
// (app.js setParts): the user sees them there and can change them, and Prepare sends them like every other choice. So
// nothing here writes a save. Everything from the engine, from a code or from a file is shown through esc().
//
// In the Car Studio (2026-12-13) studio() gives the open car's build as a code, with the parts picked and not saved yet
// (POST /api/share_build_code), and puts a pasted code's parts onto that car.
//
// share.js asks takes() and read() for a text or a file that is read here, card() for its answer, item() for the car or
// outfit of a file that an Add belongs to, fileBtn() beside its Read button and own() in a car's row of Make a code and in
// its small window of one car's code; this file asks share.js dlgCar(), the car of that window, before it copies a parts code.
// app.js calls action() and change() with partsHost(). No timers, no network of its own, no pictures.
(() => {
  const HEX8 = /^[0-9a-f]{8}$/, MAX_FILE = 1024 * 1024;      // bytes: the engine's own limit (engine/sharefiles.py MAX_FILE)
  // fit: the engine's answer for {r: the read code, sel: the save, cat: its car list}; car: the car the user picked; msg: what
  // Put on this car said; made: the codes made of own cars, from the car list madeOf
  const S = {forSave:null, fit:null, car:'', msg:null, made:new Map(), madeOf:null};
  const packs = new WeakMap();            // a file's answer -> {id: its number in this page's life, file: its name}
  let count = 0, share = null;            // share: share.js's own {S, endRun, read}, given at every draw of its paste part
  const demo = () => window.SaveDemoShare, later = fn => { Promise.resolve().then(fn); };
  function fresh(h) {                     // another save: what was asked, said and made belongs to the save before
    if (S.forSave === h.selected()) return;
    Object.assign(S, {forSave:h.selected(), fit:null, car:'', msg:null}); S.made.clear();
  }

  // ---- words ------------------------------------------------------------------------------------------------------------
  const trial = h => `<span class="tag trial">${h.esc(h.t('trialTag'))}</span>`;
  const line = (h, kind, text) => `<p class="oe-check ${kind} shc-msg" role="status">${h.icon(kind === 'ok' ? 'check' : 'alert')}<span>${h.esc(text)}</span></p>`;
  function errHtml(h, code) {             // a refusal as share.js says it: its sentence, with the code behind it
    const c = String(code || 'request_failed').slice(0, 60);
    return `<p class="oe-check bad shc-err" role="alert">${h.icon('alert')}<span>${h.esc(h.t('shcErr_' + c) || h.tv('shcErrOther', {code:c}))} <small class="mono shc-code-id">${h.esc(c)}</small></span></p>`;
  }
  const plate = v => String(v || '').trim().replace(/ +/g, ' ');
  const slotWord = (h, x) => x.slot ? h.slotName(x.slot, x) : x.label || h.t('shpUnknown');      // the place's name as the Car Studio shows it
  const isPart = x => /[^0]/.test(x.hex || '');       // '' and '00000000' (a paint job taken off): the code has no part in that place
  const partName = (h, x) => isPart(x) ? x.name || x.hex : h.t(x.slot === 'livery' ? 'stNoPaintJob' : 'shpNone');

  // what Put on this car said, put into words when it is drawn, so it follows the page's language. why: '' done, 'same'
  // nothing to change, else why not ({text}: the phone list's own words)
  function said(h, {why, name}) {
    return line(h, !why || why === 'same' ? 'ok' : 'bad', !why ? h.tv('shpDone', {name, button:h.t('generate')}) : why === 'same' ? h.t('shpAlready')
      : String(why.text || '') || h.t('shpNo_' + why) || h.t('shcCarWhy_' + why) || h.tv('shcErrOther', {code:why}));
  }

  // ---- the card of a parts code -----------------------------------------------------------------------------------------
  function partList(h, id, title, list) {
    const row = x => `<li class="shp-part"><span>${h.esc(slotWord(h, x))}</span><b>${h.esc(partName(h, x))}</b>${x.now && isPart(x) ? `<span class="tag">${h.esc(h.t('shpNow'))}</span>` : ''}`
      + `${x.why ? `<small>${h.esc(h.t('shpWhy_' + x.why) || h.tv('shcErrOther', {code:x.why}))}</small>` : ''}</li>`;
    return list.length ? `<section class="shp-list" id="shp-${id}"><h5>${h.esc(title)}</h5><ul>${list.map(row).join('')}</ul></section>` : '';
  }
  const keyOf = c => c.k || 'new';
  // the cars of an answer to choose from: at least one part goes on or is on it ("no part" where the car has none is not one),
  // and this page can open the Car Studio for it
  function fitCars(h, data) {
    const items = h.carsState().data?.items || [], own = new Set(items.flatMap(c=>(c.own || []).map(x=>x.k)));
    return data.cars.filter(c=>c && (c.used || []).some(x=>!x.now || isPart(x)) && (c.k ? own.has(c.k) : items.some(x=>x.id === c.id && x.studio && !x.owned)));
  }
  // the one shown: what the user picked, else his car of the code's own model, else a new one of that model
  const shown = list => list.find(c=>keyOf(c) === S.car) || list.find(c=>c.k && c.same) || list.find(c=>!c.k) || list[0] || null;
  function fitOf(h, r) {
    const sel = h.selected(), cat = h.carsState().data, f = S.fit;
    if (f && f.r === r && f.sel === sel && f.cat === cat) return f;
    if (f?.r !== r) S.car = '';
    S.msg = null; S.fit = {r, sel, cat, data:null, error:''};
    void loadFit(h, S.fit);
    return S.fit;
  }
  async function loadFit(h, f) {
    await null;                           // asked while the page draws: it runs after that draw
    try {
      const d = h.MOCK ? demo().partsFit(f.r.code) : await h.request('share_parts_fit', {slot:f.sel, code:f.r.code});
      if (Array.isArray(d?.cars)) f.data = d; else f.error = 'request_failed';
    } catch (e) { f.error = String(e?.code || 'request_failed'); }
    if (S.fit === f) h.render();          // an answer for another code or save than the one on screen now says nothing
  }
  function fitPart(h, r) {
    const C = h.carsState(), wait = `<div role="status">${h.skeleton(2)}<span class="muted small">${h.esc(h.t('shcLoading'))}</span></div>`;
    const all = partList(h, 'all', h.tv('shpIn', {n:r.items.length}), r.items);
    if (!C.data && C.error) return errHtml(h, C.error) + all;
    if (!C.data) { later(()=>{ void h.loadCars(); }); return wait; }
    const f = fitOf(h, r);
    if (f.error) return errHtml(h, f.error) + h.button(h.t('shcRetry'), 'shpRetry', 'row-btn') + all;
    if (!f.data) return wait;
    const list = fitCars(h, f.data), c = shown(list);
    if (!c) return line(h, 'warn', h.t('shpNoCar')) + all;
    const opt = x => `<option value="${h.esc(keyOf(x))}"${x === c ? ' selected' : ''}>${h.esc([x.k ? x.name : h.tv('shpNewCar', {car:x.name}), plate(x.plate), `${x.used.length}/${x.used.length + x.left.length}`].filter(Boolean).join(' · '))}</option>`;
    const group = (k, g) => g.length ? `<optgroup label="${h.esc(h.t(k))}">${g.map(opt).join('')}</optgroup>` : '';
    const say = S.msg && S.msg.key === keyOf(c) ? said(h, S.msg) : '';
    return `<div class="shp-on"><label class="shc-label" for="shp-car">${h.esc(h.t('shpPutOn'))}</label><select id="shp-car" class="kit-select">${group('shpSame', list.filter(x=>x.k && x.same))}${group('shpOthers', list.filter(x=>x.k && !x.same))}${group('shpNew', list.filter(x=>!x.k))}</select></div>`
      + `<div class="shp-lists">${partList(h, 'used', h.tv('shpGoes', {n:c.used.length}), c.used)}${partList(h, 'left', h.tv('shpLeft', {n:c.left.length}), c.left)}</div>`
      + `<div class="shc-acts">${h.button(h.t('shpPut'), 'shpPut', 'primary small-btn', h.blocked())}${h.button(h.t('shpStudio'), 'shpStudio', 'ghost small-btn')}</div>${say}`;
  }
  function partsCard(h, r) {
    const from = r.car ? h.tv('shpFrom', {car:r.car}) : h.t('shpFromUnknown');
    return `<article class="shc-res shp-card" data-kind="parts"><div class="shc-res-head"><span class="shc-res-ico" aria-hidden="true">${h.icon('car')}</span><div class="shc-res-t"><b>${h.esc(r.name || h.t('shpName'))}</b><small>${h.esc(`${from} · ${h.tv('shcParts', {n:r.items.length})}`)}</small></div>${trial(h)}</div>`
      + `${fitPart(h, r)}<p class="muted small shp-how">${h.esc(h.t('shpHow'))}</p></article>`;
  }

  // ---- the card of a file: every outfit or car in it is share.js's own card, with its own Add -----------------------------
  function packCard(h, r, draw) {
    const p = packs.get(r) || {id:0, file:''}, what = h.tv(r.of === 'outfits' ? 'shpPackOutfits' : 'shpPackCars', {n:r.items.length});
    const rows = r.items.map((x, n)=>{
      const key = `file:${p.id}:${n}`, said = (x?.title ? `<b>${h.esc(x.title)}</b>` : '') + (x?.note ? `<p class="small shc-note">${h.esc(x.note)}</p>` : '');
      return `<li class="shp-item">${said}${x?.kind === 'vehicle' ? draw.carCard(h, x, key, '', false) : x?.kind === 'outfit' ? draw.outfitCard(h, x, key, '', false) : errHtml(h, x?.problem || 'share_bad_code')}</li>`; });
    return `<article class="shp-pack" data-kind="pack"><div class="shc-res-head"><span class="shc-res-ico" aria-hidden="true">${h.icon('folder')}</span><div class="shc-res-t"><b>${h.esc(p.file || what)}</b>${p.file ? `<small>${h.esc(what)}</small>` : ''}</div>${trial(h)}</div><ul class="shp-items">${rows.join('')}</ul></article>`;
  }

  // ---- what share.js asks for -------------------------------------------------------------------------------------------
  const holds = r => r?.kind === 'parts' || r?.kind === 'pack';
  // a file the user opened, or the pasted text of one: JSON that names the format. Any other text stays share.js's, so a
  // code between braces is still found
  const takes = x => typeof x?.text === 'function' || /^[\s\uFEFF]*\{[^]*"format"\s*:\s*"save-garage-/.test(String(x ?? ''));
  async function read(h, x) {
    const file = typeof x?.text === 'function' ? x : null;
    if (file && Number(file.size) > MAX_FILE) throw {code:'share_too_big'};
    let text = String(x);
    if (file) { try { text = await file.text(); } catch { text = ''; } }
    if (!text.trim()) throw {code:'share_bad_file'};
    const r = h.MOCK ? demo().file(text) : await h.request('share_file', {text});
    if (r?.kind !== 'pack' || !Array.isArray(r.items)) throw {code:'share_bad_file'};
    packs.set(r, {id:++count, file:String(file?.name || '')});
    return r;
  }
  // draw: share.js's {carCard, outfitCard}
  function card(h, r, draw) { fresh(h); return r?.kind === 'parts' && Array.isArray(r.items) ? partsCard(h, r) : r?.kind === 'pack' ? packCard(h, r, draw) : ''; }
  // the car or outfit of the file on screen that a button's key means; a key of a file before it means nothing any more
  function item(key, r) { const m = /^file:(\d+):(\d+)$/.exec(key); return m && packs.get(r)?.id === Number(m[1]) ? r.items[Number(m[2])] || null : null; }
  function fileBtn(h, core) {
    share = core;
    const busy = /^file:(\d+):/.exec(core.S.busy || ''), off = !!core.S.reading;
    if (busy && packs.get(core.S.read)?.id !== Number(busy[1])) core.endRun();      // an Add still waits for a file that is not on screen any more: it ends with it
    // 2026-12-16 Easy sharing: a picture too (share.js reads our QR code in it, ui/share-pic.js)
    return `<input type="file" id="shp-file" class="sr-only" accept=".json,application/json${core.pic ? ',image/png,image/jpeg,image/webp,image/gif,image/bmp' : ''}"${off ? ' disabled' : ''}><label class="btn ghost small-btn shp-file${off ? ' off' : ''}" for="shp-file">${h.icon('folder')}${h.esc(h.t('shpFile'))}</label>`;
  }
  // Make a code: the parts of one own car (POST /api/share_parts_code), for the cars the Car Studio can change. cls: the look
  // of the button beside it
  function own(h, k, cls = 'ghost small-btn') {
    const cat = h.carsState().data;
    fresh(h);
    if (S.madeOf !== cat) { S.madeOf = cat; S.made.clear(); }      // the save was read again: its codes are from the data before
    if (!HEX8.test(String(k || '')) || !(cat?.items || []).some(c=>(c.own || []).some(x=>x.k === k))) return '';
    const m = S.made.get(k), off = m?.off?.length ? `<p class="muted small">${h.esc(h.tv('shpOff', {list:m.off.join(', ')}))}</p>` : '';
    const box = !m ? '' : m.busy ? `<p class="muted small" role="status">${h.esc(h.t('shcChecking'))}</p>` : m.error ? errHtml(h, m.error)
      : `<div class="shc-made"><label class="shc-label" for="shp-code-${k}">${h.esc(h.t('shpMade'))}</label><textarea id="shp-code-${k}" class="text-input mono shc-code" rows="2" readonly spellcheck="false">${h.esc(m.code)}</textarea>${off}<div class="shc-acts">${h.button(h.t('shcCopy'), 'shpCopy', 'ghost small-btn', false, `data-k="${k}"`)}</div></div>`;
    return h.button(h.t('shpMake'), 'shpMake', cls, !!m?.busy, `data-k="${k}"`) + box;
  }

  // ---- work -------------------------------------------------------------------------------------------------------------
  // the car on the card, when the card still shows what the page has (its save and its car list)
  function picked(h) {
    const f = S.fit;
    return f?.data && f.sel === h.selected() && f.cat === h.carsState().data ? shown(fitCars(h, f.data)) : null;
  }
  function put(h) {
    const c = picked(h); if (!c) return;
    S.msg = {key:keyOf(c), name:c.name, why:h.setParts(c.k || '', c.id, c.set || {}, c.used.filter(x=>x.now && x.slot).map(x=>x.slot))};
    h.render();
  }
  // the car of share.js's small window with one car's code, '' when none is open (or the page has no share.js)
  const dlgCar = () => String(window.ShareCodes?.dlgCar?.() || '');
  async function make(h, k) {
    if (S.made.get(k)?.busy) return;
    S.made.set(k, {busy:true}); h.render();
    const sel = h.selected(), cat = h.carsState().data;      // the save this code is made from: another save's card must not get it
    const by = dlgCar();                                     // who asked: the window of that car, '' the tab
    let m;
    try {
      const r = h.MOCK ? demo().partsCode({key:k}) : await h.request('share_parts_code', {slot:sel, key:k});
      m = typeof r?.code === 'string' && r.code ? {code:r.code, off:Array.isArray(r.off) ? r.off : []} : {error:'request_failed'};
    } catch (e) { m = {error:String(e?.code || 'request_failed')}; }
    if (h.selected() !== sel || h.carsState().data !== cat) return;
    S.made.set(k, m); h.render();
    // copied only for the one who still waits for it, as share.js does it (wanted): the window of this car, or the tab when
    // no window asked and none is open (review 2026-12-12: a parts code that came back after its window was closed went over
    // the code the window of another car shows)
    const now = dlgCar();
    if (m.code && (now ? now === k : !by)) await copy(h, m.code);
  }
  async function copy(h, text) {
    try { await h.copy(text); h.toast(h.t('shcCopied')); } catch { h.toast(h.t('shcCopyFail'), 'error'); }
  }

  // ---- in the Car Studio (2026-12-13, Trial) ------------------------------------------------------------------------------
  // h.studioNow(): {id, own, at, pick} of the car that is open there (at: when it was opened), null when none is.
  // h.studioParts(set, now): the parts of a code become this car's choices, as clicks on them would; false: nothing changed.
  // car: the one everything else here belongs to; made: its code, for the picks it was made of; ask: the box for a code
  const U = {car:null, sel:'', busy:'', made:null, msg:null, ask:false, text:''};
  const WHOLE = /(?:^|[^A-Za-z0-9_\/-])SGV\s*\d{1,3}\s*-/i;      // the code of a whole car: Share codes adds it
  function studio(h) {
    const o = h.studioNow?.();
    if (!o) return '';
    if (!U.car || ['id', 'own', 'at'].some(k=>U.car[k] !== o[k]) || U.sel !== h.selected()) Object.assign(U, {car:{id:o.id, own:o.own, at:o.at}, sel:h.selected(), busy:'', made:null, msg:null, ask:false, text:''});
    const made = U.made?.pick === o.pick ? U.made : null, off = made?.off.length ? `<p class="muted small">${h.esc(h.tv('shpOff', {list:made.off.join(', ')}))}</p>` : '';
    return `<div class="st-share">${h.button(h.t('shcCopy'), 'shpBuild', 'ghost small-btn', !!U.busy)}${h.button(h.t('shcTabPaste'), 'shpTake', 'ghost small-btn', !!U.busy)}`
      + (made ? `<input id="shp-built" class="text-input mono st-code" readonly spellcheck="false" aria-label="${h.esc(h.t('shpMade'))}" value="${h.esc(made.code)}">${off}` : '')
      + `${studioSaid(h)}${U.ask ? `<div class="shp-in"><input id="shp-take" class="text-input mono" maxlength="32000" autocomplete="off" spellcheck="false" placeholder="SGP3-…" aria-label="${h.esc(h.t('shcPasteLabel'))}" value="${h.esc(U.text)}">${h.button(h.t('shcRead'), 'shpTakeIn', 'small-btn', !!U.busy || !U.text.trim())}</div>` : ''}</div>`;
  }
  function studioSaid(h) {
    const m = U.msg;
    if (!m) return '';
    if (m.error) return errHtml(h, m.error);
    if (m.clip) return line(h, 'warn', m.clip === 'empty' ? h.t('shcClipEmpty') : h.tv('shcClipNo', {button:h.t('shcRead')}));
    if (m.whole) return line(h, 'warn', h.t('shpWhole')) + h.button(h.t('shcOpen'), 'shpTab', 'ghost small-btn');
    if (m.none) return line(h, 'warn', h.t('shpNoCar'));
    const left = [...new Set(m.left.map(x=>slotWord(h, x)))].join(', ');
    return line(h, m.on ? 'ok' : 'warn', [m.same ? h.t('shpAlready') : h.tv('shpGoes', {n:m.on}), left ? `${h.tv('shpLeft', {n:m.left.length})} (${left})` : ''].filter(Boolean).join(' · '));
  }
  async function build(h) {
    const o = h.studioNow?.(), car = U.car;
    if (!o || U.busy) return;
    Object.assign(U, {busy:'build', made:null, msg:null, ask:false}); h.render();
    let m;
    try {
      const r = h.MOCK ? demo().buildCode({pick:o.pick}) : await h.request('share_build_code', {slot:U.sel, pick:o.pick});
      m = typeof r?.code === 'string' && r.code ? {pick:o.pick, code:r.code, off:Array.isArray(r.off) ? r.off : []} : {error:'request_failed'};
    } catch (e) { m = {error:String(e?.code || 'request_failed')}; }
    if (U.car !== car) return;                               // another car or another save is open there now
    U.busy = ''; if (m.error) U.msg = m; else U.made = m;
    h.render();
    if (m.code && h.studioNow?.()?.pick === o.pick) await copy(h, m.code);
  }
  async function take(h, text) {
    const o = h.studioNow?.(), car = U.car;
    if (!o || U.busy) return;
    Object.assign(U, {made:null, msg:null});
    if (!text.trim()) { Object.assign(U, {msg:{clip:'empty'}, ask:true}); h.render(); return; }
    if (WHOLE.test(text)) { U.msg = {whole:true}; h.render(); return; }
    U.busy = 'take'; h.render();
    let d = null, error = '';
    try {
      d = h.MOCK ? demo().partsFit(text, o.own ? '' : o.id) : await h.request('share_parts_fit', {slot:U.sel, code:text, id:o.own ? null : o.id});
      if (!Array.isArray(d?.cars)) error = 'request_failed';
    } catch (e) { error = String(e?.code || 'request_failed'); }
    if (U.car !== car) return;
    U.busy = '';
    const now = h.studioNow?.(), c = error || !now ? null : d.cars.find(x=>x && (o.own ? x.k === o.own : !x.k && x.id === o.id));
    if (error) Object.assign(U, {msg:{error}, ask:true});
    else if (now && !c) U.msg = {none:true};
    else if (now) {                                          // closed meanwhile: nothing is put on
      const changed = h.studioParts(c.set || {}, c.used.filter(x=>x.now && x.slot).map(x=>x.slot));
      if (changed === null) Object.assign(U, {msg:{error:'bad_request'}, ask:true});
      else Object.assign(U, {msg:{on:c.used.filter(x=>!x.now || isPart(x)).length, left:c.left, same:!changed && c.used.some(isPart)}, ask:false, text:''});
    }
    h.render();
  }
  async function paste(h) {
    const car = U.car;
    let text;
    try { text = String(await h.readClip() ?? ''); } catch { text = null; }
    if (U.car !== car || !h.studioNow?.()) return;
    if (text !== null) { await take(h, text); return; }
    Object.assign(U, {made:null, msg:{clip:'no'}, ask:true}); h.render(); h.find('#shp-take')?.focus?.();
  }
  function input(el, h) {                                    // the code typed or pasted into the box
    if (el?.id !== 'shp-take') return false;
    const was = !U.text.trim(); U.text = String(el.value || '');
    if (was !== !U.text.trim()) h.render();
    return true;
  }
  function action(name, el, h) {
    if (!name || !name.startsWith('shp')) return false;
    const k = String(el.dataset.k || '');
    switch (name) {
      case 'shpBuild': void build(h); return true;
      case 'shpTake': void paste(h); return true;
      case 'shpTakeIn': void take(h, U.text); return true;
      case 'shpTab': U.msg = null; h.closeStudio(); h.open(); return true;
      case 'shpPut': if (!h.blocked()) put(h); return true;
      case 'shpStudio': { const c = picked(h); if (c) { S.msg = null; h.openStudio(c.id, c.k || ''); } return true; }      // what was said may not hold after a change there
      case 'shpRetry': S.fit = null; h.render(); return true;
      case 'shpMake': if (HEX8.test(k)) void make(h, k); return true;
      case 'shpCopy': { const m = S.made.get(k); if (m?.code) void copy(h, m.code); return true; }
      default: return false;
    }
  }
  function change(el, h) {
    if (el?.id === 'shp-car') { S.car = String(el.value || ''); S.msg = null; h.render(); return true; }
    if (el?.id === 'shp-file') { const f = el.files?.[0]; el.value = ''; if (f && share) void (share.pic && /^image\//.test(String(f.type || '')) ? share.pic(h, f) : share.read(h, f)); return true; }
    return false;
  }
  window.ShareParts = Object.freeze({takes, read, holds, card, item, fileBtn, own, action, change, studio, input, _state:S, _studio:U});
})();
