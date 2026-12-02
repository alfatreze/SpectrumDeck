# SpectrumDeck Audit Trail

Chronological evidence ledger. Prior history (Oct 10–28, 2026) is preserved in `docs/archive/logs-2026-10/`.

---

## AT-001 — Ownership Audit, Workspace Reset & Verification Stack Adoption (2026-11-30)
- **Branch / Base:** `spectrumdeck/reset-v2` branched from `spectrumdeck/baseline-repair` (`4d34b56`), checkpoint commit `cf748da`.
- **Summary:**
  - Checkpointed salvageable in-progress RTL (`audio_control_cdc.sv`, audio boundary edits, `companion_native_integration_island.sv`, `companion_legacy_command_adapter.sv`, `companion_slot_update_router.sv`, `src/companion/native_ioctl_service.{c,h}`, and `export_quartus_input.py` firmware manifest contract).
  - Archived all 96 historical/active docs cleanly into `docs/specs/`, `docs/architecture/`, and `docs/archive/{logs-2026-10,baseline-repair-2026-10,diagnostic-target-v4-v13,timing-experiments-r1-r19,reviews-2026-10}/` with zero deletions.
  - Linked live `analogue-pocket-dev` skill (`.claude/skills/` and `.codex/skills/`) and adopted `pocket-testkit` ladder (`ladder.json`, `tools/{verdict,check_pocket_json,check_package,outcomes,check_rtl_lint}.py`).
  - Recorded ADR-001..004 in `docs/DECISIONS.md` and logged open blockers in `docs/issues/001..004`.
- **Evidence label:** `code-review`, `host` (see `make verdict` run at end of reset).
- **What was NOT run:** Formal proofs (`sby`), whole-core simulation (`iverilog`/`verilator`), Quartus map/fit (Quartus hold active), and Pocket hardware test.
- **Next gate:** M0 SymbiYosys enable-cadence proof -> versioned `src/fpga/core/` integration -> `make verdict`.

## AT-002 — M0 Step 1: SymbiYosys Formal Proofs & Legacy SDC Audit (2026-11-30)
- **Summary:**
  - Built 4 SymbiYosys (`smtbmc z3`) proofs under `tests/formal/` with `` `ifdef FORMAL `` hooks in `reset_release.sv`, `cdc_mailbox.sv`, and `companion_command_broker.sv`, plus `tools/run_formal.py` (`build/formal/` scratch) and wired `formal-bmc` (`formal-bounded`) + `formal-prove` (`formal-unbounded`) as automatic rungs in `ladder.json` and `Makefile`.
  - **Proven (`formal-unbounded`):** `ce_cadence` (`ce_u765`/`ce_tape`/`ce_wd1793` >= 2 `clk_sys` cycles via `turbo[0]==1`; `T80pa` `CEN = CEN_p & ~CEN_pol` prevents consecutive `T80` active `CEN` edges when `RESET_n==1`), `reset_release` (async assert + 3-edge release), `companion_broker` (mutual exclusion, legacy exclusion, zero-ticket adapter isolation).
  - **Proven (`formal-bounded`, depth 40 multiclock):** `cdc_mailbox` (payload immutability, 3-sync + 2-settle capture window, end-to-end data integrity across arbitrary clock ratios/phases).
  - **Mutants killed:** `5/5` (`mutant_turbo0`, `mutant_nocenpol`, `reset_release_2stage`, `cdc_mailbox_skip_settle`, `companion_broker_no_legacy_guard`).
  - **Audit findings (`code-review`):** Caught 4 unsound upstream legacy MCPs in `core_constraints.sdc` (`T80pa` outer wrapper + `OldNMI_n`, `u765` `sbuf`/`image_track_offsets`/`reset`/`img_mounted`, `tape`/`tzxplayer`, `load`, `turbosound`) and annotated `# PROVED-BY:` links on `cdc_mailbox` and `reset_release`. Updated `docs/issues/001`.
- **Evidence label:** `formal-unbounded`, `formal-bounded`, `host`, `code-review`.
- **What was NOT run:** Whole-core simulation (`sim`), Quartus map/fit (Quartus hold active), Pocket hardware test.
- **Next gate:** M0 Step 2 — narrow `core_constraints.sdc` to proven `ce`-gated cones and wire 14 MHz PLL, `audio_control_cdc`, and 32 KiB ROM/RAM in `src/fpga/core/`.

## AT-003 — M0 Step 2: Versioned 14 MHz PLL, 32 KiB ROM/RAM, Scoped Proven SDC & I/O Classification (2026-11-30)
- **Summary:**
  - Vendored 3-output `112/56/14 MHz` `spectrumdeck_main_pll` into `src/fpga/core/spectrumdeck_main_pll/` (stripped Quartus Error 125093 QIP self-include) and updated `src/fpga/ap_core.qsf`.
  - Wired `clk_pico` (14 MHz `mp1.outclk_2`) across `core_top.sv` (`supervisor_release`, `pico_mem_ready`, `u_cpu`, `pico_rom`, `pico_ram`, `osd_*`, `mmio_response`, `controller_input`, `icb.i_clk_sync`, `audio_mixer.control_clk`, `bridgeram`, IOCTL FSM), keeping guest/video `ce_7mp` untouched; added `assign aux_sda = 1'bZ;`.
  - Upgraded `core_top.sv` (`aw=13`), `src/firmware/system.ld` (`32K`), and `tools/build_firmware.py` (`ROM_BYTES=32768`), rebuilt `firmware.hex` (`14,137` B), and verified `validate_firmware_contract()`.
  - Replaced unsound blanket MCPs in `src/fpga/core/core_constraints.sdc` with strictly `# PROVED-BY:` scoped rules (`t80_u0_regs`, `u765_ce_regs`, `wd_ce_*`) plus `audio_mixer|control_crossing|settings` and 6 audio `reset_release` clear pins.
  - Upgraded `tools/check_rtl_lint.py` with QIP self-include, `# PROVED-BY:` SDC, forbidden legacy MCP, and 32 KiB firmware contract checks; published `docs/architecture/IO_PORT_CLASSIFICATION.md` (224-pin breakdown) and updated `docs/issues/001..004`.
- **Evidence label:** `host`, `formal-unbounded`, `formal-bounded`, `code-review`.
- **What was NOT run:** Whole-core simulation (`sim`), Quartus map/fit (Quartus hold active), Pocket hardware test.
- **Next gate:** M0 Step 3 — Verilator external Z80/Spectrum validation (`ZEXDOC`/`ZEXALL`/`FUSE`) + Icarus 4-state check + APF Protocol Monitor.

## AT-004 — M0 Step 3: Companion Parser Fuzzing & Dual-Simulator Supervisor + APF Monitor (2026-11-30)
- **Summary:**
  - Built structure-aware C parser fuzzer `tests/fuzz/fuzz_companion_parsers.c` + `tools/run_fuzz.py` compiled with ASan+UBSan (`-fsanitize=address,undefined`) and `mmap`/`mprotect(..., PROT_NONE)` tail guard pages, running 9,600 structure-aware cases (including CRC-32 repair for `SDCP`/`SDLR`) across `catalog_reader.c` (`SDEKIDX1`), `controls_launch.c` (`SDCP`/`SDLR`), and `native_ioctl_service.c`; killed `2/2` seeded OOB/underflow parser mutants.
  - Built dual-simulator supervisor + APF Protocol Monitor harness (`tests/sim/tb_supervisor_apf_system.sv`, `tests/sim/apf_protocol_monitor.sv`, `tests/sim/sim_mf_datatable.v`, `tools/run_sim.py`) running compiled 32 KiB `src/firmware/firmware.hex` on `picorv32` + `reset_release` + `core_bridge_cmd` + `supervisor_mmio` + `controller_snapshot` + `audio_control_cdc` across 4 asynchronous clock domains (`clk_74a`, `clk_pico`, `clk_sys`, `audio_mclk`).
  - Both compiled `Verilator` and 4-state `Icarus` passed (`SIM PASS: cmds=6 fetches=152 cont1=0xa55a audio=0x43`) and killed `2/2` mutants (`-DMUTANT_WRONG_BASE` caught in Verilator; uninitialized `audio_control_cdc.controls_valid` X-propagation caught in Icarus 4-state).
  - Wired `fuzz` (`host`) and `sim` (`simulation`) as automatic rungs in `Makefile` (`test-fuzz`, `test-sim`) and `ladder.json`, and documented missing local `ghdl` prerequisite for VHDL `T80pa` `ZEXDOC`/`ZEXALL`/`FUSE` runs in `tests/external/README.md`.
