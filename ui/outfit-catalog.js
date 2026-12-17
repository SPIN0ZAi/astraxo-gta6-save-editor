'use strict';
// 2026-12-16 Outfit Studio 2 ("Fitting room"): the catalog of Outfits > Create, apart from the page. Pure: no DOM, no network,
// no timers, no storage. The page (ui/outfit-studio.js) opens one answer of POST /api/outfit_studio with open(d, words) and
// asks C.query({...}) on every tap; surprise(C, opt) makes a random outfit that fits.
//
// Why apart: real users could not find pieces that were there ("night vision gear", "the black glove of the Billy mission").
// The search, the categories and the colour families are now one place with its own test (ui/outfit-catalog.test.cjs).
// index(), toneColour(), TONE_WORDS, norm(), hay(), fits() and view() moved here from ui/outfit-studio.js and keep their
// results (the test compares them with the old file on real answers): every word must fit; a word starts a word ("tan" is
// not in "standard"); a loose second pass when the first finds nothing; the colour asked for is the one the card shows; a
// costume colour's own name counts only by a word its style has not. New: other words (nvg, cop, jordans ...), the main kinds
// in the page's ten languages, mission, outfit and people words, collections, colour families, one-letter typing mistakes in
// a last pass, and the best matches first. The categories and the order of a style's colours follow Save Garage 1.57.0's
// Outfit editor (Save Garage by NotHGM (https://github.com/NotHGM/save-garage), GPL-3.0 with the terms in
// NOTICE-SaveGarage, changed).
(() => {
  // the page's categories, in the order of its tabs; the engine's eleven become fourteen (jackets, masks, gloves and gear
  // got their own place: nobody looked for gloves under "Other")
  const CATS = ['all', 'tops', 'jackets', 'bottoms', 'full', 'shoes', 'hats', 'masks', 'glasses', 'jewellery', 'gloves', 'gear', 'under', 'npc', 'looks'];
  // the page's categories one engine category is split into, for an old place or link that names the engine's one
  const ENGINE_CATS = {tops:['tops', 'jackets'], bottoms:['bottoms'], full:['full'], shoes:['shoes'], hats:['hats', 'masks'], glasses:['glasses'],
    jewellery:['jewellery'], under:['under'], other:['gloves', 'gear'], npc:['npc'], looks:['looks']};
  // the page's {cat, sub} of a tile or piece ({cat, sub} of the engine)
  function place(x) {
    const cat = x?.cat || 'other', sub = x?.sub || 'more';
    if (cat === 'tops' && (sub === 'jackets' || sub === 'gilets')) return {cat:'jackets', sub};
    if (cat === 'hats' && sub === 'masks') return {cat:'masks', sub};
    if (cat === 'other') return {cat:sub === 'gloves' ? 'gloves' : 'gear', sub};
    return {cat, sub};
  }

  // ---- colours ----------------------------------------------------------------------------------------------------------
  const COLOURS = {black:'#16141c', white:'#f4f1ea', ivory:'#efe6cf', cream:'#eadfc4', red:'#d23a3a', cherry:'#b3122e', burgundy:'#6d1a2c', pink:'#ff7eb6', rose:'#e88aa0',
    orange:'#ff8a3d', yellow:'#ffd23f', gold:'#d9a93a', amber:'#e0a03a', green:'#3c9a5b', olive:'#6f7a3a', khaki:'#b9a86f', teal:'#1f9aa0', blue:'#3a6fd8', navy:'#1f2c57',
    indigo:'#33407a', denim:'#4a6a9a', purple:'#7d4bc4', violet:'#8a62d9', lilac:'#c3a6e6', gray:'#8b8b95', grey:'#8b8b95', silver:'#c9ccd3', charcoal:'#3a3a42',
    brown:'#6f4a2f', tan:'#c19a6b', camel:'#c19a6b', beige:'#d8c3a0', taupe:'#8e7f6f', sand:'#d6c29a', mint:'#9fe0c2', camo:'#6b6b45', platinum:'#e5e4e2', clear:'#dfe7ee'};
  function colour(v) {   // the game's own colour of a dot, else one from its colour word
    if (/^#[0-9a-f]{6}$/i.test(v?.rgb || '')) return v.rgb;
    const c = (String(v?.tone || '').toLowerCase().match(/[a-z]+/g) || []).map(w=>COLOURS[w]).filter(Boolean);
    if (c.length >= 2 && c[0] !== c[1]) return `linear-gradient(135deg,${c[0]} 0 50%,${c[1]} 50% 100%)`;
    if (c.length) return c[0];
    let x = 0; for (const ch of String(v?.tone || '?')) x = (x * 31 + ch.charCodeAt(0)) % 360;
    return `hsl(${x} 55% 52%)`;
  }
  // a colour is found by its word in every language of the page
  const TONE_WORDS = {black:'schwarz negro preto noir чёрный 黑 黑色 黒 ブラック 검정 검은 까만 블랙', white:'weiß blanco branco blanc белый 白 白色 ホワイト 흰 흰색 하얀 화이트', red:'rot rojo vermelho rouge красный 红 红色 紅 紅色 赤 レッド 빨강 빨간 빨간색 레드', blue:'blau azul bleu синий голубой 蓝 蓝色 藍 藍色 青 ブルー 파랑 파란 파란색 블루', green:'grün verde vert зелёный 绿 绿色 綠 綠色 緑 グリーン 초록 초록색 그린',
    yellow:'gelb amarillo amarelo jaune жёлтый 黄 黄色 黃 黃色 イエロー 노랑 노란 노란색', pink:'rosa rose розовый 粉 粉色 ピンク 핑크 분홍', orange:'naranja laranja оранжевый 橙 橙色 オレンジ 주황', purple:'lila violett morado roxo violet фиолетовый 紫 紫色 パープル 보라', brown:'braun marrón marrom brun коричневый 棕 棕色 咖啡色 茶 ブラウン 갈색', gray:'grau gris cinza серый 灰 灰色 グレー 회색', grey:'grau gris cinza серый 灰 灰色 グレー 회색',
    gold:'dorado dourado doré золотой 金 金色 ゴールド 금', silver:'silber plateado prata argenté серебряный 银 银色 銀 銀色 シルバー 은', beige:'бежевый 米色 ベージュ 베이지', navy:'marineblau dunkelblau marino marinho marine тёмносиний 海军蓝 海軍藍 紺 네이비', cream:'creme crema crème кремовый 奶油 クリーム 크림'};
  const norm = s => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/ß/g, 'ss').replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ').trim();

  // 14 families for the colour filter, in show order: no two look-alikes side by side. Navy and denim are blue, silver is
  // grey, khaki and cream are beige; two colours or a pattern are "multi"
  const FAMILIES = Object.freeze([['black', '#16141c'], ['white', '#f4f1ea'], ['grey', '#8b8b95'], ['beige', '#d8c3a0'], ['red', '#d23a3a'], ['blue', '#3a6fd8'],
    ['yellow', '#ffd23f'], ['green', '#3c9a5b'], ['gold', '#d9a93a'], ['purple', '#7d4bc4'], ['pink', '#ff7eb6'], ['orange', '#ff8a3d'], ['brown', '#6f4a2f'],
    ['multi', 'conic-gradient(#d23a3a,#ffd23f,#3c9a5b,#3a6fd8,#7d4bc4,#d23a3a)']].map(([id, css])=>Object.freeze({id, css})));
  const FAM_OF = {};   // a colour word -> its family (the words of the game's colour names, data\save01: 1,407 black ... )
  for (const [f, ws] of Object.entries({black:'black onyx obsidian jet ebony', white:'white ivory snow pearl bleach', grey:'gray grey charcoal slate ash steel pewter smoky smoke gunmetal storm silver platinum titanium chrome anthracite iron graphite',
    beige:'beige tan cream sand sandstone khaki taupe camel almond ecru linen nude oyster champagne putty natural mink stone straw raffia canvas oatmeal bone biscuit',
    brown:'brown chocolate walnut chestnut cinnamon cocoa coffee mocha russet cedar hickory toffee tortoiseshell bronze rust umber brandy', red:'red burgundy maroon cherry scarlet ruby crimson wine oxblood cranberry blood marsala brick raspberry strawberry',
    pink:'pink rose fuchsia magenta salmon blush bubblegum coral', purple:'purple violet lilac lavender plum eggplant mauve grape amethyst', orange:'orange tangerine apricot peach copper terracotta ginger amber',
    yellow:'yellow mustard lemon ochre ocher honey', gold:'gold golden brass', blue:'blue navy indigo denim teal cyan aqua aquamarine turquoise cornflower sapphire cobalt azure sky midnight ocean',
    green:'green olive moss forest sage mint lime emerald fern leafy chartreuse seafoam drab jade pistachio avocado grass lettuce'})) for (const w of ws.split(' ')) FAM_OF[w] = f;
  // pattern words: the piece has more than one colour
  const PATTERN = new Set('camo camouflage floral plaid paisley leopard tiger zebra cheetah snakeskin tartan gingham rainbow multicolor multicolour multi tricolor colorblock dye ombre checkered stripes striped stripe polka graffiti flag americana'.split(' '));
  const famCache = new WeakMap();
  // the family of one colour {tone, rgb}: its words first ("Dark Faded Black": the last colour word of a part names it, as
  // "Rose Gold" is gold), then rgb; two parts of different families ("Black & Orange") or a pattern -> multi
  function family(v) {
    if (!v || typeof v !== 'object') return '';
    if (famCache.has(v)) return famCache.get(v);
    const s = String(v.tone || '').toLowerCase(), ws = s.match(/[a-z]+/g) || [];
    let f = '';
    if (ws.some(w=>PATTERN.has(w))) f = 'multi';
    else {
      const parts = s.split(/\s*(?:&|\+|\/|,|\band\b|\bwith\b)\s*/).map(p=>(p.match(/[a-z]+/g) || []).map(w=>FAM_OF[w]).filter(Boolean).pop()).filter(Boolean);
      const set = new Set(parts);
      f = set.size > 1 ? 'multi' : set.size ? parts[0] : ws.includes('print') ? 'multi' : fromRgb(v.rgb);
    }
    famCache.set(v, f);
    return f;
  }
  function fromRgb(rgb) {
    const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(rgb || ''); if (!m) return '';
    const [r, g, b] = m.slice(1).map(x=>parseInt(x, 16) / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
    const s = d ? d / (1 - Math.abs(2 * l - 1)) : 0;
    if (s < 0.15 || d < 0.08) return l < 0.2 ? 'black' : l > 0.85 ? 'white' : 'grey';
    let h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h = (h * 60 + 360) % 360;
    if (h < 15 || h >= 335) return l < 0.25 ? 'brown' : 'red';
    if (h < 45) return l < 0.4 ? 'brown' : s < 0.5 && l > 0.6 ? 'beige' : 'orange';
    if (h < 65) return l < 0.35 ? 'brown' : s < 0.5 && l > 0.6 ? 'beige' : 'yellow';
    return h < 165 ? 'green' : h < 255 ? 'blue' : h < 290 ? 'purple' : 'pink';
  }

  // ---- other words --------------------------------------------------------------------------------------------------------
  // what players type -> the words of the data ("night vision" is in the name of the goggles, nobody types it). Then the main
  // kinds in the other nine languages of the page, for when the page's own category names do not have the word (a German
  // player on an English page). A key of several words is found as a phrase; a key's own word counts as a whole word only
  // ("cop" is not "copper"). Every alternative must fit as the words of today's search do
  const SYN_SRC = [
    ['nvg nvgs nods nightvision night_goggles night_vision_goggles nachtsicht vision_nocturna vision_nocturne visao_noturna visao_nocturna ночного_видения ночное_видение пнв 夜视 夜視 暗視 暗視ゴーグル ナイトビジョン 야간_투시 야간투시경', 'night vision'],
    ['cop cops policeman policewoman policeofficer sheriff deputy trooper police_officer law_enforcement polizei policia policier полиция полицейский 警察 ポリス 경찰', 'police, officer'],
    ['swat special_forces', 'swat, tactical'],
    ['army military soldier troops special_forces militar militaire militär армия военный 军 軍 軍隊 군대', 'army, military, camo, combat'],
    ['balaclava balaklava skimask ski_mask балаклава 巴拉克拉法帽 目出し帽 바라클라바', 'balaclava, ski mask'],
    ['beanie toque woolly_hat wooly_hat knit_hat beanie_hat strickmutze шапка 毛线帽 ニット帽 비니', 'beanie'],
    ['jordans jordan kicks trainers runners sneaks sneaker sneakers tennis_shoes running_shoes turnschuhe zapatillas baskets tenis кроссовки кеды 运动鞋 運動鞋 球鞋 スニーカー 운동화 스니커즈', 'sneakers, trainers, runners'],
    ['trackies tracksuit sweats joggers sweatpants trackpants track_suit track_pants jogginghose chandal survetement agasalho спортивки 运动裤 ジャージ 트레이닝복', 'track, joggers, sweatpants'],
    ['singlet wifebeater cami camisole tanktop tank_top vest_top tanktop camiseta_de_tirantes debardeur regata майка タンクトップ 나시', 'tank, singlet, camisole'],
    ['vest waistcoat weste chaleco gilet colete жилет 马甲 ベスト 조끼', 'vest, gilet'],
    ['bulletproof kevlar flak armor armour body_armor body_armour bullet_proof plate_carrier schutzweste antibalas chaleco_antibalas pare_balles colete бронежилет 防弹衣 防彈衣 防弾 방탄', 'armour, armor'],
    ['tie necktie bowtie neck_tie bow_tie krawatte corbata cravate gravata галстук 领带 領帶 ネクタイ 넥타이', 'necktie, bowtie, neckwear'],
    ['chain chains bling gold_chain', 'chain, necklace, pendant'],
    ['necklace necklaces halskette kette collar collier colar ожерелье цепь цепочка 项链 項鍊 ネックレス 목걸이', 'necklace, chain, pendant, choker'],
    ['specs spectacles eyeglasses eyewear glasses brille gafas lunettes oculos очки 眼镜 眼鏡 メガネ めがね 안경', 'glasses, shades, sunglasses, goggles'],
    ['shades sunnies sunglasses sun_glasses sonnenbrille gafas_de_sol lunettes_de_soleil oculos_de_sol солнечные_очки солнечные 墨镜 太阳镜 墨鏡 サングラス 선글라스', 'shades, sunglasses'],
    ['flipflops jandals flip_flops flip_flop slides sliders sandals sandal sandalen sandalias sandales сандалии шлепанцы 凉鞋 拖鞋 涼鞋 サンダル 샌들', 'flip, slides, sandals'],
    ['heels stilettos pumps high_heels tacones talons saltos каблуки 高跟鞋 ハイヒール 하이힐', 'stilettos, heel, pumps, courts'],
    ['hoody hooded hoodie kapuzenpullover sudadera capuche moletom толстовка худи 连帽衫 連帽衫 パーカー 후드', 'hoodie, hood'],
    ['jumper sweater pullover suéter sueter pull свитер 毛衣 セーター 스웨터', 'sweater, sweat, jumper, pullover'],
    ['pants trousers slacks hose pantalon pantalones calca calcas брюки штаны 裤子 褲子 ズボン 바지', 'pants, trousers, chinos, slacks, jeans'],
    ['jeans denims vaqueros джинсы 牛仔裤 牛仔褲 ジーンズ 청바지', 'jeans, denim'],
    ['shorts bermuda pantalones_cortos kurze_hose шорты 短裤 短褲 ショートパンツ 반바지', 'shorts'],
    ['skirt rock falda jupe saia юбка 裙子 裙 スカート 치마 스커트', 'skirt'],
    ['dress gown kleid vestido robe платье 连衣裙 連衣裙 ドレス ワンピース 드레스 원피스', 'dress, gown'],
    ['mask masks maske mascara masque маска 面具 口罩 マスク 가면 마스크', 'mask, balaclava'],
    ['earrings earring hoops studs piercing piercings ohrringe pendientes aretes boucles brincos серьги 耳环 耳環 イヤリング ピアス 귀걸이', 'earring, hoop, stud, piercing'],
    ['watch watches rolex wristwatch uhr armbanduhr reloj montre relogio часы 手表 手錶 腕時計 時計 시계', 'watch, crowex'],
    ['bracelet bangle wristband armband pulsera bracelete pulseira браслет 手镯 手链 手鐲 ブレスレット 팔찌', 'bracelet, bangle'],
    ['ring rings anillo bague anel кольцо 戒指 指輪 リング 반지', 'ring'],
    ['bag backpack rucksack purse handbag tasche bolso mochila sac bolsa сумка рюкзак 包 背包 バッグ 가방', 'bag, backpack, purse'],
    ['belt gurtel gürtel cinturon cinturón ceinture cinto ремень пояс 腰带 腰帶 皮带 皮帶 ベルト 벨트', 'belt'],
    ['underwear undies panties knickers boxers briefs unterwasche ropa_interior sous_vetements roupa_interior cueca calcinha нижнее_белье трусы 内衣 內衣 下着 속옷', 'underwear, briefs, boxers, thong, panty, bra'],
    ['swimsuit swimwear bathing_suit one_piece badeanzug banador traje_de_bano maillot maio купальник 泳衣 泳装 水着 수영복', 'swimsuit, swim, bikini'],
    ['bikini бикини 比基尼 ビキニ 비키니', 'bikini'],
    ['socks socken calcetines chaussettes meias носки 袜子 襪子 靴下 ソックス 양말', 'socks, sock'],
    ['suit tux tuxedo formal anzug traje terno костюм 西装 西裝 スーツ 정장 수트', 'suit, blazer, tuxedo'],
    ['helmet helm casco casque capacete шлем 头盔 頭盔 ヘルメット 헬멧', 'helmet'],
    ['uniform uniforme униформа форма 制服 ユニフォーム 유니폼', 'uniform'],
    ['goggles schutzbrille gafas_protectoras 护目镜 護目鏡 ゴーグル 고글', 'goggles'],
    ['gloves glove mittens handschuhe guantes gants luvas перчатки перчатка 手套 手袋 グローブ 장갑 글러브', 'gloves'],
    ['hat hats hut mutze mütze kappe sombrero gorra chapeau casquette chapeu bone шляпа кепка 帽子 帽 キャップ ハット 모자 캡', 'hat, cap, beanie'],
    ['shoes shoe schuhe zapatos chaussures sapatos туфли обувь 鞋 靴 シューズ 신발 구두', 'shoe, sneakers, boots, sandals, stilettos, loafers'],
    ['boots stiefel botas bottes ботинки сапоги 靴子 ブーツ 부츠', 'boots, boot'],
    ['jacket coat overcoat trench jacke chaqueta veste jaqueta casaco mantel abrigo manteau куртка пиджак пальто 夹克 外套 夾克 大衣 ジャケット コート 재킷 자켓 코트', 'jacket, coat, blazer, bomber'],
    ['puffer parka winter_jacket down_jacket', 'puffer, parka, padded'],
    ['shirt hemd camisa chemise рубашка 衬衫 襯衫 シャツ 셔츠', 'shirt'],
    ['tee tees tshirt t_shirt camiseta футболка t恤 tシャツ 티셔츠', 'tshirts, tee'],
    ['leggings tights mallas леггинсы колготки 打底裤 レギンス 레깅스', 'leggings, tights'],
    ['bra bras bh sujetador soutien sutia бюстгальтер лифчик 胸罩 文胸 ブラ 브라', 'bras, bralette, bikini top'],
    ['overalls dungarees coveralls onesie jumpsuit boiler_suit', 'jumpsuit, overall, boiler, coverall, romper'],
    ['scrubs doctor nurse medic paramedic hospital medical', 'scrubs, doctor, nurse, medical'],
    ['cowboy western rodeo', 'cowboy, western'],
    ['hazmat biohazard', 'hazmat, chemical'],
    ['diver diving scuba wetsuit', 'diving, scuba, wetsuit, air tank'],
    ['heist robber robbery burglar', 'heist, balaclava, tactical'],
    ['biker motorcycle motorbike moto motocross dirt_bike', 'biker, motocross, racing, dirt bike'],
    ['gym workout fitness athletic', 'gym, sports, workout, track'],
    ['lingerie sexy', 'lingerie, corset, lace'],
    ['pyjamas pajamas pjs sleepwear', 'pyjamas, pajamas'],
    ['fbi cia agent vcia', 'vcia, fbi, agent'],
    ['camo camouflage', 'camo'],
    // materials (review: "lederjacke", "chaqueta de cuero", "кожаная куртка", "革ジャン" found nothing; "leather jacket" finds them)
    ['leder cuero cuir couro кожа кожаный кожаная кожаное кожаные кожаных 皮革 真皮 革 レザー 가죽 레더', 'leather'],
    ['lederjacke chaqueta_de_cuero cazadora_de_cuero veste_en_cuir blouson_en_cuir jaqueta_de_couro кожанка 皮夹克 皮夾克 皮衣 革ジャン レザージャケット 가죽재킷 가죽자켓', 'leather jacket'],
    ['pelz piel fourrure pele мех меховой 毛皮 皮草 ファー 퍼', 'fur'],
    ['spitze encaje dentelle renda кружево кружевной 蕾丝 蕾絲 レース 레이스', 'lace'],
    ['seide seda soie шёлк шелк шелковый 丝绸 絲綢 シルク 실크', 'silk, satin'],
    ['bandana durag headscarf du_rag', 'bandana, headband'],
    ['headphones earphones headset', 'headphones'],
    ['grey gray', 'grey, gray'],
    ['粉红色 粉紅色 粉红 粉紅', 'pink'],   // not a colour word of pink: "红色" (red) is in it and would find every pink piece
  ];
  const CJK = /[぀-ヿ㐀-鿿가-힯]/;
  // a word without its ending, so "schwarze", "rote", "черные" meet "schwarz", "rot", "чёрный" (the page's colour words)
  function stem(w) {
    const s = /[Ѐ-ӿ]/.test(w) ? w.replace(/(ами|ями|ого|его|ому|ему|ыми|ими|ах|ях|ые|ие|ыи|ии|ои|ая|яя|ое|ее|ую|юю|ых|их|ом|ем|ам|ям|ы|и|а|я|о|е|у|ю|ь)$/, '')
      : /^[a-z]+$/.test(w) ? w.replace(/(innen|ern|en|er|es|em|os|as|e|o|a|s)$/, '') : w;
    return s.length >= 3 ? s : w;
  }
  // typed (normalized) -> [[words of one alternative], ...]; stems: the same by a typed word's stem. In SYN_SRC a key is one
  // word, '_' joins the words of a phrase; words.extra of the page may add rows [typed, data, ...]
  function synTable(extra) {
    const map = new Map(), stems = new Map(), add = (k, alts) => { const was = map.get(k) || []; map.set(k, [...was, ...alts.filter(a=>!was.some(b=>b.join(' ') === a.join(' ')))]); };
    const rows = [...SYN_SRC, ...(Array.isArray(extra) ? extra.filter(x=>Array.isArray(x) && x.length > 1).map(x=>[String(x[0]).trim().replace(/\s+/g, '_'), x.slice(1).join(', ')]) : [])];
    for (const [typed, data] of rows) {
      const alts = String(data).split(',').map(norm).filter(Boolean).map(a=>a.split(' '));
      for (const part of String(typed).split(' ')) {
        const k = norm(part.replace(/_/g, ' ')); if (!k) continue;
        add(k, alts);
        if (!k.includes(' ')) { const s = stem(k); if (s !== k && !stems.has(s)) stems.set(s, k); }
      }
    }
    return {map, stems};
  }
  const SYN0 = synTable(null);
  const KNOWN_CJK = [...new Set([...SYN0.map.keys(), ...Object.values(TONE_WORDS).flatMap(s=>norm(s).split(' '))].filter(k=>CJK.test(k) && !k.includes(' ')))].sort((a, b)=>b.length - a.length);
  // Japanese and Chinese players write without spaces: "黒い手袋" -> 黒, 手袋 (known words only; kana between them is dropped)
  function segment(w) {
    const out = []; let i = 0, rest = '';
    while (i < w.length) {
      const k = KNOWN_CJK.find(x=>w.startsWith(x, i));
      if (k) { if (rest && !/^[぀-ゟ]+$/.test(rest)) out.push(rest); rest = ''; out.push(k); i += k.length; } else rest += w[i++];
    }
    if (rest && !/^[぀-ゟ]+$/.test(rest)) out.push(rest);
    return out.length > 1 ? out : [w];
  }
  // one letter wrong, missing, extra or two letters swapped
  function near(a, b) {
    const la = a.length, lb = b.length; if (a === b || Math.abs(la - lb) > 1) return false;
    let i = 0; while (i < la && i < lb && a[i] === b[i]) i++;
    if (la === lb) return a.slice(i + 1) === b.slice(i + 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
    return la > lb ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1);
  }

  // ---- the index of one answer --------------------------------------------------------------------------------------------
  const LOOK_KINDS = new Set(['story', 'game', 'costume']);   // their mission or outfit name is a word for their pieces
  const fitsW = (text, w, loose) => loose || /[^\x00-\x7f]/.test(w) ? text.includes(w) : text.includes(' ' + w);   // text starts with ' '
  const wholeW = (text, w) => /[^\x00-\x7f]/.test(w) ? text.includes(w) : (text + ' ').includes(' ' + w + ' ');
  // a search word: its own word and the other words it stands for, each a list of words that must all fit
  const termFits = (text, x, loose) => (x.whole ? x.self.every(w=>wholeW(text, w)) : x.self.every(w=>fitsW(text, w, loose))) || x.alts.some(a=>a.every(w=>fitsW(text, w, loose)));

  function open(d, words, opt) {
    const W = words || {}, pic = typeof opt?.pic === 'function' ? opt.pic : (v, t) => !!(v.pic || t.pic), tiles = Array.isArray(d?.tiles) ? d.tiles : [];
    const map = new Map(), pos = new Map(), key = new Map();
    tiles.forEach((t, i)=>{ pos.set(t, i); for (const v of t.v) map.set(v.id, {t, v}); key.set(t, [t.v.every(v=>v.why) ? 1 : 0, t.v.some(v=>pic(v, t)) ? 0 : 1]); });
    // 2026-12-11 (the owner: "it should only be clickable and stay in its place!"): the order is fixed once per answer, never
    // by what is on: styles that can be saved, then those with a picture, then by name
    const order = [...tiles].sort((a, b)=>{ const x = key.get(a), y = key.get(b); return x[0] - y[0] || x[1] - y[1] || a.name.localeCompare(b.name); });
    const rank = new Map(order.map((t, i)=>[t, i])), P = new Map(tiles.map(t=>[t, place(t)]));
    const cos = tiles.some(t=>t.v.some(v=>v.allow)), syn = Array.isArray(W.extra) && W.extra.length ? synTable(W.extra) : SYN0;
    const catN = id => (d?.cats || []).find(c=>c.id === id)?.n, subN = (c, s) => d?.subs?.[c]?.find(x=>x.id === s)?.n;
    // the mission, outfit and people words of each colour: a story look's mission ("Bird in the Hand"), a game outfit's name
    // before its pieces ("Police · cap vest jeans" -> police). Presets and the player's own outfits only describe their pieces
    const lw = new Map();
    for (const l of Array.isArray(d?.looks) ? d.looks : []) {
      if (!LOOK_KINDS.has(l?.kind)) continue;
      const s = norm(l.kind === 'story' ? l.group || String(l.name || '').split(',')[0] : String(l.name || '').split(/[·,]/)[0]); if (!s) continue;
      for (const k of l.kits || []) { const w = lw.get(k[0]) || new Set(); for (const x of s.split(' ')) if (!/^\d+$/.test(x)) w.add(x); lw.set(k[0], w); }
    }
    const HAY = new Map();
    // what a style is found by: its name, kind and category in English and in the page's language, what its model is, who
    // wears it (today's words: t0, v0); then its page category, collections, colour family and missions (T, V)
    function hay(t) {
      let H = HAY.get(t); if (H) return H;
      const p = P.get(t), base = norm([t.name, catN(t.cat), subN(t.cat, t.sub), W.cat?.[t.cat] || catN(t.cat) || t.cat, t.sub === 'more' ? '' : W.sub?.[t.sub] || t.sub, ...(t.words || []), ...(t.find || []), ...(t.by || [])].join(' '));
      const more = norm([p.cat !== t.cat ? W.cat?.[p.cat] || '' : '', p.cat, t.sub === 'more' ? '' : t.sub, ...(Array.isArray(t.col) ? t.col.flatMap(c=>[c, W.col?.[c] || '']) : [])].join(' '));
      H = {t0:' ' + base, T:` ${base} ${more}`, name:' ' + norm(t.name), v0:new Map(), V:new Map(), c:new Map(), own:new Map()};
      for (const v of t.v) {
        const c = norm(`${v.id} ${v.tone || ''} ${(String(v.tone || '').toLowerCase().match(/[a-z]+/g) || []).map(w=>TONE_WORDS[w] || '').join(' ')}`), f = family(v);
        const fw = norm(`${f && f !== 'multi' ? `${f} ${TONE_WORDS[f] || ''}` : f} ${f && W.fam?.[f] || ''}`), l = lw.get(v.id);
        H.v0.set(v.id, ' ' + c); H.c.set(v.id, ` ${c} ${fw}`); H.V.set(v.id, ` ${c} ${fw} ${l ? [...l].join(' ') : ''}`);
        if (v.name) H.own.set(v.id, ' ' + norm(v.name));
      }
      HAY.set(t, H); return H;
    }
    let vocab = null;   // every word of the index, for words with an ending and typing mistakes
    const words_ = () => { if (vocab) return vocab; const s = new Set(); for (const t of order) { const H = hay(t); for (const x of [H.T, ...H.V.values(), ...H.own.values()]) for (const w of x.split(' ')) if (w) s.add(w); } return vocab = [...s]; };
    const known = w => CJK.test(w) || /[^\x00-\x7f]/.test(w) ? words_().some(x=>x.includes(w)) : words_().some(x=>x.startsWith(w));
    // the words of a search: today's words, then phrases and other words (plain: today's rules only, for the test)
    function terms(q, plain) {
      let raw = norm(q).split(' ').filter(Boolean).map(w=>w.replace(/^0x(?=[0-9a-f]{4,8}$)/, ''));
      const lit = raw;
      if (plain) return {lit, list:raw.map(w=>({w, self:[w], alts:[], whole:false}))};
      raw = raw.flatMap(w=>CJK.test(w) && !syn.map.has(w) && !known(w) ? segment(w) : [w]);
      const list = [];
      for (let i = 0; i < raw.length;) {
        let n = Math.min(3, raw.length - i);
        for (; n > 1; n--) if (syn.map.has(raw.slice(i, i + n).join(' '))) break;
        const w = raw.slice(i, i + n).join(' '), self = raw.slice(i, i + n); i += n;
        let alts = syn.map.get(w) || [];
        const whole = alts.length > 0 && n === 1;
        if (!alts.length && n === 1 && !/^[0-9a-f]{4,8}$/.test(w) && !known(w)) {   // an ending: the word without it, and its other words
          const s = stem(w), k = syn.map.has(s) ? s : syn.stems.get(s);
          alts = [...(s !== w ? [[s]] : []), ...(k ? syn.map.get(k) : [])];
        }
        list.push({w, self, alts, whole});
      }
      return {lit, list};
    }
    // typing mistakes, the last and loosest pass: a word of five letters or more may be one letter off a word of the index
    // (never a code: no digits, never 8 hex letters)
    function typos(T) {
      let any = false;
      const list = T.list.map(x=>{
        if (x.self.length !== 1 || x.w.length < 5 || /\d/.test(x.w) || /^[0-9a-f]{8}$/.test(x.w) || /[^\x00-\x7f]/.test(x.w)) return x;
        const fix = words_().filter(y=>y.length >= 4 && near(x.w, y)); if (!fix.length) return x;
        any = true; return {...x, alts:[...x.alts, ...fix.map(y=>[y])], typo:fix};
      });
      return any ? {lit:T.lit, list} : null;
    }
    // one style against the words: null, or the colours that fit (of), how many words each fits (hit) and the best one
    function match(t, L, loose, vs, plain) {
      const H = hay(t), T = plain ? H.t0 : H.T, VV = plain ? H.v0 : H.V;
      if (!L.length) return {of:vs, hit:new Map()};
      const hits = x => L.filter(w=>termFits(VV.get(x.id), w, loose) || (H.own.has(x.id) && !termFits(T, w, loose) && termFits(H.own.get(x.id), w, loose)));
      const rest = L.filter(w=>!termFits(T, w, loose)), hit = new Map();
      // a word that stands for two ("lederjacke": leather jacket) may find one in the style and one in the colour ("Biker Jacket",
      // "Black Distressed Leather"), as the two typed words do
      const split = (x, w) => w.alts.some(a=>a.length > 1) && termFits(T + VV.get(x.id), w, loose);
      const of = rest.length ? vs.filter(x=>{ const h = hits(x); for (const w of rest) if (!h.includes(w) && split(x, w)) h.push(w); hit.set(x, h); return rest.every(w=>h.includes(w)); }) : vs;
      if (!of.length) return null;
      for (const x of of) if (!hit.has(x)) hit.set(x, hits(x));
      return {of, hit};
    }
    const can = v => !v.why || !!v.allow;   // can be saved: no reason against it, or a costume colour the place may allow
    const cache = new Map();
    function query(o) {
      o = o || {};
      const plain = !!o.plain, costume = !!o.costume && cos, owned = !!o.owned, every = o.every !== false, fav = o.fav instanceof Set ? o.fav : null;
      const cat = CATS.includes(o.cat) ? o.cat : 'all', sub = cat === 'all' || cat === 'npc' || cat === 'looks' ? '' : String(o.sub || ''), col = String(o.col || ''), fam = String(o.fam || '');
      const k = JSON.stringify([String(o.q || ''), cat, sub, col, fam, owned, costume, every, fav ? [...fav].sort().join(' ') : null, plain]);
      if (cache.has(k)) return cache.get(k);
      const T0 = terms(o.q, plain);
      // the styles that pass the filters (not the colour family or collection: their chips count without them)
      const pool = order.filter(t=>(!owned || t.v.some(v=>v.owned)) && (!costume || t.v.some(v=>v.allow)) && (!fav || fav.has(t.k) || t.v.some(v=>fav.has(v.id))));
      const colours = t => { let vs = costume ? t.v.filter(v=>v.allow) : t.v; if (!plain && owned) vs = vs.filter(v=>v.owned); return vs; };
      const run = (T, loose) => { const out = []; for (const t of pool) {
        const vs = colours(t), ok = every ? vs : vs.filter(can); if (!vs.length) continue;
        const m = match(t, T.list, loose, ok.length ? ok : vs, plain);
        if (m) out.push({t, m, hid:!ok.length}); } return out; };
      let T = T0, recs = run(T, false), pass = 'strict';
      if (!recs.length && T.list.length) { recs = run(T, true); pass = 'loose'; }
      if (!recs.length && T.list.length && !plain) { const T2 = typos(T0); if (T2) { T = T2; recs = run(T, false); pass = 'typo'; } }
      const L = T.list, scope = r => cat === 'all' || (cat === 'npc' ? !!r.t.npc : cat !== 'looks' && P.get(r.t).cat === cat);
      // the colour a card shows: of those that fit the words (and the family asked for), the one that fits most words
      // (new, not plain: of two that fit as many words, one plain colour before a pattern, a named mission colour before others)
      const nice = v => plain ? 0 : (family(v) === 'multi' ? 0 : 2) + (v.name ? 1 : 0);
      const best = (r, f) => { const of = f ? r.m.of.filter(v=>family(v) === f) : r.m.of; if (!of.length) return null;
        const n = x => r.m.hit.get(x)?.length || 0, v = of.reduce((a, b)=>n(b) > n(a) || (n(b) === n(a) && n(b) && nice(b) > nice(a)) ? b : a); return {v, n:n(v)}; };
      const inFam = r => !fam || r.m.of.some(v=>family(v) === fam), inCol = r => !col || (Array.isArray(r.t.col) && r.t.col.includes(col));
      const shown = recs.filter(r=>!r.hid), count = {all:shown.length};
      for (const r of shown) { const c = P.get(r.t).cat; count[c] = (count[c] || 0) + 1; if (r.t.npc) count.npc = (count.npc || 0) + 1; }
      const here = shown.filter(r=>scope(r) && (!sub || P.get(r.t).sub === sub));
      let list = here.filter(r=>inFam(r) && inCol(r));
      const tone = new Map(), why = new Map();
      for (const r of list) { const b = best(r, fam); if (b && (b.n || fam)) tone.set(r.t, b.v.id); why.set(r, b); }
      // the best matches first: a colour named by all the words ("Black gloves" of the mission), then styles whose name and
      // colour have every word, the typed word before another word for it ("swat": SWAT vest before Tactical boots), a plain
      // colour before a pattern; words found only in the kind, the mission or who wears it come last
      if (L.length && !plain) {
        const sc = new Map(list.map(r=>{ const H = hay(r.t), v = why.get(r)?.v, c = v ? H.c.get(v.id) : '', ow = v && H.own.get(v.id) || '';
          const texts = [H.name, c, ow].filter(Boolean), self = x => ({...x, alts:[]}), on = x => texts.some(s=>termFits(s, x, false));
          const weak = L.filter(x=>!on(x)).length, other = L.filter(x=>on(x) && !texts.some(s=>termFits(s, self(x), false))).length;
          const named = ow && L.every(w=>termFits(ow, w, false) || termFits(H.name, w, false)) && L.some(w=>!termFits(H.T, w, false)) ? 0 : 1;
          const byColour = v && L.some(w=>!termFits(H.name, w, false) && termFits(c, w, false));
          return [r, named * 1000 + weak * 20 + other * 4 + (byColour && family(v) === 'multi' ? 2 : 0) + (byColour && !v.name ? 1 : 0)]; }));
        list = [...list].sort((a, b)=>sc.get(a) - sc.get(b) || rank.get(a.t) - rank.get(b.t));
      }
      // the chips: sub categories of the open category, families and collections, each counted with the other filters
      let subs = [];
      if (sub || (cat !== 'all' && cat !== 'npc' && cat !== 'looks')) {
        const ids = [], src = ENGINE_CATS_OF[cat] || [cat];
        for (const c of src) for (const s of d?.subs?.[c] || []) if (place({cat:c, sub:s.id}).cat === cat && !ids.includes(s.id)) ids.push(s.id);
        const all = new Set(order.filter(t=>P.get(t).cat === cat).map(t=>P.get(t).sub));
        const inCat = shown.filter(r=>scope(r) && inFam(r) && inCol(r));
        subs = [...ids, ...[...all].filter(s=>!ids.includes(s))].filter(s=>all.has(s)).map(id=>({id, n:inCat.filter(r=>P.get(r.t).sub === id).length}));
      }
      const fc = new Map();
      for (const r of here) if (inCol(r)) for (const f of new Set(r.m.of.map(family))) if (f) fc.set(f, (fc.get(f) || 0) + 1);
      const fams = FAMILIES.filter(f=>fc.has(f.id)).map(f=>({id:f.id, n:fc.get(f.id)}));
      const cc = new Map();
      for (const r of here) if (inFam(r) && Array.isArray(r.t.col)) for (const c of r.t.col) cc.set(c, (cc.get(c) || 0) + 1);
      const corder = [...(Array.isArray(d?.collections) ? d.collections.map(c=>c.id) : []), ...[...cc.keys()].sort()];
      const cols = [...new Set(corder)].filter(c=>cc.has(c)).map(id=>({id, n:cc.get(id)}));
      const hidden = every ? 0 : recs.filter(r=>r.hid && scope(r) && (!sub || P.get(r.t).sub === sub) && inFam(r) && inCol(r)).length;
      // whole looks: the game's outfits and the ready-made ones whose name (or mission) has every word
      const looks = (Array.isArray(d?.looks) ? d.looks : []).filter(l=>(l.kind === 'game' || l.kind === 'preset') && (!L.length || L.every(w=>termFits(' ' + norm(plain ? l.name : `${l.name} ${l.group || ''}`), w, true))));
      count.looks = looks.length;
      const cats = CATS.filter(c=>c === 'all' || (c === 'npc' ? order.some(t=>t.npc) : c === 'looks' ? (d?.looks || []).some(l=>l.kind === 'game' || l.kind === 'preset') : order.some(t=>P.get(t).cat === c)));
      // said: the words really searched, when another word stood for one the player typed (nvg -> night vision, glvoes -> gloves)
      let said = '';
      if (!plain && L.some(x=>x.alts.length)) {
        const top = list[0], H = top && hay(top.t), v = top && why.get(top)?.v, texts = H ? [H.T, v ? H.V.get(v.id) : '', v && H.own.get(v.id) || ''] : [];
        const own = x => (x.whole ? x.self.every(w=>texts.some(s=>wholeW(s, w))) : x.self.every(w=>texts.some(s=>fitsW(s, w, pass === 'loose'))));
        let changed = false;
        const ws = L.map(x=>{ if (!x.alts.length || !top || own(x)) return x.w; const a = x.alts.find(a=>a.every(w=>texts.some(s=>fitsW(s, w, pass === 'loose')))); if (!a || (a.length === 1 && a[0] === stem(x.w))) return x.w; changed = true; return a.join(' '); });
        if (changed) said = ws.join(' ');
      }
      const out = {words:T0.lit, list:list.map(r=>r.t), tone, count, subs, fams, cols, hidden, looks, cats, said, pass};
      if (cache.size >= 64) cache.delete(cache.keys().next().value);
      cache.set(k, out);
      return out;
    }
    return Object.freeze({d, words:W, map, pos, order, cos, place:t=>P.get(t) || place(t), hay, query, fit:d?.fit || null});
  }
  const ENGINE_CATS_OF = {};   // a page category -> the engine categories it comes from
  for (const [e, ps] of Object.entries(ENGINE_CATS)) for (const p of ps) (ENGINE_CATS_OF[p] ||= []).push(e);

  // ---- Surprise me (plan section 7) ---------------------------------------------------------------------------------------
  // From styles that can be saved (owned only when "Mine" is on): a base (top + bottoms, or a dress or one-piece) and shoes;
  // then with chance a jacket or a hoodie (never both), a hat, glasses, one or two pieces of jewellery. One colour family
  // leads (2-3 pieces), the rest is neutral. Never masks, armour, gear, costume or story pieces, two pieces at one wardrobe
  // slot, a pair the game never wears (d.fit.never), or two collections (no police shirt with beach shorts). lock: ids that
  // stay as keep has them. rand: a function like Math.random, so a test can repeat a result
  const NEUTRAL = new Set(['black', 'white', 'grey', 'beige']), NEUTRAL_WORDS = /\b(navy|denim|indigo|charcoal|khaki|midnight)\b/i;
  const THEMED = new Set(['police', 'heist', 'beach', 'biker', 'gym', 'formal', 'medical', 'western', 'winter', 'work']);
  const UNIFORM = new Set(['police', 'medical']);   // the plan: never uniforms (a police duty shirt is a uniform, its name does not say so)
  // collections by name where the answer has none yet (an older engine): only the ones that must not be mixed
  const THEME_RX = [['police', /\b(police|sheriff|swat|officer|cop)\b/], ['beach', /\b(bikini|swim|swimsuit|board ?shorts|flip|slides|beach)\b/], ['medical', /\b(scrubs|doctor|nurse|medical|hazmat)\b/],
    ['western', /\b(cowboy|western|rodeo)\b/], ['work', /\b(hi ?vis|work|construction|overall|coverall|boiler)\b/], ['heist', /\b(heist|balaclava|tactical)\b/], ['formal', /\b(tuxedo|suit|blazer|gown)\b/]];
  // a colour word (navy, khaki ...) makes a plain colour neutral, never a pattern or two colours ("Red & Navy", "Navy & Green Tiger Camo")
  const neutral = v => { const f = family(v); return NEUTRAL.has(f) || (f !== 'multi' && NEUTRAL_WORDS.test(String(v.tone || ''))); };
  function role(t, p) {
    const n = norm(t.name);
    if (/\b(mask|helmet|armou?r|goggles|vision|headset|vr|uniform|costume|mascot|hazmat)\b/.test(n)) return '';
    if (p.cat === 'full') return 'one';
    if (p.cat === 'jackets') return p.sub === 'jackets' ? 'layer' : '';
    if (p.cat === 'tops') return p.sub === 'hoodies' ? 'layer' : ['tshirts', 'tanks', 'shirts', 'crop', 'sweat', 'base'].includes(p.sub) ? 'top' : '';
    if (p.cat === 'bottoms') return ['jeans', 'shorts', 'skirts', 'trousers'].includes(p.sub) ? 'bottom' : '';
    if (p.cat === 'shoes') return ['sneakers', 'boots', 'sandals', 'shoes'].includes(p.sub) ? 'shoes' : '';
    if (p.cat === 'hats') return p.sub === 'hats' ? 'hat' : '';
    if (p.cat === 'glasses') return 'glasses';
    if (p.cat === 'jewellery') return ['neck', 'ears', 'wrist', 'more'].includes(p.sub) ? 'jewel' : '';
    return '';
  }
  const themes = t => { const c = Array.isArray(t.col) ? t.col.filter(x=>THEMED.has(x)) : null; if (c) return c; const n = norm([t.name, ...(t.find || [])].join(' ')); return THEME_RX.filter(([, rx])=>rx.test(n)).map(([id])=>id); };
  // the styles a surprise may use, once per catalog (a tap on "Surprise me" then costs a few milliseconds)
  const POOLS = new WeakMap();
  function pools(C) {
    if (POOLS.has(C)) return POOLS.get(C);
    const out = [];
    for (const t of C?.order || []) {
      const p = C.place(t), r = role(t, p); if (!r || t.npc) continue;
      const th = themes(t); if (th.some(x=>UNIFORM.has(x))) continue;
      const vs = t.v.filter(v=>!v.why && !v.allow && !v.story && !v.trial && !v.watch && v.state && family(v));
      if (vs.length) out.push({t, r, vs, sub:p.sub, th});
    }
    if (C && typeof C === 'object') POOLS.set(C, out);
    return out;
  }
  function surprise(C, opt) {
    opt = opt || {};
    const rand = typeof opt.rand === 'function' ? opt.rand : Math.random, R = n => Math.min(n - 1, Math.floor(rand() * n)), pickOne = a => a[R(a.length)];
    const keep = new Map((Array.isArray(opt.keep) ? opt.keep : []).filter(k=>Array.isArray(k)).map(k=>[k[0], k[1]]));
    const lock = [...new Set(Array.isArray(opt.lock) || opt.lock instanceof Set ? opt.lock : [])], never = new Set(opt.never ? [...opt.never] : []);
    const pairs = (C?.fit?.never || []).filter(x=>x && x.a && x.b), clash = (a, b) => a && b && pairs.some(x=>(x.a === a && x.b === b) || (x.a === b && x.b === a));
    const d = C?.d || {}, slotOf = id => C.map.get(id)?.t.slot || d.pieces?.[id]?.slot || null;
    // the pool: per role, the styles and their colours that may go in
    const pool = {};
    for (const x of pools(C)) {
      if (never.has(x.t.k)) continue;
      const vs = x.vs.filter(v=>!never.has(v.id) && (!opt.owned || v.owned));
      if (vs.length) (pool[x.r] ||= []).push({...x, vs});
    }
    const base = () => { const out = [], slots = new Set(), roles = {}; let theme = null;
      for (const id of lock) { const x = C.map.get(id), st = keep.has(id) ? keep.get(id) : x?.v.state; if (!st) continue;
        out.push([id, st]); const s = slotOf(id); if (s) slots.add(s);
        if (x) { const r = role(x.t, C.place(x.t)) || C.place(x.t).cat; roles[r] = (roles[r] || 0) + 1; const th = themes(x.t); if (th.length) theme = theme ? theme.filter(y=>th.includes(y)) : th; } }
      return {out, slots, roles, theme}; };
    for (let attempt = 0; attempt < 24; attempt++) {
      const B = base(), lockFam = lock.map(id=>C.map.get(id)).filter(x=>x && role(x.t, C.place(x.t)) !== 'jewel' && family(x.v) && !neutral(x.v)).map(x=>family(x.v));
      const plan = [];
      const hasBase = B.roles.one || B.roles.top || B.roles.bottom;
      if (B.roles.one) {} else if (B.roles.top || B.roles.bottom) { if (!B.roles.top) plan.push('top'); if (!B.roles.bottom) plan.push('bottom'); }
      else if (pool.one && (!pool.top || !pool.bottom || rand() < 0.3)) plan.push('one'); else plan.push('top', 'bottom');
      if (!hasBase && !plan.length) continue;
      if (!B.roles.shoes) plan.push('shoes');
      if (!B.roles.layer && rand() < 0.5) plan.push('layer');
      if (!B.roles.hat && rand() < 0.4) plan.push('hat');
      if (!B.roles.glasses && rand() < 0.35) plan.push('glasses');
      const jw = Math.max(0, (rand() < 0.6 ? 1 + R(2) : 0) - (B.roles.jewel || 0)); for (let i = 0; i < jw; i++) plan.push('jewel');
      // the lead family: the one a locked piece has, else one at least two roles of the plan can wear
      const ruled = plan.filter(r=>r !== 'jewel');
      let F = lockFam[0] || '';
      if (!F) { const c = new Map(); for (const r of new Set(ruled)) for (const f of new Set((pool[r] || []).flatMap(x=>x.vs.map(family)))) if (f && !NEUTRAL.has(f)) c.set(f, (c.get(f) || 0) + 1);
        const ok = [...c].filter(([, n])=>n >= 2).map(([f])=>f); F = ok.length && rand() < 0.9 ? pickOne(ok) : ''; }
      const have = lockFam.filter(f=>f === F).length, want = F ? Math.max(0, 2 + R(2) - have) : 0;
      const lead = new Set(), turn = [...ruled.keys()];
      for (let i = turn.length - 1; i > 0; i--) { const j = R(i + 1); [turn[i], turn[j]] = [turn[j], turn[i]]; }
      for (const i of turn) if (lead.size < want && (pool[ruled[i]] || []).some(x=>x.vs.some(v=>family(v) === F))) lead.add(i);
      if (F && have + lead.size < 2) continue;
      let ok = true, ri = 0; const out = B.out, slots = B.slots, used = new Set(out.map(k=>k[0])); let theme = B.theme;
      const subs = new Set();
      for (const r of plan) {
        const isLead = r !== 'jewel' && lead.has(ri), mustNeutral = r !== 'jewel' && !isLead; if (r !== 'jewel') ri++;
        const fitV = v => isLead ? family(v) === F && !NEUTRAL_WORDS.test(String(v.tone || '')) : mustNeutral ? neutral(v) : true;
        const cands = (pool[r] || []).filter(x=>{ const s = x.t.slot; if (s && (slots.has(s) || [...slots].some(y=>clash(s, y)))) return false;
          if (r === 'jewel' && subs.has(x.sub)) return false;
          if (x.th.length && theme && !x.th.some(y=>theme.includes(y))) return false;
          return x.vs.some(v=>fitV(v) && !used.has(v.id)); });
        if (!cands.length) { if (r === 'top' || r === 'bottom' || r === 'one' || r === 'shoes' || isLead) { ok = false; break; } continue; }
        const x = pickOne(cands), v = pickOne(x.vs.filter(v=>fitV(v) && !used.has(v.id)));
        out.push([v.id, v.state]); used.add(v.id); if (x.t.slot) slots.add(x.t.slot); if (r === 'jewel') subs.add(x.sub);
        if (x.th.length) theme = theme ? theme.filter(y=>x.th.includes(y)) : x.th;
      }
      if (ok) return out;
    }
    return base().out;   // nothing fits (an empty or tiny wardrobe): only what stays
  }

  window.OutfitCatalog = Object.freeze({CATS:Object.freeze(CATS), ENGINE_CATS:Object.freeze(ENGINE_CATS), FAMILIES, place, family, colour, norm, open, surprise});
})();
