"""Public URLs for Instagram/Facebook media (hub decision 30.11).

Bucket gs://ks-hub-marketing-tmp (ks-hub-reports): public object read, objects deleted after 1 day.
Files are uploaded only right before a publish; they become public anyway once posted.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from tools.publish.secrets import gcloud_env

BUCKET = 'ks-hub-marketing-tmp'
PUBLIC = f'https://storage.googleapis.com/{BUCKET}'


class PublicHost:
    def __init__(self, post_id: str, runner=subprocess.run):
        self.post_id = post_id
        self.runner = runner

    def url_for(self, path: Path) -> str:
        path = Path(path)
        target = f'gs://{BUCKET}/{self.post_id}/{path.name}'
        result = self.runner(['gcloud', 'storage', 'cp', str(path), target],
                             capture_output=True, text=True, timeout=300, env=gcloud_env())
        if result.returncode != 0:
            raise RuntimeError(f'upload {path.name}: {(result.stderr or "").strip()[:300]}')
        return f'{PUBLIC}/{self.post_id}/{path.name}'


class DryRunHost:
    def __init__(self, post_id: str):
        self.post_id = post_id

    def url_for(self, path: Path) -> str:
        return f'{PUBLIC}/{self.post_id}/{Path(path).name}'
