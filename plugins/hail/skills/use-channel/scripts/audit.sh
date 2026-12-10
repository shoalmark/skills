#!/bin/sh
# Audits the channel's default branch against GitHub's own push log, which names the account of every push, forced
# pushes and deletions included, and which no writer of the channel can edit. The accounts it trusts live in this
# clone's git config, never in the channel's files:
#   git config hail.host <the host's owner name>
#   git config --add hail.account "<owner> <GitHub login>"      (one line for each account of each owner)
#   git config hail.github <owner>/<repository>                 (only where origin is no github.com address)
# For each push it reports a forced push or a deletion, a hail in a folder whose owner the pusher is not, a file of the
# channel changed by someone other than the host, and a push whose channel check did not run or did not pass.
#   audit.sh    exit 0: no finding; 1: findings; 2: the audit could not run
# Reads only; fetches the clone's origin. Needs gh, signed in to GitHub with access to the channel.
set -u
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "audit: run this inside your clone of the channel (the folder that holds hail.toml)"; exit 2; }
cd "$root"
host=$(git config hail.host) || { echo "audit: this clone names no host; run: git config hail.host <the host's owner name>"; exit 2; }
accounts=$(git config --get-all hail.account | tr '[:upper:]' '[:lower:]' | tr -s ' ')
[ -n "$accounts" ] || { echo "audit: this clone trusts no account; for each, run: git config --add hail.account \"<owner> <GitHub login>\""; exit 2; }
slug=$(git config hail.github) \
  || slug=$(git remote get-url origin 2>/dev/null | sed -nE 's#^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+/[^/]+)$#\2#p' | sed 's/\.git$//')
[ -n "$slug" ] || { echo "audit: origin is no github.com address; where the channel is on GitHub, run: git config hail.github <owner>/<repository>"; exit 2; }
command -v gh >/dev/null 2>&1 || { echo "audit: gh, GitHub's command-line tool, is not on PATH"; exit 2; }
branch=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##'); branch=${branch:-main}
git fetch -q origin 2>/dev/null || { echo "audit: git fetch from origin failed"; exit 2; }
tab=$(printf '\t')
log=$(gh api --paginate "repos/$slug/activity?ref=refs/heads/$branch&per_page=100" \
      --jq '.[] | [.timestamp, .activity_type, (.actor.login // "" | ascii_downcase), .before, .after] | @tsv' 2>&1) \
  || { echo "audit: GitHub's push log could not be read: $(printf '%s' "$log" | head -1)"; exit 2; }
runs=$(gh api --paginate "repos/$slug/actions/workflows/channel-check.yml/runs?branch=$branch&per_page=100" \
       --jq '.workflow_runs[] | [.head_sha, (.conclusion // "running")] | @tsv' 2>&1) \
  || { echo "audit: the channel check's runs could not be read: $(printf '%s' "$runs" | head -1)"; exit 2; }
report=$(printf '%s\n' "$log" | sort | while IFS="$tab" read -r at kind actor before after; do
  [ -n "$at" ] || continue
  where="$at $kind by $actor ${before%"${before#???????}"}..${after%"${after#???????}"}"
  case "$kind" in (force_push|branch_deletion) echo "FINDING $where: $(printf '%s' "$kind" | tr '_' ' ')" ;; esac
  case "$kind" in (branch_deletion|branch_creation) continue ;; esac
  run=$(printf '%s\n' "$runs" | awk -F "$tab" -v sha="$after" '$1 == sha { print $2; exit }')
  case "$run" in
    (success) ;;
    (running) echo "note $where: channel check still running" ;;
    ("") echo "FINDING $where: channel check never ran" ;;
    (*) echo "FINDING $where: channel check $run" ;;
  esac
  paths=$(git diff --name-only --no-renames "$before" "$after" 2>/dev/null) \
    || { echo "FINDING $where: its commits are not in this clone; the history was rewritten"; continue; }
  printf '%s\n' "$paths" | while IFS= read -r path; do
    [ -n "$path" ] || continue
    case "$path" in (hails/*/*) owner=$(printf '%s' "$path" | cut -d/ -f2) ;; (*) owner=$host ;; esac
    printf '%s\n' "$accounts" | grep -Fqx -- "$owner $actor" || echo "FINDING $where: $path belongs to $owner, pushed by $actor"
  done
done)
findings=$(printf '%s\n' "$report" | grep -c '^FINDING')
echo "$(printf '%s\n' "$log" | grep -c .) push log entries, $(printf '%s\n' "$runs" | grep -c .) checked commits, $findings findings"
[ -z "$report" ] || printf '%s\n' "$report" | sed 's/^/  /'
[ "$findings" = 0 ]
