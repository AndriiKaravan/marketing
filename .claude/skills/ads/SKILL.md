---
name: ads
description: Use whenever Google Ads campaigns of our apps (Grain Calculator, MedVibe, CommandVibe) need a change — new campaign, new countries or languages, adding or removing ad texts, images or videos, pausing, enabling, budget or target price — "онови оголошення", "нова кампанія", "запусти в Польщі", "постав на паузу", "реклама в Google Ads". Applies change files with tools/ads; money only with the owner's approved values.
---

# Google Ads: зміни через файли

Акаунт 640-344-9378. Пише `ads-writer@ks-hub-reports` (роль «Стандартний»), читає звіти `hub-reader`. Дизайн: `docs/superpowers/specs/2026-12-04-google-ads-writer-design.md`.

## Хто що вирішує (власник, 04.12)
- **Сам:** кампанії, групи, оголошення, тексти, картинки, відео, країни, мови, пауза, увімкнення, видалення кампанії. Перед змінами власник не дивиться — хабу підсумок після.
- **Лише після «так» на суму:** денний бюджет, ціль ціни (tCPA), будь-які ставки. Сума з «так» → `ads/budgets.json` з `approved: <дата> owner via hub|window`, коміт, потім зміна. Код відмовить в іншій цифрі.
- Ліміт оплат на акаунт ставить власник.
- Хаб 04.12: нові кампанії не вмикати до «бюджет — так» від власника.

## Кроки
1. Файл `ads/changes/<YYYY-MM-DD-slug>.json` — `{"operations": [...]}`; типи й поля — `tools/ads/changes.py`, приклад — `ads/changes/2026-12-04-ua-refresh.json`. Шляхи картинок — відносно файла змін.
2. Тексти — правила `post-package` (три питання, слова з застосунку, числа з джерела). Картки — `brand-cards`; для реклами 3 формати: `ad_landscape` 1200×628, `phone` 1200×1200 і 1200×1500.
3. Відео — лише YouTube: публічний Short або ролик «за посиланням» (`youtube_privacy: unlisted` у пакеті, публікація — скіл `publish`). Перед додаванням перевір, що ролик відкривається: `curl -s -o /dev/null -w '%{http_code}' "https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=<id>"` = 200.
4. `python3 -m tools.ads.cli ads/changes/<id>.json` — Google перевіряє, нічого не змінюється. Помилки — з шляхом поля.
5. `python3 -m tools.ads.cli ads/changes/<id>.json --apply --confirm-id <id>` → `<id>.applied.json`; коміт обох файлів.
6. Перевір результат читанням (`hub-reader`) і надішли хабу один рядок: кампанія, що додано, що прибрано, пауза/увімкнення.

## Ліміти App-оголошення
≤ 5 заголовків по 30, ≤ 5 описів по 90, ≤ 20 картинок (1.91:1, 1:1, 4:5; ≤ 5 МБ), ≤ 20 відео. Щоб додати шостий текст — у тому ж файлі спершу `remove_assets`.
