"""Money guard: budgets and target prices only with values the owner approved in ads/budgets.json."""
from __future__ import annotations

import json
from pathlib import Path

from tools.ads.changes import Change

_MONEY_FIELDS = {
    'create_campaign': ('daily_budget_usd', 'target_cpa_usd'),
    'set_budget': ('daily_budget_usd',),
    'set_target': ('target_cpa_usd',),
}


def load_budgets(path: Path) -> dict:
    path = Path(path)
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def check(change: Change, budgets: dict) -> list[str]:
    refusals = []
    for index, op in enumerate(change.operations, 1):
        fields = _MONEY_FIELDS.get(op.get('type'))
        if not fields:
            continue
        name = op.get('name') if op['type'] == 'create_campaign' else op.get('campaign')
        entry = budgets.get(name)
        if not entry or not str(entry.get('approved', '')).strip():
            refusals.append(f'#{index} {op["type"]}: no approved budget for {name!r} in ads/budgets.json')
            continue
        for field in fields:
            if not _same(op.get(field), entry.get(field)):
                refusals.append(f'#{index} {op["type"]} {name!r}: {field} {op.get(field)} '
                                f'differs from approved {entry.get(field)}')
    return refusals


def _same(a, b) -> bool:
    # Compared in micros, the unit Google receives: rounding to cents would let 0.2049 pass as 0.20.
    if a is None or b is None:
        return a is None and b is None
    try:
        return round(float(a) * 1_000_000) == round(float(b) * 1_000_000)
    except (TypeError, ValueError):
        return False
