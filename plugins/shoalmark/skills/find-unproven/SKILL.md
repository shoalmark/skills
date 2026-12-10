---
name: find-unproven
description: "Find what this repository proves and what it still assumes across the four pillars of verification — executable contract and golden vectors, formal proofs and executable model oracle, dual-implementation parity, and hostile-world boundaries — and expose proof cheats, skips and faithfulness gaps. Reads the repository; writes one report and its hash in the tracker folder's evidence/proofs/, or where it is told when there is no tracker folder. Use before locking a specification, cutting a release, or deciding what to prove next."
compatibility: "Any git repository. Uses shoalmark.toml when present; never runs shoalmark."
---

# Find unproven

Read the repository; write only the report and its hash. Commit nothing. Prose and RFC-style documents are
generated renderings for people, never a verification pillar: a rule or invariant counts as proven only where
an executable artifact, machine-checked proof, cross-implementation check, or boundary harness backs it.

Write the report's prose, and talk with the person, in their language: `lang` in this repository's `<tracker
folder>/brand/labels.yaml`, read from no other place, where its value fully matches
`[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*`; where there is no such file, line or value, the language the person writes
in; section keys, ids, file names, front-matter keys, `find-unproven` and `prove-unproven` stay as written.

1. Snapshot: print `git rev-parse HEAD`, `date`, `git status --porcelain --untracked-files=all` and `git submodule
   status`. Stop if the tree is not clean, except for untracked reports and their hash files in `<tracker
   folder>/evidence/proofs/`; ignore nothing else. The tracker folder is `tracker_dir` in `shoalmark.toml`, or
   `docs/work-tracker` where the file sets none. Without `shoalmark.toml`, ask where to write; never write into the
   repository unasked. When the person names a standalone package or folder outside git, confirm the folder path,
   record its name and scan date in place of a commit id, and ask where to write. When the person names local
   companion repositories or folders (`spec`, `vectors`, `proofs`, `reference`, `impl`, or `companion`), print
   `git rev-parse HEAD` and `git status --porcelain --untracked-files=all` for each git companion too, stop if a git
   companion is dirty unless they ask to scan a non-git folder, and never write into any companion. Name every part
   not checked out or not locally present: it bounds steps 2 to 9.
2. Scan: run `python3 -I <this skill folder>/scan_pillars.py HEAD` (or `--path <folder>` for a named folder outside
   git), adding `--with <role>=<path>` (or `<path>@<rev>` for a git commit) for every named local companion. Where
   the primary repository holds an external pin file (such as `CONTRACT.toml` or `PINS.toml`) and no companion was
   passed, ask once whether local checkouts are available to attach with `--with`; otherwise proceed single-repo and
   name the uninspected external repositories in `## limits`. Keep the scanner's full inventory: detected contracts,
   vector suites, planted-fault candidates, Lean toolchains and theorems, `#print axioms` audits, executable oracles,
   skip files, purity lints, fuzz targets, boundary tests, companion inventories, cross-repo pin/code/vector/proof
   checks, unfollowed symlinks, untraversed submodules, unreadable files, and every SHA-256 it prints. Never rely on
   the scanner's counts alone; inspect the flagged files directly by `file:line` before grading.
3. Scope: list every distinct subsystem, crate, package, specification, or tool in the repository and decide which
   of the four pillars apply to it, with a one-line reason:
   - **All four pillars:** protocol specifications, state machines, parsers of untrusted input, cryptographic or
     authorization verifiers, consensus/replay engines, and ledger invariants.
   - **Pillars 1 and 4:** thin I/O or VCS adapters, CLI wrappers, and single-implementation utilities with an
     external boundary.
   - **Out of scope:** static documentation, UI layout, and build glue; name them and why so nothing is left silent.
4. Pillar 1 — Executable contract and golden vectors (eliminates spec ambiguity): for each in-scope component,
   inspect whether its rules live in machine-readable contracts or only prose, whether golden vectors cover both
   positive and negative cases (each error code bound by a minimal input), whether planted-fault or mutation checks
   prove the vectors actually catch broken rules, and whether external specs, vectors, and CI actions are pinned by
   immutable commit or content hashes. Flag any prose-only rule with no binding vector.
5. Pillar 2 — Formal proofs and executable model oracle (eliminates broken invariants): where formal proofs exist
   (such as Lean 4 kernels), inspect `lean-toolchain` (pinned vs floating), dependencies (minimal trusted base vs
   heavy libraries), and every proof file. Separate real structural or inductive theorems from 1-line definitional
   checks (`rfl`/`trivial`) and finite `decide` witnesses — never count definitional sanity checks as deep proofs.
   Check whether `#print axioms` covers the exported theorems with zero `sorry`, `admit`, custom `axiom`, or
   `native_decide`. Assess **model faithfulness** explicitly: do the proofs model multi-step and interleaved
   behaviors faithfully, or only simplified single-step abstractions? Check whether a compiled executable oracle
   runs the proved definitions directly against Pillar 1's golden vectors; if not, record the model-to-spec
   faithfulness gap clearly.
