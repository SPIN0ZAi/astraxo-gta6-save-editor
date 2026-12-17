'use strict';
// Outfit studio's 3D stage (Trial, 2026-12-10). Astra XO, GPL-3.0. Lucia or Jason in 3D, wearing the chosen clothes.
//
// Built on Save Garage by NotHGM (https://github.com/NotHGM/save-garage, GPL-3.0 with the additional terms in
// NOTICE-SaveGarage): its 3D viewer, ui/sg3d/viewer3d.js (v1.56.0, unchanged), draws the body and binds each garment
// to the body's bones by name and hides what other pieces cover (the game's layer masks); the way a look is put
// together here (body, garments by item id, the body's own hair unless strand hair is worn, cull, frame) follows its
// ui/app.js w3dApply. three.js 0.170 and meshoptimizer's decoder (MIT) are in ui/vendor, unchanged. See NOTICE.md.
//
// THE MODELS are Save Garage's, exported from the game's files and hosted at https://savegarage.dev/assets3d/. They
// are never part of this app. Nothing is fetched until the switch (Stage3D.switchEl) is on: a user turns it on, under a
// text that says the models are downloaded from savegarage.dev; the owner's build has it on from the start. The page then asks this editor's own server
// (GET /api/stage3d/..., engine/stage3d.py), which fetches only files the manifest names and checks each one.
//
// Load as a classic script (<script defer src="stage3d.js">): it adds the import map three.js needs before any module
// is loaded. API (window.Stage3D):
//   enabled() / setEnabled(on)       the switch (kept in this browser); 'stage3d-consent' on window when it changes;
//   choice()                         true / false (the user's own choice) or null (never chosen)
//   switchEl({lang})                 a ready switch: <label> with a checkbox and the savegarage.dev text
//   mount(el, {lang, tier, credit, pose})  a stage inside el. tier 'web' (default), 'face' (high-detail body for face and
//                                    hair, normal clothes) or 'hd' (all sharper, about 3x). credit: a source line on the
//                                    stage (default off: sources are in About & credits). pose 'relaxed' (default) | 'rest'
//     .setPose(name)                 'relaxed' (arms down, by code) or 'rest' (the files' own pose, arms out)
//     .setLook(who, pieces)          who 'lucia' | 'jason'; pieces [{item, code, slot}] (item: number or 8 hex digits), up to
//                                    60 (MAX_PIECES). Resolves {ok, who, shown, missing, similar, failed, drawn, bare, seconds,
//                                    bytes} (latest call wins); failed: the items whose file did not load this time; drawn: the
//                                    worn pieces on show; bare: {chest, hips} where the grey stand-in is worn (never a bare body;
//                                    Jason's chest is never "bare", accessory pieces whose masks hide the skin count as cover)
//     .photo({w, h, caption})        a PNG Blob of what is shown (w x h, default the stage's size), caption small at the bottom
//                                    (while a new body loads it waits; failure code 'busy' when it is still loading after 30 s)
//     .view(name)                    'full', 'face', 'top', 'legs', 'feet', 'hands' or 'back' (a smooth camera move)
//     .big(on)                       the stage over the whole window (a modal <dialog>) or back in its place; its own
//                                    button does the same, and Esc or the button's X takes it back (2026-12-12)
//     .turn(dir)                     -1 | 1: 45 degrees to the left or right, smoothly
//     .hide(ids) / .glow(id | null)  pieces not drawn (a look only) / the piece a row points at shines softly
//     .set({room, light, quality, shape}) / .settings()   kept in this browser. room true | false; light 'studio' | 'soft' |
//                                    'neon'; quality 'normal' (the tier above) | 'sharp' (hd); shape '' (the story's own) |
//                                    'thin' | 'regular' | 'toned' | 'muscle' (Save Garage's body shapes)
//     .dispose()
// The stage draws its own buttons (2026-12-11): the camera row with the two turn buttons, View settings and the room switch;
// 2026-12-12 the big view (the whole window).
//   create(opts) -> {on(name, fn), mount(el), setLook, view, big, turn, hide, glow, set, settings, setPose, dispose}: the same
//                                    stage for a page that mounts
//                                    later (ui/outfit-studio.js); words(lang): this file's texts (ui/stage3d.locales.js)
//   thumb(who, piece, size=256)      a picture of one piece alone (see-through webp, blob: URL kept in memory); only
//                                    while the switch is on; drawn one at a time off screen, after an idle moment
//   hasModel(who, piece)             true / false: the loaded index has a model for it; null: the index is not here yet
//   (2026-12-16, Outfit Studio 2) how the clothes sit on the body is in ui/stage3d-fit.js (window.Stage3DFit, loaded after this
//   file): hair under hats, clothes over clothes, shoes never taken away, the heels stand, the grey stand-in. Without it the stage
//   draws as before. mount/create opts.notes false: the stage writes no note of its own about pieces without a model.
//   Events on el (CustomEvent, detail): 'stage3d-loading' {who, done, total}; 'stage3d-ready' {who, shown, missing,
//   similar, failed, drawn, bare, seconds, bytes}; 'stage3d-miss' {item, code, slot, reason: 'none' | 'bad' | 'offline'} per piece without a
//   model; 'stage3d-failed' {reason: 'off' | 'webgl' | 'module' | 'offline' | 'blocked' | 'bad'}. After 'failed' the
//   stage hides itself (el gets class s3d-is-failed): the page shows its flat stage. Never an empty or broken view.
(function () {
  if (window.Stage3D) return;
  const SCRIPT = document.currentScript && document.currentScript.src;
  const BASE = new URL('./', SCRIPT || location.href).href;          // the ui folder
  const API = new URL('api/stage3d/', new URL('/', BASE)).href;       // the editor's server
  const KEY = 'astra.stage3d.on';
  const WHO = ['lucia', 'jason'];
  const BYTES_KEEP = 96 << 20;
  const MAX_PIECES = 60;                        // the studio's own limit (outfit-studio.js MAX_LOOK); game sets hold up to 60
  const FIT = () => window.Stage3DFit || null;  // ui/stage3d-fit.js, when the page loaded it
  const HATS = new Set(['hat', 'mask']);        // the index's slots whose pieces hide the hair under them
  const HOODS = new Set(['top', 'outer', 'full']);   // and the ones that may have a hood up (only what is above the head counts)
  // the depth of clothes over clothes (metres): each layer under another INSET deeper, at most MOST; jackets (Save Garage part
  // 'outer') OUTER nearer, as since 2026-12-11. Tuned on the fit test's probe outfits (2026-12-16, part E report: Save Garage's
  // 0.6 cm a layer left a hoodie through a jacket on 9-20 % of the jacket, 2 cm on 1.4 %)
  // heels: Lucia's heels stand (stage3d-fit.js heels) is OFF: tried 2026-12-16 with the clip's leg bones only, the high-heel
  // sandal 7010c858 and the foot came apart (part E report); kept for a later try with the whole stance
  const DEPTH = {inset: 0.02, most: 0.04, outer: 0.035, heels: false};
  // the relaxed stand: the upper arm's direction (x outwards, y down, z forwards), the elbow's bend (inwards,
  // forwards), how far the shoulder drops and the share of the arm's turn the shoulder helpers take (share: the upper
  // arm's side, inner: the neck's side; with more there a T-shirt's collar stood up in two spikes, 2026-12-11 review); worked out on the
  // files' own skeletons (2026-12-10)
  const POSES = {relaxed: {arm: [0.25, -1, 0.05], fore: [0.08, 0.3], clav: 0, share: 0.5, inner: 0}};

  // ---- the import map three.js's modules need ('three', 'three/addons/'), and viewer3d.js's own path to the
  // meshopt decoder (it sits beside Save Garage's ui/ as ./vendor/...; here it is ../vendor/...), so viewer3d.js
  // stays byte for byte as Save Garage wrote it. Added now, before any module is loaded (an import map added later
  // is ignored by older Chromium).
  (function importMap() {
    const have = [...document.querySelectorAll('script[type="importmap"]')].some(s => /"three"/.test(s.textContent));
    if (have) return;
    const s = document.createElement('script');
    s.type = 'importmap';
    s.dataset.stage3d = '1';
    s.textContent = JSON.stringify({imports: {
      three: BASE + 'vendor/three/build/three.module.min.js',
      'three/addons/': BASE + 'vendor/three/examples/jsm/',
      [BASE + 'sg3d/vendor/meshoptimizer/']: BASE + 'vendor/meshoptimizer/'}});
    (document.head || document.documentElement).append(s);
  })();

  // ---- words (ui/stage3d.locales.js; English when a language or a word is missing)
  function pageLang() {
    try { const l = localStorage.getItem('gta6-save-editor.language'); if (l) return l; } catch { /* storage off */ }
    return document.documentElement.lang || 'en';
  }
  function words(lang) {
    const all = window.STAGE3D_COPY || {}, en = all.en || {};
    return Object.assign({}, en, all[lang || pageLang()] || {});
  }
  const fill = (s, o) => String(s || '').replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));

  // ---- the switch
  function enabled() { try { return localStorage.getItem(KEY) === '1'; } catch { return false; } }
  // the user's own choice: true (on), false (turned off), null (never chosen: the page's default decides)
  function choice() { try { const v = localStorage.getItem(KEY); return v === '1' ? true : v === '0' ? false : null; } catch { return null; } }
  function setEnabled(on) {
    try { localStorage.setItem(KEY, on ? '1' : '0'); } catch { /* this page only */ }
    window.dispatchEvent(new CustomEvent('stage3d-consent', {detail: {on: !!on}}));
  }
  function switchEl({lang} = {}) {
    style();
    const W = words(lang), label = document.createElement('label');
    label.className = 's3d-switch';
    const box = document.createElement('input');
    box.type = 'checkbox'; box.setAttribute('role', 'switch'); box.checked = enabled();
    box.addEventListener('change', () => setEnabled(box.checked));
    const knob = document.createElement('span'); knob.className = 's3d-knob'; knob.setAttribute('aria-hidden', 'true');
    const text = document.createElement('span'); text.className = 's3d-switch-text';
    const t1 = document.createElement('b'); t1.textContent = W.switchLabel;
    const t2 = document.createElement('small'); t2.textContent = W.switchNote;
    text.append(t1, t2);
    label.append(box, knob, text);
    return label;
  }

  // ---- the view settings (2026-12-11), kept in this browser
  const VKEY = 'astra.stage3d.view';
  // the heavy shape is not offered (2026-12-11 review): the clothes, made for the story's own body, tear open on it
  const CHOICES = {light: ['studio', 'soft', 'neon'], quality: ['normal', 'sharp'], shape: ['', 'thin', 'regular', 'toned', 'muscle']};
  function viewSettings() {
    let j = null;
    try { j = JSON.parse(localStorage.getItem(VKEY) || 'null'); } catch { /* storage off, or not ours */ }
    return cleanSettings(j, {room: null, light: 'studio', quality: 'normal', shape: ''});   // room null: never chosen
  }
  function saveSettings(x) { try { localStorage.setItem(VKEY, JSON.stringify(x)); } catch { /* this page only */ } }
  function cleanSettings(x, was) {
    const out = Object.assign({}, was);
    if (x && typeof x === 'object') {
      if (typeof x.room === 'boolean') out.room = x.room;
      for (const k of Object.keys(CHOICES)) if (CHOICES[k].includes(x[k])) out[k] = x[k];
    }
    return out;
  }

  // ---- styles, once
  function style() {
    if (document.getElementById('s3d-style')) return;
    const s = document.createElement('style');
    s.id = 's3d-style';
    s.textContent = `
.s3d{position:relative;width:100%;height:100%;min-height:320px;overflow:hidden;border-radius:inherit;outline:none;
  background:radial-gradient(120% 85% at 50% 38%,#3a2c52 0%,#1c1430 46%,#0c0818 100%);touch-action:none;user-select:none}
.s3d::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:radial-gradient(130% 100% at 50% 45%,transparent 55%,rgba(4,2,10,.55) 100%)}
.s3d:focus-visible{box-shadow:inset 0 0 0 2px rgba(43,228,240,.7)}
.s3d-canvas{position:absolute;inset:0;opacity:0;transition:opacity .5s ease}
.s3d-canvas .s3d-shot{position:absolute;inset:0;pointer-events:none}
.s3d.has-room .s3d-canvas{opacity:1}
.s3d-canvas canvas{display:block;width:100%!important;height:100%!important;cursor:grab}
.s3d-canvas canvas:active{cursor:grabbing}
.s3d.is-shown .s3d-canvas{opacity:1}
.s3d-veil{position:absolute;inset:0;display:grid;place-items:center;pointer-events:none;transition:opacity .35s ease;z-index:2}
.s3d.is-shown .s3d-veil{opacity:0}
.s3d.is-shown:not(.is-busy) .s3d-veil{visibility:hidden;transition:opacity .35s ease,visibility 0s .35s}
.s3d-ring{width:54px;height:54px;border-radius:50%;border:2px solid rgba(255,255,255,.08);border-top-color:#ff8a55;
  border-right-color:#ff2e88;animation:s3dspin 1s linear infinite}
.s3d-veil p{margin:14px 0 0;font:500 12px/1.4 system-ui,sans-serif;color:rgba(255,245,250,.72);text-align:center}
@keyframes s3dspin{to{transform:rotate(360deg)}}
.s3d-wait{position:absolute;left:50%;top:16px;width:20px;height:20px;margin-left:-10px;border-radius:50%;z-index:3;pointer-events:none;
  border:2px solid rgba(255,255,255,.16);border-top-color:#ff8a55;border-right-color:#ff2e88;opacity:0;transition:opacity .2s ease}
.s3d.is-shown.is-slow .s3d-wait{opacity:1;animation:s3dspin .9s linear infinite}
.s3d-bar{position:absolute;left:0;right:0;bottom:0;height:2px;z-index:3;opacity:0;transition:opacity .3s ease}
.s3d-bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#ff2e88,#ff8a55 55%,#2be4f0);
  transition:width .25s ease}
.s3d.is-slow .s3d-bar{opacity:1}
.s3d-cams{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);display:flex;justify-content:center;gap:6px;z-index:4;box-sizing:border-box;
  width:max-content;max-width:calc(100% - 16px);opacity:0;transition:opacity .4s ease}
.s3d.is-shown .s3d-cams,.s3d.is-shown .s3d-top{opacity:1}
.s3d-cams button,.s3d-top button,.s3d-set button{all:unset;box-sizing:border-box;cursor:pointer;font-family:inherit;-webkit-tap-highlight-color:transparent}
.s3d-cams button{flex:0 1 auto;width:80px;min-width:0;height:66px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;padding:0 6px;border-radius:16px;
  font-size:12.5px;font-weight:700;line-height:1;white-space:nowrap;color:rgba(255,242,250,.86);touch-action:manipulation;
  background:linear-gradient(180deg,rgba(52,30,74,.82),rgba(22,11,40,.88));
  box-shadow:inset 0 1px 0 rgba(255,255,255,.13),inset 0 0 0 1px rgba(255,255,255,.07),0 3px 0 rgba(6,2,16,.75),0 12px 22px -12px rgba(0,0,0,.9);
  transition:transform .12s ease,box-shadow .12s ease,background .2s ease,color .2s ease}
.s3d-cams button svg{display:block;width:24px;height:24px;flex:none}
.s3d-cams button.is-turn{width:60px}
.s3d-cams button:hover{color:#fff;background:linear-gradient(180deg,rgba(74,42,102,.9),rgba(34,17,58,.92))}
.s3d-cams button:active,.s3d-cams button.is-held{transform:translateY(3px);box-shadow:inset 0 2px 7px rgba(0,0,0,.55),inset 0 0 0 1px rgba(255,255,255,.06),0 0 0 rgba(6,2,16,.75)}
.s3d-cams button[aria-pressed="true"]{color:#fff;background:linear-gradient(135deg,#ff2e88,#ff7a45);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 3px 0 #8f1c4c,0 10px 26px -8px rgba(255,62,120,.75)}
.s3d-cams button[aria-pressed="true"]:active{box-shadow:inset 0 2px 8px rgba(90,0,40,.6),0 0 0 #8f1c4c}
.s3d-cams button:focus-visible,.s3d-top button:focus-visible,.s3d-set button:focus-visible{outline:2px solid #2be4f0;outline-offset:2px}
.s3d-top{position:absolute;right:12px;top:12px;z-index:5;display:flex;gap:8px;opacity:0;transition:opacity .4s ease}
.s3d-top button{height:42px;display:flex;align-items:center;gap:8px;padding:0 14px;border-radius:999px;font-size:13px;font-weight:700;line-height:1;white-space:nowrap;color:rgba(255,242,250,.9);
  background:rgba(22,11,40,.8);box-shadow:inset 0 1px 0 rgba(255,255,255,.12),inset 0 0 0 1px rgba(255,255,255,.08),0 10px 22px -12px rgba(0,0,0,.9);transition:background .2s ease,transform .12s ease}
.s3d-top button:hover{background:rgba(58,32,84,.9);color:#fff}
.s3d-top button:active{transform:scale(.96)}
.s3d-top svg{width:19px;height:19px;display:block;flex:none}
.s3d-top button[aria-expanded="true"]{background:linear-gradient(135deg,#ff2e88,#ff7a45);color:#fff}
.s3d-top button[aria-expanded="true"] .s3d-x{display:block}
.s3d-tog{position:relative;flex:none;width:30px;height:18px;border-radius:999px;background:rgba(255,255,255,.2);transition:background .2s ease}
.s3d-tog::after{content:"";position:absolute;left:3px;top:3px;width:12px;height:12px;border-radius:50%;background:#fff;transition:transform .2s ease}
[aria-checked="true"]>.s3d-tog{background:linear-gradient(100deg,#ff2e88,#ff7a45)}
[aria-checked="true"]>.s3d-tog::after{transform:translateX(12px)}
.s3d-set{position:absolute;right:12px;top:62px;z-index:6;box-sizing:border-box;width:min(316px,calc(100% - 24px));max-height:calc(100% - 74px);overflow:auto;padding:16px;border-radius:20px;
  display:flex;flex-direction:column;gap:15px;color:#fff4fb;background:linear-gradient(180deg,rgba(38,20,60,.97),rgba(18,9,34,.97));
  box-shadow:inset 0 1px 0 rgba(255,255,255,.12),inset 0 0 0 1px rgba(255,90,150,.28),0 30px 60px -20px rgba(0,0,0,.95);animation:s3dpop .18s ease-out;scrollbar-width:thin}
.s3d-set[hidden]{display:none}
@keyframes s3dpop{from{opacity:0;transform:translateY(-8px) scale(.98)}to{opacity:1;transform:none}}
.s3d-set h6{all:unset;display:block;margin:0 0 8px;font-size:12.5px;font-weight:700;line-height:1.2;color:rgba(255,236,247,.74)}
.s3d-seg{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:4px;padding:4px;border-radius:14px;background:rgba(0,0,0,.34);box-shadow:inset 0 0 0 1px rgba(255,255,255,.06)}
.s3d-seg.is-wrap{grid-auto-flow:row;grid-template-columns:repeat(3,minmax(0,1fr))}
.s3d-set .s3d-seg button{min-height:40px;padding:0 6px;border-radius:11px;text-align:center;font-size:13px;font-weight:700;line-height:1.15;color:rgba(255,240,249,.8);transition:background .2s ease,transform .12s ease}
.s3d-set .s3d-seg button:hover{background:rgba(255,255,255,.08);color:#fff}
.s3d-set .s3d-seg button:active{transform:scale(.96)}
.s3d-set .s3d-seg button[aria-pressed="true"]{color:#fff;background:linear-gradient(135deg,#ff2e88,#ff7a45);box-shadow:inset 0 1px 0 rgba(255,255,255,.3),0 6px 16px -8px rgba(255,62,120,.8)}
.s3d-set small{display:block;margin-top:8px;font-size:12px;line-height:1.4;color:rgba(255,236,247,.6)}
.s3d-set .s3d-line{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:42px;font-size:13.5px;font-weight:700}
.s3d.is-narrow .s3d-cams{gap:4px;bottom:8px}
.s3d.is-narrow .s3d-cams button{height:58px;font-size:10.5px;padding:0 2px;border-radius:13px;gap:5px;width:64px}
.s3d.is-narrow .s3d-cams button.is-turn{width:46px}
.s3d.is-narrow .s3d-cams button svg{width:21px;height:21px}
.s3d.is-narrow .s3d-hint{bottom:73px;padding:6px 10px;font-size:11px;line-height:1.25;box-sizing:border-box;width:max-content;max-width:calc(100% - 16px);white-space:normal;text-align:center}
.s3d.is-tiny .s3d-cams{gap:3px;max-width:calc(100% - 10px)}
.s3d.is-tiny .s3d-cams button{font-size:10px;padding:0}
.s3d.is-tiny .s3d-cams button.is-turn{width:36px}
.s3d.is-narrow .s3d-note{font-size:11px;padding:6px 9px;max-width:calc(50% - 60px);box-sizing:border-box}
.s3d.is-narrow .s3d-top button{padding:0 11px}
.s3d.is-narrow .s3d-top button b{display:none}
.s3d-top button b{font-weight:700}
.s3d-note{position:absolute;left:12px;top:12px;z-index:3;font-weight:500;font-size:12px;line-height:1.35;color:rgba(255,245,250,.82);
  pointer-events:none;max-width:calc(100% - 250px);padding:7px 11px;border-radius:10px;background:rgba(13,7,26,.62)}
.s3d-top.s3d-tl{right:auto;left:12px}
.s3d.has-big .s3d-note{top:62px}
.s3d-full{position:fixed;inset:0;box-sizing:border-box;width:100%;height:100%;max-width:none;max-height:none;margin:0;padding:0;border:0;overflow:hidden;
  color:#fff4fb;background:#0c0818;animation:s3dpop .18s ease-out}
.s3d-full::backdrop{background:rgba(4,2,10,.82)}
html:has(dialog.s3d-full[open]){overflow:hidden;scrollbar-gutter:auto}
.s3d.is-big .s3d-tl{opacity:1}
.s3d.is-big .s3d-top button.s3d-bigb{color:#fff;background:linear-gradient(135deg,#ff2e88,#ff7a45)}
@media (prefers-reduced-motion:reduce){.s3d-full{animation:none}}
.s3d-note:empty{display:none}
.s3d-credit{position:absolute;right:12px;bottom:104px;z-index:3;font:500 10.5px/1.3 system-ui,sans-serif;
  color:rgba(255,245,250,.45);pointer-events:none}
.s3d-hint{position:absolute;left:50%;bottom:108px;transform:translateX(-50%);z-index:3;font-size:12px;line-height:1;font-weight:500;white-space:nowrap;
  color:rgba(255,245,250,.74);pointer-events:none;opacity:0;transition:opacity .6s ease;padding:7px 12px;border-radius:999px;background:rgba(13,7,26,.5)}
.s3d.is-shown .s3d-hint:not(.is-gone){opacity:1}
.s3d-hint.is-gone{opacity:0}
.s3d-is-failed > .s3d{display:none}
.s3d-switch{display:inline-flex;align-items:flex-start;gap:10px;cursor:pointer;font:500 13px/1.35 system-ui,sans-serif;color:inherit}
.s3d-switch input{position:absolute;opacity:0;width:1px;height:1px}
.s3d-knob{flex:none;position:relative;width:34px;height:20px;margin-top:1px;border-radius:999px;background:rgba(255,255,255,.16);
  transition:background .2s ease}
.s3d-knob::after{content:"";position:absolute;left:3px;top:3px;width:14px;height:14px;border-radius:50%;background:#fff;
  transition:transform .2s ease}
.s3d-switch input:checked + .s3d-knob{background:linear-gradient(100deg,#ff2e88,#ff7a45)}
.s3d-switch input:checked + .s3d-knob::after{transform:translateX(14px)}
.s3d-switch input:focus-visible + .s3d-knob{box-shadow:0 0 0 2px rgba(43,228,240,.8)}
.s3d-switch-text{display:flex;flex-direction:column;gap:2px}
.s3d-switch-text small{opacity:.7;font-size:11.5px}
@media (prefers-reduced-motion: reduce){.s3d-ring{animation-duration:3s}.s3d-canvas,.s3d-veil{transition:none}.s3d-cams button,.s3d-set{transition:none!important;animation:none}}`;
    document.head.append(s);
  }

  // ---- modules, imported the first time a stage is mounted
  let MODS = null;
  function modules() {
    return MODS ||= Promise.all([import('three'), import(BASE + 'sg3d/viewer3d.js')])
      .then(([THREE, V]) => ({THREE, V}))
      .catch(e => { MODS = null; throw Object.assign(new Error('module'), {code: 'module', cause: e}); });
  }

  // ---- the server: the index of a character, and model bytes (kept for this page, newest last)
  const shapes = new Map();                     // 'who/shape' -> a body shape's numbers
  const indexes = new Map(), bytesKept = new Map(), indexLoaded = new Map();   // indexLoaded: who -> index, for isSimilar
  let kept = 0;
  function failure(code, extra) { return Object.assign(new Error(code), {code}, extra || {}); }
  // 2026-12-11 review: at most NET.max requests to /api/stage3d at a time. The browser keeps 6 connections to this
  // editor, and the page's own state poll and clicks need the rest (with all 6 busy the page went 'offline' and, after
  // 10 minutes without a state poll, the editor closed itself). Each request has a time limit (NET.ms: the engine's
  // own limit for one download and one read, 120 + 30 s) and keeps its place until its answer is read. A request whose
  // caller gave up (its signal) leaves the queue without being sent. No AbortSignal.any or .timeout needed.
  const NET = {max: 3, ms: 150000};             // the page test sets a short ms
  const netWait = [];
  let netOpen = 0;
  const aborted = () => Object.assign(new Error('aborted'), {name: 'AbortError'});
  function netPlace(signal, first) {
    if (signal && signal.aborted) return Promise.reject(aborted());
    if (netOpen < NET.max) { netOpen++; return Promise.resolve(); }
    return new Promise((resolve, reject) => {
      const w = {resolve, signal, gone: () => { const i = netWait.indexOf(w); if (i >= 0) netWait.splice(i, 1); reject(aborted()); }};
      if (signal) signal.addEventListener('abort', w.gone, {once: true});
      if (first) netWait.unshift(w); else netWait.push(w);
    });
  }
  function netLeave() {
    const w = netWait.shift();
    if (!w) { netOpen--; return; }
    if (w.signal) w.signal.removeEventListener('abort', w.gone);
    w.resolve();                                // the place goes to the next one waiting
  }
  // how: 'json' or 'arrayBuffer' (the answer, read); first: ahead of the others waiting (a body)
  async function api(path, signal, how, first) {
    await netPlace(signal, first);
    const ctl = new AbortController(), stop = () => ctl.abort(), timer = setTimeout(stop, NET.ms);
    if (signal) signal.addEventListener('abort', stop, {once: true});
    try {
      let r;
      try {
        if (signal && signal.aborted) throw aborted();
        r = await fetch(API + path, {headers: {'X-Stage3D': '1'}, credentials: 'same-origin', cache: 'no-store', signal: ctl.signal});
        if (r.ok) return await r[how]();
      } catch (e) {
        if (signal && signal.aborted) throw aborted();
        if (e && e.name === 'SyntaxError') throw failure('bad');
        throw failure('offline');               // no answer, a broken one, or none within NET.ms
      }
      let code = '';
      try { code = (await r.json()).error || ''; } catch { /* not ours */ }
      throw failure(r.status === 403 ? 'blocked' : /stage3d_(unknown|missing)/.test(code) ? 'none'
        : /stage3d_bad/.test(code) ? 'bad' : 'offline', {status: r.status, error: code});
    } finally {
      clearTimeout(timer);
      if (signal) signal.removeEventListener('abort', stop);
      netLeave();
    }
  }
  async function charIndex(who, signal) {
    if (!indexes.has(who)) {
      const p = api('index/' + who, signal, 'json').then(j => {
        if (!j || j.format !== 'astra-stage3d/1' || j.who !== who || !j.base || !j.items) throw failure('bad');
        indexLoaded.set(who, j);
        return j;
      });
      indexes.set(who, p);
      p.catch(() => indexes.delete(who));
    }
    return indexes.get(who);
  }
  // a body shape's numbers (Save Garage's "poses", through the editor's server), or null when it can't be had
  async function shapeOf(who, name, signal) {
    if (!name) return null;
    const key = who + '/' + name;
    if (!shapes.has(key)) {
      const idx = await charIndex(who, signal);
      if (!(idx.shapes || []).includes(name)) return null;
      const j = await api('shape/' + key, signal, 'json');
      if (!j || !j.bones) return null;
      shapes.set(key, j);
    }
    return shapes.get(key);
  }
  async function bytesOf(file, stats, signal, first) {
    const hit = bytesKept.get(file);
    if (hit) { bytesKept.delete(file); bytesKept.set(file, hit); return hit; }
    const buf = await api('file/' + file, signal, 'arrayBuffer', first);
    stats.bytes += buf.byteLength;
    if (buf.byteLength <= BYTES_KEEP / 4) {
      bytesKept.set(file, buf); kept += buf.byteLength;
      for (const [k, b] of bytesKept) { if (kept <= BYTES_KEEP) break; bytesKept.delete(k); kept -= b.byteLength; }
    }
    return buf;
  }
  // viewer3d.js opens {url} with a plain fetch (no header): the stage fetches the bytes itself (with X-Stage3D) and
  // gives the viewer an ArrayBuffer marked meshopt, which viewer3d's open() takes as is (fetchModel) and parses with
  // the meshopt decoder (parse(buf, {meshopt: !!src.meshopt}))
  const asSrc = buf => Object.assign(buf, {meshopt: true});

  const hexItem = item => {
    if (typeof item === 'number' && Number.isInteger(item) && item >= -0x80000000 && item <= 0xffffffff) return (item >>> 0).toString(16).padStart(8, '0');
    const s = String(item == null ? '' : item).trim().toLowerCase().replace(/^0x/, '');
    return /^[0-9a-f]{1,8}$/.test(s) ? s.padStart(8, '0') : '';
  };
  const REDUCED = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const lowEnd = () => typeof matchMedia === 'function' && matchMedia('(max-width: 720px), (pointer: coarse)').matches;

  // ---- the pose (2026-12-10, phase 2). The files' bodies stand in the game's rest pose, arms out. relaxArms turns each
  // upper arm down beside the body and bends the elbow a little, by code, on the skeleton's own bones: on the stage the
  // clothes are bound to the same bones (viewer3d bindToBase), so they follow, and their own copies of body bones follow
  // through viewer3d's setPose (poseGrafted). Returns {pose: {bones: {name: {r}}}, armTurn: {L, R}} or null.
  // REST_ARM: the rest pose's upper arm (left; measured on both bodies), for a piece that lacks the forearm
  const REST_ARM = [0.75, -0.65, 0.1];
  function relaxArms(THREE, bones, rootObj, P) {
    if (!P) return null;
    rootObj.updateMatrixWorld(true);
    const wp = b => b.getWorldPosition(new THREE.Vector3()), wq = b => b.getWorldQuaternion(new THREE.Quaternion());
    const out = {}, armTurn = {};
    // turn bone b in world space by qd, keeping its parent: local' = parent^-1 * qd * world
    const turn = (b, qd) => {
      const pw = b.parent ? wq(b.parent) : new THREE.Quaternion();
      b.quaternion.copy(pw.invert().multiply(qd.clone().multiply(wq(b))));
      b.updateMatrixWorld(true);
      out[b.name] = {r: b.quaternion.toArray()};
    };
    for (const side of ['L', 'R']) {
      const U = bones.get(`SKEL_${side}_UpperArm`), F = bones.get(`SKEL_${side}_Forearm`), H = bones.get(`SKEL_${side}_Hand`);
      if (!U) continue;
      const sx = side === 'L' ? 1 : -1;
      const d1 = F ? wp(F).sub(wp(U)).normalize() : new THREE.Vector3(sx * REST_ARM[0], REST_ARM[1], REST_ARM[2]).normalize();
      const t1 = new THREE.Vector3(sx * P.arm[0], P.arm[1], P.arm[2]).normalize();
      const qa = new THREE.Quaternion().setFromUnitVectors(d1, t1);
      armTurn[side] = qa;
      turn(U, qa);
      if (F && H) {
        const d2 = wp(H).sub(wp(F)).normalize(), t2 = d2.clone().add(new THREE.Vector3(-sx * P.fore[0], 0, P.fore[1])).normalize();
        turn(F, new THREE.Quaternion().setFromUnitVectors(d2, t2));
      }
    }
    return Object.keys(out).length ? {pose: {bones: out}, armTurn} : null;
  }
  // the shoulder's helper bones (deltoid, armpit, trapezius...): in the game, rules that are not in the files move them
  // with the arm. Here they take a share of the arm's turn, on the body and on every piece's own copies, so cloth and
  // skin at the shoulder move together instead of poking through each other (seen: a T-shirt through a biker jacket
  // and skin through a sweatshirt at the shoulder without this). armTurn null: back to rest.
  const HELP = /(Delt|Armpit|ArmPit|Trapezius|Scapula|Teres|Collarbone|BM_[LR]_Clavicle)/;
  const INNER = /(Trapezius|Scapula|Collarbone|BM_[LR]_Clavicle)/;
  function moveHelpers(THREE, root, armTurn, {share = 0.5, inner = 0} = {}) {
    const list = [];
    root.traverse(o => { if (o.isBone && HELP.test(o.name)) list.push(o); });
    for (const b of list) {                     // back to their rest first (a new piece, another pose)
      b.userData.s3dRest ||= b.quaternion.clone();
      b.quaternion.copy(b.userData.s3dRest);
    }
    root.updateMatrixWorld(true);
    if (!armTurn) return;
    for (const b of list) {
      const side = /_L_/.test(b.name) ? 'L' : /_R_/.test(b.name) ? 'R' : '';
      const qa = side && armTurn[side];
      if (!qa || !b.parent) continue;
      const qd = new THREE.Quaternion().slerp(qa, INNER.test(b.name) ? inner : share);
      const pw = b.parent.getWorldQuaternion(new THREE.Quaternion()), bw = b.getWorldQuaternion(new THREE.Quaternion());
      b.quaternion.copy(pw.invert().multiply(qd.multiply(bw)));
      b.updateMatrixWorld(true);
    }
  }

  // ---- the skin under small pieces (0.9.6; the owner, 2026-12-12: "when i let her wear thong ... look transperant! make
  // her but looks complete"): a worn piece's game masks (hides) take away the skin of whole body regions, for the game's
  // own way of drawing. A thong or a small bikini names regions it lies on only in part, and the viewer showed holes in
  // the skin there. Here a region stays hidden only where the piece covers most of it: its surface within 1.6 cm of the
  // skin, along the skin's normal, on a 5 mm grid. The other regions leave the mask: their skin is drawn, the piece over
  // it. viewer3d.js (Save Garage's file) is unchanged; only the masks it is given change. Measured: each region a thong
  // named was 0-52 % covered (the skin is whole again); thigh-high boots 93-100 % on the legs and a corset 100 % (hidden
  // as before)
  const COVER = {cell: 0.005, reach: 0.016, min: 0.75};
  function maskOf(m) {                          // as viewer3d's maskBits: region n (1-255) is bit n-1 of the hex text
    const out = new Uint8Array(256);
    if (typeof m !== 'string' || !/^[0-9a-f]{1,64}$/i.test(m)) return out;
    for (let n = 1; n < 256; n++) {
      const b = n - 1, i = b >> 2;
      if (i < m.length && (parseInt(m[m.length - 1 - i], 16) >> (b & 3)) & 1) out[n] = 1;
    }
    return out;
  }
  function maskText(bits) {
    const d = new Array(64).fill(0);
    for (let n = 1; n < 256; n++) if (bits[n]) d[(n - 1) >> 2] |= 1 << ((n - 1) & 3);
    return d.map(x => x.toString(16)).reverse().join('').replace(/^0+/, '') || '0';
  }
  // every triangle of a mesh (also those a mask hides now) as its three vertex numbers
  function eachTri(o, fn) {
    const g = o.geometry, pos = g && g.getAttribute('position');
    if (!pos) return;
    const idx = o.userData.sgIndex || (g.index && g.index.array), n = idx ? idx.length : pos.count;
    for (let t = 0; t + 2 < n; t += 3) fn(pos, idx ? idx[t] : t, idx ? idx[t + 1] : t + 1, idx ? idx[t + 2] : t + 2);
  }
  // hides: a piece's game masks; root: the piece; skin: the body's meshes (those with a layer). The masks for the viewer
  function coverHides(THREE, hides, root, skin) {
    if (!Array.isArray(hides) || !hides.some(h => Array.isArray(h) && typeof h[1] === 'string')) return hides;
    const {cell: C, reach: D, min: MIN} = COVER, cells = new Set();
    const P = new THREE.Vector3(), Q = new THREE.Vector3(), R = new THREE.Vector3(), M = new THREE.Vector3(),
      N = new THREE.Vector3(), E = new THREE.Vector3(), X = new THREE.Vector3();
    const key = p => (Math.floor(p.x / C) + 4096) * 67108864 + (Math.floor(p.y / C) + 4096) * 8192 + (Math.floor(p.z / C) + 4096);
    const corners = (o, pos, a, b, c) => {
      const m = o.matrixWorld;
      P.fromBufferAttribute(pos, a).applyMatrix4(m); Q.fromBufferAttribute(pos, b).applyMatrix4(m); R.fromBufferAttribute(pos, c).applyMatrix4(m);
    };
    root.updateWorldMatrix(true, true);
    root.traverse(o => {                        // the piece's surface: the 5 mm cells it passes through
      if (!o.isMesh) return;
      eachTri(o, (pos, a, b, c) => {
        corners(o, pos, a, b, c);
        const k = Math.min(64, Math.ceil(Math.max(P.distanceTo(Q), Q.distanceTo(R), R.distanceTo(P)) / (C / 2)));
        for (let i = 0; i <= k; i++) for (let j = 0; j <= k - i; j++) {
          const u = k ? i / k : 0, w = k ? j / k : 0;
          cells.add(key(X.copy(P).multiplyScalar(1 - u - w).addScaledVector(Q, u).addScaledVector(R, w)));
        }
      });
    });
    const on = p => {                           // the piece lies on this skin point: a cell of it along the skin's normal
      for (let t = -D; t <= D + 1e-9; t += C / 2) if (cells.has(key(X.copy(p).addScaledVector(N, t)))) return 1;
      return 0;
    };
    return hides.map(h => {
      if (!Array.isArray(h) || typeof h[1] !== 'string') return h;
      const bits = maskOf(h[1]), area = new Float64Array(256), got = new Float64Array(256);
      for (const o of skin) {
        const reg = o.userData.sgLayer === h[0] && o.geometry.getAttribute('color_1');
        if (!reg) continue;
        const r = i => Math.round(reg.getX(i) * 255);
        eachTri(o, (pos, a, b, c) => {
          const n = r(a);
          if (!bits[n] || !bits[r(b)] || !bits[r(c)]) return;       // the viewer hides it only with all three in the mask
          corners(o, pos, a, b, c);
          const s = N.subVectors(Q, P).cross(E.subVectors(R, P)).length() / 2;
          if (!(s > 0)) return;
          N.normalize();
          M.copy(P).add(Q).add(R).multiplyScalar(1 / 3);
          area[n] += s;
          got[n] += s * (on(P) + on(Q) + on(R) + on(M)) / 4;
        });
      }
      const keep = new Uint8Array(256);
      let same = true;
      for (let n = 1; n < 256; n++) if (bits[n]) { keep[n] = !(area[n] > 0) || got[n] >= MIN * area[n] ? 1 : 0; if (!keep[n]) same = false; }
      return same ? h : [h[0], maskText(keep), ...h.slice(2)];
    });
  }

  // ---- the room behind them (2026-12-11; the owner: "in our theme"): a walk-in closet in our colours, drawn here by code:
  // no file, no download. It is a stage set: it turns with the camera, so it always stands behind the body, and it is
  // drawn first, on its own (its own scene and lights), and the body over it. So it can never cover the body, and its
  // lights never touch the clothes' colours. It is out of focus a little more the closer the camera comes. Turning
  // costs nothing: the room's picture is drawn again only when the camera moves nearer, higher or lower.
  function makeRoom(THREE, low) {
    const scene = new THREE.Scene(), set = new THREE.Group(), V = (x, y, z) => new THREE.Vector3(x, y, z);
    scene.background = new THREE.Color(0x07040f);
    scene.add(set);
    let seed = 7;
    const rnd = (a = 0, b = 1) => { seed = (seed * 16807) % 2147483647; return a + (b - a) * (seed / 2147483647); };
    const col = (h, k = 1) => new THREE.Color(h).multiplyScalar(k), mix = (a, b, k) => a.clone().lerp(b, k);
    // everything of one material in one mesh: the whole room is a handful of draw calls
    const parts = {}, part = n => (parts[n] ||= {p: [], n: [], c: []});
    const at = (x = 0, y = 0, z = 0, ry = 0, rz = 0, rx = 0, s = 1) => new THREE.Matrix4().compose(V(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), typeof s === 'number' ? V(s, s, s) : s);
    function put(name, geo, m, c) {                        // c: a colour, or fn(point) for a gradient
      const g = geo.index ? geo.toNonIndexed() : geo, P = g.attributes.position, N = g.attributes.normal, b = part(name);
      const nm = new THREE.Matrix3().getNormalMatrix(m), v = V(), w = V();
      for (let i = 0; i < P.count; i++) {
        v.fromBufferAttribute(P, i);
        const k = typeof c === 'function' ? c(v) : c;
        v.applyMatrix4(m); w.fromBufferAttribute(N, i).applyMatrix3(nm).normalize();
        b.p.push(v.x, v.y, v.z); b.n.push(w.x, w.y, w.z); b.c.push(k.r, k.g, k.b);
      }
    }
    const BOX = new THREE.BoxGeometry(1, 1, 1).toNonIndexed(), FLAT = new THREE.PlaneGeometry(1, 1, 1, 6).toNonIndexed();
    const box = (T, w, h, d, x, y, z, c, name = 'solid', ry = 0) => put(name, BOX, T.clone().multiply(at(x, y, z, ry, 0, 0, V(w, h, d))), c);
    const WOOD = col(0x35213f), WOOD2 = col(0x442a4e), WALL = col(0x2b1839), BRASS = col(0xc99a78);
    const PINK = col(0xff2e88), ORANGE = col(0xff8a45), VIOLET = col(0x9a5cff), WARM = col(0xffc596), BLACK = col(0);
    const CLOTH = [0x8d4a66, 0xb9a295, 0x2b2735, 0xa35a3c, 0x75659c, 0x2b3154, 0x5d3148, 0xc7b8ba, 0x3a3140, 0x914257, 0x54527a].map(h => col(h));

    // a garment on a hanger, seen from its narrow side: its outline across the cupboard's depth, some centimetres thick
    const outline = pts => new THREE.ExtrudeGeometry(new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y))), {depth: 0.03, bevelEnabled: true, bevelThickness: 0.012, bevelSize: 0.012, bevelSegments: 2, curveSegments: 4});
    const both = half => [...half, ...half.slice().reverse().map(([x, y]) => [-x, y])];
    const HUNG = [outline(both([[0.04, 0], [0.19, -0.07], [0.225, -0.2], [0.2, -0.7]])), outline(both([[0.05, 0], [0.2, -0.06], [0.25, -0.55], [0.235, -0.58], [0.19, -0.3], [0.19, -0.82]])),
      outline(both([[0.06, -0.02], [0.13, -0.08], [0.11, -0.38], [0.22, -1.02]]))];
    const thick = {depth: 0.055, bevelEnabled: true, bevelThickness: 0.014, bevelSize: 0.01, bevelSegments: 2, curveSegments: 4};
    const side2 = pts => new THREE.ExtrudeGeometry(new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y))), thick);
    const SNEAKER = side2([[-0.12, 0.012], [0.12, 0.012], [0.125, 0.04], [0.07, 0.06], [0.01, 0.095], [-0.06, 0.1], [-0.07, 0.085], [-0.115, 0.105], [-0.125, 0.03]]);
    const PUMP = side2([[0.02, 0], [0.12, 0], [0.12, 0.018], [0.05, 0.045], [-0.02, 0.07], [-0.09, 0.13], [-0.11, 0.12], [-0.105, 0], [-0.095, 0], [-0.085, 0.075], [-0.03, 0.035]]);
    const HOOK = new THREE.TorusGeometry(0.018, 0.003, 5, 10, 4.2).toNonIndexed(), ROD = new THREE.CylinderGeometry(0.011, 0.011, 1, 10).toNonIndexed();
    const BALL = new THREE.SphereGeometry(1, 14, 10).toNonIndexed(), DISC = new THREE.CylinderGeometry(1, 1, 1, 24).toNonIndexed(), BOW = new THREE.TorusGeometry(0.08, 0.007, 6, 18, Math.PI).toNonIndexed();

    // a cupboard: local x along its width, y up, z from its back (0) to its front (d)
    function closet(T, w, cells) {
      const h = 2.46, d = 0.5, t = 0.028;
      box(T, w, 0.09, d, w / 2, 0.045, d / 2, WOOD2); box(T, w, t, d, w / 2, h, d / 2, WOOD2);
      let x = 0;
      box(T, t, h, d, 0, h / 2, d / 2, WOOD2);
      for (const cell of cells) {
        const cw = cell.w, x0 = x, mid = x + cw / 2;
        x += cw;
        box(T, t, h, d, x, h / 2, d / 2, WOOD2);
        let top = h;
        for (const [height, what] of cell.rows) {
          const y0 = Math.max(0.09, top - height), hh = top - y0;
          if (y0 > 0.1) box(T, cw, t, d, mid, y0, d / 2, WOOD2);
          // the light strip under each shelf, and its light down the back
          box(T, cw - 0.08, 0.008, 0.012, mid, top - 0.02, d - 0.05, WARM.clone().multiplyScalar(2.3), 'strip');
          put('wash', FLAT, T.clone().multiply(at(mid, y0 + hh / 2, 0.012, 0, 0, 0, V(cw, hh, 1))), v => mix(col(0x1d0f20), col(0xb9744f), Math.pow(v.y + 0.5, 2.1) * 0.62));
          if (what === 'rail') rail(T, x0 + 0.05, x - 0.05, top - 0.12, hh);
          else if (what === 'shoes') for (let i = 0, n = Math.max(1, Math.floor(cw / 0.3)); i < n; i++) shoes(T, x0 + cw * (i + 0.5) / n, y0 + 0.016, rnd() < 0.5);
          else if (what === 'fold') for (let i = 0, n = Math.max(1, Math.floor(cw / 0.36)); i < n; i++) fold(T, x0 + cw * (i + 0.5) / n, y0 + 0.016, 3 + Math.floor(rnd(0, 3)));
          else if (what === 'boxes') { box(T, 0.3, 0.13, 0.26, mid - cw * 0.16, y0 + 0.08, d * 0.5, col(0x6d4060)); box(T, 0.27, 0.11, 0.24, mid - cw * 0.16 + 0.01, y0 + 0.2, d * 0.5, col(0xb9a295), 'solid', 0.12); if (cw > 0.6) bag(T, mid + cw * 0.22, y0 + 0.016); }
          else if (what === 'bag') bag(T, mid, y0 + 0.016);
          else if (what === 'hat') hat(T, mid, y0 + 0.016);
          top = y0;
        }
      }
    }
    function rail(T, x0, x1, y, room) {
      put('solid', ROD, T.clone().multiply(at((x0 + x1) / 2, y, 0.26, 0, Math.PI / 2, 0, V(1, x1 - x0, 1))), BRASS);
      let c = CLOTH[Math.floor(rnd(0, CLOTH.length))];
      for (let x = x0 + 0.05; x < x1 - 0.06; x += rnd(0.055, 0.085)) {
        if (rnd() < 0.62) c = CLOTH[Math.floor(rnd(0, CLOTH.length))];
        const kind = room > 1.25 ? Math.floor(rnd(0, 3)) : Math.floor(rnd(0, 2)), s = rnd(0.92, 1.06), turn = Math.PI / 2 + rnd(-0.16, 0.16);
        const M = T.clone().multiply(at(x, y - 0.045, 0.26, turn, 0, 0, V(s, s, rnd(0.8, 1.25))));
        put('solid', HUNG[kind], M, v => c.clone().multiplyScalar(1.08 + v.y * 0.32));
        put('solid', HOOK, T.clone().multiply(at(x, y - 0.012, 0.26, turn, -0.6)), BRASS);
      }
    }
    function fold(T, x, y, n) {
      for (let i = 0; i < n; i++) { const h = rnd(0.034, 0.05); box(T, rnd(0.25, 0.28), h * 0.92, 0.3, x + rnd(-0.006, 0.006), y + h / 2, 0.25, CLOTH[Math.floor(rnd(0, CLOTH.length))], 'solid', rnd(-0.04, 0.04)); y += h; }
    }
    function shoes(T, x, y, heel) {                          // a pair, turned half sideways
      const c = CLOTH[Math.floor(rnd(0, CLOTH.length))], turn = rnd(-0.5, -0.2);
      for (const s of [0, 1]) {
        const M = T.clone().multiply(at(x + s * 0.035 - 0.02, y, 0.2 + s * 0.12, turn));
        put('solid', heel ? PUMP : SNEAKER, M, c);
        if (!heel) box(M, 0.265, 0.018, 0.085, 0, 0.009, 0.04, col(0xcdbfc6));
      }
    }
    function bag(T, x, y) {
      const c = CLOTH[[0, 3, 4, 9][Math.floor(rnd(0, 4))]];
      box(T, 0.27, 0.17, 0.12, x, y + 0.085, 0.27, c); box(T, 0.275, 0.07, 0.125, x, y + 0.14, 0.272, c.clone().multiplyScalar(1.25)); box(T, 0.03, 0.022, 0.01, x, y + 0.11, 0.338, BRASS.clone().multiplyScalar(1.4));
      put('solid', BOW, T.clone().multiply(at(x, y + 0.17, 0.27)), c.clone().multiplyScalar(0.8));
    }
    function hat(T, x, y) {
      const c = CLOTH[[1, 2, 3][Math.floor(rnd(0, 3))]];
      put('solid', DISC, T.clone().multiply(at(x, y + 0.008, 0.26, 0, 0, 0, V(0.17, 0.01, 0.15))), c); put('solid', BALL, T.clone().multiply(at(x, y + 0.012, 0.26, 0, 0, 0, V(0.095, 0.12, 0.105))), c);
      put('solid', DISC, T.clone().multiply(at(x, y + 0.03, 0.26, 0, 0, 0, V(0.099, 0.03, 0.109))), col(0x2b1622));
    }

    // the back wall with its arch, the cupboards left and right of it, two more along the sides, the cornice's light
    const Z = -2.15, NICHE = 0.86, W = 2.62, TOP = 2.95, I = at();
    box(I, 2 * W, TOP, 0.05, 0, TOP / 2, Z - 0.025, WALL);
    closet(at(NICHE, 0, Z), W - NICHE, [{w: 0.84, rows: [[1.42, 'rail'], [0.36, 'fold'], [0.3, 'shoes'], [0.4, 'shoes']]}, {w: W - NICHE - 0.84, rows: [[0.42, 'hat'], [0.42, 'boxes'], [0.4, 'fold'], [0.4, 'bag'], [0.4, 'shoes'], [0.5, 'shoes']]}]);
    closet(at(-W, 0, Z), W - NICHE, [{w: W - NICHE - 0.84, rows: [[0.46, 'bag'], [0.4, 'fold'], [0.4, 'boxes'], [0.4, 'hat'], [0.4, 'shoes'], [0.5, 'boxes']]}, {w: 0.84, rows: [[0.42, 'boxes'], [1.12, 'rail'], [0.42, 'fold'], [0.5, 'shoes']]}]);
    const side = [{w: 0.9, rows: [[1.5, 'rail'], [0.4, 'fold'], [0.5, 'shoes']]}, {w: 0.7, rows: [[0.44, 'boxes'], [0.4, 'fold'], [0.4, 'bag'], [0.4, 'shoes'], [0.4, 'shoes'], [0.4, 'boxes']]}, {w: 1.15, rows: [[1.5, 'rail'], [0.4, 'fold'], [0.5, 'shoes']]}];
    closet(at(W, 0, Z + 0.5, -Math.PI / 2), 2.75, side);
    closet(at(-W, 0, Z + 0.5 + 2.75, Math.PI / 2), 2.75, side);
    box(I, 2 * W, TOP - 2.47, 0.36, 0, (TOP + 2.47) / 2, Z + 0.18, WALL);
    for (const s of [-1, 1]) box(I, 0.36, TOP - 2.47, 4.2, s * (W - 0.18), (TOP + 2.47) / 2, Z + 2.2, WALL);
    box(I, 2 * W - 0.6, 0.012, 0.02, 0, 2.5, Z + 0.4, VIOLET.clone().multiplyScalar(1.7), 'neon');
    put('halo', FLAT, at(0, 2.7, Z + 0.366, 0, 0, 0, V(2 * W - 0.7, 0.42, 1)), v => VIOLET.clone().multiplyScalar(Math.pow(0.5 - v.y, 2) * 0.5));

    // the arch: a soft evening gradient inside, a thin neon line around it (pink, orange, violet)
    const R = 0.63, SPRING = 1.52, path = [];
    for (let i = 0; i <= 14; i++) path.push([-R, 0.02 + (SPRING - 0.02) * i / 14, -1, 0]);
    for (let i = 1; i < 36; i++) { const a = Math.PI - Math.PI * i / 36; path.push([Math.cos(a) * R, SPRING + Math.sin(a) * R, Math.cos(a), Math.sin(a)]); }
    for (let i = 14; i >= 0; i--) path.push([R, 0.02 + (SPRING - 0.02) * i / 14, 1, 0]);
    const along = k => (k < 0.5 ? mix(PINK, ORANGE, k * 2) : mix(ORANGE, VIOLET, (k - 0.5) * 2));
    function ribbon(name, o0, o1, z, c0, c1) {              // a band along the arch from offset o0 to o1, c0 -> c1 times its colour
      const b = part(name), last = path.length - 1;
      const pt = (i, o) => { const q = path[i]; return [q[0] + q[2] * o, q[1] + q[3] * o, z]; };
      for (let i = 0; i < last; i++) {
        const A = along(i / last), B = along((i + 1) / last);
        const quad = [[pt(i, o0), A, c0], [pt(i, o1), A, c1], [pt(i + 1, o1), B, c1], [pt(i, o0), A, c0], [pt(i + 1, o1), B, c1], [pt(i + 1, o0), B, c0]];
        for (const [p, c, k] of (o1 > o0 ? quad : quad.reverse())) { b.p.push(...p); b.n.push(0, 0, 1); b.c.push(c.r * k, c.g * k, c.b * k); }
      }
    }
    { const b = part('panel'), low0 = col(0xb05e5c), low1 = col(0x7d4170), high = col(0x4c2f72);
      const shade = (x, y) => { const k = y / (SPRING + R), c = k < 0.42 ? mix(low0, low1, k / 0.42) : mix(low1, high, (k - 0.42) / 0.58); return c.multiplyScalar(0.74 - 0.3 * Math.pow(Math.abs(x) / R, 3)); };
      for (let j = 0; j < 28; j++) for (let i = 0; i < 10; i++) {
        const ya = (SPRING + R) * j / 28, yb = (SPRING + R) * (j + 1) / 28, half = y => (y <= SPRING ? R : Math.sqrt(Math.max(0, R * R - (y - SPRING) * (y - SPRING))));
        const q = (a, y) => { const x = half(y) * (a / 5 - 1); return [x, y]; }, P = [q(i, ya), q(i + 1, ya), q(i + 1, yb), q(i, ya), q(i + 1, yb), q(i, yb)];
        for (const [x, y] of P) { const c = shade(x, y); b.p.push(x, y, Z + 0.004); b.n.push(0, 0, 1); b.c.push(c.r, c.g, c.b); }
      } }
    ribbon('neon', -0.008, 0.008, Z + 0.03, 2.6, 2.6);
    ribbon('halo', 0.004, 0.24, Z + 0.02, 0.42, 0); ribbon('halo', 0.004, 0.07, Z + 0.021, 0.5, 0);
    ribbon('halo', -0.004, -0.2, Z + 0.02, 0.3, 0); ribbon('halo', -0.004, -0.06, Z + 0.021, 0.5, 0);

    // the floor: dark herringbone with a light polish, and a thin ring of light around the feet
    const cv = document.createElement('canvas'); cv.width = cv.height = 512;
    const g2 = cv.getContext('2d');
    g2.fillStyle = '#1c1020'; g2.fillRect(0, 0, 512, 512);
    const plank = (x, y, w, h) => {                          // in steps of 32; the picture goes on at its edges
      const k = rnd(0.84, 1.1);
      g2.fillStyle = `rgb(${Math.round(84 * k)},${Math.round(54 * k)},${Math.round(76 * k)})`;
      for (const dx of [0, -16, 16]) for (const dy of [0, -16, 16]) g2.fillRect((x + dx) * 32 + 1, (y + dy) * 32 + 1, w * 32 - 2, h * 32 - 2);
    };
    for (let k = 0; k < 16; k++) for (const m of [0, 8]) { plank((k + m) % 16, k, 4, 1); plank((k + 4 + m) % 16, (k + 13) % 16, 1, 4); }
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace; tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(15, 15); tex.rotation = Math.PI / 4; tex.anisotropy = 8;
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(12, 12), new THREE.MeshStandardMaterial({map: tex, roughness: 0.5, metalness: 0, transparent: true, opacity: 0.93}));
    floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, Z + 6);
    const ring = (r0, r1, c0, c1) => { const b = part('ring'), n = 96;
      for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2, e = (i + 1) / n * Math.PI * 2, f = x => along(0.5 + 0.5 * Math.sin(x));
        for (const [r, t, k] of [[r0, a, c0], [r1, e, c1], [r1, a, c1], [r0, a, c0], [r0, e, c0], [r1, e, c1]]) { const c = f(t); b.p.push(Math.sin(t) * r, 0.004, Math.cos(t) * r); b.n.push(0, 1, 0); b.c.push(c.r * k, c.g * k, c.b * k); } } };
    ring(0.715, 0.727, 1.5, 1.5); ring(0.727, 0.98, 0.16, 0); ring(0.45, 0.715, 0, 0.12);

    const add = {blending: THREE.AdditiveBlending, transparent: true, depthWrite: false};
    const mats = {solid: new THREE.MeshStandardMaterial({vertexColors: true, roughness: 0.74, metalness: 0}), panel: new THREE.MeshBasicMaterial({vertexColors: true}), wash: new THREE.MeshBasicMaterial({vertexColors: true}),
      strip: new THREE.MeshBasicMaterial({vertexColors: true}), neon: new THREE.MeshBasicMaterial({vertexColors: true, side: THREE.DoubleSide}), halo: new THREE.MeshBasicMaterial({vertexColors: true, side: THREE.DoubleSide, ...add}),
      ring: new THREE.MeshBasicMaterial({vertexColors: true, side: THREE.DoubleSide, ...add})};
    const mirror = new THREE.Group();
    mirror.scale.y = -1;                                     // the polished floor shows the room upside down, faintly
    for (const [name, b] of Object.entries(parts)) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(b.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(b.n, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(b.c, 3));
      const m = new THREE.Mesh(g, mats[name]);
      m.renderOrder = name === 'ring' ? 3 : name === 'halo' ? 2 : 0;
      set.add(m);
      if (name !== 'ring' && name !== 'strip' && !low) mirror.add(new THREE.Mesh(g, mats[name]));
    }
    floor.renderOrder = 1;
    set.add(mirror, floor);
    for (const g of [BOX, FLAT, HOOK, ROD, BALL, DISC, BOW, SNEAKER, PUMP, ...HUNG]) g.dispose();

    // 2026-12-16: a little more neutral (was 0xb79cff over 0x4a2035): the room's colours stay, its light is less violet
    const sky = new THREE.HemisphereLight(0xc4b6ec, 0x47303a, 0.5), lamps = {};
    set.add(sky);
    for (const [n, c, x, y, z, reach] of [['arch', 0xff5a86, 0, 1.5, Z + 0.45, 4], ['left', 0xffb488, -1.55, 1.75, Z + 1.15, 4], ['right', 0xffb488, 1.55, 1.75, Z + 1.15, 4], ['top', 0xdcc8f4, 0, 2.7, 0.5, 7], ['front', 0xf2dcf6, 0, 1.7, 2.8, 8]]) {
      const p = lamps[n] = new THREE.PointLight(c, 1, reach, 1.8); p.position.set(x, y, z); set.add(p);
    }
    // the same three lights as on the body: studio, soft, neon
    const MODES = {studio: {sky: 0.8, arch: 0.8, left: 2.6, right: 2.6, top: 7, front: 4, neon: 0.5, halo: 0.34, strip: 0.6, wash: 0.85, panel: 1, ring: 0.4, warm: 0xffbe98, up: 0xe8dcf4},
      soft: {sky: 1.5, arch: 0.5, left: 3.2, right: 3.2, top: 10, front: 6, neon: 0.34, halo: 0.16, strip: 0.6, wash: 1.05, panel: 1.35, ring: 0.22, warm: 0xffc8a2, up: 0xffe2cc},
      neon: {sky: 0.5, arch: 3, left: 2.6, right: 2.6, top: 4, front: 2, neon: 1, halo: 0.95, strip: 0.6, wash: 0.6, panel: 0.75, ring: 1.1, warm: 0xff5f9c, up: 0xa874ff}};
    let ver = 0;
    function light(mode) {
      const m = MODES[mode] || MODES.studio;
      sky.intensity = m.sky;
      for (const n of ['arch', 'left', 'right', 'top', 'front']) lamps[n].intensity = m[n];
      lamps.left.color.set(mode === 'neon' ? 0xff4f9a : m.warm); lamps.right.color.set(mode === 'neon' ? 0xff8446 : m.warm); lamps.top.color.set(m.up);
      for (const n of ['neon', 'halo', 'strip', 'panel', 'ring']) mats[n].color.setScalar(m[n]);
      mats.wash.color.set(mode === 'neon' ? 0xe07cff : 0xffffff).multiplyScalar(m.wash);
      ver++;
    }
    light('studio');

    // the room's picture, then the same picture softly out of focus on the stage (a lens: sharp at the body's distance)
    const rt = new THREE.WebGLRenderTarget(4, 4, {type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType)});
    const lens = new THREE.ShaderMaterial({depthTest: false, depthWrite: false, defines: {TAPS: low ? 12 : 26},
      uniforms: {tMap: {value: rt.texture}, tDepth: {value: rt.depthTexture}, texel: {value: new THREE.Vector2()}, near: {value: 0.1}, far: {value: 10}, focus: {value: 4}, power: {value: 1}, most: {value: 10}},
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: `varying vec2 vUv; uniform sampler2D tMap, tDepth; uniform vec2 texel; uniform float near, far, focus, power, most;
        float dist(vec2 p){ return near * far / (far - texture2D(tDepth, p).x * (far - near)); }
        float coc(float d){ return clamp(power * abs(1.0 / focus - 1.0 / d), 0.7, most); }
        void main(){
          float r = coc(dist(vUv)), w = 1.0; vec3 c = min(texture2D(tMap, vUv).rgb, vec3(6.0));
          for (int i = 0; i < TAPS; i++) {
            float f = sqrt((float(i) + 0.5) / float(TAPS)) * r, a = float(i) * 2.39996;
            vec2 p = vUv + vec2(cos(a), sin(a)) * f * texel;
            float k = smoothstep(f - 1.5, f + 0.5, coc(dist(p))) + 0.02;
            c += min(texture2D(tMap, p).rgb, vec3(6.0)) * k; w += k;
          }
          gl_FragColor = vec4(c / w, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
          gl_FragColor.rgb += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 160.0;
        }`});
    const sheet = new THREE.Scene(), quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), lens), flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), size = new THREE.Vector2();
    quad.frustumCulled = false; sheet.add(quad);
    let drawn = '', cam = null;
    return {scene, light, get calls() { return Object.keys(parts).length; },
      // the body's floor spot, and the camera's turn: the room stands behind the body from every side
      place(x, y, z) { set.position.set(x, y, z); set.updateMatrixWorld(true); ver++; },
      draw(renderer, camera, target, turn) {
        renderer.getDrawingBufferSize(size);
        const k = Math.min(1, (low ? 700 : 1080) / Math.max(1, size.y)), w = Math.max(2, Math.round(size.x * k)), h = Math.max(2, Math.round(size.y * k));
        const off = camera.position.clone().sub(target), focus = off.length();
        const key = [w, h, ver, camera.aspect, camera.near, camera.far, target.x, target.y, target.z, focus, off.y].map(n => Number(n).toFixed(4)).join();
        if (key !== drawn) {
          if (rt.width !== w || rt.height !== h) rt.setSize(w, h);
          // the room stays where it is and a second camera looks at it as if nobody had turned
          cam ||= camera.clone();
          cam.copy(camera, false);
          const flatR = Math.hypot(off.x, off.z), spot = set.position;
          cam.position.set(target.x - spot.x, target.y, target.z - spot.z).applyAxisAngle(V(0, 1, 0), -turn).add(V(spot.x, off.y, spot.z + flatR));
          cam.lookAt(cam.position.x, target.y, cam.position.z - flatR);
          cam.updateMatrixWorld(true);
          renderer.setRenderTarget(rt);
          renderer.render(scene, cam);
          renderer.setRenderTarget(null);
          const u = lens.uniforms;
          u.texel.value.set(1 / w, 1 / h); u.near.value = camera.near; u.far.value = camera.far; u.focus.value = focus; u.power.value = h * 0.042; u.most.value = h * 0.0135;
          drawn = key;
        }
        renderer.render(sheet, flat);
      },
      dispose() {
        set.traverse(o => { if (o.isMesh) o.geometry.dispose(); });
        for (const m of [...Object.values(mats), floor.material, lens]) m.dispose();
        tex.dispose(); quad.geometry.dispose(); rt.depthTexture.dispose(); rt.dispose();
      }};
  }

  // ---- pictures from the models (phase 2): one piece alone on a see-through background, the same light and angle for
  // every piece, posed like the stage. One at a time (a queue), each after an idle moment, so the stage never waits;
  // kept in memory as blob: URLs (never written to disk); only while the 3D switch is on.
  // Polite to savegarage.dev (a free host; review of 2026-12-10): at most THUMB_WAIT pictures wait (the newest win, the
  // oldest waiting are dropped), one starts at most every THUMB_GAP ms, a picture whose card left the page or the view
  // (opts.alive() false) is skipped just before it starts, thumbCancel() empties the queue, a picture made once is kept.
  const THUMB_WAIT = 8, THUMB_GAP = 1000;
  const thumbs = new Map(), waiting = [];
  let thumbV = null, thumbHost = null, pumping = false, lastThumb = -Infinity;
  // 2026-12-11 review: thumbClose() counts up thumbGen and stops the model download on its way (thumbCtl): a picture
  // being drawn then stops after its next step, so no new hidden viewer is made after the close
  let thumbGen = 0, thumbCtl = null;
  const hooks = {draw: (...a) => drawThumb(...a), now: () => Date.now(), sleep: ms => new Promise(r => setTimeout(r, ms))};   // tests replace these
  const idle = () => new Promise(r => (typeof requestIdleCallback === 'function' ? requestIdleCallback(() => r(), {timeout: 1200}) : setTimeout(r, 50)));
  function thumb(who, piece, size = 256, opts = {}) {
    if (!enabled()) return Promise.reject(failure('off'));
    if (!WHO.includes(who)) return Promise.reject(new TypeError("who must be 'lucia' or 'jason'"));
    const id = hexItem(piece && typeof piece === 'object' ? piece.item : piece);
    if (!id) return Promise.reject(failure('none'));
    size = Math.max(64, Math.min(512, Math.round(Number(size) || 256)));
    const key = `${who}:${id}:${size}`;
    if (thumbs.has(key)) return thumbs.get(key);
    let job;
    // 2026-12-11 repair: the job keeps the close count from when it was asked (gen): a close while it waits its turn stops it too
    const p = new Promise((resolve, reject) => { job = {who, id, size, gen: thumbGen, resolve, reject, alive: typeof opts.alive === 'function' ? opts.alive : () => true}; });
    thumbs.set(key, p);
    p.catch(() => { if (thumbs.get(key) === p) thumbs.delete(key); });
    waiting.push(job);
    while (waiting.length > THUMB_WAIT) waiting.shift().reject(failure('dropped'));
    void pump();
    return p;
  }
  async function pump() {
    if (pumping) return;
    pumping = true;
    try {
      while (waiting.length) {
        const job = waiting.pop();               // the newest first
        const ok = () => { try { return job.gen === thumbGen && enabled() && job.alive() !== false; } catch { return false; } };
        if (!ok()) { job.reject(failure('gone')); continue; }
        const wait = lastThumb + THUMB_GAP - hooks.now();
        if (wait > 0) {
          await hooks.sleep(wait);
          if (!ok()) { job.reject(failure('gone')); continue; }
        }
        lastThumb = hooks.now();
        try { job.resolve(await hooks.draw(job.who, job.id, job.size, job.gen)); } catch (e) { job.reject(e); }
      }
    } finally { pumping = false; }
  }
  function thumbCancel() { while (waiting.length) waiting.shift().reject(failure('dropped')); }
  // the studio closed: the queue goes and the hidden picture viewer frees its WebGL context
  function thumbClose() {
    thumbCancel();
    thumbGen++;
    try { if (thumbCtl) thumbCtl.abort(); } catch { /* done */ }
    thumbCtl = null;
    try { if (thumbV) thumbV.dispose(); } catch { /* gone */ }
    try { if (thumbHost) thumbHost.remove(); } catch { /* gone */ }
    thumbV = null; thumbHost = null;
  }
  async function drawThumb(who, id, size, gen = thumbGen) {
    if (!enabled()) throw failure('off');
    // 2026-12-11 review: after every wait: the studio closed (thumbClose) or 3D was turned off, so this picture stops
    // (gen: the close count when the picture was asked; 2026-12-11 repair)
    if (gen !== thumbGen) throw failure('gone');
    const signal = (thumbCtl ||= new AbortController()).signal, gone = () => gen !== thumbGen || !enabled();
    const goOn = () => { if (gone()) throw failure('gone'); };
    const idx = await charIndex(who), g = idx.items[id];
    goOn();
    if (!g) throw failure('none');
    let buf;
    try { buf = await bytesOf(g.src.web.file, {bytes: 0}, signal); } catch (e) { throw e && e.name === 'AbortError' ? failure('gone') : e; }
    goOn();
    await idle();
    goOn();
    const {THREE, V} = await modules();
    goOn();
    if (!thumbV || !thumbV.renderer) {
      const host = thumbHost = document.createElement('div');
      host.setAttribute('aria-hidden', 'true');
      Object.assign(host.style, {position: 'fixed', left: '-10000px', top: '0', width: '512px', height: '512px', pointerEvents: 'none'});
      document.body.append(host);
      thumbV = new V.Viewer(host, {view: [0.42, 0.14, 1], quality: 'web', floor: false, backdrop: null, lights: 'studio'});
      thumbV.ro.disconnect();
      thumbV.renderer.setPixelRatio(1);
      thumbV.renderer.toneMappingExposure = 1.08;
      thumbV.scene.environmentIntensity = 0.85;
      thumbV.key.intensity = 2.0; thumbV.rim.intensity = 1.6;
    }
    const v = thumbV;
    v.renderer.setSize(size, size, false);
    v.camera.aspect = 1; v.camera.updateProjectionMatrix();
    const obj = await v.show(asSrc(buf));
    if (gone()) { try { v.clear(); } catch { /* gone */ } throw failure('gone'); }   // the piece goes too (a closed viewer kept it)
    const bones = new Map();
    obj.traverse(o => { if (o.isBone && !bones.has(o.name)) bones.set(o.name, o); });
    const r = relaxArms(THREE, bones, obj, POSES.relaxed);
    moveHelpers(THREE, obj, r ? r.armTurn : null, POSES.relaxed);
    obj.traverse(o => { if (o.isSkinnedMesh) o.skeleton.update(); });
    obj.updateMatrixWorld(true);
    // framed on the piece as posed; a pair of gloves: on the right glove alone (both would be two specks)
    const box = new THREE.Box3(), p = new THREE.Vector3();
    const all = new THREE.Box3().setFromObject(obj, true), cx = all.getCenter(new THREE.Vector3()).x;
    obj.traverse(o => {
      if (!o.isMesh || !o.visible) return;
      const n = o.geometry.getAttribute('position')?.count || 0;
      for (let i = 0; i < n; i++) {
        o.getVertexPosition(i, p); p.applyMatrix4(o.matrixWorld);
        if (g.slot !== 'gloves' || p.x < cx) box.expandByPoint(p);
      }
    });
    if (!box.isEmpty()) {
      const c = box.getCenter(new THREE.Vector3()), r = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.02);
      const dist = r / Math.sin(THREE.MathUtils.degToRad(v.camera.fov) / 2) * 1.02;
      v.camera.near = dist / 100; v.camera.far = dist * 10; v.camera.updateProjectionMatrix();
      v.controls.target.copy(c);
      v.camera.position.copy(c).addScaledVector(v.view, dist);
      v.controls.update();
    } else v.frame();
    v.render();
    const blob = await new Promise(res => v.renderer.domElement.toBlob(res, 'image/webp', 0.9));   // the frame as drawn now
    v.clear();
    goOn();                                     // closed while the picture was made: no blob: URL is handed out
    if (!blob) throw failure('bad');
    return URL.createObjectURL(blob);
  }

  // ---- the stage's own buttons (2026-12-11): small line pictures drawn here
  const svg = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const ICONS = {
    full: svg('<circle cx="12" cy="4.2" r="2.2"/><path d="M8.2 9.2h7.6M9.4 9.2v5.3h.9v6.8M14.6 9.2v5.3h-.9v6.8M8.2 9.2 7 14.4M15.8 9.2l1.2 5.2M12 15.5v5.8"/>'),
    face: svg('<path d="M3.5 8V5.5a2 2 0 0 1 2-2H8M16 3.5h2.5a2 2 0 0 1 2 2V8M20.5 16v2.5a2 2 0 0 1-2 2H16M8 20.5H5.5a2 2 0 0 1-2-2V16"/><path d="M8 10.8a4 4.3 0 0 1 8 0V12a4 4.6 0 0 1-8 0z"/><path d="M10.6 13.9c.8.7 2 .7 2.8 0"/>'),
    top: svg('<path d="M8.5 3.5 3.2 6.2l1.7 4.6 2.3-.8v10.5h9.6V10l2.3.8 1.7-4.6-5.3-2.7a3.6 3.6 0 0 1-7 0z"/>'),
    legs: svg('<path d="M7 3.5h10l1.3 17h-4.4L12 10.2l-1.9 10.3H5.7z"/><path d="M6.7 7h10.6"/>'),
    feet: svg('<path d="M3.5 8.2v9.3h17v-1.7c0-1.9-1.5-2.7-3.4-3.1-2-.4-3.3-1.8-4.4-4.2-1.2 1-3.3 1.3-5.2.6z"/><path d="M3.5 14.7h17M11.3 10.7l1.6-.9M13 12.4l1.5-1"/>'),
    left: svg('<path d="M4.2 9.5A8.3 8.3 0 1 1 4 14.2"/><path d="M3.6 4.6l.5 5 5-.6"/>'),
    right: svg('<path d="M19.8 9.5A8.3 8.3 0 1 0 20 14.2"/><path d="M20.4 4.6l-.5 5-5-.6"/>'),
    settings: svg('<path d="M4 7h9M17.5 7H20M4 17h2.5M11 17h9"/><circle cx="15.2" cy="7" r="2.3"/><circle cx="8.8" cy="17" r="2.3"/>'),
    room: svg('<path d="M4 20.5V5.5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v15M2.8 20.5h18.4"/><path d="M12 8.6a1.5 1.5 0 1 1 1.2-2.3M12 8.6v1.3l-5 3.6h10l-5-3.6"/>'),
    big: svg('<path d="M3.8 9V3.8H9M15 3.8h5.2V9M20.2 15v5.2H15M9 20.2H3.8V15"/><path d="M3.8 3.8l5.6 5.6M20.2 3.8l-5.6 5.6M20.2 20.2l-5.6-5.6M3.8 20.2l5.6-5.6"/>'),
    close: svg('<path d="M6 6l12 12M18 6 6 18"/>')};
  // the whole-window view needs a modal <dialog> (it stands over every part of the page, whatever holds the stage)
  const bigOk = () => { try { return typeof document.createElement('dialog').showModal === 'function'; } catch { return false; } };
  const SHOWN_VIEWS = ['full', 'face', 'top', 'legs', 'feet'];
  const KEY_VIEWS = ['full', 'face', 'top', 'legs', 'feet', 'hands', 'back'];   // the number keys 1 to 7
  const PARTS = {head: 'face', shoes: 'feet'};                                   // other words for a view
  const STEP = Math.PI / 4;                                                       // one press of a turn button
  const FIT_H = 0.53;                                                             // Full body: half the share of the height the body takes, 1.06 = 3% room each end
  // a driver that draws in software, or a phone: no room unless the user asks for it
  const slowGpu = name => typeof name === 'string' && /swiftshader|llvmpipe|softpipe|software|basic render/i.test(name);
  // the body's light: the studio (warm key, cool rim), a soft even light, or neon (pink and orange from the sides; the
  // front light stays white, so a colour is still the clothes' own)
  const LIGHTS = {studio: {key: [0xfff0e2, 2.4], fill: [0xe2e6ff, 0.55], rim: [0xb8c8ff, 1.9], env: 0.62, ground: 0.42, roomRim: 0xffc2d6},
    soft: {key: [0xfff4ea, 1.15], fill: [0xfff0f4, 0.9], rim: [0xffe6dc, 0.7], env: 0.98, ground: 0.26},
    neon: {key: [0xfff6ff, 1.5], fill: [0xff3d92, 1.7], rim: [0xff8a3c, 4.2], env: 0.42, ground: 0.46}};
  const cubicOut = k => 1 - Math.pow(1 - k, 3);

  class Stage {
    constructor(el, {lang, tier, credit = false, pose = 'relaxed', notes = true} = {}) {
      style();
      this.el = el;
      this.notes = notes !== false;             // false: the page names pieces without a model itself (Outfit Studio 2)
      this.W = words(lang);
      this.tier = tier === 'hd' || tier === 'face' ? tier : 'web';
      this.pose = POSES[pose] ? pose : 'rest';
      this.opt = viewSettings();
      this.seq = 0;
      this.ctl = new AbortController();
      this.who = '';
      this.bodyFile = ''; this.files = new Map();   // the model file of the body and of each piece on show (a tier change)
      this.hidden = new Set(); this.lit = '';       // pieces not drawn; the piece that shines (8 hex digits)
      this.viewName = 'full'; this.goal = null; this.mute = 0;
      this.bodyFor = 0; this.basing = null;     // 2026-12-11 review: the call whose body is loading; the loadBase running
      this.root = document.createElement('div');
      this.root.className = 's3d';
      this.root.tabIndex = 0;
      this.root.setAttribute('role', 'group');
      this.root.innerHTML = '<div class="s3d-canvas"></div><div class="s3d-veil"><div><div class="s3d-ring"></div><p></p></div></div>'
        + '<div class="s3d-bar"><i></i></div><div class="s3d-wait" aria-hidden="true"></div><div class="s3d-hint"></div><div class="s3d-note" role="status"></div><div class="s3d-credit"></div>'
        + '<div class="s3d-top s3d-tl"></div><div class="s3d-top"></div><div class="s3d-cams" role="toolbar"></div><div class="s3d-set" role="group" hidden></div>';
      this.$ = sel => this.root.querySelector(sel);
      this.$('.s3d-veil p').textContent = this.W.loading;
      this.$('.s3d-hint').textContent = this.W.hint;
      this.$('.s3d-credit').textContent = credit ? this.W.credit : '';
      this.root.setAttribute('aria-label', this.W.credit);
      this.buttons();
      this.root.addEventListener('keydown', e => this.key(e));
      el.classList.remove('s3d-is-failed');
      el.append(this.root);
      this.failed = '';
      if (!enabled()) { this.fail('off'); return; }
      this.ready = this.start();
    }
    emit(type, detail) { try { this.el.dispatchEvent(new CustomEvent(type, {detail, bubbles: true})); } catch { /* gone */ } }
    fail(reason) {
      if (this.failed) return;
      this.failed = reason;
      // back in the page first: the page shows its flat stage there (even when the last picture there fails too)
      if (this.isBig) { try { this.big(false); } catch { /* back in the page; the picture is gone anyway */ } }
      this.el.classList.add('s3d-is-failed');
      queueMicrotask(() => this.emit('stage3d-failed', {reason}));
    }

    // ---- the buttons on the stage: the camera row, the room switch, View settings
    buttons() {
      const W = this.W, make = (cls, html, label) => {
        const b = document.createElement('button');
        b.type = 'button'; b.className = cls; b.innerHTML = html;
        if (label) { b.setAttribute('aria-label', label); b.title = label; }
        return b;
      };
      const cams = this.$('.s3d-cams');
      cams.setAttribute('aria-label', W.camera);
      const word = {full: W.camFull, face: W.camFace, top: W.camTop, legs: W.camLegs, feet: W.camShoes};
      this.camBtns = SHOWN_VIEWS.map(v => {
        const b = make('', ICONS[v] + '<span></span>');
        b.dataset.view = v; b.querySelector('span').textContent = word[v];
        b.setAttribute('aria-pressed', String(v === 'full'));
        b.addEventListener('click', () => this.view(v));
        cams.append(b);
        return b;
      });
      for (const dir of [-1, 1]) {
        const b = make('is-turn', ICONS[dir < 0 ? 'left' : 'right'], dir < 0 ? W.turnLeft : W.turnRight);
        // a press turns 45 degrees at once; held, the body goes on turning and stops at the next 45 degrees
        const stop = () => { clearTimeout(this.holdT); b.classList.remove('is-held'); if (this.spin) this.spinEnd(); };
        b.addEventListener('pointerdown', e => {
          if (e.button) return;
          try { b.setPointerCapture(e.pointerId); } catch { /* fine without */ }
          b.classList.add('is-held');
          this.turn(dir);
          clearTimeout(this.holdT);
          this.holdT = setTimeout(() => this.spinStart(dir), 340);
        });
        for (const n of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) b.addEventListener(n, stop);
        b.addEventListener('contextmenu', e => e.preventDefault());          // a long press on a phone
        b.addEventListener('click', e => { if (!e.detail) this.turn(dir); });   // the keyboard; a press has turned already
        cams.append(b);
      }
      const top = this.$('.s3d-top:not(.s3d-tl)');   // the bar on the right (the big view's bar on the left comes first)
      this.roomBtn = make('', ICONS.room + '<b></b><span class="s3d-tog" aria-hidden="true"></span>', W.roomTip);
      this.roomBtn.querySelector('b').textContent = W.room;
      this.roomBtn.setAttribute('role', 'switch');
      this.roomBtn.addEventListener('click', () => this.set({room: !this.settings().room}));
      this.setBtn = make('', ICONS.settings + '<b></b>', W.settings);
      this.setBtn.querySelector('b').textContent = W.settings;
      this.setBtn.setAttribute('aria-expanded', 'false');
      this.setBtn.addEventListener('click', () => this.panel(!this.panelOpen));
      top.append(this.roomBtn, this.setBtn);
      // 2026-12-12 (the owner: "a bigger image of the dummy, so people can really see it better"): the 3D view over the
      // whole window, and back with the same button (then an X), or Esc. In the top left corner, apart from the bar on
      // the right (three buttons there reached the head of the body in a narrow stage); the note moves under it. Its bar
      // comes first in the page, so the Tab key reaches it first, as the eye does; while big it always shows (the X)
      if (bigOk()) {
        this.bigBtn = make('s3d-bigb', '', W.bigTip);
        this.bigBtn.addEventListener('click', () => this.big(!this.isBig));
        this.$('.s3d-tl').append(this.bigBtn);
        this.root.classList.add('has-big');
        this.bigMark();
      }
      this.away = e => { if (this.panelOpen && !this.$('.s3d-set').contains(e.target) && !this.setBtn.contains(e.target)) this.panel(false); };
      this.marks();
    }
    // the big view's button: an icon with "Big view", or the X with "Close" while the view fills the window
    bigMark() {
      const b = this.bigBtn, W = this.W, on = !!this.isBig;
      if (!b) return;
      b.innerHTML = (on ? ICONS.close : ICONS.big) + '<b></b>';
      b.querySelector('b').textContent = on ? W.bigClose : W.big;
      b.setAttribute('aria-label', on ? W.bigCloseTip : W.bigTip);
      b.title = on ? W.bigCloseTip : W.bigTip;
    }
    // the stage over the whole window (on) or back in its place on the page (off). A modal <dialog> on the page's body:
    // nothing of the page lies over it or takes the keys, the page behind waits; Esc closes it (the browser's own way,
    // and key() for a key the stage gets first). The viewer, its WebGL picture and the camera stay the same; the body is
    // framed again for the new size, with the same view and turn
    big(on) {
      on = !!on;
      if (on === !!this.isBig || (on && (this.disposed || this.failed || !this.bigBtn))) return;
      const was = this.dlg;
      if (on) {
        const d = document.createElement('dialog');
        if (typeof d.showModal !== 'function') return;
        d.className = 's3d-full';
        d.setAttribute('aria-label', this.W.bigTip);
        d.addEventListener('close', () => { if (this.dlg === d) this.big(false); });   // an earlier dialog's late close event changes nothing
        // the browser's own Esc (the focus outside the stage): back at once; its close event waits for the next frame
        d.addEventListener('cancel', e => { if (this.dlg !== d) return; e.preventDefault(); this.big(false); });
        // the page behind does not scroll under it (the camera's own zoom and the settings' list still do); the style's
        // html:has(dialog.s3d-full[open]) rule holds the page itself still (no scroll bar, no keys) and frees its gutter
        d.addEventListener('wheel', e => { if (!e.target?.closest?.('.s3d-set')) e.preventDefault(); }, {passive: false});
        (document.body || document.documentElement).append(d);
        d.append(this.root);
        this.dlg = d; this.isBig = true;
        try { d.showModal(); } catch { this.dlg = null; this.isBig = false; this.el.append(this.root); d.remove(); return; }
      } else {
        this.dlg = null; this.isBig = false;
        if (this.root.parentNode !== this.el) this.el.append(this.root);
        if (was) { try { if (was.open) was.close(); } catch { /* closed already */ } was.remove(); }
      }
      this.root.classList.toggle('is-big', on);
      this.bigMark();
      if (!this.disposed) { try { this.bigBtn.focus({preventScroll: true}); } catch { /* fine without */ } }
      this.refit();
    }
    // the stage's size changed (the big view): its width classes, the picture and the frame at once, not after a moment
    refit() {
      this.sizeMark();
      const v = this.v;
      if (!v || this.disposed) return;
      this.sizeKey = `${this.root.clientWidth}x${this.root.clientHeight}`;
      try { v.resize(); } catch { /* the viewer's own */ }
      if (v.base) this.frameAgain(); else this.draw();
    }
    sizeMark() { const w = this.root.clientWidth; this.root.classList.toggle('is-narrow', w > 0 && w < 520); this.root.classList.toggle('is-tiny', w > 0 && w < 400); }
    // the small panel over the stage
    panel(open) {
      this.panelOpen = !!open;
      const P = this.$('.s3d-set');
      this.setBtn.setAttribute('aria-expanded', String(this.panelOpen));
      if (open) this.panelDraw();
      P.hidden = !open;
      try { document[open ? 'addEventListener' : 'removeEventListener']('pointerdown', this.away, true); } catch { /* no page */ }
    }
    panelDraw() {
      const W = this.W, P = this.$('.s3d-set'), now = this.settings(), idx = indexLoaded.get(this.who);
      P.setAttribute('aria-label', W.settings);
      P.textContent = '';
      const group = (title, key, list, wrap, note) => {
        const d = document.createElement('div'), h = document.createElement('h6'), s = document.createElement('div');
        h.textContent = title; s.className = 's3d-seg' + (wrap ? ' is-wrap' : ''); s.setAttribute('role', 'group'); s.setAttribute('aria-label', title);
        for (const [v, label] of list) {
          const b = document.createElement('button');
          b.type = 'button'; b.textContent = label; b.dataset.set = key; b.dataset.v = v;
          b.setAttribute('aria-pressed', String(now[key] === v));
          b.addEventListener('click', () => this.set({[key]: v}));
          s.append(b);
        }
        d.append(h, s);
        if (note) { const n = document.createElement('small'); n.textContent = note; d.append(n); }
        P.append(d);
      };
      group(W.light, 'light', [['studio', W.lightStudio], ['soft', W.lightSoft], ['neon', W.lightNeon]]);
      group(W.sharpness, 'quality', [['normal', W.sharpNormal], ['sharp', W.sharpHigh]], false, W.sharpNote);
      const have = (idx && idx.shapes) || [];
      if (have.length) {
        group(W.shape, 'shape', [['', W.shapeOwn], ['thin', W.shapeThin], ['regular', W.shapeRegular], ['toned', W.shapeToned], ['muscle', W.shapeMuscle]]
          .filter(([v]) => !v || have.includes(v)), true, W.shapeNote);
      }
      const b = document.createElement('button'), t = document.createElement('span'), k = document.createElement('span');
      b.type = 'button'; b.className = 's3d-line'; b.setAttribute('role', 'switch'); b.setAttribute('aria-checked', String(now.room)); b.dataset.set = 'room';
      t.textContent = W.roomLong; k.className = 's3d-tog';
      b.append(t, k);
      b.addEventListener('click', () => this.set({room: !this.settings().room}));
      P.append(b);
    }
    // the buttons show what is set
    marks() {
      const now = this.settings();
      if (this.roomBtn) this.roomBtn.setAttribute('aria-checked', String(now.room));
      for (const b of this.root.querySelectorAll('.s3d-set [data-set]')) {
        if (b.dataset.set === 'room') b.setAttribute('aria-checked', String(now.room)); else b.setAttribute('aria-pressed', String(now[b.dataset.set] === b.dataset.v));
      }
    }
    settings() {
      const o = this.opt;
      return {room: o.room == null ? !this.slow : o.room, light: o.light, quality: o.quality, shape: o.shape};
    }
    set(x) {
      const was = this.settings(), before = this.opt;
      this.opt = cleanSettings(x, this.opt);
      if (JSON.stringify(before) !== JSON.stringify(this.opt)) saveSettings(this.opt);
      const now = this.settings();
      this.marks();
      if (this.v && !this.disposed) {
        if (now.room !== was.room || now.light !== was.light) { const done = this.snap(260); this.lightUp(); this.roomShow(); this.draw(); done(); }
        if (now.shape !== was.shape) void this.reshape();
        if (now.quality !== was.quality && this.look) void this.setLook(this.look.who, this.look.pieces);
      }
      return now;
    }

    async start() {
      try {
        const {THREE, V} = await modules();
        if (this.disposed) return false;
        this.THREE = THREE; this.V = V;
        this.v = new V.Viewer(this.$('.s3d-canvas'), {view: [0.32, 0.06, 1], quality: lowEnd() ? 'web' : 'hd',
          lights: 'studio', floor: true, backdrop: null});
        this.slow = lowEnd() || slowGpu(this.v.gpu);
        this.fitCull();
        this.dress();
        this.marks();
        // the stage resized (a narrow column, then a wide one): framed again, so the body never ends up tiny or cut off
        // (sizeKey: the size it was framed for; the big view frames at once, refit)
        this.sizeKey = '';
        this.ro = new ResizeObserver(() => {
          this.sizeMark();
          const now = `${this.root.clientWidth}x${this.root.clientHeight}`;
          if (now === this.sizeKey) return;
          this.sizeKey = now;
          clearTimeout(this.reframe);
          this.reframe = setTimeout(() => { if (this.v && this.v.base && !this.disposed) this.frameAgain(); }, 120);
        });
        this.ro.observe(this.root);
        this.sizeMark();
        return true;
      } catch (e) {
        this.fail(e && e.code === 'webgl' ? 'webgl' : 'module');
        return false;
      }
    }
    // the studio: softer shadow, a floor glow and a contact shadow, damped turning; the room behind it all
    dress() {
      const {THREE} = this, v = this.v;
      v.renderer.toneMappingExposure = 1.06;
      v.rim.position.set(-2.2, 3.2, -3.6);
      v.key.shadow.radius = 6;
      const radial = stops => {
        const c = document.createElement('canvas'); c.width = c.height = 256;
        const g = c.getContext('2d'), r = g.createRadialGradient(128, 128, 0, 128, 128, 128);
        for (const [at, col] of stops) r.addColorStop(at, col);
        g.fillStyle = r; g.fillRect(0, 0, 256, 256);
        const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
      };
      const disc = (tex, op) => new THREE.Mesh(new THREE.PlaneGeometry(1, 1),
        new THREE.MeshBasicMaterial({map: tex, transparent: true, depthWrite: false, opacity: op, toneMapped: false}));
      this.halo = disc(radial([[0, 'rgba(255,170,140,0.30)'], [0.45, 'rgba(160,110,200,0.12)'], [1, 'rgba(0,0,0,0)']]), 1);
      this.contact = disc(radial([[0, 'rgba(0,0,0,0.75)'], [0.5, 'rgba(0,0,0,0.32)'], [1, 'rgba(0,0,0,0)']]), 0.55);
      for (const m of [this.halo, this.contact]) { m.rotation.x = -Math.PI / 2; m.visible = false; m.renderOrder = -1; v.scene.add(m); }
      const c = v.controls;
      c.enableDamping = true; c.dampingFactor = 0.085; c.rotateSpeed = 0.75; c.zoomSpeed = 0.9;
      c.minPolarAngle = 0.5; c.maxPolarAngle = Math.PI / 2 + 0.02;       // never over the top, never under the floor
      c.addEventListener('start', () => { this.drag = true; this.tween = null; this.goal = null; this.spin = null; this.loop(); this.$('.s3d-hint').classList.add('is-gone'); });
      c.addEventListener('end', () => { this.drag = false; });
      this.root.addEventListener('wheel', () => { this.tween = null; this.goal = null; this.loop(); }, {passive: true});
      // every picture goes through here: the lights and the room turn with the camera (the body turns on the spot, as on a
      // turntable, always lit from the same side), then the room, then the body over it
      const plain = v.render.bind(v);
      this.base0 = new THREE.Spherical().setFromVector3(v.view).theta;
      this.sph = new THREE.Spherical(); this.off = new THREE.Vector3();
      v.render = () => {
        if (this.mute) return;
        const r = v.renderer;
        if (!r || !r.capabilities || v.lost) { plain(); return; }
        this.sph.setFromVector3(this.off.copy(v.camera.position).sub(v.controls.target));
        v.lights.rotation.y = v.scene.environmentRotation.y = this.sph.theta - this.base0;
        this.sink();
        const R = this.room;
        if (!R || !R.on) { plain(); return; }
        try { R.draw(r, v.camera, v.controls.target, this.sph.theta); } catch { R.on = false; r.setRenderTarget(null); this.root.classList.remove('has-room'); plain(); return; }
        r.autoClear = false;
        r.clearDepth();
        r.render(v.scene, v.camera);
        r.autoClear = true;
      };
      this.lightUp();
      this.roomShow();
      if (this.room && this.room.on) {                          // the empty room at once, while the body is on its way
        this.homeAt(new THREE.Vector3(0, 0.86, 0), new THREE.Vector3(0.75, 1.72, 0.4));
        this.draw();
      }
    }
    draw() { if (this.v) this.v.render(); }
    lightUp() {
      const v = this.v, s = this.settings(), L = LIGHTS[s.light];
      v.key.color.set(L.key[0]); v.key.intensity = L.key[1];
      v.fill.color.set(L.fill[0]); v.fill.intensity = L.fill[1];
      v.rim.color.set(s.room && L.roomRim ? L.roomRim : L.rim[0]); v.rim.intensity = L.rim[1];
      v.scene.environmentIntensity = L.env;
      if (v.ground) v.ground.material.opacity = L.ground;
      if (this.room) this.room.light(s.light);
    }
    // the room on or off; made the first time it is wanted. Any trouble with it: the plain background
    roomShow() {
      const on = this.settings().room && !!(this.v.renderer && this.v.renderer.capabilities);
      if (on && !this.room && !this.noRoom) {
        try { this.room = makeRoom(this.THREE, this.slow); this.room.light(this.settings().light); } catch { this.noRoom = true; this.room = null; }
      }
      if (this.room) this.room.on = on;
      this.root.classList.toggle('has-room', !!(this.room && on));
      this.reach();
      if (this.v.base) this.floor();
    }
    // how far away the camera may go: inside the room's walls
    reach() {
      const v = this.v, d = v.home ? v.home.position.distanceTo(v.home.target) : 0;
      if (typeof d === 'number' && d > 0) v.controls.maxDistance = d * (this.room && this.room.on ? 1.3 : 3);
    }
    // the floor pieces under the body, after the viewer framed it
    floor() {
      const v = this.v, g = v.ground;
      if (!g || !g.visible) return;
      const s = g.scale.x, room = !!(this.room && this.room.on);
      this.halo.position.set(g.position.x, g.position.y + 0.001, g.position.z); this.halo.scale.setScalar(s * 1.9);
      this.contact.position.set(g.position.x, g.position.y + 0.002, g.position.z); this.contact.scale.setScalar(s * 0.62);
      this.halo.visible = !room;                                // the room's floor has its own ring of light
      this.contact.visible = true;
      if (this.room) this.room.place(g.position.x, g.position.y, g.position.z);
    }
    // a still picture of the stage over the live one; done() fades it out over the changed stage, so nothing ever
    // flashes and no piece is see-through on the way. Not while the camera moves (the still would lag behind)
    snap(ms) {
      const v = this.v, none = () => {};
      if (!(this.shown || (this.room && this.room.on)) || REDUCED() || this.drag || this.tween || this.mute) return none;
      try {
        const live = v.renderer.domElement, c = document.createElement('canvas');
        this.draw();
        c.className = 's3d-shot'; c.width = live.width; c.height = live.height;
        c.getContext('2d').drawImage(live, 0, 0);
        this.$('.s3d-canvas').append(c);
        const gone = () => c.remove();
        return () => {
          c.style.transition = `opacity ${ms}ms ease-out`;
          requestAnimationFrame(() => { c.style.opacity = '0'; });
          setTimeout(gone, ms + 80);
        };
      } catch { return none; }
    }

    // drawing while the camera moves (damping, a camera move), then idle again: nothing runs when nothing changes
    loop() {
      if (this.raf || !this.v || this.disposed) return;
      let still = 0;
      const step = () => {
        this.raf = 0;
        if (!this.v || this.disposed) return;
        if (this.tween) this.tween();
        const moved = this.v.controls.update();
        if (this.pulse) this.pulse();
        if (!moved && (this.tween || this.pulse)) this.v.render();
        still = moved || this.tween || this.pulse ? 0 : still + 1;
        if (still < 12) this.raf = requestAnimationFrame(step);
        else this.v.render();
      };
      this.raf = requestAnimationFrame(step);
    }
    key(e) {
      if (e.key === 'Escape' && this.panelOpen) { this.panel(false); this.setBtn.focus?.(); e.preventDefault(); e.stopPropagation?.(); return; }
      if (e.key === 'Escape' && this.isBig) { this.big(false); e.preventDefault(); e.stopPropagation?.(); return; }   // the settings first, then the big view
      if (!this.v || !this.shown || e.altKey || e.ctrlKey || e.metaKey || e.target?.closest?.('.s3d-set')) return;
      const k = e.key;
      if (/^[1-7]$/.test(k)) { this.view(KEY_VIEWS[Number(k) - 1]); e.preventDefault(); return; }
      if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '=', '-', '_'].includes(k)) return;
      e.preventDefault();
      this.tween = null; this.goal = null;
      if (k === 'ArrowLeft' || k === 'ArrowRight') this.v.rotate(k === 'ArrowLeft' ? -0.18 : 0.18);
      else if (k === 'ArrowUp' || k === 'ArrowDown') this.v.rotate(0, k === 'ArrowUp' ? 0.12 : -0.12);
      else this.v.zoom(k === '+' || k === '=' ? 0.88 : 1.14);
    }
    pressed(name) { this.viewName = name; for (const b of this.camBtns || []) b.setAttribute('aria-pressed', String(b.dataset.view === name)); }

    // ---- the pose (2026-12-10, phase 2). The files' bodies stand in the game's rest pose, arms out. 'relaxed' turns
    // each upper arm down beside the body and bends the elbow a little, by code, on the body's own bones: the clothes
    // are bound to the same bones (viewer3d bindToBase), so they follow; their own copies of body bones follow through
    // viewer3d's setPose (poseGrafted). 'rest' is the files' own pose. Returns {bones: {name: {r}}} for setPose.
    relaxedPose(bones, rootObj) {
      const r = relaxArms(this.THREE, bones, rootObj, POSES[this.pose]);
      this.armTurn = r ? r.armTurn : null;
      return r ? r.pose : null;
    }
    // this.body: the body shape chosen (shapeOf's numbers), or null for the story's own body
    applyPose(draw = true) {
      const v = this.v, body = this.body && this.body.who === this.who ? this.body.shape : null;
      if (!v || !v.base) return;
      v.setPose(body, false);                   // the body first, its arms out: the relaxed stand is worked out from it
      let pose = this.pose === 'rest' ? null : this.relaxedPose(v.base.bones, v.base.root);
      if (pose && body) {
        const both = Object.assign({}, body.bones);
        for (const [n, x] of Object.entries(pose.bones)) both[n] = Object.assign({}, both[n], x);
        pose = {bones: both};
      }
      // 2026-12-16 (fit audit G): Lucia in mid or high heels in the game's heels idle (its legs only), when DEPTH.heels is on.
      // The legs turn from their rest (or the body shape's) as the clip says
      const heel = this.heelPose();
      if (heel) {
        const Q = this.THREE.Quaternion, out = {bones: Object.assign({}, (pose || body || {}).bones || {})};
        for (const [n, d] of Object.entries(heel.bones)) {
          const r = v.base.rest.get(n);
          if (!r) continue;
          const had = out.bones[n] && Array.isArray(out.bones[n].r) ? new Q().fromArray(out.bones[n].r) : r[1].clone();
          out.bones[n] = Object.assign({}, out.bones[n], {r: had.multiply(new Q().fromArray(d)).normalize().toArray()});
        }
        pose = out;
      }
      v.setPose(pose || body, false);
      this.under = body ? this.skin() : null;
      this.depthAgain();
      this.forgetRest();
      this.helpers();
      if (draw) { v.cull(false); this.frameAgain(); }
    }
    // the heels idle's legs when a worn, shown feet piece is one of the heels models (stage3d-fit.js HEELS), else null
    heelPose() {
      const F = FIT(), idx = indexLoaded.get(this.who);
      if (!F || !idx || this.pose === 'rest' || !DEPTH.heels) { this.heel = ''; return null; }
      const files = [];
      for (const [k, s] of this.v.slots) if (!s.hidden && idx.items[k] && idx.items[k].slot === 'feet') files.push(this.files.get(k) || '');
      const h = F.heels(this.who, files);
      this.heel = h ? 'heels' : '';
      return h;
    }
    // the fit (ui/stage3d-fit.js) after any change of what is worn, hidden or posed: the cull (the game's masks; a piece taken
    // away whole cuts nothing; shoes stay), hair under hats, the depth of each layer and the grey stand-in. Without the file,
    // or on any trouble with it: viewer3d's own cull, as before
    fitCull() {
      const v = this.v, F = FIT();
      if (!v || !F || v.s3dCull) return;
      const plain = v.cull.bind(v);
      v.s3dCull = true;
      v.cull = (draw = true) => {
        try { const r = F.cull(this.THREE, v, {whole: k => this.slotOf(k) !== 'feet'}); this.gone = new Set(r.gone); }
        catch (e) {
          this.fitFail(e); this.gone = new Set();
          // 2026-12-16 review: the fit cull's own index and draw range go back to whole meshes first, then viewer3d's own cull
          try { v.base?.root?.traverse?.(o => { const U = o.userData, g = o.geometry; if (!o.isMesh || !g || !U || !U.sgIndex) return; if (U.s3dCount != null || (g.index && g.index.array.length !== U.sgIndex.length)) { g.setIndex(new this.THREE.BufferAttribute(U.sgIndex.slice(), 1)); g.setDrawRange(0, Infinity); U.s3dCount = null; } }); for (const s of v.slots.values()) s.root?.traverse?.(o => { const U = o.userData, g = o.geometry; if (o.isMesh && g && U && U.sgIndex && U.s3dCount != null) { g.setIndex(new this.THREE.BufferAttribute(U.sgIndex.slice(), 1)); g.setDrawRange(0, Infinity); U.s3dCount = null; } }); } catch { /* as it is */ }
          plain(false); try { F.standIn(this.THREE, v, this.bare || {}); } catch { /* none made */ }
        }
        if (draw) v.render();
      };
    }
    slotOf(k) { const idx = indexLoaded.get(this.who), g = idx && idx.items[k]; return g ? g.slot : ''; }
    // a fit error is kept (fitError) and said once in the console, so it is never silent
    fitFail(e) { this.fitError = e; if (!this.fitSaid) { this.fitSaid = true; try { console.warn('3D fit:', e); } catch { /* no console */ } } }
    fitNow() {
      const v = this.v, F = FIT(), THREE = this.THREE;
      if (!v || !v.base) return;
      if (!F) { v.cull(false); return; }
      this.fitCull();   // the fit file came after the viewer was made: its cull from now on (review nit)
      try {
        const was = this.heel || '';
        this.heelPose();
        if ((this.heel || '') !== was) this.applyPose(false);
        const roots = test => [...v.slots].filter(([k, s]) => !s.hidden && test(k, s)).map(([, s]) => s.root);
        // a hood up is a hat too: the tops are looked at above the middle of the head only (hats() hoods)
        F.hats(THREE, v, {hats: roots(k => HATS.has(this.slotOf(k))), hoods: roots(k => HOODS.has(this.slotOf(k))),
          hair: roots((k, s) => k === 'base-hair' || s.hair), centre: F.headCentre(THREE, v)});
        if (F.coverNow) F.coverNow(THREE, v);   // 2026-12-16 review: never the cover of pieces taken off or hidden
        v.cull(false);
        this.layerDepth = F.layers(v, DEPTH);
        this.depthAgain();
        // never bare: what nothing drawn covers gets the grey stand-in. By the slots, the masks and the cover pass (a teddy in
        // the slot 'accessory' covers the chest). Jason's chest is no matter: bare in his game looks (diving, swim shorts)
        const drawn = [...v.slots].filter(([k, s]) => !s.hidden && !(this.gone && this.gone.has(k))).map(([k, s]) => ({slot: this.slotOf(k), s}));
        this.bare = F.bare(THREE, v, {pieces: drawn, parts: this.who === 'jason' ? ['hips'] : ['chest', 'hips']});
        F.standIn(THREE, v, this.bare);
      } catch (e) { this.fitFail(e); try { v.cull(false); } catch { /* viewer3d's own */ } }
    }
    // clothes over clothes where the masks stop short (stage3d-fit.js cover): in small slices after the picture is on show;
    // the stage draws again when what is covered changed. A newer look stops it
    async coverLater(seq) {
      const F = FIT(), v = this.v;
      if (!F || !v || !v.base) return;
      // hidden: a hide() since this pass began starts its own pass; this older one, ending later, must not write what it found
      // for pieces now hidden (review 2026-12-16)
      const hid = this.hideSeq || 0, alive = () => seq === this.seq && hid === (this.hideSeq || 0) && !this.disposed && this.v === v && !!v.base;
      let changed = false;
      try { changed = await F.cover(this.THREE, v, {alive}); } catch (e) { this.fitFail(e); return; }
      if (changed && alive()) { this.quietly(() => this.fitNow()); this.draw(); }
    }
    // the depth offsets of the materials (sink): each layer of clothing (stage3d-fit.js layers) and, with a body shape, the
    // skin under clothes (2.5 cm); without the fit file the jackets as before (3.5 cm nearer)
    depthAgain() {
      const now = new Map(this.layerDepth || []);
      if (this.under) for (const m of this.under) now.set(m, Math.max(now.get(m) || 0, 0.025));
      if (this.over) for (const m of this.over) now.set(m, Math.min(now.get(m) || 0, -DEPTH.outer));
      for (const m of this.depth || []) if (!now.has(m[0])) { m[0].polygonOffset = false; m[0].polygonOffsetUnits = 0; }
      this.depth = now;
    }
    // the skin under small pieces (see COVER): each worn piece's masks keep only the body regions it lies on, worked out
    // once per piece and body. On any trouble the game's own masks stay
    cover() {
      const v = this.v, base = v && v.base && v.base.root;
      if (!base || !this.THREE) return;
      let skin = null;
      for (const s of v.slots.values()) {
        if (s.coverOf === s.root && s.coverBase === base) continue;
        if (s.coverOf !== s.root) s.gameHides = s.hides;
        s.coverOf = s.root; s.coverBase = base;
        try {
          const h = s.gameHides;
          if (!Array.isArray(h) || !h.length) continue;
          if (!skin) {
            const worn = new Set([...v.slots.values()].map(x => x.root)), list = [];
            const walk = o => { if (worn.has(o)) return; if (o.isMesh && o.userData.sgLayer) list.push(o); for (const c of o.children) walk(c); };
            base.updateWorldMatrix(true, true);
            walk(base);
            skin = list;
          }
          s.hides = coverHides(this.THREE, h, s.root, skin);
        } catch { s.hides = s.gameHides; }
      }
    }
    // clothes are made for the story's own body: on another shape the skin would show through them here and there. The
    // skin under clothes (the meshes with a layer) is then drawn a little behind its place (sink: 2.5 cm)
    skin() {
      const v = this.v, worn = new Set([...v.slots.values()].map(s => s.root)), mats = new Set();
      const walk = o => { if (worn.has(o)) return; if (o.isMesh && o.userData.sgLayer) for (const m of [].concat(o.material || [])) mats.add(m); for (const c of o.children) walk(c); };
      walk(v.base.root);
      return mats;
    }
    sink() {
      const c = this.v.camera, d = this.sph.radius, unit = c.near / (d * d) * (1 << 24);      // one metre, at the body's distance
      if (this.depth) for (const [m, metres] of this.depth) { m.polygonOffset = metres !== 0; m.polygonOffsetFactor = 0; m.polygonOffsetUnits = Math.round(metres * unit); }
    }
    // a jacket over a T-shirt: both are made for the bare body, so the shirt came through the jacket in big patches
    // (2026-12-11 review). The jacket is drawn a little nearer than it is (sink: 3.5 cm; with 2 cm a patch on the back was left)
    outer() {
      const idx = indexLoaded.get(this.who), mats = new Set();
      for (const [k, s] of this.v.slots) if (!s.hidden && idx && idx.items[k] && idx.items[k].slot === 'outer') s.root.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material || [])) mats.add(m); });
      return mats.size ? mats : null;
    }
    // the shoulder helpers' rest is the pose setPose has just given them (a body shape moves them too)
    forgetRest() {
      const v = this.v, drop = b => { if (b && b.userData) b.userData.s3dRest = null; };
      for (const b of v.base.bones.values()) drop(b);
      for (const s of v.slots.values()) { const own = s.root.userData && s.root.userData.sgGrafted; if (Array.isArray(own)) own.forEach(drop); }
    }
    helpers() {
      if (this.v && this.v.base) moveHelpers(this.THREE, this.v.base.root, this.pose === 'rest' ? null : this.armTurn, POSES[this.pose]);
    }
    setPose(name) {
      this.pose = POSES[name] ? name : 'rest';
      if (this.v && this.v.base) this.applyPose();
    }
    // another body shape: the body changes, the camera stays
    async reshape() {
      const who = this.who, want = this.settings().shape;
      if (!this.v || !this.v.base || !who) return;
      let shape = null;
      try { shape = await shapeOf(who, want, this.ctl.signal); } catch { /* not to be had: the story's own body */ }
      if (this.disposed || !this.v || this.who !== who || this.settings().shape !== want) return;
      this.body = {who, shape};
      const done = this.snap(260);
      this.quietly(() => this.applyPose());
      this.draw();
      done();
    }
    // several changes, one picture at the end
    quietly(fn) { this.mute++; try { fn(); } finally { this.mute--; } }

    // the body's box as drawn (skinned: the bones' pose applied)
    bodyBox() {
      const {THREE} = this, v = this.v, root = v.base.root;
      root.updateMatrixWorld(true);
      root.traverse(o => { if (o.isSkinnedMesh && o.visible) o.skeleton.update(); });
      return new THREE.Box3().setFromObject(root, true);
    }
    // the share of the stage's height the camera buttons take
    foot() { return Math.min(0.3, (this.root.clientWidth < 520 ? 74 : 90) / Math.max(160, this.root.clientHeight || 0)); }
    // full body: room above the head and more at the feet (the view buttons sit there), the same at any width
    frameBody() {
      const v = this.v;
      if (!v || !v.base) return;
      v.frame();                                // the floor, the shadow camera, near and far
      const box = this.bodyBox();
      if (box.isEmpty()) return;
      this.homeAt(box.getCenter(new this.THREE.Vector3()), box.getSize(new this.THREE.Vector3()));
      this.floor();
      v.render();
    }
    homeAt(centre, size) {
      const {THREE} = this, v = this.v;
      const t = Math.tan(THREE.MathUtils.degToRad(v.camera.fov) / 2), a = v.camera.aspect;
      // the view buttons take the bottom of the stage: the body is fitted, with 3% room each end, in what is left
      // (2026-12-12, "a bigger image of the dummy": was 5%; the depth term below keeps the feet clear of the buttons)
      const frac = this.foot();
      const dist = Math.max(size.y * FIT_H / (t * (1 - frac)), size.x * 0.62 / (t * a)) + size.z / 2;
      const target = centre.clone();
      target.y -= frac * dist * t;              // the body centred in the part above the buttons
      v.camera.near = Math.max(dist / 60, 0.02); v.camera.far = dist * 20; v.camera.updateProjectionMatrix();
      v.controls.minDistance = dist * 0.1; v.controls.maxDistance = dist * 3;
      v.controls.target.copy(target);
      v.camera.position.copy(target).addScaledVector(v.view, dist);
      v.controls.update();
      v.home = {target: target.clone(), position: v.camera.position.clone()};
      this.reach();
    }
    // framed again (another size, another body, another shape) with the same view and the same turn as before
    // (was: where the camera stood, when the viewer moved it since)
    frameAgain(was) {
      const {THREE} = this, v = this.v, had = !!v.home && this.shown;
      this.tween = null; this.goal = null; this.spin = null;
      this.mute++;
      try {
        const s = !had ? null : was ? new THREE.Spherical(was.radius, was.phi, was.theta) : new THREE.Spherical().setFromVector3(v.camera.position.clone().sub(v.controls.target));
        this.frameBody();
        if (had) {
          const to = this.viewPose(this.viewName || 'full') || this.viewPose('full');
          s.radius = to.position.distanceTo(to.target);
          v.controls.target.copy(to.target);
          v.camera.position.copy(to.target).add(new THREE.Vector3().setFromSpherical(s));
          v.controls.update();
        }
      } catch { /* the whole body, from the front */ } finally { this.mute--; }
      v.render();
    }
    // where a view looks from: {target, position}; the close views fit a span (metres) at any width
    viewPose(name) {
      const {THREE} = this, v = this.v, B = v.base.bones, box = this.bodyBox();
      const at = n => { const b = B.get(n); return b ? b.getWorldPosition(new THREE.Vector3()) : null; };
      // the part of the stage above the view buttons: a close view is centred there too. A part h metres high and w wide:
      // its height fits that part, its width the stage's width (2026-12-12: was h / (the aspect, under 1) / (1 - frac),
      // up to 15% farther than needed in a narrow stage, and Legs farther than Full body in the tall stage of a wide window)
      const frac = this.foot(), t = Math.tan(THREE.MathUtils.degToRad(v.camera.fov) / 2);
      const fit = (h, w = h) => Math.max(h / 2 / (t * (1 - frac)), w / 2 / (t * v.camera.aspect));
      const wide = () => (box.max.x - box.min.x) * 1.12;   // Top and Legs: the arms beside them, seen a little from the side
      const put = (target, dir, dist) => {
        const d = new THREE.Vector3(...dir).normalize(), tg = target.clone();
        tg.y -= frac * dist * t;
        return {target: tg, position: tg.clone().addScaledVector(d, dist)};
      };
      const mid = (a, b) => a.clone().add(b).multiplyScalar(0.5);
      const head = at('SKEL_Head'), hips = at('SKEL_Pelvis'), l = at('SKEL_L_Foot'), r = at('SKEL_R_Foot');
      if (name === 'full') return {target: v.home.target.clone(), position: v.home.position.clone()};
      if (name === 'back') {
        const d = v.home.position.distanceTo(v.home.target), T = v.home.target;
        return {target: T.clone(), position: T.clone().addScaledVector(new THREE.Vector3(-0.25, 0.06, -1).normalize(), d)};
      }
      if (name === 'face') {
        if (!head) return null;
        const top = Math.max(box.max.y, head.y + 0.12);
        return put(new THREE.Vector3(head.x, (head.y + top) / 2 - 0.02, head.z + 0.02), [0.18, 0.04, 1], fit(0.46));
      }
      if (name === 'top') {
        if (!head || !hips) return null;
        const y1 = head.y + 0.04, y0 = hips.y - 0.1;
        return put(new THREE.Vector3(hips.x, (y0 + y1) / 2, hips.z), [0.26, 0.05, 1], fit((y1 - y0) * 1.1, wide()));
      }
      if (name === 'legs') {
        if (!hips) return null;
        const y1 = hips.y + 0.14, y0 = box.min.y;
        return put(new THREE.Vector3(hips.x, (y0 + y1) / 2, hips.z), [0.3, 0.07, 1], fit((y1 - y0) * 1.1, wide()));
      }
      if (name === 'hands') {
        const lh = at('SKEL_L_Hand'), rh = at('SKEL_R_Hand');
        if (!lh || !rh) return null;
        if (v.camera.aspect < 0.9) { rh.y -= 0.04; return put(rh, [-0.45, 0.12, 1], fit(0.42)); }   // narrow: the right hand, closer
        const m = mid(lh, rh);
        m.y -= 0.04;
        return put(m, [0.1, 0.12, 1], fit(Math.abs(lh.x - rh.x) + 0.34));
      }
      if (name === 'feet') {
        if (!l || !r) return null;
        const m = mid(l, r);
        m.y = box.min.y + 0.1; m.z += 0.05;
        return put(m, [0.42, 0.36, 1], fit(Math.max(0.56, Math.abs(l.x - r.x) + 0.34)));
      }
      return null;
    }
    // where the camera is (or is going): {target, radius, phi, theta}
    spot() { return new this.THREE.Spherical().setFromVector3(this.v.camera.position.clone().sub(this.v.controls.target)); }
    here() { if (this.goal) return this.goal; const s = this.spot(); return {target: this.v.controls.target.clone(), radius: s.radius, phi: s.phi, theta: s.theta}; }
    // a smooth camera move to a view of the body
    view(name) {
      const v = this.v;
      name = PARTS[name] || name;
      if (!v || !v.base || !v.home) return;
      const to = this.viewPose(name);
      if (!to) return;
      this.pressed(name);
      this.$('.s3d-hint').classList.add('is-gone');
      const s1 = new this.THREE.Spherical().setFromVector3(to.position.clone().sub(to.target)), s0 = this.spot(), dt = s1.theta - s0.theta;
      this.go({target: to.target, radius: s1.radius, phi: s1.phi, theta: s0.theta + Math.atan2(Math.sin(dt), Math.cos(dt))}, 720, ease);   // the short way round
    }
    // the camera to a goal, from wherever it is now; how: the easing
    go(goal, ms, how) {
      const v = this.v, c = v.controls, t0 = c.target.clone(), s0 = this.spot(), s = new this.THREE.Spherical(), off = new this.THREE.Vector3(), start = performance.now();
      s0.theta += Math.round((goal.theta - s0.theta) / (2 * Math.PI)) * 2 * Math.PI;     // the same place, counted in the goal's round
      this.goal = goal;
      const put = e => {
        c.target.lerpVectors(t0, goal.target, e);
        s.set(s0.radius + (goal.radius - s0.radius) * e, s0.phi + (goal.phi - s0.phi) * e, s0.theta + (goal.theta - s0.theta) * e);
        v.camera.position.copy(c.target).add(off.setFromSpherical(s));
      };
      if (REDUCED()) { this.tween = null; this.goal = null; put(1); c.update(); v.render(); return; }
      this.tween = () => {
        const k = Math.min(1, (performance.now() - start) / ms);
        put(how(k));
        if (k >= 1) { this.tween = null; this.goal = null; c.update(); v.render(); }
      };
      this.loop();
    }
    // 45 degrees round, smoothly; pressed again on the way: 45 more
    turn(dir) {
      if (!this.v || !this.v.base || !this.v.home) return;
      const h = this.here();
      this.$('.s3d-hint').classList.add('is-gone');
      this.go(Object.assign({}, h, {theta: h.theta - (dir < 0 ? -1 : 1) * STEP}), 460, cubicOut);
    }
    // the button held: on and on, and to the next 45 degrees when it is let go
    spinStart(dir) {
      if (!this.v || !this.v.base || REDUCED()) return;
      const h = this.here(), v = this.v, off = new this.THREE.Vector3(), s = new this.THREE.Spherical(h.radius, h.phi, 0), s0 = this.spot();
      let at = s0.theta + Math.round((h.theta - s0.theta) / (2 * Math.PI)) * 2 * Math.PI, last = performance.now(), speed = 0.6;
      this.spin = {dir, h, at: () => at};
      this.goal = null;
      this.tween = () => {
        const now = performance.now(), dt = Math.min(0.05, (now - last) / 1000);
        last = now;
        speed = Math.min(2.1, speed + dt * 4);
        at -= dir * speed * dt;
        s.theta = at;
        v.controls.target.copy(h.target);
        v.camera.position.copy(h.target).add(off.setFromSpherical(s));
      };
      this.loop();
    }
    spinEnd() {
      const p = this.spin;
      this.spin = null;
      if (!p || !this.v) return;
      const steps = Math.max(0, Math.ceil((p.at() - p.h.theta) * -p.dir / STEP - 0.15));
      this.go(Object.assign({}, p.h, {theta: p.h.theta - p.dir * steps * STEP}), 420, cubicOut);
    }

    // ---- pieces not drawn, and the piece a row points at
    hide(ids) {
      const now = new Set((Array.isArray(ids) ? ids : ids instanceof Set ? [...ids] : []).map(hexItem).filter(Boolean));
      const same = now.size === this.hidden.size && [...now].every(k => this.hidden.has(k));
      const was = this.hidden, v = this.v;
      this.hidden = now;
      if (same || !v || !this.look) return;
      this.hideSeq = (this.hideSeq || 0) + 1;                                   // a cover pass still running stops (coverLater)
      if (v.base && !this.basing) {                                             // a body on its way takes them along
        const done = this.snap(140);
        this.quietly(() => { this.applyHidden(); this.fitNow(); });
        this.draw();
        done();
        void this.coverLater(this.seq);
      }
      // worn hair hidden: the body's own hair instead, and away again when the worn hair is back
      const idx = indexLoaded.get(this.look.who), hair = p => { const g = p.id && idx && idx.items[p.id]; return !!g && g.hair === true && g.slot === 'hair'; };
      if (this.look.pieces.some(p => hair(p) && now.has(p.id) !== was.has(p.id))) void this.setLook(this.look.who, this.look.pieces);
    }
    applyHidden() { for (const k of this.v.slots.keys()) this.v.setHidden(k, this.hidden.has(k), false); this.over = DEPTH.outer ? this.outer() : null; this.depthAgain(); }
    glow(id) {
      const k = id == null ? '' : hexItem(id);
      if (k === this.lit) return;
      this.lit = k;
      this.shine();
    }
    // our own soft light on the piece (viewer3d's highlight keeps and gives back its colours)
    shine() {
      const v = this.v;
      if (!v || !v.base) return;
      const on = this.lit && v.slots.has(this.lit) ? this.lit : null;
      this.pulse = null;
      if (!on && v.lit == null) return;
      v.highlight(on, false);
      if (on) {
        const mats = new Set();
        v.slots.get(on).root.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material || [])) if (m.emissive) mats.add(m); });
        const start = performance.now(), still = REDUCED();
        const at = () => { const t = (performance.now() - start) / 1000; return still || t > 3 ? 0.11 : 0.11 + 0.12 * Math.exp(-t * 0.9) * (1 - Math.cos(t * 4.6)); };
        for (const m of mats) { m.emissive.set(0xff3d8a); m.emissiveIntensity = at(); }
        if (!still) {
          this.pulse = () => { const a = at(); for (const m of mats) m.emissiveIntensity = a; if (performance.now() - start > 3000) this.pulse = null; };
          this.loop();
          return;
        }
      }
      this.draw();
    }

    // the loading line and the small wheel: only when it takes longer than a moment
    busy(done, total) {
      const on = done < total;
      this.busyNow = on;
      this.root.classList.toggle('is-busy', on);
      if (!on) { clearTimeout(this.slowT); this.slowT = 0; this.root.classList.remove('is-slow'); }
      else if (!this.slowT) this.slowT = setTimeout(() => { if (this.busyNow && !this.disposed) this.root.classList.add('is-slow'); }, 300);
      this.$('.s3d-bar i').style.width = total ? `${Math.round(done / total * 100)}%` : '0';
      this.$('.s3d-veil p').textContent = total > 1 ? fill(this.W.loadingN, {n: done, m: total}) : this.W.loading;
    }
    // a new piece's pictures go to the graphics card before it is shown, so the change itself is one quick picture
    warm(objs) {
      const r = this.v.renderer, seen = new Set();
      if (!r || !r.initTexture) return;
      for (const o of objs) o.traverse(m => {
        if (!m.isMesh) return;
        for (const x of [].concat(m.material || [])) for (const t of Object.values(x)) if (t && t.isTexture && !seen.has(t)) { seen.add(t); try { r.initTexture(t); } catch { /* drawn later */ } }
      });
    }

    async setLook(who, pieces) {
      const seq = ++this.seq, t0 = performance.now(), stats = {bytes: 0};
      const out = {ok: false, who, shown: [], missing: [], similar: [], failed: [], drawn: 0, bare: null, seconds: 0, bytes: 0};
      if (this.failed) return Object.assign(out, {reason: this.failed});
      if (!WHO.includes(who)) throw new TypeError("who must be 'lucia' or 'jason'");
      const list = (Array.isArray(pieces) ? pieces : []).slice(0, MAX_PIECES).map(p => ({item: p && p.item, code: p && p.code, slot: p && p.slot, id: hexItem(p && p.item)}));
      this.look = {who, pieces: list};
      const stale = () => seq !== this.seq || this.disposed;
      const signal = this.ctl.signal;
      // 2026-12-11 review: this look's downloads stop when a newer look comes (its waiting ones leave the queue unsent),
      // so a newer look never waits behind an old one; the character's index, shared, keeps the stage's own signal
      try { if (this.lookCtl) this.lookCtl.abort(); } catch { /* done */ }
      const look = this.lookCtl = new AbortController();
      let unveil = null;
      try {
        if (!(await this.ready) || stale()) return Object.assign(out, {reason: this.failed || 'stale'});
        const v = this.v, idx = await charIndex(who, signal);
        if (stale()) return Object.assign(out, {reason: 'stale'});
        // 'face': the body (face, skin) from the hd files, the clothes from the web ones; View settings, Sharp: all hd
        const tier = this.opt.quality === 'sharp' ? 'hd' : this.tier;
        const tierOf = (t, body) => (t ? ((tier === 'hd' || (body && tier === 'face')) && t.hd) || t.web : null);
        // what to wear: each piece with a model, by item id (the slot key, as in Save Garage); the body's own hair
        // unless strand hair is worn (and not hidden from view)
        const want = new Map();
        for (const p of list) {
          const g = p.id && idx.items[p.id];
          if (!g) { out.missing.push({item: p.item, code: p.code, slot: p.slot, reason: 'none'}); continue; }
          if (!want.has(p.id)) want.set(p.id, {g, p});
        }
        if (idx.hair && ![...want].some(([k, x]) => x.g.hair && x.g.slot === 'hair' && !this.hidden.has(k))) want.set('base-hair', {g: {src: idx.hair, layer: '', hides: []}});
        // 2026-12-11 review: the body in the viewer is known only after loadBase. While an older call's body is still on
        // its way (bodyFor), this call loads its own body too, so the latest call always wins (Lucia -> Jason -> Lucia)
        const bodyFile = tierOf(idx.base, true).file, fileOf = x => tierOf(x.g.src).file;
        const newBody = this.bodyFor !== 0 || this.who !== who || this.bodyFile !== bodyFile;
        if (newBody) this.bodyFor = seq;
        const todo = [...want].filter(([k, x]) => newBody || !v.slots.has(k) || this.files.get(k) !== fileOf(x));
        const total = todo.length + (newBody ? 1 : 0);
        let done = 0;
        this.emit('stage3d-loading', {who, done, total});
        this.busy(done, total);
        const tick = () => { done++; if (!stale()) this.busy(Math.min(done, total - 1), total); this.emit('stage3d-loading', {who, done, total}); };
        // the body first when it changes (one parse, the old one stays on show until the new is ready)
        let bodyBuf = null;
        const bodyP = newBody ? bytesOf(bodyFile, stats, look.signal, true) : null;
        if (bodyP) bodyP.catch(() => {});                  // awaited below, after the pieces
        const shape = this.settings().shape, shapeP = newBody && shape ? shapeOf(who, shape, signal).catch(() => null) : null;
        const got = await Promise.all(todo.map(async ([k, x]) => {
          try {
            const buf = await bytesOf(fileOf(x), stats, look.signal);
            if (stale()) return null;
            const obj = await v.parse(buf, {meshopt: true});
            // strand hair throws no shadow: the shadow pass doesn't know its lines and drew one big dark rectangle
            obj.traverse(o => { if (o.isLineSegments2) o.castShadow = false; });
            tick();
            return [k, x, obj];
          } catch (e) {
            if (e && e.name === 'AbortError') throw e;
            tick();
            if (x.p) out.missing.push({item: x.p.item, code: x.p.code, slot: x.p.slot, reason: e && e.code === 'offline' ? 'offline' : 'bad'});
            return null;
          }
        }));
        if (newBody) bodyBuf = await bodyP;
        const body = shapeP && await shapeP;
        if (stale() || !this.v) return Object.assign(out, {reason: 'stale'});
        const coming = got.filter(Boolean), first = !this.shown;
        let was = null;
        this.warm(coming.map(x => x[2]));
        // the change itself is one picture: the old stage stays on show (a still of it, for a new body) until everything
        // new is in its place, then the new one shows through in a moment. The camera does not move, the turn stays
        if (newBody) {
          // one body load at a time: an older one still running ends first, so the newest body is the one left on show
          if (this.basing) { await this.basing.catch(() => {}); if (stale()) return Object.assign(out, {reason: 'stale'}); }
          unveil = this.snap(first ? 420 : 300);
          if (!first) was = this.here();            // the viewer frames a new body from the front: the turn is kept here
          this.mute++;
          try {
            const load = this.basing = v.loadBase(asSrc(bodyBuf), {meshLayers: idx.layers || {}});
            try { await load; } finally { if (this.basing === load) this.basing = null; }
          } finally { this.mute--; }
          this.files.clear();
          this.bodyFile = '';
          // a newer call came meanwhile: the viewer holds a body no current call asked for, so the next call loads its own
          if (stale()) { this.who = ''; return Object.assign(out, {reason: 'stale'}); }
          this.who = who; this.bodyFile = bodyFile; this.body = {who, shape: body || null};
          if (this.bodyFor === seq) this.bodyFor = 0;
        } else if (todo.length || [...v.slots.keys()].some(k => !want.has(k))) unveil = this.snap(150);
        this.quietly(() => {
          if (newBody) this.applyPose(false);
          for (const k of [...v.slots.keys()]) if (!want.has(k)) { v.removeSlot(k, false); this.files.delete(k); }
          for (const [k, x, obj] of coming) {
            v.putSlot(k, obj, {layer: x.g.layer, hides: x.g.hides, tint: x.g.tint, defer: true});
            const s = v.slots.get(k);
            if (s) s.hair = x.g.hair === true && x.g.slot === 'hair';
            this.files.set(k, fileOf(x));
          }
          if (coming.length) this.helpers();
          this.applyHidden();
          this.cover();
          this.fitNow();
          if (newBody) { if (first) this.pressed('full'); this.frameAgain(was); }
        });
        if (this.lit || v.lit != null) this.shine();
        v.render();
        if (unveil) { unveil(); unveil = null; }
        if (!this.shown) { this.shown = true; this.root.classList.add('is-shown'); setTimeout(() => this.$('.s3d-hint').classList.add('is-gone'), 5000); }
        this.busy(total, total);
        this.$('.s3d-veil p').textContent = '';   // the model shows: no left-over "Loading … 5 of 5" for screen readers
        // clothes over clothes: worked out in slices while the new look is on show already; 'ready' when it is done
        await this.coverLater(seq);
        if (stale() || !this.v) return Object.assign(out, {reason: 'stale'});
        for (const [k, x] of want) if (x.p && v.slots.has(k)) {
          out.shown.push(x.p.item);
          if (x.g.similar) out.similar.push(x.p.item);
          if (!this.hidden.has(k) && !(this.gone && this.gone.has(k))) out.drawn++;
        }
        out.failed = out.missing.filter(m => m.reason !== 'none').map(m => m.item);
        out.bare = this.bare ? Object.assign({}, this.bare) : null;
        for (const m of out.missing) this.emit('stage3d-miss', m);
        const missing = out.missing.length;
        this.$('.s3d-note').textContent = missing && this.notes ? fill(this.W.missing, {n: missing}) : '';
        if (this.panelOpen && newBody) this.panelDraw();
        Object.assign(out, {ok: true, seconds: Math.round(performance.now() - t0) / 1000, bytes: stats.bytes});
        this.emit('stage3d-ready', out);
        return out;
      } catch (e) {
        if (e && e.name === 'AbortError') return Object.assign(out, {reason: 'stale'});
        if (stale()) return Object.assign(out, {reason: 'stale'});
        // the body or the list could not be had: the page's flat stage
        this.fail(e && ['offline', 'blocked', 'bad', 'none', 'webgl', 'module'].includes(e.code) ? (e.code === 'none' ? 'offline' : e.code) : 'bad');
        return Object.assign(out, {reason: this.failed});
      } finally {
        if (unveil) unveil();                     // never a still left over the live stage
        if (this.bodyFor === seq) this.bodyFor = 0;
      }
    }
    // a picture of what is shown (2026-12-16, Outfit Studio 2: "a picture of the look"): a PNG Blob of w x h pixels (the
    // stage's own size when not given), from the same camera, with the room when it is on; caption: one small line at the
    // bottom. The stage on screen is drawn again as it was
    async photo({w, h, caption} = {}) {
      // a new body is loading (setLook mutes every picture meanwhile): wait for it, else the PNG was empty (review 2026-12-16).
      // Still muted after that (about 30 s): 'busy', the page says try again
      for (let n = 0; (this.mute || this.basing) && !this.disposed && n < 300; n++) await (this.basing ? this.basing.catch(() => {}) : new Promise(r => setTimeout(r, 100)));
      if (this.mute && !this.disposed) throw failure('busy');
      const v = this.v;
      if (!v || !v.base || !this.shown || this.disposed || this.failed) throw failure('off');
      const r = v.renderer, THREE = this.THREE;
      w = Math.max(64, Math.min(4096, Math.round(Number(w) || this.root.clientWidth || 600)));
      h = Math.max(64, Math.min(4096, Math.round(Number(h) || this.root.clientHeight || 800)));
      const size = r.getSize(new THREE.Vector2()), ratio = r.getPixelRatio(), aspect = v.camera.aspect;
      const c = document.createElement('canvas');
      c.width = w; c.height = h;
      const g = c.getContext('2d');
      try {
        r.setPixelRatio(1); r.setSize(w, h, false);
        v.camera.aspect = w / h; v.camera.updateProjectionMatrix();
        v.render();
        g.drawImage(r.domElement, 0, 0, w, h);    // read at once, before anything else draws
      } finally {
        r.setPixelRatio(ratio); r.setSize(size.x, size.y, false);
        v.camera.aspect = aspect; v.camera.updateProjectionMatrix();
        this.draw();
      }
      const text = String(caption == null ? '' : caption).replace(/\s+/g, ' ').trim().slice(0, 140);
      if (text) {
        const px = Math.max(11, Math.round(h * 0.022)), pad = Math.round(px * 0.8);
        g.fillStyle = 'rgba(8,4,16,.55)'; g.fillRect(0, h - px - pad * 2, w, px + pad * 2);
        g.font = `600 ${px}px system-ui,sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = 'rgba(255,246,251,.92)';
        g.fillText(text, w / 2, h - pad - px / 2, w - pad * 2);
      }
      const blob = await new Promise(res => c.toBlob(res, 'image/png'));
      if (!blob) throw failure('bad');
      return blob;
    }
    dispose() {
      this.disposed = true;
      this.seq++;
      try { this.ctl.abort(); if (this.lookCtl) this.lookCtl.abort(); } catch { /* done */ }
      cancelAnimationFrame(this.raf);
      clearTimeout(this.reframe); clearTimeout(this.slowT); clearTimeout(this.holdT);
      if (this.panelOpen) this.panel(false);
      if (this.isBig) { try { this.big(false); } catch { /* the rest goes all the same */ } }   // the page left: no window-sized view stays behind
      this.ro?.disconnect();
      try { for (const m of [this.halo, this.contact]) if (m) { m.geometry.dispose(); m.material.map?.dispose(); m.material.dispose(); } } catch { /* gone */ }
      try { if (this.room) this.room.dispose(); } catch { /* gone */ }
      this.room = null;
      try { this.v && this.v.dispose(); } catch { /* gone */ }
      this.v = null;
      this.root.remove();
      this.el.classList.remove('s3d-is-failed');
    }
  }

  // a lost WebGL context (graphics memory ran out): viewer3d tells its host ('sg-3d-lost'); the stage gives up and the
  // page's flat stage shows
  document.addEventListener('sg-3d-lost', e => {
    const st = e.target && e.target.closest && e.target.closest('.s3d');
    if (st && st.__stage) st.__stage.fail('webgl');
  });

  window.Stage3D = {
    enabled, setEnabled, switchEl,
    mount(el, opts) {
      if (!el || !el.append) throw new TypeError('mount needs an element');
      const s = new Stage(el, opts);
      s.root.__stage = s;
      return s;
    },
    // the page's way in (ui/outfit-studio.js): create() now, mount(el) when its element exists; on(name, fn) for
    // 'failed', 'ready', 'loading' and 'miss' (fn gets the event's detail). Nothing loads while the switch is off.
    create(opts = {}) {
      let st = null, heard = [];                // heard: the stage's events this page listens to, until dispose
      const subs = {}, held = {};               // held: what the page asked before the stage was mounted
      const relay = name => e => { for (const fn of subs[name] || []) { try { fn(e.detail || {}); } catch { /* the page's own */ } } };
      return {
        on(name, fn) { (subs[name] ||= []).push(fn); return this; },
        mount(el) {
          if (st) return this;
          heard = ['failed', 'ready', 'loading', 'miss'].map(n => { const fn = relay(n); el.addEventListener('stage3d-' + n, fn); return () => el.removeEventListener('stage3d-' + n, fn); });
          st = window.Stage3D.mount(el, opts);
          if (held.hide) st.hide(held.hide);
          if (held.glow != null) st.glow(held.glow);
          return this;
        },
        setLook(who, pieces) { return st ? st.setLook(who, pieces) : Promise.resolve({ok: false, reason: 'off'}); },
        view(name) { if (st) st.view(name); },
        big(on) { if (st) st.big(on); },
        turn(dir) { if (st) st.turn(dir); },
        hide(ids) { held.hide = ids; if (st) st.hide(ids); },
        glow(id) { held.glow = id; if (st) st.glow(id); },
        set(x) { if (st) return st.set(x); saveSettings(cleanSettings(x, viewSettings())); return this.settings(); },
        settings() { return st ? st.settings() : viewSettings(); },
        setPose(name) { if (st) st.setPose(name); },
        photo(o) { return st ? st.photo(o) : Promise.reject(failure('off')); },
        dispose() { if (st) st.dispose(); st = null; for (const off of heard) off(); heard = []; },
        get stage() { return st; },
      };
    },
    words, choice, lang: pageLang,
    // 2026-12-13: what the Car Studio's 3D view (ui/car3d.js) shares with this stage: the server calls with their places and
    // limits, the models kept for this page, three.js with the viewer, and the stage's styles
    tools: {BASE, API, api, bytesOf, modules, failure, style},
    // a picture thumb() made, as markup for a page that draws with strings (the URL is a blob: of this page)
    thumbImg(url, cls = '') { return /^blob:/.test(String(url)) ? `<img class="s3d-thumb ${String(cls).replace(/[^\w -]/g, '')}" src="${url}" alt="" draggable="false">` : ''; },
    hexItem, thumb, thumbCancel, thumbClose,
    // 2026-12-11 review: true when the loaded index shows this piece with a stand-in model (Save Garage: 'the nearest
    // model of its type'), false for its own model, undefined while the index is not loaded or for a piece without a
    // model. Answers at once and never asks the server (the studio marks its cards with it).
    isSimilar(who, piece) {
      const j = indexLoaded.get(who), id = hexItem(piece && typeof piece === 'object' ? piece.item : piece);
      const g = j && id && Object.prototype.hasOwnProperty.call(j.items, id) ? j.items[id] : null;
      return g ? g.similar === true : undefined;
    },
    // 2026-12-16 (Outfit Studio 2): true when the loaded index has a model for this piece, false when it has none, null
    // while the index is not loaded (it comes with the first look of that character). Answers at once, never asks the server
    hasModel(who, piece) {
      const j = indexLoaded.get(who), id = hexItem(piece && typeof piece === 'object' ? piece.item : piece);
      if (!j) return null;
      return !!id && Object.prototype.hasOwnProperty.call(j.items, id);
    },
    MAX_PIECES,
    _depth: DEPTH,                            // the fit test tunes these
    _coverHides: coverHides,                  // the page test's view of the skin rule (COVER)
    _thumbHooks: hooks, _thumbWaiting: () => waiting.length,   // the page test's view of the picture queue
    _net: NET,                                // the page test's view of the download limits
    POSES,                                    // the pose numbers (the test page tunes them)
    forget() { indexes.clear(); shapes.clear(); indexLoaded.clear(); bytesKept.clear(); kept = 0; for (const p of thumbs.values()) p.then(u => URL.revokeObjectURL(u), () => {}); thumbs.clear(); }
  };
})();
