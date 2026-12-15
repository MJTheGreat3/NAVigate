#!/bin/zsh
# Weekly NAVigate job: fetch and score, then rebuild and publish the dashboard.
# Publishes only if scoring succeeded, so a failed run leaves last week's dashboard up.
set -eu
cd "${0:A:h}/.."
export PATH="/Users/mj/miniconda3/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"  # launchd starts with a bare PATH

echo "== $(date '+%Y-%m-%d %H:%M') NAVigate weekly run"
python3 -m navigate.run navigate.db
cd web
npm run build --silent
npx wrangler deploy
echo "== done $(date '+%H:%M')"
