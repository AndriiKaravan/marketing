"""Facebook Page and Instagram professional account via the Graph API (one Meta app)."""
from __future__ import annotations

import time

GRAPH = 'https://graph.facebook.com/v23.0'
USER_TOKEN_SECRET = 'meta-user-token'  # long-lived; page tokens derived from it never expire
PAGE_NAME = 'Karavan Studio'


def page_context(transport, user_token: str) -> tuple[str, str, str]:
    """Returns (page id, page access token, instagram user id) for the Karavan Studio page."""
    pages = transport.request('GET', f'{GRAPH}/me/accounts',
                              params={'access_token': user_token}).body['data']
    page = next((p for p in pages if p.get('name') == PAGE_NAME), None)
    if page is None:
        raise RuntimeError(f'Facebook page "{PAGE_NAME}" is not among the token\'s pages')
    ig = transport.request('GET', f'{GRAPH}/{page["id"]}',
                           params={'fields': 'instagram_business_account',
                                   'access_token': page['access_token']}).body
    return page['id'], page['access_token'], ig['instagram_business_account']['id']


def publish_facebook(transport, page_id: str, token: str, text: str, image_urls: list[str]) -> str:
    media = []
    for url in image_urls:
        photo = transport.request('POST', f'{GRAPH}/{page_id}/photos',
                                  params={'url': url, 'published': 'false', 'access_token': token})
        media.append({'media_fbid': photo.body['id']})
    params = {'message': text, 'access_token': token}
    for i, item in enumerate(media):
        params[f'attached_media[{i}]'] = f'{{"media_fbid":"{item["media_fbid"]}"}}'
    return transport.request('POST', f'{GRAPH}/{page_id}/feed', params=params).body['id']


def _wait_ready(transport, container: str, token: str, attempts: int = 30, delay: float = 5) -> None:
    for _ in range(attempts):
        status = transport.request('GET', f'{GRAPH}/{container}',
                                   params={'fields': 'status_code', 'access_token': token}).body
        if status.get('status_code') == 'FINISHED':
            return
        if status.get('status_code') == 'ERROR':
            raise RuntimeError(f'instagram container {container} failed')
        time.sleep(delay)
    raise RuntimeError(f'instagram container {container} not ready')


def publish_instagram(transport, ig_id: str, token: str, caption: str, image_urls: list[str],
                      video_url: str | None = None, delay: float = 5) -> str:
    media = f'{GRAPH}/{ig_id}/media'
    if video_url:
        container = transport.request('POST', media, params={
            'media_type': 'REELS', 'video_url': video_url, 'caption': caption,
            'access_token': token}).body['id']
    elif len(image_urls) == 1:
        container = transport.request('POST', media, params={
            'image_url': image_urls[0], 'caption': caption, 'access_token': token}).body['id']
    else:
        children = [transport.request('POST', media, params={
            'image_url': url, 'is_carousel_item': 'true', 'access_token': token}).body['id']
            for url in image_urls]
        container = transport.request('POST', media, params={
            'media_type': 'CAROUSEL', 'children': ','.join(children), 'caption': caption,
            'access_token': token}).body['id']
    _wait_ready(transport, container, token, delay=delay)
    return transport.request('POST', f'{GRAPH}/{ig_id}/media_publish',
                             params={'creation_id': container, 'access_token': token}).body['id']
