# Issue 005: APF Ready-to-Run (`0x0140`) Boot Deadlock on Hardware

- **Status:** Fixed in RTL and verified in dual-simulator APF boot sequence; Quartus rebuild queued.
- **Symptom:** Launching `alfatreze.SpectrumDeck` (`0.1.0-m0`) on Analogue Pocket hardware failed during APF framework boot with `"Error in framework, core not ready to run"`.
- **Root Cause:**
  1. In `src/fpga/core/core_bridge_cmd.v`, `bridge_reset_n` tracks `reset_n`, which only transitions `0 -> 1` after the Pocket host sends `0x0011` (*Reset Exit*). However, the Pocket host waits for the core to emit target command `0x0140` (*Ready to Run*, `target_0 <= 32'h636D_0140`) before sending `0x0011`. When PLL lock asserted `status_setup_done`, `TARG_ST_IDLE` cleared `status_setup_done_queue` and scheduled `tstate <= TARG_ST_READYTORUN`, but the trailing `if (!bridge_reset_n)` block unconditionally forced `tstate <= TARG_ST_IDLE`, silently dropping `0x0140` forever.
  2. Secondary wiring defect found during the same audit: `src/fpga/core/core_top.sv` declared and read `target_dataslot_err_s`, but omitted `.target_dataslot_err_s( target_dataslot_err_s )` on the `core_bridge_cmd icb` instance; also fixed `.rst( 0 )` -> `.rst( 1'b0 )` on `spectrumdeck_main_pll mp1`.
- **Resolution:**
  - Updated `src/fpga/core/core_bridge_cmd.v`: initialized `target_0 <= 0`, gated supervisor dataslot queue dispatches in `TARG_ST_IDLE` with `bridge_reset_n`, and restricted the `!bridge_reset_n` state reset to active dataslot operations (`TARG_ST_DATASLOTOP`, `TARG_ST_WAITRESULT_DSO`) so `TARG_ST_READYTORUN` completes before `0x0011`.
  - Updated `src/fpga/core/core_top.sv`: wired `.target_dataslot_err_s( target_dataslot_err_s )` and `.rst( 1'b0 )`.
  - Upgraded `tests/sim/tb_supervisor_apf_system.sv` to drive `status_setup_done` from `pll_core_locked`, require target `0x636D_0140` and write `0x6F6B_0000` ack **before** issuing `0x0011` (*Reset Exit*), check post-reset `dataslot_update_s` delivery, and exercise `0x0010` -> `0x0011`. Confirmed failure prior to RTL fix (`missing APF 0x0140 Ready-to-Run`) and clean pass + mutant kills afterward.
