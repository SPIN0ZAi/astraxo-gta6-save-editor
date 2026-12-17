'use strict';
// The catalog of Outfits > Create (ui/outfit-catalog.js): node ui/outfit-catalog.test.cjs [folder of real answers]
// No packages, server or network. selftest.cjs calls it as require('./outfit-catalog.test.cjs')({check, load}); alone it runs
// with its own check and loader. Data: the demo of ui/mock.js, and real answers of /api/outfit_studio when they are there
// (save01_0.json, save01_1.json, save05_*.json made with engine/outfit_builder.studio from engine/testdata/vehicles; they hold
// a save's outfits, so they are kept outside the repo: env OUTFIT_CATALOG_REAL or the first argument, else
// ../../work/c2 beside the worktree). Without them those checks are skipped and the run says so.
//   A. today's search, moved: with plain:true the query gives exactly what view() of the old ui/outfit-studio.js gave (its code is
//      read from backups/before-outfit-studio-2 and run in a vm): the list, its order, the colour each card shows, the counts and
//      looks; index() the same map, pos and order; toneColour and norm the same results
//   B. the new search finds more, never less (where no other word is involved), and the real cases find the right thing first
//   C. categories, families, filters (owned, costume, every/hidden, fav, col, fam), chips, cache, speed
//   D. surprise(): 2,000 runs, every rule of the plan's section 7
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const here = __dirname;

function ownLoad(...files) {   // a fresh page-like context with the given ui files run in it
  const ctx = {console, Intl, Math, Date, JSON, Map, Set, WeakMap, Array, Object, String, Number, RegExp, Promise, Symbol, Error, TypeError, performance};
  ctx.window = ctx; vm.createContext(ctx);
  for (const f of files) new vm.Script(fs.readFileSync(path.join(here, f), 'utf8'), {filename:f}).runInContext(ctx);
  return ctx;
}

// today's view() and index(), from the backup of ui/outfit-studio.js before Outfit Studio 2, in a vm of their own
function oldSearch() {
  const file = path.join(here, '..', 'backups', 'before-outfit-studio-2', 'ui', 'outfit-studio.js');
  if (!fs.existsSync(file)) return null;
  const src = fs.readFileSync(file, 'utf8'), part = (a, b) => { const i = src.indexOf(a), j = src.indexOf(b, i); if (i < 0 || j < 0) throw new Error('old file changed: ' + a); return src.slice(i, j); };
  const code = `${part('  const CATS = [', '\n')}
    const S = {n:0, cat:'all', sub:'', q:'', owned:false, costume:false, idx:[null, null], data:[null, null]};
    const hasPic = (h, n, x) => !!x.pic || (!!x.sg && h.sgPic?.(x) === true);
    ${part('  function index(h, n) {', '  const cardId')}
    ${part('  const catName', '  const kindText')}
    ${part('  const COLOURS = {', '  // ---- markup')}
    this.old = {S, index, view, toneColour, norm, run(d, o) { if (S.data[0]?.d !== d) { S.data[0] = {d}; S.idx[0] = null; } S.q = o.q || ''; S.owned = !!o.owned; S.costume = !!o.costume; S.cat = 'all'; return view(this.h, 0, d); }, h:{t:()=>''}};`;
  const ctx = {console, Map, Set, Array, Object, String, Number, RegExp, JSON, Math}; vm.createContext(ctx);
  new vm.Script(code, {filename:'old-outfit-studio-search.js'}).runInContext(ctx);
  return ctx.old;
}
// the page's load() puts a style's shared picture on each of its colours: the old code reads it there
const asPage = d => { const c = JSON.parse(JSON.stringify(d)); for (const t of c.tiles || []) if (t.pic) for (const v of t.v) v.pic = t.pic; return c; };
// a small random function that repeats (mulberry32)
const seeded = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

