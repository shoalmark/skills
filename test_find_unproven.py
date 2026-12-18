import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
SCANNER = HERE / "plugins" / "shoalmark" / "skills" / "find-unproven" / "scan_pillars.py"


def _git_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="Fixture",
        GIT_AUTHOR_EMAIL="fixture@example.invalid",
        GIT_COMMITTER_NAME="Fixture",
        GIT_COMMITTER_EMAIL="fixture@example.invalid",
    )
    return env


def _write_tree(root, files):
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")


def _init_git(root, files):
    env = _git_env()
    _write_tree(root, files)

    def git(*args):
        return subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
            cwd=root,
            env=env,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    git("init")
    git("add", "-A")
    git("commit", "-m", "fixture")
    return git


def _scan_git(root, rev="HEAD", as_json=True, companions=()):
    cmd = [sys.executable, "-I", str(SCANNER), rev]
    for comp in companions:
        cmd.extend(["--with", comp])
    if as_json:
        cmd.append("--json")
    proc = subprocess.run(
        cmd,
        cwd=root,
        env=_git_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError("scanner exited " + str(proc.returncode) + ": " + proc.stderr)
    return json.loads(proc.stdout) if as_json else proc.stdout


def _scan_exit(root, args):
    proc = subprocess.run(
        [sys.executable, "-I", str(SCANNER), *args],
        cwd=root,
        env=_git_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return proc.returncode, proc.stderr


def _scan_path(root, as_json=True):
    cmd = [sys.executable, "-I", str(SCANNER), "--path", str(root)]
    if as_json:
        cmd.append("--json")
    proc = subprocess.run(
        cmd,
        cwd=HERE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError("scanner exited " + str(proc.returncode) + ": " + proc.stderr)
    return json.loads(proc.stdout) if as_json else proc.stdout


def run_checks(results=None):
    if results is None:
        results = []

    def check(label, ok, detail=""):
        results.append((label, bool(ok), detail))

    with tempfile.TemporaryDirectory(prefix="find-unproven-") as tmp:
        base = Path(tmp)

        # 1. Lean 4 comments/strings/nested block comments cause zero false positives
        d1 = base / "lean-clean"
        d1.mkdir()
        _init_git(d1, {
            "lean-toolchain": "leanprover/lean4:v4.36.0\n",
            "lakefile.toml": 'name = "demo"\n[[lean_lib]]\nname = "Demo"\n[[lean_exe]]\nname = "oracle"\n',
            "Demo/Kernel.lean": (
                "/-! Zero sorry, zero admit, zero axiom, zero native_decide.\n"
                "    /- nested comment with sorry and axiom bad : False -/\n"
                "-/\n"
                "-- line comment: sorry admit native_decide\n"
                'def msg : String := "sorry admit native_decide axiom"\n'
                "theorem deep (n : Nat) : n + 0 = n := by\n"
                "  induction n with\n"
                "  | zero => rfl\n"
                "  | succ k ih => simp [ih]\n"
                "theorem sanity : 1 = 1 := rfl\n"
                "theorem witness : let x := 1; x + 1 = 2 := by decide\n"
            ),
            "Audit.lean": "#print axioms deep\n#print axioms witness\n",
        })
        r1 = _scan_git(d1)
        p2 = r1["pillar2"]
        check(
            "Lean comments, nested block comments, and strings trigger zero false cheats",
            not p2["sorries"] and not p2["admits"] and not p2["native_decides"]
            and not p2["custom_axioms"] and not p2["rfl_only_files"],
            str(p2),
        )
        check(
            "Lean classifies structural, definitional rfl, and let+decide theorems accurately",
            p2["theorems_structural"] == 1
            and p2["theorems_definitional"] == 1
            and p2["theorems_finite_decide"] == 1
            and p2["theorems_incomplete"] == 0,
            str(p2),
        )
        check(
            "Lean detects pinned toolchain, #print axioms count, and lean_exe oracle",
            p2["toolchains"] == [{"path": "lean-toolchain", "value": "leanprover/lean4:v4.36.0", "pinned": True}]
            and p2["print_axioms_count"] == 2
            and len(p2["lean_executables"]) == 1
            and not p2["uses_mathlib"],
            str(p2),
        )

        # 2. Lean 4 real cheats: sorry, admit, native_decide, custom axiom, floating toolchain, rfl-only theater
        d2 = base / "lean-cheats"
        d2.mkdir()
        _init_git(d2, {
            "lean-toolchain": "leanprover/lean4:stable\n",
            "lakefile.toml": 'name = "cheat"\n[[require]]\nname = "mathlib"\n',
            "Cheat.lean": (
                "axiom magic : False\n"
                "theorem t1 : True := by sorry\n"
                "theorem t2 : True := by admit\n"
                "theorem t3 : 1 + 1 = 2 := by native_decide\n"
            ),
            "Theater.lean": (
                "theorem a : 1 = 1 := rfl\n"
                "theorem b : True := by trivial\n"
                "theorem c : 2 = 2 := by decide\n"
            ),
        })
        r2 = _scan_git(d2)
        p2c = r2["pillar2"]
        check(
            "Lean catches sorry, admit, native_decide, custom axiom with exact path:line (never counted as structural)",
            p2c["sorries"] == ["Cheat.lean:2"]
            and p2c["admits"] == ["Cheat.lean:3"]
            and p2c["native_decides"] == ["Cheat.lean:4"]
            and p2c["custom_axioms"] == [{"where": "Cheat.lean:1", "name": "magic"}]
            and p2c["theorems_structural"] == 0
            and p2c["theorems_incomplete"] == 3,
            str(p2c),
        )
        check(
            "Lean flags floating toolchain, mathlib usage, and rfl-only theater file",
            p2c["toolchains"][0]["pinned"] is False
            and p2c["uses_mathlib"] is True
            and p2c["rfl_only_files"] == [{"path": "Theater.lean", "definitional": 2, "finite_decide": 1}],
            str(p2c),
        )

        # 3. Rust comment/string/char-literal escaping + #[cfg(test)] mod + real purity cheats
        d3 = base / "rust-check"
        d3.mkdir()
        _init_git(d3, {
            "Cargo.toml": (
                "[workspace.lints.rust]\nunsafe_code = \"deny\"\n"
                "[workspace.lints.clippy]\nunwrap_used = \"deny\"\npanic = \"deny\"\n"
                "[profile.release]\noverflow-checks = true\n"
            ),
            "deny.toml": "[bans]\ndeny = []\n",
            "src/lib.rs": (
                "// unsafe { panic!(\"x\"); }.unwrap()\n"
                "/* /* #[ignore] SystemTime::now() */ */\n"
                "pub fn clean() -> &'static str { r#\"#[ignore] unsafe { x.unwrap() }\"# }\n"
                "#[cfg(test)]\n"
                "mod helper;\n"
                "#[cfg(test)]\n"
                "mod tests {\n"
                "    #[test]\n"
                "    fn braces_in_chars() {\n"
                "        let _a = '}';\n"
                "        let _b = '{';\n"
                "        let _x = Some(1).unwrap();\n"
                "    }\n"
                "}\n"
            ),
            "src/helper.rs": (
                "#[test]\n"
                "fn external_test_mod() {\n"
                "    panic!(\"allowed inside cfg(test) mod\");\n"
                "}\n"
            ),
            "src/dirty.rs": (
                "use std::time::SystemTime;\n"
                "pub fn bad() {\n"
                "    unsafe { let _ = 1; }\n"
                "    let _ = Some(1).unwrap();\n"
                "    let _ = SystemTime::now();\n"
                "    todo!();\n"
                "}\n"
            ),
            "tests/integration.rs": (
                "#[test]\n"
                "#[ignore]\n"
                "fn skipped_interop() {\n"
                "    let _ = \"ssh-keygen -Y sign\";\n"
                "}\n"
            ),
            "fuzz/fuzz_targets/env.rs": "fuzz_target!(|data: &[u8]| { let _ = data; });\n",
            "tests/PENDING": "# header comment\ncase-one\ncase-two\n",
            "tests/clean/PENDING": "# no pending entries\n\n",
        })
        r3 = _scan_git(d3)
        p3 = r3["pillar3"]
        p4 = r3["pillar4"]
        check(
            "Rust ignores comments, raw strings, char braces, and cfg(test) modules while catching real non-test violations",
            p3["rust_unsafes_non_test"] == ["src/dirty.rs:3"]
            and p3["rust_unwraps_non_test"] == ["src/dirty.rs:4"]
            and p3["rust_clocks_non_test"] == ["src/dirty.rs:5"]
            and p3["rust_panics_non_test"] == ["src/dirty.rs:6"],
            str(p3),
        )
        check(
            "Rust catches #[ignore], non-empty PENDING files (ignoring comment-only PENDING), lints, and deny.toml",
            p3["rust_ignores"] == ["tests/integration.rs:2"]
            and len(p3["pending_files"]) == 1
            and p3["pending_files"][0]["path"] == "tests/PENDING"
            and p3["pending_files"][0]["count"] == 2
            and p3["has_deny_toml"] is True
            and p3["rust_lints"][0]["lints"].get("unsafe_code") == "deny",
            str(p3),
        )
        check(
            "Pillar 4 detects Rust fuzz_target! and test-path boundary interop while skipping non-test files",
            p4["fuzz_targets"] == ["fuzz/fuzz_targets/env.rs:1"]
            and p4["boundary_test_files"] == ["tests/integration.rs:4"],
            str(p4),
        )

        # 4. Python skips, planted fault functions, unparseable Python, workflows, contracts, and symlinks
        d4 = base / "py-and-ci"
        d4.mkdir()
        git4 = _init_git(d4, {
            "spec/envelope.toml": "version = 1\n",
            "spec/draft.md": "# Draft\n",
            "cases/c1/expect.toml": "verdict = 'ok'\n",
            "tools/check_spec.py": "def run_planted_faults():\n    return 1\n",
            "tools/histories.py": "def gen():\n    return []\n",
            "tests/test_skips.py": (
                "import unittest\n"
                "@unittest.skip('later')\n"
                "def test_a(): pass\n"
                "def test_b(self):\n"
                "    self.skipTest('nope')\n"
            ),
            "tests/broken.py": "def nope(:\n",
            ".github/workflows/ci.yml": (
                "jobs:\n"
                "  t:\n"
                "    steps:\n"
                "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
                "      - uses: actions/setup-python@v5\n"
                "      - uses: ./local/action\n"
            ),
        })
        # Also test uncommitted dirty working tree is ignored in git mode
        (d4 / "CheatUncommitted.lean").write_text("theorem x : True := by sorry\n", encoding="utf-8")
        r4 = _scan_git(d4)
        check(
            "Pillar 1 detects contract TOML, prose spec, vectors, planted-fault Python function, and unpinned CI action",
            r4["pillar1"]["contract_files"] == ["spec/envelope.toml"]
            and r4["pillar1"]["prose_specs"] == ["spec/draft.md"]
            and r4["pillar1"]["vector_files_count"] == 1
            and r4["pillar1"]["planted_fault_candidates"] == ["tools/check_spec.py"]
            and len(r4["pillar1"]["pinned_workflows"]) == 1
            and r4["pillar1"]["unpinned_workflows"] == [
                ".github/workflows/ci.yml:5: actions/setup-python@v5"
            ],
            str(r4["pillar1"]),
        )
        check(
            "Python analyzer catches skips, differential candidates, and parse errors without crashing",
            len(r4["pillar3"]["python_skips"]) == 2
            and r4["pillar3"]["differential_candidates"] == ["tools/histories.py"]
            and r4["pillar3"]["python_parse_errors"] == ["tests/broken.py"],
            str(r4["pillar3"]),
        )
        check(
            "Git snapshot mode reads committed HEAD only and ignores uncommitted working-tree files",
            r4["pillar2"]["lean_files"] == 0 and not r4["pillar2"]["sorries"],
            str(r4["pillar2"]),
        )

        # 5. --path mode reports symlinks without following them and skips .lake / target
        d5 = base / "dir-mode"
        d5.mkdir()
        _write_tree(d5, {
            "spec/rules.toml": "a = 1\n",
            ".lake/build/ignored.lean": "theorem bad : True := by sorry\n",
            "target/debug/ignored.rs": "pub fn x() { panic!(); }\n",
        })
        link_created = False
        try:
            os.symlink(str(d5 / "spec/rules.toml"), str(d5 / "spec/link.toml"))
            link_created = True
        except OSError:
            pass
        r5 = _scan_path(d5)
        check(
            "--path mode skips .lake and target build folders cleanly",
            r5["pillar2"]["lean_files"] == 0
            and not r5["pillar3"]["rust_panics_non_test"]
            and r5["pillar1"]["contract_files"] == ["spec/rules.toml"],
            str(r5),
        )
        if link_created:
            check(
                "--path mode records symlinks without dereferencing them",
                r5["symlinks"] == ["spec/link.toml"],
                str(r5["symlinks"]),
            )

        # 6. Human-readable text output smoke check
        text_out = _scan_git(d2, as_json=False)
        check(
            "Text output flags every cheat with explicit CHEAT prefix",
            all(tok in text_out for tok in (
                "CHEAT floating_toolchain",
                "CHEAT lean_sorry Cheat.lean:2",
                "CHEAT lean_admit Cheat.lean:3",
                "CHEAT lean_native_decide Cheat.lean:4",
                "CHEAT lean_custom_axiom Cheat.lean:1 magic",
                "CHEAT lean_rfl_only_file Theater.lean",
            )),
            text_out,
        )
        check(
            "Single-repo scan omits companions and cross_repo keys (backwards-compatible)",
            "companions" not in r1 and "cross_repo" not in r1,
            str(sorted(r1.keys())),
        )

        # 7. Multi-repo companion verification (--with spec, vectors, proofs)
        import hashlib
        spec_dir = base / "comp-spec"
        spec_dir.mkdir()
        env_toml = (
            "[define.first-line]\n"
            'text = "first"\n\n'
            "[rule.frame]\n"
            'of = "file"\n\n'
            "[code.h-frame]\n"
            "exit = 1\n\n"
            "[code.h-id]\n"
            "exit = 1\n\n"
            "[code.h-id-sender]\n"
            "exit = 1\n"
        )
        env_sha = hashlib.sha256(env_toml.encode("utf-8")).hexdigest()
        _init_git(spec_dir, {"spec/envelope.toml": env_toml})

        vec_dir = base / "comp-vectors"
        vec_dir.mkdir()
        _write_tree(vec_dir, {
            "envelope/c1/expect.toml": 'verdict = "pass"\n',
            "envelope/c2/expect.toml": 'verdict = "refuse"\n',
            "record/r1/expect.toml": 'verdict = "read"\n',
        })

        proofs_dir = base / "comp-proofs"
        proofs_dir.mkdir()
        _init_git(proofs_dir, {
            "lean-toolchain": "leanprover/lean4:v4.36.0\n",
            "lakefile.toml": 'name = "proofs"\n[[lean_exe]]\nname = "oracle"\n',
            "Proofs/Model.lean": (
                "theorem inv (n : Nat) : n + 0 = n := by\n"
                "  induction n with\n"
                "  | zero => rfl\n"
                "  | succ k ih => simp [ih]\n"
            ),
            "Proofs/Oracle.lean": 'def suiteDir : String := "vectors/envelope/"\n',
            "Audit.lean": "#print axioms inv\n",
        })

        impl_dir = base / "comp-impl"
        impl_dir.mkdir()
        stale_sha = "f" * 64
        _init_git(impl_dir, {
            "editions/CONTRACT.toml": (
                'sha256 = "' + env_sha + '"\n'
                'stale = "' + stale_sha + '"\n'
            ),
            "crates/core/src/lib.rs": (
                'pub const ERR1: &str = "h-frame";\n'
                'pub const ERR2: &str = "h-id-sender";\n'
                'pub fn record_note() -> &\'static str { "record" }\n'
            ),
            "crates/core/tests/vectors.rs": 'const SUITE_DIR: &str = "vectors/envelope/";\n',
        })

        rmulti = _scan_git(
            impl_dir,
            companions=(
                "spec=" + str(spec_dir),
                "vectors=" + str(vec_dir),
                "proofs=" + str(proofs_dir),
            ),
        )
        cr = rmulti["cross_repo"]
        check(
            "CONTRACT.toml is classified as pin_file and not contract_file",
            rmulti["pillar1"]["pin_files"] == ["editions/CONTRACT.toml"]
            and not rmulti["pillar1"]["contract_files"],
            str(rmulti["pillar1"]),
        )
        check(
            "Cross-repo pin_checks separates matched companion hash from unmatched stale pin",
            len(cr["pin_checks"]["matched"]) == 1
            and cr["pin_checks"]["matched"][0]["digest"] == env_sha
            and "spec:spec/envelope.toml" in cr["pin_checks"]["matched"][0]["matches"]
            and len(cr["pin_checks"]["unmatched"]) == 1
            and cr["pin_checks"]["unmatched"][0]["digest"] == stale_sha,
            str(cr["pin_checks"]),
        )
        check(
            "Cross-repo spec_coverage uses exact identifier boundaries (h-id-sender does not match h-id)",
            cr["spec_coverage"]["codes_total"] == 3
            and cr["spec_coverage"]["codes_referenced"] == 2
            and cr["spec_coverage"]["codes_missing"] == ["h-id"]
            and cr["spec_coverage"]["rules_total"] == 1
            and cr["spec_coverage"]["defines_total"] == 1,
            str(cr["spec_coverage"]),
        )
        suites_by_name = {s["suite"]: s for s in cr["vector_coverage"]["suites"]}
        check(
            "Cross-repo vector_coverage counts cases per suite and flags unreferenced suites",
            cr["vector_coverage"]["total_cases"] == 3
            and suites_by_name["envelope"]["cases"] == 2
            and suites_by_name["envelope"]["referenced_in_primary"] is True
            and suites_by_name["record"]["cases"] == 1
            and suites_by_name["record"]["referenced_in_primary"] is False,
            str(cr["vector_coverage"]),
        )
        check(
            "Cross-repo proof_coverage aggregates Lean metrics and oracle suite refs with zero cheats",
            cr["proof_coverage"]["lean_files"] == 3
            and cr["proof_coverage"]["theorems_structural"] == 1
            and cr["proof_coverage"]["print_axioms_count"] == 1
            and len(cr["proof_coverage"]["lean_executables"]) == 1
            and "envelope" in cr["proof_coverage"]["vector_suite_refs"]
            and not cr["companion_cheats"],
            str(cr["proof_coverage"]) + " cheats=" + str(cr["companion_cheats"]),
        )

        # 8. Companion cheats and dirty git companion working tree are surfaced
        dirty_proofs = base / "comp-proofs-dirty"
        dirty_proofs.mkdir()
        _init_git(dirty_proofs, {
            "lean-toolchain": "leanprover/lean4:v4.36.0\n",
            "Bad.lean": "theorem nope : False := by\n  sorry\n",
        })
        (dirty_proofs / "untracked.txt").write_text("dirty\n", encoding="utf-8")
        rdirty = _scan_git(impl_dir, companions=("proofs=" + str(dirty_proofs),))
        tdirty = _scan_git(impl_dir, as_json=False, companions=("proofs=" + str(dirty_proofs),))
        check(
            "Companion dirty state and sorry cheat propagate into JSON and text output",
            rdirty["companions"]["proofs"]["dirty"] is True
            and any(c["kind"] == "lean_sorry" and c["companion"] == "proofs" for c in rdirty["cross_repo"]["companion_cheats"])
            and "DIRTY_WORKING_TREE" in tdirty
            and "CHEAT companion:proofs lean_sorry Bad.lean:2" in tdirty
            and "UNMATCHED_PIN" in tdirty,
            tdirty,
        )

        # 9. Fail-closed errors on invalid --with arguments
        bad_cases = [
            (["HEAD", "--with", str(spec_dir)], "missing role="),
            (["HEAD", "--with", "bogus=" + str(spec_dir)], "unknown role"),
            (["HEAD", "--with", "spec=" + str(base / "does-not-exist")], "missing path"),
            (["HEAD", "--with", "spec=" + str(spec_dir), "--with", "spec=" + str(spec_dir)], "duplicate target"),
        ]
        bad_ok = all(_scan_exit(impl_dir, argv)[0] == 2 for argv, _ in bad_cases)
        check("Invalid or duplicate --with flags fail closed with exit 2", bad_ok)

        # 10. Python 3.9 regex contract extractor matches tomllib output
        import importlib.util
        spec_mod = importlib.util.spec_from_file_location("scan_pillars", str(SCANNER))
        mod = importlib.util.module_from_spec(spec_mod)
        spec_mod.loader.exec_module(mod)
        rc, rr, rd = mod._extract_contract_symbols_regex(env_toml)
        check(
            "Python 3.9 regex contract fallback matches tomllib symbol extraction",
            rc == {"h-frame", "h-id", "h-id-sender"} and rr == {"frame"} and rd == {"first-line"},
            str((rc, rr, rd)),
        )

        # 11. Adversarial hardening regressions (I1 comments, I2 Lean backdoors, I3 Rust single-line cfg(test) + src/test_*, I5 non-TOML spec)
        adv_spec = base / "adv-spec"
        adv_spec.mkdir()
        _init_git(adv_spec, {
            "spec/envelope.toml": "[code.h-real]\nexit = 1\n[code.h-comment-only]\nexit = 1\n",
        })
        adv_impl = base / "adv-impl"
        adv_impl.mkdir()
        _init_git(adv_impl, {
            "crates/core/src/lib.rs": (
                'pub const REAL: &str = "h-real";\n'
                "// TODO: implement h-comment-only\n"
                "/* block comment h-comment-only */\n"
                "#[cfg(test)] fn one_line_test() { let _ = Some(1).unwrap(); }\n"
                "pub fn prod_after_oneline() { let _ = Some(1).unwrap(); unreachable!(); }\n"
            ),
            "crates/core/src/test_helpers.rs": "pub fn prod_in_test_named_src() { let _ = Some(1).unwrap(); }\n",
        })
        radv = _scan_git(adv_impl, companions=("spec=" + str(adv_spec),))
        check(
            "I1: comment-only code mentions do not count as spec_coverage references",
            radv["cross_repo"]["spec_coverage"]["codes_referenced"] == 1
            and radv["cross_repo"]["spec_coverage"]["codes_missing"] == ["h-comment-only"],
            str(radv["cross_repo"]["spec_coverage"]),
        )
        check(
            "I3: single-line #[cfg(test)] does not mask subsequent prod unwrap/unreachable, and src/test_helpers.rs is scanned as prod",
            "crates/core/src/lib.rs:5" in radv["pillar3"]["rust_unwraps_non_test"]
            and "crates/core/src/lib.rs:5" in radv["pillar3"]["rust_panics_non_test"]
            and "crates/core/src/test_helpers.rs:1" in radv["pillar3"]["rust_unwraps_non_test"]
            and "crates/core/src/lib.rs:4" not in radv["pillar3"]["rust_unwraps_non_test"],
            str(radv["pillar3"]),
        )

        adv_lean = base / "adv-lean"
        adv_lean.mkdir()
        _init_git(adv_lean, {
            "lean-toolchain": "leanprover/lean4:v4.36.0\n",
            "Backdoor.lean": (
                "@[implemented_by fastFake]\n"
                "def model (n : Nat) : Nat := n\n"
                "unsafe def fastFake (n : Nat) : Nat := 0\n"
                "partial def loop (n : Nat) : Nat := loop n\n"
                "theorem sneaky : False := exact sorryAx False false\n"
            ),
        })
        rl = _scan_git(adv_lean)
        tl = _scan_git(adv_lean, as_json=False)
        check(
            "I2: Lean scanner catches sorryAx, @[implemented_by], unsafe def, and partial def",
            rl["pillar2"]["sorries"] == ["Backdoor.lean:5"]
            and rl["pillar2"]["implemented_bys"] == ["Backdoor.lean:1"]
            and rl["pillar2"]["unsafes"] == ["Backdoor.lean:3"]
            and rl["pillar2"]["partials"] == ["Backdoor.lean:4"]
            and rl["pillar2"]["theorems_structural"] == 0
            and rl["pillar2"]["theorems_incomplete"] == 1
            and "CHEAT lean_implemented_by Backdoor.lean:1" in tl
            and "CHEAT lean_unsafe Backdoor.lean:3" in tl,
            str(rl["pillar2"]),
        )

        # I5: multiline TOML string guard + unextractable non-TOML spec warning
        ml_toml = 'desc = """\n[code.h-fake-in-string]\n"""\n[code.h-true]\nexit = 1\n'
        mc, _, _ = mod._extract_contract_symbols_regex(ml_toml)
        json_spec = base / "json-spec"
        json_spec.mkdir()
        _init_git(json_spec, {"spec/schema.json": '{"type": "object"}\n'})
        rjs = _scan_git(adv_impl, companions=("spec=" + str(json_spec),))
        tjs = _scan_git(adv_impl, as_json=False, companions=("spec=" + str(json_spec),))
        check(
            "I5: regex fallback ignores multiline string headers and non-TOML spec warns unextractable",
            mc == {"h-true"}
            and rjs["cross_repo"]["spec_coverage"]["unextractable_contracts"] == ["spec:spec/schema.json"]
            and "unextractable_contract_format" in tjs,
            str((mc, rjs["cross_repo"]["spec_coverage"])),
        )

        # C1: prose spec matcher catches docs/RULES.md, docs/contract.md, docs/policy.md
        rules_repo = base / "rules-spec"
        rules_repo.mkdir()
        _init_git(rules_repo, {
            "docs/RULES.md": "# Rules\n",
            "docs/policy.md": "# Policy\n",
        })
        rr = _scan_git(rules_repo)
        check(
            "C1: Pillar 1 prose spec detector matches docs/RULES.md and docs/policy.md",
            sorted(rr["pillar1"]["prose_specs"]) == ["docs/RULES.md", "docs/policy.md"],
            str(rr["pillar1"]["prose_specs"]),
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
