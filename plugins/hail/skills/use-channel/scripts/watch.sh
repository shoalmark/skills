#!/bin/sh
# The watcher: fetches the channel, waits longer while nothing comes, and prints one line for each new hail to this
# clone's owner, or to one bot of theirs, and for each hail that answers one of theirs.
#   watch.sh [--bot <address>] [--cap <seconds>] [--blocks] [--from <commit> | --from-head]
#            [seconds between fetches, default 60] [minutes to run]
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
# It keeps its place, its wait and its count of quiet fetches in the clone's git folder (hail-watch, one row for each
# address watched, marked owner-wide or bot), never committed, so a watcher started again carries on. A second
# watcher on the same clone is refused. It takes its place from its own row only, the row of the address it watches
# (a watcher with no --bot watches the owner); never from another row. Where no state path exists it starts at the
# head. Where one exists as a regular file (or a link to one) and holds no row of its own, its place is unknown: it
# leaves the path as it is, says so in one line on stderr and exits 2. Start it again with --from <commit> to show
# every hail since that commit, or with --from-head to start at the head. An empty or blank --from is not a commit:
# refused with exit 2 before anything is read or fetched. It tests the state path once at start; that test and the
# read's own result decide, and a read that succeeded is used.
# Where the state path is not a regular file or a link to one (a dangling link, a folder, a FIFO), cannot be read, or
# its rows cannot be filtered, or its own row's place is not a readable commit, or it cannot find the clone's git
# folder, it writes nothing, says why on stderr and tries again after the first wait; it never starts from the head
# instead, and it never opens a path that is not a regular file. Where its own row's place is not a readable commit,
# that line also names --from <commit> and --from-head. It stages each write in a file made new by mktemp in
# the git folder and renames it over the state; where either fails, the state stays as it was, one line says so, and
# it goes on waiting.
# It never moves its place past a head whose new hails it could not list and read whole. A round in which the fetch
# or a git command fails (the disk full, say) moves no place, shows nothing, prints one line on stderr that says which
# command failed, and tries again after the first wait: while rounds fail, the wait does not back off. The next round
# that reads the channel shows every hail since the kept place, once. The scripts beside it are run by sh, so a copy
# that lost their modes works.
# Exit status: 0 when the run showed a hail, 3 when it ended quiet, 2 on a usage error or a refusal.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
usage() {
  echo "watch: $1" >&2
  echo "usage: watch.sh [--bot <address>] [--cap <seconds>] [--blocks] [--from <commit> | --from-head] [seconds between fetches] [minutes to run]" >&2
  exit 2
}
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "watch: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
cd "$root"
[ -f hail.toml ] || { echo "watch: this repository holds no hail.toml, so it is not a channel" >&2; exit 2; }
owner=$(git config hail.owner) || { echo "watch: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }

bot=""; cap=""; blocks=0; every=""; limit=""; options=1; base=""; based=""
while [ $# -gt 0 ]; do
  case "$options:$1" in
    1:--bot) [ $# -ge 2 ] || usage "--bot needs an address"; bot=$2; shift 2; continue ;;
    1:--cap) [ $# -ge 2 ] || usage "--cap needs a number of seconds"; cap=$2; shift 2; continue ;;
    1:--blocks) blocks=1 ;;
    1:--from) [ $# -ge 2 ] || usage "--from needs a commit"; [ -z "$based" ] || usage "give --from or --from-head once"
      based=from; base=$2; shift 2; continue ;;
    1:--from-head) [ -z "$based" ] || usage "give --from or --from-head once"; based=head ;;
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
  sh "$here/addresses.sh" | grep -Fqx -- "$bot" || usage "$bot is not in hail.toml"
fi

if [ "$based" = from ]; then
  [ -n "$(printf '%s' "$base" | tr -d ' \t\r\n')" ] || usage "--from needs a commit of this clone, not an empty value"
  base=$(git rev-parse -q --verify "$base^{commit}" 2>/dev/null) || usage "--from needs a commit of this clone"
