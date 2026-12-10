# shoalmark skills

[Deutsch](README.de.md)

Eight agent skills from [shoalmark](https://github.com/shoalmark/shoalmark), packaged as two plugins for Claude Code
and Codex: shoalmark for repository drift and proof audits, and hail for shared channels.

The current release is `v1.2.0`.

## The skills

- **find-drift** finds every place in a repository where an agent could drift off track: rules kept only as prose,
  sources that disagree, and obsolete text that still reads as live. It ranks what can become a check. It reads the
  repository and writes one report and its hash. Use it before a release or before pruning prose.
- **prune-drift** prunes recorded history from comments and unread docstrings in tracked code, using find-drift's
  report and a proof that the code stays the same. It records missing reasons first, lists rules that could become
  checks, and fixes obsolete or conflicting prose only where a superseding source settles it. It works on a new
  branch. Use it after find-drift.
- **find-unproven** finds what a repository proves and what it still assumes across the four pillars of verification —
  executable contract and golden vectors, formal proofs and executable model oracle, dual-implementation parity, and
  hostile-world boundaries — and exposes proof cheats, skips and faithfulness gaps using its read-only scanner. For
  multi-repository protocols, pass local companion checkouts with `--with <role>=<path>` (such as `spec`, `vectors`
  and `proofs`) to cross-check pins, contract code coverage, vector wiring and formal proofs offline. It reads the
  repository and writes one report and its hash. Use it before locking a specification, cutting a release, or deciding
  what to prove next.
- **prove-unproven** closes one unproven gap or proof cheat from find-unproven's report on a new branch, in strict
  Pillar 1 to 4 order, with an offline kill-proof check (proving each new check catches a planted fault), Lean
  non-vacuity and axiom audits, two-seat review discipline, and a mechanical delta gate (`check_delta.py`) that blocks
  new cheats, deleted proof assets and edits to read-only `--with` companions. Use after find-unproven.

- **open-channel** opens a shared git channel and prepares invitations for the host to send.
- **join-channel** joins an existing channel from its invitation and sends a first hail.
- **use-channel** sends and answers hails, lists what is new and owed, and watches a channel when asked.
- **install-hook** installs a pre-push hook that checks outgoing hails and refuses those that do not pass.

## Three groups

- **Works-anywhere skills** live in `plugins/shoalmark/`. They work in any git repository, read `shoalmark.toml` when
  the repository has one, and never run shoalmark. The two drift skills and the two proof skills are in this group.
- **Needs-shoalmark skills** go into a separate plugin, made with its first such skill. Each starts by finding the
  repository's pinned copy of shoalmark and running its `--version` and `--check`. There is no such skill yet.

- **Needs-hail skills** live in `plugins/hail/`. The four channel skills need git, a POSIX shell (Git for Windows
  supplies one on Windows), and the `hail` program, 0.1.0 or later, from
  [shoalmark/hail-releases](https://github.com/shoalmark/hail-releases).

## The hail preview

The `hail` skills plugin (`hail-skills 0.2.0`) is a preview. Three blind runs on macOS tried earlier copies of these
skills. The copy published here changed after them. In CI, twenty-two cases run its send script and its pre-push hook
on Linux, macOS and Windows, and seventy-three cases run its channel-check workflow, push-log audit, owed/new/address
scripts and session-start catch-up on Linux and macOS. The skills have not been tried on a channel moved from the
earlier preview.

## Install and pin

Each plugin has its own version in both manifests: `shoalmark` stays at `1.0.0`; the `hail` skills plugin
(`hail-skills`) is at `0.2.0` (separate from the `hail` CLI version). The marketplace release is `v1.2.0` and serves
both plugins. These versions are separate from the shoalmark
program's version; shoalmark's Skills page names the marketplace tag each shoalmark release pins. An install
pinned to the release's tag stays on that release
([Release a new version](https://code.claude.com/docs/en/plugins/host-marketplace#release-a-new-version)).

**Claude Code:**

```text
/plugin marketplace add shoalmark/skills@v1.2.0
/plugin install shoalmark@shoalmark
/plugin install hail@shoalmark
```

**Codex:**

```text
codex plugin marketplace add shoalmark/skills@v1.2.0
```

Then restart the ChatGPT desktop app, open the Plugins Directory, choose the shoalmark marketplace and install
shoalmark, hail, or both from it
([Build your own curated plugin list](https://developers.openai.com/plugins/build/plugins#build-your-own-curated-plugin-list)).

If you installed the plugin from shoalmark 0.20.2, its marketplace is also named shoalmark. In Claude Code, the add
command above replaces it in place. In Codex, first remove it with the command below, then add the marketplace as
above.

```text
codex plugin marketplace remove shoalmark
```

## Use

- **Claude Code:** `/shoalmark:find-drift`, `/shoalmark:prune-drift`, `/shoalmark:find-unproven`,
  `/shoalmark:prove-unproven`, `/hail:open-channel`, `/hail:join-channel`, `/hail:use-channel` and
  `/hail:install-hook`.
- **Codex:** type `$` to mention a skill: `$find-drift`, `$prune-drift`, `$find-unproven`, `$prove-unproven`,
  `$open-channel`, `$join-channel`, `$use-channel` and `$install-hook`
  ([How ChatGPT and Codex use skills](https://developers.openai.com/codex/skills#how-codex-uses-skills)).

The drift report and its conversation follow your language: that of shoalmark's Board, `lang` in the repository's
`<tracker folder>/brand/labels.yaml`, where that file sets a valid one; else the language you write in. The report's
section keys and its ids stay English. The skills read only that file, so where the Board takes `lang` from the
`brand/labels.yaml` beside the vendored `shoalmark.py` or from `~/.config/shoalmark/labels.yaml`, the report's
language can differ from the Board's.

## Copy the skills without the plugin

Copy the folders under `plugins/shoalmark/skills/` (`find-drift/`, `prune-drift/`, `find-unproven/`, `prove-unproven/`)
side by side into one skills folder: prune-drift links to find-drift by a relative path and runs its own
`prose_only.py`, find-unproven runs its own `scan_pillars.py`, and prove-unproven links to find-unproven by a relative
path and runs `check_delta.py` against `find-unproven/scan_pillars.py`.

For hail, the release's `hail-skills-0.2.0.zip` contains exactly `plugins/hail/skills/`. Copy its four skill folders
side by side into one skills folder, keeping their scripts and other files with them. They need the hail program
as described above.

- **Codex:** `.agents/skills/` in the repository, or `$HOME/.agents/skills` in your home folder
  ([Where Codex loads local skills](https://developers.openai.com/codex/skills#where-to-save-skills)).
- **Claude Code:** `.claude/skills/` for one project, or `~/.claude/skills/` for your personal skills
  ([Choose where skills load](https://code.claude.com/docs/en/skills#choose-where-skills-load)).

Copied skills carry no plugin prefix, so Claude Code runs them as `/find-drift`, `/prune-drift`, `/find-unproven`,
`/prove-unproven`, `/open-channel`, `/join-channel`, `/use-channel` and `/install-hook`.

## More

- [SECURITY.md](SECURITY.md) to report a vulnerability, and [CHANGELOG.md](CHANGELOG.md) for changes.

## Licence

`Apache-2.0 OR MIT`, at your option: [LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT), [NOTICE](NOTICE).

## Where these skills come from

These skills come from shoalmark. *A workbench for your agents. Your decisions on record.* For one person in charge
and their agent fleet. See where the work stands, what waits for your word, and what the next session picks up. Your
agents keep that record in your repository; your decisions go into it as your own commits, beside the evidence behind
the work.

- [Why shoalmark?](https://shoalmark.tools/why-shoalmark.html)
- [Set up in ten minutes](https://shoalmark.tools/setup.html)
- [shoalmark's repository](https://github.com/shoalmark/shoalmark)
- [Send feedback](https://shoalmark.tools/feedback)
