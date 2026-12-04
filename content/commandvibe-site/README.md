# CommandVibe — картинки для сайту (04.12)

`karavanstudio.dev/commandvibe` (UA і EN): 8 jpg 720×1280 у `sitelanding/public/images/commandvibe/{uk,en}-{feed,photo,days,rating}.jpg`.
Джерело — скріни v3 (`own/commandvibe/build/store-screenshots-v3/*-play-phone-*.png`, 03.12, збірка 9), шаблон `phone` з `align: center` (підпис по центру, як просив власник).

Перегенерувати: `python3 tools/cards.py content/commandvibe-site/cards.json` (PNG 1080×1920 у `png/`), потім стиснути до 720×1280, JPEG q82 → `jpg/` і скопіювати в sitelanding.
