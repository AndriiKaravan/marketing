"""Post package: reads content/<id>/post.md and checks it against network limits.

CLI: python3 tools/package.py content/<id>   — prints problems, exit 1 if any.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

SECTIONS = {
    'LinkedIn EN': 'linkedin_en',
    'LinkedIn UA': 'linkedin_ua',
    'Facebook UA': 'facebook',
    'Instagram UA': 'instagram',
}
TEXT_LIMITS = {'linkedin_en': 3000, 'linkedin_ua': 3000, 'facebook': 63206, 'instagram': 2200}
INSTAGRAM_HASHTAGS = 30
INSTAGRAM_SLIDES = 10
INSTAGRAM_SIZE = (1080, 1350)
# Studio positioning (owner's rule 25.11): technologies never lead a post.
FORBIDDEN_IN_FIRST_LINE = ('flutter', 'node.js', 'nodejs')
APPROVAL = re.compile(r'^\d{4}-\d{2}-\d{2} owner via hub$')


@dataclass
class Post:
    root: Path
    id: str
    date: str
    product: str
    images: dict[str, list[str]] = field(default_factory=dict)
    texts: dict[str, str] = field(default_factory=dict)
    approved: str | None = None
    meta: dict = field(default_factory=dict)


def _parse_value(raw: str):
    raw = raw.strip()
    if raw.startswith('[') and raw.endswith(']'):
        return [item.strip() for item in raw[1:-1].split(',') if item.strip()]
    return raw or None


def load_post(root: Path) -> Post:
    root = Path(root)
    text = (root / 'post.md').read_text(encoding='utf-8')
    match = re.match(r'^---\n(.*?)\n---\n(.*)$', text, re.S)
    if not match:
        raise ValueError(f'{root}/post.md: no frontmatter')
    meta = {}
    for line in match.group(1).splitlines():
        if ':' in line:
            key, value = line.split(':', 1)
            meta[key.strip()] = _parse_value(value)
    texts = {}
    for title, body in re.findall(r'^## (.+?)\n(.*?)(?=^## |\Z)', match.group(2), re.S | re.M):
        key = SECTIONS.get(title.strip())
        if key:
            texts[key] = body.strip()
    shared_linkedin = meta.get('linkedin_images') or []
    images = {
        'linkedin_en': meta.get('linkedin_en_images') or shared_linkedin,
        'linkedin_ua': meta.get('linkedin_ua_images') or shared_linkedin,
        'facebook': meta.get('facebook_images') or [],
        'instagram': meta.get('instagram_images') or [],
    }
    return Post(root=root, id=meta.get('id') or root.name, date=meta.get('date') or '',
                product=meta.get('product') or '', images=images, texts=texts,
                approved=meta.get('approved'), meta=meta)


def is_approved(post: Post) -> bool:
    return bool(post.approved and APPROVAL.match(post.approved))


def validate(post: Post) -> list[str]:
    errors = []
    for key, body in post.texts.items():
        limit = TEXT_LIMITS[key]
        if len(body) > limit:
            errors.append(f'{key}: {len(body)} chars, limit {limit}')
        first_line = body.splitlines()[0].lower() if body else ''
        if any(word in first_line for word in FORBIDDEN_IN_FIRST_LINE):
            errors.append(f'{key}: technology in the first line (studio positioning)')
    tags = re.findall(r'#\w+', post.texts.get('instagram', ''))
    if len(tags) > INSTAGRAM_HASHTAGS:
        errors.append(f'instagram: {len(tags)} hashtags, limit {INSTAGRAM_HASHTAGS}')
    if len(post.images.get('instagram', [])) > INSTAGRAM_SLIDES:
        errors.append(f'instagram: more than {INSTAGRAM_SLIDES} slides')
    for network, paths in post.images.items():
        for rel in paths:
            path = post.root / rel
            if not path.exists():
                errors.append(f'{network}: missing image {rel}')
                continue
            if network == 'instagram':
                with Image.open(path) as im:
                    if im.size != INSTAGRAM_SIZE:
                        errors.append(f'instagram: {rel} is {im.size[0]}x{im.size[1]}, '
                                      f'need {INSTAGRAM_SIZE[0]}x{INSTAGRAM_SIZE[1]}')
    if post.approved and not is_approved(post):
        errors.append("approved: must be 'YYYY-MM-DD owner via hub'")
    return errors


if __name__ == '__main__':
    problems = validate(load_post(Path(sys.argv[1])))
    for problem in problems:
        print(problem)
    print('OK' if not problems else f'{len(problems)} problem(s)')
    sys.exit(1 if problems else 0)
