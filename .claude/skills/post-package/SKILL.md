---
name: post-package
description: Use whenever a post for Karavan Studio channels (LinkedIn EN/UA, Facebook page, Instagram, YouTube Shorts) has to be prepared from a hub draft — "зроби пакет поста", "підготуй пост на <дату>", a date from the hub's publication plan, or a new release that needs a post. Builds content/<date>-<slug>/ with post.md, cards and a validation pass, ready to show the hub.
---

# Пакет поста

Пакет — це все, що потрібно для публікації одного поста в усіх мережах: `content/YYYY-MM-DD-<slug>/` з `post.md`, `cards.json`, `images/`, `video/`. Хаб показує його власнику, і лише після «так» пакет іде в `publish`.

## Звідки брати
- План і дати: `mainprojectmanagement/marketing/2026-11-30-publication-plan-dec.md` (і наступні місячні плани).
- Тексти: `mainprojectmanagement/marketing/drafts/*.md` — EN + UA від хаба.
- Правила: `mainprojectmanagement/.claude/skills/publications/SKILL.md` — прочитай розділи 1, 2, 4 перед роботою.
- Скріни: теки `own/<app>/marketing/<version>/` (у duval — `store/raw/{uk,en}` для 1.1.1+).

## Кроки
1. **Факти на день публікації.** Перевір у `mainprojectmanagement/calendar/` і задачах, що описане вже в сторах. Чернетки пишуться наперед і старіють: «через два дні після…», номер версії, якої ще немає в сторі, — прибери або переформулюй. Запиши перевірку в `facts-checked:` у frontmatter.
2. **post.md** — секції `## LinkedIn EN`, `## LinkedIn UA`, `## Facebook UA`, `## Instagram UA`. Формат frontmatter — дивись `content/2026-12-01-duval-ministock/post.md` як зразок.
   - LinkedIn — канал студії: можна закінчити закликом студії (позиціонування — «застосунки для всіх платформ, сайти з інтеграцією сервісів і пристроїв, пристрої», технології не в першому рядку).
   - Facebook/Instagram — продуктові: лише продукт і посилання в стори, без продажу студії (користувачам студія нецікава, і це відштовхує).
   - Instagram: перший рядок — назва продукту, 3–5 речень, 5–8 хештегів, «посилання в профілі».
   - Посилання: `utm_source=<мережа>&utm_medium=social&utm_campaign=<id поста>` на сайт; для Google Play — `&referrer=` з тим самим (url-кодовано). Без цього тижневий звіт не побачить переходів.
   - `approved:` лиши порожнім — його ставиш лише після «так» власника, переданого хабом.
   - **Текст як для людини, не як від ШІ.** Кожен рядок проходить три питання: чи можна це уявити, чи можна це перевірити, чи міг би те саме написати конкурент (якщо так — перепиши конкретніше: екран, кнопка, число). Слова — ті, що в застосунку й у сторі: назва зі стору латиницею («Grain Calculator»), підписи полів і кнопок дослівно з екрана тієї мови, якою текст («Сміттєва домішка», «Прийняти» в UA; в EN — як в англійському інтерфейсі, «Take»). Числа — лише з джерела (стор, застосунок, коміт, `facts-checked`). `tools/package.py` попереджає про «ознаки ШІ»: тире між словами, «не X, а Y», питання-приманка в кінці, емодзі замість маркерів. Перепиши кожне, перш ніж показувати.
   - Хештеги про технології (#Flutter, #Dart, #NodeJS) — ніде: власник заборонив позиціонувати студію через технології.
3. **Картки** — скіл `brand-cards` (кольори продукту: `"palette": "duval" | "medvibe" | "commandvibe"` у `cards.json`) (`cards.json` → `python3 tools/cards.py content/<id>/cards.json`). Подивись результат очима (контактний аркуш), перш ніж показувати.
4. **Перевірка:** `python3 tools/package.py content/<id>` має сказати `OK`. Потім `marketing:brand-review` по текстах.
5. **Конфіденційність:** жодних реальних імен, телефонів, e-mail, медичних даних; тестові записи власника в кадрі — згадай хабу. Проєкти замовників — лише з `client-approved: true`.
6. **Коміт** і один рядок хабу (SendMessage): шлях до пакета, що змінено в чернетці і чому, що чекає.
