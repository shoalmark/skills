"""Cases for the shoalmark plugin's create-runsheet: its lint on each trap the earlier sheets met, and its example
sheet, made from the skeleton, rehearsed on every path with the skill's own kit.

The rehearsal builds, below a temporary folder, a project with a base and a change, the change's bundle, and a
records repository that files the sheet with its inputs; the kit stands a bare repository in for the forge and its
gh stand-in in for gh. Needs git, zsh, ssh-keygen and Python 3.9 or later. Reaches no network.
"""
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "plugins/shoalmark/skills/create-runsheet/scripts"
LINT = SCRIPTS / "lint-runsheet.py"
SKELETON = SCRIPTS / "runsheet-skeleton.zsh"
EXAMPLE = SCRIPTS / "example-RUNSHEET.zsh"
KIT = SCRIPTS / "rehearse.zsh"
GIT = ["git", "-c", "user.name=cases", "-c", "user.email=cases@example.invalid", "-c", "init.defaultBranch=main",
       "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]

# The line of RUNSHEET-release-1.4.0.zsh that stopped it at once: inside inputs(), $0 is "inputs", not the sheet.
SELF_SUM_140 = ("  [ \"$(shasum -a 256 \"${0:A}\" | cut -d' ' -f1)\" = \"$(awk -v n=\"${SHEET}\" '$2 == n { print $1 }' "
                "\"${IN}/SHA256SUMS\")\" ] || stop \"this sheet is not the one filed at ${X}\"   # rehearsal: self-sum")
COMMON_OPEN, COMMON_CLOSE = "# ==== common: from runsheet-skeleton.zsh ====\n", "# ==== end common ====\n"
OPENING = "#!/bin/zsh -f\n# A sheet, its opening comments.\n\n"
ALLOWED = OPENING + COMMON_OPEN + "SELF=${0:A}\n"
# Each trap: (a name, the lines of a sheet, the rule that must refuse it). The first two are the lines that met it.
HEAD = "#!/bin/zsh -f\nset -u\nsetopt pipefail extendedglob\nask() { read -q \"?$1 [y/N] \" || exit 1 }\n"
TRAPS = [
    ("the caret: HEAD^{tree} unquoted under extendedglob",
     HEAD + '[ "$(git write-tree)" = "$(git rev-parse HEAD^{tree})" ] || exit 1\n', "caret"),
    ("GID, a zsh special parameter, assigned from the forge login",
     HEAD + 'GID=$(gh api user --jq .id) || exit 1\n', "special"),
    ("status assigned with local", HEAD + 'f() { local status=1; }\n', "special"),
    ("path read into", HEAD + 'read "path?Which folder? "\n', "special"),
    ("rm", HEAD + 'T=$(mktemp -d)\nrm -rf "$T"\n', "rm"),
    ("find -delete", HEAD + 'find "$T" -name "*.tmp" -delete\n', "rm"),
    ("a value left to fill", HEAD + 'REPO="__FILL_REPO__"\n', "placeholder"),
    ("a placeholder time", HEAD + '# written 19:1x\n', "placeholder"),
    ("a push with no identity check",
     HEAD + 'ask "Push?"\ngit push origin main\n', "push"),
    ("a merge with no question",
     HEAD + 'gh pr merge 8 --repo o/r --merge\n', "question"),
    ("a ruleset changed with no question",
     HEAD + 'gh api -X PUT repos/o/r/rulesets/1 --input r.json\n', "question"),
    ("git's own identity read",
     HEAD + 'NAME=$(git config --get user.name)\n', "identity"),
    ("a zip unpacked by Python's zipfile",
     HEAD + 'python3 -m zipfile -e skills.zip out\n', "zip"),
    ("a sheet's wait for checks: gh pr checks piped into grep -qi under pipefail",
     HEAD + "  for i in {1..20}; do perl -e 'select(undef,undef,undef,15)'; gh pr checks \"${PR}\" --repo \"${REPO}\" 2>&1"
     " | grep -qi 'no checks reported' || break; done\n", "pipefail"),
    ("the 1.4.0 sheet's check of its own bytes: ${0:A} read inside inputs()", HEAD + "inputs() {\n" + SELF_SUM_140 + "\n}\n",
     "argzero"),
    ("a bare $0 read inside a function", HEAD + 'f() { print -r -- "$0"; }\n', "argzero"),
    ("${0:A} in a function whose brace is on the next line", HEAD + 'inputs()\n{\n  print -r -- "${0:A}"\n}\n', "argzero"),
    ("${0:A} in a function defined after a command on the same line", HEAD + 'true; inputs() { print -r -- "${0:A}"; }\n',
     "argzero"),
    ("${0:A} in an unquoted here-document inside a function", HEAD + 'inputs() {\n  cat <<EOF\n${0:A}\nEOF\n}\n', "argzero"),
    ("SELF=${0:A} at the top level outside the common part", HEAD + 'SELF=${0:A}\nf() { shasum -a 256 "${SELF}"; }\n',
     "argzero"),
    ("SELF=${0:A} in the common part with a comment after it",
     OPENING + COMMON_OPEN + "SELF=${0:A}   # the path\n" + COMMON_CLOSE, "argzero"),
    ("$0 in a function's comment and single quotes", HEAD + "f() { # not $0\n  print '$0'; }\n", "argzero"),
    ("$0 in a quoted here-document inside a function", HEAD + "inputs() {\n  cat <<'EOF'\n${0:A}\nEOF\n}\n", "argzero"),
    ("$0 in an unquoted here-document at the top level", HEAD + "cat <<EOF\n${0:A}\nEOF\nf() { :; }\n", "argzero"),
    ("${0:A} in a function whose body is a subshell", HEAD + 'inputs() ( print -r -- "${0:A}" )\n', "argzero"),
    ("${0:A} after two backslashes in an unquoted here-document", HEAD + "inputs() {\n  cat <<EOF\n\\\\${0:A}\nEOF\n}\n",
     "argzero"),
    ("${0:A} in a here-document whose delimiter is partly quoted", HEAD + "inputs() {\n  cat <<EO'F'\n${0:A}\nEOF\n}\n",
     "argzero"),
    ("a second SELF=${0:A}, unindented, inside a function after the allowed line", ALLOWED + "f() {\nSELF=${0:A}\n}\n",
     "argzero"),
    ("a second SELF=${0:A} right after the allowed line", ALLOWED + "SELF=${0:A}\n", "argzero"),
    ("SELF=${0:A} in a quoted here-document after the allowed line", ALLOWED + "cat <<'EOF'\nSELF=${0:A}\nEOF\n", "argzero"),
    ("${0-x}, a modifier", ALLOWED + 'X=${0-x}\n', "argzero"),
    ("${0+x}, a modifier", ALLOWED + 'X=${0+x}\n', "argzero"),
    ("${0?x}, a modifier", ALLOWED + 'X=${0?x}\n', "argzero"),
    # Each form the code refuses beyond a $ right before 0 or {0: one flags group, then any of # ^ = ~ +.
    ("${(q)0}, a flags group before the 0", ALLOWED + 'X=${(q)0}\n', "argzero"),
    ("${#0}, a # before the 0", ALLOWED + 'Y=${#0}\n', "argzero"),
    ("${^0}, a ^ before the 0", ALLOWED + 'Y=${^0}\n', "argzero"),
    ("${=0}, a = before the 0", ALLOWED + 'Y=${=0}\n', "argzero"),
    ("${~0}, a ~ before the 0", ALLOWED + 'Y=${~0}\n', "argzero"),
    ("${+0}, a + before the 0", ALLOWED + 'Y=${+0}\n', "argzero"),
    ("${^=0}, several of them before the 0", ALLOWED + 'Y=${^=0}\n', "argzero"),
    ("${(q)#0}, a flags group and a # before the 0", ALLOWED + 'Y=${(q)#0}\n', "argzero"),
    # A flags group whose flags take delimited arguments is read as zsh reads it, a ")" inside included.
    ("${(s:):)0}, a ) as the argument of s", ALLOWED + 'Y=${(s:):)0}\n', "argzero"),
    ("${(j.).)0}, a ) as the argument of j", ALLOWED + 'Y=${(j.).)0}\n', "argzero"),
    ("${(s[)])0}, a ) inside a paired delimiter", ALLOWED + 'Y=${(s[)])0}\n', "argzero"),
    ("${(l:3::):)0}, a ) in the second of l's arguments", ALLOWED + 'Y=${(l:3::):)0}\n', "argzero"),
    # The lint by token: (a) flag characters before a 0 without braces; (b) a backslash-newline after
    # a $ or inside ${...}; (c) an offset from $0 on the positional parameters; (d) indirection: the P flag and eval.
    ("$=0, a = before the 0 without braces", ALLOWED + 'Y=$=0\n', "argzero"),
    ("$#0, a # before the 0 without braces", ALLOWED + 'Y=$#0\n', "argzero"),
    ("x$=0y, $=0 inside a word", ALLOWED + 'Y=x$=0y\n', "argzero"),
    ("a backslash-newline right after a $", ALLOWED + 'Y=$\\\n0\n', "argzero"),
    ("a backslash-newline after $=", ALLOWED + 'Y=$=\\\n0\n', "argzero"),
    ("a backslash-newline inside ${(q)...}", ALLOWED + 'Y=${(q)\\\n0}\n', "argzero"),
    ("${@:0:1}, an offset from $0", ALLOWED + 'Y=${@:0:1}\n', "argzero"),
    ("${argv:0:1}, argv", ALLOWED + 'Y=${argv:0:1}\n', "argzero"),
    ("${(q)@:0:1}, an offset after flags", ALLOWED + 'Y=${(q)@:0:1}\n', "argzero"),
    ("${*:1-1:1}, an offset that comes to 0", ALLOWED + 'Y=${*:1-1:1}\n', "argzero"),
    ("${(P)${:-0}}, the P flag", ALLOWED + 'Y=${(P)${:-0}}\n', "argzero"),
    ("${(qP)name}, the P flag after another", ALLOWED + 'Y=${(qP)name}\n', "argzero"),
    ("eval as a command", ALLOWED + 'eval "$cmd"\n', "argzero"),
    ("eval in a command substitution", ALLOWED + 'Y=$(eval "$cmd")\n', "argzero"),
    # eval in any spelling, with quote characters and backslashes removed, anywhere in the text: comments and
    # here-document bodies too.
    ("\\eval, a backslash before the command word", ALLOWED + '\\eval "$cmd"\n', "argzero"),
    ('"eval", the command word in double quotes', ALLOWED + '"eval" "$cmd"\n', "argzero"),
    ('e"va"l, quotes inside the command word', ALLOWED + 'e"va"l "$cmd"\n', "argzero"),
    ("ev\\ and a newline before al, a backslash-newline inside the word", ALLOWED + 'ev\\\nal "$cmd"\n', "argzero"),
    ("$(eval ...) in an unquoted here-document", ALLOWED + 'cat <<EOF2\n$(eval "$cmd")\nEOF2\n', "argzero"),
    # No exemption: every argzero rule reads the whole text, so text that scan() takes for a
    # comment, or for code after a here-document it misreads, hides nothing.
    ("eval after $[ #z ], which scan() takes for a comment", ALLOWED + 'print -r -- $[ #z ]; eval "$cmd"\n', "argzero"),
    ("eval after (#i) in a pattern", ALLOWED + '[[ ab == a(#i)B ]]; eval "$cmd"\n', "argzero"),
    ("eval after a backslash-newline and #", ALLOWED + 'print -r -- x\\\n#; eval "$cmd"\n', "argzero"),
    ("eval in a here-document whose delimiter is .", ALLOWED + 'cat <<.\n# $(eval "$cmd")\n.\n', "argzero"),
    ("eval in a here-document whose delimiter is 1", ALLOWED + 'cat <<1\n# $(eval "$cmd")\n1\n', "argzero"),
    ("eval in a here-document whose delimiter is EOF.x", ALLOWED + 'cat <<EOF.x\nEOF\n# $(eval "$cmd")\nEOF.x\n', "argzero"),
    ("$=0 after $[ #z ]", ALLOWED + 'print -r -- $[ #z ]; print -r -- $=0\n', "argzero"),
    ("${(P)...} after (#i) in a pattern", ALLOWED + '[[ ab == a(#i)B ]]; print -r -- ${(P)name}\n', "argzero"),
    ("e\\val, a backslash inside the word", ALLOWED + 'e\\val "$cmd"\n', "argzero"),
    ("ev'a'l, single quotes inside the word", ALLOWED + "ev'a'l \"$cmd\"\n", "argzero"),
    ("eval in a comment", ALLOWED + '# no eval here\n', "argzero"),
    # A backslash that joins nothing, at the end of a comment or as the second of an escaped pair,
    # hides no eval on the next line.
    ("eval after a comment that ends in a backslash", ALLOWED + '# a note x\\\neval "$cmd"\n', "argzero"),
    ("eval after a trailing comment that ends in a backslash", ALLOWED + 'print -r -- ok # see x\\\neval "$cmd"\n', "argzero"),
    ("eval after an escaped backslash at the end of a line", ALLOWED + 'print -r -- x\\\\\neval "$cmd"\n', "argzero"),
    ("eval after four backslashes at the end of a line", ALLOWED + 'print -r -- done\\\\\\\\\neval "$cmd"\n', "argzero"),
    ("${#0} in a comment", ALLOWED + '# the length: ${#0}\n', "argzero"),
    ("${(q)0} in a comment", ALLOWED + '# quoted: ${(q)0}\n', "argzero"),
    ("SELF=${0:A} after the marker, with a top-level assignment before the marker",
     "#!/bin/zsh -f\nX=1\n" + COMMON_OPEN + "SELF=${0:A}\n", "argzero"),
    ("SELF=${0:A} after a second marker, the first followed by a comment",
     OPENING + COMMON_OPEN + "# a comment\n" + COMMON_OPEN + "SELF=${0:A}\n", "argzero"),
    ("SELF=${0:A} indented, as the first line after the marker", OPENING + COMMON_OPEN + "  SELF=${0:A}\n", "argzero"),
    ("SELF=${0:A} as the second line after the marker", OPENING + COMMON_OPEN + "set -u\nSELF=${0:A}\n", "argzero"),
    ("SELF=${0:A} after the marker, with code before the marker", HEAD + COMMON_OPEN + "SELF=${0:A}\n", "argzero"),
]
# Each is fine and must not be refused.
FINE = [
    ("a quoted caret", HEAD + '[ "$(git rev-parse "${M}^2")" = "$B" ]\n'),
    ("the one line SELF=${0:A} as the first line after the common marker, only comments before it, read in a function",
     OPENING + COMMON_OPEN + "SELF=${0:A}\nset -u\n" + COMMON_CLOSE + 'f() { shasum -a 256 "${SELF}"; }\n'),
    ("${10}, $10 and ${#}: no 0 right after the $, the brace, its flags or # ^ = ~ +",
     ALLOWED + 'X=${10}\nY=$10\nZ=${#}\n'),
    ("${(s:):)SELF}, a ) as the argument of s before another name", ALLOWED + 'X=${(s:):)SELF}\n'),
    ("${(j:,)PATH} with :)0 later in a comment: a } ends the reading of a flags group",
     ALLOWED + 'X=${(j:,)PATH}   # :)0\n'),
    ("$1, the sheet's one argument", ALLOWED + 'X=$1\n'),
    ("$((x+0)), a 0 in arithmetic", ALLOWED + 'X=$((x+0))\n'),
    ("a caret in single quotes", HEAD + "[[ \"$X\" =~ '^[0-9a-f]{40}$' ]]\n"),
    ("a caret in arithmetic", HEAD + "(( a = 5 ^ 3 ))\n"),
    ("a caret in a here-document", HEAD + "cat <<'EOF'\nHEAD^{tree}\nEOF\n"),
    ("a caret without extendedglob", "#!/bin/zsh -f\ngit rev-parse HEAD^{tree}\n"),
    ("rm in a comment and a string", HEAD + '# then: cd "$T"; rm -rf "$T"\nprint "rm nothing"\n'),
    ("MYGID, not GID", HEAD + 'MYGID=$(gh api user --jq .id)\n'),
    ("gh's words read into a parameter, then searched",
     HEAD + 'out=$(gh pr checks 8 --repo o/r 2>&1)\n[[ "${out:l}" == *"no checks reported"* ]] || exit 1\n'
     'print -r -- "$out" | grep -qi pass\n'),
    ("gh piped into grep -q without pipefail", "#!/bin/zsh -f\ngh pr checks 8 2>&1 | grep -qi 'no checks' || exit 1\n"),
    ("a push after a question and an identity check",
     HEAD + 'ok() { [ "$(git log -1 --format=\'%an <%ae>\')" = "$WHO" ]; }\nok HEAD || exit 1\nask "Push?"\ngit push origin b\n'),
]


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw)


