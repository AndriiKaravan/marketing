"""One-time sign-ins that put long-lived tokens into Secret Manager. Run only with the owner.

python3 -m tools.publish.setup linkedin --client-id <id>
python3 -m tools.publish.setup meta --app-id <id>
python3 -m tools.publish.setup youtube
python3 -m tools.publish.setup tiktok
"""
from __future__ import annotations

import argparse
import json
import secrets as pysecrets
import sys
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from tools.publish import http, meta, secrets, tiktok, youtube

REDIRECT_URI = 'http://localhost:8765/callback'
LINKEDIN_AUTH = 'https://www.linkedin.com/oauth/v2/authorization'
LINKEDIN_TOKEN = 'https://www.linkedin.com/oauth/v2/accessToken'
GOOGLE_AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
# readonly only so setup can confirm which channel it signed into (channels?mine=true).
YOUTUBE_SCOPE = ('https://www.googleapis.com/auth/youtube.upload '
                 'https://www.googleapis.com/auth/youtube.readonly')
YOUTUBE_CHANNELS = 'https://www.googleapis.com/youtube/v3/channels'
# @KaravanStudioDev — a token for any other channel (e.g. a personal one) must not be saved.
YOUTUBE_CHANNEL_ID = 'UCbKvTSXV5owWKFo9v-mtZ1A'


def linkedin_auth_url(client_id: str, state: str) -> str:
    return LINKEDIN_AUTH + '?' + urllib.parse.urlencode({
        'response_type': 'code', 'client_id': client_id, 'redirect_uri': REDIRECT_URI,
        'state': state, 'scope': 'openid profile w_member_social'})


def linkedin_exchange(transport, code: str, client_id: str, client_secret: str) -> tuple[str, int]:
    body = transport.request('POST', LINKEDIN_TOKEN, params={
        'grant_type': 'authorization_code', 'code': code, 'redirect_uri': REDIRECT_URI,
        'client_id': client_id, 'client_secret': client_secret}).body
    return body['access_token'], int(body.get('expires_in', 0)) // 86400


def meta_long_token(transport, app_id: str, app_secret: str, short_token: str) -> str:
    return transport.request('GET', f'{meta.GRAPH}/oauth/access_token', params={
        'grant_type': 'fb_exchange_token', 'client_id': app_id, 'client_secret': app_secret,
        'fb_exchange_token': short_token}).body['access_token']


def meta_page_token(transport, long_user_token: str) -> str:
    pages = transport.request('GET', f'{meta.GRAPH}/me/accounts',
                              params={'access_token': long_user_token}).body.get('data', [])
    page = next((p for p in pages if p.get('id') == meta.PAGE_ID), None)
    if page is None:
        raise RuntimeError(f'page {meta.PAGE_NAME} ({meta.PAGE_ID}) is not managed by this Facebook user')
    return page['access_token']


def youtube_auth_url(client_id: str, state: str) -> str:
    return GOOGLE_AUTH + '?' + urllib.parse.urlencode({
        'response_type': 'code', 'client_id': client_id, 'redirect_uri': REDIRECT_URI,
        'state': state, 'scope': YOUTUBE_SCOPE, 'access_type': 'offline', 'prompt': 'consent'})


def youtube_channel(transport, access_token: str) -> tuple[str, str]:
    items = transport.request('GET', YOUTUBE_CHANNELS, headers={
        'Authorization': f'Bearer {access_token}'}, params={'part': 'snippet', 'mine': 'true'}).body
    items = (items or {}).get('items') or []
    if not items:
        raise RuntimeError('the signed-in Google account has no YouTube channel')
    return items[0]['id'], items[0]['snippet']['title']


def save_youtube_token(transport, token_body: dict, save=secrets.put_secret) -> str:
    """Saves the refresh token only when it belongs to the Karavan Studio channel."""
    channel_id, title = youtube_channel(transport, token_body['access_token'])
    if channel_id != YOUTUBE_CHANNEL_ID:
        raise RuntimeError(f'signed into "{title}" ({channel_id}), expected Karavan Studio '
                           f'({YOUTUBE_CHANNEL_ID}); token NOT saved — sign in again and pick the brand channel')
    save(youtube.REFRESH_SECRET, token_body['refresh_token'])
    return title


