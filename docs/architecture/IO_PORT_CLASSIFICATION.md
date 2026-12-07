# Top-Level I/O Port Classification (`apf_top` -> `core_top`)

Audited 2026-11-30 (M0) and **updated 2026-12-07 (M6/M8 `1.0.0` release sign-off)** across `src/fpga/apf/apf_top.v`, `src/fpga/apf/apf_constraints.sdc`, `src/fpga/core/core_top.sv`, `src/fpga/ap_core.qsf`, and `build/quartus-m6-fit1/ap_core.{fit,sta}.rpt` (`fit-1796613049-m6-fit1`).

## 1. Complete 224-Pin Partition (M6 / `1.0.0` State)

| Category | Pins | Fit STA / IOE Status (`ap_core.{fit,sta}.rpt`) | Status & Decision |
|---|---:|---|---|
| Base input clocks (`clk_74a`, `clk_74b`) | 2 | Constrained in `apf_constraints.sdc` (`13.468 ns`) | `0` unconstrained clocks (`ap_core.sta.rpt`). |
| Unconsumed pure inputs (`port_ir_rx`, `cram0_wait`, `cram1_wait`, `vblank`, `dbg_rx`, `user2`, `scal_audadc`) | 7 | No timing endpoints (`0 / 0`) | Unused in RTL. |
| Static board tie-offs (`cart_*` 37, `port_tran_*` 8, `port_ir_tx/rx_disable` 2, `cram1_*` 31, **`cram0_*` 29** per `ENABLE_GENERAL_SOUND = 0` [ADR-009], `bist/dbg_tx/user1/aux_scl/aux_sda/vpll_feed` 6, plus `dram_cke = 1`) | 116 | Zero mapped fan-in (`0` unconstrained `cram0_*`) | Safe static tie-offs (`aux_sda = 1'bZ`). |
| **Active SDRAM (`dram_a[12:0]`, `dram_ba[1:0]`, `dram_dq[15:0]`, `dram_dqm[1:0]`, `dram_ras_n/cas_n/we_n`, `dram_clk`)** | **37** | **100% IOE-packed** (`FAST_INPUT/OUTPUT/OE_REGISTER ON` verified in `ap_core.fit.rpt`; `dram_clk` DDIO) | Active (`112 MHz`, CL3, `negedge clk` two-stage capture in `sdram.sv`). Pocket silicon validated (`AT-029`). |
| **Active Companion UI SRAM (`sram_a[16:0]`, `sram_dq[15:0]`, `sram_lb_n/oe_n/ub_n/we_n`)** | **37** | Multi-cycle `clk_56` controller (`sd_sram_ctrl.sv`), IOE `no` | Replaced `cram0_*` in M2 (`ADR-006`). `~71.4 ns` read / `~53.6 ns` write windows vs 55 ns SRAM; Pocket validated (`AT-018`..`AT-029`). |
| **Active APF Bridge/Pad (`bridge_spiss`, `bridge_spimosi`, `bridge_spimiso`, `bridge_1wire`, `bridge_spiclk`)** | **5** | APF-owned PHY (`apf_top.v`); `bridge_spiclk` `13.468 ns` + `-asynchronous` | Hardware-verified (`SpectrumDeck-SignalTap-V13`, `AT-029`). |
| **Active APF Scaler Video & Audio (`scal_vid[11:0]`, `scal_clk/de/skip/vs/hs`, `scal_audmclk/auddac/audlrck`)** | **20** | All 17 video pins **IOE DDIO-packed** (`mf_ddio_bidir_12`); 3 audio pins on independent `audio_pll` (`12.29 MHz` / `3.07 MHz` I2S) | Video (`7 MHz`) and I2S audio (`3.07 MHz`) have multi-nanosecond board margins; Pocket validated (`AT-029`). |
| **Total** | **224** | **0 Illegal Clocks, 0 Unconstrained Clocks, 36 Unconstrained Input / 96 Unconstrained Output Ports** | **99 active pins (`dram_*` + `sram_*` + `scal_*` + `bridge_*`) — closed for `1.0.0` with zero speculative delay churn.** |

## 2. Why `bridge_spiclk` (`PIN_T17`) Remains Asynchronous
- `bridge_spiclk` enters non-dedicated board pin `PIN_T17` (`CLKCTRL_G10`) and acts both as a received SPI clock and a `clk_74a`-driven bidirectional pin (`io_bridge_peripheral.v`).
- `core_constraints.sdc` isolates `{bridge_spiclk}` from `{clk_74a ...}` via `set_clock_groups -asynchronous` (validated on hardware in `SpectrumDeck-SignalTap-V13`).

## 3. Evidence-Graded 99-Pin I/O Summary (`analogue-pocket-dev` KB)

| Group (Pins) | Clock / Reference | Implemented Contract & Verification | KB Evidence |
|---|---|---|---|
| **SDRAM `dram_*` (37)** | `spectrumdeck_sdram` (`dram_clk` DDIO `-source ic\|ram\|read_data[0]\|clk -invert`, `112 MHz` CL3) | `ap_core.qsf` enforces `FAST_INPUT/OUTPUT/OE_REGISTER ON`; 100% IOE packing confirmed in `ap_core.fit.rpt` (SignalTap stripped, KB-053 avoided); CL3 capture verified on Pocket. No speculative `set_input_delay`/`set_output_delay` added without published PCB skews (`KB-027`, `KB-011`). | `KB-155` (`docs-verified` med), `KB-154` (`docs-verified` med), `KB-027` (`community-reported` med), `KB-021` (`community-reported` low), `KB-011` (`community-reported` high) |
| **Async PSRAM `cram0_*` (29)** | Tied off (`ENABLE_GENERAL_SOUND = 0`, ADR-009) | `0` unconstrained ports in `ap_core.sta.rpt`. Only revisit if General Sound is re-enabled post-1.0. | `ADR-009` |
| **Companion UI SRAM `sram_*` (37)** | `clk_56` (`17.856 ns`, `sd_sram_ctrl.sv`) | Multi-cycle async read (`4` cycles, `~71.4 ns`) & write (`1` setup + `3` `we_n` `~53.6 ns` + `1` hold) timing; hardware-validated on `320x240` Library/overlays (`AT-029`). | `KB-155` (`docs-verified` med) |
| **APF Scaler Video (17)** | `pix_clk` / `pix_clk_90` (`7 MHz`, `142.8 ns`, `mf_ddio_bidir_12`) | All 17 video outputs IOE DDIO-packed (`Output Register = yes` in `ap_core.fit.rpt`); valid `DE`/`HS`/`VS` & black-blanking protocol verified on Pocket. | `KB-014` (`community-reported` med), `KB-154` (`docs-verified` med), `KB-239` (`community-reported` med) |
| **APF Scaler Audio (3)** | Independent `audio_pll` on `clk_74b` (`12.288 MHz` / `3.07 MHz` I2S) | Separate `-asynchronous` clock group avoiding `-C8` VCO sharing conflict; I2S sound & Turbopack PSG validated on Pocket (`AT-029`). | `KB-081` (`hardware-validated` high), `KB-148` (`docs-verified` high) |
| **APF Bridge/Pad (5)** | `bridge_spiclk` vs `clk_74a` | `{bridge_spiclk}` kept `-asynchronous` in `core_constraints.sdc`. | `KB-009` (`docs-verified`), `SignalTap-V13` (`hardware-validated`) |
