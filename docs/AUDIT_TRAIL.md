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
