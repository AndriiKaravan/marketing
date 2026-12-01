"""YouTube Shorts upload (Data API v3).

Until the API audit passes, every API upload is locked private and cannot be made public later
(YouTube help 7300965), so publishing is refused and the owner uploads by hand from upload.md.
"""
from __future__ import annotations

import json
from pathlib import Path

REFRESH_SECRET = 'youtube-refresh-token'
CLIENT_SECRET = 'youtube-oauth-client'  # the AdMob OAuth client JSON, stored in Secret Manager
# Flip only after Google confirms the audit for project ks-hub-reports.
AUDIT_PASSED = False
TOKEN_URL = 'https://oauth2.googleapis.com/token'
UPLOAD_URL = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'


def access_token(transport, client_json: str, refresh_token: str) -> str:
    client = json.loads(client_json)
    client = client.get('installed') or client.get('web') or client
    body = transport.request('POST', TOKEN_URL, params={
        'client_id': client['client_id'], 'client_secret': client['client_secret'],
        'refresh_token': refresh_token, 'grant_type': 'refresh_token'}).body
    return body['access_token']


def upload(transport, token: str, video: Path, title: str, description: str) -> str:
    meta = {
        'snippet': {'title': title[:100], 'description': description, 'categoryId': '28'},
        'status': {'privacyStatus': 'private', 'selfDeclaredMadeForKids': False},
    }
    session = transport.request('POST', UPLOAD_URL, json=meta, headers={
        'Authorization': f'Bearer {token}', 'X-Upload-Content-Type': 'video/mp4'})
    location = session.headers.get('Location') or session.headers.get('location')
    done = transport.request('PUT', location, data=Path(video).read_bytes(), headers={
        'Authorization': f'Bearer {token}', 'Content-Type': 'video/mp4'})
    return done.body['id']
