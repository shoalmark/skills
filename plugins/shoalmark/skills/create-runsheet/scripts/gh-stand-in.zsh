#!/bin/zsh -f
# A stand-in for gh in a rehearsal: answers what a runsheet asks of the forge from a local bare repository.
# GHR is the rehearsal's folder: GHR/forge/<owner>/<name>.git is the forge's repository, GHR/state keeps the pull
# requests and the releases, GHR/calls.txt every call. The person's login: GH_ID, GH_LOGIN, GH_NAME.
# Flags, as files in GHR: delete-branch deletes a pull request's head branch at its merge; pr-elsewhere finds an open
# pull request from the head into another base (release) already there; merge-adds makes the merge commit hold a file
# the change does not; checks-late answers "no checks reported", ending 1 as gh does, the first two times it is
# asked; checks-skipping lists a skipped check before the others. The checks
# are GHR/checks.txt's names, one a line (ci (ubuntu) and ci (macos) where it names none), each a line of name and
# bucket with --json, else gh's five fields; checks-fail fails the first, checks-missing leaves out the last.
set -u
S="$GHR/state"; mkdir -p "$S/pr" "$S/release" "$GHR/tmp"
print -r -- "gh $*" >> "$GHR/calls.txt"
args=("$@"); repo=""
opt() { # $1: a flag; prints the value after it
  local i
  for (( i = 1; i < ${#args}; i++ )); do [ "${args[$i]}" = "$1" ] && { print -r -- "${args[$((i + 1))]}"; return 0; }; done
  return 1
}
repo=$(opt --repo || true)
forge() { print -r -- "$GHR/forge/$repo.git"; }
case "$1 ${2:-}" in
"api user")
  case "$*" in *.id*) print -r -- "${GH_ID:-4242}";; *.login*) print -r -- "${GH_LOGIN:-testperson}";;
    *.name*) print -r -- "${GH_NAME-Test Person}";; *) print -u2 "gh stand-in: api user with no --jq"; exit 9;; esac ;;
"pr list")
  head=$(opt --head); base=$(opt --base || true); n=""
  [ ! -e "$GHR/pr-elsewhere" ] || [ -e "$S/pr/1" ] || printf '%s\nopen\nrelease\n' "$head" > "$S/pr/1"
  for f in "$S"/pr/*(N); do
    [ "$(sed -n 1p "$f")" = "$head" ] && [ "$(sed -n 2p "$f")" = open ] && { [ -z "$base" ] || [ "$(sed -n 3p "$f")" = "$base" ]; } && n=${f:t}
  done
  print -r -- "$n" ;;
"pr create")
  head=$(opt --head); n=$(( $(ls "$S/pr" | wc -l) + 1 ))
  printf '%s\nopen\n%s\n' "$head" "$(opt --base || print main)" > "$S/pr/$n"; print -r -- "https://github.com/$repo/pull/$n" ;;
"pr checks")
  if [ -e "$GHR/checks-late" ]; then
    asked=$(( $(cat "$S/checks-asked" 2>/dev/null || print 0) + 1 )); print "$asked" > "$S/checks-asked"
    (( asked > 2 )) || { print "no checks reported"; exit 1; }
  fi
  names=("${(@f)$(cat "$GHR/checks.txt" 2>/dev/null)}"); [ -n "${names[1]:-}" ] || names=("ci (ubuntu)" "ci (macos)")
  if [ -e "$GHR/checks-missing" ]; then
    names=("${(@)names[1,-2]}")
    [ -n "${names[1]:-}" ] || names=("other check")
  fi
  bad=0
  if [ -e "$GHR/checks-skipping" ]; then
    if opt --json >/dev/null; then printf 'a skipped check\tskipping\n'; else printf 'a skipped check\tskipping\t0\t\t\n'; fi
  fi
  for (( i = 1; i <= ${#names}; i++ )); do
    b=pass; [ -e "$GHR/checks-fail" ] && (( i == 1 )) && { b=fail; bad=1; }
    if opt --json >/dev/null; then printf '%s\t%s\n' "${names[$i]}" "$b"; else printf '%s\t%s\t0\t\t\n' "${names[$i]}" "$b"; fi
  done
  exit $bad ;;
"pr view")
  head=$(sed -n 1p "$S/pr/$3") || exit 1
  git --git-dir="$(forge)" rev-parse "refs/heads/$head" ;;
"pr merge")
  head=$(sed -n 1p "$S/pr/$3") || exit 1; want=$(opt --match-head-commit || true)
  [ -z "$want" ] || [ "$(git --git-dir="$(forge)" rev-parse "refs/heads/$head")" = "$want" ] || { print -u2 "head moved"; exit 1; }
  d=$(mktemp -d "$GHR/tmp/merge.XXXXXX") || exit 1
  nc=(); [ -e "$GHR/merge-adds" ] && nc=(--no-commit)
  git clone -q "$(forge)" "$d/c" && git -C "$d/c" -c user.name=forge -c user.email=forge@example.invalid -c commit.gpgsign=false \
    merge -q --no-ff "${nc[@]}" -m "Merge pull request #$3" "origin/$head" >/dev/null 2>&1 || exit 1
  if (( ${#nc} )); then
    print -r -- "added at the merge" > "$d/c/ADDED.md" && git -C "$d/c" add ADDED.md \
      && git -C "$d/c" -c user.name=forge -c user.email=forge@example.invalid -c commit.gpgsign=false commit -q --no-edit || exit 1
  fi
  git -C "$d/c" push -q origin main || exit 1
  printf '%s\nmerged\n' "$head" > "$S/pr/$3"
  [ -e "$GHR/delete-branch" ] && git --git-dir="$(forge)" update-ref -d "refs/heads/$head"; true ;;
"release view")
  [ -d "$S/release/$3" ] ;;
"release create")
  tag=$3; mkdir -p "$S/release/$tag"
  for (( i = 4; i <= ${#args}; i++ )); do
    case "${args[$i]}" in --repo|--title|--notes-file|--notes|--target) (( i++ ));; -*) ;; *) cp "${args[$i]}" "$S/release/$tag/" || exit 1;; esac
  done ;;
"release download")
  dir=$(opt --dir); pattern=$(opt --pattern)
  cp "$S/release/$3"/${~pattern} "$dir/" ;;
*)
  print -u2 "gh stand-in: not known: $*"; exit 9 ;;
esac
