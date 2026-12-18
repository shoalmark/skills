from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


DELTA_VERSION = "1.0.0"
COMPANION_ROLES = ("spec", "vectors", "proofs", "reference", "impl", "companion")
PENDING_NAME_RE = re.compile(r"(?:^|/)PENDING(?:\.[A-Za-z0-9_-]+)?$")

SKIP_DIRS = {
    ".git", ".lake", "target", "node_modules", "__pycache__", ".venv", "venv",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build",
}

PILLAR_1_PATH_RE = re.compile(
    r"(?:^|/)(?:spec|specs|contract|contracts|schema|schemas|cases|vectors|conformance|"
    r"golden|hail-tests|hail-vectors|fixtures|editions|ledger|\.github/workflows)(?:/|$)|"
    r"(?:^|/)(?:CONTRACT|PINS|envelope|vocabulary|rules[^/]*|schema)\.toml$|"
    r"(?:^|/)SHA256SUMS[^/]*$|(?:planted|mutat|faults?[_-]?test|check_planted)",
    re.IGNORECASE,
)
PILLAR_2_PATH_RE = re.compile(
    r"\.lean$|(?:^|/)(?:lean-toolchain|lakefile\.(?:toml|lean)|lake-manifest\.json)$",
    re.IGNORECASE,
)
PILLAR_3_PATH_RE = re.compile(
    r"(?:^|/)(?:src|crates|lib|tools|tests?|conformance|editions)(?:/|$)|"
    r"(?:^|/)(?:Cargo\.toml|deny\.toml|clippy\.toml|PENDING(?:\.[^/]+)?)$|"
    r"(?:histories|differential|diff[_-]?test|oracle|parity|proptest|quickcheck|model)",
    re.IGNORECASE,
)
PILLAR_4_PATH_RE = re.compile(
    r"(?:^|/)(?:fuzz(?:ing|ers?)?|fuzz_targets|interop|drills?|e2e)(?:/|$)|"
    r"(?:fuzz|boundary|interop|adversarial|crash|hardware|forge|ssh[_-]?keygen)",
    re.IGNORECASE,
)
PROTECTED_ASSET_RE = re.compile(
    r"(?:^|/)(?:spec|specs|contract|contracts|cases|vectors|conformance|golden|"
    r"hail-tests|hail-vectors|fixtures|tests?|fuzz(?:ing|ers?)?|fuzz_targets|interop|drills?)(?:/|$)|"
    r"\.lean$|(?:^|/)(?:CONTRACT|PINS)\.toml$|(?:^|/)SHA256SUMS[^/]*$|"
    r"(?:^|/)test_[^/]+\.py$|_tests?\.(?:rs|py|go|ts|js)$",
    re.IGNORECASE,
)


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_with_arg(spec: str) -> tuple[str, str, str | None]:
    if "=" not in spec:
        raise ValueError(f"--with expects ROLE=PATH[@REV], got {spec!r}")
    role, target = spec.split("=", 1)
    role = role.strip().lower()
    target = target.strip()
    if role not in COMPANION_ROLES:
        raise ValueError(f"unknown companion role {role!r}; expected one of {', '.join(COMPANION_ROLES)}")
    if not target:
        raise ValueError(f"--with expects non-empty PATH, got {spec!r}")
    rev = None
    if "@" in target and not Path(target).exists():
        maybe_path, maybe_rev = target.rsplit("@", 1)
        if maybe_path and maybe_rev and Path(maybe_path).exists():
            target, rev = maybe_path, maybe_rev
    return role, target, rev


def _tree_digest(root: Path) -> tuple[str, int]:
    """Compute a deterministic SHA-256 over all non-skipped files under root."""
    h = hashlib.sha256()
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        rel_dir = Path(dirpath).relative_to(root)
        for fn in sorted(filenames):
            fp = Path(dirpath) / fn
            rel = (rel_dir / fn).as_posix()
            if fp.is_symlink():
                target = os.readlink(fp)
                h.update(f"L\0{rel}\0{target}\0".encode("utf-8", errors="surrogateescape"))
                count += 1
            elif fp.is_file():
                try:
                    data = fp.read_bytes()
                except OSError as exc:
                    h.update(f"E\0{rel}\0{exc}\0".encode("utf-8", errors="replace"))
                    count += 1
                    continue
                h.update(f"F\0{rel}\0{_sha256_bytes(data)}\0".encode("utf-8"))
                count += 1
    return h.hexdigest(), count


