"""TikTok: uploads a finished video as a draft to the studio account's inbox (Content Posting API).

The owner finishes the post in the TikTok app (caption, who can see it, «Опублікувати»):
the `video.upload` scope cannot post on its own, which also keeps unaudited-app limits out of the way.
"""
from __future__ import annotations

import hashlib
import secrets as pysecrets
import urllib.parse

AUTH_URL = 'https://www.tiktok.com/v2/auth/authorize/'
TOKEN_URL = 'https://open.tiktokapis.com/v2/oauth/token/'
USER_INFO_URL = 'https://open.tiktokapis.com/v2/user/info/'
INBOX_INIT_URL = 'https://open.tiktokapis.com/v2/post/publish/inbox/video/init/'
CREATOR_INFO_URL = 'https://open.tiktokapis.com/v2/post/publish/creator_info/query/'
DIRECT_INIT_URL = 'https://open.tiktokapis.com/v2/post/publish/video/init/'
STATUS_URL = 'https://open.tiktokapis.com/v2/post/publish/status/fetch/'
VIDEO_QUERY_URL = 'https://open.tiktokapis.com/v2/video/query/'
STAT_FIELDS = 'id,view_count,like_count,comment_count,share_count'
SCOPES = 'user.info.basic,video.upload,video.publish,video.list'

CLIENT_KEY_SECRET = 'tiktok-client-key'
CLIENT_SECRET_SECRET = 'tiktok-client-secret'
REFRESH_SECRET = 'tiktok-refresh-token'
OPEN_ID_SECRET = 'tiktok-open-id'

# One PUT is enough below 64 MB; our Shorts are far smaller, so chunking is not implemented.
MAX_SINGLE_CHUNK = 64 * 1024 * 1024


def pkce() -> tuple[str, str]:
    verifier = pysecrets.token_urlsafe(48)  # 64 chars of A-Z a-z 0-9 - _
    # TikTok's desktop flow wants the SHA-256 as hex, unlike the usual base64url.
    return verifier, hashlib.sha256(verifier.encode()).hexdigest()


def auth_url(client_key: str, state: str, challenge: str, redirect_uri: str) -> str:
    return AUTH_URL + '?' + urllib.parse.urlencode({
        'client_key': client_key, 'scope': SCOPES, 'response_type': 'code',
        'redirect_uri': redirect_uri, 'state': state,
        'code_challenge': challenge, 'code_challenge_method': 'S256'})


def _token(transport, params: dict) -> dict:
    body = transport.request('POST', TOKEN_URL, params=params).body or {}
    if 'access_token' not in body:
        raise RuntimeError(f'tiktok token: {body.get("error", "no access_token")}: '
                           f'{body.get("error_description", "")}')
    return body


def exchange_code(transport, client_key, client_secret, code, verifier, redirect_uri) -> dict:
    return _token(transport, {'client_key': client_key, 'client_secret': client_secret, 'code': code,
                              'grant_type': 'authorization_code', 'redirect_uri': redirect_uri,
                              'code_verifier': verifier})


def access_token(transport, client_key, client_secret, refresh_token, save) -> str:
    """Refreshes the access token; TikTok rotates refresh tokens, so the new one is saved at once."""
    body = _token(transport, {'client_key': client_key, 'client_secret': client_secret,
                              'grant_type': 'refresh_token', 'refresh_token': refresh_token})
    if body.get('refresh_token') and body['refresh_token'] != refresh_token:
        save(REFRESH_SECRET, body['refresh_token'])
    return body['access_token']


def user_info(transport, token: str) -> dict:
    body = transport.request('GET', USER_INFO_URL, headers={'Authorization': f'Bearer {token}'},
                             params={'fields': 'open_id,display_name'}).body or {}
    return (body.get('data') or {}).get('user') or {}


def _json_post(transport, url: str, token: str, body: dict) -> dict:
    reply = transport.request('POST', url, json=body, headers={
        'Authorization': f'Bearer {token}', 'Content-Type': 'application/json; charset=UTF-8'}).body or {}
    error = reply.get('error') or {}
    if error.get('code') != 'ok':
        raise RuntimeError(f'tiktok {url.rsplit("/v2/", 1)[-1]}: {error.get("code")}: {error.get("message", "")}')
    return reply.get('data') or {}


def _source(size: int, max_single: int) -> dict:
    if size > max_single:
        raise ValueError(f'video is {size} bytes; files over {max_single} need chunked upload')
    return {'source': 'FILE_UPLOAD', 'video_size': size, 'chunk_size': size, 'total_chunk_count': 1}


def _put(transport, upload_url: str, video: bytes) -> None:
    size = len(video)
    transport.request('PUT', upload_url, data=video, headers={
        'Content-Type': 'video/mp4', 'Content-Range': f'bytes 0-{size - 1}/{size}'})


def upload_draft(transport, token: str, video: bytes, max_single: int = MAX_SINGLE_CHUNK) -> str:
    data = _json_post(transport, INBOX_INIT_URL, token,
                      {'source_info': _source(len(video), max_single)})
    _put(transport, data['upload_url'], video)
    return data['publish_id']


def publish_direct(transport, token: str, video: bytes, caption: str, privacy: str,
                   max_single: int = MAX_SINGLE_CHUNK) -> str:
    """Posts straight to the profile (video.publish); TikTok requires creator_info first."""
    offered = _json_post(transport, CREATOR_INFO_URL, token, {}).get('privacy_level_options') or []
    if privacy not in offered:
        raise RuntimeError(f'tiktok: privacy {privacy} is not offered; TikTok allows {offered}')
    data = _json_post(transport, DIRECT_INIT_URL, token, {
        'post_info': {'title': caption, 'privacy_level': privacy},
        'source_info': _source(len(video), max_single)})
    _put(transport, data['upload_url'], video)
    return data['publish_id']


def video_stats(transport, token: str, publish_id: str) -> dict | None:
    """Counts for the post made from this upload; None while it is still a draft in the inbox."""
    if publish_id.isdigit():  # a video the owner posted by hand: its link gives the id directly
        ids = [publish_id]
    else:
        ids = _json_post(transport, STATUS_URL, token, {'publish_id': publish_id}).get(
            'publicaly_available_post_id') or []  # sic: TikTok's spelling
    if not ids:
        return None
    videos = _json_post(transport, f'{VIDEO_QUERY_URL}?fields={STAT_FIELDS}', token,
                        {'filters': {'video_ids': [str(i) for i in ids]}}).get('videos') or []
    return videos[0] if videos else None
