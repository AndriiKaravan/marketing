"""medvibe Shorts #1 «Мама не забуде ліки»: python3 content/2026-12-medvibe-shorts-1/build.py"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from tools import reels  # noqa: E402
from tools.cards import end_card, quote_card  # noqa: E402

RAW = HERE / 'raw'
CROP = 90  # status bar shows the real time of recording
COVER = {'uk': 'Мама забуває пити ліки?', 'en': 'Does Mom forget her medicine?'}
# (kind, source, start, length, duration on the timeline)
SEGMENTS = [
    ('cover', None, 0, 0, 2.5),
    ('clip', 'frame2_add_medicine.mp4', 0, 24, 8.0),
    ('clip', 'frame3a_reminder_arrives.mp4', 13.0, 4.0, 5.5),
    ('clip', 'frame3b_mark_taken.mp4', 1.0, 7.0, 6.0),
    ('end', None, 0, 0, 3.0),
]
VOICE_LEAD = 0.2


def build(lang: str) -> Path:
    data = json.loads((HERE / 'audio' / f'marks_{lang}.json').read_text())
    marks = [m[1] for m in data['marks']]
    sentences = data['sentences']
    starts, ends, t = [], [], 0.0
    for *_, dur in SEGMENTS:
        starts.append(t + VOICE_LEAD)
        t += dur
        ends.append(t)
    images = HERE / 'images'
    cover = quote_card(COVER[lang], images / f'cover_{lang}.png', (1080, 1920), 'MedVibe')
    end = end_card('MedVibe', HERE.parents[1] / 'assets' / 'app-icons' / 'medvibe.png',
                   images / f'end_{lang}.png')
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, (kind, src, start, length, dur) in enumerate(SEGMENTS):
            out = Path(tmp) / f'p{i}.mp4'
            if kind == 'clip':
                parts.append(reels.clip(RAW / src, out, start, length, dur, crop_top=CROP))
            else:
                parts.append(reels.still(cover if kind == 'cover' else end, out, dur))
        video = reels.concat(parts, Path(tmp) / 'video.mp4')
        voice = reels.place_voice(HERE / 'audio' / f'voice_{lang}.mp3', marks, starts,
                                  Path(tmp) / 'voice.m4a')
        # Cover and end cards already carry their sentence as text, so only the middle is captioned.
        cues = [(starts[i], ends[i] - 0.2, sentences[i]) for i in range(1, len(SEGMENTS) - 1)]
        out = HERE / 'video' / f'medvibe_short1_{lang}.mp4'
        out.parent.mkdir(exist_ok=True)
        return reels.cut(video, out, cues, voice=voice, music=HERE / 'audio' / 'music_pad.m4a',
                         max_s=ends[-1])


if __name__ == '__main__':
    for language in sys.argv[1:] or ('uk', 'en'):
        print(build(language))
