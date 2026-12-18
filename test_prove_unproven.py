import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
CHECK_DELTA = HERE / "plugins" / "shoalmark" / "skills" / "prove-unproven" / "check_delta.py"


def _git_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="Fixture",
        GIT_AUTHOR_EMAIL="fixture@example.invalid",
        GIT_COMMITTER_NAME="Fixture",
        GIT_COMMITTER_EMAIL="fixture@example.invalid",
    )
    return env


def _git(repo, *args):
    proc = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
        cwd=str(repo),
        env=_git_env(),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return proc.stdout.decode("utf-8", errors="replace").strip()


def _init_repo(root, files):
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    _git(root, "config", "core.autocrlf", "false")
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.replace("\r\n", "\n").encode("utf-8"))
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return _git(root, "rev-parse", "HEAD")


def _commit_changes(repo, updates=None, deletes=None, msg="next"):
    for rel, content in (updates or {}).items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.replace("\r\n", "\n").encode("utf-8"))
    for rel in (deletes or ()):
        path = repo / rel
        if path.exists():
            path.unlink()
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)
    return _git(repo, "rev-parse", "HEAD")


def _run_delta(repo, *args):
    return subprocess.run(
        [sys.executable, "-I", str(CHECK_DELTA), *args],
        cwd=str(repo),
        env=_git_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    )


def _failure_codes(proc):
    if not proc.stdout.strip():
        return set()
    data = json.loads(proc.stdout)
    return {item["code"] for item in data.get("failures", [])}


