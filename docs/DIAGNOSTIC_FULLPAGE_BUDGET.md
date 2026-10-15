# Native full-page workload measurement

15 October 2026. Isolated diagnostic probe; frozen firmware and FPGA inputs unchanged.

The prior one-game247-byte catalog was insufficient to support a whole-loop service deadline. This profile uses an independently decoded2147-byte catalog with five rows, each containing a255-byte valid UTF-8 title. Every title begins with a distinct Café/index prefix and continues with accented characters. All five visible lines must truncate correctly to38glyph cells. Mount CRC work issues full256-byte reads.

The linked RV32I probe retains actual C metadata/recovery/input/catalog/title/presentation logic, Pico, synchronous ROM, poisoned byte RAM, APF transport, coherent mailboxes and the real raster/font. It performs cancellation and drain, retry, unseeded CRC mount/page, and same-size metadata remount. Emulated host and pad words, synthetic register windows/slot, ideal clocks and the existing host-finished contract remain explicit assumptions. This is not the frozen top or a device test.

| Measurement | Result |
|---|---:|
| APF commands | 211 |
| Full256-byte catalog reads | 16 |
| Supervisor cycles to complete display observation | 12,299,536 |
| Maximum whole loop call, original marker profile | 139,064cycles |
| Maximum whole loop call, entry/exit state tracing | 139,077cycles |
| Title-function PC residence in traced maximum call | 124,394cycles |
| Observed SP high-water | 688bytes |
| Traced probe ROM / globals | 15,548 / 2,848bytes |

Two complete CANCELED/READY frames (153600pixels) match the independent font/title oracle in each compiled profile. Source/generated ELF/map/hex/font/frame/tool hashes are retained. The test probe includes long expected-title constants and markers: its ROM use is not a measurement of the frozen production image.

The maximum call enters PAGING and leaves READY. Its instruction PC spends124394cycles in `sd_diagnostic_titles_pack` (the symbol range up to the next function); this includes instruction execution/stalls within that range, not a separate physical clock measurement. The source converts all five titles synchronously on the transition to READY. Staging only one title word per later loop call does not bound this conversion work.

At an actual7MHz supervisor clock,139077cycles is about19.87ms; the title function alone is about17.77ms. Both exceed the16.67ms interval of a60Hz frame. No60Hz loop deadline has therefore been qualified, and the old approximately13ms small-catalog measurement must not be generalized. This is a software service interval finding, separate from FPGA setup/hold closure. Input is sampled once per loop call, so long conversion work also delays the next input observation.

Next correction: convert titles incrementally with an explicit byte/codepoint or similarly bounded work budget across calls. Invalidation/cancel/remount must discard partial work; input and transport drain must remain serviced. Publish READY titles only after the complete page is converted and staged. Then rerun this workload and broader malformed/recovery cases before freezing a firmware service target. Full256-byte copy/CRC cost remains a separate bound and must still be retained.

## Simulator and setup limits

The compiled Verilator binary model completes each profile in about68seconds. Both frames and native firmware observers pass. This is two-state digital simulation, not exhaustive four-state behavior. The Icarus reference hit its1200second wall limit after11.2million cycles/195host commands; its log contains no observed fatal assertion but the run is incomplete and is not claimed as a pass or simulator equivalence. The partial log is preserved.

The first Verilator build used a workspace path containing spaces; its generated make invocation failed. A separate temporary staging directory containing byte-identical sources avoids that build-system path issue. A later phase-observer generation missed whitespace between `end` tokens, causing elaboration failure; the generated tool/fixture/log are preserved and only the observer generator was corrected. Existing Verilator warnings remain retained; no hardware RTL was repaired to obtain these results.

An optional request to stop the redundant slow reference was not executed because automatic approval review did not complete before its deadline. The reference was left to its own wall limit. No unrelated process was terminated.

Evidence: `fullpage-budget-phase-results.json`, `fullpage-budget-review.json`, the preliminary compiled `fullpage-budget-results.json`, and raw directories `build/diagnostic-fullpage-budget`, `build/diagnostic-fullpage-budget-compiled`, `build/diagnostic-fullpage-budget-compiled-final`, and `build/diagnostic-fullpage-budget-phase-trace`. The original runner-at-run is preserved: later source-file edits must not be substituted for that executed runner. No fit, assembly, deployment or schedule reactivation occurred.
