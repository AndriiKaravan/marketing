from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from tools import weekly_report
from tools.publish import http


class FakeGraph:
    def request(self, method, url, headers=None, json=None, data=None, params=None):
        if url.endswith('/insights') and 'IGMEDIA' in url:
            return http.Response(200, {}, {'data': [{'name': 'reach', 'values': [{'value': 120}]},
                                                    {'name': 'likes', 'values': [{'value': 9}]}]})
        if url.endswith('/insights'):
            return http.Response(200, {}, {'data': [
                {'name': 'post_impressions_unique', 'values': [{'value': 300}]}]})
        return http.Response(200, {}, {})


class PublishLogTest(unittest.TestCase):
    def test_record_should_append_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            weekly_report.record(root, 'instagram', 'IGMEDIA', when='2026-12-01T10:00')
            weekly_report.record(root, 'facebook', 'FBPOST', when='2026-12-01T10:05')
            entries = json.loads((root / 'published.json').read_text())
        self.assertEqual([e['network'] for e in entries], ['instagram', 'facebook'])


class WeekTest(unittest.TestCase):
    def test_should_pick_posts_published_in_the_week(self):
        with tempfile.TemporaryDirectory() as tmp:
            content = Path(tmp)
            for slug, when in (('a', '2026-11-30T09:00'), ('b', '2026-12-06T22:00'),
                               ('c', '2026-12-07T08:00')):
                (content / slug).mkdir()
                weekly_report.record(content / slug, 'instagram', f'id-{slug}', when=when)
            rows = weekly_report.published_in_week(content, date(2026, 11, 30))
        self.assertEqual([r['post'] for r in rows], ['a', 'b'])


class RenderTest(unittest.TestCase):
    def test_report_should_show_reach_and_unavailable_networks(self):
        rows = [{'post': 'p1', 'network': 'instagram', 'id': 'IGMEDIA', 'at': '2026-12-01T10:00'},
                {'post': 'p1', 'network': 'facebook', 'id': 'FBPOST', 'at': '2026-12-01T10:00'},
                {'post': 'p1', 'network': 'linkedin_en', 'id': 'urn:li:share:1',
                 'at': '2026-12-01T10:00'}]
        text = weekly_report.render(date(2026, 11, 30), rows, FakeGraph(), 'TOKEN')
        self.assertIn('| p1 | instagram | 120 | likes 9 |', text)
        self.assertIn('| p1 | facebook | 300 |', text)
        self.assertIn('| p1 | linkedin_en | — |', text)
        self.assertIn('GA4', text)


if __name__ == '__main__':
    unittest.main()
