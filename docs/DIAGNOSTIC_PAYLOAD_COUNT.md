# Balanced diagnostic payload byte count

13 October2026. This candidate addresses the measured ordinary clk_74a payload count path, which V4 mapped to129 logic levels,136.090ns data delay and−122.884ns setup slack in the default Slow85 unplaced model.

V5 copies the frozen V4 export and changes only `core/companion_payload_buffer.sv` inside the new export. The original FPGA source and every earlier candidate remain intact. Only the combinational `delivered(bitmap,bytes)` function changes; its callers, ownership/settling/completion state, interfaces, RAM and result capture remain byte-identical.

The original function accumulates64 word contributions serially. The candidate forms the same64 contributions and reduces them through a balanced binary tree. Each word contributes zero when absent or outside the requested range, four for a complete word, or the remaining one to three bytes of a partial final word. Offsets0..252 fit in nine bits; each contribution is at most four and the complete sum is at most256. The tree covers every leaf once and has six addition levels in the source. Actual synthesis depth and timing require the map comparison; no additional state or capture cycle is introduced.

The original-vs-candidate function oracle passes672,259 cases: all512 representable byte counts with single-word/complement/prefix/suffix and fixed masks, every two-word combination across admitted lengths,20,000 seeded random masks/counts and three finite unknown-value probes. This is not exhaustive four-state or all64-bit bitmap enumeration. A mutant counting every partial word as four bytes fails the expected observer at length1.

The actual template dual-clock BRAM controller comparison passes1,027 valid commands. It compares cycle-level result, count, ownership, completion, rejected start and RAM outputs against the unchanged original. It includes every admitted length, duplicate/reverse writes, missing middle/final words, invalid starts, short/error results, same-edge write/completion, late-write exclusion and delayed release/drain. The initial oracle fixture redeclared the controller's variable n; its compile log, fixture and tool are preserved, and the loop variable was renamed. Candidate RTL did not change for that correction.

The full marker-free native Pico/CRT/synchronous ROM/poisoned RAM/APF/metadata/catalog/title/display replay passes41commands and2720090 CPU cycles, with672-byte observed stack and90875-cycle maximum observed loop interval. All230400 pixels and three coherent status frames match the preserved goldens. The unchanged finite247-byte catalog, ideal clocks and emulated host/PAD limitations still apply; no hardware deadline, physical CDC or device claim is inferred.

Map and strict post-map analysis run in a separate V5 VM root recorded in VM_CONTINUATION.md. Targeted payload capture setup/hold reports will cover the nine received_bytes and three result_error registers and validate their actual node names. No exception, fitter, assembly or card copy is part of this work. Other ordinary paths, reset/CDC/I/O, actual RAM clock pins, font inference and physical packing remain gates even if the selected count path improves.

Evidence: project-export-v5-results.json, payload-count-proof-results.json, payload-count-native-results.json and payload-count-fixture-failure.json under research/companion/diagnostic-target. Raw files are under build/diagnostic-export-v5, diagnostic-payload-count-test and diagnostic-payload-count-native-test.

## Matched map comparison and narrower correction

V5 map and strict post-map analysis completed successfully. The original strict input guard again rejected only TimeQuest's exact appended version stamp; the failure status is preserved and separately reviewed. All56 inputs and14 reports are verified against the recorded source/archive hashes. The register, block-memory, DSP and PLL totals and the nine RAM Summary shapes equal V4; generated clock waveforms are identical. No fitter was launched.

The same audit script validates the same nine received_bytes and three result_error registers in both databases. V4 setup is−122.884ns with129 logic levels and136.090ns data delay; V5 setup is−6.306ns with nine levels and19.512ns data delay. Both report minimum selected hold slack+0.315ns. These are default Slow85 unplaced results. V5 is an improvement, but does not close the selected setup path and is retained as a measured intermediate.

V6 separates full-word and partial-word contributions. It counts selected full words with explicitly bounded2/3/4/5/6/7-bit population-count stages. A single indexed partial-word test supplies the two low byte-count bits. Concatenation forms the nine-bit result without a final weighted addition. It still masks words outside the requested range, handles every representable binary byte count and changes only the exported function. Original source, V4 and V5 remain intact; no state, capture edge or timing exception is added.

The same672259-case oracle and1027-command actual-RAM cycle comparison pass for V6; dropping the partial contribution fails the expected length1 observer. Its full native41-command replay also matches the original2720090cycles/672-byte stack/90875-cycle maximum interval and all230400 pixels/status goldens. Its map comparison remains pending actual reports; source arithmetic structure is not a timing verdict.

V5 evidence: map-review-v5.json, input-review-v5.json and payload-count-comparison-v4-v5.json. V6 evidence: project-export-v6-results.json, payload-count-compact-proof-results.json and payload-count-compact-native-results.json. Each version has a separate frozen export, raw proof directory and VM root in VM_CONTINUATION.md.
