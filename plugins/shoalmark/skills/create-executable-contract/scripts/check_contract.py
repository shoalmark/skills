#!/usr/bin/env python3
"""Generalized executable contract evaluator with pluggable evidence adapters.

Supports three evidence backends normalized into one deterministic gate engine:
- `local`  (--ledger <ledger.jsonl> [--git-repo <dir>]): standalone unsigned
           local JSONL ledger + optional git commit check (zero hail required).
- `github` (--github-pr <pr.json>): offline GitHub PR JSON snapshot
           (`gh pr view <N> --json number,state,author,headRefOid,commits,reviews`).
- `hail`   (--replay <file.json> | --record <dir>): tamper-evident `hail/2`
           matter binding directly over `hail replay --json` (zero custom parser).

Fails closed on:
- unknown keys in `[contract]`, `[[step]]`, or `[[submatter]]`, malformed fields,
  bad `version`, self-approval, dependency cycles, empty `reserved-acts`, actions
  colliding with `reserved-acts`, or contract SHA-256 mismatch (`--contract-sha256`);
- backend integrity stops (corrupt local ledger, missing git commit, non-read
  hail replay, early `not-judged` stop, merge commit, mutated events, record-id
  mismatch);
- expiry, active STOPs, open Owner decision asks, already-closed targets
  (`matter-already-closed`), unmet dependencies, missing/wrong-author/unstanding
  submissions, round-cap breaches counting ALL submissions including withdrawn
  ones (`rounds > max-rounds`), stale commit-SHA approvals, or missing/wrong-seat/
  non-ready reviewer verdicts.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile
try:
    import tomllib
except ImportError:  # pragma: no cover - Python 3.9/3.10 fallback
    tomllib = None
from typing import Any

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EVIDENCE_KINDS = frozenset({"hail", "local", "github"})
CONTRACT_KEYS = frozenset({"id", "version", "evidence", "record-id", "expires-at", "max-rounds", "reserved-acts"})
STEP_KEYS = frozenset({
    "id", "author", "reviewer", "owner-seat", "review-seat",
    "action", "depends-on", "matter-id", "matter-name", "pr", "max-rounds",
})
LOCAL_EVENTS = frozenset({"open", "submit", "withdraw", "verdict", "close", "stop", "resume", "ask", "decide"})
HAIL_ID_RE = re.compile(r"^\d{8}T\d{4}Z-(.+)-[0-9a-hjkmnp-tv-z]{6}$")


def parse_utc(value: Any) -> dt.datetime:
    if isinstance(value, dt.datetime):
        if value.tzinfo is None:
            raise ValueError(f"timestamp missing timezone offset: {value!r}")
        return value.astimezone(dt.timezone.utc)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp must be a non-empty ISO-8601 UTC string or TOML offset datetime")
    norm = value[:-1] + "+00:00" if value.endswith("Z") else value
    val = dt.datetime.fromisoformat(norm)
    if val.tzinfo is None:
        raise ValueError(f"timestamp missing timezone offset: {value}")
    return val.astimezone(dt.timezone.utc)


def _contract_evidence_kind(c: dict[str, Any]) -> str:
    ev = c.get("evidence")
    if ev is not None:
        if not isinstance(ev, str) or ev not in EVIDENCE_KINDS:
            raise ValueError(f"contract.evidence must be one of {sorted(EVIDENCE_KINDS)}")
        return ev
    return "hail"


def _contract_steps(doc: dict[str, Any]) -> list[dict[str, Any]]:
    has_step = "step" in doc
    has_sub = "submatter" in doc
    if has_step and has_sub:
        raise ValueError("use either [[step]] or [[submatter]], not both")
    raw = doc.get("step") if has_step else doc.get("submatter")
    if not isinstance(raw, list) or not raw:
        raise ValueError("at least one [[step]] (or [[submatter]]) entry is required")
    return raw


def _step_author(s: dict[str, Any]) -> str | None:
    if "author" in s and "owner-seat" in s:
        raise ValueError(f"step {s.get('id')}: use either author or owner-seat, not both")
    val = s.get("author") if "author" in s else s.get("owner-seat")
    return val if isinstance(val, str) and val.strip() else None


def _step_reviewer(s: dict[str, Any]) -> str | None:
    if "reviewer" in s and "review-seat" in s:
        raise ValueError(f"step {s.get('id')}: use either reviewer or review-seat, not both")
    val = s.get("reviewer") if "reviewer" in s else s.get("review-seat")
    return val if isinstance(val, str) and val.strip() else None


def _parse_toml_scalar(raw: str) -> Any:
    s = raw.strip()
    if not s:
        raise ValueError("empty TOML value")
    if s.startswith('"'):
        return json.loads(s)
    if s.startswith("'") and s.endswith("'") and len(s) >= 2 and "'" not in s[1:-1]:
        return s[1:-1]
    if s == "true":
        return True
    if s == "false":
        return False
    if s.startswith("["):
        return json.loads(s)
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", s):
        return parse_utc(s.replace(" ", "T"))
    raise ValueError(f"unsupported TOML value: {s!r}")


def _strip_toml_comment(line: str) -> str:
    in_dq = False
    in_sq = False
    esc = False
    for idx, ch in enumerate(line):
        if esc:
            esc = False
            continue
        if in_dq:
            if ch == "\\":
                esc = True
            elif ch == '"':
                in_dq = False
        elif in_sq:
            if ch == "'":
                in_sq = False
        else:
            if ch == '"':
                in_dq = True
            elif ch == "'":
                in_sq = True
            elif ch == "#":
                return line[:idx]
    return line


def _parse_contract_toml_fallback(text: str) -> dict[str, Any]:
    """Fail-closed stdlib TOML parser for flat contract files on Python 3.9/3.10."""
    doc: dict[str, Any] = {}
    current: dict[str, Any] | None = None
    buf = ""
    bracket_depth = 0
    for raw_line in text.splitlines():
        cleaned = _strip_toml_comment(raw_line).strip()
        if not cleaned and not buf:
            continue
        if buf:
            buf += " " + cleaned
            bracket_depth += cleaned.count("[") - cleaned.count("]")
            if bracket_depth > 0:
                continue
            line = buf
            buf = ""
            bracket_depth = 0
        else:
            line = cleaned
            if "=" in line:
                _, _, rhs = line.partition("=")
                depth = rhs.count("[") - rhs.count("]")
                if depth > 0:
                    buf = line
                    bracket_depth = depth
                    continue
        if line.startswith("[[") and line.endswith("]]"):
            name = line[2:-2].strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
                raise ValueError(f"invalid TOML array table: {line}")
            entry: dict[str, Any] = {}
            doc.setdefault(name, []).append(entry)
            current = entry
            continue
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1].strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
                raise ValueError(f"invalid TOML table: {line}")
            if name in doc:
                raise ValueError(f"duplicate TOML table: {name}")
            tbl: dict[str, Any] = {}
            doc[name] = tbl
            current = tbl
            continue
        if "=" not in line:
            raise ValueError(f"invalid TOML line: {line!r}")
        key, _, val = line.partition("=")
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            raise ValueError(f"invalid TOML key: {key!r}")
        target = doc if current is None else current
        if key in target:
            raise ValueError(f"duplicate TOML key: {key}")
        target[key] = _parse_toml_scalar(val)
    if buf:
        raise ValueError("unterminated TOML array")
    return doc


def _loads_toml(text: str) -> dict[str, Any]:
    if tomllib is not None:
        return tomllib.loads(text)
    return _parse_contract_toml_fallback(text)


def load_contract(
    path: pathlib.Path,
    *,
    require_record_id: bool = True,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    raw = path.read_bytes()
    if expected_sha256 is not None:
        if not HEX64_RE.match(expected_sha256):
            raise ValueError("--contract-sha256 must be 64 lower-case hex digits")
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected_sha256:
            raise ValueError(f"contract-hash-mismatch: expected {expected_sha256}, got {actual}")
    doc = _loads_toml(raw.decode("utf-8"))
    validate_contract(doc, require_record_id=require_record_id)
    return doc


def validate_contract(doc: dict[str, Any], *, require_record_id: bool = True) -> None:
    top_unknown = set(doc.keys()) - {"contract", "step", "submatter"}
    if top_unknown:
        raise ValueError(f"unknown top-level key(s): {sorted(top_unknown)}")

    c = doc.get("contract")
    if not isinstance(c, dict):
        raise ValueError("missing [contract] table")
    c_unknown = set(c.keys()) - CONTRACT_KEYS
    if c_unknown:
        raise ValueError(f"unknown key(s) in [contract]: {sorted(c_unknown)}")

    if not isinstance(c.get("id"), str) or not c["id"].strip():
        raise ValueError("contract.id must be a non-empty string")
    if "expires-at" not in c:
        raise ValueError("contract.expires-at is required")
    parse_utc(c["expires-at"])

    ver = c.get("version", 1)
    if not isinstance(ver, int) or isinstance(ver, bool) or ver < 1:
        raise ValueError("contract.version must be an integer >= 1")

    ev_kind = _contract_evidence_kind(c)
    rec_id = c.get("record-id")
    if rec_id is not None:
        if not isinstance(rec_id, str) or not HEX64_RE.fullmatch(rec_id):
            raise ValueError("contract.record-id must be 64 lower-case hex digits")
    elif ev_kind == "hail" and require_record_id:
        raise ValueError("contract.record-id is required for hail evidence (64 lower-case hex digits)")

    max_rounds = c.get("max-rounds", 3)
    if not isinstance(max_rounds, int) or isinstance(max_rounds, bool) or max_rounds < 1:
        raise ValueError("contract.max-rounds must be an integer >= 1")

    reserved = c.get("reserved-acts")
    if (
        not isinstance(reserved, list)
        or not reserved
        or not all(isinstance(x, str) and KEBAB_RE.fullmatch(x) for x in reserved)
    ):
        raise ValueError("contract.reserved-acts must be a non-empty list of lowercase kebab-case strings")

    steps = _contract_steps(doc)
    by_id: dict[str, dict[str, Any]] = {}
    for s in steps:
        if not isinstance(s, dict):
            raise ValueError("every [[step]] / [[submatter]] must be a table")
        s_unknown = set(s.keys()) - STEP_KEYS
        if s_unknown:
            raise ValueError(f"unknown key(s) in step: {sorted(s_unknown)}")

        sid = s.get("id")
        if not isinstance(sid, str) or not sid.strip():
            raise ValueError("step.id must be a non-empty string")
        if sid in by_id:
            raise ValueError(f"duplicate step id: {sid}")
        by_id[sid] = s

        author = _step_author(s)
        reviewer = _step_reviewer(s)
        if not author or not reviewer:
            raise ValueError(f"step {sid}: author/owner-seat and reviewer/review-seat must be non-empty strings")
        if author == reviewer:
            raise ValueError(f"step {sid}: self-approval forbidden (author == reviewer == {author})")

        action = s.get("action", "")
        if not isinstance(action, str) or not KEBAB_RE.fullmatch(action):
            raise ValueError(f"step {sid}: action must be a lowercase kebab-case string")
        if action in reserved:
            raise ValueError(f"step {sid}: action {action!r} is listed in contract.reserved-acts")

        for opt in ("matter-id", "matter-name"):
            if opt in s and (not isinstance(s[opt], str) or not s[opt].strip()):
                raise ValueError(f"step {sid}: {opt} must be a non-empty string")
        if "pr" in s and (not isinstance(s["pr"], int) or isinstance(s["pr"], bool) or s["pr"] < 1):
            raise ValueError(f"step {sid}: pr must be a positive integer")

        mr = s.get("max-rounds", max_rounds)
        if not isinstance(mr, int) or isinstance(mr, bool) or mr < 1:
            raise ValueError(f"step {sid}: max-rounds must be an integer >= 1")

        deps = s.get("depends-on", [])
        if not isinstance(deps, list) or not all(isinstance(d, str) and d.strip() for d in deps):
            raise ValueError(f"step {sid}: depends-on must be a list of step ids")

    for sid, s in by_id.items():
        for dep in s.get("depends-on", []):
            if dep not in by_id:
                raise ValueError(f"step {sid}: unknown dependency {dep!r}")

    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(node: str) -> None:
        if node in visiting:
            raise ValueError(f"dependency cycle involving step {node!r}")
        if node in visited:
            return
        visiting.add(node)
        for dep in by_id[node].get("depends-on", []):
            dfs(dep)
        visiting.remove(node)
        visited.add(node)

    for sid in by_id:
        dfs(sid)


def _git_commit_exists(git_repo: pathlib.Path, sha: str) -> bool:
    if not sha or not re.fullmatch(r"[0-9a-fA-F]{7,64}", sha):
        return False
    p = subprocess.run(
        ["git", "--no-optional-locks", "cat-file", "-e", f"{sha}^{{commit}}"],
        cwd=str(git_repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return p.returncode == 0


def load_local_ledger(ledger_path: pathlib.Path, git_repo: pathlib.Path | None = None) -> dict[str, Any]:
    """Normalize a standalone unsigned local JSONL ledger into canonical Evidence."""
    matters: dict[str, dict[str, Any]] = {}
    hails: list[dict[str, Any]] = []
    subs_by_id: dict[str, dict[str, Any]] = {}
    subs_order: list[str] = []
    stops: list[dict[str, Any]] = []
    asks_by_id: dict[str, dict[str, Any]] = {}
    integrity_errors: list[str] = []

    raw_lines = ledger_path.read_text(encoding="utf-8").splitlines()
    for lineno, line in enumerate(raw_lines, start=1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        try:
            ev = json.loads(s)
        except json.JSONDecodeError:
            return {"verdict": "error", "evidence_kind": "local", "trust_level": "local-unsigned", "extra_integrity": [f"ledger-corrupt:line-{lineno}"]}
        if not isinstance(ev, dict) or ev.get("event") not in LOCAL_EVENTS:
            return {"verdict": "error", "evidence_kind": "local", "trust_level": "local-unsigned", "extra_integrity": [f"ledger-corrupt:line-{lineno}"]}

        kind = ev["event"]
        if kind == "open":
            step = ev.get("step")
            if not isinstance(step, str) or not step.strip():
                return {"verdict": "error", "evidence_kind": "local", "trust_level": "local-unsigned", "extra_integrity": [f"ledger-corrupt:line-{lineno}"]}
            matters[step] = {"id": step, "sha256": "", "name": step, "status": "open"}
        elif kind == "close":
            step = ev.get("step")
            if isinstance(step, str) and step in matters:
                matters[step]["status"] = "closed"
            elif isinstance(step, str) and step.strip():
                matters[step] = {"id": step, "sha256": "", "name": step, "status": "closed"}
        elif kind == "submit":
            sid = ev.get("id")
            step = ev.get("step")
            author = ev.get("author")
            commit = ev.get("commit", "")
            if not all(isinstance(x, str) and x.strip() for x in (sid, step, author, commit)):
                return {"verdict": "error", "evidence_kind": "local", "trust_level": "local-unsigned", "extra_integrity": [f"ledger-corrupt:line-{lineno}"]}
            if git_repo is not None and not _git_commit_exists(git_repo, commit):
                integrity_errors.append(f"commit-not-found:{commit}")
            if step not in matters:
                matters[step] = {"id": step, "sha256": "", "name": step, "status": "open"}
            hails.append({"id": sid, "sha256": commit, "from": author, "result": "stands"})
            rec = {"id": sid, "sha256": commit, "head": commit, "matter": step, "withdrawn": False, "ready": []}
            subs_by_id[sid] = rec
            subs_order.append(sid)
        elif kind == "withdraw":
            sid = ev.get("id")
            if isinstance(sid, str) and sid in subs_by_id:
                subs_by_id[sid]["withdrawn"] = True
        elif kind == "verdict":
            vid = ev.get("id")
            sub_ref = ev.get("submission")
            reviewer = ev.get("reviewer")
            vword = ev.get("verdict")
            vcommit = ev.get("commit", "")
            if not all(isinstance(x, str) and x.strip() for x in (vid, sub_ref, reviewer, vword)):
                return {"verdict": "error", "evidence_kind": "local", "trust_level": "local-unsigned", "extra_integrity": [f"ledger-corrupt:line-{lineno}"]}
            hails.append({"id": vid, "sha256": vcommit, "from": reviewer, "result": "stands"})
            if sub_ref in subs_by_id and vword == "ready":
                # Commit-SHA pin: reviewer verdict MUST match the exact submitted commit SHA
                if vcommit and vcommit == subs_by_id[sub_ref]["head"]:
                    subs_by_id[sub_ref]["ready"].append(vid)
        elif kind == "stop":
            stops.append({"id": f"stop-{lineno}", "reason": ev.get("reason", "")})
        elif kind == "resume":
            stops.clear()
        elif kind == "ask":
            aid = ev.get("id")
            if not isinstance(aid, str) or not aid.strip():
                return {"verdict": "error", "evidence_kind": "local", "trust_level": "local-unsigned", "extra_integrity": [f"ledger-corrupt:line-{lineno}"]}
            asks_by_id[aid] = {"id": aid, "matter": ev.get("step"), "state": ev.get("state", "open")}
        elif kind == "decide":
            aid = ev.get("id")
            if isinstance(aid, str) and aid in asks_by_id:
                asks_by_id[aid]["state"] = "decided"

    return {
        "verdict": "read",
        "evidence_kind": "local",
        "trust_level": "local-unsigned",
        "extra_integrity": integrity_errors,
        "merge": None,
        "changed": [],
        "stops": stops,
        "asks": list(asks_by_id.values()),
        "matters": list(matters.values()),
        "hails": hails,
        "submissions": [subs_by_id[k] for k in subs_order],
    }


def load_github_pr(pr_path: pathlib.Path, step_id: str, expected_pr: int | None = None) -> dict[str, Any]:
    """Normalize saved `gh pr view --json` output into canonical Evidence."""
    try:
        pr = json.loads(pr_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"verdict": "error", "evidence_kind": "github", "trust_level": "github-pr", "extra_integrity": ["github-pr-json-corrupt"]}
    if not isinstance(pr, dict):
        return {"verdict": "error", "evidence_kind": "github", "trust_level": "github-pr", "extra_integrity": ["github-pr-json-corrupt"]}

    extra_integrity: list[str] = []
    if expected_pr is not None:
        pr_num = pr.get("number")
        if not isinstance(pr_num, int) or isinstance(pr_num, bool) or pr_num != expected_pr:
            extra_integrity.append(f"github-pr-number-mismatch:expected-{expected_pr}-got-{pr_num}")

    state_raw = str(pr.get("state", "OPEN")).upper()
    status = "closed" if state_raw in ("MERGED", "CLOSED") else "open"
    author_obj = pr.get("author") or {}
    author = author_obj.get("login") if isinstance(author_obj, dict) else str(author_obj)
    head_oid = str(pr.get("headRefOid") or "")
    commits = pr.get("commits") if isinstance(pr.get("commits"), list) else []
    reviews = pr.get("reviews") if isinstance(pr.get("reviews"), list) else []

    hails: list[dict[str, Any]] = []
    submissions: list[dict[str, Any]] = []
    # Count review rounds: 1 + count of CHANGES_REQUESTED reviews (each requests a new round)
    changes_req_count = sum(1 for r in reviews if isinstance(r, dict) and str(r.get("state", "")).upper() == "CHANGES_REQUESTED")
    for idx in range(changes_req_count):
        submissions.append({"id": f"pr-round-{idx + 1}", "sha256": "", "head": "", "matter": step_id, "withdrawn": False, "ready": []})

    if head_oid and author:
        sub_id = f"pr-head-{head_oid[:12]}"
        hails.append({"id": sub_id, "sha256": head_oid, "from": author, "result": "stands"})
        # Keep only the latest non-comment review state per reviewer
        latest_by_reviewer: dict[str, dict[str, Any]] = {}
        for idx, r in enumerate(reviews):
            if not isinstance(r, dict):
                continue
            r_state = str(r.get("state", "")).upper()
            if r_state not in ("APPROVED", "CHANGES_REQUESTED"):
                continue
            r_auth = r.get("author") or {}
            r_login = r_auth.get("login") if isinstance(r_auth, dict) else str(r_auth)
            r_commit_obj = r.get("commit") or {}
            r_oid = r_commit_obj.get("oid") if isinstance(r_commit_obj, dict) else str(r.get("commitOid") or "")
            if r_login:
                latest_by_reviewer[r_login] = {"id": f"pr-rev-{idx + 1}", "state": r_state, "oid": r_oid}

        ready_ids: list[str] = []
        any_changes_requested = any(v["state"] == "CHANGES_REQUESTED" for v in latest_by_reviewer.values())
        if not any_changes_requested:
            for r_login, info in latest_by_reviewer.items():
                if info["state"] == "APPROVED" and info["oid"] == head_oid:
                    hails.append({"id": info["id"], "sha256": head_oid, "from": r_login, "result": "stands"})
                    ready_ids.append(info["id"])

        submissions.append({"id": sub_id, "sha256": head_oid, "head": head_oid, "matter": step_id, "withdrawn": False, "ready": ready_ids})

    if not (commits or head_oid):
        extra_integrity.append("github-pr-missing-head")
    return {
        "verdict": "read",
        "evidence_kind": "github",
        "trust_level": "github-pr",
        "extra_integrity": extra_integrity,
        "merge": None,
        "changed": [],
        "stops": [],
        "asks": [],
        "matters": [{"id": step_id, "sha256": "", "name": step_id, "status": status}],
        "hails": hails,
        "submissions": submissions,
    }


def load_replay(replay_path: pathlib.Path | None, record_dir: pathlib.Path | None) -> dict[str, Any]:
    if replay_path is not None:
        data = json.loads(replay_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("replay JSON root must be an object")
        return data
    if record_dir is not None:
        proc = subprocess.run(
            ["hail", "replay", "--json", "--repo", str(record_dir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"hail replay --json failed (exit {proc.returncode}): {proc.stderr.strip()}")
        data = json.loads(proc.stdout)
        if not isinstance(data, dict):
            raise ValueError("replay JSON root must be an object")
        return data
    raise ValueError("provide --replay <file.json> or --record <dir> for hail evidence")


def _standing_hails_by_id(replay: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for h in replay.get("hails", []):
        if isinstance(h, dict) and h.get("result") == "stands" and isinstance(h.get("id"), str):
            out[h["id"]] = h
    return out


def _hail_sender(h: dict[str, Any]) -> str | None:
    for key in ("sender", "from", "signer"):
        val = h.get(key)
        if isinstance(val, str) and val.strip():
            return val.split(" ")[0]
    hid = h.get("id")
    if isinstance(hid, str):
        m = HAIL_ID_RE.match(hid)
        if m:
            return m.group(1)
    return None


def _exact_ref_matches(ref_val: Any, m_id: str, m_sha: str) -> bool:
    if not isinstance(ref_val, str) or not m_id:
        return False
    if ref_val == m_id:
        return True
    if m_sha and ref_val == f"{m_id} {m_sha}":
        return True
    return False


def _record_integrity_reasons(doc: dict[str, Any], replay: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    extra = replay.get("extra_integrity")
    if isinstance(extra, list):
        reasons.extend(str(x) for x in extra)
    if replay.get("verdict") != "read":
        reasons.append("replay-not-read")
        return sorted(set(reasons))

    ev_kind = _contract_evidence_kind(doc["contract"])
    if ev_kind == "hail":
        pinned = doc["contract"].get("record-id")
        actual_id = replay.get("record-id")
        if not pinned or actual_id != pinned:
            reasons.append("record-id-mismatch")

    if replay.get("merge") is not None:
        reasons.append("record-merge-stop")

    if replay.get("changed"):
        reasons.append("events-mutated")

    for h in replay.get("hails", []):
        if isinstance(h, dict) and h.get("result") == "not-judged":
            reasons.append("replay-stopped-early")
            break

    return sorted(set(reasons))


def _matter_for_submatter(sub: dict[str, Any], replay: dict[str, Any]) -> tuple[dict[str, Any] | None, bool]:
    matters = [m for m in replay.get("matters", []) if isinstance(m, dict)]
    if sub.get("matter-id"):
        hits = [m for m in matters if m.get("id") == sub["matter-id"]]
    else:
        target_name = sub.get("matter-name") or sub["id"]
        hits = [m for m in matters if m.get("name") == target_name]
    if not hits:
        return None, False
    if len(hits) > 1:
        return None, True
    return hits[0], False


def _submatter_submissions(matter: dict[str, Any], replay: dict[str, Any]) -> list[dict[str, Any]]:
    m_id = str(matter.get("id", ""))
    m_sha = str(matter.get("sha256", ""))
    return [
        s
        for s in replay.get("submissions", [])
        if isinstance(s, dict) and _exact_ref_matches(s.get("matter"), m_id, m_sha)
    ]


def _submatter_done(sub: dict[str, Any], replay: dict[str, Any]) -> bool:
    matter, ambiguous = _matter_for_submatter(sub, replay)
    return (not ambiguous) and matter is not None and matter.get("status") == "closed"


def _parse_verdict_ref(v: Any) -> tuple[str | None, str | None, str | None]:
    if isinstance(v, dict):
        if "verdict" in v and v["verdict"] != "ready":
            return None, None, None
        vid = v.get("id")
        vsha = v.get("sha256")
        vsender = v.get("sender") or v.get("from")
        return (vid if isinstance(vid, str) else None), (vsha if isinstance(vsha, str) else None), (vsender if isinstance(vsender, str) else None)
    if isinstance(v, str) and v.strip():
        parts = v.strip().split(" ")
        vid = parts[0]
        vsha = parts[1] if len(parts) > 1 else None
        return vid, vsha, None
    return None, None, None


def evaluate_gate(
    doc: dict[str, Any],
    sub_id: str,
    replay: dict[str, Any],
    now: dt.datetime,
) -> dict[str, Any]:
    c = doc["contract"]
    steps_list = _contract_steps(doc)
    subs = {s["id"]: s for s in steps_list}
    trust = replay.get("trust_level", "hail-record" if _contract_evidence_kind(c) == "hail" else _contract_evidence_kind(c))
    if sub_id not in subs:
        return {"submatter": sub_id, "step": sub_id, "verdict": "HOLD", "rounds": 0, "trust_level": trust, "reasons": ["unknown-submatter"]}
    sub = subs[sub_id]
    author = _step_author(sub)
    reviewer = _step_reviewer(sub)
    reasons: list[str] = []

    integrity = _record_integrity_reasons(doc, replay)
    if "replay-not-read" in integrity:
        return {"submatter": sub_id, "step": sub_id, "verdict": "HOLD", "rounds": 0, "trust_level": trust, "reasons": integrity}
    reasons.extend(integrity)

    if now > parse_utc(c["expires-at"]):
        reasons.append("expired")

    if replay.get("stops"):
        reasons.append("active-stop")

    if author == reviewer:
        reasons.append("self-approval")

    if sub["action"] in c.get("reserved-acts", []):
        reasons.append("reserved-violation")

    for dep in sub.get("depends-on", []):
        if not _submatter_done(subs[dep], replay):
            reasons.append(f"dependency-open:{dep}")

    matter, ambiguous = _matter_for_submatter(sub, replay)
    if ambiguous:
        reasons.append("matter-ambiguous")
        return {"submatter": sub_id, "step": sub_id, "verdict": "HOLD", "rounds": 0, "trust_level": trust, "reasons": sorted(set(reasons))}
    if matter is None:
        reasons.append("matter-not-opened")
        return {"submatter": sub_id, "step": sub_id, "verdict": "HOLD", "rounds": 0, "trust_level": trust, "reasons": sorted(set(reasons))}
    if matter.get("status") == "closed":
        reasons.append("matter-already-closed")
        return {"submatter": sub_id, "step": sub_id, "verdict": "HOLD", "rounds": 0, "trust_level": trust, "reasons": sorted(set(reasons))}

    m_id = str(matter.get("id", ""))
    m_sha = str(matter.get("sha256", ""))
    for ask in replay.get("asks", []):
        if isinstance(ask, dict) and ask.get("state") == "open":
            ask_matter = ask.get("matter")
            if ask_matter is None or _exact_ref_matches(ask_matter, m_id, m_sha):
                reasons.append("owner-ask-open")
                break

    all_subs = _submatter_submissions(matter, replay)
    active_subs = [s for s in all_subs if not s.get("withdrawn")]
    rounds = len(all_subs)
    max_rounds = sub.get("max-rounds", c.get("max-rounds", 3))

    if rounds > max_rounds:
        reasons.append("round-cap-exceeded")

    if not active_subs:
        reasons.append("no-submission")
    else:
        latest = active_subs[-1]
        standing_by_id = _standing_hails_by_id(replay)

        sub_id_hail = latest.get("id")
        sub_sha_hail = latest.get("sha256")
        sub_hail = standing_by_id.get(sub_id_hail) if isinstance(sub_id_hail, str) else None
        if sub_hail is None:
            reasons.append("submission-not-standing")
        else:
            if sub_sha_hail and sub_hail.get("sha256") and sub_hail["sha256"] != sub_sha_hail:
                reasons.append("submission-hash-mismatch")
            sub_sender = _hail_sender(sub_hail)
            if sub_sender != author:
                reasons.append("submission-wrong-seat")

        ready_verdicts = latest.get("ready", latest.get("ready-verdicts", latest.get("verdicts", [])))
        reviewer_ready = False
        if isinstance(ready_verdicts, list):
            for v in ready_verdicts:
                vid, vsha, explicit_sender = _parse_verdict_ref(v)
                if not vid:
                    continue
                vh = standing_by_id.get(vid)
                if vh is None:
                    continue
                if vsha and vh.get("sha256") and vh["sha256"] != vsha:
                    continue
                v_sender = _hail_sender(vh) or explicit_sender
                if v_sender == reviewer:
                    reviewer_ready = True
                    break
        if not reviewer_ready:
            reasons.append("missing-reviewer-ready-verdict")

    verdict = "ALLOW" if not reasons else "HOLD"
    return {"submatter": sub_id, "step": sub_id, "verdict": verdict, "rounds": rounds, "trust_level": trust, "reasons": sorted(set(reasons))}


def evaluate_frontier(doc: dict[str, Any], replay: dict[str, Any], now: dt.datetime) -> dict[str, Any]:
    c = doc["contract"]
    steps_list = _contract_steps(doc)
    subs = {s["id"]: s for s in steps_list}
    integrity = _record_integrity_reasons(doc, replay)
    in_force = (
        not integrity
        and now <= parse_utc(c["expires-at"])
        and not replay.get("stops")
    )
    actionable = []
    completed = []
    blocked = []
    for s in steps_list:
        if _submatter_done(s, replay):
            completed.append(s["id"])
        elif all(_submatter_done(subs[d], replay) for d in s.get("depends-on", [])):
            actionable.append({"id": s["id"], "author": _step_author(s), "reviewer": _step_reviewer(s), "action": s["action"]})
        else:
            blocked.append(s["id"])
    return {
        "contract": c["id"],
        "evidence": _contract_evidence_kind(c),
        "in_force": in_force,
        "integrity_reasons": integrity,
        "completed": completed,
        "actionable": actionable if in_force else [],
        "blocked": blocked,
        "reserved_acts": c.get("reserved-acts", []),
    }


def evaluate_docket(doc: dict[str, Any], replay: dict[str, Any], now: dt.datetime) -> dict[str, Any]:
    c = doc["contract"]
    steps_list = _contract_steps(doc)
    open_asks = [a for a in replay.get("asks", []) if isinstance(a, dict) and a.get("state") == "open"]
    holds = []
    for s in steps_list:
        if not _submatter_done(s, replay):
            g = evaluate_gate(doc, s["id"], replay, now)
            if g["verdict"] == "HOLD":
                holds.append(g)
    return {
        "contract": c["id"],
        "evidence": _contract_evidence_kind(c),
        "expired": now > parse_utc(c["expires-at"]),
        "integrity_reasons": _record_integrity_reasons(doc, replay),
        "active_stops": replay.get("stops", []),
        "open_owner_asks": open_asks,
        "held_steps": holds,
        "held_submatters": holds,
        "reserved_acts": c.get("reserved-acts", []),
    }


def _expect_value_error(fn, label: str) -> None:
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(f"expected ValueError for: {label}")


def run_self_test() -> int:
    now = parse_utc("2026-12-14T12:00:00Z")
    base_contract = {
        "contract": {
            "id": "demo-feature",
            "version": 1,
            "record-id": "a" * 64,
            "expires-at": "2026-12-16T23:59:59Z",
            "max-rounds": 2,
            "reserved-acts": ["merge-to-main", "tag", "release", "edit-contract"],
        },
        "submatter": [
            {"id": "step-1", "owner-seat": "ada.builder", "review-seat": "ada.checker", "action": "stage-dev", "depends-on": []},
            {"id": "step-2", "owner-seat": "ada.builder", "review-seat": "ada.checker", "action": "stage-dev", "depends-on": ["step-1"]},
        ],
    }
    validate_contract(base_contract, require_record_id=True)

    # 1-9: Structural validation invariants
    _expect_value_error(
        lambda: validate_contract({
            "contract": dict(base_contract["contract"]),
            "submatter": [{"id": "s1", "owner-seat": "ada.builder", "review-seat": "ada.builder", "action": "stage-dev"}],
        }),
        "self-approval",
    )
    _expect_value_error(
        lambda: validate_contract({
            "contract": dict(base_contract["contract"]),
            "submatter": [{"id": "s1", "owner-seat": "ada.builder", "review-seat": "ada.checker", "action": "merge-to-main"}],
        }),
        "reserved-action",
    )
    _expect_value_error(
        lambda: validate_contract({
            "contract": dict(base_contract["contract"], **{"reserved-acts": []}),
            "submatter": [dict(base_contract["submatter"][0])],
        }),
        "empty-reserved-acts",
    )
    _expect_value_error(
        lambda: validate_contract({
            "contract": dict(base_contract["contract"]),
            "submatter": [
                {"id": "a", "owner-seat": "ada.builder", "review-seat": "ada.checker", "action": "stage-dev", "depends-on": ["b"]},
                {"id": "b", "owner-seat": "ada.builder", "review-seat": "ada.checker", "action": "stage-dev", "depends-on": ["a"]},
            ],
        }),
        "dependency-cycle",
    )
    c_no_id = dict(base_contract["contract"])
    c_no_id.pop("record-id")
    _expect_value_error(
        lambda: validate_contract({"contract": c_no_id, "submatter": [dict(base_contract["submatter"][0])]}, require_record_id=True),
        "missing-record-id",
    )
    _expect_value_error(
        lambda: validate_contract({
            "contract": dict(base_contract["contract"], typo="x"),
            "submatter": [dict(base_contract["submatter"][0])],
        }),
        "unknown-contract-key",
    )
    _expect_value_error(
        lambda: validate_contract({
            "contract": dict(base_contract["contract"]),
            "submatter": [dict(base_contract["submatter"][0], **{"matter-ref": "m1"})],
        }),
        "unknown-step-key",
    )
    _expect_value_error(
        lambda: validate_contract({
            "contract": dict(base_contract["contract"], version="1"),
            "submatter": [dict(base_contract["submatter"][0])],
        }),
        "non-int-version",
    )
    validate_contract({
        "contract": dict(base_contract["contract"], **{"expires-at": dt.datetime(2026, 12, 16, 23, 59, 59, tzinfo=dt.timezone.utc)}),
        "submatter": [dict(base_contract["submatter"][0])],
    })

    # 10-29: Hail adapter invariants (all 29 original invariants preserved)
    clean_replay = {
        "verdict": "read",
        "record-id": "a" * 64,
        "merge": None,
        "changed": [],
        "stops": [],
        "asks": [],
        "matters": [{"id": "m1", "sha256": "b" * 64, "name": "step-1", "status": "open"}],
        "hails": [
            {"id": "sub1", "sha256": "1" * 64, "from": "ada.builder", "marker": "REQUEST", "result": "stands"},
            {"id": "ver1", "sha256": "2" * 64, "from": "ada.checker", "marker": "VERDICT", "result": "stands"},
        ],
        "submissions": [
            {"id": "sub1", "sha256": "1" * 64, "matter": "m1 " + "b" * 64, "withdrawn": False, "verdicts": ["ver1 " + "2" * 64]}
        ],
    }

    g = evaluate_gate(base_contract, "step-1", clean_replay, now)
    assert g["verdict"] == "ALLOW" and g["reasons"] == [], f"10 failed: {g}"
    g2 = evaluate_gate(base_contract, "step-2", clean_replay, now)
    assert g2["verdict"] == "HOLD" and "dependency-open:step-1" in g2["reasons"], f"11 failed: {g2}"
    gs = evaluate_gate(base_contract, "step-1", dict(clean_replay, stops=[{"id": "stop1", "sha256": "c" * 64}]), now)
    assert gs["verdict"] == "HOLD" and "active-stop" in gs["reasons"], f"12 failed: {gs}"
    ge = evaluate_gate(base_contract, "step-1", clean_replay, parse_utc("2026-12-17T00:00:00Z"))
    assert ge["verdict"] == "HOLD" and "expired" in ge["reasons"], f"13 failed: {ge}"
    cap_replay = dict(
        clean_replay,
        submissions=[
            {"id": "sub0", "matter": "m1", "withdrawn": False, "verdicts": []},
            {"id": "sub0b", "matter": "m1", "withdrawn": False, "verdicts": []},
            {"id": "sub1", "sha256": "1" * 64, "matter": "m1", "withdrawn": False, "verdicts": ["ver1 " + "2" * 64]},
        ],
    )
    gc = evaluate_gate(base_contract, "step-1", cap_replay, now)
    assert gc["verdict"] == "HOLD" and "round-cap-exceeded" in gc["reasons"], f"14 failed: {gc}"
    ga = evaluate_gate(base_contract, "step-1", dict(clean_replay, asks=[{"id": "q1", "matter": "m1", "state": "open"}]), now)
    assert ga["verdict"] == "HOLD" and "owner-ask-open" in ga["reasons"], f"15 failed: {ga}"
    ga_other = evaluate_gate(base_contract, "step-1", dict(clean_replay, asks=[{"id": "q1", "matter": "m10", "state": "open"}]), now)
    assert ga_other["verdict"] == "ALLOW", f"16 failed: {ga_other}"
    g_nosub = evaluate_gate(base_contract, "step-1", dict(clean_replay, hails=[clean_replay["hails"][1]]), now)
    assert g_nosub["verdict"] == "HOLD" and "submission-not-standing" in g_nosub["reasons"], f"17 failed: {g_nosub}"
    g_wrongsub = evaluate_gate(base_contract, "step-1", dict(clean_replay, hails=[
        {"id": "sub1", "sha256": "1" * 64, "from": "ada.other", "marker": "REQUEST", "result": "stands"},
        clean_replay["hails"][1],
    ]), now)
    assert g_wrongsub["verdict"] == "HOLD" and "submission-wrong-seat" in g_wrongsub["reasons"], f"18 failed: {g_wrongsub}"
    g_voidver = evaluate_gate(base_contract, "step-1", dict(clean_replay, hails=[
        clean_replay["hails"][0],
        {"id": "ver1", "sha256": "2" * 64, "from": "ada.checker", "marker": "VERDICT", "result": "void", "code": "h-redacted"},
    ]), now)
    assert g_voidver["verdict"] == "HOLD" and "missing-reviewer-ready-verdict" in g_voidver["reasons"], f"19 failed: {g_voidver}"
    g_nr = evaluate_gate(base_contract, "step-1", dict(clean_replay, submissions=[
        {"id": "sub1", "sha256": "1" * 64, "matter": "m1", "withdrawn": False, "verdicts": [{"id": "ver1", "verdict": "changes-requested", "sender": "ada.checker"}]}
    ]), now)
    assert g_nr["verdict"] == "HOLD" and "missing-reviewer-ready-verdict" in g_nr["reasons"], f"20 failed: {g_nr}"
    g_rid = evaluate_gate(base_contract, "step-1", dict(clean_replay, **{"record-id": "f" * 64}), now)
    assert g_rid["verdict"] == "HOLD" and "record-id-mismatch" in g_rid["reasons"], f"21 failed: {g_rid}"
    g_merge = evaluate_gate(base_contract, "step-1", dict(clean_replay, merge={"commit": "c3", "code": "h-record-merge"}), now)
    assert g_merge["verdict"] == "HOLD" and "record-merge-stop" in g_merge["reasons"], f"22 failed: {g_merge}"
    g_chg = evaluate_gate(base_contract, "step-1", dict(clean_replay, changed=[{"path": "events/hails/x.txt", "commit": "c4", "what": "changed"}]), now)
    assert g_chg["verdict"] == "HOLD" and "events-mutated" in g_chg["reasons"], f"23 failed: {g_chg}"
    g_stop = evaluate_gate(base_contract, "step-1", dict(clean_replay, hails=clean_replay["hails"] + [
        {"id": "20261214T1159Z-person.ada-zzzzzz", "path": None, "sha256": "9" * 64, "result": "not-judged", "code": None, "by": None, "cover": None, "signer": None, "keys": []}
    ]), now)
    assert g_stop["verdict"] == "HOLD" and "replay-stopped-early" in g_stop["reasons"], f"24 failed: {g_stop}"

    canonical_replay = {
        "verdict": "read",
        "record-id": "a" * 64,
        "head": "20261214T1000Z-person.ada-000000",
        "hails": [
            {"id": "20261214T1010Z-ada.builder-aaaaaa", "path": None, "sha256": "1" * 64, "result": "stands", "code": None, "by": None, "cover": None, "signer": None, "keys": []},
            {"id": "20261214T1015Z-ada.checker-bbbbbb", "path": None, "sha256": "2" * 64, "result": "stands", "code": None, "by": None, "cover": None, "signer": None, "keys": []},
        ],
        "own": {},
        "keys": [],
        "matters": [{"id": "20261214T1005Z-ada.builder-mmmmmm", "sha256": "b" * 64, "name": "step-1", "title": None, "team": None, "parent": None, "serves": [], "tags": [], "status": "open"}],
        "asks": [],
        "stops": [],
        "away": False,
        "owed": [],
        "sessions": [],
        "checkpoints": [],
        "submissions": [
            {"id": "20261214T1010Z-ada.builder-aaaaaa", "sha256": "1" * 64, "head": "repo@deadbeef", "matter": "20261214T1005Z-ada.builder-mmmmmm " + "b" * 64, "withdrawn": False, "ready": ["20261214T1015Z-ada.checker-bbbbbb " + "2" * 64], "claim": None}
        ],
        "merge": None,
        "changed": [],
        "redactions": [],
        "profiles": {},
    }
    g_can = evaluate_gate(base_contract, "step-1", canonical_replay, now)
    assert g_can["verdict"] == "ALLOW" and g_can["reasons"] == [], f"25 failed: {g_can}"
    g_can_ask = evaluate_gate(
        base_contract,
        "step-1",
        dict(canonical_replay, asks=[{"id": "20261214T1020Z-ada.builder-qqqqqq", "sha256": "3" * 64, "state": "open", "decision": None, "taker": None, "claim": None, "lapsed": False}]),
        now,
    )
    assert g_can_ask["verdict"] == "HOLD" and "owner-ask-open" in g_can_ask["reasons"], f"26 failed: {g_can_ask}"
    cap1_contract = {
        "contract": dict(base_contract["contract"], **{"max-rounds": 1}),
        "submatter": [dict(base_contract["submatter"][0])],
    }
    withdrawn_replay = dict(
        canonical_replay,
        submissions=[
            {"id": "20261214T1008Z-ada.builder-000001", "sha256": "0" * 64, "head": "repo@0000001", "matter": "20261214T1005Z-ada.builder-mmmmmm " + "b" * 64, "withdrawn": True, "ready": [], "claim": None},
            {"id": "20261214T1010Z-ada.builder-aaaaaa", "sha256": "1" * 64, "head": "repo@deadbeef", "matter": "20261214T1005Z-ada.builder-mmmmmm " + "b" * 64, "withdrawn": False, "ready": ["20261214T1015Z-ada.checker-bbbbbb " + "2" * 64], "claim": None},
        ],
    )
    g_wd = evaluate_gate(cap1_contract, "step-1", withdrawn_replay, now)
    assert g_wd["verdict"] == "HOLD" and "round-cap-exceeded" in g_wd["reasons"] and g_wd["rounds"] == 2, f"27 failed: {g_wd}"
    closed_replay = dict(canonical_replay, matters=[dict(canonical_replay["matters"][0], status="closed")])
    g_closed = evaluate_gate(base_contract, "step-1", closed_replay, now)
    assert g_closed["verdict"] == "HOLD" and "matter-already-closed" in g_closed["reasons"], f"28 failed: {g_closed}"
    with tempfile.TemporaryDirectory() as pin_td:
        p_tmp = pathlib.Path(pin_td) / "pin.toml"
        p_tmp.write_bytes(
            b'[contract]\nid = "pin"\nversion = 1\nrecord-id = "' + (b"a" * 64) + b'"\n'
            b'expires-at = "2026-12-16T23:59:59Z"\nreserved-acts = ["merge-to-main"]\n'
            b'[[submatter]]\nid = "s1"\nowner-seat = "a.b"\nreview-seat = "a.c"\naction = "stage-dev"\n'
        )
        good_sha = hashlib.sha256(p_tmp.read_bytes()).hexdigest()
        load_contract(p_tmp, expected_sha256=good_sha)
        _expect_value_error(lambda: load_contract(p_tmp, expected_sha256="0" * 64), "contract-hash-mismatch")

    # 30-38: Generalized [[step]] + local & github adapter invariants (zero hail required)
    local_contract = {
        "contract": {
            "id": "local-demo",
            "version": 1,
            "evidence": "local",
            "expires-at": "2026-12-16T23:59:59Z",
            "max-rounds": 1,
            "reserved-acts": ["merge-to-main", "tag", "release", "deploy", "edit-contract"],
        },
        "step": [
            {"id": "api-fix", "author": "alice", "reviewer": "bob", "action": "stage-dev", "depends-on": []},
        ],
    }
    validate_contract(local_contract, require_record_id=True)

    with tempfile.TemporaryDirectory() as td:
        tdp = pathlib.Path(td)
        # 30. Local adapter clean ALLOW (zero hail!)
        l_ok = tdp / "ok.jsonl"
        l_ok.write_text(
            '{"event":"open","step":"api-fix"}\n'
            '{"event":"submit","id":"s1","step":"api-fix","author":"alice","commit":"deadbeef"}\n'
            '{"event":"verdict","id":"v1","submission":"s1","reviewer":"bob","verdict":"ready","commit":"deadbeef"}\n',
            encoding="utf-8",
        )
        gl = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_ok), now)
        assert gl["verdict"] == "ALLOW" and gl["trust_level"] == "local-unsigned", f"30 failed: {gl}"

        # 31. Local adapter blocks wrong reviewer / self-approval
        l_self = tdp / "self.jsonl"
        l_self.write_text(
            '{"event":"open","step":"api-fix"}\n'
            '{"event":"submit","id":"s1","step":"api-fix","author":"alice","commit":"deadbeef"}\n'
            '{"event":"verdict","id":"v1","submission":"s1","reviewer":"alice","verdict":"ready","commit":"deadbeef"}\n',
            encoding="utf-8",
        )
        gl_self = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_self), now)
        assert gl_self["verdict"] == "HOLD" and "missing-reviewer-ready-verdict" in gl_self["reasons"], f"31 failed: {gl_self}"

        # 32. Local adapter rejects stale reviewer verdict on an older commit SHA
        l_stale = tdp / "stale.jsonl"
        l_stale.write_text(
            '{"event":"open","step":"api-fix"}\n'
            '{"event":"submit","id":"s1","step":"api-fix","author":"alice","commit":"deadbeef"}\n'
            '{"event":"verdict","id":"v1","submission":"s1","reviewer":"bob","verdict":"ready","commit":"00000000"}\n',
            encoding="utf-8",
        )
        gl_stale = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_stale), now)
        assert gl_stale["verdict"] == "HOLD" and "missing-reviewer-ready-verdict" in gl_stale["reasons"], f"32 failed: {gl_stale}"

        # 33. Local adapter counts withdrawn submissions toward max-rounds
        l_wd = tdp / "wd.jsonl"
        l_wd.write_text(
            '{"event":"open","step":"api-fix"}\n'
            '{"event":"submit","id":"s0","step":"api-fix","author":"alice","commit":"1111111"}\n'
            '{"event":"withdraw","id":"s0"}\n'
            '{"event":"submit","id":"s1","step":"api-fix","author":"alice","commit":"deadbeef"}\n'
            '{"event":"verdict","id":"v1","submission":"s1","reviewer":"bob","verdict":"ready","commit":"deadbeef"}\n',
            encoding="utf-8",
        )
        gl_wd = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_wd), now)
        assert gl_wd["verdict"] == "HOLD" and "round-cap-exceeded" in gl_wd["reasons"] and gl_wd["rounds"] == 2, f"33 failed: {gl_wd}"

        # 34. Local adapter blocks on active stop & open Owner ask
        l_stop = tdp / "stop.jsonl"
        l_stop.write_text(
            l_ok.read_text(encoding="utf-8")
            + '{"event":"stop","reason":"owner-halt"}\n'
            + '{"event":"ask","id":"q1","step":"api-fix","state":"open"}\n',
            encoding="utf-8",
        )
        gl_stop = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_stop), now)
        assert gl_stop["verdict"] == "HOLD" and "active-stop" in gl_stop["reasons"] and "owner-ask-open" in gl_stop["reasons"], f"34 failed: {gl_stop}"

        # 35. Local adapter fails closed on corrupt JSONL line
        l_bad = tdp / "bad.jsonl"
        l_bad.write_text('{"event":"open","step":"api-fix"}\nnot-json\n', encoding="utf-8")
        gl_bad = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_bad), now)
        assert gl_bad["verdict"] == "HOLD" and any("ledger-corrupt" in r for r in gl_bad["reasons"]), f"35 failed: {gl_bad}"

        # 36. Local adapter verifies real git commit SHA when --git-repo is provided
        grepo = tdp / "repo"
        grepo.mkdir()
        git_base = ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
        subprocess.run(git_base + ["init", "-q", "-b", "main"], cwd=str(grepo), check=True)
        subprocess.run(git_base + ["config", "user.name", "T"], cwd=str(grepo), check=True)
        subprocess.run(git_base + ["config", "user.email", "t@example.invalid"], cwd=str(grepo), check=True)
        (grepo / "a.txt").write_bytes(b"hi\n")
        subprocess.run(git_base + ["add", "."], cwd=str(grepo), check=True)
        subprocess.run(git_base + ["commit", "-q", "-m", "init"], cwd=str(grepo), check=True)
        real_sha = subprocess.run(
            git_base + ["rev-parse", "HEAD"],
            cwd=str(grepo),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout.strip()
        gl_fake = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_ok, git_repo=grepo), now)
        assert gl_fake["verdict"] == "HOLD" and any("commit-not-found" in r for r in gl_fake["reasons"]), f"36a failed: {gl_fake}"
        l_real = tdp / "real.jsonl"
        l_real.write_text(
            f'{{"event":"open","step":"api-fix"}}\n'
            f'{{"event":"submit","id":"s1","step":"api-fix","author":"alice","commit":"{real_sha}"}}\n'
            f'{{"event":"verdict","id":"v1","submission":"s1","reviewer":"bob","verdict":"ready","commit":"{real_sha}"}}\n',
            encoding="utf-8",
        )
        gl_real = evaluate_gate(local_contract, "api-fix", load_local_ledger(l_real, git_repo=grepo), now)
        assert gl_real["verdict"] == "ALLOW", f"36b failed: {gl_real}"

        # 37-38. GitHub PR adapter: exact headRefOid approval passes; stale approval or CHANGES_REQUESTED holds
        gh_contract = {
            "contract": dict(local_contract["contract"], evidence="github"),
            "step": [dict(local_contract["step"][0], pr=42)],
        }
        validate_contract(gh_contract, require_record_id=True)
        pr_ok = tdp / "pr_ok.json"
        pr_ok.write_text(json.dumps({
            "number": 42, "state": "OPEN", "author": {"login": "alice"}, "headRefOid": real_sha,
            "commits": [{"oid": real_sha}],
            "reviews": [{"author": {"login": "bob"}, "state": "APPROVED", "commit": {"oid": real_sha}}],
        }), encoding="utf-8")
        g_gh_ok = evaluate_gate(gh_contract, "api-fix", load_github_pr(pr_ok, "api-fix"), now)
        assert g_gh_ok["verdict"] == "ALLOW" and g_gh_ok["trust_level"] == "github-pr", f"37 failed: {g_gh_ok}"

        pr_stale = tdp / "pr_stale.json"
        pr_stale.write_text(json.dumps({
            "number": 42, "state": "OPEN", "author": {"login": "alice"}, "headRefOid": real_sha,
            "commits": [{"oid": real_sha}],
            "reviews": [{"author": {"login": "bob"}, "state": "APPROVED", "commit": {"oid": "0000000"}}],
        }), encoding="utf-8")
        g_gh_stale = evaluate_gate(gh_contract, "api-fix", load_github_pr(pr_stale, "api-fix"), now)
        assert g_gh_stale["verdict"] == "HOLD" and "missing-reviewer-ready-verdict" in g_gh_stale["reasons"], f"38 failed: {g_gh_stale}"

        # 39. CLI gate fails closed with clean JSON HOLD (no Python traceback) on bad --contract-sha256
        c_pin = tdp / "pin.toml"
        c_pin.write_text(
            '[contract]\nid = "local-demo"\nversion = 1\nevidence = "local"\n'
            'expires-at = "2026-12-16T23:59:59Z"\nmax-rounds = 1\n'
            'reserved-acts = ["merge-to-main", "tag", "release", "deploy", "edit-contract"]\n\n'
            '[[step]]\nid = "api-fix"\nauthor = "alice"\nreviewer = "bob"\naction = "stage-dev"\n',
            encoding="utf-8",
        )
        p_bad_sha = subprocess.run(
            [
                sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()),
                "gate", str(c_pin), "api-fix",
                "--ledger", str(l_ok),
                "--now", "2026-12-14T12:00:00Z",
                "--contract-sha256", "0" * 64,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        assert p_bad_sha.returncode == 1, f"39a failed rc={p_bad_sha.returncode}: {p_bad_sha.stdout} {p_bad_sha.stderr}"
        assert "Traceback" not in p_bad_sha.stderr and "Traceback" not in p_bad_sha.stdout, f"39b traceback leaked: {p_bad_sha.stderr}"
        out39 = json.loads(p_bad_sha.stdout)
        assert out39["verdict"] == "HOLD" and "contract-hash-mismatch" in out39["reasons"], f"39c failed: {out39}"

        # 40. Python 3.9/3.10 fallback TOML parser matches tomllib and rejects malformed TOML
        fb_parsed = _parse_contract_toml_fallback(c_pin.read_text(encoding="utf-8"))
        if tomllib is not None:
            assert fb_parsed == tomllib.loads(c_pin.read_text(encoding="utf-8")), f"40a fallback mismatch: {fb_parsed}"
        validate_contract(fb_parsed, require_record_id=True)
        _expect_value_error(lambda: _parse_contract_toml_fallback("[contract]\nid = [\n"), "40b unterminated array")

        # 41. Non-kebab-case reserved-acts or step action rejected
        _expect_value_error(
            lambda: validate_contract({
                "contract": dict(local_contract["contract"], **{"reserved-acts": ["Merge To Main"]}),
                "step": [dict(local_contract["step"][0])],
            }),
            "41a non-kebab reserved-act",
        )
        _expect_value_error(
            lambda: validate_contract({
                "contract": dict(local_contract["contract"]),
                "step": [dict(local_contract["step"][0], action="Stage_Dev")],
            }),
            "41b non-kebab action",
        )

        # 42. GitHub PR adapter enforces step.pr == pr.number
        g_gh_wrong_num = evaluate_gate(gh_contract, "api-fix", load_github_pr(pr_ok, "api-fix", expected_pr=99), now)
        assert g_gh_wrong_num["verdict"] == "HOLD" and any("github-pr-number-mismatch" in r for r in g_gh_wrong_num["reasons"]), f"42 failed: {g_gh_wrong_num}"

        # 43. Hail contract missing record-id pin fails closed in evaluate_gate (even if validate was bypassed)
        no_pin_contract = {
            "contract": {k: v for k, v in base_contract["contract"].items() if k != "record-id"},
            "submatter": base_contract["submatter"],
        }
        g_nopin = evaluate_gate(no_pin_contract, "step-1", canonical_replay, now)
        assert g_nopin["verdict"] == "HOLD" and "record-id-mismatch" in g_nopin["reasons"], f"43 failed: {g_nopin}"

        # 44. Gate-level self-approval fails closed even when validate_contract was bypassed
        self_app_contract = {
            "contract": dict(base_contract["contract"]),
            "submatter": [dict(base_contract["submatter"][0], **{"review-seat": "ada.builder"})],
        }
        g_self = evaluate_gate(self_app_contract, "step-1", canonical_replay, now)
        assert g_self["verdict"] == "HOLD" and "self-approval" in g_self["reasons"], f"44 failed: {g_self}"

        # 45. Gate-level reserved act fails closed even when validate_contract was bypassed
        res_act_contract = {
            "contract": dict(base_contract["contract"]),
            "submatter": [dict(base_contract["submatter"][0], action="merge-to-main")],
        }
        g_res = evaluate_gate(res_act_contract, "step-1", canonical_replay, now)
        assert g_res["verdict"] == "HOLD" and "reserved-violation" in g_res["reasons"], f"45 failed: {g_res}"

        # 46. Submission referencing a different sha256 than the standing hail fails closed
        bad_sub_sha_replay = json.loads(json.dumps(canonical_replay))
        bad_sub_sha_replay["submissions"][0]["sha256"] = "e" * 64
        g_subsha = evaluate_gate(base_contract, "step-1", bad_sub_sha_replay, now)
        assert g_subsha["verdict"] == "HOLD" and "submission-hash-mismatch" in g_subsha["reasons"], f"46 failed: {g_subsha}"

        # 47. CLI contract-hash-mismatch returns clean JSON HOLD with contract_pinned=True
        assert out39.get("contract_pinned") is True, f"47 failed: {out39}"

        # 48. Non-read replay verdict fails closed with replay-not-read
        g_notread = evaluate_gate(base_contract, "step-1", dict(canonical_replay, verdict="halted"), now)
        assert g_notread["verdict"] == "HOLD" and g_notread["reasons"] == ["replay-not-read"], f"48 failed: {g_notread}"

        # 49. Missing target matter fails closed with matter-not-opened
        g_nomatter = evaluate_gate(base_contract, "step-1", dict(canonical_replay, matters=[]), now)
        assert g_nomatter["verdict"] == "HOLD" and "matter-not-opened" in g_nomatter["reasons"], f"49 failed: {g_nomatter}"

        # 50. Duplicate matter names matching one step fail closed with matter-ambiguous
        dup_matters = [
            dict(canonical_replay["matters"][0], id="20261214T1005Z-ada.builder-mmmmm1"),
            dict(canonical_replay["matters"][0], id="20261214T1006Z-ada.builder-mmmmm2"),
        ]
        g_ambig = evaluate_gate(base_contract, "step-1", dict(canonical_replay, matters=dup_matters), now)
        assert g_ambig["verdict"] == "HOLD" and "matter-ambiguous" in g_ambig["reasons"], f"50 failed: {g_ambig}"

        # 51. Open matter with zero active submissions fails closed with no-submission
        g_empty_sub = evaluate_gate(base_contract, "step-1", dict(canonical_replay, submissions=[]), now)
        assert g_empty_sub["verdict"] == "HOLD" and "no-submission" in g_empty_sub["reasons"], f"51 failed: {g_empty_sub}"

    print("SELF_TEST_PASS: 51/51 adversarial invariants verified (37 hail + 14 local/github/cli/py39)")
    return 0


def _load_evidence_from_args(doc: dict[str, Any], args: argparse.Namespace, step_id: str | None = None) -> dict[str, Any]:
    ev_kind = _contract_evidence_kind(doc["contract"])
    if ev_kind == "local":
        if not args.ledger:
            raise ValueError("evidence = 'local' requires --ledger <ledger.jsonl>")
        return load_local_ledger(args.ledger, git_repo=args.git_repo)
    if ev_kind == "github":
        if not args.github_pr:
            raise ValueError("evidence = 'github' requires --github-pr <pr.json>")
        steps = _contract_steps(doc)
        step_obj = next((s for s in steps if s["id"] == step_id), steps[0])
        target = step_id or step_obj["id"]
        return load_github_pr(args.github_pr, target, expected_pr=step_obj.get("pr"))
    return load_replay(args.replay, args.record)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Evaluate a generalized executable contract (local, github, or hail replay --json).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate")
    p_val.add_argument("contract", type=pathlib.Path)
    p_val.add_argument("--allow-no-record-id", action="store_true", help="Allow omitting record-id for draft hail templates")
    p_val.add_argument("--require-record-id", action="store_true", help="Require record-id when evidence='hail' (default)")
    p_val.add_argument("--contract-sha256", help="Require exact 64-hex SHA-256 of the approved contract file")

    sub.add_parser("self-test")

    for name in ("frontier", "docket"):
        p = sub.add_parser(name)
        p.add_argument("contract", type=pathlib.Path)
        p.add_argument("--replay", type=pathlib.Path)
        p.add_argument("--record", type=pathlib.Path)
        p.add_argument("--ledger", type=pathlib.Path)
        p.add_argument("--git-repo", type=pathlib.Path)
        p.add_argument("--github-pr", type=pathlib.Path)
        p.add_argument("--now", help="Override UTC ISO timestamp")
        p.add_argument("--contract-sha256", help="Require exact 64-hex SHA-256 of the approved contract file")
        p.add_argument("--fail-on-hold", action="store_true", help="Exit 1 when contract is not in force or any hold exists")

    p_gate = sub.add_parser("gate")
    p_gate.add_argument("contract", type=pathlib.Path)
    p_gate.add_argument("step")
    p_gate.add_argument("--replay", type=pathlib.Path)
    p_gate.add_argument("--record", type=pathlib.Path)
    p_gate.add_argument("--ledger", type=pathlib.Path)
    p_gate.add_argument("--git-repo", type=pathlib.Path)
    p_gate.add_argument("--github-pr", type=pathlib.Path)
    p_gate.add_argument("--now", help="Override UTC ISO timestamp")
    p_gate.add_argument("--contract-sha256", help="Require exact 64-hex SHA-256 of the approved contract file")

    args = ap.parse_args(argv)
    if args.cmd == "self-test":
        return run_self_test()

    if args.cmd == "validate":
        req_id = not args.allow_no_record_id
        try:
            doc = load_contract(args.contract, require_record_id=req_id, expected_sha256=args.contract_sha256)
        except (ValueError, OSError) as exc:
            print(json.dumps({
                "valid": False,
                "contract": None,
                "contract_pinned": args.contract_sha256 is not None,
                "error": str(exc),
            }, indent=2))
            return 1
        steps = _contract_steps(doc)
        print(json.dumps({
            "valid": True,
            "contract": doc["contract"]["id"],
            "version": doc["contract"].get("version", 1),
            "evidence": _contract_evidence_kind(doc["contract"]),
            "contract_pinned": args.contract_sha256 is not None,
            "steps": len(steps),
            "submatters": len(steps),
        }, indent=2))
        return 0

    try:
        doc = load_contract(args.contract, require_record_id=True, expected_sha256=args.contract_sha256)
    except (ValueError, OSError) as exc:
        msg = str(exc)
        if msg.startswith("contract-hash-mismatch"):
            reason = "contract-hash-mismatch"
        elif "--contract-sha256" in msg:
            reason = "contract-hash-invalid"
        else:
            reason = "invalid-contract"
        pinned = args.contract_sha256 is not None
        if args.cmd == "gate":
            print(json.dumps({
                "submatter": args.step,
                "step": args.step,
                "verdict": "HOLD",
                "rounds": 0,
                "trust_level": "unverified",
                "contract_pinned": pinned,
                "reasons": [reason],
                "error": msg,
            }, indent=2))
            return 1
        if args.cmd == "frontier":
            print(json.dumps({
                "contract": None,
                "evidence": None,
                "in_force": False,
                "contract_pinned": pinned,
                "integrity_reasons": [reason],
                "error": msg,
                "completed": [],
                "actionable": [],
                "blocked": [],
                "reserved_acts": [],
            }, indent=2))
            return 1
        if args.cmd == "docket":
            print(json.dumps({
                "contract": None,
                "evidence": None,
                "expired": False,
                "contract_pinned": pinned,
                "integrity_reasons": [reason],
                "error": msg,
                "active_stops": [],
                "open_owner_asks": [],
                "held_steps": [],
                "held_submatters": [],
                "reserved_acts": [],
            }, indent=2))
            return 1
        print(f"error: {msg}", file=sys.stderr)
        return 1
    now = parse_utc(args.now) if args.now else dt.datetime.now(dt.timezone.utc)
    target_step = args.step if args.cmd == "gate" else None
    evidence = _load_evidence_from_args(doc, args, step_id=target_step)
    pinned = args.contract_sha256 is not None
    if args.cmd == "frontier":
        out = evaluate_frontier(doc, evidence, now)
        out["contract_pinned"] = pinned
        print(json.dumps(out, indent=2))
        return 1 if (args.fail_on_hold and not out["in_force"]) else 0
    if args.cmd == "docket":
        out = evaluate_docket(doc, evidence, now)
        out["contract_pinned"] = pinned
        print(json.dumps(out, indent=2))
        has_hold = bool(out["expired"] or out["integrity_reasons"] or out["active_stops"] or out["open_owner_asks"] or out["held_steps"])
        return 1 if (args.fail_on_hold and has_hold) else 0
    if args.cmd == "gate":
        out = evaluate_gate(doc, args.step, evidence, now)
        out["contract_pinned"] = pinned
        print(json.dumps(out, indent=2))
        return 0 if out["verdict"] == "ALLOW" else 1
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