def snapshot_companion(spec: str) -> dict[str, object]:
    role, target_str, rev = _parse_with_arg(spec)
    path = Path(target_str).resolve()
    if not path.is_dir():
        raise ValueError(f"companion {role!r} directory does not exist: {target_str}")

    is_git = (path / ".git").exists()
    git_head = None
    git_dirty = False
    dirty_lines: list[str] = []
    if is_git:
        r_head = _git(path, "rev-parse", rev or "HEAD")
        if r_head.returncode != 0:
            raise ValueError(
                f"companion {role!r} git rev-parse failed: "
                f"{r_head.stderr.decode('utf-8', errors='replace').strip()}"
            )
        git_head = r_head.stdout.decode("utf-8", errors="replace").strip()
        r_st = _git(path, "status", "--porcelain", "--untracked-files=all")
        if r_st.returncode == 0:
            dirty_lines = [
                ln for ln in r_st.stdout.decode("utf-8", errors="replace").splitlines() if ln.strip()
            ]
            git_dirty = bool(dirty_lines)

    digest, file_count = _tree_digest(path)
    return {
        "spec": spec,
        "role": role,
        "path": path.as_posix(),
        "rev": rev,
        "is_git": is_git,
        "git_head": git_head,
        "git_dirty": git_dirty,
        "dirty_count": len(dirty_lines),
        "tree_sha256": digest,
        "file_count": file_count,
    }


def _run_scanner(scanner: Path, repo: Path, rev: str, with_args: list[str]) -> dict[str, object]:
    cmd = [sys.executable, "-I", str(scanner), rev, "--json"]
    for item in with_args:
        cmd.extend(["--with", item])
    proc = subprocess.run(
        cmd,
        cwd=str(repo),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"scan_pillars.py failed on {rev} (exit {proc.returncode}): "
            f"{(proc.stderr or proc.stdout).strip()}"
        )
    return json.loads(proc.stdout)


def _resolve_rev(repo: Path, rev: str) -> str:
    proc = _git(repo, "rev-parse", "--verify", rev)
    if proc.returncode != 0:
        raise RuntimeError(
            f"cannot resolve revision {rev!r}: {proc.stderr.decode('utf-8', errors='replace').strip()}"
        )
    return proc.stdout.decode("utf-8", errors="replace").strip()


def _diff_changes(repo: Path, base_sha: str, target_sha: str) -> list[dict[str, str]]:
    proc = _git(repo, "diff", "--name-status", "-M", base_sha, target_sha)
    if proc.returncode != 0:
        raise RuntimeError(
            f"git diff failed: {proc.stderr.decode('utf-8', errors='replace').strip()}"
        )
    out: list[dict[str, str]] = []
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) == 2:
            out.append({"status": parts[0].strip(), "path": parts[1].strip()})
        elif len(parts) >= 3:
            out.append({"status": parts[0].strip(), "path": parts[2].strip(), "old_path": parts[1].strip()})
    return out


def _strip_line_comment(line: str, ext: str) -> str:
    s = line.strip()
    if not s:
        return ""
    if ext in {".py", ".pyw", ".toml", ".yml", ".yaml", ".sh", ".txt"}:
        return "" if s.startswith("#") else s
    if ext in {".rs", ".go", ".ts", ".js", ".c", ".h", ".cpp"}:
        return "" if s.startswith("//") or s.startswith("/*") or s.startswith("*") else s
    if ext == ".lean":
        return "" if s.startswith("--") or s.startswith("/-") or s.startswith("-/") else s
    return s


def _has_non_comment_diff(repo: Path, base_sha: str, target_sha: str, paths: list[str]) -> bool:
    if not paths:
        return False
    proc = _git(repo, "diff", "-U0", "--no-renames", base_sha, target_sha, "--", *paths)
    if proc.returncode != 0:
        return False
    cur_ext = ""
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        if line.startswith("+++ b/"):
            cur_ext = Path(line[6:]).suffix.lower()
            continue
        if line.startswith("+++ ") or line.startswith("--- ") or line.startswith("@@"):
            continue
        if line.startswith("+") or line.startswith("-"):
            if _strip_line_comment(line[1:], cur_ext):
                return True
    return False


