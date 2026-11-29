---
name: install-hook
description: "Install hail's pre-push hook in a clone of a hail channel: before a push leaves the machine, every hail it adds is checked by the hail program under the channel's own settings, and a hail that does not pass stops the push. Use when the person wants their clone of a channel guarded, or says 'install the hail hook'."
compatibility: "git, a POSIX shell (on Windows: the shell that Git for Windows installs), and hail 0.1.0 or later. A clone of a channel whose hail.toml is of hail/1's third edition."
---

# Install the pre-push hook

> **A preview.** These skills and the `hail` tool they use may still change. A hail filed with them stays readable.

The hook is one file, `scripts/pre-push` beside this one. Git runs it in a clone each time that clone pushes. It
checks every hail the push would add, with the `hail` program and the `hail.toml` of the commit that adds the hail.
Where one does not pass, nothing is pushed, and the hook prints the program's own line for what to change.

It guards one clone on one machine. It reads; it writes nothing into the repository; it reaches no network. It
checks hails that go out, not hails that come in. It is no proof of who wrote a hail. A person who wants to push
past it can delete it: it is a guard against mistakes.

## Steps

1. Work in the clone of the channel: the folder that holds `hail.toml`. Where that file's first line is
   `hail-channel = 0`, stop: the channel is of the preview, and its host changes it first
   (open-channel, "A channel from the preview").
2. Find the hooks folder: `git rev-parse --git-path hooks`. Where a file `pre-push` is already there, **do not
   replace it**. Show the person its first lines and ask. Where they say to keep both, stop and tell them the two
   must be joined by hand; where they say to replace it, move the old one to `pre-push.before-hail` in the same
   folder first.
3. Copy `scripts/pre-push` to that folder as `pre-push`, byte for byte, and make it executable
   (`chmod +x`; on Windows the copy is enough). Copy `policy.toml` from the use-channel skill's `scripts`
   folder to the same folder as `hail-policy.toml`: with it the hook also refuses a hail that holds what looks like
   a key, a token or a password.
4. Where the hails of this channel name other repositories (a `repositories` line in `hail.toml`), the clone must
   know where each one lies on this machine: `git config --get-all hail.map` shows what it knows already. For each
   one missing, ask the person where their copy lies; where they have none, clone it into a folder beside the
   channel's clone and tell them where. Then, once for each: `git config --add hail.map <name>=<its folder>`.
   Where `hail` is not on the PATH: `git config hail.bin <its full path>`.
5. **Prove it, both ways, and show the person both results:**
   - Run `git push --dry-run` in the clone. The hook answers `hail pre-push: pass (… checked by hail <version>)`.
   - Tell the person the hook's refusal looks like this, from its own text: `hail pre-push: refused: <file> … does
     not pass:` and below it the line to change. Do not file a wrong hail to show it.
6. Tell the person: where the hook is (the full path), that it runs on every push from this clone, that it is removed
   by deleting that one file, and that every other clone of the channel needs its own.

## When it refuses

Read its lines to the person as they stand. The usual three:

| It says | Do |
|---|---|
| `<file> … does not pass:` and a line | take the commit back (`git reset --soft HEAD~1`, then remove the file), send the hail again by the use-channel skill, corrected as the line says |
| `… names the repository <name>, and this clone does not know where it is` | run the `git config --add hail.map …` line it prints, with the folder; push again |
| `the hail program was not found` or `is an earlier build` | install hail 0.1.0 or later, or set `hail.bin`; push again |

Never pass `--no-verify` to get a push through, and never edit the hook to make it pass.
