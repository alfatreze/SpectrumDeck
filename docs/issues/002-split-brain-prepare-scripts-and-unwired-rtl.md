# Issue 002: Split-Brain `prepare_*.py` Builds & Unwired RTL in `src/fpga/core/`

- **Status:** Partially resolved (M0 PLL, audio CDC, and 32 KiB ROM/RAM wired in `src/fpga/`; M1 companion island integration still pending)
- **M0 Step 2 Completed:**
  - Vendored 3-output `112/56/14 MHz` `spectrumdeck_main_pll` (with QIP Error 125093 self-include removed) into `src/fpga/core/spectrumdeck_main_pll/` and updated `src/fpga/ap_core.qsf`.
  - Wired `clk_pico` (`mp1.outclk_2`, 14 MHz) across `core_top.sv` (`supervisor_release`, `pico_mem_ready`, `u_cpu`, `pico_rom`, `pico_ram`, `osd_cpu_port`, `osd_ram`, `mmio_response`, `controller_input`, `core_bridge_cmd icb`, `audio_mixer.control_clk`, `bridgeram`, and IOCTL FSM), leaving guest/video `ce_7mp` untouched.
  - Confirmed `audio_control_cdc.sv` is included via `src/fpga/core/audio.qip` and added its `# PROVED-BY:` SDC rules in `src/fpga/core/core_constraints.sdc`.
- **Remaining (M1):** Wire `companion_native_integration_island.sv`, `companion_legacy_command_adapter.sv`, `companion_slot_update_router.sv`, and the APF boot/guest-hold FSM into `src/fpga/core/core_top.sv` and `src/fpga/ap_core.qsf`.
