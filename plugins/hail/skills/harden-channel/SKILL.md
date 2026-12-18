---
name: harden-channel
description: "Add root keys and upgrade a hail/2 record from optional signing to gradual or enforced cryptographic signing. Use only when hardening signing."
compatibility: "git, OpenSSH (ssh-keygen) or FIDO2 security key, and hail 0.2.0 or later."
---

# Harden a hail/2 record (opt-in "Pro" mode)

Do **not** run this skill during Day-1 onboarding unless the person explicitly asks for `enforced` signing or cryptographic proof.

Talk with the person in their language. Show the **Upfront Requirements Card** *before* generating any key or modifying any file.

---

## Step 0. Freshness-pinned diagnostic check (minimal context — never harden blind)

1. Capture `git -C <record-dir> rev-parse HEAD` (`record-commit`) and run `hail replay --json --repo <record-dir>` to read live `record-id`, replay health, and any `checkpoints` (usage accounting is read from `checkpoints` in `hail replay --json`, not a separate usage read command). Check `<probe>/record-pin.txt` (or `<working-dir>/record-pins.txt`) if present to confirm the pinned `record-id` matches.
2. If a `<out>/tune-report.md` from `tune-hail` already exists **and** its `<out>/tune-report.md.sha256` sidecar, `record-id`, and `record-commit` all match live git + replay, read that compact report directly (**do not** load `tune-hail/SKILL.md`).
3. If no report exists or `record-commit` is stale, check `hail.toml` and live replay counts first: if the record has unresolved void hails or replay faults (`verdict != "read"`), invoke [tune-hail](../tune-hail/SKILL.md) to fix record health before adding keys.

## Step 1. Show the Upfront Requirements Card

Present these three levels plainly so the person knows every requirement before choosing:

| Level | `record.signing` | Root keys | What it requires | Best for |
|---|---|---|---|---|
| **1. Starter (current default)** | `optional` | none | No signing keys required. Forge access + `hail check-push` guards writes. | Trying `hail/2`, fast personal or pilot setups |
| **2. Gradual Hardening** *(recommended first step)* | `optional` | 1 (or 2 at `hail init`) (`root-holder` = owner/host) | Keys required immediately ONLY for `root-holder`, team `filers`, `forge.push`/`review`/`merge` bots, and bots marked `signing-required = true`. Other people and bots enrol one by one at their own pace. | Live teams transitioning to cryptographic proof without a flag-day cutoff |
| **3. Full Enforced ("Pro")** | `enforced` | 1 (or 2 at `hail init`) (`root-holder` = owner/host) | `root-holder` is covered by `root-keys`; every *other* person needs a `first-key` (`ssh-ed25519` or `sk-ssh-ed25519@openssh.com` security key; optional `SELF-GOVERNANCE` for extra device keys); every filing bot needs its own Ed25519 signing key (`hail 0.2.0` CLI has no command yet for a filer to vouch for an unkeyed bot under `root-keys`, so an unkeyed bot cannot file in its own address in `0.2.0`); save and verify `record-id` + `first-root-keys` outside each clone. | High-trust orgs, code merge gates, untrusted multi-host / cloud fleets |

Ask the person which level they want (**Gradual Hardening**, **Full Enforced**, or **Stay on Starter for now**) — unless their request already chose a level and explicitly authorized applying it. Stop if they choose to stay on Starter.

---

## Step 2. Typed keystore & key preparation (never touch private keys in chat)

- `hail/2` accepts **`ssh-ed25519`** and hardware **`sk-ssh-ed25519@openssh.com`** keys only (never RSA or ECDSA). Manage local signing keys with `hail key --help`: `hail key new --name <name> [--purpose signing] [--algorithm ssh-ed25519|sk-ssh-ed25519@openssh.com] [--no-passphrase]`, `hail key add --name <name> --private <path>`, `hail key list [--json]`, `hail key public --name <name>`, and `hail key retire --name <name>`.
- Keep keys organized by `(purpose, algorithm)` in the local typed keystore (signing today; encryption stays separate later — never reuse a signing key for encryption).
- **Retire != Delete:** when rotating keys later, retire the public key in `GOVERNANCE` / `SELF-GOVERNANCE` and via `hail key retire` without deleting archived local key material.
- **Root-key count in `hail 0.2.0` (`define.root-keys-proven`):** Every newly added root key must sign the `GOVERNANCE` hail that introduces it. In `hail 0.2.0`, `hail send --marker GOVERNANCE` accepts **one `--key <name>`** (and `--draft-out` / `hail seal` apply only to `DECISION`, `INFORMATION`, or `ANSWER` drafts — note `hail seal <file> --key <name> --yes` runs from the record repo directory and pushes immediately). Therefore:
  - When hardening an **existing** `optional` record in `hail 0.2.0`, enrol **1 root key** via `hail send --marker GOVERNANCE --key <root-key-name>`.
  - When **2 simultaneous root keys** (active + offline backup) are required from Day 1, initialize a fresh record with `hail init <dir> --root-key <pub1-file> --sign-with <priv1-file> --root-key <pub2-file> --sign-with <priv2-file>` — or `hail init <dir> --key <name1> --key <name2>` for keys already in the local keystore (multi-root-key enrollment via `hail send` is planned for `hail 0.2.1`). Never ask for or print a private key or passphrase in chat.

