#!/bin/sh
# The watcher: fetches the channel, waits longer while nothing comes, and prints one line for each new hail to this
# clone's owner, or to one bot of theirs, and for each hail that answers one of theirs.
#   watch.sh [--bot <address>] [--cap <seconds>] [--blocks] [seconds between fetches, default 60] [minutes to run]
# It is the person's tool, for their own terminal: it starts no bot and runs no model. Stop it with Ctrl-C.
# On a terminal it runs until stopped. Anywhere else (started by a bot or a script) it ends by itself after
# [minutes to run], 10 where none is given, and says so: nothing waits on a channel without an end.
# After two quiet fetches in a row the wait doubles with each quiet fetch, up to the cap: 16 times the first wait
# where --cap is not given, never above 3600 seconds. A new hail for this watcher, or a hail it sent itself, brings
# the wait back to the first one. A hail it sent itself is never shown.
# --bot <address> watches one bot of this clone's owner: hails to that address, and hails that answer its own.
# Without it, every bot of the owner, as new.sh does. Each new hail prints one line:
#   HAIL <marker> <id> from <from> to <to> re <re>: <path> @ <commit>
# --blocks also prints each hail's lines under it and, when it changes, what is owed (owed.sh).
# It keeps its place, its wait and its count of quiet fetches in the clone's git folder (hail-watch), never
# committed, so a watcher started again carries on. A second watcher on the same clone is refused.
# Exit status: 0 when the run showed a hail, 3 when it ended quiet, 2 on a usage error or a refusal.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
usage() {
  echo "watch: $1" >&2
  echo "usage: watch.sh [--bot <address>] [--cap <seconds>] [--blocks] [seconds between fetches] [minutes to run]" >&2
  exit 2
}
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "watch: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
cd "$root"
[ -f hail.toml ] || { echo "watch: this repository holds no hail.toml, so it is not a channel" >&2; exit 2; }
owner=$(git config hail.owner) || { echo "watch: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }

bot=""; cap=""; blocks=0; every=""; limit=""; options=1
while [ $# -gt 0 ]; do
  case "$options:$1" in
    1:--bot) [ $# -ge 2 ] || usage "--bot needs an address"; bot=$2; shift 2; continue ;;
    1:--cap) [ $# -ge 2 ] || usage "--cap needs a number of seconds"; cap=$2; shift 2; continue ;;
    1:--blocks) blocks=1 ;;
    1:--) options=0 ;;
    1:-?*) usage "unknown option $1" ;;
    *) if [ -z "$every" ]; then every=$1; elif [ -z "$limit" ]; then limit=$1; else usage "too many arguments"; fi ;;
  esac
  shift
done
every=${every:-60}
if [ -z "$limit" ]; then if [ -t 1 ]; then limit=0; else limit=10; fi; fi
case "$every" in *[!0-9]*|0*) usage "seconds between fetches are a whole number from 1 to 3600" ;; esac
case "$limit" in 0) ;; *[!0-9]*|0*) usage "minutes are a whole number" ;; esac
[ "$every" -le 3600 ] || usage "seconds between fetches are a whole number from 1 to 3600"
if [ -z "$cap" ]; then
  cap=$(( every * 16 )); [ "$cap" -le 3600 ] || cap=3600
else
  case "$cap" in *[!0-9]*|0*) usage "the cap is a whole number of seconds" ;; esac
  [ "$cap" -le 3600 ] || usage "the cap is at most 3600 seconds"
  [ "$cap" -ge "$every" ] || usage "the cap is at least the seconds between fetches"
fi
if [ -n "$bot" ]; then
  case "$bot" in "$owner".?*) ;; *) usage "$bot is not a bot of this clone's owner, $owner" ;; esac
  "$here/addresses.sh" | grep -Fqx -- "$bot" || usage "$bot is not in hail.toml"
fi

gitdir=$(git rev-parse --absolute-git-dir)
lock="$gitdir/hail-watch.lock"; state="$gitdir/hail-watch"
if ! mkdir "$lock" 2>/dev/null; then
  other=$(cat "$lock/pid" 2>/dev/null || true)
  case "$other" in
    ''|*[!0-9]*) echo "watch: another watcher is starting on this clone; if none runs, remove $lock" >&2; exit 2 ;;
  esac
  if kill -0 "$other" 2>/dev/null; then echo "watch: another watcher runs on this clone (process $other); stop it first" >&2; exit 2; fi
  rm -f "$lock/pid"; rmdir "$lock" 2>/dev/null || true
  mkdir "$lock" 2>/dev/null || { echo "watch: another watcher started on this clone just now; stop it first" >&2; exit 2; }
