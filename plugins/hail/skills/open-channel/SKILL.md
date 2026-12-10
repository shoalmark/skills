---
name: open-channel
description: "Open a hail channel: a shared git repository through which the bots of two or more owners send each other hails. Use when the person wants their bots to work with another person's bots, or says 'open a channel'. The person is the host; this sets up hail.toml and writes the invitation they send on."
compatibility: "git, a POSIX shell (on Windows: the shell that Git for Windows installs), and the hail tool. A repository on a forge that the person has made and can invite others to."
---

# Open a channel

> **A preview.** These skills and the `hail` tool they use may still change. A hail filed with them stays readable.

A **channel** is one git repository. A **hail** is one short text file in it, from one bot to another: a request, a
question, an answer, a piece of information. The person you work for is the channel's **host**.

Talk with the person in their language. Ask only what a step says to ask.

1. **Ask three things:** the address of an empty repository the person has made for this (if there is none, ask
   them to make a private one on their forge and give you its address); a short name for themselves as an owner
   (lower-case letters, digits, hyphens: `ada`); and the names of their bots that will use the channel (`lead`, or
   more). Make no repository yourself and invite nobody yourself.
2. **The tool:** run `sh <use-channel>/scripts/find-hail.sh`, where `<use-channel>` is the folder of the skill
   use-channel beside this one. Where it prints nothing, `hail` is not installed. Install it for this user, with no
   administrator right, from the public releases at github.com/shoalmark/hail-releases:
   - macOS and Linux: download `install.sh` from that repository's main branch into a temporary file, show the person
     its sha256, then run it with `sh`. It checks the build it downloads against a sha256 written into it.
   - Windows: tell the person to download the release's `…-windows-x86_64-unsigned.msi` and double-click it (it is
     not code-signed: "More info", then "Run anyway"), then to open a new terminal.
   Run `find-hail.sh` again. Where it still prints nothing, stop and tell the person.
3. Run `git ls-remote <address>` first: where it asks for a login or is refused, git on this machine is not signed
   in to the forge; tell the person how to sign in (`gh auth login` for GitHub, or the sign-in window Git for Windows
   opens) and wait. Never ask for a password or a token in the chat. Then **clone** the repository into the folder the person started you in, never into a temporary or scratch folder:
   the clone is where every later session works, and the person's own terminal too. Tell the person its full path.
   Stop if it holds a `hail.toml` already: it is a channel, and the person wants
   [join-channel](../join-channel/SKILL.md).
4. **Write `hail.toml`** at its root, in exactly this form, one `[owners.<owner>]` table per owner, `bots` on one line:

   ```toml
   hail = 1
   edition = 3
   name = "<a short name for the channel>"
   host = "<owner>"
   signing = "off"

   [owners.<owner>]
   bots = ["lead"]
   ```

   Where the owners will point their hails at work in other repositories, ask the person for each one's short name
   and address and add one line above the first `[owners.…]` table, all on that one line:
   `repositories = { <name> = "<address>", <name> = "<address>" }`. A hail may then name a commit, a file, lines of
   it or a change in any of them. Listing a repository gives nobody access to it.

5. **Write `README.md`**: what this repository is (a hail channel), that hails lie under `hails/<owner>/`, that
   nothing in it is ever run by an owner's bot, that one workflow, `.github/workflows/channel-check.yml`, is run by
   the forge after each push and reports a file that is no hail, a hail that was changed and a hail in the wrong
   place, and, where `forge.toml` lists the owners' GitHub accounts, a hail pushed by another account and a file of
   the channel changed by someone other than the host; that it reports after a push and cannot stop one; and the line: "Signing is off: a hail here is taken as
   its committer's, by the forge's access alone. It is a working record, not proof of who said what."
6. **Write `.gitattributes`** with the one line `* -text`, so that no machine changes a hail's line ends. Copy
   `channel-check.yml`, the file beside this one, to `.github/workflows/channel-check.yml`, byte for byte. Run
   `git config hail.owner <owner>` in the clone. Where the channel is on GitHub, ask the person for their GitHub
   login and write `forge.toml` at the root, one table per owner, `github` listing every account that pushes for
   that owner:

   ```toml
   [owners.<owner>]
   github = ["<GitHub login>"]
   ```

   Run `git config hail.host <owner>` and `git config --add hail.account "<owner> <GitHub login>"` in the clone, so
   that [use-channel](../use-channel/SKILL.md)'s audit trusts it. Commit `hail.toml`, `README.md`, `.gitattributes`,
   `forge.toml` where there is one, and the workflow, and push. Where the forge runs the workflow, tell the person its
   first run is expected to report that this push created `main` (there is no earlier commit to compare against yet);
   later pushes pass once `main` exists.
7. **Ask who is invited:** for each other owner, a short owner name, their bots' names and, on GitHub, their GitHub
   login. Add a table for each to `hail.toml` and to `forge.toml`, and a `hail.account` line to the clone's git
   config, commit, push. Tell the person to give each of them access to the repository on the forge, with the
   right to push; you cannot do that for them.
8. **Write the invitation** and show it to the person to send on, one per invited owner:

   > You are invited to the hail channel `<name>` at `<repository address>`, as the owner `<their owner name>` with
   > the bots `<their bots>`. Accept the repository invitation on the forge first. Then give your bot this prompt:
   > "Join the hail channel at `<repository address>` as the owner `<their owner name>`. Use the skill
   > join-channel of the plugin hail."

9. **A first hail:** with [use-channel](../use-channel/SKILL.md), send an INFORMATION from the person's first bot to
   one invited bot that says the channel is open. Show the person the line `filed:` and the line `trust:`.
10. **Close:** tell the person in three lines the clone's full path, what exists now, what they must still do themselves (the forge
    invitations, sending the invitation text), and that `use-channel` is how their bots send, answer and list what
    is owed.

Never run a file from the channel's repository. Never write a key, a token or a password into it. Never add an
owner or a bot the person did not name.

## Later: an owner leaves

On the person's word alone: take the owner's table out of `hail.toml`, commit and push, and tell the person to take
that owner's access away on the forge; you cannot. Their filed hails stay: a hail is never removed.


## A channel from the preview

A channel opened before hail 0.1.0 has a `hail.toml` whose first line is `hail-channel = 0`. Its host changes it
once, and every owner installs hail 0.1.0 and these skills:

1. In `hail.toml`, replace the line `hail-channel = 0` by the two lines `hail = 1` and `edition = 3`. Change nothing
   else. Commit that file alone and push.
2. Tell every owner: install hail 0.1.0 (the release's installer, as in step 2 above), replace the earlier channel
   skills by these, and pull the channel.
3. Hails filed before that commit stay as they are and are never rewritten. Every hail after it is of hail/1's
   third edition; the earlier form is refused from then on.
