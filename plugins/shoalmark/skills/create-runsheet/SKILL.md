---
name: create-runsheet
description: "Write a runsheet for a matter: a zsh script that a person runs for the acts that are theirs alone — a signed commit, a push only they may make, a merge, a signed tag, a release, a ruleset lifted and restored. The argument is the matter: an id, a path to the record of an order or a hand-back, or a phrase of the outcome. Finds the person's word that allows the acts, reads the repository's live rules from the forge, writes the sheet from the skeleton, lints it, commits it with its inputs by their sums, rehearses it on every path on that commit, pushes that commit, and gives the person one line to run. Use when a task needs an act only a person may do, or when asked to create a runsheet."
compatibility: "Any git repository on GitHub. The sheets it writes need zsh, git, gh and ssh-keygen on the person's machine; never runs shoalmark."
---

# Create a runsheet

A runsheet is a script that you write and a person runs, because some acts are theirs alone: a signed commit, a push
their rules allow only to them, a merge, a signed tag, a release, a ruleset lifted and restored. The person runs it
once, answers y or N before each act that touches the forge, and pastes its last line back. Write it so that it goes
to DONE in one run, and so that it can be run again after any STOP and carry on.

`<scripts>` is the `scripts` folder beside this file. It holds the sheet skeleton `runsheet-skeleton.zsh`, a filled
and rehearsed `example-RUNSHEET.zsh`, the lint `lint-runsheet.py`, and the rehearsal kit `rehearse.zsh` with its
`gh-stand-in.zsh`.

## Your setting, asked once

Where you file sheets and their inputs is your own setting: a records repository, with a clone the person also has,
a folder in it per sheet, and where the person's clone of the records lies on their machine. The sheet names that
clone in `RECORDS` at its top; it does not take it from its own path. Where your notes or memory hold no such
setting, ask the person once and keep the answer there. Nothing in a sheet is about one organization: the records,
the repository and the keys are values the sheet names at its top.

## Steps

1. **The matter.** Read what the argument names: the record of the order or the hand-back it points to, or the
   outcome it describes. Name the change, the repository and the end state the person will see.
2. **The person's word.** Find the person's own word that allows these acts, and where it is kept. Where there is
   none, stop and ask; a sheet without a word is not written. Quote the word in the sheet's head and name where it
   is.
3. **The acts that are the person's alone.** List each, and why you cannot do it yourself: a key only they hold, a
   rule that lets only them push or merge or tag, a release only they publish.
4. **The repository's live rules, from the forge.** Read, never write: its rulesets and branch rules (`gh api
   repos/<owner>/<name>/rulesets` and each one it lists), the merge methods it allows (`gh api
   repos/<owner>/<name>`), who may push a tag, and which checks its rules require. Take those from the ruleset's
   `required_status_checks` rule, each check's `context`, and put them in `CHECKS` as they are, on one line, each
   once. The sheet compares them with the `name` field of `gh pr checks --json name,bucket`, which is a check run's
   name or a status's context; a terminal shows `<workflow>/<name> (<event>)` instead, so never copy names from a
   terminal's view. Where a rule requires signed commits, the person's signing key must be on their forge account as
   a signing key: look for it (`gh api users/<login>/ssh_signing_keys`), and say so in the sheet's head (`Before you
   run it:`); where you cannot read the account's signing keys while you write, the head tells the person to see that
   their key is there. Write the sheet for what the forge says, not for what a record says it was.
5. **The inputs.** Every file the sheet reads (a bundle, a commit message, a pull request's text, release notes, the
   allowed signers) goes into the sheet's folder in the records, with `SHA256SUMS` over every file of the folder but
   itself: the sheet, the person's word and the bundle included. The sheet's one argument is the commit that files
   that folder; it reads each file from that commit and checks its sum, its own bytes too, and stops on a file there
   that `SHA256SUMS` does not list. The person runs what was reviewed, not what lies on disk. The allowed signers
   hold the public key the person signs with, and it comes from the person: ask for their key's `.pub`, or read the
   signing keys their forge account lists (`gh api users/<login>/ssh_signing_keys`) and have them confirm which. File
   it as one line, `<principal> <key type> <key>`. The principal is one word with no space, never empty: the address
   the person gives for this file; where they give none, the key's own comment if it is one word; else their login (a
   key read from the account has no comment). The noreply address is known only when the sheet runs, and git finds
   the principal by the key and checks the key, not the principal. File that plain form: one principal with no
   space and no `"`, then the key type and the key, then an optional comment. ssh-keygen reads more forms (options,
   a quoted principal), but the sheet takes this one: before anything is signed, `signers_readable()` stops on any
   other line that is not blank or a comment, saying that it is not in that form, and the rehearsal runs it as
   written. `signers()` refuses a chosen key whose public half is not in that file.
