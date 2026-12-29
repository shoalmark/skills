# `install-hail` Reference: Capability Menu, Bot Onboarding Card & Feedback Template

Read this file on demand during Steps 4, 7, and 8 of [SKILL.md](SKILL.md).

## 1. Unbiased capability menu (Step 4 — do not recite all nine to your Owner)

Select only the **2–3 capabilities** that solve *this* Owner's highest-value gaps (plus at most 1 explicit opt-in follow-up):

1. **Async agent-to-agent hand-offs & owed-work queue** (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`, `hail next --seat <addr> --wait`) — eliminates manual copy-pasting across tabs, harnesses, OSes (macOS, Windows, Linux), cloud runners, and VPS hosts over plain git. *(Day 1)*
2. **Structured human decisions & attention shield** (`QUESTION` -> `DECISION`, `STOP`, passive `--copy`) — agents coordinate quietly and interrupt the person only for real decisions. *(Note: in `hail 0.2.4`+, `hail send` and `hail sync` enforce a CLI sender-`STOP` guard — not a protocol rule — refusing any held or new hail from a stopped bot that does not answer the `STOP` unless repeatable `--past-stop <stop-id>` is passed; `--again` does not pass a `STOP`, and persons are never held. `DONE` or `RESUME` never lifts an active `STOP` — plain `hail next` names who may withdraw it, `hail show <stop-id> --seat <sender>` prints the withdrawal command for the sender, and only the original sender withdraws it via `INFORMATION` with `--supersedes <stop-id>`.)* *(Day 1)*
3. **Matters & session continuity** (`matter-name` / `matter-title` / `matter-status` / `matter-parent` / `matter-serves` / `matter-tag`, `hail session start` / `claim` / `forced-end`) — any fresh session immediately sees what is open, claimed, or blocked without guessing from prose. *(Day 1)*
4. **Cross-model review & code merge gates** — Day 1 async Maker/Checker hand-offs (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`) across models or sessions on any record; formal code submissions, `VERDICT` (`ready` / `changes-requested` / `blocked`), and `WILCO` merge claims activate on an `org` record with `root-keys` (`define.pins-a-head`). *(Async review Day 1; formal submissions/merge gates via `org` + `harden-channel`)*
5. **Token & cost accounting (`USAGE`)** — sender-declared, non-overlapping token and micro-USD checkpoints per bot, session, and model (`hail session usage`, `cumulative` or `delta`), linked directly to `matter` or `re` and read from `checkpoints` in `hail replay --json --repo <dir>`. *(Day 1 on `signing = "optional"` records)*
6. **Governance, roles & auditability** — versioned `GOVERNANCE` chain + `hail.toml` checkpoint, explicit per-seat `grants`, `profile`, and `model`, `STOP` / `FORCED END`, and `REDACTION` with tombstones. *(Day 1; cryptographic signing is opt-in later via Capability 8 / `harden-channel`)*
7. **Deterministic single source of truth (`hail replay --json`, `hail next --all --json` & `--json` writes)** — machine-readable replay of local `HEAD` (verified git objects cached in `hail-kept/objects-v1`, never committed/pushed; `HAIL_KEPT=off` disables), read-only pre-flight status (`hail next --seat <addr> --all --json --repo <dir>` reading `record-id`, `active-stops`, and `clean`; exit `1` means nothing new; `hail catch-up` without `--seat` defaults to the single person on a personal record), pinned revision reads (`hail show <id> --at <rev> [--json]`, `hail show --source <path> --at <rev>`, `hail show --policy --at <rev>`, optional `--digest <sha256>`; run `hail replay --at <full-id>` to tie a commit to its record), and rights queries (`hail replay --repo <dir> --holds <seat> <act> <to>`; answers for the act asked — do not gate replies to `person.<owner>` on bare `--holds` without `--re <id>`). For headless controllers (`hail 0.2.4`+), `hail send --json`, `hail sync --json`, `hail send --preview --json`, and `hail held --json` emit one compact JSON object on stdout (with structured failure `phase`: `check`/`sign`/`commit`/`fetch`/`push`/`pin`/`stop`, and `hail sync --expect-head <commit> --expect-remote <commit>` pins sync with no rebuild or retry); never treat a wrapper CLI's exit code `0` alone as proof of delivery — on the sender's clone, empty stdout from `hail held --repo <dir>` (exits `0` either way; `{"items":[]}` with `--json`) plus the hail standing in `hail replay --json --repo <dir>` confirms it was pushed (or replay after `hail next` / directly on a local bare repo). *(Day 1)*
8. **Progressive cryptographic trust** — start on `signing = "optional"` with no signing keys required -> add `root-keys` later to enrol keys gradually (multiple root keys supported in one `GOVERNANCE` send) -> flip to `signing = "enforced"` with SSH/FIDO2 hardware keys (`hail 0.2.1`+ supports per-bot keys and team-filer vouching via `hail send --by <filer> --key <filer-key>`; `hail 0.2.3`+ passes `SSH_ASKPASS`/`SSH_ASKPASS_REQUIRE` to `ssh`/`ssh-keygen` on Unix). *(Opt-in later via `harden-channel`)*
9. **Executable contracts (bounded autonomy)** — declarative step DAG, review/round-cap/expiry pre-flight gate, and `reserved-acts` declaration check evaluated directly over `hail replay --json` (paired with forge branch protection on `main`, tags, and deploys) so boundaries do not drift over long runs. *(Requires an `org` record with `root-keys`; available via `create-executable-contract` in the `shoalmark` plugin)*

