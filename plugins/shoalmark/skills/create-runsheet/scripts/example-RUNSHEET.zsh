#!/bin/zsh -f
# An example sheet made from runsheet-skeleton.zsh, rehearsed by the skill's tests.
# RUNSHEET, for the maintainer: land a filed change as your signed commit through a pull request, then tag and release it.
# By your word in the records, beside this sheet (the person's word that allows these acts, and where it is filed).
# Before you run it: your signing key must be on your forge account as a signing key, since the rules require
# signed commits.
# This sheet:
#   1. checks itself and every file it reads by their sums, from the commit that files them;
#   2. takes your signing key, and your identity from your forge login, shown before use;
#   3. makes your signed commit with exactly the change's tree on the base, on its branch, and pushes it;
#   4. opens the pull request, waits for its checks, merges it on your yes (a merge commit);
#   5. tags the merge commit, signed, and pushes the tag;
#   6. publishes the release with an archive of the tag.
# It asks before each step that touches the forge, and stops before any push whose author, committer or tagger is not
# the identity shown. It can be run again with the same argument after any STOP: it finds what the forge already
# holds, checks that it is this sheet's own, and carries on from there.
# Written by the example in create-runsheet's scripts, filed in the records repository with every file it reads.
# Usage, as one line: git -C <records> pull -q --ff-only && zsh <records>/runsheets/example/RUNSHEET-example.zsh <the
# commit that files this folder>

# ==== common: from runsheet-skeleton.zsh ====
SELF=${0:A}
# The line above is this sheet's own path, taken at the top level: inside a function zsh gives the function's
# name instead. The lint allows it here, as the first line after this marker, and nowhere else.
set -u
setopt pipefail extendedglob   # under extendedglob a bare caret is a glob: quote every one
AGAIN="run this sheet again with the same argument to carry on"
stop() { print -u2 "STOP: $*"; exit 1 }
ask() { read -q "?   $1 [y/N] " || { print; stop "$2"; }; print }   # rehearsal: ask
MYHOME=$(cd && pwd) || stop "no home folder; nothing was done; tell the writer"
FORGE="https://github.com/"   # rehearsal: forge

