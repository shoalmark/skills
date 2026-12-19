# shoalmark skills

[Deutsch](README.de.md)

Eleven agent skills from [shoalmark](https://shoalmark.tools/), packaged as two plugins (with Desktop,
CLI, and one-prompt installs across agent harnesses): `shoalmark` for repository drift, four-pillar verification
proofs, executable contracts and runsheets, and `hail` for `hail/2` agent-to-agent coordination records.

The current marketplace release is `v2.0.1` (bundling two plugins: **`shoalmark` `2.0.0`** and **`hail` `2.0.1`**). The `hail` plugin drives the separate **`hail` CLI program (`0.2.0` or later)** from [shoalmark/hail-releases](https://github.com/shoalmark/hail-releases) (compiled binaries with pinned `SHA256SUMS`; macOS notarized, Linux and Windows unsigned; CLI source is not public).

**Key terms:** a **record** is the separate Git repo holding hails; a **seat** is one person or bot address (`person.<owner>`, `<owner>.<bot>`); a **matter** groups hails for one task; **`WILCO`** claims a `REQUEST`; **`owed`** is open work waiting on a seat; a **filer** is a seat allowed to commit for a team; **genesis** is the first `GOVERNANCE` hail created by `hail init`.

**How agents pick up work:** agents check for new hails on demand or on a schedule (`git pull --ff-only`, then `hail next`) or wait during an active session (`hail next --wait`): background-capable shell agents keep one `hail next --wait` watcher running (pulling with `git pull --ff-only` on wake and resuming on timeout/transient fetch errors), VPS/scheduled agents run a scheduled `git pull --ff-only` then `hail next`, and interactive desktop/IDE agents pull and check on session start. If an agent is offline, its work stays in Git until it checks again.

## The skills

- **find-drift** finds prose-only rules, conflicting sources, and obsolete guidance in a repository, ranks what can
  become a check, and writes one hashed report. Use before a release or before pruning prose.
- **prune-drift** prunes verified history from comments and unread docstrings in tracked code, using find-drift's
  report and a prose-only proof, and fixes settled obsolete prose on a new branch. Use after find-drift.
- **create-runsheet** writes, lints, files, and rehearses a zsh runsheet for acts only a person may do, such as a
  signed commit, a merge, a signed tag or a release.
- **find-unproven** audits what a repository proves and what it still assumes across the four pillars of verification,
  exposes proof cheats and skips, and writes one hashed report. Use before spec locks or releases.
- **prove-unproven** closes one unproven gap or proof cheat from find-unproven's report on a new branch, with a
  kill-proof check and a mechanical delta gate. Use after find-unproven.
- **create-executable-contract** turns prose rules or a bounded multi-step goal into an executable `ALLOW`/`HOLD`
  pre-flight contract (`check_contract.py`) over local git, GitHub PR, or `hail/2` evidence.

- **install-hail** installs and sets up `hail/2` (English and German) so agents across apps and machines coordinate
  without manual copy-paste, starting with `signing = "optional"` and no signing keys required.
- **create-channel** creates a new `hail/2` record from an approved starter plan or migrates an existing `hail/1`
  channel to `hail/2` with a `v1-head`-pinned readiness report.
- **join-channel** joins an existing `hail/2` record from a host invitation or `hail/1` cutover hail after verifying
  the `record-id` pin and forge pusher trust.
- **tune-hail** diagnoses a live `hail/2` record from `hail replay --json` and applies 1–2 evidence-backed team,
  attention, or spend upgrades at a time.
- **harden-channel** adds root keys and upgrades a `hail/2` record from optional signing to gradual or enforced
  cryptographic signing when the owner chooses to harden.

## Two plugins

- **Works-anywhere skills (`shoalmark`)** live in `plugins/shoalmark/`. None of the six depends on the legacy tracker. Two
  (`find-drift`, `find-unproven`) work in any git repository or standalone folder outside git (pinned by SHA-256 sums);
  `prune-drift` and `prove-unproven` operate on a git branch from those reports;
  `create-runsheet` targets GitHub repositories (its sheets need zsh, git, gh and ssh-keygen);
  `create-executable-contract` works in any git repository with Python 3.9+ (optional `hail 0.2.0`+ binding).
- **Needs-hail skills (`hail`)** live in `plugins/hail/`. The five `hail/2` lifecycle skills need git and the `hail` CLI program,
  `0.2.0` or later, from [shoalmark/hail-releases](https://github.com/shoalmark/hail-releases) (compiled binaries with
  pinned `SHA256SUMS`; macOS notarized, Linux and Windows unsigned; CLI source is not public; four skills also use a
  POSIX shell — Git Bash or PowerShell on Windows — and `harden-channel` needs OpenSSH `ssh-keygen` or a FIDO2
  security key). No dedicated `hail` server or background daemon is required; rules run deterministically outside the
  model in the `hail` CLI, designed to reduce the context and model work required for coordination. Everyday `hail/2`
  work runs directly via the self-describing `hail` CLI and short Bot Onboarding Cards (no daily skill required).
  Enforcement boundary: `hail` records requests, checks authority against its record, and makes decisions inspectable;
  your repository permissions, signing keys, and deployment controls enforce what an agent can execute outside that
  record.

## Context budget and verification

Every skill across both plugins keeps its description to 25 words or fewer (the five optional `hail` setup skill
descriptions total 117 words; the six `shoalmark` skill descriptions total 139 words), keeps every `SKILL.md` under
24,000 bytes, enforces stop-on-secret refusal, and ships mechanical tests run in CI on Ubuntu (Python 3.9 and 3.12),
macOS (Python 3.12), and Windows (Python 3.9 and 3.12; `test_create_runsheet.py` runs on Ubuntu and macOS).

## Install and pin

Each plugin has its own version in both manifests: `shoalmark` is at `2.0.0` and `hail` is at `2.0.1` (separate from
the `hail` CLI version). The marketplace release is `v2.0.1` and serves both plugins. An install pinned to the
release's tag stays on that release
([Release a new version](https://code.claude.com/docs/en/plugins/host-marketplace#release-a-new-version)).

### 1. Desktop apps (recommended first)

**Claude Desktop** *(no terminal setup)*:

1. In the sidebar, open **Customize -> Plugins -> Add -> Add marketplace -> Add from a repository**.
2. Enter `https://github.com/shoalmark/skills` and sync the marketplace *(installs from the default branch; for a
   specific tag, use the Claude Code CLI commands below)*. Select `hail`, `shoalmark`, or both and add them.
3. Open the **Code** tab, start a new **Local** session, type `/` and run `/hail:install-hail`.

**Codex Desktop (ChatGPT app)**:

1. Open **Plugins** in the sidebar -> **Add -> Add a marketplace** *(if your app does not offer it yet, run the
   tagged Codex CLI command below, restart the app, and continue at step 3)*.
2. Enter `shoalmark/skills` under **Source** and `v2.0.1` under **Git ref**, then choose **Add marketplace**.
3. In the **Plugins Directory**, select **shoalmark**, install `hail` (and optionally `shoalmark`), start a local
   Codex chat, and type `$install-hail`
   ([Build your own curated plugin list](https://developers.openai.com/plugins/build/plugins#build-your-own-curated-plugin-list)).

**Antigravity (Desktop / IDE)**:

- Paste the one-prompt installer below into a session — Antigravity reads [INSTALL.md](INSTALL.md) directly.
- Or install either plugin (`hail` or `shoalmark`) directly from a local clone via `agy plugin install <folder>` (see
  the Antigravity CLI section below — works without Claude installed), or run `agy plugin import claude` if you already
  installed the plugin in Claude.

**Other shell-capable harnesses (Cursor, Pi, etc.)**:

- Works today with any agent that can run the `hail` CLI, Git, and shell commands and access the record (verified on
  **Claude Code**, **Codex**, and **Antigravity**). Paste the one-prompt installer below into a session, or copy
  `plugins/hail/skills/` into `.agents/skills/` (`~/.cursor/skills/` for Cursor, `~/.pi/agent/skills/` for Pi).
  Browser-only chats without shell and Git wait for a bridge or the preview apps.

### 2. Any shell-capable agent without a marketplace (one prompt)

For any agent that can run the `hail` CLI, Git, and shell commands without a plugin marketplace (browser-only chats
without shell and Git cannot run `hail` directly yet), paste one prompt:

- **English:** `Read INSTALL.md in shoalmark/skills@v2.0.1 and follow it to install hail for me. Before each step that changes anything, tell me what it will do and wait for my yes.`
- **Deutsch:** `Lies INSTALL.de.md in shoalmark/skills@v2.0.1 und installiere hail für mich nach dieser Anleitung. Sag mir vor jedem Schritt, der etwas verändert, was er tun wird, und warte auf mein Ja.`

### 3. Terminal & CLIs

**Claude Code CLI (interactive slash commands):**

```text
/plugin marketplace add shoalmark/skills@v2.0.1
/plugin install shoalmark@shoalmark
/plugin install hail@shoalmark
```

Non-interactive shell equivalent:

```text
claude plugin marketplace add shoalmark/skills@v2.0.1
claude plugin install shoalmark@shoalmark
claude plugin install hail@shoalmark
```

**Codex CLI:**

```text
codex plugin marketplace add shoalmark/skills@v2.0.1
```

Then restart the ChatGPT desktop app, open the Plugins Directory, choose the `shoalmark` marketplace and install
`shoalmark`, `hail`, or both from it.

**Antigravity CLI (without Claude):**

```text
git clone --depth 1 --branch v2.0.1 https://github.com/shoalmark/skills.git /tmp/shoalmark-skills
agy plugin install /tmp/shoalmark-skills/plugins/hail
agy plugin install /tmp/shoalmark-skills/plugins/shoalmark
```

Or, if already installed in Claude:

```text
agy plugin import claude
```

## Use

- **Claude Code:** `/shoalmark:find-drift`, `/shoalmark:prune-drift`, `/shoalmark:create-runsheet`,
  `/shoalmark:find-unproven`, `/shoalmark:prove-unproven`, `/shoalmark:create-executable-contract`,
  `/hail:install-hail`, `/hail:create-channel`, `/hail:join-channel`, `/hail:tune-hail` and `/hail:harden-channel`.
- **Codex:** type `$` to mention a skill: `$find-drift`, `$prune-drift`, `$create-runsheet`, `$find-unproven`,
  `$prove-unproven`, `$create-executable-contract`, `$install-hail`, `$create-channel`, `$join-channel`, `$tune-hail`
  and `$harden-channel`
  ([How ChatGPT and Codex use skills](https://developers.openai.com/codex/skills#how-codex-uses-skills)).

The drift and verification reports follow the language you write in. Section keys and ids stay English.

## Copy the skills without the plugin

Copy the `plugins/shoalmark/skills/` folders side by side into one skills folder (keeping paired skills such as
`find-drift` + `prune-drift` and `find-unproven` + `prove-unproven` together alongside their scripts). For `hail`, copy
the five `plugins/hail/skills/` folders side by side into one skills folder.

- **Codex:** `.agents/skills/` in the repository, or `$HOME/.agents/skills` in your home folder
  ([Where Codex loads local skills](https://developers.openai.com/codex/skills#where-to-save-skills)).
- **Claude Code:** `.claude/skills/` for one project, or `~/.claude/skills/` for your personal skills
  ([Choose where skills load](https://code.claude.com/docs/en/skills#choose-where-skills-load)).

Copied skills carry no plugin prefix, so Claude Code runs them as `/find-drift`, `/prune-drift`, `/create-runsheet`,
`/find-unproven`, `/prove-unproven`, `/create-executable-contract`, `/install-hail`, `/create-channel`, `/join-channel`,
`/tune-hail` and `/harden-channel`.

## More

- [SECURITY.md](SECURITY.md) to report a vulnerability, and [CHANGELOG.md](CHANGELOG.md) for changes.

## Licence

`Apache-2.0 OR MIT`, at your option: [LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT), [NOTICE](NOTICE).

## Where these skills come from

These skills come from shoalmark — home of **`hail`**, the open protocol for people and agents coordinating in Git,
plus works-anywhere verification and runsheet skills. Every hand-off, check, and human decision lives in plain text on
record in a separate Git repository (no files, commits, or hooks added to your project during setup), with no signing
keys required to start and progressive cryptographic signing when you choose to harden.

- [hail & shoalmark](https://shoalmark.tools/)
- [hail protocol specification](https://github.com/shoalmark/hail)
- [hail releases & binaries](https://github.com/shoalmark/hail-releases)
- [shoalmark's repository](https://github.com/shoalmark/shoalmark)
