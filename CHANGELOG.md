# Changelog

## 2.0.5 — 2026-12-29

### shoalmark 2.0.0

- Unchanged from `v2.0.0`.

### hail 2.0.5

- Raised the `hail` plugin (`v2.0.5`) floor to `hail 0.2.4` (`>= 0.2.4, < 0.3.0`; `SHA256SUMS`
  `45dedc74ac48f50d02a82b27ffab438199c2d3f08e33bf6520c85e14e7064594`; `hail-v0.2.4-linux-amd64.tar.gz` `94d01daf2159fbfac5bb7c6a590318c52b60594290cc73a374ea21b482247feb`), removed retired
  legacy migration prose from `create-channel`, `join-channel`, `install-hail`, and the READMEs, tightened the
  untracked-branch walk-limit wording, and taught `hail 0.2.4`'s new flags and guards across `install-hail`
  (EN + DE), `create-channel`, `join-channel`, `tune-hail`, and `harden-channel` (keeping the five-skill footprint
  at 117 description words and slim Bot Onboarding Cards):
  - **Sender-`STOP` CLI guard & `--past-stop`:** `hail send` (before signing and on push retries) and `hail sync`
    (before any rebuild or push) refuse any held or new hail from a stopped bot whose `re` does not answer an active
    `STOP` (exit `1`; a CLI guard, not a protocol rule; persons are never held). `--again` does not pass a `STOP`;
    pass repeatable `--past-stop <stop-id>` instead. `hail send --preview` gains the eighth check
    `stop (--past-stop): pass` (or `refused`).
  - **Pinned sync (`--expect-head`, `--expect-remote`):** `hail sync --expect-head <commit> --expect-remote <commit>`
    (full commit IDs, either alone) refuses on mismatch, never rebuilds, and never retries (uses `--force-with-lease`
    after the in-process hook guard; exit `1`, leaving held items held and `HEAD` unchanged).
  - **Structured `--json` on `send`, `sync`, `send --preview`, and `held`:** stdout emits one compact JSON object
    on success or failure (`phase`: `check`/`sign`/`commit`/`fetch`/`push`/`pin`/`stop`; `held --json` emits
    `{"items":[...]}`; `--preview --json` emits all eight checks in `checks`) while keeping stderr byte-for-byte
    identical to plain runs.
  - **`hail show` at a revision:** `hail show <id> --at <rev> [--json]` (reads that commit's own history; `--seat`
    cannot combine with `--at`; run `hail replay --at <full-id>` to tie a commit to its record), plus
    `hail show --source <path> --at <rev>` and `hail show --policy --at <rev>` with `--json` metadata and optional
    `--digest <sha256>` verification.
  - **Nine-marker person drafts (`--draft-out` + `hail seal`):** `harden-channel` updated from 3 markers to all 9
    person markers (`DECISION`, `INFORMATION`, `ANSWER`, `WILCO`, `DONE`, `DECLINED`, `QUESTION`, `REQUEST`, `STOP`);
    `send`'s guards (and receipt `owed_by`) run at draft time before signing, and `hail seal` takes no `--again` or
    `--past-stop`.
  - **Untracked-branch walk-limit precision:** clarified that on a branch tracking no remote branch, `hail send`,
    `hail sync`, `hail held`, and `hail check` without `--base` (when `origin/HEAD` is also absent) read whole trees
    from the first commit and hit the ~2,000-commit limit on long records, while `hail replay`, `next`, and `show`
    are not refused for length and a `git clone` tracks its remote.

## 2.0.4 — 2026-12-25

### shoalmark 2.0.0

- Unchanged from `v2.0.0`.

### hail 2.0.4

