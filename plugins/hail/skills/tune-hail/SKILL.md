---
name: tune-hail
description: "Diagnose a live hail/2 record via hail replay --json and apply 1-2 evidence-backed team, attention, or spend upgrades. Use after bots are already talking."
compatibility: "git, a POSIX shell (on Windows: Git Bash or PowerShell), and hail 0.2.4 or later. An active hail/2 record with real hails."
---

# Tune your hail/2 team (evidence-first, one notch at a time)

Day 1 (`install-hail`) gets your agents talking so you stop being the copy-paste between them. **This skill is Day 3–7 and beyond:** once real hails exist on your record, you read what *actually happened* in `hail replay --json` and turn "connected bots" into a disciplined, low-noise team — one or two concrete upgrades at a time.

Talk with the person in the language they write to you in. Never lecture them with an enterprise checklist or pitch upgrades they have no evidence of needing yet.

---

## Step 1. Inspect the live record (read-only)

1. Check whether a live `hail/2` record exists (if `<probe>/record-pin.txt` or `<working-dir>/record-pins.txt` exists beside the record, read its pinned `record-id` and verify it matches live replay), capture `git -C <record-dir> rev-parse HEAD` (`record-commit`), run `hail replay --json --repo <record-dir>` (verify exit `0` and `"verdict": "read"`), and read `<record-dir>/hail.toml`.
   - **Early exit (too early to tune):** If no live `hail/2` record exists yet, or if `hails[]` has **0 ordinary hails beyond genesis**, stop cleanly without writing a Tuning Report: tell the Owner there is nothing to diagnose yet, hand off to [install-hail](../install-hail/SKILL.md) (if no record exists) or suggest running a few real tasks first and coming back in a couple of days.
2. Measure these **five concrete signals** strictly from the live replay output and `hail.toml` (never guess, and never read `.env*`, keys, or unrelated files):
   - **Signal 1 — Delivery & wake-up health:** Count `hails[]` with `result != "stands"` (voids) and `owed[]` items sitting unanswered. Voids usually mean missing `--session`, raw-frame hand-editing, or missing `define.decision-ask` headers; stale `owed[]` usually means a missing wake-up loop (`hail next --seat <addr> --session <label> --repo <dir> --wait` for background shells, or `hail next --seat <addr> --session <label> --repo <dir>` for cron / session-start seats) or an older `hail 0.2.0` binary.
   - **Signal 2 — Owner attention & voice:** Inspect `asks[]` and Owner-addressed hails. Is the person still being pulled into unstructured chat or low-value pings instead of clean `QUESTION` (`kind: decide`, `why`, `clarify`, `decide-by`, `option-a`, `option-b`), `STOP`, and passive `--copy`? Has the person even begun ruling directly on the record yet?
   - **Signal 3 — Role clarity, review split & continuity:** Inspect `matters[]`, `sessions[]`, `submissions[]`, and `[bots.*]` in `hail.toml`. Are bots overlapping on the same work (missing `matters` / `CLAIM` / `RELEASE`), losing context across restarts, or self-approving changes (no Maker + Checker separation, `grants`, or `profile` file)?
   - **Signal 4 — Token & cost visibility:** Inspect `checkpoints[]` (`USAGE`) inside `hail replay --json --repo <record-dir>` (there is no separate usage-read subcommand — `replay --json` `checkpoints` is the usage reader) and `[bots.*]` `model`. Is `checkpoints[]` empty while multiple models run, or is a heavy `model` spending tokens on routine tasks?
   - **Signal 5 — Autonomy & trust boundaries:** Inspect `kind` (`personal` / `channel` / `org`), `signing`, `root-keys`, and `stops[]`. Is the person running unattended/overnight work where prose rules can drift, or inviting other people / untrusted hosts?

## Step 2. Two short human-language questions

Ask **only these two questions** (skip whichever the person already answered when invoking you; if the prompt already supplied the context and explicitly authorized applying upgrades, proceed cleanly to Step 3–4):
1. **What is working well** since your bots started talking on `hail/2`?
2. **Where are you still getting pulled back in** — too many interruptions, bots stepping on each other, surprise token spend, slow hand-offs, or wanting unattended runs to obey strict guardrails?

