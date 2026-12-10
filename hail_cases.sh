#!/bin/sh
# Fifteen cases for the hail plugin's sender and its pre-push hook, in a scratch channel of two owners.
#   sh cases.sh <the plugin's skills folder> [<the hail program>]
# It needs git, a POSIX shell and hail 0.1.0 or later; it reaches no network and writes only below a temporary folder.
# Exit 0 where all fifteen hold; otherwise 1, with each failing case named.
set -u
skills=$(cd "$1" && pwd); HAIL_BIN=${2:-$(command -v hail)}; export HAIL_BIN
S=$skills/use-channel/scripts; H=$skills/install-hook/scripts/pre-push
T=$(mktemp -d "${TMPDIR:-/tmp}/hail-cases.XXXXXX"); trap 'rm -rf "$T"' EXIT
fails=0; n=0
ok()   { n=$((n + 1)); echo "ok   $n $1"; }
bad()  { n=$((n + 1)); fails=$((fails + 1)); echo "FAIL $n $1"; echo "     got: $(printf '%s' "$2" | tail -3 | tr '\n' '|' | cut -c1-300)"; }
want() { case "$3" in *"$2"*) ok "$1" ;; *) bad "$1" "$3" ;; esac; }   # name, wanted text, output
G="-c user.name=cases -c user.email=cases@example.invalid -c init.defaultBranch=main -c commit.gpgsign=false"
cd "$T" && git $G init -q --bare remote.git && git $G init -q --bare work.git
git $G clone -q work.git w 2>/dev/null && ( cd w && echo "line one" > notes.md && i=1 && while [ $i -le 30 ]; do echo $i; i=$((i + 1)); done > numbers.txt && git add . && git $G commit -q -m work && git push -q origin HEAD )
wc=$(git -C w rev-parse HEAD)
setup() { git $G clone -q remote.git "$1" 2>/dev/null; ( cd "$1" && git config user.name "$1" && git config user.email "$1@example.invalid" && git config commit.gpgsign false && git config hail.owner "$2" ); }
setup a anna
( cd a && printf '%s\n' 'hail = 1' 'edition = 3' 'name = "cases"' 'host = "anna"' 'signing = "off"' 'repositories = { work = "https://forge.example/cases/work" }' '' '[owners.anna]' 'bots = ["lead"]' '' '[owners.ben]' 'bots = ["lead", "helper"]' > hail.toml && printf '* -text\n' > .gitattributes && git add . && git commit -q -m channel && git push -q origin HEAD )
send() { ( cd "$T/$1" && shift && sh "$S/send.sh" "$@" 2>&1 ); }

# the sender
want "a plain hail is filed" "filed: anna.lead-" "$(send a lead ben.lead INFORMATION none 'Hello.')"
want "a source whose repository has no map is refused, with the line to set" "git config --add hail.map work=" "$(HAIL_SOURCES="work:notes.md@$wc" send a lead ben.lead INFORMATION none 'See #1.')"
( cd a && git config --add hail.map "work=$T/w" )
want "a file, a line range and a commit as sources are filed" "filed: anna.lead-" "$(HAIL_SOURCES="work:notes.md@$wc; work:numbers.txt@$wc:10-12; work@$wc" send a lead ben.lead REQUEST none 'See #1, #2 and #3.' 'ask: Will you read it?')"
want "a source that is not there is refused with the program's line" "absent at the named commit" "$(HAIL_SOURCES="work:nothing.md@$wc" send a lead ben.lead INFORMATION none 'See #1.')"
want "a REQUEST without its ask is refused" "has no ask" "$(send a lead ben.lead REQUEST none 'Do it.')"
want "an address not in the settings is refused" "carl.lead is not in hail.toml" "$(send a lead carl.lead INFORMATION none 'Hello.')"
want "a token in the body is refused" "secret" "$(send a lead ben.lead INFORMATION none "the key is ghp_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")"
[ "$(git -C a ls-files hails | wc -l | tr -d ' ')" = 2 ] && [ -z "$(git -C a status --short)" ] || { fails=$((fails + 1)); echo "FAIL the sender left something behind, or filed other than two hails"; }

