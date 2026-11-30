# Top-Level I/O Port Classification (`apf_top` -> `core_top`)

Audited 2026-11-30 across `src/fpga/apf/apf_top.v`, `src/fpga/apf/apf_constraints.sdc`, `src/fpga/core/core_top.sv`, and prior TimeQuest missing-delay counts (28 input / 214 output entries across 215 distinct physical pins).

## 1. Complete 224-Pin Partition

| Category | Pins | TimeQuest I/O Entries (In / Out) | Status & Action |
|---|---:|---:|---|
| Base input clocks (`clk_74a`, `clk_74b`) | 2 | 0 / 0 | Constrained in `apf_constraints.sdc` (`13.468 ns`). |
| Unconsumed pure inputs (`port_ir_rx`, `cram0_wait`, `cram1_wait`, `vblank`, `dbg_rx`, `user2`, `scal_audadc`) | 7 | 0 / 0 | Unused in RTL (no timing endpoints). |
| Static board tie-offs (`cart_*` 37, `port_tran_*` 8, `port_ir_tx/rx_disable` 2, `cram1_*` 31, `sram_*` 37, `bist/dbg_tx/user1/aux_scl/aux_sda/vpll_feed` 6, plus `dram_cke=1`, `cram0_clk=0`, `cram0_cre=0`) | 124 | 0 / 124 | Zero mapped fan-in (`aux_sda = 1'bZ` added in `core_top.sv` in M0 Step 2; zero unresolved pins remain). Safe static tie-offs. |
| **Active SDRAM (`dram_a[12:0]`, `dram_ba[1:0]`, `dram_dq[15:0]`, `dram_dqm[1:0]`, `dram_ras_n/cas_n/we_n`, `dram_clk`)** | **37** | **16 / 37** | Active (`112 MHz`, CL3, DDIO `dram_clk` forwarded clock). **Requires board-skew `set_input_delay` / `set_output_delay` audit before Quartus sign-off.** |
| **Active Async PSRAM Bank 0 (`cram0_a[21:16]`, `cram0_dq[15:0]`, `cram0_{adv,ce0,ce1,oe,we,ub,lb}_n`)** | **29** | **8 / 29** | Active General Sound PSRAM (`cram0_dq[15:8]` active address phase; `cram0_a[21]`/`cram0_ce1_n` const 0/1 in current map). **Requires async PSRAM timing audit before Quartus sign-off.** |
| **Active APF Bridge/Pad (`bridge_spiss`, `bridge_spimosi`, `bridge_spimiso`, `bridge_1wire`, `bridge_spiclk`)** | **5** | **4 / 4** | APF-owned (`apf_top.v`). `bridge_spiclk` enters non-dedicated `PIN_T17` (`CLKCTRL_G10`) and is bidirectional in `io_bridge_peripheral.v`; isolated from `clk_74a` via `set_clock_groups -asynchronous`. |
| **Active APF Scaler Video & Audio (`scal_vid[11:0]`, `scal_clk/de/skip/vs/hs`, `scal_audmclk/auddac/audlrck`)** | **20** | **0 / 20** | Active (`mf_ddio_bidir_12` video + I2S audio). **Requires APF scaler/I2S output delay audit before Quartus sign-off.** |
| **Total** | **224** | **28 / 214** | **Zero unresolved pins (`aux_sda` fixed); 91 active pins isolated from 124 static tie-offs.** |

## 2. Why `bridge_spiclk` (`PIN_T17`) Flagged `-4.341 ns` Under Strict Analysis
- `bridge_spiclk` is routed to non-dedicated board pin `PIN_T17` (`CLKCTRL_G10`, Quartus Warning 16407) and acts both as a received SPI clock and a `clk_74a`-driven bidirectional pin (`io_bridge_peripheral.v`).
- When `set_clock_groups -asynchronous` is stripped (as in A2 strict measurement), TimeQuest treats `bridge_spiclk` and `clk_74a` as synchronous `13.468 ns` clocks with `0 ns` edge alignment against `PIN_T17`'s insertion delay, creating a synthetic `-4.341 ns` hold violation on `rx_byte -> synch_3`. Keeping `-group {bridge_spiclk}` asynchronous to `-group {clk_74a ...}` matches hardware reality; SPI setup/hold was validated on Pocket hardware in `SpectrumDeck-SignalTap-V13`.