module.exports = async ({check, load} = {}) => {
  const L = typeof load === 'function' ? load : ownLoad;
  const ok = (v, m) => check(!!v, 'Outfit catalog: ' + m);
  const W = L('mock.js', 'outfit-catalog.js'), K = W.window?.OutfitCatalog || W.OutfitCatalog, demo = W.window?.SaveDemoOutfitStudio || W.SaveDemoOutfitStudio;
  ok(K && Object.isFrozen(K) && typeof K.open === 'function' && typeof K.surprise === 'function', 'window.OutfitCatalog is a frozen object with open and surprise');
  ok(K.CATS.join() === 'all,tops,jackets,bottoms,full,shoes,hats,masks,glasses,jewellery,gloves,gear,under,npc,looks', 'CATS: the 15 page categories in order');
  ok(K.FAMILIES.length <= 14 && K.FAMILIES.length === new Set(K.FAMILIES.map(f=>f.id)).size && K.FAMILIES.every(f=>f.id && f.css), 'FAMILIES: at most 14, each id once, each with a css colour');
  const P = x => K.place(x).cat + '/' + K.place(x).sub;
  ok(P({cat:'tops', sub:'jackets'}) === 'jackets/jackets' && P({cat:'tops', sub:'gilets'}) === 'jackets/gilets' && P({cat:'tops', sub:'hoodies'}) === 'tops/hoodies'
    && P({cat:'hats', sub:'masks'}) === 'masks/masks' && P({cat:'hats', sub:'hats'}) === 'hats/hats' && P({cat:'other', sub:'gloves'}) === 'gloves/gloves'
    && P({cat:'other', sub:'bags'}) === 'gear/bags' && P({cat:'other', sub:'more'}) === 'gear/more' && P({cat:'shoes', sub:'boots'}) === 'shoes/boots' && P({}) === 'gear/more',
    'place(): jackets and gilets, masks, gloves and gear get their own category, the rest stays');
  ok(Object.entries(K.ENGINE_CATS).every(([e, ps])=>ps.every(p=>K.CATS.includes(p))) && K.ENGINE_CATS.other.join() === 'gloves,gear', 'ENGINE_CATS: every engine category names page categories');
  const fam = (tone, rgb) => K.family({tone, rgb});
  const FAMS = [['Dark Faded Black', null, 'black'], ['Rose Gold', null, 'gold'], ['Black & Orange', null, 'multi'], ['Black Skull Print & Orange', null, 'multi'], ['Navy', null, 'blue'],
    ['Woodland Camo', null, 'multi'], ['Light Heather Gray', null, 'grey'], ['Silver', null, 'grey'], ['Khaki', '#efeee9', 'beige'], ['Olive Green', null, 'green'], ['Burgundy', null, 'red'],
    ['Fuchsia', null, 'pink'], ['Leopard', null, 'multi'], ['', '#ff0000', 'red'], ['', '#111111', 'black'], ['Shop Logo', '#f5f5f5', 'white'], ['', null, ''], ['Midnight Blue', null, 'blue'], ['Mustard', null, 'yellow']];
  for (const [t, r, f] of FAMS) ok(fam(t, r) === f, `family("${t}"${r ? ', ' + r : ''}) is ${f || 'none'} (got ${fam(t, r)})`);
  ok(K.family(null) === '' && K.family({}) === '', 'family() of nothing is none');

  // ---- A. the old search on the same data ----------------------------------------------------------------------------------
  const OLD = oldSearch();
  const realDir = process.env.OUTFIT_CATALOG_REAL || process.argv[2] || path.join(here, '..', '..', 'work', 'c2');
  const sets = [['demo Lucia', demo(0)], ['demo Jason', demo(1)]];
  for (const f of ['save01_0', 'save01_1', 'save05_0', 'save05_1']) { const p = path.join(realDir, f + '.json'); if (fs.existsSync(p)) sets.push([f, JSON.parse(fs.readFileSync(p, 'utf8'))]); }
  const real = sets.filter(s=>s[0].startsWith('save'));
  if (!real.length) console.log('Outfit catalog: NOTE no real answers in ' + realDir + ': the real cases were not run');
  if (!OLD) console.log('Outfit catalog: NOTE no backup of the old outfit-studio.js: the comparison with today\'s view() was not run');
  const Q = ['', 'black', 'gloves', 'tan', 'red dress', 'cap', 'zzqx', 'stan', 'tactical gloves black', 'jeans blue', 'police duty belt', 'schwarz', '黒', 'hoodie grey', 'a6e45ac6', '0xa6e45ac6',
    'sneakers white', 'gold', 'night vision', 'black gloves', 'mask', 'chain', 'other', 'tops', 'jacket', 'eris', 'billy', 'costume', 'ear', 'xl'];
  const key = t => t.k + '#' + (t.slot || '');
  for (const [name, d] of sets) {
    const C = K.open(d, {});
    ok(C.order.length === (d.tiles || []).length && C.map.size === d.tiles.reduce((n, t)=>n + t.v.length, 0), `${name}: index has every style and colour`);
    if (OLD) {
      const D = asPage(d);
      OLD.run(D, {q:''}); const X = OLD.S.idx[0];
      ok(X.order.map(key).join('|') === C.order.map(key).join('|'), `${name}: order is today's (saveable, picture, name)`);
      ok([...X.map.keys()].join() === [...C.map.keys()].join() && [...X.pos.values()].join() === [...C.pos.values()].join(), `${name}: map and pos are today's`);
      ok(C.cos === X.cos, `${name}: the costume flag is today's`);
      let same = 0, all = 0;
      for (const q of Q) for (const owned of [false, true]) for (const costume of [false, true]) {
        const a = OLD.run(D, {q, owned, costume}), b = C.query({q, owned, costume, plain:true}); all++;
        const la = a.list.map(key).join('|'), lb = b.list.map(key).join('|');
        const ta = a.list.map(t=>a.tone.get(t) || '').join(), tb = b.list.map(t=>b.tone.get(t) || '').join();
        const ca = {}; for (const [k, n] of Object.entries(a.count)) ca[k] = n;
        const cb = {all:b.count.all, looks:b.count.looks}; if (b.count.npc) cb.npc = b.count.npc;
        for (const [e, ps] of Object.entries(K.ENGINE_CATS)) if (e !== 'npc' && e !== 'looks') { const n = ps.reduce((s, p)=>s + (b.count[p] || 0), 0); if (n) cb[e] = n; }
        const good = la === lb && ta === tb && JSON.stringify(Object.entries(ca).sort()) === JSON.stringify(Object.entries(cb).sort()) && a.looks.map(l=>l.id).join() === b.looks.map(l=>l.id).join() && a.words.join() === b.words.join();
        if (good) same++; else if (same + 5 > all) console.log('  differs', name, JSON.stringify({q, owned, costume}), la === lb, ta === tb, JSON.stringify(ca), JSON.stringify(cb));
      }
      ok(same === all, `${name}: plain query = today's view() in ${same} of ${all} searches (list, order, shown colour, counts, looks)`);
      // B. the new search finds every style today's found, where the words are no other word's key
      let sup = 0, n = 0;
      for (const q of ['black', 'tan', 'red dress', 'cap', 'jeans blue', 'police duty belt', 'schwarz', 'hoodie grey', 'a6e45ac6', 'eris', 'billy', 'ear', 'white', 'crop', 'leather', 'tank']) {
        const a = OLD.run(D, {q}), b = C.query({q}); if (!a.list.length) continue; n++;
        const s = new Set(b.list.map(key)); if (a.list.every(t=>s.has(key(t)))) sup++; else console.log('  lost', name, q, a.list.filter(t=>!s.has(key(t))).slice(0, 3).map(t=>t.name).join(', '));
      }
      ok(sup === n, `${name}: the new search keeps every style today's search found (${sup} of ${n} searches)`);
      const cols = d.tiles.flatMap(t=>t.v); ok(cols.every(v=>K.colour(v) === OLD.toneColour(v)), `${name}: colour() = today's toneColour() for all ${cols.length} colours`);
      ok(d.tiles.every(t=>K.norm(t.name) === OLD.norm(t.name)) && ['Ärger Straße', 'Grün-Weiß', 'Чёрный', '黒 手袋', '  a__b  '].every(s=>K.norm(s) === OLD.norm(s)), `${name}: norm() = today's`);
    }
    // C. what every query gives
    const r = C.query({q:''});
    ok(Array.isArray(r.words) && r.list.length === C.order.length && r.tone instanceof Map && r.count.all === r.list.length && Array.isArray(r.subs) && Array.isArray(r.fams) && Array.isArray(r.cols)
      && r.hidden === 0 && Array.isArray(r.looks) && Array.isArray(r.cats) && r.said === '', `${name}: the answer's keys and shapes`);
    ok(C.query({q:''}) === r, `${name}: an answer is kept per key (the same object again)`);
    ok(r.cats[0] === 'all' && r.cats.every(c=>K.CATS.includes(c)) && r.cats.filter(c=>c !== 'all' && c !== 'npc' && c !== 'looks').every(c=>C.order.some(t=>C.place(t).cat === c)), `${name}: cats are the categories that have styles`);
    const sum = r.cats.filter(c=>!['all', 'npc', 'looks'].includes(c)).reduce((s, c)=>s + (r.count[c] || 0), 0);
    ok(sum === r.count.all, `${name}: the categories' counts add up to all`);
    for (const c of r.cats.filter(c=>!['all', 'looks'].includes(c))) { const x = C.query({cat:c}); if (!x.list.every(t=>c === 'npc' ? t.npc : C.place(t).cat === c) || x.list.length !== (r.count[c] || 0)) { ok(false, `${name}: category ${c}`); } }
    ok(true, `${name}: every category lists only its styles, as many as counted`);
    const subCat = r.cats.find(c=>C.query({cat:c}).subs.length > 1);
    if (subCat) { const x = C.query({cat:subCat}), s = x.subs[0]; const y = C.query({cat:subCat, sub:s.id});
      ok(y.list.length === s.n && y.list.every(t=>C.place(t).sub === s.id) && x.subs.reduce((a, b)=>a + b.n, 0) === x.list.length, `${name}: sub chips of ${subCat} count and filter`); }
    const f0 = r.fams[0]; if (f0) { const x = C.query({fam:f0.id}); ok(x.list.length === f0.n && x.list.every(t=>K.family(C.map.get(x.tone.get(t))?.v) === f0.id), `${name}: colour family ${f0.id}: ${f0.n} styles, each card shows that colour`); }
    const ow = C.query({owned:true}); ok(ow.list.every(t=>t.v.some(v=>v.owned)) && ow.list.every(t=>!ow.tone.has(t) || C.map.get(ow.tone.get(t)).v.owned), `${name}: Mine: only styles with an owned colour`);
    const ev = C.query({every:false}), dead = C.order.filter(t=>!t.v.some(v=>!v.why || v.allow));
    ok(ev.list.every(t=>t.v.some(v=>!v.why || v.allow)) && ev.hidden === dead.length && ev.list.length + ev.hidden === r.list.length, `${name}: every:false leaves out the ${dead.length} styles that can't be saved and counts them in hidden`);
    if (C.cos) { const cs = C.query({costume:true, every:false}); ok(cs.list.length > 0 && cs.list.every(t=>t.v.some(v=>v.allow)), `${name}: a style with a costume colour stays with every:false`); }
    const fv = new Set([C.order[0].k, C.order[3].v[0].id]); const fx = C.query({fav:fv}); ok(fx.list.length === 2 && fx.list.includes(C.order[0]) && fx.list.includes(C.order[3]), `${name}: favourites by style key or colour id`);
  }

  // collections (the engine's tiles[].col; on a copy here) and words in the page's language
  {
    const d = JSON.parse(JSON.stringify(demo(0))); d.collections = [{id:'beach', n:'Beach', c:0}, {id:'police', n:'Police', c:0}];
    for (const t of d.tiles) { if (/bikini|g-string|sandal|shades/i.test(t.name)) t.col = ['beach']; if (/vest|boots/i.test(t.name)) t.col = ['police']; }
    const C = K.open(d, {col:{beach:'Strand', police:'Polizei'}, cat:{gloves:'Handschuhe'}, sub:{jackets:'Jacken'}});
    const all = C.query({}), b = C.query({col:'beach'});
    ok(all.cols.map(c=>c.id).join() === 'beach,police' && b.list.length === all.cols[0].n && b.list.every(t=>t.col.includes('beach')), 'collections: chips in the answer\'s order, the filter keeps only that collection');
    const pz = C.query({q:'polizei'}).list; ok(C.query({q:'strand'}).list.length === b.list.length && C.query({col:'police'}).list.every(t=>pz.includes(t)), 'collections: found by their name in the page\'s language');
    ok(C.query({q:'handschuhe'}).list.every(t=>C.place(t).cat === 'gloves') && C.query({q:'jacken'}).list.some(t=>t.sub === 'jackets'), 'the page\'s category and sub names are words');
    const E = K.open(d, {extra:[['mantel', 'jacket']]}); ok(E.query({q:'mantel'}).list.some(t=>t.sub === 'jackets'), 'words.extra adds other words');
    // fix-page (review): the page's names of the colour families (words.fam) are words of the colours of that family
    const F = K.open(d, {fam:{red:'rotton'}}), fr = F.query({q:'rotton'}), reds = C.query({fam:'red'}).list.length;
    ok(reds > 0 && fr.list.length === reds && fr.list.every(t=>K.family(F.map.get(fr.tone.get(t))?.v) === 'red'), `words.fam: the page's family name finds the ${reds} styles with a red colour, each card shows it`);
  }

  // ---- B. real cases that must come FIRST ------------------------------------------------------------------------------------
  for (const [name, d] of real) {
    const C = K.open(d, {}), lucia = d.n === 0 || d.who === 'lucia', has = id => C.map.has(id), first = q => { const x = C.query({q}); return {x, t:x.list[0], v:x.list[0] && C.map.get(x.tone.get(x.list[0]))?.v}; };
    const nv = lucia ? 'a6e45ac6' : '94cb20e2';
    if (has(nv)) for (const q of ['night vision', 'nvg', 'night goggles', 'NVG', '0x' + nv, nv]) { const f = first(q); ok(f.t && f.t.v.some(v=>v.id === nv), `${name}: "${q}" finds the night vision goggles ${nv} first (got ${f.t?.name})`); }
    { const f = first('nvg'); ok(f.x.said === 'night vision', `${name}: "nvg" says it searched "night vision" (said "${f.x.said}")`); }
    { const f = first('0x' + nv); ok(!has(nv) || f.x.list.length === 1, `${name}: a hex id finds that one piece only`); }
    const black = lucia ? ['e91b96f1'] : ['fc317d49', '7b3dc03d', 'be0ca13f'];
    for (const q of ['black gloves', 'schwarze handschuhe', 'черные перчатки', '黒 手袋', '黒い手袋', 'Black Glove', '黑色手套', '黑色 手套', '검은 장갑', '검정 장갑']) {
      const f = first(q);
      ok(f.t && black.includes(f.v?.id), `${name}: "${q}" shows a black mission glove (${black.join('/')}) first (got ${f.t?.name} ${f.v?.id} ${f.v?.tone})`);
      ok(black.filter(has).every(id=>f.x.list.some(t=>f.x.tone.get(t) === id)), `${name}: "${q}" lists every black mission glove with its black colour on the card`);
    }
    for (const q of ['police', 'cop', 'cops', 'Polizei', 'полиция']) { const f = first(q); ok(f.t && /police/i.test(f.t.name + ' ' + (f.v?.name || '')), `${name}: "${q}" shows a police piece first (got ${f.t?.name})`); }
    ok(first('cop').x.said === 'police', `${name}: "cop" says it searched "police"`);
    ok(first('police').x.said === '', `${name}: a word of the data says nothing more`);
    if (lucia) for (const q of ['红色连衣裙', '红色 连衣裙', '빨간 드레스']) { const f = first(q); ok(f.t && C.place(f.t).cat === 'full' && /dress/i.test(f.t.name + ' ' + f.t.sub) && K.family(f.v) === 'red', `${name}: "${q}" shows a red dress first (got ${f.t?.name} ${f.v?.tone})`); }
    // pink: "粉红色" holds "红色" (red); "红色" must not find pink pieces
    { const x = C.query({q:'红色'}); const pk = x.list.filter(t=>{ const v = C.map.get(x.tone.get(t))?.v; return !v || K.family(v) === 'pink'; }); ok(x.list.length > 0 && !pk.length, `${name}: "红色" (red) never shows a pink colour (${x.list.length} found; pink or none: ${pk.slice(0, 3).map(t=>t.name).join(', ')})`); }
    { const lj = first('leather jacket'); if (lj.t) for (const q of ['lederjacke', 'chaqueta de cuero', 'кожаная куртка', '革ジャン', 'Leder Jacke']) { const f = first(q);
      ok(f.t && lj.x.list.includes(f.t) && f.x.list.every(t=>lj.x.list.includes(t)), `${name}: "${q}" finds leather jackets as "leather jacket" does (got ${f.x.list.length}: ${f.t?.name})`); } }
    if (lucia) { const f = first('red dress'); ok(f.t && C.place(f.t).cat === 'full' && /dress/i.test(f.t.name + ' ' + f.t.sub) && K.family(f.v) === 'red', `${name}: "red dress" shows a red dress first (got ${f.t?.name} ${f.v?.tone})`); }
    { const f = first('jordans'); ok(f.t && f.t.sub === 'sneakers', `${name}: "jordans" shows sneakers (got ${f.t?.name})`); }
    { const f = first('ski mask'); ok(f.t && /balaclava|ski mask/i.test(f.t.name), `${name}: "ski mask" shows a balaclava or ski mask first (got ${f.t?.name})`); }
    for (const [q, want, said] of [['glvoes', /glove/i, 'gloves'], ['jakcet', /jacket/i, 'jacket'], ['sneakres', /sneaker/i, 'sneakers']]) {
      const f = first(q); ok(f.t && want.test(f.t.name + ' ' + f.t.sub) && f.x.said === said && f.x.pass === 'typo', `${name}: typing mistake "${q}" finds ${said} in the last pass and says so (got ${f.t?.name}, said "${f.x.said}")`);
    }
    ok(first('glve').x.list.length === 0, `${name}: no typing mistakes for words under five letters`);
    ok(first(nv.slice(0, 7) + (nv[7] === '0' ? '1' : '0')).x.list.length === 0, `${name}: no typing mistakes for hex ids`);
    // a mission word: "Bird in the Hand" is the night vision goggles' mission; people words: who wears it
    const by = C.order.find(t=>t.by?.length); if (by) ok(C.query({q:by.by[0]}).list.includes(by), `${name}: a style is found by who wears it (${by.by[0]})`);
    const story = (d.looks || []).find(l=>l.kind === 'story' && l.group && l.kits.some(k=>has(k[0])));
    if (story) { const id = story.kits.find(k=>has(k[0]))[0], x = C.query({q:story.group}); ok(x.list.includes(C.map.get(id).t), `${name}: "${story.group}" (a mission) lists its pieces`); }
    // speed: a query over all styles, after the first; the PC is busy, so the plan's limit here is 60 ms
    const words = ['black', 'red dress', 'gloves', 'police', 'cap', 'jeans', 'gold chain', 'white sneakers', 'hoodie', 'nvg', 'leather jacket', 'boots'];
    // the wall clock of a PC at 100 % has pauses of half a second where this process does not run at all: the CPU time it
    // really used tells what the query costs, the wall clock's median what a user would see
    C.query({q:'warm up'}); const ms = [], cpu = [];
    for (let i = 0; i < 60; i++) { const t0 = performance.now(), c0 = process.cpuUsage(); C.query({q:words[i % words.length] + (i >= words.length ? ' ' + 'abcdefghij'[i % 10] : ''), owned:i % 2 === 1});
      const c = process.cpuUsage(c0); cpu.push((c.user + c.system) / 1000); ms.push(performance.now() - t0); }
    ms.sort((a, b)=>a - b); cpu.sort((a, b)=>a - b);
    console.log(`  ${name}: ${C.order.length} styles; wall clock median ${ms[30].toFixed(1)} ms, 90% ${ms[54].toFixed(1)} ms; CPU time median ${cpu[30].toFixed(1)} ms, 90% ${cpu[54].toFixed(1)} ms, max ${cpu[59].toFixed(1)} ms`);
    ok(ms[30] < 60 && cpu[54] < 60, `${name}: a query takes under 60 ms (wall clock median ${ms[30].toFixed(1)} ms, CPU time 90% ${cpu[54].toFixed(1)} ms)`);
  }

  // ---- D. surprise ---------------------------------------------------------------------------------------------------------
  // a colour word makes a plain colour neutral, never a pattern or two colours ("Red & Navy" is not neutral: fix-page, review)
  const NEUTRAL = new Set(['black', 'white', 'grey', 'beige']), neutral = v => NEUTRAL.has(K.family(v)) || (K.family(v) !== 'multi' && /\b(navy|denim|indigo|charcoal|khaki|midnight)\b/i.test(String(v.tone || '')));
  const ROLE = (t, p) => { const n = K.norm(t.name);
    if (/\b(mask|helmet|armou?r|goggles|vision|headset|vr|uniform|costume|mascot|hazmat)\b/.test(n)) return '';
    return p.cat === 'full' ? 'one' : p.cat === 'jackets' ? (p.sub === 'jackets' ? 'layer' : '') : p.cat === 'tops' ? (p.sub === 'hoodies' ? 'layer' : ['tshirts', 'tanks', 'shirts', 'crop', 'sweat', 'base'].includes(p.sub) ? 'top' : '')
      : p.cat === 'bottoms' ? (['jeans', 'shorts', 'skirts', 'trousers'].includes(p.sub) ? 'bottom' : '') : p.cat === 'shoes' ? (['sneakers', 'boots', 'sandals', 'shoes'].includes(p.sub) ? 'shoes' : '')
      : p.cat === 'hats' ? (p.sub === 'hats' ? 'hat' : '') : p.cat === 'glasses' ? 'glasses' : p.cat === 'jewellery' ? (['neck', 'ears', 'wrist', 'more'].includes(p.sub) ? 'jewel' : '') : ''; };
  for (const [name, d0] of (real.length ? real.slice(0, 2) : sets.slice(0, 2))) {
    const d = JSON.parse(JSON.stringify(d0));
    for (const t of d.tiles) { if (/bikini|swim|board shorts|flip/i.test(t.name)) t.col = ['beach']; else if (/police|sheriff|swat/i.test(t.name)) t.col = ['police']; }
    d.fit = {never:[{a:'025dd593', b:'106d71ba', k:'hoodieShirt'}, {a:'a037e99f', b:'671df70d', k:'hatHelmet'}], maybe:[]};
    const C = K.open(d, {}), runs = 2000, bad = new Map(), fail = (k, x) => { if (!bad.has(k)) bad.set(k, x); };
    let lead = 0, withLock = 0, onlyLock = 0, hats = 0, layers = 0, ones = 0, jewels = 0;
    const never = new Set(C.order.filter((t, i)=>i % 7 === 3).map(t=>t.k));
    for (let i = 0; i < runs; i++) {
      const owned = i % 3 === 1, rand = seeded(1000 + i);
      let lock = [], keep = [];
      if (i % 4 === 3) { const prev = K.surprise(C, {owned, rand:seeded(5000 + i)}); if (prev.length) { const k = prev[i % prev.length]; lock = [k[0]]; keep = [[k[0], k[1].replace(/^./, c=>c === 'f' ? 'e' : 'f')], ...prev.filter(x=>x[0] !== k[0])]; withLock++; } }
      const opt = {owned, lock, keep, never:i % 5 === 2 ? never : null, rand}, out = K.surprise(C, opt);
      if (JSON.stringify(out) !== JSON.stringify(K.surprise(C, {...opt, rand:seeded(1000 + i)}))) fail('the same random numbers give the same outfit', i);
      if (!Array.isArray(out) || !out.every(k=>Array.isArray(k) && k.length === 2 && /^[0-9a-f]{8}$/.test(k[0]) && /^[0-9a-f]{8}$/.test(k[1]))) { fail('[[id, state], ...] of 8 hex', out); continue; }
      const ids = out.map(k=>k[0]); if (new Set(ids).size !== ids.length) fail('each piece once', out);
      for (const id of lock) { const k = out.find(x=>x[0] === id); if (!k || k[1] !== keep.find(x=>x[0] === id)[1]) fail('a locked piece stays with the state keep gives', {id, out}); }
      if (lock.length && out.length === lock.length) onlyLock++;
      const roles = {}, slots = new Set(), themes = [], fams = [];
      for (const [id] of out) {
        const x = C.map.get(id); if (!x) { fail('every piece is a colour of the catalog', id); continue; }
        const p = C.place(x.t), r = ROLE(x.t, p), locked = lock.includes(id);
        if (!locked) {
          if (x.v.why || x.v.allow || x.v.story || x.v.trial || x.v.watch || x.t.npc) fail('only colours that can be saved, no costume, story, try-on or other characters\' piece', {id, name:x.t.name});
          if (owned && !x.v.owned) fail('Mine: only owned colours', id);
          if (!r) fail('no masks, armour, gear, uniforms or other kinds', {id, name:x.t.name, p});
          if ((x.t.col || []).some(c=>c === 'police' || c === 'medical')) fail('never uniforms (the police and medical collections)', {id, name:x.t.name});
          if (opt.never && (never.has(x.t.k))) fail('never: those styles stay out', x.t.k);
        }
        roles[r || p.cat] = (roles[r || p.cat] || 0) + 1;
        if (x.t.slot) { if (slots.has(x.t.slot)) fail('never two pieces at one wardrobe slot', {out}); slots.add(x.t.slot); }
        if (x.t.col?.length) themes.push(x.t.col);
        if (r !== 'jewel' && !neutral(x.v)) fams.push(K.family(x.v));
      }
      for (const n of d.fit.never) if (slots.has(n.a) && slots.has(n.b)) fail('never a pair the game never wears (fit.never)', {n, out});
      const one = roles.one || 0, top = roles.top || 0, bottom = roles.bottom || 0;
      if (!(out.length === lock.length && onlyLock) && !((one === 1 && !top && !bottom) || (!one && top === 1 && bottom === 1))) fail('a base: top and bottoms, or one dress or one-piece', {roles, out});
      if ((roles.shoes || 0) !== 1 && !(out.length === lock.length)) fail('shoes, once', roles);
      if ((roles.layer || 0) > 1) fail('a jacket or a hoodie, never both', roles);
      if ((roles.hat || 0) > 1 || (roles.glasses || 0) > 1 || (roles.jewel || 0) > 2) fail('at most one hat, one glasses, two jewellery', roles);
      if (themes.length > 1 && !themes.reduce((a, b)=>a.filter(x=>b.includes(x))).length) fail('one collection at most (no police with beach wear)', themes);
      const fset = new Set(fams); if (fset.size > 1) fail('one colour family leads, the rest neutral', {fams, out});
      if (fset.size === 1 && (fams.length < 2 || fams.length > 3) && !lock.length) fail('the lead family has 2 or 3 pieces', {fams});
      if (fset.size === 1) lead++;
      hats += roles.hat ? 1 : 0; layers += roles.layer ? 1 : 0; ones += one; jewels += roles.jewel ? 1 : 0;
    }
    for (const [k, x] of bad) ok(false, `${name} surprise: ${k} (${JSON.stringify(x).slice(0, 300)})`);
    ok(!bad.size, `${name}: surprise() kept every rule in ${runs} runs (lead family ${lead}, dress ${ones}, layer ${layers}, hat ${hats}, jewellery ${jewels}, locked ${withLock}, only the locked piece ${onlyLock})`);
    if (real.length) ok(lead > runs / 2 && ones > 0 && layers > runs / 5 && hats > runs / 10 && jewels > runs / 5 && onlyLock < runs / 50, `${name}: surprise() varies: a lead colour most times, dresses, layers, hats and jewellery all come`);
    ok(JSON.stringify(K.surprise(K.open({tiles:[]}, {}), {rand:seeded(1)})) === '[]', 'surprise() of an empty catalog is empty');
  }
  // fix-page (review): a small catalog where the wrong pieces are easy to get. "Red & Navy" jeans are two colours, not neutral;
  // a VR headset is no glasses; a police duty shirt (police collection) is a uniform
  {
    let n = 0; const T = (name, cat, sub, tones, col) => { const t = {k:'k' + n, name, cat, sub, slot:'s' + n, v:tones.map(tone=>({id:(0x10000000 + ++n).toString(16), tone, state:'0000000' + (n % 9)}))}; if (col) t.col = col; return t; };
    const d = {tiles:[T('Plain Tee', 'tops', 'tshirts', ['Red', 'White']), T('Duty shirt', 'tops', 'shirts', ['Black'], ['police']), T('Jeans', 'bottoms', 'jeans', ['Red & Navy', 'Black']),
      T('Sneakers', 'shoes', 'sneakers', ['Red', 'Black']), T('VR Headset', 'glasses', 'more', ['White']), T('Aviators', 'glasses', 'sunglasses', ['Black'])]};
    const C = K.open(d, {}), name = id => { const x = C.map.get(id); return `${x.t.name} [${x.v.tone}]`; }, seen = new Map();
    for (let i = 0; i < 300; i++) for (const [id] of K.surprise(C, {rand:seeded(9000 + i)})) seen.set(name(id), (seen.get(name(id)) || 0) + 1);
    const got = [...seen.keys()];
    ok(seen.size > 3 && !got.includes('Jeans [Red & Navy]'), `surprise(): a two-colour piece with a neutral word ("Red & Navy") is never the neutral piece (${got.join(', ')})`);
    ok(!got.some(x=>/VR Headset|Duty shirt/.test(x)) && got.some(x=>/Aviators/.test(x)), 'surprise(): no VR headset as glasses, no police duty shirt (a uniform)');
  }
};

if (require.main === module) {
  let n = 0, bad = 0;
  const check = (v, m) => { n++; if (v) console.log('PASS', m); else { bad++; console.log('FAIL', m); } };
  module.exports({check}).then(()=>{ console.log(`${n - bad} of ${n} passed`); process.exitCode = bad ? 1 : 0; }, e=>{ console.error(e); process.exitCode = 1; });
}