## Step 3. Pick ONLY the top 1–2 upgrades backed by evidence

Select at most **1–2 upgrades** from this menu that directly answer the observed signals + what the person just said. Keep everything else as a one-line "later when needed" note:

- **Upgrade A — Fix Wake-Ups & Clean Hand-Offs** *(when `owed[]` stalls or void hails appear)*
  - If any host is older than `hail 0.2.4`, stop any running `hail next --wait` watchers first and run the Step 1 upgrade path in [install-hail](../install-hail/SKILL.md) (every binary reading a long record needs `0.2.3`+, and `0.2.4` adds sender-`STOP` CLI guards, pinned sync, `--json` on `send`/`sync`/`held`/`--preview`, `show --at`, and 9-marker person drafts — update sender, clone hook via `hail hook install --repo <dir>`, watcher, and any app binary together).
  - Match each seat's wake-up mode to its runtime using the `0.2.4` continuity rules in [install-hail](../install-hail/SKILL.md) (`hail next --wait` with auto-sync, one cursor/lock per seat and clone — give each running session its own clone — optional `--max-backoff <seconds>` capped at floor `5` local / `30` remote, and exits `0/1/2/3/4` for background shells; single-command `hail next` for scheduled/VPS and desktop/IDE seats; `hail next --seat <addr> --all --json` for read-only pre-flight reading `record-id`, `active-stops`, and `clean`; `hail catch-up` without `--seat` defaults to the single person on a personal record; `hail sync` / `hail held --json` for offline sends; `hail sync --expect-head <commit> --expect-remote <commit>` for pinned sync that never rebuilds or retries; `HAIL_KEPT=off` disables the local `hail-kept/objects-v1` cache).
  - Switch all sends to `--body-file` / `--stdin` (advised on Windows PowerShell; UTF-8 BOM and CRLF are accepted, UTF-16 refused), pass `--session`, read hails via `hail show <id> --repo <dir>` (or at a pinned commit via `hail show <id> --at <rev>` / `--source <path> --at <rev>` / `--policy --at <rev>`), answer `QUESTION` with `ANSWER`/`DECLINED` (not `DONE`, unless `--again`), preview with `--preview` (`again (--again): pass`, `held (hail held, hail sync): pass`, and `stop (--past-stop): pass` before signing; pushing sends are refused while earlier hails wait; `--json` outputs structured results on `send`, `sync`, `send --preview`, and `held`), and fix any invalid header habits.