# The commit that files this folder, and every file read from it, checked by its sum, this sheet's own bytes too.
inputs() {
  [[ "${X}" =~ '^[0-9a-f]{40}$' ]] || stop "give the commit that files this folder (40 hex digits), as the writer named it; nothing was done"
  git -C "${RECORDS}" fetch -q origin || stop "the records repository could not be fetched; nothing was done; ${AGAIN}"   # rehearsal: records-fetch
  git -C "${RECORDS}" merge-base --is-ancestor "${X}" origin/main || stop "${X} is not on the records' main; nothing was done; give the commit the writer named"
  git -C "${RECORDS}" cat-file -e "${X}:${FILED}/SHA256SUMS" 2>/dev/null || stop "${FILED} is not filed at ${X}; nothing was done; give the commit the writer named"
  T=$(mktemp -d "${TMPDIR:-/tmp}/runsheet.XXXXXX") || stop "no temporary folder; nothing was done; ${AGAIN}"
  git -C "${RECORDS}" archive "${X}" "${FILED}" | tar -x -C "${T}" || stop "the filed folder could not be read; nothing was done; tell the writer"
  IN="${T}/${FILED}"
  (cd "${IN}" && shasum -a 256 -c SHA256SUMS --quiet) || stop "a filed file does not match its sum; nothing was done; tell the writer"
  local f
  for f in "${IN}"/**/*(.ND); do   # every file of the folder but SHA256SUMS is in it, by its sum
    f=${f#"${IN}/"}
    [ "${f}" = SHA256SUMS ] || awk -v n="${f}" '$2 == n { k = 1 } END { exit !k }' "${IN}/SHA256SUMS" \
      || stop "${f} is filed but not in SHA256SUMS; nothing was done; tell the writer"
  done
  [ "$(shasum -a 256 "${SELF}" | cut -d' ' -f1)" = "$(awk -v n="${SHEET}" '$2 == n { print $1 }' "${IN}/SHA256SUMS")" ] || stop "this sheet is not the one filed at ${X}; nothing was done; pull your records clone and run the sheet filed there"
  command -v gh >/dev/null || stop "gh is not installed; nothing was done; install gh, then ${AGAIN}"
}

# Your signing key: one of KEYGLOB's keys in your .ssh folder, chosen where there are several.
key() {
  local -a keys
  local k
  keys=( "${MYHOME}"/.ssh/${~KEYGLOB}~*.pub(N) )
  (( ${#keys} )) || stop "no key in your .ssh folder matches ${KEYGLOB}; nothing was done; tell the writer which key you sign with"
  if (( ${#keys} == 1 )); then KEY=${keys[1]}; else
    for k in {1..${#keys}}; do print "   ${k}) ${keys[$k]:t}"; done
    read "k?   Sign with which key? [1-${#keys}] "   # rehearsal: key-choice
    [[ "${k}" =~ '^[0-9]+$' ]] && (( k >= 1 && k <= ${#keys} )) || stop "no such key; nothing was done; ${AGAIN}"
    KEY=${keys[$k]}
  fi
}

# Your identity, from your forge login: your profile name (or login) and your account's noreply address. git's global
# identity is never used.
identity() {
  local gid glogin gname
  gid=$(gh api user --jq .id) && glogin=$(gh api user --jq .login) && gname=$(gh api user --jq '.name // ""') \
    || stop "your gh login could not be read (gh auth status); nothing was done; log in with gh auth login, then ${AGAIN}"
  [[ "${gid}" =~ '^[0-9]+$' ]] && [ -n "${glogin}" ] || stop "your gh login gave no id or login; nothing was done; tell the writer"
  NAME=${gname:-${glogin}}; MAIL="${gid}+${glogin}@users.noreply.github.com"; WHO="${NAME} <${MAIL}>"
  print "   key ${KEY:t}"
  print "   your commits and tags will carry: ${WHO}"
  ask "Is that the identity to publish?" "nothing was done; to publish as another account, log in to gh as that account (gh auth login), then ${AGAIN}"
  SIGN=(-c "user.name=${NAME}" -c "user.email=${MAIL}" -c gpg.format=ssh -c "gpg.ssh.program=${SSHKG}" -c "user.signingkey=${KEY}")
  signers_readable
  signers
  VER=(-c "gpg.ssh.allowedSignersFile=${T}/allowed_signers" -c "gpg.ssh.program=${SSHKG}")
}
# The allowed signers are the file filed with this sheet: the public key the person gave. The key chosen above must
# be that key: its public half is looked for there as a fixed string. A rehearsal replaces signers(), so the writer
# reads this part against the filed key.
signers() { signers_filed && cp "${IN}/${SIGNERS}" "${T}/allowed_signers" || stop "the allowed signers could not be read; nothing was done; tell the writer"; }   # rehearsal: signers
# The filed allowed signers, in the plain form this sheet takes: each line one principal with no space and no ",
# then the key type and a key ssh-keygen can read, then an optional comment; blank lines and comment lines (#,
# indented too) are passed over. ssh-keygen reads more forms (options, quoted principals); this sheet takes this
# one. Checked before anything is signed; a rehearsal runs it as written.
signers_readable() {
  local line one="${T}/signer.pub" n=0
  local -a words
  while IFS= read -r line || [ -n "${line}" ]; do
    n=$(( n + 1 ))
    [ -n "${line//[[:space:]]/}" ] && [[ "${line}" != [[:space:]]#"#"* ]] || continue
    words=( ${=line} )
    (( ${#words} >= 3 )) && [[ "${words[1]}" != *'"'* ]] && [[ "${words[2]}" == (ssh-|ecdsa-|sk-)* ]] \
      && print -r -- "${words[2]} ${words[3]}" > "${one}" \
      && "${SSHKG}" -l -f "${one}" >/dev/null 2>&1 \
      || stop "line ${n} of ${SIGNERS} is not in the form this sheet takes (one principal with no space and no quote, then the key type and the key, then an optional comment); nothing was done; tell the writer"
  done < "${IN}/${SIGNERS}"
}
signers_filed() {
  local pub
  pub=$(cut -d' ' -f1,2 "${KEY}.pub" 2>/dev/null) && [ -n "${pub}" ] || stop "the public half of ${KEY:t} could not be read; nothing was done; tell the writer"
  grep -qF -e "${pub}" "${IN}/${SIGNERS}" || stop "the key ${KEY:t} is not the key filed in ${SIGNERS}; nothing was done; choose the filed key, or tell the writer"
}

# The identity checks compare fixed strings, never a pattern: a name may hold [ or *.
# The identity check of a commit: author and committer are the identity shown, and its signature verifies.
ident_ok() { # $1: a commit
  [ "$(git log -1 --format='%an <%ae>|%cn <%ce>' "$1")" = "${WHO}|${WHO}" ] || return 1
  git "${VER[@]}" verify-commit "$1" >/dev/null 2>&1 || return 2
}
# The identity check of a tag: the tagger is the identity shown, and its signature verifies.
tag_ok() { # $1: a tag
  local obj line tagger=""
  obj=$(git cat-file -p "$1") || return 1
  for line in "${(@f)obj}"; do [ -n "${line}" ] || break; [[ "${line}" == "tagger "* ]] && tagger=${line}; done
  [[ "${tagger}" == "tagger ${WHO} "* ]] || return 1
  git "${VER[@]}" verify-tag "$1" >/dev/null 2>&1 || return 2
}
ident_say() { # $1: the status of ident_ok or tag_ok; $2: what is checked; $3: what stands ("nothing was pushed")
  local stands=${3:-nothing was pushed}
  case $1 in 0) ;; 1) stop "$2 does not carry ${WHO}; ${stands}; tell the writer";;
    2) stop "$2's signature does not verify against the allowed signers; ${stands}; tell the writer";;
    *) stop "$2 failed its check; ${stands}; tell the writer";; esac
}

# What the forge holds: each probe prints what it finds, or nothing.
forge_branch() { git ls-remote origin "refs/heads/$1" | cut -f1; }
forge_tag() { # $1: a tag; prints the commit it names: peeled where it is annotated, the raw ref where it is lightweight
  local out
  out=$(git ls-remote origin "refs/tags/$1" "refs/tags/$1^{}") || return 1
  print -r -- "${out}" | awk -v t="refs/tags/$1" '$2 == t "^{}" { p = $1 } $2 == t { r = $1 } END { print (p != "" ? p : r) }'
}
forge_pr() { # $1: the head branch, $2: the base branch; prints the open pull request from the one into the other
  gh pr list --repo "${REPO}" --head "$1" --base "$2" --state open --json number --jq '.[0].number // ""'
}
pr_head() { gh pr view "$1" --repo "${REPO}" --json headRefOid --jq .headRefOid; }
merged_as() { # $1: the base, $2: the commit; prints main when it is the merge of $2 into $1
  local m
  git fetch -q origin main || return 1
  m=$(git rev-parse origin/main)
  git cat-file -e "${m}^2" 2>/dev/null && [ "$(git rev-parse "${m}^1")" = "$1" ] && [ "$(git rev-parse "${m}^2")" = "$2" ] && print "${m}"
}
forge_release() { gh release view "$1" --repo "${REPO}" >/dev/null 2>&1; }
# Checks are not reported at once after a pull request opens: wait for the first, then watch them to their end.
# gh ends non-zero while it says that none are reported, so its words are read into a parameter and searched there:
# piped into grep under pipefail, the pipe would fail and end the wait in its first round.
pr_checks() { # $1: the pull request
  local i out
  for i in {1..20}; do
    out=$(gh pr checks "$1" --repo "${REPO}" 2>&1)
    [[ "${out:l}" == *"no checks reported"* ]] || break
    sleep 15
  done
  gh pr checks "$1" --repo "${REPO}" --watch --interval 30 >/dev/null 2>&1
}
# Each check by its name and its bucket (pass, fail, pending, skipping or cancel), one a line, tab-separated. gh's
# name field is a check run's name, or a status's context: what a ruleset's required status checks name. A
# terminal shows workflow/name (event) instead; the name field never holds the workflow.
checks_tsv() { gh pr checks "$1" --repo "${REPO}" --json name,bucket --jq '.[] | [.name, .bucket] | @tsv' 2>/dev/null; }
# pr_checks waits on every check, required or not. The checks the repository requires are named in CHECKS, by the
# names its ruleset gives them; each must be there and pass. Prints the first that does not, and fails.
checks_named() { # $1: the pull request
  local out c line seen
  out=$(checks_tsv "$1")
  for c in "${CHECKS[@]}"; do
    seen=0
    for line in "${(@f)out}"; do [[ "${line}" == "${c}"$'\t'"pass" ]] && seen=1; done
    (( seen )) || { print -r -- "${c}"; return 1; }
  done
}
# The first check that did not pass and was not skipped, by name, for the STOP after pr_checks fails; nothing where
# none is reported.
check_failed() { # $1: the pull request
  local line
  for line in "${(@f)$(checks_tsv "$1")}"; do
    [ -z "${line}" ] || [[ "${line}" == *$'\t'(pass|skipping) ]] || { print -r -- "${line%%$'\t'*}"; return 0; }
  done
}
# ==== end common ====

# ==== this sheet's values ====
X=${1:-}
SHEET="RUNSHEET-example.zsh"                   # this file's name, as SHA256SUMS lists it
RECORDS="${MYHOME}/records"               # the clone of the records, e.g. "${MYHOME}/..."   # rehearsal: records
FILED="runsheets/example"                   # the folder in the records that files this sheet and its inputs
SIGNERS="allowed_signers"               # the allowed signers file in that folder
KEYGLOB="id_ed25519_git*"               # the person's signing keys in their .ssh folder, e.g. id_ed25519*
SSHKG="/usr/bin/ssh-keygen"              # the ssh-keygen that signs with that key   # rehearsal: ssh-keygen
REPO="example/project"                     # owner/name on the forge
CHECKS=("ci (ubuntu)" "ci (macos)")                 # the checks its ruleset requires, by the names it gives (their context)

inputs
print "1. Your signing key and identity."
key
identity

# ==== the steps ====
# Each step: probe what the forge holds; if it is there, check it is this sheet's own and say so; if not, do it:
# check the identity of what goes out, ask, act, then read the forge back. Every STOP says what stands and how to
# carry on. The last line is DONE, for the person to paste back.
read_change() { awk -v k="$1" '$1 == k { print $2 }' "${IN}/change.txt"; }
BASE=$(read_change base); CHG=$(read_change head); BR=$(read_change branch); TAG=$(read_change tag); ASSET=$(read_change asset)
[[ "${BASE}" =~ '^[0-9a-f]{40}$' && "${CHG}" =~ '^[0-9a-f]{40}$' ]] && [ -n "${BR}" ] && [ -n "${TAG}" ] && [ -n "${ASSET}" ] \
  || stop "change.txt does not name a base, a head, a branch, a tag and an asset; nothing was done; tell the writer"
fixok() { # $1: a commit; it must be yours, signed, the change's tree on the base
  ident_ok "$1" || return $?
  [ "$(git rev-parse "$1^{tree}")" = "$(git rev-parse "${CHG}^{tree}")" ] && [ "$(git rev-parse "$1^")" = "${BASE}" ] || return 3
}

print "2. A fresh clone of ${REPO} with your login."
W=$(mktemp -d "${TMPDIR:-/tmp}/runsheet-work.XXXXXX") || stop "no work folder; nothing was done; ${AGAIN}"
git clone --quiet "${FORGE}${REPO}.git" "${W}/repo" || stop "${REPO} could not be cloned; nothing was done; ${AGAIN}"
cd "${W}/repo" || stop "no clone; nothing was done; ${AGAIN}"
git fetch -q "${IN}/change.bundle" "refs/heads/${BR}:refs/runsheet/change" && [ "$(git rev-parse refs/runsheet/change)" = "${CHG}" ] \
  && [ "$(git rev-parse "${CHG}^")" = "${BASE}" ] || stop "the bundle does not hold the change on the base; nothing was done; tell the writer"
FIX=""; M=""; MAIN=$(git rev-parse origin/main)
if [ "${MAIN}" != "${BASE}" ] && git cat-file -e "${MAIN}^2" 2>/dev/null && [ "$(git rev-parse "${MAIN}^1")" = "${BASE}" ] \
  && fixok "$(git rev-parse "${MAIN}^2")" && [ "$(git rev-parse "${MAIN}^{tree}")" = "$(git rev-parse "${CHG}^{tree}")" ]; then
  M=${MAIN}
  FIX=$(git rev-parse "${M}^2"); print "   already merged: main ${M[1,8]}, your commit ${FIX[1,8]}"
elif [ "${MAIN}" != "${BASE}" ]; then
  stop "${REPO}'s main is neither the base nor your commit merged with the change's tree; any merge on it stands; nothing more was done; tell the writer"
elif [ -n "$(forge_branch "${BR}")" ]; then
  git fetch -q origin "refs/heads/${BR}:refs/remotes/origin/${BR}" || stop "the branch ${BR} could not be fetched; nothing more was done; ${AGAIN}"
  fixok "origin/${BR}" || stop "the branch ${BR} on ${REPO} is not your signed commit of the change; tell the writer"
  FIX=$(git rev-parse "origin/${BR}"); print "   already pushed: ${BR} at ${FIX[1,8]}"
fi

if [ -z "${FIX}" ]; then
  print "3. Your signed commit: the change, tree for tree."
  git switch -q -c "${BR}" "${BASE}" && git read-tree -u --reset "${CHG}^{tree}" || stop "the change could not be staged; nothing was pushed; tell the writer"
  [ "$(git write-tree)" = "$(git rev-parse "${CHG}^{tree}")" ] || stop "the staged tree is not the change's; nothing was pushed; tell the writer"
  git "${SIGN[@]}" commit --quiet -S -F "${IN}/commit-msg.txt" || stop "the commit failed; nothing was pushed; tell the writer"
  fixok HEAD; ident_say $? "your commit"
  FIX=$(git rev-parse HEAD); print "   ${FIX}, signed"
  ask "Push ${BR} to ${REPO}?" "nothing was pushed; the clone is ${W}/repo; ${AGAIN}"
  git push --quiet -u origin "${BR}" || stop "the push failed; nothing is on ${REPO}; ${AGAIN}"
  [ "$(forge_branch "${BR}")" = "${FIX}" ] || stop "the pushed branch is not ${FIX}; it stays as pushed; tell the writer"
else
  print "3. Your signed commit: on the forge already."
fi

print "4. The pull request, its checks, the merge."
if [ -z "${M}" ]; then
  PR=$(forge_pr "${BR}" main) || stop "the pull requests could not be read; ${AGAIN}"
  if [ -z "${PR}" ]; then
    ask "Open the pull request for ${BR}?" "no pull request opened; the branch ${BR} is pushed; ${AGAIN}"
    PRURL=$(gh pr create --repo "${REPO}" --base main --head "${BR}" --title "$(head -1 "${IN}/commit-msg.txt")" --body-file "${IN}/PR-BODY.md") \
      || stop "the pull request could not be opened; the branch ${BR} is pushed; ${AGAIN}"
    PR=${PRURL##*/}; print "   pull request ${PR}: ${PRURL}"
  else
    print "   pull request ${PR} is open already"
  fi
  [ "$(pr_head "${PR}")" = "${FIX}" ] || stop "pull request ${PR}'s head is not ${FIX}; tell the writer"
  print "   waiting for its checks ..."
  pr_checks "${PR}" || { NOPASS=$(check_failed "${PR}")
    stop "the check ${NOPASS:-(none reported)} of pull request ${PR} did not pass, or none started; it stays open; tell the writer"; }
  NOPASS=$(checks_named "${PR}") || stop "the required check ${NOPASS} of pull request ${PR} did not pass; it stays open; tell the writer"
  ask "All checks passed. Merge pull request ${PR} (a merge commit)?" "not merged; pull request ${PR} stays open; ${AGAIN}"
  gh pr merge "${PR}" --repo "${REPO}" --merge --match-head-commit "${FIX}" || stop "the merge failed; pull request ${PR} stays open; ${AGAIN}"
  M=$(merged_as "${BASE}" "${FIX}")
  [ -n "${M}" ] || stop "main is not the merge of ${FIX} into the base; the merge stands; tell the writer before the tag"
  [ "$(git rev-parse "${M}^{tree}")" = "$(git rev-parse "${CHG}^{tree}")" ] \
    || stop "main ${M} merges your commit but does not hold the change's tree; the merge stands; tell the writer before the tag"
  print "   merged: main is ${M}"
else
  print "   merged already: ${M}"
fi

print "5. The tag ${TAG}, signed, on the merge commit."
if [ -n "$(forge_tag "${TAG}")" ]; then
  git fetch -q origin "refs/tags/${TAG}:refs/tags/${TAG}" || stop "the tag ${TAG} could not be fetched; the merge stands; ${AGAIN}"
  [ "$(git rev-parse "${TAG}^{commit}")" = "${M}" ] && tag_ok "${TAG}" || stop "the tag ${TAG} on ${REPO} is not your signed tag of ${M[1,8]}; tell the writer"
  print "   on the forge already"
else
  git "${SIGN[@]}" tag -s "${TAG}" -m "Release ${TAG}" "${M}" || stop "the tag could not be made; nothing was pushed for it; ${AGAIN}"
  tag_ok "${TAG}"; ident_say $? "the tag ${TAG}" "the merge stands; the tag ${TAG} was not pushed"
  ask "Push the tag ${TAG}?" "the tag was not pushed; the merge stands; ${AGAIN}"
  git push --quiet origin "refs/tags/${TAG}" || stop "the tag push failed; the merge stands; ${AGAIN}"
fi
[ "$(forge_tag "${TAG}")" = "${M}" ] || stop "the tag on the forge does not point at ${M}; the merge and the tag stand; tell the writer"

print "6. The release."
git archive --format=zip -o "${T}/${ASSET}" "${TAG}" || stop "the archive could not be made; the tag ${TAG} stands; ${AGAIN}"
ASUM=$(shasum -a 256 "${T}/${ASSET}" | cut -d' ' -f1)
if forge_release "${TAG}"; then
  print "   the release ${TAG} exists already; checking its asset"
else
  ask "Publish the release ${TAG} with ${ASSET} (sha256 ${ASUM[1,12]}...)?" "not published; the tag ${TAG} stands; ${AGAIN}"
  gh release create "${TAG}" --repo "${REPO}" --verify-tag --title "${TAG}" --notes-file "${IN}/notes.md" "${T}/${ASSET}" >/dev/null \
    || stop "the release could not be published; the tag ${TAG} stands; ${AGAIN}"
fi
CK=$(mktemp -d "${T}/check.XXXXXX") && gh release download "${TAG}" --repo "${REPO}" --pattern "${ASSET}" --dir "${CK}" >/dev/null 2>&1 \
  && [ "$(shasum -a 256 "${CK}/${ASSET}" | cut -d' ' -f1)" = "${ASUM}" ] || stop "the published asset is not the archive built here; tell the writer"
print "DONE: your commit ${FIX[1,8]} merged as ${M}; ${TAG} tagged and signed; release published with ${ASSET} sha256 ${ASUM}. Tell the writer."
