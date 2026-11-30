"""Reels/Shorts from the owner's screen recordings: 9:16, burned-in captions, voice + quiet music.

Local ffmpeg has no libass/drawtext, so captions are transparent PNG overlays.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1920
MAX_SECONDS = 60
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
MUSIC_DB = -20


def _wrap(draw, text: str, font, max_w: int) -> list[str]:
    lines, current = [], ''
    for word in text.split():
        trial = f'{current} {word}'.strip()
        if draw.textlength(trial, font=font) <= max_w or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    return lines + [current] if current else lines


def render_caption(text: str, out: Path, size: int = 62) -> Path:
    """Caption block in the lower third, above the Reels UI controls."""
    image = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT, size)
    lines = _wrap(draw, text, font, WIDTH - 200)
    line_h = round(size * 1.25)
    box_h = line_h * len(lines) + 60
    top = round(HEIGHT * 0.72) - box_h // 2
    draw.rounded_rectangle((70, top, WIDTH - 70, top + box_h), radius=28, fill=(19, 27, 46, 200))
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        draw.text(((WIDTH - w) / 2, top + 30 + i * line_h), line, font=font, fill=(255, 255, 255, 255))
    image.save(out)
    return Path(out)


def cut(src: Path, out: Path, cues: list[tuple[float, float, str]], voice: Path | None = None,
        music: Path | None = None, max_s: float = MAX_SECONDS) -> Path:
    if max_s > MAX_SECONDS:
        raise ValueError(f'Reels/Shorts are capped at {MAX_SECONDS} s')
    with tempfile.TemporaryDirectory() as tmp:
        inputs = ['-i', str(src)]
        captions = []
        for i, (_, _, text) in enumerate(cues):
            captions.append(render_caption(text, Path(tmp) / f'c{i}.png'))
            inputs += ['-i', str(captions[-1])]
        graph = [f'[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,'
                 f'pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=0xF4F6FA,setsar=1,fps=30[v0]']
        last = 'v0'
        for i, (start, end, _) in enumerate(cues):
            graph.append(f"[{last}][{i + 1}:v]overlay=0:0:enable='between(t,{start},{end})'[v{i + 1}]")
            last = f'v{i + 1}'
        audio_map = []
        next_input = len(cues) + 1
        if voice:
            inputs += ['-i', str(voice)]
            voice_idx, next_input = next_input, next_input + 1
            if music:
                inputs += ['-stream_loop', '-1', '-i', str(music)]
                graph.append(f'[{next_input}:a]volume={MUSIC_DB}dB[m];'
                             f'[{voice_idx}:a][m]amix=inputs=2:duration=first:normalize=0[a]')
                audio_map = ['-map', '[a]']
            else:
                audio_map = ['-map', f'{voice_idx}:a']
        cmd = ['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(graph),
               '-map', f'[{last}]', *audio_map, '-t', str(max_s), '-c:v', 'libx264',
               '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '20', '-c:a', 'aac',
               '-b:a', '160k', '-movflags', '+faststart', str(out)]
        subprocess.run(cmd, check=True, capture_output=True)
    return Path(out)