def _metrics(scan: dict[str, object]) -> dict[str, int]:
    p1 = scan.get("pillar1") or {}
    p2 = scan.get("pillar2") or {}
    p3 = scan.get("pillar3") or {}
    p4 = scan.get("pillar4") or {}
    cross = scan.get("cross_repo") or {}

    pending_entries = sum(int(item.get("count", 0)) for item in p3.get("pending_files", []))
    unpinned_actions = len(p1.get("unpinned_workflows", []))
    floating_toolchains = sum(1 for t in p2.get("toolchains", []) if not t.get("pinned", True))
    lean_cheats = (
        len(p2.get("sorries", []))
        + len(p2.get("admits", []))
        + len(p2.get("native_decides", []))
        + len(p2.get("custom_axioms", []))
        + len(p2.get("implemented_bys", []))
        + len(p2.get("unsafes", []))
    )

    pin_checks = cross.get("pin_checks") or {}
    spec_cov = cross.get("spec_coverage") or {}
    vec_cov = cross.get("vector_coverage") or {}
    proof_cov = cross.get("proof_coverage") or {}
    vec_suites_referenced = sum(
        1 for s in vec_cov.get("suites", []) if s.get("referenced_in_primary")
    )

    return {
        "contract_files": len(p1.get("contract_files", [])),
        "vector_files": int(p1.get("vector_files_count", 0)),
        "planted_fault_candidates": len(p1.get("planted_fault_candidates", [])),
        "pin_files": len(p1.get("pin_files", [])),
        "unpinned_actions": unpinned_actions,
        "lean_files": int(p2.get("lean_files", 0)),
        "lean_structural": int(p2.get("theorems_structural", 0)),
        "lean_definitional_rfl": int(p2.get("theorems_definitional", 0)),
        "lean_finite_decide": int(p2.get("theorems_finite_decide", 0)),
        "lean_incomplete": int(p2.get("theorems_incomplete", 0)),
        "lean_cheats": lean_cheats,
        "lean_rfl_only_files": len(p2.get("rfl_only_files", [])),
        "lean_partial_defs": len(p2.get("partials", [])),
        "lean_print_axioms": int(p2.get("print_axioms_count", 0)),
        "lean_executables": len(p2.get("lean_executables", [])),
        "floating_toolchains": floating_toolchains,
        "deny_toml": 1 if p3.get("has_deny_toml") else 0,
        "differential_candidates": len(p3.get("differential_candidates", [])),
        "pending_files": len(p3.get("pending_files", [])),
        "pending_entries": pending_entries,
        "rust_ignores": len(p3.get("rust_ignores", [])),
        "python_skips": len(p3.get("python_skips", [])),
        "rust_unsafe": len(p3.get("rust_unsafes_non_test", [])),
        "rust_panic": len(p3.get("rust_panics_non_test", [])),
        "rust_unwrap": len(p3.get("rust_unwraps_non_test", [])),
        "rust_clock": len(p3.get("rust_clocks_non_test", [])),
        "fuzz_files": len(p4.get("fuzz_files", [])),
        "fuzz_targets": len(p4.get("fuzz_targets", [])),
        "boundary_test_files": len(p4.get("boundary_test_files", [])),
        "pin_matched": len(pin_checks.get("matched", [])),
        "pin_unmatched": len(pin_checks.get("unmatched", [])),
        "spec_codes_referenced": int(spec_cov.get("codes_referenced", 0)),
        "vec_total_cases": int(vec_cov.get("total_cases", 0)),
        "vec_suites_referenced": vec_suites_referenced,
        "proof_oracle_refs": len(proof_cov.get("vector_suite_refs", {})),
        "companion_cheats": len(cross.get("companion_cheats", [])),
    }


