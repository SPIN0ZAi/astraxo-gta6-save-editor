'use strict';
// 2026-12-16 Body Editor (Trial, 1.2.7; the owner: "butter smooth dummy that can be customized and can go in save", "better than
// Save Garage's", "a dot on the body so we can see what we are adjusting, something advanced"). A category of its own after
// Characters. Left: the live 3D figure (ui/body3d/stage.js, loaded when the page opens; our own MakeHuman figure, CC0). Right:
// Lucia | Jason, and the tabs Body, Hair, Beard (Jason), Saved.
//
// One truth: the body is Characters' own picks (ui/characters.js, CH.body: its small API) and the hair is the Hair editor's
// basket.hair (through the host); nothing here keeps a copy of them. Prepare changes sends them with the existing code.
// What this page keeps: which tab and groups are open, the stage's switches, Undo / Redo of its own steps, and "My bodies"
// (localStorage, this PC only).
//
// Butter smooth: while a slider is dragged the page is not drawn again; the figure follows every input event (stage.set,
// soft springs in core.js) and the number shows the amount that will be written. On release the thumb glides to that amount
// and only then is it picked (one draw of the page, a morph: scroll, focus and the stage stay).
//
//   window.BodyPage.pane(host)            the category's HTML      .after(root, host)  after each draw: mount and feed the stage
//   .action(action, el, host) -> bool     its bd* buttons          .input / .change(el, host), .key(event, host) -> bool
//   .count(host)  picks for the tile      .reset()                 another save: its own Undo history goes
(() => {
  const HEX8 = /^[0-9a-f]{8}$/, HEX6 = /^#[0-9a-f]{6}$/i, WHO_KEY = ['lucia', 'jason'];   // the stage's pictures name the figure
  const MINE_KEY = 'axo.bodyEditor.mine.v1', MINE_MOST = 40;
  // the body part groups, each with its sliders (the engine's English names), the camera and the slider a click on the figure focuses
  const GROUPS = [
    {id: 'chest', view: 'upper', main: 'Chest: volume', names: ['Chest: volume', 'Chest: lift', 'Chest: height', 'Weight: chest', 'Muscle: chest']},
    {id: 'waist', view: 'waist', main: 'Weight: belly', names: ['Weight: belly', 'Weight: obliques', 'Muscle: belly', 'Muscle: obliques']},
    {id: 'hips', view: 'waist', main: 'Weight: hip', names: ['Weight: hip', 'Weight: butt', 'Butt: shape', 'Hip: height', 'Muscle: hip', 'Muscle: butt']},
    {id: 'legs', view: 'legs', main: 'Weight: thigh', names: ['Weight: thigh', 'Thigh: upper width', 'Weight: calf', 'Muscle: thigh', 'Muscle: calf']},
    {id: 'arms', view: 'arms', main: 'Weight: upper arm', names: ['Weight: shoulder', 'Weight: upper arm', 'Weight: forearm', 'Muscle: shoulder', 'Muscle: upper arm', 'Muscle: biceps', 'Muscle: triceps', 'Muscle: forearm']},
    {id: 'back', view: 'back', main: 'Weight: back', names: ['Weight: back', 'Weight: neck', 'Muscle: back', 'Muscle: neck']},
    {id: 'extra', view: 'upper', main: 'Other: control 2651eb30', names: ['Other: control 2651eb30', 'Other: control 7de8f05d', 'Other: control b0eae798']}
  ];
  // the figure's own regions (data.bodies[who].region) and the group a click on each opens
  const REGION = {back: 'back', belly: 'waist', butt: 'hips', calf: 'legs', chest: 'chest', forearm: 'arms', hip: 'hips', neck: 'back', obliques: 'waist', shoulder: 'arms', thigh: 'legs', 'upper arm': 'arms'};
  const LIKELY = {'2651eb30': 'bdLikely1', '7de8f05d': 'bdLikely2', 'b0eae798': 'bdLikely3'};
  const VIEWS = ['full', 'face', 'upper', 'waist', 'legs', 'arms', 'back'], POSES = ['relaxed', 'strong', 'proud', 'open'];
  const WEIGHTS = ['back', 'belly', 'butt', 'calf', 'chest', 'forearm', 'hip', 'neck', 'obliques', 'shoulder', 'thigh', 'upper arm'].map(p => 'Weight: ' + p);
  const MUSCLES = ['back', 'belly', 'biceps', 'butt', 'calf', 'chest', 'forearm', 'hip', 'neck', 'obliques', 'shoulder', 'thigh', 'triceps', 'upper arm'].map(p => 'Muscle: ' + p);
  // The simple view (the owner, 2026-12-16: "too many customizations at once is too much ... like in advanced, they can press
  // advanced editing"): at most 8 easy sliders with everyday names. Each moves the game's controls of its part together, every
  // part keeping its own difference. Its number is the middle of its ±1 controls (a 0..1 control only follows: it cannot go
  // below 0). dot: the control whose dot on the figure stands for it (none for the whole body).
  const UP = /^Muscle: |^Butt: shape$|^Thigh: upper width$/;                      // the controls that only go up (0..1)
  const E = (key, names, dot) => { const lo = names.some(y => !UP.test(y)) ? -1 : 0; return {key, names, dot, lo, hi: 1, step: lo < 0 ? 0.1 : 0.2, core: lo < 0 ? names.filter(y => !UP.test(y)) : names}; };
  const EASY = [
    [E('weight', WEIGHTS, null), E('muscle', MUSCLES, null), E('chest', ['Chest: volume', 'Weight: chest'], 'Chest: volume'), E('waist', ['Weight: belly', 'Weight: obliques'], 'Weight: belly'),
      E('hips', ['Weight: hip'], 'Weight: hip'), E('butt', ['Weight: butt', 'Butt: shape'], 'Weight: butt'), E('legs', ['Weight: thigh', 'Weight: calf', 'Thigh: upper width'], 'Weight: thigh'),
      E('arms', ['Weight: upper arm', 'Weight: forearm', 'Weight: shoulder'], 'Weight: upper arm')],
    [E('weight', WEIGHTS, null), E('muscle', MUSCLES, null), E('chest', ['Weight: chest', 'Muscle: chest'], 'Weight: chest'), E('belly', ['Weight: belly', 'Weight: obliques'], 'Weight: belly'),
      E('shoulders', ['Weight: shoulder', 'Muscle: shoulder'], 'Weight: shoulder'), E('arms', ['Weight: upper arm', 'Weight: forearm', 'Muscle: biceps', 'Muscle: triceps', 'Muscle: upper arm', 'Muscle: forearm'], 'Weight: upper arm'),
      E('legs', ['Weight: thigh', 'Weight: calf', 'Muscle: thigh', 'Muscle: calf'], 'Weight: thigh'), E('back', ['Weight: back', 'Muscle: back'], 'Weight: back')]
  ];
  const md = (n, key) => EASY[n].find(e => e.key === key) || null;                // a slider that moves many: 'weight' and 'muscle' are the whole body
  const ADV_KEY = 'axo.bodyEditor.advanced.v1';
  // Quick shapes: our own picks, inside the game's steps (each is snapped to an amount the game has); checked by picture
  const W = (v, more = {}) => ({...Object.fromEntries(WEIGHTS.map(n => [n, v])), ...more}), M = (v, more = {}) => ({...Object.fromEntries(MUSCLES.map(n => [n, v])), ...more});
  const QUICK = [
    [{id: 'slim', v: W(-0.5, {'Weight: chest': -0.3, 'Weight: butt': -0.3, 'Weight: hip': -0.3})},
      {id: 'fit', v: {...W(-0.2, {'Weight: belly': -0.5, 'Weight: obliques': -0.4}), ...M(0.4, {'Muscle: belly': 0.6})}},
      {id: 'curvy', v: W(0.05, {'Weight: hip': 0.45, 'Weight: butt': 0.45, 'Weight: thigh': 0.3, 'Weight: chest': 0.3, 'Weight: obliques': -0.2, 'Weight: belly': -0.1, 'Chest: volume': 0.4, 'Butt: shape': 0.4, 'Thigh: upper width': 0.3})},
      {id: 'hourglass', v: W(-0.15, {'Weight: hip': 0.5, 'Weight: butt': 0.45, 'Weight: thigh': 0.2, 'Weight: chest': 0.35, 'Weight: obliques': -0.6, 'Weight: belly': -0.5, 'Chest: volume': 0.45, 'Chest: lift': 0.3, 'Butt: shape': 0.45, 'Thigh: upper width': 0.3, 'Hip: height': 0.1})},
      {id: 'strong', v: {...W(0.1, {'Weight: belly': -0.3}), ...M(0.6, {'Muscle: belly': 0.8, 'Muscle: shoulder': 0.8, 'Muscle: back': 0.8})}},
      {id: 'full', v: W(0.7, {'Weight: chest': 0.6, 'Weight: belly': 0.8, 'Chest: volume': 0.4, 'Butt: shape': 0.3, 'Thigh: upper width': 0.4})}],
    [{id: 'slim', v: W(-0.6, {'Weight: neck': -0.4})},
      {id: 'fit', v: {...W(-0.2, {'Weight: belly': -0.5, 'Weight: obliques': -0.4}), ...M(0.4)}},
      {id: 'athletic', v: {...W(-0.1, {'Weight: belly': -0.4, 'Weight: obliques': -0.3}), ...M(0.6, {'Muscle: belly': 0.8, 'Muscle: shoulder': 0.8})}},
      {id: 'bodybuilder', v: {...W(0.2, {'Weight: belly': -0.5, 'Weight: obliques': -0.4, 'Weight: shoulder': 0.4, 'Weight: chest': 0.4}), ...M(1)}},
      {id: 'strongman', v: {...W(0.6, {'Weight: belly': 0.6, 'Weight: neck': 0.6}), ...M(0.6)}},
      {id: 'heavy', v: W(0.9, {'Weight: shoulder': 0.6, 'Weight: neck': 0.7})}]
  ];
  // the figure and its words stay for everybody (the plan's rule): a preset whose name in the engine's data is not, is not offered here
  const ROUGH = /booty|boob|thicc|\u{1F351}|\u{1F346}/iu;
  // Lucia's own hair of before the story's haircut: the style and the colour the game itself gives her there (385 saves read)
  const ORIG = {style: 'c3705dc9', colour: 'afa8b4c2'};
  const FILTERS = ['all', 'short', 'medium', 'long', 'tied', 'braids', 'curly'];
  // a style's length and kind: from its numbers in hair-styles.js (cm; gather, rows, curl), else from its name
  const BRAIDS = new Set(['cornrows', 'twobraids', 'boxbraids', 'braid', 'locs', 'dutch']);
  const byName = [[/buzz|crew|crop|fade|shav|bald|pixie|undercut|flat ?top|faux ?hawk|quiff|short|slick|side ?part|caesar|clean/i, 'short'], [/bob|mullet|curtain|shag|medium|mid|shoulder/i, 'medium'],
    [/long|waist|very long/i, 'long'], [/pony|bun|knot|tied|half ?up|up ?do|updo|clip|top ?knot|space bun/i, 'tied'], [/braid|cornrow|loc|twist|plait/i, 'braids'], [/curl|afro|coil|wav|kink|frizz|perm/i, 'curly']];

  // ---- this page's own state (the picks themselves are Characters' and the Hair editor's)
  const ui = {who: 0, tab: 'body', open: new Set(), view: 'full', bodyView: 'full', pose: 'relaxed', compare: 'off', dots: true, tape: false, sculpt: false, big: false, presetsAll: false, presetQ: '',
    hairQ: '', hairF: 'all', hairPic: false, beardQ: '', code: '', codeBad: false, codeOk: '', mineName: '', mineGone: null, saySaved: '', peek: false};
  try { ui.adv = localStorage.getItem(ADV_KEY) === '1'; } catch { ui.adv = false; }   // the simple view first; the choice is kept on this PC
  const hist = [[], []], fut = [[], []];
  let stage = null, stageErr = '', stageLoading = false, stageSent = {}, styles = null, stylesAsked = false, hooked = false, hostNow = null;
  const pics = new Map(), picQueue = [];   // quick shape pictures: `${who}:${id}` -> blob URL
  let live = null;                         // a slider being dragged: {id | master, n, values (figure), start}
  let glide = 0, glideStop = null;                                                   // a thumb gliding to its amount, and how to stop it

  // ---- words: ui/body-page.locales.js (bd...), the Characters body words (chb_...), and the app's own
  const words = (host, key) => { const T = window.UI_COPY || {}, l = host.lang(); return T[l]?.[key] ?? T.en?.[key] ?? key; };
  const say = (host, key, vars = {}) => String(words(host, key)).replace(/\{(\w+)\}/g, (m, k) => Object.hasOwn(vars, k) ? String(vars[k]) : m);
  const x = (host, key, vars) => host.esc(say(host, key, vars));
  const api = host => host.ch()?.body || null;
  const qa = sel => typeof document.querySelectorAll === 'function' ? [...document.querySelectorAll(sel)] : [];
  const figName = name => String(name).replace(/^Other: control /, 'Other: ');
  const amt = a => a === 0 ? '0' : (a > 0 ? '+' : '−') + Math.abs(a).toFixed(1);
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const reduced = () => { try { return !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches; } catch { return false; } };

  let tcache = null;                                                                  // the table of this draw (a slider moving reads it each frame)
  function table(host) {
    const B = api(host); if (!B) return [];
    if (tcache && tcache.lang === host.lang() && tcache.B === B) return tcache.list;
    const list = B.table().map(s => {
      const am = s.opts.map(o => o[0]), lo = Math.min(0, ...am), hi = Math.max(...am), g = GROUPS.find(y => y.names.includes(s.name))?.id || 'extra';
      return {...s, lo, hi, group: g, fig: figName(s.name), likely: LIKELY[(/([0-9a-f]{8})$/.exec(s.name) || [])[1]] || ''};
    });
    tcache = {lang: host.lang(), B, list};
    return list;
  }
  const byId = (host, id) => table(host).find(s => s.id === id) || null;
  // the figure's values: {figure name: amount} of the body after the edit (not set: 0), or of the save (before)
  function figValues(host, n, kits = null) {
    const B = api(host), out = {};
    for (const s of table(host)) { const k = kits ? kits[s.id] || '' : B.kit(n, s.id), a = k ? B.amountOf(s.id, k) : null; out[s.fig] = a ?? 0; }
    return out;
  }
  const nearest = (s, v) => s.opts.reduce((b, o) => !b || Math.abs(o[0] - v) < Math.abs(b[0] - v) ? o : b, null);
  const amountNow = (host, n, s) => { const k = api(host).kit(n, s.id); return k ? api(host).amountOf(s.id, k) : null; };
  const redraw = host => { if (host) (host.paint || host.render)(); };              // this page's own part (nothing Prepare sends changed)
  const why = (host, n) => api(host) ? api(host).why(n) : 'none';
  const off = (host, n) => !!why(host, n) || host.blocked();

  // ---- Undo / Redo of this page's steps: the body picks and the hair picks of one character, as they were
  const snapNow = (host, n) => ({body: api(host).snap(n), hair: [...(host.hair(n) || new Map())], ink: host.tatSnap?.(n) || null});
  function step(host, n, fn) {                                                       // a change: remember the state before it
    const before = snapNow(host, n), was = fut[n].splice(0);                         // remembered first: the change draws the page (Undo on)
    hist[n].push(before);
    const done = fn();
    if (!done) { hist[n].pop(); fut[n].push(...was); } else if (hist[n].length > 60) hist[n].shift();
    return done;
  }
  function back(host, n, from, to) {
    const s = from[n].pop(); if (!s) return false;
    to[n].push(snapNow(host, n));
    host.hairAll(n, s.hair); if (s.ink) host.tatAll?.(n, s.ink); api(host).restore(n, s.body);
    return true;
  }
  // the tabs with files of their own (ui/body-tattoos.js, ui/body-share.js), and what they get from this page
  const TAT = () => window.BodyTattoos || null, SHARE = () => window.BodyShare || null;
  const PAGE = {who: () => ui.who, step, off, stage: () => stage, redraw: host => (host.paint || host.render)(), again: () => redraw(hostNow), soft: host => (host.soft || host.render)(),
    feed: () => { if (hostNow) feed(hostNow); }, view: v => { if (VIEWS.includes(v)) { ui.view = v; stageSent.view = null; } }};

  // ---- the stage (ui/body3d/stage.js), made once and kept; the page's HTML is drawn again often, the stage never
  function stageWords(host) {                                                          // the stage's own keys (stage.js WORDS), and ours
    const out = {stage: say(host, 'bdStageLabel') + '. ' + say(host, 'bdDrag'), before: say(host, 'bdBefore'), after: say(host, 'bdAfter'), split: say(host, 'bdSplit'), waist: say(host, 'bdWaist'),
      hips: say(host, 'bdHips'), chest: say(host, 'bdChestM'), thigh: say(host, 'bdThigh'), arm: say(host, 'bdArm'), height: say(host, 'bdHeight'), cm: say(host, 'bdCm'), onFigure: say(host, 'bdOnFigure'), lucia: host.who[0], jason: host.who[1]};
    for (const k of ['bdStageLabel', 'bdDrag', 'bdLoading']) out[k] = say(host, k);
    return out;
  }
  async function makeStage(host) {
    if (stage || stageLoading || stageErr) return;
    stageLoading = true;
    try {
      const base = host.base();
      if (!base && typeof window.BODY_STAGE_CREATE !== 'function') throw new Error('module');
      const make = typeof window.BODY_STAGE_CREATE === 'function' ? window.BODY_STAGE_CREATE : (await import(window.BODY_STAGE_URL || new URL('body3d/stage.js', base).href)).create;
      const s = await make({base, words: stageWords(host), reduced: reduced() ? true : null, tattoo: id => hostNow?.tatUrl?.(id) || ''});
      stage = s; stageSent = {};
      s.on?.('pick', e => onPick(e)); s.on?.('hover', e => onHover(e)); s.on?.('sculpt', e => onSculpt(e)); s.on?.('lost', () => { stageSent = {}; });
    } catch (e) {
      const m = String(e?.message || e); stageErr = m === 'webgl' || m === 'data' ? m : 'module';
    }
    stageLoading = false;
    redraw(hostNow);
  }
  const send = (key, value, fn) => { const v = JSON.stringify(value); if (stageSent[key] === v) return; stageSent[key] = v; try { fn(); } catch { /* the stage's own problem: the page goes on */ } };
  function feed(host) {                                                               // what the stage shows: only what changed
    if (!stage) return;
    const n = ui.who, B = api(host); if (!B) return;
    send('who', n, () => stage.who(n));
    if (!live && !ui.peek) send('set', figValues(host, n), () => stage.set(figValues(host, n)));
    send('before', [n, B.saved(n)], () => stage.before(figValues(host, n, B.saved(n))));   // the stage keeps a before shape per figure: again after who()
    send('place', [n, ui.tab, ui.adv], () => { if (!live) stage.focus(null); });      // another figure, tab or view: no label of the last one stays
    const cmp = ui.adv ? ui.compare : 'off', tape = ui.adv && ui.tape, sculpt = ui.adv && ui.sculpt && !off(host, n);
    send('compare', cmp, () => stage.compare(cmp));
    send('view', ui.view, () => stage.view(ui.view));
    send('pose', ui.pose, () => stage.pose(ui.pose));
    const dl = (ui.dots || !ui.adv) && ui.tab === 'body' ? dotList(host) : null;      // the dots are the body's: not on the hair tabs
    send('dots', dl, () => stage.dots(dl));
    send('tape', tape, () => stage.tape(tape));
    send('sculpt', sculpt, () => stage.sculpt(sculpt));
    const h = hairSpec(host, n);
    send('hair', h.hair, () => stage.hair(h.hair)); send('beard', h.beard, () => stage.beard(h.beard)); if (h.brows) send('brows', h.brows, () => stage.brows(h.brows));
    const ink = TAT()?.ink(host, n, ui.peek); if (ink) send('ink', [n, ink], () => { stage.ink?.(ink)?.then?.(r => TAT()?.drawn(r, PAGE), () => {}); });
  }
  // the dots: the open groups' sliders, or one dot for each group (its main slider) when none is open
  function dotList(host) {
    const n = ui.who, B = api(host), T = table(host);
    const one = s => ({name: s.fig, label: s.label, value: B.kit(n, s.id) ? B.text(s.id, B.kit(n, s.id)) : say(host, 'bdAsGame'), side: 0, on: !!B.kit(n, s.id)});
    if (!ui.adv) return EASY[n].filter(e => e.dot && T.some(s => s.name === e.dot)).map(e => { const v = masterValue(host, n, e.key) ?? 0, on = T.some(s => e.names.includes(s.name) && B.kit(n, s.id));
      return {name: figName(e.dot), label: say(host, 'bdE_' + e.key), value: on ? amt(Math.round(v * 10) / 10) : say(host, 'bdAsGame'), side: 0, on}; });
    if (ui.open.size) return T.filter(s => ui.open.has(s.group)).map(one);
    return GROUPS.map(g => T.find(s => s.name === g.main && s.group === g.id)).filter(Boolean).map(s => ({...one(s), label: say(host, 'bdG_' + s.group)}));
  }
  function hairSpec(host, n) {
    const d = host.barber()?.data, c = charOf(d, n), out = {hair: null, beard: null, brows: null};
    if (!c) return out;
    const id = kind => host.hair(n)?.get(kind) || c.current?.[kind]?.id || '';
    const tone = kind => { const sw = (d.swatches?.[id(kind)] || []).filter(v => HEX6.test(v || '')); return sw.length ? {root: sw[0], tip: sw[1] || sw[0]} : {root: '#2a1d17', tip: '#3b2a20'}; };
    if (id('style')) out.hair = {id: id('style'), ...tone('colour')};
    if (n === 1 && id('beard')) out.beard = {id: id('beard'), ...tone('beardColour')};
    if (n === 0 && id('brows')) out.brows = {id: id('brows'), ...tone('colour')};
    return out;
  }

  // ---- the stage's events
  function easyOf(n, e) {                                                             // simple view: the easy slider of a body part
    const s = e?.name ? String(e.name).replace(/^Other: (?!control)/, 'Other: control ') : '', w = e?.part ? 'Weight: ' + e.part : '';
    const own = EASY[n].filter(y => y.key !== 'weight' && y.key !== 'muscle');
    return own.find(y => y.names.includes(s)) || own.find(y => y.names.includes(w)) || (/^Muscle: /.test(s) ? md(n, 'muscle') : s || w ? md(n, 'weight') : null);
  }
  function onHover(e) {
    const host = hostNow; if (!host) return;
    if (!ui.adv) { for (const r of qa('.bd-sl.hot')) r.classList?.remove('hot'); const y = e && easyOf(ui.who, e); if (y) document.getElementById('bd-row-m-' + y.key)?.classList?.add('hot'); return; }
    const s = e?.name ? table(host).find(y => y.fig === e.name || y.name === e.name) : null, g = s?.group || REGION[e?.part] || '';
    for (const r of qa('.bd-sl.hot,.bd-grp.hot')) r.classList?.remove('hot');
    if (s) document.getElementById('bd-row-' + s.id)?.classList?.add('hot');
    if (g) document.getElementById('bd-g-' + g)?.classList?.add('hot');
  }
  function onPick(e) {
    const host = hostNow; if (!host) return;
    if (!ui.adv) {                                                                    // simple view: its easy slider gets the focus
      const y = easyOf(ui.who, e); if (!y) return;
      if (ui.tab !== 'body') { ui.tab = 'body'; redraw(host); }
      const el = document.getElementById('bd-m-' + y.key);
      if (el) { el.focus({preventScroll: true}); el.closest('.bd-sl')?.scrollIntoView?.({block: 'nearest', behavior: reduced() ? 'auto' : 'smooth'}); if (y.dot) stage?.focus(figName(y.dot), {turn: true}); }
      return;
    }
    const s = e?.name ? table(host).find(y => y.fig === e.name || y.name === e.name) : null, g = GROUPS.find(y => y.id === (s?.group || REGION[e?.part]));
    if (!g) return;
    ui.tab = 'body'; ui.open.add(g.id);
    const t = s || table(host).find(y => y.name === g.main) || table(host).find(y => y.group === g.id);
    redraw(host);
    const el = t && document.getElementById('bd-sl-' + t.id);
    if (el) { el.focus({preventScroll: true}); el.closest('.bd-sl')?.scrollIntoView?.({block: 'nearest', behavior: reduced() ? 'auto' : 'smooth'}); stage?.focus(t.fig, {turn: true}); }
  }
  function onSculpt(e) {
    const host = hostNow; if (!host || !e?.name || off(host, ui.who)) return;
    const s = table(host).find(y => y.fig === e.name || y.name === e.name); if (!s) return;
    if (!live || live.id !== s.id) live = {id: s.id, n: ui.who, start: amountNow(host, ui.who, s) ?? 0, values: figValues(host, ui.who), acc: 0};
    live.acc = Number.isFinite(Number(e.total)) ? Number(e.total) : (live.acc || 0) + (Number(e.delta) || 0);   // the stage sends each step (delta) and the sum so far (total)
    const v = clamp(live.start + live.acc, s.lo, s.hi), o = nearest(s, v);
    live.values[s.fig] = v; stage.set(live.values); stage.value(s.fig, o ? amt(o[0]) : '');
    showValue(host, s, v);
    if (e.done) { const moved = Math.abs(live.acc) >= 0.05; live = null; if (moved && o) commit(host, ui.who, {[s.id]: o[1]}); else { stageSent.set = null; feed(host); } }   // a click without a drag changes nothing
  }

  // ---- drawing
  function pane(host) {
    hostNow = host; tcache = null;
    const B = api(host);
    if (!B) return `<p class="muted">${x(host, 'bdNone')}</p>`;
    const n = ui.who, T = table(host);
    if (n === 1 && ui.tab === 'brows') ui.tab = 'hair';
    if (n === 0 && ui.tab === 'beard') ui.tab = 'body';
    // 2.0.0: the Body tab (the sliders) is no Trial any more (the owner tried them on his PS5); hair, beard, tattoos and saved bodies are
    const head = `<div class="bd-head"><div><h2>${x(host, 'bdName')}${trialTab() ? ` <em class="trial-chip">${host.esc(host.trial())}</em>` : ''}</h2><p class="muted small">${x(host, 'bdIntro')}</p></div></div>`;
    const who = `<div class="segmented bd-who" role="group" aria-label="${x(host, 'bdWho')}">${[0, 1].map(w => `<button type="button" class="seg ${w === n ? 'on' : ''}" id="bd-who-${w}" data-action="bdWho" data-who="${w}" aria-pressed="${w === n}">${host.face(w)}${host.esc(host.who[w])}</button>`).join('')}</div>`;
    const tabs = ['body', 'hair', ...(n === 1 ? ['beard'] : []), ...(TAT() ? ['tattoos'] : []), 'saved'];
    const tabBar = `<div class="bd-tabs" role="tablist" aria-label="${x(host, 'bdTabs')}">${tabs.map(k => `<button type="button" role="tab" class="bd-tab${ui.tab === k ? ' on' : ''}" id="bd-tab-${k}" data-action="bdTab" data-tab="${k}" aria-selected="${ui.tab === k}" aria-controls="bd-panel">${x(host, 'bdTab_' + k)}${k === 'body' && B.changes(n).length ? `<small>${B.changes(n).length}</small>` : k === 'tattoos' ? (TAT().count(host, n) ? `<small>${TAT().count(host, n)}</small>` : '') : k !== 'body' && k !== 'saved' && hairCount(host, n, k) ? `<small>${hairCount(host, n, k)}</small>` : ''}</button>`).join('')}</div>`;
    const body = ui.tab === 'hair' ? hairTab(host, n, 'hair') : ui.tab === 'beard' ? hairTab(host, n, 'beard') : ui.tab === 'tattoos' && TAT() ? TAT().tab(host, n, PAGE) : ui.tab === 'saved' ? savedTab(host, n) : bodyTab(host, n, T);
    return `<div class="bd-page${ui.big ? ' is-big' : ''}" id="bd-page"><div class="bd-grid"><div class="bd-left">${stageBox(host, n)}</div>`
      + `<div class="bd-right">${head}${who}${tabBar}<div class="bd-panel" id="bd-panel" role="tabpanel" aria-labelledby="bd-tab-${ui.tab}">${body}</div>${footer(host, n)}</div></div></div>`;
  }
  function stageBox(host, n) {
    const msg = stageErr ? `<p class="bd-msg" role="status">${x(host, stageErr === 'webgl' ? 'bdNoWebgl' : 'bdNoFigure')}</p>` : !stage ? `<p class="bd-msg bd-wait" role="status"><span class="bd-spin" aria-hidden="true"></span>${x(host, 'bdLoading')}</p>` : '';
    const dis = stage ? '' : 'disabled';
    const views = `<div class="bd-views" role="group" aria-label="${x(host, 'bdCamera')}">${VIEWS.map(v => `<button type="button" class="bd-chip${ui.view === v ? ' on' : ''}" id="bd-view-${v}" data-action="bdView" data-view="${v}" aria-pressed="${ui.view === v}" ${dis}>${x(host, 'bdView_' + v)}</button>`).join('')}</div>`;
    const ico = (action, icon, label, more = '', on = null) => `<button type="button" class="bd-ibtn${on ? ' on' : ''}" id="bd-${action.slice(2).toLowerCase()}" data-action="${action}" ${more} aria-label="${host.esc(label)}" title="${host.esc(label)}"${on === null ? '' : ` aria-pressed="${!!on}"`} ${dis}>${icon}</button>`;
    const svg = d => `<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="${d}"/></svg>`;
    const tools = `<div class="bd-tools">${ico('bdTurnL', svg('M9 7H4V2M4.6 7A9 9 0 1 1 3 12'), say(host, 'bdTurnL'))}${ico('bdTurnR', svg('M15 7h5V2M19.4 7A9 9 0 1 0 21 12'), say(host, 'bdTurnR'))}`
      + (!ui.adv ? '</div>' : '') + (!ui.adv ? '' : `<label class="bd-pose"><span class="sr">${x(host, 'bdPose')}</span><select id="bd-pose" data-bd-pose="1" aria-label="${x(host, 'bdPose')}" ${dis}>${POSES.map(p => `<option value="${p}" ${ui.pose === p ? 'selected' : ''}>${x(host, 'bdPose_' + p)}</option>`).join('')}</select></label>`
      + `${ico('bdBig', svg(ui.big ? 'M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5' : 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5'), say(host, ui.big ? 'bdBigOff' : 'bdBig'), '', ui.big)}</div>`);
    const sw = (action, key, on) => `<button type="button" class="bd-chip bd-sw${on ? ' on' : ''}" id="bd-${key}" data-action="${action}" aria-pressed="${!!on}" ${dis}><i aria-hidden="true"></i>${x(host, 'bdSw_' + key)}</button>`;
    const cmp = `<div class="bd-cmp" role="group" aria-label="${x(host, 'bdCompare')}"><button type="button" class="bd-chip bd-before" id="bd-before" data-action="bdBefore" aria-pressed="${ui.peek}" title="${x(host, 'bdBeforeHold')}" ${dis}>${x(host, 'bdBefore')}</button>${(ui.adv ? ['off', 'ghost', 'split'] : []).map(k => `<button type="button" class="bd-chip${ui.compare === k ? ' on' : ''}" id="bd-cmp-${k}" data-action="bdCompare" data-cmp="${k}" aria-pressed="${ui.compare === k}" ${dis}>${x(host, 'bdCmp_' + k)}</button>`).join('')}</div>`;
    const bottom = `<div class="bd-bottom">${cmp}${ui.adv ? `<div class="bd-sws" role="group" aria-label="${x(host, 'bdShow')}">${sw('bdDots', 'dots', ui.dots)}${sw('bdTape', 'tape', ui.tape)}${sw('bdSculpt', 'sculpt', ui.sculpt)}</div>` : ''}</div>`;
    const tape = ui.tape && ui.adv && stage ? `<div class="bd-tape" id="bd-tapebox" aria-live="polite">${tapeHtml(host)}</div>` : '';
    return `<div class="bd-stagebox${ui.big ? ' big' : ''}${ui.adv ? ' adv' : ''}" id="bd-stagebox" role="region" aria-label="${x(host, 'bdStageLabel')}"><div class="bd-stage-host" id="bd-stage-host"></div>${msg}${views}${tools}${tape}${bottom}`
      + `<p class="bd-credit3d">${x(host, 'bdFigCredit')}</p>${ui.sculpt && ui.adv && stage ? `<p class="bd-hint">${x(host, 'bdSculptHint')}</p>` : ''}</div>`;
  }
  function tapeHtml(host) {
    let m = null; try { m = stage?.measure?.(); } catch { m = null; }
    const now = m?.after || m;                                                        // the stage gives the after figure's numbers and .before
    if (!now || !Number.isFinite(Number(now.waist))) return '';
    const row = k => { const a = Number(now[k]), b = Number(m.before?.[k]); if (!Number.isFinite(a)) return ''; const d = Number.isFinite(b) ? Math.round(a - b) : 0;
      return `<li><span>${x(host, {waist: 'bdWaist', hips: 'bdHips', chest: 'bdChestM', thigh: 'bdThigh', arm: 'bdArm', height: 'bdHeight'}[k])}</span><b>${Math.round(a)} ${x(host, 'bdCm')}</b>${d ? `<small class="${d > 0 ? 'up' : 'down'}">${d > 0 ? '+' : '−'}${Math.abs(d)}</small>` : ''}</li>`; };
    return `<p>${x(host, 'bdOnFigure')}</p><ul>${['chest', 'waist', 'hips', 'thigh', 'arm', 'height'].map(row).join('')}</ul>`;
  }
  function whyLine(host, n) {
    const w = why(host, n), who = host.who[n];
    if (host.blocked()) return `<p class="bd-why" role="status">${x(host, 'bdBusy')}</p>`;
    if (w === 'own') return `<p class="bd-why" role="status">${host.esc(api(host).notes(n)[0] || '')}</p>`;
    if (w === 'layout') return `<p class="bd-why" role="status">${x(host, 'bdLayout', {who})}</p>`;
    if (w === 'none') return `<p class="bd-why" role="status">${x(host, 'bdNoRow', {who})}</p>`;
    return '';
  }
  // the big, clear switch between the simple view and Advanced editing (the same button, in every tab)
  function advButton(host, tab) {
    const a = ui.adv, ico = a ? 'M4 6h16M4 12h10M4 18h6' : 'M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M9 10v4M17 16v4';
    return `<button type="button" class="bd-adv${a ? ' on' : ''}" id="bd-adv" data-action="bdAdv" aria-pressed="${a}"><span class="bd-adv-ic" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="${ico}"/></svg></span>`
      + `<span class="bd-adv-t"><b>${x(host, a ? 'bdSimple' : 'bdAdv')}</b><small>${x(host, a ? 'bdSimpleSub' : 'bdAdvSub_' + (tab === 'hair' || tab === 'beard' ? 'more' : tab))}</small></span><svg class="bd-adv-go" viewBox="0 0 24 24" aria-hidden="true"><path d="${a ? 'm15 6-6 6 6 6' : 'm9 6 6 6-6 6'}"/></svg></button>`;
  }
  // a slider: name, what it does, the live amount, a mark at 0, its own Undo; filled from 0 towards the amount
  function slider(host, n, s) {
    const B = api(host), kit = B.kit(n, s.id), a = kit ? B.amountOf(s.id, kit) ?? 0 : 0, dis = off(host, n), moved = B.moved(n, s.id), has = B.lookHas(n, s.id);
    const pct = v => ((v - s.lo) / (s.hi - s.lo)).toFixed(4), z = pct(0), p = pct(a);
    const text = kit ? B.text(s.id, kit) : say(host, 'bdAsGame'), likely = s.likely ? ` <span class="bd-likely">${x(host, s.likely)}</span>` : '';
    return `<div class="bd-sl${kit ? '' : ' unset'}${moved ? ' moved' : ''}" id="bd-row-${s.id}" data-bd-row="${s.id}"><div class="bd-sl-top"><label for="bd-sl-${s.id}">${host.esc(s.label)}</label>`
      + `<output id="bd-v-${s.id}" for="bd-sl-${s.id}"${kit ? '' : ' class="as"'}>${host.esc(text)}</output>${moved ? `<button type="button" class="bd-undo1" id="bd-u-${s.id}" data-action="bdUndo1" data-id="${s.id}" aria-label="${x(host, 'bdUndoOne', {name: s.label})}" title="${x(host, 'bdUndoOne', {name: s.label})}" ${dis ? 'disabled' : ''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3"/></svg></button>` : ''}</div>`
      + `<input type="range" class="bd-range" id="bd-sl-${s.id}" data-bd-sl="${s.id}" min="${s.lo}" max="${s.hi}" step="any" value="${a}" style="--z:${z};--p:${p}" aria-describedby="bd-h-${s.id}" aria-valuetext="${host.esc(text)}" ${dis ? 'disabled' : ''}>`
      + `<small class="bd-help" id="bd-h-${s.id}">${host.esc(s.help)}${likely}${has != null ? ` <span class="bd-lookhas">${x(host, 'bdLookHas', {v: has ? B.text(s.id, has) : say(host, 'bdAsGame')})}</span>` : ''}${B.twice?.(n, s.id) ? ` <span class="bd-likely">${x(host, 'bdTwice')}</span>` : ''}</small></div>`;
  }
  // a slider that moves many: its controls now, and its number (the middle of its ±1 controls)
  function startOf(host, n, m) {
    const parts = {}, T = table(host).filter(s => m.names.includes(s.name)), C = T.filter(s => m.core.includes(s.name));
    for (const s of T) parts[s.id] = amountNow(host, n, s) ?? 0;
    return {parts, mean: C.length ? clamp(C.reduce((a, s) => a + parts[s.id], 0) / C.length, m.lo, m.hi) : 0, any: T.length > 0};
  }
  function masterValue(host, n, key) { const m = md(n, key); if (!m) return null; const st = startOf(host, n, m); return st.any ? st.mean : null; }
  function master(host, n, key, easy = false) {
    const m = md(n, key), v = masterValue(host, n, key); if (v === null) return '';
    const pct = y => ((y - m.lo) / (m.hi - m.lo)).toFixed(4), dis = off(host, n), text = amt(Math.round(v * 10) / 10), [L, H] = easy ? ['bdE_', 'bdEH_'] : ['bdM_', 'bdMH_'];
    const set = table(host).some(s => m.names.includes(s.name) && api(host).kit(n, s.id));
    const help = `<small class="bd-help" id="bd-mh-${key}">${x(host, H + key)}</small>`;   // the easy sliders: the help line next to the name (compact)
    return `<div class="bd-sl bd-master${easy ? ' bd-easy' : ''}${set ? '' : ' unset'}" id="bd-row-m-${key}" data-bd-row="m-${key}"><div class="bd-sl-top"><label for="bd-m-${key}">${x(host, L + key)}</label>${easy ? help : ''}<output id="bd-v-m-${key}" for="bd-m-${key}">${host.esc(text)}</output></div>`
      + `<input type="range" class="bd-range big" id="bd-m-${key}" data-bd-master="${key}" min="${m.lo}" max="${m.hi}" step="any" value="${v}" style="--z:${pct(0)};--p:${pct(v)}" aria-describedby="bd-mh-${key}" aria-valuetext="${host.esc(text)}" ${dis ? 'disabled' : ''}>`
      + `${easy ? '' : help}</div>`;
  }
  function bodyTab(host, n, T) {
    const B = api(host), dis = off(host, n), q = QUICK[n];
    const kitsOf = v => { const out = {}; for (const s of T) if (Object.hasOwn(v, s.name)) { const o = nearest(s, v[s.name]); if (o) out[s.id] = o[1]; } return out; };
    const same = kits => T.every(s => (kits[s.id] || '') === B.kit(n, s.id));
    const quick = `<section class="bd-sec" aria-labelledby="bd-q-h"><h3 id="bd-q-h">${x(host, 'bdQuick')}</h3><div class="bd-quick">${q.map(y => { const on = same(kitsOf(y.v)), pic = pics.get(n + ':' + y.id);
      return `<button type="button" class="bd-qs${on ? ' on' : ''}" id="bd-qs-${y.id}" data-action="bdQuick" data-id="${y.id}" aria-pressed="${on}" ${dis ? 'disabled' : ''}><span class="bd-qs-pic" aria-hidden="true">${pic ? `<img src="${pic}" alt="">` : `<span class="bd-qs-ph"></span>`}</span><span class="bd-qs-name">${x(host, 'bdQ_' + y.id)}</span></button>`; }).join('')}</div></section>`;
    const P = B.presets(n).filter(p => !p.sameAs && !ROUGH.test(p.name)), qq = ui.presetQ.trim().toLowerCase(), hit = P.filter(p => !qq || p.name.toLowerCase().includes(qq)), show = ui.presetsAll || qq ? hit : hit.slice(0, 10);
    const presets = P.length ? `<section class="bd-sec" aria-labelledby="bd-p-h"><h3 id="bd-p-h">${x(host, 'bdGame')} <small class="muted">${P.length}</small></h3><p class="muted small">${x(host, 'bdGameNote')}</p>`
      + (P.length > 10 ? `<input type="search" class="ch-q bd-q" id="bd-preset-q" maxlength="40" autocomplete="off" spellcheck="false" value="${host.esc(ui.presetQ)}" placeholder="${x(host, 'bdSearchBody')}" aria-label="${x(host, 'bdSearchBody')}">` : '')
      + `<div class="bd-presets">${show.map(p => `<button type="button" class="bd-pre${p.on ? ' on' : ''}" id="bd-pre-${host.esc(p.id)}" data-action="bdPreset" data-id="${host.esc(p.id)}" aria-pressed="${p.on}" ${dis ? 'disabled' : ''}><b>${host.esc(p.name)}</b><small class="${p.tried ? 'ok' : ''}">${x(host, p.tried ? 'bdSeen' : 'bdNotTried')}</small></button>`).join('')}</div>`
      + (!qq && P.length > 10 ? `<button type="button" class="bd-link" id="bd-pre-all" data-action="bdPresetsAll">${x(host, ui.presetsAll ? 'bdFewer' : 'bdAllN', {n: P.length})}</button>` : '') + (qq && !hit.length ? `<p class="muted small">${x(host, 'bdNoMatch')}</p>` : '') + `</section>` : '';
    const whole = `<section class="bd-sec" aria-labelledby="bd-w-h"><h3 id="bd-w-h">${x(host, 'bdWhole')}</h3>${master(host, n, 'weight')}${master(host, n, 'muscle')}</section>`;
    const groups = GROUPS.map(g => { const list = T.filter(s => s.group === g.id); if (!list.length) return '';
      const open = ui.open.has(g.id), ch = list.filter(s => B.kit(n, s.id) !== (B.saved(n)[s.id] || '')).length;
      return `<section class="bd-grp${open ? ' open' : ''}" id="bd-g-${g.id}"><button type="button" class="bd-grp-h" id="bd-gh-${g.id}" data-action="bdGroup" data-group="${g.id}" aria-expanded="${open}" aria-controls="bd-gb-${g.id}"><span>${x(host, 'bdG_' + g.id)}</span><small>${ch ? x(host, 'bdChanged', {n: ch}) : x(host, 'bdNSliders', {n: list.length})}</small><svg class="bd-chev" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>`
        + `<div class="bd-grp-b" id="bd-gb-${g.id}"${open ? '' : ' hidden'}>${g.id === 'extra' ? `<p class="bd-note small">${x(host, 'bdExtraNote')}</p>` : ''}${open ? list.map(s => slider(host, n, s)).join('') : ''}</div></section>`; }).join('');
    const build = B.build?.(n), fit = build ? `<p class="bd-note small" id="bd-build">${x(host, 'bdBuild', {v: build.value})}</p>` : '';
    if (!ui.adv) return whyLine(host, n) + quick + `<section class="bd-sec bd-easybox" aria-labelledby="bd-e-h"><h3 id="bd-e-h">${x(host, 'bdEasy')}</h3><p class="muted small">${x(host, 'bdEasyNote')}</p>${EASY[n].map(e => master(host, n, e.key, true)).join('')}</section>` + advButton(host, 'body');
    return advButton(host, 'body') + whyLine(host, n) + fit + quick + presets + whole + `<section class="bd-sec" aria-labelledby="bd-parts-h"><h3 id="bd-parts-h">${x(host, 'bdParts')}</h3><p class="muted small">${x(host, 'bdPartsNote')}</p>${groups}</section>`;
  }

  // ---- Hair and Beard: the Hair editor's picks (basket.hair), the same offer and pictures (/api/barber)
  const KINDS = {hair: [['style', 'colour'], ['style', 'colour']], beard: [[], ['beard', 'beardColour']]};
  const charOf = (d, n) => Array.isArray(d?.characters) ? d.characters.find(c => c.key === ['lucia', 'jason'][n]) || null : null;
  const offer = (d, n, kind) => Array.isArray(d?.offer?.[['lucia', 'jason'][n]]?.[kind]) ? d.offer[['lucia', 'jason'][n]][kind] : [];
  function hairCount(host, n, tab) {
    const m = host.hair(n); if (!m) return 0;
    const kinds = tab === 'beard' ? ['beard', 'beardColour'] : ['style', 'colour', 'brows', 'lashes'];
    return kinds.filter(k => m.has(k)).length;
  }
  function kindOfStyle(o) {
    const st = styles?.[o.id], set = new Set();
    if (st && !st.kind) {
      const g = st.gather && typeof st.gather === 'object' ? st.gather : null, len = Math.max(Number(st.top) || 0, Number(st.sides) || 0, Number(st.back) || 0, Number(g?.length) || 0);
      const braided = BRAIDS.has(st.family) || BRAIDS.has(g?.type) || !!st.rows;
      set.add(len <= 9 ? 'short' : len <= 25 && !/chest|midback|waist/.test(st.reach || '') ? 'medium' : 'long');
      if (braided) set.add('braids'); else if (g || st.family === 'halfup') set.add('tied');
      if ((Number(st.curl) || 0) >= 0.55 || st.family === 'afro') set.add('curly');
      return set;
    }
    for (const [re, k] of byName) if (re.test(o.name || '')) set.add(k);
    return set;
  }
  function swatch(d, id) { const sw = (d?.swatches?.[id] || []).filter(v => HEX6.test(v || '')); return sw.length ? sw : null; }
  function hairTab(host, n, tab) {
    if (!stylesAsked && host.base()) { stylesAsked = true; try { import(new URL('body3d/hair-styles.js', host.base()).href).then(m => { styles = m.STYLES || null; redraw(hostNow); }, () => {}); } catch { /* no modules here: names decide the filters */ } }
    const a = host.barber(), who = host.who[n];
    const head = `<p class="muted small bd-credit">${x(host, 'bdHairCredit')}</p>`;
    if (!a || a.loading || (!a.data && !a.error)) { host.loadBarber(); return head + `<p class="muted">${x(host, 'bdHairLoading')}</p>`; }
    const d = a.data, c = charOf(d, n);
    if (a.error || !c || !d?.offer) return head + `<p class="bd-why">${host.esc(a.error || say(host, 'bdHairCant'))}</p>`;
    const stop = host.hairWhy(n);
    if (stop) return head + `<p class="bd-why" role="status">${host.esc(stop)}</p>`;
    const dis = host.blocked(), pick = host.hair(n) || new Map(), sketch = `<p class="bd-note small">${x(host, 'bdSketch')}</p>`;
    const other = host.lookOn(n) ? `<p class="bd-note small">${host.esc(host.t('bbOtherLook') ? host.tv('bbOtherLook', {who}) : '')}</p>` : '';
    const [kStyle, kColour] = tab === 'beard' ? ['beard', 'beardColour'] : ['style', 'colour'];
    const now = kind => pick.get(kind) || c.current?.[kind]?.id || '';
    // the cards: search, filters (hair), with picture
    const q = (tab === 'beard' ? ui.beardQ : ui.hairQ).trim().toLowerCase();
    let list = offer(d, n, kStyle).filter(o => o && typeof o.id === 'string');
    const filt = tab === 'hair' && ui.adv ? `<div class="bd-filters" role="group" aria-label="${x(host, 'bdFilter')}">${FILTERS.map(f => `<button type="button" class="bd-chip${ui.hairF === f ? ' on' : ''}" id="bd-hf-${f}" data-action="bdHairF" data-f="${f}" aria-pressed="${ui.hairF === f}">${x(host, 'bdF_' + f)}</button>`).join('')}</div>` : '';
    if (tab === 'hair' && ui.adv && ui.hairF !== 'all') list = list.filter(o => kindOfStyle(o).has(ui.hairF));
    if (ui.hairPic && ui.adv) list = list.filter(o => o.pic || o.alike?.length);
    if (q) list = list.filter(o => String(o.name).toLowerCase().includes(q));
    list.sort((p, r) => (p.id === now(kStyle) ? -1 : 0) - (r.id === now(kStyle) ? -1 : 0) || (p.pic ? 0 : p.alike?.length ? 1 : 2) - (r.pic ? 0 : r.alike?.length ? 1 : 2));
    const card = o => { const on = now(kStyle) === o.id, picked = pick.get(kStyle) === o.id, worn = c.current?.[kStyle]?.id === o.id;
      const pic = o.pic ? host.picBox('h', o) : o.alike?.length && HEX8.test(o.alike[0].pic || '') ? host.picBox('h', {pic: o.alike[0].pic, credit: o.credit || ''}) : `<span class="bd-hair-ph" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 3c-5 0-7 4-7 8v6h2v-5c0-2 2-4 5-4s5 2 5 4v5h2v-6c0-4-2-8-7-8Z"/></svg></span>`;
      const tag = picked ? `<em class="bd-tag new">${x(host, 'bdNew')}</em>` : worn ? `<em class="bd-tag">${x(host, 'bdWearing')}</em>` : '';
      return `<button type="button" class="bd-hcard${on ? ' on' : ''}" id="bd-h-${host.esc(kStyle)}-${host.esc(o.id)}" data-action="bdHair" data-kind="${host.esc(kStyle)}" data-id="${host.esc(o.id)}" aria-pressed="${on}" ${dis || worn && !picked ? 'disabled' : ''}><span class="bd-hpic">${pic}${o.credit && (o.pic || o.alike?.length) ? `<span class="tt-credit">${host.esc(o.credit)}</span>` : ''}${tag}</span><b>${host.esc(o.name)}</b>${!o.pic && o.alike?.length ? `<small>${x(host, 'bdAlike')}</small>` : o.source !== 'barber' && !o.tested && !worn ? `<small>${x(host, 'bdUntried')}</small>` : ''}</button>`; };
    const search = `<div class="bd-hsearch"><input type="search" class="ch-q bd-q" id="bd-${tab}-q" maxlength="40" autocomplete="off" spellcheck="false" value="${host.esc(tab === 'beard' ? ui.beardQ : ui.hairQ)}" placeholder="${x(host, tab === 'beard' ? 'bdSearchBeard' : 'bdSearchHair')}" aria-label="${x(host, tab === 'beard' ? 'bdSearchBeard' : 'bdSearchHair')}">${ui.adv ? `<label class="ch-switch bd-picsw"><input type="checkbox" id="bd-hpic" data-bd-hpic="1" ${ui.hairPic ? 'checked' : ''}><span>${x(host, 'bdF_pic')}</span></label>` : ''}</div>`;
    const colours = offer(d, n, kColour).filter(o => o && typeof o.id === 'string');
    const dots = colours.length ? `<section class="bd-sec" aria-labelledby="bd-c-h"><h3 id="bd-c-h">${x(host, tab === 'beard' ? 'bdBeardColour' : 'bdHairColour')}</h3><div class="bd-swatches">${colours.map(o => { const sw = swatch(d, o.id), on = now(kColour) === o.id, worn = c.current?.[kColour]?.id === o.id;
      return `<button type="button" class="bd-swatch${on ? ' on' : ''}" id="bd-c-${host.esc(kColour)}-${host.esc(o.id)}" data-action="bdHair" data-kind="${host.esc(kColour)}" data-id="${host.esc(o.id)}" aria-pressed="${on}" aria-label="${host.esc(o.name)}" title="${host.esc(o.name)}" style="--a:${sw ? sw[0] : '#555'};--b:${sw ? sw[1] || sw[0] : '#555'}" ${dis || worn && pick.get(kColour) !== o.id ? 'disabled' : ''}><i aria-hidden="true"></i></button>`; }).join('')}</div><p class="muted small" id="bd-c-name">${host.esc(colours.find(o => o.id === now(kColour))?.name || c.current?.[kColour]?.name || '')}</p></section>` : '';
    const small = kind => { const L = offer(d, n, kind).filter(o => o && typeof o.id === 'string'); if (!L.length || !c.current?.[kind]) return '';
      return `<section class="bd-sec" aria-labelledby="bd-k-${kind}"><h3 id="bd-k-${kind}">${host.esc(host.t('bbK' + kind) || kind)}</h3><div class="bd-presets">${L.map(o => { const on = now(kind) === o.id, worn = c.current?.[kind]?.id === o.id;
        return `<button type="button" class="bd-pre${on ? ' on' : ''}" id="bd-k-${kind}-${host.esc(o.id)}" data-action="bdHair" data-kind="${kind}" data-id="${host.esc(o.id)}" aria-pressed="${on}" ${dis || worn && pick.get(kind) !== o.id ? 'disabled' : ''}><b>${host.esc(o.name)}</b></button>`; }).join('')}</div></section>`; };
    const many = ui.adv ? 60 : 24;
    const isOrig = Object.entries(ORIG).every(([k, id]) => now(k) === id), hasOrig = tab === 'hair' && n === 0 && Object.entries(ORIG).every(([k, id]) => offer(d, n, k).some(o => o.id === id));
    const orig = hasOrig ? `<section class="bd-sec bs-orig" id="bd-orig-box"><span><b>${x(host, 'bsOrig')}</b><small>${x(host, 'bsOrigNote')}</small></span><button type="button" class="btn small-btn" id="bd-orig" data-action="bdOrig" ${dis || isOrig ? 'disabled' : ''}>${x(host, isOrig ? 'bdWearing' : 'bsOrigOn')}</button></section>` : '';
    return (ui.adv ? advButton(host, tab) : '') + head + sketch + other + orig + `<section class="bd-sec" aria-labelledby="bd-s-h"><h3 id="bd-s-h">${x(host, tab === 'beard' ? 'bdBeards' : 'bdStyles')} <small class="muted">${list.length}</small></h3>${search}${filt}`
      + (list.length ? `<div class="bd-hgrid">${list.slice(0, many).map(card).join('')}</div>${list.length > many ? `<p class="muted small">${x(host, 'bdMoreSearch', {n: list.length - many})}</p>` : ''}` : `<p class="muted small">${x(host, 'bdNoMatch')}</p>`) + `</section>`
      + dots + (tab === 'hair' && n === 0 && ui.adv ? small('brows') + small('lashes') : '') + (ui.adv ? '' : advButton(host, tab));
  }

  // ---- Saved: My bodies (this PC), the body code, a picture
  function mine() { try { const v = JSON.parse(localStorage.getItem(MINE_KEY) || '[]'); return Array.isArray(v) ? v.filter(b => b && typeof b.id === 'string' && typeof b.name === 'string' && (b.who === 0 || b.who === 1) && typeof b.code === 'string') : []; } catch { return []; } }
  function keepMine(list) { try { localStorage.setItem(MINE_KEY, JSON.stringify(list.slice(0, MINE_MOST))); return true; } catch { return false; } }
  const mineAbout = (host, b) => { const r = SHARE()?.read(host, b.code); return r && !r.error ? ' · ' + SHARE().about(host, r).join(' · ') : ''; };
  function savedTab(host, n) {
    const B = api(host), dis = off(host, n), code = B.code(n), list = mine().filter(b => b.who === n), when = at => { try { return new Date(at).toLocaleDateString(host.lang(), {day: 'numeric', month: 'short', year: 'numeric'}); } catch { return ''; } };
    const gone = ui.mineGone && ui.mineGone.who === n ? `<p class="bd-gone" role="status">${x(host, 'bdDeleted', {name: ui.mineGone.name})} <button type="button" class="bd-link" id="bd-mine-undo" data-action="bdMineUndo">${x(host, 'bdUndo')}</button></p>` : '';
    const items = list.map(b => `<li class="bd-mine" id="bd-mine-${host.esc(b.id)}"><span class="bd-mine-pic" aria-hidden="true">${/^data:image\/(png|webp|jpeg);base64,[A-Za-z0-9+/=]+$/.test(b.pic || '') ? `<img src="${b.pic}" alt="">` : ''}</span>`
      + `<span class="bd-mine-t"><input type="text" class="bd-mine-name" id="bd-mine-name-${host.esc(b.id)}" data-bd-mine="${host.esc(b.id)}" maxlength="40" value="${host.esc(b.name)}" aria-label="${x(host, 'bdRename')}"><small>${host.esc(when(b.at))}${b.code ? host.esc(mineAbout(host, b)) : ' · ' + x(host, 'bdAllGame')}</small></span>`
      + `<span class="bd-mine-b"><button type="button" class="ch-more" id="bd-mine-load-${host.esc(b.id)}" data-action="bdMineLoad" data-id="${host.esc(b.id)}" ${dis ? 'disabled' : ''}>${x(host, 'bdLoad')}</button><button type="button" class="bd-ibtn small" id="bd-mine-del-${host.esc(b.id)}" data-action="bdMineDel" data-id="${host.esc(b.id)}" aria-label="${x(host, 'bdDelete', {name: b.name})}" title="${x(host, 'bdDelete', {name: b.name})}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/></svg></button></span></li>`).join('');
    const save = `<div class="bd-row"><input type="text" class="ch-q" id="bd-mine-new" maxlength="40" autocomplete="off" value="${host.esc(ui.mineName)}" placeholder="${x(host, 'bdNameIt', {who: host.who[n]})}" aria-label="${x(host, 'bdNameIt', {who: host.who[n]})}"><button type="button" class="ch-more" id="bd-mine-save" data-action="bdMineSave">${x(host, 'bdKeep')}</button></div>`;
    const pic = `<section class="bd-sec" aria-labelledby="bd-pic-h"><h3 id="bd-pic-h">${x(host, 'bdPicture')}</h3><p class="muted small">${x(host, 'bdPictureNote')}</p><button type="button" class="ch-more" id="bd-pic" data-action="bdPicture" aria-busy="${!!ui.picBusy}" ${stage && !ui.picBusy ? '' : 'disabled'}>${ui.picBusy ? '<span class="bd-spin" aria-hidden="true"></span> ' : ''}${x(host, 'bdSavePic')}</button></section>`;
    return (ui.adv ? advButton(host, 'saved') : '') + `<section class="bd-sec" aria-labelledby="bd-mine-h"><h3 id="bd-mine-h">${x(host, 'bdMine')}</h3><p class="muted small">${x(host, 'bdMineNote')}</p>${save}${ui.saySaved ? `<p class="bd-ok small" role="status">${host.esc(ui.saySaved)}</p>` : ''}${gone}${items ? `<ul class="bd-mines">${items}</ul>` : `<p class="muted small">${x(host, 'bdMineNone')}</p>`}</section>`
      + (SHARE() ? SHARE().html(host, n, PAGE) + pic + (ui.adv ? '' : advButton(host, 'saved')) : ''
      + (!ui.adv ? pic + advButton(host, 'saved') : `<section class="bd-sec" aria-labelledby="bd-code-h"><h3 id="bd-code-h">${x(host, 'bdCode')}</h3><p class="muted small">${x(host, 'bdCodeNote')}</p>`
      + `<div class="bd-row"><input type="text" class="ch-q mono" id="bd-code-out" readonly value="${host.esc(code)}" placeholder="${x(host, 'bdNoCode')}" aria-label="${x(host, 'bdCodeNow')}"><button type="button" class="ch-more" id="bd-code-copy" data-action="bdCopy" ${code ? '' : 'disabled'}>${x(host, 'bdCopy')}</button></div>`
      + `<label class="bd-lab" for="bd-code-in">${x(host, 'bdPaste')}</label><input type="text" class="ch-q mono" id="bd-code-in" maxlength="${8 + 64 * 9}" autocomplete="off" spellcheck="false" placeholder="SGBODY1-…" value="${host.esc(ui.code)}">`
      + `<div class="bd-row"><button type="button" class="ch-more" id="bd-code-rep" data-action="bdCodeUse" data-how="replace" ${dis || !ui.code ? 'disabled' : ''}>${x(host, 'bdReplace')}</button><button type="button" class="ch-more" id="bd-code-add" data-action="bdCodeUse" data-how="add" ${dis || !ui.code ? 'disabled' : ''}>${x(host, 'bdAdd')}</button></div>`
      + (ui.codeBad ? `<p class="ch-held small" role="alert">${x(host, 'bdCodeBad')}</p>` : '') + (ui.codeOk ? `<p class="bd-ok small" role="status">${host.esc(ui.codeOk)}</p>` : '') + `</section>` + pic));
  }

  // ---- under every tab: Undo, Redo, Surprise me, Reset body; Before -> after; the notes that matter
  const trialTab = () => ui.tab !== 'body';     // 2.0.0: the tabs that are still Trial
  function footer(host, n) {
    const B = api(host), dis = off(host, n), ch = B.changes(n), T = table(host), d = host.barber()?.data, c = charOf(d, n), pick = host.hair(n) || new Map();
    const btn = (action, key, ok, more = '') => `<button type="button" class="ch-more bd-act" id="bd-${key}" data-action="${action}" ${ok ? '' : 'disabled'} ${more}>${x(host, 'bdA_' + key)}</button>`;
    const acts = `<div class="bd-acts">${btn('bdUndo', 'undo', !host.blocked() && hist[n].length > 0)}${btn('bdRedo', 'redo', !host.blocked() && fut[n].length > 0)}${btn('bdRandom', 'random', !dis)}${btn('bdReset', 'reset', !dis && B.canReset(n), `title="${host.esc(B.resetText(n))}"`)}</div>`;
    const hairRows = [...pick].map(([kind, id]) => { const name = offer(d, n, kind).find(o => o.id === id)?.name || id, was = c?.current?.[kind]?.name || '';
      return `<li><span>${host.esc(host.t('bbK' + kind) || kind)}</span><span class="mono">${host.esc(was || '?')} → ${host.esc(name)}</span></li>`; });
    const rows = ch.map(y => { const s = T.find(z => z.id === y.id); return s ? `<li><span>${host.esc(s.label)}</span><span class="mono">${host.esc(y.from ? B.text(s.id, y.from) : say(host, 'bdAsGame'))} → ${host.esc(y.to ? B.text(s.id, y.to) : say(host, 'bdAsGame'))}</span></li>` : ''; }).concat(hairRows).filter(Boolean);
    const list = rows.length ? `<ul class="bd-ba">${rows.slice(0, 8).join('')}${rows.length > 8 ? `<li class="muted">${x(host, 'bdMoreN', {n: rows.length - 8})}</li>` : ''}</ul>` : `<p class="muted small">${x(host, 'bdNoChange')}</p>`;
    const notes = [...(trialTab() ? [say(host, 'bdN_backup')] : []), say(host, 'bdN_load'), say(host, 'bdN_model')];
    const look = B.look(n), lookNow = B.lookNow(n);
    if (look) notes.push(say(host, 'bdN_lookPick', {who: host.who[n], name: look})); else if (lookNow) notes.push(say(host, 'bdN_lookOn', {who: host.who[n], name: lookNow}));
    for (const t of B.notes(n)) if (!(why(host, n) === 'own' && t === B.notes(n)[0])) notes.push(t);
    const noteList = `<ul class="bd-notes">${notes.map(t => `<li>${host.esc(t)}</li>`).join('')}</ul>`;
    return `<div class="bd-foot">${acts}<section class="bd-sec bd-ba-box" id="bd-ba" aria-labelledby="bd-ba-h" aria-live="polite"><h3 id="bd-ba-h">${x(host, 'bdBA')} <small class="muted">${host.esc(host.who[n])}</small></h3>${list}</section>`
      + (ui.adv ? noteList : `<details class="bd-gtk" id="bd-gtk"${ui.gtk ? ' open' : ''}><summary>${x(host, 'bdGtk')} <small>${notes.length}</small></summary>${noteList}</details>`) + `<p class="bd-credits small">${x(host, 'bdCredit')} · ${x(host, 'bdFigCredit')}${trialTab() ? ` · <span class="trial">${host.esc(host.trialTag())}</span>` : ''}</p></div>`;
  }

  // ---- changing: one step, remembered for Undo
  function commit(host, n, kits, replace = false) {                                  // only this page is drawn now, the rest a moment later (host.soft)
    const B = api(host); if (!B || off(host, n)) return false;
    const done = step(host, n, () => B.mute ? B.mute(() => B.set(n, kits, replace)) : B.set(n, kits, replace));
    if (done && B.mute) (host.soft || host.render)();
    return done;
  }
  function showValue(host, s, v) {                                                   // a moving slider's number, fill and label: no draw of the page
    const o = nearest(s, v), el = document.getElementById('bd-sl-' + s.id), out = document.getElementById('bd-v-' + s.id), text = o ? amt(o[0]) : '';
    if (el) { el.style?.setProperty?.('--p', ((v - s.lo) / (s.hi - s.lo)).toFixed(4)); el.setAttribute('aria-valuetext', text); }
    if (out && out.textContent !== text) { out.textContent = text; out.classList?.remove('as'); }
    el?.closest?.('.bd-sl')?.classList?.remove('unset');
  }
  function glideTo(el, from, to, done) {                                             // the thumb settles on the amount the game knows
    glideStop?.();
    if (reduced() || Math.abs(from - to) < 1e-3 || typeof requestAnimationFrame !== 'function') { el.value = String(to); done(); return; }
    const t0 = performance.now(), D = 140, lo = Number(el.min), hi = Number(el.max);
    let over = false;
    const stop = () => { over = true; cancelAnimationFrame(glide); clearTimeout(late); glideStop = null; };
    const end = () => { if (over) return; stop(); el.value = String(to); done(); };
    const f = now => { if (over) return; const k = Math.min(1, (now - t0) / D), e = 1 - Math.pow(1 - k, 3), v = from + (to - from) * e; el.value = String(v); el.style?.setProperty?.('--p', ((v - lo) / (hi - lo)).toFixed(4));
      if (k < 1) glide = requestAnimationFrame(f); else end(); };
    const late = setTimeout(end, D + 120);                                            // a page in the background draws no frames: the pick still counts
    glideStop = stop; glide = requestAnimationFrame(f);
  }
  function masterKits(host, n, key, v, start) {                                      // every part keeps its own difference
    const m = md(n, key), out = {}, d = v - start.mean; if (!m) return out;
    for (const s of table(host).filter(y => m.names.includes(y.name))) {
      const a0 = start.parts[s.id] ?? 0, was = amountNow(host, n, s), to = clamp(a0 + d, s.lo, s.hi), o = nearest(s, to);
      if (!o) continue;
      if (was === null && Math.abs(to - a0) < 0.05) continue;                         // not set, and this part did not move (a 0..1 part pushed below 0)
      if (was === null || o[0] !== was) out[s.id] = o[1];
    }
    return out;
  }
  function liveMaster(host, n, key, v) {
    const m = md(n, key); if (!m) return;
    if (!live || live.master !== key) { live = {master: key, n, start: startOf(host, n, m), values: figValues(host, n)}; if (m.dot) stage?.focus(figName(m.dot), {turn: false}); }
    const d = v - live.start.mean;
    for (const s of table(host).filter(y => m.names.includes(y.name))) live.values[s.fig] = clamp(live.start.parts[s.id] + d, s.lo, s.hi);
    stage?.set(live.values);
    const el = document.getElementById('bd-m-' + key), out = document.getElementById('bd-v-m-' + key), text = amt(Math.round(v * 10) / 10);
    if (el) { el.style?.setProperty?.('--p', ((v - m.lo) / (m.hi - m.lo)).toFixed(4)); el.setAttribute('aria-valuetext', text); }
    if (out && out.textContent !== text) { out.textContent = text; if (m.dot && live.text !== text) { live.text = text; stage?.value(figName(m.dot), text); } }
    el?.closest?.('.bd-sl')?.classList?.remove('unset');
  }
  function surprise(host, n) {                                                         // a believable body: one build, small differences per part
    const T = table(host), r = () => Math.random(), pick = arr => arr[Math.floor(r() * arr.length)];
    const base = pick(QUICK[n]).v, w = (r() - 0.45) * 0.5, m = r() * 0.3, v = {};
    for (const s of T) {
      if (s.group === 'extra') continue;
      const b = Object.hasOwn(base, s.name) ? base[s.name] : null;
      if (WEIGHTS.includes(s.name)) v[s.name] = clamp((b ?? 0) + w + (r() - 0.5) * 0.3, -0.9, 0.9);
      else if (MUSCLES.includes(s.name)) v[s.name] = clamp((b ?? 0.2) + m + (r() - 0.5) * 0.3, 0, 1);
      else if (b !== null) v[s.name] = clamp(b + (r() - 0.5) * 0.4, s.lo, s.hi);
      else if (r() < 0.5) v[s.name] = s.lo + (s.hi - s.lo) * (0.35 + r() * 0.3);
    }
    const out = {}; for (const s of T) if (Object.hasOwn(v, s.name)) { const o = nearest(s, v[s.name]); if (o) out[s.id] = o[1]; }
    return out;
  }
  async function picture(host, n) {                                                   // a PNG of the figure with its body code under it
    if (!stage?.snapshot) return;
    const code = SHARE()?.make(host, n) || api(host).code(n), W0 = 900, H0 = 1200;
    const blob = await stage.snapshot({w: W0, h: H0, who: WHO_KEY[n], values: figValues(host, n), hair: hairSpec(host, n).hair, beard: hairSpec(host, n).beard, ink: TAT()?.ink(host, n) || [], view: 'full'});
    const img = await createImageBitmap(blob), cv = document.createElement('canvas'), lines = code ? code.match(/.{1,64}/g) : [say(host, 'bdAllGame')];
    cv.width = W0; cv.height = H0 + 60 + lines.length * 26; const g = cv.getContext('2d');
    const bg = g.createLinearGradient(0, 0, 0, cv.height); bg.addColorStop(0, '#211340'); bg.addColorStop(1, '#0b0820'); g.fillStyle = bg; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(img, 0, 0, W0, H0);
    g.fillStyle = '#fff5fa'; g.font = '600 22px system-ui, sans-serif'; g.fillText(`${host.who[n]} · AstraXO Body Editor`, 28, H0 + 34);
    g.fillStyle = '#e7dcf6'; g.font = '18px ui-monospace, Consolas, monospace'; lines.forEach((l, i) => g.fillText(l, 28, H0 + 66 + i * 26));
    cv.toBlob(b => { if (!b) return; const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `${host.who[n].toLowerCase()}-body.png`; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }, 'image/png');
  }
  async function smallPic(host, n) {
    if (!stage?.snapshot) return '';
    try { const hs = hairSpec(host, n), b = await stage.snapshot({w: 120, h: 160, who: WHO_KEY[n], values: figValues(host, n), hair: hs.hair, beard: hs.beard, brows: hs.brows, ink: TAT()?.ink(host, n) || [], view: 'full', transparent: true});
      return await new Promise(res => { const f = new FileReader(); f.onload = () => res(String(f.result || '')); f.onerror = () => res(''); f.readAsDataURL(b); }); } catch { return ''; }
  }
  async function quickPics(host) {                                                    // the Quick shapes' pictures, one at a time
    if (!stage?.snapshot || picQueue.running) return;
    picQueue.running = true;
    for (const n of [ui.who, 1 - ui.who]) for (const q of QUICK[n]) {
      const key = n + ':' + q.id; if (pics.has(key)) continue;
      const T = table(host), kits = {}; for (const s of T) if (Object.hasOwn(q.v, s.name)) { const o = nearest(s, q.v[s.name]); if (o) kits[s.id] = o[1]; }
      try { const b = await stage.snapshot({w: 150, h: 200, who: WHO_KEY[n], values: figValues(host, n, kits), view: 'full', transparent: true}); if (b) pics.set(key, URL.createObjectURL(b)); } catch { pics.set(key, ''); }
      if (n === ui.who) { const im = document.querySelector(`#bd-qs-${q.id} .bd-qs-pic`); if (im && pics.get(key)) im.innerHTML = `<img src="${pics.get(key)}" alt="">`; }
    }
    picQueue.running = false;
  }

  // ---- the page's listeners on the app's root (once): hover and focus light the dot, double-click = not set, Before is held
  function hook(root) {
    if (hooked || !root?.addEventListener) return;
    hooked = true;
    const rowOf = el => el?.closest?.('[data-bd-row]');
    const focusRow = el => { const host = hostNow, r = rowOf(el); if (!host || !stage) return; const id = r?.dataset.bdRow, s = id && byId(host, id), m = /^m-/.test(id || '') ? md(ui.who, id.slice(2)) : null;
      for (const y of qa('.bd-sl.hot')) if (y !== r) y.classList?.remove('hot');
      if (s) { r.classList?.add('hot'); stage.focus(s.fig, {turn: true}); } else if (m) { r.classList?.add('hot'); if (!live) stage.focus(m.dot ? figName(m.dot) : null, {turn: true}); } else if (!live) stage.focus(null); };
    root.addEventListener('pointerover', e => { if (e.target.closest?.('#bd-page .bd-right')) focusRow(e.target); });
    root.addEventListener('focusin', e => { if (e.target.closest?.('#bd-page')) focusRow(e.target); });
    root.addEventListener('pointerout', e => { const from = e.target.closest?.('#bd-page .bd-right'); if (from && !e.relatedTarget?.closest?.('#bd-page .bd-right') && !live && stage && document.activeElement?.closest?.('[data-bd-row]') == null) { stage.focus(null); for (const y of qa('.bd-sl.hot')) y.classList?.remove('hot'); } });
    window.addEventListener('keydown', e => { if (e.key === 'Escape' && ui.big && hostNow && !e.defaultPrevented && !root.contains(e.target)) { ui.big = false; redraw(hostNow); } });
    root.addEventListener('click', e => { const d = e.target.closest?.('#bd-gtk > summary')?.parentNode; if (d) ui.gtk = !d.open; });   // "Good to know" stays as it is over a redraw
    root.addEventListener('dblclick', e => { const el = e.target.closest?.('[data-bd-sl]'), host = hostNow; if (!el || !host || el.disabled) return; e.preventDefault(); glideStop?.(); live = null; commit(host, ui.who, {[el.dataset.bdSl]: ''}); });
    const peek = on => { const host = hostNow; if (!host || !stage || ui.peek === on) return; ui.peek = on; const B = api(host); stage.set(figValues(host, ui.who, on ? B.saved(ui.who) : null)); stageSent.set = null; const bi = TAT()?.ink(host, ui.who, on); if (bi) { stageSent.ink = null; void stage.ink?.(bi); } document.getElementById('bd-before')?.setAttribute('aria-pressed', String(on)); document.getElementById('bd-stagebox')?.classList?.toggle('peek', on); };
    root.addEventListener('pointerdown', e => { if (e.target.closest?.('#bd-before')) { e.preventDefault(); peek(true); } if (e.target.closest?.('[data-bd-sl],[data-bd-master]')) { glideStop?.(); pressing = true; } });
    for (const t of ['pointerup', 'pointercancel']) window.addEventListener(t, () => { pressing = false; peek(false); });
    root.addEventListener('keyup', e => { if (e.target.closest?.('#bd-before') && (e.key === ' ' || e.key === 'Enter')) peek(false); });
    root.addEventListener('keydown', e => { if (e.target.closest?.('#bd-before') && (e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); peek(true); } });
  }

  let lateT = 0, pressing = false;
  window.BodyPage = {
    // the app's whole draw, once the figure has settled (null: drop it); never while a slider is held: that draw would put its thumb back
    later(fn) { if (lateT && typeof clearTimeout === "function") clearTimeout(lateT); const go = () => { if (live || pressing) { lateT = setTimeout(go, 250); return; } lateT = 0; fn(); }; lateT = fn ? setTimeout(go, 450) : 0; },
    words: (host, key, vars) => say(host, key, vars),
    stage: () => stage,                                                               // for the self-tests and pictures: the stage in use (or null)
    count(host) { const B = api(host); if (!B) return 0; return [0, 1].reduce((a, n) => { const s = B.sent(n); return a + (s === 'reset' ? 1 : s ? Object.keys(s).length : 0) + (host.hair(n)?.size || 0) + (TAT()?.count(host, n) || 0); }, 0); },
    reset() { for (const n of [0, 1]) { hist[n].length = 0; fut[n].length = 0; } ui.code = ''; ui.codeBad = false; ui.codeOk = ''; ui.mineGone = null; ui.saySaved = ''; live = null; TAT()?.reset(); SHARE()?.reset(); },
    // a body code from another page (Share codes): the Saved tab with the code in its box; the caller opens this page
    paste(text) { SHARE()?.take(text); ui.tab = 'saved'; try { document.querySelector('[data-action="edCat"][data-cat="bodyed"]')?.click(); } catch { /* the page is not there */ } },
    pane,
    after(root, host) {
      hostNow = host; hook(root); TAT()?.hook(root, PAGE);
      const box = document.getElementById('bd-stage-host');
      if (!box) { if (stage) { try { stage.focus(null); stage.spin(false); } catch { /* gone */ } } if (ui.big) { ui.big = false; document.documentElement.classList?.remove('bd-big-on'); } return; }
      if (!host.barber()) host.loadBarber();                                        // the hair the save has, on the figure from the start
      if (TAT() && !host.tats?.()) host.loadTats?.();                               // and the tattoos
      if (!stage) { void makeStage(host); return; }
      if (stage.el.parentNode !== box) { stage.mount(box); stageSent = {}; }
      feed(host);
      if (ui.tab === 'body') void quickPics(host);
      document.documentElement.classList?.toggle('bd-big-on', ui.big);
    },
    action(action, el, host) {
      hostNow = host;
      const n = ui.who, B = api(host);
      if (!B) return false;
      if (/^bdTat/.test(action) && TAT()) return TAT().action(action, el, host, PAGE);
      if (SHARE()?.action(action, el, host, PAGE)) return true;
      switch (action) {
        case 'bdOrig': { const d = host.barber()?.data, c = charOf(d, 0); if (n !== 0 || !c || host.blocked() || host.hairWhy(0) || !Object.entries(ORIG).every(([k, id]) => offer(d, 0, k).some(o => o.id === id))) return true;
          step(host, 0, () => { const m = new Map(host.hair(0) || []); for (const [k, id] of Object.entries(ORIG)) if (c.current?.[k]?.id === id) m.delete(k); else m.set(k, id); host.hairAll(0, [...m]); return true; }); PAGE.soft(host); return true; }
        case 'bdWho': { const w = Number(el.dataset.who); if (w === 0 || w === 1) { ui.who = w; ui.code = ''; ui.codeBad = false; ui.codeOk = ''; ui.saySaved = ''; } break; }
        case 'bdTab': {                                                             // the camera goes where that tab works: hair, beard, the body
          const t = el.dataset.tab; if (!['body', 'hair', 'beard', 'tattoos', 'saved'].includes(t) || t === ui.tab) break;
          TAT()?.leave(); SHARE()?.leave();
          if (t === 'hair' || t === 'beard') { if (!['hair', 'beard'].includes(ui.tab)) ui.bodyView = ui.view; ui.view = t === 'beard' ? 'face' : 'upper'; }
          else if ((ui.tab === 'hair' || ui.tab === 'beard') && ui.bodyView) ui.view = ui.bodyView;
          ui.tab = t; break;
        }
        case 'bdView': if (VIEWS.includes(el.dataset.view)) ui.view = el.dataset.view; stageSent.view = null; break;
        case 'bdTurnL': stage?.turn(-45); return true;
        case 'bdTurnR': stage?.turn(45); return true;
        case 'bdBig': ui.big = !ui.big; break;
        case 'bdAdv': {                                                             // simple view <-> Advanced editing: nothing picked changes
          ui.adv = !ui.adv; if (!ui.adv) ui.big = false;
          try { localStorage.setItem(ADV_KEY, ui.adv ? '1' : '0'); } catch { /* this page only */ }
          stageSent.dots = null; (host.paint || host.render)();
          const b = document.getElementById('bd-adv'); b?.focus?.({preventScroll: true}); b?.scrollIntoView?.({block: 'nearest', behavior: reduced() ? 'auto' : 'smooth'});
          return true;
        }
        case 'bdBefore': return true;                                               // held (pointerdown / Space): see hook()
        case 'bdCompare': if (['off', 'ghost', 'split'].includes(el.dataset.cmp)) ui.compare = el.dataset.cmp; break;
        case 'bdDots': ui.dots = !ui.dots; break;
        case 'bdTape': ui.tape = !ui.tape; break;
        case 'bdSculpt': ui.sculpt = !ui.sculpt; break;
        case 'bdGroup': { const g = el.dataset.group; if (!GROUPS.some(y => y.id === g)) return true; if (ui.open.has(g)) ui.open.delete(g); else { ui.open.add(g); ui.view = GROUPS.find(y => y.id === g).view; } break; }
        case 'bdQuick': { const q = QUICK[n].find(y => y.id === el.dataset.id); if (!q) return true; const kits = {}; for (const s of table(host)) { if (Object.hasOwn(q.v, s.name)) { const o = nearest(s, q.v[s.name]); if (o) kits[s.id] = o[1]; } } commit(host, n, kits, true); return true; }
        case 'bdPreset': { const p = B.presets(n).find(y => y.id === el.dataset.id); if (p) commit(host, n, Object.fromEntries(Object.entries(p.shape).filter(([id, k]) => byId(host, id) && HEX8.test(k))), true); return true; }
        case 'bdPresetsAll': ui.presetsAll = !ui.presetsAll; break;
        case 'bdUndo1': { const id = el.dataset.id; if (byId(host, id)) step(host, n, () => B.undo(n, id)); return true; }
        case 'bdUndo': if (!host.blocked()) back(host, n, hist, fut); return true;
        case 'bdRedo': if (!host.blocked()) back(host, n, fut, hist); return true;
        case 'bdRandom': commit(host, n, surprise(host, n), true); return true;
        case 'bdReset': if (!off(host, n)) step(host, n, () => B.reset(n)); return true;
        case 'bdHair': {
          const kind = el.dataset.kind, id = el.dataset.id, d = host.barber()?.data, c = charOf(d, n);
          if (!c || host.blocked() || host.hairWhy(n) || !offer(d, n, kind).some(o => o.id === id)) return true;
          const m = host.hair(n), now = m?.get(kind), worn = c.current?.[kind]?.id;
          step(host, n, () => { host.hairSet(n, kind, now === id || worn === id ? null : id); return true; });
          return true;
        }
        case 'bdHairF': if (FILTERS.includes(el.dataset.f)) ui.hairF = el.dataset.f; break;
        case 'bdCopy': { const c = B.code(n); if (!c) return true; const done = () => { ui.codeOk = say(host, 'bdCopied'); redraw(host); };
          try { navigator.clipboard.writeText(c).then(done, () => { document.getElementById('bd-code-out')?.select?.(); }); } catch { document.getElementById('bd-code-out')?.select?.(); } return true; }
        case 'bdCodeUse': {
          const got = B.readCode(ui.code); ui.codeOk = '';
          if (!got) { ui.codeBad = true; break; }
          if (commit(host, n, got, el.dataset.how === 'replace')) { ui.code = ''; ui.codeBad = false; ui.codeOk = say(host, el.dataset.how === 'replace' ? 'bdCodeReplaced' : 'bdCodeAdded'); }
          break;
        }
        case 'bdMineSave': {
          const list = mine(), name = (ui.mineName.trim() || say(host, 'bdNameDefault', {who: host.who[n], k: list.filter(b => b.who === n).length + 1})).slice(0, 40);
          const item = {id: 'b' + Date.now().toString(36) + Math.floor(Math.random() * 1e4).toString(36), name, who: n, code: SHARE()?.make(host, n, {name: ui.mineName.trim()}) || B.code(n), pic: '', at: Date.now()};
          if (list.length >= MINE_MOST) { ui.saySaved = say(host, 'bdMineFull', {n: MINE_MOST}); break; }
          ui.saySaved = keepMine([item, ...list]) ? say(host, 'bdKept', {name}) : say(host, 'bdNoStore'); ui.mineName = '';
          void smallPic(host, n).then(pic => { if (!pic) return; const l = mine(), b = l.find(y => y.id === item.id); if (b) { b.pic = pic; keepMine(l); redraw(hostNow); } });
          break;
        }
        case 'bdMineLoad': { const b = mine().find(y => y.id === el.dataset.id); if (!b) return true; if (!b.code) { commit(host, n, {}, true); return true; }
          if (!SHARE()) { const g0 = B.readCode(b.code); if (g0) commit(host, n, g0, true); else { ui.codeBad = true; break; } return true; }
          const got = SHARE()?.read(host, b.code); if (!got || got.error) { ui.saySaved = say(host, 'bcErr_' + (got?.error || 'bad')); break; }
          const r = SHARE().use(host, n, got, 'replace', PAGE, {body: true, hair: true, ink: true, bare: true}); ui.saySaved = r.left.length ? say(host, 'bcLeft', {list: [...new Set(r.left)].join(', ')}) : ''; PAGE.soft(host); return true; }
        case 'bdMineDel': { const l = mine(), k = l.findIndex(y => y.id === el.dataset.id); if (k < 0) return true; ui.mineGone = {...l[k], at0: k}; l.splice(k, 1); keepMine(l); ui.saySaved = ''; break; }
        case 'bdMineUndo': { const g = ui.mineGone; if (g) { const l = mine(), {at0, ...b} = g; l.splice(Math.min(at0, l.length), 0, b); keepMine(l); ui.mineGone = null; } break; }
        case 'bdPicture': if (ui.picBusy) return true; ui.picBusy = true; void picture(host, n).catch(() => {}).finally(() => { ui.picBusy = false; redraw(hostNow); }); break;
        default: return false;
      }
      (host.paint || host.render)();
      return true;
    },
    input(el, host) {
      hostNow = host;
      if (TAT()?.input(el, host, PAGE) || SHARE()?.input(el, host, PAGE)) return true;
      if (el?.dataset?.bdSl !== undefined) {                                         // a slider moving: the figure and its number only
        const s = byId(host, el.dataset.bdSl), n = ui.who; if (!s || off(host, n)) return true;
        const v = clamp(Number(el.value), s.lo, s.hi);
        if (!live || live.id !== s.id) { live = {id: s.id, n, values: figValues(host, n)}; stage?.focus(s.fig, {turn: false}); }
        live.values[s.fig] = v; stage?.set(live.values); const o = nearest(s, v), t = o ? amt(o[0]) : '';
        if (live.text !== t) { live.text = t; stage?.value(s.fig, t); }
        showValue(host, s, v); return true;
      }
      if (el?.dataset?.bdMaster !== undefined) { const key = el.dataset.bdMaster; if (md(ui.who, key) && !off(host, ui.who)) liveMaster(host, ui.who, key, Number(el.value)); return true; }
      if (el?.id === 'bd-code-in') { ui.code = String(el.value).slice(0, 8 + 64 * 9); ui.codeBad = false; ui.codeOk = '';
        for (const id of ['bd-code-rep', 'bd-code-add']) { const b = document.getElementById(id); if (b) b.disabled = !ui.code || off(host, ui.who); } return true; }
      if (el?.id === 'bd-mine-new') { ui.mineName = String(el.value).slice(0, 40); return true; }
      if (el?.id === 'bd-preset-q') { ui.presetQ = String(el.value).slice(0, 40); (host.paint || host.render)(); return true; }
      if (el?.id === 'bd-hair-q' || el?.id === 'bd-beard-q') { ui[el.id === 'bd-hair-q' ? 'hairQ' : 'beardQ'] = String(el.value).slice(0, 40); (host.paint || host.render)(); return true; }
      return false;
    },
    change(el, host) {
      hostNow = host;
      if (SHARE()?.change(el, host, PAGE)) return true;
      if (el?.dataset?.bdSl !== undefined) {                                         // let go: glide to the amount, then it is the pick
        const s = byId(host, el.dataset.bdSl), n = ui.who; if (!s || off(host, n)) return true;
        const v = clamp(Number(el.value), s.lo, s.hi), o = nearest(s, v); if (!o) return true;
        glideTo(el, v, o[0], () => { live = null; if (amountNow(host, n, s) === o[0]) { (host.soft || host.render)(); return; } commit(host, n, {[s.id]: o[1]}); });
        return true;
      }
      if (el?.dataset?.bdMaster !== undefined) {
        const key = el.dataset.bdMaster, n = ui.who; if (!md(n, key) || off(host, n)) return true;
        const v = Number(el.value), start = live?.master === key ? live.start : null; live = null;
        if (start) { const kits = masterKits(host, n, key, v, start); if (Object.keys(kits).length) commit(host, n, kits); else (host.soft || host.render)(); }
        return true;
      }
      if (el?.dataset?.bdPose !== undefined) { if (POSES.includes(el.value)) { ui.pose = el.value; (host.paint || host.render)(); } return true; }
      if (el?.dataset?.bdHpic !== undefined) { ui.hairPic = !!el.checked; (host.paint || host.render)(); return true; }
      if (el?.dataset?.bdMine !== undefined) { const l = mine(), b = l.find(y => y.id === el.dataset.bdMine), name = String(el.value).trim().slice(0, 40); if (b && name) { b.name = name; keepMine(l); } redraw(host); return true; }
      return false;
    },
    // the keyboard: a slider goes amount by amount (Delete: not set), Escape leaves the big view
    key(event, host) {
      hostNow = host;
      const el = event.target;
      if (event.key === 'Escape' && ui.big) { ui.big = false; redraw(host); return true; }
      const id = el?.dataset?.bdSl, mk = el?.dataset?.bdMaster;
      if (id === undefined && mk === undefined) return false;
      const n = ui.who, k = event.key, dir = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 3, PageDown: -3}[k];
      if (!dir && !['Home', 'End', 'Delete', 'Backspace'].includes(k)) return false;
      event.preventDefault?.();
      if (off(host, n)) return true;
      if (mk !== undefined) {
        const m = md(n, mk); if (!m || !dir) return true;
        const start = startOf(host, n, m), kits = masterKits(host, n, mk, clamp(start.mean + dir * m.step, m.lo - 1, m.hi + 1), start);
        if (Object.keys(kits).length) commit(host, n, kits);
        return true;
      }
      const s = byId(host, id); if (!s) return true;
      if (k === 'Delete' || k === 'Backspace') { if (api(host).kit(n, s.id)) commit(host, n, {[s.id]: ''}); return true; }
      const at = (() => { const a = amountNow(host, n, s); return a === null ? -1 : s.opts.findIndex(o => o[0] === a); })();
      let to;
      if (k === 'Home') to = 0; else if (k === 'End') to = s.opts.length - 1;
      else if (at < 0) { const z = s.opts.reduce((b, o, i) => Math.abs(o[0]) < Math.abs(s.opts[b][0]) ? i : b, 0); to = dir > 0 ? (s.opts[z][0] >= 0 ? z : z + 1) : (s.opts[z][0] <= 0 ? z : z - 1); }
      else to = at + dir;
      to = clamp(to, 0, s.opts.length - 1);
      if (to !== at) commit(host, n, {[s.id]: s.opts[to][1]});
      return true;
    }
  };
})();
