# Marketing Karavan Studio — старт: картки, пакети постів, автопостинг

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Проєкт маркетолога, що з чернеток хаба збирає готові пакети постів (тексти під мережі + картки/каруселі) і публікує їх через API лише після «так» власника.

**Architecture:** Python 3 (stdlib + Pillow, вже встановлені), тести — `unittest` (pytest немає). Картки — HTML/CSS-шаблони (скло, пастельні плями CommandVibe), рендер у PNG через headless Chrome. Клієнти мереж — `urllib`, токени лише з `gcloud secrets versions access` у пам'ять; за замовчуванням dry-run.

**Tech Stack:** Python 3.9+, Pillow 11, Google Chrome headless, ffmpeg, gcloud.

**Spec:** `mainprojectmanagement/tasks/marketing/2026-11-30-publishing-setup.md` (+ `marketing/autopost-setup.md`, `marketing/2026-11-30-publication-plan-dec.md`, `.claude/skills/publications/SKILL.md` у хабі).

## Global Constraints
- Публікація — лише з `--publish` **і** `approved:` у frontmatter `post.md` (ставиться тільки після «так» власника, переданого хабом). Без цього — відмова.
- Токени — лише Secret Manager `ks-hub-reports` (`linkedin-client-secret`, `linkedin-access-token`, `meta-app-secret`, `meta-user-token`, `meta-page-token`, `youtube-refresh-token`); ніколи у файлах, логах, виводі dry-run.
- Позиціонування: «застосунки для всіх платформ, сайти з інтеграцією сервісів і пристроїв, пристрої» — не «Flutter+Node» у заголовку.
- Факти — правдиві на день публікації; без даних користувачів, медичних даних, деталей вразливостей; замовники — лише `client-approved: true`.
- Формати: Instagram-карусель 1080×1350; LinkedIn 1200×627 і 1080×1080; Reels/Shorts 1080×1920, ≤ 60 с, вшиті субтитри UA.
- Стиль: світле тло `#F4F6FA`, плями `#F6B8D4 #B7DDF5 #FBD98B`, акцент `#4B39C9`, текст `#131B2E`/`#475169`, скло (радіус 20, межа 1 px), логотип `own/sitelanding/public/images/k_logo.png`.

## Review Focus
- Довгий рядок заголовка (UA довший за EN) — текст не вилазить за картку: шрифт зменшується до мінімуму, далі перенос. Тест у Task 2.
- Пост без `approved:` або з `approved:` для іншого id — публікація відмовляє з кодом ≠ 0, жодного мережевого виклику. Тест у Task 4.
- Відсутній секрет / нема gcloud — зрозуміла помилка без друку токена. Тест у Task 4.
- Instagram-підпис > 2200 символів або > 30 хештегів; LinkedIn > 3000 — валідатор пакета ловить до показу. Тест у Task 3.
- Скрін не 9:19.x (iPad, обрізаний) — рамка телефона масштабує з полями, без спотворення. Тест у Task 2.

---

### Task 1: Структура проєкту (фаза A, сьогодні)
**Files:** Create `content/`, `tools/`, `tests/`, `report/`, `.agents/rules/project-overview.md`, `README.md`, `.gitignore` (`content/*/video/raw/`, `*.mp4` > оригінали, `__pycache__`).
- [ ] Створити теки й overview (розділи: Загальна інформація, Модулі, Архітектура, API, Моделі даних), коміт.

### Task 2: Генератор карток `tools/cards.py` (фаза A)
**Interfaces — Produces:**
- `render_html(html: str, out: Path, size: tuple[int,int]) -> Path` — headless Chrome `--screenshot`.
- `phone_slide(screenshot: Path, headline: str, out: Path, size=(1080,1350), product: str|None=None) -> Path` — скрін у рамці телефона + рядок великим шрифтом, назва продукту зверху.
- `quote_card(text: str, out: Path, size=(1080,1080), byline: str="Karavan Studio") -> Path`
- `before_after(before: str, after: str, title: str, out: Path, size=(1200,627)) -> Path`
- `fit_font_size(text: str, max_px: int, min_px: int, box_w: int, lines: int) -> int`
- CLI: `python3 tools/cards.py <spec.json>` — список слайдів поста.
- [ ] Тести `tests/test_cards.py`: розмір PNG = заданому; `fit_font_size` для 80-символьного UA рядка < max і ≥ min; скрін 1536×2048 (iPad) не спотворюється (співвідношення сторін у рамці збережено ±1 %).
- [ ] Реалізація, прогін, коміт.