def _check_companions(
    with_args: list[str], pins_path: Path | None
) -> tuple[list[dict[str, object]], list[dict[str, str]]]:
    failures: list[dict[str, str]] = []
    current = [snapshot_companion(spec) for spec in with_args]
    seen_targets: set[tuple[str, str, str | None]] = set()
    for item in current:
        dedup = (str(item["role"]), str(item["path"]), item["git_head"] if item["is_git"] else None)
        if dedup in seen_targets:
            raise ValueError(f"duplicate companion target: {item['spec']}")
        seen_targets.add(dedup)

    for item in current:
        if item["is_git"] and item["git_dirty"]:
            failures.append({
                "code": "COMPANION_DIRTY",
                "detail": f"companion {item['role']} ({item['path']}) has uncommitted or untracked changes",
            })

    if pins_path is not None:
        saved_raw = json.loads(pins_path.read_text(encoding="utf-8"))
        saved = saved_raw.get("companions", [])
        if len(saved) != len(current):
            failures.append({
                "code": "COMPANION_SET_CHANGED",
                "detail": f"saved {len(saved)} companion pin(s), current run passed {len(current)}",
            })
        else:
            by_key_saved = {(c["role"], c["path"]): c for c in saved}
            for item in current:
                key = (item["role"], item["path"])
                prev = by_key_saved.get(key)
                if prev is None:
                    failures.append({
                        "code": "COMPANION_SET_CHANGED",
                        "detail": f"companion {item['role']}={item['path']} was not in saved pins",
                    })
                    continue
                if prev.get("git_head") != item.get("git_head"):
                    failures.append({
                        "code": "COMPANION_MODIFIED",
                        "detail": (
                            f"companion {item['role']} HEAD moved from {prev.get('git_head')} "
                            f"to {item.get('git_head')}"
                        ),
                    })
                if prev.get("tree_sha256") != item.get("tree_sha256"):
                    failures.append({
                        "code": "COMPANION_MODIFIED",
                        "detail": (
                            f"companion {item['role']} ({item['path']}) tree sha256 changed: "
                            f"{prev.get('tree_sha256')} -> {item.get('tree_sha256')}"
                        ),
                    })
    return current, failures