- **Evidence label:** `simulation`, `formal-unbounded`, `formal-bounded`, `host`, `code-review`.
- **What was NOT run:** External VHDL `T80pa` Z80 suites (`ZEXDOC`/`ZEXALL`/`FUSE` — blocked locally on missing `ghdl`), Quartus map/fit (Quartus hold active), and Pocket hardware test.
- **Next gate:** Owner review of automated `simulation` ladder and decision to lift Quartus hold for structural `.map.rpt` gate (`make gate-map`) + single 4-corner full fit (`make fit`).

## AT-005 — Pre-Quartus M0+M1 Hardening: Structural Map/STA Gate, M1 Formal Proofs & 91-Pin KB Checklist (2026-11-30)
- **Summary:**
  - Built `tools/check_map_gate.py` implementing ADR-005 structural-only Quartus Prime Lite `.map.rpt`/`.sta.rpt` gating (fatal errors `10028`/`12152`/`125093`, KB-010 CDC `ALTSHIFT_TAPS` check, inferred RAM summary + baseline uninferred node diff, Cyclone V `5CEBA4F23C8` ALM/M10K/MLAB/DSP/224-pin ceilings, STA ignored-filter/clock-coverage checks while explicitly ignoring noisy `Warning (332054)`). Verified via `tests/host/test_check_map_gate.py` on preserved core & diagnostic reports + 5 structural report mutants.
  - Added two M1 standalone SymbiYosys harnesses under `tests/formal/` (without modifying `core_top.sv` or `ap_core.qsf`):
    - `companion_guest_hold` (`prove` depth 12 + `cover` depth 25, `async2sync` on `companion_guest_launch_bus` + `companion_guest_launch_control` + `reset_release`, mutant kill dropping `transport_idle` guard on `commit`).
    - `companion_slot_router` (`bmc` depth 35 + `cover` depth 45, `multiclock on` on `companion_update_event_channel` + `cdc_mailbox` + `companion_slot_update_router`, fail-closed overflow & catalog-withholding proofs, mutant kill leaking catalog slot to native).
  - Updated `tools/run_formal.py` (`4` unbounded proofs, `2` bounded proofs, `6` covers, `7/7` mutants killed).
  - Updated `docs/architecture/IO_PORT_CLASSIFICATION.md` and `docs/issues/004-active-io-and-spiclk-constraints.md` with the evidence-graded `analogue-pocket-dev` KB timing checklist (`KB-154`, `KB-155`, `KB-027`, `KB-011`, `KB-014`, `KB-081`, `KB-148`) across all 91 active external pins.
- **Evidence label:** `simulation`, `formal-unbounded`, `formal-bounded`, `host`, `code-review`.
- **What was NOT run:** Quartus synthesis/map/fit (Quartus hold active — structural gate verified offline against preserved reports + synthetic mutants), external VHDL `T80pa` suites (missing `ghdl`), and Pocket hardware test.
- **Next gate:** Owner lifts Quartus hold -> run M0 Quartus map + `tools/check_map_gate.py` -> single 4-corner fit (`KB-011`) -> Pocket baseline -> M1 `core_top.sv` integration.

## AT-006 — M0 Structural Map Gate & First 4-Corner Quartus Fit (`Fit #1`) (2026-11-30)
- **Summary:**
  - Owner lifted Quartus hold. Ran clean M0 synthesis + post-map SDC verification via `tools/run_quartus_vm.py` + `tools/check_post_map_sdc.tcl` + `tools/check_map_gate.py` on the build VM (`Quartus Prime Lite 25.1std.0`): `OK: map-gate profile=core alms=14530 mem_bits=1575008 mlab_bits=0 dsp=14 pins=224 rams=28 clocks=14` (`0` errors, `0` ignored SDC filters, `0` `no_clock`/`multiple_clock`/`loops`).
  - Completed clean 4-corner full fit + assembly (`build/core.rbf_r`, `1,832,960` bytes, SHA-256 `fccbac15ca8694e814d9b3a38496f452a891fe449cd04242d340cab646f97d64`):
    - **Footprint:** `14,157 / 18,480` ALMs (`77%`), `202 / 308` M10K blocks (`66%`), `1,575,008 / 3,153,920` block memory bits (`50%`, confirming 32 KiB `pico_rom`/`pico_ram` M10K inference), `14 / 66` DSPs (`21%`), `2 / 4` PLLs (`50%`), `224 / 224` pins, `104` IOE registers (`68` packed + `36` duplicated).
    - **4-Corner Hold:** PASS across all 4 corners (`+0.317 ns` Slow 85C, `+0.306 ns` Slow 0C, `+0.153 ns` Fast 85C, `+0.137 ns` Fast 0C).
    - **Setup:** PASS on 8/9 clocks including `clk_pico` (`14 MHz`, `+3.125 ns`, `50.4 MHz` Fmax) and `clk_56` (`+0.873 ns`, `69.6 MHz` Fmax) and both Fast corners (`+3.202 ns` / `+3.342 ns`); `clk_sys` (`112 MHz`, `98.73 MHz` Fmax) failed Slow 85C (`-1.201 ns`, TNS `-13.659 ns`) and Slow 0C (`-1.394 ns`, TNS `-13.960 ns`).
    - **Recovery:** Root-caused `-4.491 ns` (`clk_74a -> clk_56`, 2 endpoints) cleanly to unexempted `clrn` pins on `dcfifo`'s internal `dffpipe_3dc:wraclr` synchronizer (`write_aclr_synch = "ON"` in `sync_fifo.sv`).
  - Applied `# PROVED-BY:` `wraclr` async-clear exemption in `core_constraints.sdc`, switched `ap_core.qsf` `NUM_PARALLEL_PROCESSORS` to `ALL`, wired `Makefile` `gate-map`/`fit`, and added `tools/report_fit_timing.tcl` for worst-path reporting in Fit #2.
- **Evidence label:** `quartus` (map passed, fit `bug-found` on 2 `wraclr` recovery pins + `clk_sys` Slow setup), `simulation`, `formal-unbounded`, `formal-bounded`, `host`.
- **What was NOT run:** Pocket hardware boot test of M0 Fit #1, external VHDL `T80pa` suites (missing `ghdl`).
- **Next gate:** Run 4-core M0 Map Gate + Fit #2 to verify `wraclr` recovery closure and extract exact `112 MHz` `clk_sys` top failing paths.

## AT-007 — M0 4-Corner Quartus Timing Closure (`Fit #2` Diagnosis -> `Fit #3` Clean Green) (2026-11-30)
- **Summary:**
  - **Fit #2 (4 cores, `68` min fit, `build/core.rbf_r` `1,836,320` B):** Closed all 4 Recovery corners (`+2.777` to `+5.987 ns`, verifying `audio_fifo_wraclr` exemption), all 4 Hold corners, all 4 Removal corners, and both Fast Setup corners. `tools/report_fit_timing.tcl` isolated **100% of the top 25 failing paths** on Slow 85C (`-0.753 ns`) and Slow 0C (`-0.943 ns`) as `core_top:ic|T80pa:cpu|T80:u0|NMICycle -> F[0/4]`, caused by `core_constraints.sdc` excluding `{ic|cpu|u0|*NMI* ic|cpu|u0|*nmi*}` which accidentally dropped `CEN`-gated `NMICycle` (`T80.vhd:1265-1332`) alongside raw-`CLK_n` `OldNMI_n`/`NMI_s`.
  - **SDC surgical fix:** Narrowed exclusion to `{ic|cpu|u0|*OldNMI_n* ic|cpu|u0|*NMI_s*}`, verified `tools/check_rtl_lint.py` + 4-core map gate (`alms=14530`, `mem_bits=1575008`, `pins=224`, `rams=28`, `clocks=14`, `0` ignored filters).
  - **Fit #3 (clean 4-corner green pass):** Zero `Critical Warning (332148)` across the entire multi-corner report:
    - `Slow 1100mV 85C`: Setup **`+0.000 ns`**, Hold **`+0.292 ns`**, Recovery **`+2.520 ns`**, Removal **`+0.830 ns`**
    - `Slow 1100mV 0C`: Setup **`+0.017 ns`**, Hold **`+0.282 ns`**, Recovery **`+2.874 ns`**, Removal **`+0.770 ns`**
    - `Fast 1100mV 85C`: Setup **`+3.164 ns`**, Hold **`+0.107 ns`**, Recovery **`+5.374 ns`**, Removal **`+0.300 ns`**
    - `Fast 1100mV 0C`: Setup **`+3.344 ns`**, Hold **`+0.036 ns`**, Recovery **`+5.774 ns`**, Removal **`+0.268 ns`**
    - **Footprint & Package:** `14,163 / 18,480` ALMs (`77%`), `202 / 308` M10K blocks (`66%`, `50%` bits), `14 / 66` DSPs (`21%`), `104` IOE registers (`68` packed + `36` duplicated), `build/core.rbf_r` (`1,830,308` bytes, SHA-256 `efe26492cd5891f8056dfa9f216fe9f555f998323413369637c7037be8d5f4ee`).