def save_tiktok_token(transport, token_body: dict, save=secrets.put_secret) -> str:
    """Saves the refresh token and open_id once the sign-in granted video.upload."""
    if 'video.upload' not in token_body.get('scope', '').split(','):
        raise RuntimeError('TikTok sign-in did not grant video.upload; token NOT saved')
    name = tiktok.user_info(transport, token_body['access_token']).get('display_name', '?')
    save(tiktok.REFRESH_SECRET, token_body['refresh_token'])
    save(tiktok.OPEN_ID_SECRET, token_body['open_id'])
    return name


def _wait_for_code(auth_url: str, state: str) -> str:
    """Opens the browser and returns the ?code= that comes back to localhost:8765."""
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            ok = query.get('state') == [state] and 'code' in query
            if ok:
                result['code'] = query['code'][0]
            self.send_response(200 if ok else 400)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.end_headers()
            self.wfile.write('Готово, вікно можна закрити.'.encode() if ok else b'State mismatch')

        def log_message(self, *args):
            pass

    server = HTTPServer(('localhost', 8765), Handler)
    print('Opening the browser for sign-in…')
    webbrowser.open(auth_url)
    while 'code' not in result:
        server.handle_request()
    server.server_close()
    return result['code']


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='setup')
    parser.add_argument('network', choices=('linkedin', 'meta', 'youtube', 'tiktok'))
    parser.add_argument('--client-id')
    parser.add_argument('--app-id')
    parser.add_argument('--check-only', action='store_true',
                        help='youtube: sign in and show the channel without saving the token')
    args = parser.parse_args(argv)
    transport = http.UrllibTransport()
    state = pysecrets.token_urlsafe(16)
    if args.network == 'linkedin':
        code = _wait_for_code(linkedin_auth_url(args.client_id, state), state)
        token, days = linkedin_exchange(transport, code, args.client_id,
                                        secrets.get_secret('linkedin-client-secret'))
        secrets.put_secret('linkedin-access-token', token)
        print(f'LinkedIn token saved; valid for {days} days — renew before it ends.')
    elif args.network == 'tiktok':
        key = secrets.get_secret(tiktok.CLIENT_KEY_SECRET)
        verifier, challenge = tiktok.pkce()
        code = _wait_for_code(tiktok.auth_url(key, state, challenge, REDIRECT_URI), state)
        body = tiktok.exchange_code(transport, key, secrets.get_secret(tiktok.CLIENT_SECRET_SECRET),
                                    code, verifier, REDIRECT_URI)
        try:
            name = save_tiktok_token(transport, body)
        except RuntimeError as error:
            print(error)
            return 2
        print(f'TikTok: signed in as "{name}"; refresh token saved (rotates on every use).')
    elif args.network == 'meta':
        long_token = meta_long_token(transport, args.app_id, secrets.get_secret('meta-app-secret'),
                                     secrets.get_secret('meta-user-token'))
        page_token = meta_page_token(transport, long_token)
        page_id, _, ig_id = meta.page_context(transport, page_token)
        secrets.put_secret(meta.PAGE_TOKEN_SECRET, page_token)
        print(f'Meta: non-expiring page token saved; page {page_id}, Instagram {ig_id}.')
    else:
        client = json.loads(secrets.get_secret(youtube.CLIENT_SECRET))
        client = client.get('installed') or client.get('web') or client
        code = _wait_for_code(youtube_auth_url(client['client_id'], state), state)
        body = transport.request('POST', youtube.TOKEN_URL, params={
            'grant_type': 'authorization_code', 'code': code, 'redirect_uri': REDIRECT_URI,
            'client_id': client['client_id'], 'client_secret': client['client_secret']}).body
        if args.check_only:
            channel_id, title = youtube_channel(transport, body['access_token'])
            print(f'YouTube: signed in as channel "{title}" ({channel_id}); token NOT saved.')
            return 0
        try:
            title = save_youtube_token(transport, body)
        except RuntimeError as error:
            print(error)
            return 2
        print(f'YouTube refresh token saved for channel "{title}" ({YOUTUBE_CHANNEL_ID}).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
