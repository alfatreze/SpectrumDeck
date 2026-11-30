# SpectrumDeck — Current Status

**Updated:** 2026-11-30 · **Branch:** `spectrumdeck/reset-v2` · **Quartus Hold:** **ACTIVE (no map/fit jobs)**

## Verified Working Baseline
- **Host, Lint & Fuzz Gates (`host`):** `make verdict` passes `json`, `lint` (KB-009, QIP Error 125093 guard, `# PROVED-BY:` SDC guard, 32 KiB firmware-to-RTL contract), `host` (`tests/host/`, including `test_check_map_gate.py` structural `.map.rpt`/`.sta.rpt` gate verified on preserved core/diagnostic reports + 5 mutants), and `fuzz` (`tests/fuzz/fuzz_companion_parsers.c`: 9,600 structure-aware ASan+UBSan+`PROT_NONE` cases across `catalog_reader`, `controls_launch`, and `native_ioctl_service`, 2/2 mutants killed via `tools/run_fuzz.py`).
- **Formal Verification (`formal-unbounded` + `formal-bounded`):** SymbiYosys (`z3`) passes 4 unbounded k-induction proofs (`ce_cadence`, `reset_release`, `companion_broker`, `companion_guest_hold`), 2 bounded multiclock proofs (`cdc_mailbox` depth 40, `companion_slot_router` depth 35), 6 covers, and kills 7/7 mutants (`tools/run_formal.py`).
- **Dual-Simulator Supervisor + APF Monitor (`simulation`):** `tools/run_sim.py` (`make test-sim`) passes both compiled `Verilator` and 4-state `Icarus` across 4 clock domains (`clk_74a`, `clk_pico` 14 MHz, `clk_sys` 56 MHz, `audio_mclk`), executing compiled 32 KiB `src/firmware/firmware.hex` (`SIM PASS: cmds=6 fetches=152 cont1=0xa55a audio=0x43`) under `apf_protocol_monitor` (`KB-001`, `KB-008`, `KB-255`, 3-stage `'CM'->'OK'` handshake, 4-state `X`-hygiene) and kills 2/2 mutants (`MUTANT_WRONG_BASE` in Verilator + uninitialized `audio_control_cdc.controls_valid` in Icarus 4-state).
- **M0 Versioned RTL & SDC (`code-review` + `host` firmware build):** `src/fpga/` integrates the 3-output `112/56/14 MHz` `spectrumdeck_main_pll`, 14 MHz `clk_pico` supervisor wiring, `audio_control_cdc`, 32 KiB ROM/RAM (`aw=13`, 14,137 B / 32,768 B `firmware.hex`), `aux_sda` tie-off, and scoped `# PROVED-BY:` SDC rules (`docs/architecture/IO_PORT_CLASSIFICATION.md`).
- **Standalone Diagnostic Core `SpectrumDeck-SignalTap-V13` (`pocket`, Oct 15–16):** Built cleanly (33% ALMs, 29% M10Ks), booted on real Pocket, captured SignalTap SPI traces, rendered page-0 titles, handled CRC recovery (`ERROR 02`).
- **Local Toolchain (`host`):** `python3` (3.11), `make`, `iverilog`, `verilator`, `sby` (0.71), `yosys` (0.70+), `z3`, `clang` 23.1.5 + `ld.lld` (`ghdl` missing locally).

## Active Blockers & Next Gate
1. **External VHDL Z80/Spectrum Validation (deferred past M0):** Running external `ZEXDOC`/`ZEXALL`/`FUSE` suites directly on VHDL `T80pa` / `tzxplayer` requires installing `ghdl` locally (`tests/external/README.md`).
2. **Active I/O Delay Contracts (`docs/issues/004`):** 91 active external pins (`dram_*`, `cram0_*`, `scal_*`) still need board-level `set_input_delay`/`set_output_delay` audit before final Quartus fit sign-off.
3. **Quartus Structural Map Gate & Full Fit (`quartus`, held):** All automated local rungs up to `simulation` pass; `gate-map` -> `fit` -> `pocket` await owner review to lift the Quartus hold.
