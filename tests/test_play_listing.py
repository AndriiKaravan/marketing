from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.play import listing


def _write(root: Path, lang: str, **fields) -> Path:
    data = {'title': 'Grain Calculator: zboże', 'short_description': 'Krótki opis',
            'full_description': 'Pełny opis', **fields}
    path = root / f'{lang}.json'
    path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    return path


def _png(path: Path, size=(1080, 2126)) -> str:
    Image.new('RGB', size, 'white').save(path)
    return path.name


class ListingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'duval'
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_should_read_every_language_file_sorted(self):
        _write(self.root, 'ro')
        _write(self.root, 'pl-PL')
        app = listing.load_app(self.root)
        self.assertEqual(app.name, 'duval')
        self.assertEqual(app.package, 'com.amlltd.duval')
        self.assertEqual([item.lang for item in app.listings], ['pl-PL', 'ro'])

    def test_load_should_ignore_approved_and_applied_records(self):
        _write(self.root, 'kk')
        (self.root / 'applied.json').write_text('{}')
        self.assertEqual([item.lang for item in listing.load_app(self.root).listings], ['kk'])

    def test_validate_should_accept_texts_within_limits(self):
        _write(self.root, 'pl-PL', title='x' * 30, short_description='y' * 80, full_description='z' * 4000)
        self.assertEqual(listing.validate(listing.load_app(self.root)), [])

    def test_validate_should_name_each_field_over_its_limit(self):
        _write(self.root, 'pl-PL', title='x' * 31, short_description='y' * 81, full_description='z' * 4001)
        problems = listing.validate(listing.load_app(self.root))
        self.assertEqual(len(problems), 3)
        self.assertTrue(all(p.startswith('pl-PL') for p in problems))

    def test_validate_should_refuse_empty_text(self):
        _write(self.root, 'ro', title='  ')
        self.assertIn('ro title: empty', listing.validate(listing.load_app(self.root)))

    def test_validate_should_refuse_unknown_app_folder(self):
        other = Path(self.tmp.name) / 'unknown'
        other.mkdir()
        _write(other, 'ro')
        with self.assertRaises(listing.ListingError):
            listing.load_app(other)

    def test_validate_should_refuse_screenshot_with_ratio_over_two(self):
        shots = [_png(self.root / 'a.png'), _png(self.root / 'b.png', size=(1000, 2100))]
        _write(self.root, 'ro', phone_screenshots=shots)
        problems = listing.validate(listing.load_app(self.root))
        self.assertEqual(len(problems), 1)
        self.assertIn('b.png', problems[0])

    def test_validate_should_refuse_fewer_than_two_or_missing_screenshots(self):
        _write(self.root, 'ro', phone_screenshots=['missing.png'])
        problems = listing.validate(listing.load_app(self.root))
        self.assertTrue(any('not found' in p for p in problems))
        self.assertTrue(any('2–8' in p for p in problems))

    def test_hash_should_change_when_a_screenshot_changes(self):
        _write(self.root, 'ro', phone_screenshots=[_png(self.root / 'a.png'), _png(self.root / 'b.png')])
        before = listing.content_hash(listing.load_app(self.root))
        _png(self.root / 'b.png', size=(1080, 2000))
        self.assertNotEqual(before, listing.content_hash(listing.load_app(self.root)))

    def test_hash_should_change_when_a_text_changes(self):
        _write(self.root, 'ro')
        before = listing.content_hash(listing.load_app(self.root))
        _write(self.root, 'ro', title='Grain Calculator: cereale')
        self.assertNotEqual(before, listing.content_hash(listing.load_app(self.root)))

    def test_approval_should_hold_only_for_the_current_hash(self):
        _write(self.root, 'ro')
        app = listing.load_app(self.root)
        (self.root / 'approved.txt').write_text(listing.approval_line(app, '2026-12-04') + '\n')
        self.assertTrue(listing.is_approved(listing.load_app(self.root)))
        _write(self.root, 'ro', title='changed after yes')
        self.assertFalse(listing.is_approved(listing.load_app(self.root)))

    def test_approval_should_refuse_a_line_for_another_app(self):
        _write(self.root, 'ro')
        app = listing.load_app(self.root)
        line = listing.approval_line(app, '2026-12-04').replace(' duval ', ' medvibe ')
        (self.root / 'approved.txt').write_text(line)
        self.assertFalse(listing.is_approved(listing.load_app(self.root)))
