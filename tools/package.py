"""Post package: reads content/<id>/post.md and checks it against network limits.

CLI: python3 tools/package.py content/<id>   — prints problems, exit 1 if any.
"""
from __future__ import annotations

import hashlib
import re
import sys
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

SECTIONS = {
    'LinkedIn EN': 'linkedin_en',
    'LinkedIn UA': 'linkedin_ua',
    'Facebook UA': 'facebook',
    'Instagram UA': 'instagram',
    'Facebook Reel UA': 'facebook_reel',
    'TikTok UA': 'tiktok',
}
TEXT_LIMITS = {'linkedin_en': 3000, 'linkedin_ua': 3000, 'facebook': 63206, 'instagram': 2200,
               'facebook_reel': 2200, 'tiktok': 2200}
INSTAGRAM_HASHTAGS = 30
INSTAGRAM_SLIDES = 10
INSTAGRAM_SIZE = (1080, 1350)
# Studio positioning (owner's rule 25.11): technologies never lead a post.
FORBIDDEN_IN_FIRST_LINE = ('flutter', 'node.js', 'nodejs')
# Bound to the post id and its content: a copied folder or an edit after «так» loses it.
APPROVAL = re.compile(r'^(\d{4}-\d{2}-\d{2}) owner via hub (\S+) sha:([0-9a-f]{12})$')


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


def content_hash(post: Post) -> str:
    digest = hashlib.sha256()
    for key in sorted(post.texts):
        digest.update(f'{key}\n{post.texts[key]}\n'.encode('utf-8'))
    media = sorted({rel for paths in post.images.values() for rel in paths}
                   | {post.meta.get(k) for k in ('youtube_video', 'instagram_reel', 'facebook_reel', 'tiktok_video')
                      if post.meta.get(k)})
    for rel in media:
        path = post.root / rel
        digest.update(rel.encode('utf-8'))
        digest.update(path.read_bytes() if path.exists() else b'missing')
    return digest.hexdigest()[:12]


def approval_line(post: Post, day: str) -> str:
    """The exact `approved:` value to write after the owner's «так» for this post as it is now."""
    return f'{day} owner via hub {post.id} sha:{content_hash(post)}'


def _valid_day(day: str) -> bool:
    try:
        datetime.strptime(day, '%Y-%m-%d')
        return True
    except ValueError:
        return False


def is_approved(post: Post) -> bool:
    match = APPROVAL.match(post.approved or '')
    return bool(match and _valid_day(match.group(1)) and match.group(2) == post.id
                and match.group(3) == content_hash(post))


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
    if 'instagram' in post.texts and not post.images.get('instagram') \
            and not post.meta.get('instagram_reel'):
        errors.append('instagram: no media (instagram_images or instagram_reel)')
    match = APPROVAL.match(post.approved or '')
    if post.approved and not (match and _valid_day(match.group(1))):
        errors.append("approved: must be 'YYYY-MM-DD owner via hub <id> sha:<hash>' "
                      '(python3 tools/package.py <dir> --approve-line)')
    return errors


_AI_TELLS = (
    (re.compile(r'\s—\s'), 'тире «—» між словами (у постах читається як ШІ; кома, крапка або двокрапка)'),
    (re.compile(r'\bне\b[^.!?\n]{1,60},\s*а\b|\bnot\b[^.!?\n]{1,60},\s*(?:it|but)\b', re.I),
     'контраст «не X, а Y» — скажіть прямо, що це'),
    (re.compile(r'(Що думаєте|А ви|Thoughts|What do you think)\??\s*$', re.I | re.M),
     'питання-приманка в кінці'),
    (re.compile(r'^\s*[\u2705\u2714\u27a1\U0001F449\U0001F525\u2b50]', re.M), 'емодзі замість маркерів списку'),
)


def ai_tells(text: str) -> list[str]:
    """Phrasing that makes a post read as machine-written; advisory, not a validation error."""
    return [message for pattern, message in _AI_TELLS if pattern.search(text)]


def youtube_upload_sheet(post: Post) -> str:
    """Markdown the owner copies from when uploading a Short by hand in YouTube Studio."""
    video = post.meta.get('youtube_video')
    if not video or not post.meta.get('youtube_title'):
        raise ValueError(f'{post.id}: needs youtube_video and youtube_title in post.md')
    tags = post.meta.get('youtube_tags') or []
    description = post.meta.get('youtube_description') or post.texts.get('instagram', '')
    return '\n'.join([
        f'# YouTube Short — {post.id}', '',
        'Upload by hand in YouTube Studio (API uploads stay private until the audit).', '',
        f'**File:** `{(post.root / video).resolve()}`', '',
        '**Title**', '```', post.meta['youtube_title'], '```', '',
        '**Description**', '```', description, '```', '',
        '**Tags**', '```', ', '.join(tags if isinstance(tags, list) else [tags]), '```', '',
        '**Settings:** Audience — not made for kids; Category — Science & Technology; '
        'Visibility — Public.', ''])


if __name__ == '__main__':
    if '--youtube-upload' in sys.argv:
        target = Path(sys.argv[1]) / 'upload.md'
        target.write_text(youtube_upload_sheet(load_post(Path(sys.argv[1]))), encoding='utf-8')
        print(target)
        sys.exit(0)
    if '--approve-line' in sys.argv:
        print(approval_line(load_post(Path(sys.argv[1])), datetime.now().strftime('%Y-%m-%d')))
        sys.exit(0)
    post = load_post(Path(sys.argv[1]))
    for key, body in post.texts.items():
        for tell in ai_tells(body):
            print(f'warning {key}: {tell}')
    problems = validate(post)
    for problem in problems:
        print(problem)
    print('OK' if not problems else f'{len(problems)} problem(s)')
    sys.exit(1 if problems else 0)
