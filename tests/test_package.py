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
    def test_approval_for_this_post_should_count(self):
        text = POST.replace('approved:\n', 'approved: 2026-12-01 owner via hub\n')
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(package.is_approved(package.load_post(_make_post(tmp, text))))

    def test_empty_approval_should_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(package.is_approved(package.load_post(_make_post(tmp))))


if __name__ == '__main__':
    unittest.main()
