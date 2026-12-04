from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image

from tools.play import cli, listing
from tools.publish.http import Response

PACKAGE = 'com.amlltd.duval'


class FakePlay:
    def __init__(self, live=None, fail_on=None):
        self.requests = []
        self.live = live if live is not None else {'pl-PL': {'title': 'Grain Calculator.',
                                                             'shortDescription': 'old', 'fullDescription': 'old'}}
        self.fail_on = fail_on

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.requests.append((method, url, json, data, headers))
        if self.fail_on and self.fail_on in url and method != 'DELETE':
            return Response(400, {}, {'error': {'message': 'bad listing'}})
        if url.endswith('/edits') and method == 'POST':
            return Response(200, {}, {'id': 'E1'})
        if '/listings/' in url and method == 'GET':
            lang = url.rsplit('/', 1)[-1]
            if lang in self.live:
                return Response(200, {}, {'language': lang, **self.live[lang]})
            return Response(404, {}, {'error': {'message': 'not found'}})
        return Response(200, {}, {})

    def calls(self, method, part):
        return [r for r in self.requests if r[0] == method and part in r[1]]


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'duval'
        self.root.mkdir()
        for name in ('a.png', 'b.png'):
            Image.new('RGB', (1080, 2126), 'white').save(self.root / name)
        (self.root / 'pl-PL.json').write_text(json.dumps({
            'title': 'Grain Calculator: skup zboża', 'short_description': 'nowy',
            'full_description': 'nowy opis', 'phone_screenshots': ['a.png', 'b.png']}), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, *args, play=None):
        play = play or FakePlay()
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.run([str(self.root), *args], transport=play, token=lambda: 'T')
        return code, out.getvalue(), play

    def _approve(self):
        app = listing.load_app(self.root)
        (self.root / 'approved.txt').write_text(listing.approval_line(app, '2026-12-04'))

    def test_dry_run_should_print_changes_and_delete_the_edit_without_commit(self):
        code, out, play = self._run()
        self.assertEqual(code, 0)
        self.assertIn('title', out)
        self.assertIn('Grain Calculator: skup zboża', out)
        self.assertEqual(play.calls('PUT', '/listings/'), [])
        self.assertEqual(play.calls('POST', ':commit'), [])
        self.assertEqual(len(play.calls('DELETE', '/edits/E1')), 1)

    def test_dry_run_should_mark_a_language_new_on_the_store(self):
        code, out, _ = self._run(play=FakePlay(live={}))
        self.assertEqual(code, 0)
        self.assertIn('new language', out)

    def test_apply_should_refuse_without_approval(self):
        code, out, play = self._run('--apply', '--confirm-app', PACKAGE)
        self.assertEqual(code, cli.EXIT_GATE)
        self.assertEqual(play.requests, [])

    def test_apply_should_refuse_a_wrong_confirm_app(self):
        self._approve()
        code, _, play = self._run('--apply', '--confirm-app', 'com.karavan.medvibe')
        self.assertEqual(code, cli.EXIT_GATE)
        self.assertEqual(play.requests, [])

    def test_apply_should_refuse_invalid_files_before_any_request(self):
        (self.root / 'ro.json').write_text(json.dumps({'title': 'x' * 31, 'short_description': 's',
                                                       'full_description': 'f'}))
        self._approve()
        code, out, play = self._run('--apply', '--confirm-app', PACKAGE)
        self.assertEqual(code, cli.EXIT_INVALID)
        self.assertEqual(play.requests, [])

    def test_apply_should_update_texts_replace_screenshots_commit_and_record(self):
        self._approve()
        code, out, play = self._run('--apply', '--confirm-app', PACKAGE)
        self.assertEqual(code, 0, out)
        put = play.calls('PUT', '/listings/pl-PL')[0]
        self.assertEqual(put[2], {'language': 'pl-PL', 'title': 'Grain Calculator: skup zboża',
                                  'shortDescription': 'nowy', 'fullDescription': 'nowy opis'})
        self.assertEqual(len(play.calls('DELETE', '/listings/pl-PL/phoneScreenshots')), 1)
        uploads = play.calls('POST', '/upload/')
        self.assertEqual(len(uploads), 2)
        self.assertEqual(uploads[0][4]['Content-Type'], 'image/png')
        self.assertEqual(len(play.calls('POST', '/edits/E1:commit')), 1)
        record = json.loads((self.root / 'applied.json').read_text())
        self.assertEqual(record[-1]['languages'], ['pl-PL'])
        self.assertEqual(record[-1]['edit'], 'E1')

    def test_apply_should_leave_screenshots_alone_when_the_file_names_none(self):
        data = json.loads((self.root / 'pl-PL.json').read_text())
        del data['phone_screenshots']
        (self.root / 'pl-PL.json').write_text(json.dumps(data))
        self._approve()
        code, _, play = self._run('--apply', '--confirm-app', PACKAGE)
        self.assertEqual(code, 0)
        self.assertEqual(play.calls('DELETE', 'phoneScreenshots'), [])
        self.assertEqual(play.calls('POST', '/upload/'), [])

    def test_apply_should_delete_the_edit_and_not_commit_on_api_error(self):
        self._approve()
        code, out, play = self._run('--apply', '--confirm-app', PACKAGE, play=FakePlay(fail_on='/listings/pl-PL'))
        self.assertEqual(code, cli.EXIT_API)
        self.assertIn('bad listing', out)
        self.assertEqual(play.calls('POST', ':commit'), [])
        self.assertEqual(len(play.calls('DELETE', '/edits/E1')), 1)
        self.assertFalse((self.root / 'applied.json').exists())

    def test_approve_line_should_print_the_line_for_the_current_files(self):
        code, out, play = self._run('--approve-line')
        self.assertEqual(code, 0)
        self.assertRegex(out.strip(), r'^\d{4}-\d{2}-\d{2} owner duval sha:[0-9a-f]{12}$')
        self.assertEqual(play.requests, [])