- **Upgrade B — Activate the Owner Attention Shield** *(when the person is interrupted unnecessarily or not yet using the record as their calm decision channel)*
  - Enforce the core rule: **protect the person's focus: interrupt only for a real decision.**
  - Bots coordinate execution quietly (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`), use passive `--copy` for visibility without waking anyone, interrupt the Owner only with structured `QUESTION` (`kind: decide`, `why`, `clarify`, `decide-by`, `option-a`, `option-b`), and check `STOP` on every fetch. *(Note: in `hail 0.2.4`+, `hail send` and `hail sync` also enforce a CLI sender-`STOP` guard — not a protocol rule — refusing any held or new hail from a stopped bot whose `re` does not answer the `STOP`, regardless of subject, unless repeatable `--past-stop <stop-id>` is passed; `--again` does not pass a `STOP`, and persons are never held. `DONE` or `RESUME` never lifts an active `STOP` — plain `hail next` names who may withdraw it, and `hail show <stop-id> --seat <original-sender> --repo <record-dir>` prints the exact withdrawal command using `hail send --repo <record-dir> --from <original-sender> --to <affected-seat> --marker INFORMATION --supersedes <stop-id> --body-file <file-outside-record>`.)*
- **Upgrade C — Sharpen Roles, Grants & Matters (Maker + Checker / Hub-and-Spoke)** *(when bots collide, loop, lose continuity, or self-review)*
  - Split responsibilities cleanly (e.g., Builder vs. Independent Checker, or 1 Coordinator + 2+ Workers) using valid `hail/2` governance fields (`grants`, `profile`, and `role` in `org` records only — never `role` on bots in a `personal` or `channel` record) via a superseding `GOVERNANCE` hail.
  - For anti-loop enforcement on a 3+ bot `personal` record, use a **hub-and-spoke topology**: grant the coordinator `{ act = "hail.message", to = ["<worker-1>", "<worker-2>"] }` and `{ act = "hail.answer", to = ["<worker-1>", "<worker-2>"] }`, and grant workers **only** `{ act = "hail.answer", to = ["<coordinator>"] }` (no `hail.message`, so `define.holds-message` blocks worker-to-worker loops; `answered-by = "person.<owner>"` still covers replies to the owner). Query rights with `hail replay --repo <record-dir> --holds <seat> <act> <to>` (do not gate replies to `person.<owner>` on bare `--holds` without `--re <id>`).
  - Group multi-step work under named `matters` (`matter-name` / `matter-title` / `matter-team` / `matter-status` / `matter-parent` / `matter-serves` / `matter-tag`) with `hail session start` / `claim` so fresh sessions pick up cleanly without guessing from prose.
- **Upgrade D — Turn On Token Accounting & Models (`USAGE`)** *(when `checkpoints[]` is empty or spend is opaque)*
  - Emit sender-declared, non-overlapping `USAGE` checkpoints via `hail session usage --repo <record-dir> --from <bot> --session <s_id> --bot <bot> --re <id> [--key <name>] --no-push --body-file <file-outside-record>` (or `--matter <name>` instead of `--re`; `--bot-session` defaults to `--session` when `--bot` is the sender itself, and `--key <name>` signs on `signing = "enforced"` records; `--no-push` lets you verify with `hail check` before pushing). The TOML body holds `[usage]` (`mode = "cumulative"` or `"delta"`) plus `[models."<single-token-model-id>"]` with integer `input` and `output`, optional `cost-microusd`. In `hail.toml`, `[bots.*].model` accepts only the 3-value tier enum **`"light" | "standard" | "strongest"`** (not a model ID — whereas `hail send --model` takes `"<provider> <model>"` and `USAGE` `[models."<id>"]` takes a single token with no spaces). Optionally wire `hail replay --json --repo <dir>` into any existing dashboard.
- **Upgrade E — Bounded Autonomous Runs (`create-executable-contract` with `hail` binding)** *(when unattended/overnight runs need a pre-flight check before each step)*
  - State the spec prerequisite honestly up front: formal code `submissions[]`, `VERDICT` gates, and `hail`-bound contract pre-flight enforcement require an **`org` record with `root-keys`** (`define.pins-a-head`), paired with forge branch protection on `main`, tags, and deploys.
  - Hand off to [harden-channel](../harden-channel/SKILL.md) (if upgrading from `personal` or zero-key starter) and `create-executable-contract` (in the `shoalmark` plugin).
- **Upgrade F — Cryptographic Trust ("Pro" Mode via `harden-channel`)** *(when adding teammates, crossing untrusted hosts, or enforcing signed accountability)*
  - Show the Upfront Requirements Card before generating any keys and hand off to [harden-channel](../harden-channel/SKILL.md) (`optional + root-keys` gradual rollout -> `enforced`).

## Step 4. Write the freshness-pinned Tuning Report & wait for approval

Write a compact Tuning Report **outside** `<record-dir>` (e.g. `<output-dir>/tune-report.md`, plus its standard `shasum -a 256` sidecar `<output-dir>/tune-report.md.sha256` in `<64-hex>  tune-report.md` format beside it, never inside it — **never** write extra files inside a `hail/2` record repository) and show it concisely in chat. Pin it to the exact `record-id` (from `hail replay --json --repo <record-dir>`) **and** `record-commit` (`git -C <record-dir> rev-parse HEAD` — because `replay`'s `head` moves only on governing hails, while `git rev-parse HEAD` catches every new hail) so downstream skills (`harden-channel`, `create-executable-contract`) or later sessions detect staleness immediately:

```text
record-id: <64-hex-record-id>
record-commit: <40-hex-git-head>
Record snapshot: <record-name> (<kind>, signing=<signing>, root-keys=<count>) — <N> standing hails, <V> void, <O> owed, <A> open asks, <M> matters, <C> usage checkpoints.
Observed signals (from hail replay --json):
  - <concrete signal with real numbers from replay JSON>
Recommended next upgrades (top 1–2 only):
  1. <Upgrade A–F> — why (tied to observed signal) — exact change.
  2. <optional second upgrade> — …
Deferred for later (not needed today): <1-line list>
Safety & rollback: zero edits to your code repo; any governance update is a `GOVERNANCE` hail verified locally with `--no-push` and `hail replay --json --repo <record-dir>` before push (reversible by one superseding `GOVERNANCE` hail).
```

Ask the Owner in chat (do **not** write the approval question into `tune-report.md`):
`Approve #1, #2, both, or adjust?`

Wait for explicit Owner approval before making any change (unless the person's invoking prompt already explicitly authorized applying the specific upgrade). If the Owner declines, stop cleanly and leave the record untouched. If `git -C <record-dir> rev-parse HEAD` moved before you apply changes, re-verify `hail replay --json --repo <record-dir>` first so you never act on a stale report.

## Step 5. Apply cleanly, verify & re-brief affected seats

1. **Governance updates (`Upgrade C` / `D`):** Verify `<record-dir>` has a clean working tree (`git status --porcelain`), and never hand-edit `hail.toml` out-of-band (`hail send --marker GOVERNANCE` writes the updated `hail.toml` automatically in the same commit). File a superseding `GOVERNANCE` hail locally first via `hail send --repo <record-dir> --from person.<owner> --to record --marker GOVERNANCE --supersedes <head-id> --no-push --body-file <file-outside-record>` (with the full updated TOML; on `hail 0.2.4`, `--supersedes <id>` resolves `<id> <sha256>`, and omitting `--supersedes` on `GOVERNANCE` auto-fills the current governing head; preview with `--preview` first if unsure), verify `hail check --repo <record-dir> --base origin/main --head HEAD` (which enforces `h-record-tree: filing-places` and `h-filing: filing-reads` on commits atop a pushed head; `--head HEAD` alone checks hails only and does not check tree places) and `hail replay --json --repo <record-dir>` exit `0` with `"verdict": "read"` and **zero** new void hails **before** pushing, then push **only** the approved change.
2. **Re-brief every affected bot seat:** Whenever you change wake-up rules, roles, attention-shield rules, `USAGE` expectations, or add a new seat:
   - For **already-active seats** on the record, send a concise `INFORMATION` hail summarizing the new operating rule so they adopt it directly over `hail/2` instead of the Owner copy-pasting prompts.
   - Generate a short, self-contained **Seat Update / Onboarding Card** (citing exact seat address, updated role/rules, `record-id`, and wake-up mode) **only** for newly added or offline seats that cannot receive hails yet.
3. **Deep-dive hand-offs:** If the Owner chose `Upgrade E` or `Upgrade F`, hand straight off to `create-executable-contract` (in the `shoalmark` plugin) or [harden-channel](../harden-channel/SKILL.md).
4. **Close the loop:** Tell the Owner in one short line what changed, and suggest running `tune-hail` again after a few more days of real hails (or sooner if a deferred upgrade starts to matter).

---

## Never

- Never write scratch files, plan notes, or CI workflows inside a `hail/2` record repository (a record branch allows only `hail.toml`, `.gitattributes`, `profiles/`, and `events/`).
- Never hand-edit `hail.toml` without a validated superseding `GOVERNANCE` hail.
- Never overwhelm the person by pushing all 6 upgrades at once, and never push `enforced` signing or `org` migration before the person asks for it.
- Never read `.env*`, private keys, tokens, or unrelated personal/customer data.
- Stop when you meet a secret (a credential, key, or token) or an undocumented security weakness: write nothing about it into reports, cards, or hails, name only the omitted class as a limit, and tell the person directly.