6. Pillar 3 — Dual-implementation parity (eliminates implementation drift): check whether two independent
   implementations (such as a readable reference reader and a production binary) exist and pass the exact same
   pinned vectors with zero skip lists (`PENDING`, `#[ignore]`, `skip`, `xfail`). Inspect pure-core isolation
   (no I/O, wall-clock reads, OS randomness, `unsafe`, or panics/unwraps on untrusted input) and whether
   differential tests run both implementations against shared randomized history or state generators, comparing
   verdicts, error codes, blame attribution, and projected state.
7. Pillar 4 — Hostile-world and boundary verification (eliminates real-world boundary failures): inspect whether
   untrusted-input parsers, verifiers, and replay engines have coverage-guided fuzz targets seeded from Pillar 1's
   corpus with bounded CPU and memory (guarding against quadratic regex, Unicode, nesting, or DAG blow-ups);
   whether real external-boundary interop tests exercise actual signing tools, hardware keys, real on-disk VCS
   repositories (across supported object formats, symlinks, submodules, line endings, shallow/partial clones,
   rewrites, and merge commits), and live forge/CI checks; and whether adversarial or crash-recovery drills exist.
8. Grade proven strength and expose cheats:
   - Record every mechanical cheat and escape hatch across the primary repository and every attached companion in one
     table with exact `file:line`: `sorry`, `sorryAx`, `admit`, custom `axiom`, `native_decide`, `@[implemented_by]`,
     Lean `unsafe`, `rfl`-only theorem files, floating toolchains or CI actions, unmatched external pins, `PENDING`
     entries, `#[ignore]`/`skip`/`xfail` markers, and circular single-author checks without independent review or
     planted faults.
   - Grade each in-scope component × applicable pillar as **`solid`**, **`partial`**, or **`absent`**, stating
     **both** what is genuinely proven (with counts, `file:line`, cross-repo coverage where companions were attached,
     and an honest faithfulness rating) and what remains unproven. A pillar carrying any active cheat in scope — in
     the primary repository or an attached companion — is never `solid`.
9. Rank and gate verdict: list every unproven item with an id, component, pillar, what could still fail, and
   `file:line` evidence (including missing contract codes, unwired vector suites, or unmatched pins from cross-repo
   checks). Rank items in strict dependency order — Pillar 1 before 2, 2 before 3, 3 before 4 — then by severity
   (state corruption, consensus split, crash/DoS on untrusted input), then by size (S/M/L). Give one overall gate
   verdict: **`gate-ready`** only when every applicable pillar of every in-scope component is `solid`, no cheat or
   unmatched pin stands, and no blocking unproven item remains; otherwise **`not-ready`**, naming the blocking ids.
10. Report: write `<tracker folder>/evidence/proofs/<date>-<short snapshot sha>.md` (date as `YYYY-MM-DD`, sha
    from `git rev-parse --short HEAD`, or `<date>-<folder>.md` for a non-git folder), or the agreed destination
    without a tracker folder. Begin each part with its heading line, exactly as written here and nothing more, in
    this order: `## snapshot`, primary and companion snapshot shas or targets, scanner version, and hashes of
    inspected files; `## scope`, component classification and applicable pillars; `## proven`, what is already
    proven, counts, grades, and faithfulness assessment; `## cheats`, every mechanical cheat or escape hatch (`none`
    when clean); `## unproven`, remaining gaps grouped by the four failure classes; `## ranking`, ordered build plan
    and gate verdict; `## limits`, parts not read, not locally present, not statically parseable, and confirmation
    that no build, test suite, proof checker, or fuzzer was executed. Write its sha256 to `<file>.sha256` beside it,
    never inside it.
11. Close: in your last message, not only in the report, give the person: (a) the pillar scorecard and a concise
    summary of what is already solidly proven and how strong each proof is; (b) every cheat by id and `file:line`;
    (c) the top unproven gaps in pillar order and the overall gate verdict; and (d) ask which unproven item to
    tackle next (linking [prove-unproven](../prove-unproven/SKILL.md) as the follow-up workflow, and reminding the
    person that actually running compilers, test suites, Lean builds, or fuzzers is a separate task).

Never run a test suite, a compiler, a proof checker, a fuzzer, a browser, or the repository's own gates, use the
network, print a secret, or edit repository code. Open no record on a security subject and name the class left out
as a limit. Stop when you meet a secret (a credential, key or token) or find an unrecorded security weakness in
production code: write nothing about it and tell the person. A missing proof, missing fuzzer, or skipped check
already visible in tracked files is an unproven gap or cheat, not a stop: report it like any other row.