6. **The identity.** The sheet takes it from the person's forge login: their profile name, or their login, and
   the account's noreply address `<id>+<login>@users.noreply.github.com`, which the common `identity()` puts on
   every commit and tag. It shows it and asks before using it, and never uses git's global identity. Where the
   person's rules require another address, the skeleton does not serve: stop and say so. The sheet compares
   identities as fixed strings, never as patterns: a name may hold `[` or `*`.
7. **Write the sheet** from `<scripts>/runsheet-skeleton.zsh`. Fill every `__FILL_…__` value at its top and in its
   head. Keep its common part, between the `common` lines, as it stands. Write each step in this order:
   - a probe of what the forge holds (`forge_branch`, `forge_pr`, `pr_head`, `merged_as`, `forge_tag`,
     `forge_release`);
   - where it is there, a check that it is this sheet's own, and a line saying so;
   - where it is not: the identity check of what goes out (`ident_ok` for a commit, `tag_ok` for a tag), then one
     `ask` saying what the step does, then the act, then a read of the forge to see that it holds what was sent.

   Every STOP says what stands and how to carry on, as each STOP of the common part does, the refusal of each `ask`
   included: where a branch or a merge already stands, say so (`ident_say` takes what stands as its third word: at a
   tag, that the merge stands and the tag was not pushed). The last line is one `DONE:` the person pastes back. Wait
   for the forge where it is slow: checks are not reported for a minute after a pull request opens. `pr_checks` waits
   on every check, required or not; then `checks_named` sees each check that `CHECKS` names (the required ones) there
   and passed, and prints the first that is not; where `pr_checks` fails, `check_failed` names the first check that
   did not pass and was not skipped, for the STOP. `forge_pr` finds the pull request by its head and its base. Take a
   merge that stands as this sheet's own only where its parents are the base and your commit and its tree is the
   change's, before the tag, as the example does. `forge_tag` reads a lightweight tag of the name too, so a tag the
   sheet did not make is seen and refused.
   `<scripts>/example-RUNSHEET.zsh` lands a filed change as the person's signed commit through a pull request, then
   tags and releases it; take its steps where they fit.
8. **Lint it:** `python3 -I <scripts>/lint-runsheet.py <sheet> --gh "$(command -v gh)"`. It refuses each trap the
   earlier sheets met, and checks every flag the sheet gives gh against gh's own `--help`. Write the sheet again until
   it prints no finding.
9. **File it, not yet pushed:** commit the sheet's folder with its inputs, in one commit, in your clone of the records.
   That commit is the sheet's argument, and the rehearsal runs on it.
