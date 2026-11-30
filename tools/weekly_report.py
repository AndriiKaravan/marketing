"""Weekly marketing report (Mondays): reach per published post + a GA4 utm section.

python3 -m tools.weekly_report 2026-11-30   → report/weekly_2026-11-30.md
Reach comes from the Graph API (read-only). LinkedIn personal-post analytics needs a product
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
IG_METRICS = 'reach,likes,comments,saved,shares'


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
    return {m['name']: m['values'][0]['value'] for m in (body or {}).get('data', [])}


def _metrics(transport, row: dict, token: str) -> tuple[str, str]:
    if row['network'] == 'instagram':
        values = _values(transport.request('GET', f'{meta.GRAPH}/{row["id"]}/insights', params={
            'metric': IG_METRICS, 'access_token': token}).body)
        extra = ', '.join(f'{k} {v}' for k, v in values.items() if k != 'reach')
        return str(values.get('reach', '—')), extra
    if row['network'] == 'facebook':
        values = _values(transport.request('GET', f'{meta.GRAPH}/{row["id"]}/insights', params={
            'metric': 'post_impressions_unique', 'access_token': token}).body)
        return str(values.get('post_impressions_unique', '—')), ''
    return '—', 'немає API статистики для особистих постів'


def render(monday: date, rows: list[dict], transport, token: str) -> str:
    lines = [f'# Маркетинг: тиждень з {monday.isoformat()}', '',
             '## Охоплення постів', '', '| Пост | Мережа | Охоплення | Інше |', '|---|---|---|---|']
    for row in rows:
        try:
            reach, extra = _metrics(transport, row, token)
        except Exception as error:  # one failed metric must not lose the whole report
            reach, extra = '—', f'помилка: {error.__class__.__name__}'
        lines.append(f'| {row["post"]} | {row["network"]} | {reach} | {extra} |')
    if not rows:
        lines.append('| — | — | — | публікацій не було |')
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
    if any(r['network'] in ('instagram', 'facebook') for r in rows):
        _, token, _ = meta.page_context(transport, secrets.get_secret(meta.USER_TOKEN_SECRET))
    out = ROOT / 'report' / f'weekly_{monday.isoformat()}.md'
    out.write_text(render(monday, rows, transport, token), encoding='utf-8')
    print(out)
