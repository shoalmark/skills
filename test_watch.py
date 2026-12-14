"""Cases for use-channel's watch.sh, in a scratch channel of three owners: a bare repository and three clones.

Stand-ins for sleep and date sit first on PATH: sleep records each wait, moves a clock kept in a file and returns at
once; date reads that clock for +%s. So the backoff, the cap and the ends run on the stand-ins' clock, not in real
time. A stand-in sleep can also push a hail between two fetches, hold until a file goes, or stop the watcher. Needs
git and a POSIX shell. Reaches no network; writes only below a temporary folder.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


HERE = Path(__file__).resolve().parent
WATCH = HERE / "plugins/hail/skills/use-channel/scripts/watch.sh"
HAIL_TOML = 'hail = 1\nedition = 3\nname = "cases"\nhost = "anna"\nsigning = "off"\n\n' \
            '[owners.anna]\nbots = ["lead", "helper"]\n\n[owners.ben]\nbots = ["lead"]\n\n[owners.carl]\nbots = ["lead"]\n'
SLEEP = """#!/bin/sh
# A stand-in for sleep: records the wait, moves the clock, runs the action set for this sleep, and returns.
echo "$1" >> "$STUB/sleeps"
echo $(( $(cat "$STUB/clock") + $1 )) > "$STUB/clock"
n=$(wc -l < "$STUB/sleeps" | tr -d ' ')
[ -f "$STUB/action-$n" ] && sh "$STUB/action-$n"
while [ -f "$STUB/hold" ]; do
  for real in /bin/sleep /usr/bin/sleep; do [ -x "$real" ] && { "$real" 1; break; }; done
done
if [ -f "$STUB/stop-after" ] && [ "$n" -ge "$(cat "$STUB/stop-after")" ]; then kill -INT "$PPID"; fi
exit 0
"""
GIT = """#!/bin/sh
# A stand-in for git: where $STUB/git-fail-<subcommand> is there, one call of that subcommand fails, as git does on a
# full disk: the n-th from now where the file holds n, else the next. The file is then renamed git-failed-<subcommand>;
# every other call goes to git itself.
if [ -f "$STUB/git-fail-$1" ]; then
  n=$(cat "$STUB/git-fail-$1")
  if [ -n "$n" ] && [ "$n" -gt 1 ]; then echo $(( n - 1 )) > "$STUB/git-fail-$1"; exec '{0}' "$@"; fi
  mv "$STUB/git-fail-$1" "$STUB/git-failed-$1"; echo "fatal: a stand-in failure" >&2; exit 128
fi
exec '{0}' "$@"
"""
# Stand-ins that fail or act once on cue, as the file system can: awk (a failing row filter), cat (the state moved away
# right after a read that succeeded), mktemp (no staged file) and mv (a refused rename). Each renames its cue file
# <name>-failed (or cat-moved) when it acts, unless the cue says always; every other call goes to the program itself.
AWK = """#!/bin/sh
if [ -f "$STUB/awk-fail" ]; then 'MV' "$STUB/awk-fail" "$STUB/awk-failed"; exit 2; fi
exec 'AWK' "$@"
"""
CAT = """#!/bin/sh
if [ -f "$STUB/cat-moves" ] && [ "$#" = 1 ]; then
  case "$1" in */hail-watch) 'CAT' "$1" || exit 1; 'MV' "$STUB/cat-moves" "$STUB/cat-moved"; exec 'MV' "$1" "$1.moved-away" ;; esac
fi
exec 'CAT' "$@"
"""
MKTEMP = """#!/bin/sh
if [ -f "$STUB/mktemp-fail" ]; then [ "$('CAT' "$STUB/mktemp-fail")" = always ] || 'MV' "$STUB/mktemp-fail" "$STUB/mktemp-failed"; exit 1; fi
exec 'MKTEMP' "$@"
"""
MV = """#!/bin/sh
if [ -f "$STUB/mv-fail" ]; then [ "$('CAT' "$STUB/mv-fail")" = always ] || 'MV' "$STUB/mv-fail" "$STUB/mv-failed"; echo "mv: a stand-in failure" >&2; exit 1; fi
exec 'MV' "$@"
"""
DATE = """#!/bin/sh
# A stand-in for date: +%s reads the stand-ins' clock; any other format prints a fixed time.
case "${1:-}" in +%s) cat "$STUB/clock" ;; *) echo "2026-12-11 12:00" ;; esac
"""


class Channel:
    def __init__(self, root):
        self.root, self.stub, self.counter = root, root / "stub", 0
        (root / "bin").mkdir()
        self.stub.mkdir()
        real = {k: shutil.which(k.lower()) for k in ("AWK", "CAT", "MKTEMP", "MV")}

        def fill(text):
            for k, v in real.items():
                text = text.replace("'" + k + "'", "'" + v + "'")
            return text
        for name, text in (("sleep", SLEEP), ("date", DATE), ("git", GIT.format(shutil.which("git"))), ("awk", fill(AWK)),
                           ("cat", fill(CAT)), ("mktemp", fill(MKTEMP)), ("mv", fill(MV))):
            (root / "bin" / name).write_text(text)
            (root / "bin" / name).chmod(0o755)
        self.git("init", "-q", "--bare", "origin.git", cwd=root)
        self.git("clone", "-q", "origin.git", "anna", cwd=root)
        self.anna = root / "anna"
        self.write(self.anna, "hail.toml", HAIL_TOML)
        self.write(self.anna, ".gitattributes", "* -text\n")
        self.write(self.anna, "hails/anna/anna.lead-20261211T0900Z-own001.txt",
                   self.body("anna.lead", "ben.lead", "anna.lead-20261211T0900Z-own001", "REQUEST"))
        self.write(self.anna, "hails/anna/anna.helper-20261211T0901Z-own002.txt",
                   self.body("anna.helper", "carl.lead", "anna.helper-20261211T0901Z-own002", "REQUEST"))
        self.git("add", "-A", cwd=self.anna)
        self.git("commit", "-q", "-m", "the channel opens", cwd=self.anna)
        self.git("push", "-q", "origin", "HEAD:main", cwd=self.anna)
        self.clones = {"anna": self.anna}
        for name in ("ben", "carl", "dora"):
            self.git("clone", "-q", "origin.git", name, cwd=root)
            self.clones[name] = root / name
        for name, clone in self.clones.items():
            self.git("config", "hail.owner", "anna" if name == "dora" else name, cwd=clone)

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

    @staticmethod
    def body(sender, to, ident, marker="INFORMATION", re_id="none"):
        return ("hail/1\nfrom: {} cli\nto: {}\nid: {}\nre: {}\nmarker: {}\n"
                "written-against: 2026-12-11T10:00:00+00:00\nsources: 0\nA fictional line.\nend hail/1\n"
                .format(sender, to, ident, re_id, marker))

    def hail(self, sender, to, marker="INFORMATION", re_id="none"):
        """A new hail's path and text; its id is unique in the channel."""
        self.counter += 1
        ident = "{}-20261211T{:04d}Z-case{:02d}".format(sender, 1000 + self.counter, self.counter)
        return "hails/{}/{}.txt".format(sender.split(".")[0], ident), self.body(sender, to, ident, marker, re_id)

    def push(self, clone, *hails):
        """Commit the hails in one clone and push them, as send.sh does."""
        self.git("pull", "-q", "--ff-only", "origin", "main", cwd=clone)
        for path, text in hails:
            self.write(clone, path, text)
        self.git("add", "-A", cwd=clone)
        self.git("commit", "-q", "-m", "hails", cwd=clone)
        self.git("push", "-q", "origin", "HEAD:main", cwd=clone)
        return self.git("rev-parse", "HEAD", cwd=clone)

    def act(self, at, clone, *hails, one_commit=True):
        """Have the stand-in sleep number <at> push these hails from a clone, between two fetches: in one commit, or
        in one commit each."""
        lines = ["set -e", "cd '{}'".format(clone.as_posix()), "g() { '" + shutil.which("git") + "' -c user.name=cases "
                 "-c user.email=cases@example.invalid -c commit.gpgsign=false \"$@\"; }", "g pull -q --ff-only origin main"]
        for path, text in hails:
            folder = path.rsplit("/", 1)[0]
            lines += ["mkdir -p '{}'".format(folder), "cat > '{}' <<'EOF'\n{}EOF".format(path, text)]
            if not one_commit:
                lines += ["g add -A", "g commit -q -m hail"]
        if one_commit:
            lines += ["g add -A", "g commit -q -m hails"]
        lines += ["g push -q origin HEAD:main"]
        (self.stub / "action-{}".format(at)).write_text("\n".join(lines) + "\n")

    def fresh(self, keep=False):
        """A new stand-in clock at zero, no recorded waits and no actions; each watcher's state gone unless kept."""
        for item in self.stub.iterdir():
            item.unlink()
        (self.stub / "clock").write_text("0\n")
        if not keep:
            for clone in self.clones.values():
                state = self.gitdir(clone) / "hail-watch"
                if state.exists():
                    state.unlink()

    def sleeps(self):
        path = self.stub / "sleeps"
        return [int(x) for x in path.read_text().split()] if path.exists() else []

    def env(self):
        return dict(os.environ, PATH=str(self.root / "bin") + os.pathsep + os.environ.get("PATH", ""), STUB=str(self.stub))

    def watch(self, clone, *args):
        try:
            result = subprocess.run(["sh", str(WATCH), *args], cwd=clone, env=self.env(), capture_output=True,
                                    text=True, stdin=subprocess.DEVNULL, timeout=60)
        except subprocess.TimeoutExpired:
            return -9, "", "the watcher did not end within 60 seconds"
        return result.returncode, result.stdout, result.stderr

    def gitdir(self, clone):
        return Path(self.git("rev-parse", "--absolute-git-dir", cwd=clone))


