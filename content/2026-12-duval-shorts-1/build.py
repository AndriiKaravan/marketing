"""duval Shorts #1 «Залікова вага за 10 секунд»: python3 content/2026-12-duval-shorts-1/build.py"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from tools import reels  # noqa: E402

RAW = HERE / 'raw'
# (kind, source, start, length, duration on the timeline, cropped top px)
SEGMENTS = [
    ('cover', None, 0, 0, 2.5, 0),
    # The first second shows the red required-field frame.
    ('clip', '02_calc_input_result.mp4', 1.0, 16.0, 8.0, 90),
    ('clip', '02_calc_input_result.mp4', 17.0, 5.0, 5.0, 90),
    # Status bar kept: the airplane-mode icon is the proof of «без інтернету».
    ('clip', '03_offline_airplane.mp4', 0.0, 8.0, 6.0, 0),
    ('end', None, 0, 0, 3.0, 0),
]
VOICE_LEAD = 0.2


def build(lang: str = 'uk') -> Path:
    data = json.loads((HERE / 'audio' / f'marks_{lang}.json').read_text())
    marks = [m[1] for m in data['marks']]
    starts, ends, t = [], [], 0.0
    for seg in SEGMENTS:
        starts.append(t + VOICE_LEAD)
        t += seg[4]
        ends.append(t)
    suffix = 'ua' if lang == 'uk' else lang
    cover, end = HERE / 'images' / f'cover_{suffix}.png', HERE / 'images' / f'end_{suffix}.png'
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, (kind, src, start, length, dur, crop) in enumerate(SEGMENTS):
            out = Path(tmp) / f'p{i}.mp4'
            if kind == 'clip':
                parts.append(reels.clip(RAW / src, out, start, length, dur, crop_top=crop))
            else:
                parts.append(reels.still(cover if kind == 'cover' else end, out, dur))
        video = reels.concat(parts, Path(tmp) / 'video.mp4')
        voice = reels.place_voice(HERE / 'audio' / f'voice_{lang}.mp3', marks, starts,
                                  Path(tmp) / 'voice.m4a')
        # Cover and end cards already carry their sentence as text.
        cues = [(starts[i], ends[i] - 0.2, data['sentences'][i]) for i in range(1, len(SEGMENTS) - 1)]
        out = HERE / 'video' / f'duval_short1_{lang}.mp4'
        out.parent.mkdir(exist_ok=True)
        return reels.cut(video, out, cues, voice=voice, music=HERE / 'audio' / 'music_pad.m4a',
                         max_s=ends[-1])


if __name__ == '__main__':
    for language in sys.argv[1:] or ('uk',):
        print(build(language))