def lint(path, *extra):
    result = run([sys.executable, "-I", str(LINT), str(path), *extra])
    return result.returncode, result.stdout + result.stderr


def common(text):
    match = re.search(r"(?s)# ==== common: from runsheet-skeleton.zsh ====\n.*?# ==== end common ====\n", text)
    return match.group(0) if match else None


class Fixture:
    """A project with a base and a change, its bundle, and records that file the example sheet with its inputs."""

    def __init__(self, root, sheet, unlisted=False, principal="rehearsal@example.invalid", before=""):
        self.root = root
        project = root / "project"
        self.git("init", "-q", str(project))
        (project / "README.md").write_text("A project.\n")
        self.git("-C", str(project), "add", "-A")
        self.git("-C", str(project), "commit", "-q", "-m", "the base")
        self.base = self.git("-C", str(project), "rev-parse", "HEAD")
        self.git("-C", str(project), "switch", "-q", "-c", "land-change")
        (project / "CHANGE.md").write_text("A change.\n")
        self.git("-C", str(project), "add", "-A")
        self.git("-C", str(project), "commit", "-q", "-m", "the change")
        self.change = self.git("-C", str(project), "rev-parse", "HEAD")
        self.git("-C", str(project), "switch", "-q", "main")
        self.project = project
        self.git("init", "-q", "--bare", str(root / "records.git"))
        self.git("clone", "-q", str(root / "records.git"), str(root / "records"))
        self.records = root / "records"
        folder = self.records / "runsheets/example"
        folder.mkdir(parents=True)
        self.git("-C", str(project), "bundle", "create", "-q", str(folder / "change.bundle"),
                 self.base + "..land-change")
        (folder / "change.txt").write_text("base {}\nhead {}\nbranch land-change\ntag v0.2.0\nasset project-v0.2.0.zip\n"
                                           .format(self.base, self.change))
        (folder / "commit-msg.txt").write_text("Land the change\n\nThe change, as filed.\n")
        (folder / "PR-BODY.md").write_text("The change, as filed.\n")
        (folder / "notes.md").write_text("The change.\n")
        run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "signer", "-f", str(root / "signer")])
        key = (root / "signer.pub").read_text().split()[:2]
        (folder / "allowed_signers").write_text(before + principal + " " + " ".join(key) + "\n")
        shutil.copy2(str(sheet), str(folder / "RUNSHEET-example.zsh"))
        sums = run(["shasum", "-a", "256"] + sorted(p.name for p in folder.iterdir()), cwd=str(folder)).stdout
        (folder / "SHA256SUMS").write_text(sums)
        if unlisted:
            (folder / "WORD.md").write_text("The word, filed but not listed.\n")
        self.git("-C", str(self.records), "add", "-A")
        self.git("-C", str(self.records), "commit", "-q", "-m", "file the example")
        self.git("-C", str(self.records), "push", "-q", "origin", "HEAD:main")
        self.git("-C", str(self.records), "fetch", "-q", "origin")
        self.x = self.git("-C", str(self.records), "rev-parse", "HEAD")

    def git(self, *args):
        result = run(GIT + list(args))
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()

    def plan(self, name, scenarios, replace=(), person=""):
        def q(value):
            return "'" + str(value).replace("'", "'\\''") + "'"
        lines = ["REPO=example/project", "BASE=" + self.base, "SOURCE=" + q(self.project), "RECORDS=" + q(self.records),
                 "X=" + self.x, "KEYNAME=id_ed25519_git_test",
                 "SCENARIOS=(" + " ".join(q(s) for s in scenarios) + ")",
                 "REPLACE=(" + " ".join(q(r) for r in replace) + ")", "PERSON_NAME=" + q(person)]
        path = self.root / (name + ".plan")
        path.write_text("\n".join(lines) + "\n")
        return path


