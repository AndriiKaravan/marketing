---
name: weekly-report
description: Use every Monday or whenever the hub or owner asks how the posts did — "тижневий звіт", "охоплення постів", "що дали публікації", "переходи з LinkedIn/Instagram", utm results. Collects reach from the Graph API and GA4 sessions by utm_campaign (sitelanding 475959577, medvibe 531061983) and sends the hub a short summary.
---

# Тижневий звіт (понеділок)

Мета — бачити, які публікації приводять людей, що лишаються (правило хаба: користувачі за джерелом і утримання, а не лише кліки).

## Кроки
1. `python3 -m tools.weekly_report <понеділок минулого тижня, YYYY-MM-DD>` → `report/weekly_<дата>.md`: охоплення кожного опублікованого поста (з `content/*/published.json`). Instagram — reach, лайки, збереження; Facebook — унікальні покази; LinkedIn особистий — «—» (немає API статистики; власник може глянути вручну).
2. **GA4** через analytics-mcp (`.mcp.json`): `run_report` для властивостей 475959577 (sitelanding) і 531061983 (medvibe), діапазон — тиждень, виміри `sessionCampaignName`, `sessionSource`, метрики `sessions`, `newUsers`, `keyEvents` (для сайту — `generate_lead`). `utm_campaign` = id поста. Заповни таблицю «Переходи».
3. **Висновок** — 2–3 рядки: що спрацювало, що ні, що змінити в наступних постах. Без вигаданих причин: мало даних — так і пиши.
4. Коміт звіту й один рядок хабу (SendMessage): шлях і головний висновок. Якщо `marketing:performance-report` доречний для місячного звіту — використовуй його поверх цих даних.