fi

# The clone's git folder, where the lock and the state are: tried again after the first wait while git cannot say.
t0=$(date +%s)
until gitdir=$(git rev-parse --absolute-git-dir 2>/dev/null); do
  echo "watch: could not find the clone's git folder at $(date '+%H:%M') (git rev-parse --absolute-git-dir failed); trying again" >&2
  if [ "$limit" -gt 0 ] && [ $(( $(date +%s) - t0 )) -ge $(( limit * 60 )) ]; then
    echo "watch: ended after $limit minute(s), as set. Nothing more is fetched; read what is new at the next catch-up."
    exit 3
  fi
  sleep "$every"
done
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

key=${bot:-$owner}; last=""; wait=$every; quiet=0; others=""
if [ -n "$bot" ]; then cover=bot; else cover=owner-wide; fi
# Takes up the place: from --from or --from-head where given; else the head where no state path exists; else this
# address's own row. Returns 1, with why set, where it cannot read what it needs (it tries again), and hint set too
# where that is its own row's place; 2 where a state path exists but holds no row of its own (its place is
# unknown). The place then stays unset, and nothing is written.
take_place() {
  why=""; rows=""; others=""; present=0
  hint=""
  # The state path is tested once, here; this test and the read's own result decide, and a read that succeeded is used.
  if [ -e "$state" ] || [ -L "$state" ]; then
    present=1
    if [ ! -f "$state" ]; then
      if [ -e "$state" ]; then why="the state file $state is not a regular file"; else why="the state file $state could not be read"; fi
      return 1
    fi
    rows=$(cat "$state" 2>/dev/null) || { why="the state file $state could not be read"; return 1; }
    # The rows reach both filters by a here-document, so each status is the filter's and its input's own.
    others=$(awk -v k="$key" 'NF && $1 != k' <<EOF
$rows
EOF
) || { why="the rows of $state could not be read"; return 1; }
  fi
  if [ "$based" = from ]; then last=$base; return 0; fi
  if [ "$based" = head ] || [ "$present" = 0 ]; then
    last=$(git rev-parse HEAD 2>/dev/null) || { last=""; why="git rev-parse HEAD failed"; return 1; }
    return 0
  fi
  mine=$(awk -v k="$key" '$1 == k { print; exit }' <<EOF
$rows
EOF
) || { why="the rows of $state could not be read"; return 1; }
  [ -n "$mine" ] || return 2
  set -- $mine
  hint=", or stop it and start it again with --from <commit> to show every hail since that commit, or with --from-head to start at the head"
  case "${2:-}" in ''|*[!0-9a-f]*) why="the saved place in $state is not a commit"; return 1 ;; esac
  git cat-file -e "$2^{commit}" 2>/dev/null || { why="git cat-file of the saved place $2 failed"; return 1; }
  hint=""
  last=$2
  case "${3:-x}" in *[!0-9]*|0*) ;; *) case "${4:-x}" in *[!0-9]*) ;; *) wait=$3; quiet=$4 ;; esac ;; esac
}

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

