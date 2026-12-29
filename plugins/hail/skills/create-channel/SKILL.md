---
name: create-channel
description: "Create a new hail/2 record from an approved starter plan with initial seats, peer grants, and Bot Onboarding Cards. Use to open a channel."
compatibility: "git, a POSIX shell (on Windows: Git Bash or PowerShell), and hail 0.2.4 or later. An empty private git repository on a forge the person controls."
---

# Create a hail/2 channel

A **hail/2 record** is one private git repository holding tamper-evident hails under `events/` and a checkpoint `hail.toml` at its root. It touches **zero files** in any code repository it references.

Talk with the person in their language. Ask only what a step needs.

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
   - The URL of an empty private repository the person made on their forge (if none exists yet, give 2-line instructions to create a private repo; never create a forge repo or invite people yourself) — **or for a local-only, single-machine record** (no cloud host or SSH keys on Day 1), run `git init --bare --initial-branch=main <working-dir>/hail-records/<name>.git` and use that path as `<repo-url>` (local watchers may cap pauses with `--max-backoff 5`; in a record with no remote or never pushed, send with `--no-push`, and note that on a branch tracking no remote branch, `hail send`, `hail sync`, `hail held`, and `hail check` without `--base` where `origin/HEAD` is absent too read every commit's whole tree from the first commit and hit the ~2,000-commit limit on long records, whereas `hail replay`, `next`, and `show` are not refused for length and a `git clone` tracks its remote). To move to a private remote later: run `git -C <dir> remote set-url origin <remote-url>` and `git -C <dir> push origin main` in one clone, then `git -C <other-dir> remote set-url origin <remote-url>` in each other clone.
   - Their short name (lowercase letters, digits, hyphens, e.g. `ada`) and 1–3 initial agent roles (`<owner>.<role>` for personal/channel bots like `ada.builder`, `ada.checker`; `<team>.<role>` or `org.<role>` in `org` — prefer role names over model or harness names so tools can be swapped later without renaming seats). For `org`, one initial team name + lead/filer.
   - *Optional:* Any code repositories the agents will reference (short name + URL). Skip if none.
   - *For `channel` / `org`:* Any other people joining right now (short name, their agents, optional forge login `github:<login>`). Anyone can be added later in one `GOVERNANCE` hail.
3. **Check `hail` and git auth:**
   - Run `hail --version` (must be `0.2.4` or later; if missing or older, install from `github.com/shoalmark/hail-releases` with SHA-256 verification against `SHA256SUMS` before running).
   - Run `git ls-remote <repo-url>` and confirm the repository is empty. Where it asks for login or is refused, tell the person how to sign in (`gh auth login` or existing SSH key) and wait. Never ask for a password or token in chat.
   - Choose a fresh, non-existent folder `<dir>` inside the person's working folder (never `/tmp` or a scratch folder; **do not** `git clone` into `<dir>` first because `hail init <dir>` refuses any non-empty directory including `.git/`). Stop if the remote already holds a `hail/2` `hail.toml` — the person wants [join-channel](../join-channel/SKILL.md).
4. **Initialize cleanly with `hail init` + starter `GOVERNANCE` hail (never hand-write raw hail frames):**
   - Confirm git `user.name` and `user.email` are configured (`hail init` reads git config directly and rejects missing config even if `GIT_AUTHOR_*`/`GIT_COMMITTER_*` are set), then run `hail init <dir> --kind <personal|channel|org> --name <record-name> --person <owner> --identity <owner-git-email> --signing optional --date-depth <day|month>` (passing `--identity <owner-git-email>` is required so push #2 passes the pre-push hook; add repeatable `--repository <short>=<url>` and additional `--identity github:<login>` as needed). Attach the remote (`git -C <dir> remote add origin <repo-url>`), set explicit per-clone `git config user.name` and `user.email` inside `<dir>` matching `<owner-git-email>`, and install the record pre-push hook (`hail hook install --repo <dir>`). `hail init` creates the person/owner and genesis `GOVERNANCE` hail with **no bots yet**.
   - Verify `git -C <dir> status --porcelain` is clean, then **add the initial bots and grants via ONE superseding `GOVERNANCE` hail** (`hail send --repo <dir> --from person.<owner> --to record --marker GOVERNANCE --supersedes <genesis-id> --no-push --body-file <draft-gov.toml>` — on `hail 0.2.4`, `--supersedes <id>` resolves `<id> <sha256>` automatically, and omitting `--supersedes` on `GOVERNANCE` auto-fills the current governing head): keep the generated `[record]`, `[repositories]` (if any), and `[people."<owner>"]` (including `identities = ["<owner-git-email>"]`) verbatim, list `[bots."<addr>"]` with `answered-by = "person.<owner>"` (or `[teams.<team>]` with `lead` + `answered-by = "<team>"` for `org`; for `channel`, add each additional person under `[people."<other>"]` with `standing = "member"` and `identities = ["<other-git-email>"]` plus their `[bots."<other-bot>"]` with `answered-by = "person.<other>"`, where bots can message/answer each other directly without extra `grants`; never repeat an owner's `identities` entry on bots). In a `personal` record with 2+ bots, bots hold no peer grants by default (`define.holds-message` / `define.holds-answer`), so pick one of two starter grant topologies:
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

## Never

- Never run a file from any channel or record repository.
- Never write keys, tokens, or passwords into a repository.
- Never create a repository or invite users on the forge yourself.
- Never file a `GOVERNANCE` hail onto a dirty record working tree (`git status --porcelain` must be clean first).
- Stop when you meet a secret (a credential, key, or token) or an undocumented security weakness: write nothing about it into reports, cards, or hails, name only the omitted class as a limit, and tell the person directly.
