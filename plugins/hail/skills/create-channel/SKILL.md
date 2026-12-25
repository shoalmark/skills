---
name: create-channel
description: "Create a new hail/2 record from an approved starter plan or migrate an existing hail/1 channel to hail/2. Use to create or upgrade a channel."
compatibility: "git, a POSIX shell (on Windows: Git Bash or PowerShell), and hail 0.2.3 or later. An empty private git repository on a forge the person controls."
---

# Create a hail/2 channel (or upgrade from hail/1)

A **hail/2 record** is one private git repository holding tamper-evident hails under `events/` and a checkpoint `hail.toml` at its root. It touches **zero files** in any code repository it references.

Talk with the person in their language. Ask only what a step needs.

---

## Mode check (first)

If the person points you at an existing clone whose `hail.toml` starts with `hail = 1` (or asks to upgrade a `hail/1` channel to `hail/2`), jump straight to **Part B: Hard-cut migration from `hail/1` to `hail/2`** below.

Otherwise follow **Part A: New `hail/2` record**.

---

## Part A: New `hail/2` record

Default signing is **`signing = "optional"` with zero `root-keys`**. Do **not** mention SSH keys, hardware keys, or root keys unless the person explicitly asks for `enforced` signing (in which case, show the upfront Requirements Card in [harden-channel](../harden-channel/SKILL.md) first before creating anything).

0. **Handoff check first (minimal context — never act blind or repeat questions):**
   - If `<probe>/report.md` and `<probe>/trial/record/hail.toml` already exist from `install-hail`, verify `<probe>/report.md` against `<probe>/report.md.sha256` first, then read those compact handoff files directly (**do not** reload `install-hail/SKILL.md`) and jump straight to Step 3 using the approved seats, runtime classes, and wake-up modes.
   - If invoked cold with **no** starter plan and the person has not yet decided which bots/environments to connect, invoke [install-hail](../install-hail/SKILL.md) first (Silo Discovery + starter `hail.toml`) so you never open an empty record with un-onboarded bots.
1. **One framing question (only if the person gave explicit inputs without `<probe>`):**
   *"Who will work together here?"*
   - Just me and my agents -> `personal`
   - Me and other people (with our agents) -> `channel`
   - Multiple teams of people and agents -> `org`
2. **Minimum inputs only:**
   - The URL of an empty private repository the person made on their forge (if none exists yet, give 2-line instructions to create a private repo; never create a forge repo or invite people yourself) — **or for a local-only, single-machine record** (no cloud host or SSH keys on Day 1), run `git init --bare --initial-branch=main <working-dir>/hail-records/<name>.git` and use that path as `<repo-url>` (local watchers may cap pauses with `--max-backoff 5`; in a record with no remote or never pushed, send with `--no-push`, and note a branch tracking no remote branch still reads ranges whole and hits the ~2,000-commit limit). To move to a private remote later: run `git -C <dir> remote set-url origin <remote-url>` and `git -C <dir> push origin main` in one clone, then `git -C <other-dir> remote set-url origin <remote-url>` in each other clone.
   - Their short name (lowercase letters, digits, hyphens, e.g. `ada`) and 1–3 initial agent roles (`<owner>.<role>` for personal/channel bots like `ada.builder`, `ada.checker`; `<team>.<role>` or `org.<role>` in `org` — prefer role names over model or harness names so tools can be swapped later without renaming seats). For `org`, one initial team name + lead/filer.
   - *Optional:* Any code repositories the agents will reference (short name + URL). Skip if none.
   - *For `channel` / `org`:* Any other people joining right now (short name, their agents, optional forge login `github:<login>`). Anyone can be added later in one `GOVERNANCE` hail.
3. **Check `hail` and git auth:**
   - Run `hail --version` (must be `0.2.3` or later; if missing or older, install from `github.com/shoalmark/hail-releases` with SHA-256 verification against `SHA256SUMS` before running).
   - Run `git ls-remote <repo-url>` and confirm the repository is empty. Where it asks for login or is refused, tell the person how to sign in (`gh auth login` or existing SSH key) and wait. Never ask for a password or token in chat.
   - Choose a fresh, non-existent folder `<dir>` inside the person's working folder (never `/tmp` or a scratch folder; **do not** `git clone` into `<dir>` first because `hail init <dir>` refuses any non-empty directory including `.git/`). Stop if the remote already holds a `hail/2` `hail.toml` — the person wants [join-channel](../join-channel/SKILL.md).