start=$(date +%s); owed_last=""; nl='
'
set -f
while :; do
  if [ "$limit" -gt 0 ] && [ $(( $(date +%s) - start )) -ge $(( limit * 60 )) ]; then
    echo "watch: ended after $limit minute(s), as set. Nothing more is fetched; read what is new at the next catch-up."
    finish
  fi
  if [ -z "$last" ]; then
    taken=0; take_place || taken=$?
    if [ "$taken" = 2 ]; then
      echo "watch: its place is unknown: $state holds no row for $key, so it is left as it is; start again with --from <commit> to show every hail since that commit, or with --from-head to start at the head" >&2
      release; trap - EXIT; exit 2
    fi
    if [ "$taken" != 0 ]; then
      echo "watch: could not take up the saved place at $(date '+%H:%M') ($why); trying again$hint" >&2
      wait=$every; quiet=0
      sleep "$wait"
      continue
    fi
    [ "$wait" -ge "$every" ] || wait=$every
    [ "$wait" -le "$cap" ] || wait=$cap
  fi
  if git pull -q --ff-only 2>/dev/null; then
    came=0; own=0; read_ok=1; round=""; files=""; why=""
    now=$(git rev-parse HEAD 2>/dev/null) || { read_ok=0; why="git rev-parse HEAD failed"; }
    if [ "$read_ok" = 1 ] && [ "$now" != "$last" ]; then
      files=$(git diff --name-only --diff-filter=A "$last" "$now" -- hails 2>/dev/null) || { read_ok=0; files=""; why="git diff of the new commits failed"; }
      for f in $files; do
        case "$f" in hails/*/*/*) continue ;; hails/*/*.txt) ;; *) continue ;; esac
        h=$(git show "$now:$f" 2>/dev/null) || { read_ok=0; why="git show of $f failed"; break; }
        from=$(field "$h" from | cut -d' ' -f1)
        if mine "$from"; then own=1; continue; fi
        to=$(field "$h" to); re=$(field "$h" re)
        for_me "$to" "$re" || continue
        commit=$(git log --format=%H --diff-filter=A -1 "$last..$now" -- "$f" 2>/dev/null) || { read_ok=0; why="git log of $f failed"; break; }
        commit=$(printf '%s' "${commit:-$now}" | cut -c1-8)
        round="${round}HAIL $(field "$h" marker) $(field "$h" id) from $from to $to re $re: $f @ $commit$nl"
        if [ "$blocks" = 1 ]; then
          lines=$(printf '%s\n' "$h" | awk '{ sub(/\r$/, "") } /^(pointer|sources): / { on = 1; next } on && $0 != "end hail/1" { print "  " $0 }')
          [ -z "$lines" ] || round="$round$lines$nl"
        fi
        came=1
      done
    fi
    if [ "$read_ok" = 1 ]; then
      printf '%s' "$round"
      if [ "$came" = 1 ]; then shown=1; fi
      last=$now
      if [ "$came" = 1 ] || [ "$own" = 1 ]; then
        wait=$every; quiet=0
      else
        quiet=$(( quiet + 1 ))
        if [ "$quiet" -ge 2 ]; then wait=$(( wait * 2 )); [ "$wait" -le "$cap" ] || wait=$cap; fi
      fi
      if [ "$blocks" = 1 ]; then
        owed=$(sh "$here/owed.sh")
        if [ "$owed" != "$owed_last" ]; then echo "--- $(date '+%Y-%m-%d %H:%M') owed"; echo "$owed"; owed_last=$owed; fi
      fi
    else
      echo "watch: could not read the channel at $(date '+%H:%M') ($why); trying again" >&2
      wait=$every; quiet=0
    fi
  else
    echo "watch: could not fetch at $(date '+%H:%M') (git pull failed); trying again" >&2
    wait=$every; quiet=0
  fi
  # The new state is staged in a file made new and exclusive in the git folder, then renamed over the state. Where any
  # step fails (a full disk, a rename refused), the state stays as it was, one line says so, and it goes on waiting.
  staged=""
  if staged=$(mktemp "$gitdir/hail-watch.XXXXXX" 2>/dev/null) \
    && { [ -z "$others" ] || printf '%s\n' "$others"; printf '%s %s %s %s %s\n' "$key" "$last" "$wait" "$quiet" "$cover"; } > "$staged" 2>/dev/null \
    && mv -f "$staged" "$state" 2>/dev/null; then
    :
  else
    echo "watch: could not write its state at $(date '+%H:%M'); it keeps the state it had" >&2
    [ -z "$staged" ] || rm -f "$staged"
  fi
  sleep "$wait"
done
