# SpectrumDeck — Current Status

**Updated:** 2026-11-30 · **Branch:** `spectrumdeck/reset-v2` · **Quartus Hold:** **ACTIVE (no map/fit jobs)**

## Verified Working Baseline
- **Host / Desktop Pipeline (`host`)**: `make verdict` passes `json`, `lint` (KB-009), and `host` (`tests/host/`).
- **Formal Verification (`formal-unbounded` + `formal-bounded`)**: SymbiYosys (`z3`) passes 3 unbounded k-induction proofs (`ce_cadence`, `reset_release`, `companion_broker`), 1 bounded multi-clock proof (`cdc_mailbox`, depth 40), 4 covers, and kills 5/5 mutants (`tools/run_formal.py`).
- **Standalone Diagnostic Core `SpectrumDeck-SignalTap-V13` (`pocket`, Oct 15–16)**: Built cleanly (33% ALMs, 29% M10Ks), booted on real Pocket, captured SignalTap SPI traces, rendered page-0 titles, handled CRC recovery (`ERROR 02`).
- **Local Toolchain (`host`)**: `python3` (3.11), `make`, `iverilog`, `verilator`, `sby` (0.71), `yosys` (0.70+), `z3`, `clang` (`ghdl` missing locally).

## Active Blockers & Next Gate (M0 Step 2)
1. **Unsound Legacy SDC MCPs (`docs/issues/001-t80-u765-multicycle-timing-contract.md`)**: Formal RTL audit proved `T80pa` internal `u0` (`CEN = CEN_p & ~CEN_pol`) and `ce_u765`/`ce_tape`/`ce_wd1793` are `>= 2` `clk_sys` cycles, **but** exposed raw un-gated `clk_sys`/`clk_aud` registers inside `T80pa` wrapper pins, `T80.vhd` (`OldNMI_n`/`NMI_s`), `u765.sv` (`sbuf`, `image_track_offsets`, `reset`, `img_mounted`), `tape.sv`, `wd1793.sv`, `load`, and `turbosound`. Scope SDC narrowly to proven `ce`-gated cones.
2. **Unwired Companion RTL & 16 KiB ROM (`docs/issues/002`, `003`)**: Wire 14 MHz PLL, `audio_control_cdc`, and 32 KiB M10K ROM/RAM directly into `src/fpga/core/core_top.sv` and `src/fpga/ap_core.qsf`.
3. **Active I/O & `bridge_spiclk` Constraints (`docs/issues/004`)**: Classify 28 input / 214 output I/O delay gaps.
4. **Next Gate:** Scope `core_constraints.sdc` + wire M0 RTL in `src/fpga/core/` -> run external Z80/Spectrum suites (`ZEXDOC`/`ZEXALL`/`FUSE`) in Verilator + Icarus 4-state check -> request owner approval to lift Quartus hold for structural map gate.
