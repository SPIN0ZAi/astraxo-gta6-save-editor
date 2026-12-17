'use strict';
// The Hair editor, 1.2.7 package "barber" (Trial): its new words in the ten languages of ui/locales.js, added to
// window.UI_COPY, so the page reads them with t() and tv() like every other word. Short and simple: many users are no native
// speakers. {who}: Lucia or Jason; {n}: a number. PS5 keeps its name in every language.
//   bbLookFace: the newer Barber's barber_look_face (the character wears another character's face and hair, Characters)
//   bbPieces: a barber beard the game wears as several pieces (barber_shop.py), on its card
(() => {
  const COPY = {
    en: {bbLookFace: '{who} wears another character’s face and hair now. Bring the own look back first (Characters), then change the hair.',
      bbPieces: '{n} pieces'},
    zh: {bbLookFace: '{who}现在使用的是其他角色的脸和发型。请先在“角色”里恢复自己的外观，再更改发型。',
      bbPieces: '{n} 个部分'},
    'zh-TW': {bbLookFace: '{who}現在使用的是其他角色的臉和髮型。請先在「角色」裡恢復自己的外觀，再更改髮型。',
      bbPieces: '{n} 個部分'},
    ja: {bbLookFace: '{who}は今、他のキャラクターの顔と髪になっています。先に「キャラクター」で元の見た目に戻してから髪を変更してください。',
      bbPieces: '{n} パーツ'},
    ko: {bbLookFace: '{who}는 지금 다른 캐릭터의 얼굴과 헤어예요. 먼저 캐릭터에서 원래 모습으로 되돌린 다음 헤어를 바꾸세요.',
      bbPieces: '{n}개 부분'},
    es: {bbLookFace: '{who} lleva ahora la cara y el pelo de otro personaje. Primero recupera su propio look (Personajes) y luego cambia el pelo.',
      bbPieces: '{n} piezas'},
    'pt-BR': {bbLookFace: '{who} está com o rosto e o cabelo de outro personagem agora. Traga de volta o visual próprio primeiro (Personagens) e depois mude o cabelo.',
      bbPieces: '{n} partes'},
    de: {bbLookFace: '{who} trägt gerade Gesicht und Haare einer anderen Figur. Hol zuerst den eigenen Look zurück (Charaktere), dann ändere die Haare.',
      bbPieces: '{n} Teile'},
    fr: {bbLookFace: '{who} porte en ce moment le visage et les cheveux d’un autre personnage. Remettez d’abord son propre look (Personnages), puis changez la coiffure.',
      bbPieces: '{n} pièces'},
    ru: {bbLookFace: '{who}: сейчас лицо и волосы другого персонажа. Сначала верните собственный образ (Персонажи), затем меняйте причёску.',
      bbPieces: '{n} части'},
  };
  for (const [lang, words] of Object.entries(COPY)) if (window.UI_COPY?.[lang]) Object.assign(window.UI_COPY[lang], words);
})();
