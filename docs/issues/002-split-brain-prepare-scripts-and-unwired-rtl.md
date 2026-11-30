# Issue 002: Split-Brain `prepare_*.py` Builds & Unwired Companion RTL in `src/fpga/core/`

- **Status:** Open (blocking M0/M1 integration)
- **Observed:** `core_top.sv` in git still clocks PicoRV32 from gated fabric `ce_7mp` (`wire clk_pico=ce_7mp;`), lacks the 14 MHz supervisor PLL, uses a 16 KiB ROM, and does not wire `companion_native_integration_island.sv`, `companion_legacy_command_adapter.sv`, `companion_slot_update_router.sv`, or a graphical cover renderer. Prior Oct 16–28 experiments bypassed `src/` via 100+ `tools/prepare_*.py` regex-patching scripts, causing stale manifests (`8/198`), missing commas (`audio-r1`), and dropped PLL wiring.
- **Expected:** All synthesizable RTL, QSF/QIP lists, and SDC constraints live directly in versioned `src/fpga/`. `prepare_*.py` scripts are retired (archived under `tools/archive/`).
- **Evidence / History:** `docs/architecture/COMPANION_SPECTRUM_INTEGRATION_REVIEW.md`, `docs/DECISIONS.md` (ADR-002).
- **Next Step:** Wire the 14 MHz PLL, `audio_control_cdc`, `companion_native_integration_island`, and 32 KiB ROM/RAM directly into `src/fpga/core/` and `src/fpga/ap_core.qsf`, then verify with `make verdict` + Verilator whole-core sim.
