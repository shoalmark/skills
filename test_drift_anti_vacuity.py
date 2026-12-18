"""Anti-vacuity and cross-skill contract tests for find-drift, prune-drift, find-unproven, and prove-unproven."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
SHOALMARK = HERE / "plugins" / "shoalmark" / "skills"
PROSE_ONLY = SHOALMARK / "prune-drift" / "prose_only.py"
SCAN_PILLARS = SHOALMARK / "find-unproven" / "scan_pillars.py"
CHECK_DELTA = SHOALMARK / "prove-unproven" / "check_delta.py"


def _git(cwd, env, *args):
    return subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
        cwd=cwd,
        env=env,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    ).stdout.strip()


def run_checks(results=None):
    if results is None:
        results = []

    def check(label, ok, detail=""):
        results.append((label, bool(ok), detail))

    # 1. Verify find-drift and prune-drift carry standalone/non-shoalmark grace paths and exact headings
    fd = (SHOALMARK / "find-drift" / "SKILL.md").read_text(encoding="utf-8")
    pd = (SHOALMARK / "prune-drift" / "SKILL.md").read_text(encoding="utf-8")
    check("find-drift supports standalone non-git folders cleanly",
          "standalone folder outside git" in " ".join(fd.split()))
    check("find-drift step 11 includes one-line count summary and issue/follow-up tracking close",
          "one-line count summary" in " ".join(fd.split())
          and "track them as issues or fix them in a follow-up commit" in " ".join(fd.split()))
    check("prune-drift step 11 includes one-line summary and issue/follow-up tracking close",
          "one-line summary of what changed" in " ".join(pd.split())
          and "track them as issues or fix them in a follow-up commit" in " ".join(pd.split()))

    # 2. Verify all relative markdown links across plugins/shoalmark/skills resolve to existing files
    broken = []
    for skill_md in sorted(SHOALMARK.glob("*/SKILL.md")):
        txt = skill_md.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", txt):
            if target.startswith(("http://", "https://", "#")):
                continue
            resolved = (skill_md.parent / target).resolve()
            if not resolved.is_file():
                broken.append(skill_md.relative_to(HERE).as_posix() + " -> " + target)
    check("every relative link in plugins/shoalmark/skills/*/SKILL.md resolves to an existing file",
          not broken, "; ".join(broken))

    # 3. End-to-end synthetic fixture proving prose_only.py, scan_pillars.py, and check_delta.py catch planted faults
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="Eval",
        GIT_AUTHOR_EMAIL="eval@example.invalid",
        GIT_COMMITTER_NAME="Eval",
        GIT_COMMITTER_EMAIL="eval@example.invalid",
    )
    with tempfile.TemporaryDirectory(prefix="drift-anti-vac-") as td:
        root = Path(td) / "repo"
        root.mkdir()
        _git(root, env, "init", "-q", "-b", "main")
        (root / "spec").mkdir()
        (root / "spec" / "rules.toml").write_text('version = 1\n[rule.r1]\ncode = "err-bad"\n', encoding="utf-8")
        (root / "app.py").write_text(
            '"""Old history docstring (decided in review 1)."""\n'
            '# Old comment: replaced in v1\n'
            'def check(x):\n'
            '    return x > 0\n',
            encoding="utf-8",
        )
        (root / "Proof.lean").write_text("theorem ok : True := by sorry\n", encoding="utf-8")
        _git(root, env, "add", ".")
        _git(root, env, "commit", "-qm", "base")
        base = _git(root, env, "rev-parse", "HEAD")

        # Scan catches Lean sorry cheat on base
        r_scan = subprocess.run(
            [sys.executable, "-I", str(SCAN_PILLARS), "HEAD", "--json"],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
        )
        scan_data = json.loads(r_scan.stdout) if r_scan.returncode == 0 else {}
        p2 = scan_data.get("pillar2", {})
        check("scan_pillars.py detects planted Lean sorry cheat on synthetic repo",
              r_scan.returncode == 0 and any("Proof.lean:1" in s for s in p2.get("sorries", [])),
              json.dumps(p2)[:400] + r_scan.stderr[:200])

        # Prune comment/docstring cleanly -> prose_only.py accepts
        (root / "app.py").write_text("def check(x):\n    return x > 0\n", encoding="utf-8")
        _git(root, env, "add", "app.py")
        _git(root, env, "commit", "-qm", "prune prose")
        pruned = _git(root, env, "rev-parse", "HEAD")
        r_po_ok = subprocess.run(
            [sys.executable, "-I", str(PROSE_ONLY), base, pruned],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
        )
        check("prose_only.py proves comment/docstring pruning is prose-only",
              r_po_ok.returncode == 0 and "app.py: prose-only" in r_po_ok.stdout,
              r_po_ok.stdout + r_po_ok.stderr)

        # Sneaky logic mutation -> prose_only.py refuses
        (root / "app.py").write_text("def check(x):\n    return x >= 0\n", encoding="utf-8")
        _git(root, env, "add", "app.py")
        _git(root, env, "commit", "-qm", "sneaky logic change")
        mutated = _git(root, env, "rev-parse", "HEAD")
        r_po_bad = subprocess.run(
            [sys.executable, "-I", str(PROSE_ONLY), pruned, mutated],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
        )
        check("prose_only.py refuses sneaky operator mutation (> to >=)",
              r_po_bad.returncode == 1 and "AST differs" in r_po_bad.stdout,
              r_po_bad.stdout + r_po_bad.stderr)

        # Close Lean sorry with a real structural theorem + #print axioms -> check_delta.py passes pillar 2
        (root / "Proof.lean").write_text(
            "theorem ok (n : Nat) : n = n := by\n"
            "  induction n with\n"
            "  | zero => exact Eq.refl 0\n"
            "  | succ k ih => exact congrArg Nat.succ ih\n"
            "#print axioms ok\n",
            encoding="utf-8",
        )
        _git(root, env, "add", "Proof.lean")
        _git(root, env, "commit", "-qm", "replace sorry with structural proof")
        fixed = _git(root, env, "rev-parse", "HEAD")
        r_delta = subprocess.run(
            [sys.executable, "-I", str(CHECK_DELTA), mutated, fixed, "--pillar", "2", "--json"],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
        )
        delta_data = json.loads(r_delta.stdout) if r_delta.stdout.strip() else {}
        check("check_delta.py passes pillar 2 when planted Lean sorry is replaced with structural proof",
              r_delta.returncode == 0 and delta_data.get("ok") is True,
              r_delta.stdout[:400] + r_delta.stderr[:200])

    return results


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    checks = run_checks()
    for label, ok, detail in checks:
        print(("  ok    " if ok else "  FAIL  ") + label)
        if not ok and detail:
            print("        " + detail)
    failures = sum(not ok for _, ok, _ in checks)
    print("\n" + ("FAILED: " + str(failures) if failures else "all green"))
    sys.exit(1 if failures else 0)
