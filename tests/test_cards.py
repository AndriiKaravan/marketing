from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools import cards


def _make_screenshot(path: Path, size: tuple[int, int]) -> Path:
    Image.new('RGB', size, (40, 120, 200)).save(path)
    return path


class FitFontSizeTest(unittest.TestCase):
    def test_short_text_should_get_max_size(self):
        self.assertEqual(cards.fit_font_size('Склад', 96, 48, 900, 2), 96)

    def test_long_ukrainian_line_should_shrink_but_not_below_min(self):
        text = 'Договори, ТТН і якість зерна — в одному складі на телефоні, навіть без мережі'
        size = cards.fit_font_size(text, 96, 48, 900, 2)
        self.assertLess(size, 96)
        self.assertGreaterEqual(size, 48)

    def test_long_word_should_shrink_until_it_fits_one_line(self):
        size = cards.fit_font_size('Grain Calculator', 230, 115, 734, 4)
        self.assertLessEqual(len('Calculator') * size * cards._CHAR_WIDTH, 734)

    def test_impossible_text_should_return_min(self):
        self.assertEqual(cards.fit_font_size('слово ' * 200, 96, 48, 900, 2), 48)


class PhoneFrameGeometryTest(unittest.TestCase):
    def test_ipad_screenshot_should_keep_aspect_ratio(self):
        w, h = cards.screen_box((1536, 2048), max_w=600, max_h=900)
        self.assertAlmostEqual(w / h, 1536 / 2048, delta=0.01)
        self.assertLessEqual(w, 600)
        self.assertLessEqual(h, 900)

    def test_phone_screenshot_should_fill_height(self):
        w, h = cards.screen_box((1080, 2126), max_w=600, max_h=900)
        self.assertEqual(h, 900)
        self.assertAlmostEqual(w / h, 1080 / 2126, delta=0.01)