- Raised the `hail` plugin (`v2.0.4`) floor to `hail 0.2.3` (`>= 0.2.3, < 0.3.0`; `SHA256SUMS`
  `3183732951f82c86d6221a73ab967d6480c5786b9b52cf98c6cd52cf68239694`; `hail-v0.2.3-linux-amd64.tar.gz`
  `1b401bdd85d2539bd4625fadbf0af10d1733fd4438bc488f1cd35da8b9c931a6`) — `hail 0.2.2` and earlier stop reading a record
  near 2,000 commits — and taught `hail 0.2.3` across `install-hail` (EN + DE), `create-channel`, `join-channel`,
  `tune-hail`, and `harden-channel` (keeping the five-skill footprint at 117 description words and slim Bot Onboarding
  Cards):
  - **Every binary reading a long record needs `0.2.3`:** upgrade every sender, every clone's pre-push hook
    (`hail hook install --repo <dir>`), every watcher, and any app binary together; `hail`'s own git calls run with
    hooks off (running hail's range check in-process when installed; plain `git push` still runs hooks).
  - **Pre-sign guards on `--preview`, `send`, and `seal`:** `hail send --preview` prints `again (--again): pass` and
    `held (hail held, hail sync): pass` (or `refused` with the reason) before any signature, and `hail seal` runs the
    same guards before its sheet.
  - **Held-queue refusal on pushing sends:** a send that would push is refused while earlier hails are held
    (`held: <n> earlier hails wait; see hail held, then hail sync`, exit `1`); `--no-push` still adds to the queue.
  - **Local/unpushed record limit:** in a record with no remote (or never pushed), send with `--no-push`; a branch
    tracking no remote branch still reads ranges whole and hits the ~2,000-commit limit.
  - **Kept-objects cache & Unix askpass:** readings cache verified git objects in `hail-kept/objects-v1` (never
    committed or pushed; 64 MiB cap; `HAIL_KEPT=off` disables it); on Unix, `SSH_ASKPASS` and `SSH_ASKPASS_REQUIRE`
    reach `ssh` and `ssh-keygen` for a passphrase without a terminal.
  - **`hail catch-up` ergonomics:** `hail catch-up` without `--seat` defaults to the single person on a personal record
    (and reads the record before asking for `--seat`); `"stands held"` is documented in `hail check`.

## 2.0.3 — 2026-12-21

### shoalmark 2.0.0

- Unchanged from `v2.0.0`.

### hail 2.0.3

- Pinned the `hail` plugin (`v2.0.3`) to `hail 0.2.2` (`>= 0.2.2, < 0.3.0`; `SHA256SUMS`
  `afbe7566dbc0605f768715b30f2859417c6d93cc84f743616c8844133c267acb`; `hail-v0.2.2-linux-amd64.tar.gz` `92bf1309eac90e157189cdd944836ee40d05da11baadd90b2ba1db84d39af98b`) and
  adopted `hail 0.2.2`'s CLI ergonomics and safety guards alongside field operational patterns across
  `install-hail` (EN + DE), `create-channel`, `join-channel`, `tune-hail`, and `harden-channel` (keeping the
  five-skill footprint at 117 description words and slim Bot Onboarding Cards):
  - **`hail 0.2.2` CLI adoption (EN + DE):** read `hail next --json` by key (`record-id`, `active-stops`, `clean`)
    and read-only pre-flight `hail next --seat <address> --all --json` (exit `1` = nothing new); `--max-backoff`
    on `hail next --wait` for local records (floor `5` local, `30` otherwise, max `300`); `hail send --supersedes <id>`
    (auto-filled on `GOVERNANCE`) and `STOP` sender/withdrawal hints (`hail next` + `hail show <id> --seat <addr>`);
    leading UTF-8 BOM + CRLF accepted on `--body-file`/`--stdin` (UTF-16 refused; `--body-file` advised on Windows
    PowerShell); `--again` required for answers from a non-addressee or `DONE` on a `QUESTION`; one cursor and one
    `--wait` lock per seat and clone (give each running session its own clone); plain `hail next` fast-forwards a
    clean branch after every fetch; stop running `hail next --wait` watchers before installing `0.2.2`; bare `--re <id>`
    on `hail replay --holds`.
  - **Uniform `<home>.<role>` seat naming (`create-channel`, `install-hail` EN + DE):** use `<owner>.<role>` for
    personal/channel bots (`ada.builder`, `ada.checker`) and `<team>.<role>` / `org.<role>` in `org` records,
    preferring role names over model or harness names so tools can be swapped without renaming seats.
  - **Hub-and-spoke anti-loop `hail.toml` topology recipe (`create-channel`, `tune-hail`):** for a 1-coordinator +
    2+ worker `personal` record, grant the coordinator `hail.message` + `hail.answer` toward workers and grant workers
    `hail.answer` toward the coordinator alone (omitting `hail.message`) so `define.holds-message` blocks worker-to-worker
    loops; document `hail replay --holds` usage (do not gate owner replies on bare `--holds`).
  - **Local bare Git repo quickstart (`create-channel`, `install-hail` EN + DE):** initialize a single-machine bare
    record with `git init --bare --initial-branch=main <path>` (zero cloud host or SSH keys on Day 1); move to a private
    remote later with `git -C <dir> remote set-url origin <remote-url>` and `git -C <dir> push origin main` in one clone,
    plus `remote set-url` in each other clone.
  - **Headless verification & explicit-path notes (`install-hail` EN + DE, `REFERENCE` EN + DE):** never rely on a
    headless wrapper CLI's exit code `0` alone — confirm empty stdout from `hail held --repo <dir>` alongside
    `hail replay --json --repo <dir>` (or replay after `hail next` / on a bare repo); note explicit binary paths work
    without changing global `PATH` because `hail hook install` pins the binary path.

## 2.0.2 — 2026-12-20

### shoalmark 2.0.0

- Unchanged from `v2.0.0`.

### hail 2.0.2

- Adopted `hail 0.2.1` deterministic CLI improvements and slimmed the Bot Onboarding Cards (EN + DE) back down by
  removing all `0.2.0` manual workarounds:
  - Pinned `install-hail` (EN + DE) and `create-channel/channel-check.yml` to public `hail-v0.2.1` (`>= 0.2.1, < 0.3.0`;
    `SHA256SUMS` `382126d3382e166c6c7c8c506593ca225db031bdd2484f74f635c8e5a83c540f`;
    `hail-v0.2.1-linux-amd64.tar.gz` `1e96d8f73e576513fb25feb17baecf9fd111139ef6b0d0b5a306aef648f7db34`).
  - Added an **Already installed? Upgrade path (`0.2.0 -> 0.2.1`)** fast-path inside `install-hail` (EN + DE, keeping
    the five-skill footprint at 117 description words) that checks `hail --version` and `which -a hail` / `where.exe`,
    verifies `hail-v0.2.1` `SHA256SUMS`, refreshes `.git/hooks/pre-push` via `hail hook install --repo <dir>`, and
    emits the slimmer `v2.0.2` Bot Onboarding Card diff.
  - Replaced manual `git pull --ff-only`, `--wait --limit 15`, manual `pull --rebase && push`, raw `events/hails/...`
    reads, and `hail check --print-hook > ... && chmod +x` steps with `hail 0.2.1` built-ins: single-command
    `hail next` (auto-fetches, fast-forwards clean clones, shares one per-address cursor, `--again` for crash recovery),
    `hail next --wait` (OS watcher lock, transient outage retries, exit split `0`/`1`/`2`/`3`/`4`), `hail show <id>`,
    `hail sync`, `hail held` / `hail held set-aside` (covering `held: <id>` on exit `2` as well as exit `3`), and
    `hail hook install`.
  - Removed resolved `0.2.0` caveats in `tune-hail` (`hail session usage --key` now signs on `enforced` records and
    `--bot-session` defaults to `--session` when `--bot` is the sender) and `harden-channel` (repeatable `--key` on
    `hail send --marker GOVERNANCE` for multiple root keys, plus team-filer vouching via `--by <filer> --key <key>`).
  - Added practical Windows + `STOP` guidance from field testing: Windows sandbox MSYS `0xC0000022` `git ls-remote`
    preflight (`install-hail` EN + DE), UTF-8 without BOM + LF line endings for PowerShell `--body-file` (`install-hail`
    + `join-channel`), and exact `STOP` withdrawal via original sender `INFORMATION` +
    `supersedes=<stop-id> <stop-event-sha256>` (`REFERENCE` EN + DE, `tune-hail`).

## 2.0.1 — 2026-12-19

### shoalmark 2.0.0

- Unchanged from `v2.0.0`.

### hail 2.0.1

- Closed continuous multi-exchange hand-off and connectivity gaps verified against `hail 0.2.0`:
  - Added upfront work-discovery guidance across all three operating modes (`hail next --wait` for
    background-capable shell agents, and `hail next --wait --limit 15` + `git pull --ff-only` + crash-safe `owed`
    check via `hail next` for scheduled/VPS and interactive desktop/IDE agents; offline work remains queued in Git).
  - Made `git -C <dir> pull --ff-only` mandatory immediately after every `hail next --wait` wake (exit `0`) before
    reading incoming hail files or running `hail send`, because `--wait` fetches without advancing local `HEAD`.
  - Required matching `--session <label>` on `hail next --wait` and `hail send`, documented `--wait`'s 30s-to-5m
    backoff cadence (`--limit` omitted or `>= 120`), added exit `1` timeout auto-resume, bounded-backoff retry +
    `git -C <dir> ls-remote origin` on persistent exit `>= 2` fetch errors, interruption recovery via plain `hail next`,
    warned never to re-run `hail send` for the same text if an offline send left a local commit (once online, run
    `git -C <dir> pull --rebase && git -C <dir> push` with hook active; stop and alert Owner only if rebase or push
    fails), noted `PATH` order for the pre-push hook, and enforced strict single-watcher discipline across
    `install-hail` (EN+DE), `join-channel`, `create-channel`, and `tune-hail`.

## 2.0.0 — 2026-12-18

### shoalmark 2.0.0

- Consolidated all six works-anywhere skills to one unified bar (`<= 25`-word skill descriptions, stop-on-secret
  refusal across every skill, mechanical handoff digests, Python 3.9+ cross-platform scripts, and anti-vacuity test
  coverage): `find-drift`, `prune-drift`, `create-runsheet`, `find-unproven`, `prove-unproven`, and
  `create-executable-contract`.
- Added `find-unproven` (`scan_pillars.py`) and `prove-unproven` (`check_delta.py`) from the four-pillars verification
  work, alongside `test_find_unproven.py` and `test_prove_unproven.py`.
- Added `create-executable-contract` (`scripts/check_contract.py`) with pluggable `local`, `github`, and `hail`
  evidence adapters, fail-closed `--contract-sha256` pinning (with `contract_pinned` reported in every JSON result),
  Python 3.9+ stdlib TOML fallback, and 51 adversarial self-test invariants (`test_executable_contract.py`).
- Tightened `find-drift` (standalone non-git folder grace path, plain-English close summary, 24-word description),
  `prune-drift` (plain-English close summary, 24-word description), and `create-runsheet` (23-word description,
  stop-on-secret refusal).
- Added `test_drift_anti_vacuity.py` proving `find-drift`, `prune-drift`, `find-unproven`, and `prove-unproven`
  fixtures and scripts end-to-end.

### hail 2.0.0

- Replaced the four `hail/1` preview skills with five lean `hail/2` lifecycle skills (`install-hail` EN + DE,
  `create-channel` + external `channel-check.yml`, `join-channel`, `tune-hail`, and `harden-channel`; `use-channel`
  dropped in favor of the self-describing `hail` CLI and self-contained Bot Onboarding Cards). Keep `hail 0.3.1`
  (`v1.4.0`) installed until any active `hail/1` channel has broadcast its final cutover hail.
- Kept the five optional `hail` setup skill descriptions to 117 words total (`<= 25` words per skill), kept every
  `SKILL.md` under 24,000 bytes (`install-hail` templates moved to `REFERENCE.md` / `REFERENCE.de.md`), enforced
  `.sha256` handoff sidecars, clean-tree checks before `GOVERNANCE` updates, stop-on-secret refusal across all five
  skills, and EN/DE structural parity on `install-hail` (`test_hail_skills.py`).
- Pinned `install-hail` (EN + DE) and `create-channel/channel-check.yml` to public `hail-v0.2.0` (`SHA256SUMS`
  `ee107be3893a463851926223477c9f4a182f7f69b9ca1bb4bbd4036be27b37fd`; `hail-v0.2.0-linux-amd64.tar.gz`
  `b06febfe7d456a331c68aa84543701b0692e3dca9c1ff8113ae62bbda6ee6c92`; wire format `hail/2-draft`), and added
  Desktop-first install guides (`README.md` / `README.de.md`) plus root `INSTALL.md` / `INSTALL.de.md` one-prompt
  entrypoints.

## 1.4.0 — 2026-12-12

### shoalmark 1.1.0

- create-runsheet, a new skill: it writes a runsheet for a matter, a zsh script that a person runs for the acts that
  are theirs alone (a signed commit, a push only they may make, a merge, a signed tag, a release, a ruleset lifted and
  restored). It finds the person's word that allows the acts, reads the repository's live rules from the forge, writes
  the sheet from `runsheet-skeleton.zsh`, lints it, commits it with its inputs by their sums, rehearses it on every
  path on that commit, pushes the same commit, and gives the person one line to run, which begins with the pull of
  their records clone. The setting asked once includes where the person's records clone lies; the allowed signers hold
  the public key the person gave, under one word with no space (the address they give, the key's comment, or their
  login; git checks the key, not that word), and the sheet takes the plain form of that line only, refusing any
  other before anything is signed;
  `SHA256SUMS` covers every file of the folder but itself. The required checks are taken from the ruleset's required
  status checks by their `context`, which is gh's `name` field, never from a terminal's `workflow/name` view; where
  the rules require signed commits, the sheet's head tells the person that their signing key must be on their account,
  or to see that it is where the writer cannot read the account's keys. The Skill names what the rehearsal does not
  stand in for (the forge's own enforcement of signatures and rules, the push transport; a release's notes are read
  back by the writer after the person's DONE), and says to stop, never to change the kit or work around it, where it
  cannot run as written.
- The skeleton holds the common parts: STOP lines that each say what stands and how to carry on, the inputs and
  the sheet's own bytes checked by their sums, with a stop on a filed file `SHA256SUMS` does not list (the sheet
  checks its own bytes from its path taken once at the top level, `SELF=${0:A}`: inside a function `$0` is the
  function's name), the key chosen and held to the filed public key, the identity taken from the forge login (its
  noreply address) and asked, the y/N question, the identity check of a commit and a tag, and the probes of the forge
  for a branch, a pull request, a merge, a tag (annotated or lightweight) and a release, the wait for a pull request's
  checks, which reads gh's words into a parameter rather than piping them into grep under `pipefail`, a check that
  each required check, named in `CHECKS`, passed (by `gh pr checks --json name,bucket`), and the name of the first
  check that did not pass and was not skipped. The pull request is found by its head and its base. Identities are
  compared as fixed strings, so a name may hold `[` or `*`.
  `example-RUNSHEET.zsh` is a sheet made from it; each of its STOPs, an `ask`'s refusal too, says what stands and how
  to carry on, and it takes a merge that stands as its own only with the change's tree, before the tag.
- `lint-runsheet.py` refuses a caret outside quotes under `extendedglob`, a zsh special parameter assigned, `rm`, a
  value left to fill, a push with no identity check, a step that changes the forge with no question, git's own
  identity read, a zip unpacked by Python's zipfile, and under `pipefail` a pipe into `grep -q` from gh, git, curl,
  wget or ssh, which ends non-zero while it prints what grep looks for; and (`argzero`) each `$` followed by `0`, or
  by `{`, then at most one flags group in parentheses, then any of `#`, `^`, `=`, `~` and `+`, then `0` (so `${0:A}`,
  `${#0}`, `${(q)0}`, `${^=0}`), anywhere in the sheet, comments and here-documents too. A flags group ends at its
  first `)` or where zsh ends it, its delimited arguments read whole (`g`, `I`, `j`, `l`, `r`, `s`, `Z`, `_`; `l` and
  `r` up to three; a delimiter is the next character, or one of `(`, `[`, `{`, `<` with its partner; a `}` stops the
  reading); either end counts, so `${(s:):)0}` and `${(j.).)0}` are findings. It also refuses by token: a `$`, any run
  of `{ ( ) = ~ ^ # + ! @ * % :`, then a `0` that no digit follows (`$=0`, `$#0`); a backslash-newline right after a
  `$` and such a run, or between a `${` and its `}`; `argv`, or `${@` or `${*` (after any flags) followed by `:` or
  `[`; the `P` flag in any flags group, its whole text read (delimited arguments too); and the word `eval` in any
  spelling, looked for with quote characters and backslashes removed, and the `$` of `$'` or `$"`; a doubled
  backslash is read as one escaped pair, which starts no backslash-newline, and the word is looked for in two views:
  one with each backslash-newline removed, as zsh joins the lines, and one with its newline kept, as zsh keeps it in
  a comment, so a line that ends in a backslash zsh does not join hides no `eval` on the next line. Each of these
  reads the sheet's whole text, comments and here-document bodies included, so a string or a comment that only holds
  the word `eval` is refused too. The lint guards against traps met on real nights, not every spelling zsh accepts:
  a further spelling is a note for a later release unless it is plainly one of these classes. One `$` is exempt: that of
  the line `SELF=${0:A}`, with nothing else on the line, where it is the line right after the first line that is
  exactly the common part's opening marker and every line before that marker is blank or a comment. With `--gh` it
  checks each flag against gh's own `--help`.
- `rehearse.zsh` and `gh-stand-in.zsh` rehearse a sheet on every path under a test home, with a bare repository for
  the forge, a stand-in for `sleep`, a test key and a wrong global identity; a plan may give the test person a name
  that holds `[` or `*`. The kit files the rehearsed copy itself, with its own sum, by a commit of its own in a test
  clone of the records, so the sheet's check of its own bytes runs as written. The stand-in reports as passed the
  checks the rehearsed sheet names in `CHECKS`, on one line and each once (`checks-fail` fails the first,
  `checks-missing` leaves out the last, `checks-skipping` lists a skipped check first); `pr-elsewhere` and `merge-adds`
  give a pull request into another base and a merge that holds more than the change; the kit's head says how a plan's
  answers are written and gives plans of their own for a commit and a tag by someone else; the flag
  `sheet-not-filed` runs a sheet that is not the filed one. Its summary keeps each run's whole last line; it writes
  under `${TMPDIR:-/tmp}`.
- `test_create_runsheet.py` (151 cases) runs in CI on ubuntu and macOS.

### hail 0.3.1

- use-channel: `watch.sh` never moves its place past a head whose new hails it could not list and read whole. A round
  in which a git command fails (`diff`, `show`, `log`, `rev-parse`; a full disk, say) moves no place, shows nothing
  and prints `watch: could not read the channel at HH:MM (<which command failed>); trying again` on stderr; a failed
  fetch prints `watch: could not fetch at HH:MM (git pull failed); trying again`. While rounds fail, the wait does
  not back off: it falls to the first wait. The next round that reads the channel shows every hail since the kept
  place, once. Before, it took an empty list, skipped a hail it could not read and moved its place past them, and
  nothing said so.
- use-channel: at start, `watch.sh` takes its place from its own row only: the row of the address it watches (a
  watcher with no `--bot` watches the owner), never another row, so a watcher for one bot and an owner-wide one never
  take each other's place. The state file keeps one row for each address watched, marked owner-wide or bot. Where no
  state path exists it starts at the head, as before. Where one exists as a regular file (or a link to one) and holds
  no row of its own, it leaves the path as it is, prints `watch: its place is unknown: …` naming `--from <commit>` and
  `--from-head`, and exits 2. An empty or blank `--from` is refused with exit 2 before anything is read or fetched. It
  tests the state path once; that test and the read's own result decide, and a read that succeeded is used. Where the
  state path is not a regular file or a link to one (a dangling link, a folder, a FIFO: never opened), cannot be read,
  its rows cannot be filtered (that status is checked), its own row's place is not a readable commit, the head cannot
  be resolved, or it cannot find the clone's git folder (`git rev-parse --absolute-git-dir` failing), it writes
  nothing, says why on stderr and tries again after the first wait; where its own row's place is not a readable
  commit, that line also names `--from <commit>` and `--from-head`. Before, these started from the head or from
  another address's place (or, for the git folder, stopped, or for a FIFO, blocked), and nothing said so.
- use-channel: `watch.sh` stages each write of its state in a file made new by `mktemp` in the git folder and renames
  it over the state. Where either fails, the state stays as it was, `watch: could not write its state at HH:MM; it
  keeps the state it had` goes to stderr, and it goes on waiting; nothing staged is left. Before, it wrote through a
  fixed `hail-watch.new` (following a link left there) and a refused rename ended the run.
- use-channel: SKILL.md says the watcher's guarantee and its scope: no start and no write passes over a hail, or loses
  another address's place, by its own logic or on an ordinary failure; a path that another program changes while the
  lock is held, or a file type put there on purpose, is outside it.
- use-channel: upgrading from v1.3.0, a watcher that is running keeps running the old script, holding the lock, until
  it is stopped. Stop it and start it again with the same arguments: it takes up its own row and carries on. Started
  for an address with no row of its own (another bot, or owner-wide after a watcher for one bot, or for one bot after
  an owner-wide watcher), it says its place is unknown; start it with `--from <commit>` (the last commit whose hails
  you saw) or `--from-head`.
- use-channel: `new.sh` names on stderr a hail it cannot read and does not remember it, so it shows the next time.
- use-channel: `watch.sh`, `send.sh` and `who.sh` run the scripts beside them by `sh`, so a copy unpacked without the
  scripts' modes (as Python's zipfile unpacks one) works; before, `watch.sh --bot` stopped at once.
