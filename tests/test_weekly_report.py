from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from tools import weekly_report
from tools.publish import http


def _data(**values):
    return {'data': [{'name': k, 'values': [{'value': v}]} for k, v in values.items()]}


class FakeGraph:
    """Answers only the metric names Graph v23 still accepts; old names get a 400 like the real API."""

    def __init__(self):
        self.calls = []

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.calls.append((url, params or {}, headers or {}))
        metrics = set((params or {}).get('metric', '').split(','))
        if url.endswith('IGMEDIA/insights'):
            assert metrics <= {'reach', 'views', 'likes', 'comments', 'saved', 'shares'}, metrics
            return http.Response(200, {}, _data(reach=120, views=310, likes=9))
        if url.endswith('FBPOST/insights'):
            if metrics - {'post_media_view', 'post_total_media_view_unique'}:
                raise http.HttpError('400: The value must be a valid insights metric')
            body = _data(post_media_view=14, post_total_media_view_unique=2)
            for entry in body['data']:
                entry['period'] = 'lifetime'
            # The real API appends a daily row for the same metric; it must not replace the lifetime one.
            body['data'].append({'name': 'post_total_media_view_unique', 'period': 'day',
                                 'values': [{'value': 0}, {'value': 0}]})
            return http.Response(200, {}, body)
        if url.endswith('FBREEL/video_insights'):
            if metrics - {'fb_reels_total_plays', 'blue_reels_play_count', 'post_video_avg_time_watched'}:
                raise http.HttpError('400: The value must be a valid insights metric')
            return http.Response(200, {}, _data(fb_reels_total_plays=14, blue_reels_play_count=5,
                                                post_video_avg_time_watched=27137))
        if url.endswith('/status/fetch/'):
            return http.Response(200, {}, {'data': {'status': 'PUBLISH_COMPLETE',
                                                    'publicaly_available_post_id': [77]},
                                           'error': {'code': 'ok'}})
        if '/video/query/' in url:
            return http.Response(200, {}, {'data': {'videos': [{'id': '77', 'view_count': 412, 'like_count': 7,
                                                                'comment_count': 1, 'share_count': 2}]},
                                           'error': {'code': 'ok'}})
        if 'youtube/v3/videos' in url:
            return http.Response(200, {}, {'items': [{'statistics': {'viewCount': '70', 'likeCount': '2'}}]})
        return http.Response(200, {}, {})


class TikTokRowTest(unittest.TestCase):
    def test_tiktok_should_show_views_and_engagement(self):
        rows = [{'post': 't', 'network': 'tiktok', 'id': 'v_inbox_file~1', 'at': '2026-12-03T18:00'}]
        text = weekly_report.render(date(2026, 11, 30), rows, FakeGraph(), 'TOKEN', tiktok_token='TT')
        self.assertIn('| t | tiktok | 412 | — | likes 7, comments 1, shares 2 |', text)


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
        self.assertIn('| p1 | instagram | 310 | 120 | likes 9 |', text)
        self.assertIn('| p1 | facebook | 14 | 2 |', text)
        self.assertIn('| p1 | linkedin_en | — | — |', text)
        self.assertIn('GA4', text)

    def test_facebook_reel_should_show_plays_and_watch_time(self):
        rows = [{'post': 'r', 'network': 'facebook_reel', 'id': 'FBREEL', 'at': '2026-12-02T10:00'}]
        text = weekly_report.render(date(2026, 11, 30), rows, FakeGraph(), 'TOKEN')
        self.assertIn('| r | facebook_reel | 14 | — | перші 5, середній перегляд 27 с |', text)

    def test_youtube_should_show_view_count_with_bearer_token(self):
        rows = [{'post': 's', 'network': 'youtube', 'id': 'WXHUD2YenzI', 'at': '2026-12-02T10:00'}]
        graph = FakeGraph()
        text = weekly_report.render(date(2026, 11, 30), rows, graph, 'TOKEN', youtube_token='YT')
        self.assertIn('| s | youtube | 70 | — | likes 2 |', text)
        url, params, headers = graph.calls[-1]
        self.assertEqual(headers.get('Authorization'), 'Bearer YT')
        self.assertEqual(params.get('id'), 'WXHUD2YenzI')


if __name__ == '__main__':
    unittest.main()
