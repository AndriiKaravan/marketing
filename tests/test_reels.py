from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools import reels, tts


def probe(path: Path) -> dict:
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                          'stream=codec_type,width,height:format=duration', '-of', 'json', str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def synth_video(path: Path, seconds: float, size: str = '720x1280') -> Path:
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    f'testsrc=size={size}:rate=30:duration={seconds}', '-pix_fmt', 'yuv420p',
                    str(path)], check=True)
    return path


def synth_audio(path: Path, seconds: float, freq: int = 440) -> Path:
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    f'sine=frequency={freq}:duration={seconds}', str(path)], check=True)
    return path


class SsmlTest(unittest.TestCase):
    def test_should_mark_each_sentence_and_escape(self):
        ssml = tts.build_ssml(['Мама забула ліки?', 'A & B <ok>'])
        self.assertEqual(ssml, '<speak><mark name="s0"/>Мама забула ліки? '
                               '<mark name="s1"/>A &amp; B &lt;ok&gt; </speak>')


class CuesTest(unittest.TestCase):
    def test_cues_should_run_from_mark_to_next_mark_and_last_to_end(self):
        cues = tts.cues_from_timepoints(['a', 'b'], [('s0', 0.1), ('s1', 1.5)], total=3.0)
        self.assertEqual(cues, [(0.1, 1.5, 'a'), (1.5, 3.0, 'b')])

    def test_estimated_cues_should_split_by_text_length(self):
        cues = tts.estimate_cues(['aa', 'aaaaaa'], total=4.0)
        self.assertEqual(cues, [(0.0, 1.0, 'aa'), (1.0, 4.0, 'aaaaaa')])


class SynthesizeTest(unittest.TestCase):
    def test_should_write_audio_and_return_marks_with_billing_project(self):
        import base64
        from tools.publish import http
        sent = {}

        class Fake:
            def request(self, method, url, headers=None, json=None, **kwargs):
                sent.update(headers=headers, json=json)
                return http.Response(200, {}, {
                    'audioContent': base64.b64encode(b'MP3').decode(),
                    'timepoints': [{'markName': 's0', 'timeSeconds': 0.05},
                                   {'markName': 's1', 'timeSeconds': 1.2}]})

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'v.mp3'
            marks = tts.synthesize(Fake(), ['Раз.', 'Два.'], 'uk', out, token='T')
            self.assertEqual(out.read_bytes(), b'MP3')
        self.assertEqual(marks, [('s0', 0.05), ('s1', 1.2)])
        self.assertEqual(sent['headers']['x-goog-user-project'], 'ks-hub-reports')
        self.assertEqual(sent['json']['voice']['languageCode'], 'uk-UA')
        self.assertEqual(sent['json']['enableTimePointing'], ['SSML_MARK'])


class CaptionTest(unittest.TestCase):
    def test_caption_should_be_transparent_full_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = reels.render_caption('Мама забула ліки? Тепер нагадування прийде і їй, і вам',
                                       Path(tmp) / 'c.png')
            with Image.open(out) as im:
                self.assertEqual(im.size, (1080, 1920))
                self.assertEqual(im.mode, 'RGBA')
                self.assertEqual(im.getpixel((5, 5))[3], 0)
                self.assertGreater(im.getpixel((540, 1500))[3], 0)


class CutTest(unittest.TestCase):
    def test_should_make_vertical_video_with_voice_and_cap_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = synth_video(tmp / 'src.mp4', 4)
            voice = synth_audio(tmp / 'voice.mp3', 4)
            music = synth_audio(tmp / 'music.mp3', 10, freq=220)
            out = reels.cut(src, tmp / 'out.mp4', cues=[(0.0, 1.0, 'Перший'), (1.0, 2.5, 'Другий')],
                            voice=voice, music=music, max_s=3)
            info = probe(out)
        video = next(s for s in info['streams'] if s['codec_type'] == 'video')
        self.assertEqual((video['width'], video['height']), (1080, 1920))
        self.assertTrue(any(s['codec_type'] == 'audio' for s in info['streams']))
        self.assertLessEqual(float(info['format']['duration']), 3.1)

    def test_over_60_seconds_should_be_refused(self):
        with self.assertRaises(ValueError):
            reels.cut(Path('x.mp4'), Path('y.mp4'), cues=[], max_s=61)


if __name__ == '__main__':
    unittest.main()
