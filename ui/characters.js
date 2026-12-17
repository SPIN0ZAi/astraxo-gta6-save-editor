'use strict';
// 2026-12-11 Characters (Trial, the owner's build only; he: "we need a category only for [NPC] to switch, like Mandy to
// switch it to Lucia or whatever, all his characters"). One category, two parts, On Lucia and On Jason: a card for each look
// (engine/characters.py), one pick for each character, "With their clothes", and the way back to the own look.
// app.js asks for this file only when the engine sends the looks (state.characters), gives its helpers (ctx), draws pane()
// in the category and sends change(n) with the row's 0 -> 1 change in /api/patch:
//   {src: 'characters', inv, idx: 0, value: 0, newValue: 1, now, look: an id | 'own', clothes: true | false}
// A card says only what is known of its look ('seen' from the engine). Its picture is a file of this build (pic from the
// engine); without one it shows the first letters on a tile, and a file that does not load never shows a broken picture
// (app.js PIC_SEEN). What the words say about the kept copy comes from state.characters.kept ('here': this save slot's own
// copy, 'same': the save has that very look on now); the copy stays in the engine.
// 2026-12-14 (the owner: "Yes, add them"): Save Garage's other looks too, 482 for Lucia and 764 for Jason. A long list
// gets a search, four filters and "Show more" (STEP cards at a time, the best known first); the look that is on and the one
// picked are always drawn. Clothes that nobody has seen work ('try') go on only with the second switch, off at first.
// 2026-12-15 (1.2.6, Trial; the owner: "Make it better then him and more advanced!"): a Body part under the looks, Save Garage's
// Body sliders by NotHGM (credit on the page): the game's 35 body controls, body presets of looks known to show, Reset body,
// Undo per slider and for all, Before -> after, his body codes (SGBODY1-), and notes where a look and the sliders meet.
// 2026-12-16 (the owner: "adding aliens, swapping them with characters like Lucia or Jason"): the alien and other monsters, with
// a filter. One with a body of its own ('ownBody') keeps the player's clothes; a switch of its own, off at first, takes them off
// (nobody has tried that). With a look there are the steps in the game: two loads before a save, because the game took faces
// off that were saved after the first one. 'fell': the look that the game took off, with a button to put it on again.
(() => {
  const COPY = {
    en: {name: 'Characters', hint: 'Be Mandy, Vicki and more', intro: 'Lucia or Jason gets the look of another character: face, hair, body and clothes. One pick each, and a way back. Hair and beard get the nearest colour the barber has.',
      warn: 'New: keep a backup of your save.', warnText: 'Only the look changes. The voice and the story stay Lucia’s and Jason’s. In the game, load the save as Jason first, then switch to Lucia. If the look does not show, do not save: load the save once more.',
      on: 'On {who}', nowOwn: 'Now: {who}’s own look', nowLook: 'Now: {name}', nowDressed: 'Now: {name}, with their clothes', nowMixed: 'Now: parts of another look', clothes: 'With their clothes',
      ps5: 'Works on your PS5', saves: 'Seen working in players’ saves', never: 'Never tried', bare: 'Not tried without their clothes', face: 'only face and hair', onNow: 'On now', dress: 'Add the clothes', undress: 'Take the clothes off',
      back: 'Back to {who}', backCopy: '{who}’s own look was kept on this PC on {date}. It comes back exactly, clothes too.', backOther: '{who} gets the face, hair and body kept on this PC from {slot}, {date}, and keeps the clothes worn now.',
      backStart: '{who}’s own look is not kept on this PC. {who} gets the look the game starts with and keeps the clothes worn now.', noTattoos: 'Tattoos of {who} do not come back either.', loadIt: '{name}: in the game, open Load Game and pick this save by hand. After a normal start {who} may show instead.', kept: '{who}’s own look was kept on this PC on {date}. This save has it now.',
      layout: 'This save keeps the look of {who} in a way this page does not know, so no look can be picked here.',
      picksOut: 'Your saved outfits and “Wear it now” picks for {who} are out of this edit: they cannot go with a look. They come back when you take the look off again.',
      offSave: '{who} has the look of {name} in this save.', offPick: 'The look of {name} is picked for {who} in this edit.', offBack: '“Back to {who}” is picked in this edit.',
      offTail: 'Saved outfits and “Wear it now” do not go with a look, so they are off for {who} here. The other outfit tabs and the clothes still work.', offMixed: 'another character',
      ownFirst: 'To wear saved outfits again, put {who}’s own look back first: “Back to {who}”.',
      again: 'Put it on again', againText: 'The look of {name} is not written here the way this version does it. If it does not show in the game, pick it once more.', tries: 'Also clothes nobody has tried', tryMark: 'Clothes never tried', whole: 'comes with clothes',
      players: 'Players saw it work', one: 'One player saw it work', part: 'Works for some, with faults', fAll: 'All', fSeen: 'Seen working', fStory: 'Story people', fPeople: 'Street people', search: 'Search a name', found: '{n} looks', none: 'No look with that name here.', more: 'Show {n} more',
      newLook: 'new look', ownLook: 'own look', dressed: 'with their clothes', undressed: 'without their clothes',
      // 2026-12-16 the monsters, the steps in the game, a look that the game took off
      fMonsters: 'Monsters', ownBody: 'its own body', inClothes: 'in {who}’s clothes', nowBody: 'Now: {name}, its own body', nowFell: 'Now: {who}’s start face',
      bodyText: '{name} has a body of its own and keeps the clothes {who} wears now.', bodyShow: 'Take the clothes off: show its own body', bodyWarn: 'Nobody has tried this yet. The game may put a top and shorts on.', bodyOff: 'Show its own body', bodyOn: 'Put {who}’s clothes on',
      stTitle: 'Then in the game', st1: 'Open Load Game and pick this save by hand.', st2: 'Do you still see {who}? Do not save. Load the same save once more.', st3: 'Do you see {name}? Then save the game by hand.', fellText: 'The game took {name} off again and gave {who} a start face.',
      putAgain: 'Put {name} on again'},
    zh: {name: '角色', hint: '变成 Mandy、Vicki 等角色', intro: '让 Lucia 或 Jason 换上其他角色的外观：脸、头发、身体和衣服。每人选一个，也可以变回来。头发和胡子会用理发店里最接近的颜色。',
      warn: '新功能：请保留存档备份。', warnText: '只有外观会变，声音和剧情仍是 Lucia 和 Jason 的。在游戏里先以 Jason 载入存档，再切换到 Lucia。如果外观没有出现，先不要保存，请再载入一次存档。',
      on: '{who} 的外观', nowOwn: '现在：{who} 自己的外观', nowLook: '现在：{name}', nowDressed: '现在：{name}，带衣服', nowMixed: '现在：混有其他外观', clothes: '带上角色的衣服',
      ps5: '在你的 PS5 上有效', saves: '在玩家的存档中有效', never: '从未试过', bare: '不带衣服没有试过', face: '只有脸和头发', onNow: '现在使用', dress: '加上衣服', undress: '去掉衣服',
      back: '变回 {who}', backCopy: '{who} 自己的外观已于 {date} 保存在这台电脑上，会原样恢复，衣服也一样。', backOther: '{who} 会恢复这台电脑上从 {slot}（{date}）保存的脸、头发和身体，并保留现在穿的衣服。',
      backStart: '这台电脑上没有保存 {who} 自己的外观。{who} 会得到游戏开始时的外观，并保留现在穿的衣服。', noTattoos: '{who} 的纹身也不会回来。', loadIt: '{name}：请在游戏里打开“载入游戏”，手动选择这个存档。正常启动后可能显示的仍是 {who}。', kept: '{who} 自己的外观已于 {date} 保存在这台电脑上。这个存档现在用的就是它。',
      layout: '这个存档保存 {who} 外观的方式是本页不认识的，所以这里不能选外观。',
      picksOut: '你为 {who} 选的保存套装和“现在穿上”已从这次编辑中取出：它们不能和外观一起使用。取消外观后会回来。',
      offSave: '这个存档里 {who} 用的是 {name} 的外观。', offPick: '这次编辑为 {who} 选了 {name} 的外观。', offBack: '这次编辑选了“变回 {who}”。',
      offTail: '保存的套装和“现在穿上”不能和外观一起使用，所以在这里对 {who} 关闭。其他套装标签和衣服仍可使用。', offMixed: '其他角色',
      ownFirst: '要再次穿上保存的套装，请先变回 {who} 自己的外观：“变回 {who}”。',
      again: '重新换上', againText: '{name} 的外观在这个存档里不是按本版本的方式写入的。如果游戏里没有显示，请再选一次。', tries: '也带上没人试过的衣服', tryMark: '衣服从未试过', whole: '自带衣服',
      players: '玩家确认有效', one: '一位玩家确认有效', part: '对部分玩家有效，有问题', fAll: '全部', fSeen: '确认有效', fStory: '剧情人物', fPeople: '街头路人', search: '搜索名字', found: '{n} 个外观', none: '这里没有这个名字的外观。', more: '再显示 {n} 个',
      newLook: '新外观', ownLook: '自己的外观', dressed: '带衣服', undressed: '不带衣服',
      fMonsters: '怪物', ownBody: '自己的身体', inClothes: '穿着 {who} 的衣服', nowBody: '现在：{name}，自己的身体', nowFell: '现在：{who} 的初始脸',
      bodyText: '{name} 有自己的身体，会穿着 {who} 现在的衣服。', bodyShow: '脱掉衣服，显示自己的身体', bodyWarn: '还没有人试过。游戏可能会给它穿上上衣和短裤。', bodyOff: '显示自己的身体', bodyOn: '穿上 {who} 的衣服',
      stTitle: '然后在游戏里', st1: '打开“载入游戏”，手动选择这个存档。', st2: '看到的还是 {who}？不要保存，再载入一次同一个存档。', st3: '看到 {name} 了？现在手动保存游戏。', fellText: '游戏又去掉了 {name} 的外观，并给了 {who} 一张初始脸。',
      putAgain: '重新换上 {name}'},
    'zh-TW': {name: '角色', hint: '變成 Mandy、Vicki 等角色', intro: '讓 Lucia 或 Jason 換上其他角色的外觀：臉、頭髮、身體和衣服。每人選一個，也可以變回來。頭髮和鬍子會用理髮店裡最接近的顏色。',
      warn: '新功能：請保留存檔備份。', warnText: '只有外觀會變，聲音和劇情仍是 Lucia 和 Jason 的。在遊戲裡先以 Jason 載入存檔，再切換到 Lucia。如果外觀沒有出現，先不要儲存，請再載入一次存檔。',
      on: '{who} 的外觀', nowOwn: '現在：{who} 自己的外觀', nowLook: '現在：{name}', nowDressed: '現在：{name}，帶衣服', nowMixed: '現在：混有其他外觀', clothes: '帶上角色的衣服',
      ps5: '在你的 PS5 上有效', saves: '在玩家的存檔中有效', never: '從未試過', bare: '不帶衣服沒有試過', face: '只有臉和頭髮', onNow: '現在使用', dress: '加上衣服', undress: '去掉衣服',
      back: '變回 {who}', backCopy: '{who} 自己的外觀已於 {date} 儲存在這台電腦上，會原樣恢復，衣服也一樣。', backOther: '{who} 會恢復這台電腦上從 {slot}（{date}）儲存的臉、頭髮和身體，並保留現在穿的衣服。',
      backStart: '這台電腦上沒有儲存 {who} 自己的外觀。{who} 會得到遊戲開始時的外觀，並保留現在穿的衣服。', noTattoos: '{who} 的紋身也不會回來。', loadIt: '{name}：請在遊戲裡打開「載入遊戲」，手動選擇這個存檔。正常啟動後可能顯示的仍是 {who}。', kept: '{who} 自己的外觀已於 {date} 儲存在這台電腦上。這個存檔現在用的就是它。',
      layout: '這個存檔保存 {who} 外觀的方式是本頁不認識的，所以這裡不能選外觀。',
      picksOut: '你為 {who} 選的儲存套裝和「現在穿上」已從這次編輯中取出：它們不能和外觀一起使用。取消外觀後會回來。',
      offSave: '這個存檔裡 {who} 用的是 {name} 的外觀。', offPick: '這次編輯為 {who} 選了 {name} 的外觀。', offBack: '這次編輯選了「變回 {who}」。',
      offTail: '儲存的套裝和「現在穿上」不能和外觀一起使用，所以在這裡對 {who} 關閉。其他套裝標籤和衣服仍可使用。', offMixed: '其他角色',
      ownFirst: '要再次穿上儲存的套裝，請先變回 {who} 自己的外觀：「變回 {who}」。',
      again: '重新換上', againText: '{name} 的外觀在這個存檔裡不是按本版本的方式寫入的。如果遊戲裡沒有顯示，請再選一次。', tries: '也帶上沒人試過的衣服', tryMark: '衣服從未試過', whole: '自帶衣服',
      players: '玩家確認有效', one: '一位玩家確認有效', part: '對部分玩家有效，有問題', fAll: '全部', fSeen: '確認有效', fStory: '劇情人物', fPeople: '街頭路人', search: '搜尋名字', found: '{n} 個外觀', none: '這裡沒有這個名字的外觀。', more: '再顯示 {n} 個',
      newLook: '新外觀', ownLook: '自己的外觀', dressed: '帶衣服', undressed: '不帶衣服',
      fMonsters: '怪物', ownBody: '自己的身體', inClothes: '穿著 {who} 的衣服', nowBody: '現在：{name}，自己的身體', nowFell: '現在：{who} 的初始臉',
      bodyText: '{name} 有自己的身體，會穿著 {who} 現在的衣服。', bodyShow: '脫掉衣服，顯示自己的身體', bodyWarn: '還沒有人試過。遊戲可能會給它穿上上衣和短褲。', bodyOff: '顯示自己的身體', bodyOn: '穿上 {who} 的衣服',
      stTitle: '然後在遊戲裡', st1: '打開「載入遊戲」，手動選擇這個存檔。', st2: '看到的還是 {who}？不要儲存，再載入一次同一個存檔。', st3: '看到 {name} 了？現在手動儲存遊戲。', fellText: '遊戲又去掉了 {name} 的外觀，並給了 {who} 一張初始臉。',
      putAgain: '重新換上 {name}'},
    ja: {name: 'キャラクター', hint: 'Mandy や Vicki などになる', intro: 'Lucia または Jason を別のキャラクターの見た目にします。顔、髪、体、服が変わります。1 人に 1 つ選べて、元にも戻せます。髪とひげは、理髪店にある一番近い色になります。',
      warn: '新機能：セーブのバックアップを残してください。', warnText: '変わるのは見た目だけで、声とストーリーは Lucia と Jason のままです。ゲームでは先に Jason でセーブを読み込み、それから Lucia に切り替えてください。見た目が出ないときは、セーブせずに、もう一度読み込んでください。',
      on: '{who} の見た目', nowOwn: '今：{who} 本人の見た目', nowLook: '今：{name}', nowDressed: '今：{name}（服も）', nowMixed: '今：別の見た目が混ざっています', clothes: 'そのキャラクターの服も',
      ps5: 'あなたの PS5 で動作', saves: 'プレイヤーのセーブで動作', never: 'まだ試していません', bare: '服なしは試していません', face: '顔と髪だけ', onNow: '使用中', dress: '服も着る', undress: '服をやめる',
      back: '{who} に戻す', backCopy: '{who} 本人の見た目は {date} にこの PC に保存済みです。服も含めて、そのまま戻ります。', backOther: 'この PC に {slot}（{date}）から保存した {who} の顔、髪、体に戻ります。今着ている服はそのままです。',
      backStart: 'この PC に {who} 本人の見た目は保存されていません。{who} はゲーム開始時の見た目になり、今着ている服はそのままです。', noTattoos: '{who} のタトゥーも戻りません。', loadIt: '{name}：ゲームの「ゲームをロード」を開き、このセーブを手動で選んでください。普通に起動すると {who} のまま表示されることがあります。', kept: '{who} 本人の見た目は {date} にこの PC に保存済みです。このセーブは今その見た目です。',
      layout: 'このセーブは {who} の見た目をこのページが知らない形で保存しているため、ここでは選べません。',
      picksOut: '{who} に選んだ保存コーデと「今すぐ着る」は、見た目と一緒に使えないため、この編集から外しました。見た目をやめると戻ります。',
      offSave: 'このセーブの {who} は {name} の見た目です。', offPick: 'この編集で {who} に {name} の見た目を選んでいます。', offBack: 'この編集で「{who} に戻す」を選んでいます。',
      offTail: '保存コーデと「今すぐ着る」は見た目と一緒に使えないため、ここでは {who} には使えません。ほかのコーデのタブと服は使えます。', offMixed: '別のキャラクター',
      ownFirst: '保存コーデをまた着るには、先に {who} 自身の見た目に戻してください：「{who} に戻す」。',
      again: 'もう一度つける', againText: 'このセーブの {name} の見た目は、このバージョンの書き方と違います。ゲームに出ないときは、もう一度選んでください。', tries: '誰も試していない服も', tryMark: '服は未確認', whole: '服つき',
      players: 'プレイヤーが動作を確認', one: 'プレイヤー 1 人が動作を確認', part: '一部のプレイヤーで動作、問題あり', fAll: 'すべて', fSeen: '動作確認済み', fStory: 'ストーリーの人物', fPeople: '街の人', search: '名前で検索', found: '{n} 件', none: 'その名前の見た目はここにありません。', more: 'あと {n} 件を表示',
      newLook: '新しい見た目', ownLook: '本人の見た目', dressed: '服も', undressed: '服なし',
      fMonsters: 'モンスター', ownBody: '専用の体', inClothes: '{who} の服を着たまま', nowBody: '今：{name}（専用の体）', nowFell: '今：{who} の初期の顔',
      bodyText: '{name} には専用の体があります。{who} が今着ている服はそのままです。', bodyShow: '服を脱がせて、専用の体を見せる', bodyWarn: 'まだ誰も試していません。ゲームがトップスとショートパンツを着せることがあります。', bodyOff: '専用の体を見せる', bodyOn: '{who} の服を着せる',
      stTitle: 'このあとゲームで', st1: '「ゲームをロード」を開き、このセーブを手動で選びます。', st2: 'まだ {who} のままですか？セーブせずに、同じセーブをもう一度読み込んでください。', st3: '{name} になりましたか？ここで手動でセーブしてください。', fellText: 'ゲームが {name} の見た目を外し、{who} を初期の顔にしました。',
      putAgain: '{name} をもう一度つける'},
    ko: {name: '캐릭터', hint: 'Mandy, Vicki 등으로 변신', intro: 'Lucia나 Jason이 다른 캐릭터의 외형이 돼요. 얼굴, 머리, 몸, 옷이 바뀌어요. 한 명에 하나씩 고르고, 되돌릴 수도 있어요. 머리와 수염은 이발소에 있는 가장 가까운 색이 돼요.',
      warn: '새 기능: 세이브 백업을 남겨 두세요.', warnText: '외형만 바뀌고 목소리와 이야기는 Lucia와 Jason 그대로예요. 게임에서 먼저 Jason으로 세이브를 불러온 뒤 Lucia로 바꾸세요. 외형이 보이지 않으면 저장하지 말고 세이브를 한 번 더 불러오세요.',
      on: '{who}의 외형', nowOwn: '지금: {who} 본래 외형', nowLook: '지금: {name}', nowDressed: '지금: {name}, 옷 포함', nowMixed: '지금: 다른 외형이 섞여 있음', clothes: '그 캐릭터의 옷도',
      ps5: '내 PS5에서 작동함', saves: '플레이어 세이브에서 작동함', never: '아직 해 본 적 없음', bare: '옷 없이는 해 본 적 없음', face: '얼굴과 머리만', onNow: '사용 중', dress: '옷도 입기', undress: '옷 벗기',
      back: '{who}(으)로 돌아가기', backCopy: '{who} 본래 외형은 {date}에 이 PC에 저장했어요. 옷까지 그대로 돌아와요.', backOther: '이 PC에 {slot}({date})에서 저장한 {who}의 얼굴, 머리, 몸으로 돌아가요. 지금 입은 옷은 그대로예요.',
      backStart: '이 PC에 저장된 {who} 본래 외형이 없어요. {who}은(는) 게임을 시작할 때의 외형이 되고, 지금 입은 옷은 그대로예요.', noTattoos: '{who}의 문신도 돌아오지 않아요.', loadIt: '{name}: 게임에서 “게임 불러오기”를 열고 이 세이브를 직접 고르세요. 그냥 시작하면 {who}이(가) 보일 수 있어요.', kept: '{who} 본래 외형은 {date}에 이 PC에 저장했어요. 이 세이브는 지금 그 외형이에요.',
      layout: '이 세이브는 {who}의 외형을 이 페이지가 모르는 방식으로 저장하고 있어서 여기서는 고를 수 없어요.',
      picksOut: '{who}에게 고른 저장 코디와 “지금 입기”는 외형과 함께 쓸 수 없어서 이번 편집에서 뺐어요. 외형을 끄면 다시 돌아와요.',
      offSave: '이 세이브의 {who}은(는) {name}의 외형이에요.', offPick: '이번 편집에서 {who}에게 {name}의 외형을 골랐어요.', offBack: '이번 편집에서 “{who}(으)로 돌아가기”를 골랐어요.',
      offTail: '저장 코디와 “지금 입기”는 외형과 함께 쓸 수 없어서 여기서는 {who}에게 쓸 수 없어요. 다른 코디 탭과 옷은 쓸 수 있어요.', offMixed: '다른 캐릭터',
      ownFirst: '저장 코디를 다시 입으려면 먼저 {who} 자신의 외형으로 돌리세요: “{who}(으)로 돌아가기”.',
      again: '다시 입히기', againText: '이 세이브의 {name} 외형은 이 버전의 방식으로 쓰여 있지 않습니다. 게임에 안 나오면 한 번 더 고르세요.', tries: '아무도 해 보지 않은 옷도', tryMark: '옷은 해 본 적 없음', whole: '옷 포함',
      players: '플레이어들이 작동 확인', one: '플레이어 한 명이 작동 확인', part: '일부 플레이어에게 작동, 문제 있음', fAll: '전체', fSeen: '작동 확인됨', fStory: '스토리 인물', fPeople: '거리의 사람들', search: '이름 검색', found: '외형 {n}개', none: '그 이름의 외형이 여기에 없습니다.', more: '{n}개 더 보기',
      newLook: '새 외형', ownLook: '본래 외형', dressed: '옷 포함', undressed: '옷 없이',
      fMonsters: '몬스터', ownBody: '자기 몸', inClothes: '{who} 옷 그대로', nowBody: '지금: {name}, 자기 몸', nowFell: '지금: {who} 시작 얼굴',
      bodyText: '{name}은(는) 자기 몸이 있어요. {who}이(가) 지금 입은 옷은 그대로예요.', bodyShow: '옷을 벗기고 자기 몸 보이기', bodyWarn: '아직 아무도 해 보지 않았어요. 게임이 상의와 반바지를 입힐 수 있어요.', bodyOff: '자기 몸 보이기', bodyOn: '{who} 옷 입히기',
      stTitle: '그다음 게임에서', st1: '“게임 불러오기”를 열고 이 세이브를 직접 고르세요.', st2: '아직 {who}이(가) 보이나요? 저장하지 말고 같은 세이브를 한 번 더 불러오세요.', st3: '{name}이(가) 보이나요? 이제 게임을 직접 저장하세요.', fellText: '게임이 {name} 외형을 빼고 {who}에게 시작 얼굴을 줬어요.',
      putAgain: '{name} 다시 입히기'},
    es: {name: 'Personajes', hint: 'Sé Mandy, Vicki y más', intro: 'Lucia o Jason toma el aspecto de otro personaje: cara, pelo, cuerpo y ropa. Una elección para cada uno, y se puede volver atrás. El pelo y la barba llevan el color más parecido que tiene la barbería.',
      warn: 'Nuevo: guarda una copia de tu partida.', warnText: 'Solo cambia el aspecto. La voz y la historia siguen siendo de Lucia y Jason. En el juego, carga la partida primero como Jason y luego cambia a Lucia. Si el aspecto no aparece, no guardes: carga la partida otra vez.',
      on: 'En {who}', nowOwn: 'Ahora: el propio aspecto de {who}', nowLook: 'Ahora: {name}', nowDressed: 'Ahora: {name}, con su ropa', nowMixed: 'Ahora: partes de otro aspecto', clothes: 'Con su ropa',
      ps5: 'Funciona en tu PS5', saves: 'Visto funcionando en partidas de jugadores', never: 'Nunca probado', bare: 'No probado sin su ropa', face: 'solo cara y pelo', onNow: 'Puesto ahora', dress: 'Añadir la ropa', undress: 'Quitar la ropa',
      back: 'Volver a {who}', backCopy: 'El propio aspecto de {who} se guardó en este PC el {date}. Vuelve exactamente igual, con su ropa.', backOther: '{who} recupera la cara, el pelo y el cuerpo guardados en este PC de {slot}, {date}, y conserva la ropa que lleva.',
      backStart: 'El propio aspecto de {who} no está guardado en este PC. {who} recibe el aspecto con el que empieza el juego y conserva la ropa que lleva.', noTattoos: 'Los tatuajes de {who} tampoco vuelven.', loadIt: '{name}: en el juego, abre Cargar partida y elige esta partida a mano. Con un inicio normal puede verse a {who}.', kept: 'El propio aspecto de {who} se guardó en este PC el {date}. Esta partida lo tiene ahora.',
      layout: 'Esta partida guarda el aspecto de {who} de una forma que esta página no conoce, así que aquí no se puede elegir ninguno.',
      picksOut: 'Los conjuntos guardados y «Ponérselo ya» que elegiste para {who} salen de esta edición: no pueden ir con un aspecto. Vuelven cuando quites el aspecto.',
      offSave: '{who} tiene el aspecto de {name} en esta partida.', offPick: 'El aspecto de {name} está elegido para {who} en esta edición.', offBack: '«Volver a {who}» está elegido en esta edición.',
      offTail: 'Los conjuntos guardados y «Ponérselo ya» no van con un aspecto, así que aquí están desactivados para {who}. Las otras pestañas de conjuntos y la ropa siguen funcionando.', offMixed: 'otro personaje',
      ownFirst: 'Para volver a ponerte conjuntos guardados, primero devuelve a {who} su propio aspecto: «Volver a {who}».',
      again: 'Ponerlo otra vez', againText: 'El aspecto de {name} no está escrito aquí como lo hace esta versión. Si no se ve en el juego, elígelo otra vez.', tries: 'También ropa que nadie ha probado', tryMark: 'Ropa nunca probada', whole: 'viene con ropa',
      players: 'Jugadores lo vieron funcionar', one: 'Un jugador lo vio funcionar', part: 'Funciona a algunos, con fallos', fAll: 'Todos', fSeen: 'Visto funcionando', fStory: 'Gente de la historia', fPeople: 'Gente de la calle', search: 'Buscar un nombre', found: '{n} aspectos', none: 'Aquí no hay ningún aspecto con ese nombre.', more: 'Mostrar {n} más',
      newLook: 'aspecto nuevo', ownLook: 'su propio aspecto', dressed: 'con su ropa', undressed: 'sin su ropa',
      fMonsters: 'Monstruos', ownBody: 'con su propio cuerpo', inClothes: 'con la ropa de {who}', nowBody: 'Ahora: {name}, con su propio cuerpo', nowFell: 'Ahora: {who} con la cara del inicio',
      bodyText: '{name} tiene su propio cuerpo y conserva la ropa que lleva {who}.', bodyShow: 'Quitar la ropa: ver su propio cuerpo', bodyWarn: 'Nadie lo ha probado todavía. El juego puede ponerle una camiseta y pantalones cortos.', bodyOff: 'Ver su propio cuerpo', bodyOn: 'Poner la ropa de {who}',
      stTitle: 'Después, en el juego', st1: 'Abre Cargar partida y elige esta partida a mano.', st2: '¿Sigues viendo a {who}? No guardes. Carga la misma partida otra vez.', st3: '¿Ves a {name}? Ahora guarda la partida a mano.', fellText: 'El juego quitó el aspecto de {name} y le puso a {who} la cara del inicio.',
      putAgain: 'Poner a {name} otra vez'},
    'pt-BR': {name: 'Personagens', hint: 'Seja Mandy, Vicki e mais', intro: 'Lucia ou Jason fica com o visual de outro personagem: rosto, cabelo, corpo e roupas. Uma escolha para cada um, e dá para voltar. Cabelo e barba ficam com a cor mais próxima que o barbeiro tem.',
      warn: 'Novo: guarde um backup do seu save.', warnText: 'Só o visual muda. A voz e a história continuam de Lucia e Jason. No jogo, carregue o save primeiro como Jason e depois troque para Lucia. Se o visual não aparecer, não salve: carregue o save mais uma vez.',
      on: 'Em {who}', nowOwn: 'Agora: o próprio visual de {who}', nowLook: 'Agora: {name}', nowDressed: 'Agora: {name}, com as roupas', nowMixed: 'Agora: partes de outro visual', clothes: 'Com as roupas do personagem',
      ps5: 'Funciona no seu PS5', saves: 'Visto funcionando em saves de jogadores', never: 'Nunca testado', bare: 'Não testado sem as roupas', face: 'só rosto e cabelo', onNow: 'Em uso', dress: 'Pôr as roupas', undress: 'Tirar as roupas',
      back: 'Voltar a ser {who}', backCopy: 'O próprio visual de {who} foi guardado neste PC em {date}. Ele volta exatamente igual, com as roupas.', backOther: '{who} recebe de volta o rosto, o cabelo e o corpo guardados neste PC de {slot}, {date}, e mantém as roupas de agora.',
      backStart: 'O próprio visual de {who} não está guardado neste PC. {who} fica com o visual do começo do jogo e mantém as roupas de agora.', noTattoos: 'As tatuagens de {who} também não voltam.', loadIt: '{name}: no jogo, abra Carregar jogo e escolha este save à mão. Num início normal pode aparecer {who}.', kept: 'O próprio visual de {who} foi guardado neste PC em {date}. Este save está com ele agora.',
      layout: 'Este save guarda o visual de {who} de um jeito que esta página não conhece, então nenhum visual pode ser escolhido aqui.',
      picksOut: 'Os conjuntos salvos e o “Vestir agora” que você escolheu para {who} saíram desta edição: eles não combinam com um visual. Eles voltam quando você tirar o visual.',
      offSave: '{who} está com o visual de {name} neste save.', offPick: 'O visual de {name} está escolhido para {who} nesta edição.', offBack: '“Voltar a ser {who}” está escolhido nesta edição.',
      offTail: 'Os conjuntos salvos e o “Vestir agora” não vão junto com um visual, então aqui ficam desligados para {who}. As outras abas de conjuntos e as roupas continuam funcionando.', offMixed: 'outro personagem',
      ownFirst: 'Para vestir conjuntos salvos de novo, primeiro volte {who} ao próprio visual: “Voltar a ser {who}”.',
      again: 'Pôr de novo', againText: 'O visual de {name} não está gravado aqui do jeito desta versão. Se ele não aparecer no jogo, escolha de novo.', tries: 'Também roupas que ninguém testou', tryMark: 'Roupas nunca testadas', whole: 'vem com roupas',
      players: 'Jogadores viram funcionar', one: 'Um jogador viu funcionar', part: 'Funciona para alguns, com falhas', fAll: 'Todos', fSeen: 'Visto funcionando', fStory: 'Gente da história', fPeople: 'Gente da rua', search: 'Buscar um nome', found: '{n} visuais', none: 'Nenhum visual com esse nome aqui.', more: 'Mostrar mais {n}',
      newLook: 'visual novo', ownLook: 'próprio visual', dressed: 'com as roupas', undressed: 'sem as roupas',
      fMonsters: 'Monstros', ownBody: 'com o próprio corpo', inClothes: 'com as roupas de {who}', nowBody: 'Agora: {name}, com o próprio corpo', nowFell: 'Agora: {who} com o rosto do começo',
      bodyText: '{name} tem um corpo próprio e fica com as roupas que {who} usa agora.', bodyShow: 'Tirar as roupas: mostrar o próprio corpo', bodyWarn: 'Ninguém testou isto ainda. O jogo pode pôr uma camiseta e um short.', bodyOff: 'Mostrar o próprio corpo', bodyOn: 'Pôr as roupas de {who}',
      stTitle: 'Depois, no jogo', st1: 'Abra Carregar jogo e escolha este save à mão.', st2: 'Ainda aparece {who}? Não salve. Carregue o mesmo save mais uma vez.', st3: 'Apareceu {name}? Agora salve o jogo à mão.', fellText: 'O jogo tirou o visual de {name} e deu a {who} o rosto do começo.',
      putAgain: 'Pôr {name} de novo'},
    de: {name: 'Charaktere', hint: 'Sei Mandy, Vicki und mehr', intro: 'Lucia oder Jason bekommt das Aussehen eines anderen Charakters: Gesicht, Haare, Körper und Kleidung. Eine Wahl pro Person, und es gibt einen Weg zurück. Haare und Bart bekommen die ähnlichste Farbe, die der Friseur hat.',
      warn: 'Neu: Behalte ein Backup deines Spielstands.', warnText: 'Nur das Aussehen ändert sich. Stimme und Geschichte bleiben die von Lucia und Jason. Lade den Spielstand im Spiel zuerst als Jason und wechsle dann zu Lucia. Wenn das Aussehen nicht erscheint, speichere nicht, sondern lade den Spielstand noch einmal.',
      on: 'Für {who}', nowOwn: 'Jetzt: eigenes Aussehen von {who}', nowLook: 'Jetzt: {name}', nowDressed: 'Jetzt: {name}, mit Kleidung', nowMixed: 'Jetzt: Teile eines anderen Aussehens', clothes: 'Mit der Kleidung des Charakters',
      ps5: 'Läuft auf deiner PS5', saves: 'Läuft in Spielständen von Spielern', never: 'Nie getestet', bare: 'Ohne Kleidung nicht getestet', face: 'nur Gesicht und Haare', onNow: 'Jetzt an', dress: 'Kleidung dazu', undress: 'Kleidung weg',
      back: 'Zurück zu {who}', backCopy: 'Das eigene Aussehen von {who} wurde am {date} auf diesem PC gesichert. Es kommt genau so zurück, mit der Kleidung.', backOther: '{who} bekommt Gesicht, Haare und Körper zurück, so wie sie auf diesem PC aus {slot} ({date}) gesichert sind, und behält die Kleidung von jetzt.',
      backStart: 'Das eigene Aussehen von {who} ist nicht auf diesem PC gesichert. {who} bekommt das Aussehen vom Spielbeginn und behält die Kleidung von jetzt.', noTattoos: 'Auch die Tattoos von {who} kommen nicht zurück.', loadIt: '{name}: Öffne im Spiel „Spiel laden“ und wähle diesen Spielstand von Hand. Nach einem normalen Start kann {who} zu sehen sein.', kept: 'Das eigene Aussehen von {who} wurde am {date} auf diesem PC gesichert. Dieser Spielstand hat es jetzt.',
      layout: 'Dieser Spielstand speichert das Aussehen von {who} auf eine Art, die diese Seite nicht kennt. Hier kann keines gewählt werden.',
      picksOut: 'Deine gespeicherten Outfits und „Jetzt tragen“ für {who} sind aus dieser Bearbeitung genommen: Sie passen nicht zu einem anderen Aussehen. Sie kommen zurück, wenn du das Aussehen wieder abwählst.',
      offSave: '{who} hat in diesem Spielstand das Aussehen von {name}.', offPick: 'Für {who} ist in dieser Bearbeitung das Aussehen von {name} gewählt.', offBack: '„Zurück zu {who}“ ist in dieser Bearbeitung gewählt.',
      offTail: 'Gespeicherte Outfits und „Jetzt tragen“ gehen nicht zusammen mit einem anderen Aussehen, deshalb sind sie hier für {who} aus. Die anderen Outfit-Tabs und die Kleidung gehen weiter.', offMixed: 'einem anderen Charakter',
      ownFirst: 'Um wieder gespeicherte Outfits zu tragen, gib {who} zuerst das eigene Aussehen zurück: „Zurück zu {who}“.',
      again: 'Noch einmal anlegen', againText: 'Das Aussehen von {name} ist hier nicht so geschrieben, wie es diese Version macht. Wenn es im Spiel nicht zu sehen ist, wähle es noch einmal.', tries: 'Auch Kleidung, die niemand getestet hat', tryMark: 'Kleidung nie getestet', whole: 'kommt mit Kleidung',
      players: 'Spieler sahen es funktionieren', one: 'Ein Spieler sah es funktionieren', part: 'Läuft bei manchen, mit Fehlern', fAll: 'Alle', fSeen: 'Läuft nachweislich', fStory: 'Leute der Story', fPeople: 'Leute der Straße', search: 'Name suchen', found: '{n} Looks', none: 'Hier gibt es keinen Look mit diesem Namen.', more: '{n} weitere zeigen',
      newLook: 'neues Aussehen', ownLook: 'eigenes Aussehen', dressed: 'mit Kleidung', undressed: 'ohne Kleidung',
      fMonsters: 'Monster', ownBody: 'mit eigenem Körper', inClothes: 'in der Kleidung von {who}', nowBody: 'Jetzt: {name}, mit eigenem Körper', nowFell: 'Jetzt: {who} mit dem Startgesicht',
      bodyText: '{name} hat einen eigenen Körper und behält die Kleidung, die {who} jetzt trägt.', bodyShow: 'Kleidung ausziehen und den eigenen Körper zeigen', bodyWarn: 'Das hat noch niemand getestet. Das Spiel zieht vielleicht ein Oberteil und Shorts an.', bodyOff: 'Eigenen Körper zeigen', bodyOn: 'Kleidung von {who} anziehen',
      stTitle: 'Danach im Spiel', st1: 'Öffne „Spiel laden“ und wähle diesen Spielstand von Hand.', st2: 'Siehst du noch {who}? Speichere nicht. Lade denselben Spielstand noch einmal.', st3: 'Siehst du {name}? Speichere jetzt von Hand.', fellText: 'Das Spiel hat das Aussehen von {name} wieder entfernt und {who} ein Startgesicht gegeben.',
      putAgain: '{name} noch einmal anlegen'},
    fr: {name: 'Personnages', hint: 'Devenez Mandy, Vicki et d’autres', intro: 'Lucia ou Jason prend l’apparence d’un autre personnage : visage, cheveux, corps et vêtements. Un choix pour chacun, et un retour possible. Les cheveux et la barbe prennent la couleur la plus proche chez le barbier.',
      warn: 'Nouveau : gardez une copie de votre sauvegarde.', warnText: 'Seule l’apparence change. La voix et l’histoire restent celles de Lucia et de Jason. Dans le jeu, chargez d’abord la sauvegarde avec Jason, puis passez à Lucia. Si l’apparence ne s’affiche pas, ne sauvegardez pas : chargez la sauvegarde encore une fois.',
      on: 'Sur {who}', nowOwn: 'Maintenant : la propre apparence de {who}', nowLook: 'Maintenant : {name}', nowDressed: 'Maintenant : {name}, avec ses vêtements', nowMixed: 'Maintenant : des parties d’une autre apparence', clothes: 'Avec ses vêtements',
      ps5: 'Marche sur votre PS5', saves: 'Vu en marche dans des sauvegardes de joueurs', never: 'Jamais essayé', bare: 'Pas essayé sans ses vêtements', face: 'visage et cheveux seulement', onNow: 'En place', dress: 'Ajouter les vêtements', undress: 'Enlever les vêtements',
      back: 'Revenir à {who}', backCopy: 'La propre apparence de {who} a été gardée sur ce PC le {date}. Elle revient à l’identique, avec ses vêtements.', backOther: '{who} retrouve le visage, les cheveux et le corps gardés sur ce PC depuis {slot}, {date}, et garde les vêtements portés maintenant.',
      backStart: 'La propre apparence de {who} n’est pas gardée sur ce PC. {who} reçoit l’apparence du début du jeu et garde les vêtements portés maintenant.', noTattoos: 'Les tatouages de {who} ne reviennent pas non plus.', loadIt: '{name} : dans le jeu, ouvre Charger une partie et choisis cette sauvegarde à la main. Après un démarrage normal, {who} peut s’afficher.', kept: 'La propre apparence de {who} a été gardée sur ce PC le {date}. Cette sauvegarde l’a maintenant.',
      layout: 'Cette sauvegarde garde l’apparence de {who} d’une façon que cette page ne connaît pas : aucune apparence ne peut être choisie ici.',
      picksOut: 'Vos tenues enregistrées et « Porter maintenant » pour {who} sont retirées de cette modification : elles ne vont pas avec une apparence. Elles reviennent quand vous enlevez l’apparence.',
      offSave: '{who} a l’apparence de {name} dans cette sauvegarde.', offPick: 'L’apparence de {name} est choisie pour {who} dans cette modification.', offBack: '« Revenir à {who} » est choisi dans cette modification.',
      offTail: 'Les tenues enregistrées et « Porter maintenant » ne vont pas avec une apparence, elles sont donc désactivées ici pour {who}. Les autres onglets de tenues et les vêtements marchent toujours.', offMixed: 'un autre personnage',
      ownFirst: 'Pour porter à nouveau des tenues enregistrées, remettez d’abord l’apparence de {who} : « Revenir à {who} ».',
      again: 'Remettre', againText: 'L’apparence de {name} n’est pas écrite ici comme cette version le fait. Si elle ne se voit pas dans le jeu, choisissez-la encore une fois.', tries: 'Aussi des vêtements que personne n’a essayés', tryMark: 'Vêtements jamais essayés', whole: 'vient avec ses vêtements',
      players: 'Des joueurs l’ont vue marcher', one: 'Un joueur l’a vue marcher', part: 'Marche pour certains, avec des défauts', fAll: 'Toutes', fSeen: 'Vues en marche', fStory: 'Gens de l’histoire', fPeople: 'Gens de la rue', search: 'Chercher un nom', found: '{n} apparences', none: 'Aucune apparence de ce nom ici.', more: 'En montrer {n} de plus',
      newLook: 'nouvelle apparence', ownLook: 'sa propre apparence', dressed: 'avec ses vêtements', undressed: 'sans ses vêtements',
      fMonsters: 'Monstres', ownBody: 'avec son propre corps', inClothes: 'avec les vêtements de {who}', nowBody: 'Maintenant : {name}, avec son propre corps', nowFell: 'Maintenant : {who} avec le visage du début',
      bodyText: '{name} a son propre corps et garde les vêtements que porte {who}.', bodyShow: 'Enlever les vêtements et montrer son propre corps', bodyWarn: 'Personne ne l’a encore essayé. Le jeu peut mettre un haut et un short.', bodyOff: 'Montrer son propre corps', bodyOn: 'Mettre les vêtements de {who}',
      stTitle: 'Ensuite, dans le jeu', st1: 'Ouvrez Charger une partie et choisissez cette sauvegarde à la main.', st2: 'Vous voyez encore {who} ? Ne sauvegardez pas. Chargez la même sauvegarde encore une fois.', st3: 'Vous voyez {name} ? Sauvegardez maintenant la partie à la main.', fellText: 'Le jeu a retiré l’apparence de {name} et donné à {who} un visage du début.',
      putAgain: 'Remettre {name}'},
    ru: {name: 'Персонажи', hint: 'Станьте Mandy, Vicki и другими', intro: 'Lucia или Jason получает внешность другого персонажа: лицо, волосы, тело и одежду. Один выбор для каждого, и всё можно вернуть. Волосы и борода получают самый близкий цвет, который есть у парикмахера.',
      warn: 'Новое: держите копию сохранения.', warnText: 'Меняется только внешность. Голос и сюжет остаются Lucia и Jason. В игре сначала загрузите сохранение за Jason, потом переключитесь на Lucia. Если внешность не появилась, не сохраняйтесь: загрузите сохранение ещё раз.',
      on: 'Для {who}', nowOwn: 'Сейчас: {who}, своя внешность', nowLook: 'Сейчас: {name}', nowDressed: 'Сейчас: {name}, с одеждой', nowMixed: 'Сейчас: части другой внешности', clothes: 'С одеждой персонажа',
      ps5: 'Работает на вашей PS5', saves: 'Работает в сохранениях игроков', never: 'Никто не пробовал', bare: 'Без одежды не пробовали', face: 'только лицо и волосы', onNow: 'Сейчас', dress: 'Добавить одежду', undress: 'Убрать одежду',
      back: 'Вернуть {who}', backCopy: '{who}: своя внешность сохранена на этом ПК {date}. Она вернётся точно такой же, вместе с одеждой.', backOther: '{who}: вернутся лицо, волосы и тело, сохранённые на этом ПК из {slot}, {date}. Надетая сейчас одежда останется.',
      backStart: '{who}: своя внешность на этом ПК не сохранена. Будет внешность из начала игры, а надетая сейчас одежда останется.', noTattoos: '{who}: татуировки тоже не вернутся.', loadIt: '{name}: в игре откройте «Загрузить игру» и выберите это сохранение вручную. При обычном запуске может показаться {who}.', kept: '{who}: своя внешность сохранена на этом ПК {date}. Сейчас в этом сохранении именно она.',
      layout: 'В этом сохранении внешность {who} записана так, как эта страница не знает, поэтому выбрать ничего нельзя.',
      picksOut: 'Выбранные для {who} сохранённые комплекты и «Надеть сейчас» убраны из этой правки: с другой внешностью они не работают. Они вернутся, когда вы отмените внешность.',
      offSave: 'В этом сохранении у {who} внешность {name}.', offPick: 'В этой правке для {who} выбрана внешность {name}.', offBack: 'В этой правке выбрано «Вернуть {who}».',
      offTail: 'Сохранённые комплекты и «Надеть сейчас» не работают с другой внешностью, поэтому здесь они для {who} выключены. Остальные вкладки и одежда работают.', offMixed: 'другого персонажа',
      ownFirst: 'Чтобы снова носить сохранённые комплекты, сначала верните {who} свою внешность: «Вернуть {who}».',
      again: 'Надеть ещё раз', againText: 'Внешность {name} записана здесь не так, как это делает эта версия. Если в игре её не видно, выберите её ещё раз.', tries: 'И одежду, которую никто не пробовал', tryMark: 'Одежду не пробовали', whole: 'вместе с одеждой',
      players: 'Игроки видели, что работает', one: 'Один игрок видел, что работает', part: 'Работает у части игроков, с огрехами', fAll: 'Все', fSeen: 'Точно работают', fStory: 'Люди из сюжета', fPeople: 'Люди с улиц', search: 'Поиск по имени', found: 'Обликов: {n}', none: 'Здесь нет облика с таким именем.', more: 'Показать ещё {n}',
      newLook: 'новая внешность', ownLook: 'своя внешность', dressed: 'с одеждой', undressed: 'без одежды',
      fMonsters: 'Монстры', ownBody: 'со своим телом', inClothes: 'в одежде {who}', nowBody: 'Сейчас: {name}, со своим телом', nowFell: 'Сейчас: {who}, начальное лицо',
      bodyText: 'У {name} своё тело. Одежда, которую сейчас носит {who}, останется.', bodyShow: 'Снять одежду и показать своё тело', bodyWarn: 'Этого ещё никто не пробовал. Игра может надеть верх и шорты.', bodyOff: 'Показать своё тело', bodyOn: 'Надеть одежду {who}',
      stTitle: 'Потом в игре', st1: 'Откройте «Загрузить игру» и выберите это сохранение вручную.', st2: 'Всё ещё видите {who}? Не сохраняйтесь. Загрузите то же сохранение ещё раз.', st3: 'Видите {name}? Теперь сохраните игру вручную.', fellText: 'Игра сняла внешность {name} и дала {who} начальное лицо.',
      putAgain: 'Надеть {name} ещё раз'}
  };
  window.CharactersTab = ctx => {
    const {esc, icon} = ctx;
    const PIC = /^(?:playas-mandy|characters\/[a-z0-9_]{2,24})\.webp$/;              // the only files a card may show
    const say = (key, vars = {}) => String((COPY[ctx.lang()] || COPY.en)[key] ?? COPY.en[key]).replace(/\{(\w+)\}/g, (m, k) => Object.hasOwn(vars, k) ? String(vars[k]) : m);
    const x = (key, vars) => esc(say(key, vars));
    // 1.2.6 Body sliders: their words are in ui/locales.js (chb_...), with the credit line, as the other parts from Save Garage
    const sayB = (key, vars = {}) => { const T = window.UI_COPY || {}, k = 'chb_' + key; return String(T[ctx.lang()]?.[k] ?? T.en?.[k] ?? key).replace(/\{(\w+)\}/g, (m, y) => Object.hasOwn(vars, y) ? String(vars[y]) : m); };
    const xb = (key, vars) => esc(sayB(key, vars));
    const when = at => new Date(at * 1000).toLocaleString(ctx.lang(), {day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'});

    let P = [null, null];                                                            // the pick of each character: a look's id, 'own', or null
    const dress = [true, true];                                                      // "With their clothes"
    const tries = [false, false];                                                    // "Also clothes nobody has tried"
    const bodies = [false, false];                                                   // a body of its own without the player's clothes
    const STEP = 36, KINDS = {fAll: () => true, fSeen: l => !!l.seen, fMonsters: l => l.kind === 'monster', fStory: l => l.kind !== 'people' && l.kind !== 'monster', fPeople: l => l.kind === 'people'};
    const find = [0, 1].map(() => ({q: '', kind: 'fAll', n: STEP}));                 // the search, the filter and how many cards are drawn
    const looks = n => ctx.looks().filter(l => l.inv === n), lookOf = (n, id) => looks(n).find(l => l.id === id) || null;
    const isOn = r => !!r?.now && r.now !== 'own';                                   // another look, or parts of one, is in the save
    const nameOf = (n, id) => lookOf(n, id)?.name || say('offMixed');
    const dressed = (n, l) => l.ownBody ? bodies[n] : !!l.clothes && (l.whole === true || dress[n] && (!l.try || tries[n]));
    // what a pick of l sends: on again (an older version wrote it) repairs the look as it is, with or without its clothes
    const wears = (n, l) => { const r = ctx.row(n); return r?.again && r.now === l.id ? r.clothes === true : dressed(n, l); };
    // the save has exactly this already; without a kept copy of its own the own clothes are not known (another save's copy brings
    // only face, hair and body), so "off" would change nothing either
    const idle = (n, l) => { const r = ctx.row(n); return r.now === l.id && !r.again && (r.clothes === dressed(n, l) || !dressed(n, l) && !ctx.kept(n)?.here); };
    // "Back to Lucia" has something to do: another look is on, or the save's own kept copy is not the look it has now
    const canBack = n => { const k = ctx.kept(n); return isOn(ctx.row(n)) || !!k?.here && !k.same; };

    // ---- 1.2.6 Body sliders (Trial; Save Garage's by NotHGM). The engine sends the table (ctx.body(): 'sliders' [{id (the
    // layer), name (his English one), opts [[amount, kit]]}], 'presets' [{id, inv, name, seen, shape}]) and each row's 'shape'
    // {layer: kit} of the save, 'shapeSame', 'wornShape', 'lookShape'. A pick is {layer: kit or ''} of the sliders moved, sent
    // with the row's change as 'shape' (or 'reset'), and 'shapeNow' (the row's: a save with other sliders makes it stale).
    // The sliders show the body the character has after the edit: a picked look's own body (looks()' 'shape'), else the save's.
    const B = [0, 1].map(() => ({picks: {}, reset: false, group: 'gShape', code: '', bad: false}));
    const HEX8 = /^[0-9a-f]{8}$/, GROUPS = ['gShape', 'gWeight', 'gMuscle', 'gOther'];
    const PARTS = {back: 'back', belly: 'belly', biceps: 'biceps', butt: 'butt', calf: 'calf', chest: 'chest', forearm: 'forearm', hip: 'hip', neck: 'neck', obliques: 'obliques', shoulder: 'shoulder', thigh: 'thigh', triceps: 'triceps', 'upper arm': 'upperArm'};
    const SPECIAL = {'Chest: height': ['chestHeight', 'hHeight'], 'Chest: lift': ['chestLift', 'hLift'], 'Chest: volume': ['chestVolume', 'hVolume'], 'Hip: height': ['hipHeight', 'hHeight'], 'Butt: shape': ['buttShape', 'hButt'], 'Thigh: upper width': ['thighWidth', 'hWidth']};
    const table = () => { const t = ctx.body?.(); return (Array.isArray(t?.sliders) ? t.sliders : []).filter(s => s && HEX8.test(s.id) && Array.isArray(s.opts)); };
    const optsOf = s => s.opts.filter(o => Array.isArray(o) && typeof o[0] === 'number' && HEX8.test(o[1]));
    const bodyPresets = n => { const t = ctx.body?.(); return (Array.isArray(t?.presets) ? t.presets : []).filter(p => p && p.inv === n && p.shape && typeof p.shape === 'object'); };
    function about(s) {                                                              // the slider's group, its name and what it changes
      const m = /^(Weight|Muscle): (.+)$/.exec(s.name || '');
      if (m && PARTS[m[2]]) return {g: m[1] === 'Weight' ? 'gWeight' : 'gMuscle', label: sayB(m[1] === 'Weight' ? 'lWeight' : 'lMuscle', {part: sayB('p_' + PARTS[m[2]])}), help: sayB(m[1] === 'Weight' ? 'hWeight' : 'hMuscle')};
      if (SPECIAL[s.name]) return {g: 'gShape', label: sayB(SPECIAL[s.name][0]), help: sayB(SPECIAL[s.name][1])};
      return {g: 'gOther', label: sayB('lOther', {id: (/[0-9a-f]{8}$/.exec(s.name || '') || [s.id])[0]}), help: sayB('hOther')};
    }
    const amt = a => a === 0 ? '0' : (a > 0 ? '+' : '−') + Math.abs(a).toFixed(1);
    const valueOf = (s, kit) => { const o = kit ? optsOf(s).find(y => y[1] === kit) : null; return o ? amt(o[0]) : sayB('bAsIs'); };
    const bodyOn = n => { const r = ctx.row(n); return !!r && !r.problem && P[n] !== 'own' && table().length > 0; };
    // the body before the sliders: the one a picked look brings (a look of face and hair only keeps the save's), else the save's
    function base(n) {
      const r = ctx.row(n), l = P[n] && P[n] !== 'own' ? lookOf(n, P[n]) : null;
      if (P[n] === 'own') return ctx.kept(n)?.shape && typeof ctx.kept(n).shape === 'object' ? ctx.kept(n).shape : {};   // 1.2.7: what "Back to" brings (engine: kept.shape)
      return l && l.body !== false ? l.shape || l.shapeRead || {} : r?.shape || {};   // 1.2.7 shapeRead: what a two-kit look shows
    }
    // what "Reset body" gives, or null where there is nothing to go back to (parts of a look; a look with two kits on one layer)
    function resetTo(n) {
      const r = ctx.row(n);
      if (P[n] && P[n] !== 'own') { const l = lookOf(n, P[n]); return !l || l.noShape ? null : l.body !== false ? l.shape || {} : {}; }
      return !r || r.now === 'mixed' || r.lookShape == null || typeof r.lookShape !== 'object' ? null : r.lookShape;
    }
    const after = (n, id) => { const b = B[n]; if (b.reset) return (resetTo(n) || {})[id] || ''; return Object.hasOwn(b.picks, id) ? b.picks[id] : base(n)[id] || ''; };
    const sameAs = (n, shape) => table().every(s => (shape[s.id] || '') === after(n, s.id));
    // what Prepare sends: 'reset', {layer: kit or ''} of the sliders moved, or null
    function sent(n) {
      if (!bodyOn(n)) return null;
      const b = B[n], r = ctx.row(n);
      if (b.reset) return resetTo(n) && !(P[n] ? false : sameAs(n, r.shape || {}) && r.shapeSame !== false) ? 'reset' : null;
      const bs = base(n), out = {};
      for (const [id, k] of Object.entries(b.picks)) if ((bs[id] || '') !== k) out[id] = k;
      return Object.keys(out).length ? out : null;
    }
    const code = n => { const k = table().map(s => after(n, s.id)).filter(Boolean); return k.length ? 'SGBODY1-' + k.join('.') : ''; };
    function readCode(text) {                                                        // Save Garage's body code, checked as strictly as his
      const t = String(text || '').trim(), m = t.length <= 8 + 64 * 9 ? /^SGBODY1-([0-9a-f]{8}(?:\.[0-9a-f]{8})*)$/i.exec(t) : null;
      if (!m) return null;
      const layer = new Map(), out = {};
      for (const s of table()) for (const o of optsOf(s)) if (o[0] >= -1 && o[0] <= 1) layer.set(o[1], s.id);
      const kits = m[1].toLowerCase().split('.');
      if (kits.length > table().length) return null;
      for (const k of kits) { const l = layer.get(k); if (!l || Object.hasOwn(out, l)) return null; out[l] = k; }
      return out;
    }
    function unreset(n) {                                                            // a slider moved after "Reset body": the reset as picks
      const b = B[n];
      if (!b.reset) return;
      const to = resetTo(n) || {};
      b.picks = Object.fromEntries(table().map(s => [s.id, to[s.id] || ''])); b.reset = false;
    }
    function slide(n, id, at) {                                                      // at: 0 = no kit on that layer, 1.. = the table's amounts
      const s = table().find(y => y.id === id), o = s ? optsOf(s) : [];
      if (!s || !(at >= 0 && at <= o.length) || !bodyOn(n) || ctx.blocked()) return false;
      unreset(n);
      B[n].picks[id] = at ? o[at - 1][1] : '';
      return true;
    }
    function bodyPart(n) {
      const r = ctx.row(n), who = ctx.who[n], b = B[n], on = bodyOn(n), off = !on || ctx.blocked(), SL = table();
      if (!r || r.problem || !SL.length) return '';
      const lookNow = P[n] && P[n] !== 'own' ? lookOf(n, P[n]) : r.now !== 'own' ? lookOf(n, r.now) : null;
      const lookShape = lookNow && lookNow.body !== false ? lookNow.shape || lookNow.shapeRead || {} : null, to = resetTo(n);
      const notes = [];
      if (P[n] === 'own') notes.push(xb('bOwnPick', {who}));
      if (!P[n] && r.now === 'mixed') notes.push(xb('bNoReset', {who}));
      if (!P[n] && r.shapeSame === false) notes.push(xb('bNotSame'));
      const worn = Object.keys(r.wornShape || {}).length;
      if (worn && (!P[n] || P[n] === r.now)) notes.push(xb('bWorn', {n: worn}));
      const rows = SL.map(s => ({s, a: about(s)})), groups = GROUPS.filter(g => rows.some(y => y.a.g === g)), g = groups.includes(b.group) ? b.group : groups[0];
      const changed = rows.filter(({s}) => (r.shape?.[s.id] || '') !== after(n, s.id));
      const slider = ({s, a}) => {
        const o = optsOf(s), kit = after(n, s.id), at = kit ? o.findIndex(y => y[1] === kit) + 1 : 0, moved = (base(n)[s.id] || '') !== kit || b.reset && (r.shape?.[s.id] || '') !== kit;
        const theirs = lookShape && (lookShape[s.id] || '') !== kit ? ` <span class="ch-sl-look">${xb('bLookHas', {v: valueOf(s, lookShape[s.id] || '')})}</span>` : '';
        return `<div class="ch-sl${moved ? ' moved' : ''}"><label for="ch-sl-${n}-${s.id}">${esc(a.label)}</label><input type="range" id="ch-sl-${n}-${s.id}" data-ch-sl="${n}" data-layer="${s.id}" min="0" max="${o.length}" step="1" value="${Math.max(0, at)}" aria-describedby="ch-slh-${n}-${s.id}" ${off ? 'disabled' : ''}><output id="ch-slv-${n}-${s.id}" for="ch-sl-${n}-${s.id}">${esc(valueOf(s, kit))}</output>`
          + `${moved && !b.reset && Object.hasOwn(b.picks, s.id) ? `<button type="button" class="ch-sl-undo" id="ch-slu-${n}-${s.id}" data-action="chSlUndo" data-who="${n}" data-layer="${s.id}" ${off ? 'disabled' : ''}>${xb('bUndo')}</button>` : ''}<small class="ch-sl-help muted" id="ch-slh-${n}-${s.id}">${esc(a.help)}${theirs}</small></div>`;
      };
      const presets = bodyPresets(n), resetText = P[n] && P[n] !== 'own' ? xb('bResetLook', {name: lookOf(n, P[n])?.name || ''}) : r.now === 'own' ? xb('bResetOwn', {who}) : xb('bResetLook', {name: nameOf(n, r.now)});
      const canReset = on && !!to && !(b.reset && !sent(n)) && !sameAs(n, to);
      // 2.0.0: the body sliders are no Trial any more (the owner tried them in the game on his PS5, 2026-12-16: "sliders are working!")
      return `<div class="ch-body" id="ch-body-${n}" role="group" aria-labelledby="ch-bh-${n}"><h4 id="ch-bh-${n}">${xb('bTitle')}</h4>`
        + `<p class="muted small">${xb('bIntro', {who})}</p><p class="ch-held small" id="ch-bnote-${n}">${xb('bBeard')}</p>`
        + notes.map(t => `<p class="ch-held small">${t}</p>`).join('')
        + (presets.length ? `<p class="ch-bsub">${xb('bPresets')}</p><p class="muted small">${xb('bPresetNote')}</p><div class="ch-kinds ch-bpresets" role="group">${presets.map(p => `<button type="button" id="ch-bp-${n}-${esc(p.id)}" data-action="chBodyPreset" data-who="${n}" data-preset="${esc(p.id)}" aria-pressed="${!b.reset && sameAs(n, p.shape)}" ${off ? 'disabled' : ''}>${xb('bBodyOf', {name: p.name})}</button>`).join('')}</div>` : '')
        + `<div class="ch-kinds ch-bgroups" role="group">${groups.map(k => `<button type="button" id="ch-bg-${n}-${k}" data-action="chBodyGroup" data-who="${n}" data-group="${k}" aria-pressed="${k === g}">${xb(k)}</button>`).join('')}</div>`
        + `<p class="muted small">${xb('bScale')}</p><div class="ch-sliders">${rows.filter(y => y.a.g === g).map(slider).join('')}</div>`
        + `<div class="ch-bcompare" id="ch-bcmp-${n}" aria-live="polite"><p class="ch-bsub">${xb('bCompare')}</p>${changed.length ? `<ul>${changed.map(({s, a}) => `<li>${esc(a.label)}: <span class="mono">${esc(valueOf(s, r.shape?.[s.id] || ''))} → ${esc(valueOf(s, after(n, s.id)))}</span></li>`).join('')}</ul>` : `<p class="muted small">${xb('bNoChange')}</p>`}</div>`
        + `<div class="ch-bactions"><button type="button" class="ch-more" id="ch-breset-${n}" data-action="chBodyReset" data-who="${n}" title="${esc(resetText)}" ${canReset && !ctx.blocked() ? '' : 'disabled'}>${xb('bReset')}</button><button type="button" class="ch-more" id="ch-bundo-${n}" data-action="chBodyUndo" data-who="${n}" ${(b.reset || Object.keys(b.picks).length) && !ctx.blocked() ? '' : 'disabled'}>${xb('bUndoAll')}</button></div>`
        + (to ? `<p class="muted small" id="ch-breset-say-${n}">${resetText}</p>` : '')
        + `<div class="ch-bcode"><label for="ch-bcode-${n}">${xb('bCode')}</label><input type="text" class="ch-q" id="ch-bcode-${n}" maxlength="${8 + 64 * 9}" autocomplete="off" spellcheck="false" placeholder="SGBODY1-…" value="${esc(b.code || code(n))}" ${off ? 'disabled' : ''}><button type="button" class="ch-more" id="ch-bcode-use-${n}" data-action="chBodyCode" data-who="${n}" ${off ? 'disabled' : ''}>${xb('bCodeUse')}</button>${b.bad ? `<p class="ch-held small" role="alert">${xb('bCodeBad')}</p>` : ''}<p class="muted small">${xb('bCodeHint')}</p></div>`
        + `<p class="ch-credit small" id="ch-bcredit-${n}">${xb('bCredit')}</p></div>`;
    }
    function bodyClick(action, el) {
      const n = Number(el?.dataset?.who), b = B[n];
      if (!b) return false;
      if (action === 'chBodyGroup') { if (GROUPS.includes(el.dataset.group)) b.group = el.dataset.group; ctx.redraw(); return true; }
      if (ctx.blocked() || !bodyOn(n) && action !== 'chBodyUndo') return true;
      if (action === 'chBodyPreset') {
        const p = bodyPresets(n).find(y => y.id === el.dataset.preset);
        if (p) { b.picks = Object.fromEntries(table().map(s => [s.id, HEX8.test(p.shape[s.id] || '') ? p.shape[s.id] : ''])); b.reset = false; b.code = ''; b.bad = false; }
      } else if (action === 'chBodyReset') { if (resetTo(n)) { b.picks = {}; b.reset = true; b.code = ''; b.bad = false; } }
      else if (action === 'chBodyUndo') { b.picks = {}; b.reset = false; b.code = ''; b.bad = false; }
      else if (action === 'chSlUndo') { delete b.picks[el.dataset.layer]; b.code = ''; }
      else if (action === 'chBodyCode') {
        const got = readCode(b.code);
        if (got) { unreset(n); Object.assign(b.picks, got); b.code = ''; b.bad = false; } else b.bad = true;
      } else return false;
      ctx.changed();
      return true;
    }

    function set(n, id) {
      const had = P[n];
      P[n] = id;
      if (!had && id) ctx.hold(n);                                                   // saved outfits never go with a look: out, and kept
      if (had && !id) ctx.release(n);                                                // ... until the look is taken off again
      ctx.changed();
    }
    function toggle(n, id) {
      const r = ctx.row(n), l = lookOf(n, id);
      if (!r || r.problem || (id === 'own' ? !canBack(n) : !l || idle(n, l))) return;
      set(n, P[n] === id ? null : id);
    }

    // ---- drawing
    const letters = (name, people) => !people && /\d+$/.exec(name)?.[0] || String(name).split(/\s+/).slice(0, 2).map(w => /^[A-Z]{2}$/.test(w) ? w : [...w][0] || '').join('').slice(0, 2);
    function mark(n, l) {
      const bare = (l.seen === 'ps5' || l.seen === 'saves') && l.clothes && !l.ownBody && !dress[n];   // what is known of the four is known with their clothes
      const kind = bare ? 'bare' : ['ps5', 'saves', 'players', 'one', 'part'].includes(l.seen) ? l.seen : 'never';
      const more = (l.body === false ? ' · ' + x('face') : '') + (l.whole ? ' · ' + x('whole') : '') + (l.ownBody ? ' · ' + x(kind === 'never' ? 'ownBody' : 'inClothes', {who: ctx.who[n]})
        : kind !== 'never' && l.try && wears(n, l) ? ' · ' + x('tryMark') : '');
      return `<small class="ch-mark ch-${kind === 'part' ? 'fault' : kind}">${kind === 'bare' || kind === 'never' ? '' : icon('check')}<span>${x(kind)}${more}</span></small>`;
    }
    function card(n, l, k) {
      const r = ctx.row(n), now = r.now === l.id, on = P[n] === l.id, off = idle(n, l), pic = PIC.test(l.pic || '') ? l.pic : '';
      const tag = now ? off ? x('onNow') : x(r.again ? 'again' : l.ownBody ? dressed(n, l) ? 'bodyOff' : 'bodyOn' : dressed(n, l) ? 'dress' : 'undress', {who: ctx.who[n]}) : '';
      return `<button type="button" class="ch-card${on ? ' on' : ''}${now ? ' now' : ''}" id="ch-${n}-${esc(l.id)}" data-action="chPick" data-who="${n}" data-look="${esc(l.id)}" aria-pressed="${on}" ${ctx.blocked() || off ? 'disabled' : ''}><span class="feature-pic ch-pic ch-c${k % 6}${pic && ctx.seen(pic) ? ' pic-ok' : ''}" aria-hidden="true"><b class="ch-letter">${esc(letters(l.name, l.kind === 'people'))}</b>${pic ? `<svg class="fa-pimg" viewBox="0 0 64 64"><image href="${pic}" width="64" height="64" preserveAspectRatio="xMidYMid slice"/></svg>` : ''}</span>${on ? `<span class="ch-tick" aria-hidden="true">${icon('check')}</span>` : ''}${tag ? `<em class="ch-tag">${tag}</em>` : ''}<strong class="ch-name">${esc(l.name)}</strong>${mark(n, l)}</button>`;
    }
    // "Back to Lucia": a card while another look is on, and whenever this save's own copy is kept; with that very look on there
    // is nothing to pick, and the card says so. (A copy of another save says nothing about a save with its own look on.)
    function backCard(n, who) {
      const k = ctx.kept(n), v = k ? {who, date: when(k.at), slot: ctx.slotName(k.slot)} : {who};
      if (!isOn(ctx.row(n)) && !k?.here) return '';
      const on = P[n] === 'own', off = !canBack(n);
      return `<button type="button" class="ch-back${on ? ' on' : ''}${off ? ' now' : ''}" id="ch-${n}-own" data-action="chPick" data-who="${n}" data-look="own" aria-pressed="${on}" ${ctx.blocked() || off ? 'disabled' : ''}>${ctx.face(n)}<span class="ch-back-text"><strong>${x('back', v)}${off ? `<em class="ch-tag">${x('onNow')}</em>` : ''}</strong><small>${x(off ? 'kept' : k ? k.here ? 'backCopy' : 'backOther' : 'backStart', v)}${!off && !k && !ctx.marks(n) && lookOf(n, ctx.row(n).now)?.whole ? ' ' + x('noTattoos', v) : ''}</small></span>${off ? '' : `<span class="feature-check" aria-hidden="true">${on ? icon('check') : ''}</span>`}</button>`;
    }
    // the cards of one character: what the search and the filter leave, STEP at a time; the look that is on and the pick come
    // first when they are not among them. A list that fits in one go has no search, as before
    const plain = v => String(v).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’']/g, '').toLowerCase();
    function list(n) {
      const all = looks(n), f = find[n], r = ctx.row(n);
      if (all.length <= STEP) return `<div class="ch-grid">${all.map((y, k) => card(n, y, k)).join('')}</div>`;
      const words = plain(f.q).split(/\s+/).filter(Boolean), hit = all.filter(l => KINDS[f.kind](l) && words.every(w => plain(`${l.name} ${l.aka || ''}`).includes(w)));
      const show = hit.slice(0, f.n), first = all.filter(l => (l.id === P[n] || l.id === r.now) && !show.includes(l)), left = hit.length - show.length;
      return `<div class="ch-find"><input type="search" id="ch-q-${n}" class="ch-q" maxlength="40" autocomplete="off" spellcheck="false" value="${esc(f.q)}" placeholder="${x('search')}" aria-label="${x('search')}"><div class="ch-kinds" role="group">${Object.keys(KINDS).filter(k => k !== 'fMonsters' || all.some(KINDS[k])).map(k => `<button type="button" id="ch-kind-${n}-${k}" data-action="chKind" data-who="${n}" data-kind="${k}" aria-pressed="${f.kind === k}">${x(k)}</button>`).join('')}</div><span class="ch-count muted small" id="ch-count-${n}" role="status">${x('found', {n: hit.length})}</span></div>`
        + (hit.length ? '' : `<p class="ch-none muted">${x('none')}</p>`)
        + `<div class="ch-grid">${[...first, ...show].map(y => card(n, y, all.indexOf(y))).join('')}</div>`
        + (left > 0 ? `<button type="button" class="ch-more" id="ch-more-${n}" data-action="chMore" data-who="${n}">${x('more', {n: Math.min(STEP * 2, left)})}</button>` : '');
    }
    // the look that the game took off when it loaded this save (the engine's 'fell'), or null
    const fallen = n => { const r = ctx.row(n); return r && !r.problem && r.fell && (r.now === 'own' || r.now === 'mixed') ? lookOf(n, r.fell) : null; };
    function fell(n, who) {
      const l = fallen(n);
      if (!l) return '';
      const on = P[n] === l.id;
      return `<div class="ch-held ch-fell" id="ch-fell-${n}" role="note"><p>${x('fellText', {name: l.name, who})}</p><button type="button" class="ch-more ch-refit${on ? ' on' : ''}" id="ch-refit-${n}" data-action="chPick" data-who="${n}" data-look="${esc(l.id)}" aria-pressed="${on}" ${ctx.blocked() ? 'disabled' : ''}>${on ? icon('check') : ''}${x('putAgain', {name: l.name})}</button></div>`;
    }
    // a character with a body of its own, picked or on: what it wears, and the switch that takes the clothes off
    function bodyBox(n, l, who) {
      return l?.ownBody ? `<div class="ch-held ch-own" id="ch-own-${n}"><p class="small">${x('bodyText', {name: l.name, who})}</p><label class="ch-try"><input type="checkbox" id="ch-bare-${n}" data-ch-bare="${n}" ${bodies[n] ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${x('bodyShow')}</span></label><p class="small">${x('bodyWarn')}</p></div>` : '';
    }
    // what to do in the game, with a look picked or on (Niko Bellic's recipe has its own line, loadIt)
    function steps(n, l, who) {
      return !l || l.whole ? '' : `<div class="ch-steps" id="ch-steps-${n}"><p class="ch-bsub">${x('stTitle')}</p><ol>${['st1', 'st2', 'st3'].map(k => `<li>${x(k, {name: l.name, who})}</li>`).join('')}</ol></div>`;
    }
    function part(n) {
      const r = ctx.row(n), who = ctx.who[n];
      if (!r) return '';
      const l = lookOf(n, r.now), gone = fallen(n), next = P[n] ? lookOf(n, P[n]) : l;
      const now = r.problem ? '' : gone ? x('nowFell', {who}) : r.now === 'own' ? x('nowOwn', {who}) : l ? x(r.clothes ? l.ownBody ? 'nowBody' : 'nowDressed' : 'nowLook', {name: l.name}) : x('nowMixed');
      return `<section class="ch-part ch-who-${n}" aria-labelledby="ch-h-${n}"><div class="ch-head">${ctx.face(n)}<div><h3 id="ch-h-${n}">${x('on', {who})} <em class="trial-chip">${esc(ctx.trial())}</em></h3>${now ? `<p class="muted small" id="ch-now-${n}">${now}</p>` : ''}</div>${r.problem ? '' : `<label class="ch-switch"><input type="checkbox" id="ch-clothes-${n}" data-ch-clothes="${n}" ${dress[n] ? 'checked' : ''} ${ctx.blocked() ? 'disabled' : ''}><span>${x('clothes')}</span></label>${looks(n).some(y => y.try) ? `<label class="ch-try"><input type="checkbox" id="ch-try-${n}" data-ch-try="${n}" ${tries[n] && dress[n] ? 'checked' : ''} ${ctx.blocked() || !dress[n] ? 'disabled' : ''}><span>${x('tries')}</span></label>` : ''}`}</div>`
        + (r.problem ? `<p class="ch-none muted" id="ch-none-${n}">${x('layout', {who})}</p></section>`
          : `${fell(n, who)}${backCard(n, who)}${l && r.again ? `<p class="ch-held small" id="ch-again-${n}">${x('againText', {name: l.name})}</p>` : ''}${bodyBox(n, next, who)}${steps(n, next, who)}${next?.whole ? `<p class="ch-held small" id="ch-load-${n}">${x('loadIt', {name: next.name, who})}</p>` : ''}${P[n] && ctx.held(n) ? `<p class="ch-held small" id="ch-held-${n}" role="status">${x('picksOut', {who})}</p>` : ''}${list(n)}${bodyPart(n)}</section>`);
    }

    // ---- 1.2.7 Body Editor (Trial, ui/body-page.js): the same picks (B and P), read and changed through this small API, so both
    // pages show one truth and Prepare sends what sent() and change() make. A kit '' is "not set": no kit on that layer.
    const amountOf = (s, kit) => { const o = kit ? optsOf(s).find(y => y[1] === kit) : null; return o ? o[0] : null; };
    const kitAt = (s, amount) => { const o = optsOf(s); let best = null; for (const y of o) if (!best || Math.abs(y[0] - amount) < Math.abs(best[0] - amount)) best = y; return best ? best[1] : ''; };
    function bodyWhy(n) {                                                            // '' when the body can change, else why not
      const r = ctx.row(n);
      if (!r) return 'none';
      if (r.problem) return 'layout';
      if (!table().length) return 'none';
      if (P[n] === 'own') return 'own';
      if (ctx.blocked()) return 'blocked';
      return '';
    }
    let muted = false;                                                               // mute(): the Body Editor draws its own part first
    const told = () => { if (!muted) ctx.changed(); };
    const bodyApi = {
      mute(fn) { muted = true; try { return fn(); } finally { muted = false; } },
      table: () => table().map(s => ({id: s.id, name: s.name, opts: optsOf(s).map(o => [o[0], o[1]]), ...about(s)})),
      why: bodyWhy,
      kit: (n, id) => after(n, id),
      amount(n, id) { const s = table().find(y => y.id === id); return s ? amountOf(s, after(n, id)) : null; },
      saved(n) { const r = ctx.row(n); return {...(r?.shape || {})}; },                // the body in the save now {layer: kit}
      base: n => ({...base(n)}),
      kitAt(id, amount) { const s = table().find(y => y.id === id); return s ? kitAt(s, amount) : ''; },
      amountOf(id, kit) { const s = table().find(y => y.id === id); return s ? amountOf(s, kit) : null; },
      text(id, kit) { const s = table().find(y => y.id === id); return s ? valueOf(s, kit) : ''; },
      moved: (n, id) => !!B[n] && !B[n].reset && Object.hasOwn(B[n].picks, id),       // its own Undo has something to do
      snap: n => B[n] ? {picks: {...B[n].picks}, reset: B[n].reset} : null,
      restore(n, s) { if (!B[n] || !s || bodyWhy(n)) return false; B[n].picks = {...s.picks}; B[n].reset = !!s.reset; B[n].code = ''; B[n].bad = false; told(); return true; },
      // kits: {layer: kit or ''}; replace: every other layer goes to "not set" (a whole body: a preset, a code, a quick shape)
      set(n, kits, replace = false) {
        if (bodyWhy(n) || !kits || typeof kits !== 'object') return false;
        const ok = new Map(table().map(s => [s.id, new Set(optsOf(s).map(o => o[1]))]));
        if (Object.entries(kits).some(([id, k]) => !ok.has(id) || k !== '' && !ok.get(id).has(k))) return false;
        unreset(n);
        if (replace) B[n].picks = Object.fromEntries(table().map(s => [s.id, kits[s.id] || '']));
        else Object.assign(B[n].picks, kits);
        B[n].code = ''; B[n].bad = false; told(); return true;
      },
      undo(n, id) { if (!B[n] || B[n].reset || !Object.hasOwn(B[n].picks, id)) return false; delete B[n].picks[id]; told(); return true; },
      undoAll(n) { if (!B[n]) return false; Object.assign(B[n], {picks: {}, reset: false, code: '', bad: false}); told(); return true; },
      canReset(n) { const to = resetTo(n), b = B[n]; return !bodyWhy(n) && !!to && !(b.reset && !sent(n)) && !sameAs(n, to); },
      reset(n) { if (!bodyApi.canReset(n)) return false; Object.assign(B[n], {picks: {}, reset: true, code: '', bad: false}); told(); return true; },
      resetText(n) { const r = ctx.row(n), who = ctx.who[n]; return !r ? '' : P[n] && P[n] !== 'own' ? sayB('bResetLook', {name: lookOf(n, P[n])?.name || ''}) : r.now === 'own' ? sayB('bResetOwn', {who}) : sayB('bResetLook', {name: nameOf(n, r.now)}); },
      code, readCode,
      presets: n => bodyPresets(n).map(p => ({id: p.id, name: p.name, seen: p.seen, tried: typeof p.tried === 'boolean' ? p.tried : ['ps5', 'saves', 'players', 'one', 'part'].includes(p.seen), kind: p.kind || '', sameAs: p.sameAs || '', shape: {...p.shape}, on: !B[n].reset && sameAs(n, p.shape)})),
      // what changes against the save: [{id, from, to}] (kits)
      changes(n) { const r = ctx.row(n); return r ? table().filter(s => (r.shape?.[s.id] || '') !== after(n, s.id)).map(s => ({id: s.id, from: r.shape?.[s.id] || '', to: after(n, s.id)})) : []; },
      lookHas(n, id) { const r = ctx.row(n); if (!r) return null; const l = P[n] && P[n] !== 'own' ? lookOf(n, P[n]) : r.now !== 'own' ? lookOf(n, r.now) : null; const sh = l && l.body !== false ? l.shape || l.shapeRead || {} : null; return sh && (sh[id] || '') !== after(n, id) ? sh[id] || '' : null; },
      // 1.2.7: a look that writes two or three kits on this control (engine: shapeTwice); its game handling is not known
      twice(n, id) { const r = ctx.row(n); if (!r) return false; const l = P[n] && P[n] !== 'own' ? lookOf(n, P[n]) : r.now !== 'own' ? lookOf(n, r.now) : null; return !!l && Array.isArray(l.shapeTwice?.[id]); },
      build: n => { const b = ctx.row(n)?.build; return b && typeof b === 'object' && Number.isFinite(b.value) ? {value: b.value, kit: String(b.kit || '')} : null; },   // the save's fitness build (engine: row.build)
      // the notes the Characters page shows over its sliders (plain text)
      notes(n) {
        const r = ctx.row(n), who = ctx.who[n], out = [];
        if (!r || r.problem) return out;
        if (P[n] === 'own') out.push(sayB('bOwnPick', {who}));
        if (!P[n] && r.now === 'mixed') out.push(sayB('bNoReset', {who}));
        if (!P[n] && r.shapeSame === false) out.push(sayB('bNotSame'));
        const worn = Object.keys(r.wornShape || {}).length;
        if (worn && (!P[n] || P[n] === r.now)) out.push(sayB('bWorn', {n: worn}));
        return out;
      },
      look: n => P[n] && P[n] !== 'own' ? lookOf(n, P[n])?.name || '' : '',   // the look picked in this edit ('' for none)
      lookNow: n => { const r = ctx.row(n); return r && r.now && r.now !== 'own' ? nameOf(n, r.now) : ''; },
      sent: n => sent(n)
    };

    return {
      body: bodyApi,
      name: () => say('name'), hint: () => say('hint'), intro: () => x('intro'),
      pick: n => P[n], count: () => P.filter(Boolean).length + [0, 1].filter(n => !P[n] && sent(n)).length,
      trials: () => P.filter(Boolean).length,     // 2.0.0: the looks are Trial picks; the body sliders alone are not any more
      bodyPick: n => !!sent(n),                                                       // 1.2.6: Body sliders picked (with a look or alone)
      clear() { P = [null, null]; for (const b of B) Object.assign(b, {picks: {}, reset: false, code: '', bad: false}); },                                                  // another save, or Undo all; the switches stay
      pane: () => `<div class="banner warn ch-warn" role="note">${icon('alert')}<span><strong>${x('warn')}</strong> ${x('warnText')}</span></div>${[0, 1].map(part).join('')}`,
      // what Prepare sends besides the row's own fields; now: the look the choice was made on (the engine refuses another one)
      change: n => {
        const r = ctx.row(n), out = P[n] ? {now: r?.now ?? null, look: P[n], clothes: P[n] === 'own' ? dress[n] : wears(n, lookOf(n, P[n]) || {})} : {}, s = sent(n);
        return s ? {now: r?.now ?? null, look: null, clothes: r?.clothes === true, ...out, shape: s, shapeNow: r?.shape || {}} : out;   // 1.2.6 Body sliders
      },
      review(n) {
        const l = lookOf(n, P[n]), own = P[n] === 'own', who = ctx.who[n], s = sent(n);
        const body = s ? `<li><span>${xb(s === 'reset' ? 'rReset' : 'rBody', {who, n: Object.keys(s).length})}</span><span class="mono"><b>${xb('rBodyTag')}</b></span></li>` : '';
        if (!P[n]) return body;
        return body + `<li><span>${own ? x('back', {who}) : `${esc(who)} → ${esc(l?.name || '')}`} <small>${l?.ownBody ? `· ${x(wears(n, l) ? 'ownBody' : 'inClothes', {who})} ` : l?.clothes ? `· ${x(wears(n, l) ? 'dressed' : 'undressed')} ` : ''}<span class="trial">${esc(ctx.trialTag())}</span></small></span><span class="mono"><b>${x(own ? 'ownLook' : 'newLook')}</b></span></li>`;
      },
      // why saved outfits and "Wear it now" are off for this character (plain text)
      offText(n) {
        const who = ctx.who[n], r = ctx.row(n);
        return (P[n] === 'own' ? say('offBack', {who}) : P[n] ? say('offPick', {who, name: nameOf(n, P[n])}) : say('offSave', {who, name: nameOf(n, r?.now)})) + ' ' + say('offTail', {who});
      },
      // 2026-12-12: another look is on in this save and stays (the way back is not picked): how to wear saved outfits again
      // (plain text; '' when not). The Outfits page shows it under its note that the look stays when the save loads
      ownFirst(n) {
        const r = ctx.row(n);
        return r && isOn(r) && !r.problem && P[n] !== 'own' ? say('ownFirst', {who: ctx.who[n]}) : '';
      },
      click(action, el) {
        const n = Number(el?.dataset?.who), f = find[n];
        if (action === 'chKind' && f && KINDS[el.dataset.kind]) { f.kind = el.dataset.kind; f.n = STEP; ctx.redraw(); return true; }
        if (action === 'chMore' && f) { f.n += STEP * 2; ctx.redraw(); return true; }
        if (/^ch(Body|Sl)/.test(action || '')) return bodyClick(action, el);
        if (action !== 'chPick') return false;
        if (!ctx.blocked()) toggle(n, el.dataset.look);
        return true;
      },
      input(el) {                                                                    // the search
        const c = /^ch-bcode-([01])$/.exec(el?.id || '')?.[1];                       // 1.2.6: the body code's box
        if (c !== undefined) { B[c].code = String(el.value).slice(0, 8 + 64 * 9); B[c].bad = false; return true; }
        if (el?.dataset?.chSl !== undefined) {                                       // a slider moving: its value only, the page stays
          const k = Number(el.dataset.chSl), s = table().find(y => y.id === el.dataset.layer);
          if (s && slide(k, s.id, Number(el.value))) { const o = typeof document === 'object' ? document.getElementById(`ch-slv-${k}-${s.id}`) : null; if (o) o.textContent = valueOf(s, after(k, s.id)); }
          return true;
        }
        const n = /^ch-q-([01])$/.exec(el?.id || '')?.[1];
        if (n === undefined) return false;
        find[n].q = String(el.value).slice(0, 40); find[n].n = STEP;
        ctx.redraw();
        return true;
      },
      toggled(el) {                                                                  // the switch "With their clothes"
        if (el?.dataset?.chSl !== undefined) {                                       // 1.2.6: a slider let go: the pick counts
          const k = Number(el.dataset.chSl);
          if (B[k]) { slide(k, el.dataset.layer, Number(el.value)); ctx.changed(); }
          return true;
        }
        const at = el?.dataset?.chClothes ?? el?.dataset?.chTry ?? el?.dataset?.chBare, n = Number(at);        // ... "Also clothes nobody has tried", the own body
        if (at === undefined || !(n in dress)) return false;
        if (!ctx.blocked()) (el.dataset.chBare !== undefined ? bodies : el.dataset.chClothes === undefined ? tries : dress)[n] = el.checked === true;
        const l = lookOf(n, P[n]);
        if (l && idle(n, l)) set(n, null); else ctx.changed();                        // the pick would change nothing any more
        return true;
      }
    };
  };
  window.CharactersTab.COPY = COPY;                                                // for ui/selftest.cjs
})();
