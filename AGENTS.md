# SpectrumDeck working agreements

Read `docs/PROJECT_RULES.md` and follow all 11 rules every session.

## 1. Session start (token-efficient entrypoint)
1. Read `docs/CURRENT_STATUS.md` (1-page live state), then `ROADMAP.md`, then the newest file in `docs/handoffs/`.
2. Check `docs/DECISIONS.md` (owner decisions; do not re-litigate) and `docs/AUDIT_TRAIL.md` (evidence ledger).
3. Do **not** load `docs/archive/`, `tools/archive/`, or `tests/archive/` into context unless researching a specific past failure.
4. For any Analogue Pocket, openFPGA (APF), Quartus, or Cyclone V task, load `.claude/skills/analogue-pocket-dev/SKILL.md` first (symlink to `~/.claude/skills/analogue-pocket-dev`; `.codex/skills/analogue-pocket-dev` points to the same skill). Consult `references/knowledge-base/INDEX.md` and `references/verification-field-notes.md`; cite KB IDs and statuses (`hardware-validated` > `source-verified` > `docs-verified` > `community-reported`). Never copy copyrighted Analogue or Cyclone V vendor text into this repo.

## 2. Mandatory `apdt` CLI usage (all supported features)
- **Always use `apdt` CLI (`--json` when parsing) for every feature `apdt` supports.** Do not hand-roll raw `ssh`/`nohup` fit scripts, ad-hoc report parsers, bitstream bit-reversers, or manual SD card copy/cache scripts when an `apdt` command exists:
  - **Quartus VM jobs:** `apdt quartus-fit start|status|adopt|watch|wait|pull|cancel|history` (use `apdt quartus-fit watch` or `wait` instead of custom SSH polling loops; adopt any external VM fit with `apdt quartus-fit adopt`).
  - **Quartus report parsing & diffs:** `apdt quartus-report`, `apdt quartus-compare`.
  - **Bitstream bit-reversal & verification:** `apdt reverse-rbf`, `apdt verify-bitstream`.
  - **Packaging, scaffolding, patching, linting & image conversion:** `apdt lint`, `apdt build`, `apdt package`, `apdt scaffold`, `apdt convert-image`, `apdt decode-bin`.
  - **Pocket SD card installs, checks, screenshots, diagnostics & eject:** `apdt card list|check|install-plan|install|eject|role`, `apdt check-card`, `apdt screenshots`, `apdt diag`, `apdt settings`, `apdt report-code`.
  - **JTAG, skills & release submission:** `apdt jtag probe|flash`, `apdt skill`, `apdt validate-submit`, `apdt submit`.
- **Report every `apdt` issue & suggestion:** Whenever you hit an `apdt` bug, missing flag, friction, or enhancement opportunity (or work around one), log it in `docs/TESTKIT_IMPACT_LOG.md` and report it back to the owner.

## 3. Subagent & model-tier cost control (mandatory)
- **Delegate as many bounded tasks as possible to lightweight subagents (`flash` / `flash_lite`)**: bounded code, UI, and firmware edits, documentation and ADR updates, packaging and build/utility scripts, verification runs (`make verdict`, host tests, fuzzing, visual snapshots), repository inventories, grep sweeps, Quartus `.map.rpt`/`.fit.rpt`/`.sta.rpt` parsing, JSON/package checks, log triage, and independent spec-only reviews.
- **Reserve the primary high-reasoning model** for architecture decisions, CDC/timing closure proofs, SymbiYosys formal property design, root-cause synthesis, and final review.
- Keep tool/command outputs compact: run `make verdict` and read the single summary line rather than raw logs.

## 4. Unbiased verification & independent oracles
- **Do not write self-authored micro-tests against your own implementation.** Chen et al. (`arXiv:2602.07900v3`) show on-the-fly agent-written unit tests skew toward observational print checks, add token cost, and yield no statistically significant resolution gain. Keep throwaway diagnostic scripts out of `tests/` and `tools/`.
- **3-Tier Independent Oracle Hierarchy** (prefer highest applicable tier):
  - *Tier A*: External/upstream suites (`ZEXDOC`, `ZEXALL`, `FUSE`, Spectrum ROM diagnostics) and differential reference models.
  - *Tier B*: Clean-room subagent reading only the spec and KB (never the implementation).
  - *Tier C*: Automated mutation sweeps (`mcy` / systematic operator flips) + structure-aware fuzzing.
- **Prove-Before-Constrain & Simulator Split**: Every `set_multicycle_path`/`set_false_path` in `src/fpga/core/core_constraints.sdc` links to a SymbiYosys proof (`# PROVED-BY:`). Use compiled Verilator for multi-frame/differential runs and Icarus strictly for short 4-state `X`-propagation/time-0 checks. Gate `.map.rpt` on structural invariants only (RAM modes, ignored SDC filters, clock coverage, resource budget) — never micro-tune RTL against unplaced map slack noise.
- Follow the 6-rung ladder cheapest-first (`make verdict` / `ladder.json`) and track per-contract input-hash staleness (`docs/DECISIONS.md` ADR-005).

## 5. UI framebuffer snapshots
- Every distinct companion `320x240` UI state that is added or materially changed requires a named, reproducible framebuffer snapshot generated via `make visual-review` into `build/previews/` with input SHA-256 hashes. Hardware photos remain authoritative for Pocket panel gamma/brightness.

## 6. Git & ownership hygiene
- Every git commit must be authored and committed solely as **Abel Santos `<alfatreze@gmail.com>`**. Never add AI agent identities or `Co-Authored-By:` trailers.
- Record decisions in `docs/DECISIONS.md`, issues in `docs/issues/NNN-*.md`, and material results with honest evidence labels in `docs/AUDIT_TRAIL.md`, `docs/TESTKIT_IMPACT_LOG.md`, and `docs/outcomes/outcomes.jsonl`.

## 7. Communication style
- Keep user-facing replies overview-level and less technical (designer-friendly with clear architectural and decision focus); avoid granular file/code/command dumps unless explicitly requested.