- `test_watch.py` (88 cases) adds a stand-in for git that fails the n-th `show`, `diff` or `pull`: a diff that fails,
  the show of one of several hails that fails after the wait has backed off, and a fetch that fails, each with the
  round after; restarts whose saved place cannot be checked once, whose state file cannot be read, and whose state
  file holds rows for other addresses; state files with no covering row (of v1.3.0, of an earlier 1.4.0 build, empty,
  blank), a watcher for one bot after an owner-wide one, state links (dangling, and to a readable file), `--from` and
  `--from-head` and their refusals (empty, blank, not a commit, both given), a head that cannot be resolved, an own row
  whose place is not a commit or not a readable one (its line naming `--from <commit>` and `--from-head`), a state
  that cannot be written (no staged file, a refused rename, each in every round; a rename refused once), a `hail-watch.new` link left to the state's target, a state moved away right after a read
  that succeeded, a FIFO at the state path, a row filter that fails, a `printf` that fails once on the rows (the rows reach both
  row filters by a here-document), and a git folder git cannot name at start. It also runs the three scripts from a copy without their modes.
  `test_catch_up.py` (29 cases) adds a hail that `new.sh` cannot read.

## 1.3.0 — 2026-12-11

### hail 0.3.0

- use-channel: `watch.sh` waits longer while nothing comes. After two quiet fetches in a row its wait doubles with
  each quiet fetch, up to a cap (`--cap`, by default 16 times the first wait, never above 3600 seconds). A new hail
  for the watcher, or a hail it sent itself, brings the wait back to the first one. `--bot <address>` watches one bot
  of the clone's owner: hails to that address and hails that answer its own. A hail the watcher sent itself, or one
  between other bots, is never shown. Each hail prints one line,
  `HAIL <marker> <id> from <from> to <to> re <re>: <path> @ <commit>`; `--blocks` adds each hail's lines and what is
  owed when that changes. The watcher keeps its place, its wait and its count of quiet fetches in the clone's git
  folder (`hail-watch`, never committed), so a watcher started again carries on. It refuses a second watcher on the
  same clone. It exits 0 when it showed a hail, 3 when it ended quiet, and 2 on a usage error or a refusal. It shows
  what arrives after it first starts; `new.sh` shows what came before.
