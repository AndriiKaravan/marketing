"""Publishes one post package to one network. Dry run unless --publish.

python3 -m tools.publish.cli content/<id> --network linkedin_en|linkedin_ua|facebook|instagram|youtube
    [--publish --confirm-id <id>]

--publish works only when post.md has `approved: YYYY-MM-DD owner via hub` (set after the
owner's «так» passed on by the hub) and --confirm-id repeats the post id.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tools import package, weekly_report
from tools.publish import gcs, http, linkedin, meta, secrets, youtube

NETWORKS = ('linkedin_en', 'linkedin_ua', 'facebook', 'instagram', 'youtube')

EXIT_OK, EXIT_INVALID, EXIT_GATE, EXIT_SECRET, EXIT_API = 0, 1, 2, 3, 4


def _parse(argv):
    parser = argparse.ArgumentParser(prog='publish')
    parser.add_argument('post', type=Path)
    parser.add_argument('--network', required=True, choices=NETWORKS)
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--confirm-id')
    parser.add_argument('--republish', action='store_true',
                        help='allow a second post to a network that already has this one')
    parser.add_argument('--allow-private-before-audit', action='store_true',
                        help='youtube only: upload anyway; the video stays private for good')
    return parser.parse_args(argv)


def _gate(post, args) -> str | None:
    if not args.publish:
        return None
    if not package.is_approved(post):
        return "refused: post.md has no 'approved: YYYY-MM-DD owner via hub'"
    if args.confirm_id != post.id:
        return f'refused: --confirm-id must be {post.id}'
    if args.allow_private_before_audit and args.network != 'youtube':
        return 'refused: --allow-private-before-audit is for youtube only'
    if args.network == 'youtube' and not youtube.AUDIT_PASSED and not args.allow_private_before_audit:
        return ('refused: before the YouTube API audit, API uploads stay private for good. '
                f'Make the manual upload sheet: python3 tools/package.py {post.root} --youtube-upload')
    log = post.root / weekly_report.LOG
    if log.exists() and not args.republish:
        done = [e for e in json.loads(log.read_text()) if e['network'] == args.network]
        if done:
            return (f'refused: already published to {args.network} ({done[-1]["id"]}); '
                    'check the network, then --republish only if it is really missing')
    return None


def _missing_for(post, network) -> str | None:
    if network == 'youtube':
        if not (post.meta.get('youtube_video') and post.meta.get('youtube_title')):
            return 'youtube: needs youtube_video and youtube_title in post.md'
    elif not post.texts.get(network):
        return f'{network}: no text section in post.md'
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
    page_id, page_token, ig_id = meta.page_context(transport, get_secret(meta.PAGE_TOKEN_SECRET))
    urls = [host.url_for(p) for p in images]
    if network == 'facebook':
        return meta.publish_facebook(transport, page_id, page_token, post.texts['facebook'], urls)
    reel = post.meta.get('instagram_reel')
    video_url = host.url_for(post.root / reel) if reel else None
    return meta.publish_instagram(transport, ig_id, page_token, post.texts['instagram'], urls,
                                  video_url=video_url)


def _dry_secret(name: str) -> str:
    if name == youtube.CLIENT_SECRET:
        return '{"installed": {"client_id": "<client-id>", "client_secret": "<client-secret>"}}'
    return f'<{name}>'


def main(argv=None, transport=None, get_secret=None, host=None) -> int:
    args = _parse(argv)
    post = package.load_post(args.post)
    problems = package.validate(post)
    missing = _missing_for(post, args.network)
    if missing:
        problems.append(missing)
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
        get_secret = _dry_secret
        host = gcs.DryRunHost(post.id)
    else:
        transport = transport or http.UrllibTransport()
        get_secret = get_secret or secrets.get_secret
        host = host or gcs.PublicHost(post.id)
    try:
        result = _run(args.network, post, transport, get_secret, host)
    except secrets.SecretError as error:
        print(error)
        return EXIT_SECRET
    except Exception as error:  # any failure must end in an exit code, never a traceback
        print(f'{args.network}: failed ({error.__class__.__name__}): {http.redact(str(error))}\n'
              'Part of the post may already be sent — check the network before retrying.')
        return EXIT_API
    if args.publish:
        weekly_report.record(post.root, args.network, result)
    print(f'{"DRY RUN done" if not args.publish else "published"} {args.network}: {result}')
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
