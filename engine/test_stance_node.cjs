'use strict';
// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// The Stance card's math and markup (ui/car-stance.js, Trial, 2026-12-16): node engine/test_stance_node.cjs
// No packages, no browser, no network. Reads engine/neon/stance.json and engine/neon/car_editor.json.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.join(__dirname, '..');
global.window = {};
require(path.join(root, 'ui', 'car-stance.locales.js'));
const S = require(path.join(root, 'ui', 'car-stance.js'));
const data = JSON.parse(fs.readFileSync(path.join(__dirname, 'neon', 'stance.json'), 'utf8'));
const ce = JSON.parse(fs.readFileSync(path.join(__dirname, 'neon', 'car_editor.json'), 'utf8'));
let n = 0;
const ok = (v, what) => { n++; assert.ok(v, what); };
const eq = (a, b, what) => { n++; assert.deepEqual(a, b, what); };

// A the words: the page's table is the data file's, the names are the hashes, the handling names agree
eq(S.REAL.size, Object.keys(data.steps).length, 'A the page knows every stance word of the data');
for (const [w, [p, k]] of Object.entries(data.steps)) eq(S.stepOf(w), [p, k], 'A step of ' + w);
for (const [w, name] of Object.entries(data.names)) eq(S.joaat(name).toString(16).padStart(8, '0'), w, 'A name of ' + w);
const hw = ce.hwords;
let hand = 0;
for (const [w, [, name]] of Object.entries(hw)) {
  const m = /^(Lower|Raise) ([\d.]+)$/.exec(name || ''); if (!m || !S.stepOf(w)) continue;
  hand++; eq(S.valueOf(w), Math.round(Number(m[2]) * 100) * (m[1] === 'Lower' ? -1 : 1), 'A handling height of ' + w);
  ok(S.PROVEN.has(w), 'A proven ' + w);
}
eq(hand, 102, 'A 102 heights proven by the handling data');
eq(S.PROVEN.size, 102, 'A nothing else counts as proven');
eq(S.stepOf('c58a5a90'), ['wheel_rim_size', 8], 'A Sizing: 15 is increase_08');
eq(S.stepOf('f5a93b31'), ['wheel_rim_size', 13], 'A Sizing: 20 is increase_13');
for (const [w, name] of Object.entries(ce.names)) { const m = /^Sizing: (\d+)$/.exec(name); if (m && S.stepOf(w)) eq(7 + S.valueOf(w), Number(m[1]), 'A Sizing = 7 + step: ' + w); }
eq(S.stepOf('01058a04'), ['wheel_camber_front', -3], 'A the PS5 test word: front camber 3 steps');
eq(S.stepOf('67363815'), ['wheel_spacing_rear', -4], 'A the PS5 test word: rear spacing 4 steps narrower');

// B the 3D amounts: heights absolute in metres, wheel steps from the factory word
const a0 = S.amounts({}, {});
eq([a0.front.raise, a0.rear.raise, a0.front.spacing, a0.rear.camber], [0, 0, 0, 0], 'B nothing: nothing moves');
const lo28 = Object.keys(data.steps).find(w => data.steps[w][0] === 'suspension' && data.steps[w][1] === -28);
const a1 = S.amounts({suspension: lo28}, {});
eq([a1.front.raise, a1.rear.raise], [-0.28, -0.28], 'B Lower 0.28 is 28 cm on both axles');
const fr = w => Object.keys(data.steps).find(x => data.steps[x][0] === w[0] && data.steps[x][1] === w[1]);
const a2 = S.amounts({suspension_front: fr(['suspension_front', -5]), suspension_rear: fr(['suspension_rear', 10])}, {});
eq([a2.front.raise, a2.rear.raise], [-0.05, 0.1], 'B front and rear apart');
const a3 = S.amounts({wheel_rim_size: 'f5a93b31'}, {wheel_rim_size: 'c58a5a90'});
ok(Math.abs(a3.front.rim - 0.05) < 1e-9 && Math.abs(a3.rear.rim - 0.05) < 1e-9, 'B rim size counts from the factory word (+5 steps)');
eq(S.amounts({wheel_rim_size: 'c58a5a90'}, {wheel_rim_size: 'c58a5a90'}).front.rim, 0, 'B the factory word: no change');
const a4 = S.amounts({wheel_spacing_rear: '67363815'}, {});
ok(a4.rear.spacing < 0 && a4.front.spacing === 0 && a4.notes.includes('assumed'), 'B rear spacing only on the rear, marked assumed');
ok(Math.abs(S.amounts({wheel_camber_front: '01058a04'}, {}).front.camber + 0.03) < 1e-9, 'B camber in radians');