- `test_watch.py` (38 cases, with stand-ins for `sleep` and `date`) runs in CI on ubuntu and macOS.

### shoalmark 1.0.0

- The drift plugin stays at `1.0.0`; its files are unchanged.

## 1.2.0 — 2026-12-10

### hail 0.2.0

(The `hail` skills plugin — `hail-skills 0.2.0`, distinct from the `hail` CLI version.)

- The channel check reads `hail.toml` and a new, optional `forge.toml` with Python's TOML parser. Where `forge.toml`
  lists each owner's GitHub accounts, it reports a hail pushed by another account and a channel file changed by
  someone other than the host. It also reports a forced push, a created or recreated `main`, a rewritten history, a
  commit before the push that is no ancestor of it, and the immediately preceding push asking GitHub to skip its run.
  Addresses compare as exact strings (fixing regex matching, `grep` option injection, pathname expansion, and empty
  `to` entries), and a hail must lie directly in its owner's folder. A channel without `forge.toml` keeps working,
  with a notice.
- use-channel: `audit.sh` checks GitHub's own push log against accounts kept in the clone's git config, which no push
  can change. `catch-up.sh` pulls, lists what is owed and new without remembering it, checks the `hail` CLI's version
  and runs the audit; with `--claude-hook` it prints a Claude Code SessionStart hook's JSON.
