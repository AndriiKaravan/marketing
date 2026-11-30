"""Secrets come only from Secret Manager in ks-hub-reports, straight into memory."""
from __future__ import annotations

import subprocess

PROJECT = 'ks-hub-reports'


class SecretError(RuntimeError):
    pass


def get_secret(name: str, runner=subprocess.run) -> str:
    cmd = ['gcloud', 'secrets', 'versions', 'access', 'latest', f'--secret={name}',
           f'--project={PROJECT}']
    try:
        result = runner(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SecretError(f'secret {name}: gcloud failed ({error.__class__.__name__})') from None
    if result.returncode != 0:
        first_line = (result.stderr or '').strip().splitlines()[:1]
        raise SecretError(f'secret {name} is not available: {" ".join(first_line)}')
    return result.stdout.strip()


def put_secret(name: str, value: str, runner=subprocess.run) -> None:
    """Adds a new version (creates the secret first if needed); value goes via stdin only."""
    exists = runner(['gcloud', 'secrets', 'describe', name, f'--project={PROJECT}'],
                    capture_output=True, text=True).returncode == 0
    verb = ['versions', 'add', name] if exists else ['create', name, '--replication-policy=automatic']
    result = runner(['gcloud', 'secrets', *verb, f'--project={PROJECT}', '--data-file=-'],
                    input=value, capture_output=True, text=True)
    if result.returncode != 0:
        raise SecretError(f'secret {name}: could not save ({(result.stderr or "").strip()[:200]})')
