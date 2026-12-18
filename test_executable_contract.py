"""Mechanical test suite for plugins/shoalmark/skills/create-executable-contract."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import mock


HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "plugins" / "shoalmark" / "skills" / "create-executable-contract" / "scripts" / "check_contract.py"


def _run(*args):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    )


def run_checks(results=None):
    if results is None:
        results = []

    def check(label, ok, detail=""):
        results.append((label, bool(ok), detail))

    r_self = _run("self-test")
    check("check_contract.py self-test passes all 51 adversarial invariants",
          r_self.returncode == 0 and "SELF_TEST_PASS: 51/51" in r_self.stdout,
          r_self.stdout + r_self.stderr)

    # Verify load_replay passes exact ["hail", "replay", "--json", "--repo", <dir>] without needing a live binary
    spec = importlib.util.spec_from_file_location("_check_contract_mod", str(SCRIPT))
    cc_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cc_mod)
    captured_cmd = []

    def _fake_run(cmd, **kwargs):
        captured_cmd.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, stdout='{"verdict": "read"}', stderr="")

    with mock.patch.object(cc_mod.subprocess, "run", side_effect=_fake_run):
        rec_sample = Path("sample-record-dir")
        out_rep = cc_mod.load_replay(None, rec_sample)
    check("load_replay invokes exact hail replay --json --repo <dir>",
          captured_cmd == [["hail", "replay", "--json", "--repo", str(rec_sample)]] and out_rep == {"verdict": "read"},
          str(captured_cmd))

    with tempfile.TemporaryDirectory(prefix="exec-contract-") as td:
        root = Path(td)
        contract = root / "contract.toml"
        contract.write_text(
            '[contract]\n'
            'id = "ci-smoke"\n'
            'version = 1\n'
            'evidence = "local"\n'
            'expires-at = "2026-12-20T23:59:59Z"\n'
            'max-rounds = 2\n'
            'reserved-acts = ["merge-to-main", "tag", "release", "deploy", "edit-contract"]\n\n'
            '[[step]]\n'
            'id = "api-fix"\n'
            'author = "builder"\n'
            'reviewer = "checker"\n'
            'action = "stage-dev"\n'
            'depends-on = []\n\n'
            '[[step]]\n'
            'id = "ui-wire"\n'
            'author = "builder"\n'
            'reviewer = "checker"\n'
            'action = "stage-dev"\n'
            'depends-on = ["api-fix"]\n',
            encoding="utf-8",
        )
        sha = hashlib.sha256(contract.read_bytes()).hexdigest()
        ledger = root / "ledger.jsonl"
        ledger.write_text(
            '{"event":"open","step":"api-fix"}\n'
            '{"event":"submit","id":"s1","step":"api-fix","author":"builder","commit":"deadbeef"}\n'
            '{"event":"verdict","id":"v1","submission":"s1","reviewer":"checker","verdict":"ready","commit":"deadbeef"}\n',
            encoding="utf-8",
        )

        r_val = _run("validate", str(contract), "--contract-sha256", sha)
        val_data = json.loads(r_val.stdout) if r_val.returncode == 0 else {}
        check("CLI validate passes with exact --contract-sha256",
              r_val.returncode == 0 and val_data.get("valid") is True and val_data.get("steps") == 2,
              r_val.stdout + r_val.stderr)

        r_allow = _run("gate", str(contract), "api-fix", "--ledger", str(ledger),
                       "--now", "2026-12-16T12:00:00Z", "--contract-sha256", sha)
        allow_data = json.loads(r_allow.stdout) if r_allow.stdout.strip() else {}
        check("CLI gate returns ALLOW (exit 0) with contract_pinned=True on matching hash",
              r_allow.returncode == 0 and allow_data.get("verdict") == "ALLOW"
              and allow_data.get("contract_pinned") is True,
              r_allow.stdout + r_allow.stderr)

        r_unpinned = _run("gate", str(contract), "api-fix", "--ledger", str(ledger),
                          "--now", "2026-12-16T12:00:00Z")
        unpinned_data = json.loads(r_unpinned.stdout) if r_unpinned.stdout.strip() else {}
        check("CLI gate reports contract_pinned=False when --contract-sha256 is omitted",
              r_unpinned.returncode == 0 and unpinned_data.get("verdict") == "ALLOW"
              and unpinned_data.get("contract_pinned") is False,
              r_unpinned.stdout + r_unpinned.stderr)

        r_dep = _run("gate", str(contract), "ui-wire", "--ledger", str(ledger),
                     "--now", "2026-12-16T12:00:00Z", "--contract-sha256", sha)
        dep_data = json.loads(r_dep.stdout) if r_dep.stdout.strip() else {}
        check("CLI gate returns HOLD (exit 1) on unmet dependency",
              r_dep.returncode == 1 and dep_data.get("verdict") == "HOLD"
              and "dependency-open:api-fix" in dep_data.get("reasons", []),
              r_dep.stdout + r_dep.stderr)

        r_bad = _run("gate", str(contract), "api-fix", "--ledger", str(ledger),
                     "--now", "2026-12-16T12:00:00Z", "--contract-sha256", "0" * 64)
        bad_data = json.loads(r_bad.stdout) if r_bad.stdout.strip() else {}
        check("CLI gate fails closed with clean JSON HOLD and contract_pinned=True on contract-hash-mismatch",
              r_bad.returncode == 1 and "Traceback" not in (r_bad.stdout + r_bad.stderr)
              and bad_data.get("verdict") == "HOLD" and bad_data.get("contract_pinned") is True
              and "contract-hash-mismatch" in bad_data.get("reasons", []),
              r_bad.stdout + r_bad.stderr)

        r_front = _run("frontier", str(contract), "--ledger", str(ledger),
                       "--now", "2026-12-16T12:00:00Z", "--contract-sha256", sha)
        front_data = json.loads(r_front.stdout) if r_front.stdout.strip() else {}
        check("CLI frontier reports in_force=True and blocks ui-wire until api-fix closes",
              r_front.returncode == 0 and front_data.get("in_force") is True
              and front_data.get("blocked") == ["ui-wire"],
              r_front.stdout + r_front.stderr)

        r_dock = _run("docket", str(contract), "--ledger", str(ledger),
                      "--now", "2026-12-16T12:00:00Z", "--contract-sha256", sha, "--fail-on-hold")
        dock_data = json.loads(r_dock.stdout) if r_dock.stdout.strip() else {}
        check("CLI docket --fail-on-hold exits 1 while ui-wire is held",
              r_dock.returncode == 1 and len(dock_data.get("held_steps", [])) == 1,
              r_dock.stdout + r_dock.stderr)

        # C2: malformed or schema-invalid contracts fail closed with clean JSON and zero Python traceback
        bad_toml = root / "malformed.toml"
        bad_toml.write_text("[contract\nbroken = [1, 2\n", encoding="utf-8")
        r_mval = _run("validate", str(bad_toml))
        mval_data = json.loads(r_mval.stdout) if r_mval.stdout.strip() else {}
        r_mgate = _run("gate", str(bad_toml), "api-fix", "--ledger", str(ledger))
        mgate_data = json.loads(r_mgate.stdout) if r_mgate.stdout.strip() else {}
        bad_schema = root / "bad_schema.toml"
        bad_schema.write_text('[contract]\nid = "empty"\n', encoding="utf-8")
        r_sval = _run("validate", str(bad_schema))
        sval_data = json.loads(r_sval.stdout) if r_sval.stdout.strip() else {}
        check("C2: malformed or invalid contract returns structured JSON refusal and exit 1 with zero traceback",
              r_mval.returncode == 1 and mval_data.get("valid") is False
              and r_mgate.returncode == 1 and mgate_data.get("verdict") == "HOLD"
              and r_sval.returncode == 1 and sval_data.get("valid") is False
              and "Traceback" not in (r_mval.stdout + r_mval.stderr + r_mgate.stdout + r_mgate.stderr + r_sval.stdout + r_sval.stderr),
              f"mval={r_mval.returncode}:{r_mval.stdout}{r_mval.stderr} mgate={r_mgate.returncode}:{r_mgate.stdout}{r_mgate.stderr} sval={r_sval.returncode}:{r_sval.stdout}{r_sval.stderr}")

        # Windows portability guard: never reopen NamedTemporaryFile by name in tracked Python files
        ntf_hits = [
            p.relative_to(HERE).as_posix()
            for p in sorted(HERE.rglob("*.py"))
            if "NamedTemporaryFile" in p.read_text(encoding="utf-8") and p.name != "test_executable_contract.py"
        ]
        check("Windows guard: no tracked Python script or test uses NamedTemporaryFile",
              not ntf_hits, "; ".join(ntf_hits))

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
