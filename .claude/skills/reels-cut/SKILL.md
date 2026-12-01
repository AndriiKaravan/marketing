---
name: reels-cut
description: Use whenever a short vertical video for Instagram Reels, YouTube Shorts or Facebook is needed from the owner's screen recording or a script — "зроби рілс", "шортс", "ролик з запису екрана", "озвуч сценарій", files dropped into video/. Produces 1080×1920 ≤60 s MP4 with burned-in UA/EN captions, Cloud TTS voice-over and quiet free-licence music, plus a cover.
---

# Reels / Shorts

Люди дивляться без звуку, тому субтитри вшиті й великі; перший кадр — проблема («Мама забула ліки?»), не логотип. Сценарії — `mainprojectmanagement/marketing/drafts/*-shorts.md`.

## Кроки
1. **Вхід:** запис екрана від власника → `content/<id>/video/raw/` (не комітиться). Сценарій розбий на речення — одне речення = один субтитр.
2. **Голос** (`tools/tts.py`):
   - фінальний — `tts.synthesize(UrllibTransport(), sentences, 'uk'|'en', out, aliases={'MedVibe': 'Медвайб'})` (aliases — як читати назви в UA: субтитри лишаються латиницею) → MP3 + мітки речень; `tts.cues_from_timepoints(...)` дає точний таймінг субтитрів. Це платні запити Cloud TTS у `ks-hub-reports` (копійки, але не ганяй у циклі).
   - чернетка для показу — `tts.draft_voice(sentences, out)` (`say -v Lesya`) + `tts.estimate_cues`. У публікацію чернеткий голос не йде.
   - UA і EN — окремі файли й окремі ролики.
3. **Музика:** лише з вільною ліцензією (YouTube Audio Library, Pixabay Music); запиши джерело й ліцензію в `post.md`. Гучність −20 dB під голосом.
4. **Монтаж:** `reels.cut(src, out, cues, voice=..., music=..., max_s=30)` → 1080×1920, ≤ 60 с (Reels краще 15–30 с). Субтитри — PNG-оверлеї (у локальному ffmpeg немає libass).
5. **Кінцевий кадр (правило власника 01.12):** завжди з іконкою застосунку — `cards.end_card('Grain Calculator', Path('assets/app-icons/duval.png'), out)`: велика іконка, назва, «Google Play · App Store». Іконку люди запам'ятовують і шукають у сторі. Іконки — `assets/app-icons/<product>.png` (1024, з репо продукту); нового продукту немає — скопіюй його AppIcon 1024.
6. **Обкладинка:** `cards.quote_card('Мама забула ліки?', out, size=(1080, 1920))`.
7. **Перевірка:** `ffprobe` — розмір 1080×1920, тривалість, є аудіо; переглянь 3 кадри (початок, середина, кінець) — субтитри не перекривають важливе на екрані.
8. У `post.md`: `instagram_reel: video/<file>.mp4`, `youtube_video`, `youtube_title`, `youtube_description`, `youtube_tags: [..]`. Далі — `publish` (YouTube вантажиться приватним, власник відкриває в Studio; запасний шлях — `--youtube-upload` → `upload.md`).
