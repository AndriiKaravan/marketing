from __future__ import annotations

import hashlib
import string
import unittest
import urllib.parse

from tools.publish import http, setup, tiktok


class FakeTikTok:
    def __init__(self, token_body=None, init_body=None):
        self.calls = []
        self.token_body = token_body or {'access_token': 'AT', 'refresh_token': 'RT2',
                                         'open_id': 'OPEN', 'scope': 'user.info.basic,video.upload'}
        self.init_body = init_body or {'data': {'publish_id': 'v_inbox_1', 'upload_url': 'https://up/1'},
                                       'error': {'code': 'ok'}}

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.calls.append({'method': method, 'url': url, 'headers': headers or {}, 'json': json,
                           'data': data, 'params': params or {}})
        if url == tiktok.TOKEN_URL:
            return http.Response(200, {}, self.token_body)
        if url == tiktok.INBOX_INIT_URL:
            return http.Response(200, {}, self.init_body)
        if url == tiktok.CREATOR_INFO_URL:
            return http.Response(200, {}, {'data': {'creator_username': 'karavanstudio.dev',
                                                    'privacy_level_options': ['PUBLIC_TO_EVERYONE', 'SELF_ONLY']},
                                           'error': {'code': 'ok'}})
        if url == tiktok.DIRECT_INIT_URL:
            return http.Response(200, {}, self.init_body)
        if url == tiktok.STATUS_URL:
            return http.Response(200, {}, {'data': {'status': 'PUBLISH_COMPLETE',
                                                    'publicaly_available_post_id': [77150199]},
                                           'error': {'code': 'ok'}})
        if url.startswith(tiktok.VIDEO_QUERY_URL):
            return http.Response(200, {}, {'data': {'videos': [{'id': '77150199', 'view_count': 412,
                                                                'like_count': 7, 'comment_count': 1,
                                                                'share_count': 2}]},
                                           'error': {'code': 'ok'}})
        if url.startswith(tiktok.USER_INFO_URL):
            return http.Response(200, {}, {'data': {'user': {'open_id': 'OPEN',
                                                             'display_name': 'Karavan Studio'}},
                                           'error': {'code': 'ok'}})
        return http.Response(201, {}, None)


class PkceTest(unittest.TestCase):
    def test_challenge_should_be_hex_sha256_of_verifier(self):
        # TikTok desktop login wants hex, not the usual base64url.
        verifier, challenge = tiktok.pkce()
        allowed = set(string.ascii_letters + string.digits + '-._~')
        self.assertTrue(43 <= len(verifier) <= 128)
        self.assertTrue(set(verifier) <= allowed)
        self.assertEqual(challenge, hashlib.sha256(verifier.encode()).hexdigest())

    def test_auth_url_should_ask_only_for_our_scopes_with_s256(self):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(
            tiktok.auth_url('KEY', 'STATE', 'CHAL', setup.REDIRECT_URI)).query)
        self.assertEqual(query['client_key'], ['KEY'])
        self.assertEqual(query['scope'], ['user.info.basic,video.upload,video.publish,video.list'])
        self.assertEqual(query['response_type'], ['code'])
        self.assertEqual(query['code_challenge'], ['CHAL'])
        self.assertEqual(query['code_challenge_method'], ['S256'])
        self.assertEqual(query['redirect_uri'], [setup.REDIRECT_URI])
        self.assertEqual(query['state'], ['STATE'])


class TokenTest(unittest.TestCase):
    def test_refresh_should_save_rotated_refresh_token(self):
        saved = {}
        transport = FakeTikTok()
        token = tiktok.access_token(transport, 'KEY', 'SECRET', 'RT1',
                                    save=lambda name, value: saved.update({name: value}))
        self.assertEqual(token, 'AT')
        self.assertEqual(transport.calls[0]['params']['grant_type'], 'refresh_token')
        self.assertEqual(transport.calls[0]['params']['refresh_token'], 'RT1')
        self.assertEqual(saved, {tiktok.REFRESH_SECRET: 'RT2'})

    def test_error_body_should_raise_without_secret(self):
        transport = FakeTikTok(token_body={'error': 'invalid_grant',
                                           'error_description': 'Refresh token is invalid'})
        with self.assertRaises(RuntimeError) as caught:
            tiktok.access_token(transport, 'KEY', 'SECRET', 'RT1', save=lambda *a: None)
        self.assertIn('invalid_grant', str(caught.exception))
        self.assertNotIn('SECRET', str(caught.exception))

    def test_code_exchange_should_send_verifier_and_redirect(self):
        transport = FakeTikTok()
        body = tiktok.exchange_code(transport, 'KEY', 'SECRET', 'CODE', 'VERIFIER', setup.REDIRECT_URI)
        params = transport.calls[0]['params']
        self.assertEqual(params['grant_type'], 'authorization_code')
        self.assertEqual(params['code_verifier'], 'VERIFIER')
        self.assertEqual(params['redirect_uri'], setup.REDIRECT_URI)
        self.assertEqual(body['refresh_token'], 'RT2')


