"""Publishes one post package to one network. Dry run unless --publish.

python3 -m tools.publish.cli content/<id> --network linkedin_en|linkedin_ua|facebook|instagram|youtube|facebook_reel|tiktok
    [--publish --confirm-id <id>]

--publish works only when post.md has `approved: YYYY-MM-DD owner via hub` (set after the
owner's «так» passed on by the hub) and --confirm-id repeats the post id.
tiktok sends the video to the studio account's TikTok inbox as a draft and copies the caption to
the clipboard; the owner posts it from the TikTok app.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from tools import package, weekly_report
from tools.publish import gcs, http, linkedin, meta, secrets, tiktok, youtube

NETWORKS = ('linkedin_en', 'linkedin_ua', 'facebook', 'instagram', 'youtube', 'facebook_reel', 'tiktok')

EXIT_OK, EXIT_INVALID, EXIT_GATE, EXIT_SECRET, EXIT_API = 0, 1, 2, 3, 4


def _parse(argv):
    parser = argparse.ArgumentParser(prog='publish')
    parser.add_argument('post', type=Path)
    parser.add_argument('--network', required=True, choices=NETWORKS)
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--confirm-id')
    parser.add_argument('--tiktok-privacy', choices=('PUBLIC_TO_EVERYONE', 'MUTUAL_FOLLOW_FRIENDS',
                                                      'FOLLOWER_OF_CREATOR', 'SELF_ONLY'),
                        help='tiktok: post directly with this visibility instead of sending a draft '
                             '(public only after TikTok audits the app)')
    parser.add_argument('--republish', action='store_true',
                        help='allow a second post to a network that already has this one')
    return parser.parse_args(argv)


def _gate(post, args) -> str | None:
    if not args.publish:
        return None
    if not package.is_approved(post):
        return "refused: post.md has no 'approved: YYYY-MM-DD owner via hub'"
    if args.confirm_id != post.id:
        return f'refused: --confirm-id must be {post.id}'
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
    elif network == 'facebook_reel' and not post.meta.get('facebook_reel'):
        return 'facebook_reel: needs facebook_reel (video) in post.md'
    elif network == 'tiktok' and not post.meta.get('tiktok_video'):
        return 'tiktok: needs tiktok_video in post.md'
    if network != 'youtube' and not post.texts.get(network):
        return f'{network}: no text section in post.md'
    return None


def _run(network, post, transport, get_secret, host, save_secret=None, tiktok_privacy=None) -> str:
    images = [post.root / p for p in post.images.get(network, [])]
    if network == 'tiktok':
        token = tiktok.access_token(transport, get_secret(tiktok.CLIENT_KEY_SECRET),
                                    get_secret(tiktok.CLIENT_SECRET_SECRET),
                                    get_secret(tiktok.REFRESH_SECRET), save=save_secret)
        video = (post.root / post.meta['tiktok_video']).read_bytes()
        if tiktok_privacy:
            return tiktok.publish_direct(transport, token, video, post.texts['tiktok'], tiktok_privacy)
        return tiktok.upload_draft(transport, token, video)
    if network in ('linkedin_en', 'linkedin_ua'):
        token = get_secret(linkedin.TOKEN_SECRET)
        return linkedin.publish(transport, token, post.texts[network], images)
    if network == 'youtube':
        client = get_secret(youtube.CLIENT_SECRET)
        refresh = get_secret(youtube.REFRESH_SECRET)
        token = youtube.access_token(transport, client, refresh)
        video = post.root / post.meta['youtube_video']
        description = post.meta.get('youtube_description') or post.texts.get('instagram', '')
        return youtube.upload(transport, token, video, post.meta['youtube_title'], description,
                              privacy=post.meta.get('youtube_privacy', 'public'))
    page_id, page_token, ig_id = meta.page_context(transport, get_secret(meta.PAGE_TOKEN_SECRET))
    if network == 'facebook_reel':
        video_url = host.url_for(post.root / post.meta['facebook_reel'])
        return meta.publish_facebook_reel(transport, page_id, page_token, post.texts[network], video_url)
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


def _pbcopy(text: str) -> None:
    subprocess.run(['pbcopy'], input=text, text=True, check=False)


def main(argv=None, transport=None, get_secret=None, host=None, save_secret=None, clipboard=None) -> int:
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
        save_secret = lambda name, value: print(f'(dry run: {name} would be saved)')
    else:
        transport = transport or http.UrllibTransport()
        get_secret = get_secret or secrets.get_secret
        host = host or gcs.PublicHost(post.id)
        save_secret = save_secret or secrets.put_secret
    try:
        result = _run(args.network, post, transport, get_secret, host, save_secret, args.tiktok_privacy)
    except secrets.SecretError as error:
        print(error)
        return EXIT_SECRET
    except Exception as error:  # any failure must end in an exit code, never a traceback
        print(f'{args.network}: failed ({error.__class__.__name__}): {http.redact(str(error))}\n'
              'Part of the post may already be sent — check the network before retrying.')
        return EXIT_API
    if args.publish:
        weekly_report.record(post.root, args.network, result)
        if args.network == 'tiktok' and not args.tiktok_privacy:
            (clipboard or _pbcopy)(post.texts['tiktok'])
            print('TikTok: the draft is in the inbox; the caption is in the clipboard — paste it, '
                  'choose «Усі» and post from the app.')
    print(f'{"DRY RUN done" if not args.publish else "published"} {args.network}: {result}')
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
