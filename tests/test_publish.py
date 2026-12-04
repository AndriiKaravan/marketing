from __future__ import annotations

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image

from tools import package
from tools.publish import cli, http, linkedin, secrets, youtube

POST = """---
id: 2026-12-01-demo
date: 2026-12-01
product: duval
linkedin_en_images: [images/01.png, images/02.png]
instagram_images: [images/01.png, images/02.png]
facebook_images: [images/01.png]
youtube_video: video/short.mp4
youtube_title: Grain Calculator in 10 seconds
facebook_reel: video/short.mp4
tiktok_video: video/short.mp4
approved: {approved}
---

## LinkedIn EN

Grain Calculator (new) #AgTech

## Facebook UA

Grain Calculator: склад.

## Instagram UA

Grain Calculator #зерно

## Facebook Reel UA

Grain Calculator: залікова вага за секунди.

## TikTok UA

Залікова вага за секунди #зерно
"""


def make_post(tmp: str, approved: bool = False) -> Path:
    root = Path(tmp) / '2026-12-01-demo'
    (root / 'images').mkdir(parents=True)
    (root / 'video').mkdir()
    (root / 'post.md').write_text(POST.format(approved=''), encoding='utf-8')
    for name in ('01.png', '02.png'):
        Image.new('RGB', (1080, 1350)).save(root / 'images' / name)
    (root / 'video' / 'short.mp4').write_bytes(b'\x00' * 16)
    if approved:
        line = package.approval_line(package.load_post(root), '2026-12-01')
        (root / 'post.md').write_text(POST.format(approved=line), encoding='utf-8')
    return root


class FakeTransport:
    """Answers like the real APIs, keyed by URL fragments."""

    def __init__(self):
        self.calls = []

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.calls.append({'method': method, 'url': url, 'headers': headers or {},
                           'json': json, 'data': data, 'params': params or {}})
        n = len(self.calls)
        if url.endswith('/video_reels') and (params or {}).get('upload_phase') == 'start':
            return http.Response(200, {}, {'video_id': 'REEL1', 'upload_url': 'https://rupload/REEL1'})
        if url.startswith('https://rupload.facebook.com/'):
            return http.Response(200, {}, {'success': True})
        if url.endswith('/video_reels') and (params or {}).get('upload_phase') == 'finish':
            return http.Response(200, {}, {'success': True})
        if url.endswith('/v2/userinfo'):
            return http.Response(200, {}, {'sub': 'abc'})
        if 'images?action=initializeUpload' in url:
            return http.Response(200, {}, {'value': {'uploadUrl': f'https://upload/{n}',
                                                     'image': f'urn:li:image:{n}'}})
        if url == 'https://upload/yt':
            return http.Response(200, {}, {'id': 'VIDEO1'})
        if url.startswith('https://upload/'):
            return http.Response(201, {}, None)
        if url.endswith('/rest/posts'):
            return http.Response(201, {'x-restli-id': 'urn:li:share:1'}, None)
        if url.endswith('/me') and 'instagram_business_account' in (params or {}).get('fields', ''):
            return http.Response(200, {}, {'id': '1481507348377938', 'name': 'Karavan Studio',
                                           'instagram_business_account': {'id': '17841407322028866'}})
        if url.endswith('/media_publish') or url.endswith('/feed'):
            return http.Response(200, {}, {'id': 'published-1'})
        if '/media' in url or '/photos' in url:
            return http.Response(200, {}, {'id': f'c{n}'})
        if url == 'https://open.tiktokapis.com/v2/oauth/token/':
            return http.Response(200, {}, {'access_token': 'tt-access', 'refresh_token': 'tt-rotated'})
        if url.endswith('/inbox/video/init/'):
            return http.Response(200, {}, {'data': {'publish_id': 'v_inbox_9',
                                                    'upload_url': 'https://tt-upload/9'},
                                           'error': {'code': 'ok'}})
        if url.endswith('/creator_info/query/'):
            return http.Response(200, {}, {'data': {'privacy_level_options': ['PUBLIC_TO_EVERYONE', 'SELF_ONLY']},
                                           'error': {'code': 'ok'}})
        if url.endswith('/post/publish/video/init/'):
            return http.Response(200, {}, {'data': {'publish_id': 'p_pub_5', 'upload_url': 'https://tt-upload/5'},
                                           'error': {'code': 'ok'}})
        if url.startswith('https://tt-upload/'):
            return http.Response(201, {}, None)
        if url.endswith('/token'):
            return http.Response(200, {}, {'access_token': 'yt-access'})
        if 'uploadType=resumable' in url:
            return http.Response(200, {'Location': 'https://upload/yt'}, None)
        return http.Response(200, {}, {'id': f'x{n}', 'status_code': 'FINISHED'})


