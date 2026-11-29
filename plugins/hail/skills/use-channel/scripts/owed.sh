#!/bin/sh
# Lists what this clone's owner owes: every REQUEST or QUESTION to one of the owner's bots that no hail of the
# owner answers (a hail whose `re` names it). Prints one line each, or "nothing owed". Reads only; fetches nothing.
set -eu
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "owed: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }; cd "$root"
owner=$(git config hail.owner) || { echo "owed: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }
found=0
for f in hails/*/*.txt; do
  [ -f "$f" ] || continue
  marker=$(sed -n 's/^marker: //p' "$f" | head -1 | tr -d '\r')
  case "$marker" in REQUEST|QUESTION) ;; *) continue ;; esac
  to=$(sed -n 's/^to: //p' "$f" | head -1 | tr -d '\r')
  case ", $to" in *", $owner."*|*",$owner."*) ;; *) continue ;; esac
  id=$(sed -n 's/^id: //p' "$f" | head -1 | tr -d '\r')
  if [ -d "hails/$owner" ] && grep -l "^re: .*$id" "hails/$owner"/*.txt >/dev/null 2>&1; then continue; fi
  from=$(sed -n 's/^from: //p' "$f" | head -1 | tr -d '\r' | cut -d' ' -f1)
  ask=$(sed -n 's/^ask: //p' "$f" | head -1 | tr -d '\r')
  echo "$marker  $id  from $from  to $to  ${ask:+ask: $ask}"
  found=1
done
[ $found -eq 1 ] || echo "nothing owed"