def evaluate_delta(
    repo: Path,
    scanner: Path,
    base_rev: str,
    target_rev: str,
    pillar: int,
    with_args: list[str],
    pins_path: Path | None,
    open_cheats: int = 0,
) -> dict[str, object]:
    base_sha = _resolve_rev(repo, base_rev)
    target_sha = _resolve_rev(repo, target_rev)

    companions, failures = _check_companions(with_args, pins_path)
    notes: list[str] = []

    before_scan = _run_scanner(scanner, repo, base_sha, with_args)
    after_scan = _run_scanner(scanner, repo, target_sha, with_args)
    before = _metrics(before_scan)
    after = _metrics(after_scan)
    changes = _diff_changes(repo, base_sha, target_sha)

    if base_sha == target_sha:
        failures.append({
            "code": "NO_COMMIT_DELTA",
            "detail": f"base and target resolve to the same commit ({base_sha[:12]})",
        })

    # 1. Zero new cheats, skips, Rust escapes, or unpinned actions.
    must_not_increase = (
        ("lean_cheats", "NEW_CHEAT", "Lean proof cheats increased"),
        ("lean_rfl_only_files", "NEW_CHEAT", "rfl-only Lean files increased"),
        ("lean_incomplete", "NEW_CHEAT", "incomplete Lean theorems increased"),
        ("floating_toolchains", "NEW_CHEAT", "floating Lean toolchains increased"),
        ("pending_files", "NEW_CHEAT", "PENDING skip files increased"),
        ("pending_entries", "NEW_CHEAT", "PENDING skip entries increased"),
        ("rust_ignores", "NEW_CHEAT", "Rust #[ignore] markers increased"),
        ("python_skips", "NEW_CHEAT", "Python skip/xfail markers increased"),
        ("unpinned_actions", "NEW_CHEAT", "unpinned workflow actions increased"),
        ("companion_cheats", "NEW_CHEAT", "companion cheats increased"),
        ("pin_unmatched", "NEW_UNMATCHED_PIN", "unmatched external pins increased"),
        ("rust_unsafe", "NEW_RUST_ESCAPE", "non-test Rust unsafe blocks increased"),
        ("rust_panic", "NEW_RUST_ESCAPE", "non-test Rust panic/unreachable macros increased"),
        ("rust_unwrap", "NEW_RUST_ESCAPE", "non-test Rust unwrap/expect calls increased"),
        ("rust_clock", "NEW_RUST_ESCAPE", "non-test Rust wall-clock calls increased"),
    )
    for key, code, label in must_not_increase:
        if after[key] > before[key]:
            failures.append({
                "code": code,
                "detail": f"{label}: {before[key]} -> {after[key]}",
            })

    # 2. Never shrink or delete existing proof assets.
    must_not_decrease = (
        ("contract_files", "DELETED_PROOF_ASSET", "contract files decreased"),
        ("vector_files", "DELETED_PROOF_ASSET", "vector files decreased"),
        ("planted_fault_candidates", "DELETED_PROOF_ASSET", "planted-fault candidates decreased"),
        ("lean_structural", "DELETED_PROOF_ASSET", "structural Lean theorems decreased"),
        ("lean_print_axioms", "DELETED_PROOF_ASSET", "#print axioms audits decreased"),
        ("fuzz_targets", "DELETED_PROOF_ASSET", "fuzz targets decreased"),
        ("boundary_test_files", "DELETED_PROOF_ASSET", "boundary test files decreased"),
        ("spec_codes_referenced", "DELETED_PROOF_ASSET", "referenced spec codes decreased"),
        ("vec_suites_referenced", "DELETED_PROOF_ASSET", "referenced vector suites decreased"),
    )
    for key, code, label in must_not_decrease:
        if after[key] < before[key]:
            failures.append({
                "code": code,
                "detail": f"{label}: {before[key]} -> {after[key]}",
            })

    deleted_protected = [
        c["path"]
        for c in changes
        if c["status"] == "D"
        and PROTECTED_ASSET_RE.search(c["path"])
        and not PENDING_NAME_RE.search(c["path"])
    ]
    for rel in deleted_protected:
        failures.append({
            "code": "DELETED_PROOF_FILE",
            "detail": f"existing proof/test/contract file deleted: {rel}",
        })

    # 3. Pillar ordering prerequisites (I9).
    if pillar in (2, 3, 4) and after["pin_unmatched"] > 0:
        failures.append({
            "code": "UPSTREAM_UNMATCHED_PINS",
            "detail": (
                f"pillar {pillar} cannot close while {after['pin_unmatched']} external pin(s) "
                "remain unmatched (fix Pillar 1 pins first)"
            ),
        })
    if pillar == 4 and after["vec_total_cases"] > 0 and after["vec_suites_referenced"] == 0:
        failures.append({
            "code": "UPSTREAM_VECTORS_UNWIRED",
            "detail": (
                f"pillar 4 cannot close while 0 vector suites are wired against "
                f"{after['vec_total_cases']} attached companion cases (wire Pillar 1/3 vectors first)"
            ),
        })

    # 4. Positive progress on the targeted pillar (I7).
    improvements: list[str] = []
    if pillar == 1:
        checks = (
            ("contract_files", "gt"),
            ("vector_files", "gt"),
            ("planted_fault_candidates", "gt"),
            ("pin_files", "gt"),
            ("unpinned_actions", "lt"),
            ("pin_matched", "gt"),
            ("pin_unmatched", "lt"),
            ("spec_codes_referenced", "gt"),
            ("vec_suites_referenced", "gt"),
        )
        path_re = PILLAR_1_PATH_RE
    elif pillar == 2:
        checks = (
            ("lean_structural", "gt"),
            ("lean_print_axioms", "gt"),
            ("lean_executables", "gt"),
            ("proof_oracle_refs", "gt"),
            ("lean_cheats", "lt"),
            ("lean_incomplete", "lt"),
            ("floating_toolchains", "lt"),
        )
        path_re = PILLAR_2_PATH_RE
    elif pillar == 3:
        checks = (
            ("pending_entries", "lt"),
            ("pending_files", "lt"),
            ("rust_ignores", "lt"),
            ("python_skips", "lt"),
            ("rust_unsafe", "lt"),
            ("rust_panic", "lt"),
            ("rust_unwrap", "lt"),
            ("rust_clock", "lt"),
            ("deny_toml", "gt"),
            ("differential_candidates", "gt"),
            ("spec_codes_referenced", "gt"),
            ("vec_suites_referenced", "gt"),
        )
        path_re = PILLAR_3_PATH_RE
    else:
        checks = (
            ("fuzz_files", "gt"),
            ("fuzz_targets", "gt"),
            ("boundary_test_files", "gt"),
        )
        path_re = PILLAR_4_PATH_RE

    for key, direction in checks:
        if direction == "gt" and after[key] > before[key]:
            improvements.append(f"{key}: {before[key]} -> {after[key]}")
        elif direction == "lt" and after[key] < before[key]:
            improvements.append(f"{key}: {before[key]} -> {after[key]}")

    pillar_touched = [
        c["path"] for c in changes if c["status"] != "D" and path_re.search(c["path"])
    ]
    if not improvements:
        if pillar == 2:
            # Reject rfl-only or decide-only additions when structural/audit counts stay flat;
            # allow non-comment edits to existing structural Lean files (e.g. tightening a
            # theorem or adding a non-vacuity example) with an explicit inspection note.
            existing_lean = [
                c["path"] for c in changes if c["status"] == "M" and c["path"].endswith(".lean")
            ]
            if (
                after["lean_structural"] > 0
                and after["lean_definitional_rfl"] <= before["lean_definitional_rfl"]
                and after["lean_finite_decide"] <= before["lean_finite_decide"]
                and existing_lean
                and _has_non_comment_diff(repo, base_sha, target_sha, existing_lean)
            ):
                improvements.append(
                    f"non-comment changes in existing structural Lean files: {', '.join(existing_lean[:5])}"
                )
                notes.append(
                    "existing structural Lean files changed without increasing theorem/audit count; "
                    "verify strengthened statement or non-vacuity witness directly"
                )
            else:
                failures.append({
                    "code": "NO_PILLAR_PROGRESS",
                    "detail": (
                        f"no measurable improvement for pillar 2 between "
                        f"{base_sha[:12]} and {target_sha[:12]}"
                    ),
                })
        elif pillar_touched and _has_non_comment_diff(repo, base_sha, target_sha, pillar_touched):
            improvements.append(
                f"non-comment changes in pillar {pillar} files: {', '.join(pillar_touched[:5])}"
            )
        else:
            failures.append({
                "code": "NO_PILLAR_PROGRESS",
                "detail": (
                    f"no measurable improvement for pillar {pillar} between "
                    f"{base_sha[:12]} and {target_sha[:12]}"
                ),
            })

    # 5. Remaining cheats/skips in scope (incremental progress is allowed, but gate_eligible stays false).
    remaining_cheats = (
        after["lean_cheats"]
        + after["lean_rfl_only_files"]
        + after["lean_incomplete"]
        + after["floating_toolchains"]
        + after["pending_entries"]
        + after["rust_ignores"]
        + after["python_skips"]
        + after["unpinned_actions"]
        + after["companion_cheats"]
        + after["pin_unmatched"]
        + max(0, int(open_cheats))
    )
    if remaining_cheats > 0:
        notes.append(
            f"{remaining_cheats} cheat/skip/pin/open item(s) still remain in scope; "
            "this change is incremental progress, not gate-ready"
        )
    else:
        notes.append(
            "check_delta verifies mechanical diff metrics alone; independent review is still "
            "required before certifying gate readiness (never self-certify)"
        )

    ok = len(failures) == 0
    return {
        "delta_version": DELTA_VERSION,
        "ok": ok,
        "gate_eligible": ok and remaining_cheats == 0,
        "open_cheats": max(0, int(open_cheats)),
        "independent_review_checked": False,
        "pillar": pillar,
        "base": base_sha,
        "target": target_sha,
        "changed_files": changes,
        "improvements": improvements,
        "failures": failures,
        "notes": notes,
        "companions": companions,
        "before": before,
        "after": after,
    }


