"""Minimal HTTP layer: a real urllib transport and a dry-run transport with the same interface."""
from __future__ import annotations

import json as jsonlib
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

_SECRET_PARAMS = re.compile(r'((?:access_token|client_secret|refresh_token|fb_exchange_token)=)[^&\s]+')


@dataclass
class Response:
    status: int
    headers: dict = field(default_factory=dict)
    body: dict | None = None


class HttpError(RuntimeError):
    pass


def redact(text: str) -> str:
    return _SECRET_PARAMS.sub(r'\1***', text)


class UrllibTransport:
    def request(self, method, url, headers=None, json=None, data=None, params=None) -> Response:
        headers = dict(headers or {})
        payload = data
        if params and method == 'POST' and json is None and data is None:
            # Long captions overflow URL limits, and tokens in URLs end up in server logs.
            payload = urllib.parse.urlencode(params).encode('utf-8')
            headers.setdefault('Content-Type', 'application/x-www-form-urlencoded')
        elif params:
            url = f'{url}{"&" if "?" in url else "?"}{urllib.parse.urlencode(params)}'
        if json is not None:
            payload = jsonlib.dumps(json).encode('utf-8')
            headers.setdefault('Content-Type', 'application/json')
        elif data is not None:
            # urllib would label raw bytes as a form; upload endpoints reject that.
            headers.setdefault('Content-Type', 'application/octet-stream')
        req = urllib.request.Request(url, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                raw = resp.read()
                return Response(resp.status, dict(resp.headers), _parse(raw))
        except urllib.error.HTTPError as error:
            # The error body names the problem; the URL may carry a token, so redact it.
            detail = error.read().decode('utf-8', 'replace')[:500]
            raise HttpError(f'{method} {redact(url)} → {error.code}: {redact(detail)}') from None


def _parse(raw: bytes):
    if not raw:
        return None
    try:
        return jsonlib.loads(raw)
    except ValueError:
        return None


class DryRunTransport:
    """Prints each request instead of sending it and answers with placeholder ids."""

    def __init__(self, out):
        self.out = out
        self.count = 0

    def request(self, method, url, headers=None, json=None, data=None, params=None) -> Response:
        self.count += 1
        shown = {k: v for k, v in (params or {}).items() if k != 'access_token'}
        line = f'{method} {redact(url)}'
        if shown:
            line += f' params={shown}'
        if json is not None:
            line += f' json={jsonlib.dumps(json, ensure_ascii=False)[:400]}'
        if data is not None:
            line += f' <{len(data)} bytes>'
        print(line, file=self.out)
        fake = f'dry-{self.count}'
        if 'open.tiktokapis.com' in url:
            return Response(200, {}, {'access_token': 'dry-token', 'error': {'code': 'ok'},
                                      'data': {'publish_id': fake, 'upload_url': f'https://dry-run/upload/{fake}'}})
        if url.endswith('/me'):
            from tools.publish.meta import INSTAGRAM_ID, PAGE_ID  # local: meta is the only caller of /me
            return Response(200, {}, {'id': PAGE_ID, 'name': 'Karavan Studio',
                                      'instagram_business_account': {'id': INSTAGRAM_ID}})
        return Response(200, {'x-restli-id': fake, 'Location': f'https://dry-run/upload/{fake}'},
                        {'id': fake, 'sub': 'me', 'status_code': 'FINISHED', 'name': 'Karavan Studio',
                         'video_id': fake, 'success': True,
                         'access_token': 'dry-token',
                         'value': {'uploadUrl': f'https://dry-run/upload/{fake}',
                                   'image': f'urn:li:image:{fake}'},
                         'data': [{'id': 'PAGE_ID', 'name': 'Karavan Studio',
                                   'access_token': 'dry-token'}],
                         'instagram_business_account': {'id': 'IG_ID'}})