class RenderTest(unittest.TestCase):
    def test_phone_slide_should_have_requested_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 's.png', (1080, 2126))
            out = cards.phone_slide(shot, 'Залікова вага за 10 секунд', Path(tmp) / 'o.png',
                                    product='Grain Calculator')
            with Image.open(out) as im:
                self.assertEqual(im.size, (1080, 1350))

    def test_quote_card_should_have_requested_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = cards.quote_card('40 запитів на подію → 1', Path(tmp) / 'q.png', size=(1200, 627))
            with Image.open(out) as im:
                self.assertEqual(im.size, (1200, 627))

    def test_quote_without_byline_should_not_repeat_brand(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls = []
            original = cards.render_html
            cards.render_html = lambda page, out, size: calls.append(page) or out
            try:
                cards.quote_card('Текст', Path(tmp) / 'q.png')
            finally:
                cards.render_html = original
        html = calls[0]
        self.assertEqual(html.count('Karavan Studio'), 1)

    def test_before_after_should_use_given_labels(self):
        html = cards.before_after_html('40', '1', 'Sync', (1200, 627), labels=('Before', 'After'))
        self.assertIn('Before', html)
        self.assertNotIn('Після', html)

    def test_store_frame_should_keep_store_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 's.png', (1320, 2868))
            out = cards.phone_slide(shot, 'Щодня — нове фото-завдання', Path(tmp) / 'o.png',
                                    size=(1320, 2868), brand='commandvibe')
            with Image.open(out) as im:
                self.assertEqual(im.size, (1320, 2868))

    def test_commandvibe_brand_should_replace_studio_logo(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 's.png', (1080, 1920))
            html = cards.phone_html(shot, 'X', (1080, 1920), None, brand='commandvibe')
        self.assertIn('CommandVibe', html)
        self.assertNotIn('Karavan Studio', html)

    def test_tablet_frame_should_scale_with_width(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 's.png', (2064, 2752))
            small = cards.phone_html(shot, 'X', (1080, 1350), None)
            big = cards.phone_html(shot, 'X', (2064, 2752), None)
        self.assertIn('font-size:76px', small)
        self.assertNotIn('font-size:76px', big)

    def test_device_should_leave_room_for_logo(self):
        for shot, size in (((1600, 2560), (1600, 2560)), ((2064, 2752), (2064, 2752)),
                           ((1200, 1920), (1200, 1920)), ((1080, 2126), (1080, 1350))):
            top, sw, sh, bezel = cards.device_box(shot, size)
            k = size[0] / 1080
            self.assertLessEqual(top + sh + 2 * bezel, size[1] - round(100 * k), (shot, size))

    def test_tall_canvas_should_not_leave_gap_under_headline(self):
        top, *_ = cards.device_box((1320, 2868), (1320, 2868))
        self.assertLessEqual(top, round(400 * 1320 / 1080))

    def test_hyphen_inside_word_should_not_break(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 's.png', (1080, 1920))
            html = cards.phone_html(shot, 'нове фото-завдання', (1080, 1920), None)
        self.assertIn('фото‑завдання', html)

    def test_feature_graphic_should_be_1024_by_500(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 's.png', (1080, 1920))
            out = cards.feature_graphic('Командна гра з фото щодня', shot, Path(tmp) / 'f.png')
            with Image.open(out) as im:
                self.assertEqual(im.size, (1024, 500))

    def test_end_card_should_show_app_icon_in_the_middle(self):
        with tempfile.TemporaryDirectory() as tmp:
            icon = Path(tmp) / 'icon.png'
            Image.new('RGB', (1024, 1024), (230, 40, 40)).save(icon)
            out = cards.end_card('Grain Calculator', icon, Path(tmp) / 'end.png', (1080, 1920))
            with Image.open(out) as im:
                self.assertEqual(im.size, (1080, 1920))
                r, g, b = im.convert('RGB').getpixel((540, round(1920 * 0.38)))
            self.assertGreater(r, 180)
            self.assertLess(g, 90)

    def test_end_card_should_list_both_stores(self):
        page = cards.end_card_html('MedVibe', Path('/tmp/i.png'), (1080, 1920))
        self.assertIn('Google Play', page)
        self.assertIn('App Store', page)

    def test_product_palette_should_tint_the_background(self):
        with tempfile.TemporaryDirectory() as tmp:
            warm = cards.quote_card('Тест', Path(tmp) / 'd.png', (1080, 1920), palette='duval')
            cool = cards.quote_card('Тест', Path(tmp) / 'k.png', (1080, 1920))
            with Image.open(warm) as a, Image.open(cool) as b:
                r1, _, b1 = a.convert('RGB').getpixel((20, 960))
                r2, _, b2 = b.convert('RGB').getpixel((20, 960))
        self.assertGreater(r1 - b1, 10)
        self.assertGreaterEqual(b2, r2)

    def test_cards_json_palette_should_reach_phone_slides(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 'shot.png', (1080, 2340))
            spec = Path(tmp) / 'cards.json'
            spec.write_text('[{"kind": "phone", "screenshot": "shot.png", "headline": "Тест", '
                            '"palette": "duval", "out": "o.png"}]', encoding='utf-8')
            out = cards.render_spec(spec)[0]
            with Image.open(out) as im:
                r, _, b = im.convert('RGB').getpixel((10, 700))
        self.assertGreater(r - b, 10)

    def test_every_product_should_have_a_palette(self):
        for product in ('karavan', 'duval', 'medvibe', 'commandvibe'):
            self.assertEqual(set(cards.PALETTES[product]), {'background', 'blobs', 'accent'})

    def test_og_card_should_be_1200_by_630_with_icon_on_the_right(self):
        with tempfile.TemporaryDirectory() as tmp:
            icon = Path(tmp) / 'icon.png'
            Image.new('RGB', (1024, 1024), (230, 40, 40)).save(icon)
            out = cards.og_card('Grain Calculator', 'Залікова вага за формулою Дюваля',
                                Path(tmp) / 'og.png', icon=icon, palette='duval')
            with Image.open(out) as im:
                self.assertEqual(im.size, (1200, 630))
                r, g, _ = im.convert('RGB').getpixel((930, 315))
        self.assertGreater(r, 180)
        self.assertLess(g, 90)

    def test_og_card_without_icon_should_use_studio_mark(self):
        page = cards.og_card_html('Karavan Studio', 'Застосунки для всіх платформ', None)
        self.assertIn(cards.LOGO.as_uri(), page)

    def test_ad_landscape_should_be_1200_by_628_with_icon_and_phone(self):
        with tempfile.TemporaryDirectory() as tmp:
            icon = Path(tmp) / 'icon.png'
            Image.new('RGB', (512, 512), (230, 40, 40)).save(icon)
            shot = Path(tmp) / 'shot.png'
            Image.new('RGB', (1080, 2126), (40, 40, 230)).save(shot)
            out = cards.ad_landscape('Мінісклад зерна в телефоні', shot, Path(tmp) / 'ad.png',
                                     product='Grain Calculator', icon=icon, palette='duval')
            with Image.open(out) as im:
                self.assertEqual(im.size, (1200, 628))
                phone = im.convert('RGB').getpixel((930, 400))
        self.assertGreater(phone[2], 180)
        self.assertLess(phone[0], 90)

    def test_ad_landscape_should_show_product_name_and_icon(self):
        page = cards.ad_landscape_html('Ліки вчасно', Path('shot.png'), 'MedVibe', Path('icon.png'),
                                       (1200, 628), 'medvibe', shot_size=(1080, 2340))
        self.assertIn('MedVibe', page)
        self.assertIn(Path('icon.png').resolve().as_uri(), page)

    def test_html_should_escape_user_text(self):
        html = cards.quote_html('<script>x</script>', 'Karavan Studio', (1080, 1080))
        self.assertNotIn('<script>x', html)