def _format_text(report: dict[str, object]) -> str:
    lines = [
        f"check_delta {report['delta_version']} pillar={report['pillar']} "
        f"base={str(report['base'])[:12]} target={str(report['target'])[:12]} "
        f"status={'PASS' if report['ok'] else 'FAIL'} "
        f"gate_eligible={'yes' if report['gate_eligible'] else 'no'} "
        f"independent_review_checked=no",
        f"changed_files: {len(report['changed_files'])}",
    ]
    for item in report["changed_files"]:
        lines.append(f"  {item['status']}  {item['path']}")
    lines.append("improvements:")
    if report["improvements"]:
        for item in report["improvements"]:
            lines.append(f"  + {item}")
    else:
        lines.append("  (none)")
    if report["companions"]:
        lines.append("companions:")
        for c in report["companions"]:
            lines.append(
                f"  {c['role']} path={Path(c['path']).name} "
                f"tree_sha256={str(c['tree_sha256'])[:16]} "
                f"git_dirty={'yes' if c['git_dirty'] else 'no'}"
            )
    if report["failures"]:
        lines.append("failures:")
        for f in report["failures"]:
            lines.append(f"  FAIL {f['code']}: {f['detail']}")
    if report["notes"]:
        lines.append("notes:")
        for n in report["notes"]:
            lines.append(f"  NOTE {n}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mechanical before/after proof-delta and companion-immutability gate for prove-unproven."
    )
    parser.add_argument("revs", nargs="*", help="BASE_REV TARGET_REV (required unless --save-pins is used)")
    parser.add_argument("--pillar", type=int, choices=(1, 2, 3, 4), help="Target verification pillar (1-4)")
    parser.add_argument(
        "--with",
        dest="with_companions",
        action="append",
        default=[],
        metavar="ROLE=TARGET",
        help="Repeatable local companion checkout (same syntax as scan_pillars.py).",
    )
    parser.add_argument("--save-pins", type=Path, help="Snapshot --with companion hashes to JSON and exit.")
    parser.add_argument(
        "--companion-pins",
        type=Path,
        help="Verify --with companions are byte-for-byte unchanged against a --save-pins JSON file.",
    )
    parser.add_argument(
        "--scanner",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "find-unproven" / "scan_pillars.py",
        help="Path to sibling find-unproven/scan_pillars.py.",
    )
    parser.add_argument(
        "--open-cheats",
        type=int,
        default=0,
        help="Count of non-code cheats/blockers from find-unproven (e.g. single-author unreviewed) still open.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args(argv)

    try:
        if args.save_pins is not None:
            if args.revs:
                raise ValueError("--save-pins takes no revision arguments")
            companions = [snapshot_companion(spec) for spec in args.with_companions]
            seen_targets: set[tuple[str, str, str | None]] = set()
            for c in companions:
                dedup = (str(c["role"]), str(c["path"]), c["git_head"] if c["is_git"] else None)
                if dedup in seen_targets:
                    raise ValueError(f"duplicate companion target: {c['spec']}")
                seen_targets.add(dedup)
            dirty = [c for c in companions if c["is_git"] and c["git_dirty"]]
            if dirty:
                names = ", ".join(f"{c['role']}({c['path']})" for c in dirty)
                raise ValueError(f"cannot pin dirty git companion(s): {names}")
            payload = {"delta_version": DELTA_VERSION, "companions": companions}
            args.save_pins.parent.mkdir(parents=True, exist_ok=True)
            args.save_pins.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            if args.json:
                print(json.dumps(payload, indent=2, sort_keys=True))
            else:
                print(f"saved {len(companions)} companion pin(s) to {args.save_pins}")
            return 0

        if len(args.revs) != 2 or args.pillar is None:
            parser.error("provide BASE_REV TARGET_REV and --pillar {1,2,3,4} (or use --save-pins)")

        if not args.scanner.is_file():
            raise RuntimeError(f"sibling scanner not found: {args.scanner}")

        report = evaluate_delta(
            repo=Path.cwd(),
            scanner=args.scanner.resolve(),
            base_rev=args.revs[0],
            target_rev=args.revs[1],
            pillar=args.pillar,
            with_args=args.with_companions,
            pins_path=args.companion_pins,
            open_cheats=args.open_cheats,
        )
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"check_delta error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_format_text(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
