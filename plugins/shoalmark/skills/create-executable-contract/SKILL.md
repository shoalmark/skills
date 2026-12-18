---
name: create-executable-contract
description: "Turn prose rules or a bounded multi-step goal into an executable ALLOW/HOLD contract over local git, GitHub PR, or hail/2 evidence."
compatibility: "Any git repository with Python 3.9+ (optional hail 0.2.0 or later binding); never runs shoalmark."
---

# Create an executable contract (bounded autonomy)

Prose rules (*"don't touch `main`, always get an independent review, stop after 3 rounds"*) soften over long runs. An **executable contract** (`contract.toml`) turns the mechanically checkable rules into a deterministic pre-flight gate (`ALLOW` exit `0`, or `HOLD` exit `1` with exact reason codes) powered by `scripts/check_contract.py`.

Talk with the person in the language they write to you in.

> **What this gate enforces vs. what your forge enforces:** `check_contract.py` is a deterministic pre-flight check an agent runs before acting (pinning the approved contract file via `--contract-sha256`). It cannot see external pushes or merges directly — **forge branch protection** is what physically keeps `main`, tags, releases, and deploys shut.

---

## Step 0. Pick the evidence adapter & check prerequisites (minimal context)

Choose the lightest adapter that matches the person's setup today:

| `evidence` | Requires | Best for | Trust level (shown honestly on Summary Card) |
|---|---|---|---|
| **`local`** *(works anywhere, zero `hail`)* | `git` + `.contracts/ledger.jsonl` *(created only after Owner approval)* | Trying executable contracts on any git repo, with no hail | `local-unsigned` (single-machine file; upgrade to `hail` for tamper-evident multi-bot/multi-host records) |
| **`github`** | Saved `gh pr view <N> --json number,state,author,headRefOid,commits,reviews` | Gating PR-based workflows against exact `headRefOid` approvals | `github-pr` (forge PR review state; lacks cross-harness `STOP` and Owner asks) |
| **`hail`** *(matter-contract binding)* | `hail/2` **`org` record with `root-keys`** (`define.pins-a-head`; team `places` must list the referenced repo or `submissions[]` stays empty -> `no-submission`) via `hail replay --json` | Multi-agent / unattended runs needing tamper-evident records, `STOP`, Owner asks, and signing | `hail-record` (full replay integrity: `record-id`, `h-record-merge`, `h-events-mutated`, `not-judged`) |

- **When to climb each rung:** Start on `local` to test the gate on one machine with zero setup, use `github` when approvals already live on GitHub PRs, and move to `hail` when multiple bots or hosts need tamper-evident records, `STOP`, Owner asks, and signing (start a record via `install-hail` / `create-channel`, then add `org` + `root-keys` via `harden-channel` in the `hail` plugin).

- **Handoff fast-path (no redundant scanning):**
  - If a fresh `find-drift` report (verified against its `.sha256` sidecar) already lists prose rules ranked for conversion into checks, read those ranked rules directly (**do not** reload `find-drift`).
  - If `evidence = "hail"` and a `<out>/tune-report.md` (verified against its `.sha256` sidecar) from `tune-hail` already matches live `record-id` and `record-commit` (`git rev-parse HEAD`), read it directly (**do not** reload `tune-hail`). If a live `hail/2` record is not yet an `org` record with `root-keys`, stop in 2 seconds and offer `harden-channel` (in the `hail` plugin) or start with `evidence = "local"` today.

---

## Step 1. Separate mechanical facts from prose (or gather 5 inputs)

- **Workflow A (Prose -> Executable Contract):** read `BOT RULES`, `AGENTS.md`, `CONTRIBUTING.md`, or a standing directive and split every rule into two explicit buckets:
  1. **Mechanically checkable:** `author != reviewer`, standing submission from `author` pinned to commit SHA, standing `ready` verdict from `reviewer` on that exact commit SHA, round cap counting **all** submissions including withdrawn ones (`rounds <= max-rounds`, else `round-cap-exceeded`), already-closed target (`matter-already-closed`), expiry (`expires-at`), dependency DAG (`depends-on`), active `STOP` (`active-stop`), open Owner ask (`owner-ask-open`), backend integrity (`ledger-corrupt`, `commit-not-found`, `record-id-mismatch`, `record-merge-stop`, `events-mutated`, `replay-stopped-early`), approved contract file pin (`--contract-sha256`), and `reserved-acts` exclusion.
  2. **Outside the checker (prose-only or forge-enforced):** physical write/merge blocks on `main`/tags/deploys (forge branch protection), subjective taste, tone, code style elegance, and manual steps. **List these honestly** — never pretend the script checks what it cannot observe.
