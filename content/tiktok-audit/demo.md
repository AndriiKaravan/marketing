# Демо-відео для перевірки застосунку TikTok «Karavan Studio Publisher»

TikTok вимагає показати весь шлях у **Sandbox** для кожного дозволу: вхід (Login Kit), `user.info.basic`, `video.publish`, `video.upload`, `video.list`. Можна до 5 файлів по 50 МБ (mp4/mov) — тому два записи: Mac і телефон.

Найпростіше записати 05.12 о 19:00, під час справжньої публікації MedVibe Short #2 (пакет погоджено).

## Запис 1 — Mac (Cmd+Shift+5 → «Записати весь екран»)
1. Термінал у теці `marketing`, крупний шрифт (Cmd +).
2. `python3 -m tools.publish.setup tiktok` — відкривається сторінка TikTok з назвою «Karavan Studio Publisher» і дозволами; увійти акаунтом karavanstudio.dev → «Authorize». Сторінка «Готово, вікно можна закрити». У терміналі: `TikTok: signed in as "Karavan Studio"` — це `user.info.basic`.
3. `python3 -m tools.publish.cli content/2026-12-medvibe-shorts-2 --network tiktok --publish --confirm-id 2026-12-medvibe-shorts-2` — у терміналі `published tiktok: v_inbox_file~…` і рядок про чернетку та буфер. Це `video.upload`.
4. Пряма публікація (`video.publish`). **Перед цим кроком акаунт @karavanstudio.dev — приватний** (неперевірений застосунок TikTok пускає лише так):
   `python3 -m tools.publish.cli content/2026-12-medvibe-shorts-2 --network tiktok --publish --confirm-id 2026-12-medvibe-shorts-2 --republish --tiktok-privacy SELF_ONLY`
   У терміналі `published tiktok: …`; на телефоні ролик «лише я» у профілі (покажеш у записі 2). Після запису — видалити цей ролик і повернути акаунт у публічний.
5. `python3 -m tools.weekly_report <понеділок>` і відкрити `report/weekly_<дата>.md` — рядок TikTok з переглядами (`video.list`).
6. Зупинити запис.

Не показувати: Secret Manager, `gcloud`, пошту власника, інші вкладки браузера.

## Запис 2 — телефон (запис екрана)
1. Сповіщення TikTok про відео у «Вхідних» → відкрити.
2. Вставити підпис (він уже в буфері Mac — на телефоні вставити з нотаток/Universal Clipboard або набрати перші слова).
3. «Хто може дивитися: Усі» → «Опублікувати».
4. Показати опублікований ролик у профілі @karavanstudio.dev.

## Після запису
- Обидва файли — в App review → Upload; поле пояснення — текст з `review.txt`.
- Import із Sandbox у Production → Submit for review.
- Перед поданням на сайті мають бути `en/site-terms.html` і оновлена `en/site-privacy.html`.
