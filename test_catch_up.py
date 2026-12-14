"""Cases for use-channel's audit.sh and catch-up.sh, in a scratch channel of two owners with a stand-in for gh.

The stand-in answers the two GitHub requests audit.sh makes from fixture JSON, through the same --jq filter, applied
with jq; the hail program is a stand-in that prints a version. Needs git, a POSIX shell and jq. Reaches no network;
writes only below a temporary folder.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "plugins/hail/skills/use-channel/scripts"
HAIL_TOML = 'hail = 1\nedition = 3\nname = "cases"\nhost = "anna"\nsigning = "off"\n\n' \
            '[owners.anna]\nbots = ["lead"]\n\n[owners.ben]\nbots = ["lead"]\n'
GH = """#!/bin/sh
# A stand-in for gh: answers "api [--paginate] <path> --jq <filter>" from the fixture of the path's endpoint.
[ -f "$FIXTURES/fail" ] && { echo "HTTP 401: Bad credentials"; exit 1; }
path=; filter=
while [ $# -gt 0 ]; do
  case "$1" in (api|--paginate) ;; (--jq) shift; filter=$1 ;; (*) path=$1 ;; esac
  shift
done
case "$path" in (*/activity*) file=activity.json ;; (*/runs*) file=runs.json ;; (*) echo "unexpected: $path"; exit 1 ;; esac
jq -r "$filter" "$FIXTURES/$file"
"""


class Channel:
    def __init__(self, root):
        self.root = root
        self.bin, self.fixtures = root / "bin", root / "fixtures"
        self.bin.mkdir()
        self.fixtures.mkdir()
        (self.bin / "gh").write_text(GH)
        (self.bin / "hail").write_text('#!/bin/sh\necho "hail ${HAIL_STANDIN_VERSION:-0.1.1}"\n')
        for name in ("gh", "hail"):
            (self.bin / name).chmod(0o755)
        self.git("init", "-q", "--bare", "origin.git", cwd=root)
        self.git("clone", "-q", "origin.git", "anna", cwd=root)
        self.anna = root / "anna"
        self.write(self.anna, "hail.toml", HAIL_TOML)
        self.write(self.anna, ".gitattributes", "* -text\n")
        self.git("add", "-A", cwd=self.anna)
        self.git("commit", "-q", "-m", "the channel opens", cwd=self.anna)
        self.git("push", "-q", "origin", "HEAD:main", cwd=self.anna)
        self.git("clone", "-q", "origin.git", "ben", cwd=root)
        self.ben = root / "ben"
        for clone, owner in ((self.anna, "anna"), (self.ben, "ben")):
            self.git("config", "hail.owner", owner, cwd=clone)
            self.git("config", "hail.github", "cases/channel", cwd=clone)
        self.pushes, self.runs, self.counter = [], [], 0

    def git(self, *args, cwd):
        result = subprocess.run(["git", "-c", "user.name=cases", "-c", "user.email=cases@example.invalid",
                                 "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", *args],
                                cwd=cwd, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()

    @staticmethod
    def write(clone, path, text):
        target = clone / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def push(self, clone, path, text, actor, kind="push", run="success"):
        """Commit one file in a clone, push it, and record the push and its check as GitHub would."""
        self.git("pull", "-q", "--ff-only", "origin", "main", cwd=clone)
        before = self.git("rev-parse", "HEAD", cwd=clone)
        self.write(clone, path, text)
        self.git("add", "-A", cwd=clone)
        self.git("commit", "-q", "-m", "a push", cwd=clone)
        self.git("push", "-q", "origin", "HEAD:main", cwd=clone)
        after = self.git("rev-parse", "HEAD", cwd=clone)
        self.record(kind, actor, before, after, run)
        return before, after

    def record(self, kind, actor, before, after, run="success"):
        self.counter += 1
        self.pushes.insert(0, {"timestamp": "2026-12-10T10:{:02d}:00Z".format(self.counter), "activity_type": kind,
                               "actor": {"login": actor}, "before": before, "after": after})
        if run is not None:
            self.runs.insert(0, {"head_sha": after, "conclusion": None if run == "running" else run})
        (self.fixtures / "activity.json").write_text(json.dumps(self.pushes))
        (self.fixtures / "runs.json").write_text(json.dumps({"workflow_runs": self.runs}))

    def hail(self, sender, to, marker="INFORMATION", ask=None, re_id="none"):
        self.counter += 1
        ident = "{}.lead-20261210T{:04d}Z-case{:02d}".format(sender, 1000 + self.counter, self.counter % 100)
        body = ("hail/1\nfrom: {}.lead cli\nto: {}\nid: {}\nre: {}\nmarker: {}\n"
                "written-against: 2026-12-10T10:00:00+00:00\nsources: 0\nA fictional line.\n{}end hail/1\n"
                .format(sender, to, ident, re_id, marker, "ask: {}\n".format(ask) if ask else ""))
        return "hails/{}/{}.txt".format(sender, ident), body

    def read_all(self, clone):
        """The owner has read what is there: pull, then new.sh without --peek remembers it as shown."""
        self.git("pull", "-q", "--ff-only", "origin", "main", cwd=clone)
        self.run("new.sh", clone)

    def run(self, script, clone, *args, **environment):
        env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
                   FIXTURES=str(self.fixtures), HAIL_BIN=str(self.bin / "hail"), **environment)
        result = subprocess.run(["sh", str(SCRIPTS / script), *args], cwd=clone, env=env, capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr


def run_cases(results):
    def check(label, ok, detail=""):
        results.append((label, ok, detail))

    missing = [tool for tool in ("git", "sh", "jq") if not shutil.which(tool)]
    check("git, a POSIX shell and jq are on PATH", not missing, "missing: " + ", ".join(missing))
    if missing:
        return results
    root = Path(tempfile.mkdtemp(prefix="catch-up-"))
    try:
        cases(Channel(root), check)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return results


def cases(c, check):
    def expect(label, outcome, code, *phrases, absent=()):
        got, output = outcome
        ok = got == code and all(p in output for p in phrases) and not any(p in output for p in absent)
        check(label, ok, "exit {}; {}".format(got, " | ".join(output.strip().splitlines()[-5:])))

    # The audit.
    expect("audit: no host named in the clone", c.run("audit.sh", c.ben), 2, "git config hail.host")
    for clone in (c.anna, c.ben):
        c.git("config", "hail.host", "anna", cwd=clone)
    expect("audit: no account trusted", c.run("audit.sh", c.ben), 2, 'git config --add hail.account')
    for clone in (c.anna, c.ben):
        c.git("config", "--add", "hail.account", "anna Anna-GH", cwd=clone)
        c.git("config", "--add", "hail.account", "ben benb", cwd=clone)
    c.push(c.anna, *c.hail("anna", "ben.lead"), "anna-gh")
    c.push(c.ben, *c.hail("ben", "anna.lead"), "BenB")
    expect("audit: pushes by their owners' accounts, in any case, give no finding", c.run("audit.sh", c.ben), 0,
           "2 push log entries, 2 checked commits, 0 findings")
    c.read_all(c.anna)
    expect("catch-up: the hook's JSON carries no line for the person when nothing needs attention",
           c.run("catch-up.sh", c.root, "--claude-hook", str(c.anna)), 0, '"hookEventName": "SessionStart"',
           "nothing needs attention", absent=("systemMessage",))
    expect("catch-up: run from another folder with the clone given, as a hook runs it",
           c.run("catch-up.sh", c.root, str(c.anna)), 0, "Hail channel anna: nothing needs attention", "0 findings")

    c.push(c.ben, *c.hail("anna", "ben.lead"), "benb")
    expect("audit: a hail in the host's folder pushed by another account", c.run("audit.sh", c.ben), 1,
           "belongs to anna, pushed by benb")
    expect("catch-up: audit findings need the person's attention", c.run("catch-up.sh", c.anna), 0,
           "the push-log audit has findings")
    c.push(c.ben, "hail.toml", HAIL_TOML + "\n[owners.carl]\nbots = [\"lead\"]\n", "benb")
    expect("audit: a file of the channel changed by someone other than the host", c.run("audit.sh", c.ben), 1,
           "hail.toml belongs to anna, pushed by benb")
    c.push(c.anna, *c.hail("anna", "ben.lead"), "anna-gh", run=None)
    expect("audit: a push whose check never ran", c.run("audit.sh", c.ben), 1, "channel check never ran")
    c.push(c.anna, *c.hail("anna", "ben.lead"), "anna-gh", run="failure")
    expect("audit: a push whose check failed", c.run("audit.sh", c.ben), 1, "channel check failure")
    tip = c.git("rev-parse", "HEAD", cwd=c.anna)
    c.record("force_push", "benb", "1" * 40, tip)
    expect("audit: a forced push, whose commits before are not in the clone", c.run("audit.sh", c.ben), 1,
           "force push", "the history was rewritten")
    c.push(c.anna, *c.hail("anna", "ben.lead"), "anna-gh", run="running")
    expect("audit: a check still running is a note", c.run("audit.sh", c.ben), 1, "channel check still running")
    (c.fixtures / "fail").write_text("")
    expect("audit: GitHub refusing the request", c.run("audit.sh", c.ben), 2, "could not be read", "Bad credentials")
    expect("catch-up: an audit that cannot run needs the person's attention", c.run("catch-up.sh", c.anna), 0,
           "the push-log audit could not run")
    (c.fixtures / "fail").unlink()

    # The catch-up's other parts, seen from ben's clone.
    for clone in (c.anna, c.ben):
        c.git("config", "--unset-all", "hail.account", cwd=clone)
    c.read_all(c.ben)
    expect("catch-up: without trusted accounts there is no audit, and nothing asks for attention",
           c.run("catch-up.sh", c.ben), 0, "No push-log audit", "nothing needs attention")
    c.push(c.anna, *c.hail("anna", "ben.lead", "REQUEST", "Will you read it?"), "anna-gh")
    req_path = sorted((c.anna / "hails/anna").glob("*.txt"))[-1]
    req_id = req_path.stem
    hook = c.run("catch-up.sh", c.root, "--claude-hook", str(c.ben))
    try:
        message = json.loads(hook[1]).get("systemMessage", "")
    except ValueError:
        message = ""
    check("catch-up: a request and new hails give the person one line", "requests are owed" in message
          and "new hails" in message, hook[1][-300:])
    expect("catch-up: new hails stay new, as it shows without remembering", c.run("catch-up.sh", c.ben), 0,
           "new hails")
    expect("catch-up: a hail program older than the skills need", c.run("catch-up.sh", c.ben, HAIL_STANDIN_VERSION="0.0.9"),
           0, "hail 0.0.9 is older than 0.1.0")
    expect("catch-up: outside a channel it says what to give it", c.run("catch-up.sh", c.root), 2,
           "give the clone of the channel")

    # owed.sh lifecycle, new.sh exact id matching, and addresses.sh TOML parsing.
    c.push(c.ben, *c.hail("ben", "anna.lead", "INFORMATION", re_id=req_id), "benb")
    expect("owed: an INFORMATION reply does not close a REQUEST", c.run("owed.sh", c.ben), 0,
           "REQUEST  " + req_id)
    c.push(c.ben, *c.hail("ben", "anna.lead", "WILCO", re_id=req_id), "benb")
    expect("owed: WILCO keeps a REQUEST owed and marks it REQUEST (WILCO)", c.run("owed.sh", c.ben), 0,
           "REQUEST (WILCO)  " + req_id)
    c.push(c.ben, *c.hail("ben", "anna.lead", "DONE", re_id=req_id), "benb")
    expect("owed: DONE closes the WILCO'd REQUEST", c.run("owed.sh", c.ben), 0, "nothing owed")
    q_path, q_body = c.hail("anna", "ben.lead", "QUESTION", "Ready?")
    q_id = Path(q_path).stem
    c.push(c.anna, q_path, q_body, "anna-gh")
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=c.ben)
    expect("owed: a QUESTION is owed until answered", c.run("owed.sh", c.ben), 0, "QUESTION  " + q_id)
    c.push(c.ben, *c.hail("ben", "anna.lead", "ANSWER", re_id=q_id), "benb")
    expect("owed: ANSWER closes a QUESTION", c.run("owed.sh", c.ben), 0, "nothing owed")
    seen_file = Path(c.git("rev-parse", "--git-dir", cwd=c.ben)) / "hail-seen"
    if not seen_file.is_absolute():
        seen_file = c.ben / seen_file
    seen_file.write_text("anna.lead-20261210T....Z-case..\n", encoding="utf-8")
    p_lit, b_lit = c.hail("anna", "ben.lead")
    c.push(c.anna, p_lit, b_lit, "anna-gh")
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=c.ben)
    expect("new: an id in hail-seen is matched literally, not as a regex", c.run("new.sh", c.ben, "--peek"), 0,
           Path(p_lit).stem)
    # A hail new.sh cannot read: it says so on stderr and does not remember it; readable again, it shows once.
    unreadable = c.ben / p_lit
    unreadable.chmod(0o000)
    if not os.access(str(unreadable), os.R_OK):
        expect("new: a hail it cannot read is named on stderr and not shown", c.run("new.sh", c.ben), 0,
               "new: could not read " + p_lit + "; it is not remembered, and shows next time", absent=("  file: " + p_lit,))
        unreadable.chmod(0o644)
        first, second = c.run("new.sh", c.ben), c.run("new.sh", c.ben)
        check("new: a hail it could not read is shown when it can, once, then remembered",
              first[0] == 0 and ("  file: " + p_lit) in first[1] and second[0] == 0 and Path(p_lit).stem not in second[1],
              "{} | {}".format(first[1].strip()[-200:], second[1].strip()[-200:]))
    unreadable.chmod(0o644)
    toml_with_comments = (
        'hail = 1\nedition = 3\nname = "cases"\nhost = "anna"\nsigning = "off"\n\n'
        "[owners.anna]  # host\nbots = [\n  'lead',  # main bot\n  \"helper\",\n]\n\n"
        '[owners.ben]\nbots = ["lead"] # member\n'
    )
    c.push(c.anna, "hail.toml", toml_with_comments, "anna-gh")
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=c.ben)
    expect("addresses: reads comments, single quotes and multi-line bots lists", c.run("addresses.sh", c.ben), 0,
           "anna.lead", "anna.helper", "ben.lead")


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
