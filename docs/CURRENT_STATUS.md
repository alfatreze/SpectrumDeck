# SpectrumDeck — Current Status

**Updated:** 2026-12-02 · **Branch:** `spectrumdeck/reset-v2` · **Active Milestone:** **M3 Hardware Validation (`0.4.0-m3`, `9a84bebcb8e9` staged on Pocket SD — Awaiting Silicon Test, AT-020)**

## Verified Working Baseline
- **M3 Direct Launch, 64 KiB ROM & Fit #1 (`quartus`, `simulation`, `host`, `AT-020`):**
  - Expanded PicoRV32 ROM (`pico_rom` `aw=14`, `64 KiB`) fitting `33,764 / 65,536 B` firmware (`18,976 / 32,768 B` RAM), wired APF `0x0192` path open + KB-008 1-word-lag `filenameram` bridge read in `core_top.sv`, split `A` (Play `.tap`/`.tzx`/`.z80`/`.sna` with inline error handling + model config + `TRANS_MS` tape auto-load) from `Start` (128K boot).
  - Passed **16/16 4-corner STA checks GREEN** (`Slow 85C` setup **`+0.423 ns`** = `+0.355 ns` over M2 Fit #4, `Fast 0C` hold **`+0.121 ns`**, `0` Critical/SDC warnings, `0` MLAB bits, `15,252/18,480` ALMs `82.5%`, `181/308` M10Ks `58.8%`), producing `build/core.rbf_r` (`1,794,500 B`, SHA-256 `9a84bebcb8e9247df8946f05a0e36892c968e1cc648c52d19f88c1e5242c1a83`; VM dir `/tmp/apdt-quartus/m3-cmd-sg` retained for `--stage update-mif`).
  - Packaged `alfatreze.SpectrumDeck_0.4.0-m3_2026-12-02.zip` (`apdt lint` 0 errors/0 warnings), installed onto `/Volumes/Pock` via `apdt card install` (`apdt verify-bitstream` `match`), and staged the gitignored 9-game / 16-release real-title + clean-room diagnostic `.sna` library (`tools/build_real_test_library.py`) via `apdt` CLI.
- **M3 Phase 1 — Tier 2 MiSTer Accuracy Backports (`simulation`, `quartus`, `host`, `AT-019`):** Implemented `128K .sna` & `.z80` AY restore, `ym2149`/`jt12`/`turbosound` fixes, `pause_z80` load-deadlock fix, custom-loader `.tap` resume + `blocksz_nz`, `T80.vhd` `Flag_Q`, and `wd1793.sv` Type I/sector fixes.
- **M2 Pocket Hardware Sign-Off (`pocket`, `quartus`, `AT-017`, `AT-018`):** Owner approved M2 (`8122dcc68238`) with `320×240` async SRAM UI, `LOAD ""` + interlaced `SCREEN$` reveal, caching, and hold-repeat.
- **M1 & M0 Pocket Hardware Baselines (`pocket`, `AT-015`, `AT-011`):** M1 (`c11a5332fe7044e1`) and M0 (`447e1aa227251a89`) verified on silicon.
- **Local Toolchain & Tooling Directive (`host`):** `python3` (3.11), `make`, `iverilog`, `verilator`, `sby` (0.71), `yosys` (0.70+), `z3`, `clang` 23.1.5 + `ld.lld` (`ghdl` missing locally). Pocket card/package operations use `apdt` CLI per owner directive.

## Active Blockers & Next Gate
1. **M3 Pocket Hardware Check (`0.4.0-m3`, `9a84bebcb8e9`):** Validate Direct Launch across all 4 formats (`.z80`, `.sna` 48K/128K, `.tap` 48K/128K, `.tzx`) and Tier 2 snapshot/tape/audio accuracy on physical Pocket silicon.
2. **M4 / Next Milestone Architecture (`ROADMAP.md`):** After M3 hardware sign-off, advance into in-game save states / options / advanced boot or M4 feature scope.
3. **Active I/O Delay Contracts (`docs/issues/004`):** 91 active external pins (`dram_*`, `cram0_*`, `scal_*`) still need board-level `set_input_delay`/`set_output_delay` audit before final M8 release sign-off.
4. **External VHDL Z80/Spectrum Validation (deferred):** Running `ZEXDOC`/`ZEXALL`/`FUSE` directly on VHDL `T80pa` / `tzxplayer` requires installing `ghdl` locally (`tests/external/README.md`).
