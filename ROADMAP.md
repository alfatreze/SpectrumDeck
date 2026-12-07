# SpectrumDeck Roadmap

**Updated:** 2026-12-07 · **Architecture:** [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md) · **UI Contract:** [UI_SPEC.md](design/UI_SPEC.md) · **Live State:** [CURRENT_STATUS.md](docs/CURRENT_STATUS.md)

## Ground Truth & Strategy Reset (Nov 2026)
- **What works today:**
  - Desktop/host toolchain (`host`): Catalog v1 compiler/decoder, 20 original cover fixtures, Tamzen/Departure Mono font atlases, `tools/desktop_companion.py`, `tools/pack_import.py`, and Rust/WASI `integrations/pocketsync/`.
  - Standalone diagnostic core `SpectrumDeck-SignalTap-V13` (`pocket`, Oct 15–16): 33% ALMs, 29% M10Ks, positive 4-corner core slack, booted on Pocket hardware, captured live SignalTap SPI traces, rendered page-0 titles, handled B-cancel/A-retry, and recovered from CRC errors (`ERROR 02`).
- **What failed / why we reset (`docs/DECISIONS.md` ADR-001..005):**
  - Oct 16–28 `R3`–`R19` Quartus experiments chased strict single-cycle 112 MHz timing on `T80`/`u765` while auto-rejecting on unplaced map swings and assembling builds via `prepare_*.py` regex patches.
  - Going forward: **single versioned RTL tree** (`src/fpga/`), **SymbiYosys `PROVED-BY` SDC constraints** for `ce_cpu_p`/`ce_u765` cadence, **structural-only map gates**, **3-tier independent oracles** (`ZEXDOC`/`ZEXALL`/`FUSE` + differential tracing, clean-room spec subagents, structure-aware fuzzing + automated mutation), and **Verilator-first + Icarus 4-state** simulation.

---

## Milestones & Dependency Order

| Milestone | Scope | Depends on | Concrete Exit Gate |
|---|---|---|---|
| **M0** Governance, Hygiene & Timing-Contract Reset *(complete — hardware-validated on Pocket)* | Workspace cleanup, `make verdict`, SymbiYosys `ce_cpu`/`ce_u765` proofs, 14 MHz PLL + `audio_control_cdc` + 32 KiB ROM/RAM wired in `src/fpga/`, clean 4-corner fit, Pocket boot | Baseline complete | `make verdict` passes; Fit #5 (`447e1aa2`) passed 16/16 checks; Spectrum 128K + `START`/`SELECT` verified on Pocket (`AT-011`) |
| **M1** Companion Transport & Guest-Hold FSM *(complete — hardware-validated on Pocket)* | Wire `companion_native_integration_island`, legacy adapter, slot router, and APF boot/guest-hold FSM in `core_top.sv` | M0 | SymbiYosys arbiter/CDC proofs + APF Protocol Monitor sim + Fit #3 (`c11a5332`) 16/16 green; `SPECTRUMDECK M1` hold + `0x0181` 16B transport probe + native 128K release verified on Pocket (`AT-015`) |
| **M2** Graphical Library Spike (`320x240` Cover UI) *(complete — hardware-validated on Pocket)* | Cyclone V M10K/MLAB-budgeted SRAM framebuffer/scanout compositor (KB-073), 32 KiB firmware loading real catalog/fonts/20 covers (`ADR-006`..`008`); Tier 1 core visual/input/audio fixes + `ENABLE_GENERAL_SOUND=0` (`ADR-009`) | M1 | `make visual-review` snapshots verified; Fit #4 (`e34d54f5da2f`) + `--update_mif` (`8122dcc68238`) 16/16 green; 20-game Library, Details, `SCREEN$` reveal & Pocket sign-off (`AT-018`) |
| **M3** Direct Launch & Advanced Native Mode *(complete — hardware-validated on Pocket)* | SNA/Z80 snapshot & TAP direct launch via unified IOCTL arbiter, Advanced native Spectrum boot, cancel/error recovery; Tier 2 MiSTer accuracy backports (`ADR-009`) | M2 | Clean-room spec harness + Verilator differential trace + real-title Pocket launch without physical keyboard (`0.4.1-m3`, `a3bad9be9dd8`, `.sna`/`.z80`/`.tap`/`.tzx` verified on silicon, `AT-021`) |
| **M4** Controls, Action Tray & Durable Persistence *(complete — hardware-validated on Pocket)* | Single input owner, per-release presets, physical capture/layers, live action tray, seamless loading curtain, A/B CRC persistence | M3 | Hardware-validated persistence via KB-001/004/008/254/255 nonvolatile slot + size table, Bordered/Borderless 70% scrim Action Tray & VKB, Virtual Keyboard, `controls.sav` persistence across exit/reload, and JTAG-verified `6127b88` cover transitions (`AT-026`) |
| **M5** Catalog Contract, Fuzzed Parsers & External Sync Interop *(complete — bilaterally locked with Tau Omega)* | Versioned machine-readable SD catalog contract (`sd-catalog-contract.v1.json`, `ADR-011`), drift-guard tests, structure-aware fuzzed C/Python binary parsers, firmware-aligned path limits (sync handled externally, e.g. Tau Omega) | Stable catalog ABI | Contract drift tests (`21108d4`) + Tau Omega `crates/tau-spectrum` lock (`0f9e417`) + `9600+2000+4000` fuzzer cases + automated mutants; external sync merge verified on Pocket with `controls.sav` preserved (`AT-025`, `AT-026`) |
| **M6** Live Overlay, Tape Accuracy & MVP Verification Matrix *(complete — hardware-validated on Pocket)* | Frame-boundary compositor integration, bordered/borderless modes, `tzxplayer.vhd` unhandled/empty-block fixes (`docs/issues/006`), `6127b88` cover-transition fix, `SD_VIEW_LOAD_ERROR` recovery screen, pre-launch global & per-game settings overrides, multi-format Pocket spot-check | M3, M4, M5 | Clean 4-corner M6 fit (`fit-1796613049-m6-fit1`, 16/16 GREEN) + `--update-mif` (`0.6.2-m6`, `414c8a19d714`) validated on Pocket across `.tap`, `.tzx`, `.z80`, `.sna`, Bordered/Borderless scrims, `Library -> Y`, `Details -> X` overrides (*Auf Wiedersehen Monty* `Fast Tape: Off`), and `Return to Library` (`AT-027`..`AT-029`) |
| **M7** Floppy Direct Launch & Extended Catalog (`ADR-011`, `ADR-012`) | Direct library launch for `.dsk` / `.trd` / `.mgt` floppy media reusing existing `+3`/TR-DOS/`+D` FPGA controllers via companion firmware, APF sector I/O, and contract v2 metadata/enrichment fields consumed by external sync tools (zero Pocket networking) | M5 | Floppy direct launch verified on Pocket + updated versioned contract & external sync round-trip verified cleanly without breaking existing `game_id` / `controls.sav` bindings |
| **M8** Independent SpectrumDeck Release *(complete — `1.0.0` packaged & verified)* | Separate core identity (`alfatreze.SpectrumDeck`), Assets/Saves namespace, attribution/notice audit (`NOTICE.md`, `SOURCE_PROJECTS.md`, `LICENSES/`), Issue 004 IOE/I/O closure (`IO_PORT_CLASSIFICATION.md`), user-safe `1.0.0` packaging, install/rollback check | M6 (M7 optional) | `check_pocket_json.py` + `check_package.py` + `apdt lint` (`0`E/`0`W) + `apdt verify-bitstream` (`match`) + `VERDICT OK` (`json,lint,fuzz`) pass on exact Pocket-validated `.rbf_r` (`414c8a19d714`); clean install preserving `boot.rom`/`index.bin`/`controls.sav` verified (`AT-030`) |

