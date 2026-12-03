"""Weekly marketing report (Mondays): reach per published post + a GA4 utm section.

python3 -m tools.weekly_report 2026-11-30   → report/weekly_2026-11-30.md
Views and reach come from the Graph API and YouTube Data API (read-only). LinkedIn personal-post analytics needs a product
we do not have, so LinkedIn rows are marked «—». GA4 rows (sitelanding 475959577,
medvibe 531061983, by utm_campaign) are filled in by the agent through analytics-mcp.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from tools.publish import meta

ROOT = Path(__file__).resolve().parent.parent
LOG = 'published.json'
# Graph v23 rejects the old impression metrics (post_impressions*); these are the ones it accepts.
IG_METRICS = 'reach,views,likes,comments,saved,shares'
FB_POST_METRICS = 'post_media_view,post_total_media_view_unique'
FB_REEL_METRICS = 'fb_reels_total_plays,blue_reels_play_count,post_video_avg_time_watched'
YOUTUBE_VIDEOS = 'https://www.googleapis.com/youtube/v3/videos'


def record(post_root: Path, network: str, result_id: str, when: str | None = None) -> None:
    path = Path(post_root) / LOG
    entries = json.loads(path.read_text()) if path.exists() else []
    entries.append({'network': network, 'id': result_id,
                    'at': when or datetime.now().strftime('%Y-%m-%dT%H:%M')})
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=1))


def published_in_week(content: Path, monday: date) -> list[dict]:
    start, end = monday.isoformat(), (monday + timedelta(days=7)).isoformat()
    rows = []
    for log in sorted(Path(content).glob(f'*/{LOG}')):
        for entry in json.loads(log.read_text()):
            if start <= entry['at'][:10] < end:
                rows.append({'post': log.parent.name, **entry})
    return rows


def _values(body: dict) -> dict:
    # Some metrics come twice (lifetime and day); the daily row must not replace the lifetime total.
    values = {}
    for metric in (body or {}).get('data', []):
        if metric['name'] not in values or metric.get('period') == 'lifetime':
            values[metric['name']] = metric['values'][0]['value']
    return values


def _insights(transport, path: str, metrics: str, token: str) -> dict:
    return _values(transport.request('GET', f'{meta.GRAPH}/{path}', params={
        'metric': metrics, 'access_token': token}).body)


def _metrics(transport, row: dict, token: str, youtube_token: str = '',
             tiktok_token: str = '') -> tuple[str, str, str]:
    """Returns (views, reach, extra) for one published item."""
    network, item = row['network'], row['id']
    if network == 'instagram':
        values = _insights(transport, f'{item}/insights', IG_METRICS, token)
        extra = ', '.join(f'{k} {v}' for k, v in values.items() if k not in ('reach', 'views'))
        return str(values.get('views', '—')), str(values.get('reach', '—')), extra
    if network == 'facebook':
        values = _insights(transport, f'{item}/insights', FB_POST_METRICS, token)
        return (str(values.get('post_media_view', '—')),
                str(values.get('post_total_media_view_unique', '—')), '')
    if network == 'facebook_reel':
        values = _insights(transport, f'{item}/video_insights', FB_REEL_METRICS, token)
        seconds = round(values.get('post_video_avg_time_watched', 0) / 1000)
        return (str(values.get('fb_reels_total_plays', '—')), '—',
                f'перші {values.get("blue_reels_play_count", "—")}, середній перегляд {seconds} с')
    if network == 'youtube':
        items = (transport.request('GET', YOUTUBE_VIDEOS, headers={'Authorization': f'Bearer {youtube_token}'},
                                   params={'part': 'statistics', 'id': item}).body or {}).get('items') or []
        if not items:
            return '—', '—', 'відео видалено'
        stats = items[0]['statistics']
        return stats.get('viewCount', '—'), '—', f'likes {stats.get("likeCount", 0)}'
    if network == 'tiktok':
        from tools.publish import tiktok
        stats = tiktok.video_stats(transport, tiktok_token, item)
        if not stats:
            return '—', '—', 'ще чернетка у «Вхідних»'
        return (str(stats.get('view_count', '—')), '—',
                f'likes {stats.get("like_count", 0)}, comments {stats.get("comment_count", 0)}, '
                f'shares {stats.get("share_count", 0)}')
    return '—', '—', 'немає API статистики для особистих постів'


def render(monday: date, rows: list[dict], transport, token: str, youtube_token: str = '',
           tiktok_token: str = '') -> str:
    lines = [f'# Маркетинг: тиждень з {monday.isoformat()}', '',
             '## Охоплення постів', '', '| Пост | Мережа | Перегляди | Охоплення | Інше |', '|---|---|---|---|---|']
    for row in rows:
        try:
            views, reach, extra = _metrics(transport, row, token, youtube_token, tiktok_token)
        except Exception as error:  # one failed metric must not lose the whole report
            views, reach, extra = '—', '—', f'помилка: {error.__class__.__name__}'
        lines.append(f'| {row["post"]} | {row["network"]} | {views} | {reach} | {extra} |')
    if not rows:
        lines.append('| — | — | — | — | публікацій не було |')
    lines += ['', '## Переходи (GA4, utm_campaign = id поста)', '',
              '| Властивість | utm_campaign | Сесії | Нові користувачі | Ключові події |',
              '|---|---|---|---|---|',
              '| sitelanding 475959577 | … | … | … | generate_lead … |',
              '| medvibe 531061983 | … | … | … | … |', '',
              '_Заповнює агент через analytics-mcp (run_report, dimension sessionCampaignName)._', '',
              '## Висновок для хаба', '', '- …']
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    from tools.publish import http, secrets
    monday = date.fromisoformat(sys.argv[1])
    rows = published_in_week(ROOT / 'content', monday)
    transport = http.UrllibTransport()
    token = ''
    if any(r['network'] in ('instagram', 'facebook', 'facebook_reel') for r in rows):
        token = secrets.get_secret(meta.PAGE_TOKEN_SECRET)
    youtube_token = ''
    if any(r['network'] == 'youtube' for r in rows):
        from tools.publish import youtube
        youtube_token = youtube.access_token(transport, secrets.get_secret(youtube.CLIENT_SECRET),
                                             secrets.get_secret(youtube.REFRESH_SECRET))
    tiktok_token = ''
    if any(r['network'] == 'tiktok' for r in rows):
        from tools.publish import tiktok
        tiktok_token = tiktok.access_token(transport, secrets.get_secret(tiktok.CLIENT_KEY_SECRET),
                                           secrets.get_secret(tiktok.CLIENT_SECRET_SECRET),
                                           secrets.get_secret(tiktok.REFRESH_SECRET), save=secrets.put_secret)
    out = ROOT / 'report' / f'weekly_{monday.isoformat()}.md'
    out.write_text(render(monday, rows, transport, token, youtube_token, tiktok_token), encoding='utf-8')
    print(out)
