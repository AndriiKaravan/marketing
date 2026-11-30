"""Secrets come only from Secret Manager in ks-hub-reports, straight into memory."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

PROJECT = 'ks-hub-reports'
# gcloud on this Mac breaks under Python 3.14 (ssl PROTOCOL_TLSv1); pin 3.12 when present.
GCLOUD_PYTHON = '/opt/homebrew/bin/python3.12'


def gcloud_env() -> dict:
    env = dict(os.environ)
    if 'CLOUDSDK_PYTHON' not in env and Path(GCLOUD_PYTHON).exists():
        env['CLOUDSDK_PYTHON'] = GCLOUD_PYTHON
    return env


class SecretError(RuntimeError):
    pass


def get_secret(name: str, runner=subprocess.run) -> str:
    cmd = ['gcloud', 'secrets', 'versions', 'access', 'latest', f'--secret={name}',
           f'--project={PROJECT}']
    try:
        result = runner(cmd, capture_output=True, text=True, timeout=60, env=gcloud_env())
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SecretError(f'secret {name}: gcloud failed ({error.__class__.__name__})') from None
    if result.returncode != 0:
        first_line = (result.stderr or '').strip().splitlines()[:1]
        raise SecretError(f'secret {name} is not available: {" ".join(first_line)}')
    return result.stdout.strip()


def put_secret(name: str, value: str, runner=subprocess.run) -> None:
    """Adds a new version (creates the secret first if needed); value goes via stdin only."""
    exists = runner(['gcloud', 'secrets', 'describe', name, f'--project={PROJECT}'],
                    capture_output=True, text=True, env=gcloud_env()).returncode == 0
    verb = ['versions', 'add', name] if exists else ['create', name, '--replication-policy=automatic']
    result = runner(['gcloud', 'secrets', *verb, f'--project={PROJECT}', '--data-file=-'],
                    input=value, capture_output=True, text=True, env=gcloud_env())
    if result.returncode != 0:
        raise SecretError(f'secret {name}: could not save ({(result.stderr or "").strip()[:200]})')