// C snapping, ground, tilt
const ctx = {car: {hash: '1044926f', kind: 'car'}, words: {suspension: [lo28]}, factory: {}, now: {}, lang: 'en', set() {}};
const own = S.choices(ctx, 'suspension', false);
eq(own.map(c => c.v), [-28, 0], 'C own steps: Lower 0.28 and the factory');
ok(own.find(c => c.v === 0).factory && own.find(c => c.v === -28).own, 'C marks');
const all = S.choices(ctx, 'suspension', true);
eq(all.length, 61, 'C with other cars: -30..+30 and the factory');
ok(all.filter(c => c.other).length === 59 && all.every(c => !c.w || S.PROVEN.has(c.w)), 'C other cars: proven heights only');
eq(S.snap(own, -20).v, -28, 'C snap to the nearest real step');
eq(S.snap(own, -14, 1).v, 0, 'C a tie goes the way the slider moved (up)');
eq(S.snap(own, -14, -1).v, -28, 'C a tie goes the way the slider moved (down)');
eq(S.ground(all, 12.4).v, -12, 'C on the ground: the lowest step not through the ground');
eq(S.ground(own, 12.4), null, 'C on the ground with only -28 and 0: no step (-28 would go through, 0 does not lower)');
const raised = {car: {kind: 'car'}, words: {suspension: [fr(['suspension', 4]), fr(['suspension', 5]), fr(['suspension', 6])]}, factory: {suspension: fr(['suspension', 5])}, now: {}, lang: 'en', set() {}};
eq(S.ground(S.choices(raised, 'suspension', false), 20), null, 'C a factory-raised list with no lower step has no ground step (Bison 1800)');
ok(/data-cs="ground" disabled/.test(S.html(Object.assign({gap: 20}, raised))) && /no step below its factory height/.test(S.html(Object.assign({gap: 20}, raised))), 'C and says so, its button off');
eq(S.ground(all, null), null, 'C no ground without a measure');
eq(S.ground(all, 45).v, -30, 'C ground deeper than the steps: the lowest step');
ok(Math.abs(S.tilt(0.1, 0, 1.3, -1.3) + Math.atan2(0.1, 2.6)) < 1e-12 && S.tilt(0.1, 0, 1.3, -1.3) < 0, 'C front up: nose up (negative angle)');
eq(S.tilt(0.05, 0.05, 1, -1), -0, 'C same height: no tilt');
eq(S.tilt(0.1, 0, -1.3, 1.3), S.tilt(0.1, 0, 1.3, -1.3) * -1, 'C the same with the front at -z (never upside down)');
ok(Math.abs(S.tilt(0, 0, -1.3, 1.3)) < 1e-12, 'C no height: no tilt whichever way the car points');
const fac = {car: {kind: 'car'}, words: {suspension: [lo28]}, factory: {suspension: lo28}, now: {}, lang: 'en', set() {}};
eq(S.choices(fac, 'suspension', false).map(c => [c.v, c.factory]), [[-28, true]], 'C a factory word stands at its own height');
const wh = {car: {kind: 'car'}, words: {wheel_rim_size: ['c58a5a90', 'f5a93b31']}, factory: {wheel_rim_size: 'f5a93b31'}, now: {}, lang: 'en', set() {}};
eq(S.choices(wh, 'wheel_rim_size', false).map(c => c.v), [-5, 0], 'C wheel steps count from the factory');

