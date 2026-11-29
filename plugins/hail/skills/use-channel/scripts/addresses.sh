#!/bin/sh
# Prints every address of the channel, one per line: <owner>.<bot>, read from hail.toml at the repository's root.
# hail.toml's form is line by line: a line [owners.<owner>], then one line bots = ["a", "b"].
set -eu
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "addresses: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
awk '
  { sub(/\r$/, "") }
  /^\[owners\.[a-z0-9-]+\]$/ { o = substr($0, 9, length($0) - 9); next }
  /^\[/                      { o = "" }
  o != "" && /^bots *= *\[.*\]$/ {
    s = $0; sub(/^[^\[]*\[/, "", s); sub(/\].*$/, "", s); gsub(/[" ]/, "", s)
    n = split(s, a, ","); for (i = 1; i <= n; i++) if (a[i] != "") print o "." a[i]
  }' "$root/hail.toml"
