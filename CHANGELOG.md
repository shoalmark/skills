# Changelog

## 1.2.0 — 2026-12-10

### hail 0.2.0

- The channel check reads `hail.toml` and a new, optional `forge.toml` with Python's TOML parser. Where `forge.toml`
  lists each owner's GitHub accounts, it reports a hail pushed by another account and a channel file changed by
  someone other than the host. It also reports a forced push, a created or recreated `main`, a rewritten history, a
  commit before the push that is no ancestor of it, and the immediately preceding push asking GitHub to skip its run.
  Addresses compare as exact strings (fixing regex matching, `grep` option injection, pathname expansion, and empty
  `to` entries), and a hail must lie directly in its owner's folder. A channel without `forge.toml` keeps working,
  with a notice.
- use-channel: `audit.sh` checks GitHub's own push log against accounts kept in the clone's git config, which no push
  can change. `catch-up.sh` pulls, lists what is owed and new without remembering it, checks the hail program's
  version and runs the audit; with `--claude-hook` it prints a Claude Code SessionStart hook's JSON.
- open-channel writes `forge.toml` and notes that the first run creating `main` reports no prior commit; join-channel
  asks the person to confirm the accounts outside the channel.
- `hail_cases.sh` takes only the first line of `hail --version`, keeping the summary on one line with hail 0.1.1.
- `test_channel_check.py` (46 cases of the template's script, as GitHub reads it) and `test_catch_up.py` (20 cases
  with stand-ins for gh and hail) run in CI on ubuntu and macOS. The release includes `hail-skills-0.2.0.zip` for
  copying the skills.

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