// D the markup: one card, a Trial chip, labelled sliders, number field, buttons, ten languages
const h = S.html(Object.assign({}, ctx, {gap: 12}));
ok(/data-cs-card/.test(h) && (h.match(/class="trial-chip"/g) || []).length === 1, 'D one card with the Trial chip');
ok(/type="range" min="-28" max="0"/.test(h) && /type="number"/.test(h), 'D height slider from the car\'s own steps and a number field');
const hg = S.html(Object.assign({}, ctx, {gap: 12, others: true}));
ok(/data-cs="ground"(?! disabled)/.test(hg) && /data-cs="factory"/.test(hg) && /data-cs="highest"/.test(hg), 'D On the ground, Factory, Highest');
ok(/data-cs="ground" disabled/.test(h) && /no step below its factory height/.test(h), 'D own steps -28 and 0 with the ground 12 cm down: no ground step, said');
ok(/<label class="cs-head" for="cs-suspension">/.test(h) && /aria-valuetext=/.test(h), 'D the slider has a label and a spoken value');
ok(!/cs-row" data-p="wheel_/.test(h), 'D no wheel rows for a car with no wheel steps (other cars off)');
ok(/data-cs="ground" disabled/.test(S.html(Object.assign({}, ctx, {gap: null}))), 'D no ground: its button is off');
const h2 = S.html(Object.assign({}, ctx, {others: true}));
ok((h2.match(/cs-row" data-p=/g) || []).length >= 15 && /cs-tick other/.test(h2), 'D other cars: front, rear and wheel rows, marked');
ok(/not checked in the game/.test(h2) && /real centimeters/.test(h2), 'D says what is proven and what is not');
const langs = Object.keys(window.CARSTANCE_COPY);
eq(langs.length, 10, 'D ten languages');
const keys = Object.keys(window.CARSTANCE_COPY.en);
for (const l of langs) for (const k of keys) ok(typeof window.CARSTANCE_COPY[l][k] === 'string' && window.CARSTANCE_COPY[l][k].length, `D ${l} ${k}`);
ok(!/customer/i.test(JSON.stringify(window.CARSTANCE_COPY.en)) && !/ [-–—] /.test(JSON.stringify(window.CARSTANCE_COPY.en)), 'D no "customer", no dashes as punctuation');
for (const l of langs) { const t = S.label('wheel_spacing_rear', {v: -4}, l); ok(t && !/\{/.test(t), 'D label ' + l + ': ' + t); }
eq(S.label('wheel_spacing_rear', {v: -4}, 'en'), '4 steps narrower', 'D the owner\'s words');
eq(S.label('suspension', {v: -12}, 'en'), '12 cm lower', 'D height in cm');
// E no card where nothing is known (bikes), no hydraulics line, ids for the focus
const bike = {car: {kind: 'motorcycle'}, words: {}, factory: {}, now: {}, lang: 'en', set() {}, mayNot: () => 'bike'};
eq(S.html(bike), '', 'E a bike with no known step: no card');
eq(S.html(Object.assign({}, bike, {others: true})), '', 'E nor with other cars on');
ok(!/ydraulic/.test(S.html(Object.assign({}, ctx, {others: true}))) && !Object.values(window.CARSTANCE_COPY).some(l => /jump/.test(Object.keys(l).join())), 'E no hydraulics line in any language');
ok(/id="cs-suspension-factory"/.test(h) && /id="cs-suspension-num"/.test(h) && /id="cs-others"/.test(h), 'E the controls have ids (focus comes back to them)');
console.log('test_stance_node:', n, 'checks passed');