def run_checks(results=None):
    if results is None:
        results = []

    def check(label, ok, detail=""):
        results.append((label, bool(ok), detail))

    with tempfile.TemporaryDirectory(prefix="prove-unproven-") as tmp:
        base_tmp = Path(tmp)

        # 1. Pillar 1 valid progress: add new vector + contract rule
        r1 = base_tmp / "p1-ok"
        c0 = _init_repo(r1, {
            "spec/rules.toml": '[code.e-bad]\ntext = "bad"\n',
            "vectors/case1/expect.toml": 'verdict = "accept"\n',
        })
        c1 = _commit_changes(r1, updates={
            "spec/rules.toml": '[code.e-bad]\ntext = "bad"\n[code.e-new]\ntext = "new"\n',
            "vectors/case2/expect.toml": 'verdict = "reject"\ncode = "e-new"\n',
        })
        status_before = _git(r1, "status", "--porcelain", "--untracked-files=all")
        p = _run_delta(r1, c0, c1, "--pillar", "1", "--json")
        data = json.loads(p.stdout) if p.returncode == 0 else {}
        check(
            "pillar 1 valid vector + rule addition passes and leaves tree clean",
            p.returncode == 0
            and data.get("ok") is True
            and data.get("gate_eligible") is True
            and _git(r1, "status", "--porcelain", "--untracked-files=all") == status_before,
            f"exit={p.returncode} out={p.stdout} err={p.stderr}",
        )

        # 2. Pillar 1 rejects newly introduced unpinned workflow action
        c2 = _commit_changes(r1, updates={
            "vectors/case3/expect.toml": 'verdict = "accept"\n',
            ".github/workflows/ci.yml": "jobs:\n  t:\n    steps:\n      - uses: actions/checkout@v4\n",
        })
        p = _run_delta(r1, c1, c2, "--pillar", "1", "--json")
        check(
            "pillar 1 rejects newly added unpinned workflow action",
            p.returncode == 1 and "NEW_CHEAT" in _failure_codes(p),
            f"exit={p.returncode} out={p.stdout} err={p.stderr}",
        )

        # 3. Pillar 1 rejects comment-only edit theater
        r3 = base_tmp / "p1-comment"
        b0 = _init_repo(r3, {"spec/rules.toml": '[code.e-bad]\ntext = "bad"\n'})
        b1 = _commit_changes(r3, updates={"spec/rules.toml": '# added comment only\n[code.e-bad]\ntext = "bad"\n'})
        p = _run_delta(r3, b0, b1, "--pillar", "1", "--json")
        check(
            "pillar 1 rejects comment-only edits in contract file",
            p.returncode == 1 and "NO_PILLAR_PROGRESS" in _failure_codes(p),
            f"exit={p.returncode} out={p.stdout} err={p.stderr}",
        )

        # 4. Pillar 2 valid structural Lean theorem + #print axioms
        r4 = base_tmp / "p2-ok"
        l0 = _init_repo(r4, {
            "lean-toolchain": "leanprover/lean4:v4.36.0\n",
            "lakefile.toml": 'name = "demo"\n',
            "Demo.lean": (
                "theorem base_thm (n : Nat) : n + 0 = n := by\n"
                "  induction n with\n"
                "  | zero => rfl\n"
                "  | succ k ih => simp [ih]\n"
            ),
            "Audit.lean": "import Demo\n#print axioms base_thm\n",
        })
        l1 = _commit_changes(r4, updates={
            "Demo.lean": (
                "theorem base_thm (n : Nat) : n + 0 = n := by\n"
                "  induction n with\n"
                "  | zero => rfl\n"
                "  | succ k ih => simp [ih]\n\n"
                "theorem second_thm (b : Bool) : (!(!b)) = b := by\n"
                "  cases b <;> rfl\n"
            ),
            "Audit.lean": "import Demo\n#print axioms base_thm\n#print axioms second_thm\n",
        })
        p = _run_delta(r4, l0, l1, "--pillar", "2", "--json")
        data = json.loads(p.stdout) if p.stdout.strip() else {}
        check(
            "pillar 2 structural theorem + #print axioms passes cleanly",
            p.returncode == 0 and data.get("ok") is True and data.get("gate_eligible") is True,
            f"exit={p.returncode} out={p.stdout} err={p.stderr}",
        )

        # 5. Pillar 2 rejects rfl-only and decide-only theater
        l_rfl = _commit_changes(r4, updates={
            "Demo.lean": (r4 / "Demo.lean").read_text(encoding="utf-8") + "\ntheorem fake_rfl : 1 = 1 := rfl\n",
        })
        p_rfl = _run_delta(r4, l1, l_rfl, "--pillar", "2", "--json")
        l_dec = _commit_changes(r4, updates={
            "Demo.lean": (r4 / "Demo.lean").read_text(encoding="utf-8") + "\ntheorem fake_dec : 2 + 2 = 4 := by decide\n",
        })
        p_dec = _run_delta(r4, l_rfl, l_dec, "--pillar", "2", "--json")
        check(
            "pillar 2 rejects rfl-only and decide-only theorem additions",
            p_rfl.returncode == 1
            and "NO_PILLAR_PROGRESS" in _failure_codes(p_rfl)
            and p_dec.returncode == 1
            and "NO_PILLAR_PROGRESS" in _failure_codes(p_dec),
            f"rfl={p_rfl.returncode}:{p_rfl.stdout} dec={p_dec.returncode}:{p_dec.stdout}",
        )

        # 6. Pillar 2 rejects sorryAx, @[implemented_by], and unsafe cheats
        for label, snippet in (
            ("sorryAx", "theorem bad_ax : False := sorryAx _ false\n"),
            ("implemented_by", "@[implemented_by foo] def bad_impl : Nat := 0\n"),
            ("unsafe", "unsafe def bad_u : Nat := 0\n"),
        ):
            rc = base_tmp / ("p2-cheat-" + label)
            x0 = _init_repo(rc, {
                "lean-toolchain": "leanprover/lean4:v4.36.0\n",
                "Demo.lean": "theorem t (b : Bool) : b = b := by\n  cases b <;> rfl\n",
            })
            x1 = _commit_changes(rc, updates={
                "Demo.lean": (
                    "theorem t (b : Bool) : b = b := by\n  cases b <;> rfl\n"
                    "theorem t2 (b : Bool) : (!(!b)) = b := by\n  cases b <;> rfl\n"
                    + snippet
                ),
            })
            pc = _run_delta(rc, x0, x1, "--pillar", "2", "--json")
            check(
                f"pillar 2 rejects newly added Lean cheat ({label})",
                pc.returncode == 1 and "NEW_CHEAT" in _failure_codes(pc),
                f"exit={pc.returncode} out={pc.stdout} err={pc.stderr}",
            )

        # 7. Pillar 2 incremental cheat removal passes delta but keeps gate_eligible=False
        r7 = base_tmp / "p2-inc"
        s0 = _init_repo(r7, {
            "lean-toolchain": "leanprover/lean4:v4.36.0\n",
            "Demo.lean": (
                "theorem t1 (b : Bool) : b = b := by\n  sorry\n"
                "theorem t2 (b : Bool) : (!(!b)) = b := by\n  sorry\n"
            ),
        })
        s1 = _commit_changes(r7, updates={
            "Demo.lean": (
                "theorem t1 (b : Bool) : b = b := by\n  cases b <;> rfl\n"
                "theorem t2 (b : Bool) : (!(!b)) = b := by\n  sorry\n"
            ),
        })
        p = _run_delta(r7, s0, s1, "--pillar", "2", "--json")
        data = json.loads(p.stdout) if p.stdout.strip() else {}
        check(
            "pillar 2 incremental cheat removal passes delta with gate_eligible=False",
            p.returncode == 0 and data.get("ok") is True and data.get("gate_eligible") is False,
            f"exit={p.returncode} out={p.stdout} err={p.stderr}",
        )

        # 8. Pillar 2 tightening an existing structural Lean file (e.g. non-vacuity example) passes with note
        r8 = base_tmp / "p2-tighten"
        t0 = _init_repo(r8, {
            "lean-toolchain": "leanprover/lean4:v4.36.0\n",
            "Demo.lean": "theorem t1 (b : Bool) : (!(!b)) = b := by\n  cases b <;> rfl\n",
        })
        t1 = _commit_changes(r8, updates={
            "Demo.lean": (
                "theorem t1 (b : Bool) : (!(!b)) = b := by\n  cases b <;> rfl\n"
                "example : (!(!true)) = true := rfl\n"
            ),
        })
        p = _run_delta(r8, t0, t1, "--pillar", "2", "--json")
        data = json.loads(p.stdout) if p.stdout.strip() else {}
        check(
            "pillar 2 adding non-vacuity witness to existing structural file passes with note",
            p.returncode == 0 and data.get("ok") is True and bool(data.get("notes")),
            f"exit={p.returncode} out={p.stdout} err={p.stderr}",
        )

        # 9. Pillar 3 deleting emptied PENDING file passes (not treated as deleted proof asset)
        r9 = base_tmp / "p3-pending"
        p0 = _init_repo(r9, {
            "Cargo.toml": '[package]\nname = "demo"\n',
            "conformance/PENDING": "case-1\ncase-2\n",
            "src/lib.rs": "pub fn check(x: u8) -> bool { x == 1 }\n",
        })
        p1 = _commit_changes(
            r9,
            updates={"src/lib.rs": "pub fn check(x: u8) -> bool { x == 1 || x == 2 }\n"},
            deletes=("conformance/PENDING",),
        )
        p = _run_delta(r9, p0, p1, "--pillar", "3", "--json")
        data = json.loads(p.stdout) if p.stdout.strip() else {}
        check(
            "pillar 3 deleting emptied PENDING file passes and becomes gate_eligible",
            p.returncode == 0 and data.get("ok") is True and data.get("gate_eligible") is True,
            f"exit={p.returncode} out={p.stdout} err={p.stderr}",
        )

        # 10. Pillar 3 rejects newly introduced #[ignore] or non-test Rust purity escapes
        r10 = base_tmp / "p3-escape"
        u0 = _init_repo(r10, {
            "Cargo.toml": '[package]\nname = "demo"\n',
            "src/lib.rs": "pub fn check(x: Option<u8>) -> u8 { x.unwrap_or(0) }\n",
            "tests/conformance.rs": "#[test]\nfn t1() { assert_eq!(1, 1); }\n",
        })
        u1 = _commit_changes(r10, updates={
            "src/lib.rs": "pub fn check(x: Option<u8>) -> u8 { x.unwrap() }\n",
            "tests/conformance.rs": "#[test]\n#[ignore]\nfn t1() { assert_eq!(1, 1); }\n",
        })
        p = _run_delta(r10, u0, u1, "--pillar", "3", "--json")
        codes = _failure_codes(p)
        check(
            "pillar 3 rejects newly introduced #[ignore] and non-test unwrap()",
            p.returncode == 1 and "NEW_CHEAT" in codes and "NEW_RUST_ESCAPE" in codes,
            f"exit={p.returncode} codes={codes} out={p.stdout}",
        )

        # 11. Deleting an existing vector file fails loudly
        r11 = base_tmp / "del-vector"
        d0 = _init_repo(r11, {
            "vectors/case1/expect.toml": 'verdict = "accept"\n',
            "vectors/case2/expect.toml": 'verdict = "reject"\n',
        })
        d1 = _commit_changes(r11, deletes=("vectors/case2/expect.toml",))
        p = _run_delta(r11, d0, d1, "--pillar", "1", "--json")
        codes = _failure_codes(p)
        check(
            "deleting an existing vector file fails with DELETED_PROOF_FILE and DELETED_PROOF_ASSET",
            p.returncode == 1 and "DELETED_PROOF_FILE" in codes and "DELETED_PROOF_ASSET" in codes,
            f"exit={p.returncode} codes={codes} out={p.stdout}",
        )

        # 12 & 13. Pillar 4 valid fuzz target passes alone, but blocks when companion vectors are unwired
        vec_comp = base_tmp / "comp-vectors"
        (vec_comp / "envelope" / "c1").mkdir(parents=True)
        (vec_comp / "envelope" / "c1" / "expect.toml").write_text('verdict = "accept"\n', encoding="utf-8")

        r12 = base_tmp / "p4-fuzz"
        f0 = _init_repo(r12, {
            "Cargo.toml": '[package]\nname = "demo"\n',
            "src/lib.rs": "pub fn parse(b: &[u8]) -> usize { b.len() }\n",
        })
        f1 = _commit_changes(r12, updates={
            "fuzz/fuzz_targets/parse.rs": "fuzz_target!(|data: &[u8]| { let _ = demo::parse(data); });\n",
        })
        p_solo = _run_delta(r12, f0, f1, "--pillar", "4", "--json")
        p_unwired = _run_delta(
            r12, f0, f1, "--pillar", "4", "--with", f"vectors={vec_comp}", "--json"
        )
        check(
            "pillar 4 valid fuzz target passes solo and blocks when attached vectors are unwired (I9)",
            p_solo.returncode == 0
            and p_unwired.returncode == 1
            and "UPSTREAM_VECTORS_UNWIRED" in _failure_codes(p_unwired),
            f"solo={p_solo.returncode} unwired={p_unwired.returncode}:{p_unwired.stdout}",
        )

        # 14 & 15. Upstream unmatched pin blocks Pillar 3 (I9), fixes under Pillar 1, and companion pin lock catches edits (I12)
        spec_comp = base_tmp / "comp-spec"
        spec_sha = _init_repo(spec_comp, {
            "spec/rules.toml": '[code.e-rule]\ntext = "rule"\n',
        })
        bad_sha = "0" * 40
        r14 = base_tmp / "multi-pin"
        m0 = _init_repo(r14, {
            "CONTRACT.toml": f'spec_commit = "{bad_sha}"\n',
            "src/lib.rs": "pub fn f() -> &'static str { \"e-rule\" }\n",
        })
        m_p3 = _commit_changes(r14, updates={
            "src/lib.rs": "pub fn f() -> &'static str { \"e-rule\" }\npub fn g() -> u8 { 1 }\n",
        })
        p_blocked = _run_delta(
            r14, m0, m_p3, "--pillar", "3", "--with", f"spec={spec_comp}", "--json"
        )
        m_p1 = _commit_changes(r14, updates={
            "CONTRACT.toml": f'spec_commit = "{spec_sha}"\n',
        })
        pins_file = base_tmp / "pins.json"
        p_save = _run_delta(r14, "--save-pins", str(pins_file), "--with", f"spec={spec_comp}", "--with", f"vectors={vec_comp}")
        p_fixed = _run_delta(
            r14,
            m_p3,
            m_p1,
            "--pillar",
            "1",
            "--with",
            f"spec={spec_comp}",
            "--with",
            f"vectors={vec_comp}",
            "--companion-pins",
            str(pins_file),
            "--json",
        )
        check(
            "unmatched pin blocks pillar 3 (I9) and fixing pin passes pillar 1 with clean companion pins",
            p_blocked.returncode == 1
            and "UPSTREAM_UNMATCHED_PINS" in _failure_codes(p_blocked)
            and p_save.returncode == 0
            and p_fixed.returncode == 0
            and json.loads(p_fixed.stdout).get("ok") is True,
            f"blocked={p_blocked.returncode} save={p_save.returncode} fixed={p_fixed.returncode}:{p_fixed.stdout}",
        )

        # Tamper with 1 byte in non-git vectors companion -> COMPANION_MODIFIED (I12)
        (vec_comp / "envelope" / "c1" / "expect.toml").write_text('verdict = "reject"\n', encoding="utf-8")
        p_tamper_vec = _run_delta(
            r14,
            m_p3,
            m_p1,
            "--pillar",
            "1",
            "--with",
            f"spec={spec_comp}",
            "--with",
            f"vectors={vec_comp}",
            "--companion-pins",
            str(pins_file),
            "--json",
        )
        check(
            "modifying 1 byte in read-only non-git companion fails with COMPANION_MODIFIED (I12)",
            p_tamper_vec.returncode == 1 and "COMPANION_MODIFIED" in _failure_codes(p_tamper_vec),
            f"exit={p_tamper_vec.returncode} out={p_tamper_vec.stdout}",
        )
        # Restore vectors companion, dirty git spec companion -> COMPANION_DIRTY + COMPANION_MODIFIED, and --save-pins fails
        (vec_comp / "envelope" / "c1" / "expect.toml").write_text('verdict = "accept"\n', encoding="utf-8")
        (spec_comp / "spec" / "rules.toml").write_text('[code.e-rule]\ntext = "weakened"\n', encoding="utf-8")
        p_tamper_git = _run_delta(
            r14,
            m_p3,
            m_p1,
            "--pillar",
            "1",
            "--with",
            f"spec={spec_comp}",
            "--with",
            f"vectors={vec_comp}",
            "--companion-pins",
            str(pins_file),
            "--json",
        )
        p_save_dirty = _run_delta(r14, "--save-pins", str(base_tmp / "dirty.json"), "--with", f"spec={spec_comp}")
        codes_git = _failure_codes(p_tamper_git)
        check(
            "dirtying git companion fails with COMPANION_DIRTY + COMPANION_MODIFIED and blocks --save-pins",
            p_tamper_git.returncode == 1
            and "COMPANION_DIRTY" in codes_git
            and "COMPANION_MODIFIED" in codes_git
            and p_save_dirty.returncode == 2,
            f"tamper={p_tamper_git.returncode}:{codes_git} save_dirty={p_save_dirty.returncode}",
        )

        # 16. Identical commits and bad/duplicate --with args rejected
        p_same = _run_delta(r1, c1, c1, "--pillar", "1", "--json")
        p_bad_role = _run_delta(r1, c0, c1, "--pillar", "1", "--with", f"bogus={vec_comp}")
        p_dup_role = _run_delta(
            r1, c0, c1, "--pillar", "1", "--with", f"vectors={vec_comp}", "--with", f"vectors={vec_comp}"
        )
        check(
            "identical base/target fails NO_COMMIT_DELTA and invalid/duplicate --with exits 2",
            p_same.returncode == 1
            and "NO_COMMIT_DELTA" in _failure_codes(p_same)
            and p_bad_role.returncode == 2
            and p_dup_role.returncode == 2,
            f"same={p_same.returncode} bad={p_bad_role.returncode} dup={p_dup_role.returncode}",
        )

        # 17. hail-vectors/ recognized as Pillar 1 vector work and protected against weakening
        r_hv = base_tmp / "p1-hail-vectors"
        hv0 = _init_repo(r_hv, {
            "spec/rules.toml": '[code.e-bad]\ntext = "bad"\n',
            "hail-vectors/case1/expect.toml": 'verdict = "accept"\n',
        })
        hv1 = _commit_changes(r_hv, updates={
            "hail-vectors/case2/expect.toml": 'verdict = "reject"\ncode = "e-bad"\n',
        })
        hv2 = _commit_changes(r_hv, deletes=["hail-vectors/case1/expect.toml"])
        p_hv_add = _run_delta(r_hv, hv0, hv1, "--pillar", "1", "--json")
        p_hv_del = _run_delta(r_hv, hv1, hv2, "--pillar", "1", "--json")
        hv_add_data = json.loads(p_hv_add.stdout) if p_hv_add.returncode == 0 else {}
        check(
            "hail-vectors/ addition passes pillar 1 gate and deletion is rejected as protected regression",
            p_hv_add.returncode == 0
            and hv_add_data.get("ok") is True
            and p_hv_del.returncode == 1
            and bool(_failure_codes(p_hv_del)),
            f"add={p_hv_add.returncode}:{p_hv_add.stdout} del={p_hv_del.returncode}:{_failure_codes(p_hv_del)}",
        )

        # 18. C6: --open-cheats > 0 blocks gate_eligible and reports independent_review_checked=False
        p_oc = _run_delta(r_hv, hv0, hv1, "--pillar", "1", "--open-cheats", "1", "--json")
        oc_data = json.loads(p_oc.stdout) if p_oc.returncode == 0 else {}
        p_oc_txt = _run_delta(r_hv, hv0, hv1, "--pillar", "1", "--open-cheats", "1")
        check(
            "C6: --open-cheats 1 flips gate_eligible=False and marks independent_review_checked=False",
            p_oc.returncode == 0
            and oc_data.get("ok") is True
            and oc_data.get("open_cheats") == 1
            and oc_data.get("gate_eligible") is False
            and oc_data.get("independent_review_checked") is False
            and "independent_review_checked=no" in p_oc_txt.stdout
            and any("not gate-ready" in n for n in oc_data.get("notes", [])),
            f"rc={p_oc.returncode} out={p_oc.stdout} txt={p_oc_txt.stdout} err={p_oc.stderr}",
        )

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
