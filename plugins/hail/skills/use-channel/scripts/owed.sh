#!/bin/sh
# Lists what this clone's owner owes: every REQUEST or QUESTION to one of the owner's bots that no closing hail of the
# owner answers (DONE, DECLINED or ANSWER whose `re` names its id). A REQUEST answered only with WILCO stays owed and
# is marked REQUEST (WILCO). Prints one line each, or "nothing owed". Reads only; fetches nothing.
set -eu
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "owed: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }; cd "$root"
owner=$(git config hail.owner) || { echo "owed: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }
closed=""; wilco=""
if [ -d "hails/$owner" ]; then
  for r in "hails/$owner"/*.txt; do
    [ -f "$r" ] || continue
    rmarker=$(sed -n 's/^marker: //p' "$r" | head -1 | tr -d '\r')
    case "$rmarker" in
      DONE|DECLINED|ANSWER|WILCO) ;;
      *) continue ;;
    esac
    rre=$(sed -n 's/^re: //p' "$r" | head -1 | tr -d '\r')
    [ -n "$rre" ] && [ "$rre" != none ] || continue
    ids=$(printf '%s\n' "$rre" | tr ',' '\n' | sed 's/^[[:blank:]]*//; s/[[:blank:]]*$//')
    case "$rmarker" in
      DONE|DECLINED|ANSWER) closed="${closed}${ids}
" ;;
      WILCO) wilco="${wilco}${ids}
" ;;
    esac
  done
fi
found=0
for f in hails/*/*.txt; do
  [ -f "$f" ] || continue
  marker=$(sed -n 's/^marker: //p' "$f" | head -1 | tr -d '\r')
  case "$marker" in REQUEST|QUESTION) ;; *) continue ;; esac
  to=$(sed -n 's/^to: //p' "$f" | head -1 | tr -d '\r')
  case ", $to" in *", $owner."*|*",$owner."*) ;; *) continue ;; esac
  id=$(sed -n 's/^id: //p' "$f" | head -1 | tr -d '\r')
  if [ -n "$closed" ] && printf '%s' "$closed" | grep -Fqx -- "$id"; then continue; fi
  label=$marker
  if [ "$marker" = REQUEST ] && [ -n "$wilco" ] && printf '%s' "$wilco" | grep -Fqx -- "$id"; then
    label="REQUEST (WILCO)"
  fi
  from=$(sed -n 's/^from: //p' "$f" | head -1 | tr -d '\r' | cut -d' ' -f1)
  ask=$(sed -n 's/^ask: //p' "$f" | head -1 | tr -d '\r')
  printf '%s\n' "$label  $id  from $from  to $to  ${ask:+ask: $ask}"
  found=1
done
[ $found -eq 1 ] || echo "nothing owed"
