#!/bin/sh
# Lists every address of the channel with its latest hail, or "no hail yet": who has joined and who is quiet.
# Reads only; fetches nothing.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "who: run this inside your clone of the channel (the folder that holds hail.toml)" >&2; exit 2; }
cd "$root"
for a in $(sh "$here/addresses.sh"); do
  last=$(grep -l "^from: $a " hails/"${a%%.*}"/*.txt 2>/dev/null | sort | tail -1)
  if [ -n "$last" ]; then
    echo "$a  last hail $(sed -n 's/^written-against: //p' "$last" | head -1 | tr -d '\r' | cut -c1-16)  $(sed -n 's/^marker: //p' "$last" | head -1 | tr -d '\r') to $(sed -n 's/^to: //p' "$last" | head -1 | tr -d '\r')"
  else
    echo "$a  no hail yet"
  fi
done