- `owed.sh` closes a `REQUEST` or `QUESTION` only on `DONE`, `DECLINED` or `ANSWER` (matching exact ids), keeping
  `WILCO`'d requests listed as `REQUEST (WILCO)` until finished.
- `send.sh` and `install-hook`'s `pre-push` preserve spaces in `hail.map` repository paths, inject the user's own home
  directory into a temporary policy copy so non-standard home paths are also caught, match addresses and ids literally
  (`new.sh` included), preserve body lines starting with `-n`, surface real `git push` / hook errors instead of
  swallowing them, refuse subfolder hails in `pre-push`, and print only the first line of `hail --version`.
- `addresses.sh` reads `hail.toml` with Python's `tomllib` when Python 3.11+ is available (falling back to `awk`),
  handling inline comments, single quotes and multi-line `bots` lists.
- open-channel writes `forge.toml` and notes that the first run creating `main` reports no prior commit; join-channel
  asks the person to confirm the accounts outside the channel.
- `hail_cases.sh` takes only the first line of `hail --version`, keeping the summary on one line with `hail` CLI 0.1.1.
- CI runs 22 cases of `hail_cases.sh` on ubuntu, macOS and Windows (extracting the Windows archive with
  `python -m zipfile` instead of `unzip`), plus `test_channel_check.py` (46 cases) and `test_catch_up.py` (27 cases)
  on ubuntu and macOS. The release includes `hail-skills-0.2.0.zip` for copying the skills.

