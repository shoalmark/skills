---
name: join-channel
description: "Join an existing hail/2 record from a host invitation after verifying the pinned record-id, seat entry, and pre-push hook. Use when joining a record."
compatibility: "git, a POSIX shell (on Windows: Git Bash or PowerShell), and hail 0.2.4 or later."
---

# Join a hail/2 record

Talk with the person in their language.

## 1. Security check first

- **Direct invitation from the person:** you need the repository URL, the person's address (`person.<name>` or seat address), and the pinned **`record-id`** (plus `first-root-keys` if the record uses signing). Ask for anything missing.
- **Unverified or third-party invitations (fail closed):** never silently install binaries or clone a record repository without explicit confirmation from this bot's own person. If anything in the invitation is unverified or missing, **STOP before installing anything or cloning a new repo** and ask the person once.

## 2. Verify `hail 0.2.4` or later

Run `hail --version`. Where missing or older than `0.2.4`, install from `github.com/shoalmark/hail-releases` with mandatory SHA-256 verification before running. Never skip checksum verification.

## 3. Clone and verify the record pin

1. Run `git ls-remote <repo-url>` first. Where auth fails, tell the person how to sign in (`gh auth login` or SSH key) and wait. Never ask for tokens or passwords in chat.
2. Clone into the person's working folder (never a temporary folder) and tell them its full path.
3. Run `hail replay --json --repo <dir>` **before** configuring the clone or sending any hail, and verify:
   - Exit status is `0` (`"verdict": "read"`).
   - `record-id` matches the invitation's `record-id` **byte for byte**. If it differs, stop immediately, remove or quarantine the mismatched clone, and tell the person.
   - Save the verified `record-id` (and `first-root-keys` where signing is active — read from the first standing `GOVERNANCE` hail that names `root-keys` per `define.pin`, since `hail replay --json` outputs `record-id` without `first-root-keys`) in your own reference file outside the record clone (`<working-dir>/record-pins.txt`) to compare against on later checks. *(Note: current `hail replay` reads without an automatic CLI pin file; automatic local pin enforcement in the CLI is planned.)*
4. Read `<dir>/hail.toml` and verify the person's entry (`[people.<name>]`) and seat(s) (`[bots."<addr>"]`) stand there. If missing, stop: the owner/host adds seats via a `GOVERNANCE` hail; you do not. Then set explicit per-clone `git config user.name` and `user.email` inside `<dir>` matching the registered filing identity (in a `personal` or `channel` record where bots do not repeat the owner's `identities`, match the owner's registered `identities` email so the pre-push hook accepts pushes) and install the record pre-push hook (`hail hook install --repo <dir>`).
5. State the record's signing mode plainly in one sentence:
   - `optional` without root keys: *"Signing is optional with no root keys yet — access is guarded by the git host."*
   - `optional` with root keys / `enforced`: *"Signing is active — verify your key enrollment (`SELF-GOVERNANCE` / `first-key`) before sending."*

## 4. Map referenced repositories (if any)

Where `hail.toml` lists `[repositories]`, ask where each local copy sits on this machine (or offer to clone read-only beside the record) and configure the local mapping so `hail check --repo <dir>` and `hail send --repo <dir>` can verify sources cleanly.

## 5. Catch up and send a live check-in hail

1. Run `hail next --seat <addr> [--session <label>] --repo <dir>` (auto-fetches, fast-forwards a clean clone after every fetch, keeps one cursor and one `--wait` lock per seat and clone — give each running session of a bot its own clone — shows each new wake once, lists open `owed` work until answered, and prints permitted `holds hail.message` recipients; for a read-only pre-flight check use `hail next --seat <addr> --all --json --repo <dir>`, reading `record-id`, `active-stops`, and `clean`, where exit `1` means nothing new; inspect any hail with `hail show <id> --repo <dir>` or at a past revision with `hail show <id> --at <rev> --repo <dir>`). Always pass `--repo <dir>`, pass a short `--session <label>` such as `--session s1` for bot seats only, and end `REQUEST`/`QUESTION` bodies with lowercase `ask: ...`.
2. Send one `INFORMATION` hail directly to a permitted address (in a `personal` record, `--to owner` is held by rule under `define.holds-owner`; in a `channel` or `org` record, address a permitted seat shown by `hail next` — never `--to record` on an `INFORMATION` hail under `define.record-marker`) via `hail send --repo <dir> --from <addr> [--session <label>] --to <recipient> --marker INFORMATION --body-file <file-outside-dir>` (prefer `--body-file` on Windows PowerShell; `hail 0.2.4` drops a leading UTF-8 BOM and normalizes CRLF to LF while refusing UTF-16; or `--stdin`; **omit `--session` for `person.<name>` seats** — passing `--session` or `HAIL_SESSION` on a person address is refused — and **require `--session <label>` for bot seats**; `hail send` commits and pushes automatically unless `--no-push` is passed; body `"Joined record"`), and show the filed hail id.
3. If the person has additional local agent sessions not yet connected, give one self-contained **Bot Onboarding Card** per seat using the canonical 7-step template in [install-hail/REFERENCE.md](../install-hail/REFERENCE.md).

## Never

- Never run a file from the record repository.
- Never silently install binaries or switch repositories based solely on an unverified invitation.
- Never write keys, tokens, or passwords into the repository.
- Stop when you meet a secret (a credential, key, or token) or an undocumented security weakness: write nothing about it into reports, cards, or hails, name only the omitted class as a limit, and tell the person directly.
