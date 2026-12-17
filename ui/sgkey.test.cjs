// Page test of the Free key (ui/sgkey.js, ui/sgkey.locales.js, ui/sgkey.css), 2026-12-17: node ui\sgkey.test.cjs
// The switch in the GarlicSaves card and the pages of the Save Garage bridge, drawn with a stand-in for app.js's window (the
// same helpers app.js hands in through sgHost(), HOOK.md of this change), in all ten languages; every code the engine sends
// has its words; every click goes to the engine as the engine expects it. No browser, no engine.
'use strict';
const fs = require('fs'), path = require('path');
global.window = {};
global.location = {search: ''};
for (const f of ['i18n.js', 'locales.js', 'ps5-paths.js', 'sgkey.locales.js', 'sgkey.js']) require('./' + f);
const K = window.SGKey, LANGS = Object.keys(window.UI_LANGUAGES);
const read = f => fs.readFileSync(path.join(__dirname, f), 'utf8');
let ok = 0, bad = 0;
const check = (x, what, detail) => { if (x) ok++; else { bad++; console.log('  FAIL', what, detail === undefined ? '' : JSON.stringify(detail).slice(0, 400)); } };
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const text = h => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/\s+/g, ' ').trim();
const SG = {installed: true, version: '1.63.1', min: '1.59.4', ok: true, on: false, session: false, ready: false, waiting: [], setup: null};

// a stand-in for app.js's sgHost(): its own helpers, as app.js writes them (button, crumbs, slotLabel, tv)
function host(state, lang = 'en', more = {}) {
  const copy = window.UI_COPY[lang], t = k => copy[k], calls = [];
  const tv = (k, vars = {}) => String(t(k) ?? k).replace(/\{(\w+)\}/g, (m, x) => Object.hasOwn(vars, x) ? String(vars[x]) : m);
  return Object.assign({state, t, tv, esc, calls, phone: false, off: false,
    icon: n => `<svg class="ico" data-icon="${n}"></svg>`,
    button: (label, action, style = '', disabled = false, extra = '') => `<button type="button" class="btn ${style}" data-action="${action}" ${disabled ? 'disabled' : ''} ${extra}>${esc(label)}</button>`,
    heading: (title, desc) => `<div class="card-head"><h1 id="screen-title">${esc(title)}</h1><p>${esc(desc)}</p></div>`,
    crumbs: s => String(s).split(/\s*→\s*/).map(p => `<span class="crumb">${esc(p)}</span>`).join('→'),
    slotLabel: f => { const m = String(f || '').match(/SARC0*(\d+)/i); return m ? `Manual save ${Number(m[1]) + 1}` : 'Autosave'; },
    restoreLine: () => '', uploadWho: () => '<span class="who">Lucia</span>', savesLine: () => '',
    blocked: () => false, running: () => state?.job?.status === 'running', perform: (a, b) => calls.push([a, b])}, more);
}
const st = (sg, more = {}) => Object.assign({sg: sg === null ? null : Object.assign({}, SG, sg), hasSession: false, slots: [], job: {status: 'idle', kind: null, stage: null}}, more);
const attr = (html, sel, name) => { const m = html.match(new RegExp(`<[^>]*${sel}[^>]*>`)); return m && (m[0].match(new RegExp(`${name}="([^"]*)"`)) || [])[1]; };

