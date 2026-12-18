---
name: find-drift
description: "Find prose-only rules, conflicting sources, and obsolete guidance, rank checkable rules, and write a hashed drift report. Use before releases or before pruning prose."
compatibility: "Any git repository or standalone folder (pinned by SHA-256 sums)."
---

# Find drift

Read the repository; write only the report and its hash, or the private supplement below. Commit nothing.

Write the prose of the report and the supplement, and talk with the person, in the language the person writes in;
section keys, ids, file names, front-matter keys, `find-drift` and `prune-drift` stay as written.

1. Snapshot: print `git rev-parse HEAD`, `date`, `git status --porcelain --untracked-files=all` and `git submodule
   status`. Stop if the tree is not clean, except for untracked reports and their hash files in an agreed output
   folder; ignore nothing else. Ask where to write the report (or write to an explicit output folder outside the
   repository and ask where to keep it); never write into the repository unasked. When the person names a standalone
   folder outside git, confirm the folder path, record its name, scan date, and a manifest or file-list hash in place
   of a commit id, and write outside the folder. Name every part not checked out: it bounds steps 2 to 8.
2. Sources: list the files whose text binds an agent — the agents' document and every file it names as binding,
   contributing and security guides, triage rules, seat definitions, skills, CI workflows, hooks with the scripts
   and configuration they run. Leave lookup-only files out; name them and why. Include any extra repository-relative
   paths or globs the person names for the run (never remove defaults). Name missing sources, including unmatched
   globs; list every source read with its sha256 and origin (defaults or named by the person). A rule cited to a place
   outside the repository is listed with that place, marked unreadable, and not hashed.
3. Rules: one row per obligation — one actor, one act, one condition — that a reviewer can grade alone. Combine
   repeats across files, with every source's file:line. Group by subject; give each row an id for references.
4. Enforcement: each gate, hook, test or CI step's file:line; where it runs (local hook, command run by hand,
   pull-request workflow, forge); whole or partial coverage. Write "none" where nothing refuses a break and
   "not readable" where it would live in a part you cannot read. Compare a source's enforcement claim with the code.
5. Grade on five layers, strongest first: 1 impossible to break (the forge, operating system, schema or generator
   refuses or writes it); 2 the build fails (local hook, command run by hand, or pull-request check; say whether
   required, or unknown where settings are unreadable); 3 a rule or a review; 4 a skill; 5 a style guide. Give the
   layer now and strongest reachable, how, and size (S/M/L). A promotion is to a lower number. Mark "judgement"
   where only a reviewer can decide; a judgement rule is never ranked.
6. Disagreements: the same subject stated differently between sources, or a source and its enforcing code; cite
   both by file:line. Change neither. A stale number is obsolete text, not a disagreement, unless two sources give
   different numbers; then cross-reference both lists and the affected rows.
7. Obsolete text: revoked or superseded, still written as live — cite it and what superseded it by file:line, with
   the affected rows. Dated history is not obsolete. Name it; delete nothing.
8. Breaks: from the commit log, issue trackers, PRs, and review findings only, each with a reference. A break is an act after
   the rule came into force: date the rule by the commit that wrote it, a gate by its merge onto the default branch.
   Count only what every source agrees is a break; explain exclusions. Counts are lower bounds, with their
   definition and the query or record that gives them. Search hits find candidates, not counts.
9. Rank what can be promoted — a stronger reachable layer, not judgement — by breaks, then whether a break reached
   the default branch or a release, then size. Flag rules whose breaks are their practice or that a disagreement
   touches: settle their text before their check. Top 10; the rest, including zero-break rules, in one line;
   judgement rules apart.
10. Report: write `<output folder>/drift-<date>-<short snapshot sha>.md` (date as `YYYY-MM-DD`, sha from
    `git rev-parse --short HEAD`, or `drift-<date>-<folder>.md` for a standalone folder outside git) at the agreed output
    destination outside the repository (never into the repository unasked). Begin each part with its
    heading line, exactly as written here and nothing more, in this order: `## snapshot`, snapshot sha and sources'
    hashes; `## rules`, table with a legend; `## breaks`, breaks and references; `## ranking`, top 10, rest and
    judgement rules; `## disagreements`; `## obsolete`, obsolete text; `## limits`, definitions and limits. A scoped
    run takes step 1 in full, lists and hashes only the sources it reads, and still writes all seven parts, marking
    steps 8 and 9 not run in theirs. Write its sha256 to `<file>.sha256` beside it in standard `shasum -a 256`
    format (`<64-hex>  <filename>`), never inside it. Never read
    private notes unless the person names their folder for this run; then write only a supplement there, in their
    private records under version control. Use the existing public report's snapshot sha and hash as its key: counts
    only for its existing rule ids, with private references; it may rank again privately. Add no rule or sentence to
    the public report, and never quote the supplement in it.
11. Close: in your last message, not only in the report, lead with a one-line count summary (rules audited,
    disagreements, obsolete items, zero edits made), tell the person each disagreement and each obsolete text by id
    with one line, and ask whether to track them as issues or fix them in a follow-up commit. Then name the next
    step: [prune-drift](../prune-drift/SKILL.md) records and removes history and fixes obsolete text from this report.
    It requires a git repository (it does not run on a standalone folder outside git) and needs a report whose sources
    have not changed since its snapshot, so run this skill again first if they have.

Never run a test suite, a browser or the repository's own gates, use the network, print a secret, or rule on what you
find. Open no record on a security subject and name the class left out as a limit. Stop when you meet a secret
(a credential, key or token) or find a security weakness no record already names: write nothing about it and tell
the person. A gap the repository already documents between a rule and its enforcement is drift, not a stop:
report it like any other row.