- **Workflow B (New Task / Unattended Run Contract):** ask only 5 short questions: (1) concrete end state, (2) 2–6 steps and dependencies, (3) distinct `author` vs. independent `reviewer` per step, (4) round cap (default `3`), `expires-at`, and `reserved-acts` (baseline safety set: `["merge-to-main", "tag", "release", "deploy", "edit-contract"]`), and (5) evidence adapter (`local`, `github`, or `hail` `record-id`).

---

## Step 2. Write `contract.toml` (strict fail-closed schema)

Allowed keys (unknown keys or typos fail closed):
- **`[contract]`:** `id` *(str)*, `version` *(int >= 1)*, `evidence` *(`"local"` | `"github"` | `"hail"`; defaults to `"hail"` when omitted)*, `record-id` *(64-hex, required for `evidence = "hail"`)*, `expires-at` *(UTC ISO-8601 string or TOML offset datetime)*, `max-rounds` *(int >= 1, default `3`, counts withdrawn attempts)*, `reserved-acts` *(non-empty list of lowercase kebab-case strings)*.
- **`[[step]]`** *(or `[[submatter]]` alias for `hail` matter contracts; never mix both)*: `id` *(unique str)*, `author` *(or `owner-seat`)*, `reviewer` *(or `review-seat`, != `author`)*, `action` *(kebab-case str, NOT in `reserved-acts`)*, `depends-on` *(optional acyclic list)*, `max-rounds` *(optional int >= 1)*, `matter-id` / `matter-name` *(optional, `hail`)*, `pr` *(optional int, `github`)*.

**Minimal standalone example (`evidence = "local"`, zero `hail`):**
```toml
[contract]
id = "checkout-campaign"
version = 1
evidence = "local"
expires-at = "2026-12-20T23:59:59Z"
max-rounds = 3
reserved-acts = ["merge-to-main", "tag", "release", "deploy", "edit-contract"]

[[step]]
id = "api-fix"
author = "builder"
reviewer = "checker"
action = "stage-dev"
depends-on = []

[[step]]
id = "ui-wire"
author = "builder"
reviewer = "checker"
action = "stage-dev"
depends-on = ["api-fix"]
```
*(To upgrade to `hail/2` later, set up a `hail/2` `org` record with `root-keys` via `install-hail` / `create-channel` + `harden-channel`, then change `evidence = "hail"` and add `record-id = "<64-hex>"` — the contract structure stays identical.)*

Validate structurally (`--require-record-id` is on by default for `evidence = "hail"` and explicit here for CI clarity; always pass `python3 -B -I` so zero `__pycache__` files are written into the target repository):
```sh
python3 -B -I <scripts>/check_contract.py validate --require-record-id <contract>.toml
```

---

## Step 3. Mandatory Pre-Flight Break-Test (never skip)

1. Verify the checker itself with its built-in 51-invariant adversarial self-test (`37` `hail` + `14` `local`/`github`/CLI/Py3.9 invariants):
```sh
python3 -B -I <scripts>/check_contract.py self-test
```
2. Verify **this specific contract** with `validate` (Step 2) and, where a saved replay or ledger fixture exists, a dry-run `gate` check, confirming all five invariants on the contract before presenting the Summary Card: (1) no self-approval (`author != reviewer`), (2) round cap counts withdrawn attempts + closed targets stay held, (3) dependencies, active `STOP`, open Owner ask, stale commit-SHA approvals, and backend integrity faults all return `HOLD`, (4) expiry and `--contract-sha256` fail closed, and (5) `reserved-acts` cannot be claimed by any step (paired with forge branch protection).

---

## Step 4. Plain-English Owner Summary Card (approval gate)

