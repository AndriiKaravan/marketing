"""Temporary public URLs for Instagram/Facebook: upload to a private bucket, sign for 1 hour.

Bucket gs://ks-hub-marketing-tmp (ks-hub-reports): no public access, objects deleted after 1 day.
Signing needs a service account the owner allows us to impersonate (iam.serviceAccountTokenCreator).
"""
from __future__ import annotations

import subprocess
import uuid
from pathlib import Path

BUCKET = 'ks-hub-marketing-tmp'


class GcsHost:
    def __init__(self, signer_account: str, bucket: str = BUCKET, runner=subprocess.run):
        self.signer_account = signer_account
        self.bucket = bucket
        self.runner = runner

    def url_for(self, path: Path) -> str:
        path = Path(path)
        target = f'gs://{self.bucket}/{uuid.uuid4().hex}/{path.name}'
        self._run(['gcloud', 'storage', 'cp', str(path), target])
        out = self._run(['gcloud', 'storage', 'sign-url', target, '--duration=1h',
                         f'--impersonate-service-account={self.signer_account}',
                         '--format=value(signed_url)'])
        return out.strip().splitlines()[-1]

    def _run(self, cmd: list[str]) -> str:
        result = self.runner(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise RuntimeError(f'{" ".join(cmd[:3])}: {(result.stderr or "").strip()[:300]}')
        return result.stdout


class DryRunHost:
    def url_for(self, path: Path) -> str:
        return f'https://storage.googleapis.com/{BUCKET}/<signed-1h>/{Path(path).name}'
