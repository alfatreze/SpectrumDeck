# `pocket-testkit` Impact & Prevention Log

Human-readable ledger paired with machine-readable `docs/outcomes/outcomes.jsonl`. Record every concrete **benefit**, **issue solved**, **issue prevented**, or **kit friction / gap** encountered while applying `pocket-testkit` (and ADR-005 upgrades) to SpectrumDeck, so we can measure real ROI and feed improvements upstream.

Categories: `prevented` (caught before build/hardware/misreport) · `solved` (diagnosed or fixed an active defect) · `benefit` (workflow/token/time win) · `kit-gap` (limitation in `pocket-testkit` needing a workaround or PR).

---

| ID | Date | Category | Rung / Tool | Evidence | What Happened | Impact (Time / Tokens / Risk) | Upstream Action |
|---|---|---|---|---|---|---|---|
| `TK-001` | 2026-11-30 | `solved` | `json` / `tools/check_pocket_json.py` | `host` | Flagged `dist/Cores/dave18.ZXSpectrum/core.json` `version_required '2.2'` warning in `0.0s` against Analogue's documented `1.1/1.2/2.0/2.1/2.3` set. | Surfacing APF metadata mismatches in seconds before any SD card install. | None needed (`check_pocket_json.py` already caught it). |
| `TK-002` | 2026-11-30 | `benefit` / `prevented` | `verdict` / `tools/verdict.py` + `ladder.json` | `host` | Consolidated automated checks into one summary line (`VERDICT OK \| evidence reached: host`) and explicitly listed `formal,sim,map,fit,package,pocket` as `NOT RUN`. | Eliminated log-reading token bloat and prevents agents from overstating host passes as Quartus/hardware readiness. | Keep; pair with per-contract input-hash staleness (`ADR-005`). |
| `TK-003` | 2026-11-30 | `prevented` | `lint` / `tools/check_rtl_lint.py` | `host` | Codified `pocket-testkit` / KB-009 static checks into a `0.1s` gate verifying skill symlink, zero `.bak` files in `src/`, and zero multi-bit `synch_3` bus synchronizers. | Prevents silent multi-bit CDC regressions and stale `.bak` clutter as M0 RTL integration starts. | Already in `pocket-testkit` guidance (`ai-workflow.md`). |
| `TK-004` | 2026-11-30 | `kit-gap` | `methodology` / `formal` / `timing-fit` / `simulation` | `code-review` | Auditing SpectrumDeck's Oct 16–28 failure modes against `pocket-testkit` exposed 6 gaps: agent unit-test sprawl (`arXiv:2602.07900v3`), linear `evidence_reached` hiding stale fits, unplaced map slack noise vs. structural gates, SDC `PROVED-BY` linkage, Yosys `` `ifdef FORMAL ``, and Verilator-first vs. slow Icarus full-core runs. | Codified in `ADR-005` so SpectrumDeck retires `R3`–`R19` map thrashing and self-authored micro-tests. | Submitted PR [#1](https://github.com/alfatreze/pocket-testkit/pull/1) (`docs/agent-unit-testing-methodology`). |
