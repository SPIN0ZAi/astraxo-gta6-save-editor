'use strict';
// Free key · by NotHGM (Trial, 2026-12-17). The owner: "he can toggle it on and then he can go ahead ... and he can
// toggle it on and off if he wants". NotHGM said yes, as long as his name shows. A switch in the GarlicSaves card: on, this
// editor gets the official Save Garage (by NotHGM) from his GitHub releases when it is not on the PC, starts it without a
// window, has the user sign in to GarlicSaves there once, and from then on Save Garage pairs, downloads, unlocks, locks and
// uploads in the background (the Save Garage bridge, engine/sgbridge.py and engine/sginstall.py); this editor edits. Off:
// the user's own GarlicSaves key, as before.
//
// This file draws and decides; app.js hands in its window (sgHost(), see HOOK.md of this change): state, t, tv, esc, icon,
// button, heading, crumbs, slotLabel, restoreLine, uploadWho, savesLine, blocked, running, perform, phone, off. The engine
// sends codes and numbers (state.sg); the words are in ui/sgkey.locales.js (keys sgk*, errors.sg_*, stages). Everything from
// the engine goes through esc(). state.sg is null where there is no switch (not Windows): then nothing here draws anything.
(() => {
  // His name, never translated. The owner, 2026-12-17: "just say by NotHGM", and no link to his GitHub in the tool (NotHGM
  // is credited on our GitHub page and in the release notes). Plain text on the card and in About & credits.
  const BY = 'by NotHGM';
  const CREDIT = 'Free key · by NotHGM';
  const SETTING_UP = ['check', 'download', 'install', 'start', 'signin', 'wait'];
  const HINTS = ['ipv4_fallback', 'ipv6_data_unreached'];
  const STEPS = {sg_slot:2, sg_ready:3, sg_own:3};   // which of the four steps a task of the bridge belongs to (app.js stepOf)
  const FLOWS = {sg_ready:['sg_start','sg_take','encrypting','preparing','sg_ready'], sg_slot:['sg_start','decrypting','ready'], sg_own:['encrypting','importing','ready_to_upload']};
  const COACH = {sg_start:'clock', sg_take:'save', decrypting:'key', encrypting:'key', pair_waiting_console:'console', waiting_console:'console'};

  // ---- what the engine sent -------------------------------------------------------------------------------------------
  const sg = s => s?.sg || null;
  const on = s => sg(s)?.on === true;
  const session = s => sg(s)?.session === true;
  const setup = s => sg(s)?.setup || null;
  const settingUp = s => SETTING_UP.includes(setup(s)?.step);
  const ready = s => on(s) && sg(s)?.ok === true && !sg(s)?.broken && !setup(s);
  // Save Garage does the task that runs: pairing and downloads while the switch is on; everything of a download it made
  // (also with the switch off), except "Send without Save Garage"
  const runs = s => ['pair','download'].includes(s?.job?.kind) ? on(s) : session(s) && s?.job?.kind !== 'sg_own';
  // the name the PS5 lists for this PC while Save Garage does the transfer
  const name = (text, yes) => yes ? String(text ?? '').replace(/GarlicTransfer/g,'Save Garage').replace(/Astra\s?XO/g,'Save Garage') : text;
  const word = (h, key) => { const w = h.t(key); return typeof w === 'string' ? w : ''; };

  // ---- the switch, in the GarlicSaves card ----------------------------------------------------------------------------
  function status(h) {
    const s = h.state, g = sg(s), u = setup(s), esc = h.esc, t = k => esc(word(h, k));
    if (u?.step === 'download') {
      const pct = typeof u.percent === 'number' ? Math.max(0, Math.min(100, u.percent)) : null;
      return `<div class="sgk-now"><span class="sgk-spin" aria-hidden="true"></span><b>${t('sgkDownload')}</b></div><div class="sgk-bar" role="progressbar" aria-label="${t('sgkDownload')}" aria-valuemin="0" aria-valuemax="100"${pct === null ? '' : ` aria-valuenow="${Math.round(pct)}"`}><i style="width:${pct === null ? 8 : pct}%"></i></div><small class="sgk-pct mono">${pct === null ? '' : `${Math.round(pct)}%`}${u.total ? ` · ${(u.got / 1048576).toFixed(1)} / ${(u.total / 1048576).toFixed(1)} MB` : ''}</small>`;
    }
    if (['check','install','start','wait'].includes(u?.step)) {
      const k = {check:'sgkCheck', install:'sgkInstall', start:'sgkStart', wait:'sgkWaitTask'}[u.step];
      return `<div class="sgk-now"><span class="sgk-spin" aria-hidden="true"></span><b>${t(k)}</b></div>`;
    }
    if (u?.step === 'signin') {
      const left = Number.isInteger(u.left) ? `<small class="muted">${esc(h.tv('sgkLeft', {n:Math.max(1, Math.ceil(u.left / 60))}))}</small>` : '';
      return `<div class="sgk-sign"><b>${t('sgkSignT')}</b><code class="sgk-code mono" id="sgk-code">${esc(u.code || '')}</code><small>${t('sgkSignD')}</small>${left}${h.button(word(h, 'sgkOpen'),'sg_signin_open','small-btn',false,'id="sgk-open"')}</div>`;
    }
    if (u?.step === 'error') {
      const code = String(u.error?.code || 'sg_failed'), text = word(h, 'sgkE_' + code) || word(h, 'sgkE_sg_failed');
      return `<p class="sgk-err" role="alert" id="sgk-err">${esc(text)}${u.error?.detail ? `<small class="mono">${esc(String(u.error.detail).slice(0, 160))}</small>` : ''}</p>`;
    }
    if (on(s) && g.broken) return `<p class="sgk-err" id="sgk-fix">${t('sgkE_sg_install')}</p>${h.button(word(h, 'sgkFix'),'sg_fix','small-btn',h.off)}`;   // 2.0.0: a failed install's copy
    if (on(s) && !g.installed) return `<p class="sgk-err" id="sgk-fix">${t('sgkGone')}</p>${h.button(word(h, 'sgkFix'),'sg_fix','small-btn',h.off)}`;
    if (on(s) && !g.ok) return `<p class="sgk-err" id="sgk-fix">${esc(h.tv('sgkOld', {v:g.version || '?'}))}</p>${h.button(word(h, 'sgkFix'),'sg_fix','small-btn',h.off)}`;
    if (ready(s)) return `<span class="chip ok" id="sgk-ready">${h.icon('check')}${t('sgkReady')}</span><small class="muted">${t('sgkReadyLine')}</small>`;
    return `<small class="muted">${t('sgkOffLine')}</small>`;
  }
  function card(h) {
    const s = h.state;
    if (!sg(s) || h.phone) return '';
    const pressed = on(s) || settingUp(s), t = k => h.esc(word(h, k));
    const how = `<ol class="sgk-steps"><li>${t('sgkStep1')}</li><li>${t('sgkStep2')}</li><li>${t('sgkStep3')}</li></ol><small class="muted">${t('sgkStepOff')}</small>`;
    const steps = pressed ? `<details class="sgk-how"><summary>${t('sgkHow')}</summary>${how}</details>` : how;
    return `<div class="sgk${pressed ? ' on' : ''}" id="sgk"><div class="sgk-row"><button type="button" class="sgk-switch" id="sgk-switch" data-action="sg_bridge" aria-pressed="${pressed}" ${h.off && !settingUp(s) ? 'disabled' : ''}><span class="sgk-track" aria-hidden="true"><span class="sgk-knob"></span></span><span class="sgk-name">${t('sgkTitle')}</span></button><span class="sgk-trial">${t('sgkTrial')}</span></div><div class="sgk-status" role="status">${status(h)}</div>${steps}<div class="sgk-by" id="sgk-by"><b>${BY}</b></div></div>`;
  }

  // ---- while Save Garage works on a task --------------------------------------------------------------------------------
  function runLine(h) {
    const s = h.state;
    if (!h.running() || !runs(s)) return '';
    const w = s.job.sg || {}, who = {sg:'sgkWhoSg', garlic:'sgkWhoGarlic', both:'sgkWhoBoth'}[w.who];
    const queue = Number.isInteger(w.position) && w.position > 0 ? h.tv('sgkQueue', {n:w.position}) : w.waits ? word(h, 'sgkQueueWait') : '';
    const hint = HINTS.includes(w.hint) ? word(h, 'sgkH_' + w.hint) : '';
    return `<p class="muted small" id="sg-line">${h.esc([word(h, 'sgkWorking'), who ? word(h, who) : '', queue, word(h, 'sgkKeepClosed'), hint].filter(Boolean).join(' '))}</p>`;
  }
  function stage(st, h) {                               // a step's words while Save Garage does it ('' = the editor's own)
    return runs(h.state) ? word(h, 'sgkSt_' + st) : '';
  }
  function flow(j, steps, s) {                          // the timeline of a task Save Garage does
    if (!steps || !runs(s)) return steps;
    return j.kind === 'patch' ? steps.filter(st=>!['encrypting','importing'].includes(st)) : ['pair','download','upload'].includes(j.kind) ? ['sg_start', ...steps] : steps;
  }
  function coachRun(h) {                                // "What to do next" while Save Garage works
    const st = h.state?.job?.stage;
    if (!h.running() || !runs(h.state) || !COACH[st]) return null;
    if (st === 'pair_waiting_console' || st === 'waiting_console')
      return [COACH[st], word(h, 'sgkC_' + st), h.tv('sgkOnPs5', {path:name(h.t(st === 'pair_waiting_console' ? 'pairPath' : 'transferPath'), true)})];
    return [COACH[st], word(h, 'sgkC_' + st), word(h, 'sgkCD_' + st)];
  }
  function coachReady(h) {                              // a download of Save Garage, prepared: "Get the save ready" comes first
    const s = h.state;
    return s?.readyToUpload && session(s) && !sg(s).ready ? ['key', word(h, 'sgkC_ready'), word(h, 'sgkCD_ready')] : null;
  }

  // ---- the edit page: the saves of this download Save Garage has not unlocked --------------------------------------------
  function waiting(h) {
    const s = h.state, rows = session(s) && !s.uploaded ? sg(s).waiting || [] : [];
    if (!rows.length) return '';
    const sum = rows.length === 1 ? word(h, 'sgkMore1') : h.tv('sgkMoreN', {n:rows.length});
    return `<details class="manual" id="sg-waiting"><summary>${h.esc(sum)}</summary><p class="muted small">${h.esc(word(h, 'sgkMoreD'))}</p><div class="actions">${rows.map(r=>h.button(h.tv('sgkGet', {name:h.slotLabel(r.file)}),'sg_slot','small-btn',h.blocked(),`data-file="${h.esc(r.file)}"`)).join('')}</div></details>`;
  }

  // ---- the upload step of a download Save Garage made --------------------------------------------------------------------
  const readyFirst = s => session(s) && !sg(s).ready;
  function own(h) {                                     // the switch is off: this editor's own upload instead
    return session(h.state) && !on(h.state) ? `<div class="note" id="sg-own"><span>${h.esc(word(h, 'sgkOwnD'))}</span>${h.button(word(h, 'sgkOwnB'),'sg_own','small-btn',h.blocked())}</div>` : '';
  }
  function swapNote(h) {
    const s = h.state;
    return session(s) && (s.slots || []).some(x=>x.modified && x.swappedFrom?.user) ? `<div class="banner warn" id="sg-swap" role="note"><span><strong>${h.esc(word(h, 'sgkSwapT'))}</strong>${h.esc(word(h, 'sgkSwapD'))}</span></div>` : '';
  }
  const uploadNotes = h => swapNote(h) + own(h);
  function readyView(h) {                               // before the delete step: Save Garage locks the edited saves first
    const s = h.state, names = (s.slots || []).filter(x=>x.modified).map(x=>h.slotLabel(x.file)).join(', ');
    const lead = names ? h.tv('sgkReadyLock', {names}) : word(h, 'sgkReadyOrig');
    return h.heading(word(h, 'sgkReadyT'), word(h, 'sgkReadyS'), 3) + `<div class="card-body">${h.restoreLine('up')}<div class="manifest">${h.uploadWho() + h.savesLine()}</div><div class="instruction" id="sg-ready"><strong>${h.esc(lead)}</strong><span>${h.esc(word(h, 'sgkReadyNext'))}</span></div>${uploadNotes(h)}<p class="muted small">${h.esc(word(h, 'sgkReadyFoot'))}</p><div class="actions">${h.button('← ' + word(h, 'sgkBack'),'editAgain','ghost back-btn',h.blocked())}${h.button(word(h, 'sgkReadyBtn') + ' →','sg_ready','primary',h.blocked())}</div></div>`;
  }

  // ---- errors of its tasks: the way on (their words are UI_COPY[lang].errors.sg_*) ----------------------------------------
  function errorAction(code, s) {
    if (code === 'sg_not_ready' || code === 'sg_check') return ['sg_ready','retry'];
    if (['sg_autosave_big','sg_not_here','sg_broken'].includes(code) || s?.job?.kind === 'sg_slot') return ['dismiss','returnEdit'];
    return null;
  }

  // ---- About & credits: its own section (app.js's sec(title, lines) draws it) ---------------------------------------------
  function about(h, sec) {
    return sec(word(h, 'sgkAboutT'), [h.esc(word(h, 'sgkAboutD')), `<span class="mono">${h.esc(CREDIT)}</span>`]);
  }

  // ---- clicks: true when this file took the click ---------------------------------------------------------------------------
  function action(act, el, h) {
    if (act === 'sg_bridge') { h.perform('sg_bridge', {on:!(on(h.state) || settingUp(h.state))}); return true; }
    if (act === 'sg_fix') { h.perform('sg_bridge', {on:true}); return true; }     // switch on, Save Garage gone or old: get it again
    if (act === 'sg_slot') { h.perform('sg_slot', {file:el?.dataset?.file || ''}); return true; }
    if (act === 'sg_signin_open') { h.perform(act, {}); return true; }
    return false;
  }

  window.SGKey = {BY, CREDIT, STEPS, FLOWS, on, session, runs, ready, settingUp, name, card, runLine, stage, flow, coachRun, coachReady, waiting,
    readyFirst, readyView, uploadNotes, errorAction, action, about,
    keyFree:s=>on(s),                                   // the free key is on: this editor's own GarlicSaves key is not needed
    hideKey:s=>on(s) && (session(s) || !s?.hasSession)}; // ... and its key card stays away, but for a download this editor made
})();