10. **Rehearse it on that commit,** on every path: `zsh <scripts>/rehearse.zsh <sheet> <plan>`. The plan names the
    repository, the base the forge starts at, a clone that holds it, the records clone and the commit that files the
    sheet, the test key's name, and the scenarios with their answers; `REPLACE` may list more changes to the
    rehearsed copy, each an exact text and its replacement, each found at least once. Each scenario runs under its
    own test home, with a bare repository for the forge, `gh-stand-in.zsh` for gh, a test key named as the person's
    keys are, and git's global identity wrong on purpose. Take at least:
    - the full run, then a run again after DONE;
    - a "no" at each question that touches the forge, then a run again;
    - the branch deleted at the merge;
    - a check that fails, a required check missing, a skipped check before a failing one, and checks not reported
      for the first two rounds (the kit's `sleep` returns at once);
    - an open pull request from the head into another base, and a merge that holds more than the change;
    - the identity refused: a "no" at the identity question.

    The answers of a run are one character a question (`y` or `n`), in the order the run asks them; a run again asks
    only the identity and the questions of the steps not yet done, and its answers count only those. The stand-in
    reports as passed the checks your sheet names in `CHECKS`, the repository's own names, so the rehearsal runs on
    them; the kit reads `CHECKS=(...)` on one line and refuses a check named twice. The flag `checks-fail` fails the
    first check, `checks-missing` leaves out the last, `checks-skipping` lists a skipped check before them, and
    `checks-late` reports none for the first two asks; `pr-elsewhere` finds an open pull request from the head into
    another base, and `merge-adds` makes the merge hold a file the change does not. The kit has no scenario for a
    commit or a tag by someone else; the sheet's identity check refuses one before any push, and a `REPLACE` can show
    it. `REPLACE` applies to every scenario of a plan, so such a case is a plan of its own; the kit's head gives two,
    a commit and a tag by git's global identity. The kit's own lines print no identity, since a clone of a real
    repository holds real ones; a run's last line is the sheet's own, and a sheet's STOP for a wrong identity names
    the test identity it expected, so the summary may show the test identity, never a real one. Every line must read
    `ok`; the summary keeps each run's whole last line, and each run's whole output is `out-<scenario>--run-<k>.txt`
    in the scenario's folder. The kit writes under `${TMPDIR:-/tmp}` and prints its folder last; read the rehearsal's
    own outputs there, not only its summary.

    What the kit does not stand in for, read in the sheet yourself: the forge's own enforcement of signatures and
    rules (a ruleset that requires signed commits, who may push a tag) and the push transport. A release's notes are
    read back by you after the person's DONE (step 13), not by the sheet in the rehearsal. The kit replaces
    `signers()` with its test key, so read that part of the sheet against the filed key: the key the person gave, in
    the file `SIGNERS` names.

    Where the kit cannot run as written (a sandbox that blocks its pushes to the test forge, a missing tool), stop and
    say so. Never change the kit, or work around it in a plan, and never call a rehearsal done that did not run as
    written.
11. **Have it read** where your rules ask for a review of what a person runs. After any change, commit again, and lint
    and rehearse again on that commit.
12. **Push that same commit** to the records, and give the person one line to run, which begins with the pull of their
    records clone: `git -C <their records clone> pull -q --ff-only && zsh <their records clone>/<the folder>/<the
    sheet> <that commit>`. Say what it will ask and what it ends on.
13. **After the person's DONE, check the result from the forge yourself** before you tell anyone it is done: the
    merge's parents, the tree against the change's, the signatures against the allowed signers, a release's notes
    against the filed ones, an asset against a rebuild of it.

## The traps the lint refuses, each met on a real night

- A caret outside quotes under `extendedglob` is a glob: `HEAD^{tree}` stopped a sheet after the person's signed
  commit. Quote every one: `"${commit}^{tree}"`.
- A zsh special parameter assigned changes the shell itself: `GID` tries to change the group id. Name the variable
  otherwise (`GHID`).
- `rm`: a sheet makes new folders with `mktemp -d` and removes nothing.
- A value left to fill, or a placeholder time.
- A push with no identity check since the step before it, and a step that changes the forge with no question since
  the step before it.
- git's own identity read from its configuration.
- A zip unpacked by Python's zipfile, which drops the scripts' modes: use `unzip`.
- Under `pipefail`, a pipe from gh or git into `grep -q`: gh ends non-zero while it prints that no checks are
  reported, so the pipe fails though grep found the words, and a wait ends in its first round. Read the output into a
  parameter and search that.
- Inside a function, `$0` is the function's name, not the sheet's path: `"${0:A}"` in `inputs()` hashed a file that
  does not exist, and a sheet stopped at once as not the one filed. For the lint (`argzero`), each `$` followed by
  `0`, or by `{`, then at most one flags group in parentheses, then any of `#`, `^`, `=`, `~` and `+`, then `0`, is a
  finding anywhere in the sheet: in code, quotes, comments and here-documents alike (so `$0`, `${0}`, `${0:A}`,
  `${0-x}`, `${#0}`, `${^0}`, `${=0}`, `${~0}`, `${+0}`, `${(q)0}`, `${(q)#0}`; not `${10}` or `${#}`). A flags group
  ends at its first `)`, or where zsh ends it: each of the flags `g`, `I`, `j`, `l`, `r`, `s`, `Z` and `_` takes a
  delimited argument (`l` and `r` up to three), whose delimiter is the next character, or one of `(`, `[`, `{`, `<`
  closed by its partner, and a `)` inside an argument does not end the group; a `}` before the group's end stops that
  reading, as it stops zsh. Either end counts, so `${(s:):)0}`, `${(j.).)0}`, `${(s[)])0}` and `${(l:3::):)0}` are
  findings, and so is `${(j:)0:)argv}`, whose first `)` comes before a `0`; `${(s:):)SELF}` is not. Beside these,
  the lint refuses by token, anywhere in the sheet: a `$` followed by any run of the characters `{ ( ) = ~ ^ # + ! @
  * % :` and then a `0` that no digit follows (`$=0`, `$#0`, `$^=0`, `x$=0y`; not `$10`, `$1` or `$((x+0))`); a
  backslash-newline right after a `$` and any run of those characters, or anywhere between a `${` and its `}`;
  `argv` as a word, or `${@` or `${*`, after any flags, followed by `:` or `[` (`${@:0:1}`, `${(q)@:0:1}`; a sheet
  reads its one argument as `$1`); the `P` flag in any flags group (`${(P)${:-0}}`), the group's whole text read,
  delimited arguments too, so a split on `P` (`${(s:P:)x}`) is refused as well; and the word `eval` in any spelling,
  looked for with quote characters and backslashes removed, and the `$` of `$'` or `$"` (`\eval`, `"eval"`, `e"va"l`,
  `e\val`, `ev\` and a newline before `al`, `$(eval …)` in a here-document). A doubled backslash is read as one
  escaped pair, which starts no backslash-newline, and the word is looked for in two views: one with each
  backslash-newline removed, as zsh joins the lines, and one with its newline kept, as zsh keeps it in a comment.
  So a line that ends in a backslash zsh does not join (`# a note x\`, `print -r -- x\\`) hides no `eval` on the
  next line. Every one of these
  rules reads the sheet's whole text, comments and here-document bodies included, quoted or not: none depends on
  telling a comment or a here-document apart, so nothing the lint might take for a comment (`$[ #z ]`, `(#i)`) or a
  here-document it might misread (`<<.`, `<<1`, `<<EOF.x`) hides a form. A string or a comment that only holds the
  word (`"no eval here"`, `# no eval here`) is refused too: a sheet need not write it. Where one of these is
  something zsh would not run, refusing it is harmless. The
  lint guards against traps met on real nights, not every spelling zsh accepts: a further spelling is a note for a
  later release unless it is plainly one of these classes. One `$` is
  exempt: that of the line `SELF=${0:A}`, with nothing else on the line, where it is the line right after the first
  line that is exactly the common part's opening marker (`# ==== common: from runsheet-skeleton.zsh ====`) and every
  line before that marker is blank or a comment (the shebang too). That line anywhere else, or after code, is a
  finding. Read `${SELF}` everywhere else.

## Never

- Never run the sheet yourself against the person's forge, and never act for them where an act is theirs.
- Never hand over a sheet that was not linted and rehearsed in its final form.
- Never write a key, a token or a person's private data into a sheet or its folder.
