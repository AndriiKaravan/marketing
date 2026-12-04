"""Change files: ads/changes/<id>.json with a list of operations, checked locally before any API call."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

TYPES = {'create_campaign', 'add_assets', 'remove_assets', 'set_geo', 'set_languages', 'pause',
         'enable', 'remove_campaign', 'set_budget', 'set_target'}
MAX_HEADLINE, MAX_DESCRIPTION = 30, 90
MAX_TEXTS, MAX_MEDIA = 5, 20
MAX_IMAGE_BYTES = 5 * 1024 * 1024
RATIOS = (1.91, 1.0, 0.8)
RATIO_TOLERANCE = 0.02


@dataclass
class Change:
    id: str
    root: Path
    operations: list


def load_change(path: Path) -> Change:
    path = Path(path)
    data = json.loads(path.read_text(encoding='utf-8'))
    return Change(id=path.stem, root=path.parent, operations=data.get('operations', []))


def validate(change: Change) -> list[str]:
    problems = []
    for index, op in enumerate(change.operations, 1):
        kind = op.get('type')
        if kind not in TYPES:
            problems.append(f'#{index}: unknown type {kind!r}')
            continue
        if kind != 'create_campaign' and not op.get('campaign'):
            problems.append(f'#{index} {kind}: no campaign')
        if kind in ('set_geo', 'set_languages'):
            ids = op.get('ids')
            if not ids or not all(isinstance(i, int) for i in ids):
                problems.append(f'#{index} {kind}: ids must be a non-empty list of numbers '
                                f'(empty geo means worldwide)')
        if kind in ('create_campaign', 'add_assets', 'remove_assets'):
            assets = op.get('assets', {}) if kind == 'create_campaign' else op
            problems += _asset_problems(index, assets, change.root, check_files=kind != 'remove_assets')
    return problems


def _asset_problems(index: int, assets: dict, root: Path, check_files: bool) -> list[str]:
    problems = []
    for field, limit in (('headlines', MAX_HEADLINE), ('descriptions', MAX_DESCRIPTION)):
        texts = assets.get(field, [])
        if len(texts) > MAX_TEXTS:
            problems.append(f'#{index}: {len(texts)} {field}, max {MAX_TEXTS}')
        problems += [f'#{index}: {field[:-1]} over {limit} chars ({len(t)}): {t}'
                     for t in texts if len(t) > limit]
    for field in ('images', 'youtube'):
        if len(assets.get(field, [])) > MAX_MEDIA:
            problems.append(f'#{index}: more than {MAX_MEDIA} {field}')
    if check_files:
        problems += [p for name in assets.get('images', []) for p in _image_problems(index, root / name, name)]
    return problems


def _image_problems(index: int, path: Path, name: str) -> list[str]:
    if not path.is_file():
        return [f'#{index}: image not found: {name}']
    if path.stat().st_size > MAX_IMAGE_BYTES:
        return [f'#{index}: image over 5 MB: {name}']
    with Image.open(path) as im:
        width, height = im.size
    ratio = width / height
    if not any(abs(ratio - r) / r <= RATIO_TOLERANCE for r in RATIOS):
        return [f'#{index}: image ratio {width}x{height} is not 1.91:1, 1:1 or 4:5: {name}']
    return []
