#!/bin/zsh
# Weekly NAVigate job: fetch and score, then rebuild and publish the dashboard.
# Publishes only if scoring succeeded, so a failed run leaves last week's dashboard up.
# launchd calls this every 2 hours; it runs only when this week's run (due Saturday 10:00) hasn't succeeded yet,
# so a Mac that was asleep, off or offline catches up at the next attempt. --force runs regardless.
set -eu
cd "${0:A:h}/.."
export PATH="/Users/mj/miniconda3/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"  # launchd starts with a bare PATH

stamp=logs/last-success
now=$(date +%s)
days_back=$(( ($(date +%u) - 6 + 7) % 7 ))  # days since Saturday
due=$(date -v-${days_back}d -v10H -v0M -v0S +%s)
(( now < due )) && due=$(( due - 7 * 86400 ))
if [[ "${1:-}" != --force && -f $stamp ]] && (( $(cat $stamp) >= due )); then
  exit 0
fi
lock=$PWD/logs/lock  # absolute: the script cds into web/ before the trap fires
if ! mkdir $lock 2>/dev/null; then
  if kill -0 "$(cat $lock/pid 2>/dev/null)" 2>/dev/null; then
    echo "== $(date '+%Y-%m-%d %H:%M') another run is in progress"
    exit 0
  fi
  echo "== $(date '+%Y-%m-%d %H:%M') previous run died without cleaning up; taking over its lock"
fi
echo $$ > $lock/pid
trap 'rm -rf $lock' EXIT

echo "== $(date '+%Y-%m-%d %H:%M') NAVigate weekly run"
python3 -m navigate.run navigate.db
cd web
npm run build --silent
npx wrangler deploy
cd ..
echo $now > $stamp
# Dated off-Mac copy of the history; a failed upload is logged but doesn't make the run retry.
(cd web && npx wrangler r2 object put "navigate-backup/navigate-$(date +%F).db" --file ../navigate.db --remote) \
  || echo "== backup upload failed"
echo "== done $(date '+%H:%M')"
