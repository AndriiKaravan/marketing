from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.ads import changes


def _write(tmp: Path, operations: list[dict], name: str = '2026-12-04-test.json') -> Path:
    path = tmp / name
    path.write_text(json.dumps({'operations': operations}, ensure_ascii=False), encoding='utf-8')
    return path


def _image(tmp: Path, name: str, size: tuple[int, int]) -> str:
    Image.new('RGB', size, (200, 200, 200)).save(tmp / name)
    return name


class ChangesTest(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._dir.name)

    def tearDown(self):
        self._dir.cleanup()

    def _problems(self, operations):
        return changes.validate(changes.load_change(_write(self.tmp, operations)))

    def test_change_id_should_be_the_file_stem(self):
        change = changes.load_change(_write(self.tmp, [{'type': 'pause', 'campaign': 'A'}]))
        self.assertEqual(change.id, '2026-12-04-test')
        self.assertEqual(change.root, self.tmp)

    def test_unknown_type_should_be_a_problem(self):
        problems = self._problems([{'type': 'delete_account'}])
        self.assertTrue(any('delete_account' in p for p in problems))

    def test_headline_over_30_should_name_the_text(self):
        long = 'Ц' * 31
        problems = self._problems([{'type': 'add_assets', 'campaign': 'A', 'headlines': [long]}])
        self.assertTrue(any(long in p for p in problems))

    def test_sixth_headline_should_be_a_problem(self):
        op = {'type': 'create_campaign', 'name': 'X', 'app_id': 'a', 'store': 'GOOGLE_APP_STORE',
              'goal': 'installs', 'geo': [2616], 'languages': [1030], 'daily_budget_usd': 5,
              'target_cpa_usd': 1, 'status': 'PAUSED',
              'assets': {'headlines': [f'H{i}' for i in range(6)], 'descriptions': ['D']}}
        problems = self._problems([op])
        self.assertTrue(any('headlines' in p and '6' in p for p in problems))

    def test_description_over_90_should_be_a_problem(self):
        problems = self._problems([{'type': 'add_assets', 'campaign': 'A', 'descriptions': ['д' * 91]}])
        self.assertEqual(len(problems), 1)

    def test_missing_image_file_should_be_a_problem(self):
        problems = self._problems([{'type': 'add_assets', 'campaign': 'A', 'images': ['nope.png']}])
        self.assertTrue(any('nope.png' in p for p in problems))

    def test_image_wrong_ratio_should_be_a_problem(self):
        good = _image(self.tmp, 'square.png', (1000, 1000))
        bad = _image(self.tmp, 'odd.png', (1000, 700))
        problems = self._problems([{'type': 'add_assets', 'campaign': 'A', 'images': [good, bad]}])
        self.assertEqual(len(problems), 1)
        self.assertIn('odd.png', problems[0])

    def test_empty_geo_should_be_a_problem(self):
        # An empty location list removes every country: the campaign would run worldwide.
        problems = self._problems([{'type': 'set_geo', 'campaign': 'A', 'ids': []}])
        self.assertEqual(len(problems), 1)

    def test_string_ids_should_be_a_problem(self):
        problems = self._problems([{'type': 'set_languages', 'campaign': 'A', 'ids': ['1036']}])
        self.assertEqual(len(problems), 1)

    def test_valid_file_should_have_no_problems(self):
        wide = _image(self.tmp, 'wide.png', (1200, 628))
        tall = _image(self.tmp, 'tall.png', (1200, 1500))
        ops = [{'type': 'add_assets', 'campaign': 'A', 'headlines': ['Ліки вчасно'],
                'descriptions': ['Опис'], 'images': [wide, tall], 'youtube': ['Ttahdl9cpvs']},
               {'type': 'pause', 'campaign': 'B'}, {'type': 'set_geo', 'campaign': 'B', 'ids': [2616]}]
        self.assertEqual(self._problems(ops), [])


if __name__ == '__main__':
    unittest.main()