- **Evidence label:** `quartus` (clean 4-corner pass), `simulation`, `formal-unbounded`, `formal-bounded`, `host`.
- **What was NOT run:** Pocket hardware boot test of Fit #3 `build/core.rbf_r`, external VHDL `T80pa` suites (missing `ghdl`).
- **Next gate:** Pocket baseline smoke-test of `build/core.rbf_r` (`pocket`), 91-pin active I/O SDC delay audit (`docs/issues/004`), and M1 `core_top.sv` companion island integration.

## AT-008 — openFPGA Pocket Core Package (`alfatreze.SpectrumDeck`) & Platform Image (2026-11-30)
- **Summary:**
  - Created `tools/package_pocket_release.py` to build a clean openFPGA Analogue Pocket release under `dist/Cores/alfatreze.SpectrumDeck/`, `dist/Platforms/spectrumdeck.json`, `dist/Platforms/_images/spectrumdeck.bin`, `dist/Assets/spectrumdeck/`, and SD-root zip `build/releases/alfatreze.SpectrumDeck_0.1.0-m0_2026-11-30.zip`.
  - Reused Tau Alpha author identity (`author: "alfatreze"`) and `36×36` author `icon.bin` (`2,592` B), set `framework.version_required: "2.1"` (`check_pocket_json.py` -> `OK`, `0` errors / `0` warnings), packed Fit #3 `build/core.rbf_r` as `bitstream.rbf_r` (`check_package.py` -> `efe26492cd5891f8 SAME`), and generated a new `521×165` monochrome 90°-CCW 16-bit LE platform banner (`spectrumdeck.bin`, `171,930` B) verified visually via round-trip decode (`build/previews/platform_spectrumdeck_banner.png`).
  - Updated `ladder.json` `json` and `package` rungs to point to `dist/Cores/alfatreze.SpectrumDeck`.
- **Evidence label:** `host` (`check_pocket_json.py`, `check_package.py`, round-trip image decode).
- **What was NOT run:** Live Pocket SD-card boot test (`pocket`).
- **Next gate:** Extract release onto Pocket SD root (adding `boot.rom` under `/Assets/spectrumdeck/alfatreze.SpectrumDeck/`) and smoke-test on hardware.

## AT-009 — Verified SD-Card Install (`alfatreze.SpectrumDeck` -> `/Volumes/Pock`) (2026-12-01)
- **Summary:**
  - Created `tools/install_pocket_core.py` implementing Tau Alpha's `CARD_INSTALL_PROCEDURE.md` workflow: pre-flight JSON/bitstream validation, SHA-256-verified backup (`build/card-backups/Pock-20261201-000120/`), SHA-256-verified copy of all 14 package files (`Cores/alfatreze.SpectrumDeck/*`, `Platforms/spectrumdeck.json`, `Platforms/_images/spectrumdeck.bin`, `boot.rom` carried from `dave18.ZXSpectrum`, and `Manic Miner.tzx` carried into `Assets/spectrumdeck/common/`), on-card `check_pocket_json.py` + `check_package.py` verification (`efe26492cd5891f8 SAME`), clearing of all 5 `/System/*_cache.bin` catalog caches (`KB-056`), scoped macOS metadata cleanup (`18` `._*`/`.DS_Store` files), and safe `diskutil eject /Volumes/Pock`.
- **Evidence label:** `host` (`check_pocket_json.py` + `check_package.py` on mounted card).
- **What was NOT run:** Power-on Pocket hardware boot test (`pocket` — awaiting user run on physical device).
- **Next gate:** Insert ejected SD card into Analogue Pocket, launch `Computer -> SpectrumDeck -> SpectrumDeck (0.1.0-m0)`, and report boot/video/audio/input result.

## AT-010 — APF `0x0140` Ready-to-Run Deadlock Fix, `112 MHz` Timing Closure & Fit #5 Green Package (2026-12-01)
- **Summary:**
  - Hardware test of Fit #3 (`efe26492`) on Analogue Pocket failed APF boot with `"Error in framework, core not ready to run"`.
  - **Root cause (`docs/issues/005`):** In `src/fpga/core/core_bridge_cmd.v`, `!bridge_reset_n` unconditionally overwrote `tstate <= TARG_ST_IDLE`, canceling `TARG_ST_READYTORUN` (`0x0140`) before Pocket could send `0x0011` (*Reset Exit*). Fixed in `eaa9acb` alongside wiring `.target_dataslot_err_s` and `.rst(1'b0)` in `src/fpga/core/core_top.sv`, and upgraded `tests/sim/tb_supervisor_apf_system.sv` to require `0x636D_0140` + `0x6F6B_0000` ack before `0x0011`.
  - **Timing closure (`75387e1`):** Fit #4 (`eaa9acb`) passed APF boot sim and 14/16 timing checks, dipping to `-0.410 ns` (Slow 85 °C) / `-0.243 ns` (Slow 0 °C) on two `112 MHz` clusters (`sdram.sv` refresh comparator -> `SDRAM_A`/`SDRAM_BA`; `T80pa` -> `u765.sv`). Pre-registering `sdram.sv` comparators/`new_addr` and registering `rd`/`wr` strobes in `u765.sv` cleared `VERDICT OK` locally with zero new SDC exceptions.
  - **Fit #5 Result:** `check_map_gate.py` `PASS` (`14,441` ALMs, `1,575,008` mem bits, `28` RAMs, `14` clocks), **16/16 timing checks GREEN**:
    - `Slow 1100mV 85C`: `+0.002 ns` setup, `+0.323 ns` hold, `+3.165 ns` rec, `+0.819 ns` rem
    - `Slow 1100mV 0C`: `+0.275 ns` setup, `+0.310 ns` hold, `+3.512 ns` rec, `+0.720 ns` rem
    - `Fast 1100mV 85C / 0C`: `+3.193 / +3.322 ns` setup, `+0.155 / +0.081 ns` hold, `+5.851 / +6.183 ns` rec, `+0.295 / +0.263 ns` rem
    - Footprint & Package: `14,024 / 18,480` ALMs (`76%`), `202 / 308` M10Ks (`66%`), `14 / 66` DSPs (`21%`), `0` `Critical Warning (332148)`, `build/core.rbf_r` (`1,824,388 B`, SHA-256 `447e1aa227251a897a87e356bf104958e233517424deed5c8a82950cc040bcda`).
  - Repackaged `dist/Cores/alfatreze.SpectrumDeck/` and `build/releases/alfatreze.SpectrumDeck_0.1.0-m0_2026-11-30.zip` (`check_pocket_json.py` `OK`, `check_package.py` `SAME`).