def rehearse(sheet, plan):
    kit = plan.parent / "kit"
    kit.mkdir(exist_ok=True)
    result = run(["zsh", "-f", str(KIT), str(sheet), str(plan)], timeout=600, env=dict(os.environ, TMPDIR=str(kit)))
    lines = (result.stdout + result.stderr).splitlines()
    folder = next((x.split(": ", 1)[1] for x in lines if x.startswith("rehearsal folder: ")), None)
    return result.returncode, lines, Path(folder) if folder else None


SCENARIOS = [
    "full|-|yyyyyy:DONE y:DONE",
    "a no at the push, then again|-|yn:STOP yyyyyy:DONE",
    "a no at the pull request, then again|-|yyn:STOP yyyyy:DONE",
    "a no at the merge, then again|-|yyyn:STOP yyyy:DONE",
    "a no at the tag, then again|-|yyyyn:STOP yyy:DONE",
    "a no at the release, then again|-|yyyyyn:STOP yy:DONE",
    "the branch deleted at the merge|delete-branch|yyyyn:STOP yyy:DONE",
    "a check that fails|checks-fail|yyy:STOP",
    "checks reported late, for two rounds|checks-late|yyyyyy:DONE",
    "the identity refused|-|n:STOP",
]


def run_cases(results):
    def check(label, ok, detail=""):
        results.append((label, bool(ok), detail))

    missing = [tool for tool in ("git", "zsh", "ssh-keygen", "shasum") if not shutil.which(tool)]
    check("git, zsh, ssh-keygen and shasum are on PATH", not missing, "missing: " + ", ".join(missing))

    # The lint, on each trap, on what is fine, on the skeleton and on the example.
    root = Path(tempfile.mkdtemp(prefix="create-runsheet-"))
    try:
        for name, text, rule in TRAPS:
            path = root / "trap.zsh"
            path.write_text(text)
            code, out = lint(path)
            check("lint refuses " + name + " (" + rule + ")", code == 1 and ": " + rule + ": " in out, out.strip())
        for name, text in FINE:
            path = root / "fine.zsh"
            path.write_text(text)
            code, out = lint(path)
            check("lint passes " + name, code == 0, out.strip())
        code, out = lint(EXAMPLE)
        check("lint passes the example sheet", code == 0, out.strip())
        code, out = lint(SKELETON)
        rules = set(re.findall(r":\d+: (\w+): ", out))
        check("lint refuses the skeleton for its values to fill, and for nothing else", code == 1 and rules == {"placeholder"},
              out.strip()[-300:])
        fake = root / "gh"
        fake.write_text("#!/bin/sh\ncase \"$*\" in\n  'pr merge --help') echo '--merge --match-head-commit --repo' ;;\n"
                        "  *) echo '--repo' ;;\nesac\n")
        fake.chmod(0o755)
        path = root / "flags.zsh"
        path.write_text(HEAD + 'ask "Merge?"\ngh pr merge 8 --repo o/r --merge --match-head-commit "$F" --squash-it\n')
        code, out = lint(path, "--gh", str(fake))
        check("lint --gh refuses a flag that gh's own --help does not list", code == 1 and "has no --squash-it" in out
              and "has no --merge" not in out, out.strip())
        code, out = lint(EXAMPLE, "--gh", "")
        check("C4: lint --gh refuses an empty path with exit 2", code == 2 and "--gh" in out, out.strip())

        # The example is the skeleton with its values filled: the common part is the skeleton's, byte for byte.
        skeleton, example = SKELETON.read_text(), EXAMPLE.read_text()
        check("the example's common part is the skeleton's, byte for byte",
              common(skeleton) is not None and common(skeleton) == common(example))
        check("the skeleton checks its own bytes from its path taken at the top level, with no rehearsal seam on it",
              common(skeleton) is not None and re.search(r"(?m)^SELF=\$\{0:A\}", common(skeleton).split("\ninputs()")[0])
              and 'shasum -a 256 "${SELF}"' in skeleton and "self-sum" not in skeleton)

        # The one line given to the person begins with the pull of their records clone.
        usage = r"(?m)^# Usage, as one line: git -C \S+ pull -q --ff-only && zsh \S+"
        check("the skeleton's and the example's usage line begins with the pull of the records clone",
              re.search(usage, skeleton) and re.search(usage, example))
        # Every STOP of the common part says what was done and how to carry on.
        part = common(skeleton) or ""
        said = [m for m in re.findall(r'\bstop "([^"]*)"', part) if m != "$2"]
        said += re.findall(r'\bask "[^"]*" "([^"]*)"', part)
        ways = ("${AGAIN}", "tell the writer", "give the commit", "pull your records clone")
        bare = [m for m in said if not (("nothing was" in m or "${stands}" in m) and any(w in m for w in ways))]
        check("every STOP of the common part says what was done and how to carry on",
              len(said) >= 18 and not bare, str(len(said)) + " stops; " + " | ".join(bare))
        own = example.split("# ==== end common ====\n", 1)[-1]
        mine = re.findall(r'\bstop "([^"]*)"', own) + re.findall(r'\bask "[^"]*" "([^"]*)"', own)
        lacking = [m for m in mine if not any(w in m for w in ways)]
        check("every STOP of the example's own steps says how to carry on",
              len(mine) >= 33 and not lacking, str(len(mine)) + " stops; " + " | ".join(lacking))
        heads = (skeleton.split(COMMON_OPEN, 1)[0], example.split(COMMON_OPEN, 1)[0])
        check("the sheet's head tells the person what their account needs before they run it",
              re.search(r"(?m)^# Before you run it: __FILL_BEFORE__", heads[0])
              and re.search(r"(?m)^# Before you run it: your signing key must be on your forge account", heads[1]))

        if missing:
            return results
        # The common part's functions, run alone: signers() holds the chosen key to the filed one; forge_tag reads
        # a lightweight tag by its raw ref.
        unit = root / "unit"
        (unit / ".ssh").mkdir(parents=True)
        for name in ("filed", "other"):
            run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "unit", "-f", str(unit / ".ssh" / name)])
        for name in ("in", "t", "t2"):
            (unit / name).mkdir()
        pub = (unit / ".ssh/filed.pub").read_text().split()[:2]
        (unit / "in/allowed_signers").write_text("person@example.invalid " + " ".join(pub) + "\n")

        def alone(body):
            script = unit / "alone.zsh"
            script.write_text("#!/bin/zsh -f\n" + (common(example) or "") + body)
            result = run(["zsh", "-f", str(script)], env=dict(os.environ, HOME=str(unit)), timeout=120)
            return result.returncode, result.stdout + result.stderr
        setup = 'IN="{0}/in"; SIGNERS=allowed_signers\n'.format(unit)
        code1, out1 = alone(setup + 'T="{0}/t"; KEY="{0}/.ssh/filed"\nsigners\nprint copied\n'.format(unit))
        code2, out2 = alone(setup + 'T="{0}/t2"; KEY="{0}/.ssh/other"\nsigners\nprint copied\n'.format(unit))
        check("signers: the chosen key must be the key filed: the filed key passes, another stops before anything "
              "is done", code1 == 0 and "copied" in out1 and (unit / "t/allowed_signers").exists() and code2 == 1
              and "STOP: the key other is not the key filed in allowed_signers; nothing was done" in out2
              and "copied" not in out2 and not (unit / "t2/allowed_signers").exists(),
              out1.strip()[-200:] + " | " + out2.strip()[-200:])
        tags = unit / "tags"
        fixture_git = Fixture.git
        fixture_git(None, "init", "-q", "--bare", str(unit / "tags.git"))
        fixture_git(None, "clone", "-q", str(unit / "tags.git"), str(tags))
        (tags / "f").write_text("x\n")
        fixture_git(None, "-C", str(tags), "add", "-A")
        fixture_git(None, "-C", str(tags), "commit", "-q", "-m", "one")
        tip = fixture_git(None, "-C", str(tags), "rev-parse", "HEAD")
        fixture_git(None, "-C", str(tags), "tag", "light")
        fixture_git(None, "-C", str(tags), "tag", "-a", "annotated", "-m", "annotated")
        fixture_git(None, "-C", str(tags), "push", "-q", "origin", "HEAD:main", "--tags")
        code, out = alone('cd "{}"\nprint -r -- "light=$(forge_tag light)"\nprint -r -- "annotated=$(forge_tag annotated)"\n'
                          'print -r -- "none=$(forge_tag none)"\n'.format(tags))
        got = out.splitlines()
        check("forge_tag: a lightweight tag is seen by its raw ref, an annotated one by its peeled commit, none as "
              "nothing", code == 0 and "light=" + tip in got and "annotated=" + tip in got and "none=" in got,
              " | ".join(got))

        # The rehearsal: every path, to DONE where it is answered yes, and run again after each stop.
        fixture = Fixture(root / "fixture", EXAMPLE)
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("example", SCENARIOS))
        for scenario in SCENARIOS:
            name = scenario.split("|")[0]
            mine = [x for x in lines if x[6:].startswith(name + ",") or x[6:].startswith(name + ":")]
            runs = len(scenario.split("|")[2].split())
            check("rehearsal: " + name + ": each run ends as planned, and every pushed commit and tag is the identity "
                  "shown", len(mine) == runs + 1 and all(x.startswith("ok    ") for x in mine), " | ".join(mine))
        whole = [x for x in lines if x[6:].startswith("full, run 1:")]
        check("rehearsal: the kit's summary keeps the whole DONE line, past 150 characters",
              len(whole) == 1 and len(whole[0]) > 160 and whole[0].endswith("Tell the writer.")
              and re.search(r"sha256 [0-9a-f]{64}\. Tell the writer\.$", whole[0]), " | ".join(whole))
        failed = [x for x in lines if x[6:].startswith("a check that fails, run 1:")]
        check("rehearsal: a check that fails: the sheet stops before the merge and says so",
              len(failed) == 1 and "did not pass" in failed[0], " | ".join(failed))
        check("rehearsal: a check that fails: the STOP names the check that did not pass",
              len(failed) == 1 and "STOP: the check ci (ubuntu) of pull request 1 did not pass" in failed[0],
              " | ".join(failed))
        check("rehearsal: the kit exits 0", code == 0, " | ".join(lines[-3:]))
        if folder:
            full = folder / "full"
            forge = full / "forge/example/project.git"
            main = run(["git", "--git-dir", str(forge), "rev-parse", "main", "main^1", "main^2", "v0.2.0^{commit}"]).stdout.split()
            check("rehearsal: full: main is the merge of the signed commit into the base, and the tag points at it",
                  len(main) == 4 and main[1] == fixture.base and main[3] == main[0], " ".join(main))
            tree = run(["git", "--git-dir", str(forge), "rev-parse", "main^2^{tree}"]).stdout.strip()
            check("rehearsal: full: the signed commit carries exactly the change's tree",
                  tree == run(["git", "-C", str(fixture.project), "rev-parse", fixture.change + "^{tree}"]).stdout.strip())
            again = (full / "out-full--run-2.txt").read_text() if (full / "out-full--run-2.txt").exists() else ""
            check("rehearsal: full, run again after DONE: it finds each step done and asks only for the identity",
                  "already merged" in again and "on the forge already" in again and "exists already" in again, again[-300:])
            gone = folder / "the-branch-deleted-at-the-merge/forge/example/project.git"
            heads = run(["git", "--git-dir", str(gone), "for-each-ref", "--format=%(refname)", "refs/heads"]).stdout.split()
            check("rehearsal: the branch deleted at the merge: the forge holds main alone, and the sheet carried on",
                  heads == ["refs/heads/main"], " ".join(heads))
            late = folder / "checks-reported-late--for-two-rounds/calls.txt"
            late = late.read_text().splitlines() if late.exists() else []
            asked = [c for c in late if c.startswith("gh pr checks") or c.startswith("sleep")]
            check("rehearsal: checks reported late: the sheet waits two rounds, watches the checks to their end, then "
                  "reads the required ones once",
                  asked[:5] == ["gh pr checks 1 --repo example/project", "sleep 15", "gh pr checks 1 --repo example/project",
                                "sleep 15", "gh pr checks 1 --repo example/project"]
                  and len(asked) == 7 and "--watch" in asked[5]
                  and asked[6].startswith("gh pr checks 1 --repo example/project --json name,bucket"),
                  " | ".join(asked))
            filed = (full / "x.txt").read_text().strip() if (full / "x.txt").exists() else ""
            records = full / "records"
            parent = run(["git", "--git-dir", str(records), "rev-parse", filed + "^"]).stdout.strip()
            sums = run(["git", "--git-dir", str(records), "show", filed + ":runsheets/example/SHA256SUMS"]).stdout
            copy = run(["shasum", "-a", "256", str(full / "sheet.zsh")]).stdout.split()[:1]
            check("rehearsal: full: the kit files the rehearsed copy by its own sum in a commit on X, and the sheet "
                  "checks it as written", parent == fixture.x and copy and (copy[0] + "  RUNSHEET-example.zsh") in sums
                  and 'shasum -a 256 "${SELF}"' in (full / "sheet.zsh").read_text(), parent + " " + filed)
            calls = (full / "calls.txt").read_text().splitlines() if (full / "calls.txt").exists() else []
            check("rehearsal: full: one pull request opened, one merge, one release, over both runs",
                  sum(c.startswith("gh pr create") for c in calls) == 1 and sum(c.startswith("gh pr merge") for c in calls) == 1
                  and sum(c.startswith("gh release create") for c in calls) == 1, str(len(calls)) + " calls")

        # A name that holds [ and *: the author, committer and tagger are compared as fixed strings, not as patterns.
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("brackets", ["a name with brackets|-|yyyyyy:DONE"],
                                                             person="Test [Person] *"))
        mine = [x for x in lines if x[6:].startswith("a name with brackets")]
        check("rehearsal: a name that holds [ and *: the sheet goes to DONE, and every pushed commit and tag carries it",
              code == 0 and len(mine) == 2 and all(x.startswith("ok    ") for x in mine), " | ".join(mine))

        # The sheet that runs is not the filed one: the records file the copy with one line more, by its own sum.
        name = "the sheet that runs is not the filed one"
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("notfiled", [name + "|sheet-not-filed|:STOP"]))
        here = folder / "the-sheet-that-runs-is-not-the-filed-one" if folder else None
        out = filed = ""
        heads = ["?"]
        if here and here.is_dir():
            outs = sorted(here.glob("out-*.txt"))
            out = outs[0].read_text() if outs else ""
            filed = (here / "x.txt").read_text().strip() if (here / "x.txt").exists() else ""
            heads = run(["git", "--git-dir", str(here / "forge/example/project.git"), "for-each-ref", "--format=%(refname)",
                         "refs/heads", "refs/tags"]).stdout.split()
        check("rehearsal: the sheet that runs is not the filed one: it stops with the sheet's words, and nothing is done",
              code == 0 and filed and out.strip().endswith("STOP: this sheet is not the one filed at " + filed
                                                           + "; nothing was done; pull your records clone and run the "
                                                           "sheet filed there")
              and heads == ["refs/heads/main"] and not (here / "calls.txt").exists(), out.strip()[-300:])

        # A check the rules require that the forge does not report as passed: the sheet stops before the merge.
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("required",
                                                             ["a required check not reported|checks-missing|yyy:STOP"]))
        here = folder / "a-required-check-not-reported" if folder else None
        out = calls = ""
        if here and here.is_dir():
            outs = sorted(here.glob("out-*.txt"))
            out = outs[0].read_text() if outs else ""
            calls = (here / "calls.txt").read_text() if (here / "calls.txt").exists() else ""
        check("rehearsal: a required check the forge does not report as passed: the sheet stops before the merge",
              code == 0 and "STOP: the required check ci (macos) of pull request 1 did not pass" in out
              and "gh pr merge" not in calls, out.strip()[-300:])

        # A sheet whose CHECKS name the repository's own checks: the stand-in reports those, and fails the first
        # where the flag says.
        other = ['CHECKS=("ci (ubuntu)" "ci (macos)")', 'CHECKS=("build" "test (unit)")']
        names = ["other required checks", "other required checks, one failing"]
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("other", [names[0] + "|-|yyyyyy:DONE",
                                                                    names[1] + "|checks-fail|yyy:STOP"], other))
        mine = [x for x in lines if any(x[6:].startswith(n + ",") or x[6:].startswith(n + ":") for n in names)]
        here = folder / "other-required-checks" if folder else None
        calls = (here / "calls.txt").read_text() if here and (here / "calls.txt").exists() else ""
        stops = [x for x in lines if x[6:].startswith(names[1] + ", run 1:")]
        check("rehearsal: a sheet whose CHECKS name other checks rehearses to DONE, and a failing one stops naming it",
              code == 0 and len(mine) == 4 and all(x.startswith("ok    ") for x in mine)
              and "gh pr checks 1 --repo example/project --json name,bucket" in calls and len(stops) == 1
              and "STOP: the check build of pull request 1 did not pass" in stops[0], " | ".join(mine))

        # A tag by git's global identity, by the plan the kit's own head gives: the sheet stops before the tag's
        # push, and says that the merge stands and the tag was not pushed.
        kithead = KIT.read_text().split("\nset -u\n", 1)[0]
        givens = re.findall(r"(?m)^#   REPLACE=\((.*)\)$", kithead)
        scenarios = re.findall(r'(?m)^#   SCENARIOS=\("(.*)"\)$', kithead)
        given = scenario = None
        if len(givens) == 2 and len(scenarios) == 2:
            given, scenario = givens[1], scenarios[1]
        out = ""
        tags = ["?"]
        if given and scenario:
            code, lines, folder = rehearse(EXAMPLE, fixture.plan("tagby", [scenario], shlex.split(given)))
            here = folder / re.sub(r"[^A-Za-z0-9]", "-", scenario.split("|")[0]) if folder else None
            if here and here.is_dir():
                outs = sorted(here.glob("out-*.txt"))
                out = outs[0].read_text() if outs else ""
                tags = run(["git", "--git-dir", str(here / "forge/example/project.git"), "for-each-ref",
                            "--format=%(refname)", "refs/tags"]).stdout.split()
        check("rehearsal: a tag by git's global identity, by the kit's own example plan: the sheet stops before the "
              "tag's push and says the merge stands", "STOP: the tag v0.2.0 does not carry" in out
              and "the merge stands; the tag v0.2.0 was not pushed" in out and "nothing was pushed" not in out
              and tags == [], out.strip()[-300:])

        # A file filed in the folder that SHA256SUMS does not list: the sheet stops before it reads anything else.
        unlisted = Fixture(root / "unlisted", EXAMPLE, unlisted=True)
        code, lines, folder = rehearse(EXAMPLE, unlisted.plan("unlisted", ["a filed file not in SHA256SUMS|-|:STOP"]))
        here = folder / "a-filed-file-not-in-SHA256SUMS" if folder else None
        out = ""
        if here and here.is_dir():
            outs = sorted(here.glob("out-*.txt"))
            out = outs[0].read_text() if outs else ""
        check("rehearsal: a filed file that SHA256SUMS does not list: the sheet stops, and nothing is done",
              code == 0 and out.strip().endswith("STOP: WORD.md is filed but not in SHA256SUMS; nothing was done; "
                                                 "tell the writer") and here and not (here / "calls.txt").exists(),
              out.strip()[-300:])

        # The identity check refuses a commit made with git's global identity, before any push, by the first plan the
        # kit's own head gives.
        out = ""
        heads = ["?"]
        if len(givens) == 2 and len(scenarios) == 2:
            code, lines, folder = rehearse(EXAMPLE, fixture.plan("global", [scenarios[0]], shlex.split(givens[0])))
            here = folder / re.sub(r"[^A-Za-z0-9]", "-", scenarios[0].split("|")[0]) if folder else None
            if here and here.is_dir():
                outs = sorted(here.glob("out-*.txt"))
                out = outs[0].read_text() if outs else ""
                heads = run(["git", "--git-dir", str(here / "forge/example/project.git"), "for-each-ref",
                             "--format=%(refname)", "refs/heads"]).stdout.split()
        check("the identity check refuses a commit by git's global identity, by the kit's own example plan, and "
              "nothing is pushed", "STOP: your commit does not carry" in out and "nothing was pushed" in out
              and heads == ["refs/heads/main"], out.strip()[-300:])

        # An open pull request from the head into another base: the sheet does not take it, and opens its own.
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("elsewhere", ["a pull request into another base|pr-elsewhere|yyyyyy:DONE"]))
        here = folder / "a-pull-request-into-another-base" if folder else None
        calls = (here / "calls.txt").read_text().splitlines() if here and (here / "calls.txt").exists() else []
        mine = [x for x in lines if x[6:].startswith("a pull request into another base")]
        check("rehearsal: an open pull request into another base is not taken: the sheet opens its own and merges that",
              code == 0 and len(mine) == 2 and all(x.startswith("ok    ") for x in mine)
              and sum(c.startswith("gh pr create") for c in calls) == 1
              and any(c.startswith("gh pr merge 2 ") for c in calls) and not any(c.startswith("gh pr merge 1 ") for c in calls),
              " | ".join(mine))

        # A merge that holds more than the change: taken as this sheet's own neither at once nor in a run again.
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("adds", ["a merge that adds to the change|merge-adds|yyyy:STOP y:STOP"]))
        here = folder / "a-merge-that-adds-to-the-change" if folder else None
        outs = [p.read_text() for p in sorted(here.glob("out-*.txt"))] if here and here.is_dir() else []
        tags = run(["git", "--git-dir", str(here / "forge/example/project.git"), "for-each-ref", "--format=%(refname)",
                    "refs/tags"]).stdout.split() if here and here.is_dir() else ["?"]
        check("rehearsal: a merge that holds more than the change's tree stops before the tag, and is not taken in a run again",
              code == 0 and len(outs) == 2 and "does not hold the change's tree; the merge stands" in outs[0]
              and "neither the base nor your commit merged with the change's tree; any merge on it stands" in outs[1]
              and "Automatic merge" not in outs[0] and tags == [],
              " | ".join(o.strip()[-160:] for o in outs))

        # A filed signers line git cannot read (a principal with a space): the sheet stops before anything is signed.
        spaced = Fixture(root / "spaced", EXAMPLE, principal="my laptop")
        code, lines, folder = rehearse(EXAMPLE, spaced.plan("spaced", ["a signers line git cannot read|-|y:STOP"]))
        here = folder / "a-signers-line-git-cannot-read" if folder else None
        out = ""
        heads = ["?"]
        if here and here.is_dir():
            outs = sorted(here.glob("out-*.txt"))
            out = outs[0].read_text() if outs else ""
            heads = run(["git", "--git-dir", str(here / "forge/example/project.git"), "for-each-ref", "--format=%(refname)",
                         "refs/heads"]).stdout.split()
        check("rehearsal: a filed signers line git cannot read stops the sheet before anything is signed",
              code == 0 and "STOP: line 1 of allowed_signers is not in the form this sheet takes (one principal with no space and no quote" in out
              and "A fresh clone" not in out and heads == ["refs/heads/main"], out.strip()[-300:])

        # The signer file in the plain form only: a stray quote, an option, a quoted principal each stop with the form's
        # words before anything is signed; an indented comment is passed over.
        def signer_case(name, label, plan, **given):
            fx = Fixture(root / name, EXAMPLE, **given)
            code, lines, folder = rehearse(EXAMPLE, fx.plan(name, [label + "|-|" + plan]))
            here = folder / re.sub(r"[^A-Za-z0-9]", "-", label) if folder else None
            outs = sorted(here.glob("out-*.txt")) if here and here.is_dir() else []
            return code, (outs[0].read_text() if outs else "")
        for name, label, principal in (("quote", "a principal with a stray quote", 'a"b'),
                                       ("option", "an option before the key", 'me@example.invalid namespaces="git"'),
                                       ("quoted", "a quoted principal", '"my laptop"')):
            code, out = signer_case(name, label, "y:STOP", principal=principal)
            check("rehearsal: the signers line holds " + label + ": the sheet stops, saying the form it takes, before "
                  "anything is signed", code == 0 and "STOP: line 1 of allowed_signers is not in the form this sheet takes (one principal with no space and no quote" in out
                  and "A fresh clone" not in out, out.strip()[-300:])
        code, out = signer_case("indented", "an indented comment above the signers line", "yyyyyy:DONE",
                                before="  # the person's key\n")
        check("rehearsal: an indented comment above the signers line is passed over, and the sheet goes to DONE",
              code == 0 and "\nDONE: " in out, out.strip()[-300:])

        # A skipped check before a failing one: the STOP names the failing one.
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("skipped", ["a skipped check before a failing one|checks-skipping,checks-fail|yyy:STOP"]))
        mine = [x for x in lines if x[6:].startswith("a skipped check before a failing one, run 1:")]
        check("rehearsal: a skipped check before a failing one: the STOP names the failing one",
              code == 0 and len(mine) == 1 and "STOP: the check ci (ubuntu) of pull request 1 did not pass" in mine[0],
              " | ".join(mine))

        # A check named twice in CHECKS: the kit refuses the plan's scenario at its setup.
        twice = ['CHECKS=("ci (ubuntu)" "ci (macos)")', 'CHECKS=("ci (ubuntu)" "ci (ubuntu)")']
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("twice", ["a check named twice|-|yyyyyy:DONE"], twice))
        check("rehearsal: a check named twice in CHECKS is refused by the kit, and nothing runs",
              code == 1 and "rehearse: CHECKS names ci (ubuntu) twice" in lines
              and "FAIL  a check named twice: the scenario could not be set up" in lines, " | ".join(lines[-4:]))

        # C5: a single-check sheet under checks-missing emits a non-empty fallback check name and stops cleanly.
        single = ['CHECKS=("ci (ubuntu)" "ci (macos)")', 'CHECKS=("ci (ubuntu)")']
        code, lines, folder = rehearse(EXAMPLE, fixture.plan("single-missing", ["one required check missing|checks-missing|yyy:STOP"], single))
        mine = [x for x in lines if x[6:].startswith("one required check missing, run 1:")]
        check("C5: rehearsal: single-check checks-missing emits fallback check and stops before merge",
              code == 0 and len(mine) == 1 and "STOP: the required check ci (ubuntu) of pull request 1 did not pass" in mine[0],
              " | ".join(mine or lines[-4:]))
    finally:
        shutil.rmtree(str(root), ignore_errors=True)
    return results


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    checks = run_cases([])
    for label, ok, detail in checks:
        print(("  ok    " if ok else "  FAIL  ") + label)
        if not ok and detail:
            print("        " + detail)
    failures = sum(not ok for _, ok, _ in checks)
    print("\n" + ("FAILED: " + str(failures) if failures else "{} cases, all green".format(len(checks))))
    sys.exit(1 if failures else 0)
