# Baseline clock inventory — revised after post-map audit

Source: `src/fpga/core/core_top.sv`, `ula.sv`, `mf_pllbase_0002.v`; upstream baseline SHA `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b`.

| Signal | Source / waveform | Consumers / disposition |
|---|---|---|
| `clk_sys` | Main PLL, 112 MHz, phase 0 | Guest logic, supervisor memories, divider register clocks |
| `clk_56` | Same PLL, 56 MHz, phase 0 | Video pipeline and General Sound memory controller; related to `clk_sys`, existing asynchronous grouping needs review |
| `ce_7mp` | `clk_sys`-registered pulse every 16 cycles, high for 1 full parent cycle | PicoRV32 and supervisor I/O; APF synchronization/transfer; video-output registers. Must be declared a generated 7 MHz clock, **6.25% duty cycle** |
| `pix_clk` | Registered set at divider phase 0, clear at phase 8 | APF RGB clock and OSD read port; 7 MHz, 50% duty cycle |
| `pix_clk_90` | Set at phase 4, clear at phase 12 | APF phase-shifted RGB output; 7 MHz, 50%, +35.714 ns |
| `ULA.CPUClk` | Contention-dependent state updated under `ce_7mn` | Contention/enable state. Important correction: the inherited pause latch consumed derived ce_cpu_p as a clock, which TimeQuest traced through CPUClk. Candidate now clocks pause_z80 with clk_sys and a ce_cpu_p enable; resynthesis must confirm removal |

For a 112 MHz parent, TimeQuest edge numbering counts **both rising and falling edges**. Therefore generated waveforms are:

- `ce_7mp`: `{1 3 33}` — rising at 0, falling at 8.929 ns, next rising at 142.857 ns.
- `pix_clk`: `{1 17 33}` — 0, 71.429, 142.857 ns.
- `pix_clk_90`: `{9 25 41}` — 35.714, 107.143, 178.571 ns.

The previous commented `ce_7mp` base-clock waveform used a 17.857 ns high duration; the source pulse is one 112 MHz cycle, not two. Do not use `{1 2 17}`: it models half the required period/high time because edge indices include falls.

The post-map audit matched all six divider clock/output pins and loaded user constraints once through APF. All three divider clocks are now generated from the actual parent pins. TimeQuest propagates APF's rounded 13.468 ns reference to a 142.848 ns period (rather than nominal 142.857); rises/falls match within that rounding.

Related main PLL clocks stay in one family; the audio PLL uses clk_74b, a separate asynchronous family. Quartus Lite 25.1's SDC 1.5 does not support get_clocks -include_generated_clocks, so the groups explicitly include known PLL and divider names. Re-audit family patterns when clocks are added. Removed blanket PicoRV32 and 56→112 MHz multicycle exceptions.

The revised audit exposed one unclocked endpoint: pause_z80. The old standalone 3.5 MHz declaration concealed the variable turbo/contention clock path. Parent-clock-enable RTL repair is under a fresh build; this does not imply coherent whole-machine pause. Remaining exception and external-interface audit: [REVIEW.md](../research/baseline-repair/constraint-audit/REVIEW.md).

Syntax/waveform reference: [Quartus create_generated_clock](https://www.intel.com/content/www/us/en/programmable/quartushelp/24.2/tafs/tafs/tcl_pkg_sdc_ver_1.5_cmd_create_generated_clock.htm). Inference reference: [Intel RAM inference controls](https://www.intel.com/content/www/us/en/docs/programmable/683082/25-1/controlling-ram-inference-and-implementation.html). Installed Quartus help and actual netlist reports take precedence over assumed APIs.