class FakeHost:
    def url_for(self, path):
        return f'https://signed/{Path(path).name}'


class FakeSecrets:
    def __init__(self, fail: bool = False):
        self.asked = []
        self.fail = fail

    def __call__(self, name):
        self.asked.append(name)
        if self.fail:
            raise secrets.SecretError(f'secret {name} is not available')
        if name == 'youtube-oauth-client':
            return '{"installed": {"client_id": "id", "client_secret": "value-of-client"}}'
        return f'value-of-{name}'


def run_cli(argv, transport=None, secret=None):
    transport = transport or FakeTransport()
    secret = secret or FakeSecrets()
    out = io.StringIO()
    with redirect_stdout(out):
        code = cli.main(argv, transport=transport, get_secret=secret, host=FakeHost())
    return code, out.getvalue(), transport, secret


class LittleTextTest(unittest.TestCase):
    def test_reserved_chars_should_be_escaped_and_hashtags_linked(self):
        self.assertEqual(linkedin.little_text('Calc (new) #AgTech'),
                         'Calc \\(new\\) {hashtag|\\#|AgTech}')


class RedactTest(unittest.TestCase):
    def test_token_params_should_be_hidden(self):
        self.assertEqual(http.redact('https://x/y?access_token=abc&a=1'),
                         'https://x/y?access_token=***&a=1')


class UrllibTransportTest(unittest.TestCase):
    def test_post_params_should_go_in_form_body_not_url(self):
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        seen = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen['path'] = self.path
                seen['body'] = self.rfile.read(int(self.headers['Content-Length'])).decode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"id": "1"}')

            def log_message(self, *args):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.handle_request, daemon=True).start()
        response = http.UrllibTransport().request(
            'POST', f'http://127.0.0.1:{server.server_port}/feed',
            params={'message': 'довгий текст ' * 300, 'access_token': 'tok'})
        server.server_close()
        self.assertEqual(response.body, {'id': '1'})
        self.assertEqual(seen['path'], '/feed')
        self.assertIn('access_token=tok', seen['body'])

    def test_binary_upload_should_not_be_labelled_as_form(self):
        # urllib labels any body as a form by default; LinkedIn's image upload URL rejects that with 400.
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        seen = {}

        class Handler(BaseHTTPRequestHandler):
            def do_PUT(self):
                seen['type'] = self.headers['Content-Type']
                seen['body'] = self.rfile.read(int(self.headers['Content-Length']))
                self.send_response(201)
                self.end_headers()

            def log_message(self, *args):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.handle_request, daemon=True).start()
        http.UrllibTransport().request('PUT', f'http://127.0.0.1:{server.server_port}/upload',
                                       data=b'\x89PNG')
        server.server_close()
        self.assertEqual(seen['type'], 'application/octet-stream')
        self.assertEqual(seen['body'], b'\x89PNG')


class SecretsTest(unittest.TestCase):
    def test_missing_secret_should_raise_without_value(self):
        def runner(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 1, stdout='', stderr='NOT_FOUND: Secret x\n')
        with self.assertRaises(secrets.SecretError) as ctx:
            secrets.get_secret('meta-page-token', runner=runner)
        self.assertIn('meta-page-token', str(ctx.exception))

    def test_put_secret_should_pass_value_only_via_stdin(self):
        calls = []

        def runner(cmd, **kwargs):
            calls.append((cmd, kwargs.get('input')))
            return subprocess.CompletedProcess(cmd, 0 if len(calls) == 2 else 1, stdout='', stderr='')
        secrets.put_secret('linkedin-access-token', 'SECRET-VALUE', runner=runner)
        create_cmd, stdin = calls[1]
        self.assertIn('create', create_cmd)
        self.assertEqual(stdin, 'SECRET-VALUE')
        self.assertFalse(any('SECRET-VALUE' in part for cmd, _ in calls for part in cmd))

    def test_gcloud_should_run_with_python_312_when_available(self):
        seen = {}

        def runner(cmd, **kwargs):
            seen.update(kwargs.get('env') or {})
            return subprocess.CompletedProcess(cmd, 0, stdout='tok', stderr='')
        secrets.get_secret('x', runner=runner)
        if Path(secrets.GCLOUD_PYTHON).exists():
            self.assertEqual(seen.get('CLOUDSDK_PYTHON'), secrets.GCLOUD_PYTHON)

    def test_secret_value_should_be_stripped(self):
        def runner(cmd, **kwargs):
            self.assertIn('--project=ks-hub-reports', cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout='tok\n', stderr='')
        self.assertEqual(secrets.get_secret('x', runner=runner), 'tok')