if __name__ == '__main__':
    unittest.main()


def _samsung_shot(path: Path) -> Path:
    im = Image.new('RGB', (1080, 2340), (200, 200, 200))
    im.paste((220, 30, 30), (0, 0, 1080, 90))        # noisy real status bar
    im.paste((10, 10, 10), (0, 2205, 1080, 2340))     # Android button bar
    im.save(path)
    return path


class CleanStatusBarTest(unittest.TestCase):
    def test_samsung_screenshot_should_get_clean_bar_and_keep_full_height(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = cards.clean_status_bar(_samsung_shot(Path(tmp) / 's.png'), Path(tmp))
            with Image.open(out) as im:
                rgb = im.convert('RGB')
                self.assertEqual(rgb.size, (1080, 2340))                       # gesture bar stays
                self.assertEqual(rgb.getpixel((540, 45)), (200, 200, 200))   # app colour, not the red bar
                dark = [rgb.getpixel((x, 45)) for x in range(40, 200)]
                self.assertTrue(any(max(px) < 80 for px in dark))             # «9:41» drawn

    def test_other_screenshots_should_stay_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = _make_screenshot(Path(tmp) / 'web.png', (1080, 1920))
            self.assertEqual(cards.clean_status_bar(shot, Path(tmp)), shot)

    def test_phone_slide_should_use_the_cleaned_screenshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = cards.phone_html(_samsung_shot(Path(tmp) / 's.png'), 'Тест', (1080, 1350), None)
        self.assertIn('clean_s.png', page)


class FlowCardTest(unittest.TestCase):
    def test_flow_card_should_show_every_step_in_order(self):
        steps = ['ТТН на телефоні', 'Пакети з курсором', 'Сигнал WebSocket', 'Другий телефон']
        page = cards.flow_html('Як склад працює без зв\'язку', steps, (1200, 627))
        positions = [page.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(page.count('class="arrow"'), len(steps) - 1)

    def test_flow_card_should_render_linkedin_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = cards.flow_card('Заголовок', ['Один', 'Два', 'Три'], Path(tmp) / 'f.png')
            with Image.open(out) as im:
                self.assertEqual(im.size, (1200, 627))

    def test_cards_json_should_support_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / 'cards.json'
            spec.write_text('[{"kind": "flow", "title": "T", "steps": ["A", "B"], "out": "f.png"}]',
                            encoding='utf-8')
            self.assertTrue(cards.render_spec(spec)[0].exists())
