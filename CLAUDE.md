# SpectrumDeck: instructions for Claude Code

An Analogue Pocket openFPGA ZX Spectrum core with a PicoRV32 supervisor and graphical cover-art companion (`320x240`).

## 1. Session start
1. Read `docs/CURRENT_STATUS.md` (1 page), then `ROADMAP.md`, then the newest file in `docs/handoffs/`.
2. `docs/AUDIT_TRAIL.md` is the evidence ledger; `docs/DECISIONS.md` holds owner decisions (do not re-litigate them); `docs/README.md` indexes active vs. archived docs.
3. For Pocket/APF/Quartus/Cyclone V work, load `.claude/skills/analogue-pocket-dev/SKILL.md` first and consult `references/knowledge-base/INDEX.md` and `references/verification-field-notes.md`.
4. Follow `AGENTS.md` for subagent cost-control tiers, unbiased verification, and UI snapshot rules.
5. Follow `AGENTS.md`'s mandatory `apdt`-first CLI rule for all supported features (`--json` when parsing) and report any `apdt` bugs, limitations, or suggestions in `docs/TESTKIT_IMPACT_LOG.md` and to the owner.

## 2. Rules
@docs/PROJECT_RULES.md

## 3. Roles
- **Agent:** design, versioned RTL/firmware/host code, formal proofs, fuzzing, dual-simulator checks, and docs — delegating bounded scans/parses to lightweight subagents (`flash`/`flash_lite`).
- **Owner (`Abel Santos`):** sets priorities, lifts the Quartus hold, approves card writes and long fits, and runs Pocket hardware tests.
