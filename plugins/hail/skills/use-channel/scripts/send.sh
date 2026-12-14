#!/bin/sh
# Files one hail in the channel: writes it, checks it with `hail check`, commits it alone and pushes it.
#   send.sh <from-bot> <to> <MARKER> <re|none> <body line>... ["ask: <the ask>"]
# <from-bot> is a bot of this clone's owner (git config hail.owner). <to> is one address, or several joined by ", ".
# Sources, where the hail points at work: HAIL_SOURCES="<source>; <source>", cited in the body as #1, #2, ...
#   <source> is name@commit | name:path@commit | name:path@commit:10-48 | name:path@commit:10-48 label
#            | name@from..to | name:path@from..to, where name is a repository listed in hail.toml and this clone
#   knows its folder: git config --add hail.map <name>=<folder>
# Nothing is committed where the check does not print pass.
set -eu
[ $# -ge 5 ] || { echo "usage: send.sh <from-bot> <to> <MARKER> <re|none> <body line>... [\"ask: ...\"]" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "send: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }; cd "$root"
tr -d '\r' < hail.toml 2>/dev/null | grep -Eq '^edition[[:blank:]]*=[[:blank:]]*3([[:blank:]]*(#.*)?)?$' || { echo "send: this channel's hail.toml is not of hail/1's third edition; its host changes it first (see the open-channel skill, \"A channel from the preview\")" >&2; exit 2; }
owner=$(git config hail.owner) || { echo "send: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }
hail=$(sh "$here/find-hail.sh"); [ -n "$hail" ] || { echo "send: the hail program was not found; install it, or set HAIL_BIN to its full path" >&2; exit 2; }
"$hail" --version >/dev/null 2>&1 || { echo "send: $hail is an earlier build; install hail 0.1.0 or later" >&2; exit 2; }
bot=$1; to=$2; marker=$3; re=$4; shift 4
from="$owner.$bot"
all=$(sh "$here/addresses.sh")
printf '%s\n' "$all" | grep -Fqx -- "$from" || { echo "send: $from is not in hail.toml" >&2; exit 1; }
if [ -z "$to" ]; then
  echo "send: to is empty" >&2; exit 1
elif printf '%s' "$to" | grep -Eq '(^[[:blank:]]*,|,[[:blank:]]*$|,[[:blank:]]*,)'; then
  echo "send: to has an empty entry" >&2; exit 1
fi
to_seen=0
set -f
for t in $(printf '%s' "$to" | tr ',' ' '); do
  to_seen=1
  printf '%s\n' "$all" | grep -Fqx -- "$t" || { set +f; echo "send: $t is not in hail.toml" >&2; exit 1; }
done
set +f
[ "$to_seen" = 1 ] || { echo "send: to has no address" >&2; exit 1; }
rnd=$(LC_ALL=C tr -dc '0-9a-hjkmnp-tv-z' < /dev/urandom | head -c 6)
id="$from-$(date -u '+%Y%m%dT%H%MZ')-$rnd"
mkdir -p "hails/$owner"; f="hails/$owner/$id.txt"
src=$(printf '%s' "${HAIL_SOURCES:-}" | tr ';' '\n' | sed 's/^ *//; s/ *$//' | grep -v '^$' || true)
n=0; [ -z "$src" ] || n=$(printf '%s\n' "$src" | wc -l | tr -d ' ')
set -- "$@"
maps=$(git config --get-all hail.map 2>/dev/null || true)
{
  printf '%s\n' "hail/1"
  printf '%s\n' "from: $from ${HAIL_SESSION:-cli}"
  printf '%s\n' "to: $to"
  printf '%s\n' "id: $id"
  printf '%s\n' "re: $re"
  printf '%s\n' "marker: $marker"
  printf '%s\n' "written-against: $(date '+%Y-%m-%dT%H:%M:%S%z' | sed 's/\([0-9][0-9]\)$/:\1/')"
  printf '%s\n' "sources: $n"
  i=0; printf '%s\n' "$src" | while IFS= read -r s; do [ -n "$s" ] || continue; i=$((i + 1)); printf '#%d %s\n' "$i" "$s"; done
  for line in "$@"; do printf '%s\n' "$line"; done
  printf '%s\n' "end hail/1"
} > "$f"
# a source's repository must be one this clone can read: the check opens it
for name in $(printf '%s\n' "$src" | sed 's/[:@].*//' | sort -u); do
  printf '%s\n' "$maps" | cut -d= -f1 | grep -Fqx -- "$name" || { echo "send: not filed. This clone does not know where the repository $name is; run: git config --add hail.map $name=<its folder>" >&2; rm -f "$f"; exit 1; }
done
set --
if [ -n "$maps" ]; then
  old_ifs=$IFS
  IFS='
'
  set -f
  for m in $maps; do
    [ -n "$m" ] || continue
    set -- "$@" --repository "$m"
  done
  set +f
  IFS=$old_ifs
fi
# pass this user's own home path into a temporary policy copy so non-standard home directories are also caught
policy="$here/policy.toml"
policy_tmp=""
own=$(cd 2>/dev/null && pwd || true)
if [ -n "$own" ]; then
  own_w=""
  if command -v cygpath >/dev/null 2>&1; then
    own_w=$(cygpath -w "$own" 2>/dev/null || true)
    [ "$own_w" != "$own" ] || own_w=""
  fi
  policy_tmp=$(mktemp "${TMPDIR:-/tmp}/hail-policy.XXXXXX")
  trap 'rm -f "$policy_tmp"' EXIT HUP INT TERM
  HAIL_OWN="$own" HAIL_OWN_W="$own_w" awk '
    function q(s,   i, c, out) {
      out = ""
      for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1)
        if (c == "\\") out = out "\\\\"
        else if (c == "\"") out = out "\\\""
        else out = out c
      }
      return "\"" out "\""
    }
    /^home = \[\]$/ {
      line = q(ENVIRON["HAIL_OWN"])
      if (ENVIRON["HAIL_OWN_W"] != "") line = line ", " q(ENVIRON["HAIL_OWN_W"])
      print "home = [" line "]"
      next
    }
    { print }
  ' "$policy" > "$policy_tmp"
  policy=$policy_tmp
fi
# the check reads the hail's form, the channel's settings and each source and, by the policy beside this script,
# refuses a hail that holds what looks like a credential or a path into somebody's home folder
if out=$("$hail" check --settings "$root/hail.toml" --policy "$policy" "$@" -- "$f" 2>/dev/null) && [ "$out" = pass ]; then :; else
  echo "send: not filed. hail check says:" >&2
  printf '%s\n' "${out:-nothing}" | cut -f3- | sed 's/^/  /' >&2
  rm -f "$f"; exit 1
fi
git add "$f"
git commit -q -m "$id: $marker to $to" -- "$f"
k=0
until push_err=$(git push -q origin HEAD 2>&1); do
  case "$push_err" in
    *"fetch first"*|*"non-fast-forward"*)
      k=$((k + 1))
      [ $k -le 4 ] || { printf '%s\n' "$push_err" >&2; echo "send: committed, not pushed; run git pull --rebase and git push" >&2; exit 1; }
      git pull -q --rebase ;;
    *)
      printf '%s\n' "$push_err" >&2
      echo "send: committed, not pushed (see git push error above)" >&2
      exit 1 ;;
  esac
done
echo "filed: $id"
echo "trust: by the forge's access alone (this channel does not sign)"
