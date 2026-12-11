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
DATE = """#!/bin/sh
# A stand-in for date: +%s reads the stand-ins' clock; any other format prints a fixed time.
case "${1:-}" in +%s) cat "$STUB/clock" ;; *) echo "2026-12-11 12:00" ;; esac
"""


class Channel:
    def __init__(self, root):
        self.root, self.stub, self.counter = root, root / "stub", 0
        (root / "bin").mkdir()
        self.stub.mkdir()
        for name, text in (("sleep", SLEEP), ("date", DATE)):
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
        lines = ["set -e", "cd '{}'".format(clone.as_posix()), "g() { git -c user.name=cases -c user.email=cases@example.invalid "
                 "-c commit.gpgsign=false \"$@\"; }", "g pull -q --ff-only origin main"]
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
          max(c.sleeps()) == 1600 and c.sleeps()[:5] == [100, 200, 400, 800, 1600], str(c.sleeps()))
    c.fresh()
    c.watch(anna, "300", "240")
    check("backoff: the default cap is never above 3600 (300 gives 3600, not 4800)",
          max(c.sleeps()) == 3600 and c.sleeps()[:5] == [300, 600, 1200, 2400, 3600], str(c.sleeps()))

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
    check("state: kept in the clone's git folder as owner, commit, wait and quiet count",
          len(state) == 4 and state[0] == "anna" and state[2:] == ["40", "3"], " ".join(state))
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
    c.watch(anna, "--bot", "anna.lead", "10", "1")
    check("state: a watcher for another bot starts from the first wait, at the same place", c.sleeps()[:1] == [10],
          str(c.sleeps()))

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
