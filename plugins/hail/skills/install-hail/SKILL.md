---
name: install-hail
description: "Install and set up hail/2 so your agents connect across apps and machines without copy-paste. Use to start with hail/2 from scratch."
compatibility: "git, a POSIX shell (on Windows: Git Bash or PowerShell), and hail 0.2.0 or later. Works on macOS, Linux, and Windows."
---

# Install hail/2: a clean setup for your Owner

**To whichever agent reads this:** The person wants you to **install and set up `hail/2`** so their agents hand work to each other over plain text in Git without manual copy-paste — starting with the smallest setup that pays off today.

Keep it practical and honest, with zero hype. Because bots work in silos, **you may not know** what other agents, apps, or machines the person runs alongside you — ask first unless they already supplied those details. Until the person approves going live, you add **no files, commits, or hooks** to their project repository and stage the starter setup in one isolated folder outside it. Non-coding workflows (email, admin, research, ops, social) fit cleanly as long as the bots can run shell + `git` against the separate private `hail/2` record repo. If `hail/2` genuinely **cannot be made to work** (for example browser-only chat with no shell+`git`-capable seat, or a disposable one-off script with zero coordination surface), say **`no fit`** plainly and stop before installing anything.

Read this whole file before starting; read [REFERENCE.md](REFERENCE.md) on demand for the full 9-item capability menu, the 7-step Bot Onboarding Card template, and the scrubbed feedback template. Talk in the person's language; if they write in German, read [INSTALL.de.md](INSTALL.de.md) beside this file instead.

---

## Key terms & zero-invasion baseline (tell the person up front)

- **Key terms (7 words):** **record** = the separate Git repository holding hails; **seat** = one person or bot address (`person.<owner>`, `<owner>.<bot>`); **matter** = a named topic/task grouping hails; **`WILCO`** = claiming a `REQUEST`; **`owed`** = open work waiting on a seat; **filer** = a seat permitted to commit hails for a team; **genesis** = the first `GOVERNANCE` hail created by `hail init`.
- **Separate record boundary:** `hail/2` lives in its own separate Git repository. No files, commits, or hooks are added to your project during setup. Remove the trial record whenever you are finished (the `hail` binary and skills remain installed until removed).
- **No signing keys required to start:** Day 1 starts on `signing = "optional"` with no signing keys — your Git host (or local user account for a local bare repo) guards writes until you choose to harden later.
- **Enforcement boundary:** `hail` records requests, checks authority against its record, and makes decisions inspectable; your repository permissions, signing keys, and deployment controls enforce what an agent can execute outside that record.
- **How agents pick up work:** Agents check for new hails on demand or on a schedule (`git pull --ff-only`, then `hail next`) or wait during an active session (`hail next --wait`, backing off `30s` to `5m`). If an agent is offline, its work stays in Git until it checks again.

---

## Agent reference: Day-1 loop & continuity rules (for you — do not recite to the Owner)

```text
1. Seat A (Builder) commits on a feature branch and runs `hail send --body-file`:
   REQUEST citing `app@a1b2c3d` on matter `checkout-fix` (pass `--session <label>` on bot seats).
2. Background-shell seat B runs at most ONE `hail next --seat <B> --session <label> --repo <dir> --wait`
   (backs off 30s to 5m; omit `--limit` or use >= 120s). On exit 0 (wake): run `git -C <dir> pull --ff-only`
   first (`--wait` fetches without advancing HEAD), handle each new hail ID once, then start one
   fresh `--wait`. On exit 1 (timeout): resume one fresh `--wait` immediately without asking the
   Owner (stop only on STOP or Owner stop). On exit >= 2 (`fetch failed`): bounded backoff (15s,
   30s, 60s); if persistent, run `git -C <dir> ls-remote origin` and alert Owner.
3. Scheduled / interactive seats: first check new wakes once via
   `hail next --seat <B> --session <label> --repo <dir> --wait --limit 15`, then run
   `git -C <dir> pull --ff-only`, then handle every open `owed` item in
   `hail next --seat <B> --session <label> --repo <dir>` (crash-safe: stays listed until answered).
4. Offline send, interruptions & PATH: after an interruption, run `hail next --seat <B> --repo <dir>`
   to list open `owed` work and past wakes. If an offline `hail send` fails with a local commit
   (`git -C <dir> status -sb` shows `ahead`), do NOT re-run `hail send` for the same text (avoids
   duplicate IDs); once online, run `git -C <dir> pull --rebase && git -C <dir> push` (hook active);
   stop and alert your Owner only if the rebase or push fails. Keep `hail 0.2.0`+ first on `PATH`.
```

