# SpectrumDeck — Current Status

**Updated:** 2026-12-02 · **Branch:** `spectrumdeck/reset-v2` · **Active Milestone:** **M3 Phase 2 — Direct Launch + Real-Title Library (`M3 Phase 1 Tier 2 Backports Verified, AT-019`)**

## Verified Working Baseline
- **M3 Phase 1 — Tier 2 MiSTer Accuracy Backports (`simulation`, `quartus`, `host`, `AT-019`):** Implemented `128K .sna` & `.z80` AY restore (`snap_loader.sv`), `ym2149` Port B / LFSR / R13 `env_reset` / monotonic DAC, `jt12` CSM / IRQ / sync reset, `turbosound` unclipped 11-bit PSG + `ym_bc` latch, `pause_z80` load-deadlock fix (`core_top.sv`), custom-loader `.tap` resume + `blocksz_nz` (`tape.sv`), `T80.vhd` `Flag_Q`, and `wd1793.sv` Type I / sector fixes. Verified via `verdict.py` (`json,lint,fuzz,sim` `4/4` mutants + `--x-initial unique`) and Quartus map gate (`alms=15851`, `mem_bits=1090908`, `mlab_bits=0`).
- **M2 Pocket Hardware Sign-Off & ROM MIF Update (`pocket`, `quartus`, `AT-017`, `AT-018`):** Owner approved M2 on Analogue Pocket hardware (`8122dcc68238`), completing the `320×240` 256 KB async SRAM UI, `LOAD ""` + interlaced `SCREEN$` cover reveal, caching, hold-repeat, and row-5 spacing fixes atop Fit #4's **16/16 4-corner GREEN** closure (`14,772 / 18,480` ALMs `80%`, `145 / 308` M10K `47%`, **58 net M10Ks reclaimed**).
- **M2 Companion Firmware, Graphics RTL & Host Oracles (`simulation`, `formal-unbounded`, `host`, `bf28119`..`AT-018`):**
  - `256 KB` async SRAM `320×240` double-buffered indexed+mask compositor (`sd_gfx_subsystem`, `0x7000_0000`) + Tier 1 Pocket adapter fixes + `ENABLE_GENERAL_SOUND = 0` (`ADR-006`..`ADR-009`).
  - Zero-allocation Helios-lite C companion (`32,020 / 32,768 B` ROM, `18,908 / 32,768 B` RAM, automatic M1 OSD fallback when `0x7000_0000` is absent), `SDEKIDX1`/`SDEKART1` v1.1 loaders, `164×20` wordmark sprite (`420 B`), `4` core `Tamzen` strikes (`34,124 B`), and 4-screen `make visual-review` snapshots (`build/previews/`).
  - Full ladder verified: `102/102` host tests (`make test-host`), `9,600+2,000` ASan/UBSan fuzz cases (`4/4` mutants killed), `5` unbounded + `2` bounded SymbiYosys formal proofs (`8/8` mutants killed), and Verilator + Icarus APF/GFX + Verilator M3 Tier 2 simulations (`4/4` mutants killed).
- **M1 & M0 Pocket Hardware Baselines (`pocket`, `AT-015`, `AT-011`):** M1 Fit #3 (`c11a5332fe7044e1`) and M0 Fit #5 (`447e1aa227251a89`) verified on silicon.
- **Local Toolchain & Tooling Directive (`host`):** `python3` (3.11), `make`, `iverilog`, `verilator`, `sby` (0.71), `yosys` (0.70+), `z3`, `clang` 23.1.5 + `ld.lld` (`ghdl` missing locally). Future Pocket card/package operations use `apdt` CLI rather than `apdt` MCP per owner directive.

## Active Blockers & Next Gate
1. **M3 Option A — Firmware ROM Headroom & Direct Launch (`SNA`/`Z80`/`TAP`):** Reclaim PicoRV32 ROM headroom (`32,020/32,768 B` currently) and wire real-file direct launch into the core.
2. **M3 Option C — Real-Title Pocket Test Library (`apdt` CLI):** Build and install a real-title `.sna`/`.z80`/`.tap`/`.trd` test library onto `/Volumes/Pock` via `apdt` CLI in parallel with Option A, then close full 4-corner Quartus STA fit + Pocket hardware test.
3. **Active I/O Delay Contracts (`docs/issues/004`):** 91 active external pins (`dram_*`, `cram0_*`, `scal_*`) still need board-level `set_input_delay`/`set_output_delay` audit before final M8 release sign-off.
4. **External VHDL Z80/Spectrum Validation (deferred):** Running `ZEXDOC`/`ZEXALL`/`FUSE` directly on VHDL `T80pa` / `tzxplayer` requires installing `ghdl` locally (`tests/external/README.md`).
