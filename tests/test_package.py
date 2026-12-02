from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools import package

POST = """---
id: 2026-12-01-demo
date: 2026-12-01
product: duval
linkedin_images: [images/li.png]
instagram_images: [images/01.png, images/02.png]
facebook_images: [images/01.png]
approved:
---

## LinkedIn EN

Grain Calculator: from field to elevator.

## LinkedIn UA

Grain Calculator: від поля до елеватора.

## Facebook UA

Grain Calculator: від поля до елеватора.

## Instagram UA

Grain Calculator
#агро #зерно
"""


def _make_post(tmp: str, text: str = POST, sizes: dict | None = None) -> Path:
    root = Path(tmp) / '2026-12-01-demo'
    (root / 'images').mkdir(parents=True)
    (root / 'post.md').write_text(text, encoding='utf-8')
    sizes = sizes or {'li.png': (1200, 627), '01.png': (1080, 1350), '02.png': (1080, 1350)}
    for name, size in sizes.items():
        Image.new('RGB', size).save(root / 'images' / name)
    return root


class LoadPostTest(unittest.TestCase):
    def test_should_read_frontmatter_and_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            post = package.load_post(_make_post(tmp))
        self.assertEqual(post.id, '2026-12-01-demo')
        self.assertEqual(post.images['instagram'], ['images/01.png', 'images/02.png'])
        self.assertEqual(post.texts['linkedin_en'], 'Grain Calculator: from field to elevator.')
        self.assertIn('#зерно', post.texts['instagram'])
        self.assertIsNone(post.approved)


    def test_linkedin_languages_should_have_own_images(self):
        text = POST.replace('linkedin_images: [images/li.png]',
                            'linkedin_en_images: [images/li.png]\nlinkedin_ua_images: [images/01.png]')
        with tempfile.TemporaryDirectory() as tmp:
            post = package.load_post(_make_post(tmp, text))
        self.assertEqual(post.images['linkedin_en'], ['images/li.png'])
        self.assertEqual(post.images['linkedin_ua'], ['images/01.png'])


class ValidateTest(unittest.TestCase):
    def test_valid_post_should_have_no_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(package.validate(package.load_post(_make_post(tmp))), [])

    def test_instagram_caption_over_2200_should_fail(self):
        text = POST.replace('Grain Calculator\n#агро', 'а' * 2201 + '\n#агро')
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(tmp, text)))
        self.assertTrue(any('instagram' in e and '2200' in e for e in errors), errors)

    def test_more_than_30_hashtags_should_fail(self):
        tags = ' '.join(f'#t{i}' for i in range(31))
        text = POST.replace('#агро #зерно', tags)
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(tmp, text)))
        self.assertTrue(any('30' in e for e in errors), errors)

    def test_linkedin_over_3000_should_fail(self):
        text = POST.replace('Grain Calculator: from field to elevator.', 'x' * 3001)
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(tmp, text)))
        self.assertTrue(any('linkedin_en' in e and '3000' in e for e in errors), errors)

    def test_missing_image_should_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(
                _make_post(tmp, sizes={'li.png': (1200, 627), '01.png': (1080, 1350)})))
        self.assertTrue(any('02.png' in e for e in errors), errors)

    def test_instagram_image_not_4_by_5_should_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(
                tmp, sizes={'li.png': (1200, 627), '01.png': (1080, 1350), '02.png': (1080, 1920)})))
        self.assertTrue(any('02.png' in e and '1080x1350' in e for e in errors), errors)

    def test_tech_stack_in_first_line_should_fail(self):
        text = POST.replace('Grain Calculator: від поля', 'Flutter + Node.js: від поля')
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(tmp, text)))
        self.assertTrue(any('linkedin_ua' in e for e in errors), errors)

    def test_malformed_approval_should_fail(self):
        text = POST.replace('approved:\n', 'approved: yes\n')
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(tmp, text)))
        self.assertTrue(any('approved' in e for e in errors), errors)


