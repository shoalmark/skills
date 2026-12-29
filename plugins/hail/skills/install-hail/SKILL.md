---
name: install-hail
description: "Install, set up, or update hail/2 so your agents connect across apps and machines without copy-paste. Use to start or upgrade hail/2 cleanly."
compatibility: "git, a POSIX shell (on Windows: Git Bash or PowerShell), and hail 0.2.4 or later. Works on macOS, Linux, and Windows."
---

# Install hail/2: a clean setup for your Owner

**To whichever agent reads this:** The person wants you to **install, set up, or update `hail/2`** so their agents hand work to each other over plain text in Git without manual copy-paste — starting with the smallest setup that pays off today (or cleanly upgrading an existing `hail` install).

Keep it practical and honest, with zero hype. Because bots work in silos, **you may not know** what other agents, apps, or machines the person runs alongside you — ask first unless they already supplied those details. Until the person approves going live, you add **no files, commits, or hooks** to their project repository and stage the starter setup in one isolated folder outside it. Non-coding workflows (email, admin, research, ops, social) fit cleanly as long as the bots can run shell + `git` against the separate private `hail/2` record repo. If `hail/2` genuinely **cannot be made to work** (for example browser-only chat with no shell+`git`-capable seat, or a disposable one-off script with zero coordination surface), say **`no fit`** plainly and stop before installing anything.

Read this whole file before starting; read [REFERENCE.md](REFERENCE.md) on demand for the full 9-item capability menu, the 7-step Bot Onboarding Card template, and the scrubbed feedback template. Talk in the person's language; if they write in German, read [INSTALL.de.md](INSTALL.de.md) beside this file instead.

---

## Key terms & zero-invasion baseline (tell the person up front)

- **Key terms (7 words):** **record** = the separate Git repository holding hails; **seat** = one person or bot address (`person.<owner>`, `<owner>.<bot>`); **matter** = a named topic/task grouping hails; **`WILCO`** = claiming a `REQUEST`; **`owed`** = open work waiting on a seat; **filer** = a seat permitted to commit hails for a team; **genesis** = the first `GOVERNANCE` hail created by `hail init`.
- **Separate record boundary:** `hail/2` lives in its own separate Git repository. No files, commits, or hooks are added to your project during setup. Remove the trial record whenever you are finished (the `hail` binary and skills remain installed until removed).
- **No signing keys required to start:** Day 1 starts on `signing = "optional"` with no signing keys — your Git host (or local user account for a local bare repo) guards writes until you choose to harden later.
- **Enforcement boundary:** `hail` records requests, checks authority against its record, and makes decisions inspectable; your repository permissions, signing keys, and deployment controls enforce what an agent can execute outside that record.
- **How agents pick up work:** Agents check for new hails on demand or on a schedule (`hail next` — fetches and fast-forwards a clean clone automatically) or wait during an active session (`hail next --wait`). If an agent is offline, its work stays in Git until it checks again.

---

## Agent reference: Day-1 loop & continuity rules (for you — do not recite to the Owner)

