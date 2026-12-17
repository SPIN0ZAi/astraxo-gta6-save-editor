'use strict';
// 1.2.7 Player & World: the page (ui/player-page.js) and its words (ui/player-127.locales.js), driven in node with what
// engine/player_world.read gave for a real save (stdin, JSON). Run by engine/test_player_127.py (part F); alone:
//   python -c "..." | node engine/test_player_127_page.cjs
const fs = require('fs'), path = require('path'), vm = require('vm');
const UI = path.join(__dirname, '..', 'ui');
let ok = 0, bad = 0;
const check = (c, what, detail = '') => { if (c) { ok++; console.log('PASS', what); } else { bad++; console.log('FAIL', what, detail); } };

const sb = {window:{}, console};
sb.window.window = sb.window;
vm.createContext(sb);
for (const f of ['i18n.js', 'locales.js', 'player-127.locales.js']) new vm.Script(fs.readFileSync(path.join(UI, f), 'utf8').replace(/^﻿/, ''), {filename:f}).runInContext(sb);
const COPY = sb.window.UI_COPY, LANGS = Object.keys(sb.window.UI_LANGUAGES);
const src = fs.readFileSync(path.join(UI, 'player-page.js'), 'utf8');
const used = [...new Set([...src.matchAll(/'(pw[A-Z]\w*)'/g)].map(m=>m[1]))].filter(k=>!/^pw(Fold|UndoTime)$/.test(k) && !k.endsWith('_'));
const en = COPY.en, mine = Object.keys(en).filter(k=>/^pw[A-Z]/.test(k));
const marks = s => (String(s).match(/\{\w+\}/g) || []).sort().join();
check(LANGS.length === 10, 'ten languages', LANGS);
check(used.every(k=>Object.hasOwn(en, k)), 'every word the page uses is there in English', used.filter(k=>!Object.hasOwn(en, k)));
for (const l of LANGS) {
  const C = COPY[l];
  const missing = mine.filter(k=>!Object.hasOwn(C, k) || typeof C[k] !== 'string' || !C[k].trim());
  check(!missing.length, `${l}: every Player & World word`, missing);
  check(mine.every(k=>marks(C[k]) === marks(en[k])), `${l}: the same {placeholders} as English`, mine.filter(k=>marks(C[k]) !== marks(en[k])));
  check(typeof C.errors?.player_refused === 'string' && C.errors.player_refused.length > 10, `${l}: the refusal has words`);
  check(l === 'en' || mine.filter(k=>!/^pw(Credit|Ps5|Bar_|For_lucia|For_jason|Cap|Rusty|Lento|Tab|Minute)/.test(k)).every(k=>C[k] !== en[k]), `${l}: translated, not English`, mine.filter(k=>C[k] === en[k]));
}

const D = JSON.parse(fs.readFileSync(0, 'utf8'));
let lang = 'en', renders = 0, asked = [];
const t = k => COPY[lang][k];
const tv = (k, v = {}) => String(t(k) ?? k).replace(/\{(\w+)\}/g, (m, x)=>Object.hasOwn(v, x) ? String(v[x]) : m);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
let blocked = false;
const ctx = {esc, icon:n=>`<i data-i="${n}"></i>`, t, tv, money:n=>Number(n).toLocaleString('en-US'), skeleton:()=>'<div class="sk"></div>', render:()=>{ renders++; },
  request:async (what, body)=>{ asked.push([what, body]); return JSON.parse(JSON.stringify(D)); }, blocked:()=>blocked, root:{querySelector:()=>null}, lang:()=>lang, file:()=>'slot1'};
new vm.Script(src, {filename:'player-page.js'}).runInContext(sb);
const PW = sb.window.PlayerPage(ctx);
const el = (data, value, checked) => ({dataset:data, value:String(value ?? ''), checked:!!checked});

