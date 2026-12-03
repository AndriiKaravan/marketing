---
name: weekly-report
description: Use every Monday or whenever the hub or owner asks how the posts did — "тижневий звіт", "охоплення постів", "скільки переглядів", "статистика публікацій", "що дали публікації", "переходи з LinkedIn/Instagram", utm results. Collects views and reach from the Graph API and YouTube, GA4 sessions by utm_campaign (sitelanding 475959577, medvibe 531061983) and sends the hub a short summary.
---

# Тижневий звіт (понеділок)

Мета — бачити, які публікації приводять людей, що лишаються (правило хаба: користувачі за джерелом і утримання, а не лише кліки).

## Кроки
1. `CLOUDSDK_PYTHON=/opt/homebrew/bin/python3.12 python3 -m tools.weekly_report <понеділок, YYYY-MM-DD>` → `report/weekly_<дата>.md`: перегляди й охоплення кожної публікації тижня (з `content/*/published.json`).

   | Мережа | Перегляди | Охоплення | Інше |
   |---|---|---|---|
   | Instagram (пост і Reel) | `views` | `reach` | likes, comments, saved, shares |
   | Facebook пост | `post_media_view` | `post_total_media_view_unique` (lifetime) | — |
   | Facebook Reel (`video_insights`) | `fb_reels_total_plays` | — | `blue_reels_play_count` (перші), `post_video_avg_time_watched` (мс) |
   | YouTube Shorts (Data API, OAuth) | `viewCount` | — | likes |
   | TikTok (`video.list`) | `view_count` | — | likes, comments, shares; `publish_id` → `status/fetch` → `publicaly_available_post_id` → `video/query`; поки ролик у «Вхідних» — «ще чернетка» |
   | LinkedIn особистий | — | — | API немає: власник шле скріни «Аналітика» |

   Graph v23 відкидає старі `post_impressions*` («must be a valid insights metric») — не повертай їх. Метрика може прийти двічі (lifetime і day) — береться lifetime. Видалений пост дає «помилка»/«відео видалено» — це не збій. Помилка «Any of the pages_read_engagement…» — дозволи сторінки злетіли: власник відкриває Graph API Explorer (застосунок Karavan Studio Publisher, 8 дозволів з `read_insights`, `instagram_manage_insights`) і генерує токен заново.
2. **GA4** через analytics-mcp (`.mcp.json`): `run_report` для властивостей 475959577 (sitelanding) і 531061983 (medvibe), діапазон — тиждень, виміри `sessionCampaignName`, `sessionSource`, метрики `sessions`, `newUsers`, `keyEvents` (для сайту — `generate_lead`). `utm_campaign` = id поста. Заповни таблицю «Переходи».
3. **Висновок** — 2–3 рядки: що спрацювало, що ні, що змінити в наступних постах. Без вигаданих причин: мало даних — так і пиши.
4. Коміт звіту й один рядок хабу (SendMessage): шлях і головний висновок. Якщо `marketing:performance-report` доречний для місячного звіту — використовуй його поверх цих даних.
