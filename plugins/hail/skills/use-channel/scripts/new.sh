#!/bin/sh
# Lists every hail addressed to a bot of this clone's owner that this clone has not shown before, whatever its marker,
# then remembers them (in .git/hail-seen, which is never committed). Prints one block each, or nothing.
#   new.sh           show and remember
#   new.sh --peek    show, do not remember
# Reads only; fetches nothing. A hail it cannot read is not remembered: it says so on stderr and shows it next time.
set -eu
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "new: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
cd "$root"
owner=$(git config hail.owner) || { echo "new: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }
seen="$(git rev-parse --git-dir)/hail-seen"; [ -f "$seen" ] || : > "$seen"
for f in hails/*/*.txt; do
  [ -f "$f" ] || continue
  case "$f" in "hails/$owner/"*) continue ;; esac
  h=$(cat -- "$f" 2>/dev/null) || { echo "new: could not read $f; it is not remembered, and shows next time" >&2; continue; }
  to=$(printf '%s\n' "$h" | sed -n 's/^to: //p' | head -1 | tr -d '\r')
  case ", $to" in *", $owner."*|*",$owner."*) ;; *) continue ;; esac
  id=$(printf '%s\n' "$h" | sed -n 's/^id: //p' | head -1 | tr -d '\r')
  grep -Fqx -- "$id" "$seen" && continue
  marker=$(printf '%s\n' "$h" | sed -n 's/^marker: //p' | head -1 | tr -d '\r')
  from=$(printf '%s\n' "$h" | sed -n 's/^from: //p' | head -1 | tr -d '\r' | cut -d' ' -f1)
  re=$(printf '%s\n' "$h" | sed -n 's/^re: //p' | head -1 | tr -d '\r')
  echo "$marker from $from to $to"
  [ "$re" = none ] || echo "  answers: $re"
  printf '%s\n' "$h" | awk '{ sub(/\r$/, "") } /^(pointer|sources): / { on = 1; next } on && $0 != "end hail/1" { print "  " $0 }'
  echo "  file: $f"
  [ "${1:-}" = "--peek" ] || echo "$id" >> "$seen"
done
