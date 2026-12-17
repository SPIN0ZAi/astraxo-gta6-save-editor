'use strict';
// Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
// additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
// Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage; NotHGM does not
// make, check or support it. See NOTICE.md.
//
// 2026-12-11 The Money page (the owner, with a picture of Save Garage's: "make it same exactly but in out theme and even
// better look then him more animated and advanced!"). What it shows is Save Garage's idea: BuckMe's card, the bank with what
// shops can spend, a fix for stuck money, one card per balance. The look, the words and everything that moves are ours:
//   the card      BuckMe's bank card in its tier, Family Savings tucked behind it; it tilts, a click turns it
//   the bank      the amount, and the account's own four boxes as glass tubes that fill while a number is typed; beside
//                 them the pile of money that is only shown
//   small cards   Family Savings, BuckMe pending, the bed stash, cash: a click anywhere on one puts the cursor in its box
//
// The rows are money.scan's (engine/bank.py explains them): `safe` is the most shops can spend, `max` the most the game
// shows. Max fills to `safe`; more is never blocked, but stands behind a switch (Show more). It is on when he turns it on,
// and by itself while the amount is above `safe`. "Make it spendable" (Trial) is the bank row's `repair`: its money goes into
// the boxes shops look in, also when the amount stays the same (keeps()). It sets the amount to what those boxes hold, and
// says before and after the click how much has no room and leaves the bank.
//
// This file draws and decides; app.js owns the amounts (draft) and hands in its window (moneyHost). pane() is the whole page
// as HTML; a click or a typed number draws #mny again through h.paint, which changes only what differs: the digits, the tubes
// and the cards get new values of --d, --f, --p and move there by themselves (ui/money-page.css), the cursor stays. So all
// state is in S and nothing is kept in the page. All text from a save goes through esc().
// Review 2026-12-11 (two reviewers): an empty box he is still typing in is not wrong yet (no red, the last good amount
// stays drawn); a wrong box says so under itself, not in the bar at the bottom; Max mends a wrong box; the fold keeps its
// state; the flight plays once; the tubes fill when the bills land.
(() => {
  const KINDS = ['bank', 'savings', 'pending', 'stash', 'cash'], TIERS = {standard:'Standard', silver:'Silver', gold:'Gold', premium:'Premium'};
  const SHOW_MAX = 999999999, COLS = 10, BILLS = 10, FLIGHT = 1900;
  // more: rows whose switch he turned on; fix: banks "Make it spendable" was pressed for; fly: when it was pressed (the bills
  // fly for FLIGHT ms, then they are not drawn again); why: the fold is open; last: the last good amount of each box; typing:
  // the box he types in now
  const S = {more:new Set(), fix:new Set(), flip:false, fly:0, why:false, last:new Map(), typing:null};
  function reset() { S.more.clear(); S.fix.clear(); S.last.clear(); S.flip = false; S.fly = 0; S.why = false; S.typing = null; }

  // ---- the rows and what may go in them -------------------------------------------------------------------------------
  const mine = i => !i.src && KINDS.includes(i.kind);
  const rowsOf = h => h.rows.filter(mine).sort((a, b)=>KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind) || a.inv - b.inv);
  const most = i => Number(i.max) || (i.kind === 'cash' ? 20000 : SHOW_MAX);
  // one row as the page shows it now. v: its amount (a wrong box counts as no change; an empty box he is typing in keeps the
  // last good amount: wait), cap: what Max fills it to (a save that already shows more than is safe has the switch on, but
  // only he asks for still more: wants)
  function view(h, i) {
    const key = h.key(i), raw = h.draft[key] ?? h.money(i.value), n = raw === h.money(i.value) ? i.value : h.parse(raw), top = most(i), lim = Math.min(top, Number(i.safe ?? top));
    const wait = n === null && S.typing === key && !String(raw).replace(/[,\s]/g, ''), bad = n === null && !wait;
    const v = n === null ? (wait && S.last.has(key) ? S.last.get(key) : i.value) : n === i.value ? i.value : Math.min(n, top);
    if (n !== null) S.last.set(key, v);
    const fix = i.kind === 'bank' && S.fix.has(key), wants = top > lim && (S.more.has(key) || v > lim && v !== i.value), more = wants || v > lim;
    return {i, key, raw, bad, wait, v, lim, top, fix, more, cap:wants ? top : Math.max(lim, v), over:n !== null && n !== i.value && n > top, changed:!bad && v !== i.value || fix, stuck:Number(i.stuck) || 0};
  }
  // stuck money can be made spendable when the bank's own boxes are known (an account without one has no tier and holds $0)
  const fixable = x => x.i.kind === 'bank' && x.stuck > 0 && x.lim > 0 && !!TIERS[x.i.tier];
  // the bank: what shops can spend, what is only shown, and the four boxes [{cap, shut, held}]. As it is in the save, or as
  // the engine will write it: the own boxes in the game's order, the rest beside them
  function bankOf(x) {
    const boxes = (x.i.boxes || []).map(([cap, held])=>({cap:Number(cap) || 0, shut:held === null, held:Number(held) || 0}));
    if (!x.changed) return {boxes, spend:Number(x.i.spend ?? Math.min(x.v, x.lim)), only:x.stuck};
    let left = Math.min(x.v, x.lim); const spend = left;
    for (const b of boxes) if (!b.shut) { b.held = Math.min(b.cap, left); left -= b.held; }
    return {boxes, spend, only:Math.max(0, x.v - x.lim)};
  }
  const put = (h, x, amount) => { h.draft[x.key] = h.money(amount); };
  // Max: up to the safe maximum (or to all the game shows, with the switch on). It never lowers an amount, it mends an empty
  // or wrong box, and money that is stuck in the bank becomes spendable with it
  function max(h, x) { if (x.bad || x.wait || x.v < x.cap) put(h, x, x.cap); if (fixable(x)) S.fix.add(x.key); }
  const full = x => !x.bad && !x.wait && x.v >= x.cap && (!fixable(x) || x.changed);
  function undo(h, x) { put(h, x, x.i.value); S.fix.delete(x.key); S.more.delete(x.key); }
  const maxAll = h => { for (const i of rowsOf(h)) max(h, view(h, i)); };
  const undoAll = h => { for (const i of rowsOf(h)) undo(h, view(h, i)); };
  const open = h => rowsOf(h).some(i=>!full(view(h, i)));
  // "Make it spendable": as much as the own boxes hold. What has no room leaves the bank, unless he keeps it with the switch
  function spendable(h, x) { if (!fixable(x)) return; S.more.delete(x.key); S.fix.add(x.key); put(h, x, Math.min(x.i.value, x.lim)); }
  function more(h, x) {
    if (x.more) { S.more.delete(x.key); if (x.v > x.lim) { put(h, x, x.lim); if (fixable(x)) S.fix.add(x.key); } return; }
    S.more.add(x.key);
    if (x.fix && x.v === x.lim && x.i.value > x.v) put(h, x, Math.min(x.i.value, x.top));      // the money the fix left out stays after all (not a typed amount)
  }
  // the quick steps of the bank: a tenth and a half of its limit, in round numbers (Standard +1,000 / +5,000, Premium
  // +100,000 / +1,000,000). A step that does not fit below Max is off: the buttons add what they say
  const NICE = [1000, 2500, 5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000];
  const steps = x => { const base = x.lim > 0 ? Math.min(x.lim, 2000000) : 2000000, nice = n => NICE.filter(s=>s <= n).at(-1) || NICE[0]; return [nice(base / 10), nice(base / 2)]; };

  // ---- small pieces -----------------------------------------------------------------------------------------------------
  const usd = (h, n) => '$' + h.money(n);
  const flying = () => S.fly > 0 && Date.now() - S.fly < FLIGHT;
  // an amount in rolling digits: always ten columns and three commas, each digit a strip that stands at --d. The row moves
  // left by the columns in front (--h, --c), so nothing around it changes place when a digit is added
  function roll(h, n, cls = '') {
    const s = String(Math.max(0, Math.round(n))).slice(0, COLS), off = COLS - s.length, all = s.padStart(COLS, '0');
    let commas = 0, out = '';
    for (let k = 0; k < COLS; k++) {
      if (k && (COLS - k) % 3 === 0) { const gone = k <= off; if (gone) commas++; out += `<i class="mny-c${gone ? ' off' : ''}"></i>`; }
      out += `<i class="mny-d${k < off ? ' off' : ''}" style="--d:${all[k]};--k:${COLS - k}"></i>`;
    }
    return `<span class="mny-roll${cls ? ' ' + cls : ''}" style="--h:${off};--c:${commas}"><span class="screen-reader">${usd(h, n)}</span><span class="mny-usd" aria-hidden="true">$</span><span class="mny-ds" aria-hidden="true">${out}</span></span>`;
  }
  const nameOf = (h, i) => i.kind === 'cash' ? h.tv('mnyCash',{who:h.who[i.inv] || `${h.t('character')} ${Number(i.inv) + 1}`}) : h.t({bank:'mnyBank', savings:'mnySavings', pending:'mnyPending', stash:'mnyStash'}[i.kind]);
  const trial = h => `<em class="trial-chip">${h.esc(h.t('trialTag'))}</em>`;
  const lineId = x => `mny-say-${x.i.kind}-${x.i.inv}`;          // the line under a box: it says what is wrong with it
  const box = (h, x, id, end = '') => `<span class="mny-box${x.bad ? ' bad' : ''}"><span class="mny-sign" aria-hidden="true">$</span><input class="money-input mny-in" id="${id}" data-money="${h.esc(x.key)}" value="${h.esc(x.raw)}" inputmode="numeric" autocomplete="off" aria-label="${h.esc(`${nameOf(h, x.i)} · ${h.t('mnyNew')}`)}" aria-describedby="${lineId(x)}" aria-invalid="${x.bad}" ${h.blocked() ? 'disabled' : ''}>${end}</span>`;
  const maxBtn = (h, x) => `<button type="button" class="mny-btn mny-max" data-action="rowMax" data-key="${h.esc(x.key)}" aria-label="${h.esc(`${nameOf(h, x.i)}: ${h.t('mnyMax')} ${usd(h, x.cap)}`)}" ${h.blocked() || full(x) ? 'disabled' : ''}>${h.esc(h.t('mnyMax'))}</button>`;
  const back = (h, x, word = false) => `<button type="button" class="mny-undo${word ? ' word' : ''}" data-action="rowReset" data-key="${h.esc(x.key)}" aria-label="${h.esc(`${nameOf(h, x.i)}: ${h.t('mnyUndo')}`)}" ${h.blocked() || !(x.changed || x.bad) ? 'disabled' : ''}>${h.icon('undo')}${word ? `<span>${h.esc(h.t('mnyUndo'))}</span>` : ''}</button>`;
  const swap = (h, x, cls, words) => `<button type="button" class="mny-more ${cls}${x.more ? ' on' : ''}" data-action="mnyMore" data-key="${h.esc(x.key)}" aria-pressed="${x.more}" aria-label="${h.esc(h.tv('mnyMore',{x:usd(h, x.lim)}))}" title="${h.esc(h.tv('mnyMore',{x:usd(h, x.lim)}))}" ${h.blocked() ? 'disabled' : ''}><span class="mny-track" aria-hidden="true"><i></i></span>${words}</button>`;
  // "now $5,000", and once it changes "was $5,000 → $7,000" in the same place
  const nowLine = (h, x) => `<p class="mny-now"><span>${h.esc(h.t(x.changed ? 'mnyWas' : 'mnyNowS'))}</span> <b>${usd(h, x.i.value)}</b>${x.changed ? ` <span class="mny-to"><i aria-hidden="true">→</i> <b>${usd(h, x.v)}</b></span>` : ''}</p>`;

  // ---- BuckMe's card ----------------------------------------------------------------------------------------------------
  const tierOf = i => TIERS[i.tier] ? i.tier : '';             // no tier: no name on it (the colours of Standard)
  function wallet(h, x, B, sav, pend) {
    const line = (k, n, cls = '') => `<span class="mny-line ${cls}"><span>${h.esc(h.t(k))}</span><b>${usd(h, n)}</b></span>`, t = tierOf(x.i), turn = `<span class="mny-turn" aria-hidden="true">${h.icon('refresh')}</span>`;
    const art = '<span class="mny-art" aria-hidden="true"><i class="mny-sun"></i><i class="mny-sea"></i><i class="mny-palm p1"></i><i class="mny-palm p2"></i></span><span class="mny-sheen" aria-hidden="true"></span>';
    const front = `<span class="mny-face mny-front">${art}<span class="mny-brand"><b>BuckMe</b>${t ? `<em>${TIERS[t]}</em>` : ''}</span><span class="mny-chip" aria-hidden="true"><i></i></span><span class="mny-bal"><small>${h.esc(h.t('mnyBank'))}</small>${roll(h, x.v, 'big')}</span>${turn}</span>`;
    const rear = `<span class="mny-face mny-rear"><span class="mny-strip" aria-hidden="true"></span><span class="mny-lines">${line('mnyCan', B.spend, 'good')}${line('mnyShown', B.only, B.only ? 'warn' : '')}${pend ? line('mnyWay', pend.v) : ''}${line('mnyLimit', x.lim)}</span><span class="mny-sheen" aria-hidden="true"></span>${turn}</span>`;
    const say = `${h.t('mnyCard')}${t ? ', ' + TIERS[t] : ''}: ${usd(h, x.v)}. ${h.t('mnyCan')}: ${usd(h, B.spend)}. ${h.t('mnyShown')}: ${usd(h, B.only)}. ${h.t('mnyTurn')}`;
    return `<div class="mny-wallet t-${t || 'standard'}${sav ? '' : ' alone'}" id="mny-wallet">${sav ? `<button type="button" class="mny-tuck" data-action="mnyFocus" data-for="${inId(sav.i)}" aria-label="${h.esc(`${nameOf(h, sav.i)}: ${usd(h, sav.v)}`)}">${HOUSE}<span>${h.esc(nameOf(h, sav.i))}</span>${roll(h, sav.v, 'end')}</button>` : ''}`
      + `<div class="mny-tilt"><button type="button" class="mny-flip${S.flip ? ' on' : ''}" id="mny-flip" data-action="mnyFlip" aria-pressed="${S.flip}" aria-label="${h.esc(say)}" title="${h.esc(h.t('mnyTurn'))}">${front}${rear}</button></div></div>`;
  }

  // ---- the bank ---------------------------------------------------------------------------------------------------------
  // a box as a glass tube: its width by its size (a log scale: 15,000 and 1,500,000 side by side), its filling by --f
  const wide = cap => (Math.log10(Math.max(10, cap)) - 3.25).toFixed(2);
  const frac = (n, of) => of > 0 ? Math.min(1, n > 0 ? Math.max(.035, n / of) : 0) : 0;
  function tube(h, b, k) {
    const f = frac(b.held, b.cap), tier = Object.values(TIERS)[k] || '';
    return `<li class="mny-tube${b.shut ? ' shut' : f >= 1 ? ' full' : f > 0 ? ' some' : ''}" style="--w:${wide(b.cap)};--f:${f.toFixed(4)};--k:${k}"><span class="mny-cap"><em>${tier}</em>${usd(h, b.cap)}</span><span class="mny-glass" aria-hidden="true">${b.shut ? `${h.icon('lock')}` : '<i class="mny-liq"></i>'}</span>${b.shut ? `<span class="mny-held">${h.esc(h.t('mnyStory'))}</span>` : `<b class="mny-held">${usd(h, b.held)}</b>`}</li>`;
  }
  // the pile: one bundle for each digit of what is only shown; with nothing stuck a check and "Nothing stuck"
  function pile(h, n) {
    const high = n > 0 ? Math.min(6, Math.max(1, String(n).length - 3)) : 0;
    return `<span class="mny-pile">${[0, 1, 2, 3, 4, 5].map(k=>`<i class="${k < high ? 'on' : ''}" style="--k:${k}" aria-hidden="true"></i>`).join('')}<b class="mny-clear"${n > 0 ? ' aria-hidden="true"' : ''}><span class="mny-okc">${h.icon('check')}</span><span>${h.esc(h.t('mnyFree'))}</span></b></span>`;
  }
  // stuck money: the yellow card with the fix, green once it is pressed. Both stand in one place that is as high as the
  // longest of their texts (the two ghosts), so the page below never moves. Money with no room is said before the click
  // (on the button and in an amber line) and after it, in the same amber line: it is his money
  function problem(h, x, B) {
    if (!(x.stuck > 0)) return '';
    const can = fixable(x), b = n => `<b>${usd(h, n)}</b>`, gone = can ? x.i.value - Math.min(x.i.value, x.lim) : 0, say = (k, v = {}) => h.esc(h.t(k)).replace(/\{(\w+)\}/g, (m, w)=>w in v ? v[w] : m);
    // before the click the switch is on (the save shows more than the limit): the amber line says what the button does and that
    // Max keeps it; "turn on the switch" is said only after the click, when the switch is off (re-check, 2026-12-11)
    const keep = say('mnyFixedSub',{button:h.esc(h.t('generate'))}), room = gone > 0 ? say('mnyRoom',{z:b(gone), x:b(x.lim)}) : '';
    const lost = room ? `${room} ${say('mnyGone',{more:h.esc(h.tv('mnyMore',{x:usd(h, x.lim)}))})}` : '', goes = room ? `${room} ${say('mnyGoes',{max:h.esc(h.t('mnyMax'))})}` : '';
    const note = (ok, title, text, warn, end, id = '') => `<div class="mny-note${ok ? ' ok' : ''}${id ? '' : ' ghost'}"${id ? ` id="${id}" role="status"` : ' aria-hidden="true"'}><span class="mny-mark" aria-hidden="true">${h.icon(ok ? 'check' : 'alert')}</span><div><strong>${title}</strong>${text ? `<p>${text}</p>` : ''}${warn ? `<p class="mny-warn">${h.icon('alert')}<span>${warn}</span></p>` : ''}</div>${end}</div>`;
    const words = `${h.icon('bolt')}<span>${h.esc(gone > 0 ? h.tv('mnyFixTo',{x:usd(h, x.lim)}) : h.t('mnyFix'))}</span> ${trial(h)}`, bad = [say('mnyStuck',{x:b(x.stuck), y:b(x.i.value)}), say('mnyStuckSub'), goes];
    const lower = gone > 0 && x.v === x.lim && x.i.value > x.v, good = [`${say('mnyFixed',{x:b(B.spend)})} <span>${keep}</span>`, !lower && B.only > 0 ? say('mnyKept',{y:b(x.v)}) : '', lower && !x.more ? lost : ''];   // "turn on the switch" only while it is off
    const live = x.changed && !x.bad ? note(true, ...good, back(h, x, true), 'mny-problem') : note(false, ...bad, can ? `<button type="button" class="mny-fix" data-action="mnyFix" data-key="${h.esc(x.key)}" ${h.blocked() ? 'disabled' : ''}>${words}</button>` : '', 'mny-problem');
    const undoGhost = `<span class="mny-undo word">${h.icon('undo')}<span>${h.esc(h.t('mnyUndo'))}</span></span>`;
    return `<div class="mny-notes" id="mny-notes">${live}${note(false, ...bad, can ? `<span class="mny-fix">${words}</span>` : '')}${note(true, `${say('mnyFixed',{x:b(x.lim)})} <span>${keep}</span>`, gone > 0 ? '' : say('mnyKept',{y:b(x.top)}), lost, undoGhost)}</div>`;
  }
  // 1.2.7: above the safe maximum the bank writes Family Savings boxes under the account (engine bank._bank: 400,000, 500,000,
  // 1,000,000, then more 1,000,000 boxes), each box with its money row. Past BOX_WARN boxes the page says so: no PS5 test,
  // and a player of Save Garage (#21) saw buying slow down with 3,218 extra money stacks (a different kind of box)
  const BOX_WARN = 100;
  const boxesFor = over => over <= 0 ? 0 : over <= 400000 ? 1 : over <= 900000 ? 2 : 3 + Math.ceil(Math.max(0, over - 1900000) / 1000000);
  function bank(h, x, B) {
    const plus = n => `<button type="button" class="mny-btn" data-action="mnyAdd" data-key="${h.esc(x.key)}" data-by="${n}" ${h.blocked() || x.bad || x.v + n > x.cap ? 'disabled' : ''}>+${usd(h, n)}</button>`, t = tierOf(x.i);
    const sum = B.boxes.reduce((a, b)=>a + Number(wide(b.cap)), 0); let at = 0;     // the bills fly to the middle of each tube that is open
    const goals = B.boxes.map(b=>{ const w = Number(wide(b.cap)); at += w; return b.shut ? null : Math.round((at - w / 2) / sum * 80); }).filter(n=>n !== null), fly = flying() && goals.length;
    const flight = fly ? `<span class="mny-fly" aria-hidden="true">${Array.from({length:14}, (_, k)=>`<i style="--k:${k};--to:${goals[k % goals.length]};--y:${(k * 37) % 46}">$</i>`).join('')}</span>` : '';
    const now = `<span class="mny-long">${h.esc(h.t('mnyNow'))}</span><span class="mny-short">${h.esc(h.t('mnyNowS'))}</span>`, sub = x.bad ? `<small class="mny-bad" id="${lineId(x)}">${h.esc(h.tv('mnyWhole',{x:usd(h, x.cap)}))}</small>` : `<small id="${lineId(x)}">${h.esc(h.t('mnySafeSub'))}</small>`;
    return `<section class="mny-bank${x.changed ? ' chg' : ''}${x.bad ? ' wrong' : ''}" id="mny-bank" aria-labelledby="mny-bank-h">
      <header class="mny-bh"><h3 id="mny-bank-h">${h.esc(h.t('mnyBank'))}</h3>${t ? `<em class="mny-tier t-${t}">${TIERS[t]}</em>` : ''}<p class="mny-now">${now} <b>${usd(h, x.i.value)}</b>${x.changed && x.v !== x.i.value ? ` <span class="mny-to"><i aria-hidden="true">→</i> <b>${usd(h, x.v)}</b></span>` : ''}</p></header>
      ${problem(h, x, B)}${x.changed && boxesFor(x.v - x.lim) > BOX_WARN ? `<p class="mny-gap" id="mny-boxes" role="note">${h.icon('alert')}<span>${h.esc(h.tv('mnyBoxes',{n:h.money(boxesFor(x.v - x.lim)), r:h.money(2 * boxesFor(x.v - x.lim)), m:BOX_WARN}))}</span></p>` : ''}
      <div class="mny-enter">${box(h, x, 'mny-in-bank-' + x.i.inv, x.stuck > 0 && x.changed && !x.bad ? '' : back(h, x))}<div class="mny-quick">${steps(x).map(plus).join('')}${maxBtn(h, x)}</div></div>
      <div class="mny-rules"><p class="mny-safe">${h.icon(x.bad ? 'alert' : 'check')}<span><b>${h.esc(h.tv('mnySafe',{x:usd(h, x.lim)}))}</b>${sub}</span></p>${x.top > x.lim && x.lim > 0 ? swap(h, x, 'wide', `<span><b>${h.esc(h.tv('mnyMore',{x:usd(h, x.lim)}))}</b><small>${h.esc(h.t('mnyMoreSub'))}</small></span>`) : ''}</div>
      <div class="mny-hold${fly ? ' fly' : ''}"><div class="mny-own"><p class="mny-sum good"><span>${h.esc(h.t('mnyCan'))}</span>${roll(h, B.spend)}</p>${B.boxes.length ? `<ul class="mny-tubes">${B.boxes.map((b, k)=>tube(h, b, k)).join('')}</ul>` : ''}</div>
        <div class="mny-only${B.only > 0 ? ' on' : ''}"><p class="mny-sum"><span>${h.esc(h.t('mnyShown'))}</span>${roll(h, B.only)}</p>${pile(h, B.only)}</div>${flight}</div>
    </section>`;
  }

  // ---- the small cards --------------------------------------------------------------------------------------------------
  const inId = i => `mny-in-${i.kind}-${i.inv}`;
  const HOUSE = '<svg class="mny-house" viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 11.2 12 4l8.5 7.2M6 9.6V20h12V9.6"/><path d="M12 11.2v6M13.7 12.4c-.4-.5-1-.7-1.7-.7-1 0-1.7.5-1.7 1.2 0 1.7 3.5.8 3.5 2.5 0 .8-.8 1.3-1.8 1.3-.8 0-1.4-.3-1.8-.8"/></svg>';
  const ART = {
    savings:(h, x) => `<span class="mny-ring" style="--p:${frac(x.v, x.lim).toFixed(4)}"><i></i>${HOUSE}</span>`,
    pending:(h, x) => `<span class="mny-belt${x.v > 0 ? ' on' : ''}"><i></i><i></i><i></i><b>${h.icon('bank')}</b></span>`,
    stash:(h, x) => { const n = Math.min(12, Number(x.i.count) || 10), one = x.lim / n || 1;
      return `<span class="mny-crates" style="--n:${Math.ceil(n / 2)}">${Array.from({length:n}, (_, k)=>`<i style="--f:${frac(Math.max(0, Math.min(one, x.v - one * k)), one).toFixed(3)};--k:${k}"></i>`).join('')}</span>`; },
    cash:(h, x) => { const high = x.v > 0 ? Math.max(1, Math.round(x.v / x.top * BILLS)) : 0;
      return `<span class="mny-cash">${h.face(x.i.inv)}<span class="mny-stack">${Array.from({length:BILLS}, (_, k)=>`<i class="${k < high ? 'on' : ''}" style="--k:${k}"></i>`).join('')}</span></span>`; },
  };
  // the one line under a card's box: what is wrong with the box; how the game pays pending money in; the bed's boxes; that
  // more than the game's limit is not tested; else how much fits. [text, class]
  function foot(h, x) {
    const i = x.i, t = h.t, tv = h.tv;
    if (x.bad) return [tv('mnyWhole',{x:usd(h, x.cap)}), 'bad'];
    if (i.kind === 'stash') return [tv('mnyBeds',{n:Number(i.count) || 10, y:usd(h, x.lim / (Number(i.count) || 10))}), ''];
    if (i.kind !== 'pending') return x.more && i.kind !== 'cash' ? [t('mnyMoreNote'), 'warn'] : [tv('mnyUpTo',{x:usd(h, x.cap)}), x.over ? 'hit' : ''];
    const one = Number(i.payment) || 0, n = one ? Math.min(100, Math.ceil(x.v / one)) : 0, each = Math.min(x.v, Math.max(one, Math.ceil(x.v / (n || 1))));   // at most 100 payments: above the safe maximum each one is bigger
    return [!(x.v > 0) || !n ? t('mnyPay0') : n === 1 ? t('mnyPay1') : tv(x.v % n === 0 && x.v / n === each ? 'mnyPay' : 'mnyPayTo',{n, y:usd(h, each)}), x.more ? 'warn' : ''];
  }
  function card(h, x) {
    const i = x.i, name = nameOf(h, i), id = inId(i), [say, cls] = foot(h, x);
    return `<article class="mny-card k-${i.kind}${i.kind === 'cash' ? ` who-${i.inv === 1 ? 'j' : 'l'}` : ''}${x.changed ? ' chg' : ''}${x.bad ? ' wrong' : ''}" id="mny-c-${i.kind}-${i.inv}" data-action="mnyFocus" data-for="${id}">
      <span class="mny-draw" aria-hidden="true">${ART[i.kind](h, x)}</span>
      <div class="mny-title"><h3>${h.esc(name)}</h3>${nowLine(h, x)}</div>${i.kind === 'pending' || i.kind === 'stash' ? trial(h) : ''}
      <div class="mny-put">${box(h, x, id, back(h, x))}${maxBtn(h, x)}</div>
      <div class="mny-foot${cls ? ' ' + cls : ''}"><span id="${lineId(x)}">${h.esc(say)}</span>${x.top > x.lim && x.lim > 0 ? swap(h, x, 'slim', `<b>${h.esc(h.t('mnyMoreS'))}</b>`) : ''}</div>
    </article>`;
  }

  // ---- the page ---------------------------------------------------------------------------------------------------------
  const WHY = [['star', 'mnyWhy1'], ['alert', 'mnyWhy2'], ['clock', 'mnyWhy3'], ['money', 'mnyWhy4']];
  function pane(h) {
    const w = h.find('#mny-why'); if (w) S.why = !!w.open;       // the fold stays as he left it, also when only #mny is drawn
    const xs = rowsOf(h).map(i=>view(h, i)), bk = xs.find(x=>x.i.kind === 'bank'), B = bk && bankOf(bk), of = k => xs.find(x=>x.i.kind === k), small = xs.filter(x=>x !== bk);
    const touched = xs.some(x=>x.changed || x.bad), no = h.blocked();
    const head = `<header class="ecat-pane-head mny-head"><span class="ecat-ic" aria-hidden="true">${h.icon('money')}</span><div><h2>${h.esc(h.t('insMoney'))}</h2><p class="muted small">${h.esc(h.t('mnySub'))}</p></div>${xs.length ? `<div class="mny-do"><button type="button" class="mny-btn mny-back" data-action="mnyUndoAll" title="${h.esc(h.t('mnyUndoAll'))}" ${no || !touched ? 'disabled' : ''}>${h.icon('undo')}<span>${h.esc(h.t('mnyReset'))}</span></button><button type="button" class="mny-all" data-action="mnyAll" ${no || xs.every(full) ? 'disabled' : ''}>${h.icon('bolt')}<span>${h.esc(h.t('mnyAll'))}</span></button></div>` : ''}</header>`;
    const why = `<details class="mny-why" id="mny-why"${S.why ? ' open' : ''}><summary>${h.icon('info')}<span>${h.esc(h.t('mnyWhy'))}</span>${h.icon('chevron', 'mny-chev')}</summary><ul>${WHY.map(([ic, k])=>`<li>${h.icon(ic)}<span>${h.esc(h.t(k))}</span></li>`).join('')}</ul></details>`;
    // $0 has no row in a save: nothing to type in. 1.2.7: Lucia too (on 145 of the 385 saves of the owner's PC her card was
    // just missing; Save Garage 1.63.0 names the character with no cash row)
    const gaps = [0, 1].filter(n=>!xs.some(x=>x.i.kind === 'cash' && x.i.inv === n));
    const gap = gaps.map(n=>`<p class="mny-gap" id="no-${n ? 'jason' : 'lucia'}-cash">${h.face(n)}<span>${h.esc(h.t(n ? 'noJasonCash' : 'noLuciaCash'))}</span></p>`).join('');
    if (!xs.length) return `<div class="mny" id="mny">${head}<p class="mny-none">${h.icon('money')}${h.esc(h.t('mnyNone'))}</p>${why}</div>`;
    return `<div class="mny" id="mny">${head}${bk ? `<div class="mny-top">${wallet(h, bk, B, of('savings'), of('pending'))}${bank(h, bk, B)}</div>` : ''}`
      + `<div class="mny-cards n${small.length + gaps.length}">${small.map(x=>card(h, x)).join('')}${gap}</div>${why}</div>`;
  }
  // only #mny and the bar at the bottom: the rest of the page stays as it is
  function redraw(h) { h.paint('mny', pane(h), true); place(); h.done(); }

  // ---- the card under the mouse: it tilts after the pointer, the light on it too. One listener on the card itself ----------
  const T = {el:null, at:null, to:null, raf:0};
  const calm = () => typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion:reduce)').matches;
  function place() {
    const st = T.el?.style; if (!st?.setProperty) return;
    const [x, y] = T.to || [.5, .5];
    for (const [k, v] of [['--rx', `${((.5 - y) * 13).toFixed(2)}deg`], ['--ry', `${((x - .5) * 17).toFixed(2)}deg`], ['--mx', `${(x * 100).toFixed(1)}%`], ['--my', `${(y * 100).toFixed(1)}%`]]) if (T.to) st.setProperty(k, v); else st.removeProperty(k);
  }
  function aim() {
    T.raf = 0; const r = T.el?.getBoundingClientRect?.();
    if (!r?.width || !T.at) return;
    T.to = [Math.min(1, Math.max(0, (T.at[0] - r.left) / r.width)), Math.min(1, Math.max(0, (T.at[1] - r.top) / r.height))]; place();
  }
  function after(h) {
    const el = h.find('#mny-wallet');
    if (el !== T.el) {
      T.el = el; T.to = T.at = null;
      el?.addEventListener?.('pointermove', e=>{ if (e.pointerType !== 'mouse' || calm()) return; T.at = [e.clientX, e.clientY]; if (!T.raf) T.raf = window.requestAnimationFrame(aim); });
      el?.addEventListener?.('pointerleave', ()=>{ T.to = T.at = null; place(); });
    }
    place();
  }

  // ---- clicks and typing ------------------------------------------------------------------------------------------------
  function action(name, el, h) {
    const find = () => { const i = rowsOf(h).find(r=>h.key(r) === el.dataset.key); return i && !h.blocked() ? view(h, i) : null; };
    if (name === 'mnyFocus') {                                 // anywhere on a card: the cursor in its box
      const box = document.getElementById(el.dataset.for || ''); if (!box || box.disabled || document.activeElement === box) return true;
      box.focus({preventScroll:el.tagName !== 'BUTTON'}); box.select?.(); return true;
    }
    if (name === 'mnyFlip') { S.flip = !S.flip; redraw(h); return true; }
    if (name === 'mnyAll' || name === 'mnyUndoAll') { if (h.blocked()) return true; S.fly = 0; (name === 'mnyAll' ? maxAll : undoAll)(h); redraw(h); return true; }
    const what = {rowMax:max, rowReset:undo, mnyFix:spendable, mnyMore:more, mnyAdd:(a, x)=>{ if (!x.bad) put(a, x, Math.max(x.v, Math.min(x.cap, x.v + (Number(el.dataset.by) || 0)))); }}[name];
    if (!what) return false;
    const x = find(); if (!x) return /^mny/.test(name);        // rowMax and rowReset of another row (a skill, ammo): not ours
    S.fly = name === 'mnyFix' && fixable(x) ? Date.now() : 0; what(h, x); redraw(h);
    return true;
  }
  // a number gets its commas while he types; the cursor stays after the same digit
  function commas(el, h) {
    const v = String(el.value), raw = v.replace(/,/g, ''); if (!/^\d+$/.test(raw)) return;
    const nice = raw.replace(/\B(?=(\d{3})+(?!\d))/g, ','); if (nice === v) return;
    const at = typeof el.selectionStart === 'number' ? v.slice(0, el.selectionStart).replace(/\D/g, '').length : null;
    el.value = nice; h.draft[el.dataset.money] = nice;
    if (at === null || typeof el.setSelectionRange !== 'function') return;
    let k = 0; for (let d = 0; k < nice.length && d < at; k++) if (nice[k] !== ',') d++;
    el.setSelectionRange(k, k);
  }
  function input(el, h) { if (!rowsOf(h).some(i=>h.key(i) === el.dataset.money)) return false; S.typing = el.dataset.money; S.fly = 0; commas(el, h); redraw(h); return true; }

  // the cursor left a box: an empty box is wrong now, and more than the game can hold there (cash over 20,000) becomes the most
  // it can
  function leave(el, h) {
    const i = rowsOf(h).find(r=>h.key(r) === el.dataset.money); if (!i) return;
    const was = S.typing === el.dataset.money; S.typing = null;
    const x = view(h, i);
    if (x.over) { put(h, x, x.top); el.value = h.draft[x.key]; redraw(h); } else if (was && x.bad) redraw(h);
  }

  // ---- the Review ---------------------------------------------------------------------------------------------------------
  // one line of it for a changed money row, with the page's own names; i: the row with its newValue
  function review(h, i) {
    const x = view(h, i), B = x.i.kind === 'bank' ? bankOf(x) : null, same = x.v === i.value;
    const note = [!same && B?.only > 0 || !same && x.fix ? `${h.t('mnyCan')}: ${usd(h, B.spend)}` : '', B ? h.t('sharedAcc') : ''].filter(Boolean)[0];
    return `<li><span>${h.esc(nameOf(h, i))}${note ? ` <small>· ${h.esc(note)}</small>` : ''}${isTrial(x) ? ` <span class="trial">${h.esc(h.t('reviewTrial'))}</span>` : ''}</span><span class="mono">${same ? `<b>${h.esc(h.tv('mnyAgain',{x:usd(h, B ? B.spend : x.v)}))}</b>` : `${usd(h, i.value)} → <b>${usd(h, x.v)}</b>`}</span></li>`;
  }
  const isTrial = x => x.changed && (x.fix || x.i.kind === 'pending' || x.i.kind === 'stash');
  const trials = h => rowsOf(h).filter(i=>isTrial(view(h, i))).length;

  window.MoneyPage = Object.freeze({pane, after, action, input, leave, reset, mine, review, trials, maxAll, undoAll, open, keeps:key=>S.fix.has(key), _view:view, _bank:bankOf, _state:S});
})();
