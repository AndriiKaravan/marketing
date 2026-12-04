from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools.ads import cli, client
from tools.publish.http import Response

FIXTURES = Path(__file__).parent / 'fixtures' / 'ads'


def _rows(name):
    return json.loads((FIXTURES / f'{name}.json').read_text())


class FakeTransport:
    def __init__(self, mutate_status=200, mutate_body=None):
        self.requests = []
        self.mutate_status = mutate_status
        self.mutate_body = mutate_body if mutate_body is not None else {
            'mutateOperationResponses': [{'campaignResult': {'resourceName': 'customers/1/campaigns/9'}}]}

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.requests.append({'url': url, 'json': json, 'headers': headers})
        if url.endswith('googleAds:searchStream'):
            query = json['query']
            for key, name in (('FROM ad_group_ad', 'state'), ('FROM asset', 'assets'),
                              ('FROM campaign_criterion', 'criteria')):
                if key in query:
                    return Response(200, {}, _rows(name))
            return Response(200, {}, [{'results': []}])
        return Response(self.mutate_status, {}, self.mutate_body)


class CliTest(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.root = Path(self._dir.name)
        self.budgets = self.root / 'budgets.json'
        self.budgets.write_text('{}')

    def tearDown(self):
        self._dir.cleanup()

    def _file(self, operations, name='2026-12-04-x') -> Path:
        path = self.root / f'{name}.json'
        path.write_text(json.dumps({'operations': operations}, ensure_ascii=False))
        return path

    def _run(self, argv, transport=None, token='tok'):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main(argv + ['--budgets', str(self.budgets)], transport=transport or FakeTransport(),
                            token=token)
        return code, out.getvalue()

    def _mutates(self, transport):
        return [r for r in transport.requests if r['url'].endswith('googleAds:mutate')]

    def test_default_run_should_send_validate_only(self):
        transport = FakeTransport()
        code, _ = self._run([str(self._file([{'type': 'pause', 'campaign': 'App GC Android'}]))], transport)
        self.assertEqual(code, 0)
        body = self._mutates(transport)[0]['json']
        self.assertTrue(body['validateOnly'])
        self.assertFalse(body['partialFailure'])
        self.assertFalse((self.root / '2026-12-04-x.applied.json').exists())

    def test_apply_without_confirm_id_should_exit_2(self):
        transport = FakeTransport()
        code, _ = self._run([str(self._file([{'type': 'pause', 'campaign': 'A'}])), '--apply'], transport)
        self.assertEqual(code, 2)
        self.assertEqual(transport.requests, [])

    def test_guard_refusal_should_exit_2_before_any_request(self):
        transport = FakeTransport()
        path = self._file([{'type': 'set_budget', 'campaign': 'App GC Android', 'daily_budget_usd': 50}])
        code, out = self._run([str(path)], transport)
        self.assertEqual(code, 2)
        self.assertIn('approved', out)
        self.assertEqual(transport.requests, [])

    def test_invalid_file_should_exit_1(self):
        code, _ = self._run([str(self._file([{'type': 'add_assets', 'campaign': 'A', 'headlines': ['x' * 31]}]))])
        self.assertEqual(code, 1)

    def test_applied_file_should_be_refused_without_reapply(self):
        path = self._file([{'type': 'pause', 'campaign': 'App GC Android'}])
        (self.root / '2026-12-04-x.applied.json').write_text('{}')
        code, _ = self._run([str(path), '--apply', '--confirm-id', '2026-12-04-x'])
        self.assertEqual(code, 2)
        code, _ = self._run([str(path), '--apply', '--confirm-id', '2026-12-04-x', '--reapply'])
        self.assertEqual(code, 0)

    def test_api_error_should_exit_4_and_print_field_path_without_applied_json(self):
        error = {'error': {'message': 'bad', 'details': [{'errors': [{
            'message': 'Too long.', 'location': {'fieldPathElements': [{'fieldName': 'operations', 'index': 0},
                                                                       {'fieldName': 'headlines'}]}}]}]}}
        transport = FakeTransport(400, error)
        path = self._file([{'type': 'pause', 'campaign': 'App GC Android'}])
        code, out = self._run([str(path), '--apply', '--confirm-id', '2026-12-04-x'], transport)
        self.assertEqual(code, 4)
        self.assertIn('operations[0].headlines', out)
        self.assertIn('Too long.', out)
        self.assertFalse((self.root / '2026-12-04-x.applied.json').exists())

    def test_unsupported_version_error_should_say_bump_api_version(self):
        error = {'error': {'message': 'x', 'details': [{'errors': [{'errorCode': {'requestError': 'UNSUPPORTED_VERSION'},
                                                                    'message': 'Version v25 is deprecated.'}]}]}}
        code, out = self._run([str(self._file([{'type': 'pause', 'campaign': 'App GC Android'}]))],
                              FakeTransport(400, error))
        self.assertEqual(code, 4)
        self.assertIn('API_VERSION', out)

    def test_validate_only_should_accept_not_found_on_new_asset_references(self):
        # validateOnly creates nothing, so the ad cannot see assets created in the same request.
        error = {'error': {'message': 'x', 'details': [{'errors': [
            {'errorCode': {'mutateError': 'RESOURCE_NOT_FOUND'}, 'message': 'Resource was not found.',
             'location': {'fieldPathElements': [{'fieldName': 'mutate_operations', 'index': 1},
                                                {'fieldName': 'ad_operation'}, {'fieldName': 'update'},
                                                {'fieldName': 'app_ad'}, {'fieldName': 'images', 'index': 4}]}}]}]}}
        transport = FakeTransport(400, error)
        path = self._file([{'type': 'add_assets', 'campaign': 'App GC Android', 'youtube': ['newvideo123']}])
        code, out = self._run([str(path)], transport)
        self.assertEqual(code, 0, out)
        self.assertIn('new assets', out)

    def test_validate_only_should_still_fail_on_other_errors_next_to_reference_errors(self):
        error = {'error': {'message': 'x', 'details': [{'errors': [
            {'errorCode': {'mutateError': 'RESOURCE_NOT_FOUND'}, 'message': 'Resource was not found.',
             'location': {'fieldPathElements': [{'fieldName': 'app_ad'}, {'fieldName': 'images'}]}},
            {'errorCode': {'assetError': 'YOUTUBE_VIDEO_NOT_FOUND'}, 'message': 'Video is not accessible.'}]}]}}
        path = self._file([{'type': 'add_assets', 'campaign': 'App GC Android', 'youtube': ['newvideo123']}])
        code, out = self._run([str(path)], FakeTransport(400, error))
        self.assertEqual(code, 4)
        self.assertIn('Video is not accessible.', out)

    def test_sunset_version_404_html_should_say_bump_api_version(self):
        transport = FakeTransport()
        transport.request = lambda *a, **k: Response(404, {}, {'error': {'message': '<html>404</html>'}})
        code, out = self._run([str(self._file([{'type': 'pause', 'campaign': 'App GC Android'}]))], transport)
        self.assertEqual(code, 4)
        self.assertIn('API_VERSION', out)

    def test_network_failure_during_apply_should_leave_pending_marker_and_block_rerun(self):
        class Broken(FakeTransport):
            def request(self, method, url, **kwargs):
                if url.endswith('googleAds:mutate'):
                    raise OSError('timed out')
                return super().request(method, url, **kwargs)
        path = self._file([{'type': 'pause', 'campaign': 'App GC Android'}])
        argv = [str(path), '--apply', '--confirm-id', '2026-12-04-x']
        code, out = self._run(argv, Broken())
        self.assertEqual(code, 4)
        self.assertIn('unknown', out)
        self.assertTrue((self.root / '2026-12-04-x.pending.json').exists())
        code, _ = self._run(argv)
        self.assertEqual(code, 2)

    def test_success_should_write_applied_json(self):
        path = self._file([{'type': 'pause', 'campaign': 'App GC Android'}])
        code, _ = self._run([str(path), '--apply', '--confirm-id', '2026-12-04-x'])
        self.assertEqual(code, 0)
        applied = json.loads((self.root / '2026-12-04-x.applied.json').read_text())
        self.assertEqual(applied['results'], ['customers/1/campaigns/9'])

    def test_token_failure_should_exit_3(self):
        def broken():
            raise client.CredentialsError('no gcloud')
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main([str(self._file([{'type': 'pause', 'campaign': 'A'}])), '--budgets', str(self.budgets)],
                            transport=FakeTransport(), token_source=broken)
        self.assertEqual(code, 3)

    def test_token_should_never_be_printed(self):
        _, out = self._run([str(self._file([{'type': 'pause', 'campaign': 'App GC Android'}]))], token='SECRET-TOKEN')
        self.assertNotIn('SECRET-TOKEN', out)


if __name__ == '__main__':
    unittest.main()
