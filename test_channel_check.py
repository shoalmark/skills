"""Cases for the hail plugin's channel check, plugins/hail/skills/open-channel/channel-check.yml.

The check's script is taken from the workflow exactly as GitHub reads it, and run against fictional pushes in a scratch
channel of three owners, with the inputs GitHub gives it: the commit before the push, the commit after, the pushing
account and whether the push was forced. Needs git, a POSIX shell and Python 3.11 or later for the check itself, as on
GitHub's runners. Reaches no network; writes only below a temporary folder.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
WORKFLOW = HERE / "plugins/hail/skills/open-channel/channel-check.yml"
INPUTS = {"BEFORE": "${{ github.event.before }}", "AFTER": "${{ github.sha }}",
          "ACTOR": "${{ github.actor }}", "FORCED": "${{ github.event.forced }}"}
HAIL_TOML = """hail = 1
edition = 3
name = "cases"
host = "anna"
signing = "off"

[owners.anna]
bots = ["lead"]

[owners.ben]
bots = ["lead", "helper"]

[owners.carl]
bots = ["lead"]
"""
FORGE_TOML = """[owners.anna]
github = ["Anna-GH"]

[owners.ben]
github = ["benb"]

[owners.carl]
github = ["carl", "carl-bot[bot]"]
"""


def _python_with_tomllib():
    candidates = [sys.executable] + [shutil.which(name) for name in ("python3.13", "python3.12", "python3.11", "python3")]
    for candidate in filter(None, candidates):
        found = subprocess.run([candidate, "-c", "import tomllib"], capture_output=True)
        if found.returncode == 0:
            return candidate
    return None


def _script(text):
    """Return the check's script as YAML reads the literal block: the indentation of its first line is removed."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "run: |")
    block = []
    indent = None
    for line in lines[start + 1:]:
        if line.strip() and indent is None:
            indent = len(line) - len(line.lstrip(" "))
        if line.strip() and len(line) - len(line.lstrip(" ")) < indent:
            break
        block.append(line[indent:] if line.strip() else "")
    run = "\n".join(block) + "\n"
    found = re.search(r"<<'CHECK'\n(.*?)\nCHECK\n", run, re.S)
    return run, (found.group(1) + "\n") if found else None