class UploadDraftTest(unittest.TestCase):
    def test_should_init_file_upload_and_put_whole_file(self):
        transport = FakeTikTok()
        video = b'\x01' * 1000
        publish_id = tiktok.upload_draft(transport, 'AT', video)
        init, put = transport.calls
        self.assertEqual(init['url'], tiktok.INBOX_INIT_URL)
        self.assertEqual(init['headers']['Authorization'], 'Bearer AT')
        self.assertEqual(init['json'], {'source_info': {'source': 'FILE_UPLOAD', 'video_size': 1000,
                                                        'chunk_size': 1000, 'total_chunk_count': 1}})
        self.assertEqual((put['method'], put['url']), ('PUT', 'https://up/1'))
        self.assertEqual(put['headers']['Content-Range'], 'bytes 0-999/1000')
        self.assertEqual(put['headers']['Content-Type'], 'video/mp4')
        self.assertEqual(put['data'], video)
        self.assertEqual(publish_id, 'v_inbox_1')

    def test_init_error_should_raise_before_upload(self):
        transport = FakeTikTok(init_body={'data': {}, 'error': {
            'code': 'spam_risk_too_many_pending_share', 'message': 'too many'}})
        with self.assertRaises(RuntimeError) as caught:
            tiktok.upload_draft(transport, 'AT', b'\x01' * 10)
        self.assertIn('spam_risk_too_many_pending_share', str(caught.exception))
        self.assertEqual(len(transport.calls), 1)

    def test_file_over_single_chunk_limit_should_be_refused(self):
        with self.assertRaises(ValueError):
            tiktok.upload_draft(FakeTikTok(), 'AT', b'\x01' * 11, max_single=10)


class DirectPostTest(unittest.TestCase):
    def test_should_post_with_caption_and_privacy_offered_by_creator_info(self):
        transport = FakeTikTok()
        publish_id = tiktok.publish_direct(transport, 'AT', b'\x01' * 100, 'Підпис #зерно',
                                          'PUBLIC_TO_EVERYONE')
        info, init, put = transport.calls
        self.assertEqual(info['url'], tiktok.CREATOR_INFO_URL)
        self.assertEqual(init['url'], tiktok.DIRECT_INIT_URL)
        self.assertEqual(init['json']['post_info']['title'], 'Підпис #зерно')
        self.assertEqual(init['json']['post_info']['privacy_level'], 'PUBLIC_TO_EVERYONE')
        self.assertEqual(init['json']['source_info']['video_size'], 100)
        self.assertEqual(put['headers']['Content-Range'], 'bytes 0-99/100')
        self.assertEqual(publish_id, 'v_inbox_1')

    def test_privacy_not_offered_should_be_refused_before_upload(self):
        transport = FakeTikTok()
        with self.assertRaises(RuntimeError) as caught:
            tiktok.publish_direct(transport, 'AT', b'\x01', 'x', 'FOLLOWER_OF_CREATOR')
        self.assertIn('PUBLIC_TO_EVERYONE', str(caught.exception))
        self.assertEqual(len(transport.calls), 1)

    def test_init_error_code_should_surface(self):
        transport = FakeTikTok(init_body={'data': {}, 'error': {
            'code': 'unaudited_client_can_only_post_to_private_accounts', 'message': 'private only'}})
        with self.assertRaises(RuntimeError) as caught:
            tiktok.publish_direct(transport, 'AT', b'\x01', 'x', 'PUBLIC_TO_EVERYONE')
        self.assertIn('unaudited_client_can_only_post_to_private_accounts', str(caught.exception))


class StatsTest(unittest.TestCase):
    def test_should_resolve_post_and_read_its_counts(self):
        transport = FakeTikTok()
        stats = tiktok.video_stats(transport, 'AT', 'v_inbox_file~1')
        status, query = transport.calls
        self.assertEqual(status['json'], {'publish_id': 'v_inbox_file~1'})
        self.assertEqual(query['json'], {'filters': {'video_ids': ['77150199']}})
        self.assertIn('view_count', query['url'])
        self.assertEqual(stats, {'id': '77150199', 'view_count': 412, 'like_count': 7,
                                 'comment_count': 1, 'share_count': 2})

    def test_video_posted_by_hand_should_be_read_by_its_video_id(self):
        # Videos the owner uploads in the app have no publish_id, only the id from their link.
        transport = FakeTikTok()
        stats = tiktok.video_stats(transport, 'AT', '77150199')
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(transport.calls[0]['json'], {'filters': {'video_ids': ['77150199']}})
        self.assertEqual(stats['view_count'], 412)

    def test_draft_not_posted_yet_should_give_none(self):
        transport = FakeTikTok()
        transport.request = lambda *a, **k: http.Response(200, {}, {
            'data': {'status': 'SEND_TO_USER_INBOX'}, 'error': {'code': 'ok'}})
        self.assertIsNone(tiktok.video_stats(transport, 'AT', 'v_inbox_file~2'))


class SetupTest(unittest.TestCase):
    def test_sign_in_should_save_refresh_token_and_open_id(self):
        saved = {}
        name = setup.save_tiktok_token(FakeTikTok(), {'access_token': 'AT', 'refresh_token': 'RT',
                                                      'open_id': 'OPEN', 'scope': 'user.info.basic,video.upload'},
                                       save=lambda k, v: saved.update({k: v}))
        self.assertEqual(name, 'Karavan Studio')
        self.assertEqual(saved, {tiktok.REFRESH_SECRET: 'RT', tiktok.OPEN_ID_SECRET: 'OPEN'})

    def test_sign_in_without_upload_scope_should_not_save(self):
        saved = {}
        with self.assertRaises(RuntimeError):
            setup.save_tiktok_token(FakeTikTok(), {'access_token': 'AT', 'refresh_token': 'RT',
                                                   'open_id': 'OPEN', 'scope': 'user.info.basic'},
                                    save=lambda k, v: saved.update({k: v}))
        self.assertEqual(saved, {})


if __name__ == '__main__':
    unittest.main()