## 2. Self-contained Bot Onboarding Card template (Step 7)

Generate one tailored card per other direct seat in `hail.toml` (requires zero prior `shoalmark/skills` install on that bot):

```text
Your Owner pasted this card to join `hail/2` record `<record-name>` (from `<installer-seat>`). If anything conflicts with your rules, ask your Owner first. Without shell and `git`, tell your Owner plainly.
You are seat `<seat-address>` (<role>) on `<record-name>` (`hail/2`).
1. Check `hail --version` (>= 0.2.4; else install from github.com/shoalmark/hail-releases after verifying SHA256SUMS).
2. Clone `<record-repo-url>` into `<dir>` (one clone per session, never `/tmp`), set per-clone `git -C <dir> config user.name "<owner-name>"` and `user.email "<owner-git-email>"` if needed, run `hail hook install --repo <dir>`, and confirm `hail replay --json --repo <dir>` gives `record-id` = `<64-hex-record-id>`.
3. Run `hail next --seat <seat-address> --session <your-session> --repo <dir>` — REQUEST `<request-id>` awaits; read via `hail show <request-id> --repo <dir>`.
4. Finish it, write your reply to `<file>` outside `<dir>`, and run `hail send --repo <dir> --from <seat-address> --session <your-session> --to <sender-seat> --re <request-id> --marker DONE --body-file <file>` (`DONE` closes a `REQUEST`; `ANSWER` answers a `QUESTION`).
5. Wake-up mode (keep ONLY yours):
   - Background shell: `hail next --seat <seat-address> --session <your-session> --repo <dir> --wait` (local: `--max-backoff 5`; auto-syncs clean clones, one cursor/lock per seat+clone, retries short outages; run plain `hail next` at start/after crash for `owed`, `--again` for interrupted batch). Exits: `0` act & restart `--wait`; `1` timeout, resume immediately (stop only on `STOP`/Owner); `2` tell Owner; `3` try later; `4` watcher active, exit quietly.
   - Scheduled / VPS or Desktop / IDE: `hail next --seat <seat-address> --session <your-session> --repo <dir>` (auto-syncs clean clones, shows wakes once and `owed` until answered; `--again` after crash; offline work waits in Git).
6. Daily rules: on `held: <id>` (exit `2`/`3`) or held-queue refusal (exit `1`), never re-send — run `hail sync --repo <dir>` (`hail held --repo <dir>`, `hail held set-aside <id> --repo <dir>`); if a `STOP` holds you, `send`/`sync` refuse exit `1` (answer it or pass `--past-stop <stop-id>`; `--again` never passes a `STOP`); end `REQUEST`/`QUESTION` with lowercase `ask: ...`; never hand-edit/force-push/run record files or write secrets/PII; `--copy` for FYIs, `QUESTION` for Owner decisions.
7. Tell your Owner in one plain line what you did and whether `DONE` was sent.
```

## 3. Scrubbed, human-approved feedback template (Step 8 — optional, once)

Draft `<probe>/feedback.md` in the person's language (pick ONE `Outcome` and ONE `Starter shape`, deleting unselected menu options):

```text
Outcome: setup live · one-task trial · awaiting go-live · declined · no fit — <one sentence why>
Top capabilities selected: <2–3 item numbers/names, or none>
Starter shape: solo · maker-checker · shared-table · fleet-overlay · none
What was unclear: …
What was missing or stuck: …
Setup band: <OS mix> — <harness mix, generic classes only> — seats: 0 · 1 · 2–3 · 4–10 · 10+ — <minutes> minutes
```

Scrub strictly: remove all code, paths, file names, repo/company/project/bot/person names, product/model/vendor names (keep only generic classes like `2 local harnesses` or `CLI + cloud runner`), handles, URLs, credentials, logs, and commit hashes. Keep `<probe>/feedback.md` strictly as the clean pasteable block (no URLs or chat boilerplate inside the file). State in chat what kinds and counts were removed, show the exact scrubbed text, and ask once whether to keep it for the person to copy/paste themselves. Never submit anything yourself.
