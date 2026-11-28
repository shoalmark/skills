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
grep -q '^edition *= *3 *$' hail.toml 2>/dev/null || { echo "send: this channel's hail.toml is not of hail/1's third edition; its host changes it first (see the open-channel skill, \"A channel from the preview\")" >&2; exit 2; }
owner=$(git config hail.owner) || { echo "send: this clone has no owner; run: git config hail.owner <owner>" >&2; exit 2; }
hail=$("$here/find-hail.sh"); [ -n "$hail" ] || { echo "send: the hail program was not found; install it, or set HAIL_BIN to its full path" >&2; exit 2; }
"$hail" --version >/dev/null 2>&1 || { echo "send: $hail is an earlier build; install hail 0.1.0 or later" >&2; exit 2; }
bot=$1; to=$2; marker=$3; re=$4; shift 4
from="$owner.$bot"
all=$("$here/addresses.sh")
echo "$all" | grep -qx "$from" || { echo "send: $from is not in hail.toml" >&2; exit 1; }
for t in $(echo "$to" | tr ',' ' '); do
  echo "$all" | grep -qx "$t" || { echo "send: $t is not in hail.toml" >&2; exit 1; }
done
rnd=$(LC_ALL=C tr -dc '0-9a-hjkmnp-tv-z' < /dev/urandom | head -c 6)
id="$from-$(date -u '+%Y%m%dT%H%MZ')-$rnd"
mkdir -p "hails/$owner"; f="hails/$owner/$id.txt"
src=$(printf '%s' "${HAIL_SOURCES:-}" | tr ';' '\n' | sed 's/^ *//; s/ *$//' | grep -v '^$' || true)
n=0; [ -z "$src" ] || n=$(printf '%s\n' "$src" | wc -l | tr -d ' ')
set -- "$@"
maps=$(git config --get-all hail.map 2>/dev/null || true)
{
  echo "hail/1"
  echo "from: $from ${HAIL_SESSION:-cli}"
  echo "to: $to"
  echo "id: $id"
  echo "re: $re"
  echo "marker: $marker"
  echo "written-against: $(date '+%Y-%m-%dT%H:%M:%S%z' | sed 's/\([0-9][0-9]\)$/:\1/')"
  echo "sources: $n"
  i=0; printf '%s\n' "$src" | while IFS= read -r s; do [ -n "$s" ] || continue; i=$((i + 1)); echo "#$i $s"; done
  for line in "$@"; do echo "$line"; done
  echo "end hail/1"
} > "$f"
# a source's repository must be one this clone can read: the check opens it
for name in $(printf '%s\n' "$src" | sed 's/[:@].*//' | sort -u); do
  printf '%s\n' "$maps" | grep -q "^$name=" || { echo "send: not filed. This clone does not know where the repository $name is; run: git config --add hail.map $name=<its folder>" >&2; rm -f "$f"; exit 1; }
done
set --; for m in $maps; do set -- "$@" --repository "$m"; done
# the check reads the hail's form, the channel's settings and each source and, by the policy beside this script,
# refuses a hail that holds what looks like a credential or a path into somebody's home folder
if out=$("$hail" check --settings "$root/hail.toml" --policy "$here/policy.toml" "$@" -- "$f" 2>/dev/null) && [ "$out" = pass ]; then :; else
  echo "send: not filed. hail check says:" >&2
  printf '%s\n' "${out:-nothing}" | cut -f3- | sed 's/^/  /' >&2
  rm -f "$f"; exit 1
fi
git add "$f"
git commit -q -m "$id: $marker to $to" -- "$f"
k=0
until git push -q origin HEAD 2>/dev/null; do
  k=$((k + 1)); [ $k -le 4 ] || { echo "send: committed, not pushed; run git pull --rebase and git push" >&2; exit 1; }
  git pull -q --rebase
done
echo "filed: $id"
echo "trust: by the forge's access alone (this channel does not sign)"
