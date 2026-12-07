# SpectrumDeck

SpectrumDeck (`1.0.0`, `alfatreze.SpectrumDeck`) is a custom ZX Spectrum openFPGA core for the **Analogue Pocket** pairing MiSTer/Spectrum hardware (`48K`, `128K`, `+2A`, `+3`, `Pentagon`) with a **PicoRV32 supervisor** and a **320x240 cover-art launcher**, live bottom-docked Action Tray / Virtual Keyboard overlays, per-game control & core settings persistence (`controls.sav`), and external library sync compatibility ([sd-catalog-contract.v1.json](docs/specs/sd-catalog-contract.v1.json) for Tau Omega).

> **Live state & agent entrypoint:** Start at [docs/CURRENT_STATUS.md](docs/CURRENT_STATUS.md), [ROADMAP.md](ROADMAP.md), and [AGENTS.md](AGENTS.md). Active specs and archived historical docs are indexed in [docs/README.md](docs/README.md).

## Key Documents
- **Specifications:** [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md) (hardware/ABI) · [design/UI_SPEC.md](design/UI_SPEC.md) (interface & interaction)
- **Governance & Decisions:** [AGENTS.md](AGENTS.md) · [docs/PROJECT_RULES.md](docs/PROJECT_RULES.md) · [docs/DECISIONS.md](docs/DECISIONS.md) · [docs/AUDIT_TRAIL.md](docs/AUDIT_TRAIL.md)
- **Licensing & Provenance:** [SOURCE_PROJECTS.md](SOURCE_PROJECTS.md) · [NOTICE.md](NOTICE.md) · [LICENSES/](LICENSES/)

## Repository Layout
- `src/fpga/` — Single versioned FPGA RTL, APF wrapper, QSF/QIP, and SDC constraints (`ap_core.qsf`, `core/`, `apf/`, `diagnostic/`).
- `src/companion/`, `src/firmware/`, `src/diagnostic/` — RV32I supervisor & companion C/assembly sources.
- `tools/` — Host catalog/pack/font/firmware/companion tools and `pocket-testkit` verification scripts (`verdict.py`, `check_pocket_json.py`, `check_package.py`, `check_rtl_lint.py`, `outcomes.py`).
- `tests/` — Structured by rung: `host/`, `formal/`, `fuzz/`, `external/`, `sim/`, `reference/` (historical micro-tests quarantined in `tests/archive/`).
- `integrations/pocketsync/` — Rust/WASI Pocket Sync bundle publisher plugin.
- `design/`, `assets/`, `fixtures/`, `schemas/`, `games/` — UI mockups, font atlases, 20-title test fixtures, and JSON schemas.
- `docs/` — Active `specs/`, `architecture/`, `issues/`, `handoffs/`, `outcomes/`, and archived historical logs/experiments under `docs/archive/`.

## Verification & Common Commands
Run the cheapest-first verification ladder (`ladder.json`):
```bash
make verdict          # Run automated cheap rungs (json, lint, host) and print one summary line
make test-host        # Run host contract/oracle tests under tests/host/
make visual-review    # Generate deterministic 320x240 UI framebuffer snapshots into build/previews/
```
Quartus map/fit targets and Pocket hardware installs are manual/gated rungs (see [docs/CURRENT_STATUS.md](docs/CURRENT_STATUS.md)).

## Licensing & Attribution
SpectrumDeck contains mixed upstream and original components under GPLv3, GPLv2, LGPL-3.0, BSD, ISC, MIT, Tamzen, SIL OFL 1.1, non-commercial keyboard terms, and Analogue/Intel vendor license notices. See [SOURCE_PROJECTS.md](SOURCE_PROJECTS.md), [NOTICE.md](NOTICE.md), and [LICENSES/](LICENSES/) before distributing binaries.
