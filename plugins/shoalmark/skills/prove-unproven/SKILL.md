---
name: prove-unproven
description: "Close one unproven verification gap or proof cheat from find-unproven's report across the four pillars of verification, with a kill-proof check and a mechanical delta gate that blocks new cheats, deleted proof assets, and companion tampering. Work on a new branch; write the actions, verification output, kill-proof evidence and limits to the tracker folder's evidence/proofs/. Use after find-unproven or when asked to prove an unproven gap."
compatibility: "Any git repository. Uses shoalmark.toml when present; never runs shoalmark."
---

# Prove unproven

Write the report's prose, and talk with the person, in their language: `lang` in this repository's `<tracker
folder>/brand/labels.yaml`, read from no other place, where its value fully matches
`[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*`; where there is no such file, line or value, the language the person writes
in; section keys, ids, file names, front-matter keys, `find-unproven` and `prove-unproven` stay as written.

1. Snapshot: take [find-unproven](../find-unproven/SKILL.md)'s step 1 in full, including its clean-tree check,
   tracker folder and destination rules, companion read-only checks, and limits for parts not checked out. Create
   a new branch from HEAD; never work on the default branch. Apply owner-only path restrictions to every step:
   write out their fixes for the owner instead of editing them. When local companion repositories or folders are
   attached with `--with`, snapshot their cryptographic pins into a temporary file outside the repository before
   making any edit: `python3 -I <this skill folder>/check_delta.py --save-pins <tmp-pins.json> --with ...`.
2. Report: read the newest find-unproven report under `<tracker folder>/evidence/proofs/` whose `<file>.sha256`
   matches its bytes. Check freshness with `git diff --quiet <snapshot> HEAD`, and confirm every attached `--with`
   companion matches what `## snapshot` recorded. Try reports newest first; if none is fresh, run find-unproven in
   full first. Keep its `## snapshot` hashes and its `## limits`; a partial note cannot replace a full report.
3. Select one gap: from `## cheats`, `## unproven`, and `## ranking`, pick one concrete gap (or the single gap id
   the person named) to close on this branch. Hold strict Pillar 1 to 4 dependency order: never close a Pillar 2,
   3, or 4 gap while an upstream external pin is unmatched or a Pillar 1 prerequisite for that component is
   missing; close the upstream gap first. Treat every `--with` companion as strictly read-only: if you discover
   that an upstream specification or vector is itself wrong, stop immediately without editing the companion or
   working around it in code, record a `Spec Disagreement` finding with exact `file:line`, and ask the person.
4. Two-seat separation: never generate expected vector outputs by recording what the implementation under test
   currently returns; derive every expected result from the contract. Where two independent seats are available,
   one seat authors the proof artifact and a second seat checks it against the contract and verifies the
   kill-proof evidence; only then may the change be marked `reviewed-ready`. With one seat alone, never
   self-certify `gate-ready`: record the completed work as `built-unreviewed` and hand it to an independent second
   seat before merge.
5. Pillar 1 — Contract, golden vectors, and planted faults: author the machine-readable contract entry and minimal
   positive and negative vectors from the specification (zero `PENDING` or skipped cases), or pin unpinned
   external specs, vectors, or CI actions by immutable commit or content hash. **Kill-proof gate:** temporarily
   inject one minimal planted fault (invert or drop one rule condition) in the checker or reference, run the
   offline suite and capture the exact failing case id and non-zero exit code, then revert the fault and capture
   the clean passing run.