```text
1. Seat A (Builder) commits on a feature branch and runs `hail send --body-file`:
   REQUEST citing `app@a1b2c3d` on matter `checkout-fix` (pass `--session <label>` on bot seats).
2. Background-shell seat B runs `hail next --seat <B> --session <label> --repo <dir> --wait`
   (auto-fetches, fast-forwards a clean clone, keeps one cursor and one `--wait` lock per seat and
   clone — give each running session of a bot its own clone — and retries transient outages up to
   10m; add `--max-backoff <seconds>` with floor `5` local / `30` remote, max `300`). Run plain
   `hail next --seat <B> --session <label> --repo <dir>` once at session start and after any crash
   to fast-forward a clean branch after every fetch and see open `owed` work (`--again` re-shows
   the last non-empty wake batch; read-only pre-flight: `hail next --seat <B> --all --json --repo <dir>`
   reading `record-id`, `active-stops`, and `clean`, where exit `1` means nothing new). Read hails
   via `hail show <id> --repo <dir>` (`--at <rev>` for past commits; `--source <path> --at <rev>` /
   `--policy --at <rev>` with `--json`/`--digest`; for a `STOP`, `hail next` names who may withdraw
   it and `hail show <id> --seat <addr>` prints the withdrawal command). Exits: `0` act and start
   one fresh `--wait`; `1` timeout -> resume immediately without asking Owner (stop only on STOP or
   Owner stop); `2` tell Owner (`login`/`remote`/`other`); `3` try later (`network`/`timeout`);
   `4` another watcher holds this seat -> exit quietly.
3. Scheduled / VPS or interactive desktop / IDE seats: run one command
   `hail next --seat <B> --session <label> --repo <dir>` (fetches once, fast-forwards a clean
   clone after every fetch, shows each wake once and open `owed` until answered; `--again` recovers
   an interrupted batch; `--offline` reads local HEAD).
4. Sending, offline/held send & hooks: prefer `--body-file` on Windows PowerShell (leading UTF-8
   BOM dropped, CRLF -> LF; UTF-16 refused). Answer a `QUESTION` with `ANSWER`/`DECLINED` (`DONE`
   on a `QUESTION`, or answering a hail not to you, is refused unless `--again`). `--preview` runs
   guards before signing (`again (--again): pass`, `held (hail held, hail sync): pass`,
   `stop (--past-stop): pass`); a pushing send refuses while hails wait
   (`held: <n> earlier hails wait; see hail held, then hail sync`, exit `1`; `--no-push` queues).
   CLI sender-`STOP` guard (not a rule; persons never held): `send`/`sync` refuse a stopped bot's
   hail not answering the `STOP` (exit `1`; `--again` does not pass a `STOP`, use `--past-stop <id>`).
   On a branch tracking no remote, `send`/`sync`/`held` (and `check` without `--base`/`origin/HEAD`)
   read whole trees from genesis and hit the ~2,000-commit limit (`replay`/`next`/`show` are not
   refused for length; `git clone` tracks its remote). `--supersedes <id>` withdraws a `STOP`
   (`GOVERNANCE` auto-fills). On push failure `hail send` holds locally (`held: <id>`, exit `3` net,
   exit `2` remote/login -> tell Owner) — never re-send; run `hail sync --repo <dir>`
   (`--expect-head <commit> --expect-remote <commit>` pins without rebuild/retry; `hail held --repo <dir>`,
   `hail held set-aside <id> --repo <dir>`, `hail sync --again`). `--json` works on `send`, `sync`,
   `send --preview`, and `held`. `hail hook install --repo <dir>` pins the binary (`hail`'s git
   calls run hooks off and check in-process; plain `git push` runs hooks). `hail-kept/objects-v1`
   is never committed (`HAIL_KEPT=off` disables); Unix `SSH_ASKPASS`/`SSH_ASKPASS_REQUIRE` reach
   `ssh`/`ssh-keygen`; `hail catch-up` without `--seat` defaults to the person on personal records.
```

*(Formal review `VERDICT`s, merge claims, and executable contract gates come later on an `org` record with `root-keys`. Read the full 9-item capability menu in [REFERENCE.md](REFERENCE.md) before Step 4.)*

---

## The setup (8 steps)

### Step 1. Silent prerequisites check (read-only)