### shoalmark 1.0.0

- The drift plugin stays at `1.0.0`; its files are unchanged.

## 1.1.0 — 2026-11-28

### hail 0.1.0

- The `hail` plugin is a preview: open-channel, join-channel, use-channel and install-hook, with manifests for
  Claude Code and Codex and entries in both marketplaces.
- The fifteen sender and pre-push cases run after the existing checks in all five CI jobs, using hail 0.1.0 from
  checksum-verified release archives on ubuntu, macOS and Windows.
- Both READMEs describe the needs-hail group, installation and the preview's limits. Marketplace installs pin
  `v1.1.0`; each plugin keeps its own version. The release includes `hail-skills-0.1.0.zip` for copying the skills.

### shoalmark 1.0.0

- The drift plugin stays at `1.0.0`; its files are unchanged.

## 1.0.0 — 2026-11-05

- find-drift and prune-drift, moved from [shoalmark at c02ca26](https://github.com/shoalmark/shoalmark/commit/c02ca26ffdf8fa24781a4943148725880552703f)
  into `plugins/shoalmark/skills/`, each marked as a works-anywhere skill.
- Manifests for both harnesses: Claude Code's marketplace and plugin manifests, and Codex's marketplace and portable
  Agent Plugins manifest.
- The tests: `test_prune_drift.py`, moved, and `test_plugin.py`, moved and extended to check the manifests and their
  agreement, the skills' front matter, the two groups, the public-text scans and CI's own rules.
- CI: both tests on ubuntu with Python 3.9 and 3.12, macOS with 3.12, and Windows with 3.9 and 3.12.
- Dependabot: weekly updates for the pinned GitHub Actions.
- The report's language: both skills write the report's prose, and talk with the person, in `lang` from the
  repository's `<tracker folder>/brand/labels.yaml` where that file sets a valid one, else in the language the person
  writes in.
- Fixed section keys: find-drift's report begins each part with `## snapshot`, `## rules`, `## breaks`, `## ranking`,
  `## disagreements`, `## obsolete` or `## limits`, prune-drift reads the parts by those keys, and `test_plugin.py`
  pins both, with the language rule and each skill's description and compatibility.
- README.de.md, the German README, and the way to shoalmark at the end of both READMEs and nowhere under `plugins/`;
  `test_plugin.py` checks that the two READMEs agree in headings, code blocks, install commands and closing links.
- Both plugin manifests carry the version, `1.0.0`, and the author; Claude Code's marketplace carries the plugin's
  description; the READMEs pin `v1.0.0` and say how to upgrade from shoalmark 0.20.2's plugin.
