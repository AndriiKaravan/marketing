from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools import icons


class IconSetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.files = icons.render_variant('sparkle', Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def open(self, key):
        return Image.open(self.files[key])

    def test_ios_icon_should_be_1024_opaque(self):
        with self.open('ios') as im:
            self.assertEqual(im.size, (1024, 1024))
            self.assertEqual(im.mode, 'RGB')

    def test_android_foreground_should_be_transparent_outside_glyph(self):
        with self.open('android_foreground') as im:
            self.assertEqual(im.size, (1024, 1024))
            self.assertEqual(im.mode, 'RGBA')
            self.assertEqual(im.getpixel((10, 10))[3], 0)
            self.assertGreater(im.getchannel('A').crop((307, 307, 717, 717)).getextrema()[1], 0)

    def test_android_foreground_glyph_should_stay_in_safe_zone(self):
        # Adaptive icons may crop to the central 66 %; the glyph must fit inside it.
        with self.open('android_foreground') as im:
            left, top, right, bottom = im.getchannel('A').getbbox()
        margin = round(1024 * 0.17)
        self.assertGreaterEqual(min(left, top), margin)
        self.assertLessEqual(max(right, bottom), 1024 - margin)

    def test_android_background_should_be_opaque(self):
        with self.open('android_background') as im:
            self.assertEqual(im.convert('RGBA').getpixel((5, 5))[3], 255)

    def test_monochrome_should_be_single_colour_with_alpha(self):
        with self.open('android_monochrome') as im:
            self.assertEqual(im.mode, 'RGBA')
            colours = {px[:3] for px in im.getdata() if px[3] > 200}
        self.assertEqual(colours, {(255, 255, 255)})

    def test_web_icons_should_be_512(self):
        for key in ('web_512', 'web_maskable_512'):
            with self.open(key) as im:
                self.assertEqual(im.size, (512, 512))

    def test_previews_should_exist_for_both_themes(self):
        for key in ('preview_light', 'preview_dark'):
            with self.open(key) as im:
                self.assertEqual(im.size, (1080, 1350))


class VariantsTest(unittest.TestCase):
    def test_three_variants_should_be_defined(self):
        self.assertEqual(list(icons.VARIANTS), ['sparkle', 'glass', 'viewfinder'])


if __name__ == '__main__':
    unittest.main()
