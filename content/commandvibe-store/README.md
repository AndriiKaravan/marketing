# CommandVibe — графіка для сторів (30.11)

Рамки в стилі нового дизайну (скло, пастельні плями, знак CommandVibe з рейла застосунку) поверх скрінів `own/commandvibe/build/store-screenshots/` (знято на редизайні 30.11, вигадані люди). Розмір кожного файла = розмір вихідного скріна, як вимагає стор. Нічого не завантажено — вантажить власник.

| Тека | Пікселі | Куди |
|---|---|---|
| `<lang>/play-phone/` | 1080×1920 | Google Play — телефон |
| `<lang>/play-tablet-7/` | 1200×1920 | Google Play — планшет 7" |
| `<lang>/play-tablet-10/` | 1600×2560 | Google Play — планшет 10" |
| `<lang>/iphone-6.9/` | 1320×2868 | App Store — iPhone 6.9" |
| `<lang>/ipad-13/` | 2064×2752 | App Store — iPad 13" |
| `feature_graphic_uk.png`, `feature_graphic_en.png` | 1024×500 | Google Play — графіка для функції |

Порядок у сторі: today → feed → rating → days. Заголовки — з `own/commandvibe/docs/store/listing.md` (підзаголовок і опис), UA / EN:
- today — «Щодня — нове фото-завдання для команди» / "A new photo task for your team every day"
- feed — «Фото інших відкриваються, коли виконав сам» / "See others' photos once you've done yours"
- rating — «Бали й рейтинг оновлюються наживо» / "Points and a live rating"
- days — «Челендж на 1–4 тижні: календар гри» / "A 1–4 week challenge, day by day"
- feature graphic — «Командна гра з фото щодня» / "A daily photo game for teams"

Перегенерувати: `python3 tools/cards.py content/commandvibe-store/cards.json`.