(async () => {
  check(/pwLoading|Reading the save/.test(PW.pane()), 'first paint: reading the save');
  await new Promise(r=>setImmediate(r));
  check(asked.length === 1 && asked[0][0] === 'player' && asked[0][1].slot === 'slot1' && renders === 1, 'asks /api/player once for the open save, then draws');
  for (const k of ['body', 'bars', 'place', 'phone', 'miss', 'guns']) PW.click('pwFold', {dataset:{k}});
  for (const l of LANGS) {
    lang = l;
    const h = PW.pane(), ids = [...h.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1]);
    check(!/undefined|NaN|\{\w+\}|null/.test(h.replace(/data-[a-z]+="[^"]*"/g, '')), `${l}: the open page has no hole (undefined, NaN, a {placeholder})`, (h.match(/.{40}(undefined|NaN|\{\w+\}|null).{40}/) || [])[0]);
    check(new Set(ids).size === ids.length, `${l}: every id once`, ids.filter((x, i)=>ids.indexOf(x) !== i));
    const folds = h.split('<section class="cx-fold').slice(1);
    check(folds.length >= 5 && folds.every(f=>f.includes('trial-chip')) && folds.every(f=>f.includes(esc(COPY[l].pwCredit)) === !f.includes('id="pw-f-miss"')),
          `${l}: every group says Trial; the credit beside each part that runs Save Garage's code, not beside the missables (ours)`);
  }
  lang = 'en';
  const h = PW.pane(), L = D.levels;
  if (!L.problem) {
    const luc = L.characters.find(c=>c.key === 'lucia'), now = luc.levels.cardio.value, to = now === 0 ? 1 : 0;
    PW.change(el({pw:'lv', who:'lucia', a:'cardio'}, to));
    check(JSON.stringify(PW.body().levels) === JSON.stringify({lucia:{cardio:to}}) && PW.count() === 1, 'a level picked: in the body, count 1', JSON.stringify(PW.body()));
    PW.change(el({pw:'lv', who:'lucia', a:'cardio'}, now));
    check(!PW.body().levels && PW.count() === 0, 'back to what the save holds: nothing picked');
    PW.change(el({pw:'lv', who:'jason', a:'muscle'}, 9));
    check(!PW.body().levels, 'a level past the top is not taken');
    const jt = L.charMax.jason.muscle, jw = L.characters.find(c=>c.key === 'jason');
    if (jw.weight) {
      PW.change(el({pw:'lv', who:'jason', a:'weight'}, jw.weight.value === 2 ? 1 : 2));
      PW.change(el({pw:'lv', who:'jason', a:'muscle'}, jt));
      const b = PW.body().levels?.jason || {};
      check(!('weight' in b) && (jw.levels.muscle.value === jt || b.muscle === jt), 'the top strength takes the picked weight away (the game keeps the lowest)', JSON.stringify(b));
      check(/id="pw-jason-weight"[^>]*disabled/.test(PW.pane()), 'the weight is locked at the top strength');
    }
    PW.clear();
  }
  if (!D.clock.problem) {
    PW.change(el({pw:'time', k:'hour'}, (D.clock.hour + 5) % 24));
    check(PW.body().time?.hour === (D.clock.hour + 5) % 24 && PW.body().time.minute === D.clock.minute, 'time: the hour picked, the minute kept');
    PW.change(el({pw:'time', k:'hour'}, D.clock.hour));
    check(!PW.body().time, 'time: back to the clock of the save, nothing picked');
  }
  if (!D.teleport.problem) {
    const s = D.teleport.spots[0];
    PW.change(el({pw:'place'}, s.id));
    check(PW.body().teleport === s.id, 'teleport: a save spot picked');
    PW.change(el({pw:'place'}, 'g-1250_640'));
    check(!PW.body().teleport, 'teleport: a place not offered is never sent');
  }
  PW.change(el({pw:'miss', k:'keyLento'}, '', true));
  PW.change(el({pw:'news'}, '', true));
  check(!/pw-radio|pw-vault/.test(PW.pane()) && !/radio/i.test(COPY.en.pwPhoneH), 'no radio on this page (1.2.7: another part of the update has the radio)');
  check(JSON.stringify(PW.body().missables) === '["keyLento"]' && PW.body().news === true && !('radio' in PW.body()), 'missables, news: as the engine takes them; no radio sent');
  const W = D.weapons;
  if (!W.problem && W.standout.length) {
    const w = W.standout[0];
    PW.change(el({pw:'standout', id:w.id, way:w.way}, '', true));
    check(PW.body().weapons?.standout?.[w.id] === w.way, 'a standout weapon with its way');
  }
  const rv = PW.review();
  check(/Missed for good/.test(rv) && /Key Lento yard sale/.test(rv) && (rv.match(/<li>/g) || []).length >= 2, 'Review: one line per group, with what goes in', rv.slice(0, 300));
  blocked = true;
  const before = JSON.stringify(PW.body());
  PW.change(el({pw:'miss', k:'rustyAnchor'}, '', true));
  check(JSON.stringify(PW.body()) === before, 'while the page is busy nothing changes');
  blocked = false;
  PW.clear();
  check(PW.count() === 0 && JSON.stringify(PW.body()) === '{}', 'Undo all: nothing picked');
  PW.reset();
  check(PW.count() === 0, 'another save: nothing of this one');
  console.log(`\n${ok} passed, ${bad} failed`);
  process.exit(bad ? 1 : 0);
})();
