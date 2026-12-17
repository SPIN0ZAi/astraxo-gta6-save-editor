'use strict';
// 1.2.7 transfer package: the words of its new error cards and hints in the ten languages of ui/locales.js, added to
// window.UI_COPY (errors: the job error cards, ui/app.js errorText; the rest: t()). Short and simple: many users are no
// native speakers. GarlicSaves, PS5, GTA VI keep their names in every language.
(() => {
  const COPY = {
    en: {
      errors: {
        upload_unconfirmed: 'Every file reached the PS5, but the PS5 did not say the transfer finished. Start GTA VI and load the save to check. If it is not there, delete the GTA VI save on the PS5 and send again.',
        upload_stalled: 'Nothing came from the PS5 for a long time, so the send stopped. Nothing is lost: your save is still on this PC. Restart the PS5, use a cable or 5 GHz Wi-Fi if you can, then press Retry.',
      },
    },
    zh: {
      errors: {
        upload_unconfirmed: '所有文件都已到达 PS5，但 PS5 没有确认传输完成。启动 GTA VI 并读取存档检查一下。如果没有，请删除 PS5 上的 GTA VI 存档后重新传回。',
        upload_stalled: 'PS5 很长时间没有任何响应，所以传回已停止。没有丢失任何东西：存档仍在这台电脑上。重启 PS5，尽量使用网线或 5 GHz Wi-Fi，然后按重试。',
      },
    },
    'zh-TW': {
      errors: {
        upload_unconfirmed: '所有檔案都已送達 PS5，但 PS5 沒有確認傳輸完成。啟動 GTA VI 並讀取存檔確認一下。如果沒有，請刪除 PS5 上的 GTA VI 存檔後重新傳回。',
        upload_stalled: 'PS5 很長一段時間沒有任何回應，所以傳回已停止。沒有遺失任何東西：存檔仍在這台電腦上。重新啟動 PS5，盡量使用網路線或 5 GHz Wi-Fi，然後按重試。',
      },
    },
    ja: {
      errors: {
        upload_unconfirmed: 'すべてのファイルは PS5 に届きましたが、PS5 が転送の完了を伝えてきませんでした。GTA VI を起動してセーブをロードし、確認してください。なければ PS5 の GTA VI セーブを削除して、もう一度送ってください。',
        upload_stalled: 'PS5 から長い間何も届かなかったため、送信を止めました。何も失われていません。セーブはこの PC に残っています。PS5 を再起動し、できれば有線か 5 GHz の Wi-Fi を使ってから、再試行を押してください。',
      },
    },
    ko: {
      errors: {
        upload_unconfirmed: '모든 파일이 PS5에 도착했지만 PS5가 전송 완료를 알리지 않았어요. GTA VI를 실행해서 세이브를 불러와 확인하세요. 없으면 PS5의 GTA VI 세이브를 삭제하고 다시 보내세요.',
        upload_stalled: 'PS5에서 오랫동안 아무것도 오지 않아 전송을 멈췄어요. 잃은 것은 없어요. 세이브는 이 PC에 그대로 있어요. PS5를 재시작하고, 가능하면 유선이나 5 GHz Wi-Fi를 쓴 다음 다시 시도를 누르세요.',
      },
    },
    es: {
      errors: {
        upload_unconfirmed: 'Todos los archivos llegaron a la PS5, pero la PS5 no confirmó que la transferencia terminó. Abre GTA VI y carga la partida para comprobarlo. Si no está, borra la partida de GTA VI en la PS5 y envía de nuevo.',
        upload_stalled: 'No llegó nada de la PS5 durante mucho tiempo, así que el envío se detuvo. No se perdió nada: tu partida sigue en este PC. Reinicia la PS5, usa cable o Wi-Fi de 5 GHz si puedes y pulsa Reintentar.',
      },
    },
    'pt-BR': {
      errors: {
        upload_unconfirmed: 'Todos os arquivos chegaram ao PS5, mas o PS5 não confirmou que a transferência terminou. Abra o GTA VI e carregue o save para conferir. Se não estiver lá, apague o save do GTA VI no PS5 e envie de novo.',
        upload_stalled: 'Nada veio do PS5 por muito tempo, então o envio parou. Nada foi perdido: seu save continua neste PC. Reinicie o PS5, use cabo ou Wi-Fi de 5 GHz se puder e clique em Tentar de novo.',
      },
    },
    de: {
      errors: {
        upload_unconfirmed: 'Alle Dateien sind auf der PS5 angekommen, aber die PS5 hat das Ende der Übertragung nicht bestätigt. Starte GTA VI und lade den Spielstand, um es zu prüfen. Fehlt er, lösche den GTA-VI-Spielstand auf der PS5 und sende erneut.',
        upload_stalled: 'Von der PS5 kam lange nichts mehr, deshalb wurde das Senden beendet. Nichts ist verloren: dein Spielstand ist noch auf diesem PC. Starte die PS5 neu, nutze wenn möglich Kabel oder 5-GHz-WLAN und drück dann Erneut versuchen.',
      },
    },
    fr: {
      errors: {
        upload_unconfirmed: 'Tous les fichiers sont arrivés sur la PS5, mais la PS5 n’a pas confirmé la fin du transfert. Lancez GTA VI et chargez la sauvegarde pour vérifier. Si elle n’y est pas, supprimez la sauvegarde GTA VI sur la PS5 et renvoyez-la.',
        upload_stalled: 'Rien n’est venu de la PS5 pendant longtemps, l’envoi s’est donc arrêté. Rien n’est perdu : votre sauvegarde est toujours sur ce PC. Redémarrez la PS5, utilisez un câble ou le Wi-Fi 5 GHz si possible, puis cliquez sur Réessayer.',
      },
    },
    ru: {
      errors: {
        upload_unconfirmed: 'Все файлы дошли до PS5, но PS5 не подтвердила окончание передачи. Запустите GTA VI и загрузите сохранение, чтобы проверить. Если его нет, удалите сохранение GTA VI на PS5 и отправьте снова.',
        upload_stalled: 'От PS5 долго ничего не приходило, поэтому отправка остановлена. Ничего не потеряно: сохранение осталось на этом ПК. Перезапустите PS5, по возможности используйте кабель или Wi-Fi 5 ГГц, затем нажмите «Повторить».',
      },
    },
  };
  for (const [lang, words] of Object.entries(COPY)) {
    const to = window.UI_COPY?.[lang];
    if (!to) continue;
    const { errors, ...rest } = words;
    if (errors) to.errors = Object.assign(to.errors || {}, errors);
    Object.assign(to, rest);
  }
})();