// 1 words: every key this file and the engine use, in all ten languages, with the same {placeholders}; his name never translated
const js = read('sgkey.js'), en = window.UI_COPY.en;
const used = new Set([...js.matchAll(/'(sgk[A-Za-z_]+)'/g)].map(m => m[1]).filter(k => !k.endsWith('_')));
for (const p of ['sgkE_', 'sgkSt_', 'sgkC_', 'sgkCD_', 'sgkH_']) check(js.includes(`'${p}'`), 'the code builds keys ' + p);
const keys = Object.keys(en).filter(k => k.startsWith('sgk'));
const holes = [];
for (const l of LANGS) for (const k of keys) {
  const w = window.UI_COPY[l][k], ph = s => (String(s).match(/\{\w+\}/g) || []).sort().join();
  if (typeof w !== 'string' || !w.trim() || ph(w) !== ph(en[k]) || /—|undefined/.test(w)) holes.push(l + ':' + k);
}
check(LANGS.length === 10 && keys.length >= 85 && !holes.length, `words: ${keys.length} keys in all ten languages, the same {placeholders}, no em dash`, holes.slice(0, 8));
check([...used].every(k => keys.includes(k)), 'every key sgkey.js names has its words', [...used].filter(k => !keys.includes(k)));
for (const k of ['sgkDownload', 'sgkInstall', 'sgkStart', 'sgkWorking', 'sgkReadyFoot'])
  check(LANGS.every(l => window.UI_COPY[l][k].includes(' · by NotHGM') && !window.UI_COPY[l][k].includes('Save Garage by')),
    `"· by NotHGM" as it is in ${k}, every language, not "Save Garage by NotHGM" (the owner, 2026-12-17)`, LANGS.map(l => window.UI_COPY[l][k]));
