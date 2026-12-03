# Marketing Karavan Studio — Project Overview
**Дата оновлення:** 2026-12-03
**Версія документа:** 2.2 (тижневий звіт: перегляди й охоплення за метриками Graph v23 — Instagram views/reach, Facebook post_media_view, FB Reels fb_reels_total_plays, YouTube viewCount; lifetime-значення переважає денне; мережа facebook_reel — Reels сторінки Facebook; Shorts: макет «телефон» — іконка застосунку, заголовок по центру, знак студії, чистий рядок стану, без панелі кнопок Android; YouTube Shorts публічні; YouTube Shorts одразу публічні; og:image і тексти нових сторінок сайту; набір скілів: reels-cut переписано — гачок-результат, 5 гачків, короткі субтитри caption_chunks, палітри продуктів cards.PALETTES; post-package — правила тексту й ai_tells; нові aso, studio-posts, site-seo; reels.clip заповнює прогалини кадрів запису телефона; ролики: монтаж за таймлайном reels.clip/still/concat/place_voice, TTS-aliases для назв, кінцевий кадр з іконкою застосунку cards.end_card — правило власника; YouTube знову вантажить автоматично приватним, власник відкриває в Studio; гейт AUDIT_PASSED і прапорець --allow-private-before-audit прибрано; upload.md — запасний шлях)

## Загальна інформація
Вікно маркетолога Karavan Studio. Хаб `mainprojectmanagement` веде календар, план і «так» власника; цей проєкт готує пакети постів (тексти під кожну мережу + картки/каруселі/відео) і публікує через API **лише після «так» власника, переданого хабом**.
Канали: LinkedIn (особиста сторінка власника, EN + UA), один Instagram і одна Facebook-сторінка Karavan Studio, YouTube Shorts. Групи Facebook — вручну власником.

## Модулі
- `content/YYYY-MM-DD-<slug>/` — пакет поста: `post.md`, `images/`, `video/`, `cards.json` (опис слайдів для генератора).
- `tools/cards.py` — картки HTML/CSS → PNG через headless Chrome; рамки телефона/планшета під будь-який розмір стору (масштаб від ширини), `feature` — Google Play 1024×500, `brand: commandvibe`.
- `tools/icons.py` — варіанти іконки застосунку: iOS 1024 без прозорості, Android adaptive (foreground у безпечній зоні 60 %, background, monochrome), веб 512 і maskable, превʼю домашнього екрана світле/темне.
- `tools/package.py` — читання й перевірка `post.md` (ліміти мереж, файли, позначка «так»).
- `tools/publish/` — клієнти LinkedIn, Meta (Facebook Page, Instagram), YouTube; за замовчуванням dry-run.
- `tools/tts.py`, `tools/reels.py` — Reels/Shorts: 1080×1920, ≤ 60 с, субтитри PNG-оверлеями (у локальному ffmpeg немає libass), голос Cloud TTS uk-UA/en-US з мітками речень (`say -v Lesya` — лише чернетки), музика −20 dB.
- `tools/weekly_report.py` — тижневий звіт (пн): `published.json` кожного поста (пише CLI після `--publish`) → перегляди й охоплення: Instagram і Facebook (пости й Reels) — Graph API v23, YouTube — Data API (OAuth), LinkedIn — вручну; GA4 за `utm_campaign` = id поста — агент через analytics-mcp (`.mcp.json`).
- `assets/` — логотипи Karavan Studio.
- `report/` — звіти після робіт.

## Архітектура
Python 3 (stdlib + Pillow), тести `python3 -m unittest discover -s tests`. Без зовнішніх залежностей, крім Chrome і ffmpeg.

## API
Публікація: `python3 -m tools.publish.cli content/<id> --network linkedin_en|linkedin_ua|facebook|instagram|youtube` — **dry-run за замовчуванням** (друкує запити, не читає секрети, нічого не надсилає). Справжня — `--publish --confirm-id <id>` і лише коли в `post.md` є `approved: YYYY-MM-DD owner via hub <id> sha:<hash>` (`python3 tools/package.py <dir> --approve-line`; хеш текстів і медіа — правка після «так» знімає дозвіл); повторна публікація в ту саму мережу — лише з `--republish`. Коди виходу: 0 ок, 1 пакет невалідний, 2 відмова воріт, 3 нема секрету, 4 помилка API.
- **LinkedIn** (особиста сторінка): `GET /v2/userinfo` → `POST /rest/images?action=initializeUpload` + `PUT` на кожну картинку → `POST /rest/posts` (multiImage), заголовок `LinkedIn-Version: 202610`; текст — little text (екранування, хештеги `{hashtag|\#|…}`). Секрет `linkedin-access-token` (60 днів).
- **Facebook Page**: `GET /me?fields=id,name,instagram_business_account` з токеном сторінки (сторінка Karavan Studio, Graph id 1481507348377938 (не profile.php?id=61596723076608), Instagram @karavanstudio.dev 17841407322028866 — інша сторінка чи інший Instagram → помилка до завантаження) → `POST /{page}/photos published=false` → `POST /{page}/feed attached_media[]`. Graph v23.0. POST-параметри — у тілі форми, не в URL.
- **Instagram**: `POST /{ig}/media` (картинки `is_carousel_item`, далі `CAROUSEL`; або `REELS` з `video_url`) → очікування `status_code=FINISHED` → `POST /{ig}/media_publish`. Картинки й відео — публічний URL `https://storage.googleapis.com/ks-hub-marketing-tmp/<post-id>/<file>` (бакет з публічним читанням, видалення через 1 день; завантаження лише перед публікацією — рішення хаба 30.11).
- **Facebook Reels** (`facebook_reel`): `POST /{page}/video_reels upload_phase=start` → `POST rupload.facebook.com/video-upload/v23.0/{video_id}` з заголовками `Authorization: OAuth <page token>`, `file_url: <публічний URL у бакеті>` → `POST /{page}/video_reels upload_phase=finish video_state=PUBLISHED description=…`.
- **YouTube**: refresh-токен → access-токен → resumable upload, `privacyStatus: public` (рішення власника 01.12: за відповіддю YouTube API Services публічні завантаження не потребують аудиту). Єдині ворота — `approved:` у пакеті. Запасний шлях — ручне завантаження за `upload.md` (`python3 tools/package.py <dir> --youtube-upload`). Аудит API подано 01.12.
- Статистика Meta потребує в токені ще `instagram_manage_insights` і `read_insights`; особисті пости LinkedIn — без API статистики.
- Секрети (лише Secret Manager `ks-hub-reports`): `linkedin-client-secret`, `linkedin-access-token`, `meta-app-secret`, `meta-user-token` (короткий, від власника) → setup зберігає безстроковий `meta-page-token`, `youtube-oauth-client`, `youtube-refresh-token` (scope `youtube.upload` + `youtube.readonly`; токен зберігається лише для каналу UCbKvTSXV5owWKFo9v-mtZ1A). gcloud запускається з `CLOUDSDK_PYTHON=/opt/homebrew/bin/python3.12`. Разовий вхід: `python3 -m tools.publish.setup linkedin|meta|youtube` — лише з власником.

## Моделі даних
`post.md`: frontmatter (`id`, `date`, `product`, `linkedin_en_images`/`linkedin_ua_images`/`facebook_images`/`instagram_images`, `youtube_video`, `youtube_title`, `instagram_reel`, `approved`) + секції `## LinkedIn EN`, `## LinkedIn UA`, `## Facebook UA`, `## Instagram UA`. Перевірка: `python3 tools/package.py content/<id>`.
