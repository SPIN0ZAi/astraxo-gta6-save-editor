'use strict';
// Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
// additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
// Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
// Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
// NotHGM does not make, check or support it. See NOTICE.md.
// 2026-12-10 Completion tab (Trial; the owner: "i want all of these from his source ... in completion tab ... but in our
// font and style and credit him"). What each button picks, when it is off, "Apply again" and "Raise to gold" follow the
// Completion tab of Save Garage 1.56.0 by NotHGM (https://github.com/NotHGM/save-garage, GPL-3.0, ui/app.js); the look is
// ours. The engine runs his modules unchanged (engine/completion.py, engine/sgx), so a pick has exactly his shape.
//   POST /api/completion {slot}               the parts of the save, read when the tab is opened
//   POST /api/completion_again {slot}         the finished lines the same pick would still change, asked after the first paint
//   POST /api/completion_preview {slot, pick} the checklist after the picks; nothing is written
//   POST /api/completion_export {slot, format} 1.2.7: his Export progress (CSV or JSON), a file; nothing is written
// 1.2.7 (2026-12-16; the owner: "copy/port everything useful", "all bug fixes, add the new things he added"): what Save
// Garage 1.63.1 offers beyond 1.56.0, each a Trial with what it does and how sure it is (ui/completion-127.locales.js has
// the words): the card sets left one player short for Don't Touch My Deck and the cards put back, the stunt challenge
// ticks, challenges one by one, the range cheats, story fixes, heist prep, range rewards, street encounters, profile
// awards, optional tasks recorded, the story missions (read only) and Export progress; texts with wrong advice replaced.
// app.js gives its helpers (ctx), draws pane() in the category, and sends body() as /api/patch's 'completion'.
window.CompletionTab = ctx => {
  const {esc, icon, t, tv, money, render} = ctx;
  const x = (key, vars) => esc(tv(key, vars));                                     // a text of this page
  const phrase = s => { const M = window.UI_CX_DATA?.[ctx.lang()]; return M && Object.hasOwn(M, s) ? M[s] : s; };   // a name the engine sends
  const trial = () => `<em class="trial-chip">${esc(t('trialTag'))}</em>`;

  // ---- what each checklist line picks: [kind, part or key, line key] (his LINE_PICK, the lines offered here)
  const LINE_PICK = {
    bankjobs:['rob','robberies','bankjobs'], paydayloans:['rob','robberies','paydayloans'], smashngrabs:['rob','robberies','smashngrabs'],
    stickups:['rob','robberies','stickups'], vaults:['rob','robberies','vaults'], narcotics:['rob','fencing','narcotics'],
    jewelry:['rob','fencing','jewelry'], markedbills:['rob','fencing','markedbills'], vehiclesfenced:['rob','fencing','vehicles'],
    cardsets:['coll','cards'], magazines:['coll','magazines'], styles:['coll','watches'],
    meditation:['feat','activities'], hoops:['feat','hoops'], vehicles:['feat','vehicles'], challenges:['feat','challenges'],
    animals:['comp','animals'], weapons:['comp','weapons'], stunts:['stunts'],
    races:['act','races'], racechallenges:['act','racechallenges'], shootingranges:['act','shootingranges'], videogames:['act','videogames'],
    pool:['act','pool'], minigolf:['act','minigolf'], drones:['act','drones'], bret:['act','bret']};
  // the other lines: read only here, and why
  const LINE_WHY = {story:'cxWhyStory', optionaltasks:'cxWhyTasks', gangs:'cxWhyGangs', waink:'cxWhyWaink', underwater:'cxWhyUnder', kenton:'cxWhyKenton',
    flamingos_or_playlists_1:'cxWhyFlam', flamingos_or_playlists_2:'cxWhyFlam'};
  const EXP_LINES = new Set(['bret']);                                             // offered as an experiment only
  // 2026-12-11: Save Garage 1.57.0's Apply again also names the stunt ticks and the range rewards, which this Completion
  // does not apply (yet), and Bret's decks, which it applies only as an experiment on their own row (EXP_LINES, with the
  // label). Never an "Apply again" for any of them (engine/completion.py NOT_AGAIN leaves them out too)
  // 1.2.7: the stunt ticks and the range rewards are offered now (their folds), so only Bret's stays out
  const NOT_AGAIN = new Set(['bret']);
  const againOf = lines => Object.fromEntries(Object.entries(lines).filter(([k])=>!NOT_AGAIN.has(k)));
  const EXP_COLL = ['bookswaps', 'magazinestyles', 'flamingos'];
  const ME_TESTED = new Set(['collab1010']);                                       // missed events tested on a PS5; any other that can be offered again is an experiment
  const meExp = k => !(ME_TESTED.has(k) || S.C?.missedEvents?.events?.find(e=>e.key === k)?.status === 'tested');
  // 2026-12-11 his two undo repairs (sgx/collectibles2.py WYMAN'S SHELLS and HIDEOUT WATCHES), experiments: the
  // experiment name his apply wants with each, as his page sends it
  const REPAIR = {wyman_shells:'wymanshells', hideout_watches:'hideoutwatches', cards_back:'cardsback'};   // 1.2.7: CARDS BACK (#121)
  const STUNT_TICK = {jumps:'challenges', base:'basePar'};                        // 1.2.7: the tick each stunt type has on the map (#231)
  const FEAT_ALL = {discovery:{categories:'all'}, gyms:{gyms:'all'}, activities:{spots:'all', character:'lucia'},
    hoops:{hoops:'all', scored:true, county_counters:'update'}, vehicles:{count:'min'}, challenges:{categories:'all'}};
  const CATS = [
    ['story', 'cxCatStory', 'cxCatStoryD', 'map', ['story', 'optionaltasks', 'gangs']],
    ['crime', 'cxCatCrime', 'cxCatCrimeD', 'money', ['bankjobs', 'paydayloans', 'smashngrabs', 'stickups', 'vaults', 'narcotics', 'jewelry', 'markedbills', 'vehiclesfenced']],
    ['collect', 'cxCatCollect', 'cxCatCollectD', 'star', ['cardsets', 'magazines', 'styles', 'kenton', 'waink', 'underwater', 'flamingos_or_playlists_1', 'flamingos_or_playlists_2']],
    ['acts', 'cxCatActs', 'cxCatActsD', 'bolt', ['meditation', 'races', 'racechallenges', 'shootingranges', 'videogames', 'pool', 'minigolf', 'hoops', 'drones', 'stunts', 'challenges', 'bret']],
    ['disc', 'cxCatDisc', 'cxCatDiscD', 'search', ['vehicles', 'weapons', 'animals']]];
  const CAT_SEC = {'STORY & TASKS':'story', 'EXPLORATION & ACTIVITIES':'acts', DISCOVERY:'disc'};
  const PART_NAME = {stunts:'cxStunts', compendium:'cxComp', discovery:'cxDisc', challenges:'cxChal', cheats:'cxCh', gyms:'cxGyms', activities:'cxMed', robberies:'cxRob',
    fencing:'cxFence', activities2:'cxActs', hoops:'cxHoops', vehicles:'cxVeh', collectibles:'cxColl', missedEvents:'cxMe', tasks:'cxTasks', gangs:'cxGangs', checklist:'cxChecklist',
    storyFixes:'cxZSf', heistPrep:'cxZHp', rangeRewards:'cxZRr', encounters:'cxZEnc', awards:'cxZAw', sidemissions:'cxZOt', missions:'cxZMi'};
  const SHOWN = ['checklist', 'missedEvents', 'cheats', 'stunts', 'compendium', 'discovery', 'challenges', 'gyms', 'activities', 'robberies', 'fencing', 'activities2', 'hoops', 'vehicles', 'collectibles', 'tasks', 'gangs'];

  // ---- state: the picks and the read data belong to one save; what is open stays while the page is open
  // tk: the stunt types picked only for their ticks; cb: the card sets ticked to put back; ex: the export's last word
  const fresh = () => ({for:'', loading:false, error:'', C:null, again:{}, P:{}, card:null, tk:new Set(), cb:new Set(), ex:'', view:{want:'', sig:'', data:null, busy:false}});
  let S = fresh();
  const ui = {open:new Set(), exp:false, line:{}, cq:'', cf:'', fq:'', fs:''};
  function reset() { S = fresh(); }                                                // another save, or this one read again
  function clear() { S.P = {}; S.card = null; S.tk = new Set(); S.cb = new Set(); S.view.want = S.view.sig = ''; S.view.data = null; }   // Undo all: the picks only
  const copyOf = v => JSON.parse(JSON.stringify(v));

  async function load() {
    const file = ctx.file();
    if (!file || S.for === file && (S.loading || S.C || S.error)) return;
    const keep = S.for === file ? S.P : {};
    const me = S = {...fresh(), P:keep, for:file, loading:true};
    await Promise.resolve();                                                       // never draw inside a draw
    try { me.C = ctx.MOCK ? window.SaveDemo.completion() : await ctx.request('completion', {slot:file}); if (!me.C || typeof me.C !== 'object') throw new Error(t('cxLoadBad')); }
    catch (e) { me.C = null; me.error = e?.detail || e?.code || e?.message || String(e); }
    me.loading = false;
    if (S !== me) return;
    render();
    if (!me.C) return;
    try { me.again = againOf((ctx.MOCK ? window.SaveDemo.completionAgain() : await ctx.request('completion_again', {slot:file}))?.lines || {}); } catch { me.again = {}; }   // no "Apply again" then
    if (S === me && Object.keys(me.again).length) render();
  }

  // ---- the picks (his pickRob, setColl, actPick ... on S.P)
  function pickRob(feat, key, on) {
    const cur = new Set(S.P[feat]?.lines || []);
    if (on) cur.add(key); else cur.delete(key);
    setRob(feat, cur);
  }
  function setRob(feat, cur) { if (cur.size) S.P[feat] = feat === 'robberies' ? {lines:[...cur], vaults:'large'} : {lines:[...cur], character:'lucia'}; else delete S.P[feat]; }
  // the cards' pocket option and whose pocket: kept for this save, so a pick made later keeps them. Off at first
  // 1.2.7 sets: his CARD SETS (one player per set left on the map, the cards given to a pocket: 'give' goes with it)
  const cardOpt = () => S.card ||= {give:false, sets:false, who:S.C?.collectibles?.categories?.find(c=>c.key === 'cards')?.activeCharacter === 'jason' ? 'jason' : 'lucia'};
  function setColl(cats, rep = S.P.collectibles?.repair || []) {
    const o = cardOpt(), cur = [...new Set(cats)], R = [...new Set(rep)].filter(r=>REPAIR[r] && (r !== 'cards_back' || (S.cb.size && !cur.includes('cards'))));
    if (!cur.length && !R.length) { delete S.P.collectibles; return; }
    const sets = o.sets && cur.includes('cards'), exp = cur.filter(k=>EXP_COLL.includes(k)).concat(R.map(r=>REPAIR[r]), sets ? ['cardsets'] : []), give = (o.give || sets) && cur.includes('cards');
    S.P.collectibles = {categories:cur, card_items:o.give || sets ? 'give' : 'skip', watch_items:'skip', ...(give ? {card_character:o.who} : {}), ...(sets ? {cards:'sets_but_one'} : {}), ...(exp.length ? {experimental:exp} : {}), ...(R.length ? {repair:R} : {}),
      ...(R.includes('cards_back') ? {card_sets:[...S.cb]} : {})};
  }
  // "Include experiments" off: every experimental pick out (the collectibles kinds, his repairs, the experimental lines and,
  // 2026-12-11 review 5, the missed events not tested on a PS5). The box decides what "Complete everything" adds; one by one an
  // experiment can still be picked while it is off, and each then says Experimental on its row and in the Review.
  function dropExp() {
    if (S.P.collectibles) setColl(S.P.collectibles.categories.filter(k=>!EXP_COLL.includes(k)), []);
    for (const k of EXP_LINES) if (S.P.activities2?.lines?.includes(k)) pickAct(k, false);
    const me = S.P.missedEvents;
    if (me) { for (const k of Object.keys(me)) if (meExp(k)) delete me[k]; if (!Object.keys(me).length) delete S.P.missedEvents; }
    for (const k of ['rangeRewards', 'encounters', 'awards', 'sidemissions']) delete S.P[k];          // 1.2.7: experiments too
    if (S.P.heistPrep?.towers) { const {towers, ...rest} = S.P.heistPrep; if (Object.keys(rest).length) S.P.heistPrep = rest; else delete S.P.heistPrep; }
  }
  function pickRepair(key, on) {
    if (!REPAIR[key]) return;
    const R = new Set(S.P.collectibles?.repair || []);
    if (on) R.add(key); else R.delete(key);
    setColl(S.P.collectibles?.categories || [], [...R]);
  }
  function pickColl(key, on) {
    const cur = new Set(S.P.collectibles?.categories || []);
    if (on) cur.add(key); else cur.delete(key);
    setColl([...cur]);
  }
  const actLines = () => S.C?.activities2?.lines || [], actLine = k => actLines().find(l=>l.key === k);
  const oldSilver = l => (l?.medals?.silver || 0) > 0 && l.counter > l.done;       // medals Save Garage 1.36 wrote: silver in the game
  const canRaise = l => (l?.belowGold || 0) > 0 && l.counter >= l.of && (l.confidence === 'verified' || oldSilver(l));
  function setAct(cur, courses) {
    if (!cur.size) { delete S.P.activities2; return; }
    const level = {}, conf = k => (actLine(k) || {}).confidence;
    for (const k of cur) level[k] = k === 'vc' || ['verified', 'tested', 'experimental'].includes(conf(k)) || canRaise(actLine(k)) || S.again?.[k]?.choice?.level?.[k] === 'full' ? 'full' : 'counter';
    S.P.activities2 = {lines:[...cur], level, unverified_ok:cur.has('bret') || [...cur].some(k=>level[k] === 'full' && !['verified', 'tested'].includes(conf(k))),
      ...(courses && cur.has('shootingranges') ? {courses} : {})};
  }
  function pickAct(key, on) {
    const cur = new Set(S.P.activities2?.lines || []);
    if (on) cur.add(key); else cur.delete(key);
    setAct(cur, key === 'shootingranges' ? null : S.P.activities2?.courses);      // the ranges as a whole drop a course-by-course pick
  }
  const belowGold = () => (actLine('shootingranges')?.items || []).filter(i=>(i.medal || 0) < 4).map(i=>i.id);
  function pickCourses(ids) {                                                      // null: every course below gold; []: none
    const cur = new Set(S.P.activities2?.lines || []), below = belowGold();
    if (ids && !ids.length) cur.delete('shootingranges'); else cur.add('shootingranges');
    setAct(cur, ids && ids.length && ids.length < below.length ? below.filter(id=>ids.includes(id)) : null);
  }
  const srPicked = () => { const p = S.P.activities2; return new Set(p?.lines?.includes('shootingranges') ? p.courses || belowGold() : []); };
  function pickComp(group, on) {
    const g = new Set(S.P.compendium?.groups || []);
    if (on) g.add(group); else g.delete(group);
    if (g.size) S.P.compendium = {groups:[...g]}; else delete S.P.compendium;
  }
  function pickFeat(feat, on) { if (on) S.P[feat] = copyOf(FEAT_ALL[feat]); else delete S.P[feat]; }
  const openStunts = () => (S.C?.stunts?.groups || []).filter(g=>g.done < g.count).map(g=>g.id);
  // 1.2.7: a type's tick on the map (his stunt challenges, #231) goes in 'options'; only for a type that is picked
  function setStunts(ids, opts = S.P.stunts?.options) {
    const o = Object.fromEntries(Object.entries(opts || {}).filter(([k, v])=>v && ids.some(g=>STUNT_TICK[g] === k)));
    for (const g of [...S.tk]) if (!ids.includes(g)) S.tk.delete(g);
    if (ids.length) S.P.stunts = {groups:[...ids], ...(Object.keys(o).length ? {options:o} : {})}; else delete S.P.stunts;
  }
  function pickTick(g, on) {
    const ids = new Set(S.P.stunts?.groups || []), o = {...(S.P.stunts?.options || {})};
    if (on) { if (!ids.has(g)) S.tk.add(g); ids.add(g); o[STUNT_TICK[g]] = true; }
    else { delete o[STUNT_TICK[g]]; if (S.tk.has(g)) { ids.delete(g); S.tk.delete(g); } }
    setStunts([...ids], o);
  }
  const ticked = g => !!S.P.stunts?.options?.[STUNT_TICK[g]];
  const chalKeys = () => (S.C?.challenges?.categories || []).map(c=>c.key);
  const chalPicked = () => !S.P.challenges?.categories ? [] : S.P.challenges.categories === 'all' ? chalKeys() : S.P.challenges.categories;
  // 1.2.7: single challenges beside whole kinds (his challenges.apply, #308); a kind picked whole takes its singles out
  const chalOne = () => S.P.challenges?.challenges || [];
  function setChal(cats, ids = chalOne()) {
    const whole = new Set(cats === 'all' ? chalKeys() : cats), C = S.C?.challenges?.categories || [];
    const one = [...new Set(ids)].filter(id=>!C.some(c=>whole.has(c.key) && (c.challenges || []).some(q=>q.id === id)));
    if (cats === 'all' || whole.size || one.length) S.P.challenges = {...(cats === 'all' ? {categories:'all'} : whole.size ? {categories:[...whole]} : {}), ...(one.length ? {challenges:one} : {})};
    else delete S.P.challenges;
  }

  function linePicked(key) {
    const p = LINE_PICK[key], P = S.P;
    if (!p) return false;
    if (p[0] === 'rob') return !!P[p[1]]?.lines?.includes(p[2]);
    if (p[0] === 'coll') return !!P.collectibles?.categories?.includes(p[1]);
    if (p[0] === 'act') return !!P.activities2?.lines?.includes(p[1]);
    if (p[0] === 'comp') return !!P.compendium?.groups?.includes(p[1]);
    if (p[0] === 'feat') return p[1] === 'challenges' ? P.challenges?.categories === 'all' : !!P[p[1]];
    return !!P.stunts;
  }
  const collHeld = key => (S.C?.collectibles?.categories || []).find(c=>c.key === key)?.blocked || '';
  const lineHeld = key => LINE_PICK[key]?.[0] === 'coll' ? collHeld(LINE_PICK[key][1]) : '';
  const lineReady = key => { const p = LINE_PICK[key]; return !!p && !!S.C?.[{rob:p[1], coll:'collectibles', act:'activities2', comp:'compendium', stunts:'stunts'}[p[0]] || p[1]]; };
  function setLine(key, on) {
    const p = LINE_PICK[key];
    if (!p || !lineReady(key) || (on && lineHeld(key))) return;
    if (p[0] === 'rob') pickRob(p[1], p[2], on);
    else if (p[0] === 'coll') pickColl(p[1], on);
    else if (p[0] === 'act') pickAct(p[1], on);
    else if (p[0] === 'comp') pickComp(p[1], on);
    else if (p[0] === 'feat') pickFeat(p[1], on);
    else setStunts(on ? openStunts() : []);
  }
  const lines = () => S.C?.checklist?.lines || [];
  const lineFull = l => !!(l && (l.done || (l.percent ?? 0) >= 100));
  const catOf = l => CATS.find(c=>c[4].includes(l.key))?.[0] || CAT_SEC[l.section] || 'acts';
  // a line a category's button completes: still open, not an experiment, readable
  const safe = l => !!LINE_PICK[l.key] && !lineFull(l) && !EXP_LINES.has(l.key) && lineReady(l.key) && !lineHeld(l.key) && (LINE_PICK[l.key][0] !== 'stunts' || openStunts().length > 0);
  const places = () => (S.C?.discovery?.categories || []).filter(c=>c.kind === 'place');
  // every line that can be done, plus map discoveries, gyms and convenience stores; experiments only when asked for
  function pickEverything(withExp) {
    const C = S.C;
    for (const l of lines()) if (LINE_PICK[l.key] && !lineFull(l) && (!EXP_LINES.has(l.key) || withExp)) setLine(l.key, true);
    if (places().some(c=>c.state !== 'complete')) pickFeat('discovery', true);
    if ((C.gyms?.gyms || []).some(g=>!g.owned)) pickFeat('gyms', true);
    if (C.robberies?.lines?.some(l=>l.key === 'convenience' && !l.done)) pickRob('robberies', 'convenience', true);
    if (C.collectibles) for (const k of EXP_COLL) pickColl(k, !!withExp && (C.collectibles.categories || []).some(c=>c.key === k && c.found < c.entries && !c.blocked));
    if (withExp && actLine('bret') && actLine('bret').counter < actLine('bret').of) pickAct('bret', true);
  }

  // ---- how many changes, what Prepare sends, and the Review lines
  const PARTS = ['stunts', 'compendium', 'discovery', 'challenges', 'gyms', 'activities', 'robberies', 'fencing', 'activities2', 'hoops', 'vehicles', 'collectibles',
    'storyFixes', 'heistPrep', 'rangeRewards', 'awards', 'sidemissions', 'encounters'];                   // 1.2.7: the extras
  const cheatsAll = () => S.P.cheats?.cheats === 'all', cheatsHas = () => (S.C?.cheats?.cheats || []).every(c=>c.unlocked && c.trackerDone);
  const count = () => PARTS.filter(k=>S.P[k]).length + Object.keys(S.P.missedEvents || {}).length + (cheatsAll() ? 1 : 0) + (S.P.cheats?.story_flag ? 1 : 0);
  const body = () => count() ? copyOf(S.P) : null;
  const robName = (part, k) => phrase(sentence(S.C?.[part]?.lines?.find(l=>l.key === k)?.label || k));
  function review() {
    const P = S.P, C = S.C || {}, out = [];
    const add = (part, what) => out.push(`<li><span>${x('cxTab')}: ${x(PART_NAME[part])} <small>· ${what.filter(Boolean).map(esc).join(', ')} <span class="trial">${esc(t('reviewTrial'))}</span></small></span><span class="mono"><b>+${Math.max(1, what.length)}</b></span></li>`);
    if (P.stunts) add('stunts', P.stunts.groups.map(g=>phrase(C.stunts?.groups?.find(q=>q.id === g)?.label || g) + (ticked(g) ? ` (${t('cxZTickRv')})` : '')));
    if (P.compendium) add('compendium', P.compendium.groups.map(g=>t(g === 'animals' ? 'cxAnimals' : 'cxWeapons')));
    if (P.discovery) add('discovery', [t('cxEvery')]);
    if (P.challenges) add('challenges', [...chalPicked().map(k=>phrase(C.challenges?.categories?.find(c=>c.key === k)?.label || k)), ...(chalOne().length ? [tv('cxZChalRv', {n:chalOne().length})] : [])]);
    if (P.gyms) add('gyms', [t('cxGymsAll')]);
    if (P.activities) add('activities', [t('cxMedEvery')]);
    if (P.robberies) add('robberies', P.robberies.lines.map(k=>robName('robberies', k)));
    if (P.fencing) add('fencing', P.fencing.lines.map(k=>robName('fencing', k)));
    const expTag = s => `${s} (${t('cxExpTag')})`;                                // every experimental pick says so
    if (P.activities2) add('activities2', P.activities2.lines.map(k=>{ const s = k === 'vc' ? C.activities2?.vc?.label || k : phrase(sentence(actLine(k)?.label || k)) + (k === 'shootingranges' && P.activities2.courses ? ` (${P.activities2.courses.length})` : ''); return EXP_LINES.has(k) ? expTag(s) : s; }));
    if (P.hoops) add('hoops', [t('cxHoopsEvery')]);
    if (P.vehicles) add('vehicles', [t(P.vehicles.count === 'all' ? 'cxDiscAll' : 'cxVehDo')]);
    // the experimental kinds' names say so already, in every language (2026-12-11: this note stood in the middle of the next line and cut
    // "whose pocket" out of the Review; it has its own line now)
    if (P.collectibles) add('collectibles', [...P.collectibles.categories.map(k=>t('cxK_' + k)), ...(P.collectibles.card_character ? [`${t('cxWho')}: ${P.collectibles.card_character === 'jason' ? 'Jason' : 'Lucia'}`] : []),
      ...(P.collectibles.cards ? [`${t('cxZSets')} (${t('cxExpTag')})`] : []),
      ...(P.collectibles.repair || []).map(r=>r === 'cards_back' ? `${tv('cxZBackRv', {n:(P.collectibles.card_sets || []).length})} (${t('cxExpTag')})` : `${t(r === 'wyman_shells' ? 'cxRepRvW' : 'cxRepRvH')} (${t('cxExpTag')})`)]);
    if (cheatsAll() || P.cheats?.story_flag) add('cheats', [...(cheatsAll() ? [tv('cxChAll', {n:C.cheats?.cheats?.length || 62})] : []), ...(P.cheats.story_flag ? [t('cxChFlag')] : [])]);
    if (P.missedEvents) add('missedEvents', Object.keys(P.missedEvents).map(k=>{ const s = C.missedEvents?.events?.find(e=>e.key === k)?.name || k; return meExp(k) ? expTag(s) : s; }));
    // 1.2.7: the extras, each by its name; the experiments say so
    if (P.storyFixes) add('storyFixes', Object.keys(P.storyFixes).map(k=>k === 'raulCall' ? t('cxZSfRaul') : k));
    if (P.heistPrep) add('heistPrep', [...(P.heistPrep.intel ? [t('cxZIntel')] : []), ...(P.heistPrep.towers ? [expTag(tv('cxZTowers', {n:P.heistPrep.towers, of:3}))] : [])]);
    if (P.rangeRewards) add('rangeRewards', [expTag(t('cxZRr'))]);
    if (P.encounters) add('encounters', P.encounters.families.map(id=>expTag(encName(id))));
    if (P.awards) add('awards', [expTag(t('cxZAw'))]);
    if (P.sidemissions) add('sidemissions', [expTag(tv('cxZOtN', {n:P.sidemissions.tasks.length}))]);
    return out.join('');
  }

  // ---- the checklist after the picks so far (nothing is written). One request at a time: the newest pick goes next
  async function preview() {
    const me = S, V = me.view, pick = body(), sig = pick ? JSON.stringify(pick) : '';
    V.want = sig;
    if (!sig) { V.data = null; V.sig = ''; return; }
    if (V.busy || V.sig === sig) return;
    V.busy = true;
    let data = null;
    try { data = ctx.MOCK ? window.SaveDemo.completionPreview(pick) : await ctx.request('completion_preview', {slot:me.for, pick}); } catch { data = null; }
    V.busy = false; V.data = data; V.sig = sig;
    if (S !== me) return;
    if (V.want !== sig) { void preview(); return; }
    if (!ctx.MOCK) render();
  }
  const commit = () => { void preview(); render(); };
  const viewNow = () => S.view.data && !S.view.busy && S.view.sig === S.view.want ? S.view.data : null;

  // ---- drawing
  const sentence = s => {                                                          // the checklist is in capitals: sentence case, names kept
    const v = String(s || ''), letters = v.replace(/[^A-Za-z]/g,''), caps = letters.replace(/[^A-Z]/g,'').length;
    if (!letters || caps / letters.length < .7) return v;
    return (v.charAt(0) + v.slice(1).toLowerCase()).replace(/\bwaink\b/i,'WAiNK').replace(/\bbret's\b/i,'Bret’s').replace(/\bkenton\b/i,'Kenton');
  };
  const pct = v => v == null ? '–' : `${(Math.round(Number(v) * 100) / 100).toLocaleString('en-US')}%`;
  const of = (v, o) => o == null ? (typeof v === 'number' ? pct(v) : '') : o >= 1000 ? tv('cxOf', {n:'$' + money(v), of:'$' + money(o)}) : tv('cxOf', {n:money(v), of:money(o)});
  const clamp = v => Math.max(0, Math.min(100, Number(v) || 0));
  const bar = (now, after = now) => `<span class="cx-bar" aria-hidden="true"><i style="width:${clamp(now).toFixed(2)}%"></i>${after > now ? `<i class="gain" style="width:${(clamp(after) - clamp(now)).toFixed(2)}%"></i>` : ''}</span>`;
  const attrs = data => Object.entries(data || {}).map(([k, v])=>`data-${k}="${esc(v)}"`).join(' ');
  const btn = (label, action, data, cls = '', off = false, id = '') => `<button type="button" class="btn cx-btn ${cls}" ${id ? `id="${esc(id)}"` : ''} data-action="${action}" ${attrs(data)} ${off || ctx.blocked() ? 'disabled' : ''}>${label}</button>`;
  const pill = (text, cls = '') => `<span class="cx-pill ${cls}">${cls.includes('good') ? icon('check') : ''}${text}</span>`;
  const note = (text, cls = '') => `<p class="cx-note ${cls}">${text}</p>`;
  const warn = html => `<div class="cx-warn">${icon('alert')}<div>${html}</div></div>`;
  const more = (id, html) => `<details class="cx-more" id="cx-more-${id}"><summary>${x('cxMoreHelp')}</summary><div>${html}</div></details>`;
  const tested = () => `<span class="cx-tested">${icon('check')}${x('cxSgTested')}</span>`;
  // the one control of a row: picked (what will happen, Undo), done and still updatable, done, or its button
  function control({id, picked, will, undo, add, data, label, vars, done, doneText, again, exp, raise}) {
    const key = 'cx-b-' + id;
    if (picked) return `<span class="cx-will">${icon('check')}${x(will)}</span>${btn(x('cxUndo'), undo, data, 'quiet', false, key)}`;
    if (raise) return btn(x('cxRaise'), add, data, '', false, key);
    if (done && again) return `${pill(x('cxCanUpdate'), 'good')}${btn(x('cxAgain'), add, data, '', false, key)}`;
    if (done) return pill(x(doneText || 'cxDone'), 'good');
    return (exp ? pill(x('cxExpTag'), 'exp') : '') + btn(x(label, vars), add, data, '', false, key);
  }
  const row = (name, help, ctl, extra = '', on = false) => `<div class="cx-row${on ? ' on' : ''}"><div class="cx-row-t"><b>${name}</b>${help ? `<small>${help}</small>` : ''}</div><div class="cx-row-c">${ctl}</div>${extra}</div>`;
  const rows = html => `<div class="cx-rows">${html}</div>`;
  const unread = () => warn(`<p>${x('cxUnread')}</p><p>${x('cxEarly')}</p>`);
  // a section that opens on its own; its body is only drawn while it is open
  function fold(key, ic, title, state, progress, picked, writes, draw) {
    const open = ui.open.has(key);
    return `<section class="cx-fold${open ? ' open' : ''}${picked ? ' on' : ''}"><button type="button" class="cx-fold-h" id="cx-f-${key}" data-action="cxFold" data-k="${key}" aria-expanded="${open}" ${open ? `aria-controls="cx-p-${key}"` : ''}><span class="cx-ic" aria-hidden="true">${icon(ic)}</span><span class="cx-fold-t"><b>${title}</b>${writes ? trial() : ''}</span>${picked ? `<span class="cx-fold-p">${icon('check')}${x('cxPicked')}</span>` : ''}<span class="cx-fold-s">${state}</span>${progress == null ? '' : bar(progress)}<span class="cx-chev" aria-hidden="true">${icon('chevron')}</span></button>${open ? `<div class="cx-fold-b" id="cx-p-${key}">${draw()}</div>` : ''}</section>`;
  }
  const part = (key, ic, state, progress, picked, draw, writes = true) => S.C[key] && !S.C[key].problem ? fold(key, ic, x(PART_NAME[key]), state(S.C[key]), progress ? progress(S.C[key]) : null, picked, writes, () => draw(S.C[key]))
    : fold(key, ic, x(PART_NAME[key]), x('cxUnread'), null, false, writes, unread);
  const ratio = (n, o) => o ? n / o * 100 : 0;

  function hero() {
    const ck = S.C.checklist, V = viewNow(), n = count(), now = ck?.overall ? ck.overall.stored ?? ck.overall.computed : null;
    const after = n && V?.ok ? V.overall?.computed : null, on = lines().filter(l=>linePicked(l.key)).length;
    const other = n > new Set(lines().filter(l=>linePicked(l.key)).map(l=>({rob:LINE_PICK[l.key][1], coll:'collectibles', act:'activities2', comp:'compendium', stunts:'stunts'}[LINE_PICK[l.key][0]] || LINE_PICK[l.key][1]))).size;
    const busy = n > 0 && !V && (S.view.busy || S.view.sig !== S.view.want);
    const refused = n && V && V.ok === false ? `<div class="cx-warn bad" role="alert" id="cx-refused">${icon('alert')}<div>${V.part ? `<p>${x('cxRefused')} <b>${x(PART_NAME[V.part] || 'cxTab')}</b>${V.detail || V.code ? ` <small class="mono">${esc([V.code, V.detail].filter(Boolean).join(' · '))}</small>` : ''}</p>${btn(x('cxUndoThis'), 'cxUndoPart', {f:V.part}, 'quiet', false, 'cx-b-undopart')}` : `<p>${x('cxRefusedAll')}</p>`}</div></div>` : '';
    return `<section class="cx-hero"><div class="cx-hero-top"><div class="cx-nums"><div class="cx-num"><small>${x('cxNow')}</small><b>${pct(now)}</b></div><span class="cx-arrow" aria-hidden="true">→</span><div class="cx-num after${after != null ? ' on' : ''}" id="cx-after"><small>${x('cxAfter')}</small><b>${!n ? '–' : busy ? '…' : pct(after)}</b>${busy ? `<em>${x('cxWorking')}</em>` : ''}</div></div>
      <div class="cx-hero-b">${btn(x(ui.exp ? 'cxAllExp' : 'cxAll'), 'cxAll', {}, 'main', false, 'cx-all')}${n ? btn(x('cxClear'), 'cxClear', {}, 'quiet', false, 'cx-clear') : ''}<label class="cx-check"><input type="checkbox" id="cx-exp" data-cx="exp" ${ui.exp ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${x('cxExp')}</span></label></div></div>
      ${bar(now || 0, after ?? (now || 0))}
      <p class="cx-state${n ? ' on' : ''}" role="status">${n ? `${on ? x('cxLinesPicked', {n:money(on)}) + ' ' : ''}${other ? x('cxOther') + ' ' : ''}${x('cxApply', {button:t('generate')})}` : x('cxNothing')}</p>
      ${refused}
      <p class="cx-note">${x('cxSafe')} ${ui.exp ? x('cxExpRisk') : ''}</p>${warn(`<p>${x('cxTrophy')}</p>`)}${more('hero', `<p>${x('cxHow')}</p><p>${x('cxHigher')}</p>`)}</section>`;
  }

  function lineRow(l, a) {
    const p = LINE_PICK[l.key], full = lineFull(l), picked = linePicked(l.key), exp = EXP_LINES.has(l.key), al = p?.[0] === 'act' ? actLine(p[1]) : null;
    const raise = full && canRaise(al), again = full && !raise && lineReady(l.key) && S.again?.[l.key], moved = a && a.value !== l.value;
    const absent = Array.isArray(al?.records) ? al.records.filter(r=>r && r.present === false).length : 0;
    let ctl, extra = '';
    if (!p) ctl = full ? pill(x('cxDone'), 'good') : `<span class="cx-why">${x(LINE_WHY[l.key] || 'cxReadOnly')}</span>`;
    else if (!full && (!lineReady(l.key) || lineHeld(l.key))) ctl = `<span class="cx-why">${x('cxUnread')}</span>`;
    else ctl = control({id:'line-' + l.key, picked:picked && (!full || raise || !!again), will:again ? 'cxWillComp' : 'cxPicked', undo:'cxLine', add:'cxLine', data:{k:l.key}, label:exp ? 'cxTry' : 'cxDo', done:full, again:!!again, raise, exp:exp && !full});
    if (absent && (full || picked)) extra += `<p class="cx-row-x">${x(absent === 1 ? 'cxRec1' : 'cxRecN', {n:money(absent), of:money(al.records.length)})} ${x('cxRecWhy')}</p>`;
    if (l.key === 'cardsets' && !full) extra += `<p class="cx-row-x">${x('cxZCardHint')}</p>`;         // 1.2.7: the advice that was wrong (#453, #482)
    if (again && !picked) extra += `<p class="cx-row-x">${x('cxAgainWhy')}</p>`;
    const facts = [`<span class="cx-v">${esc(of(l.value, l.of))}${moved ? ` <b>→ ${esc(of(a.value, a.of))}</b>` : ''}</span>`, `<span>${x('cxWorth', {p:l.weight + '%'})}</span>`, l.grade === 'partial' ? `<span>${x('cxPartOnly')}</span>` : '', l.itemsAgree === false ? `<span class="bad">${x('cxNoItems')}</span>` : ''].join('');
    return `<li class="cx-line${picked ? ' on' : ''}${full ? ' done' : ''}" data-cx-line="${esc(l.key)}"><div class="cx-row-t"><b>${esc(phrase(sentence(l.label)))}</b>${bar(l.percent ?? (full ? 100 : 0), moved ? a.percent ?? 0 : undefined)}<small class="cx-facts">${facts}</small></div><div class="cx-row-c">${ctl}</div>${extra}</li>`;
  }
  function checklist() {
    const ck = S.C.checklist;
    if (!ck?.lines) return warn(`<p>${x('cxLoadBad')}</p>`);
    const V = viewNow(), after = V?.ok ? Object.fromEntries((V.lines || []).map(l=>[l.key, l])) : {}, off = (ck.items?.disagree || []).length;
    const card = ([key, title, text, ic]) => {
      const list = ck.lines.filter(l=>catOf(l) === key), n = list.length;
      if (!n) return '';
      const w = list.reduce((s, l)=>s + (l.weight || 0), 0) || n, pc = l => clamp(l.percent ?? (lineFull(l) ? 100 : 0)), avg = get => list.reduce((s, l)=>s + (l.weight || 1) * pc(get(l)), 0) / w;
      const now = avg(l=>l), aft = avg(l=>after[l.key] || l), done = list.filter(lineFull).length, doneA = list.filter(l=>lineFull(after[l.key] || l)).length;
      const open = list.filter(l=>safe(l) && !linePicked(l.key)), picked = list.filter(l=>linePicked(l.key)), shown = ui.open.has('cat-' + key), f = ui.line[key] || '';
      const act = open.length ? btn(open.length === 1 ? x('cxComplete1') : x('cxCompleteN', {n:open.length}), 'cxCat', {k:key, v:'on'}, '', false, 'cx-cat-' + key)
        : picked.length ? btn(x('cxUndo'), 'cxCat', {k:key, v:'off'}, 'quiet', false, 'cx-cat-' + key) : done === n ? pill(x('cxAllDone'), 'good') : `<span class="cx-why">${x('cxNoSafe')}</span>`;
      const seg = n > 5 ? `<div class="cx-seg" role="group" aria-label="${x('cxWhich')}">${[['', 'cxFAll'], ['left', 'cxFLeft'], ['done', 'cxFDone']].map(([v, k])=>`<button type="button" id="cx-seg-${key}-${v || 'all'}" data-action="cxFilter" data-k="${key}" data-v="${v}" aria-pressed="${f === v}">${x(k)}</button>`).join('')}</div>` : '';
      return `<section class="cx-card${picked.length ? ' on' : ''}${shown ? ' open' : ''}" id="cx-card-${key}"><div class="cx-card-h"><span class="cx-ic" aria-hidden="true">${icon(ic)}</span><h4>${x(title)}${key === 'story' ? '' : trial()}</h4><span class="cx-of">${x('cxOfDone', {n:done, of:n})}</span></div><p class="cx-card-d">${x(text)}</p>${bar(now, aft)}${key === 'collect' ? warn(`<p>${x('cxCollWarn')}</p>`) : ''}${doneA > done ? `<p class="cx-gain">${x('cxAfterN', {n:doneA, of:n})}</p>` : ''}<div class="cx-card-a">${act}${picked.length ? `<span class="cx-will">${icon('check')}${x('cxPickedN', {n:picked.length})}</span>` : ''}</div>
        <button type="button" class="cx-see" id="cx-see-${key}" data-action="cxFold" data-k="cat-${key}" aria-expanded="${shown}">${icon('chevron')}<span>${x('cxSee', {n})}</span></button>${shown ? `${seg}<ul class="cx-lines">${list.filter(l=>!f || f === (lineFull(l) ? 'done' : 'left')).map(l=>lineRow(l, after[l.key])).join('')}</ul>` : ''}</section>`;
    };
    return (off ? warn(`<p>${off === 1 ? x('cxDisagree1') : x('cxDisagreeN', {n:off})}</p>`) : '') + `<div class="cx-cards">${CATS.map(card).join('')}</div>`;
  }

  // ---- missed events (his socialposts.py): a post event is offered again by marking its post read; No Paws Clause by
  // putting back the records from before it was missed; the others are only shown
  function missed(C) {
    const D = S.P.missedEvents || {}, offerable = e => e.canReoffer ?? (e.kind === 'post' && e.present);
    const card = e => {
      const on = !!D[e.key], post = e.kind === 'post', can = offerable(e), st = e.state || (post ? (e.present ? (e.alreadyOn ? 'opened' : 'unopened') : 'not_reached') : 'unknown');
      const text = post && ['missed', 'unopened'].includes(st) ? t('cxEp_' + st) : t('cxE_' + st) || t('cxE_unknown');
      const radio = (m, a, b) => `<label class="cx-check"><input type="radio" name="cx-me-${esc(e.key)}" id="cx-me-${esc(e.key)}-${m}" data-cx="mode" data-k="${esc(e.key)}" data-v="${m}" ${(D[e.key] || C.default) === m ? 'checked' : ''}><span>${x(a)}<small>${x(b)}</small></span></label>`;
      const help = t('cxH_' + e.key);
      const bodyHtml = can ? `<label class="cx-check big"><input type="checkbox" id="cx-ev-${esc(e.key)}" data-cx="event" data-k="${esc(e.key)}" data-v="${post ? 'post' : 'record'}" ${on ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${x('cxMeOffer')}</span></label>${on ? `<p class="cx-will">${icon('check')}${x('cxMeWill')}</p>${e.murals > 0 ? note(x('cxMeMurals', {n:e.murals}) + ' ' + trial()) : ''}${post ? `<div class="cx-radios">${radio('read', 'cxMeRead', 'cxMeReadD')}${radio('delivered', 'cxMeDel', 'cxMeDelD')}</div>` : ''}` : ''}${e.key === 'noPawsClause' ? ['cxMePaws1', 'cxMePaws2', 'cxMePaws3'].map(k=>note(x(k))).join('') : ''}`
        : st === 'missed' && !post ? note(x(e.alreadyOn && e.key === 'noPawsClause' ? 'cxMePawsAgain' : 'cxMeNoWay')) : '';
      return `<article class="cx-event${on ? ' on' : ''}${can ? ' can' : ''}" data-cx-event="${esc(e.key)}"><div class="cx-event-h"><h4>${esc(e.name)}</h4>${can ? (ME_TESTED.has(e.key) || e.status === 'tested' ? tested() : pill(x('cxExpTag'), 'exp')) : ''}</div>${help ? note(esc(help)) : ''}<p class="cx-ev-st ${st === 'missed' ? 'bad' : ''}">${esc(st === 'done' && e.key === 'noPawsClause' ? t('cxMePawsDone') : text)}</p>${bodyHtml}</article>`;
    };
    return `${note(x('cxMeD'))}${more('me', `<p>${x('cxMeMore')}</p>`)}<div class="cx-events">${(C.events || []).map(card).join('')}</div>${note(x('cxMeFoot'))}`;
  }

  // ---- cheats: one pick unlocks them all (his engine does them as a set); the names are the game's own
  const ARROW = {UP:['↑', 'cxUP'], DOWN:['↓', 'cxDOWN'], LEFT:['←', 'cxLEFT'], RIGHT:['→', 'cxRIGHT']};
  const pad = keys => `<ol class="cx-pad">${(keys || []).filter(k=>ARROW[k]).map(k=>`<li><span aria-hidden="true">${ARROW[k][0]}</span><span class="screen-reader">${x(ARROW[k][1])}</span></li>`).join('')}</ol>`;
  function cheatList() {
    const all = cheatsAll(), q = ui.cq.trim().toLowerCase();
    const list = (S.C.cheats?.cheats || []).filter(c=>(!ui.cf || (ui.cf === 'open') === !!c.unlocked) && (!q || [c.name, c.effect, c.condition, phrase(c.effect || ''), phrase(c.condition || '')].join(' ').toLowerCase().includes(q)));
    return list.map(c=>`<li class="cx-cheat${c.unlocked ? ' open' : all ? ' on' : ''}"><div class="cx-cheat-h"><b>${esc(c.name)}</b>${c.unlocked ? pill(x('cxUnlocked'), 'good') : all ? pill(x('cxChWillS'), 'will') : ''}</div>${c.effect ? `<p>${esc(phrase(c.effect))}</p>` : ''}${pad(c.buttons)}${c.condition ? `<p class="cx-cond"><b>${x('cxChTo')}</b> ${esc(phrase(c.condition))}</p>` : ''}</li>`).join('') || `<li class="cx-empty">${x('cxChNo')}</li>`;
  }
  function cheats(C) {
    const has = cheatsHas(), n = C.cheats.length;
    const act = control({id:'cheats', picked:cheatsAll() && !has, will:'cxChWill', undo:'cxCheatsUndo', add:'cxCheats', data:{}, done:has, doneText:'cxChHas', label:'cxChAll'}).replace('{n}', money(n));
    const seg = [['', 'cxFAll'], ['locked', 'cxChLocked'], ['open', 'cxUnlocked']].map(([v, k])=>`<button type="button" id="cx-chf-${v || 'all'}" data-action="cxCheatF" data-v="${v}" aria-pressed="${ui.cf === v}">${x(k)}</button>`).join('');
    return `<div class="cx-intro">${note(x('cxChD'))}${tested()}</div><div class="cx-cheat-a">${act}${C.storyFlag?.set ? '' : `<label class="cx-check"><input type="checkbox" id="cx-flag" data-cx="flag" ${S.P.cheats?.story_flag ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${x('cxChFlag')}<small>${x('cxChFlagD')}</small></span></label>`}</div>
      ${warn(`<p>${x('cxChWarn')}</p>`)}<p class="cx-note how">${x('cxChHow')}</p>
      <div class="cx-find"><label class="cx-search">${icon('search')}<span class="screen-reader">${x('cxChQ')}</span><input class="text-input" type="search" id="cx-cheat-q" data-cx="cq" placeholder="${x('cxChQ')}" value="${esc(ui.cq)}" autocomplete="off" spellcheck="false"></label><div class="cx-seg" role="group">${seg}</div></div>
      <ul class="cx-cheats" id="cx-cheats">${cheatList()}</ul>`;
  }

  // ---- every option, part by part
  function stunts(C) {
    const on = new Set(S.P.stunts?.groups || []), left = C.groups.filter(g=>g.done < g.count && !on.has(g.id)).length;
    return `${note(x('cxStuntsD', {n:money(C.for100), u:C.uniqueTotal == null ? '–' : money(C.uniqueTotal)}) + ' ' + x('cxStuntsMore'))}${left > 1 ? btn(x('cxStuntsAll'), 'cxStunt', {g:'all'}, '', false, 'cx-b-stunt-all') : ''}${rows(C.groups.map(g=>row(esc(phrase(g.label)), x('cxInSave', {n:money(g.done), of:money(g.count)}),
      control({id:'stunt-' + g.id, picked:on.has(g.id) && !S.tk.has(g.id), will:'cxWillComp', undo:'cxStuntUndo', add:'cxStunt', data:{g:g.id}, label:'cxMarkAll', done:g.done >= g.count, doneText:'cxAllDone'}), '', on.has(g.id) && !S.tk.has(g.id))).join(''))}${ticks(C)}`;
  }
  // 1.2.7 his stunt challenges on the map (savedit STUNT_OPTIONS; #231, tested on a PS5 by a player): the stunt jumps'
  // challenge box and the base jumps' Par Time Beaten, ticked the way the game ticks them; "Apply again" when his reapply
  // finds stunts an editor marked done without the tick
  function ticks(C) {
    const list = (C.groups || []).filter(g=>STUNT_TICK[g.id] && g.count && g.doneExtra != null), again = S.again?.stuntTicks?.choice;
    if (!list.length) return '';
    const one = g => { const left = g.count - g.doneExtra, on = ticked(g.id), tAgain = again && (again.groups || []).includes(g.id);
      return row(`${x(g.id === 'jumps' ? 'cxZTickJ' : 'cxZTickB', {n:money(g.doneExtra), of:money(g.count)})} ${trial()}`, '', control({id:'tick-' + g.id, picked:on, will:'cxZTickWill', undo:'cxTickUndo', add:'cxTick', data:{g:g.id},
        label:'cxZTickDo', vars:{n:money(left)}, done:!left && !tAgain, doneText:'cxAllDone', again:!left && !!tAgain}), '', on); };
    return `<div class="cx-sub"><h5>${x('cxZTickH')}</h5>${note(x('cxZTickD'))}${rows(list.map(one).join(''))}</div>`;
  }
  const compTypes = C => (C.types || []).filter(q=>q.group === 'animals' || q.group === 'weapons');
  function compendium(C) {
    const on = new Set(S.P.compendium?.groups || []);
    return `${note(x('cxCompD'))}${rows(compTypes(C).map(q=>row(x(q.group === 'animals' ? 'cxAnimals' : 'cxWeapons'), x('cxDiscN', {n:money(q.discovered), of:money(q.candidates)}),
      control({id:'comp-' + q.group, picked:on.has(q.group), will:'cxWillDisc', undo:'cxUndo', add:'cxAdd', data:{f:'compendium', v:q.group}, label:'cxMarkDisc', done:q.discovered >= q.candidates, doneText:'cxAllDisc'}), '', on.has(q.group))).join(''))}`;
  }
  function discovery() {
    const list = places(), left = list.filter(p=>p.state !== 'complete');
    return `<div class="cx-intro">${note(x('cxDiscD', {n:list.length - left.length, of:list.length}) + ' ' + x('cxDiscMore'))}${tested()}</div>${rows(row(x('cxEvery'), left.length ? '' : x('cxAllDone'), control({id:'discovery', picked:!!S.P.discovery, will:'cxWillPlaces', undo:'cxUndo', add:'cxAdd', data:{f:'discovery', v:'all'}, label:'cxDiscAll', done:!left.length, doneText:'cxAllDisc'}),
      left.length ? `<ul class="cx-chips">${left.map(p=>`<li>${esc(p.label)} <b>${money(p.found)}/${money(p.locations)}</b></li>`).join('')}</ul>` : '', !!S.P.discovery))}`;
  }
  function challenges(C) {
    const on = new Set(chalPicked());
    return `${note(x('cxChalD', {n:money(C.done ?? 0)}) + ' ' + x('cxChalMore'))}${C.categories.some(c=>c.done < c.of && !on.has(c.key)) ? btn(x('cxChalAll'), 'cxAdd', {f:'challenges', v:'all'}, '', false, 'cx-b-chal-all') : ''}${rows(C.categories.map(c=>row(esc(phrase(c.label)), x('cxCompleted', {n:c.done, of:c.of}),
      control({id:'chal-' + c.key, picked:on.has(c.key), will:'cxWillComp', undo:'cxUndo', add:'cxAdd', data:{f:'challenges', v:c.key}, label:'cxDo', done:c.done >= c.of, doneText:'cxAllDone'}), singles(c, on.has(c.key)), on.has(c.key))).join(''))}`;
  }
  // 1.2.7: a kind's open challenges one by one (his #308), with their names where the game's text has one
  function singles(c, whole) {
    const open = (c.challenges || []).filter(q=>!q.done), k = 'chal-' + c.key, shown = ui.open.has(k), one = new Set(chalOne());
    if (!open.length || whole) return '';
    const n = open.filter(q=>one.has(q.id)).length;
    return `<div class="cx-courses"><button type="button" class="cx-see" id="cx-one-${esc(c.key)}" data-action="cxFold" data-k="${esc(k)}" aria-expanded="${shown}">${icon('chevron')}<span>${x('cxZChalOne')}</span>${n ? ` <b>${x('cxPickedN', {n})}</b>` : ''} ${trial()}</button>${shown ? `<ul class="cx-chips">${open.map(q=>`<li><label class="cx-check"><input type="checkbox" id="cx-ch-${esc(q.id)}" data-cx="chal" data-k="${esc(q.id)}" ${one.has(q.id) ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${esc(q.title || tv('cxZChalN', {n:q.n}))}${q.description ? `<small>${esc(q.description)}</small>` : ''}</span></label></li>`).join('')}</ul>` : ''}</div>`;
  }
  function gyms(C) {
    const list = C.gyms || [], n = list.filter(g=>g.owned).length;
    return `<div class="cx-intro">${note(x('cxGymsD', {n}) + ' ' + x('cxGymsMore'))}${tested()}</div>${rows(row(x('cxGymsAll'), x('cxOf', {n, of:list.length}), control({id:'gyms', picked:!!S.P.gyms, will:'cxWillAdd', undo:'cxUndo', add:'cxAdd', data:{f:'gyms', v:'all'}, label:'cxAddAll', done:n >= list.length, doneText:'cxAllOwned'}),
      `<ul class="cx-chips">${list.map(g=>`<li class="${g.owned ? 'good' : ''}">${esc(g.label)}${g.owned ? ` <small>${x('cxOwned')}</small>` : g.grade !== 'confirmed' ? ` <small>${x('cxNotSeen')}</small>` : ''}</li>`).join('')}</ul>`, !!S.P.gyms))}`;
  }
  function meditation(C) {
    const m = C.meditation;
    return `${note(x('cxMedD', {n:m.done, of:m.total}) + ' ' + x('cxMedMore'))}${rows(row(x('cxMedEvery'), x('cxOfDone', {n:m.done, of:m.total}), control({id:'activities', picked:!!S.P.activities, will:'cxWillComp', undo:'cxUndo', add:'cxAdd', data:{f:'activities', v:'all'}, label:'cxDoAll', done:m.done >= m.total, doneText:'cxAllDone'}), '', !!S.P.activities))}`;
  }
  // robberies and fencing: each line marked as the game records it
  function robLines(feat, C, intro) {
    const on = new Set(S.P[feat]?.lines || []), open = C.lines.filter(l=>!l.done && !on.has(l.key));
    return `${intro}${open.length > 1 ? btn(x('cxDoAll'), 'cxRob', {f:feat, v:'all'}, '', false, `cx-b-${feat}-all`) : ''}${rows(C.lines.map(l=>row(esc(phrase(sentence(l.label))), esc(of(l.value, l.of)), control({id:`${feat}-${l.key}`, picked:on.has(l.key), will:'cxWillComp', undo:'cxRobUndo', add:'cxRob', data:{f:feat, v:l.key}, label:'cxDo', done:l.done, again:!!S.again?.[feat === 'fencing' && l.key === 'vehicles' ? 'vehiclesfenced' : l.key]}), '', on.has(l.key))).join(''))}`;
  }
  const robberies = C => robLines('robberies', C, note(x('cxRobD')) + more('rob', `<p>${x('cxRobMore', {n:C.vaultBanks?.length ?? 5, of:C.lines.find(l=>l.key === 'vaults')?.of ?? 8, v:C.likelyVaults?.length ?? 13})}</p>`));
  const fencing = C => robLines('fencing', C, note(x('cxFenceD') + ' ' + x('cxFenceMore')));
  function courses(l) {
    const on = srPicked(), below = new Set(belowGold()), n = [...below].filter(id=>on.has(id)).length, open = ui.open.has('courses');
    const course = i => { const gold = (i.medal || 0) >= 4, tick = gold || on.has(i.id);
      return `<li><label class="cx-course${gold ? ' gold' : tick ? ' on' : ''}"><input type="checkbox" id="cx-sr-${esc(i.id.replace('/', '-'))}" data-cx="sr" data-k="${esc(i.id)}" ${tick ? 'checked' : ''} ${gold || ctx.blocked() ? 'disabled' : ''}><span>${x('cxT_' + i.tier)}</span><small class="m-${esc(i.medalName || 'none')}">${x('cxM_' + (i.medalName || 'none'))}</small></label></li>`; };
    const range = r => { const list = l.items.filter(i=>i.range === r); return `<div class="cx-range"><h6>${esc(list[0].rangeLabel || r)}</h6><ul>${list.map(course).join('')}</ul></div>`; };
    return `<div class="cx-courses"><button type="button" class="cx-see" id="cx-courses" data-action="cxFold" data-k="courses" aria-expanded="${open}">${icon('chevron')}<span>${x('cxCourses')}</span>${n ? ` <b>${x('cxPickedN', {n})}</b>` : ''}</button>${open ? `${note(x('cxCoursesD'))}<div class="cx-acts">${btn(x('cxPickAll'), 'cxSrAll', {}, '', !below.size || n >= below.size, 'cx-sr-all')}${btn(x('cxNone'), 'cxSrNone', {}, 'quiet', !n, 'cx-sr-none')}</div>${(l.venues || []).map(v=>`<h5>${esc(v.label)}</h5><div class="cx-ranges">${[...new Set(l.items.filter(i=>i.venue === v.id).map(i=>i.range))].map(range).join('')}</div>`).join('')}` : ''}</div>`;
  }
  function activities(C) {
    const on = new Set(S.P.activities2?.lines || []), open = C.lines.filter(l=>!l.done_line && l.counter < l.of && !on.has(l.key) && l.key !== 'bret');
    // 1.2.7: the range rewards come per range on quit or fail, not on a finish (his #378, #390); a slower race challenge
    // sets its medal back (#278); the range cheats come with the gold (his RANGE CHEATS, #366)
    const help = l => l.key === 'shootingranges' ? ['cxHSr', 'cxHSr2', 'cxZHSr3', 'cxZCheats'] : l.confidence === 'verified' ? ['cxHPlayed'] : l.key === 'races' ? ['cxHRaces', 'cxHRacesT'] : l.key === 'drones' ? ['cxHDrones', 'cxHDronesT'] : l.key === 'bret' ? ['cxHBret'] : l.key === 'racechallenges' ? ['cxHCount', 'cxZRaceSlow'] : ['cxHCount'];
    const cheatsNow = l => { const it = l.cheats?.items || []; return it.length ? ' ' + x('cxZCheatsHas', {n:it.filter(i=>i.unlocked).length}) : ''; };
    const line = l => { const k = l.key, some = k === 'shootingranges' && S.P.activities2?.courses?.length;
      let ctl = control({id:'act-' + k, picked:on.has(k), will:'cxWillComp', undo:'cxActUndo', add:'cxAct', data:{v:k}, label:'cxDo', done:l.counter >= l.of, again:!!S.again?.[k], raise:canRaise(l), exp:k === 'bret' && l.counter < l.of});
      if (on.has(k) && some) ctl = ctl.replace(x('cxWillComp'), some === 1 ? x('cxCourse1') : x('cxCourseN', {n:some}));
      return row(esc(phrase(sentence(l.label))), `<span class="cx-v">${esc(of(l.counter, l.of))}</span> · ${help(l).map(h=>x(h)).join(' ')}${k === 'shootingranges' ? cheatsNow(l) : ''}${oldSilver(l) ? ' ' + x('cxSilver') : ''}`, ctl, k === 'shootingranges' && (l.items || []).length ? courses(l) : '', on.has(k)) + (k === 'races' ? vc() : ''); };
    const vc = () => { const v = C.vc; return !v ? '' : row(esc(v.label), `<span class="cx-v">${esc(of(v.counter, v.of))}</span> · ${x('cxReward')} ${esc(v.reward)}${v.available ? '' : '. ' + x('cxUnread')}`, !v.available ? '' : control({id:'act-vc', picked:on.has('vc') && !v.done_line, will:'cxWillComp', undo:'cxActUndo', add:'cxAct', data:{v:'vc'}, label:'cxDo', done:v.done_line}), '', on.has('vc')); };
    return `${note(x('cxActsD'))}${open.length > 1 ? btn(x('cxDoAll'), 'cxAct', {v:'all'}, '', false, 'cx-b-act-all') : ''}${rows(C.lines.map(line).join(''))}`;
  }
  function hoops(C) {
    const all = C.scored >= C.total;
    return `<div class="cx-intro">${note(x('cxHoopsD', {f:C.found, s:C.scored}))}${tested()}</div>${more('hoops', `<p>${x('cxHoopsMore')}</p>`)}${rows(row(x('cxHoopsEvery'), x('cxScored', {n:C.scored, of:C.total}) + (all && C.mapToComplete ? ' ' + x('cxHoopsMap', {n:C.mapToComplete}) : ''),
      control({id:'hoops', picked:!!S.P.hoops, will:'cxWillScore', undo:'cxUndo', add:'cxAdd', data:{f:'hoops', v:'all'}, label:all ? 'cxMapDo' : 'cxScoreAll', done:all && !C.mapToComplete, doneText:'cxAllScored'}), '', !!S.P.hoops))}`;
  }
  function vehicles(C) {
    const adds = C.min ? C.min.adds : C.needed, can = C.min ? C.min.adds : C.candidates, on = !!S.P.vehicles;
    const ctl = on ? control({id:'vehicles', picked:true, will:'cxWillPlaces', undo:'cxUndo', data:{f:'vehicles'}})
      : `${!C.needed ? pill(x('cxDone'), 'good') : !can ? pill(x('cxNoCand')) : btn(x('cxVehDo'), 'cxAdd', {f:'vehicles', v:'min'}, '', false, 'cx-b-vehicles')}${C.all?.adds ? btn(x('cxDiscAll'), 'cxAdd', {f:'vehicles', v:'all'}, '', false, 'cx-b-vehicles-all') : pill(x('cxAllDisc'), 'good')}`;
    return `${note(x('cxVehD', {n:money(C.checklist.value), of:money(C.checklist.of)}))}${more('veh', `<p>${x('cxVehMore')}</p>`)}${rows(row(x('cxVehN', {n:money(adds)}), x('cxVehR', {n:money(C.min ? C.min.reaches : C.checklist.value + C.needed), of:money(C.checklist.of), c:money(C.candidates)}), ctl, '', on))}`;
  }
  // collectibles: the proven kinds and the experimental ones
  const COLL = ['magazines', 'bookswaps', 'cards', 'watches', 'magazinestyles', 'flamingos'];
  const collCats = C => (C.categories || []).filter(c=>COLL.includes(c.key) && (c.state === 'proven' || c.state === 'experimental'));
  const collFull = c => c.found + (c.hideoutHeld || 0) >= c.entries;
  function collectibles(C) {
    const on = new Set(S.P.collectibles?.categories || []), o = cardOpt();
    const help = c => { const v = {e:money(c.entries), f:money(c.found), n:c.line?.value ?? '?', of:c.line?.of ?? (c.key === 'watches' ? 70 : 30)}; return x('cxK' + c.key, v)
      + (c.key === 'cards' ? (c.turnedIn ? ' ' + (c.turnedIn === 1 ? x('cxTurned1') : x('cxTurnedN', {n:money(c.turnedIn)})) : '') + ' ' + x('cxZKcards2') : '')
      + (c.key === 'watches' && c.hideoutHeld ? ' ' + (c.hideoutHeld === 1 ? x('cxHeld1') : x('cxHeldN', {n:c.hideoutHeld})) : '') + (EXP_COLL.includes(c.key) ? ' ' + x('cxCounts') : ''); };
    const cards = (C.categories || []).find(c=>c.key === 'cards'), left = (cards?.setsButOne?.teams || []).filter(q=>q.player), shown = ui.open.has('setsleft');
    // 1.2.7 his CARD SETS (#403, tested on an Xbox): one player per set stays on the map for Don't Touch My Deck
    const sets = cards?.setsButOne ? `<label class="cx-check"><input type="checkbox" id="cx-sets" data-cx="sets" ${o.sets ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${x('cxZSets')} ${trial()}<small>${x('cxZSetsD')}</small></span></label>${left.length ? `<button type="button" class="cx-see" id="cx-setsleft" data-action="cxFold" data-k="setsleft" aria-expanded="${shown}">${icon('chevron')}<span>${x('cxZSetsLeft')}</span></button>${shown ? `<ul class="cx-chips">${left.map(q=>`<li>${esc(q.name)}: ${esc((q.leftOut || []).join(', '))}</li>`).join('')}</ul>` : ''}` : ''}` : '';
    const pocket = `<div class="cx-pocket">${sets}<label class="cx-check"><input type="checkbox" id="cx-give" data-cx="give" ${o.give || o.sets ? 'checked' : ''} ${ctx.blocked() || o.sets ? 'disabled' : ''}><span>${x('cxGive')}<small>${x('cxZGiveD')}</small></span></label><label class="cx-who"><span>${x('cxWho')}</span><select id="cx-who" data-cx="who" ${ctx.blocked() ? 'disabled' : ''}>${['lucia', 'jason'].map(w=>`<option value="${w}" ${o.who === w ? 'selected' : ''}>${w === 'lucia' ? 'Lucia' : 'Jason'}</option>`).join('')}</select></label></div>`;
    return `${note(x('cxCollD'))}${warn(`<p>${x('cxCollWarn')}</p>`)}${rows(collCats(C).map(c=>row(x('cxK_' + c.key), help(c), c.blocked ? pill(x('cxUnread')) : control({id:'coll-' + c.key, picked:on.has(c.key), will:'cxWillFound', undo:'cxCollUndo', add:'cxColl', data:{v:c.key}, label:'cxMarkFound', done:collFull(c), doneText:'cxAllFound', exp:EXP_COLL.includes(c.key)}), c.key === 'cards' ? pocket : '', on.has(c.key))).join('') + repairRows(C))}${flamingos(C)}`;
  }
  // his undo repairs: a row each, only with "Include experiments" on and only when his read reports something to undo
  function repairRows(C) {
    if (!ui.exp) return '';
    const R = {wyman_shells:C.repairs?.wymanShells?.swept || [], hideout_watches:C.repairs?.hideoutWatches?.stuck || []}, on = new Set(S.P.collectibles?.repair || []);
    const one = (k, title, help, label) => !R[k].length ? '' : row(`${x(title)} ${pill(x('cxExpTag'), 'exp')}`, `${help} ${x('cxRepN', {n:money(R[k].length)})}`,
      control({id:'rep-' + k, picked:on.has(k), will:'cxRepWill', undo:'cxRepairUndo', add:'cxRepair', data:{v:k}, label}), '', on.has(k));
    const n = R.wyman_shells.length;
    return one('wyman_shells', 'cxRepW', `${x('cxRepWD')} ${x(n === 1 ? 'cxRepW1' : 'cxRepWN', {n:money(n), of:15})} ${x('cxRepWRisk')}`, 'cxRepWDo')
      + one('hideout_watches', 'cxRepH', `${x('cxRepHD')} ${esc(R.hideout_watches.map(h=>h.name || h.owner).join(', '))}. ${x('cxRepHWhy')} ${x('cxRepHRisk')}`, 'cxRepHDo') + cardsBack(C, on);
  }
  // 1.2.7 his CARDS BACK (#121): for each set ticked, one player's bulk-marked cards back to never found
  function cardsBack(C, on) {
    const ready = ((C.categories || []).find(c=>c.key === 'cards')?.setsBack?.teams || []).filter(q=>q.status === 'ready');
    if (!ready.length) return '';
    const picked = on.has('cards_back'), withCards = (S.P.collectibles?.categories || []).includes('cards');
    const boxes = `<ul class="cx-chips">${ready.map(q=>`<li><label class="cx-check"><input type="checkbox" id="cx-cb-${esc(q.team)}" data-cx="cback" data-k="${esc(q.team)}" ${S.cb.has(q.team) ? 'checked' : ''} ${picked || ctx.blocked() ? 'disabled' : ''}><span>${esc(q.name)}<small>${esc((q.cards || []).join(', '))}</small></span></label></li>`).join('')}</ul>`;
    const ctl = withCards ? `<span class="cx-why">${x('cxZBackNot')}</span>` : picked ? control({id:'rep-cards_back', picked:true, will:'cxRepWill', undo:'cxRepairUndo', data:{v:'cards_back'}})
      : btn(x(S.cb.size ? 'cxZBackDo' : 'cxZBackPick'), 'cxRepair', {v:'cards_back'}, '', !S.cb.size, 'cx-b-rep-cards_back');
    return row(`${x('cxZBack')} ${pill(x('cxExpTag'), 'exp')}`, `${x('cxZBackD')} ${x('cxZBackRisk')}`, ctl, boxes, picked);
  }
  const FL_STATES = ['recorded_found', 'zero', 'unknown', 'missing', 'duplicate'], flState = s => x('cxS_' + (FL_STATES.includes(s) ? s : 'unknown'));
  const flItems = () => (S.C?.collectibles?.categories || []).find(c=>c.key === 'flamingos')?.items;
  function flRows() {
    const items = flItems() || [], q = ui.fq.trim().toLowerCase().replace(/^0x(?=[0-9a-f]{1,8}$)/,'');
    const list = items.filter(i=>(!ui.fs || i.state === ui.fs) && (!q || `${i.name} ${i.suffix} ${i.hash}`.toLowerCase().includes(q))), raw = (i, k) => (i.records || []).map(r=>esc(r[k])).join('<br>');
    return {n:list.length, html:list.map(i=>`<tr><td class="mono">${esc(i.name)}<small>${esc(i.hash)}</small></td><td>${flState(i.state)}</td><td class="mono">${raw(i, 'flags')}</td><td class="mono">${raw(i, 'timestamp')}</td><td class="mono">${raw(i, 'index')}</td></tr>`).join('') || `<tr><td colspan="5">${x('cxFlNo')}</td></tr>`};
  }
  function flamingos() {                                                           // read only: the records stored in the file
    const items = flItems(), open = ui.open.has('flamingos');
    if (!Array.isArray(items)) return '';
    const draw = () => { const r = flRows(), counts = FL_STATES.map(s=>`<li>${flState(s)} <b>${money(items.filter(i=>i.state === s).length)}</b></li>`).join('');
      return `${note(x('cxFlD') + ' ' + x('cxFlMore'))}<ul class="cx-chips">${counts}</ul><div class="cx-find"><label class="cx-search">${icon('search')}<span class="screen-reader">${x('cxFlQ')}</span><input class="text-input" type="search" id="cx-fl-q" data-cx="fq" placeholder="${x('cxFlQ')}" value="${esc(ui.fq)}" autocomplete="off" spellcheck="false"></label><label class="cx-who"><span>${x('cxFlState')}</span><select id="cx-fl-s" data-cx="fs"><option value="">${x('cxFlAny')}</option>${FL_STATES.map(s=>`<option value="${s}" ${ui.fs === s ? 'selected' : ''}>${flState(s)}</option>`).join('')}</select></label></div>
        <p class="cx-note" id="cx-fl-n" role="status">${x('cxFlShow', {n:r.n, of:items.length})}</p><div class="cx-table" tabindex="0" role="region" aria-label="${x('cxFl')}"><table><thead><tr><th>${x('cxFlId')}</th><th>${x('cxFlState')}</th><th>${x('cxFlFlags')}</th><th>${x('cxFlTime')}</th><th>${x('cxFlIdx')}</th></tr></thead><tbody id="cx-fl-rows">${r.html}</tbody></table></div>`; };
    return `<div class="cx-sub"><button type="button" class="cx-see" id="cx-f-flamingos" data-action="cxFold" data-k="flamingos" aria-expanded="${open}">${icon('chevron')}<span>${x('cxFl')}</span>${pill(x('cxReadOnly'))}</button>${open ? draw() : ''}</div>`;
  }

  // ---- what is left to play (read only)
  function tasks(C) {
    const np = (C.sideMissions || []).some(m=>m.title) ? C.sideMissions.filter(m=>m.state !== 'done') : C.notPassed || [], named = np.filter(m=>m.title), un = np.length - named.length;
    return `${note(x('cxTasksD', {n:money(C.checklist.value), of:money(C.checklist.of)}) + ' ' + (C.left > 0 ? x('cxTasksLeft', {n:money(C.left)}) : x('cxTasksFull')))}${named.length ? `${note(x('cxTasksSide'))}<ul class="cx-chips">${named.map(m=>`<li>${esc(m.title)}</li>`).join('')}${un ? `<li>${esc(t('cxTasksUn').replace('{n}', un).replace(/^\s*[,，、]\s*/,''))}</li>` : ''}</ul>` : ''}`;
  }
  const gangLeft = C => (C.locations || []).filter(l=>!l.cleared && l.counted !== false);
  function gangs(C) {
    const left = gangLeft(C), name = Object.fromEntries((C.gangs || []).map(g=>[g.key, g.name]));
    return `${note(x('cxGangsD', {n:money(C.checklist.value), of:money(C.checklist.of)}) + ' ' + x('cxWhyGangs'))}${left.length ? `<p class="cx-note"><b>${x('cxGangsLeft', {n:left.length})}</b></p><div class="cx-table" tabindex="0" role="region" aria-label="${x('cxGangs')}"><table><thead><tr><th>${x('cxGOp')}</th><th>${x('cxGGang')}</th><th>${x('cxFlState')}</th></tr></thead><tbody>${left.map(l=>`<tr><td>${esc(l.label || l.owner || l.id)}${l.hint ? `<small>${esc(l.hint)}</small>` : ''}</td><td>${esc(name[l.gang] || l.gang || '')}</td><td>${esc(phrase(l.state || ''))}</td></tr>`).join('')}</tbody></table></div>` : ''}`;
  }

  // ---- 1.2.7: the extras of Save Garage 1.58 to 1.63.1, each a Trial (sgx/storyfixes, heistprep, rangerewards, encounters,
  // challenges.read_awards, sidemissions, missions). Every one only writes when its part reads the save as needing it
  const SF_STATES = ['stuck', 'armed', 'done', 'not_reached', 'no_sign', 'unknown'];
  const onlyExp = () => `<span class="cx-why">${x('cxZOnlyExp')}</span>`;
  const encName = id => { const k = 'cxZEn_' + id, v = t(k); return v && v !== k ? v : (S.C?.encounters?.families || []).find(f=>f.id === id)?.name || id; };
  function storyFixes(C) {
    const D = S.P.storyFixes || {};
    return rows((C.fixes || []).map(f=>{ const raul = f.key === 'raulCall', st = SF_STATES.includes(f.state) ? f.state : 'unknown', on = !!D[f.key];
      const ctl = f.canFix ? control({id:'sf-' + f.key, picked:on, will:'cxPicked', undo:'cxSfUndo', add:'cxSf', data:{k:f.key}, label:'cxZSfDo'}) : '';
      return row(`${raul ? x('cxZSfRaul') : esc(f.name)} ${trial()}`, `${raul ? x('cxZSfRaulD') + ' ' : ''}${x('cxZSf_' + st)}`, ctl, on ? note(x('cxZSfAfter')) : '', on); }).join(''));
  }
  const HP_WHY = ['heist_done', 'not_active', 'no_missing_link', 'out_of_step', 'no_towers', 'all_towers'], hpWhy = w => x('cxZHpW_' + (HP_WHY.includes(w) ? w : 'not_active'));
  function heistPrep(C) {
    const I = C.intel, T = C.towers, P = S.P.heistPrep || {};
    const intel = !I ? '' : row(`${x('cxZIntel')} ${trial()}`, `${x('cxZIntelD')} ${I.have || I.why === 'has_intel' ? x('cxZIntelHas') : I.canAdd ? '' : hpWhy(I.why)}`,
      I.canAdd ? control({id:'hp-intel', picked:!!P.intel, will:'cxPicked', undo:'cxHpUndo', add:'cxHp', data:{k:'intel'}, label:'cxZIntelDo'}) : '', '', !!P.intel);
    const towers = !T ? '' : row(`${x('cxZTowers', {n:T.count, of:T.of})} ${pill(x('cxExpTag'), 'exp')}`, `${x('cxZTowersD')} ${T.canRaise ? '' : hpWhy(T.why)}`,
      !T.canRaise ? '' : !ui.exp && !P.towers ? onlyExp() : control({id:'hp-towers', picked:!!P.towers, will:'cxPicked', undo:'cxHpUndo', add:'cxHp', data:{k:'towers'}, label:'cxZTowersDo'}), '', !!P.towers);
    return rows(intel + towers);
  }
  const srWhole = () => !!S.P.activities2?.lines?.includes('shootingranges') && !S.P.activities2.courses && !S.P.activities2.medals;
  function rangeRewards(C) {
    const on = !!S.P.rangeRewards, goldAll = C.gold >= C.courses || srWhole();
    const ctl = !C.missing ? pill(x('cxAllDone'), 'good') : on ? control({id:'rr', picked:true, will:'cxPicked', undo:'cxUndo', data:{f:'rangeRewards'}})
      : !ui.exp ? onlyExp() : !goldAll ? `<span class="cx-why">${x('cxZRrGold', {n:C.gold, of:C.courses})}</span>` : control({id:'rr', add:'cxRr', data:{}, label:'cxZRrDo', vars:{n:C.missing}, exp:true});
    return `${note(x('cxZRrD'))}${rows(row(x('cxZRrN', {n:C.given, of:C.total}), '', ctl, `<ul class="cx-chips">${(C.rewards || []).map(r=>`<li class="${r.given ? 'good' : ''}">${esc(r.name || r.id)}${r.given ? ` <small>${x('cxDone')}</small>` : ''}</li>`).join('')}</ul>`, on))}`;
  }
  function encounters(C) {
    const picked = new Set(S.P.encounters?.families || []), o = C.others || {};
    const one = f => { const on = picked.has(f.id), tested = x(f.tested === 'ps5' ? 'cxZEncP' : 'cxZEncX');
      const ctl = !f.canReset ? (f.records ? `<span class="cx-why">${x('cxZEncFree')}</span>` : '') : on ? control({id:'enc-' + f.id, picked:true, will:'cxPicked', undo:'cxEncUndo', data:{k:f.id}})
        : !ui.exp ? onlyExp() : control({id:'enc-' + f.id, add:'cxEnc', data:{k:f.id}, label:'cxZEncDo', exp:true});
      return row(`${esc(encName(f.id))} ${pill(x('cxExpTag'), 'exp')}`, `${f.records ? x('cxZEncRec', {n:f.records, m:f.never}) : x('cxZEncNone')} ${tested}`, ctl, '', on); };
    return `${note(x('cxZEncD'))}${rows((C.families || []).map(one).join(''))}${o.families ? note(x('cxZEncOthers', {n:o.families})) : ''}`;
  }
  function awards(C) {
    const on = !!S.P.awards, full = C.done >= C.of;
    const ctl = full ? pill(x('cxAllDone'), 'good') : on ? control({id:'awards', picked:true, will:'cxPicked', undo:'cxUndo', data:{f:'awards'}}) : !ui.exp ? onlyExp()
      : control({id:'awards', add:'cxAw', data:{}, label:'cxZAwDo', vars:{n:C.of}, exp:true});
    return `${warn(`<p>${x('cxTrophy')}</p>`)}${rows(row(`${x('cxZAw')} ${pill(x('cxExpTag'), 'exp')}`, `${x('cxOf', {n:C.done, of:C.of})} · ${x('cxZAwD', {of:C.of})}`, ctl, '', on))}`;
  }
  const otOffered = C => (C.tasks || []).filter(q=>q.state === 'offered');
  function sidemissions(C) {
    const offered = otOffered(C), picked = new Set(S.P.sidemissions?.tasks || []);
    const list = !offered.length ? note(x('cxZOtNone')) : !ui.exp ? onlyExp()
      : `<div class="cx-acts">${btn(x('cxZOtAll', {n:offered.length}), 'cxOtAll', {}, '', picked.size >= offered.length, 'cx-ot-all')}${btn(x('cxNone'), 'cxOtNone', {}, 'quiet', !picked.size, 'cx-ot-none')}</div><ul class="cx-chips">${offered.map(q=>`<li><label class="cx-check"><input type="checkbox" id="cx-ot-${esc(q.id)}" data-cx="ot" data-k="${esc(q.id)}" ${picked.has(q.id) ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${esc(q.title || tv('cxZOtUnnamed', {id:q.id}))}</span></label></li>`).join('')}</ul>`;
    return `<div class="cx-intro">${note(x('cxZOtD'))}${pill(x('cxExpTag'), 'exp')}</div>${note(x('cxZOtN', {n:offered.length}))}${list}`;
  }
  function missions(C) {                                                          // read only: the story, chapter by chapter
    const next = (C.missions || []).find(m=>m.id === C.upNext);
    const chapter = c => { const k = 'mi-' + c.n, open = ui.open.has(k), list = (C.missions || []).filter(m=>m.chapter === c.n);
      return `<div class="cx-sub"><button type="button" class="cx-see" id="cx-mi-${c.n}" data-action="cxFold" data-k="${k}" aria-expanded="${open}">${icon('chevron')}<span>${x('cxZMiCh', {n:c.n})} · ${x('cxZMiOf', {n:c.done, of:c.of})}</span></button>${bar(c.of ? c.done / c.of * 100 : 0)}${open ? `<ul class="cx-chips">${list.map(m=>`<li class="${m.done ? 'good' : ''}">${esc(m.title || m.id)}${m.optional ? ` <small>${x('cxZMiOpt')}</small>` : ''}${m.done ? ` <small>${x('cxDone')}</small>` : ''}</li>`).join('')}</ul>` : ''}</div>`; };
    return `${note(x('cxZMiD'))}${next ? `<p class="cx-note"><b>${x('cxZMiNext', {m:next.title || next.id})}</b></p>` : ''}${(C.chapters || []).map(chapter).join('')}`;
  }
  // Export progress (his progexport.py, 1.60.0): read only, a file to save
  const exportBox = () => `<section class="cx-export" id="cx-export"><header class="cx-h"><h3>${x('cxZExH')}</h3><p>${x('cxZExD')}</p></header><div class="cx-acts">${btn(x('cxZExCsv'), 'cxExport', {f:'csv'}, '', false, 'cx-ex-csv')}${btn(x('cxZExJson'), 'cxExport', {f:'json'}, 'quiet', false, 'cx-ex-json')}</div>${S.ex ? `<p class="cx-note" role="status" id="cx-ex-st">${esc(S.ex)}</p>` : ''}</section>`;
  async function exportFile(fmt) {
    const me = S;
    let got = null;
    try { got = ctx.MOCK ? window.SaveDemo.completionExport?.(fmt) : await ctx.request('completion_export', {slot:me.for, format:fmt}); } catch { got = null; }
    if (S !== me) return;
    if (!got || typeof got.text !== 'string' || typeof got.name !== 'string') { S.ex = t('cxZExBad'); render(); return; }
    try {
      const url = URL.createObjectURL(new Blob([got.text], {type:got.mime || 'text/plain'})), a = document.createElement('a');
      a.href = url; a.download = got.name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(url), 1000);
    } catch { /* a page without downloads (the self-test): the name is still said */ }
    S.ex = tv('cxZExDone', {name:got.name}); render();
  }

  function pane() {
    const file = ctx.file();
    if (S.for !== file || (!S.C && !S.error)) { if (!S.loading || S.for !== file) void load(); return `<div class="cx" id="completion"><p class="cx-note" role="status">${x('cxLoading')}</p>${ctx.skeleton(4)}</div>`; }
    if (!S.C) return `<div class="cx" id="completion">${warn(`<p>${x('cxLoadBad')}</p><p class="mono">${esc(S.error)}</p>`)}${btn(x('cxRetry'), 'cxRetry', {}, '', false, 'cx-retry')}</div>`;
    const C = S.C, P = S.P, bad = SHOWN.filter(k=>!C[k]), ok = e => e.canReoffer ?? (e.kind === 'post' && e.present);
    const n = (a, b) => x('cxOfDone', {n:money(a), of:money(b)}), sum = (list, k) => list.reduce((s, i)=>s + (i[k] || 0), 0), doneOf = (list, f) => n(list.filter(f).length, list.length);
    const actDone = l => l.counter >= l.of;
    const h = (key, text, sub = '') => `<header class="cx-h"><h3>${x(key)}</h3>${sub ? `<p>${x(sub)}</p>` : ''}</header>`;
    return `<div class="cx" id="completion"><p class="cx-credit">${trial()}</p>
      ${hero()}${bad.length ? `<div id="cx-missing">${warn(`<p>${x('cxMissing')} <b>${bad.map(k=>x(PART_NAME[k])).join(', ')}</b>. ${x('cxRest')}</p><p>${x('cxEarly')}</p>`)}</div>` : ''}
      ${h('cxChecklist')}${checklist()}
      ${h('cxMoreH')}<div class="cx-folds">
      ${part('missedEvents', 'clock', c=>{ const k = (c.events || []).filter(ok).length; return k === 1 ? x('cxMe1') : k ? x('cxMeN', {n:k}) : x('cxMe0'); }, null, !!P.missedEvents, missed)}
      ${part('cheats', 'sparkle', c=>x('cxChState', {n:money(c.unlocked), of:money(c.cheats.length)}), c=>ratio(c.unlocked, c.cheats.length), !!P.cheats, cheats)}</div>
      ${h('cxEveryH', '', 'cxEveryD')}<div class="cx-folds">
      ${part('stunts', 'bike', c=>n(sum(c.groups, 'done'), sum(c.groups, 'count')), c=>ratio(sum(c.groups, 'done'), sum(c.groups, 'count')), !!P.stunts, stunts)}
      ${part('compendium', 'grid', c=>n(sum(compTypes(c), 'discovered'), sum(compTypes(c), 'candidates')), c=>ratio(sum(compTypes(c), 'discovered'), sum(compTypes(c), 'candidates')), !!P.compendium, compendium)}
      ${part('discovery', 'map', ()=>doneOf(places(), p=>p.state === 'complete'), ()=>ratio(places().filter(p=>p.state === 'complete').length, places().length), !!P.discovery, discovery)}
      ${part('challenges', 'star', c=>n(sum(c.categories, 'done'), sum(c.categories, 'of')), c=>ratio(sum(c.categories, 'done'), sum(c.categories, 'of')), !!P.challenges, challenges)}
      ${part('gyms', 'pulse', c=>n((c.gyms || []).filter(g=>g.owned).length, (c.gyms || []).length), c=>ratio((c.gyms || []).filter(g=>g.owned).length, (c.gyms || []).length), !!P.gyms, gyms)}
      ${C.activities && !C.activities.meditation ? fold('activities', 'heart', x('cxMed'), x('cxUnread'), null, false, true, unread) : part('activities', 'heart', c=>n(c.meditation.done, c.meditation.total), c=>ratio(c.meditation.done, c.meditation.total), !!P.activities, meditation)}
      ${part('robberies', 'money', c=>doneOf(c.lines, l=>l.done), c=>ratio(c.lines.filter(l=>l.done).length, c.lines.length), !!P.robberies, robberies)}
      ${part('fencing', 'swap', c=>doneOf(c.lines, l=>l.done), c=>ratio(c.lines.filter(l=>l.done).length, c.lines.length), !!P.fencing, fencing)}
      ${part('activities2', 'bolt', c=>doneOf(c.lines, actDone), c=>ratio(c.lines.filter(actDone).length, c.lines.length), !!P.activities2, activities)}
      ${part('hoops', 'clock', c=>n(c.scored, c.total), c=>ratio(c.scored, c.total), !!P.hoops, hoops)}
      ${part('vehicles', 'car', c=>n(c.checklist.value, c.checklist.of), c=>ratio(c.checklist.value, c.checklist.of), !!P.vehicles, vehicles)}
      ${part('collectibles', 'search', c=>n(sum(collCats(c), 'found'), sum(collCats(c), 'entries')), c=>ratio(sum(collCats(c), 'found'), sum(collCats(c), 'entries')), !!P.collectibles, collectibles)}</div>
      ${h('cxZFixH', '', 'cxZFixD')}<div class="cx-folds">
      ${part('storyFixes', 'alert', c=>x((c.fixes || []).some(f=>f.canFix) ? 'cxZSfOk' : 'cxZSfNo'), null, !!P.storyFixes, storyFixes)}
      ${part('heistPrep', 'money', c=>x('cxZTowers', {n:c.towers?.count ?? 0, of:c.towers?.of ?? 3}), null, !!P.heistPrep, heistPrep)}
      ${part('rangeRewards', 'star', c=>x('cxZRrN', {n:c.given, of:c.total}), c=>ratio(c.given, c.total), !!P.rangeRewards, rangeRewards)}
      ${part('encounters', 'users', c=>n((c.families || []).filter(f=>!f.canReset).length, (c.families || []).length), null, !!P.encounters, encounters)}
      ${part('awards', 'sparkle', c=>n(c.done, c.of), c=>ratio(c.done, c.of), !!P.awards, awards)}
      ${part('sidemissions', 'check', c=>x('cxZOtN', {n:otOffered(c).length}), null, !!P.sidemissions, sidemissions)}</div>
      ${h('cxLeftH')}<div class="cx-folds">
      ${part('missions', 'map', c=>n((c.chapters || []).reduce((s, q)=>s + q.done, 0), (c.chapters || []).reduce((s, q)=>s + q.of, 0)), c=>c.percent ?? 0, false, missions, false)}
      ${part('tasks', 'check', c=>n(c.checklist.value, c.checklist.of), c=>ratio(c.checklist.value, c.checklist.of), false, tasks, false)}
      ${part('gangs', 'users', c=>n(c.checklist.value, c.checklist.of), c=>ratio(c.checklist.value, c.checklist.of), false, gangs, false)}</div>${exportBox()}</div>`;
  }

  // ---- clicks, ticks and typing (app.js passes them on); true = it was for this tab
  const ACTS = {
    cxFold(d) { if (ui.open.has(d.k)) ui.open.delete(d.k); else ui.open.add(d.k); render(); },
    cxRetry() { const P = S.P; S = fresh(); S.P = P; S.for = ''; render(); },
    cxFilter(d) { ui.line[d.k] = d.v || ''; render(); },
    cxCheatF(d) { ui.cf = d.v || ''; render(); },
    cxAll() { pickEverything(ui.exp); commit(); },
    cxClear() { S.P = {}; S.card = null; S.tk = new Set(); S.cb = new Set(); commit(); },
    cxLine(d) { const on = !linePicked(d.k); if (on && d.k === 'stunts' && !openStunts().length) setStunts(S.again?.stunts?.choice?.groups || []); else setLine(d.k, on); commit(); },
    cxCat(d) { const on = d.v === 'on'; for (const l of lines().filter(l=>catOf(l) === d.k)) if (on ? safe(l) : linePicked(l.key)) setLine(l.key, on); commit(); },
    cxStunt(d) { const cur = new Set(S.P.stunts?.groups || []); for (const g of d.g === 'all' ? openStunts() : [d.g]) { cur.add(g); S.tk.delete(g); } setStunts([...cur]); commit(); },
    cxStuntUndo(d) { setStunts((S.P.stunts?.groups || []).filter(g=>g !== d.g)); commit(); },
    cxTick(d) { if (STUNT_TICK[d.g]) pickTick(d.g, true); commit(); },                  // 1.2.7: the map's tick, and Apply again
    cxTickUndo(d) { if (STUNT_TICK[d.g]) pickTick(d.g, false); commit(); },
    cxAdd(d) {
      if (d.f === 'compendium') pickComp(d.v, true);
      else if (d.f === 'vehicles') S.P.vehicles = {count:d.v === 'all' ? 'all' : 'min'};
      else if (d.f === 'challenges') setChal(d.v === 'all' ? 'all' : [...new Set([...chalPicked(), d.v])]);
      else if (FEAT_ALL[d.f]) pickFeat(d.f, true);
      commit();
    },
    cxUndo(d) {
      if (d.f === 'compendium') pickComp(d.v, false);
      else if (d.f === 'challenges') setChal(chalPicked().filter(k=>k !== d.v));
      else delete S.P[d.f];
      commit();
    },
    cxRob(d) { const cur = new Set(S.P[d.f]?.lines || []); for (const k of d.v === 'all' ? S.C[d.f].lines.filter(l=>!l.done).map(l=>l.key) : [d.v]) cur.add(k); setRob(d.f, cur); commit(); },
    cxRobUndo(d) { pickRob(d.f, d.v, false); commit(); },
    cxAct(d) {
      if (d.v !== 'all') { pickAct(d.v, true); commit(); return; }
      const cur = new Set(S.P.activities2?.lines || []);
      for (const l of actLines()) if (l.counter < l.of && l.key !== 'bret') cur.add(l.key);
      setAct(cur, null); commit();
    },
    cxActUndo(d) { pickAct(d.v, false); commit(); },
    cxSrAll() { pickCourses(null); commit(); },
    cxSrNone() { pickCourses([]); commit(); },
    cxColl(d) { pickColl(d.v, true); commit(); },
    cxCollUndo(d) { pickColl(d.v, false); commit(); },
    cxRepair(d) { pickRepair(d.v, true); commit(); },
    cxRepairUndo(d) { pickRepair(d.v, false); commit(); },
    cxCheats() { S.P.cheats = S.P.cheats?.story_flag ? {cheats:'all', story_flag:true} : {cheats:'all'}; commit(); },
    cxCheatsUndo() { if (S.P.cheats?.story_flag) S.P.cheats = {cheats:[], story_flag:true}; else delete S.P.cheats; commit(); },
    cxUndoPart(d) { delete S.P[d.f]; if (d.f === 'stunts') S.tk = new Set(); commit(); },
    // 1.2.7: the extras
    cxSf(d) { S.P.storyFixes = {...(S.P.storyFixes || {}), [d.k]:true}; commit(); },
    cxSfUndo(d) { const sf = {...(S.P.storyFixes || {})}; delete sf[d.k]; if (Object.keys(sf).length) S.P.storyFixes = sf; else delete S.P.storyFixes; commit(); },
    cxHp(d) { S.P.heistPrep = {...(S.P.heistPrep || {}), ...(d.k === 'towers' ? {towers:3} : {intel:true})}; commit(); },
    cxHpUndo(d) { const hp = {...(S.P.heistPrep || {})}; delete hp[d.k === 'towers' ? 'towers' : 'intel']; if (Object.keys(hp).length) S.P.heistPrep = hp; else delete S.P.heistPrep; commit(); },
    cxRr() { S.P.rangeRewards = {experimental:true, give:'all'}; commit(); },
    cxEnc(d) { S.P.encounters = {experimental:true, families:[...new Set([...(S.P.encounters?.families || []), d.k])]}; commit(); },
    cxEncUndo(d) { const f = (S.P.encounters?.families || []).filter(k=>k !== d.k); if (f.length) S.P.encounters = {experimental:true, families:f}; else delete S.P.encounters; commit(); },
    cxAw() { S.P.awards = {awards:'all'}; commit(); },
    cxOtAll() { const ids = otOffered(S.C.sidemissions || {}).map(q=>q.id); if (ids.length) S.P.sidemissions = {experimental:true, tasks:ids}; commit(); },
    cxOtNone() { delete S.P.sidemissions; commit(); },
    cxExport(d) { void exportFile(d.f === 'json' ? 'json' : 'csv'); },
  };
  const FREE = new Set(['cxFold', 'cxFilter', 'cxCheatF']);                          // looking around needs no connection
  function click(action, el) {
    if (!Object.hasOwn(ACTS, action)) return false;
    if (FREE.has(action) || (!ctx.blocked() && (S.C || action === 'cxRetry'))) ACTS[action](el.dataset);
    return true;
  }
  function change(el) {
    const what = el.dataset?.cx, d = el.dataset;
    if (!what) return false;
    if (what === 'fs') { ui.fs = el.value; render(); return true; }
    if (what === 'cq' || what === 'fq') return input(el);
    if (ctx.blocked() || !S.C) { render(); return true; }
    if (what === 'exp') { ui.exp = el.checked; if (!ui.exp) dropExp(); commit(); return true; }   // off: every experimental pick goes
    if (what === 'flag') { if (el.checked) S.P.cheats = {cheats:cheatsAll() ? 'all' : [], story_flag:true}; else if (cheatsAll()) S.P.cheats = {cheats:'all'}; else delete S.P.cheats; }
    else if (what === 'event') { const me = S.P.missedEvents || {}; if (el.checked) me[d.k] = me[d.k] || (d.v === 'post' ? 'read' : true); else delete me[d.k]; if (Object.keys(me).length) S.P.missedEvents = me; else delete S.P.missedEvents; }
    else if (what === 'mode') { if (S.P.missedEvents?.[d.k]) S.P.missedEvents[d.k] = d.v === 'delivered' ? 'delivered' : 'read'; }
    else if (what === 'sr') { const on = srPicked(); if (el.checked) on.add(d.k); else on.delete(d.k); pickCourses([...on]); }
    else if (what === 'give' || what === 'who') { const o = cardOpt(); if (what === 'give') o.give = el.checked; else o.who = el.value === 'jason' ? 'jason' : 'lucia'; if (S.P.collectibles) setColl(S.P.collectibles.categories); }
    else if (what === 'sets') { cardOpt().sets = el.checked; if (S.P.collectibles) setColl(S.P.collectibles.categories); }   // 1.2.7 CARD SETS
    else if (what === 'cback') { if (el.checked) S.cb.add(d.k); else S.cb.delete(d.k); }                              // 1.2.7 CARDS BACK
    else if (what === 'chal') { const one = new Set(chalOne()); if (el.checked) one.add(d.k); else one.delete(d.k); setChal(S.P.challenges?.categories || [], [...one]); }
    else if (what === 'ot') { const ids = new Set(S.P.sidemissions?.tasks || []); if (el.checked) ids.add(d.k); else ids.delete(d.k); if (ids.size) S.P.sidemissions = {experimental:true, tasks:[...ids]}; else delete S.P.sidemissions; }
    commit();
    return true;
  }
  // the two searches change their list in place, so typing stays quick
  function input(el) {
    const what = el.dataset?.cx, at = id => ctx.root.querySelector('#' + id);
    if (what === 'cq') { ui.cq = el.value.slice(0, 60); const list = at('cx-cheats'); if (list && S.C) list.innerHTML = cheatList(); return true; }
    if (what === 'fq') { ui.fq = el.value.slice(0, 60); const r = flRows(), list = at('cx-fl-rows'), n = at('cx-fl-n'); if (list) list.innerHTML = r.html; if (n) n.textContent = tv('cxFlShow', {n:r.n, of:(flItems() || []).length}); return true; }
    return false;
  }
  return {reset, clear, count, body, review, pane, click, change, input};
};