check(LANGS.every(l => new Set(LANGS.map(x => window.UI_COPY[x].sgkReady)).size === 10), '"Free key ready" in ten different words');
// every code the engine sends has its words: a task's error (errors.<code>), a setup's error (sgkE_<code>), a step (stages)
const eng = f => fs.readFileSync(path.join(__dirname, '..', 'engine', f), 'utf8');
const app = eng('app.py'), bridge = eng('sgbridge.py'), inst = eng('sginstall.py');
const taskCodes = [...new Set([...app.matchAll(/Fail\('(sg_\w+)'/g), ...bridge.matchAll(/SGError\('(sg_\w+)'/g)].map(m => m[1]))];
const passed = (app.match(/SG_PASS = \{([\s\S]*?)\}/) || [, ''])[1].match(/'(sg_\w+)'/g).map(x => x.slice(1, -1));
check(taskCodes.length >= 13 && [...taskCodes, ...passed].every(c => LANGS.every(l => typeof window.UI_COPY[l].errors[c] === 'string' && window.UI_COPY[l].errors[c].length > 20)),
  `the ${new Set([...taskCodes, ...passed]).size} error codes of the bridge's tasks have their words in all ten languages`, [...taskCodes, ...passed].filter(c => !en.errors[c]));
const setupCodes = new Set([...inst.matchAll(/SetupError\('(\w+)'/g)].map(m => m[1]).filter(c => c !== 'cancelled'));
for (const c of (app.match(/SG_SETUP_ERRORS = \{([\s\S]*?)\}/) || [, ''])[1].match(/'(\w+)'/g).map(x => x.slice(1, -1))) setupCodes.add(c);
for (const c of ['sg_signin_failed', 'busy', 'sg_failed']) setupCodes.add(c);               // _sg_setup's own
check(setupCodes.size >= 14 && [...setupCodes].every(c => LANGS.every(l => window.UI_COPY[l]['sgkE_' + c])), `the ${setupCodes.size} reasons a setup stops have their words`, [...setupCodes].filter(c => !en['sgkE_' + c]));
const stages = new Set([...(app.match(/SG_STAGES = \{([\s\S]*?)\}/) || [, ''])[1].matchAll(/'(\w+)'/g)].map(m => m[1]));
for (const f of Object.values(K.FLOWS)) f.forEach(x => stages.add(x));
check([...stages].every(s => LANGS.every(l => typeof window.UI_COPY[l].stages[s] === 'string')), 'every step of the bridge\'s tasks has words in the step list', [...stages].filter(s => !en.stages[s]));
check(en.stages.decrypting !== en.sgkSt_decrypting && window.UI_COPY.de.stages.ready_to_upload, 'the editor\'s own step words are kept (Save Garage\'s are used only while it works)');

// 2 the switch
check(K.card(host(st(null))) === '' && K.card(host(st({}), 'en', {phone: true})) === '', 'no switch where the engine has none (not Windows), none on the phone');
let h = K.card(host(st({installed: false, ok: false, version: null})));
check(attr(h, 'id="sgk-switch"', 'aria-pressed') === 'false' && !/id="sgk-switch"[^>]*disabled/.test(h) && /data-action="sg_bridge"/.test(h), 'off: a switch, not pressed', h.slice(0, 300));
check((h.match(/<li>/g) || []).length === 3 && text(h).includes('Turn it on.') && text(h).includes('Wait for “Free key ready”') && text(h).includes('Pair and Download as usual')
  && text(h).includes('use your own GarlicSaves key, for example a priority key') && text(h).includes('Off. Your own GarlicSaves key is used.'), 'off: the three steps and how to go back to your own key', text(h));
check(!/sg_github|github\.com|href=/.test(h) && /<div class="sgk-by" id="sgk-by"><b>by NotHGM<\/b><\/div>/.test(h) && !text(h).includes('Save Garage by') && /class="sgk-trial">Trial</.test(h),
  'always: "by NotHGM" as plain text, no link and no web address (the owner, 2026-12-17), and Trial');
h = K.card(host(st({installed: false, ok: false, setup: {step: 'download', got: 47185920, total: 83169655, percent: 56.7}}), 'en', {off: true}));
check(text(h).includes('Downloading free key · by NotHGM') && /style="width:56.7%"/.test(h) && attr(h, 'role="progressbar"', 'aria-valuenow') === '57'
  && text(h).includes('57% · 45.0 / 79.3 MB'), 'the download: "Downloading free key · by NotHGM" with how far', text(h));
check(attr(h, 'id="sgk-switch"', 'aria-pressed') === 'true' && !/id="sgk-switch"[^>]*disabled/.test(h), 'while it sets up the switch is on, and it can be turned off (also while a task runs)');
for (const [step, words] of [['check', 'Looking for the newest Save Garage'], ['install', 'Installing free key · by NotHGM'], ['start', 'Starting free key · by NotHGM'], ['wait', 'Almost ready']])
  check(text(K.card(host(st({setup: {step}})))).includes(words), `step ${step}: ${words}`);
h = K.card(host(st({setup: {step: 'signin', code: 'WXYZ-1234', left: 540}})));
check(/id="sgk-code"[^>]*>WXYZ-1234</.test(h) && text(h).includes('Sign in to GarlicSaves once') && text(h).includes('9 min left') && /data-action="sg_signin_open"/.test(h)
  && text(h).includes('A free account is fine'), 'its GarlicSaves sign-in: the code, how long, and a button for the page', text(h));
h = K.card(host(st({setup: {step: 'error', error: {code: 'sg_hash', detail: '83169655 bytes, sha256 0000'}}})));
check(attr(h, 'id="sgk-switch"', 'aria-pressed') === 'false' && /role="alert"/.test(h) && text(h).includes('was not the same file as NotHGM’s release, so nothing was installed') && text(h).includes('83169655 bytes'),
  'a failure: why, and the switch is off', text(h));
check(text(K.card(host(st({setup: {step: 'error', error: {code: 'something_new'}}})))).includes('Something went wrong'), 'a reason with no words of its own: one plain line');
h = K.card(host(st({on: true})));
check(/id="sgk-ready"/.test(h) && text(h).includes('Free key ready') && attr(h, 'id="sgk-switch"', 'aria-pressed') === 'true' && /<details class="sgk-how"><summary>How it works/.test(h), 'on: "Free key ready", the steps folded away');
check(/id="sgk-switch"[^>]*disabled/.test(K.card(host(st({on: true}), 'en', {off: true}))), 'on while a task runs: the switch waits (disabled)');
h = K.card(host(st({on: true, ok: false, version: '1.57.0'})));
check(text(h).includes('Save Garage 1.57.0 is too old for the free key') && /data-action="sg_fix"/.test(h), 'on, but its Save Garage is too old: said, with Get it now');
h = K.card(host(st({on: true, ok: false, installed: false, version: null})));
check(text(h).includes('not on this PC any more') && /data-action="sg_fix"/.test(h), 'on, but Save Garage was removed: said, with Get it now');
h = K.card(host(st({on: true, broken: true})));   // 2.0.0 (review): the copy a failed install left
check(text(h).includes('Save Garage did not install, so it is not used') && /data-action="sg_fix"/.test(h) && !/id="sgk-ready"/.test(h) && !K.ready(st({on: true, broken: true})),
  'on, but its copy is what a failed install left: said, with Get it now, never "ready"');
h = K.card(host(st({on: true, ok: false, version: '<img src=x onerror=alert(1)>'})));
check(!h.includes('<img') && h.includes('&lt;img'), 'what the engine sends is escaped');
const miss = [];
for (const l of LANGS) for (const sg of [{}, {on: true}, {setup: {step: 'download', got: 1, total: 2, percent: 50}}, {setup: {step: 'signin', code: 'A', left: 60}}, {setup: {step: 'error', error: {code: 'sg_net'}}}, {on: true, ok: false, version: '1.0.0'}]) {
  const x = K.card(host(st(sg), l));
  if (/undefined|\{\w+\}|null/.test(text(x)) || !text(x).includes('by NotHGM') || text(x).includes('Save Garage by') || /github\.com/.test(x)) miss.push(l + ' ' + JSON.stringify(sg));
}
check(!miss.length, 'the switch in all ten languages: every state has its words', miss.slice(0, 4));

// 3 clicks go to the engine as it expects them
const click = (state, act, data) => { const x = host(state); return [K.action(act, {dataset: data || {}}, x), x.calls]; };
let [took, calls] = click(st({}), 'sg_bridge');
check(took && JSON.stringify(calls) === '[["sg_bridge",{"on":true}]]', 'the switch off -> on', calls);
[, calls] = click(st({on: true}), 'sg_bridge');
check(JSON.stringify(calls) === '[["sg_bridge",{"on":false}]]', 'the switch on -> off', calls);
[, calls] = click(st({setup: {step: 'download'}}), 'sg_bridge');
check(JSON.stringify(calls) === '[["sg_bridge",{"on":false}]]', 'the switch while it sets up -> off (stops the setup)', calls);
[, calls] = click(st({on: true, ok: false}), 'sg_fix');
check(JSON.stringify(calls) === '[["sg_bridge",{"on":true}]]', 'Get it now: the setup again', calls);
[, calls] = click(st({}), 'sg_slot', {file: 'sdimg_SAVEDATASARC0007'});
check(JSON.stringify(calls) === '[["sg_slot",{"file":"sdimg_SAVEDATASARC0007"}]]', 'Get a save: its file', calls);
for (const a of ['sg_signin_open']) { [, calls] = click(st({}), a); check(JSON.stringify(calls) === `[["${a}",{}]]`, a + ': asks the engine (it opens the page itself)', calls); }
[, calls] = click(st({}), 'sg_github'); check(JSON.stringify(calls) === '[]', 'sg_github: gone, his name opens nothing (the owner, 2026-12-17: no link in the tool)', calls);
check(click(st({}), 'upload')[0] === false && click(st({}), 'sg_ready')[0] === false, 'other clicks are app.js\'s (sg_ready and sg_own are plain requests)');

// 4 the bridge's pages: the upload step, the edit page, while it works, its errors
const prepared = {hasSession: true, readyToUpload: true, slots: [{file: 'sdimg_SAVEDATASARC0001', modified: true}, {file: 'sdimg_sce_sdmemory', modified: false}]};
check(K.readyFirst(st({session: true}, prepared)) && !K.readyFirst(st({session: true, ready: true}, prepared)) && !K.readyFirst(st({}, prepared)), 'Get the save ready comes first only for a download Save Garage made, until it is ready');
h = K.readyView(host(st({session: true, on: true}, prepared)));
check(/id="sg-ready"/.test(h) && !/id="deleted"/.test(h) && !/data-action="upload"/.test(h) && /data-action="sg_ready"/.test(h) && /data-action="editAgain"/.test(h)
  && text(h).includes('Do not delete anything on the PS5 yet') && text(h).includes('Save Garage locks your changed save first: Manual save 2'), 'Get the save ready: no delete step, no Upload yet', text(h));
h = K.readyView(host(st({session: true, on: false}, {...prepared, slots: [{file: 'sdimg_SAVEDATASARC0001', modified: true, swappedFrom: {user: 'A'}}]})));
check(/id="sg-own"/.test(h) && /data-action="sg_own"/.test(h) && /id="sg-swap"/.test(h), 'switch off: the way on with your own key; a swapped save: its note');
check(K.uploadNotes(host(st({session: false}, prepared))) === '' && K.uploadNotes(host(st({session: true, on: true}, prepared))) === '', 'a download this editor made: no note of Save Garage on the upload page');
h = K.waiting(host(st({session: true, waiting: [{file: 'sdimg_SAVEDATASARC0007'}]}, {hasSession: true})));
check(text(h).includes('1 more save in this download') && /data-action="sg_slot"[^>]*data-file="sdimg_SAVEDATASARC0007"/.test(h) && text(h).includes('Get Manual save 8'), 'the edit page: the save not unlocked yet, and Get it', text(h));
check(text(K.waiting(host(st({session: true, waiting: [{file: 'a'}, {file: 'b'}]}, {hasSession: true})))).includes('2 more saves') && K.waiting(host(st({session: true, waiting: [{file: 'a'}]}, {uploaded: true}))) === '', 'two waiting; none after the upload');
const job = (kind, stage, sg) => ({status: 'running', kind, stage, sg});
h = K.runLine(host(st({session: true}, {job: job('sg_ready', 'encrypting', {who: 'sg', position: 3, waits: false})})));
check(text(h) === 'Free key · by NotHGM. Save Garage’s free service is working on it. Place in the queue: 3. Do not open Save Garage now.', 'while it works: who, the place in the queue, keep it closed', text(h));
check(text(K.runLine(host(st({on: true}, {job: job('download', 'connecting', {who: null, waits: true, hint: 'ipv4_fallback'})})))).includes('Waiting for a free place. Do not open Save Garage now. The PS5 did not connect over IPv6'), 'its hints');
check(K.runLine(host(st({on: false}, {job: job('download', 'connecting', {})}))) === '' && K.runLine(host(st({session: true}, {job: job('sg_own', 'encrypting', {})}))) === '', 'no line when this editor does the task itself');
check(K.runs(st({on: true}, {job: job('pair')})) && !K.runs(st({on: false, session: true}, {job: job('pair')})) && K.runs(st({on: false, session: true}, {job: job('upload')})), 'Save Garage does pairing and downloads while on, and everything of its own downloads');
const H = host(st({on: true}, {job: job('pair', 'pair_waiting_console', {})}));
const c = K.coachRun(H);
check(c && c[1] === 'Pair on the PS5 now' && c[2].includes('Save Garage Pairing') && !c[2].includes('GarlicTransfer'), 'pairing: the PS5 lists "Save Garage Pairing"', c);
const c2 = K.coachRun(host(st({session: true}, {job: job('upload', 'waiting_console', {})})));
check(c2 && c2[2].includes('Save Garage') && !/Astra\s?XO/.test(c2[2]), 'the upload: the PS5 lists this PC as Save Garage', c2);
check(JSON.stringify(K.coachReady(host(st({session: true}, prepared)))) === JSON.stringify(['key', 'Get the save ready first', 'Press Get the save ready. Do not delete anything on the PS5 yet.']) && K.coachReady(host(st({session: true, ready: true}, prepared))) === null, '"What to do next": Get the save ready first');
check(K.stage('decrypting', host(st({session: true}, {job: job('sg_slot', 'decrypting')}))) === 'Save Garage is unlocking the save' && K.stage('decrypting', host(st({}, {job: job('download', 'decrypting')}))) === '', 'its own step words only while it works');
check(JSON.stringify(K.flow({kind: 'download'}, ['connecting', 'ready'], st({on: true}, {job: job('download')}))) === '["sg_start","connecting","ready"]'
  && JSON.stringify(K.flow({kind: 'patch'}, ['patching', 'encrypting', 'importing', 'ready_to_upload'], st({session: true}, {job: job('patch')}))) === '["patching","ready_to_upload"]', 'its timeline: Save Garage starts first; a Prepare is not locked here');
check(JSON.stringify(K.errorAction('sg_not_ready', st({}))) === '["sg_ready","retry"]' && JSON.stringify(K.errorAction('sg_autosave_big', st({}))) === '["dismiss","returnEdit"]' && K.errorAction('busy', st({})) === null, 'its errors\' way on');
check(JSON.stringify(K.errorAction('sg_broken', st({}))) === '["dismiss","returnEdit"]' && LANGS.every(l => window.UI_COPY[l].errors.sg_broken && (l === 'en' || window.UI_COPY[l].errors.sg_broken !== window.UI_COPY.en.errors.sg_broken)), 'a failed install\'s copy (sg_broken): back to the edit page, its words in ten languages');
check(K.keyFree(st({on: true})) && !K.keyFree(st({setup: {step: 'download'}})) && K.hideKey(st({on: true}, {hasSession: false})) && !K.hideKey(st({on: true}, {hasSession: true})) && K.hideKey(st({on: true, session: true}, {hasSession: true})),
  'the own key: not needed while it is on; its card stays for a download this editor made');
check(K.name('A → Select: GarlicTransfer Pairing', true) === 'A → Select: Save Garage Pairing' && K.name('X: AstraXO → Start', true) === 'X: Save Garage → Start' && K.name('GarlicTransfer', false) === 'GarlicTransfer', 'the PS5\'s names for this PC');
check(JSON.stringify(K.STEPS) === '{"sg_slot":2,"sg_ready":3,"sg_own":3}', 'its tasks\' steps');

// 5 the files: no outside address in the page's files, the classes the card draws have their looks
const css = read('sgkey.css');
check(!/https?:\/\/|url\(|@import/.test(css + read('sgkey.locales.js') + js) && !/href=|src=/.test(js) && !/github\.com/i.test(js),
  'no web address in its files, and his GitHub page is not named either (the owner, 2026-12-17: no link in the tool; he is credited on our GitHub)');
{ const secs = []; const x = K.about(host(st({})), (title, lines) => (secs.push([title, lines]), `<section>${title}${lines.join('')}</section>`));
  check(secs.length === 1 && secs[0][0] === 'Free key (Trial)' && x.includes('Free key · by NotHGM') && !/http|github\.com/i.test(x) && text(x).includes('used with his permission'), 'About & credits: its own section, "Free key · by NotHGM", no web address and no GitHub page', secs);
  check(LANGS.every(l => K.about(host(st({}), l), (t, ls) => t + ls.join('')).includes('Free key · by NotHGM')), '... in all ten languages'); }
const drawn = new Set([...js.matchAll(/class="([^"$]+)"/g)].flatMap(m => m[1].split(/\s+/)).filter(c => c.startsWith('sgk')));
check([...drawn].every(c => css.includes('.' + c)), 'every sgk class it draws has its look in sgkey.css', [...drawn].filter(c => !css.includes('.' + c)));

console.log(`\n${ok} passed, ${bad} failed`);
process.exit(bad ? 1 : 0);