Check only versions — change nothing and read no credentials:
- `git --version` and `git config user.name` / `git config user.email` (`hail init` and `hail send` require configured git identity; set per-clone `git config` inside the record clone rather than touching the user's project repo).
- `hail --version` (pinned compatible range: **`>= 0.2.4, < 0.3.0`**; `0.2.2` stops near 2,000 commits; also check `which -a hail` on macOS/Linux or `where.exe hail` on Windows to spot older binaries; if missing or older on a fresh setup, wait until Step 5 so nothing installs on `no fit`).
- Note OS (macOS / Linux / Windows) and your current harness. *(On Windows inside a sandboxed CLI, probe `git ls-remote origin` once against the record repo: if Git for Windows' MSYS `sh.exe` fails with AppContainer `0xC0000022`, run the reviewed `hail`/`git` transport command through your harness's approved per-command host-execution path — never build an ad-hoc relay or grant blanket shell exceptions.)*
- **Already installed? Upgrade path (`0.2.0–0.2.3 -> 0.2.4`, fast-path):** If the person has a live `hail/2` record and only wants to update `hail` (or `hail --version` is outside `>= 0.2.4, < 0.3.0`):
  1. Tell the person what will change and wait for their yes (unless already authorized).
  2. **Stop running `hail next --wait` watchers first**; upgrade every binary together (sender, clone hook, watcher, and any app's `hail`).
  3. Check `which -a hail` (`where.exe hail`), download and SHA-256-verify `hail-v0.2.4` (Step 5 `SHA256SUMS` pin), replace the user-local binary, and confirm `hail --version` prints `hail 0.2.4`.
  4. Run `hail hook install --repo <dir>` on every clone so `.git/hooks/pre-push` pins `0.2.4` (`installed` or `already current`).
  5. Send one short `INFORMATION` hail (or print the `v2.0.5` Bot Onboarding Card diff from [REFERENCE.md](REFERENCE.md)) noting `0.2.4` (sender-`STOP` guard/`--past-stop`, pinned sync, `--json` on `send`/`sync`/`--preview`/`held`, `show --at`, 9-marker drafts). Stop here — skip Steps 2–8.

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
- **`personal` vs `org`:** Use **`personal`** (`person.<owner>` + `<owner>.<role>`, e.g. `ada.builder`, `ada.checker` — prefer role names over model or harness names so you can swap tools later without renaming seats; `<team>.<role>` / `org.<role>` in `org`) for lightest Day-1 start. *(In `personal` with 2+ bots, bots hold no `hail.message` or `hail.answer` toward each other by default under `define.holds-message` / `define.holds-answer`, so starter `GOVERNANCE` explicitly grants each bot `{ act = "hail.message", to = ["<peer>"] }` and `{ act = "hail.answer", to = ["<peer>"] }`.)* Use **`org`** only when team structure or `root-keys` + `create-executable-contract` is requested. *(Under `signing = "enforced"` in `hail 0.2.1`+, each filing bot either holds its own key or is vouched by a team filer via `hail send --by <filer> --key <filer-key>` on non-direct-only hails.)*
- **Match wake-up mode per seat:** Background shell -> `hail next --wait` (above; one cursor and one lock per seat and clone — give each running session its own clone; use `--max-backoff 5` on a local bare repo); VPS/cron or interactive desktop/IDE -> single command `hail next --seat <addr> --session <label> --repo <dir>` (auto-fetches, fast-forwards a clean clone after every fetch, shows each wake once and open `owed` until answered). Hosted/no-shell bots wait for a bridge; connect shell-capable seats first. Harnesses on one machine can share a private remote or a local bare repo (`git init --bare --initial-branch=main <working-dir>/hail-records/<name>.git`; move to a remote later with `git -C <dir> remote set-url origin <remote-url>` and `git -C <dir> push origin main` from one clone, plus `remote set-url` in each other clone).

### Step 5. Install & verify `hail` (skip on `no fit` or if `0.2.4`+ is already installed)

Ask for explicit yes first (unless upfront authorization was already granted), stop any running `hail next --wait` watchers before upgrading, then download from `https://github.com/shoalmark/hail-releases/releases/download/hail-v0.2.4/` into `<probe>/`:
- **Exact `hail-v0.2.4` assets:**
  - `SHA256SUMS` (must match exact digest `45dedc74ac48f50d02a82b27ffab438199c2d3f08e33bf6520c85e14e7064594`)
  - macOS universal: `hail-v0.2.4-macos-universal.tar.gz` *(signed and notarized)*
  - Linux x86_64: `hail-v0.2.4-linux-amd64.tar.gz` *(unsigned)*
  - Linux arm64: `hail-v0.2.4-linux-arm64.tar.gz` *(unsigned)*
  - Windows x86_64: `hail-v0.2.4-windows-x86_64-unsigned.zip` *(unsigned; SmartScreen may prompt; hardware `sk-` signing needs Win32-OpenSSH 8.9+)*
- Verify `SHA256SUMS` itself equals `45dedc74ac48f50d02a82b27ffab438199c2d3f08e33bf6520c85e14e7064594`, then verify the archive (`shasum -a 256 -c SHA256SUMS --ignore-missing` on macOS, `sha256sum -c --ignore-missing SHA256SUMS` on Linux, or `Get-FileHash -Algorithm SHA256` on Windows). On any mismatch, stop immediately and delete `<probe>`.
- Unpack for the current user (no admin rights) into the standard user bin folder (`.local/bin/hail` inside the user's home directory on macOS/Linux, or `%LOCALAPPDATA%\hail\bin\hail.exe` on Windows; explicit binary paths work without changing global `PATH` because `hail hook install --repo <dir>` pins the path), check `which -a hail` (or `where.exe hail`) for any older shadowing binary, and confirm `hail --version` prints `hail 0.2.4` (or later). If no `0.2.4`+ binary can be installed, stop before Step 6 and report `no trial yet — hail 0.2.4 not available on this host` honestly.

### Step 6. Local live verification in `<probe>/trial/` (skip on `no fit` or missing `hail 0.2.4`)

Prove the starter configuration live in `<probe>/trial/`:
1. Initialize the trial record with **no signing keys** (`hail init --trial` requires configured git `user.name` and `user.email` — it reads git config directly and rejects missing config even if `GIT_AUTHOR_*`/`GIT_COMMITTER_*` are set — and creates `<probe>/trial/forge.git` plus `<probe>/trial/record`; omit `--repository` if there is no git remote). Set per-clone `git config user.name` and `user.email` inside `<probe>/trial/record`, then file **one starter `GOVERNANCE` hail** superseding genesis (`--supersedes <head-id>` — or omit `--supersedes` on `hail 0.2.4` to auto-fill the current governing head) adding the bots (never duplicate owner `identities` on bots):
   ```sh
   hail init <probe>/trial --trial --kind <personal|org|channel> --signing optional \
     --name <record-name> --person <owner> --identity <owner-email-or-github:login> \
     [--repository <short>=<git-url>]
   hail send --repo <probe>/trial/record --from person.<owner> --to record \
     --marker GOVERNANCE --supersedes <head-id> \
     --no-push --body-file <probe>/trial-gov.toml
   ```
   *(In `<probe>/trial-gov.toml`, keep generated `[record]`, `[repositories]` (if present), and `[people]` verbatim, and add `[bots."<addr>"]` with `answered-by = "person.<owner>"` plus `grants = [{ act = "hail.message", to = ["<peer>"] }, { act = "hail.answer", to = ["<peer>"] }]` for a 2+ bot `personal` setup — for a **1-bot `personal` setup**, add the single `[bots."<owner>.<bot>"]` with `answered-by = "person.<owner>"` and no peer grants needed — or `[teams.<team>]` with `lead = "<lead-bot>"` + `answered-by = "<team>"` in `org` mode — or for `channel` mode add each second person under `[people."<other>"]` with `standing = "member"` and `identities = ["<other-git-email>"]` plus their `[bots."<other-bot>"]` with `answered-by = "person.<other>"`, where bots message/answer directly without extra `grants`. Cite `--source` items as `[src#1]`.)*
2. Write two small body files outside `<probe>/trial/record` (`<probe>/req.txt` and `<probe>/q.txt` — prefer `--body-file` on Windows PowerShell; `hail 0.2.4` drops a leading UTF-8 BOM and reads CRLF as LF while refusing UTF-16 — each ending with lowercase `ask: ...`) and file **one sample `REQUEST`** and **one sample `QUESTION`** (for a **1-bot `personal` setup**, send the `REQUEST` from `person.<owner>` without `--session` to `<owner>.<bot>`, and the `QUESTION` from `<owner>.<bot>` with `--session eval1` to `owner`; for **2+ bots**, send `REQUEST` from `<seat1>` to `<seat2>`; on `channel` records use `--to person.<owner>` instead of `--to owner`):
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
3. Run `hail next --seat <target-bot> --offline --repo <probe>/trial/record` (exits `0` when work is owed; `1` when clear) and `hail replay --json --repo <probe>/trial/record` and verify exit `0` with **all 4 hails standing (`result: "stands"`)**.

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
Starter hail.toml (verbatim from <probe>/trial/record/, or "no trial yet — hail 0.2.4 not available", or "none (skipped — no fit)"):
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
