from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from tools.publish import gcs


class PublicHostTest(unittest.TestCase):
    def test_should_upload_under_post_id_and_return_public_url(self):
        calls = []

        def runner(cmd, **kwargs):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

        host = gcs.PublicHost('2026-12-01-duval-ministock', runner=runner)
        url = host.url_for(Path('/x/images/ua_01.png'))
        self.assertEqual(url, 'https://storage.googleapis.com/ks-hub-marketing-tmp/'
                              '2026-12-01-duval-ministock/ua_01.png')
        self.assertEqual(calls, [['gcloud', 'storage', 'cp', '/x/images/ua_01.png',
                                  'gs://ks-hub-marketing-tmp/2026-12-01-duval-ministock/ua_01.png']])

    def test_upload_failure_should_raise(self):
        def runner(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 1, stdout='', stderr='AccessDenied')

        with self.assertRaises(RuntimeError):
            gcs.PublicHost('p', runner=runner).url_for(Path('a.png'))


if __name__ == '__main__':
    unittest.main()
