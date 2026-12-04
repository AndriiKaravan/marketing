"""CommandVibe ad for organizers, 9:16, voice Daryna Holub + own chord pad (see script.md): python3 content/2026-12-commandvibe-ad-organizers/build.py"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tools import reels  # noqa: E402
from tools.cards import PALETTES, end_card_html, quote_card, render_html  # noqa: E402

PALETTE = 'commandvibe'
NAME = 'CommandVibe'
PAD = PALETTES[PALETTE]['background'].lstrip('#')
RAW = ROOT / 'assets' / 'commandvibe' / '2026-12-ads' / 'uk'
ICON = ROOT / 'assets' / 'app-icons' / 'commandvibe.png'
APP_BG = 'F0F3F5'
VOICE_LEAD = 0.15
# The invite screen shows a live link and QR of the test group: blurred wherever it is on screen.
BLUR = [(40, 360, 1000, 200), (300, 1100, 500, 500)]
INVITE_FROM = 7.3  # seconds into the create_group recording when the invite screen appears
# The recordings show the app 948 px wide with light margins at the sides (x 66–1013) and no status bar.
APP_CROP = 'crop=948:1920:66:0'
STATUS_PAD = 84  # the clean status bar of the frame covers this band (64 px at the 726 px screen width)
# (source, start, length, duration, caption)
SEGMENTS = [
    ('commandvibe_feed_likes_uk.mp4', 0.3, 3.2, 3.2, 'Як залучити команду без зайвих зустрічей?'),
    ('commandvibe_create_group_uk.mp4', 0.5, 6.3, 3.6, 'Створіть групу для своєї команди'),
    ('commandvibe_create_group_uk.mp4', 9.0, 3.0, 3.0, 'Надішліть посилання в чат команди'),
    ('commandvibe_feed_likes_uk.mp4', 6.0, 7.0, 3.8, 'Щодня — нове фото-завдання для всіх'),
    ('commandvibe_ranking_uk.mp4', 2.0, 8.0, 3.8, 'Лайки й бали — рейтинг наживо'),
    (None, 0, 0, 3.0, None),
]


def _fit(src: Path, out: Path, blur: bool) -> Path:
    """Cuts the side margins off, leaves room for the status bar and blurs the invite link and QR."""
    chain = '[0:v]'
    if blur:
        parts = ['[0:v]split=' + str(len(BLUR) + 1) + '[base]' + ''.join(f'[b{i}]' for i in range(len(BLUR)))]
        last = 'base'
        for i, (x, y, w, h) in enumerate(BLUR):
            parts.append(f'[b{i}]crop={w}:{h}:{x}:{y},boxblur=24:3[k{i}]')
            parts.append(f"[{last}][k{i}]overlay={x}:{y}:enable='gte(t,{INVITE_FROM})'[o{i}]")
            last = f'o{i}'
        graph = ';'.join(parts) + f';[{last}]{APP_CROP},pad=948:1920+{STATUS_PAD}:0:{STATUS_PAD}:color=0x{APP_BG}[v]'
    else:
        graph = f'{chain}{APP_CROP},pad=948:1920+{STATUS_PAD}:0:{STATUS_PAD}:color=0x{APP_BG}[v]'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-filter_complex', graph, '-map', '[v]',
                    '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', str(out)], check=True)
    return out


def build() -> Path:
    images = HERE / 'images'
    quote_card(SEGMENTS[0][4], images / 'cover_ua.png', (1080, 1920), NAME, palette=PALETTE)
    end = render_html(end_card_html(NAME, ICON, (1080, 1920), stores='Google Play', palette=PALETTE),
                      images / 'end_ua.png', (1080, 1920))
    data = json.loads((HERE / 'audio' / 'marks_uk.json').read_text())
    marks, sentences = [m[1] for m in data['marks']], data['sentences']
    cues, t, starts = [], 0.0, []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        bg, top = reels.phone_layers(ICON, PALETTE, tmp / 'n', status_bg=f'#{APP_BG}')
        fitted = {}
        parts = []
        for i, (src, start, length, dur, caption) in enumerate(SEGMENTS):
            out = tmp / f'p{i}.mp4'
            starts.append(t + VOICE_LEAD)
            if src is None:
                parts.append(reels.still(end, out, dur, pad=PAD))
            else:
                key = (src, 'create_group' in src)
                if key not in fitted:
                    fitted[key] = _fit(RAW / src, tmp / f'f{len(fitted)}.mp4', blur=key[1])
                parts.append(reels.phone_clip(fitted[key], out, start, length, dur, bg, top))
                # Captions are the spoken sentence, shown from when it is said to the end of its shot.
                cues.append((t + VOICE_LEAD, t + dur - 0.1, sentences[i].rstrip('.')))
            t += dur
        video = reels.concat(parts, tmp / 'video.mp4')
        voice = reels.place_voice(HERE / 'audio' / 'voice_uk.mp3', marks, starts, tmp / 'voice.m4a')
        out = HERE / 'video' / 'commandvibe_organizers_uk.mp4'
        return reels.cut(video, out, cues, voice=voice, music=HERE / 'audio' / 'music_pad.m4a',
                         max_s=t, caption_position='header')


if __name__ == '__main__':
    print(build())
