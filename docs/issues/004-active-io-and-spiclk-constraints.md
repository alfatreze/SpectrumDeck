# Issue 004: Active I/O Delay Coverage & `bridge_spiclk` Pin Hold Gaps

- **Status:** Classified (`docs/architecture/IO_PORT_CLASSIFICATION.md`); active bus `set_input_delay` / `set_output_delay` timing pending Quartus map/fit (Quartus hold active)
- **Resolution (M0 Step 2):**
  - Classified all **224** `apf_top` physical pins into 2 base clocks, 7 unconsumed inputs, **124 zero-fan-in static tie-offs** (after adding `assign aux_sda = 1'bZ;` in `src/fpga/core/core_top.sv`, leaving zero unresolved floating pins), and **91 active external pins** (37 SDRAM, 29 async PSRAM `cram0`, 5 APF bridge/pad, 20 APF scaler video/audio).
  - Documented `bridge_spiclk` (`PIN_T17`, `CLKCTRL_G10`): non-dedicated board pin + bidirectional APF PHY, isolated via `set_clock_groups -asynchronous` (`clk_74a` vs `bridge_spiclk`), hardware-verified in `SpectrumDeck-SignalTap-V13`.
- **Remaining Gate:** Add or verify board-level `set_input_delay` / `set_output_delay` contracts for the 91 active external pins (`dram_*`, `cram0_*`, `scal_*`) before M0 final fit sign-off.
