"""Google Ads REST client: token by impersonating the ads-writer service account, search and atomic mutate."""
from __future__ import annotations

import json as jsonlib
import subprocess
import urllib.error
import urllib.request

from tools.publish.http import Response

API_VERSION = 'v25'
CUSTOMER_ID = '6403449378'
WRITER = 'ads-writer@ks-hub-reports.iam.gserviceaccount.com'
SCOPE = 'https://www.googleapis.com/auth/adwords'
BASE = f'https://googleads.googleapis.com/{API_VERSION}/customers/{CUSTOMER_ID}'


class CredentialsError(RuntimeError):
    pass


class ApiError(RuntimeError):
    def __init__(self, message: str, errors: list | None = None):
        super().__init__(message)
        self.errors = errors or []

    def only_new_asset_references(self) -> bool:
        """Whether every error is validateOnly not seeing assets created earlier in the same request."""
        def is_reference(item):
            names = [p.get('fieldName') for p in item.get('location', {}).get('fieldPathElements', [])]
            return (item.get('errorCode', {}).get('mutateError') == 'RESOURCE_NOT_FOUND'
                    and 'app_ad' in names and names[-1] in ('images', 'youtube_videos'))
        return bool(self.errors) and all(is_reference(item) for item in self.errors)


class AdsTransport:
    """Like publish's UrllibTransport, but keeps the whole error body: Ads errors carry field paths."""

    def request(self, method, url, headers=None, json=None, data=None, params=None) -> Response:
        req = urllib.request.Request(url, data=jsonlib.dumps(json).encode('utf-8'), method=method,
                                     headers={**(headers or {}), 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                return Response(resp.status, dict(resp.headers), jsonlib.loads(resp.read() or b'null'))
        except urllib.error.HTTPError as error:
            raw = error.read()
            try:
                body = jsonlib.loads(raw)
            except ValueError:
                body = {'error': {'message': raw.decode('utf-8', 'replace')[:500]}}
            return Response(error.code, {}, body)


def access_token(run=subprocess.run) -> str:
    try:
        result = run(['gcloud', 'auth', 'print-access-token', f'--impersonate-service-account={WRITER}',
                      f'--scopes={SCOPE}'], capture_output=True, text=True)
    except FileNotFoundError as error:
        raise CredentialsError('gcloud not found') from error
    token = (result.stdout or '').strip()
    if result.returncode != 0 or not token:
        raise CredentialsError((result.stderr or 'no token').strip().splitlines()[-1][:200])
    return token


def _headers(token: str) -> dict:
    return {'Authorization': f'Bearer {token}'}


def search(transport, token: str, query: str) -> list[dict]:
    response = transport.request('POST', f'{BASE}/googleAds:searchStream', headers=_headers(token),
                                 json={'query': query})
    body = _checked(response)
    return [row for chunk in body for row in chunk.get('results', [])]


def mutate(transport, token: str, operations: list[dict], validate_only: bool) -> dict:
    response = transport.request('POST', f'{BASE}/googleAds:mutate', headers=_headers(token), json={
        'mutateOperations': operations, 'partialFailure': False, 'validateOnly': validate_only})
    return _checked(response)


def _checked(response: Response):
    body = response.body
    if isinstance(body, list):
        errors = [chunk['error'] for chunk in body if isinstance(chunk, dict) and 'error' in chunk]
        if errors:
            raise ApiError(describe(errors[0]), _items(errors[0]))
    if response.status == 404:
        # A sunset REST version answers 404 with an HTML page, not the JSON UNSUPPORTED_VERSION error.
        raise ApiError(f'HTTP 404: API version {API_VERSION} may be sunset — bump API_VERSION in tools/ads/client.py')
    if response.status >= 400 or (isinstance(body, dict) and 'error' in body):
        error = (body or {}).get('error', {'message': f'HTTP {response.status}'})
        raise ApiError(describe(error), _items(error))
    return body if body is not None else {}


def _items(error: dict) -> list:
    return [item for detail in error.get('details', []) for item in detail.get('errors', [])]


def describe(error: dict) -> str:
    lines = []
    for detail in error.get('details', []):
        for item in detail.get('errors', []):
            if item.get('errorCode', {}).get('requestError') == 'UNSUPPORTED_VERSION':
                lines.append(f'{item.get("message")} — bump API_VERSION in tools/ads/client.py')
                continue
            path = ''.join(_path_part(p) for p in item.get('location', {}).get('fieldPathElements', []))
            lines.append(f'{path.lstrip(".") or "-"}: {item.get("message")}')
    return '\n'.join(lines) or error.get('message', 'unknown error')


def _path_part(element: dict) -> str:
    index = element.get('index')
    return f'.{element["fieldName"]}' + (f'[{index}]' if index is not None else '')
