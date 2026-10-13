# Standalone diagnostic map review

13 October2026. V4 map and strict post-map analysis completed in
`/tmp/spectrumdeck-diagnostic-map-v4-20261013.BPhCmXdD` using Quartus Prime Lite25.1std.0 Build1129 and5CEBA4F23C8. This is unplaced diagnostic evidence, not timing closure or a card-ready build.

Synthesis took5m49s and reports12,917 registers,274,432 block-memory bits, one DSP block, two PLLs and224 pins. The nine RAM Summary rows comprise two32x32 CPU register-file copies, four4096x8 work-RAM banks, a4096x32 M10K firmware ROM, a256x32 APF datatable and a64x32 payload buffer. AUTO rows are inference results, not measured physical block packing. The font has a generated HDL MIF but no RAM Summary row; its mapped logic and latency need review before any physical build.

All4096 firmware words and3072 font bytes in Quartus-generated MIFs equal the exported initializers. This confirms the filename repair reached the vendor elaborator correctly. It does not qualify hardware initialization or font memory implementation.

TimeQuest completed successfully, then appended only `LAST_QUARTUS_VERSION "25.1std.0 Lite Edition"` to the QSF, without a terminal newline. The original driver correctly stopped at its strict input guard. Its failed status and reports remain preserved. A separate review accepts only those exact appended bytes; all other55 project files and all14 reports match their recorded hashes. The first review attempt expected a terminal newline and was rejected; its tool source is retained. The corrected validator does not normalize or ignore arbitrary QSF changes.

The default Slow85 unplaced findings are:

| Check | Worst slack | Finding |
|---|---:|---|
| Setup | −122.884ns | Ordinary clk_74a payload length→result-error path,136.090ns data delay and129 logic levels. The serial `delivered(bitmap,length)` accumulation needs repair; it is not a CDC exclusion candidate. |
| Hold | −30.470ns | Display mailbox held-data→destination-data across supervisor/pixel clocks. Review the exact acknowledged-bundle stability contract and physical bounds. |
| Recovery | +1.399ns | Positive in this unplaced corner only. |
| Removal | −4.152ns | Startup completion into asynchronous reset-release pipes. Review assertion/deassertion endpoints and synchronizer behavior. |

No timing exceptions were introduced. Coverage reports no missing clocks, multiple clocks, generated-clock errors, loops or latches, but4 input-delay and214 output-delay gaps remain. Active/static I/O and forwarded DDIO requirements need explicit review.

The nearest-clock graph covers13,847 logical timing registers, distinct from the synthesis register count. It assigns7851 to the supervisor output,3311 to the primary pixel output,2662 to clk_74a,19 to bridge_spiclk and two to the90-degree pixel output. Two internal PLL_RECONFIGFMAX_CAP_FF nodes remain unresolved; none has multiple clocks. All969 CPU logical registers,292 work-RAM logical keepers and64 ROM logical keepers use the supervisor clock. This does not establish ownership of every physical RAM clock pin. Raw fanout lists can traverse PLLs and must not be treated as domain ownership.

Mapped periods are142.862ns for the supervisor,81.359ns for pixel outputs, with20.339ns offset on the90-degree output. These are TimeQuest results from the inherited nominal reference period, not measured Pocket clocks.

Next replace the payload's serial accumulation with proven balanced combinational counting. Preserve partial final words, duplicate/out-of-range writes, completion/settling, cancellation/drain and actual RAM behavior; no additional capture cycle is assumed. Then remap and review ordinary paths, actual RAM clock pins, reset/CDC, I/O and forwarded DDIO before selecting a fit. Report a measured fit estimate first. Four physical corners, packing, electrical safety and device tests remain gates before assembly or card copy.

Machine-readable evidence under research/companion/diagnostic-target: map-review-v4.json, input-review-v4.json, clock-review-v4.json, generated-initializer-review-v4.json and timing-blockers-v4.json. Hash-verified raw archives and sources are under build/diagnostic-map-v4-retrieved. No fit, assembly or deployment was launched; the canceled schedule remains deleted.
