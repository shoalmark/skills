#!/bin/sh
# The watcher: fetches the channel on a timer and prints every new hail to this clone's owner, whatever its marker,
# and what the owner owes, when that changes.
#   watch.sh [seconds between fetches, default 60] [minutes to run]
# It is the person's tool, for their own terminal: it starts no bot and runs no model. Stop it with Ctrl-C.
# On a terminal it runs until stopped. Anywhere else (started by a bot or a script) it ends by itself after
# [minutes to run], 10 where none is given, and says so: nothing waits on a channel without an end.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "watch: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
cd "$root"
[ -f hail.toml ] || { echo "watch: this repository holds no hail.toml, so it is not a channel" >&2; exit 2; }
every=${1:-60}; last=""
if [ -n "${2:-}" ]; then limit=$2; elif [ -t 1 ]; then limit=0; else limit=10; fi
case "$every$limit" in *[!0-9]*) echo "watch: seconds and minutes are whole numbers" >&2; exit 2 ;; esac
start=$(date +%s)
while :; do
  if [ "$limit" -gt 0 ] && [ $(( $(date +%s) - start )) -ge $(( limit * 60 )) ]; then
    echo "watch: ended after $limit minute(s), as set. Nothing more is fetched; read what is new at the next catch-up."; exit 0
  fi
  git pull -q --ff-only 2>/dev/null || echo "watch: could not fetch at $(date '+%H:%M')" >&2
  fresh=$("$here/new.sh")
  if [ -n "$fresh" ]; then echo "--- $(date '+%Y-%m-%d %H:%M') new"; echo "$fresh"; fi
  now=$("$here/owed.sh")
  if [ "$now" != "$last" ]; then echo "--- $(date '+%Y-%m-%d %H:%M') owed"; echo "$now"; last=$now; fi
  sleep "$every"
done
