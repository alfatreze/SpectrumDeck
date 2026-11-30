# SpectrumDeck — Current Status

**Updated:** 2026-11-30 · **Branch:** `spectrumdeck/reset-v2` · **Quartus Hold:** **ACTIVE (no map/fit jobs)**

## Verified Working Baseline
- **Host & Lint Gates (`host`):** `make verdict` passes `json`, `lint` (KB-009, QIP Error 125093 guard, `# PROVED-BY:` SDC guard, 32 KiB firmware-to-RTL contract), and `host` (`tests/host/`).
- **Formal Verification (`formal-unbounded` + `formal-bounded`):** SymbiYosys (`z3`) passes 3 unbounded k-induction proofs (`ce_cadence`, `reset_release`, `companion_broker`), 1 bounded multiclock proof (`cdc_mailbox`, depth 40), 4 covers, and kills 5/5 mutants (`tools/run_formal.py`).
- **M0 Versioned RTL & SDC (`code-review` + `host` firmware build):** `src/fpga/` now integrates the 3-output `112/56/14 MHz` `spectrumdeck_main_pll`, 14 MHz `clk_pico` supervisor wiring, `audio_control_cdc`, 32 KiB ROM/RAM (`aw=13`, 14,137 B / 32,768 B `firmware.hex`), `aux_sda` tie-off, and scoped `# PROVED-BY:` SDC rules (`docs/architecture/IO_PORT_CLASSIFICATION.md`).
- **Standalone Diagnostic Core `SpectrumDeck-SignalTap-V13` (`pocket`, Oct 15–16):** Built cleanly (33% ALMs, 29% M10Ks), booted on real Pocket, captured SignalTap SPI traces, rendered page-0 titles, handled CRC recovery (`ERROR 02`).
- **Local Toolchain (`host`):** `python3` (3.11), `make`, `iverilog`, `verilator`, `sby` (0.71), `yosys` (0.70+), `z3`, `clang` 23.1.5 + `ld.lld` (`ghdl` missing locally).

## Active Blockers & Next Gate (M0 Step 3)
1. **External Z80/Spectrum & Dual-Sim Qualification (`sim`):** Run external Z80/Spectrum validation (`ZEXDOC`/`ZEXALL`/`FUSE` + Spectrum ROM boot) in Verilator, Icarus 4-state reset/CDC check, and APF Protocol Monitor (`tests/sim/`). Note: `ghdl` is needed locally if simulating VHDL `T80pa`/`tzxplayer` directly.
2. **Active I/O Delay Contracts (`docs/issues/004`):** 91 active external pins (`dram_*`, `cram0_*`, `scal_*`) still need board-level `set_input_delay`/`set_output_delay` audit before final Quartus fit sign-off.
3. **Quartus Structural Map Gate & Full Fit (`quartus`, held):** After M0 Step 3 passes and owner lifts Quartus hold, run structural `.map.rpt` gate (RAM inference, zero dropped SDC patterns, 0 unresolved pins) -> 1 clean 4-corner full fit -> Pocket baseline.
