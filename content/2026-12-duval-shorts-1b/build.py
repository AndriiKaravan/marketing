"""duval Shorts #1 «Залікова вага за секунди» (see script.md): python3 content/2026-12-duval-shorts-1b/build.py"""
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
PAD = PALETTES[PALETTE]['background'].lstrip('#')
HOOK = '25 000 кг ріпаку → 22 892,64 кг залікової'
RAW = HERE / 'raw'
# (kind, source, start, length, duration, unused (was crop_top), index of the sentence that starts here or None)
SEGMENTS = [
    ('clip', '02_calc_input_result.mp4', 18.0, 3.0, 3.6, 90, 0),
    ('clip', '02_calc_input_result.mp4', 3.0, 2.0, 2.0, 90, 1),
    ('clip', '02_calc_input_result.mp4', 5.0, 10.0, 3.5, 90, None),
    ('clip', '02_calc_input_result.mp4', 15.0, 2.5, 2.5, 90, 2),
    ('clip', '02_calc_input_result.mp4', 17.5, 3.0, 3.6, 90, 3),
    # Status bar kept: the airplane icon is the proof of «без інтернету».
    ('clip', '03_offline_airplane.mp4', 0.0, 3.0, 3.0, 0, 4),
    ('clip', '03_offline_airplane.mp4', 3.0, 3.0, 3.0, 0, None),
    ('end', None, 0, 0, 3.2, 0, 5),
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
    quote_card(HOOK, images / 'cover_ua.png', (1080, 1920), 'Grain Calculator', palette=PALETTE)
    end = end_card('Grain Calculator', ROOT / 'assets' / 'app-icons' / 'duval.png',
                   images / 'end_ua.png', palette=PALETTE)
    voice_length = float(subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
         str(HERE / 'audio' / f'voice_{lang}.mp3')], capture_output=True, text=True, check=True).stdout)
    cues = []
    for n, sentence in enumerate(sentences):
        first = say_at[n]
        if SEGMENTS[first][0] == 'end':
            continue  # the end card already carries the name and the stores
        last = say_at.get(n + 1, len(SEGMENTS)) - 1
        span_end = seg_starts[last] + SEGMENTS[last][4] - 0.15
        # Captions repeat exactly what is said, timed to the speech; the last phrase stays up.
        spoken = (marks[n + 1] if n + 1 < len(marks) else voice_length) - marks[n]
        chunks = reels.caption_chunks(sentence, voice_starts[n], voice_starts[n] + spoken, max_words=12)
        chunks[-1] = (chunks[-1][0], max(chunks[-1][1], span_end), chunks[-1][2])
        cues += chunks
    with tempfile.TemporaryDirectory() as tmp:
        icon = ROOT / 'assets' / 'app-icons' / 'duval.png'
        bg, top = reels.phone_layers(icon, PALETTE, Path(tmp) / 'n', status_bg='#E5E5E5')
        _, top_air = reels.phone_layers(icon, PALETTE, Path(tmp) / 'a', status_bg='#E5E5E5', airplane=True)
        parts = []
        for i, (kind, src, start, length, dur, crop, _) in enumerate(SEGMENTS):
            out = Path(tmp) / f'p{i}.mp4'
            if kind == 'clip':
                # The real status bar is covered by a clean one (airplane icon where it is the proof).
                parts.append(reels.phone_clip(RAW / src, out, start, length, dur, bg, top_air if src == '03_offline_airplane.mp4' else top))
            else:
                parts.append(reels.still(end, out, dur, pad=PAD))
        video = reels.concat(parts, Path(tmp) / 'video.mp4')
        voice = reels.place_voice(HERE / 'audio' / f'voice_{lang}.mp3', marks, voice_starts,
                                  Path(tmp) / 'voice.m4a')
        out = HERE / 'video' / f'duval_short1b_{lang}.mp4'
        out.parent.mkdir(exist_ok=True)
        return reels.cut(video, out, cues, voice=voice, music=HERE / 'audio' / 'music_pad.m4a',
                         max_s=total, caption_position='header')


if __name__ == '__main__':
    for language in sys.argv[1:] or ('uk',):
        print(build(language))
