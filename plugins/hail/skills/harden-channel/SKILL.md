---
name: harden-channel
description: "Add root keys and upgrade a hail/2 record from optional signing to gradual or enforced cryptographic signing. Use only when hardening signing."
compatibility: "git, OpenSSH (ssh-keygen) or FIDO2 security key, and hail 0.2.4 or later."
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
| **2. Gradual Hardening** *(recommended first step)* | `optional` | 1 or more (`root-holder` = owner/host) | Keys required immediately ONLY for `root-holder`, team `filers`, `forge.push`/`review`/`merge` bots, and bots marked `signing-required = true`. Other people and bots enrol one by one at their own pace. | Live teams transitioning to cryptographic proof without a flag-day cutoff |
| **3. Full Enforced ("Pro")** | `enforced` | 1 or more (`root-holder` = owner/host) | `root-holder` is covered by `root-keys`; every *other* person needs a `first-key` (`ssh-ed25519` or `sk-ssh-ed25519@openssh.com` security key; optional `SELF-GOVERNANCE` for extra device keys); every filing bot holds its own Ed25519 signing key **or** (in `org` records for non-direct-only hails) is vouched by a team filer via `hail send --by <filer> --key <filer-key>` (`define.vouched` / `define.signed-directly`); save and verify `record-id` + `first-root-keys` outside each clone. | High-trust orgs, code merge gates, untrusted multi-host / cloud fleets |

Ask the person which level they want (**Gradual Hardening**, **Full Enforced**, or **Stay on Starter for now**) — unless their request already chose a level and explicitly authorized applying it. Stop if they choose to stay on Starter.

---

## Step 2. Typed keystore & key preparation (never touch private keys in chat)

- `hail/2` accepts **`ssh-ed25519`** and hardware **`sk-ssh-ed25519@openssh.com`** keys only (never RSA or ECDSA). Manage local signing keys with `hail key --help`: `hail key new --name <name> [--purpose signing] [--algorithm ssh-ed25519|sk-ssh-ed25519@openssh.com] [--no-passphrase]`, `hail key add --name <name> --private <path>`, `hail key list [--json]`, `hail key public --name <name>`, and `hail key retire --name <name>`.
- Keep keys organized by `(purpose, algorithm)` in the local typed keystore (signing today; encryption stays separate later — never reuse a signing key for encryption).
- **Retire != Delete:** when rotating keys later, retire the public key in `GOVERNANCE` / `SELF-GOVERNANCE` and via `hail key retire` without deleting archived local key material.
- **Multiple root keys (`define.root-keys-proven`):** Every newly added root key must sign the `GOVERNANCE` hail that introduces it. In `hail 0.2.1`+, pass repeatable `--key <name>` on `hail send --marker GOVERNANCE` (one `--key` per new root key — e.g. active + offline backup — or on a fresh record via `hail init <dir> --key <name1> --key <name2>`). Never ask for or print a private key or passphrase in chat. On Unix, `hail 0.2.3`+ passes `SSH_ASKPASS` and `SSH_ASKPASS_REQUIRE` to `ssh` and `ssh-keygen` for a key's passphrase without a terminal. *(For human-sealed ordinary hails in `hail 0.2.4`+, `hail send --draft-out <file>` + `hail seal <file> --key <name> --yes` accepts all nine person markers — `DECISION`, `INFORMATION`, `ANSWER`, `WILCO`, `DONE`, `DECLINED`, `QUESTION`, `REQUEST`, and `STOP` — runs send's `again`/`held`/`stop` guards and receipt `owed_by` checks at draft time before signing, and pushes from the record directory; `hail seal` takes no `--again` or `--past-stop`, so send deliberate repeats with `hail send --again` and note that persons are never held by a `STOP`.)*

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

   # For each filing bot with its own key (keyless team bots in org records can instead be vouched via --by <filer> --key <filer-key>):
   [bots."<addr>".keys]
   signing = "ssh-ed25519 AAAA..."
   namespaces = ["hail"]
   ```
2. Confirm with the person that every public key matches its holder and that no key is shared across two holders (`define.key-unique`).
3. Verify the record clone has a clean working tree (`git status --porcelain`), and have the `root-holder` sign the superseding `GOVERNANCE` hail in namespace `hail-governance` (`define.root-keys-proven`). Whenever more than one signing key exists in the local keystore, always pass explicit `--key <name>` on `hail send` (repeating `--key` for each newly added root key). Preview with `--preview` first, then file locally via `hail send --repo <record-dir> --from person.<owner> --to record --marker GOVERNANCE --supersedes <head-id> --key <root-key-name> [--key <backup-root-key>] --no-push --body-file <file-outside-record>` (on `hail 0.2.4`, `--supersedes <id>` resolves `<id> <sha256>`, and omitting `--supersedes` on `GOVERNANCE` auto-fills the current governing head). *(For human-sealed ordinary hails later, `hail send --draft-out <file>` + `hail seal <file> --key <name> --yes` works on all nine person markers: `DECISION`, `INFORMATION`, `ANSWER`, `WILCO`, `DONE`, `DECLINED`, `QUESTION`, `REQUEST`, and `STOP`.)*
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
