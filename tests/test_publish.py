from __future__ import annotations

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image

from tools.publish import cli, http, linkedin, secrets

POST = """---
id: 2026-12-01-demo
date: 2026-12-01
product: duval
linkedin_en_images: [images/01.png, images/02.png]
instagram_images: [images/01.png, images/02.png]
facebook_images: [images/01.png]
youtube_video: video/short.mp4
youtube_title: Grain Calculator in 10 seconds
approved: {approved}
---

## LinkedIn EN

Grain Calculator (new) #AgTech

## Facebook UA

Grain Calculator: склад.

## Instagram UA

Grain Calculator #зерно
"""


def make_post(tmp: str, approved: str = '') -> Path:
    root = Path(tmp) / '2026-12-01-demo'
    (root / 'images').mkdir(parents=True)
    (root / 'video').mkdir()
    (root / 'post.md').write_text(POST.format(approved=approved), encoding='utf-8')
    for name in ('01.png', '02.png'):
        Image.new('RGB', (1080, 1350)).save(root / 'images' / name)
    (root / 'video' / 'short.mp4').write_bytes(b'\x00' * 16)
    return root


class FakeTransport:
    """Answers like the real APIs, keyed by URL fragments."""

    def __init__(self):
        self.calls = []

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.calls.append({'method': method, 'url': url, 'headers': headers or {},
                           'json': json, 'data': data, 'params': params or {}})
        n = len(self.calls)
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
        if url.endswith('/me/accounts'):
            return http.Response(200, {}, {'data': [{'id': 'PAGE', 'name': 'Karavan Studio',
                                                     'access_token': 'page-token'}]})
        if url.endswith('/PAGE') and (params or {}).get('fields') == 'instagram_business_account':
            return http.Response(200, {}, {'instagram_business_account': {'id': 'IG'}})
        if url.endswith('/media_publish') or url.endswith('/feed'):
            return http.Response(200, {}, {'id': 'published-1'})
        if '/media' in url or '/photos' in url:
            return http.Response(200, {}, {'id': f'c{n}'})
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
                [str(make_post(tmp, '2026-12-01 owner via hub')), '--network', 'linkedin_en',
                 '--publish', '--confirm-id', '2026-12-03-other'])
        self.assertEqual(code, 2)
        self.assertEqual(transport.calls, [])

    def test_missing_secret_should_exit_3_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, '2026-12-01 owner via hub')), '--network', 'linkedin_en',
                 '--publish', '--confirm-id', '2026-12-01-demo'], secret=FakeSecrets(fail=True))
        self.assertEqual(code, 3)
        self.assertEqual(transport.calls, [])
        self.assertIn('linkedin-access-token', out)


class LinkedInPublishTest(unittest.TestCase):
    def test_should_upload_each_image_and_post_multi_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, '2026-12-01 owner via hub')), '--network', 'linkedin_en',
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
            root = make_post(tmp, '2026-12-01 owner via hub')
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
                [str(make_post(tmp, '2026-12-01 owner via hub')), '--network', 'instagram',
                 '--publish', '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        children = [c for c in transport.calls if c['url'].endswith('/IG/media')
                    and c['params'].get('is_carousel_item') == 'true']
        self.assertEqual([c['params']['image_url'] for c in children],
                         ['https://signed/01.png', 'https://signed/02.png'])
        carousel = [c for c in transport.calls if c['params'].get('media_type') == 'CAROUSEL'][0]
        self.assertEqual(carousel['params']['caption'], 'Grain Calculator #зерно')
        self.assertTrue(transport.calls[-1]['url'].endswith('/IG/media_publish'))
        self.assertNotIn('value-of-', out)

    def test_facebook_should_attach_unpublished_photos(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, '2026-12-01 owner via hub')), '--network', 'facebook',
                 '--publish', '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        photo = [c for c in transport.calls if c['url'].endswith('/PAGE/photos')][0]
        self.assertEqual(photo['params']['published'], 'false')
        feed = transport.calls[-1]
        self.assertTrue(feed['url'].endswith('/PAGE/feed'))
        self.assertEqual(feed['params']['access_token'], 'page-token')


class YouTubePublishTest(unittest.TestCase):
    def test_upload_should_be_private_until_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, transport, _ = run_cli(
                [str(make_post(tmp, '2026-12-01 owner via hub')), '--network', 'youtube',
                 '--publish', '--confirm-id', '2026-12-01-demo'])
        self.assertEqual(code, 0, out)
        meta = [c for c in transport.calls if 'uploadType=resumable' in c['url']][0]
        self.assertEqual(meta['json']['status']['privacyStatus'], 'private')
        self.assertEqual(meta['json']['snippet']['title'], 'Grain Calculator in 10 seconds')
        self.assertIn('VIDEO1', out)


if __name__ == '__main__':
    unittest.main()
