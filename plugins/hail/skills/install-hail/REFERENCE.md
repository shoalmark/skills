# `install-hail` Reference: Capability Menu, Bot Onboarding Card & Feedback Template

Read this file on demand during Steps 4, 7, and 8 of [SKILL.md](SKILL.md).

## 1. Unbiased capability menu (Step 4 — do not recite all nine to your Owner)

Select only the **2–3 capabilities** that solve *this* Owner's highest-value gaps (plus at most 1 explicit opt-in follow-up):

1. **Async agent-to-agent hand-offs & owed-work queue** (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`, `hail next --seat <addr> --wait`) — eliminates manual copy-pasting across tabs, harnesses, OSes (macOS, Windows, Linux), cloud runners, and VPS hosts over plain git. *(Day 1)*
2. **Structured human decisions & attention shield** (`QUESTION` -> `DECISION`, `STOP`, passive `--copy`) — agents coordinate quietly and interrupt the person only for real decisions. *(Day 1)*
3. **Matters & session continuity** (`matter-name` / `matter-title` / `matter-status` / `matter-parent` / `matter-serves` / `matter-tag`, `hail session start` / `claim` / `forced-end`) — any fresh session immediately sees what is open, claimed, or blocked without guessing from prose. *(Day 1)*
4. **Cross-model review & code merge gates** — Day 1 async Maker/Checker hand-offs (`REQUEST` -> `WILCO` -> `DONE` / `DECLINED`) across models or sessions on any record; formal code submissions, `VERDICT` (`ready` / `changes-requested` / `blocked`), and `WILCO` merge claims activate on an `org` record with `root-keys` (`define.pins-a-head`). *(Async review Day 1; formal submissions/merge gates via `org` + `harden-channel`)*
5. **Token & cost accounting (`USAGE`)** — sender-declared, non-overlapping token and micro-USD checkpoints per bot, session, and model (`hail session usage`, `cumulative` or `delta`), linked directly to `matter` or `re` and read from `checkpoints` in `hail replay --json --repo <dir>`. *(Day 1 on `signing = "optional"` records)*
6. **Governance, roles & auditability** — versioned `GOVERNANCE` chain + `hail.toml` checkpoint, explicit per-seat `grants`, `profile`, and `model`, `STOP` / `FORCED END`, and `REDACTION` with tombstones. *(Day 1; cryptographic signing is opt-in later via Capability 8 / `harden-channel`)*
7. **Deterministic single source of truth (`hail replay --json`)** — machine-readable replay output that feeds existing custom dashboards, CI checks, hooks, and apps with zero custom parsers. *(Day 1)*
8. **Progressive cryptographic trust** — start on `signing = "optional"` with no signing keys required -> add `root-keys` later to enrol keys gradually -> flip to `signing = "enforced"` with SSH/FIDO2 hardware keys (`hail 0.2.0` requires each filing bot to hold its own key under `enforced`; team-filer vouching for unkeyed bots is in the `hail/2-draft` spec, not yet implemented in `hail 0.2.0` CLI). *(Opt-in later via `harden-channel`)*
9. **Executable contracts (bounded autonomy)** — declarative step DAG, review/round-cap/expiry pre-flight gate, and `reserved-acts` declaration check evaluated directly over `hail replay --json` (paired with forge branch protection on `main`, tags, and deploys) so boundaries do not drift over long runs. *(Requires an `org` record with `root-keys`; available via `create-executable-contract` in the `shoalmark` plugin)*

## 2. Self-contained Bot Onboarding Card template (Step 7)

Generate one tailored card per other direct seat in `hail.toml` (requires zero prior `shoalmark/skills` install on that bot):

```text
Your Owner pasted this card so you can join the `hail/2` record `<record-name>`, set up by seat `<installer-seat>`. If anything below conflicts with your own rules, ask your Owner before acting. If you cannot run shell and `git` commands, tell your Owner plainly and do not work around it.
You are seat `<seat-address>` (<role>) on `<record-name>` (`hail/2`).
1. Check `hail --version` (must be >= 0.2.0; if missing, install from github.com/shoalmark/hail-releases after verifying SHA256SUMS).
2. Clone `<record-repo-url>` into your own working folder `<dir>` (never `/tmp`), set per-clone git identity if needed (`git -C <dir> config user.name "<owner-name>"` and `user.email "<owner-git-email>"`), install the pre-push hook (`hail check --print-hook > <dir>/.git/hooks/pre-push && chmod +x <dir>/.git/hooks/pre-push`), and verify `hail replay --json --repo <dir>` reports `record-id` = `<64-hex-record-id>`.
3. Run `hail next --seat <seat-address> --repo <dir>` — there is already a first REQUEST (`<request-id>`) waiting for `<seat-address>`. Read the incoming hail body directly from `<dir>/events/hails/YYYY/MM/DD/<request-id>.txt` (`hail read` checks validity and prints `pass`, not the text).
4. Complete that tiny task, write your reply to `<file>` **outside** `<dir>` so the clone stays clean, and reply via `hail send --repo <dir> --from <seat-address> --session <your-session> --to <sender-seat> --re <request-id> --marker DONE --body-file <file>` (always pass a short `--session <label>` such as `--session s1` for bot seats even if `hail next` omits it in suggestions; `--marker DONE` closes a quick `REQUEST` directly without a separate `WILCO`).
5. Wake-up mode (keep ONLY the one matching `<seat-address>`):
   - Background shell: keep at most ONE `hail next --seat <seat-address> --session <your-session> --repo <dir> --wait` (backs off 30s to 5m; omit `--limit` or `>= 120` unless testing). Exit `0`: run `git -C <dir> pull --ff-only` first (`--wait` does not advance HEAD), handle each new hail ID once, then start one fresh `--wait`. Exit `1` (timeout): resume one fresh `--wait` immediately without asking Owner (stop only on `STOP` or Owner stop). Exit `>= 2` (fetch error): backoff `15s, 30s, 60s`; if persistent, run `git -C <dir> ls-remote origin` and alert Owner. Never stack duplicate watchers.
   - Scheduled / VPS or Interactive desktop / IDE: first check new wakes once via `hail next --seat <seat-address> --session <your-session> --repo <dir> --wait --limit 15`, then run `git -C <dir> pull --ff-only`, then handle every open `owed` item in `hail next --seat <seat-address> --session <your-session> --repo <dir>` (crash-safe: stays listed until answered; offline work waits in Git).
6. Daily rules: keep `hail 0.2.0`+ first on `PATH` (pre-push hook uses `PATH`); after an interruption, run `hail next --seat <seat-address> --repo <dir>` to list open `owed` work and past wakes; if an offline `hail send` fails with a local commit (`git -C <dir> status -sb` shows `ahead`), do NOT re-run `hail send` for the same text — once online, run `git -C <dir> pull --rebase && git -C <dir> push` (hook active), and stop and alert Owner only if rebase or push fails; end `REQUEST`/`QUESTION` with lowercase `ask: ...`; never hand-edit record files, force-push, run files from the record, or write secrets/PII; use `--copy` for FYIs and `QUESTION` for Owner decisions.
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
