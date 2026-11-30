# Marketing Karavan Studio — Project Overview
**Дата оновлення:** 2026-11-30
**Версія документа:** 1.0 (старт: структура, генератор карток, пакети постів, автопостинг у dry-run)

## Загальна інформація
Вікно маркетолога Karavan Studio. Хаб `mainprojectmanagement` веде календар, план і «так» власника; цей проєкт готує пакети постів (тексти під кожну мережу + картки/каруселі/відео) і публікує через API **лише після «так» власника, переданого хабом**.
Канали: LinkedIn (особиста сторінка власника, EN + UA), один Instagram і одна Facebook-сторінка Karavan Studio, YouTube Shorts. Групи Facebook — вручну власником.

## Модулі
- `content/YYYY-MM-DD-<slug>/` — пакет поста: `post.md`, `images/`, `video/`, `cards.json` (опис слайдів для генератора).
- `tools/cards.py` — картки HTML/CSS → PNG через headless Chrome.
- `tools/package.py` — читання й перевірка `post.md` (ліміти мереж, файли, позначка «так»).
- `tools/publish/` — клієнти LinkedIn, Meta (Facebook Page, Instagram), YouTube; за замовчуванням dry-run.
- `assets/` — логотипи Karavan Studio.
- `report/` — звіти після робіт.

## Архітектура
Python 3 (stdlib + Pillow), тести `python3 -m unittest discover -s tests`. Без зовнішніх залежностей, крім Chrome і ffmpeg.

## API
Див. розділи нижче (заповнюються в міру готовності клієнтів).

## Моделі даних
`post.md`: frontmatter (`id`, `date`, `product`, `networks`, `approved`) + секції `## LinkedIn EN`, `## LinkedIn UA / Facebook`, `## Instagram UA`.
