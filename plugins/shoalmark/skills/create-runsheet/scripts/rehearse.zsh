#!/bin/zsh -f
# The rehearsal of a runsheet made from runsheet-skeleton.zsh, on every path, before it is handed over.
#   zsh rehearse.zsh <sheet> <plan>
# Each scenario runs under its own test home: a local bare repository stands in for the forge, reset to the base
# (main at BASE, no other branch or tag); gh-stand-in.zsh stands in for gh, and a sleep that returns at once and is
# recorded with gh's calls in the scenario's calls.txt stands in for sleep; a fresh ed25519 test key is named as the
# person's keys are; and git's global identity is wrong on purpose, so a sheet that used it would be refused. The
# sheet is copied with each line marked "# rehearsal: <seam>" replaced: the answers to its questions come from
# standard input, the forge is the bare repository, the records are a test clone of RECORDS that is not fetched, and
# the allowed signers are the test key. Every seam must be there, once. The kit files that copy itself in the test
# records, with its own sum in SHA256SUMS, by a commit of its own on X, and the sheet runs with that commit: its check
# of its own bytes runs as written. The sheet names its folder and its file there (FILED="...", SHEET="...").
# The stand-in reports as passed the checks the rehearsed copy names in CHECKS=(...), the repository's own names, or
# ci (ubuntu) and ci (macos) where it names none; checks-fail fails the first, checks-missing leaves out the last,
# checks-skipping lists a skipped check first, and checks-late reports none for the first two asks. CHECKS stands
# on one line, as the kit reads it; a check named twice is refused.
# The plan is a zsh file that sets:
#   REPO       owner/name, as the sheet names it
#   BASE       the commit the forge's main starts at
#   SOURCE     a clone that holds BASE
#   RECORDS    a clone of the records that holds X on its main
#   X          the commit that files the sheet
#   KEYNAME    the test key's file name, matching the sheet's KEYGLOB
#   SCENARIOS  ("<name>|<flags>|<answers>:<DONE or STOP>[ <answers>:<DONE or STOP>]..." ...): runs in order under one
#              home; flags are gh-stand-in.zsh's (delete-branch, pr-elsewhere, merge-adds, checks-fail, checks-missing,
#              checks-skipping, checks-late) and the kit's own
#              sheet-not-filed (the records file the copy with one line more, so the sheet that runs is not the
#              filed one), joined by commas
#   REPLACE    optional ("<exact text>" "<its replacement>" ...): more changes to the copy, each found at least once
#   PERSON_NAME optional: the test person's profile name, "Test Person" where it is not set; a name that holds [ or *
#              shows whether the sheet compares identities as fixed strings
# The answers are one character a question (y or n), in the order the run asks them; a run again asks only the
# identity and the questions of the steps not yet done, and its answers count only those.
# REPLACE applies to every scenario of a plan, so a commit or a tag by someone else needs a plan of its own. For the
# example sheet, a commit by git's global identity, which the sheet must refuse before the branch's push:
#   REPLACE=('git "${SIGN[@]}" commit --quiet -S' 'git -c gpg.format=ssh -c "gpg.ssh.program=${SSHKG}" -c "user.signingkey=${KEY}" commit --quiet -S')
#   SCENARIOS=("a commit by git's global identity|-|y:STOP")
# and a tag by it, which the sheet must refuse before the tag's push:
#   REPLACE=('git "${SIGN[@]}" tag -s' 'git -c gpg.format=ssh -c "gpg.ssh.program=${SSHKG}" -c "user.signingkey=${KEY}" tag -s')
#   SCENARIOS=("a tag by git's global identity|-|yyyy:STOP")
# It writes under ${TMPDIR:-/tmp} and prints that folder last; each run's whole output is out-<scenario>--run-<k>.txt
# in the scenario's folder there. It does not stand in for the forge's own enforcement of signatures and rules, or the
# push transport: those the writer reads in the sheet; a release's notes the writer reads back after the person's DONE.
# It prints one line per run and per identity check, ok or FAIL. Its own lines print no identity, since a clone of a
# real repository holds real ones; a run's last line is the sheet's own, and a sheet's STOP for a wrong identity
# names the test identity it expected. Exit 0 when every run ended as planned and every pushed commit and tag
# carries the test identity; 1 otherwise; 2 on a usage error.
set -u
setopt pipefail
(( $# == 2 )) || { print -u2 "usage: zsh rehearse.zsh <sheet> <plan>"; exit 2 }
SHEET=${1:A}; PLAN=${2:A}; HERE=${0:A:h}
REPLACE=(); PERSON_NAME=""
source "$PLAN" || { print -u2 "rehearse: the plan could not be read"; exit 2 }
for v in REPO BASE SOURCE RECORDS X KEYNAME; do [ -n "${(P)v:-}" ] || { print -u2 "rehearse: the plan sets no $v"; exit 2 }; done
(( ${#SCENARIOS} )) || { print -u2 "rehearse: the plan names no scenario"; exit 2 }
GH_ID=4242; GH_LOGIN=testperson; GH_NAME=${PERSON_NAME:-Test Person}
WHO="$GH_NAME <$GH_ID+$GH_LOGIN@users.noreply.github.com>"
R=$(mktemp -d "${TMPDIR:-/tmp}/rehearse.XXXXXX") || exit 2
mkdir -p "$R/bin" && cp "$HERE/gh-stand-in.zsh" "$R/bin/gh" && chmod 755 "$R/bin/gh" || exit 2
print -r -- '#!/bin/sh
echo "sleep $*" >> "$GHR/calls.txt"' > "$R/bin/sleep" && chmod 755 "$R/bin/sleep" || exit 2
SYSPATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
bad=0

copy() { # $1: the scenario's folder; writes the rehearsed copy of the sheet
  python3 -I - "$SHEET" "$1/sheet.zsh" "$1" "$1/records" "$KEYNAME" "${REPLACE[@]}" <<'PY' || return 1
import re, sys
sheet, out, d, records, keyname, *pairs = sys.argv[1:]
text = open(sheet, encoding="utf-8").read()
seams = {
    "ask": lambda line: line.replace('read -q "?', 'read -q -u 0 "?', 1),
    "key-choice": lambda line: line.replace('read "k?', 'read -u 0 "k?', 1),
    "forge": lambda line: 'FORGE="file://' + d + '/forge/"',
    "records-fetch": lambda line: "  :",
    "signers": lambda line: 'signers() { print -r -- "rehearsal@example.invalid $(cat "${MYHOME}/.ssh/' + keyname
                            + '.pub")" > "${T}/allowed_signers"; }',
    "ssh-keygen": lambda line: "SSHKG=$(command -v ssh-keygen)",
    "records": lambda line: 'RECORDS="' + records + '"',
}
names = {}
for key in ("FILED", "SHEET"):
    m = re.search(r'(?m)^' + key + r'="([^"$]+)"', text)
    if not m:
        sys.exit("rehearse: the sheet sets no " + key + '="..."')
    names[key] = m.group(1)
open(d + "/filed-as.txt", "w", encoding="utf-8").write(names["FILED"] + "\n" + names["SHEET"] + "\n")
lines, found = text.split("\n"), {}
for i, line in enumerate(lines):
    m = re.search(r"#\s*rehearsal:\s*([a-z-]+)\s*$", line)
    if m:
        name = m.group(1)
        if name not in seams:
            sys.exit("rehearse: an unknown seam: " + name)
        found[name] = found.get(name, 0) + 1
        lines[i] = seams[name](line)
missing = [name for name in seams if found.get(name) != 1]
if missing:
    sys.exit("rehearse: each seam must be marked once in the sheet; not so: " + ", ".join(missing))
text = "\n".join(lines)
for old, new in zip(pairs[::2], pairs[1::2]):
    if old not in text:
        sys.exit("rehearse: a replacement's text is not in the sheet: " + old[:60])
    text = text.replace(old, new)
open(out, "w", encoding="utf-8").write(text)
PY
}

# The checks the stand-in reports: the rehearsed copy's CHECKS, one a line (none where it sets none).
checks() { # $1: the scenario's folder
  local line
  line=$(grep -m1 -E '^CHECKS=\(' "$1/sheet.zsh") || { : > "$1/checks.txt"; return 0; }
  /bin/zsh -f -c "${line}"$'\nprint -rl -- "${CHECKS[@]}"' > "$1/checks.txt" || return 1
  line=$(sort "$1/checks.txt" | uniq -d | head -1)
  [ -z "${line}" ] || { print -u2 -r -- "rehearse: CHECKS names ${line} twice"; return 1; }
}

# The test records: a clone of RECORDS that shares its objects, with one commit on X that files the rehearsed copy
# and its sum in SHA256SUMS; its origin/main is that commit, which the scenario's runs give the sheet.
records() { # $1: the scenario's folder, $2: its flags
  local D=$1 g="$1/records" filed name sheet=$1/sheet.zsh mode smode blob sums tree c
  filed=$(sed -n 1p "$D/filed-as.txt") && name=$(sed -n 2p "$D/filed-as.txt") || return 1
  git clone -q --bare --shared "$RECORDS" "$g" || return 1
  if [[ ",$2," == *,sheet-not-filed,* ]]; then
    sheet=$D/filed-sheet.zsh
    cp "$D/sheet.zsh" "$sheet" && print -r -- "# filed, not run" >> "$sheet" || return 1
  fi
  mode=$(git --git-dir="$g" ls-tree "$X" -- "$filed/$name") && smode=$(git --git-dir="$g" ls-tree "$X" -- "$filed/SHA256SUMS") || return 1
  mode=${mode%% *}; smode=${smode%% *}
  [ -n "$mode" ] && [ -n "$smode" ] || { print -u2 "rehearse: $filed/$name and its SHA256SUMS are not filed at X"; return 1 }
  git --git-dir="$g" cat-file blob "$X:$filed/SHA256SUMS" > "$D/SHA256SUMS-at-x" || return 1
  awk -v n="$name" -v s="$(shasum -a 256 "$sheet" | cut -d' ' -f1)" '$2 == n { print s "  " n; k++; next } { print }
    END { exit k != 1 }' "$D/SHA256SUMS-at-x" > "$D/SHA256SUMS" || { print -u2 "rehearse: SHA256SUMS at X does not list $name once"; return 1 }
  blob=$(git --git-dir="$g" hash-object -w "$sheet") && sums=$(git --git-dir="$g" hash-object -w "$D/SHA256SUMS") || return 1
  GIT_INDEX_FILE="$D/records-index" git --git-dir="$g" read-tree "$X" || return 1
  GIT_INDEX_FILE="$D/records-index" git --git-dir="$g" update-index --cacheinfo "$mode,$blob,$filed/$name" \
    --cacheinfo "$smode,$sums,$filed/SHA256SUMS" || return 1
  tree=$(GIT_INDEX_FILE="$D/records-index" git --git-dir="$g" write-tree) || return 1
  c=$(GIT_AUTHOR_NAME=rehearsal GIT_AUTHOR_EMAIL=rehearsal@example.invalid GIT_COMMITTER_NAME=rehearsal \
    GIT_COMMITTER_EMAIL=rehearsal@example.invalid git --git-dir="$g" -c commit.gpgsign=false commit-tree "$tree" -p "$X" \
    -m "rehearsal: file the rehearsed copy of $name") || return 1
  git --git-dir="$g" update-ref refs/remotes/origin/main "$c" && print -r -- "$c" > "$D/x.txt"
}

setup() { # $1: the scenario's folder, $2: its flags
  local D=$1 r
  mkdir -p "$D/person/.ssh" "$D/tmp" "$D/forge/${REPO:h}" || return 1
  ssh-keygen -q -t ed25519 -N '' -C rehearsal -f "$D/person/.ssh/$KEYNAME" || return 1
  printf '[user]\n\tname = Wrong Global\n\temail = wrong@example.invalid\n' > "$D/person/.gitconfig"
  git clone -q --bare "$SOURCE" "$D/forge/$REPO.git" || return 1
  git --git-dir="$D/forge/$REPO.git" update-ref refs/heads/main "$BASE" || return 1
  git --git-dir="$D/forge/$REPO.git" symbolic-ref HEAD refs/heads/main
  git --git-dir="$D/forge/$REPO.git" for-each-ref --format='%(refname)' refs/heads refs/tags | while read -r r; do
    [ "$r" = refs/heads/main ] || git --git-dir="$D/forge/$REPO.git" update-ref -d "$r"; done
  copy "$D" && checks "$D" && records "$D" "$2"
}

run() { # $1: the folder, $2: the answers, $3: DONE or STOP, $4: the scenario and run
  local out="$1/out-${4//[^A-Za-z0-9]/-}.txt" rc last
  printf '%s' "$2" | env -i HOME="$1/person" PATH="$R/bin:$SYSPATH" TMPDIR="$1/tmp" GHR="$1" LANG=en_US.UTF-8 \
    GH_ID="$GH_ID" GH_LOGIN="$GH_LOGIN" GH_NAME="$GH_NAME" /bin/zsh -f "$1/sheet.zsh" "$(cat "$1/x.txt")" > "$out" 2>&1
  rc=$?
  last=$(grep -E '^(STOP|DONE)' "$out" | tail -1)
  local as=0
  case "$3" in DONE) [[ "$last" == DONE* ]] && (( rc == 0 )) && as=1;; STOP) [[ "$last" == STOP* ]] && (( rc != 0 )) && as=1;; esac
  if (( as )); then
    print -r -- "ok    $4: exit $rc, ${last}"
  else
    print -r -- "FAIL  $4: exit $rc, expected $3, got: ${last:-$(tail -1 "$out")}"; bad=1
  fi
}

ident() { # $1: the folder, $2: the scenario; every pushed commit beyond the base but the forge's merges, and every tag,
  # each compared as a fixed string
  local g="$1/forge/$REPO.git" c t obj line tagger n=0 wrong=0
  for c in $(git --git-dir="$g" rev-list --all --no-merges "^$BASE"); do
    n=$(( n + 1 ))
    [ "$(git --git-dir="$g" log -1 --format='%an <%ae>|%cn <%ce>' "$c")" = "$WHO|$WHO" ] || wrong=$(( wrong + 1 ))
  done
  for t in $(git --git-dir="$g" for-each-ref --format='%(refname)' refs/tags); do
    n=$(( n + 1 ))
    obj=$(git --git-dir="$g" cat-file -p "$t"); tagger=""
    for line in "${(@f)obj}"; do [ -n "$line" ] || break; [[ "$line" == "tagger "* ]] && tagger=$line; done
    [[ "$tagger" == "tagger $WHO "* ]] || wrong=$(( wrong + 1 ))
  done
  if (( wrong == 0 )); then print -r -- "ok    $2: identity: $n pushed commit(s) and tag(s), each the test identity"
  else print -r -- "FAIL  $2: identity: $wrong of $n pushed commit(s) and tag(s) not the test identity"; bad=1; fi
}

for s in "${SCENARIOS[@]}"; do
  name=${s%%|*}; rest=${s#*|}; flags=${rest%%|*}; runs=${rest#*|}
  D="$R/${name//[^A-Za-z0-9]/-}"
  setup "$D" "$flags" || { print -r -- "FAIL  $name: the scenario could not be set up"; bad=1; continue; }
  for f in ${(s:,:)flags}; do : > "$D/$f"; done
  k=0
  for r in ${(s: :)runs}; do
    k=$(( k + 1 )); run "$D" "${r%%:*}" "${r##*:}" "$name, run $k"
  done
  ident "$D" "$name"
done
print -r -- "rehearsal folder: $R"
exit $bad
