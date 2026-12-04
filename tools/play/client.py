"""Google Play Developer API: one edit per change, listings and phone screenshots only."""
from __future__ import annotations

import json as jsonlib
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from tools.publish.http import Response

ACCOUNT = 'ads-writer@ks-hub-reports.iam.gserviceaccount.com'
SCOPE = 'https://www.googleapis.com/auth/androidpublisher'
BASE = 'https://androidpublisher.googleapis.com/androidpublisher/v3/applications'
UPLOAD = 'https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications'
MIME = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}


class CredentialsError(RuntimeError):
    pass


class ApiError(RuntimeError):
    pass


class PlayTransport:
    """Returns error responses instead of raising: a missing listing answers 404 and is not a failure."""

    def request(self, method, url, headers=None, json=None, data=None, params=None) -> Response:
        headers = dict(headers or {})
        payload = data
        if json is not None:
            payload = jsonlib.dumps(json).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(url, data=payload, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                raw = resp.read()
                return Response(resp.status, dict(resp.headers), jsonlib.loads(raw) if raw else None)
        except urllib.error.HTTPError as error:
            raw = error.read()
            try:
                body = jsonlib.loads(raw)
            except ValueError:
                body = {'error': {'message': raw.decode('utf-8', 'replace')[:500]}}
            return Response(error.code, {}, body)


def access_token(run=subprocess.run) -> str:
    try:
        result = run(['gcloud', 'auth', 'print-access-token', f'--impersonate-service-account={ACCOUNT}',
                      f'--scopes={SCOPE}'], capture_output=True, text=True)
    except FileNotFoundError as error:
        raise CredentialsError('gcloud not found') from error
    token = (result.stdout or '').strip()
    if result.returncode != 0 or not token:
        raise CredentialsError((result.stderr or 'no token').strip().splitlines()[-1][:200])
    return token


class Edit:
    def __init__(self, transport, token: str, package: str):
        self.transport, self.token, self.package = transport, token, package
        self.id = self._call('POST', f'{BASE}/{package}/edits', json={})['id']
        self.base = f'{BASE}/{package}/edits/{self.id}'

    def _call(self, method, url, json=None, data=None, content_type=None, missing_ok=False):
        headers = {'Authorization': f'Bearer {self.token}'}
        if content_type:
            headers['Content-Type'] = content_type
        response = self.transport.request(method, url, headers=headers, json=json, data=data)
        if missing_ok and response.status == 404:
            return None
        if response.status >= 400:
            message = ((response.body or {}).get('error') or {}).get('message', '')
            raise ApiError(f'{method} {url.split("/applications/")[-1]} → {response.status}: {message}')
        return response.body or {}

    def listing(self, lang: str) -> dict | None:
        return self._call('GET', f'{self.base}/listings/{lang}', missing_ok=True)

    def update_listing(self, lang: str, texts: dict) -> None:
        self._call('PUT', f'{self.base}/listings/{lang}', json={
            'language': lang, 'title': texts['title'], 'shortDescription': texts['short_description'],
            'fullDescription': texts['full_description']})

    def replace_screenshots(self, lang: str, paths: list[Path]) -> None:
        self._call('DELETE', f'{self.base}/listings/{lang}/phoneScreenshots')
        for path in paths:
            self._call('POST', f'{UPLOAD}/{self.package}/edits/{self.id}/listings/{lang}/phoneScreenshots'
                       '?uploadType=media', data=path.read_bytes(), content_type=MIME[path.suffix.lower()])

    def commit(self) -> None:
        self._call('POST', f'{self.base}:commit')

    def discard(self) -> None:
        try:
            self._call('DELETE', self.base)
        except ApiError:
            pass  # an edit left behind expires on its own; the store page is untouched either way
