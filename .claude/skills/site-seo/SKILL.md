---
name: site-seo
description: Use whenever a page of karavanstudio.dev is added or changed, a product page needs search or link-preview work, or the site's traffic is reviewed — "сторінка на сайті", "SEO", "превʼю посилання", "og:image", "структуровані дані", "llms.txt", "чому сайт не знаходять".
---

# Сайт karavanstudio.dev: люди, замовники, роботи, пошук

Код сайту — проєкт `own/sitelanding` (правки робить його вікно через хаб); маркетинг готує тексти, картинки й перевірку. Базовий аудит: `docs/research/2026-12-01-site-audit.md`.

## Чек-лист нової або зміненої сторінки
| Для кого | Перевірка |
|---|---|
| Пошук | `<title>` ≤60 символів з головним запитом; `meta description` ≤155 з користю; один `h1`; запит у першому абзаці словами людей (не нашими) |
| Превʼю в LinkedIn/Facebook/Telegram | `og:title`, `og:description`, `og:image` 1200×630 (робимо `tools/cards.py`, палітра продукту), `twitter:card=summary_large_image` |
| Роботи | `canonical`, `hreflang` uk/en/x-default, сторінка в `sitemap.xml` з `lastmod`; JSON-LD: `Organization` (головна), `SoftwareApplication` (сторінка застосунку: name, operatingSystem, applicationCategory, offers price 0, посилання на сторі), `FAQPage` (якщо є FAQ) |
| ШІ-асистенти | `llms.txt` у корені: хто ми, продукти, послуги, контакти — коротко, оновити при новій сторінці |
| Користувачі застосунку | кнопки обох сторів з utm/referrer; `<meta name="apple-itunes-app" content="app-id=…">`; ролик або скріни; `alt` у кожного скріна й іконки |
| Замовники | кейс з результатом лише перевіреними числами; шлях до `hire-me` з кожної сторінки |
| Швидкість | картинки ≤300 КБ (WebP або стиснений PNG), `width`/`height` у `<img>` |

## Як перевірити
- Локально: прочитати HTML (`grep` по тегах вище) у `own/sitelanding/public`.
- Живий сайт: `curl -s <url> | grep -E 'og:image|ld\+json|<title'`.
- Превʼю: інспектор LinkedIn (Post Inspector), Facebook Sharing Debugger; структуровані дані: Google Rich Results Test.
- Трафік: GA4 (`analytics-mcp`, property 475959577) — канали і сторінки входу за 28/90 днів; з пошуку — «Organic Search».

## Результат
Таблиця «сторінка → що не так → як виправити» і готові тексти/картинки для вікна sitelanding. Без правок чужого проєкту.
