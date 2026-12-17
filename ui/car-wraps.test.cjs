// Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
// Page test of Wraps & stickers (ui/car-wraps.js), 2026-12-16: node ui\car-wraps.test.cjs [engine/neon/wraps.json]
// The pure parts and the drawn text, with the real data of a few models, without a browser (the live page was looked at by hand).
'use strict';
const fs = require('fs'), path = require('path');
global.window = {};
require('./car-wraps.locales.js');
require('./car-wraps.js');
const W = window.CarWraps, T = W._test;
let ok = 0, bad = 0;
const check = (x, what) => { if (x) ok++; else { bad++; console.log('  FAIL', what); } };
const data = JSON.parse(fs.readFileSync(process.argv[2] || path.join(__dirname, '..', 'engine', 'neon', 'wraps.json'), 'utf8'));
// the /api/wraps answer of a model, as engine/wraps.py for_car makes it
function answer(model, more) {
  const own = data.cars[model] || {}, words = x => (x || '').match(/[0-9a-f]{8}/g) || [];
  const every = {};
  for (const o of Object.values(data.cars)) for (const [p, x] of Object.entries(o)) for (const w of words(x)) (every[p] ||= new Set()).add(w);
  const row = w => [w].concat(data.w[w] || ['', '', 'Other', '', 0, 0]);
  return {ok: true, model, finishes: data.finishes, places: data.places.map(([p, g, l]) => {
    const ws = words(own[p]), r = [p, g, l, ws.map(row)];
    if (more && ws.length) r.push([...(every[p] || [])].filter(w => !ws.includes(w)).sort().map(row));
    return r;
  })};
}
// 1 the pure parts
const list = [{w: 'a', name: 'Red flames', kind: 'Flames'}, {w: 'b', name: '', kind: 'Other'}, {w: 'c', name: 'Blue stripes', kind: 'Stripes'}];
check(T.step(list, 'a', 1) === 'b' && T.step(list, 'c', 1) === 'a' && T.step(list, 'a', -1) === 'c', 'step goes round both ways');
check(T.step(list, '', 1) === 'a' && T.step(list, '', -1) === 'c' && T.step([], 'a', 1) === null, 'step from nothing, and an empty list');
check(T.filtered(list, 'Stripes', '').length === 1 && T.filtered(list, '', 'red').length === 1 && T.filtered(list, '', 'flam').length === 1 && T.filtered(list, '', 'c').length === 1, 'filter by kind, name and word');
check(T.label({lang: 'en'}, 'livery', {name: ''}, 2) === 'Wrap 3' && T.label({lang: 'en'}, 'livery', {name: 'X'}, 2) === 'X', 'a word with no name is numbered, never named');
// 2 the drawn panel for real models
const ctxOf = (model, extra) => Object.assign({lang: 'en', car: {model}, data: answer(model, true), now: {}, chosen: {}, set() {}}, extra);
const burrito = 'afbb2ca4', tempesta = '1044926f';
let h = W.html(ctxOf(burrito));
check(/Wraps &amp; stickers/.test(h) && /class="trial-chip">Trial</.test(h), 'title and the Trial label');
check(/data-cw-g="writing"/.test(h) && /data-cw-g="wrap"/.test(h) && /data-cw-g="sticker"/.test(h), 'a van has wraps, company writing and stickers');
check(/Bugstar pest control/.test(h), 'our own words for a wrap we looked at');
h = W.html(ctxOf(tempesta, {now: {livery: '110fbbfb'}}));
check(/Pegassi Residences writing/.test(h) && /aria-pressed="true"[^>]*>[\s\S]*?On the car/.test(h), 'the wrap on the car is marked');
h = W.html(ctxOf(tempesta, {now: {livery: 'abcdef12'}}));
check((h.match(/Shop paint job on the car/g) || []).length >= 1 && (h.match(/aria-pressed="true"[^>]*data-cw-w|data-cw-w="[0-9a-f]{8}" aria-pressed="true"/g) || []).length === 1, 'a shop livery no list names is shown as on the car, one active');
check(!/Show other cars/.test(W.html(ctxOf(tempesta, {data: answer(tempesta, false)}))), 'no other cars\' words without asking for them');
h = W.html(ctxOf('d3be5f0c'));
check(h.length > 500, 'a car draws');
const none = W.html({lang: 'en', car: {model: '00000000'}, data: {ok: true, places: [], finishes: []}});
check(/no wraps, designs or stickers/.test(none), 'a car with nothing says so');
check(!/data-cw-g="type"/.test(W.html(ctxOf('42c34d93', {car: {model: '42c34d93', kind: 'plane'}}))), 'an aircraft gets no paint type');
// 2b the review's rules (2026-12-16)
const t1 = tempesta, d1 = answer(t1, true), des = d1.places.find(p => p[0] === '46268fee')[3].map(r => r[0]);
h = W.html(ctxOf(t1, {state: {model: t1, group: 'design', place: '46268fee'}, now: {'46268fee': des[0]}, factory: {'46268fee': des[0]}}));
check(/data-cw-fac[^>]*disabled/.test(h) && !/data-cw-off/.test(h), 'the factory word on the car: no None, a Factory chip that is off');
h = W.html(ctxOf(t1, {state: {model: t1, group: 'design', place: '46268fee'}, now: {'46268fee': des[1]}, factory: {}}));
check(/data-cw-off/.test(h) && !/data-cw-fac/.test(h), 'no factory word there: None takes it off');
check(!/data-cw-g="type"/.test(W.html(ctxOf(t1, {canFinish: false}))) && /data-cw-g="type"/.test(W.html(ctxOf(t1, {canFinish: true}))), 'paint type only where the finish can be written');
h = W.html(ctxOf(t1, {spray: true}));
check(!/data-cw-g="type"/.test(h) && !/data-cw-g="color"/.test(h) && /Pay/.test(h), 'a Pay n Spray car: no color, no paint type, and says why');
h = W.html(ctxOf(t1, {state: {model: t1, group: 'design', place: '46268fee'}, mayNot: w => w === des[0] ? 'bike' : ''}));
check(!h.includes(`data-cw-w="${des[0]}"`) && h.includes(`data-cw-w="${des[1]}"`), 'a word the host refuses is not offered');
check(/not available right now/.test(W.html({lang: 'en', car: {model: t1}, data: {ok: false, error: 'catalog_missing'}, retry() {}})), 'missing data says so, with Try again');
check(/Firmenaufschrift|Lackdesigns/.test(W.html(ctxOf(t1, {lang: 'de'}))), 'place names in the user\'s language');
// 3 every language has every text
const en = Object.keys(window.CARWRAPS_COPY.en);
for (const [l, o] of Object.entries(window.CARWRAPS_COPY)) check(en.every(k => o[k]), 'language ' + l + ' has every text');
check(Object.keys(window.CARWRAPS_COPY).length === 10, 'ten languages');
check(!/ - | — | – /.test(JSON.stringify(window.CARWRAPS_COPY.en)) && !/customer/i.test(JSON.stringify(window.CARWRAPS_COPY.en)), 'simple English: no dashes, no "customer"');
console.log('car-wraps page test: %d passed, %d failed', ok, bad);
process.exit(bad ? 1 : 0);