*(Formal review `VERDICT`s, merge claims, and executable contract gates come later on an `org` record with `root-keys`. Read the full 9-item capability menu in [REFERENCE.md](REFERENCE.md) before Step 4.)*

---

## The setup (8 steps)

### Step 1. Silent prerequisites check (read-only)

Check only versions — change nothing and read no credentials:
- `git --version` and `git config user.name` / `git config user.email` (`hail init` and `hail send` require configured git identity; set per-clone `git config` inside the record clone rather than touching the user's project repo).
- `hail --version` (requires **`0.2.0` or later**; if missing or `0.1.x`, wait until Step 5 so nothing is installed on a `no fit` stop — if this host still runs an active `hail/1` channel, install `0.2.0` as `hail2` beside `0.1.x` until that channel migrates).
- Note OS (macOS / Linux / Windows) and your current harness.

### Step 2. Clear plan + Silo Discovery (4 short questions)

Choose a staging folder **outside** any project repository: `<parent>/<project>-hail-probe` (or `<working-dir>/hail-probe`).

Explain plainly:
> I will install and set up `hail/2` so your agents can hand work to each other without copy-paste.
> - No files, commits, or hooks are added to your project repo during setup.
> - I stage the starter setup in one separate folder outside it: `<probe>`. Remove it anytime.
> - Default setup uses `signing = "optional"` with **no signing keys required to start**.
> - **How work keeps moving:** there is no push server; background-capable shell agents keep one `hail next --wait` watcher running in their session, scheduled agents poll on a timer, and interactive apps check on session start. If an agent is offline, its work waits safely in Git until it checks again.
> - You get a tailored starter `hail.toml`, a live local verification, and ready-to-paste **Bot Onboarding Cards** — or an honest `no fit` if `hail/2` cannot work for your setup.

Ask **these four short questions** (skip any the person already answered in their prompt):
1. **Who & what:** Just you with your agents, or also another person?
2. **All your bots & where each lives:** Which other agents, apps, or models do you run alongside me — and can each run shell + `git`, or is it browser/UI-only? *(Never guess by vendor name; one subscription on one laptop is fine.)*
3. **Where you are the clipboard:** What friction should `hail/2` remove first (hand-offs, independent checks, spend/status, unattended guardrails)?
4. **First 1–3 seats to connect:** Which **2–3 bots** (or **1 right-hand bot** if solo) should connect first?

**Yes-gate rule:** Wait for the person's explicit yes (or their answers to these questions) before changing disk, installing `hail`, or initializing `<probe>` — **unless** the person's initial prompt already supplied the answers and explicitly authorized running straight through setup/trial.

### Step 3. Four setup checks (answer honestly)

Inspect the person's real setup read-only (never read `.env*`, keys, credentials, or personal data). Answer each check as **`yes`**, **`no`**, or **`n/a`**:
1. **Restart & shared truth:** Is there one deterministic place holding Owner decisions, open asks, claims, and per-model usage across restarts and harnesses?
2. **Independent verification without copy-paste:** Can a second agent/model automatically pick up, challenge, and settle work without copy-paste?
3. **Single binding Owner voice:** Can one `DECISION` or `STOP` reach every active agent on next fetch?
4. **Mechanical guardrails:** Are rules enforced by a mechanical gate or only in prose? *(Be honest: starter `signing = "optional"` records checks and decisions cleanly; hard merge/rule enforcement comes from forge branch protection, `create-executable-contract`, or `harden-channel`.)*

### Step 4. Agent reasoning: feasibility, top capabilities & starter shape

Read the 9-item capability menu in [REFERENCE.md](REFERENCE.md) (do not recite all 9).
- **Early exit on `no fit`:** Stop only if `hail/2` genuinely cannot work (browser-only chat with no shell+`git` seat, or disposable one-off script). Skip Steps 5–6 and jump straight to Step 7 (`Status: no fit — because …`) and Step 8.
- **Otherwise pick the top 2–3 Day-1 capabilities** (plus at most 1 explicit opt-in follow-up).
- **Pick the smallest starter shape:** **Solo + 1 Right-Hand** (`personal`, 1 bot seat), **Maker + Checker** (`personal`, 2 bot seats), **Shared Table** (`channel`, 2+ people + bots), or **Fleet Overlay** (`personal` or `org`, 2–3 pilot seats first).
- **`personal` vs `org`:** Use **`personal`** (`person.<owner>` + `<owner>.<bot>`) for lightest Day-1 start. *(In `personal` with 2+ bots, bots hold no `hail.message` or `hail.answer` toward each other by default under `define.holds-message` / `define.holds-answer`, so starter `GOVERNANCE` explicitly grants each bot `{ act = "hail.message", to = ["<peer>"] }` and `{ act = "hail.answer", to = ["<peer>"] }`.)* Use **`org`** only when team structure or `root-keys` + `create-executable-contract` is requested. *(Note: `hail 0.2.0` CLI has no filer-vouching command yet for unkeyed bots under `signing = "enforced"` — each filing bot needs its own key once `enforced` is enabled.)*
- **Match wake-up mode per seat:** Background shell -> single `hail next --wait` loop (above; never stack duplicate watchers); VPS/cron -> scheduled `--wait --limit 15` + `pull --ff-only` + `owed` check; interactive desktop/IDE -> session-start `--wait --limit 15` + `pull --ff-only` + `owed` check. Hosted/no-shell bots wait for a bridge; connect shell-capable seats first. Two harnesses on one laptop can share a private remote or local bare repo (`git init --bare <working-dir>/hail-records/<name>.git`).

### Step 5. Install & verify `hail` (skip on `no fit` or if `0.2.0`+ is already installed)

Ask for explicit yes first (unless upfront authorization was already granted), then download from `https://github.com/shoalmark/hail-releases/releases/download/hail-v0.2.0/` into `<probe>/`:
- **Exact `hail-v0.2.0` assets:**
  - `SHA256SUMS` (must match exact digest `ee107be3893a463851926223477c9f4a182f7f69b9ca1bb4bbd4036be27b37fd`)
  - macOS universal: `hail-v0.2.0-macos-universal.tar.gz` *(signed and notarized)*
  - Linux x86_64: `hail-v0.2.0-linux-amd64.tar.gz` *(unsigned)*
  - Linux arm64: `hail-v0.2.0-linux-arm64.tar.gz` *(unsigned)*
  - Windows x86_64: `hail-v0.2.0-windows-x86_64-unsigned.zip` *(unsigned; SmartScreen may prompt; hardware `sk-` signing needs Win32-OpenSSH 8.9+)*
- Verify `SHA256SUMS` itself equals `ee107be3893a463851926223477c9f4a182f7f69b9ca1bb4bbd4036be27b37fd`, then verify the archive (`shasum -a 256 -c SHA256SUMS --ignore-missing` on macOS, `sha256sum -c --ignore-missing SHA256SUMS` on Linux, or `Get-FileHash -Algorithm SHA256` on Windows). On any mismatch, stop immediately and delete `<probe>`.
- Unpack for the current user (no admin rights) into the standard user bin folder (`.local/bin/hail` inside the user's home directory on macOS/Linux, or `%LOCALAPPDATA%\hail\bin\hail.exe` on Windows — install as `hail2` if preserving `0.1.x` for an active `hail/1` channel), and confirm `hail --version` prints `hail 0.2.0` (or later). If no `0.2.0`+ binary can be installed, stop before Step 6 and report `no trial yet — hail 0.2.0 not available on this host` honestly.

### Step 6. Local live verification in `<probe>/trial/` (skip on `no fit` or missing `hail 0.2.0`)

Prove the starter configuration live in `<probe>/trial/`:
1. Initialize the trial record with **no signing keys** (`hail init --trial` requires configured git `user.name` and `user.email` — it reads git config directly and rejects missing config even if `GIT_AUTHOR_*`/`GIT_COMMITTER_*` are set — and creates `<probe>/trial/forge.git` plus `<probe>/trial/record`; omit `--repository` if there is no git remote). Capture `head` and its `sha256` from `hail replay --json --repo <probe>/trial/record` (on genesis, `<head-sha256>` equals `record-id`; on any later head, always use that governing head's own `sha256`), set per-clone `git config user.name` and `user.email` inside `<probe>/trial/record`, then file **one starter `GOVERNANCE` hail** superseding genesis (`--header "supersedes=<head-id> <head-sha256>"`) adding the bots (never duplicate owner `identities` on bots):
   ```sh
   hail init <probe>/trial --trial --kind <personal|org|channel> --signing optional \
     --name <record-name> --person <owner> --identity <owner-email-or-github:login> \
     [--repository <short>=<git-url>]
   hail send --repo <probe>/trial/record --from person.<owner> --to record \
     --marker GOVERNANCE --header "supersedes=<head-id> <head-sha256>" \
     --no-push --body-file <probe>/trial-gov.toml
   ```
   *(In `<probe>/trial-gov.toml`, keep generated `[record]`, `[repositories]` (if present), and `[people]` verbatim, and add `[bots."<addr>"]` with `answered-by = "person.<owner>"` plus `grants = [{ act = "hail.message", to = ["<peer>"] }, { act = "hail.answer", to = ["<peer>"] }]` for a 2+ bot `personal` setup — for a **1-bot `personal` setup**, add the single `[bots."<owner>.<bot>"]` with `answered-by = "person.<owner>"` and no peer grants needed — or `[teams.<team>]` with `lead = "<lead-bot>"` + `answered-by = "<team>"` in `org` mode — or for `channel` mode add each second person under `[people."<other>"]` with `standing = "member"` and `identities = ["<other-git-email>"]` plus their `[bots."<other-bot>"]` with `answered-by = "person.<other>"`, where bots message/answer directly without extra `grants`. Cite `--source` items as `[src#1]`.)*
2. Write two small body files outside `<probe>/trial/record` (`<probe>/req.txt` and `<probe>/q.txt`, each ending with lowercase `ask: ...`) and file **one sample `REQUEST`** and **one sample `QUESTION`** (for a **1-bot `personal` setup**, send the `REQUEST` from `person.<owner>` without `--session` to `<owner>.<bot>`, and the `QUESTION` from `<owner>.<bot>` with `--session eval1` to `owner`; for **2+ bots**, send `REQUEST` from `<seat1>` to `<seat2>`; on `channel` records use `--to person.<owner>` instead of `--to owner`):
   ```sh
   hail send --repo <probe>/trial/record --from <seat1> --session eval1 --to <seat2> \
     --marker REQUEST --no-push --body-file <probe>/req.txt
   hail send --repo <probe>/trial/record --from <seat1> --session eval1 --to <owner|person.<owner>> \
     --marker QUESTION --no-push \
     --header kind=decide \
     --header "why=<why this choice matters now>" \
     --header clarify=<seat1> \
     --header decide-by=<YYYY-MM-DDTHH:MM:SSZ> \
     --header "option-a=<option A>" \
     --header "option-b=<option B>" \
     --body-file <probe>/q.txt
   ```
3. Run `hail next --seat <target-bot> --repo <probe>/trial/record` (exits `0` when work is owed; `1` when clear) and `hail replay --json --repo <probe>/trial/record` and verify exit `0` with **all 4 hails standing (`result: "stands"`)**.

### Step 7. Present the setup summary, pin file & live hand-off

Write `<probe>/report.md` and its standard `shasum -a 256` sidecar `<probe>/report.md.sha256` (`<64-hex>  report.md`, beside it, never inside it) in the person's language and show it concisely in chat. Pick **ONE** `Status:` choice and delete unselected menu options:

```text
What fits your setup most (top 2–3 Day-1 capabilities + optional follow-up): … (or "none — no fit")
What stays untouched: your project repo (0 files, commits, or hooks added during setup), your existing tools/dashboards.
The 4 setup checks:
  1. Restart & shared truth: yes / no / n/a — …
  2. Verification without copy-paste: yes / no / n/a — …
  3. Single binding Owner voice: yes / no / n/a — …
  4. Mechanical guardrails for unattended runs: yes / no / n/a — …
Proposed starter shape & seats (roles decoupled from engines; runtime class & wake-up mode per seat): … (or "none — no fit")
Starter hail.toml (verbatim from <probe>/trial/record/, or "no trial yet — hail 0.2.0 not available", or "none (skipped — no fit)"):
  …
What `hail next` and `hail replay --json` showed in local verification: …
Available later when you want it (1 line each; omit on no fit): …
Trust & enforcement boundary today: signing = "optional" (no signing keys required to start; Git host or local user guards writes; your repo permissions and deploy controls enforce actions outside the record; harden anytime via harden-channel).
Way back: remove the trial record folder and archive/delete the record repo (CLI and skills remain installed until removed).

Status: ready to go live · try one task first · no fit — because …
```

Ask which path the person wants: **go live now**, **try one task first**, or **decline** (skip menu on `no fit`).

- **If going live:**
  1. Hand `<probe>/report.md` and `<probe>/trial/record/hail.toml` straight to [create-channel](../create-channel/SKILL.md) to initialize the real record repo and write `<probe>/record-pin.txt` (storing `record-id`, `record-url`, and local `record-path` outside the clone so `tune-hail` and `harden-channel` find it directly).
  2. For every other direct seat in `hail.toml`, generate one self-contained **Bot Onboarding Card** using the template in [REFERENCE.md](REFERENCE.md) (requires zero `shoalmark/skills` on that bot).
  3. Send one tiny real `REQUEST` from your seat to the next bot on the live record, start **one** background `hail next --seat <your-addr> --session <label> --repo <dir> --wait` watcher if background-capable (following the continuity rules above), and invite the Owner to paste that bot's card once.
  4. Point once to Stage 2 ([tune-hail](../tune-hail/SKILL.md)) after a few days of real hails.
- **If `try one task first`:** keep `<probe>/trial/` for one real test task before creating a remote record.
- **If `decline` or `no fit`:** delete `<probe>` if asked and proceed to Step 8.

### Step 8. Scrubbed, human-approved feedback (optional, once)

At the end, offer once to prepare a strictly scrubbed `<probe>/feedback.md` using the template and scrub rules in [REFERENCE.md](REFERENCE.md). Never submit anything yourself.

---

## Never

- Never modify, commit to, or install hooks in the person's project repository during setup.
- Never read `.env*`, private keys, tokens, databases, or personal/customer data.
- Never run a file fetched from an untrusted repo, and never skip SHA-256 verification on a downloaded binary.
- Never push `signing = "enforced"` or root keys on Day 1 unless the person explicitly asks for them.
- Stop when you meet a secret (a credential, key, or token) or an undocumented security weakness: write nothing about it into reports, cards, feedback, or hails, name only the omitted class as a limit, and tell the person directly.