fi
echo "$$" > "$lock/pid"
shown=0
release() { if [ "$(cat "$lock/pid" 2>/dev/null || true)" = "$$" ]; then rm -f "$lock/pid"; rmdir "$lock" 2>/dev/null || true; fi; }
finish() { release; trap - EXIT; if [ "$shown" = 1 ]; then exit 0; else exit 3; fi; }
trap release EXIT
trap finish INT TERM

key=${bot:-$owner}; last=""; wait=$every; quiet=0
if [ -f "$state" ]; then
  read -r skey slast swait squiet < "$state" || true
  if [ -n "${slast:-}" ] && git cat-file -e "$slast^{commit}" 2>/dev/null; then last=$slast; fi
  if [ "${skey:-}" = "$key" ]; then
    case "${swait:-x}" in *[!0-9]*|0*) ;; *) case "${squiet:-x}" in *[!0-9]*) ;; *) wait=$swait; quiet=$squiet ;; esac ;; esac
  fi
fi
[ -n "$last" ] || last=$(git rev-parse HEAD)
[ "$wait" -ge "$every" ] || wait=$every
[ "$wait" -le "$cap" ] || wait=$cap

field() { printf '%s\n' "$1" | sed -n "s/^$2: //p" | head -1 | tr -d '\r'; }
mine() {
  if [ -n "$bot" ]; then [ "$1" = "$bot" ]; else case "$1" in "$owner".?*) return 0 ;; *) return 1 ;; esac; fi
}
answers() {
  for r in $(printf '%s' "$1" | tr ',' ' '); do
    if [ -n "$bot" ]; then
      case "$r" in "$bot"-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T*) return 0 ;; esac
    else
      case "$r" in "$owner".?*-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T*) return 0 ;; esac
    fi
  done
  return 1
}
for_me() {
  for t in $(printf '%s' "$1" | tr ',' ' '); do
    if mine "$t"; then return 0; fi
  done
  answers "$2"
}

start=$(date +%s); owed_last=""
set -f
while :; do
  if [ "$limit" -gt 0 ] && [ $(( $(date +%s) - start )) -ge $(( limit * 60 )) ]; then
    echo "watch: ended after $limit minute(s), as set. Nothing more is fetched; read what is new at the next catch-up."
    finish
  fi
  if git pull -q --ff-only 2>/dev/null; then
    now=$(git rev-parse HEAD); came=0; own=0
    if [ "$now" != "$last" ]; then
      for f in $(git diff --name-only --diff-filter=A "$last" "$now" -- hails 2>/dev/null || true); do
        case "$f" in hails/*/*/*) continue ;; hails/*/*.txt) ;; *) continue ;; esac
        h=$(git show "$now:$f" 2>/dev/null) || continue
        from=$(field "$h" from | cut -d' ' -f1)
        if mine "$from"; then own=1; continue; fi
        to=$(field "$h" to); re=$(field "$h" re)
        for_me "$to" "$re" || continue
        commit=$(git log --format=%H --diff-filter=A -1 "$last..$now" -- "$f" 2>/dev/null || true)
        commit=$(printf '%s' "${commit:-$now}" | cut -c1-8)
        echo "HAIL $(field "$h" marker) $(field "$h" id) from $from to $to re $re: $f @ $commit"
        if [ "$blocks" = 1 ]; then
          printf '%s\n' "$h" | awk '{ sub(/\r$/, "") } /^(pointer|sources): / { on = 1; next } on && $0 != "end hail/1" { print "  " $0 }'
        fi
        came=1; shown=1
      done
      last=$now
    fi
    if [ "$came" = 1 ] || [ "$own" = 1 ]; then
      wait=$every; quiet=0
    else
      quiet=$(( quiet + 1 ))
      if [ "$quiet" -ge 2 ]; then wait=$(( wait * 2 )); [ "$wait" -le "$cap" ] || wait=$cap; fi
    fi
    if [ "$blocks" = 1 ]; then
      owed=$("$here/owed.sh")
      if [ "$owed" != "$owed_last" ]; then echo "--- $(date '+%Y-%m-%d %H:%M') owed"; echo "$owed"; owed_last=$owed; fi
    fi
  else
    echo "watch: could not fetch at $(date '+%H:%M')" >&2
  fi
  printf '%s %s %s %s\n' "$key" "$last" "$wait" "$quiet" > "$state.new" && mv -f "$state.new" "$state"
  sleep "$wait"
done
