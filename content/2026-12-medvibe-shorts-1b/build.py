"""medvibe Shorts #1, v2 in the phone layout (see script.md): python3 content/2026-12-medvibe-shorts-1b/build.py"""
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

PALETTE = 'medvibe'
NAME = 'MedVibe'
PAD = PALETTES[PALETTE]['background'].lstrip('#')
HOOK = 'Мама забуває пити ліки?'
RAW = HERE / 'raw'
# (kind, source, start, length, duration, unused (was crop_top), index of the sentence that starts here or None)
SEGMENTS = [
    # Hook on the strongest frame: the dose is marked, «Прийнято 1», progress 33 % (take 02.12).
    ('clip', 'frame3b_take3.mp4', 8.0, 3.0, 3.0, 90, 0),
    ('clip', 'frame2_add_medicine.mp4', 0.0, 12.0, 4.0, 90, 1),
    ('clip', 'frame2_add_medicine.mp4', 12.0, 16.0, 4.0, 90, None),
    # Status bar kept: the heads-up reminder banner slides over it.
    ('clip', 'frame3a_reminder_arrives.mp4', 13.5, 4.0, 4.0, 0, 2),
    # Re-shot 02.12: tapped before the due time, so the card never turns red «Пропущено».
    ('clip', 'frame3b_take3.mp4', 1.5, 4.5, 4.0, 90, 3),
    ('clip', 'frame3b_take3.mp4', 6.0, 3.0, 3.0, 90, None),
    ('end', None, 0, 0, 3.2, 0, 4),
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
    quote_card(HOOK, images / 'cover_ua.png', (1080, 1920), NAME, palette=PALETTE)
    end = end_card(NAME, ROOT / 'assets' / 'app-icons' / 'medvibe.png',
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
        icon = ROOT / 'assets' / 'app-icons' / 'medvibe.png'
        bg, top = reels.phone_layers(icon, PALETTE, Path(tmp) / 'n', status_bg='#F6F9FB')
        parts = []
        for i, (kind, src, start, length, dur, crop, _) in enumerate(SEGMENTS):
            out = Path(tmp) / f'p{i}.mp4'
            if kind == 'clip':
                # The real status bar is covered by a clean one (airplane icon where it is the proof).
                parts.append(reels.phone_clip(RAW / src, out, start, length, dur, bg, top))
            else:
                parts.append(reels.still(end, out, dur, pad=PAD))
        video = reels.concat(parts, Path(tmp) / 'video.mp4')
        voice = reels.place_voice(HERE / 'audio' / f'voice_{lang}.mp3', marks, voice_starts,
                                  Path(tmp) / 'voice.m4a')
        out = HERE / 'video' / f'medvibe_short1b_{lang}.mp4'
        out.parent.mkdir(exist_ok=True)
        return reels.cut(video, out, cues, voice=voice, music=HERE / 'audio' / 'music_pad.m4a',
                         max_s=total, caption_position='header')


if __name__ == '__main__':
    for language in sys.argv[1:] or ('uk',):
        print(build(language))
