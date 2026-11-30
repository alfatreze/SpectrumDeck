# SpectrumDeck — Current Status

**Updated:** 2026-11-30 · **Branch:** `spectrumdeck/reset-v2` · **Quartus Hold:** **ACTIVE (no map/fit jobs)**

## Verified Working Baseline
- **Host / Desktop Pipeline (`host`)**: Catalog v1 compiler/decoder, 20 original cover fixtures, Tamzen/Departure Mono font atlases, `tools/desktop_companion.py`, `tools/pack_import.py`, and Rust/WASI `integrations/pocketsync/`.
- **Standalone Diagnostic Core `SpectrumDeck-SignalTap-V13` (`pocket`, Oct 15–16)**: Built cleanly (6,029 ALMs / 33%, 89 M10Ks / 29%, +1.732 ns setup / +0.098 ns hold), booted on real Analogue Pocket, captured live SPI traces, rendered page-0 titles, and handled Up/Down, B-cancel/A-retry, and CRC error recovery (`ERROR 02`).
- **Local Verification Toolchain (`host`)**: `python3` (3.11), `make`, `iverilog`, `verilator`, `sby`, `yosys`, `clang` installed locally (`ghdl` missing locally).

## Active Blockers & Unintegrated State
1. **Full-Core Timing Hold (`docs/issues/001-t80-u765-multicycle-timing-contract.md`)**: Oct 16–28 `R3`–`R19` loop tried to force legacy `T80` and `u765` to single-cycle 112 MHz closure while rejecting on noisy unplaced map swings. Pivoting to SymbiYosys formal proofs of `ce_cpu_p`/`ce_u765` cadence to justify narrow verified multicycle paths in `src/fpga/core/core_constraints.sdc`.
2. **Unwired Companion RTL in `src/fpga/core/` (`docs/issues/002-split-brain-prepare-scripts-and-unwired-rtl.md`)**: Salvaged `audio_control_cdc.sv`, `companion_native_integration_island.sv`, `companion_legacy_command_adapter.sv`, `companion_slot_update_router.sv`, and `src/companion/native_ioctl_service.{c,h}` are checkpointed on this branch, but `core_top.sv` still clocks PicoRV32 from gated `ce_7mp`, links a 16 KiB ROM, and lacks the 14 MHz PLL and graphical cover renderer.
3. **Firmware ROM Budget (`docs/issues/003-firmware-rom-budget-exceeds-16k.md`)**: Combined companion firmware (21,395 B) exceeds 16 KiB; requires 32 KiB embedded M10K ROM/RAM wiring in `src/fpga/`.
4. **Active I/O & `bridge_spiclk` Constraints (`docs/issues/004-active-io-and-spiclk-constraints.md`)**: 28 input / 214 output I/O delay gaps and `bridge_spiclk` non-dedicated pin hold remain open for M0 closure.

## Next Gate (M0)
1. Pass `make verdict` (`json`, `lint`, `host`).
2. Add SymbiYosys `.sby` proofs for `ce_cpu_p` / `ce_u765` enable cadence and `companion_command_broker` / `audio_control_cdc`.
3. Wire 14 MHz PLL, `audio_control_cdc`, `companion_native_integration_island`, 32 KiB ROM/RAM, and verified MCPs directly into `src/fpga/core/`.
4. Qualify with external Z80/Spectrum suites (`ZEXDOC`/`ZEXALL`/`FUSE`) + dual-simulator whole-core run, then request owner approval to lift Quartus hold for one map baseline-diff gate.