class ApprovalTest(unittest.TestCase):
    def _approve(self, root):
        post = package.load_post(root)
        line = package.approval_line(post, '2026-12-01')
        text = (root / 'post.md').read_text().replace('approved:\n', f'approved: {line}\n')
        (root / 'post.md').write_text(text)

    def test_approval_line_should_carry_id_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            line = package.approval_line(package.load_post(_make_post(tmp)), '2026-12-01')
        self.assertRegex(line, r'^2026-12-01 owner via hub 2026-12-01-demo sha:[0-9a-f]{12}$')

    def test_approval_for_this_post_should_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_post(tmp)
            self._approve(root)
            self.assertTrue(package.is_approved(package.load_post(root)))

    def test_text_edited_after_approval_should_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_post(tmp)
            self._approve(root)
            md = root / 'post.md'
            md.write_text(md.read_text().replace('from field to elevator', 'from field to port'))
            self.assertFalse(package.is_approved(package.load_post(root)))

    def test_image_changed_after_approval_should_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_post(tmp)
            self._approve(root)
            Image.new('RGB', (1080, 1350), (255, 0, 0)).save(root / 'images' / '01.png')
            self.assertFalse(package.is_approved(package.load_post(root)))

    def test_approval_copied_to_another_post_should_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_post(tmp)
            self._approve(root)
            md = root / 'post.md'
            md.write_text(md.read_text().replace('id: 2026-12-01-demo', 'id: 2026-12-04-copy'))
            self.assertFalse(package.is_approved(package.load_post(root)))

    def test_impossible_date_should_be_invalid(self):
        text = POST.replace('approved:\n', 'approved: 2026-13-99 owner via hub 2026-12-01-demo sha:0123456789ab\n')
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(tmp, text)))
        self.assertTrue(any('approved' in e for e in errors), errors)

    def test_empty_approval_should_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(package.is_approved(package.load_post(_make_post(tmp))))


class MediaRequiredTest(unittest.TestCase):
    def test_instagram_text_without_media_should_fail(self):
        text = POST.replace('instagram_images: [images/01.png, images/02.png]', 'instagram_images: []')
        with tempfile.TemporaryDirectory() as tmp:
            errors = package.validate(package.load_post(_make_post(tmp, text)))
        self.assertTrue(any('instagram' in e and 'media' in e for e in errors), errors)


if __name__ == '__main__':
    unittest.main()


class YouTubeUploadSheetTest(unittest.TestCase):
    TEXT = POST.replace('approved:\n', 'youtube_video: video/short.mp4\n'
                        'youtube_title: Grain Calculator in 10 seconds\n'
                        'youtube_description: Field to elevator. #Shorts\n'
                        'youtube_tags: [grain, agtech]\napproved:\n')

    def test_sheet_should_carry_file_title_description_and_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            post = package.load_post(_make_post(tmp, self.TEXT))
            sheet = package.youtube_upload_sheet(post)
        self.assertIn(str(post.root / 'video/short.mp4'), sheet)
        self.assertIn('Grain Calculator in 10 seconds', sheet)
        self.assertIn('Field to elevator. #Shorts', sheet)
        self.assertIn('grain, agtech', sheet)

    def test_sheet_without_video_should_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            post = package.load_post(_make_post(tmp))
            with self.assertRaises(ValueError):
                package.youtube_upload_sheet(post)


class AiTellsTest(unittest.TestCase):
    def test_dash_contrast_and_bait_should_be_flagged(self):
        text = ('MedVibe — це не просто нагадування, а турбота.\n'
                'Що думаєте?')
        tells = package.ai_tells(text)
        self.assertTrue(any('—' in t for t in tells))
        self.assertTrue(any('не X, а Y' in t for t in tells))
        self.assertTrue(any('питання' in t for t in tells))

    def test_plain_text_should_pass(self):
        self.assertEqual(package.ai_tells('Опікун додає ліки й бачить, що мама їх прийняла.'), [])

    def test_hyphen_in_word_and_numeric_range_should_not_count(self):
        self.assertEqual(package.ai_tells('Опікун-редактор, 15–30 секунд.'), [])


class FacebookReelPackageTest(unittest.TestCase):
    def test_reel_video_should_be_part_of_the_approved_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_post(tmp, POST.replace('approved:\n', 'facebook_reel: video/r.mp4\napproved:\n'))
            (root / 'video').mkdir()
            (root / 'video' / 'r.mp4').write_bytes(b'one')
            before = package.content_hash(package.load_post(root))
            (root / 'video' / 'r.mp4').write_bytes(b'two')
            self.assertNotEqual(before, package.content_hash(package.load_post(root)))