## 3. Evidence-Graded 91-Pin Active I/O & Fit-Gate Checklist (`analogue-pocket-dev` KB)

| Group (Pins) | Clock / Reference | Required SDC & Fit-Gate Contract | KB Evidence |
|---|---|---|---|
| **SDRAM `dram_*` (37)** | `spectrumdeck_sdram` (`dram_clk` DDIO `-source ic\|ram\|read_data[0]\|clk -invert`, `112 MHz` CL3) | Source-synchronous `set_input_delay`/`set_output_delay` on `dram_a/ba/dq/dqm/ras_n/cas_n/we_n` relative to `spectrumdeck_sdram` (AS4C32M16MSA-6BIN `tAC`/`tOH`/`tIS`/`tIH` + board skew). Check IOE fast I/O register packing and CL3 operation (`112 MHz` > ~85 MHz threshold) on Pocket hardware. | `KB-155` (`docs-verified` med), `KB-154` (`docs-verified` med), `KB-027` (`community-reported` med), `KB-021` (`community-reported` low) |
| **Async PSRAM `cram0_*` (29)** | `clk_56` (`clk_aud`, `psram #(.CLOCK_SPEED(56)) u_psram`) | Constrain `set_input_delay`/`set_output_delay` against `clk_56` (or scoped multi-cycle matching async wait states) for AS1C8M16PL-70BIN timing; verify IOE packing and ensure `cram0_ce0_n` and `cram0_ce1_n` never assert together (`cram0_ce1_n` currently tied `1`). | `KB-155` (`docs-verified` med), `KB-154` (`docs-verified` med) |
| **APF Scaler Video `scal_vid/clk/de/skip/vs/hs` (17)** | `core_top:ic\|pix_clk` + `core_top:ic\|pix_clk_90` (`mf_ddio_bidir_12`) | Constrain `scal_clk` as generated clock on the forwarded clock port and constrain `scal_vid`/`scal_de`/`scal_skip`/`scal_vs`/`scal_hs` `set_output_delay` vs `scal_clk`; keep `video_rgb=0` outside `DE` and `HS >= 3` cycles after 1-cycle `VS`. | `KB-014` (`community-reported` med), `KB-154` (`docs-verified` med), `KB-239` (`community-reported` med) |
| **APF Scaler Audio `scal_audmclk/auddac/audlrck` (3)** | Independent `audio_pll` on `clk_74b` (`12.288 MHz` exact) | Keep `audio_pll` in separate `-asynchronous` clock group (`-C8` VCO 1300 MHz ceiling prevents sharing VCO with `112/56/14 MHz`); constrain `scal_audmclk` generated clock and `scal_auddac`/`scal_audlrck` `set_output_delay` vs it. | `KB-081` (`hardware-validated` high), `KB-148` (`docs-verified` high) |
| **APF Bridge/Pad `bridge_*` (5)** | `bridge_spiclk` vs `clk_74a` (`apf/io_bridge_peripheral.v`) | Keep `{bridge_spiclk}` asynchronous to `{clk_74a ...}` and never replace APF's `core_bridge_cmd` `clk_74a` clock with a PLL output. | `KB-009` / APF skill (`docs-verified`), `SignalTap-V13` (`hardware-validated`) |
| **4-Corner Fitter Sign-Off Gate** | Slow 85 °C setup + Fast 0 °C hold | Verify all active buses pack into Cyclone V IOE fast registers (`KB-154`), zero `Ignored filter` / `332174` / `332060` (`tools/check_map_gate.py`, `KB-027`; noisy `332054` allowed), and **Fast 0 °C** hold clean across corners (avoiding `*0C*` script wildcard traps, 3–4 seed spread `~1.2 ns` if near full). | `KB-011` (`community-reported` high), `KB-027` (`community-reported` med), `KB-153` (`docs-verified` med), `KB-154` (`docs-verified` med) |
