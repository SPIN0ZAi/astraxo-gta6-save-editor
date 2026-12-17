'use strict';
// 2026-12-16 Testing (the owner: "you can build it for everyone, but just do a tab or like a section. Like this is testing,
// testing section. People can test, but very organized, very nice, very clean."). Big new things no other editor has, for
// PS5 story saves: the editor makes a save, the user uploads it to the PS5 and tells us if it worked.
//   Play any mission again  1 which mission  2 what comes with you  3 which save gets it  4 check   -> done
//   New Game Plus           1 what comes with you  2 which save gets it  3 check                 -> done
//   Game modes              1 pick a mode  2 which save gets it  3 check                         -> done
// "Your tests" lists what this user made here, with Did it work on your PS5? (kept in this browser; host.report sends it).
//
// This file draws and decides; app.js hands in its window (testingHost, ui/README.md): load / plan / make (the engine's
// /api/testing, /api/testing_plan, /api/testing_make), job, when, day, err, isOpen, toUpload, report, blocked, noSaves, render,
// paint, t, tv, esc, icon. The engine sends codes and numbers; the words are in ui/testing.locales.js.
// Every choice lives in S, nothing in the page: a redraw (morph) at any time draws the same step, the same choices, and the
// elements keep their ids, so focus and scroll stay. A new step moves the focus to its title once (after()).
// All text from the engine or a save goes through esc().
(() => {
  const FEATS = [['replay','tsReplay','tsReplayD'], ['ngplus','tsNgplus','tsNgplusD'], ['mode','tsModes','tsModesD']];
  const STEPS = {replay:['point','carry','into','check'], ngplus:['carry','into','check'], mode:['mode','into','check']};
  const TITLE = {point:'tsPointT', carry:'tsCarryT', into:'tsIntoT', mode:'tsModeT', check:'tsCheckT'};
  const HINT = {point:'tsPointD', into:'tsIntoD', mode:'tsModeD', check:'tsCheckD'};
  const CARRY = ['money','cars','guns','clothes','skills','tattoos'];
  const CARRY_IC = {money:'money', cars:'car', guns:'weapon', clothes:'jacket', skills:'bolt', tattoos:'sparkle'};
  const KEEP = 'axo.testing.answers';
  const fresh = () => ({feature:'', away:'', step:0, point:'', mode:'', into:'', sure:'', ask:'', carry:null, q:'', chapter:0,
    plan:null, planKey:'', planning:false, planErr:null, making:false, job:null, made:false, makeErr:null, focus:''});
  const S = {data:null, loading:false, more:false, error:null, answers:readAnswers(), ...fresh()};
  function readAnswers() { try { return JSON.parse(localStorage.getItem(KEEP) || '{}') || {}; } catch { return {}; } }
  function keepAnswers() { try { localStorage.setItem(KEEP, JSON.stringify(S.answers)); } catch { /* storage may be off: the answer still went to report() */ } }
  function reset() { Object.assign(S, {data:null, loading:false, more:false, error:null}, fresh()); }

  // ---- what the engine sent ----------------------------------------------------------------------------------------------
  const D = () => S.data || {};
  const points = () => (D().points || []).slice().sort((a, b)=>a.chapter - b.chapter || a.n - b.n);
  const pointOf = id => points().find(p=>p.id === id) || null;
  const modeOf = id => (D().modes || []).find(m=>m.id === id) || null;
  const mains = () => D().mains || [];
  const mainSave = () => mains().find(m=>m.main) || null;
  const saveOf = slot => mains().find(m=>m.slot === slot) || null;
  const carryList = () => CARRY.map(id=>(D().carry || []).find(c=>c.id === id)).filter(Boolean);
  const chapters = () => [...new Set(points().map(p=>p.chapter))].sort((a, b)=>a - b);
  function carryOn() {   // all that can come is on until he turns a tile off
    if (!S.carry) S.carry = Object.fromEntries(carryList().filter(c=>c.can).map(c=>[c.id, true]));
    return S.carry;
  }
  const steps = () => STEPS[S.feature] || [];
  const stepId = () => steps()[S.step] || '';
  const req = () => ({feature:S.feature, point:S.feature === 'replay' ? S.point : '', mode:S.feature === 'mode' ? S.mode : '', source:mainSave()?.slot || '', into:S.into,
    carry:S.feature === 'mode' ? {} : Object.fromEntries(Object.entries(carryOn()).filter(([, on])=>on))});
  const isMain = slot => !!saveOf(slot)?.main;
  function ready(id) {   // may Next leave this step?
    if (id === 'point') return !!pointOf(S.point)?.ready;
    if (id === 'mode') return !!modeOf(S.mode);
    if (id === 'carry') return S.feature !== 'ngplus' || !!D().start;
    if (id === 'into') { const s = saveOf(S.into); return !!s && !s.locked && (!s.main || S.sure === s.slot); }
    return false;
  }
  const word = (h, key, fallback) => { const v = h.t(key); return typeof v === 'string' && v ? v : fallback; };
  const why = (h, id) => word(h, 'tsWhy_' + id, h.t('tsWhy_unknown'));
  const pct = n => typeof n === 'number' && Number.isFinite(n) ? `${Math.round(Math.min(100, Math.max(0, n)) * 10) / 10}%` : '';
  const chip = h => `<em class="ts-chip">${h.esc(h.t('tsChip'))}</em>`;
  // engine errors in plain words: what happened, nothing changed; the engine's detail small under it
  function errBox(h, e, key, retry) {
    if (!e) return '';
    const plain = word(h, 'tsErr_' + e.error, h.err(e.error) || h.t(key)), detail = e.detail && e.detail !== e.error ? `<small>${h.esc(e.detail)}</small>` : '';
    return `<div class="ts-err" role="alert">${h.icon('alert')}<div><strong>${h.esc(plain)}</strong>${detail}</div>${retry ? `<button type="button" class="ts-btn" data-action="${retry}" ${h.blocked() ? 'disabled' : ''}>${h.icon('refresh')}<span>${h.esc(h.t('tsRetry'))}</span></button>` : ''}</div>`;
  }
  // ---- the engine's codes and numbers in words (engine/timemachine.py, gamemodes.py, testpage.py) ----------------------------
  const num = n => Number(n || 0).toLocaleString('en-US');
  const step = (h, id) => word(h, 'tsChip_' + id, '');      // one change of a game mode
  const part = (h, id) => word(h, 'tsCarry_' + id, id);     // money, cars, ...
  const amount = (id, n) => id === 'money' ? '$' + num(n) : id === 'skills' ? pct(n) : num(n);
  const bringText = (h, x) => step(h, x.id) || (x.id === 'skills' ? h.tv('tsSkillBars', {n:num(x.n)}) : `${part(h, x.id)} · ${x.of ? h.tv('tsOfN', {n:num(x.n), all:num(x.of)}) : amount(x.id, x.n)}`);
  function stayText(h, x) {
    const failed = /^(\w+)_failed$/.exec(x.id);
    return step(h, x.id) ? h.tv('tsS_step', {what:step(h, x.id)}) : failed ? h.tv('tsS_failed', {what:part(h, failed[1])}) : word(h, 'tsS_' + x.id, '') ? h.tv('tsS_' + x.id, {n:num(x.n)}) : x.id;
  }
  // what to know: the engine's codes, how far before the mission it starts, whose save the story is; always: the replaced
  // save is kept first (app.py safe_backup), and nothing here is proven on a PS5 yet
  function warnList(h, p) {
    const at = p.point || {};
    return [...(p.warnings || []).map(c=>word(h, 'tsW_' + c, c)), at.before > 0 ? h.tv('tsW_before', {n:at.before}) : '', at.who ? h.tv('tsW_shared', {name:at.who}) : '',
      h.tv('tsW_kept', {page:h.t('cmName'), tab:h.t('ssTab')}), h.t('tsW_unproven')].filter(Boolean);
  }
  const testName = (h, x) => x.feature === 'replay' ? x.title || x.name || '' : x.feature === 'mode' ? word(h, 'tsMode_' + x.mode, x.name || '') : h.t('tsNgplus');
  const asErr = e => ({error:e?.error || e?.code || 'request_failed', detail:e?.detail || (e instanceof Error ? e.message : '')});

  // ---- the side card ----------------------------------------------------------------------------------------------------
  const FLASK = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path class="ts-fl-glass" d="M9.2 3h5.6M10 3v5.6L5 17.4A2.4 2.4 0 0 0 7.1 21h9.8a2.4 2.4 0 0 0 2.1-3.6L14 8.6V3"/><path class="ts-fl-liquid" d="M7.4 14.6h9.2l1.6 2.9a1.6 1.6 0 0 1-1.4 2.4H7.2a1.6 1.6 0 0 1-1.4-2.4z"/><circle class="ts-fl-b a" cx="10.6" cy="16.8" r=".9"/><circle class="ts-fl-b b" cx="13.4" cy="15.9" r=".6"/><circle class="ts-fl-b c" cx="12.4" cy="12.2" r=".55"/></svg>';
  function card(h, on, off) {
    const open = (D().tests || []).filter(x=>(S.answers[x.id] ?? x.answer) == null).length;
    return `<button type="button" class="ts-card ${on ? 'active' : ''}" id="nav-testing" data-action="openView" data-view="testing" ${off ? 'disabled' : ''}><span class="ts-shine" aria-hidden="true"></span><span class="ts-logo">${FLASK}</span><span class="ts-text"><b>${h.esc(h.t('tsName'))}</b><i>${h.esc(h.t('tsTag'))}</i></span>${open ? `<span class="ts-badge" aria-label="${h.esc(h.tv('tsOpenN', {n:open}))}">${open}</span>` : ''}</button>`;
  }

  // ---- loading ----------------------------------------------------------------------------------------------------------
  function open(h) { if (!S.loading && !S.more && (!S.data || !S.feature)) void load(h); }   // the start page reads again (new saves, new tests); a step keeps what it has
  async function load(h) {
    S.loading = !S.data; S.more = true; S.error = null; h.render();
    // the engine reads the saves on this PC beside the page, a few seconds per call, and says what is left: the page is ready
    // after the first answer and asks again while it is open, until nothing is left or a call brings nothing new
    for (let left = Infinity, n = 0; n < 200; n++) {
      try { const r = await h.load(); if (r && r.ok === false) S.error = asErr(r); else S.data = r || {}; }
      catch (e) { S.error = asErr(e); }
      const d = D(), now = Number(d.reading) || 0;
      S.more = !S.error && h.isOpen() && !S.making && (d.listing === true || (now > 0 && now < left));
      left = now || Infinity; S.loading = false; h.render();
      if (!S.more) return;
    }
    S.more = false;
  }
  async function plan(h) {
    const want = JSON.stringify(req());
    if (S.planning || (S.planKey === want && (S.plan || S.planErr))) return;
    Object.assign(S, {planning:true, planKey:want, plan:null, planErr:null}); h.render();
    try { const r = await h.plan(JSON.parse(want)); if (S.planKey !== want) return; if (r && r.ok !== false) S.plan = r; else S.planErr = asErr(r); }
    catch (e) { if (S.planKey === want) S.planErr = asErr(e); }
    S.planning = false; h.render();
  }
  async function make(h) {
    if (S.making || !S.plan || h.blocked()) return;
    const body = {...JSON.parse(S.planKey), key:S.plan.key};      // the engine makes exactly the save it checked
    Object.assign(S, {making:true, makeErr:null, focus:'title'}); h.render();
    try { const r = await h.make(body); if (r?.job != null) { S.job = r.job; h.render(); return; } if (r && r.ok !== false) done(); else fail(r); }
    catch (e) { fail(e); }
    h.render();
  }
  function done() { Object.assign(S, {making:false, job:null, made:true, data:null, focus:'title'}); }   // Your tests has one more: read again on the way back
  function fail(e) { Object.assign(S, {making:false, job:null, makeErr:asErr(e), focus:'title'}); }
  // the save is made by a job of the editor, like every Prepare: app.js shows its steps while it runs; when it has ended and
  // this page is drawn again, it says done, or what went wrong. A state from before that job says nothing yet
  function follow(h) {
    const j = S.making && S.job != null ? h.job() : null;
    if (!j || Number(j.id) < Number(S.job) || (String(j.id) === String(S.job) && j.status === 'running')) return;
    if (String(j.id) !== String(S.job)) Object.assign(S, fresh(), {data:null});       // another job since: start again
    else if (j.status === 'done') done();
    else fail({error:j.error?.code || 'cancelled', detail:j.error?.detail || ''});
  }

  // ---- the start page -----------------------------------------------------------------------------------------------------
  // one picture per feature, drawn here (no game pictures, no logos): a story line that loops back; a road that starts again
  // with what you keep; dials that change the game
  const ART = {
    replay:`<svg class="ts-art" viewBox="0 0 220 120" aria-hidden="true" focusable="false"><defs><linearGradient id="ts-g-replay" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5FF5E0"/><stop offset="1" stop-color="#A78BFA"/></linearGradient></defs>
      <path class="ts-a-path" d="M22 92 C60 92 62 40 104 40 S150 86 198 64"/><g class="ts-a-stops"><circle cx="22" cy="92" r="5"/><circle cx="62" cy="64" r="5"/><circle cx="150" cy="66" r="5"/><circle cx="198" cy="64" r="5"/></g>
      <circle class="ts-a-ring" cx="104" cy="40" r="22" stroke="url(#ts-g-replay)"/><path class="ts-a-loop ts-a-spin" d="M118 24 A22 22 0 1 0 126 40" stroke="url(#ts-g-replay)"/><path class="ts-a-tip ts-a-spin" d="M120 17l7 8-10 2z"/><path class="ts-a-play" d="M98 31v18l15-9z"/></svg>`,
    ngplus:`<svg class="ts-art" viewBox="0 0 220 120" aria-hidden="true" focusable="false"><defs><linearGradient id="ts-g-ngplus" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#5FF5E0"/><stop offset="1" stop-color="#C084FC"/></linearGradient></defs>
      <path class="ts-a-road" d="M18 96 H150 A26 26 0 0 0 150 44 H70" stroke="url(#ts-g-ngplus)"/><path class="ts-a-tip" d="M74 36l-10 8 10 8z"/>
      <g class="ts-a-keep"><rect x="34" y="70" width="22" height="14" rx="4"/><rect x="64" y="70" width="22" height="14" rx="4"/><rect x="94" y="70" width="22" height="14" rx="4"/><rect x="124" y="70" width="22" height="14" rx="4"/></g>
      <g class="ts-a-plus"><circle cx="188" cy="34" r="17"/><path d="M188 25v18M179 34h18"/></g></svg>`,
    mode:`<svg class="ts-art" viewBox="0 0 220 120" aria-hidden="true" focusable="false"><defs><linearGradient id="ts-g-mode" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#5FF5E0"/><stop offset="1" stop-color="#E879F9"/></linearGradient></defs>
      <g class="ts-a-rails"><path d="M30 32H130M30 60H130M30 88H130"/></g><g class="ts-a-knobs"><circle cx="96" cy="32" r="8"/><circle cx="54" cy="60" r="8"/><circle cx="114" cy="88" r="8"/></g>
      <circle class="ts-a-dial" cx="176" cy="60" r="28" stroke="url(#ts-g-mode)"/><path class="ts-a-needle" d="M176 60l14-16"/><circle class="ts-a-hub" cx="176" cy="60" r="4.5"/></svg>`
  };
  function home(h) {
    const none = !S.loading && !S.error && S.data && !mains().length, off = h.blocked() || S.loading || !!S.error || none;
    const how = `<ol class="ts-how" aria-label="${h.esc(h.t('tsHowL'))}">${['tsHow1','tsHow2','tsHow3'].map((k, i)=>`<li><span aria-hidden="true">${i + 1}</span>${h.esc(h.t(k))}</li>`).join('')}</ol>`;
    const feat = ([id, name, line], i) => `<article class="ts-feat ts-f-${id}" style="--i:${i}" aria-labelledby="ts-fn-${id}"><div class="ts-feat-art">${ART[id]}</div><div class="ts-feat-t">${chip(h)}<h2 id="ts-fn-${id}">${h.esc(h.t(name))}</h2><p>${h.esc(h.t(line))}</p></div><button type="button" class="ts-go" id="ts-go-${id}" data-action="tsOpen" data-k="${id}" aria-describedby="ts-fn-${id}" ${off ? 'disabled' : ''}><span>${h.esc(h.t('tsStart'))}</span><span class="ts-go-arr" aria-hidden="true">→</span></button></article>`;
    const state = S.error ? errBox(h, S.error, 'tsErrLoad', 'tsReload') : none ? h.noSaves() : '';
    return `<div class="ts-home">${how}${state}<div class="ts-feats">${FEATS.map(feat).join('')}</div>${tests(h)}</div>`;
  }
  const featName = (h, id) => h.t((FEATS.find(f=>f[0] === id) || FEATS[0])[1]);
  function tests(h) {
    const list = D().tests || [];
    const ans = x => S.answers[x.id] !== undefined ? S.answers[x.id] : x.answer ?? null;
    const opt = (x, v, key) => `<button type="button" class="ts-ans ts-ans-${v || 'wait'}${ans(x) === v ? ' on' : ''}" id="ts-a-${h.esc(x.id)}-${v || 'wait'}" data-action="tsAnswer" data-id="${h.esc(x.id)}" data-v="${v || ''}" aria-pressed="${ans(x) === v}">${h.icon(v === 'yes' ? 'check' : v === 'no' ? 'x' : 'clock')}<span>${h.esc(h.t(key))}</span></button>`;
    const row = x => `<li class="ts-test" id="ts-t-${h.esc(x.id)}"><div class="ts-test-t"><b>${h.esc(testName(h, x))}</b><small>${h.esc([x.feature === 'ngplus' ? '' : featName(h, x.feature), h.day(x.when)].filter(Boolean).join(' · '))}</small></div><div class="ts-test-q" role="group" aria-label="${h.esc(h.t('tsAsk') + ' ' + testName(h, x))}"><span class="ts-test-ask">${h.esc(h.t('tsAsk'))}</span><div class="ts-ans-row">${opt(x, 'yes', 'tsYes')}${opt(x, 'no', 'tsNo')}${opt(x, null, 'tsNotYet')}</div></div></li>`;
    const body = S.loading && !S.data ? `<p class="ts-quiet" role="status">${h.esc(h.t('tsLoading'))}</p>` : list.length ? `<ul class="ts-tests">${list.map(row).join('')}</ul>` : `<p class="ts-quiet">${h.esc(h.t('tsYoursNone'))}</p>`;
    return `<section class="ts-yours" aria-labelledby="ts-yours-h"><h2 id="ts-yours-h">${h.icon('list')}<span>${h.esc(h.t('tsYours'))}</span>${list.length ? `<em>${list.length}</em>` : ''}</h2>${body}</section>`;
  }

  // ---- one step -----------------------------------------------------------------------------------------------------------
  const reading = h => S.more ? `<p class="ts-note" role="status">${spinner()}<span>${h.esc(D().reading > 0 ? h.tv('tsReading', {n:D().reading}) : h.t('tsLoading'))}</span></p>` : '';
  // how many missions can start now, and where a start for the others comes from: the saves other users shared
  function readyLine(h) {
    const all = points(), n = all.filter(p=>p.ready).length;
    return `<div class="ts-ready"><b>${h.esc(h.tv('tsReadyN', {n, all:all.length}))}</b>${n < all.length && !S.more ? `<span>${h.esc(h.tv('tsMore', {page:h.t('cmName')}))}</span><button type="button" class="ts-btn" id="ts-more" data-action="openView" data-view="community">${h.esc(h.t('cmName'))}</button>` : ''}</div>`;
  }
  function stepPoint(h) {
    const all = points(), q = S.q.trim().toLowerCase(), chs = chapters();
    if (!S.chapter) S.chapter = pointOf(S.point)?.chapter || chs[0] || 1;
    const seg = `<div class="ts-seg" role="group" aria-label="${h.esc(h.t('tsChapters'))}">${chs.map(c=>`<button type="button" class="ts-seg-b${!q && c === S.chapter ? ' on' : ''}" id="ts-ch-${c}" data-action="tsChapter" data-n="${c}" aria-pressed="${!q && c === S.chapter}"><small>${h.esc(h.t('tsChapterS'))}</small><b>${c}</b></button>`).join('')}</div>`;
    const search = `<div class="ts-search">${h.icon('list')}<label class="ts-sr" for="ts-q">${h.esc(h.t('tsSearch'))}</label><input id="ts-q" type="search" autocomplete="off" spellcheck="false" placeholder="${h.esc(h.t('tsSearch'))}" value="${h.esc(S.q)}"></div>`;
    return `${seg}${search}${reading(h)}${readyLine(h)}<div id="ts-list" class="ts-list-box">${pointList(h, all, q)}</div>`;
  }
  function pointList(h, all, q) {
    const shown = q ? all.filter(p=>String(p.title || '').toLowerCase().includes(q)) : all.filter(p=>p.chapter === S.chapter);
    if (!shown.length) return `<p class="ts-quiet" role="status">${h.esc(h.t('tsNoHit'))}</p>`;
    const row = p => {
      const on = S.point === p.id, tag = !p.ready ? `<span class="ts-tag lock">${h.icon('lock')}<span>${h.esc(why(h, p.why))}</span></span>` : `<span class="ts-tag ${p.kind === 'own' ? 'own' : 'ready'}">${h.esc(h.t(p.kind === 'own' ? 'tsOwn' : 'tsReady'))}</span>`;
      const sub = [q ? h.tv('tsChapter', {n:p.chapter}) : '', p.ready ? (p.before > 0 ? h.tv('tsBefore', {n:p.before}) : h.t('tsRight')) : '', p.ready ? p.who || p.from : '', p.ready ? pct(p.pct) : ''].filter(Boolean).join(' · ');
      return `<li class="ts-stop${on ? ' on' : ''}${p.ready ? '' : ' off'}"><button type="button" class="ts-stop-b" id="ts-p-${h.esc(p.id)}" data-action="tsPoint" data-id="${h.esc(p.id)}" aria-pressed="${on}" ${p.ready ? '' : 'disabled'}><span class="ts-dot" aria-hidden="true">${on ? h.icon('check') : ''}</span><span class="ts-stop-t"><b>${h.esc(p.title)}</b>${sub ? `<small>${h.esc(sub)}</small>` : ''}</span>${tag}</button></li>`;
    };
    return `<ol class="ts-line" aria-label="${h.esc(q ? h.t('tsSearch') : h.tv('tsChapter', {n:S.chapter}))}">${shown.map(row).join('')}</ol>`;
  }
  function stepCarry(h) {
    const list = carryList(), on = carryOn(), can = list.filter(c=>c.can), all = can.length > 0 && can.every(c=>on[c.id]);
    const start = S.feature !== 'ngplus' ? '' : D().start ? `<p class="ts-note">${h.icon('back')}<span>${h.esc(h.tv('tsStartsAt', {title:D().start.title || ''}))}</span></p>` : reading(h) || `<p class="ts-note warn" id="ts-ng-how">${h.icon('info')}<span>${h.esc(h.t('tsNgHow'))}</span></p>`;
    const master = `<button type="button" class="ts-master${all ? ' on' : ''}" id="ts-all" data-action="tsAll" aria-pressed="${all}" ${can.length ? '' : 'disabled'}><span class="ts-knob" aria-hidden="true"><i></i></span><span>${h.esc(h.t('tsAll'))}</span></button>`;
    const tile = c => {
      const lit = c.can && !!on[c.id];
      return `<button type="button" class="ts-tile${lit ? ' on' : ''}${c.can ? '' : ' off'}" id="ts-c-${c.id}" data-action="tsCarry" data-id="${c.id}" aria-pressed="${lit}" ${c.can ? '' : 'disabled'}><span class="ts-tile-ic" aria-hidden="true">${h.icon(CARRY_IC[c.id] || 'check')}</span><span class="ts-tile-t"><b>${h.esc(h.t('tsCarry_' + c.id))}</b><small>${h.esc(!c.can ? why(h, c.why) : c.count == null ? '…' : amount(c.id, c.count))}</small></span><span class="ts-knob" aria-hidden="true"><i></i></span></button>`;
    };
    return `${start}${master}<div class="ts-tiles">${list.map(tile).join('')}</div>`;
  }
  function stepMode(h) {
    const card = m => {
      const on = S.mode === m.id, chips = (m.chips || []).map(c=>step(h, c) || c);
      return `<button type="button" class="ts-mode${on ? ' on' : ''}" id="ts-m-${h.esc(m.id)}" data-action="tsMode" data-id="${h.esc(m.id)}" aria-pressed="${on}"><span class="ts-mode-ic" aria-hidden="true">${h.icon(m.icon || 'sparkle')}</span><span class="ts-mode-t"><b>${h.esc(word(h, 'tsMode_' + m.id, m.id))}</b><small>${h.esc(word(h, 'tsModeD_' + m.id, ''))}</small></span>${chips.length ? `<span class="ts-mode-chips">${chips.map(c=>`<span>${h.esc(c)}</span>`).join('')}</span>` : ''}<span class="ts-tick" aria-hidden="true">${h.icon('check')}</span></button>`;
    };
    return `<div class="ts-modes">${(D().modes || []).map(card).join('')}</div>`;
  }
  function stepInto(h) {
    if (!mains().length) return h.noSaves();
    const card = s => {
      const on = S.into === s.slot;
      return `<button type="button" class="ts-save${on ? ' on' : ''}${s.main ? ' main' : ''}" id="ts-s-${h.esc(s.slot)}" data-action="tsInto" data-id="${h.esc(s.slot)}" aria-pressed="${on}" ${s.locked ? 'disabled' : ''}><span class="ts-save-ic" aria-hidden="true">${h.icon(s.locked ? 'lock' : 'save')}</span><span class="ts-save-t"><b>${h.esc(s.name)}</b><small>${h.esc([h.when(s.when), s.auto ? h.t('autoWarnTitle') : '', s.locked ? h.t('tsInUse') : ''].filter(Boolean).join(' · '))}</small>${s.main ? `<span class="ts-tag main">${h.icon('star')}<span>${h.esc(h.t('tsMain'))}</span></span>` : ''}</span>${pct(s.pct) ? `<span class="ts-pct">${h.esc(pct(s.pct))}</span>` : ''}<span class="ts-tick" aria-hidden="true">${h.icon('check')}</span></button>`;
    };
    const ask = S.ask && S.ask === S.into && isMain(S.into) && S.sure !== S.into
      ? `<div class="ts-ask" id="ts-ask" role="group" aria-labelledby="ts-ask-h">${h.icon('alert')}<div><strong id="ts-ask-h">${h.esc(h.t('tsSure'))}</strong><small>${h.esc(h.t('tsSureD'))}</small></div><div class="ts-ask-do"><button type="button" class="ts-btn warn" id="ts-sure-yes" data-action="tsSure">${h.esc(h.t('tsSureYes'))}</button><button type="button" class="ts-btn" id="ts-sure-no" data-action="tsNotSure">${h.esc(h.t('tsSureNo'))}</button></div></div>`
      : S.sure && S.sure === S.into ? `<p class="ts-note warn">${h.icon('alert')}<span>${h.esc(h.t('tsSureOk'))}</span></p>` : '';
    return `<div class="ts-saves">${mains().map(card).join('')}</div>${ask}`;
  }
  function fromText(h) {
    if (S.feature === 'replay') { const p = pointOf(S.point); return p ? `${h.tv('tsChapter', {n:p.chapter})} · ${p.title}` : ''; }
    if (S.feature === 'mode') { const m = modeOf(S.mode); return m ? word(h, 'tsMode_' + m.id, m.id) : ''; }
    return h.tv('tsStartsAt', {title:D().start?.title || ''});
  }
  function stepCheck(h) {
    const to = saveOf(S.into);
    const path = `<div class="ts-path"><div class="ts-end"><small>${h.esc(h.t('tsFrom'))}</small><b>${h.esc(fromText(h))}</b></div><span class="ts-arrow" aria-hidden="true">${h.icon('chevron')}</span><div class="ts-end to"><small>${h.esc(h.t('tsTo'))}</small><b>${h.esc(to?.name || '')}</b>${to?.main ? `<span class="ts-tag main">${h.icon('star')}<span>${h.esc(h.t('tsMain'))}</span></span>` : ''}</div></div>`;
    if (S.planning || (!S.plan && !S.planErr)) return `${path}<div class="ts-calm" role="status">${spinner()}<span>${h.esc(h.t('tsPlanning'))}</span></div>`;
    if (S.planErr) return path + errBox(h, S.planErr, 'tsErrPlan', 'tsReplan');
    const p = S.plan, li = (ic, text, sub) => `<li>${h.icon(ic)}<span>${h.esc(text)}${sub ? `<small>${h.esc(sub)}</small>` : ''}</span></li>`;
    const mode = S.feature === 'mode', off = mode ? [] : carryList().filter(c=>c.can && !carryOn()[c.id]);
    const brings = (p.brings || []).map(x=>li('check', bringText(h, x))).join('');
    const stays = [...off.map(c=>li('x', part(h, c.id), h.t('tsWhy_off'))), ...(p.stays || []).map(x=>li('x', stayText(h, x))), ...(p.already || []).map(x=>li('check', h.tv('tsS_already', {what:step(h, x.id)}))), li(mode ? 'check' : 'back', h.t(mode ? 'tsS_story' : 'tsS_later'))].join('');
    const know = warnList(h, p), warns = know.length ? `<div class="ts-warns" role="note"><strong>${h.icon('info')}<span>${h.esc(h.t('tsWarn'))}</span></strong><ul>${know.map(w=>`<li>${h.esc(w)}</li>`).join('')}</ul></div>` : '';
    return `${path}<div class="ts-lists">${brings ? `<section class="ts-col good" aria-labelledby="ts-bring-h"><h3 id="ts-bring-h">${h.esc(h.t(mode ? 'tsChanges' : 'tsBrings'))}</h3><ul>${brings}</ul></section>` : ''}${stays ? `<section class="ts-col stay" aria-labelledby="ts-stay-h"><h3 id="ts-stay-h">${h.esc(h.t(mode ? 'tsSame' : 'tsStays'))}</h3><ul>${stays}</ul></section>` : ''}</div>${warns}${errBox(h, S.makeErr, 'tsErrMake', '')}`;
  }
  const spinner = () => '<span class="ts-spin" aria-hidden="true"><i></i><i></i><i></i></span>';

  function flow(h) {
    const list = steps(), id = stepId(), name = featName(h, S.feature), n = list.length;
    const dots = `<ol class="ts-dots" aria-label="${h.esc(h.tv('tsStepOf', {n:S.step + 1, all:n}))}">${list.map((s, i)=>`<li class="${i < S.step || S.made ? 'done' : i === S.step && !S.made ? 'now' : ''}" aria-current="${i === S.step && !S.made ? 'step' : 'false'}"><span class="ts-sr">${h.esc(h.t(TITLE[s]))}</span></li>`).join('')}</ol>`;
    const busy = S.making;
    const top = `<div class="ts-top"><button type="button" class="ts-back" id="ts-home" data-action="tsHome" aria-label="${h.esc(h.t('tsBackHome'))}" ${busy ? 'disabled' : ''}>${h.icon('back')}</button><div class="ts-top-t"><small>${chip(h)}</small><b>${h.esc(name)}</b></div>${dots}</div>`;
    if (S.making) return `${top}<section class="ts-step ts-state" aria-labelledby="screen-title"><div class="ts-calm big" role="status" aria-live="polite">${spinner()}<h1 id="screen-title" tabindex="-1">${h.esc(h.t('tsMaking'))}</h1><p>${h.esc(h.t('tsMakingD'))}</p></div></section>`;
    if (S.made) return `${top}<section class="ts-step ts-state" aria-labelledby="screen-title"><div class="ts-done" role="status"><span class="ts-done-ic" aria-hidden="true">${h.icon('check')}</span><h1 id="screen-title" tabindex="-1">${h.esc(h.t('tsDoneT'))}</h1><p>${h.esc(h.t('tsDoneD'))}</p><div class="ts-done-do"><button type="button" class="ts-btn primary" id="ts-upload" data-action="tsUpload" ${h.blocked() ? 'disabled' : ''}>${h.icon('upload')}<span>${h.esc(h.t('tsToUpload'))}</span></button><button type="button" class="ts-btn" id="ts-done-home" data-action="tsHome">${h.esc(h.t('tsBackHome'))}</button></div></div></section>`;
    const body = id === 'point' ? stepPoint(h) : id === 'carry' ? stepCarry(h) : id === 'mode' ? stepMode(h) : id === 'into' ? stepInto(h) : stepCheck(h);
    const hint = id === 'carry' ? h.tv('tsCarryD', {name:mainSave()?.name || ''}) : h.t(HINT[id]) || '';
    const last = id === 'check', can = last ? !!S.plan && !S.planning && !h.blocked() : ready(id);
    const next = last ? `<button type="button" class="ts-btn primary big" id="ts-next" data-action="tsMake" ${can ? '' : 'disabled'}>${h.icon('sparkle')}<span>${h.esc(h.t('tsMake'))}</span></button>`
      : `<button type="button" class="ts-btn primary big" id="ts-next" data-action="tsNext" ${can ? '' : 'disabled'}><span>${h.esc(h.t('tsNext'))}</span><span aria-hidden="true">→</span></button>`;
    const bar = `<div class="ts-bar"><button type="button" class="ts-btn big" id="ts-prev" data-action="tsPrev">${h.icon('back')}<span>${h.esc(h.t('tsBack'))}</span></button><span class="ts-bar-n" aria-hidden="true">${S.step + 1} / ${n}</span>${next}</div>`;
    return `${top}<section class="ts-step ts-s-${id}" aria-labelledby="screen-title"><header class="ts-step-h"><h1 id="screen-title" tabindex="-1">${h.esc(h.t(TITLE[id]))}</h1>${hint ? `<p>${h.esc(hint)}</p>` : ''}</header>${body}</section>${bar}`;
  }

  // ---- the page ----------------------------------------------------------------------------------------------------------
  function page(h) {
    follow(h);
    if (S.feature) return `<div class="card-body ts-page ts-in" id="ts-page" data-step="${h.esc(S.made ? 'done' : S.making ? 'making' : stepId())}">${flow(h)}</div>`;
    const head = `<header class="card-head ts-head"><div class="eyebrow ts-eyebrow">${FLASK}<span>${h.esc(h.t('tsTag'))}</span></div><h1 id="screen-title" tabindex="-1">${h.esc(h.t('tsTitle'))}</h1><p>${h.esc(h.t('tsIntro'))}</p></header>`;
    return `${head}<div class="card-body ts-page" id="ts-page" data-step="home"><div class="actions toolbar">${`<button type="button" class="btn ghost back-btn" data-action="closeView">${h.esc(h.t('toolBack'))}</button>`}</div>${home(h)}</div>`;
  }
  // after a redraw: a new step (or the start page) gets the focus on its title once, at the top of the page
  function after(h) {
    if (!S.focus) return;
    const f = S.focus; S.focus = '';
    const el = h.find(f === 'title' ? '#screen-title' : '#' + f);
    el?.focus?.({preventScroll:f === 'title'});
    if (f === 'title') h.find('#ts-page')?.scrollIntoView?.({block:'start', behavior:h.calm() ? 'auto' : 'smooth'});
  }

  // ---- clicks and typing --------------------------------------------------------------------------------------------------
  function go(h, step) { Object.assign(S, {step, focus:'title'}); if (stepId() === 'check') void plan(h); h.render(); }
  function action(a, el, h) {
    const id = el?.dataset?.id;
    // Start: the same feature again finds its choices as they were (unless its save was made)
    if (a === 'tsOpen') { if (h.blocked() || !S.data) return true; const k = el.dataset.k; if (S.away !== k || S.made) Object.assign(S, fresh(), {feature:k}); else Object.assign(S, {feature:k, away:''}); S.focus = 'title'; if (stepId() === 'check') void plan(h); h.render(); return true; }
    if (a === 'tsHome') { if (S.making) return true; const k = S.feature; Object.assign(S, S.made ? fresh() : {feature:'', away:k}, {focus:'ts-go-' + k}); if (!S.data) void load(h); else h.render(); return true; }   // the choices stay for the next Start, unless the save was made
    if (a === 'tsReload') { void load(h); return true; }
    if (a === 'tsPrev') { if (S.step > 0) go(h, S.step - 1); else action('tsHome', el, h); return true; }
    if (a === 'tsNext') { if (ready(stepId()) && S.step < steps().length - 1) go(h, S.step + 1); return true; }
    if (a === 'tsChapter') { S.chapter = Number(el.dataset.n) || 1; S.q = ''; h.render(); return true; }
    if (a === 'tsPoint') { if (pointOf(id)?.ready) S.point = id; h.render(); return true; }
    if (a === 'tsAll') { const on = carryOn(), can = carryList().filter(c=>c.can), all = can.every(c=>on[c.id]); for (const c of can) on[c.id] = !all; h.render(); return true; }
    if (a === 'tsCarry') { const c = carryList().find(x=>x.id === id), on = carryOn(); if (c?.can) on[id] = !on[id]; h.render(); return true; }
    if (a === 'tsMode') { if (modeOf(id)) S.mode = id; h.render(); return true; }
    if (a === 'tsInto') { const s = saveOf(id); if (!s || s.locked) return true; S.into = id; S.ask = s.main && S.sure !== id ? id : ''; if (S.ask) S.focus = 'ts-sure-no'; h.render(); return true; }
    if (a === 'tsSure') { S.sure = S.into; S.ask = ''; S.focus = 'ts-next'; h.render(); return true; }
    if (a === 'tsNotSure') { S.into = ''; S.ask = ''; S.sure = ''; S.focus = 'ts-s-' + (mains().find(m=>!m.main && !m.locked)?.slot || ''); h.render(); return true; }
    if (a === 'tsReplan') { S.planKey = ''; void plan(h); return true; }
    if (a === 'tsMake') { void make(h); return true; }
    if (a === 'tsUpload') { if (!h.blocked()) h.toUpload(); return true; }
    if (a === 'tsAnswer') { const v = el.dataset.v || null; S.answers[id] = v; keepAnswers(); try { h.report(id, v); } catch { /* the answer is kept here */ } h.render(); return true; }
    return false;
  }
  function input(el, h) {
    if (el.id !== 'ts-q') return false;
    S.q = String(el.value || '').slice(0, 60);
    h.paint('ts-list', pointList(h, points(), S.q.trim().toLowerCase()));
    for (const c of chapters()) { const b = h.find('#ts-ch-' + c); if (b) { const on = !S.q.trim() && c === S.chapter; b.setAttribute('aria-pressed', String(on)); b.classList?.toggle('on', on); } }
    return true;
  }
  // a demo scene: its data and where it stands (ui/mock.js testing scenes)
  function scene(x) { reset(); if (!x) return; Object.assign(S, x, {focus:''}); }
  const state = () => ({feature:S.feature, step:stepId(), point:S.point, mode:S.mode, into:S.into, sure:S.sure, ask:S.ask, carry:{...(S.carry || {})}, q:S.q, chapter:S.chapter, made:S.made, making:S.making, planKey:S.planKey});
  // the engine is working on an answer for this page (building a save takes all of a slow PC): it may be late with its state then
  const busy = () => S.planning || S.loading || S.more || (S.making && S.job == null);
  // the running task is this page's own Make this save: the task screen is shown, no 'a task is still running' line over it
  const mine = () => S.making && S.job != null;
  window.TestingPage = Object.freeze({busy, card, mine, open, page, after, action, input, reset, scene, state, isOpen:()=>!!S.feature});
})();
