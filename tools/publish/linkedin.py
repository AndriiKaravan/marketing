"""LinkedIn personal profile: Posts API with images (product «Share on LinkedIn», w_member_social)."""
from __future__ import annotations

import re
from pathlib import Path

API = 'https://api.linkedin.com'
# LinkedIn versions live ~12 months; bump when the API answers 426 NONEXISTENT_VERSION.
VERSION = '202610'
TOKEN_SECRET = 'linkedin-access-token'
_RESERVED = set('\\|{}@[]()<>#*_~')


def little_text(text: str) -> str:
    """Escapes text for the Posts API «little text» format, keeping hashtags as hashtags."""
    parts = re.split(r'(#\w+)', text)
    out = []
    for part in parts:
        if re.fullmatch(r'#\w+', part):
            out.append('{hashtag|\\#|' + part[1:] + '}')
        else:
            out.append(''.join('\\' + ch if ch in _RESERVED else ch for ch in part))
    return ''.join(out)


def _headers(token: str) -> dict:
    return {'Authorization': f'Bearer {token}', 'LinkedIn-Version': VERSION,
            'X-Restli-Protocol-Version': '2.0.0'}


def publish(transport, token: str, text: str, images: list[Path]) -> str:
    """Posts [text] with [images] on the token owner's profile; returns the post URN."""
    me = transport.request('GET', f'{API}/v2/userinfo', headers={'Authorization': f'Bearer {token}'})
    author = f'urn:li:person:{me.body["sub"]}'
    image_ids = []
    for path in images:
        init = transport.request('POST', f'{API}/rest/images?action=initializeUpload',
                                 headers=_headers(token),
                                 json={'initializeUploadRequest': {'owner': author}})
        value = init.body['value']
        transport.request('PUT', value['uploadUrl'], headers={'Authorization': f'Bearer {token}'},
                          data=Path(path).read_bytes())
        image_ids.append(value['image'])
    body = {
        'author': author,
        'commentary': little_text(text),
        'visibility': 'PUBLIC',
        'distribution': {'feedDistribution': 'MAIN_FEED', 'targetEntities': [],
                         'thirdPartyDistributionChannels': []},
        'lifecycleState': 'PUBLISHED',
        'isReshareDisabledByAuthor': False,
    }
    if len(image_ids) == 1:
        body['content'] = {'media': {'id': image_ids[0]}}
    elif image_ids:
        body['content'] = {'multiImage': {'images': [{'id': i} for i in image_ids]}}
    created = transport.request('POST', f'{API}/rest/posts', headers=_headers(token), json=body)
    return created.headers.get('x-restli-id', '')