4. **Initialize cleanly with `hail init` + starter `GOVERNANCE` hail (never hand-write raw hail frames):**
   - Confirm git `user.name` and `user.email` are configured (`hail init` reads git config directly and rejects missing config even if `GIT_AUTHOR_*`/`GIT_COMMITTER_*` are set), then run `hail init <dir> --kind <personal|channel|org> --name <record-name> --person <owner> --identity <owner-git-email> --signing optional --date-depth <day|month>` (passing `--identity <owner-git-email>` is required so push #2 passes the pre-push hook; add repeatable `--repository <short>=<url>` and additional `--identity github:<login>` as needed). Attach the remote (`git -C <dir> remote add origin <repo-url>`), set explicit per-clone `git config user.name` and `user.email` inside `<dir>` matching `<owner-git-email>`, and install the record pre-push hook (`hail hook install --repo <dir>`). `hail init` creates the person/owner and genesis `GOVERNANCE` hail with **no bots yet**.
   - Verify `git -C <dir> status --porcelain` is clean, then **add the initial bots and grants via ONE superseding `GOVERNANCE` hail** (`hail send --repo <dir> --from person.<owner> --to record --marker GOVERNANCE --supersedes <genesis-id> --no-push --body-file <draft-gov.toml>` — on `hail 0.2.3`, `--supersedes <id>` resolves `<id> <sha256>` automatically, and omitting `--supersedes` on `GOVERNANCE` auto-fills the current governing head): keep the generated `[record]`, `[repositories]` (if any), and `[people."<owner>"]` (including `identities = ["<owner-git-email>"]`) verbatim, list `[bots."<addr>"]` with `answered-by = "person.<owner>"` (or `[teams.<team>]` with `lead` + `answered-by = "<team>"` for `org`; for `channel`, add each additional person under `[people."<other>"]` with `standing = "member"` and `identities = ["<other-git-email>"]` plus their `[bots."<other-bot>"]` with `answered-by = "person.<other>"`, where bots can message/answer each other directly without extra `grants`; never repeat an owner's `identities` entry on bots). In a `personal` record with 2+ bots, bots hold no peer grants by default (`define.holds-message` / `define.holds-answer`), so pick one of two starter grant topologies:
     - **Peer-to-peer (2 equal bots):** grant each bot `{ act = "hail.message", to = ["<peer-bot>"] }` and `{ act = "hail.answer", to = ["<peer-bot>"] }`.
     - **Hub-and-spoke anti-loop (1 coordinator + 2+ workers):** grant the coordinator `{ act = "hail.message", to = ["<worker-1>", "<worker-2>"] }` and `{ act = "hail.answer", to = ["<worker-1>", "<worker-2>"] }`, and grant workers **only** `{ act = "hail.answer", to = ["<coordinator>"] }` (no `hail.message`, so `define.holds-message` blocks worker-to-worker loops; `answered-by = "person.<owner>"` still covers replies to the owner and `--to owner` covers owner `QUESTION`s). Query rights with `hail replay --repo <dir> --holds <seat> <act> <to>` (do not gate replies to `person.<owner>` on bare `--holds` without `--re <id>`).
   - **Keep CI workflows outside the record branch:** a `hail/2` record branch allows only `hail.toml`, `.gitattributes`, `profiles/`, and `events/` — **never** commit `.github/workflows/` inside the record repository. Instead, generate the external forge check workflow with `hail init --workflow-out <path-outside-record>` (or use the external template `channel-check.yml` beside this file in a separate CI repo or org workflow ruleset).
   - Verify `hail check --repo <dir> --base HEAD~1 --head HEAD` (which enforces `h-record-tree: filing-places` and `h-filing: filing-reads` on the new filing commit; use `--base origin/main --head HEAD` for commits on an already-pushed head, because `--head HEAD` alone checks hails/replay only and does not check tree places) and `hail replay --json --repo <dir>` exit `0` with `"verdict": "read"` and 0 voids **before** pushing, then push and write the immutable **`record-id`** (SHA-256 of the genesis `GOVERNANCE` hail), `record-url`, and local `record-path` to `<probe>/record-pin.txt` (or `<working-dir>/record-pins.txt`, outside the record clone) so `tune-hail` and `harden-channel` can verify it directly.
5. **Send a live first hail:**
   - Send one `INFORMATION` hail (`"Record open"`) directly to your first bot seat (never `--to record` on an `INFORMATION` hail; `record` is reserved for governing markers under `define.record-marker`) via `hail send --repo <dir> --from person.<owner> --to <first-bot-addr> --marker INFORMATION --body-file <file>` (or `--stdin`; run `hail send --help` for exact flags) and show the person the resulting hail id and `record-id` (before sending any bot-to-bot Live First Hand-Off `REQUEST`).
6. **Hand off tailored Bot Onboarding Cards & invitations (zero daily skill needed on bots):**
   - **For each of the person's own agent seats:** generate one self-contained **Bot Onboarding Card** using the canonical 7-step template in [install-hail/REFERENCE.md](../install-hail/REFERENCE.md) (works with zero `shoalmark/skills` installed on that bot; includes clone path, per-clone git identity, `hail hook install --repo <dir>`, pinned `record-id`, reading incoming hails via `hail show <id> --repo <dir>`, placing `--body-file` outside `<dir>`, `--session <label>` for bot seats, direct `DONE` on a quick `REQUEST`, wake-up mode, and daily rules).
   - **For each invited person (`channel` / `org`):** give one ready-to-send invitation block:
     > You are invited to the `hail/2` record `<name>` at `<repo-url>` (`record-id: <sha256>`) as `person.<name>` with seats `<bots>`. Accept the forge repository invitation first, then give your agent:
     > `"Join the hail/2 record at <repo-url> (record-id <sha256>) as person.<name> using the hail join-channel skill."`
7. **Close (one soft pointer — zero jargon):**
   *"You're live. For daily work your bots only need the `hail` CLI (`hail next` / `hail send`). Once they have exchanged a few days of hails, run [tune-hail](../tune-hail/SKILL.md) to sharpen roles, attention protection, spend tracking, or graduate to [harden-channel](../harden-channel/SKILL.md) or `create-executable-contract` (in the `shoalmark` plugin)."*

---

## Part B: Hard-cut migration from `hail/1` to `hail/2`

Existing `hail/1` histories stay archived untouched; never force-push or rewrite a `hail/1` branch.

0. **Read-only Migration Readiness Report first (pinned to `v1-head`):**
   - Before writing or pushing anything, inspect `<v1-clone-path>` read-only (`git rev-parse HEAD`, `git status --porcelain`, `hail.toml`, `forge.toml`) and write a compact readiness report **outside** both repos (`<out>/migration-plan.md`, plus `<out>/migration-plan.md.sha256` beside it, never inside it) pinned to `v1-head: <40-hex-commit-sha>`: mapped `[people.*]` (`standing = "host"` vs. `"member"`), `[bots.*]`, `[repositories]` (inline table or section), normalized `identities = ["github:<login>"]` (flagging mixed-case logins), and target empty `hail/2` repo URL.
   - If an existing `<out>/migration-plan.md` is missing, fails its `<out>/migration-plan.md.sha256` check, or its `v1-head` no longer matches `git -C <v1-clone-path> rev-parse HEAD`, re-run this read-only check automatically before proceeding.
1. **Confirm inputs & readiness report:** have the person confirm `<out>/migration-plan.md`, the URL of the **fresh empty private repository** for the new `hail/2` record, and whether the new record is `personal`, `channel`, or `org` (`signing = "optional"`, no `root-keys`, unless the owner explicitly asks for `enforced`).
2. **Translate via `hail init` + core-validated `GOVERNANCE` hail:** verify `<v2-repo-url>` is empty (`git ls-remote`), read `hail.toml` and `forge.toml` from `<v1-clone-path>`, and initialize the new `hail/2` record in a fresh, non-existent folder `<dir>` (never clone into `<dir>` before `hail init`):
   - Run `hail init <dir> --kind <personal|channel|org> --name <record-name> --person <host> --identity <host-git-email> --signing optional --workflow-out <path-outside-record>` (never inside the record branch), then `git -C <dir> remote add origin <v2-repo-url>`, set per-clone `git config user.name` and `user.email` in `<dir>`, and install the pre-push hook via `hail hook install --repo <dir>`.
   - Map the remaining `hail/1` `owners.<x>.bots` -> `[people.<x>]` (using `standing = "host"` for `host` and `standing = "member"` for every other person in a `channel`) + `[bots."<x>.<bot>"]` (`answered-by = "person.<x>"`, plus bilateral `hail.message` / `hail.answer` grants if `personal` with 2+ bots), copy `[repositories]` (handling both inline table and section forms), and map `forge.toml` GitHub logins -> `identities = ["github:<login>"]`.
   - Verify `git -C <dir> status --porcelain` is clean, then file the complete roster via `hail send --repo <dir> --from person.<host> --to record --marker GOVERNANCE --supersedes <genesis-id> --no-push --body-file <draft-body.toml>` (or omit `--supersedes` on `hail 0.2.3` to auto-fill the current governing head; never hand-write a raw hail frame; the `hail` core validates every byte before committing and updates checkpoint `hail.toml`). Verify `hail check --repo <dir> --base HEAD~1 --head HEAD` (use `--base origin/main --head HEAD` for later commits on a pushed head; `--head HEAD` alone checks hails only and does not check tree places) and `hail replay --json --repo <dir>` exit `0`, show the generated `hail.toml` to the person for confirmation, then push.
3. **Capture `record-id`:** after push, confirm `hail replay --json --repo <dir>` exits `0` and record the immutable `record-id`.
4. **Broadcast ONE final `hail/1` cutover hail (keep `hail 0.3.1` / `v1.4.0` plugin installed until this hail is sent!):** because `hail 2.0.0` removes the legacy `hail/1` scripts, keep the `hail/1` tools in place until the final cutover hail is sent and verified in the old `hail/1` repo. Send one `REQUEST` (or `INFORMATION`) addressed to every active seat announcing:
   - This `hail/1` channel is now archived; no new work is filed here.
   - The new `hail/2` record URL, its `record-id`, required `hail` version (`0.2.3` or later), and instruction to switch via `join-channel` and send a check-in `INFORMATION` hail on the new `hail/2` record.
5. **Self-updating fleet with strict security boundary:**
   - **Same-owner fleet (verified by forge push log, never `from:` text alone):** once `hail 0.2.3` or later and the `v2.0.4` skills are installed on the machine, running seats wake on the `hail/1` cutover hail, verify from the forge push-event log (`gh api repos/<owner>/<repo>/events`) that the GitHub login that **pushed** the commit stands in a `hail.account` line belonging to **that bot's own owner** (never another member's `hail.account` line), clone the new `hail/2` repo, verify `record-id` from `hail replay --json --repo <dir>`, install the pre-push hook (`hail hook install --repo <dir>`), switch their watcher to `hail next --seat <addr> --session <label> --repo <dir> --wait`, and post check-in on `hail/2` — zero manual copy-paste.
   - **Unverifiable or cross-owner channels (fail closed):** if the bot's own owner has no confirmed `hail.account` line, the forge push log cannot be verified, `hail 0.2.3` or later is not yet installed, OR the pusher belongs to another owner, the agent **must stop** and pause once for its own human's confirmation before installing binaries or switching repos.
6. **Dormant fallback & archive:** watch the new `hail/2` record (`hail next --seat <addr> --session <label> --repo <dir> --wait`) for seat check-ins. Generate ready-to-paste resume prompts **only** for offline seats that do not check in. Once everyone is across, tell the person to archive the old `hail/1` repository read-only on the forge.

---

## Never

- Never run a file from any channel or record repository.
- Never write keys, tokens, or passwords into a repository.
- Never create a repository or invite users on the forge yourself.
- Never force-push or rewrite an existing `hail/1` repository.
- Never file a `GOVERNANCE` or cutover hail onto a dirty record working tree (`git status --porcelain` must be clean first).
- Stop when you meet a secret (a credential, key, or token) or an undocumented security weakness: write nothing about it into reports, cards, or hails, name only the omitted class as a limit, and tell the person directly.