- **Evidence label:** `quartus` (Fit #5 green across 16 checks), `simulation`, `formal-unbounded`, `formal-bounded`, `host`.
- **What was NOT run:** Pocket hardware boot test of Fit #5 `build/core.rbf_r` (`pocket`).
- **Next gate:** Re-install updated package onto Pocket SD card (`tools/install_pocket_core.py`) after user confirmation and verify hardware boot.

## AT-011 — M0 Pocket Hardware Boot Sign-Off (`Fit #5`, 2026-12-01)
- **Summary:**
  - Installed repackaged Fit #5 core (`alfatreze.SpectrumDeck`, `0.1.0-m0`, `bitstream.rbf_r` SHA-256 `447e1aa227251a89`) onto `/Volumes/Pock` via `tools/install_pocket_core.py --yes` (`build/card-backups/Pock-20261201-094606`, `14` files SHA-256 verified, `5` `/System/*_cache.bin` caches cleared, safely ejected).
  - User verified live boot on physical Analogue Pocket past the APF framework check into the Spectrum 128K menu screen, and confirmed both `START` (OSD Menu) and `SELECT` (Virtual Keyboard) respond normally (D-pad/A/B appear inactive on the 128K menu solely because the inherited core defaults to Kempston joystick mode).
  - Closes M0 hardware exit gate (`ROADMAP.md`, `docs/issues/005`); full game/audio/tape playback remains an optional user smoke-check while active milestone moves to M1.
- **Evidence label:** `pocket` (physical Analogue Pocket boot + `START`/`SELECT` OSD verification of `447e1aa2`), `quartus`, `simulation`, `formal-unbounded`, `formal-bounded`, `host`.
- **What was NOT run:** Live in-game audio/tape playback check, external VHDL `T80pa` suites (missing `ghdl`).
- **Next gate:** Begin **M1** (`companion_native_integration_island`, legacy adapter, slot update router, and guest-hold FSM wiring into `core_top.sv`).

## AT-012 — M1 Quartus Map Pass, Fit Launch & M2 Tau Alpha/Helios Architecture Adoption (`ADR-006`..`ADR-008`, 2026-12-01)
- **Summary:**
  - **M1 Synthesis & Fit Progress:** M1 commit `13ae278` (wiring `companion_native_integration_island`, `companion_update_event_channel`, `companion_slot_update_router`, `core_bridge_cmd #(.DIRECT_BRIDGE_CMD(1))`, `integration_guest_reset_n` Z80 hold + audio mute, and `SPECTRUMDECK M1` boot-hold firmware) passed `make verdict` (`VERDICT OK`, `87,635` Verilator instruction fetches, `208` boot ROM blocks) and passed the Quartus Prime Lite 25.1 structural `--stage map` gate on the first try (`OK: map-gate profile=core alms=15436 mem_bits=1577056 mlab_bits=0 dsp=14 pins=224 rams=29`, `0` ignored SDC filters, `remote_dir=/tmp/spectrumdeck-m0-map-20261201-111503`). Full 4-corner `--stage fit` launched in background (`task-1720`).
  - **M2 Architectural Decisions (`ADR-006`..`ADR-008`):** Audited SpectrumDeck's M2 UI/asset specs against **Tau Alpha** (`/Users/abel.santos/Downloads/DEV PROJECTS/Tau Alpha/tau-alpha/`) and **Helios** (`HELIOS_SPEC.md`, `FONT_SPEC.md`, `IMAGE_FORMATS.md`, `view_core.h`, `helios_core.h`, `library_core.h`). Owner approved and locked all three recommendations in `docs/DECISIONS.md` (`TECHNICAL_SPEC.md`, `design/UI_SPEC.md`, `docs/specs/COMPANION_ASSETS.md`):
    - **ADR-006:** `SDEKART1` v1.1 per-cover 224-color palette (`672 B` RGB888 at `32–255`, offline median-cut + Floyd-Steinberg, ~9.0 KB/tile) swapped via the existing double-buffered hardware palette, aspect-preserved `80×104` fitting, and firmware cover reuse key.
    - **ADR-007:** Bake `Departure Mono 22 px` wordmark as a ~400 B 1-bit sprite, keep minimal 1-bit ROM rescue font, pin 4 core `Tamzen` strikes (`12R`, `12B`, `14B`, `20B` ≈ `34 KB`) in SRAM staging, and add build-time string-fit checks, single-source UTF-8/Latin-1 folding (`?` fallback), and hardware pixel read-back self-test (declining 4-bit AA `font_ram`).
    - **ADR-008:** Adopt Helios-lite pure-C, host-tested `view_core` + named dirty-region transitions + off-screen `BLIT_READY` boot probe (declining beam-racing gating), extend `SDEKIDX1` v1.1 with a 27-entry A–Z jump table and collection-name table, and enforce CP437-safe SD paths for external loose media (`BUG-001`).
- **Evidence label:** `quartus` (M1 `--stage map` gate passed; `--stage fit` running), `simulation` (M1 `VERDICT OK`), `code-review` (M2 Tau Alpha/Helios architectural audit).
- **What was NOT run:** M1 4-corner Quartus `--stage fit` completion (`task-1720` in flight) and M1 Pocket hardware boot test; M2 RTL/C implementation not started.
- **Next gate:** Collect M1 `--stage fit` results -> repackage (`0.2.0-m1`) and hardware-validate M1 on Pocket; in parallel, audit inherited ZX Spectrum core + MiSTer upstream improvements.

## AT-013 — Original Core / MiSTer Upstream Audit & Bug-Fix Schedule (`ADR-009`, 2026-12-01)
- **Summary:**
  - Audited inherited `dave18/OpenFPGA_ZX-Spectrum` (`e1c5b61`, v0.7.0), its embedded 2016–2019 `MiSTer-devel/ZX-Spectrum_MISTer` core modules, Fit #5 Quartus resource/timing breakdowns (`build/quartus-m0-fit/`), and upstream GitHub issues/commits (`2024–2026`).
  - Documented Pocket adapter bugs (`ula.sv` 258/322 px active widths & `dave18` #8 sliver, permanent FDD LED box, broken `mode512` 7 MHz clamp, Kempston `#1F` active under `menu_state`, broken Port `#FE` Issue 2/3, mixed unsigned/signed `pre_l`/`pre_r` audio overflow wrap, NMI audio reset, `sound_i2s` MSB typo, `AUTO_KEY` 14 MHz timing, `pause_z80` download deadlock) and upstream MiSTer backports (`128K .sna`, `.z80` AY restore, YM2149 R13 & noise LFSR, T80 flags, `wd1793` Type I sector fix, custom `.tap` resume, `smart_tape` `seek_pending` 112 MHz pipelining).
  - Owner approved `ADR-009`: schedule Tier 1 adapter fixes into M2, Tier 2 MiSTer accuracy backports into M3, and gate General Sound (`gs.v` + `cram0` `psram.sv`: `64` M10Ks, `1,368` ALMs) behind reversible `ENABLE_GENERAL_SOUND = 0` by default.
- **Evidence label:** `code-review` (source + upstream commit/issue + Fit #5 report audit; no RTL edits applied yet).
- **What was NOT run:** RTL edits and synthesis benchmarks for M2/M3 fixes (scheduled after M1 Quartus fit & Pocket validation).
- **Next gate:** Collect M1 `--stage fit` results (`task-1720`) -> repackage & Pocket-verify M1 -> begin M2 with `ADR-006`..`ADR-009`.

## AT-014 — M1 4-Corner Quartus Timing Closure (`Fit #1`..`Fit #3`) & `0.2.0-m1` Package (2026-12-01)
- **Summary:**
  - **M1 Fit #1 (`13ae278`, `14,768 / 18,480` ALMs [80%], `203 / 308` M10Ks [66%], `build/core.rbf_r` `1,850,244 B` `3caa4384`):** Passed 14/16 timing checks (zero M1 companion paths failing). Slow setup on `clk_sys` (`112 MHz`) dipped to `-0.553 ns` (`TNS -3.032 ns`) at Slow 85 °C and `-0.400 ns` (`TNS -1.045 ns`) at Slow 0 °C across legacy `smart_tape` comparator chains (`28/30` paths) and `wd1793:edsk_addr[1]->[2]` (`2/30` paths, missing `edsk_addr*` in `wd_ce_to`).
  - **Timing closure step 1 (`333c26f`):** Pre-registered `read_cnt_nz`, `tick_nz`, `bitcnt_le1`, `bitcnt_nz` flags in `src/fpga/core/tape.sv` and added `ic|wd1793|edsk_addr*` to `wd_ce_to` in `src/fpga/core/core_constraints.sdc` (`# PROVED-BY: ce_cadence.sby`), verified full `make verdict` (`VERDICT OK`). **M1 Fit #2** cleared every `tape.sv` and `wd1793` path (`Slow 0 °C -0.016 ns` / `TNS -0.027 ns`, `Slow 85 °C -0.374 ns` / `TNS -2.636 ns`, `14,746` ALMs), isolating all 30 remaining worst paths to the 32-M10K `dpram:vram` Port A write-enable fanout.
  - **Timing closure step 2 (`75999ee`):** Registered `vram` Port A write inputs (`vram_waddr_r`, `vram_wdata_r`, `vram_wren_r`) on `112 MHz` `clk_sys` (`src/fpga/core/core_top.sv`) and verified `json`/`lint`/`sim` (`VERDICT OK`).
  - **M1 Fit #3 (`75999ee` — CLEAN 16/16 GREEN PASS):** Zero `Critical Warning (332148)` across the entire 4-corner report:
    - `Slow 1100mV 85C`: Setup **`+0.238 ns`**, Hold **`+0.308 ns`**, Recovery **`+2.664 ns`**, Removal **`+0.822 ns`**
    - `Slow 1100mV 0C`: Setup **`+0.234 ns`**, Hold **`+0.292 ns`**, Recovery **`+2.998 ns`**, Removal **`+0.767 ns`**
    - `Fast 1100mV 85C`: Setup **`+2.941 ns`**, Hold **`+0.088 ns`**, Recovery **`+5.518 ns`**, Removal **`+0.291 ns`**
    - `Fast 1100mV 0C`: Setup **`+3.108 ns`**, Hold **`+0.030 ns`**, Recovery **`+5.881 ns`**, Removal **`+0.260 ns`**
    - **Footprint & Package:** `14,730 / 18,480` ALMs (`80%`), `203 / 308` M10K blocks (`66%`, `50%` bits), `14 / 66` DSPs (`21%`), `29` inferred RAMs, `0` MLAB bits, `build/core.rbf_r` (`1,864,640 B`, SHA-256 `c11a5332fe7044e1bb125265c7ce08254ba78b34e1306843e02646bf69f2ca06`), repackaged as `0.2.0-m1` (`check_pocket_json.py` `OK`, `check_package.py` `SAME`).
- **Evidence label:** `quartus` (clean 4-corner pass), `simulation`, `formal-unbounded`, `formal-bounded`, `host`.
- **What was NOT run:** Pocket hardware boot/probe verification of `0.2.0-m1` (`c11a5332fe7044e1`).
- **Next gate:** After owner confirmation, install `0.2.0-m1` onto `/Volumes/Pock` via `tools/install_pocket_core.py --yes` and verify `SPECTRUMDECK M1` guest hold + `0x0181` companion probe + `A` release to Spectrum 128K on Pocket hardware.

## AT-015 — M1 Pocket Hardware Sign-Off (`0.2.0-m1`, Fit #3, 2026-12-01)
- **Summary:**
  - Installed packaged M1 Fit #3 release (`alfatreze.SpectrumDeck`, `0.2.0-m1`, `bitstream.rbf_r` SHA-256 `c11a5332fe7044e1`) onto `/Volumes/Pock` via `tools/install_pocket_core.py --yes` (`build/card-backups/Pock-20261201-215910`, `14` files SHA-256 verified `SAME`, `5` `/System/*_cache.bin` caches cleared, safely ejected).
  - Verified live execution on physical Analogue Pocket across three hardware captures on `/Volumes/Pock/Memories/Screenshots/`:
    - `20261201_225914.png`: Booted cleanly into `SPECTRUMDECK M1` pre-launch gate with `GUEST: HELD (Z80 RESET)` (black held guest canvas) and `TRANSPORT: OK (16B)` from the live `0x0181` companion transport probe.
    - `20261201_225928.png`: Pressing `A` streamed `boot.rom` via `native_ioctl_transfer` and released the Z80 cleanly via `guest_release_native()` into Spectrum 128K (`© 1986 Sinclair Research Ltd`).
    - `20261201_230045.png`: Re-entry returned cleanly to `SPECTRUMDECK M1` with Z80 held and `TRANSPORT: OK (16B)` green.
  - Closes M1 hardware exit gate (`ROADMAP.md`); active milestone advances to **M2** (`ADR-006`..`ADR-009`).
- **Evidence label:** `pocket` (physical Analogue Pocket M1 hold, `0x0181` transport probe, and `boot.rom` + Z80 release verification of `c11a5332fe70`), `quartus`, `simulation`, `formal-unbounded`, `formal-bounded`, `host`.
- **What was NOT run:** M2 `320×240` SRAM framebuffer UI and Tier 1/2 core fixes.
- **Next gate:** Begin **M2** (`320×240` SRAM framebuffer/scanout/compositor RTL, Helios-lite pure-C UI, `ADR-006`..`ADR-009`).

## AT-016 — M2 Graphical Library Spike (`bf28119`..`f14edf9`), 4-Corner Fit #3 Closure & `0.3.0-m2` Package (2026-12-02)
- **Summary:**
  - **Slice 1 (`bf28119` — RTL + Tier 1 Fixes + General Sound Gating):** Implemented `256 KB` async SRAM (`AS6C2016-55BIN`) double-buffered `320×240` 8-bit indexed + 1-bit coverage-mask graphics subsystem (`sd_sram_ctrl`, `sd_draw_engine`, `sd_scanout`, `sd_compositor`, `sd_gfx_subsystem` at `0x7000_0000`), reversible `ENABLE_GENERAL_SOUND = 0` gating (`ADR-009`), and Tier 1 Pocket adapter fixes (`ula.sv` exact `320`/`256` active widths & `hc_next == 302` bordered `PVBlank` alignment, `mode512` 7 MHz averaging without clock muxing, Kempston suppression while UI/menu active, Issue 2/3 Port `#FE`, signed 18-bit audio mixer saturation, NMI/pause audio fixes, `sound_i2s` MSB sign fix, 14 MHz `AUTO_KEY` scaling, `START`/`SELECT` L-trigger guard).
  - **Slice 2 (`d659f9e` — Host Assets v1.1 & `make visual-review`):** Extended `SDEKIDX1` v1.1 (`248 B` `NAV1` A–Z jump + collection table, CP437 path validation), `SDEKART1` v1.1 (`9,008 B/tile` with per-cover `672 B` RGB888 palettes `32..255` & aspect fit), `164×20` `"SpectrumDeck"` wordmark sprite (`420 B` payload), `4` core `Tamzen` strikes (`34,124 B`), single-source UTF-8 folding (`tools/text_fold.py` -> `src/companion/text_fold.h`), build-time pixel-fit gate, C `catalog_reader` v1.1 + fuzzer updates, and 4-screen golden previews in `build/previews/`.
  - **Slice 3 (`27b9d81` — Helios-Lite C Firmware & Dataslots):** Implemented zero-allocation C companion (`view_core`, `sd_gfx`, `sd_font_art`, `sd_shell`, `companion_bridge`) with `BLIT_READY` self-test and M1 OSD fallback linked at `31,768 / 32,768 B` ROM & `10,020 / 32,768 B` RAM, plus optional `0x200` `boot.rom` and deferred companion slots (`0x1000`–`0x1005`) in `dist/Cores/alfatreze.SpectrumDeck/data.json`.
  - **Slice 4 (`c3f5647`, `f14edf9` — 4-Corner Quartus Fit #1..#3 Closure & Package):**
    - **M2 Fit #1 (`27b9d81`, `14,759 / 18,480` ALMs [80%], `145 / 308` M10K [47%], `0` MLAB, `core.rbf_r` `0d6f93c3`):** Confirmed **58 net M10Ks reclaimed** and zero failing paths in `sd_gfx_subsystem` or `clk_pico` (`+3.003 ns`), exposing `-0.976 ns` Slow Setup across combinational `ULA -> Rx/Gx/Bx` cross-PLL video (`general[1]` `clk_56`).
    - **M2 Fit #2 (`c3f5647`, `14,648 / 18,480` ALMs [79%], `145 / 308` M10K [47%], `core.rbf_r` `0b565c70`):** Eliminated the `-0.976 ns` `clk_56` miss completely (`general[1]` closed); only `-0.004 ns` (85 °C) on `ULA:tmx_cfg[2] -> ula_g_q[0]` and `-0.012 ns` (0 °C) on `T80:u0|A[14] -> sdram:save_addr` remained on `clk_sys`.
    - **M2 Fit #3 (`f14edf9` — CLEAN 16/16 GREEN PASS):** Fixed both paths via 2-stage ULA pixel pipeline, registered `rom_load_addr`, and `sdram.sv` `save_addr[0]` optimization. Zero `Critical Warning (332148)`:
      - `Slow 1100mV 85C`: Setup **`+0.068 ns`**, Hold **`+0.288 ns`**, Recovery **`+5.593 ns`**, Removal **`+0.826 ns`**
      - `Slow 1100mV 0C`: Setup **`+0.205 ns`**, Hold **`+0.277 ns`**, Recovery **`+5.790 ns`**, Removal **`+0.709 ns`**
      - `Fast 1100mV 85C`: Setup **`+2.569 ns`**, Hold **`+0.106 ns`**, Recovery **`+7.120 ns`**, Removal **`+0.299 ns`**
      - `Fast 1100mV 0C`: Setup **`+2.772 ns`**, Hold **`+0.078 ns`**, Recovery **`+7.312 ns`**, Removal **`+0.266 ns`**
    - **Footprint & Package:** `14,772 / 18,480` ALMs (`80%`), `145 / 308` M10K blocks (`47%`, `1,090,656` bits `35%`), `13 / 66` DSPs (`20%`), `32` inferred RAMs (`0` MLAB bits), `build/core.rbf_r` (`1,690,304 B`, SHA-256 `1e634bdc6d35f6033b13295b57c739650309d255c4c7253642e0b0f82e9956da`), packaged as `0.3.0-m2` (`build/releases/alfatreze.SpectrumDeck_0.3.0-m2_2026-12-01.zip`, `check_pocket_json.py` `OK`).
- **Evidence label:** `quartus` (16/16 4-corner green pass), `simulation` (Verilator + Icarus APF + GFX, 3/3 mutants), `formal-unbounded` + `formal-bounded` (`5` unbounded + `2` bounded proofs, 8/8 mutants), `host` (`102/102` tests + `9,600+2,000` ASan/UBSan fuzz cases, 4/4 mutants).
- **What was NOT run:** Physical Analogue Pocket hardware verification of `0.3.0-m2` (`1e634bdc6d35`).
- **Next gate:** With owner approval, install `0.3.0-m2` onto `/Volumes/Pock` via `tools/install_pocket_core.py --yes` and verify live `320×240` cover UI, typography, latency, and Spectrum boot/recovery on hardware.

## AT-017 — M2 Pocket Hardware Check (`Fit #3`), `index.bin` Auto-Size Fix (`fd63aaf`), 4-Corner Fit #4 & MCP Install (`2026-12-02`)
- **Summary:**
  - **Fit #3 Pocket Hardware Check (`0.3.0-m2`, `1e634bdc6d35`):** Installed via Pocket Dev Tools MCP (`http://127.0.0.1:41737/mcp`) onto `/Volumes/Pock` and captured physical Analogue Pocket screenshots (`20261202_095232.png`, `20261202_095245.png`), validating the `256 KB` async SRAM `320×240` color compositor, `SpectrumDeck` wordmark sprite, live streamed `Tamzen` typography, clean `boot.rom` load, and Spectrum 128K bordered scanout (zero FDD/sliver artifacts).
  - **Bug Caught & Fixed (`fd63aaf`):** Pocket hardware surfaced `"No library yet"` because `src/companion/sd_shell.c` inferred `index.bin` size from `hdr[12..15]` (`64 B` header size) instead of `hdr[16..19]` (`file_bytes`). Fixed `sd_shell.c` to read `hdr[16..19]`, updated `tests/fuzz/fuzz_companion_ui.c` (`sd_shell_init(..., 0u)` auto-size path asserting `SD_VIEW_LIBRARY` with `20` games), rebuilt firmware (`rom=31768/32768B ram=10020/32768B`), and passed `python3 tools/verdict.py --only json,lint,fuzz,sim` (`VERDICT OK | evidence reached: simulation`, `9,600+2,000` fuzz cases, `4/4` fuzz mutants, `3/3` sim mutants).
  - **M2 4-Corner Fit #4 (`fd63aaf` — CLEAN 16/16 GREEN PASS):** Added `--allow-concurrent` to `tools/run_quartus_vm.py` so Fit #4 ran concurrently on the Quartus VM (`--keep-remote` preserving `/tmp/spectrumdeck-m0-map-20261202-090247`). Passed `check_map_gate.py` (`clocks=14`, `0` MLAB bits) and all **16/16 4-corner STA checks GREEN** (`0` `Critical Warning (332148)`):
    - `Slow 1100mV 85C`: Setup **`+0.068 ns`**, Hold **`+0.288 ns`**, Recovery **`+5.593 ns`**, Removal **`+0.826 ns`**
    - `Slow 1100mV 0C`: Setup **`+0.205 ns`**, Hold **`+0.277 ns`**, Recovery **`+5.790 ns`**, Removal **`+0.709 ns`**
    - `Fast 1100mV 85C`: Setup **`+2.569 ns`**, Hold **`+0.106 ns`**, Recovery **`+7.120 ns`**, Removal **`+0.299 ns`**
    - `Fast 1100mV 0C`: Setup **`+2.772 ns`**, Hold **`+0.078 ns`**, Recovery **`+7.312 ns`**, Removal **`+0.266 ns`**
    - Footprint: `14,772 / 18,480` ALMs (`80%`), `145 / 308` M10K (`47%`, `1,090,656` bits `35%`), `13 / 66` DSPs (`20%`). Packaged `0.3.0-m2` (`build/core.rbf_r` `1,690,300 B`, SHA-256 `e34d54f5da2fdc8d5a84c3858214f3d172d81eee8286bc674780dafb4c011426`) -> `build/releases/alfatreze.SpectrumDeck_0.3.0-m2_2026-12-02.zip`.
  - **MCP Card Install (`e34d54f5da2f`):** Installed `0.3.0-m2` onto `/Volumes/Pock` via Pocket Dev Tools MCP (`20` files written & verified, `5` system caches cleared, `pocket_verify_bitstream` `status=match`, `boot.rom` preserved alongside `index.bin`, `artwork.bin`, and `4` `Tamzen` font `.bin` assets).
- **Evidence label:** `quartus` (16/16 4-corner green pass), `simulation`, `host` (`VERDICT OK`, `json,lint,fuzz,sim`); Fit #3 `pocket` hardware check prior to `hdr[16..19]` fix.
- **What was NOT run:** Physical Analogue Pocket hardware verification of Fit #4 (`e34d54f5da2f`) showing the populated 20-game Library + artwork grid.
- **Next gate:** Eject `/Volumes/Pock` with owner confirmation and verify the 20-game Library grid, artwork palette switching, A–Z jump, and launch/re-entry on physical Pocket hardware.

## AT-018 — M2 Pocket Hardware Check (`Fit #4`), Responsive Spectrum Load-In Firmware, Fast `--update_mif` & MCP Install (`2026-12-02`)
- **Summary:**
  - **Fit #4 Pocket Hardware Check (`0.3.0-m2`, `e34d54f5da2f`):** Verified on physical Analogue Pocket across four captures (`20261202_142350.png`, `20261202_142409.png`, `20261202_142422.png`, `20261202_142435.png`), confirming all 20 fixture entries (`10 / 20` `Solar Courier`, `19 / 20` `A Very Long Journey Be...` + `Café Espacial`), `DETAILS` cover reuse (`Paper Pilot`), and Spectrum 128K boot (`© 1986 Sinclair Research Ltd`). Owner reported button-to-selection lag; inspecting `20261202_142350.png` also caught row 5's white selection box (`ry=174..200`) slightly touching the bottom metadata baseline (`207`).
  - **Responsiveness, ZX Spectrum Effect & Layout Pass:**
    - Implemented non-blocking two-phase selection (`src/companion/sd_shell.c`, `sd_shell.h`): moves highlight & presents immediately (`<=1` frame), streams covers asynchronously in interruptible `512 B` steps (`sd_art_stream_begin`/`sd_art_stream_step`), aborts cleanly on rapid input, shows a `LOAD ""` + Cyan/Red tape-border placeholder while streaming, and reveals loaded artwork via an 8-line interlaced `SCREEN$` character-row sweep (`SD_DIRTY_COVER`, `cover_reveal` `1..8`).
    - Added 3-slot LRU SRAM cover cache (`0x36800..0x3C980`, `sd_gfx.h`), 95-entry RAM ASCII glyph cache (`sd_font_art.h/.c`), 5-row page release cache, 4-bit LUT `sd_crc32_update`, D-pad hold-to-repeat (`18`-frame initial delay, `5`-frame cadence via `sd_gfx_frame_counter()`), word-aligned `.bss` clear in `src/firmware/start.S`, `-Oz -flto` firmware build (`tools/build_firmware.py`: `rom=32020/32768B ram=18908/32768B; _start/ELF entry verified at 0`), and `26 px` row pitch (`60 + row*26`, `h=24`, meta `205`) in `sd_shell.c` + `tools/renderer_reference.py`.
  - **Verification (`VERDICT OK`):** Updated `tests/fuzz/fuzz_companion_ui.c` for two-phase placeholder loading, reveal completion, stream cancellation + cache hit, and preserved Mutant 3 (`view_cover_reuse`) & Mutant 4 (`art_crc_bypass`) anchors. Passed `python3 tools/verdict.py --only json,lint,fuzz,sim` (`9,600+2,000` fuzz cases, `4/4` fuzz mutants, Verilator + Icarus `SIM PASS: cmds=8 fetches=88442 blocks=208 ... | GFX_SIM PASS`, `3/3` sim mutants) and `make visual-review`.
  - **Fast ROM MIF Update (`--stage update-mif`) & MCP Install:** Added `--stage update-mif` to `tools/run_quartus_vm.py` targeting `/tmp/spectrumdeck-m0-map-20261202-090247`; ran `quartus_cdb ap_core --update_mif && quartus_asm ap_core` updating `ap_core.ram0_sprom_c26f30bf.hdl.mif` while preserving Fit #4's 16/16 4-corner closure (`build/core.rbf_r` `1,689,660 B`, SHA-256 `8122dcc682389eb600af4689c38527c4b5f155efd6bbb10e254743eeb8848c46`). Packaged `0.3.0-m2` (`0` lint errors/warnings) and installed onto `/Volumes/Pock` via Pocket Dev Tools MCP (`20` files verified, `pocket_verify_bitstream` `status=match`, `boot.rom` preserved).
- **Evidence label:** `quartus` (Fit #4 + `--update_mif`), `simulation` (`VERDICT OK`), `host` (`build_firmware.py`, `fuzz`, `visual-review`); Fit #4 `pocket` hardware check prior to responsiveness/spacing update.
- **What was NOT run:** Physical Analogue Pocket hardware check of `8122dcc68238` showing the instant `LOAD ""` placeholder, interlaced `SCREEN$` reveal, hold-repeat, and fixed row-5 metadata gap.
- **Next gate:** Eject `/Volumes/Pock` with owner confirmation and validate M2 navigation responsiveness, Spectrum cover load-in effect, and row-5 spacing on hardware.

## AT-019 — M2 Sign-Off (`8122dcc68238`) & M3 Phase 1 Tier 2 Upstream MiSTer Accuracy Backports (`2026-12-02`)
- **Summary:**
  - **M2 Owner Hardware Approval (`8122dcc68238`):** Recorded formal M2 sign-off in `ROADMAP.md`, `docs/CURRENT_STATUS.md`, and `docs/outcomes/outcomes.jsonl` (`o-048`, `pocket`, `clean`). Owner also directed switching future Pocket card/package operations from `apdt` MCP to the `apdt` CLI.
  - **M3 Phase 1 Tier 2 RTL Backports (`ADR-009`):**
    - `snap_loader.sv` + `core_top.sv`: Fixed `.snap_sna(ioctl_index_sys[7:6] == 2'b01)` width mismatch; implemented 128K `.sna` extended header parsing (`PC`, `7FFD`, `IFF1=IFF2`), `copy_state` bank-0 -> `snap_7ffd[2:0]` SDRAM copy FSM via `rd`/`ram_din` under `snap_wait`, and `next_sna_bank` 5-bank/6-bank streaming; added `.z80` v2/v3 16-register + `R_sel` AY capture (`38..54`) and post-reset `turbosound` write restore FSM.
    - `ym2149.sv`, `turbosound.sv`, `jt12/{jt12_kon.v,jt12_top.v,jt12_div.v}`: Fixed YM2149 Port B read (`IOB_in`), noise LFSR reset + `poly17[0]^poly17[3]`, R13 `env_reset` zeroing `env_gen_cnt`/`env_ena`, monotonic `{reg[3:0], |reg[3:0]}` DAC mapping; enabled YM2203 CSM overflow capture, fixed swapped IRQ enables in `jt12_top`, moved `jt12_div` to synchronous `posedge clk`, latched `ym_bc` in `turbosound`, and replaced premature 8-bit PSG clipping with unclipped 11-bit PSG summation + 12-bit saturated mix.
    - `core_top.sv` + `tape.sv`: Cleared `pause_z80` load deadlock (`load <= ... & ~nBUSRQ`), added custom-loader `.tap` auto-resume (`>=32` tight `#FE` reads in `512`-`ce` window, respecting `!auto_blk` manual pause and ignoring 8-read `KEY-SCAN`), and registered `blocksz_nz`.
    - `T80/T80.vhd` & `wd1793.sv`: Added `Flag_Q` (`Q_cur` tracked across `F`-updating instructions, driving `SCF`/`CCF` `Y`/`X` flags while preserving `#60` `INI`/`IND` fixes); fixed `wd1793` reset sector=`1`, Type I error clear, `SEEK` `wdreg_track` update, `[0,255]` step clamp, `READ ADDRESS` `wdreg_sector <= disk_track`, and moved `buff_wr`/`spt_addr` to module scope for clean Verilator compilation.
  - **Verification (`VERDICT OK` + Quartus Map Gate):**
    - Added clean-room spec harness `tests/sim/tb_m3_tier2_accuracy.sv` (+ `tests/sim/tzxplayer_stub.v`) to `tools/run_sim.py` covering 48K `.sna`, 128K `.sna` (5-bank & 6-bank), `.z80` AY restore, YM2149/Turbosound, `smart_tape` resume/immunity, and `wd1793` fixes, plus `--x-initial unique --x-assign unique` reset check and Mutant 4 (`ym2149` Port B regression).
    - Passed `python3 tools/verdict.py --only json,lint,formal,fuzz,sim` (`VERDICT OK`, `9,600+2,000` fuzz cases + `4/4` fuzz mutants, Verilator + Icarus APF/GFX + Verilator M3 Tier 2 + `4/4` sim mutants; formal input hashes clean/unchanged).
    - Passed remote Quartus map gate (`python3 tools/run_quartus_vm.py --stage map --allow-concurrent` -> `/tmp/spectrumdeck-m0-map-20261202-151543`): clean synthesis including VHDL `T80.vhd`, `OK: map-gate profile=core alms=15851 mem_bits=1090908 mlab_bits=0 dsp=13 pins=224 rams=34`.
- **Evidence label:** `quartus` (map gate + VHDL synthesis), `simulation` (`VERDICT OK` with Verilator + `--x-initial unique` + `4/4` mutants), `host` (`json,lint,fuzz`).
- **What was NOT run:** Local VHDL simulation of `T80.vhd` `Flag_Q` (`ghdl` absent locally — compiled by Quartus and statically reviewed); Icarus 4-state compilation of `tb_m3_tier2_accuracy` (upstream MiSTer array patterns run on compiled Verilator per `AGENTS.md` Rule 3); full 4-corner `fit` (batched after Option A direct launch changes).
- **Next gate:** Execute M3 Option A (firmware ROM headroom + Direct `SNA`/`Z80`/`TAP` Launch) and Option C (real-title test library via `apdt` CLI) in parallel, then run full 4-corner STA fit + Pocket hardware test.

## AT-020 — M3 Direct Launch, 64 KiB ROM Headroom, Fit #1 (`9a84bebcb8e9`) & Real-Title Library (`apdt` CLI) (`2026-12-02`)
- **Summary:**
  - **64 KiB Supervisor ROM (`core_top.sv` `pico_rom` `aw=13 -> aw=14`):** Updated `core_top.sv`, `src/firmware/system.ld`, `tools/build_firmware.py`, `tools/export_quartus_input.py`, `tools/run_quartus_vm.py` (`--stage update-mif` supporting 8192/16384 words), `tools/check_rtl_lint.py`, and `tests/sim/tb_supervisor_apf_system.sv`. Built firmware cleanly at `33,764 / 65,536 B` ROM and `18,976 / 32,768 B` RAM (`_start`/ELF entry `0`).
  - **APF `0x0192` Path Open & Direct Launch (`core_top.sv`, `sd_shell.c/.h`, `companion_bridge.c/.h`, `main.c`):**
    - Activated `ioctl_state` `16..19` (`target_dataslot_openfile` waiting for `target_dataslot_done_s`, latching `ioctl_error`) and added `filenameram_rd_addr` + byte-swapped `32'h7xxxxxxx` mux on `bridge_rd_data` respecting KB-008 1-word-lag bridge read timing.
    - Split **`A` (Play)** vs **`Start` (Boot 128K)** in `sd_shell`: `A` maps `.tap`/`.tzx` (slot `2`) and `.z80`/`.sna` (slot `4`), invokes `fw_open_release_slot` (`"/Assets/spectrumdeck/"` for `common/`/`alfatreze.SpectrumDeck/` prefixes or `"/Assets/spectrumdeck/common/"` otherwise), shows inline red status errors without leaving the UI if opening fails or a fixture item is selected, configures `48K`/`128K`/`Pentagon` model & video timing, streams the release, and drives non-blocking `TRANS_MS`-timed `J "" ENTER` (48K) or `ENTER` (128K/Pentagon) tape auto-load keys.
  - **Local Oracle Verification (`VERDICT OK` + `102/102` host):** Updated `tests/fuzz/fuzz_companion_ui.c` (`.tap`/`.tzx`/`.z80`/`.sna` launch contracts, APF `0x0192` error `3`/`4` recovery, fixture block, `Start` 128K boot) and added Check 5 (`filenameram` KB-008 1-word lag + `0x0192`) to `tests/sim/tb_m3_tier2_accuracy.sv`. Passed `python3 tools/verdict.py --only json,lint,formal,fuzz,sim` (`VERDICT OK`, `9,600+2,000` fuzz cases + `4/4` fuzz mutants, `4/4` sim mutants), `make visual-review`, `101/102` sandboxed `make test-host` + `8/8` `test_desktop_companion.py` unsandboxed.
  - **M3 4-Corner Fit #1 via `apdt` CLI (`9a84bebcb8e9` — 16/16 GREEN):** Ran detached VM build `fit-1796229540-m3-direct-launch-sg` (preserved remote `/tmp/apdt-quartus/m3-cmd-sg`). Passed `check_map_gate.py` (`clocks=14`, `0` MLAB bits), `post_map_sta.log` clean, and all **16/16 4-corner STA checks GREEN** (`0` Critical/SDC warnings):
    - `Slow 1100mV 85C`: Setup **`+0.423 ns`** (`+0.355 ns` vs M2 Fit #4), Hold **`+0.331 ns`**, Recovery **`+5.645 ns`**, Removal **`+0.811 ns`**
    - `Slow 1100mV 0C`: Setup **`+0.494 ns`**, Hold **`+0.318 ns`**, Recovery **`+5.847 ns`**, Removal **`+0.720 ns`**
    - `Fast 1100mV 85C`: Setup **`+3.083 ns`**, Hold **`+0.151 ns`**, Recovery **`+6.972 ns`**, Removal **`+0.286 ns`**
    - `Fast 1100mV 0C`: Setup **`+3.226 ns`**, Hold **`+0.121 ns`** (`+0.043 ns` vs Fit #4), Recovery **`+7.184 ns`**, Removal **`+0.239 ns`**
    - Footprint: `15,252 / 18,480` ALMs (`82.5%`, `+480`), `181 / 308` M10K (`58.8%`, `+36`: `+32` for `64 KiB` `pico_rom` + `+4` `jt12_op`; **127 M10Ks free**), `13 / 66` DSPs (`+0`). Reversed `build/core.rbf_r` (`1,794,500 B`, SHA-256 `9a84bebcb8e9247df8946f05a0e36892c968e1cc648c52d19f88c1e5242c1a83`).
  - **Real-Title Test Library & `apdt` CLI Card Install (`0.4.0-m3`):** Added `tools/build_real_test_library.py` building a 9-game / 16-release / 5-collection catalog (`SDEKIDX1` v1.1 `4,130 B` SHA-256 `74353e3b...`, `SDEKART1` v1.1 `81,880 B` SHA-256 `50024cb9...`) into gitignored `build/real-library/` covering `.z80`, `.tap`, `.tzx` titles plus clean-room `diag-48k-border.sna` & `diag-128k-ay.sna`. Packaged `build/releases/alfatreze.SpectrumDeck_0.4.0-m3_2026-12-02.zip` (`apdt lint` 0 errors / 0 warnings), installed onto `/Volumes/Pock` via `apdt card install` (`20` files verified, `apdt verify-bitstream` `match`, `boot.rom` `212,992 B` + fonts + 16 games intact, `._*`/`.DS_Store` cleaned), and restored real-library `index.bin`/`artwork.bin`.
- **Evidence label:** `quartus` (M3 Fit #1 16/16 GREEN + `post_map_sta` + `check_map_gate`), `simulation` (`VERDICT OK`), `host` (`102/102` host + fuzz + `visual-review`).
- **What was NOT run:** Physical Analogue Pocket hardware test of `0.4.0-m3` (`9a84bebcb8e9`) launching `.z80`, `.sna`, `.tap`, `.tzx` titles from the 9-game library; local VHDL CPU simulation of `T80.vhd` (`ghdl` absent).
- **Next gate:** Verify M3 `0.4.0-m3` (`9a84bebcb8e9`) Direct Launch and Tier 2 snapshot/tape/audio accuracy on physical Analogue Pocket silicon.

## AT-021 — M3 `0.4.0-m3` Pocket Silicon Run & Headless Tape Autokey Fix (`2026-12-02`)
- **Summary:**
  - **Pocket Hardware Results (`0.4.0-m3`, `core.rbf_r` SHA-256 `9a84bebcb8e9`, 5 screenshots archived in `build/pocket-shots-m3/`):**
    - **Passed on silicon:** `Diag 48K Border` (`20261202_195954.png`), `Diag 128K AY` (`20261202_200117.png`), and real-title `.z80` `Space Crusade` (`20261202_200141.png`, `20261202_200245.png`) all direct-launched cleanly via APF `0x0192` path open + `filenameram` + M3 Tier 2 `snap_loader`.
    - **Failed on silicon (`.tap` / `.tzx` Direct Launch):** All `128K` `.tap`/`.tzx` releases stayed on the 128K `Tape Loader` menu, and `48K` `Jack the Nipper` (`20261202_200432.png`) landed at `© 1982 Sinclair Research Ltd` without `LOAD ""` typed (the brief red graphics before the gray screen was normal 48K cold-boot SDRAM screen RAM garbage prior to the ROM clearing `0x4000..0x5AFF`).
  - **Root Cause & Firmware-Only Fix (`src/firmware/main.c`):** In `src/fpga/core/core_top.sv` (`1247-1249`, `1796`), `key_data` ignores `vkb_keyrow*` (`IO_KEYB_0..7`) unless `vkb_state > 0` (`IO_KB_ON`), while `osd_active` checks `vkb_state[0]` (`IO_KB_ON = 2` enables invisible headless keystroke injection). `tape_autokey_step()` updated `IO_KEYB_0..7` while leaving `IO_KB_ON == 0`. Fixed `tape_autokey_step()` in `src/firmware/main.c` to drive `IO_RW(IO_KB_ON) = 2u` across each keystroke phase (`150 ms` `ENTER` pulse for 128K/Pentagon; `120 ms` steps for 48K `J`, `"`, `"`, `ENTER`), restore `(key_auto << 1) | kb_on` on completion/abort, and raise post-boot settle delay from `2200 ms` to `2500 ms`.
  - **Local Verification (`host`, `simulation`):** Rebuilt RV32 firmware (`python3 tools/build_firmware.py`: `rom=33780/65536B`, `ram=18976/32768B`, `_start`/ELF entry `0`); passed `python3 tools/verdict.py --only json,lint,fuzz,sim` (`VERDICT OK`, `9,600+2,000` fuzz cases + `4/4` fuzz mutants, Verilator + Icarus sim) and `python3 -m unittest tests/host/test_controls_launch.py tests/host/test_companion_session.py tests/host/test_library_session.py` (`26/26` OK).
  - **MIF Update, Packaging & SD Install (`quartus`, `host`, `0.4.1-m3`):** Updated `ap_core.ram0_sprom_ad77a192.hdl.mif` (`DEPTH=16384; WIDTH=32;`, `693,598 B`) on `/tmp/apdt-quartus/m3-cmd-sg` via `apdt quartus-fit start` (`fit-1796239383-m3-mif-autokey`, `quartus_cdb --update_mif` + `quartus_asm`, `5m50s`, `0` errors), retaining M3 Fit #1's identical 16/16 GREEN placement/routing/timing. Rebuilt `ap_core.rbf` (SHA-256 `0a5fc040d5ed...`) and bit-reversed `build/core.rbf_r` (`1,794,524 B`, SHA-256 `a3bad9be9dd86607c86731fea2787829fa79c7fa36c10c344f135e1dbd34e9de`); packaged `build/releases/alfatreze.SpectrumDeck_0.4.1-m3_2026-12-02.zip` (`apdt lint` 0 errors / 0 warnings), installed onto `/Volumes/Pock` via `apdt card install` (`20` files verified), restored real-title `index.bin`/`artwork.bin` (`16` games + `boot.rom` + fonts intact), verified `apdt verify-bitstream` `match`, cleaned `._*`/`.DS_Store`, and ejected via `apdt card eject`.
  - **Pocket Hardware Retest (`0.4.1-m3`, `a3bad9be9dd8`, 7 screenshots archived in `build/pocket-shots-m3/`):**
    - Verified headless tape autokey across both 128K/48K `.tap` and `.tzx`: *Cybernoid* (`128K .tap`, `20261202_204538.png`) turbo-loaded almost instantaneously into gameplay (`smart_tape` ROM intercept); *Chase H.Q.* (`128K .tzx`, `20261202_204320.png` -> `20261202_204502.png`) loaded to its title screen; *F-16 Combat Pilot* (`128K .tzx`, `20261202_204612.png`) loaded its screen image; *Jack the Nipper* (`48K .tzx`, `20261202_204732.png` -> `20261202_204757.png`) loaded cleanly into gameplay (`WHEN YOU'RE READY!`); *Auf Wiedersehen Monty* (`128K .tzx`, `20261202_204205.png`) reached its active loading screen without completing (deprioritized per owner).
    - Owner noted brief visibility of the Spectrum 128K menu / `LOAD ""` typing at handoff (candidate firmware-only UX curtain before revealing guest video).
- **Evidence label:** `pocket` (`0.4.1-m3` silicon validation across `.sna`, `.z80`, `.tap`, `.tzx`), `quartus` (`0.4.1-m3` MIF update retaining M3 Fit #1 16/16 GREEN closure), `simulation` (`VERDICT OK` after firmware fix), `host` (`26/26` companion/controls tests + firmware build + `apdt lint`).
- **What was NOT run:** Optional firmware-only seamless loading curtain UX enhancement; deep triage of `Auf Wiedersehen Monty` 128K `.tzx` tail load.
- **Next gate:** Owner M3 formal sign-off complete (`o-054`); execute **M4** (`Controls, Action Tray & Durable Persistence` + seamless loading curtain) starting with Phase 4A RTL + oracle verification.