class DryRunTest(unittest.TestCase):
    def test_dry_run_should_not_touch_secrets_or_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, secret = run_cli([str(make_post(tmp)), '--network', 'linkedin_en'])
        self.assertEqual(code, 0)
        self.assertEqual(transport.calls, [])
        self.assertEqual(secret.asked, [])
        self.assertIn('POST https://api.linkedin.com/rest/posts', out)
        self.assertIn('DRY RUN', out)


class GateTest(unittest.TestCase):
    def test_publish_without_approval_should_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, secret = run_cli(
                [str(make_post(tmp)), '--network', 'linkedin_en', '--publish',
                 '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 2)
        self.assertEqual(transport.calls, [])
        self.assertEqual(secret.asked, [])

    def test_publish_with_wrong_id_should_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'linkedin_en',
                 '--publish', '--confirm-id', '2026-12-03-other'])
        self.assertEqual(code, 2)
        self.assertEqual(transport.calls, [])

    def test_missing_secret_should_exit_3_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'linkedin_en',
                 '--publish', '--confirm-id', '2026-12-01-demo'], secret=FakeSecrets(fail=True))
        self.assertEqual(code, 3)
        self.assertEqual(transport.calls, [])
        self.assertIn('linkedin-access-token', out)


class LinkedInPublishTest(unittest.TestCase):
    def test_should_upload_each_image_and_post_multi_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'linkedin_en',
                 '--publish', '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        post = transport.calls[-1]
        self.assertTrue(post['url'].endswith('/rest/posts'))
        self.assertEqual(post['json']['author'], 'urn:li:person:abc')
        self.assertEqual(len(post['json']['content']['multiImage']['images']), 2)
        self.assertIn('{hashtag|\\#|AgTech}', post['json']['commentary'])
        self.assertEqual(post['headers']['Authorization'], 'Bearer value-of-linkedin-access-token')
        self.assertIn('urn:li:share:1', out)
        self.assertNotIn('value-of-', out)

    def test_publish_should_be_logged_and_dry_run_not(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = make_post(tmp, approved=True)
            run_cli([str(root), '--network', 'linkedin_en'])
            self.assertFalse((root / 'published.json').exists())
            run_cli([str(root), '--network', 'linkedin_en', '--publish',
                     '--confirm-id', '2026-12-01-demo'])
            entries = json.loads((root / 'published.json').read_text())
        self.assertEqual(entries[0]['network'], 'linkedin_en')
        self.assertEqual(entries[0]['id'], 'urn:li:share:1')


class MetaPublishTest(unittest.TestCase):
    def test_instagram_should_publish_carousel_of_children(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'instagram',
                 '--publish', '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        children = [c for c in transport.calls if c['url'].endswith('/17841407322028866/media')
                    and c['params'].get('is_carousel_item') == 'true']
        self.assertEqual([c['params']['image_url'] for c in children],
                         ['https://signed/01.png', 'https://signed/02.png'])
        carousel = [c for c in transport.calls if c['params'].get('media_type') == 'CAROUSEL'][0]
        self.assertEqual(carousel['params']['caption'], 'Grain Calculator #зерно')
        self.assertTrue(transport.calls[-1]['url'].endswith('/17841407322028866/media_publish'))
        self.assertNotIn('value-of-', out)

    def test_facebook_should_attach_unpublished_photos(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'facebook',
                 '--publish', '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        photo = [c for c in transport.calls if c['url'].endswith('/1481507348377938/photos')][0]
        self.assertEqual(photo['params']['published'], 'false')
        feed = transport.calls[-1]
        self.assertTrue(feed['url'].endswith('/1481507348377938/feed'))
        self.assertEqual(feed['params']['access_token'], 'value-of-meta-page-token')


class FacebookReelTest(unittest.TestCase):
    def test_reel_should_start_upload_by_public_url_and_publish_with_caption(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'facebook_reel', '--publish',
                 '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        reels = [c for c in transport.calls if '/video_reels' in c['url'] or 'rupload' in c['url']]
        start, upload, finish = reels
        self.assertTrue(start['url'].endswith('/1481507348377938/video_reels'))
        self.assertEqual(start['params']['upload_phase'], 'start')
        self.assertTrue(upload['url'].endswith('/REEL1'))
        self.assertEqual(upload['headers']['file_url'], 'https://signed/short.mp4')
        self.assertEqual(upload['headers']['Authorization'], 'OAuth value-of-meta-page-token')
        self.assertEqual(finish['params']['video_state'], 'PUBLISHED')
        self.assertEqual(finish['params']['video_id'], 'REEL1')
        self.assertEqual(finish['params']['description'], 'Grain Calculator: залікова вага за секунди.')
        self.assertIn('REEL1', out)

    def test_reel_dry_run_should_succeed(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _, _ = run_cli([str(make_post(tmp)), '--network', 'facebook_reel'])
        self.assertEqual(code, 0, out)

    def test_reel_without_video_should_fail_before_any_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_post(tmp)
            text = (root / 'post.md').read_text(encoding='utf-8').replace('facebook_reel: video/short.mp4\n', '')
            (root / 'post.md').write_text(text, encoding='utf-8')
            code, out, transport, _ = run_cli([str(root), '--network', 'facebook_reel'])
        self.assertEqual(code, 1)
        self.assertIn('facebook_reel', out)


class YouTubePublishTest(unittest.TestCase):
    def test_approved_publish_should_upload_public(self):
        # Owner, 01.12: Shorts go out public; the approval gate is the only check.
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'youtube',
                 '--publish', '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        meta = [c for c in transport.calls if 'uploadType=resumable' in c['url']][0]
        self.assertEqual(meta['json']['status']['privacyStatus'], 'public')
        self.assertEqual(meta['json']['snippet']['title'], 'Grain Calculator in 10 seconds')
        self.assertIn('VIDEO1', out)

    def test_youtube_privacy_unlisted_should_reach_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_post(tmp, approved=True)
            post_md = root / 'post.md'
            post_md.write_text(post_md.read_text(encoding='utf-8').replace('---\n', '---\nyoutube_privacy: unlisted\n', 1),
                               encoding='utf-8')
            code, out, transport, _ = run_cli([str(root), '--network', 'youtube', '--publish',
                                               '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        meta = [c for c in transport.calls if 'uploadType=resumable' in c['url']][0]
        self.assertEqual(meta['json']['status']['privacyStatus'], 'unlisted')

    def test_youtube_upload_should_refuse_unknown_privacy(self):
        with self.assertRaises(ValueError):
            youtube.upload(FakeTransport(), 'tok', Path('x.mp4'), 'T', 'D', privacy='private')

    def test_removed_audit_flag_should_be_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit):
            run_cli([str(make_post(tmp, approved=True)), '--network', 'youtube', '--publish',
                     '--confirm-id', '2026-12-01-demo', '--allow-private-before-audit'])

    def test_dry_run_should_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _, _ = run_cli([str(make_post(tmp)), '--network', 'youtube'])
        self.assertEqual(code, 0, out)


class TikTokPublishTest(unittest.TestCase):
    def test_approved_publish_should_upload_draft_save_token_and_copy_caption(self):
        saved, copied = {}, []
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            transport = FakeTransport()
            with redirect_stdout(out):
                code = cli.main([str(make_post(tmp, approved=True)), '--network', 'tiktok', '--publish',
                                 '--confirm-id', '2026-12-01-demo'],
                                transport=transport, get_secret=FakeSecrets(), host=FakeHost(),
                                save_secret=lambda k, v: saved.update({k: v}), clipboard=copied.append)
        self.assertEqual(code, 0, out.getvalue())
        put = [c for c in transport.calls if c['url'].startswith('https://tt-upload/')][0]
        self.assertEqual(put['headers']['Content-Range'], 'bytes 0-15/16')
        self.assertEqual(saved, {'tiktok-refresh-token': 'tt-rotated'})
        self.assertEqual(copied, ['Залікова вага за секунди #зерно'])
        self.assertIn('v_inbox_9', out.getvalue())

    def test_dry_run_should_send_nothing_and_save_nothing(self):
        saved = {}
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with redirect_stdout(out):
                code = cli.main([str(make_post(tmp)), '--network', 'tiktok'],
                                save_secret=lambda k, v: saved.update({k: v}), clipboard=lambda t: None)
        self.assertEqual(code, 0, out.getvalue())
        self.assertEqual(saved, {})

    def test_privacy_flag_should_post_directly_with_caption(self):
        copied = []
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            transport = FakeTransport()
            with redirect_stdout(out):
                code = cli.main([str(make_post(tmp, approved=True)), '--network', 'tiktok', '--publish',
                                 '--confirm-id', '2026-12-01-demo', '--tiktok-privacy', 'SELF_ONLY'],
                                transport=transport, get_secret=FakeSecrets(), host=FakeHost(),
                                save_secret=lambda k, v: None, clipboard=copied.append)
        self.assertEqual(code, 0, out.getvalue())
        init = [c for c in transport.calls if c['url'].endswith('/post/publish/video/init/')][0]
        self.assertEqual(init['json']['post_info'], {'title': 'Залікова вага за секунди #зерно',
                                                     'privacy_level': 'SELF_ONLY'})
        self.assertFalse(any('/inbox/' in c['url'] for c in transport.calls))
        self.assertEqual(copied, [])
        self.assertIn('p_pub_5', out.getvalue())

    def test_without_video_should_fail_before_any_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_post(tmp)
            text = (root / 'post.md').read_text(encoding='utf-8').replace('tiktok_video: video/short.mp4\n', '')
            (root / 'post.md').write_text(text, encoding='utf-8')
            code, out, transport, _ = run_cli([str(root), '--network', 'tiktok'])
        self.assertEqual(code, 1)
        self.assertIn('tiktok_video', out)


class RobustnessTest(unittest.TestCase):
    def test_second_publish_to_same_network_should_be_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_post(tmp, approved=True)
            args = [str(root), '--network', 'linkedin_en', '--publish', '--confirm-id', '2026-12-01-demo']
            first, _, _, _ = run_cli(args)
            second, out, transport, _ = run_cli(args)
            third, _, _, _ = run_cli(args + ['--republish'])
        self.assertEqual((first, second, third), (0, 2, 0))
        self.assertEqual(transport.calls, [])
        self.assertIn('already published', out)

    def test_token_for_another_page_should_fail_before_upload(self):
        class OtherPage(FakeTransport):
            def request(self, method, url, headers=None, json=None, data=None, params=None):
                if url.endswith('/me'):
                    self.calls.append({'url': url})
                    return http.Response(200, {}, {'id': '999', 'name': 'Karavan Studio',
                                                   'instagram_business_account': {'id': 'IG'}})
                return super().request(method, url, headers, json, data, params)
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'facebook', '--publish',
                 '--confirm-id', '2026-12-01-demo'], transport=OtherPage())
        self.assertEqual(code, 4)
        self.assertEqual(len(transport.calls), 1)

    def test_page_linked_to_another_instagram_should_fail_before_upload(self):
        class OtherInstagram(FakeTransport):
            def request(self, method, url, headers=None, json=None, data=None, params=None):
                if url.endswith('/me'):
                    self.calls.append({'url': url})
                    return http.Response(200, {}, {'id': '1481507348377938', 'name': 'Karavan Studio',
                                                   'instagram_business_account': {'id': '42'}})
                return super().request(method, url, headers, json, data, params)
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'instagram', '--publish',
                 '--confirm-id', '2026-12-01-demo'], transport=OtherInstagram())
        self.assertEqual(code, 4)
        self.assertEqual(len(transport.calls), 1)

    def test_meta_dry_runs_should_succeed(self):
        for network in ('facebook', 'instagram'):
            with tempfile.TemporaryDirectory() as tmp:
                code, out, _, _ = run_cli([str(make_post(tmp)), '--network', network])
            self.assertEqual(code, 0, out)

    def test_youtube_dry_run_should_succeed(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _, _ = run_cli([str(make_post(tmp)), '--network', 'youtube'])
        self.assertEqual(code, 0, out)
        self.assertIn('uploadType=resumable', out)

    def test_network_error_should_exit_4_without_traceback(self):
        import urllib.error

        class Down:
            def request(self, *args, **kwargs):
                raise urllib.error.URLError('no route')
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _, _ = run_cli([str(make_post(tmp, approved=True)), '--network', 'linkedin_en',
                                       '--publish', '--confirm-id', '2026-12-01-demo'], transport=Down())
        self.assertEqual(code, 4)
        self.assertIn('URLError', out)

    def test_network_without_text_should_fail_before_any_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, secret = run_cli(
                [str(make_post(tmp, approved=True)), '--network', 'linkedin_ua', '--publish',
                 '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 1)
        self.assertEqual(transport.calls, [])
        self.assertEqual(secret.asked, [])


if __name__ == '__main__':
    unittest.main()