# the hook
setup b ben
hooks=$(cd b && cd "$(git rev-parse --git-path hooks)" && pwd)
cp "$H" "$hooks/pre-push" && chmod +x "$hooks/pre-push" && cp "$S/policy.toml" "$hooks/hail-policy.toml"
mk() { ( cd "$T/b" && f="hails/ben/ben.lead-20261128T12$1Z-abc23$2.txt" && mkdir -p hails/ben && { printf '%s\n' 'hail/1' 'from: ben.lead cli' 'to: anna.lead' "id: ben.lead-20261128T12$1Z-abc23$2" 're: none' "marker: $3" 'written-against: 2026-11-28T12:30:00+00:00' "$4"; [ -z "${5:-}" ] || printf '%s\n' "$5"; printf '%s\n' 'A hand-made hail.' 'end hail/1'; } > "$f" && git add "$f" && git commit -q -m "by hand $2" ); }
push() { ( cd "$T/b" && git push -q origin "${1:-HEAD}" 2>&1 ); }
back() { ( cd "$T/b" && git reset -q --hard '@{u}' ); }
onremote() { git -C "$T/remote.git" ls-tree -r --name-only "${2:-HEAD}" 2>/dev/null | grep -c "$1"; }
want "a hail sent by the skill passes the hook" "filed: ben.helper-" "$(send b helper anna.lead INFORMATION none 'Hello back.')"
mk 31 4 INFORMATION 'pointer: none'; out=$(push)
case "$out" in *"sources line is missing"*) [ "$(onremote abc234)" = 0 ] && ok "a hand-made hail of the earlier form is refused, and nothing reaches the remote" || bad "refused, yet it reached the remote" "$out" ;; *) bad "a hand-made hail of the earlier form is refused" "$out" ;; esac; back
mk 32 5 INFORMATION 'sources: 1' "#1 work:notes.md@$wc"
want "a hand-made hail naming a repository without a map is refused" "git config --add hail.map work=" "$(push)"; back
mk 33 6 INFORMATION 'sources: 0'; out=$(push)
case "$out" in *"pass (1 hail(s) checked"*) [ "$(onremote abc236)" = 1 ] && ok "a good hand-made hail passes and is pushed" || bad "passed, yet it is not on the remote" "$out" ;; *) bad "a good hand-made hail passes" "$out" ;; esac
( cd b && echo trial > README.md && git add README.md && git commit -q -m readme )
want "a push that adds no hail passes" "pass (0 hail(s) checked" "$(push)"
mk 34 7 INFORMATION 'sources: 0'
want "no program: refused" "the hail program was not found" "$( ( cd "$T/b" && HAIL_BIN=/nonexistent git push -q origin HEAD 2>&1 ) )"
want "a new branch passes" "pass (1 hail(s) checked" "$(push HEAD:refs/heads/side)"
push >/dev/null; mk 35 8 INFORMATION 'sources: 0'; mk 36 9 REQUEST 'sources: 0'; out=$(push)
case "$out" in *"has no ask"*) [ "$(onremote 'abc23[89]')" = 0 ] && ok "two hails in one push, the second wrong: the whole push refused" || bad "refused, yet one reached the remote" "$out" ;; *) bad "two hails in one push, the second wrong" "$out" ;; esac

back

# hardening cases (hail-skills 0.2.0)
want "a regex address in to is refused" "ben.lea. is not in hail.toml" "$(send a lead 'ben.lea.' INFORMATION none 'Hello.')"
want "an empty comma entry in to is refused" "to has an empty entry" "$(send a lead ',' INFORMATION none 'Hello.')"
out=$(send a lead ben.lead INFORMATION none '-n literal line.')
case "$out" in *"filed: anna.lead-"*)
  f_lit=$(printf '%s\n' "$out" | sed -n 's/^filed: //p' | head -1)
  grep -Fqx -- '-n literal line.' "$T/a/hails/anna/$f_lit.txt" && ok "a body line starting with -n is preserved" || bad "body line was mangled" "$(cat "$T/a/hails/anna/$f_lit.txt")"
  ;; *) bad "hail with -n body line was not filed" "$out" ;; esac
git $G clone -q work.git "$T/my work repo" 2>/dev/null
( cd a && git pull -q --ff-only && sed 's#repositories = { work = "https://forge.example/cases/work" }#repositories = { work = "https://forge.example/cases/work", spacework = "https://forge.example/cases/spacework" }#' hail.toml > hail.toml.new && mv hail.toml.new hail.toml && git add hail.toml && git commit -q -m spacework && git push -q origin HEAD && git config --add hail.map "spacework=$T/my work repo" )
( cd b && git pull -q --ff-only && git config --add hail.map "spacework=$T/my work repo" )
want "a mapped repository path with spaces works in send and pre-push" "filed: ben.lead-" "$(HAIL_SOURCES="spacework:notes.md@$wc" send b lead anna.lead INFORMATION none 'See #1.')"
a_hooks=$(cd a && cd "$(git rev-parse --git-path hooks)" && pwd)
printf '#!/bin/sh\necho "custom-hook-refusal" >&2\nexit 1\n' > "$a_hooks/pre-push" && chmod +x "$a_hooks/pre-push"
out=$(send a lead ben.lead INFORMATION none 'Blocked by hook.')
rm -f "$a_hooks/pre-push"
( cd a && git reset -q --hard '@{u}' )
want "a push hook error is surfaced by send instead of swallowed" "custom-hook-refusal" "$out"
mkdir -p "$T/custom-home"
custom_home=$(cd "$T/custom-home" && pwd)
out=$(HOME="$custom_home" send a lead ben.lead INFORMATION none "Look in $custom_home/secret.txt please.")
want "a non-standard home folder path in the body is refused" "local home path" "$out"
( cd "$T/b" && f="hails/ben/sub/ben.lead-20261128T1240Z-abc240.txt" && mkdir -p hails/ben/sub && printf '%s\n' 'hail/1' 'from: ben.lead cli' 'to: anna.lead' 'id: ben.lead-20261128T1240Z-abc240' 're: none' 'marker: INFORMATION' 'written-against: 2026-11-28T12:40:00+00:00' 'sources: 0' 'A subfolder hail.' 'end hail/1' > "$f" && git add "$f" && git commit -q -m "subfolder" )
out=$(push)
case "$out" in *"lies below its owner's folder"*) [ "$(onremote abc240)" = 0 ] && ok "a hand-made hail in a subfolder is refused by pre-push, and nothing reaches the remote" || bad "subfolder hail reached remote" "$out" ;; *) bad "subfolder hail was not refused" "$out" ;; esac; back

echo "$n cases, $fails failed, with $("$HAIL_BIN" --version | head -1)"
[ "$fails" = 0 ]