class Channel:
    def __init__(self, root, python):
        self.root, self.repo = root, root / "channel"
        self.bin = root / "bin"
        self.bin.mkdir()
        (self.bin / "python3").symlink_to(python)
        self.counter = 1000
        self.git("init", "-q", str(self.repo), cwd=root)

    def git(self, *args, cwd=None):
        result = subprocess.run(["git", "-c", "user.name=cases", "-c", "user.email=cases@example.invalid",
                                 "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", *args],
                                cwd=cwd or self.repo, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def hail(self, owner, path=None, sender=None, to="anna.lead"):
        self.counter += 1
        ident = "{}.lead-20261210T{}Z-case{:02d}".format(owner, self.counter, self.counter % 100)
        sender = sender or owner + ".lead"
        self.write(path or "hails/{}/{}.txt".format(owner, ident),
                   "hail/1\nfrom: {} cli\nto: {}\nid: {}\nre: none\nmarker: INFORMATION\n"
                   "written-against: 2026-12-10T10:00:00+00:00\nsources: 0\nA fictional line.\nend hail/1\n"
                   .format(sender, to, ident))

    def commit(self, base, change, message="a push"):
        self.git("checkout", "-q", "--detach", base)
        change()
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def check(self, script, before, after, actor, forced="false"):
        (self.root / "bad").write_text("")
        environment = {"RUNNER_TEMP": str(self.root), "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", "")}
        result = subprocess.run(["sh", str(self.root / "check.sh"), before, after, actor, forced], cwd=self.repo,
                                env=environment, capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr


def run_cases(results):
    def check(label, ok, detail=""):
        results.append((label, ok, detail))

    text = WORKFLOW.read_text(encoding="utf-8")
    run, script = _script(text)
    check("the workflow holds the check's script in its run block, between <<'CHECK' and CHECK", script is not None)
    check("the workflow passes the commit before, the commit after, the pusher and the forced flag, in that order",
          'sh "$RUNNER_TEMP/check.sh" "$BEFORE" "$AFTER" "$ACTOR" "$FORCED"' in run
          and all("{}: {}".format(name, value) in text for name, value in INPUTS.items()))
    python = _python_with_tomllib()
    check("a Python 3.11 or later is found for the check, as GitHub's runners have", python is not None,
          "none of python3.13, python3.12, python3.11 or python3 imports tomllib")
    if script is None or python is None:
        return results
    root = Path(tempfile.mkdtemp(prefix="channel-check-"))
    try:
        cases(Channel(root, python), script, check)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return results


def cases(c, script, check):
    (c.root / "check.sh").write_text(script, encoding="utf-8")

    def expect(label, before, after, actor, passes, *phrases, forced="false"):
        code, output = c.check(script, before, after, actor, forced)
        ok = (code == 0) == passes and all(phrase in output for phrase in phrases)
        check(label, ok, "exit {}; {}".format(code, " | ".join(output.strip().splitlines()[-4:])))

    def edit(path, old, new):
        target = c.repo / path
        text = target.read_text(encoding="utf-8")
        assert old in text, old
        target.write_text(text.replace(old, new, 1), encoding="utf-8")

    def opened():
        for path, body in (("hail.toml", HAIL_TOML), ("README.md", "A hail channel.\n"),
                           (".gitattributes", "* -text\n"), (".github/workflows/channel-check.yml", WORKFLOW.read_text(encoding="utf-8"))):
            c.write(path, body)

    c.git("commit", "-q", "--allow-empty", "-m", "root")
    root = c.git("rev-parse", "HEAD")
    channel = c.commit(root, opened, "the channel opens")
    legacy = c.commit(channel, lambda: (c.hail("anna"), c.hail("ben")))
    expect("a channel without forge.toml: any account passes, and is told it is not checked", channel, legacy,
           "someone", True, "::notice::")
    start = c.commit(legacy, lambda: c.write("forge.toml", FORGE_TOML), "the host adds forge.toml")
    expect("the host adds the first forge.toml: read from that push, with a warning", legacy, start, "anna-gh", True,
           "::warning::")
    expect("another owner adds a first forge.toml that lists the real host: reported", legacy, start, "benb", False,
           "forge.toml: changed by GitHub account benb, which forge.toml does not list for the host anna")
    hijack = c.commit(legacy, lambda: c.write("forge.toml", FORGE_TOML.replace('["Anna-GH"]', '["benb"]')),
                      "a non-host lists itself as host in the first forge.toml")
    expect("limit: before forge.toml exists, a non-host adding one that lists itself as host passes with a warning",
           legacy, hijack, "benb", True, "::warning::")

    own = c.commit(start, lambda: c.hail("anna"))
    expect("the host files a hail in its own folder", start, own, "anna-gh", True, "pushed by an account of its owner")
    expect("accounts compare without regard to case", start, own, "ANNA-gh", True)
    expect("another account files in the host's folder: reported", start, own, "benb", False,
           "pushed by GitHub account benb, which forge.toml does not list for anna")
    theirs = c.commit(start, lambda: c.hail("ben"))
    expect("an owner files in its own folder", start, theirs, "BenB", True)
    expect("the host files in another owner's folder: reported", start, theirs, "anna-gh", False,
           "does not list for ben")
    bot = c.commit(start, lambda: c.hail("carl"))
    expect("an owner's second account, a GitHub App, files for it", start, bot, "carl-bot[bot]", True)
    steal = lambda: edit("forge.toml", 'github = ["Anna-GH"]', 'github = ["Anna-GH", "benb"]')
    listed = c.commit(start, lambda: (steal(), c.hail("anna")))
    expect("a push that lists its own pusher: reported", start, listed, "benb", False,
           "forge.toml: changed by GitHub account benb", "does not list for anna")
    expect("an unknown pusher: reported", start, own, "", False, "the pushing GitHub account is unknown")
    expect("a pusher name is no pattern", start, own, "anna-g.", False, "does not list for anna")
    first = sorted((c.repo / "hails/anna").glob("*.txt"))[0].relative_to(c.repo).as_posix()
    edited = c.commit(start, lambda: edit(first, "A fictional line.", "A changed line."))
    expect("a filed hail changed: reported", start, edited, "anna-gh", False, "a filed hail was changed or removed")
    stray = c.commit(start, lambda: c.write("notes.md", "fictional"))
    expect("a file that is no hail: reported", start, stray, "anna-gh", False, "notes.md is neither a hail")

    # History: what stood before the push must be the history the previous run checked.
    rewrite = c.commit(start, lambda: (steal(), c.hail("anna")))
    deleted = c.commit(start, lambda: (c.repo / first).unlink())
    expect("a forced push whose commit before is gone, deleting a filed hail: reported", "1" * 40, deleted, "anna-gh",
           False, "is not in the history of main", forced="true")
    expect("a forced push whose commit before is gone, listing its pusher: reported", "1" * 40, rewrite, "benb",
           False, "is not in the history of main", forced="true")
    expect("a forced push whose commit before is still there: reported", start, own, "anna-gh", False,
           "this push was forced", forced="true")
    expect("a push that creates main again, listing its pusher: reported", "0" * 40, rewrite, "benb", False,
           "this push created main")
    side = c.commit(legacy, lambda: c.write("forge.toml", FORGE_TOML), "a side line")
    expect("a commit before that is no ancestor, the push not marked forced: reported", side, own, "anna-gh", False,
           "is not an ancestor")
    removed = c.commit(start, lambda: (c.repo / "forge.toml").unlink())
    expect("forge.toml removed by another owner: reported", start, removed, "benb", False,
           "forge.toml: changed by GitHub account benb")
    readded = c.commit(removed, lambda: (c.write("forge.toml", FORGE_TOML.replace('["Anna-GH"]', '["Anna-GH", "benb"]')),
                                         c.hail("anna")))
    expect("forge.toml added again after its removal, listing the pusher: reported", removed, readded, "benb", False,
           "forge.toml was removed before this push")
    skipped = c.commit(start, lambda: c.hail("ben"), "a push [skip ci]")
    expect("the push before asked GitHub to skip its check: reported", skipped,
           c.commit(skipped, lambda: c.hail("anna")), "anna-gh", False, "was never checked")
    trailer = c.commit(start, lambda: c.hail("ben"), "a push\n\nskip-checks: true")
    expect("the push before had a skip-checks trailer: reported", trailer,
           c.commit(trailer, lambda: c.hail("anna")), "anna-gh", False, "was never checked")

    # Reading the settings: TOML as TOML, nothing granted that it does not grant.
    tidy = c.commit(start, lambda: (edit("forge.toml", 'github = ["benb"]', "github = [  # the owner's own\n  'benb',\n] "),
                                    edit("forge.toml", "[owners.anna]", "[owners.anna]  # the host")))
    expect("comments, single quotes and a list over several lines in forge.toml are read", tidy,
           c.commit(tidy, lambda: c.hail("ben")), "benb", True)
    typed = c.commit(start, lambda: edit("forge.toml", 'github = ["benb"]', "github = [42]"))
    expect("an account that is no login: reported", typed, c.commit(typed, lambda: c.hail("ben")), "benb", False,
           "owners.ben.github must be a list of names")
    nested = c.commit(start, lambda: c.write("forge.toml", FORGE_TOML + '\n[owners.anna.extra]\ngithub = ["benb"]\n'))
    expect("a nested table grants nothing", nested, c.commit(nested, lambda: c.hail("anna")), "benb", False,
           "does not list for anna")
    smuggled = c.commit(start, lambda: edit("forge.toml", '[owners.anna]\ngithub = ["Anna-GH"]',
                                            '[owners.anna]\nnote = """\ngithub = ["benb"]\n"""\ngithub = ["Anna-GH"]'))
    expect("a list inside a multi-line string grants nothing", smuggled,
           c.commit(smuggled, lambda: c.hail("anna")), "benb", False, "does not list for anna")
    broken = c.commit(start, lambda: c.write("forge.toml", FORGE_TOML + "\n[owners.anna\n"))
    expect("a forge.toml that is not TOML: reported", broken, c.commit(broken, lambda: c.hail("ben")), "benb", False,
           "forge.toml could not be read")
    commented = c.commit(start, lambda: edit("hail.toml", '[owners.ben]\nbots = ["lead", "helper"]',
                                             '[owners.ben]\nbots = ["lead", "helper"]  # two bots'))
    expect("a comment in hail.toml keeps its addresses", commented,
           c.commit(commented, lambda: c.hail("ben")), "benb", True)

    # A hail's place and addresses, matched exactly.
    expect("a to line of .* is no address: reported", start,
           c.commit(start, lambda: c.hail("anna", to=".*")), "anna-gh", False, "to .* is not in hail.toml")
    expect("a to line of a.* (unmatched glob, regex) is no address: reported", start,
           c.commit(start, lambda: c.hail("anna", to="a.*")), "anna-gh", False, "to a.* is not in hail.toml")
    expect("a to line of -eanna.lead (grep option) is no address: reported", start,
           c.commit(start, lambda: c.hail("anna", to="-eanna.lead")), "anna-gh", False,
           "to -eanna.lead is not in hail.toml")
    expect("a to line holding only a comma: reported", start,
           c.commit(start, lambda: c.hail("anna", to=",")), "anna-gh", False, "has an empty to entry")
    expect("a to line with a trailing comma: reported", start,
           c.commit(start, lambda: c.hail("anna", to="anna.lead,")), "anna-gh", False, "has an empty to entry")
    expect("a to line holding only spaces: reported", start,
           c.commit(start, lambda: c.hail("anna", to="   ")), "anna-gh", False, "has no to address")
    expect("a from line of anna.lea. is no address: reported", start,
           c.commit(start, lambda: c.hail("anna", sender="anna.lea.")), "anna-gh", False,
           "from anna.lea. is not in hail.toml")
    expect("a to line of * is read as written: reported", start,
           c.commit(start, lambda: c.hail("anna", to="*")), "anna-gh", False, "to * is not in hail.toml")
    expect("a hail in a subfolder of its owner's folder: reported", start,
           c.commit(start, lambda: c.hail("anna", path="hails/anna/sub/anna.lead-20261210T2000Z-case00.txt")),
           "anna-gh", False, "lies below the folder of anna")
    expect("a hail to two addresses passes", start,
           c.commit(start, lambda: c.hail("anna", to="ben.lead, carl.lead")), "anna-gh", True)

    # The stated limit: a changed forge.toml is reported once; the push after reads it. audit.sh reports both.
    taken = c.commit(start, steal)
    expect("limit: another owner changing forge.toml is reported", start, taken, "benb", False,
           "forge.toml: changed by GitHub account benb")
    expect("limit: the push after reads the changed forge.toml", taken,
           c.commit(taken, lambda: c.hail("anna")), "benb", True)

    # Ordinary use raises no alarm: a run of pushes by the right accounts.
    tip, alarms = start, []
    for owner, account in (("anna", "anna-gh"), ("ben", "benb"), ("carl", "carl"), ("ben", "BENB"), ("anna", "Anna-GH")):
        after = c.commit(tip, lambda: c.hail(owner))
        code, output = c.check(script, tip, after, account)
        if code:
            alarms.append(owner + ": " + output.strip().splitlines()[-1])
        tip = after
    check("five ordinary pushes by their owners raise no alarm", not alarms, "; ".join(alarms))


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