Show **one concise summary card** — never dump raw TOML alone:

```text
Contract: <id> v<version> (evidence: <local|github|hail>, trust: <local-unsigned|github-pr|hail-record>, expires <expires-at>)
1. What agents MAY do automatically (when gate = ALLOW, exit 0):
   - <step 1>: <author> submits commit -> <reviewer> approves exact commit -> <action> (<= <N> rounds)
   - …
2. What will ALWAYS halt the bot gate for you (gate = HOLD, exit 1 -> your docket):
   - Reserved acts excluded from steps (pair with forge branch protection): <list; note any safety defaults added beyond source prose>
   - Any active STOP, open Owner ask, unclosed dependency, closed target, > <N> total attempts (including withdrawn), stale commit approval, contract hash mismatch, backend integrity fault, or expiry
3. What stays outside the checker (prose-only or forge-enforced):
   - <honest list, or "none">
4. Trust note: <if local: unsigned single-machine ledger — upgrade to `evidence = "hail"` via `install-hail` / `create-channel` + `harden-channel` (`org` + `root-keys`) when you want tamper-evident multi-bot/multi-host records and signing; if github: PR review state only; if hail: record-id <first-12>>

Approve and pin this contract's SHA-256 (`<contract>.toml.sha256`) to put it in force?
```

Put the contract in force only after explicit Owner approval: save its SHA-256 to `<contract>.toml.sha256` beside it in standard `shasum -a 256` format (`<64-hex>  <filename>`, never inside the contract file; for live autonomous runs, store the approved digest in a human-owned / read-only path or pass it from the Owner's ruling or CI environment so the bot cannot edit both files). When the target repository must stay completely clean (untracked-free), place `<contract>.toml`, `<contract>.toml.sha256`, and (for `evidence = "local"`) `<out>/ledger.jsonl` in an external staging folder outside the repository and pass those explicit paths to `--ledger` and `<contract>.toml`; otherwise, initialize `.contracts/ledger.jsonl` only after approval.

---

## Step 5. Live operation

Pass `--contract-sha256 <approved-sha256>` on every **live autonomous** check (optional in offline dry-run/eval checks; every JSON output reports `"contract_pinned": true|false` so logs always distinguish pinned vs. unpinned runs; `gate` exits `0` on `ALLOW` and `1` on `HOLD`, returning clean JSON `HOLD` with `"contract-hash-mismatch"` if the file hash does not match; `frontier`/`docket` support `--fail-on-hold`):
```sh
# Standalone local (zero hail):
python3 -B -I <scripts>/check_contract.py gate <contract>.toml <step-id> --ledger .contracts/ledger.jsonl --git-repo . --contract-sha256 <sha256>

# GitHub PR snapshot:
python3 -B -I <scripts>/check_contract.py gate <contract>.toml <step-id> --github-pr pr.json --contract-sha256 <sha256>

# hail/2 matter binding (live record directory OR saved `hail replay --json` file):
python3 -B -I <scripts>/check_contract.py gate <contract>.toml <step-id> --record <hail-record-dir> --contract-sha256 <sha256>
python3 -B -I <scripts>/check_contract.py gate <contract>.toml <step-id> --replay replay.json --contract-sha256 <sha256>
```

Local JSONL ledger events (one JSON object per line, keyed by `"event"`, e.g. `{"event":"submit","id":"s1","step":"api-fix","author":"builder","commit":"<sha>"}`): `open` (`step`), `submit` (`id`, `step`, `author`, `commit`), `withdraw` (`id`), `verdict` (`id`, `submission`, `reviewer`, `verdict`, `commit`), `close` (`step`), `stop` (`reason`), `resume`, `ask` (`id`, `step`, `state`), `decide` (`id`).

---

## Never

- Never allow a step where `author == reviewer`.
- Never execute a reserved act, bypass `--contract-sha256`, or continue past `expires-at`.
- Never pretend a `local-unsigned` ledger provides multi-host tamper resistance; state the trust level plainly.
- Never modify a live contract without explicit Owner approval.
- Stop when you meet a secret (a credential, key, or token) or an undocumented security weakness: write nothing about it into contracts, ledgers, or reports, name only the omitted class as a limit, and tell the person directly.
