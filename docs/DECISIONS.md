# SpectrumDeck Architectural Decisions (ADRs)

Decisions recorded here are binding unless reopened with new measured evidence.

---

## ADR-001 — Retire R3–R19 112 MHz single-cycle chasing on T80/u765 (2026-11-30)
- **Context:** Between Oct 16–28, 17 Quartus iterations (`R3`–`R19`) rewrote combinational cones in `T80` and `u765` attempting single-cycle 112 MHz (`8.928 ns`) closure after dropping upstream `set_multicycle_path 2` constraints, while auto-rejecting candidates on `>0.8 ns` unplaced map swings in unrelated modules. Every candidate after `R2` was rejected.
- **Decision:** Retire the `R3`–`R19` combinational rewrite loop. Keep `T80`/`u765` RTL clean and use **SymbiYosys formal proofs** of the actual `ce_cpu_p`, `ce_u765`, and `ce_tape` enable spacing to justify narrow, endpoint-verified `set_multicycle_path` constraints in versioned `src/fpga/core/core_constraints.sdc`.
- **Consequences:** Timing closure reflects real hardware enable cadence instead of synthetic 112 MHz single-cycle requirements. Requires formal proof of enable period and reset/wait/IRQ edge behavior before applying each MCP.

## ADR-002 — Retire Python regex-patching builds (`prepare_*.py`) (2026-11-30)
- **Context:** Candidate builds (`A1`, `A2`, `joint-r2..r4`, `r5..r19`) were assembled by 100+ `tools/prepare_*.py` scripts patching temporary copies of `src/`, causing stale manifests (`8/198`), missing commas (`audio-r1`), dropped 14 MHz PLL wiring, and 16 KiB vs 32 KiB ROM mismatches.
- **Decision:** All synthesizable RTL, QSF/QIP lists, and SDC constraints live directly and solely in versioned `src/fpga/`. Archive all `prepare_*.py` scripts under `tools/archive/`.
- **Consequences:** What is simulated, formally proved, and mapped in Quartus is identical to git HEAD.

## ADR-003 — Adopt `pocket-testkit` 6-rung ladder and ban biased self-written micro-tests (2026-11-30)
- **Context:** 146 `test_*.py` scripts and 153 `tb_*` micro-tests accumulated in `tools/`/`tests/`, written by the same AI sessions that wrote the code, while zero external Z80/Spectrum suites, zero SymbiYosys formal proofs, and zero parser fuzzers existed.
- **Decision:** Adopt `ladder.json` + `tools/verdict.py` (`make verdict`) and `analogue-pocket-dev/references/verification-field-notes.md`. Prefer independent oracles (`ZEXDOC`, `ZEXALL`, `FUSE`, Spectrum ROM diagnostics), structure-aware fuzzing + mutants, SymbiYosys formal proofs + mutant kills, dual-simulator whole-core regressions (`iverilog` + `verilator`), and Quartus map baseline-diff gates. Archive legacy micro-tests under `tests/archive/legacy-microtests-2026-10/`.
- **Consequences:** Verification results carry honest evidence labels and never mask missing rungs.

## ADR-004 — Link live `analogue-pocket-dev` skill and enforce subagent cost tiers (2026-11-30)
- **Context:** `docs/ANALOGUE_POCKET_SKILL_REVIEW.md` was pinned to an Oct 11 snapshot while the live skill in `~/.claude/skills/analogue-pocket-dev` gained `verification-field-notes.md` and `pocket-testkit` integration; meanwhile 863 KB of duplicated logs burned context tokens.
- **Decision:** Symlink `.claude/skills/analogue-pocket-dev` and `.codex/skills/analogue-pocket-dev` to `~/.claude/skills/analogue-pocket-dev`, replace raw logs with `docs/CURRENT_STATUS.md` + `docs/AUDIT_TRAIL.md`, and enforce `flash`/`flash_lite` subagent delegation for bounded scans, report parsing, and independent spec reviews.
- **Consequences:** Drastically lower token overhead per session and up-to-date Pocket hardware/Quartus guidance.

## ADR-005 — Upgraded AI-Hardware Verification Methodology & `arXiv:2602.07900v3` (2026-11-30)
- **Context:** Chen et al. (*"Rethinking the Value of Agent-Generated Tests for LLM-Based Software Engineering Agents"*, [arXiv:2602.07900v3](https://arxiv.org/abs/2602.07900v3)) analyzed 5,000 SWE-bench Verified runs and 500-task prompt interventions across 4 models: shifting agent-written test generation (36.8%–93.2% of tasks) changed resolution by only 0–13/500 (not statistically significant) while raising token/API cost, and agent-authored tests skewed heavily toward observational print checks over falsifying assertions. Meanwhile, `pocket-testkit`'s own field notes (`verification-field-notes.md`) observed that a single linear `evidence_reached` scalar breaks on multi-domain cores, hand-made mutants inherit author blind spots, and 25 s/ms Icarus runs are too slow for multi-frame retro core execution.
- **Decision:** Adopt six upgrades on top of `pocket-testkit`:
  1. **3-Tier Independent Oracle Hierarchy**: Tier A external/upstream goldens (`ZEXDOC`/`ZEXALL`/`FUSE`, Spectrum ROM diagnostics, differential emulator state/CRC comparison) > Tier B clean-room spec-only subagent (sees only spec + KB, never implementation) > Tier C automated mutation sweeps (`mcy` / systematic operator flips). Ban committing throwaway observational print-probes to `tests/`/`tools/`.
  2. **Contract-Scoped Evidence & Input-Hash Staleness**: Track verification freshness per subsystem (`apf-json`, `catalog-parser`, `audio-cdc`, `enable-cadence-mcp`, `guest-z80`, `companion-ui`, `quartus-fit`) bound to source SHA-256 so RTL edits mark prior fits/hardware passes `STALE`.
  3. **Prove-Before-Constrain SDC & Structural-Only Map Gates**: Link every `set_multicycle_path`/`set_false_path` in `src/fpga/core/core_constraints.sdc` to a SymbiYosys proof (`# PROVED-BY: tests/formal/...`); gate `.map.rpt` strictly on structural invariants (inferred RAM modes KB-052/058/256, zero `Ignored filter`/`could not be matched` SDC drops KB-027, clock coverage, resource ceiling) and never micro-tune RTL against unplaced map slack noise.
  4. **Verilator-First + Icarus 4-State Split**: Use compiled Verilator for multi-frame / ROM-boot / differential Spectrum traces; reserve Icarus strictly for short 4-state `X`-propagation and time-0 initialization checks on reset/CDC/control blocks.
  5. **APF Protocol Compliance Monitor (Bug-to-Invariant Ratchet)**: Encode `hardware-validated` KB contracts (KB-008 1-word buffered bridge reads, KB-028 pacing, KB-255 size-table) as executable monitor assertions shared by `formal` and `sim`.
  6. **Token & Context Economics**: Route report parsing, repo sweeps, and clean-room spec test authoring to `flash`/`flash_lite` subagents; use compact JSON report parsers and enforce hard doc size caps.
- **Consequences:** Eliminates throwaway test sprawl, stops unplaced map-slack thrashing, prevents stale evidence claims, and feeds relevant methodology improvements upstream to `alfatreze/pocket-testkit`.
