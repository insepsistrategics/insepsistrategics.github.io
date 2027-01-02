#!/bin/bash
# installs what the video needs on a GitHub machine; downloads sometimes hang, so each try has a time limit
ulang() { for n in 1 2 3 4; do "$@" && return; echo "Try $n failed"; sleep 5; done; return 1; }
set -e
ulang sudo timeout -k 5 60 apt-get update -q
ulang sudo timeout -k 5 150 apt-get install -yq --no-install-recommends ffmpeg python3-numpy python3-pil > /dev/null
mkdir -p "$RUNNER_TEMP/n"; cd "$RUNNER_TEMP/n"
ulang timeout -k 5 60 npm i --silent playwright@1.63.0
ulang timeout -k 5 120 npx playwright install --only-shell chromium > /dev/null
echo "NODE_PATH=$RUNNER_TEMP/n/node_modules" >> "$GITHUB_ENV"
