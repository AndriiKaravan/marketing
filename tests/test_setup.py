from __future__ import annotations

import unittest
import urllib.parse

from tools.publish import http, setup


class RecordingTransport:
    def __init__(self, body):
        self.body = body
        self.calls = []

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.calls.append((method, url, params or {}))
        return http.Response(200, {}, self.body)


class LinkedInSetupTest(unittest.TestCase):
    def test_auth_url_should_request_posting_scope_and_carry_state(self):
        url = setup.linkedin_auth_url('CID', 'STATE')
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertEqual(query['client_id'], ['CID'])
        self.assertEqual(query['state'], ['STATE'])
        self.assertEqual(query['redirect_uri'], [setup.REDIRECT_URI])
        self.assertIn('w_member_social', query['scope'][0].split())

    def test_code_exchange_should_return_token_and_days(self):
        transport = RecordingTransport({'access_token': 'AT', 'expires_in': 5184000})
        token, days = setup.linkedin_exchange(transport, 'CODE', 'CID', 'SECRET')
        self.assertEqual((token, days), ('AT', 60))
        method, url, params = transport.calls[0]
        self.assertEqual(params['grant_type'], 'authorization_code')
        self.assertEqual(params['redirect_uri'], setup.REDIRECT_URI)


class MetaSetupTest(unittest.TestCase):
    def test_exchange_should_ask_for_long_lived_token(self):
        transport = RecordingTransport({'access_token': 'LONG'})
        self.assertEqual(setup.meta_long_token(transport, 'APP', 'APPSECRET', 'SHORT'), 'LONG')
        _, url, params = transport.calls[0]
        self.assertTrue(url.endswith('/oauth/access_token'))
        self.assertEqual(params['grant_type'], 'fb_exchange_token')
        self.assertEqual(params['fb_exchange_token'], 'SHORT')


class MetaPageTokenTest(unittest.TestCase):
    def test_should_pick_page_by_id_not_name(self):
        transport = RecordingTransport({'data': [
            {'id': '1', 'name': 'Karavan Studio', 'access_token': 'WRONG'},
            {'id': '1481507348377938', 'name': 'Karavan Studio', 'access_token': 'PAGE'}]})
        self.assertEqual(setup.meta_page_token(transport, 'LONG'), 'PAGE')

    def test_profile_php_id_should_not_match_graph_page(self):
        # facebook.com/profile.php?id=61596723076608 is not the id Graph returns for the page.
        transport = RecordingTransport({'data': [
            {'id': '61596723076608', 'name': 'Karavan Studio', 'access_token': 'WRONG'}]})
        with self.assertRaises(RuntimeError):
            setup.meta_page_token(transport, 'LONG')

    def test_missing_page_should_raise(self):
        with self.assertRaises(RuntimeError):
            setup.meta_page_token(RecordingTransport({'data': []}), 'LONG')


class YouTubeSetupTest(unittest.TestCase):
    def test_auth_url_should_be_offline_with_upload_scope(self):
        url = setup.youtube_auth_url('CID', 'STATE')
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertEqual(query['access_type'], ['offline'])
        self.assertEqual(query['prompt'], ['consent'])
        self.assertEqual(query['scope'][0].split(),
                         ['https://www.googleapis.com/auth/youtube.upload',
                          'https://www.googleapis.com/auth/youtube.readonly'])

    def test_channel_check_should_be_read_only_mine(self):
        transport = RecordingTransport({'items': [{'id': 'UC1', 'snippet': {'title': 'Karavan Studio'}}]})
        self.assertEqual(setup.youtube_channel(transport, 'AT'), ('UC1', 'Karavan Studio'))
        method, url, params = transport.calls[0]
        self.assertEqual(method, 'GET')
        self.assertTrue(url.endswith('/youtube/v3/channels'))
        self.assertEqual(params, {'part': 'snippet', 'mine': 'true'})

    def test_expected_channel_should_be_karavan_studio(self):
        self.assertEqual(setup.YOUTUBE_CHANNEL_ID, 'UCbKvTSXV5owWKFo9v-mtZ1A')

    def test_wrong_channel_should_not_save_token(self):
        saved = []
        transport = RecordingTransport({'items': [{'id': 'UCother', 'snippet': {'title': 'Personal'}}]})
        with self.assertRaises(RuntimeError):
            setup.save_youtube_token(transport, {'access_token': 'AT', 'refresh_token': 'RT'},
                                     save=lambda name, value: saved.append(name))
        self.assertEqual(saved, [])

    def test_right_channel_should_save_token(self):
        saved = []
        transport = RecordingTransport({'items': [{'id': 'UCbKvTSXV5owWKFo9v-mtZ1A',
                                                   'snippet': {'title': 'Karavan Studio'}}]})
        setup.save_youtube_token(transport, {'access_token': 'AT', 'refresh_token': 'RT'},
                                 save=lambda name, value: saved.append((name, value)))
        self.assertEqual(saved, [('youtube-refresh-token', 'RT')])

    def test_no_channel_should_raise(self):
        with self.assertRaises(RuntimeError):
            setup.youtube_channel(RecordingTransport({'items': []}), 'AT')


if __name__ == '__main__':
    unittest.main()
