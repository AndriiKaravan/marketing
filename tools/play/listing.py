"""Store listing files of one app: loading, Play limits, and the owner's approval bound to a content hash."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

PACKAGES = {'duval': 'com.amlltd.duval', 'medvibe': 'com.karavan.medvibe',
            'commandvibe': 'com.karavanstudio.commandvibe'}
LIMITS = {'title': 30, 'short_description': 80, 'full_description': 4000}
SHOTS_MIN, SHOTS_MAX = 2, 8
SIDE_MIN, SIDE_MAX = 320, 3840
SHOT_MAX_BYTES = 8 * 1024 * 1024
RECORDS = {'applied.json'}
APPROVAL = re.compile(r'^(\d{4}-\d{2}-\d{2}) owner (\S+) sha:([0-9a-f]{12})$')


class ListingError(ValueError):
    pass


@dataclass
class Listing:
    lang: str
    path: Path
    texts: dict
    screenshots: list[Path] | None


@dataclass
class App:
    name: str
    package: str
    root: Path
    listings: list[Listing] = field(default_factory=list)


def load_app(root: Path) -> App:
    root = Path(root)
    if root.name not in PACKAGES:
        raise ListingError(f'unknown app folder {root.name!r}; known: {", ".join(PACKAGES)}')
    app = App(root.name, PACKAGES[root.name], root)
    for path in sorted(root.glob('*.json')):
        if path.name in RECORDS:
            continue
        data = json.loads(path.read_text(encoding='utf-8'))
        shots = data.get('phone_screenshots')
        app.listings.append(Listing(
            lang=path.stem, path=path, texts={key: data.get(key, '') for key in LIMITS},
            screenshots=None if shots is None else [path.parent / name for name in shots]))
    return app


def validate(app: App) -> list[str]:
    problems = []
    if not app.listings:
        problems.append(f'{app.name}: no <lang>.json files')
    for item in app.listings:
        for key, limit in LIMITS.items():
            text = item.texts[key]
            if not text.strip():
                problems.append(f'{item.lang} {key}: empty')
            elif len(text) > limit:
                problems.append(f'{item.lang} {key}: {len(text)} chars, max {limit}')
        if item.screenshots is not None:
            problems += _shot_problems(item)
    return problems


def _shot_problems(item: Listing) -> list[str]:
    problems = []
    if not SHOTS_MIN <= len(item.screenshots) <= SHOTS_MAX:
        problems.append(f'{item.lang}: {len(item.screenshots)} phone screenshots, Play needs 2–8')
    for path in item.screenshots:
        if not path.is_file():
            problems.append(f'{item.lang}: screenshot not found: {path.name}')
            continue
        if path.stat().st_size > SHOT_MAX_BYTES:
            problems.append(f'{item.lang}: screenshot over 8 MB: {path.name}')
        with Image.open(path) as image:
            width, height = image.size
            kind = image.format
        if kind not in ('PNG', 'JPEG'):
            problems.append(f'{item.lang}: screenshot must be PNG or JPEG: {path.name}')
        if min(width, height) < SIDE_MIN or max(width, height) > SIDE_MAX \
                or max(width, height) > 2 * min(width, height):
            problems.append(f'{item.lang}: screenshot {width}x{height} breaks Play size rules: {path.name}')
    return problems


def content_hash(app: App) -> str:
    digest = hashlib.sha256()
    for item in app.listings:
        digest.update(item.lang.encode())
        digest.update(item.path.read_bytes())
        for path in item.screenshots or []:
            digest.update(path.read_bytes() if path.is_file() else b'<missing>')
    return digest.hexdigest()[:12]


def approval_line(app: App, day: str) -> str:
    return f'{day} owner {app.name} sha:{content_hash(app)}'


def is_approved(app: App) -> bool:
    path = app.root / 'approved.txt'
    if not path.is_file():
        return False
    match = APPROVAL.match(path.read_text(encoding='utf-8').strip())
    return bool(match) and match.group(2) == app.name and match.group(3) == content_hash(app)
