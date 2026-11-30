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