### Task 3: Пакет поста `tools/package.py` (фаза A)
**Interfaces — Produces:** `load_post(dir: Path) -> Post` (frontmatter + секції `## LinkedIn EN`, `## LinkedIn UA / Facebook`, `## Instagram UA`), `validate(post: Post) -> list[str]` (ліміти, наявність зображень, заборонені слова позиціонування в першому рядку, `approved` формат `YYYY-MM-DD by owner via hub`).
- [ ] Тести: ліміти IG 2200/30 хештегів, LinkedIn 3000; відсутній файл картинки → помилка.
- [ ] Реалізація, коміт.

### Task 4: Пакети 01.12 duval і 03.12 medvibe (фаза A/B)
- [ ] `content/2026-12-01-duval-ministock/`: тексти з `drafts/2026-11-27-duval-1-1-1-product.md`, без «через два дні після 1.1.0» (1.1.1 у сторах з 27.11, 1.1.2 на перевірці) — без номера версії в гачку; UA хештеги без `#Flutter`; карусель 4–5 слайдів зі `screenshots/*_uk.png`; LinkedIn 1200×627. `brand-review`, `validate`, показ хабу до 21:00.
- [ ] `content/2026-12-03-medvibe-1-0-9/`: тексти з чернетки; картки — коли вікно medvibe покладе скріни в `own/medvibe/marketing/1.0.9/`; до того — LinkedIn-картка-цитата.

### Task 5: Автопостинг `tools/publish/` (фаза C)
**Files:** `secrets.py` (`get_secret(name) -> str`, через `gcloud secrets versions access latest --project ks-hub-reports`), `linkedin.py`, `meta.py` (FB Page photo/album post, IG image/carousel/Reels через `image_url`/`video_url`), `youtube.py` (resumable upload, privacyStatus `private` до аудиту), `gcs.py` (публічний URL `storage.googleapis.com/ks-hub-marketing-tmp/<post-id>/<file>`, бакет з публічним читанням і видаленням через 1 день, завантаження лише перед публікацією — рішення хаба 30.11, замінило signed URL), `publish.py` CLI: `publish.py <post-dir> --network linkedin|facebook|instagram|youtube [--publish]`.
- [ ] Тести з фейковим транспортом: dry-run не викликає `get_secret` і мережу, друкує план запитів без токенів; `--publish` без `approved` → exit 2; помилка секрету — повідомлення без значення.
- [ ] Реалізація; перевірка справжніх токенів — лише read-запитами (`/me`, `/{page-id}?fields=name`), коли власник створить секрети.

### Task 6: Reels/Shorts `tools/reels.py` (фаза D)
`cut(src: Path, srt: Path, out: Path, max_s=60)` — ffmpeg: 1080×1920 (pad/scale), вшиті субтитри, обкладинка першим кадром із заголовком (через `cards.render_html`). Тест: тривалість ≤ 60, розмір 1080×1920 на синтетичному відео.
Доповнення хаба 30.11: озвучення — Google Cloud TTS (uk-UA, en-US) у `ks-hub-reports`; субтитри з тексту сценарію з таймінгом за мітками TTS; фонова музика лише вільної ліцензії; мікс ffmpeg; UA і EN — окремі файли; `say -v Lesya` — лише чернетки.

### Task 7: Тижневий звіт `tools/weekly_report.py` + шаблон (фаза D)
Шаблон `report/templates/weekly.md`; збір охоплень із API мереж (read-only) і GA4 utm (sitelanding 475959577, medvibe 531061983) через analytics-mcp; `.mcp.json` як у хабі.

### Task 8: Скіли проєкту (фаза D)
`anthropic-skills:skill-creator`: post-package, brand-cards, publish (ворота «так»), reels-cut, weekly-report.