def run_cases(results):
    def check(label, ok, detail=""):
        results.append((label, ok, detail))

    missing = [tool for tool in ("git", "sh") if not shutil.which(tool)]
    check("git and a POSIX shell are on PATH", not missing, "missing: " + ", ".join(missing))
    if missing:
        return results
    root = Path(tempfile.mkdtemp(prefix="watch-"))
    try:
        cases(Channel(root), check)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return results


def cases(c, check):
    def expect(label, outcome, code, *phrases, absent=(), waits=None):
        got, out, err = outcome
        ok = got == code and all(p in out + err for p in phrases) and not any(p in out + err for p in absent)
        if waits is not None:
            ok = ok and c.sleeps() == waits
        check(label, ok, "exit {}; waits {}; {}".format(got, c.sleeps(), " | ".join((out + err).strip().splitlines()[-4:])))

    anna, ben, carl, dora = (c.clones[n] for n in ("anna", "ben", "carl", "dora"))

    # Usage errors: exit 2, before anything is fetched.
    c.fresh()
    for label, args, phrase in (
            ("an unknown option", ("--every", "5"), "unknown option --every"),
            ("seconds that are not a number", ("5s",), "whole number"),
            ("seconds above 3600", ("3601",), "from 1 to 3600"),
            ("a cap above 3600", ("--cap", "3601", "60"), "at most 3600"),
            ("a cap below the seconds", ("--cap", "30", "60"), "at least the seconds"),
            ("a bot of another owner", ("--bot", "ben.lead"), "not a bot of this clone's owner"),
            ("a bot not in hail.toml", ("--bot", "anna.nobody"), "not in hail.toml"),
            ("a third number", ("60", "5", "7"), "too many arguments")):
        expect("usage: " + label + " exits 2", c.watch(anna, *args), 2, phrase, waits=[])

    # The doubling after two quiet fetches, and the run's end when nothing came.
    c.fresh()
    expect("backoff: quiet fetches wait 60, then double from the second: 120, 240, 480; the run ends quiet, exit 3",
           c.watch(anna, "60", "10"), 3, "ended after 10 minute(s)", absent=("HAIL",), waits=[60, 120, 240, 480])

    # The cap: given, and by default 16 times the first wait, never above 3600.
    c.fresh()
    expect("backoff: --cap 40 holds the wait at 40", c.watch(anna, "--cap", "40", "10", "5"), 3,
           waits=[10, 20, 40, 40, 40, 40, 40, 40, 40])
    c.fresh()
    c.watch(anna, "100", "120")
    check("backoff: the default cap is 16 times the first wait (1600 for 100)",
          max(c.sleeps() or [0]) == 1600 and c.sleeps()[:5] == [100, 200, 400, 800, 1600], str(c.sleeps()))
    c.fresh()
    c.watch(anna, "300", "240")
    check("backoff: the default cap is never above 3600 (300 gives 3600, not 4800)",
          max(c.sleeps() or [0]) == 3600 and c.sleeps()[:5] == [300, 600, 1200, 2400, 3600], str(c.sleeps()))

    # A new hail for this watcher resets the wait and prints one line; exit 0.
    c.fresh()
    path, text = c.hail("ben.lead", "anna.lead")
    ident = Path(path).stem
    c.act(3, ben, (path, text), c.hail("carl.lead", "ben.lead"), one_commit=False)
    outcome = c.watch(anna, "10", "3")
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=ben)
    added = c.git("log", "--format=%H", "--diff-filter=A", "-1", "--", path, cwd=ben)[:8]
    check("a new hail: a later commit came in the same fetch", added != c.git("rev-parse", "HEAD", cwd=ben)[:8], added)
    line = "HAIL INFORMATION {} from ben.lead to anna.lead re none: {} @ {}".format(ident, path, added)
    expect("a new hail: one line, HAIL <marker> <id> from <from> to <to> re <re>: <path> @ <commit>; exit 0",
           outcome, 0, line)
    check("a new hail: the wait goes back to the first one (10, 20, 40, then 10)", c.sleeps()[:5] == [10, 20, 40, 10, 10],
          str(c.sleeps()))
    check("a new hail: the line is the run's only output on stdout but the end",
          outcome[1].strip().splitlines()[:1] == [line], outcome[1])

    # A hail of its own: never shown, and the wait goes back to the first one.
    c.fresh()
    c.act(3, anna, c.hail("anna.lead", "ben.lead", re_id="anna.lead-20261211T0900Z-own001"))
    expect("an own hail, a follow-up to its own: not shown, and the run ends quiet, exit 3", c.watch(anna, "10", "3"), 3, absent=("HAIL",))
    check("an own hail: the wait goes back to the first one (10, 20, 40, then 10)", c.sleeps()[:5] == [10, 20, 40, 10, 10],
          str(c.sleeps()))

    # Hails between other bots: not shown, and no reset.
    c.fresh()
    c.act(3, carl, c.hail("carl.lead", "ben.lead"))
    expect("a hail between other owners: not shown, no reset (10, 20, 40, 80)", c.watch(anna, "10", "3"), 3,
           absent=("HAIL",), waits=[10, 20, 40, 80, 160])

    # --bot: its own address and the answers to its own hails, nothing for the owner's other bot.
    c.fresh()
    to_helper, to_lead = c.hail("ben.lead", "anna.helper"), c.hail("ben.lead", "anna.lead")
    answer = c.hail("ben.lead", "anna.helper", "DONE", re_id="anna.lead-20261211T0900Z-own001")
    between = c.hail("carl.lead", "ben.lead")
    helpers = c.hail("ben.lead", "carl.lead", "ANSWER", re_id="anna.helper-20261211T0901Z-own002")
    c.act(1, ben, to_helper, to_lead, answer, between, helpers)
    got, out, err = c.watch(anna, "--bot", "anna.lead", "10", "1")
    shown = [x.split()[2] for x in out.splitlines() if x.startswith("HAIL ")]
    check("--bot anna.lead: shows the hail to it and the answer to its own hail, not the answer to its fellow's",
          got == 0 and shown == sorted([Path(to_lead[0]).stem, Path(answer[0]).stem]), out + err)
    c.fresh()
    more = (c.hail("ben.lead", "anna.helper"), c.hail("ben.lead", "anna.lead"), c.hail("carl.lead", "ben.lead"),
            c.hail("ben.lead", "carl.lead", re_id="anna.lead-20261211T0900Z-own001"))
    c.act(1, ben, *more)
    got, out, err = c.watch(anna, "10", "1")
    shown = [x.split()[2] for x in out.splitlines() if x.startswith("HAIL ")]
    check("without --bot: every bot of the owner and the answers to their hails, not hails between others",
          got == 0 and shown == sorted([Path(more[0][0]).stem, Path(more[1][0]).stem, Path(more[3][0]).stem]), out + err)
    c.fresh()
    c.act(1, anna, c.hail("anna.helper", "anna.lead"))
    got, out, err = c.watch(anna, "--bot", "anna.lead", "10", "1")
    check("--bot anna.lead: a hail from the owner's other bot to it is shown", got == 0 and "from anna.helper" in out,
          out + err)

    # The state carries over a restart: the place and the wait.
    c.fresh()
    c.watch(anna, "10", "1")
    kept = c.gitdir(anna) / "hail-watch"
    state = kept.read_text().split() if kept.exists() else []
    check("state: kept in the clone's git folder as owner, commit, wait, quiet count and its mark, owner-wide",
          len(state) == 5 and state[0] == "anna" and state[2:] == ["40", "3", "owner-wide"], " ".join(state))
    check("state: never in the working tree (git status is clean)", c.git("status", "--porcelain", cwd=anna) == "",
          c.git("status", "--porcelain", cwd=anna))
    waiting = c.hail("ben.lead", "anna.lead")
    c.push(ben, waiting)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    c.fresh(keep=True)
    got, out, err = c.watch(anna, "10", "1")
    check("state: a watcher started again shows what came while none ran, also when pulled meanwhile", Path(waiting[0]).stem in out, out + err)
    first = c.sleeps()[:1]
    c.fresh(keep=True)
    c.watch(anna, "10", "1")
    check("state: a watcher started again carries on with the wait it had (40 doubles to 80 at once)",
          first == [10] and c.sleeps()[:1] == [80], "{} then {}".format(first, c.sleeps()))
    c.fresh(keep=True)
    before = kept.read_text() if kept.exists() else ""
    got, out, err = c.watch(anna, "--bot", "anna.lead", "10", "1")
    check("state: a watcher for one bot does not take the owner-wide row: exit 2, the file kept, nothing fetched",
          got == 2 and err.startswith("watch: its place is unknown: ") and c.sleeps() == []
          and (kept.read_text() if kept.exists() else "") == before, "exit {}; {}".format(got, err.strip()))

    # A restart whose saved place cannot be checked once: the saved place is kept, nothing is written
    # while it is not taken up, one stderr line says why, the wait is at its floor; the hail already in the head shows.
    c.fresh()
    kept = c.gitdir(anna) / "hail-watch"
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    kept.write_text("anna {} 40 2\n".format(old))
    (c.stub / "git-fail-cat-file").write_text("")
    (c.stub / "action-1").write_text("cp '{}' '{}'\n".format(kept.as_posix(), (c.stub / "state-at-1").as_posix()))
    got, out, err = c.watch(anna, "10", "1")
    failed = [x for x in err.splitlines() if x.startswith("watch: could not take up the saved place at ")]
    shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(pending[0]).stem in x]
    check("restart: a saved place whose check fails is kept: one stderr line says why, then the pending hail shows, once",
          got == 0 and (c.stub / "git-failed-cat-file").exists() and len(failed) == 1 and len(err.splitlines()) == 1
          and "(git cat-file of the saved place " + old + " failed); trying again" in failed[0] and len(shown) == 1,
          "exit {}; {}".format(got, " | ".join((out + err).strip().splitlines())))
    at1 = (c.stub / "state-at-1").read_text() if (c.stub / "state-at-1").exists() else ""
    check("restart: while the saved place is not taken up, the state is not written, and the wait is at its floor",
          at1 == "anna {} 40 2\n".format(old) and c.sleeps()[:1] == [10], "{!r}; {}".format(at1, c.sleeps()))

    # A state file it cannot read: the same, until it can.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    kept.write_text("anna {} 10 0\n".format(old))
    kept.chmod(0o000)
    if not os.access(str(kept), os.R_OK):
        (c.stub / "action-1").write_text("chmod 644 '{}'\n".format(kept.as_posix()))
        got, out, err = c.watch(anna, "10", "1")
        failed = [x for x in err.splitlines() if x.startswith("watch: could not take up the saved place at ")]
        shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(pending[0]).stem in x]
        check("restart: a state file it cannot read is not taken for none: one stderr line, then the pending hail, once",
              got == 0 and len(failed) == 1 and "could not be read); trying again" in failed[0] and len(shown) == 1,
              "exit {}; {}".format(got, " | ".join((out + err).strip().splitlines())))
    kept.chmod(0o644)

    # Each address watched keeps its own place: the owner's watcher starts at its own line, not at a later line that
    # a watcher for one bot wrote, and leaves that line as it was.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    other = c.hail("ben.lead", "anna.helper")
    c.push(ben, other)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    newer = c.git("rev-parse", "HEAD", cwd=anna)
    kept.write_text("anna.lead {} 10 0\nanna {} 10 0\n".format(newer, old))
    got, out, err = c.watch(anna, "10", "1")
    shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(other[0]).stem in x]
    check("restart: each address keeps its own place: the owner's watcher shows a hail past its own line, once",
          got == 0 and len(shown) == 1, "exit {}; {}".format(got, " | ".join((out + err).strip().splitlines())))
    lines = kept.read_text().splitlines() if kept.exists() else []
    check("restart: each address keeps its own place: another address's line is left as it was",
          "anna.lead {} 10 0".format(newer) in lines and sum(x.startswith("anna ") for x in lines) == 1, " | ".join(lines))

    # A state file with no row that covers the address watched. Its place is unknown: the file is
    # left as it is, one stderr line says so and names --from and --from-head, and the watcher exits 2 at once.
    def unknown(label, rows, *args):
        c.fresh()
        old = c.git("rev-parse", "HEAD", cwd=anna)
        hail = c.hail("ben.lead", "anna.helper")
        c.push(ben, hail)
        c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
        kept.write_text(rows.format(old=old))
        got, out, err = c.watch(anna, *(args + ("10", "1")))
        lines = err.splitlines()
        check("unknown place: " + label + ": the file is left as it is, one stderr line, exit 2, nothing shown",
              got == 2 and len(lines) == 1 and lines[0].startswith("watch: its place is unknown: ")
              and "--from <commit>" in lines[0] and "--from-head" in lines[0] and kept.read_text() == rows.format(old=old)
              and "HAIL " not in out and c.sleeps() == [],
              "exit {}; {}; file {!r}".format(got, " | ".join((out + err).strip().splitlines()), kept.read_text()))
        return old, hail
    unknown("a v1.3.0 file, a row for another address", "anna.lead {old} 10 0\n", "--bot", "anna.helper")
    unknown("a file of an earlier 1.4.0 build, rows for other addresses without a mark", "anna.lead {old} 10 0\nanna {old} 10 0\n",
            "--bot", "anna.helper")
    unknown("a 1.4.0 file with a row for one other bot only", "anna.lead {old} 10 0 bot\n")
    old, hail = unknown("an empty file", "")
    got, out, err = c.watch(anna, "--from", old, "10", "1")
    rows = kept.read_text().splitlines()
    check("unknown place: --from <commit> shows every hail since that commit, once, and writes its own row",
          got == 0 and sum(Path(hail[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1
          and len(rows) == 1 and rows[0].startswith("anna ") and rows[0].endswith(" owner-wide"),
          "exit {}; {}; {}".format(got, " | ".join((out + err).strip().splitlines()), rows))
    unknown("a file of blanks", "  \n\t\n")
    got, out, err = c.watch(anna, "--from-head", "10", "1")
    rows = kept.read_text().splitlines()
    head = c.git("rev-parse", "HEAD", cwd=anna)
    check("unknown place: --from-head starts at the head and writes its own row",
          got == 3 and "HAIL " not in out and rows == ["anna {} 40 3 owner-wide".format(head)],
          "exit {}; {}; {}".format(got, " | ".join((out + err).strip().splitlines()), rows))

    # An owner-wide watcher reads past a hail from the owner's own bot to another of its bots (it never
    # shows hails the owner sent), and writes its owner-wide row there. A watcher for that other bot takes its place
    # from its own row only: it finds none, says its place is unknown, exits 2 and leaves the file; with --from the
    # earlier commit it shows the hail, once, and writes its own row beside the owner-wide one.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    sibling = c.hail("anna.lead", "anna.helper")
    c.act(1, anna, sibling)
    got, out, err = c.watch(anna, "10", "1")
    before = kept.read_text() if kept.exists() else ""
    c.fresh(keep=True)
    got2, out2, err2 = c.watch(anna, "--bot", "anna.helper", "10", "1")
    check("own row only: a watcher for one bot does not take the owner-wide row: its place is unknown, exit 2, file kept",
          got == 3 and "HAIL " not in out and before.endswith(" owner-wide\n") and got2 == 2
          and err2.startswith("watch: its place is unknown: ") and (kept.read_text() if kept.exists() else "") == before,
          "exit {} then {}; {}; {!r}".format(got, got2, " | ".join((out2 + err2).strip().splitlines()), before))
    c.fresh(keep=True)
    got, out, err = c.watch(anna, "--bot", "anna.helper", "--from", old, "10", "1")
    rows = kept.read_text().splitlines() if kept.exists() else []
    check("own row only: with --from the earlier commit, the bot's hail from its sibling shows, once, and both rows stay",
          got == 0 and sum(Path(sibling[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1
          and len(rows) == 2 and rows[0] == before.strip() and rows[1].startswith("anna.helper ") and rows[1].endswith(" bot"),
          "exit {}; {}; {}".format(got, " | ".join((out + err).strip().splitlines()), rows))

    # Git cannot name the clone's git folder at start. One stderr line names the command; it tries again
    # after the first wait, before it takes the lock or touches the state; then the pending hail shows once.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    kept.write_text("anna {} 10 0 owner-wide\n".format(old))
    (c.stub / "git-fail-rev-parse").write_text("2\n")
    lock = c.gitdir(anna) / "hail-watch.lock"
    (c.stub / "action-1").write_text("[ -e '{}' ] && echo held > '{}'\ncp '{}' '{}'\n".format(
        lock.as_posix(), (c.stub / "lock-at-1").as_posix(), kept.as_posix(), (c.stub / "state-at-1").as_posix()))
    got, out, err = c.watch(anna, "10", "1")
    lines = err.splitlines()
    shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(pending[0]).stem in x]
    at1 = (c.stub / "state-at-1").read_text() if (c.stub / "state-at-1").exists() else ""
    check("start: git cannot name the git folder: one stderr line names the command, then the pending hail shows, once",
          got == 0 and (c.stub / "git-failed-rev-parse").exists() and len(lines) == 1
          and lines[0].endswith("(git rev-parse --absolute-git-dir failed); trying again") and len(shown) == 1,
          "exit {}; {}".format(got, " | ".join((out + err).strip().splitlines())))
    check("start: git cannot name the git folder: it waits the first wait, the lock not taken and the state untouched",
          c.sleeps()[:1] == [10] and not (c.stub / "lock-at-1").exists() and at1 == "anna {} 10 0 owner-wide\n".format(old),
          "{}; lock at 1: {}; {!r}".format(c.sleeps(), (c.stub / "lock-at-1").exists(), at1))
    plain = c.root / "not-a-clone"
    plain.mkdir()
    c.fresh()
    got, out, err = c.watch(plain, "10", "1")
    check("start: outside a clone of the channel it still refuses at once, exit 2",
          got == 2 and "run this inside your clone of the channel" in err and c.sleeps() == [],
          "exit {}; {}".format(got, (out + err).strip()))

    # A state path that is a link. A dangling link is a path that exists: it is kept, reported and tried
    # again at the first wait; once it can be read, its own row is taken and the pending hail shows once.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    target = c.root / "state-target"
    if target.exists():
        target.rename(c.root / "state-target-old-{}".format(c.counter))
    kept.symlink_to(target)
    (c.stub / "action-1").write_text("[ -L '{0}' ] && echo link > '{1}'\nprintf 'anna {2} 10 0 owner-wide\\n' > '{3}'\n".format(
        kept.as_posix(), (c.stub / "link-at-1").as_posix(), old, target.as_posix()))
    got, out, err = c.watch(anna, "10", "1")
    lines = err.splitlines()
    shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(pending[0]).stem in x]
    check("a state link: a dangling one is kept, one stderr line says it could not be read, then the pending hail, once",
          got == 0 and len(lines) == 1 and "could not be read); trying again" in lines[0] and len(shown) == 1
          and (c.stub / "link-at-1").exists() and c.sleeps()[:1] == [10],
          "exit {}; {}; {}".format(got, " | ".join((out + err).strip().splitlines()), c.sleeps()))
    if kept.is_symlink() or kept.exists():
        kept.rename(c.root / "state-moved-{}".format(c.counter))
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    target = c.root / "state-target-2"
    target.write_text("anna {} 10 0 owner-wide\n".format(old))
    kept.symlink_to(target)
    got, out, err = c.watch(anna, "10", "1")
    shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(pending[0]).stem in x]
    check("a state link: one to a file with its own row is read through, and the pending hail shows, once",
          got == 0 and err == "" and len(shown) == 1, "exit {}; {}".format(got, " | ".join((out + err).strip().splitlines())))
    head = c.git("rev-parse", "HEAD", cwd=anna)
    check("a state link: the first write puts a file with its own row in the link's place and leaves the target as it was",
          not kept.is_symlink() and kept.read_text().startswith("anna {} ".format(head))
          and target.read_text() == "anna {} 10 0 owner-wide\n".format(old),
          "link: {}; {!r}; target {!r}".format(kept.is_symlink(), kept.read_text() if kept.exists() else "", target.read_text()))

    # These cases read and set aside only what they made, and only where it is still there: a break may have moved
    # or replaced it, and the case must then fail, not crash.
    def text(path):
        return path.read_text() if path.is_file() else ""

    def aside(path, name):
        if path.exists() or path.is_symlink():
            path.rename(c.root / "{}-{}".format(name, c.counter))

    # A write that fails: the staged file cannot be made (mktemp fails, as on a full disk) or the rename
    # over the state is refused (mv fails), here in every round. The state stays as it was, one stderr line says so in
    # each round, nothing staged is left, and the watcher goes on waiting and shows the pending hail, once.
    def write_fails(label, cue):
        c.fresh()
        old = c.git("rev-parse", "HEAD", cwd=anna)
        pending = c.hail("ben.lead", "anna.lead")
        c.push(ben, pending)
        c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
        rows = "anna.lead {0} 10 0 bot\nanna {0} 10 0 owner-wide\n".format(old)
        kept.write_text(rows)
        (c.stub / cue).write_text("always\n")
        got, out, err = c.watch(anna, "10", "1")
        said = [x for x in err.splitlines() if x.startswith("watch: could not write its state at ")]
        left = sorted(p.name for p in c.gitdir(anna).iterdir() if p.name.startswith("hail-watch.") and p.name != "hail-watch.lock")
        check("state: " + label + ": the state stays as it was, one stderr line in each round, nothing staged is left, "
              "the watcher goes on waiting, and the pending hail shows, once",
              got == 0 and text(kept) == rows and len(said) == len(c.sleeps()) and len(c.sleeps()) >= 3 and left == []
              and len(err.splitlines()) == len(said)
              and sum(Path(pending[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1,
              "exit {}; waits {}; {!r}; left {}; {}".format(got, c.sleeps(), text(kept), left,
                                                             " | ".join((out + err).strip().splitlines())[-300:]))
    write_fails("where the staged file cannot be made (mktemp fails)", "mktemp-fail")
    write_fails("where the rename over it is refused (mv fails)", "mv-fail")

    # A rename refused once: that round keeps the state as it was (seen after the first wait), and the next round
    # writes it, the other address's row kept.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    rows = "anna.lead {0} 10 0 bot\nanna {0} 10 0 owner-wide\n".format(old)
    kept.write_text(rows)
    (c.stub / "mv-fail").write_text("")
    (c.stub / "action-1").write_text("cp '{}' '{}'\n".format(kept.as_posix(), (c.stub / "state-at-1").as_posix()))
    got, out, err = c.watch(anna, "10", "1")
    at1 = (c.stub / "state-at-1").read_text() if (c.stub / "state-at-1").exists() else ""
    lines = text(kept).splitlines()
    head = c.git("rev-parse", "HEAD", cwd=anna)
    check("state: a rename refused once keeps the state for that round, one stderr line, and the next round writes it, "
          "the other address's row kept",
          got == 0 and (c.stub / "mv-failed").exists() and at1 == rows and len(err.splitlines()) == 1
          and "could not write its state" in err and len(c.sleeps()) >= 3
          and "anna.lead {} 10 0 bot".format(old) in lines and any(x.startswith("anna {} ".format(head)) for x in lines),
          "exit {}; waits {}; at 1 {!r}; {}; {}".format(got, c.sleeps(), at1, lines, " | ".join((out + err).strip().splitlines())))

    # A hail-watch.new left in the git folder, here a link to the state link's own target, is never
    # written through: the staged file is made new by mktemp, so the target stays as it was and the link is left.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    target = c.root / "state-target-3"
    target.write_text("anna {} 10 0 owner-wide\n".format(old))
    kept.symlink_to(target)
    stale = c.gitdir(anna) / "hail-watch.new"
    aside(stale, "hail-watch.new-left")
    stale.symlink_to(target)
    got, out, err = c.watch(anna, "10", "1")
    head = c.git("rev-parse", "HEAD", cwd=anna)
    check("state: a hail-watch.new link to the state's target is not written through: the target stays as it was, the "
          "link is left, the state is written, and the pending hail shows, once",
          got == 0 and err == "" and text(target) == "anna {} 10 0 owner-wide\n".format(old)
          and stale.is_symlink() and os.readlink(str(stale)) == str(target)
          and not kept.is_symlink() and text(kept).startswith("anna {} ".format(head))
          and sum(Path(pending[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1,
          "exit {}; target {!r}; link {}; {}".format(got, text(target), stale.is_symlink(),
                                                     " | ".join((out + err).strip().splitlines())[-300:]))
    aside(stale, "hail-watch.new-moved")
    aside(kept, "state-moved-3")

    # Decide once: the state path is tested once. Here it is moved away right after a read that
    # succeeded (a stand-in cat reads it whole, then moves it): the row read is used, so the start is at its own
    # place, never the head, and the pending hail shows, once.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    kept.write_text("anna {} 10 0 owner-wide\n".format(old))
    (c.stub / "cat-moves").write_text("")
    got, out, err = c.watch(anna, "10", "1")
    moved = c.gitdir(anna) / "hail-watch.moved-away"
    check("decide once: a state moved away right after a read that succeeded: the row read is used, nothing on stderr, "
          "and the pending hail shows, once",
          got == 0 and err == "" and (c.stub / "cat-moved").exists() and moved.exists()
          and text(moved) == "anna {} 10 0 owner-wide\n".format(old)
          and sum(Path(pending[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1,
          "exit {}; moved: {}; {}".format(got, (c.stub / "cat-moved").exists(), " | ".join((out + err).strip().splitlines())))
    aside(moved, "state-moved-away")

    # A regular file only: a state path that is not a regular file (here a FIFO, whose read would block
    # with no writer) is kept, one stderr line in each round says so, nothing is read or written, and the start is
    # tried again at the first wait; a run of one minute ends quiet, exit 3.
    c.fresh()
    aside(kept, "state-before-fifo")
    os.mkfifo(str(kept))
    got, out, err = c.watch(anna, "10", "1")
    try:
        os.close(os.open(str(kept), os.O_WRONLY | os.O_NONBLOCK))
    except OSError:
        pass
    said = [x for x in err.splitlines() if x.startswith("watch: could not take up the saved place") and "is not a regular file" in x]
    check("a regular file only: a FIFO at the state path is kept, one stderr line in each round, tried again at the "
          "first wait, nothing shown, exit 3",
          got == 3 and kept.is_fifo() and len(said) == 6 and len(err.splitlines()) == 6 and c.sleeps() == [10] * 6
          and "HAIL " not in out,
          "exit {}; fifo {}; waits {}; {}".format(got, kept.is_fifo(), c.sleeps(), " | ".join((out + err).strip().splitlines())[-300:]))
    aside(kept, "state-fifo")

    # No masked status: the row filter fails (a stand-in awk, once). The state is kept, one stderr line
    # says its rows could not be read, the start is tried again at the first wait; then its own row is used, the
    # pending hail shows once, and the other address's row is kept.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    rows = "anna.lead {0} 10 0 bot\nanna {0} 10 0 owner-wide\n".format(old)
    kept.write_text(rows)
    (c.stub / "awk-fail").write_text("")
    (c.stub / "action-1").write_text("cp '{}' '{}'\n".format(kept.as_posix(), (c.stub / "state-at-1").as_posix()))
    got, out, err = c.watch(anna, "10", "1")
    at1 = (c.stub / "state-at-1").read_text() if (c.stub / "state-at-1").exists() else ""
    lines = text(kept).splitlines()
    check("filter status: a failing row filter keeps the state, one stderr line, and the start is tried again at the "
          "first wait",
          (c.stub / "awk-failed").exists() and len(err.splitlines()) == 1 and "(the rows of " in err
          and "could not be read); trying again" in err and c.sleeps()[:1] == [10] and at1 == rows,
          "waits {}; at 1 {!r}; {}".format(c.sleeps(), at1, " | ".join((out + err).strip().splitlines())))
    check("filter status: then its own row is used, the pending hail shows, once, and the other address's row is kept",
          got == 0 and sum(Path(pending[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1
          and "anna.lead {} 10 0 bot".format(old) in lines and sum(x.startswith("anna ") for x in lines) == 1,
          "exit {}; {}; {}".format(got, lines, " | ".join((out + err).strip().splitlines())))

    # The rows reach both row filters by a here-document, not a printf pipe. A copy of watch.sh with a printf that
    # fails once on a call that carries rows (a function put before the script) keeps the other address's row: the filter is not fed by printf, and a write group that loses it is written again next round.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    rows = "anna.lead {0} 10 0 bot\nanna {0} 10 0 owner-wide\n".format(old)
    kept.write_text(rows)
    shim = ('printf() { case "$*" in *owner-wide*) if [ -f "$STUB/printf-fail" ]; then mv "$STUB/printf-fail" '
            '"$STUB/printf-failed"; return 1; fi ;; esac; command printf "$@"; }\n')
    copy = c.root / "watch-printf-{}.sh".format(c.counter)
    copy.write_text(WATCH.read_text().replace("set -eu\n", "set -eu\n" + shim, 1))
    (c.stub / "printf-fail").write_text("")
    try:
        run = subprocess.run(["sh", str(copy), "10", "1"], cwd=anna, env=c.env(), capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=60)
        got, out, err = run.returncode, run.stdout, run.stderr
    except subprocess.TimeoutExpired:
        got, out, err = -9, "", "the watcher did not end within 60 seconds"
    lines = text(kept).splitlines()
    head = c.git("rev-parse", "HEAD", cwd=anna)
    check("printf: a printf that fails once on the rows does not lose the other address's row, and the pending hail "
          "shows, once",
          got == 0 and (c.stub / "printf-failed").exists() and "anna.lead {} 10 0 bot".format(old) in lines
          and any(x.startswith("anna {} ".format(head)) for x in lines)
          and sum(Path(pending[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1,
          "exit {}; fired {}; {}; {}".format(got, (c.stub / "printf-failed").exists(), lines,
                                             " | ".join((out + err).strip().splitlines())[-300:]))
    aside(copy, "watch-printf-moved")

    # --from with an empty or blank value, a value that is not a commit, or given with --from-head: a
    # usage error, exit 2, before the state is touched or anything is fetched; the hail stays to be shown.
    c.fresh()
    old = c.git("rev-parse", "HEAD", cwd=anna)
    pending = c.hail("ben.lead", "anna.lead")
    c.push(ben, pending)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=anna)
    for label, args, phrase in (("an empty --from", ("--from", ""), "not an empty value"),
                                ("a blank --from", ("--from", " \t"), "not an empty value"),
                                ("a --from that is not a commit", ("--from", "no-such-commit"), "--from needs a commit of this clone"),
                                ("--from with --from-head", ("--from", old, "--from-head"), "give --from or --from-head once")):
        got, out, err = c.watch(anna, *(args + ("10", "1")))
        check("baseline: " + label + " is refused, exit 2, nothing read, fetched or written",
              got == 2 and phrase in err and not kept.exists() and not kept.is_symlink() and c.sleeps() == [] and "HAIL " not in out,
              "exit {}; {}".format(got, (out + err).strip()))
    got, out, err = c.watch(anna, "--from", old, "10", "1")
    check("baseline: after the refusals, --from the earlier commit still shows the pending hail, once",
          got == 0 and sum(Path(pending[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1,
          "exit {}; {}".format(got, (out + err).strip()))

    # The head cannot be resolved where no state path exists: one stderr line, nothing written, the first wait; then
    # it starts at the head and shows a hail pushed after it, once.
    c.fresh()
    (c.stub / "git-fail-rev-parse").write_text("3\n")
    (c.stub / "action-1").write_text("[ -e '{}' ] && echo state > '{}'\n".format(kept.as_posix(), (c.stub / "state-at-1").as_posix()))
    later = c.hail("ben.lead", "anna.lead")
    c.act(2, ben, later)
    got, out, err = c.watch(anna, "10", "1")
    lines = err.splitlines()
    check("start: the head cannot be resolved: one stderr line, nothing written, the first wait, then a later hail, once",
          got == 0 and len(lines) == 1 and lines[0].endswith("(git rev-parse HEAD failed); trying again")
          and not (c.stub / "state-at-1").exists() and c.sleeps()[:1] == [10]
          and sum(Path(later[0]).stem in x for x in out.splitlines() if x.startswith("HAIL ")) == 1,
          "exit {}; {}; {}".format(got, " | ".join((out + err).strip().splitlines()), c.sleeps()))

    # Its own row's place is not a commit: kept, reported each round, nothing shown or written, to the run's end.
    c.fresh()
    kept.write_text("anna not-a-commit 10 0 owner-wide\n")
    got, out, err = c.watch(anna, "10", "1")
    lines = err.splitlines()
    check("start: its own row's place is not a commit: kept, one line each round, nothing shown or written, exit 3",
          got == 3 and lines and all("is not a commit); trying again" in x for x in lines) and "HAIL " not in out
          and kept.read_text() == "anna not-a-commit 10 0 owner-wide\n",
          "exit {}; {} lines; {!r}".format(got, len(lines), kept.read_text()))
    # Its own row's place is no readable commit, in either spelling (not a commit, or a commit git cannot read): each
    # of its lines also names --from <commit> and --from-head, as the line for an unknown place does.
    c.fresh()
    kept.write_text("anna {} 10 0 owner-wide\n".format("0" * 40))
    got, out, err = c.watch(anna, "10", "1")
    unread = err.splitlines()
    check("start: its own row's place is no readable commit: each line also names --from <commit> and --from-head",
          got == 3 and lines and unread and all("--from <commit>" in x and "--from-head" in x for x in lines + unread)
          and all("(git cat-file of the saved place " + "0" * 40 + " failed); trying again" in x for x in unread),
          "exit {}; {}".format(got, " | ".join(lines + unread)))

    # The two modes and their ends.
    c.fresh()
    expect("ends: started by a script with no minutes, it ends after 10", c.watch(anna, "60"), 3,
           "ended after 10 minute(s)")
    c.fresh()
    expect("ends: with minutes given, after those", c.watch(anna, "60", "2"), 3, "ended after 2 minute(s)",
           waits=[60, 120])
    if os.name == "posix":
        import pty
        c.fresh()
        (c.stub / "stop-after").write_text("12\n")
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(str(anna))
            os.execve("/bin/sh", ["sh", str(WATCH), "60"], c.env())
        chunks = []
        while True:
            try:
                data = os.read(fd, 4096)
            except OSError:
                break
            if not data:
                break
            chunks.append(data)
        _, status = os.waitpid(pid, 0)
        code = os.WEXITSTATUS(status) if os.WIFEXITED(status) else -1
        text = b"".join(chunks).decode("utf-8", "replace")
        check("ends: on a terminal it runs past ten minutes until stopped, then exits 3 when quiet",
              code == 3 and len(c.sleeps()) == 12 and sum(c.sleeps()) > 600 and "ended after" not in text,
              "exit {}; {} waits, {} s; {}".format(code, len(c.sleeps()), sum(c.sleeps()), text.strip()[-200:]))

    # A fetch that fails: one line on stderr each time, and the run goes on to its end.
    c.fresh()
    url = c.git("remote", "get-url", "origin", cwd=dora)
    c.git("remote", "set-url", "origin", str(c.root / "missing.git"), cwd=dora)
    got, out, err = c.watch(dora, "60", "3")
    c.git("remote", "set-url", "origin", url, cwd=dora)
    failures = [x for x in err.splitlines() if x.startswith("watch: could not fetch at ")]
    check("a fetch that fails: one stderr line per fetch, and the run ends as set, exit 3",
          got == 3 and len(failures) == len(err.splitlines()) == 3 and "ended after 3 minute(s)" in out,
          "exit {}; {}".format(got, (out + err).strip()))

    # A round in which a git command fails (as on a full disk): it moves no place, shows nothing, says so once on
    # stderr and keeps its wait; the next round reads the same hails and shows the hail, once.
    for sub in ("show", "diff"):
        c.fresh()
        path, text = c.hail("ben.lead", "anna.lead")
        c.act(1, ben, (path, text))
        (c.stub / ("git-fail-" + sub)).write_text("")
        got, out, err = c.watch(anna, "10", "1")
        failed = [x for x in err.splitlines() if x.startswith("watch: could not read the channel at ")]
        shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(path).stem in x]
        check("a git {} that fails in a round: one stderr line, and the next round shows the hail, once".format(sub),
              got == 0 and (c.stub / ("git-failed-" + sub)).exists() and len(failed) == 1
              and failed[0].endswith("; trying again") and len(shown) == 1,
              "exit {}; {}".format(got, " | ".join((out + err).strip().splitlines())))
        check("a git {} that fails in a round: the wait is kept (10, 10, then 10 after the hail)".format(sub),
              c.sleeps()[:3] == [10, 10, 10], str(c.sleeps()))
        check("a git {} that fails in a round: its stderr line says which command failed".format(sub),
              len(failed) == 1 and ("(git show of " + path + " failed)" if sub == "show"
                                    else "(git diff of the new commits failed)") in failed[0], " | ".join(failed))

    # Three hails in one commit, after the wait has backed off; the git show of the second fails. The round shows
    # none and keeps its place; the wait falls to its floor; the next round shows all three, each once.
    c.fresh()
    several = [c.hail("ben.lead", "anna.lead") for _ in range(3)]
    c.act(3, ben, *several)
    (c.stub / "git-fail-show").write_text("2\n")
    got, out, err = c.watch(anna, "10", "3")
    failed = [x for x in err.splitlines() if x.startswith("watch: could not read the channel at ")]
    counts = [sum(1 for x in out.splitlines() if x.startswith("HAIL ") and Path(p).stem in x) for p, _ in several]
    check("a git show that fails for one of several hails: none passed over; the next round shows all three, each once",
          got == 0 and counts == [1, 1, 1] and len(failed) == 1 and "(git show of " + several[1][0] + " failed)" in failed[0],
          "exit {}; shown {}; {}".format(got, counts, " | ".join((out + err).strip().splitlines())))
    check("a git show that fails for one of several hails: the wait falls to its floor (10, 20, 40, then 10, 10)",
          c.sleeps()[:5] == [10, 20, 40, 10, 10], str(c.sleeps()))

    # The fetch fails in the round after a hail was pushed, with the wait backed off: one stderr line, the place kept,
    # the wait at its floor; the next round fetches and shows the hail, once.
    c.fresh()
    path, text = c.hail("ben.lead", "anna.lead")
    c.act(3, ben, (path, text))
    (c.stub / "git-fail-pull").write_text("4\n")
    got, out, err = c.watch(anna, "10", "3")
    failed = [x for x in err.splitlines() if x.startswith("watch: could not fetch at ")]
    shown = [x for x in out.splitlines() if x.startswith("HAIL ") and Path(path).stem in x]
    check("a fetch that fails in a round: one stderr line that says so, and the next round shows the hail, once",
          got == 0 and (c.stub / "git-failed-pull").exists() and len(failed) == 1
          and failed[0].endswith("(git pull failed); trying again") and len(shown) == 1 and len(err.splitlines()) == 1,
          "exit {}; {}".format(got, " | ".join((out + err).strip().splitlines())))
    check("a fetch that fails in a round: the wait falls to its floor (10, 20, 40, then 10, 10)",
          c.sleeps()[:5] == [10, 20, 40, 10, 10], str(c.sleeps()))

    # Scripts copied without their modes, as Python's zipfile unpacks them: each runs its neighbours by sh.
    bare = c.root / "no-modes"
    bare.mkdir()
    for item in WATCH.parent.iterdir():
        if item.is_file():
            shutil.copyfile(str(item), str(bare / item.name))
            (bare / item.name).chmod(0o644)
    c.fresh()
    result = subprocess.run(["sh", str(bare / "watch.sh"), "--bot", "anna.lead", "10", "1"], cwd=anna, env=c.env(),
                            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    check("scripts without their modes: watch.sh --bot runs to its end",
          result.returncode == 3 and "ended after 1 minute(s)" in result.stdout,
          "exit {}; {}".format(result.returncode, (result.stdout + result.stderr).strip()[-300:]))
    result = subprocess.run(["sh", str(bare / "who.sh")], cwd=anna, capture_output=True, text=True, timeout=60)
    check("scripts without their modes: who.sh lists the channel's addresses",
          result.returncode == 0 and "anna.lead" in result.stdout and "carl.lead" in result.stdout,
          "exit {}; {}".format(result.returncode, (result.stdout + result.stderr).strip()[-300:]))
    hail = c.root / "hail-stand-in"
    hail.write_text("#!/bin/sh\ncase \"$1\" in --version) echo 'hail 0.1.1' ;; check) echo pass ;; esac\n")
    hail.chmod(0o755)
    c.git("pull", "-q", "--ff-only", "origin", "main", cwd=ben)
    env = dict(os.environ, HAIL_BIN=str(hail), GIT_AUTHOR_NAME="cases", GIT_AUTHOR_EMAIL="cases@example.invalid",
               GIT_COMMITTER_NAME="cases", GIT_COMMITTER_EMAIL="cases@example.invalid", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="commit.gpgsign", GIT_CONFIG_VALUE_0="false")
    result = subprocess.run(["sh", str(bare / "send.sh"), "lead", "carl.lead", "INFORMATION", "none", "A line."], cwd=ben,
                            env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    c.git("fetch", "-q", "origin", cwd=ben)
    sent = c.git("log", "-1", "--format=%s", "origin/main", cwd=ben)
    check("scripts without their modes: send.sh files and pushes a hail",
          result.returncode == 0 and sent.startswith("ben.lead-") and sent.endswith(": INFORMATION to carl.lead"),
          "exit {}; {}; {}".format(result.returncode, sent, (result.stdout + result.stderr).strip()[-300:]))

    # A second watcher on one clone is refused; a lock left by a watcher that is gone is taken over.
    c.fresh()
    (c.stub / "hold").write_text("")
    first = subprocess.Popen(["sh", str(WATCH), "60", "1"], cwd=anna, env=c.env(), stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    lock = c.gitdir(anna) / "hail-watch.lock"
    for _ in range(300):
        if (lock / "pid").exists() and (c.stub / "sleeps").exists():
            break
        time.sleep(0.1)
    second = c.watch(anna, "60", "1")
    (c.stub / "hold").unlink()
    out, err = first.communicate(timeout=120)
    expect("a second watcher on one clone: refused, exit 2", second, 2, "another watcher runs on this clone")
    check("a second watcher on one clone: the first runs on to its end, then removes its lock",
          first.returncode == 3 and "ended after 1 minute(s)" in out and not lock.exists(),
          "exit {}; lock left: {}; {}".format(first.returncode, lock.exists(), (out + err).strip()))
    gone = subprocess.run(["sh", "-c", "echo $$"], capture_output=True, text=True).stdout.strip()
    if lock.exists():
        shutil.rmtree(lock)
    lock.mkdir()
    (lock / "pid").write_text(gone + "\n")
    c.fresh()
    expect("a lock left by a watcher that is gone: taken over, the run ends as set", c.watch(anna, "60", "1"), 3,
           "ended after 1 minute(s)")
    check("a lock left by a watcher that is gone: removed at the end", not lock.exists(), str(lock.exists()))

    # --blocks: each hail's lines under its line, and what is owed when it changes.
    c.fresh()
    request = c.hail("ben.lead", "anna.lead", "REQUEST")
    c.act(1, ben, request)
    got, out, err = c.watch(anna, "--blocks", "10", "1")
    lines = out.splitlines()
    at = next((i for i, x in enumerate(lines) if x.startswith("HAIL REQUEST")), None)
    check("--blocks: the hail's lines under its line, and the owed list",
          got == 0 and at is not None and lines[at + 1:at + 2] == ["  A fictional line."]
          and any(x.startswith("--- ") and x.endswith(" owed") for x in lines) and Path(request[0]).stem in out,
          out + err)
    got, out, err = c.watch(anna, "10", "1")
    check("without --blocks: no owed list and no hail lines", "owed" not in out and "  A fictional line." not in out,
          out + err)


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
