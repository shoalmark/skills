#!/bin/sh
# Prints the path of the hail program, or nothing: HAIL_BIN where it is set, then the PATH, then the places the
# installers put it for one user.
if [ -n "${HAIL_BIN:-}" ]; then [ -x "$HAIL_BIN" ] && printf '%s\n' "$HAIL_BIN"; exit 0; fi
p=$(command -v hail 2>/dev/null) && { printf '%s\n' "$p"; exit 0; }
own=$(cd 2>/dev/null && pwd) || own=/nonexistent
for c in "$own/.local/bin/hail" /usr/local/bin/hail "${LOCALAPPDATA:-/nonexistent}/Programs/hail/hail.exe" "${LOCALAPPDATA:-/nonexistent}/hail/bin/hail.exe"; do
  [ -x "$c" ] && { printf '%s\n' "$c"; exit 0; }
done
exit 0
