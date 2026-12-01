#!/bin/bash
# Audit screencast, variant A: consent → channel check → dry run → one real upload (stays private for good).
cd "$(dirname "$0")/../.." || exit 1
export CLOUDSDK_PYTHON=/opt/homebrew/bin/python3.12
PKG=content/youtube-audit/demo
if ! grep -q '^approved: .*youtube-audit-demo sha:' "$PKG/post.md"; then
  echo "The demo package is not approved yet: python3 tools/package.py $PKG --approve-line"
  exit 2
fi
clear
step() { printf '\n\033[1m$ %s\033[0m\n' "$*"; sleep 2; "$@"; }
echo 'Karavan Studio Publisher — internal upload tool for our own channel (UCbKvTSXV5owWKFo9v-mtZ1A)'
step /opt/homebrew/bin/python3.12 -m tools.publish.setup youtube --check-only
sleep 3
echo
echo 'Dry run: the only request the tool makes is videos.insert. Nothing is sent.'
step python3 -m tools.publish.cli $PKG --network youtube
sleep 3
echo
echo 'Real upload of the demo Short (private: the project is not audited yet).'
step python3 -m tools.publish.cli $PKG --network youtube --publish --confirm-id youtube-audit-demo --allow-private-before-audit
echo
echo 'Next: open YouTube Studio → Content and show the uploaded video.'