## Step 3. Enrol keys via ONE superseding `GOVERNANCE` hail

1. Preview the updated `GOVERNANCE` body (keep existing `[record]`, `[people]`, `[bots]`, and `[repositories]` verbatim, and add keys in this exact TOML shape — `hail send --marker GOVERNANCE` writes `hail.toml` automatically in the same commit; never hand-edit `hail.toml` out-of-band):
   ```toml
   [record]
   # ... existing fields ...
   root-holder = "person.<owner>"
   root-keys = ["ssh-ed25519 AAAA..."]

   # Do NOT duplicate a root key in [people."<owner>".first-key] (root-keys already covers root-holder
   # for ["hail","hail-decision","hail-governance"]). For any OTHER person in enforced mode:
   [people."<other>".first-key]
   id = "<other>-first-1"
   public = "ssh-ed25519 AAAA..."
   namespaces = ["hail"]
   label = "<label>"
   added = "YYYY-MM-DD"

   # For each filing bot (under hail 0.2.0 enforced mode, every filing bot holds its own key):
   [bots."<addr>".keys]
   signing = "ssh-ed25519 AAAA..."
   namespaces = ["hail"]
   ```
2. Confirm with the person that every public key matches its holder and that no key is shared across two holders (`define.key-unique`).
3. Verify the record clone has a clean working tree (`git status --porcelain`), read the current governing `head` id and its `sha256` from `hail replay --json --repo <record-dir>`, and have the `root-holder` sign the superseding `GOVERNANCE` hail in namespace `hail-governance` (`define.root-keys-proven`). Whenever more than one signing key exists in the local keystore, always pass explicit `--key <name>` on `hail send`. Preview with `--preview` first, then file locally via `hail send --repo <record-dir> --from person.<owner> --to record --marker GOVERNANCE --header "supersedes=<head-id> <head-sha256>" --key <root-key-name> --no-push --body-file <file-outside-record>`. *(For human-sealed ordinary hails later, `hail send --draft-out <file>` + `hail seal <file> --key <name> --yes` works on `DECISION`, `INFORMATION`, and `ANSWER`.)*
4. Verify `hail check --repo <record-dir> --base origin/main --head HEAD` (which enforces `h-record-tree: filing-places` and `h-filing: filing-reads` on commits atop a pushed head; `--head HEAD` alone checks hails only and does not check tree places) and `hail replay --json --repo <record-dir>` exit `0` with all expected `keys` active **before** pushing, then push.

## Step 4. Record `first-root-keys` beside `record-id` on every clone

Tell the person (and broadcast an `INFORMATION` hail to connected seats) to save the record's immutable **`first-root-keys`** (read from the first standing `GOVERNANCE` hail that names `root-keys` per `define.pin`, since `hail replay --json` outputs `record-id` without `first-root-keys`) alongside **`record-id`** in their own reference file outside each clone (`<working-dir>/record-pins.txt`) and verify both whenever inspecting a clone (`record-id` against `hail replay --json --repo <record-dir>`, and `first-root-keys` against that first root-key `GOVERNANCE` hail). *(Note: current `hail replay` reads without an automatic CLI pin file; automatic local pin enforcement in the CLI is planned.)*

## Step 5. Optional: enrol additional personal keys

Any person with a `first-key` can add device keys (laptop, phone, hardware key) anytime via a signed `SELF-GOVERNANCE` hail without needing another `GOVERNANCE` edit.

---

## Never

- Never write a private key, passphrase, or token into any repository or hail.
- Never share one signing key between a person and a bot, or between two bots.
- Never delete an archived key file when retiring a key.
- Stop when you meet a secret (a credential, key, or token) or an undocumented security weakness: write nothing about it into reports, cards, or hails, name only the omitted class as a limit, and tell the person directly.