---

## Post-1.0 Hardware Scope Lock (`ADR-012`)
- **ULA+ (Do):** Expose existing compiled RTL toggle (`core_top.sv` `status[14]`, 0% extra FPGA area) in companion Settings (`On`/`Off`).
- **Floppy Direct Launch — `.dsk` / `.trd` / `.mgt` (Do, M7):** Reuse existing `+3`/TR-DOS/`+D` FPGA controllers with companion firmware, APF sector I/O, and catalog support.
- **Live GHDL VHDL CPU Suites (Do):** Host/VM-only verification of VHDL `T80pa` against `ZEXDOC`/`ZEXALL`/`FUSE` (0% FPGA area; requires `ghdl` on Mac/VM).
- **General Sound (Permanently Dropped):** Upgrade `ADR-009` (`ENABLE_GENERAL_SOUND = 0`) to permanent exclusion, reclaiming ~1,368 ALMs, 64 M10Ks, and 29 `CRAM0` pins permanently for Save States, Audio FX, and UI headroom.
- **ZX Spectrum Next -> Future Fork (`SpectrumDeck Next`):** Separate dedicated fork targeting ZX Next hardware exclusively, reusing SpectrumDeck's companion UI, catalog format, and control-mapping UX.

---

## M0 Execution Sequence (Active)
1. **Hygiene & Ladder (done in reset-v2):** Clean workspace, `AGENTS.md`, `analogue-pocket-dev` live symlink, `ladder.json` + `make verdict`.
2. **Formal Enable-Cadence Proofs (`formal-unbounded`):** Prove `ce_cpu_p`, `ce_u765`, and `ce_tape` minimum cycle spacing and reset/wait/IRQ edge behavior in SymbiYosys (`` `ifdef FORMAL `` + mutant kills). Bind each `set_multicycle_path` in `src/fpga/core/core_constraints.sdc` with `# PROVED-BY:`.
3. **Versioned RTL Integration (`src/fpga/core/`):** Wire the 14 MHz supervisor PLL (replacing gated `ce_7mp`), `audio_control_cdc` + `dcfifo`, reset release chains, and 32 KiB M10K ROM/RAM directly into `core_top.sv` and `ap_core.qsf`. Classify the 28 input / 214 output I/O delay gaps and `bridge_spiclk` constraints (`docs/issues/004`).
4. **External & Differential Simulation (`simulation`):** Run external Z80/Spectrum suites (`ZEXDOC`/`ZEXALL`/`FUSE` + Spectrum ROM boot) in compiled Verilator, plus short Icarus 4-state `X`-prop checks on reset/CDC boundaries and an APF Protocol Monitor check.
5. **Quartus Structural Map Gate -> One Clean Fit (`quartus` -> `pocket`):** Only after rungs 1–4 pass and the owner lifts the Quartus hold: run one structural map gate (RAM inference KB-052/058/256, zero ignored SDC filters KB-027, clock coverage, resource budget), then one 4-corner full fit, then Pocket baseline verification with a written checklist and `check_package.py`.
