# Project rules

1. **Evidence labels on every result.** `code-review`, `host`, `formal-bounded`, `formal-unbounded`, `simulation`, `netlist`, `quartus`, `pocket`. Never claim a higher label than actually run; state explicitly what was not run.
2. **Test ladder, cheapest first (`make verdict`).** `json` -> `lint` -> `host` -> `formal` -> `sim` -> `map` -> `fit` -> `pocket`. Read the single verdict line, not raw logs. Never run a fit while a cheap rung fails.
3. **Unbiased verification & independent oracles (`arXiv:2602.07900v3`).** Do not pile up self-authored agent unit tests or commit throwaway observational print-probes. Follow the 3-tier oracle hierarchy: external suites (`ZEXDOC`/`ZEXALL`/`FUSE`) & differential models > clean-room spec-only subagent > structure-aware fuzzers + automated mutation sweeps. Pair SDC multicycle/false paths with SymbiYosys proofs (`# PROVED-BY:`), use structural-only map gates, and track input-hash staleness per contract.
4. **Long jobs & Quartus hold.** Respect the owner's Quartus hold. When authorized, estimate runtime and local finish time before launching, run in background, and never poll.
5. **Hardware and card writes need owner approval.** Use scripted installs with dry-run overwrite checks and compare card SHA-256 against the build output (`tools/check_package.py`).
6. **Single versioned RTL tree.** All synthesizable HDL lives in `src/fpga/`. Never generate candidate cores via Python regex-patching (`prepare_*.py`).
7. **Branch & worktree hygiene.** Check `git branch --show-current` before committing; never `git stash` or `git reset` on a shared tree.
8. **Licensing & provenance.** No copyleft leaks into permissive boundaries; maintain `SOURCE_PROJECTS.md`, `NOTICE.md`, and `LICENSES/`. Never copy vendor Cyclone V/Analogue docs from the skill into the repo.
9. **Decisions, issues, and audit trail.** Record ADRs in `docs/DECISIONS.md`, unresolved bugs/gaps in `docs/issues/NNN-*.md`, and finished evidence in `docs/AUDIT_TRAIL.md`.
10. **Outcome & testkit impact tracking.** Record verification runs in `docs/outcomes/outcomes.jsonl` via `tools/outcomes.py`, and log concrete benefits, issues solved/prevented, and `pocket-testkit` friction in `docs/TESTKIT_IMPACT_LOG.md`.
