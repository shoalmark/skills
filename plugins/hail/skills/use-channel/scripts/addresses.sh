#!/bin/sh
# Prints every address of the channel, one per line: <owner>.<bot>, read from hail.toml at the repository's root.
# Uses Python's tomllib when Python 3.11+ is available; falls back to line-by-line awk otherwise.
set -eu
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "addresses: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
for py in python3 python3.13 python3.12 python3.11; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -I -c 'import tomllib' 2>/dev/null; then
    "$py" -I -c '
import re, sys, tomllib
with open(sys.argv[1], "rb") as fh:
    data = tomllib.load(fh)
name = re.compile(r"[a-z0-9-]+")
owners = data.get("owners", {})
if isinstance(owners, dict):
    for owner, table in owners.items():
        if name.fullmatch(owner) and isinstance(table, dict):
            bots = table.get("bots", [])
            if isinstance(bots, list):
                for bot in bots:
                    if isinstance(bot, str) and name.fullmatch(bot):
                        print(f"{owner}.{bot}")
' "$root/hail.toml"
    exit 0
  fi
done
awk '
  { sub(/\r$/, ""); sub(/[[:blank:]]*#.*$/, ""); sub(/[[:blank:]]+$/, "") }
  /^\[owners\.[a-z0-9-]+\]$/ { o = substr($0, 9, length($0) - 9); next }
  /^\[/                      { o = "" }
  o != "" && /^bots *= *\[.*\]$/ {
    s = $0; sub(/^[^\[]*\[/, "", s); sub(/\].*$/, "", s); gsub(/["'\'' ]/, "", s)
    n = split(s, a, ","); for (i = 1; i <= n; i++) if (a[i] != "") print o "." a[i]
  }' "$root/hail.toml"
