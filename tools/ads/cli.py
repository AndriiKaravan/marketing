"""Apply a Google Ads change file.

    python3 -m tools.ads.cli ads/changes/<id>.json                       # Google validates, nothing changes
    python3 -m tools.ads.cli ads/changes/<id>.json --apply --confirm-id <id> [--reapply]

Money (budgets, target prices) only with values approved in ads/budgets.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from tools.ads import changes, client, guard, ops

EXIT_OK, EXIT_INVALID, EXIT_GATE, EXIT_CREDENTIALS, EXIT_API = 0, 1, 2, 3, 4
DEFAULT_BUDGETS = Path(__file__).resolve().parents[2] / 'ads' / 'budgets.json'


def _parse(argv):
    parser = argparse.ArgumentParser(prog='tools.ads.cli')
    parser.add_argument('change')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--confirm-id')
    parser.add_argument('--reapply', action='store_true')
    parser.add_argument('--budgets', default=str(DEFAULT_BUDGETS))
    return parser.parse_args(argv)


def _applied_path(change: changes.Change) -> Path:
    return change.root / f'{change.id}.applied.json'


def _gate(change, args) -> str | None:
    refusals = guard.check(change, guard.load_budgets(Path(args.budgets)))
    if refusals:
        return 'refused:\n  ' + '\n  '.join(refusals)
    if args.apply and args.confirm_id != change.id:
        return f'refused: --confirm-id must be {change.id}'
    if args.apply and _applied_path(change).exists() and not args.reapply:
        return f'refused: {change.id} was already applied ({_applied_path(change).name}); --reapply to run again'
    if args.apply and _pending_path(change).exists() and not args.reapply:
        return (f'refused: an earlier apply of {change.id} ended with an unknown result '
                f'({_pending_path(change).name}); check the account, then --reapply or delete the marker')
    return None


def _pending_path(change: changes.Change) -> Path:
    return change.root / f'{change.id}.pending.json'


def _results(body: dict) -> list[str]:
    names = []
    for response in body.get('mutateOperationResponses', []):
        for result in response.values():
            if isinstance(result, dict) and result.get('resourceName'):
                names.append(result['resourceName'])
    return names


def main(argv=None, transport=None, token=None, token_source=None) -> int:
    args = _parse(argv)
    change = changes.load_change(Path(args.change))
    problems = changes.validate(change)
    if problems:
        print('invalid change file:\n  ' + '\n  '.join(problems))
        return EXIT_INVALID
    refusal = _gate(change, args)
    if refusal:
        print(refusal)
        return EXIT_GATE
    try:
        token = token or (token_source or client.access_token)()
    except client.CredentialsError as error:
        print(f'no credentials: {error}')
        return EXIT_CREDENTIALS
    transport = transport or client.AdsTransport()
    try:
        state = ops.parse_state(client.CUSTOMER_ID, {
            key: client.search(transport, token, query) for key, query in ops.STATE_QUERIES.items()})
        operations = ops.build(change, state)
    except client.ApiError as error:
        print(f'API error while reading the account:\n{error}')
        return EXIT_API
    except OSError as error:
        print(f'network error while reading the account, nothing changed: {error}')
        return EXIT_API
    except ValueError as error:
        print(f'invalid change file: {error}')
        return EXIT_INVALID
    mode = 'APPLY' if args.apply else 'VALIDATE ONLY (nothing changes)'
    print(f'{mode} {change.id}: {len(operations)} operations')
    for op in operations:
        print('  ' + _summary(op))
    if args.apply:
        # Written before the request: if the connection drops, Google may still have applied it.
        _pending_path(change).write_text(json.dumps({'at': _now()}) + '\n', encoding='utf-8')
    try:
        body = client.mutate(transport, token, operations, validate_only=not args.apply)
    except client.ApiError as error:
        _pending_path(change).unlink(missing_ok=True)
        if not args.apply and error.only_new_asset_references():
            print('Google accepted the request (validateOnly); links from ads to new assets '
                  'cannot be checked until --apply creates them')
            return EXIT_OK
        print(f'API error, nothing applied:\n{error}')
        return EXIT_API
    except OSError as error:
        if not args.apply:
            print(f'network error, nothing changed: {error}')
            return EXIT_API
        print(f'network error, result unknown: {error}\nCheck the account before running again; '
              f'{_pending_path(change).name} blocks a re-run until then.')
        return EXIT_API
    if args.apply:
        record = {'at': _now(), 'results': _results(body)}
        _applied_path(change).write_text(json.dumps(record, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        _pending_path(change).unlink(missing_ok=True)
        print(f'applied: {len(record["results"])} results → {_applied_path(change).name}')
    else:
        print('Google accepted the request (validateOnly)')
    return EXIT_OK


def _now() -> str:
    return dt.datetime.now().isoformat(timespec='seconds')


def _summary(op: dict) -> str:
    kind, body = next(iter(op.items()))
    action, target = next((k, v) for k, v in body.items() if k != 'updateMask')
    if isinstance(target, dict):
        if 'imageAsset' in target:
            target = {**target, 'imageAsset': {'data': f'<{len(target["imageAsset"]["data"])} b64 chars>'}}
        target = json.dumps(target, ensure_ascii=False)[:300]
    return f'{kind} {action} {target}'


if __name__ == '__main__':
    sys.exit(main())
