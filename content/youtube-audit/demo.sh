#!/bin/bash
# Screencast for the YouTube API audit: OAuth consent → channel check (nothing saved) → upload dry run.
cd "$(dirname "$0")/../.." || exit 1
export CLOUDSDK_PYTHON=/opt/homebrew/bin/python3.12
clear
step() { printf '\n\033[1m$ %s\033[0m\n' "$*"; sleep 2; "$@"; }
echo 'Karavan Studio — internal upload tool for our own channel (UCbKvTSXV5owWKFo9v-mtZ1A)'
step /opt/homebrew/bin/python3.12 -m tools.publish.setup youtube --check-only
sleep 3
echo
echo 'Upload dry run: shows the only request the tool makes (videos.insert, private). Nothing is sent.'
step python3 -m tools.publish.cli content/youtube-audit/demo --network youtube
