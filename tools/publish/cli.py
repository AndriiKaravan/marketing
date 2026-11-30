"""Publishes one post package to one network. Dry run unless --publish.

python3 -m tools.publish.cli content/<id> --network linkedin_en|linkedin_ua|facebook|instagram|youtube
    [--publish --confirm-id <id>] [--signer <service-account-email>]

--publish works only when post.md has `approved: YYYY-MM-DD owner via hub` (set after the
owner's «так» passed on by the hub) and --confirm-id repeats the post id.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tools import package
from tools.publish import gcs, http, linkedin, meta, secrets, youtube

NETWORKS = ('linkedin_en', 'linkedin_ua', 'facebook', 'instagram', 'youtube')

EXIT_OK, EXIT_INVALID, EXIT_GATE, EXIT_SECRET, EXIT_API = 0, 1, 2, 3, 4


def _parse(argv):
    parser = argparse.ArgumentParser(prog='publish')
    parser.add_argument('post', type=Path)
    parser.add_argument('--network', required=True, choices=NETWORKS)
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--confirm-id')
    parser.add_argument('--signer', help='service account for signed URLs (Instagram/Facebook)')
    return parser.parse_args(argv)


def _gate(post, args) -> str | None:
    if not args.publish:
        return None
    if not package.is_approved(post):
        return "refused: post.md has no 'approved: YYYY-MM-DD owner via hub'"
    if args.confirm_id != post.id:
        return f'refused: --confirm-id must be {post.id}'
    return None


def _run(network, post, transport, get_secret, host) -> str:
    images = [post.root / p for p in post.images.get(network, [])]
    if network in ('linkedin_en', 'linkedin_ua'):
        token = get_secret(linkedin.TOKEN_SECRET)
        return linkedin.publish(transport, token, post.texts[network], images)
    if network == 'youtube':
        client = get_secret(youtube.CLIENT_SECRET)
        refresh = get_secret(youtube.REFRESH_SECRET)
        token = youtube.access_token(transport, client, refresh)
        video = post.root / post.meta['youtube_video']
        description = post.meta.get('youtube_description') or post.texts.get('instagram', '')
        return youtube.upload(transport, token, video, post.meta['youtube_title'], description)
    user_token = get_secret(meta.USER_TOKEN_SECRET)
    page_id, page_token, ig_id = meta.page_context(transport, user_token)
    urls = [host.url_for(p) for p in images]
    if network == 'facebook':
        return meta.publish_facebook(transport, page_id, page_token, post.texts['facebook'], urls)
    reel = post.meta.get('instagram_reel')
    video_url = host.url_for(post.root / reel) if reel else None
    return meta.publish_instagram(transport, ig_id, page_token, post.texts['instagram'], urls,
                                  video_url=video_url)


def main(argv=None, transport=None, get_secret=None, host=None) -> int:
    args = _parse(argv)
    post = package.load_post(args.post)
    problems = package.validate(post)
    if problems:
        print('invalid package:\n  ' + '\n  '.join(problems))
        return EXIT_INVALID
    refusal = _gate(post, args)
    if refusal:
        print(refusal)
        return EXIT_GATE
    if not args.publish:
        print(f'DRY RUN {post.id} → {args.network} (nothing is sent)')
        transport = http.DryRunTransport(sys.stdout)
        get_secret = lambda name: f'<{name}>'
        host = gcs.DryRunHost()
    else:
        transport = transport or http.UrllibTransport()
        get_secret = get_secret or secrets.get_secret
        if host is None:
            if args.network in ('facebook', 'instagram') and not args.signer:
                print('refused: --signer is required for facebook/instagram')
                return EXIT_GATE
            host = gcs.GcsHost(args.signer)
    try:
        result = _run(args.network, post, transport, get_secret, host)
    except secrets.SecretError as error:
        print(error)
        return EXIT_SECRET
    except (http.HttpError, RuntimeError, KeyError) as error:
        print(f'{args.network}: failed: {http.redact(str(error))}')
        return EXIT_API
    print(f'{"DRY RUN done" if not args.publish else "published"} {args.network}: {result}')
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