6. Pillar 2 — Formal proofs and executable oracle: write pure, dependency-minimal proofs under a pinned toolchain
   (`lean-toolchain`), with zero `sorry`, `sorryAx`, `admit`, `native_decide`, `unsafe`, `@[implemented_by]`, or
   custom `axiom`. **Compile and axiom gate:** run the offline proof builder (`lake build`) and axiom audit
   (`lake env lean Audit.lean` or equivalent) and capture verbatim output confirming every audited theorem depends
   only on standard foundational axioms (`propext`, `Classical.choice`, `Quot.sound`). **Non-vacuity gate:** for
   every new theorem with nontrivial hypotheses, ship a concrete executable witness (`example` or `#eval` on a
   reachable state) showing the hypotheses are satisfiable. **Oracle kill-proof:** when bridging golden vectors
   with a compiled oracle, run it against 100% of the suite (pass), then against a temporary scratch copy outside
   any companion with one expected verdict flipped (must exit non-zero).
7. Pillar 3 — Dual-implementation parity and pure core: remove skips (`PENDING`, `#[ignore]`, `skip`, `xfail`),
   eliminate non-test purity escapes (`unsafe`, panics, `unwrap`/`expect`, `unreachable!`, wall-clock reads), or
   add differential parity tests comparing independent implementations across pinned vectors and randomized
   histories. Run the offline tests and purity/WASM checks where configured. **Kill-proof gate:** temporarily
   inject a one-field or one-byte divergence in a local scratch check, capture the differential harness catching
   the exact counterexample, revert the fault, and capture clean parity.
8. Pillar 4 — Hostile-world and boundary verification: add a bounded coverage-guided fuzz target seeded from
   Pillar 1's corpus, a real external-boundary interop test exercising actual tools (such as `ssh-keygen` or
   `git`, never mocks), or an adversarial/crash drill. **Kill-proof gate:** run the fuzz target offline under a
   short time or run bound, confirming non-zero coverage with zero crashes on clean code and verifying it catches
   a temporarily planted panic in the target parser branch (then revert); for boundary tests, prove the test
   rejects a genuine malformed or wrong-algorithm artifact produced by the external tool.
9. Delta gate: commit the clean proof change on the new branch (or create a temporary commit object with
   `git write-tree` and `git commit-tree <tree> -p <base>`). Run
   `python3 -I <this skill folder>/check_delta.py <base> <candidate> --pillar <N>` with the exact same `--with`
   companions and `--companion-pins <tmp-pins.json>` (when companions were attached). Require `status=PASS` (exit
   0): zero companion edits, zero new cheats or skips, zero Rust purity regressions, zero deleted proof files,
   clean upstream pins, and real monotonic progress on the targeted pillar. Put its full output in the report and
   delete the temporary pins file from scratch afterward.
10. Report: write `<tracker folder>/evidence/proofs/<date>-<short base sha>-prove.md` (date as `YYYY-MM-DD`, sha
    from the starting snapshot), or the agreed destination without a tracker folder. Include: the source
    find-unproven report path and sha256, selected gap id and pillar, branch and commit sha, exact offline
    commands run with verbatim exit codes and key outputs (compilation, axiom audit, non-vacuity witnesses, test
    counts, kill-proof mutant fail-then-pass logs), full `check_delta.py` output, any upstream `Spec Disagreement`
    items, review status (`built-unreviewed` or `reviewed-ready`), and limits. Write its sha256 to
    `<file>.sha256` beside it, never inside it.
11. Close: in your last message, not only in the report, give the person: (a) the gap closed, branch and commit,
    and before/after metric delta from `check_delta.py`; (b) the kill-proof summary and any axiom-audit or
    non-vacuity witness evidence; (c) every `Spec Disagreement` or owner-only proposed fix needing their decision;
    and (d) the review status (`built-unreviewed` on one seat, asking whether to run an independent second-seat
    review and re-run `find-unproven` before merge).

Never push, merge, rewrite history, use the network, edit any `--with` companion, weaken or delete an existing
vector or check to force a green run, self-certify `gate-ready` on one seat alone, print a secret, or open a
record on a security subject. Stop when you meet a secret (a credential, key or token) or uncover an unrecorded
security weakness in production code: write nothing about it, name only the class left out as a limit, and tell
the person. A documented unproven gap or cheat already listed in the find-unproven report is not a stop.
