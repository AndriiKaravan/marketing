"""python3 -m tools.play.cli content/play-listings/<app> [--approve-line | --apply --confirm-app <package>]"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

from tools.play import client, listing

EXIT_OK, EXIT_INVALID, EXIT_GATE, EXIT_CREDENTIALS, EXIT_API = 0, 1, 2, 3, 4
FIELDS = (('title', 'title'), ('short_description', 'shortDescription'), ('full_description', 'fullDescription'))


def run(argv, transport=None, token=None) -> int:
    parser = argparse.ArgumentParser(prog='tools.play.cli')
    parser.add_argument('folder')
    parser.add_argument('--approve-line', action='store_true')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--confirm-app')
    args = parser.parse_args(argv)
    try:
        app = listing.load_app(Path(args.folder))
    except (listing.ListingError, ValueError) as error:
        print(f'invalid: {error}')
        return EXIT_INVALID
    problems = listing.validate(app)
    if problems:
        print('invalid listing files:\n  ' + '\n  '.join(problems))
        return EXIT_INVALID
    if args.approve_line:
        print(listing.approval_line(app, datetime.date.today().isoformat()))
        return EXIT_OK
    if args.apply:
        if args.confirm_app != app.package:
            print(f'refused: --confirm-app must be {app.package}')
            return EXIT_GATE
        if not listing.is_approved(app):
            print(f'refused: no owner approval for the current files (sha:{listing.content_hash(app)}); '
                  f'put the --approve-line output into {app.root / "approved.txt"} after the owner says yes')
            return EXIT_GATE
    try:
        edit = client.Edit(transport or client.PlayTransport(), (token or client.access_token)(), app.package)
    except client.CredentialsError as error:
        print(f'credentials: {error}')
        return EXIT_CREDENTIALS
    except client.ApiError as error:
        print(f'API: {error}')
        return EXIT_API
    try:
        if args.apply:
            _apply(app, edit)
        else:
            _show(app, edit)
    except client.ApiError as error:
        edit.discard()
        print(f'API: {error}\nnothing changed on the store (edit discarded)')
        return EXIT_API
    return EXIT_OK


def _show(app: listing.App, edit: client.Edit) -> None:
    print(f'DRY RUN {app.package} (nothing changes)')
    for item in app.listings:
        live = edit.listing(item.lang)
        print(f'== {item.lang}' + (' — new language on the store' if live is None else ''))
        for key, remote in FIELDS:
            old = (live or {}).get(remote, '')
            new = item.texts[key]
            if old == new:
                print(f'  {key}: same')
            else:
                print(f'  {key}: {_short(old)!r} → {_short(new)!r}')
        if item.screenshots is not None:
            print(f'  phone screenshots: replace with {len(item.screenshots)} files')
    edit.discard()


def _apply(app: listing.App, edit: client.Edit) -> None:
    for item in app.listings:
        edit.update_listing(item.lang, item.texts)
        if item.screenshots is not None:
            edit.replace_screenshots(item.lang, item.screenshots)
    edit.commit()
    record_path = app.root / 'applied.json'
    records = json.loads(record_path.read_text()) if record_path.is_file() else []
    records.append({'at': datetime.datetime.now().isoformat(timespec='minutes'), 'edit': edit.id,
                    'sha': listing.content_hash(app), 'languages': [item.lang for item in app.listings]})
    record_path.write_text(json.dumps(records, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'applied {app.package}: {", ".join(item.lang for item in app.listings)} (edit {edit.id})')


def _short(text: str, size: int = 70) -> str:
    text = text.replace('\n', ' ')
    return text if len(text) <= size else text[:size] + '…'


if __name__ == '__main__':
    sys.exit(run(sys.argv[1:]))
