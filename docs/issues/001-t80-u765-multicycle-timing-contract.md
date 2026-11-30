# Issue 001: T80 and u765 Multicycle Timing Contract

- **Status:** Formal proofs + scoped SDC complete (`formal-unbounded`); M0 Fit #1 closed 4/4 hold corners and 8/9 clock domains (`wraclr` recovery fix applied); `112 MHz` `clk_sys` Slow setup (`-1.201/-1.394 ns`, TNS `-13.7 ns`) closing in Fit #2
- **Observed (A2 Fit & Oct 16–28):** Full-core fit `A2` failed all 4 timing corners under strict single-cycle 112 MHz constraints (`T80` `F[6]->F[0]` `-2.787 ns`, `IR3->IncDecZ` `-10.732 ns` mapped; `u765` `byte_count/sector_size->state` and `timeout->seek` `-0.985 ns`). Subsequent `R3`–`R19` combinational rewrites all failed consumer or pre-map gates while swinging on unplaced map noise.
- **Resolution (M0 Steps 1–2):**
  - `tests/formal/ce_cadence/ce_cadence.sby` (`formal-unbounded`) proved `T80pa` internal `CEN = CEN_p & ~CEN_pol` (`ic|cpu|u0|*` excluding `NMI` and `RESET_n`/`DIRSet`) and `ce_u765`/`ce_wd1793` (`turbo[0]==1`) strictly guarantee `>= 2` `clk_sys` cycles.
  - `src/fpga/core/core_constraints.sdc` now applies `# PROVED-BY:` `set_multicycle_path 2` strictly to `t80_u0_regs`, `u765_ce_regs` (excluding `sbuf`, `image_track_offsets`, `i_current_sector_pos*`, `buff_wait`, `reset`), and `wd_ce_*`, while removing unsound blanket MCPs on `ic|cpu|*`, `ic|tape|*`, `ic|load`, `ic|turbosound|*`, `sbuf`, `edsk_rtl_0`, and `layout_r*`.
  - `tools/check_rtl_lint.py` enforces `# PROVED-BY:` SDC linkage and blocks reintroduction of the unsound legacy patterns.
- **Remaining Gate:** Structural map gate (`quartus_map` node collection non-empty) + 4-corner full fit once Quartus hold is lifted.
