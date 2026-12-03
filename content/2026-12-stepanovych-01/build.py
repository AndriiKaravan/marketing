"""Степанович, серія 1 «Завтра буде» (see script.md): python3 content/2026-12-stepanovych-01/build.py"""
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
from tools.cards import PALETTES, end_card, quote_card  # noqa: E402

PALETTE = 'duval'
NAME = 'Grain Calculator'
ICON = ROOT / 'assets' / 'app-icons' / 'duval.png'
PAD = PALETTES[PALETTE]['background'].lstrip('#')
SCENES = HERE / 'images' / 'scenes'
RAW = ROOT / 'content' / '2026-12-duval-shorts-1b' / 'raw'
# (kind, source, start/zoom-from, length/zoom-to, duration, pan, index of the sentence that starts here or None)
SEGMENTS = [
    ('scene', 's1_call_2.png', 1.0, 1.14, 4.1, (0.0, -0.4), 0),
    ('scene', 's2_night_1.png', 1.04, 1.15, 6.0, (0.5, 0.0), 1),
    ('scene', 's3_phone_1.png', 1.0, 1.1, 2.9, (0.0, -0.3), 2),
    ('clip', '02_calc_input_result.mp4', 3.0, 12.0, 3.0, None, 3),
    ('clip', '02_calc_input_result.mp4', 17.3, 3.0, 2.8, None, None),
    ('end', None, 0, 0, 6.3, None, 4),
]
VOICE_LEAD = 0.15


def _timeline():
    starts, t = [], 0.0
    for seg in SEGMENTS:
        starts.append(t)
        t += seg[4]
    return starts, t


def build(lang: str = 'uk') -> Path:
    data = json.loads((HERE / 'audio' / f'marks_{lang}.json').read_text())
    marks, sentences = [m[1] for m in data['marks']], data['sentences']
    seg_starts, total = _timeline()
    say_at = {seg[6]: i for i, seg in enumerate(SEGMENTS) if seg[6] is not None}
    voice_starts = [seg_starts[say_at[n]] + VOICE_LEAD for n in range(len(sentences))]
    images = HERE / 'images'
    quote_card('Степанович. Серія 1: Завтра буде', images / 'cover_ua.png', (1080, 1920), NAME, palette=PALETTE)
    end = end_card(NAME, ICON, images / 'end_ua.png', palette=PALETTE)
    voice_file = HERE / 'audio' / f'voice_{lang}.mp3'
    voice_length = float(subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(voice_file)],
        capture_output=True, text=True, check=True).stdout)
    cues = []
    for n, sentence in enumerate(sentences):
        first = say_at[n]
        if SEGMENTS[first][0] == 'end':
            continue  # the end card carries its own text; the bridge line is heard, not shown
        last = say_at.get(n + 1, len(SEGMENTS)) - 1
        span_end = seg_starts[last] + SEGMENTS[last][4] - 0.15
        spoken = (marks[n + 1] if n + 1 < len(marks) else voice_length) - marks[n]
        chunks = reels.caption_chunks(sentence, voice_starts[n], voice_starts[n] + spoken, max_words=12)
        chunks[-1] = (chunks[-1][0], max(chunks[-1][1], span_end), chunks[-1][2])
        cues += chunks
    with tempfile.TemporaryDirectory() as tmp:
        overlay = reels.scene_overlay(ICON, PALETTE, Path(tmp) / 'overlay.png')
        bg, top = reels.phone_layers(ICON, PALETTE, Path(tmp) / 'n', status_bg='#E5E5E5')
        parts = []
        for i, (kind, src, a, b, dur, pan, _) in enumerate(SEGMENTS):
            out = Path(tmp) / f'p{i}.mp4'
            if kind == 'scene':
                parts.append(reels.ken_burns(SCENES / src, out, dur, zoom=(a, b), pan=pan, overlay=overlay))
            elif kind == 'clip':
                # Recorded before the Samsung switched to gestures: cut its 135 px Android button bar.
                parts.append(reels.phone_clip(RAW / src, out, a, b, dur, bg, top, crop_bottom=135))
            else:
                parts.append(reels.still(end, out, dur, pad=PAD))
        video = reels.concat(parts, Path(tmp) / 'video.mp4')
        voice = reels.place_voice(voice_file, marks, voice_starts, Path(tmp) / 'voice.m4a')
        out = HERE / 'video' / f'stepanovych_01_{lang}.mp4'
        out.parent.mkdir(exist_ok=True)
        return reels.cut(video, out, cues, voice=voice, music=HERE / 'audio' / 'music_pad.m4a',
                         max_s=total, caption_position='header')


if __name__ == '__main__':
    for language in sys.argv[1:] or ('uk',):
        print(build(language))
