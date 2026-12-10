#!/bin/sh
# Lists every hail addressed to a bot of this clone's owner that this clone has not shown before, whatever its marker,
# then remembers them (in .git/hail-seen, which is never committed). Prints one block each, or nothing.
#   new.sh           show and remember
#   new.sh --peek    show, do not remember
# Reads only; fetches nothing.
set -eu
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "new: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
cd "$root"
owner=$(git config hail.owner) || { echo "new: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }
seen="$(git rev-parse --git-dir)/hail-seen"; [ -f "$seen" ] || : > "$seen"
for f in hails/*/*.txt; do
  [ -f "$f" ] || continue
  case "$f" in "hails/$owner/"*) continue ;; esac
  to=$(sed -n 's/^to: //p' "$f" | head -1 | tr -d '\r')
  case ", $to" in *", $owner."*|*",$owner."*) ;; *) continue ;; esac
  id=$(sed -n 's/^id: //p' "$f" | head -1 | tr -d '\r')
  grep -Fqx -- "$id" "$seen" && continue
  marker=$(sed -n 's/^marker: //p' "$f" | head -1 | tr -d '\r')
  from=$(sed -n 's/^from: //p' "$f" | head -1 | tr -d '\r' | cut -d' ' -f1)
  re=$(sed -n 's/^re: //p' "$f" | head -1 | tr -d '\r')
  echo "$marker from $from to $to"
  [ "$re" = none ] || echo "  answers: $re"
  awk '{ sub(/\r$/, "") } /^(pointer|sources): / { on = 1; next } on && $0 != "end hail/1" { print "  " $0 }' "$f"
  echo "  file: $f"
  [ "${1:-}" = "--peek" ] || echo "$id" >> "$seen"
done
