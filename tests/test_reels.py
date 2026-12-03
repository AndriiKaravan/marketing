from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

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

    def test_alias_should_change_pronunciation_but_keep_the_written_word(self):
        ssml = tts.build_ssml(['Додайте ліки в MedVibe.'], aliases={'MedVibe': 'Медвайб'})
        self.assertIn('<sub alias="Медвайб">MedVibe</sub>', ssml)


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



def duration(path: Path) -> float:
    return float(probe(path)['format']['duration'])


class SafeLayoutTest(unittest.TestCase):
    def test_framed_clip_should_keep_app_inside_the_safe_zone(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = synth_video(Path(tmp) / 'raw.mp4', 3, '1080x2340')
            out = reels.framed_clip(src, Path(tmp) / 'f.mp4', start=0, length=2, duration=2,
                                    focus=(300, 1400), pad='FBF6EC')
            video = probe(out)['streams'][0]
            self.assertEqual((video['width'], video['height']), (1080, 1920))
            frame = Path(tmp) / 'f.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '1', '-i', str(out),
                            '-frames:v', '1', str(frame)], check=True)
            with Image.open(frame) as im:
                rgb = im.convert('RGB')
                top, bottom, right = (rgb.getpixel((540, 120)), rgb.getpixel((540, 1700)),
                                      rgb.getpixel((1040, 900)))
                inside = rgb.getpixel(((reels.CONTENT_X[0] + reels.CONTENT_X[1]) // 2,
                                       (reels.CONTENT_Y[0] + reels.CONTENT_Y[1]) // 2))
            for edge in (top, bottom, right):  # platforms cover these areas
                self.assertGreater(edge[0] - edge[2], 8)
            self.assertNotEqual(inside, top)

    def test_top_caption_should_sit_in_its_band_above_the_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = reels.render_caption('Розрахунок залікової ваги', Path(tmp) / 'c.png', position='top')
            with Image.open(out) as im:
                left, top, right, bottom = im.getchannel('A').getbbox()
        self.assertGreaterEqual(top, reels.CAPTION_Y[0])
        self.assertLessEqual(bottom, reels.CONTENT_Y[0])


def _icon(tmp: str, colour=(230, 40, 40)) -> Path:
    path = Path(tmp) / 'icon.png'
    Image.new('RGB', (1024, 1024), colour).save(path)
    return path


class PhoneLayoutTest(unittest.TestCase):
    def test_layers_should_show_app_icon_left_and_a_rounded_screen_hole(self):
        with tempfile.TemporaryDirectory() as tmp:
            bg, top = reels.phone_layers(_icon(tmp), 'medvibe', Path(tmp), status_bg='#F6F9FB')
            x, y, w, h = reels.PHONE_SCREEN
            with Image.open(bg) as b, Image.open(top) as z:
                self.assertEqual(b.size, (1080, 1920))
                r, g, _ = b.convert('RGB').getpixel(reels.ICON_CENTER)
                self.assertGreater(r, 180)
                self.assertLess(g, 90)
                self.assertEqual(z.getpixel((x + w // 2, y + h // 2))[3], 0)
                self.assertGreater(z.getpixel((x + 3, y + h - 4))[3], 200)  # rounded corner hides video

    def test_status_bar_should_cover_the_top_of_the_screen(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, top = reels.phone_layers(_icon(tmp), 'medvibe', Path(tmp), status_bg='#F6F9FB')
            x, y, w, _ = reels.PHONE_SCREEN
            with Image.open(top) as z:
                self.assertEqual(z.getpixel((x + w // 2, y + reels.STATUS_H // 2))[3], 255)
                self.assertEqual(z.getpixel((x + w // 2, y + reels.STATUS_H + 6))[3], 0)

    def test_status_bar_should_keep_the_screen_corners_rounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, top = reels.phone_layers(_icon(tmp), 'medvibe', Path(tmp), status_bg='#F6F9FB')
            x, y, w, _ = reels.PHONE_SCREEN
            with Image.open(top) as z:
                for dx in (10, w - 11):   # between the bezel's outer and inner curves
                    r, g, b, _ = z.getpixel((x + dx, y + 10))
                    self.assertLess(max(r, g, b), 80)
                for dx in (3, w - 4):     # outside the phone: background, never the status bar
                    self.assertNotEqual(z.getpixel((x + dx, y + 3))[:3], (246, 249, 251))

    def test_airplane_status_bar_should_differ(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, normal = reels.phone_layers(_icon(tmp), 'duval', Path(tmp) / 'a', status_bg='#E8E8E8')
            _, plane = reels.phone_layers(_icon(tmp), 'duval', Path(tmp) / 'b', status_bg='#E8E8E8',
                                          airplane=True)
            x, y, w, _ = reels.PHONE_SCREEN
            box = (x + w // 2, y, x + w, y + reels.STATUS_H)
            with Image.open(normal) as n, Image.open(plane) as p:
                self.assertNotEqual(list(n.crop(box).getdata()), list(p.crop(box).getdata()))

    def test_phone_clip_should_show_the_screen_inside_the_bezel(self):
        with tempfile.TemporaryDirectory() as tmp:
            bg, top = reels.phone_layers(_icon(tmp), 'duval', Path(tmp), status_bg='#E8E8E8')
            src = synth_video(Path(tmp) / 'raw.mp4', 3, '1080x2340')
            out = reels.phone_clip(src, Path(tmp) / 'p.mp4', 0, 2, 2, bg, top)
            frame = Path(tmp) / 'f.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '1', '-i', str(out),
                            '-frames:v', '1', str(frame)], check=True)
            x, y, w, h = reels.PHONE_SCREEN
            with Image.open(frame) as im:
                rgb = im.convert('RGB')
                self.assertEqual(rgb.size, (1080, 1920))
                corner = rgb.getpixel((30, 30))
                screen = rgb.getpixel((x + w // 2, y + h // 2))
        self.assertGreater(corner[0] - corner[2], 8)
        self.assertNotEqual(screen, corner)

    def test_long_header_caption_should_shrink_to_two_lines_above_the_phone(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = reels.render_caption('Grain Calculator одразу рахує за формулою Дюваля.',
                                       Path(tmp) / 'c.png', position='header')
            with Image.open(out) as im:
                _, top, _, bottom = im.getchannel('A').getbbox()
        self.assertGreaterEqual(top, reels.HEADER_Y[0])
        self.assertLessEqual(bottom, reels.PHONE_SCREEN[1] - reels.BEZEL)

    def test_header_caption_should_be_centred_between_icon_and_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = reels.render_caption('Нагадування прийде вчасно.', Path(tmp) / 'c.png', position='header')
            with Image.open(out) as im:
                left, top, right, bottom = im.getchannel('A').getbbox()
        self.assertAlmostEqual((left + right) / 2, 540, delta=6)
        self.assertGreaterEqual(left, reels.HEADER_X[0])
        self.assertLessEqual(right, reels.HEADER_X[1])
        self.assertGreaterEqual(top, reels.HEADER_Y[0])
        self.assertLessEqual(bottom, reels.PHONE_SCREEN[1] - reels.BEZEL)


class HeaderIconAlignmentTest(unittest.TestCase):
    """Owner 03.12: icons sit level with the headline's first line, clear of TikTok's back/search buttons."""

    @staticmethod
    def _first_line_centre(path):
        with Image.open(path) as im:
            alpha = im.getchannel('A')
            w, h = alpha.size
            rows = [y for y in range(h) if alpha.crop((0, y, w, y + 1)).getbbox()]
        band = [rows[0]]
        for y in rows[1:]:
            if y - band[-1] > 3:
                break
            band.append(y)
        return (band[0] + band[-1]) / 2

    def test_icons_should_be_level_with_the_first_line_for_one_and_two_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            for text in ('Нагадування прийде вчасно.', 'Розрахунок залікової ваги за кілька секунд.'):
                out = reels.render_caption(text, Path(tmp) / 'c.png', position='header')
                self.assertAlmostEqual(self._first_line_centre(out), reels.ICON_CENTER[1], delta=6, msg=text)
        self.assertEqual(reels.ICON_CENTER[1], reels.MARK_CENTER[1])

    def test_icons_should_sit_above_tiktok_buttons(self):
        # TikTok's back arrow and search start around y 225 on a 1080x1920 frame (owner's screenshot).
        self.assertLessEqual(reels.ICON_CENTER[1] + 34, 225)
        self.assertLessEqual(reels.MARK_CENTER[1] + 28, 225)


def _frames(video: Path, tmp: str) -> tuple[Image.Image, Image.Image, float]:
    duration = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                     'csv=p=0', str(video)], capture_output=True, text=True, check=True).stdout)
    first, last = Path(tmp) / 'first.png', Path(tmp) / 'last.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-frames:v', '1', str(first)], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-sseof', '-0.1', '-i', str(video), '-frames:v', '1',
                    str(last)], check=True)
    return Image.open(first).convert('RGB'), Image.open(last).convert('RGB'), duration


class SceneTest(unittest.TestCase):
    def test_overlay_should_be_opaque_palette_on_top_and_clear_below(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = reels.scene_overlay(_icon(tmp), 'duval', Path(tmp) / 'o.png')
            with Image.open(out) as im:
                im = im.convert('RGBA')
                self.assertEqual(im.size, (1080, 1920))
                self.assertEqual(im.getpixel((540, 20))[3], 255)
                self.assertEqual(im.getpixel((540, reels.SCENE_BAND + 20))[3], 0)
                self.assertEqual(im.getpixel(reels.ICON_CENTER)[:3], (230, 40, 40))
                self.assertEqual(im.getpixel(reels.MARK_CENTER)[3], 255)

    def test_transparent_icon_corners_should_not_punch_holes_in_the_band(self):
        with tempfile.TemporaryDirectory() as tmp:
            icon = Path(tmp) / 'rounded.png'
            image = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0))
            ImageDraw.Draw(image).rounded_rectangle((0, 0, 1023, 1023), radius=300, fill=(230, 40, 40, 255))
            image.save(icon)
            out = reels.scene_overlay(icon, 'duval', Path(tmp) / 'o.png')
            with Image.open(out) as im:
                corner = im.convert('RGBA').getpixel((reels.ICON_CENTER[0] - 34 + 5, reels.ICON_CENTER[1] - 34 + 5))
        self.assertEqual(corner[3], 255)

    def test_ken_burns_should_fill_frame_from_a_square_image_for_the_requested_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            square = Path(tmp) / 'sq.png'
            Image.new('RGB', (1000, 1000), (220, 30, 30)).save(square)
            out = reels.ken_burns(square, Path(tmp) / 'k.mp4', 3.0)
            first, _, duration = _frames(out, tmp)
        self.assertEqual(first.size, (1080, 1920))
        self.assertAlmostEqual(duration, 3.0, delta=0.05)
        self.assertGreater(first.getpixel((5, 5))[0], 150)
        self.assertGreater(first.getpixel((1074, 1914))[0], 150)

    def test_ken_burns_should_move_between_first_and_last_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'g.png'
            image = Image.new('RGB', (768, 1344))
            for x in range(768):
                for y in range(0, 1344, 8):
                    image.putpixel((x, y), (x % 256, (x * 3) % 256, 120))
            image.save(src)
            out = reels.ken_burns(src, Path(tmp) / 'k.mp4', 2.0, zoom=(1.0, 1.15))
            first, last, _ = _frames(out, tmp)
        diff = sum(abs(a - b) for a, b in zip(first.resize((54, 96)).tobytes(), last.resize((54, 96)).tobytes()))
        self.assertGreater(diff, 1000)

    def test_ken_burns_should_put_the_overlay_on_top(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'sky.png'
            Image.new('RGB', (768, 1344), (255, 255, 255)).save(src)
            overlay = reels.scene_overlay(_icon(tmp), 'duval', Path(tmp) / 'o.png')
            out = reels.ken_burns(src, Path(tmp) / 'k.mp4', 1.0, overlay=overlay)
            first, _, _ = _frames(out, tmp)
        r, g, b = first.getpixel(reels.ICON_CENTER)
        self.assertGreater(r, 180)
        self.assertLess(g, 90)


class PhoneFillTest(unittest.TestCase):
    def test_recording_should_fill_screen_width_without_white_strips(self):
        with tempfile.TemporaryDirectory() as tmp:
            bg, top = reels.phone_layers(_icon(tmp), 'duval', Path(tmp), status_bg='#E8E8E8')
            src = Path(tmp) / 'red.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'color=c=red:s=1080x2340:d=2:r=30', '-pix_fmt', 'yuv420p', str(src)],
                           check=True)
            out = reels.phone_clip(src, Path(tmp) / 'p.mp4', 0, 1, 1, bg, top)
            frame = Path(tmp) / 'f.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0.5', '-i', str(out),
                            '-frames:v', '1', str(frame)], check=True)
            x, y, w, h = reels.PHONE_SCREEN
            with Image.open(frame) as im:
                r, g, b = im.convert('RGB').getpixel((x + 4, y + h // 2))
        self.assertGreater(r, 150)
        self.assertLess(g, 90)


class OldRecordingTest(unittest.TestCase):
    """Recordings made before gesture navigation lose their 135 px button bar but not their right edge."""

    def test_cropped_button_bar_should_keep_the_full_width_and_hide_the_bar(self):
        with tempfile.TemporaryDirectory() as tmp:
            bg, top = reels.phone_layers(_icon(tmp), 'duval', Path(tmp), status_bg='#E8E8E8')
            src = Path(tmp) / 'old.mp4'
            # White screen, red right edge, blue Android button bar at the bottom.
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=white:s=1080x2340:d=2:r=30',
                            '-vf', 'drawbox=x=1050:y=0:w=30:h=2340:color=red:t=fill,'
                                   'drawbox=x=0:y=2205:w=1080:h=135:color=blue:t=fill',
                            '-pix_fmt', 'yuv420p', str(src)], check=True)
            out = reels.phone_clip(src, Path(tmp) / 'p.mp4', 0, 1, 1, bg, top, crop_bottom=135)
            frame = Path(tmp) / 'f.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0.5', '-i', str(out), '-frames:v', '1',
                            str(frame)], check=True)
            x, y, w, h = reels.PHONE_SCREEN
            with Image.open(frame) as im:
                im = im.convert('RGB')
                right = im.getpixel((x + w - 6, y + h // 2))
                bottom = im.getpixel((x + w // 2, y + h - 30))
        self.assertGreater(right[0], 150)
        self.assertLess(right[2], 120)
        self.assertGreater(bottom[0], 150)


class PhoneGeometryTest(unittest.TestCase):
    def test_screen_should_match_the_whole_gesture_nav_recording(self):
        # Owner 02.12: the Samsung now uses gesture navigation; its thin bar stays in frame.
        x, y, w, h = reels.PHONE_SCREEN
        self.assertAlmostEqual(w / h, 1080 / 2340, places=3)
        self.assertEqual(reels.NAV_BAR, 0)

    def test_header_should_start_at_the_iphone_safe_area(self):
        self.assertLessEqual(reels.HEADER_Y[0], 140)
        self.assertLessEqual(reels.PHONE_SCREEN[1], 310)

    def test_phone_should_stay_clear_of_the_action_buttons(self):
        x, _, w, _ = reels.PHONE_SCREEN
        self.assertLessEqual(x + w + reels.BEZEL, 960)


class CaptionChunksTest(unittest.TestCase):
    def test_long_sentence_should_split_into_short_timed_phrases(self):
        chunks = reels.caption_chunks('Grain Calculator одразу рахує залікову вагу за формулою Дюваля.',
                                      2.0, 6.0, max_words=4)
        self.assertTrue(all(len(text.split()) <= 4 for _, _, text in chunks))
        self.assertEqual(' '.join(t for _, _, t in chunks),
                         'Grain Calculator одразу рахує залікову вагу за формулою Дюваля.')
        self.assertEqual((chunks[0][0], chunks[-1][1]), (2.0, 6.0))
        for (_, end, _), (start, _, _) in zip(chunks, chunks[1:]):
            self.assertAlmostEqual(end, start)

    def test_phrases_should_be_even_not_a_lonely_last_word(self):
        chunks = reels.caption_chunks('Розрахунок залікової ваги за кілька секунд.', 0.0, 3.0)
        self.assertEqual([t for _, _, t in chunks], ['Розрахунок залікової ваги', 'за кілька секунд.'])

    def test_short_sentence_should_stay_whole(self):
        self.assertEqual(reels.caption_chunks('Без інтернету.', 1.0, 2.0), [(1.0, 2.0, 'Без інтернету.')])


class JoinedCaptionTest(unittest.TestCase):
    def test_caption_should_survive_the_join_between_still_and_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / 'card.png'
            Image.new('RGB', (1080, 1920), 'white').save(card)
            # Phone recordings carry bt709/tv colour tags; the still card does not.
            raw = Path(tmp) / 'raw.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'testsrc=size=1080x2340:rate=30:duration=4', '-pix_fmt', 'yuv420p',
                            '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries',
                            'bt709', '-color_trc', 'bt709', str(raw)], check=True)
            joined = reels.concat([reels.still(card, Path(tmp) / 'a.mp4', 2),
                                   reels.clip(raw, Path(tmp) / 'b.mp4', 0, 3, 3)],
                                  Path(tmp) / 'ab.mp4')
            out = reels.cut(joined, Path(tmp) / 'o.mp4', [(1.0, 4.5, 'Caption')], max_s=5)
            frame = Path(tmp) / 'f.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '3.5', '-i', str(out),
                            '-frames:v', '1', str(frame)], check=True)
            with Image.open(frame) as im:
                # x=80 is light padding unless the dark caption box covers it; 3.5 s is after the join.
                self.assertLess(im.convert("L").getpixel((80, 1382)), 150)


class TimelineTest(unittest.TestCase):
    def test_clip_should_be_vertical_cropped_and_retimed(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = synth_video(Path(tmp) / 'raw.mp4', 10, '1080x2340')
            out = reels.clip(src, Path(tmp) / 'c.mp4', start=2, length=6, duration=3, crop_top=80)
            video = probe(out)['streams'][0]
            self.assertEqual((video['width'], video['height']), (1080, 1920))
            self.assertAlmostEqual(duration(out), 3, delta=0.15)

    def test_clip_over_a_frame_gap_should_still_last_full_duration(self):
        # Phone recordings write no frames while the screen is still, e.g. right after a cut point.
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'gap.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'testsrc=size=1080x2340:rate=30:duration=5', '-vf',
                            "select='lt(t,0.02)+gt(t,1.7)'", '-fps_mode', 'passthrough',
                            '-pix_fmt', 'yuv420p', str(src)], check=True)
            out = reels.clip(src, Path(tmp) / 'c.mp4', start=1.0, length=2, duration=2)
            self.assertAlmostEqual(duration(out), 2, delta=0.1)

    def test_still_should_last_given_seconds(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'card.png'
            Image.new('RGB', (1080, 1920), 'white').save(image)
            self.assertAlmostEqual(duration(reels.still(image, Path(tmp) / 's.mp4', 2.5)), 2.5,
                                   delta=0.15)

    def test_still_padding_should_use_product_colour(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'small.png'
            Image.new('RGB', (540, 540), 'black').save(image)
            out = reels.still(image, Path(tmp) / 's.mp4', 1, pad='FBF6EC')
            frame = Path(tmp) / 'f.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(out), '-frames:v', '1',
                            str(frame)], check=True)
            with Image.open(frame) as im:
                r, g, b = im.convert('RGB').getpixel((10, 10))
        self.assertGreater(r - b, 8)

    def test_concat_should_join_parts_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'card.png'
            Image.new('RGB', (1080, 1920), 'white').save(image)
            parts = [reels.still(image, Path(tmp) / f's{i}.mp4', 1.5) for i in range(3)]
            self.assertAlmostEqual(duration(reels.concat(parts, Path(tmp) / 'all.mp4')), 4.5,
                                   delta=0.2)

    def test_placed_voice_should_start_each_sentence_at_its_slot(self):
        with tempfile.TemporaryDirectory() as tmp:
            voice = synth_audio(Path(tmp) / 'v.mp3', 4)
            out = reels.place_voice(voice, [0.0, 2.0], [0.5, 6.0], Path(tmp) / 'placed.m4a')
            # The second sentence (2 s long) now starts at 6 s, so the track ends near 8 s.
            self.assertAlmostEqual(duration(out), 8, delta=0.2)


if __name__ == '__main__':
    unittest.main()

