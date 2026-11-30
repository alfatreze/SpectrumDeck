# Issue 004: Active I/O Delay Coverage & `bridge_spiclk` Pin Hold Gaps

- **Status:** Open (blocking M0 timing sign-off)
- **Observed:** Full-core measurement `A2` recorded **28 input and 214 output I/O delay gaps** plus a non-dedicated pin hold warning (`-4.341 ns` unplaced strict SPI hold) on `bridge_spiclk` (`PIN_T17`, fixed Pocket board pin).
- **Expected:** Every active external interface (SDRAM, PSRAM/CRAM, video, audio I2S, APF SPI/PAD) must have audited SDC coverage or explicit, documented board-level justification per `analogue-pocket-dev` KB-027 and `apf_constraints.sdc`, without introducing false-path hides on active internal paths.
- **Evidence / History:** `docs/architecture/NATIVE_FULLCORE_MEASUREMENT.md`, `docs/archive/baseline-repair-2026-10/EXTERNAL_IO_TIMING_REVIEW.md`.
- **Next Step:** Classify all 28 input / 214 output ports against `apf_top.v` tie-offs and active buses before the M0 structural map gate and full fit.
