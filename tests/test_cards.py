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

    def test_html_should_escape_user_text(self):
        html = cards.quote_html('<script>x</script>', 'Karavan Studio', (1080, 1080))
        self.assertNotIn('<script>x', html)


if __name__ == '__main__':
    unittest.main()
