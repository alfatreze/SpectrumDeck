# Guest CPU functional-reset review

11 October 2026. This is a source and fitted-endpoint review; no reset wiring or timing exceptions are changed here.

The strict fitted Slow 85C report has ten recovery violations, worst −0.068 ns, from supervisor-domain `Fn[11]` into T80 reset pins. `T80.vhd` uses asynchronous `RESET_n` in its architectural-register and machine-cycle processes. `T80pa.vhd` uses the same reset synchronously for its external bus strobes and enable phase. Both consume `clk_sys`.

The existing `guest_release` synchronizes **APF** reset deassertion, but its output is not connected to T80's reset input. T80 instead receives `~reset`, whose combinational sources include `status[0]`, keyboard reset Fn[10]/Fn[11] with mode decode, initial/model/snapshot reset and MMC reset. A successfully qualified APF release chain therefore does not qualify these functional reset producers. Existing broad false paths from initial/model/snapshot signals also need review and cannot be treated as evidence of a safe reset interface.

## Proposed bounded correction

Add a separate preserved three-stage release chain on `clk_sys` for the combined CPU reset request. Assert immediately whenever the functional reset request or APF/local guest reset asserts; release only after three destination edges. Feed its output to both the internal T80 and wrapper through their common RESET_n port. Keep the peripheral reset requests and their mode-specific behavior explicit; replacing the global `reset` expression everywhere would change paging, audio, MMC and snapshot semantics beyond this correction.

Before implementing a constraint revision, identify actual synthesized reset input pin names and all fan-in producers. Exempt only asynchronous assertion/deassertion into the designated synchronizer input; retain timing along the release chain and from its final stage to the CPU reset consumers. Do not false-path the final release output or apply a CPU data multicycle to recovery. Verify preserved flip-flop counts and absence of shift-register RAM inference (skill KB-010 is a community-reported lead, not a hardware-qualified claim).

## Required tests and evidence

- Extract the production request expression and CPU reset connection; exercise each producer, combined requests, mode changes and repeated assertion.
- Verify immediate assertion, three-edge release, reassertion during release and stopped-clock behavior independently of guest enables, pause, WAIT and turbo transitions.
- Simulate the actual VHDL CPU and wrapper to verify idle bus strobes, reset register values, first post-reset fetch and snapshot restore ordering. A release-chain fixture alone cannot claim this.
- Specifically review snapshot DIRSet versus snap_reset. Extending CPU reset without sequencing DIRSet can discard a snapshot restore; establish the existing loader's order before wiring the new chain.
- Run map clock/endpoint checks, then baseline and strict four-corner fitted recovery/removal, alongside setup/hold and active I/O gates. No successful synthesis exit substitutes for these checks.

The memory-clock candidate `/tmp/spectrumdeck-memory-clock-20261011.bJX2Qpee` intentionally does not contain this proposed reset change. Its inputs remain frozen.

## Snapshot ordering found during this review

The loader sets `snap_REGSet` and its two-bit `hold` counter to 3 when a supported download finishes. It releases `snap_reset` only after the hardware model acknowledgement. Beginning on the next edge after raw reset release, the hold counter counts 3 → 2 → 1 → 0; the following edge clears REGSet. With a new three-stage CPU release chain, the CPU would remain reset through the third edge and have only the fourth edge to sample the old high REGSet. Nonblocking update semantics make that single edge available, but there is no margin for another reset producer remaining asserted or any additional release stage. Therefore a chain-only correction is incomplete: preserve the restore request until the **actual CPU release is observed**, then provide a documented restore window or acknowledgement. Do not simply assume “several clocks” is enough. Qualify the complete snapshot/model/reset call path before changing production reset wiring.

## Actual VHDL CPU interface evidence

GHDL 1.0.0 mcode was extracted from Ubuntu packages into `/tmp/spectrumdeck-vhdl-tools/runtime` without changing installed VM packages. Actual `T80pa`, `T80`, register bank, ALU and microcode passed `tests/tb_t80_reset_restore.vhd`: reset dominates DIRSet; restoration works with both guest enables disabled; restored PC/SP/AF remain while paused; the first instruction fetch uses the restored PC; architectural reset asserts without an enable and wrapper strobes become idle on the next system edge. All seven uploaded source hashes match the local sources. Initial unknown-state arithmetic warnings are retained in the report, not suppressed. Evidence is in `research/baseline-repair/guest-cpu-reset-review/vhdl-interface-results.json`.

This qualifies the CPU **interface behavior** needed for the upcoming correction. It does not yet test the integrated loader, combined functional reset request, release chain or physical timing. Reproduce using `tools/test_t80_reset_restore.py` on a host with GHDL, or with `--ghdl .../usr/bin/ghdl-mcode --runtime-root ...` for the extracted Ubuntu runtime.

## Implemented correction and integration tests (04:09 UTC work)

`core_top.sv` now instantiates `cpu_functional_release` on `clk_sys` with asynchronous request `guest_reset_n && !reset`, and connects its final output to T80pa's shared CPU/wrapper reset input. The existing peripheral reset expressions retain their distinct meanings. No new reset timing exception is applied.

The snapshot loader now takes `cpu_reset_ready`. It keeps REGSet and its remaining hold count while CPU reset is active, and starts/continues the existing four-accepting-edge restore window only after actual release. A new snapshot download clears the old pending restore and hold count; unsupported subsequent files cannot resurrect a previous restore. The countdown also pauses during a download. Its decoder and memory-write behavior are unchanged.

`tools/test_guest_cpu_reset.py` extracts the actual reset expressions/chain connection and runs the actual loader. Cases pass a complete 48K Z80 snapshot, delayed model acknowledgement, overlapping status/keyboard resets, nine distinct stopped-clock reset producers, reassertion after one/two partial release edges, NMI-only and Plus3 shadow-reset exclusions, and stale restore cancellation by a new unsupported file. The fixture emits pre-CPU-edge signals after asynchronous assertion settles. Their 241-vector replay through actual T80pa/T80 passes and records four accepted restores. Both source hashes and vector hashes match retrieved VM results. This is a composed functional test, not a mixed-language timing simulation or hardware APF test.

Fourteen existing bridge/reset/video/audio/snapshot fixture executions pass. The snapshot decoder equivalence check now compares completed-file restore windows when the original signal is known; it separately allows the intentional new-file cancellation of stale/unknown REGSet. Decoder/register/memory results remain compared. The new reset fixture covers the changed cancellation behavior explicitly.

A separate immutable synthesis-only candidate runs at `/tmp/spectrumdeck-cpu-release-20261011.eK5ua6rG`, worker 787275, 197 inputs verified at launch. The audit requires exactly three preserved CPU release registers and reports input and consumer setup/hold/recovery/removal, plus actual pin identities. After completion inspect those pins and complete reset fan-in before considering any asynchronous-input exception. Final-stage-to-CPU recovery/removal must stay timed; the old broad CPU multicycle rules still require replacement/proof under strict analysis. No fit or deployment is queued.

## Completed reset map and strict follow-up

CPU-release candidate completed at 04:31:41 UTC: map 911.53 seconds, total 16m38s. Three preserved release registers and their actual `clrn` pins are present; no RAM inference replaced the chain. Resources are 14,915 registers (one above the preceding memory-clock map), 1,312,864 memory bits, 14 DSP and 2 PLL. ALMs remain unavailable before fit. Selective reports are local under `completed-map/`; versioned summary is `research/baseline-repair/guest-cpu-reset-repair/post-map-review.json`.

Baseline estimates show input recovery −2.729 ns from `img_mounted[1]` through functional reset logic into the release-chain asynchronous clear pins. Consumer recovery +11.787 ns includes a legacy CPU **Setup End 2** multicycle and must not be taken as normally timed recovery. A separate read-only baseline/strict post-map audit removes all 36 legacy multicycles in generated diagnostic SDC files, leaving frozen sources untouched. Review its results before deciding any narrow asynchronous-clear exception; no exception has been added. Consumer hold/removal remain separately inspected. No four-corner fitted qualification follows from map success.

## Verified narrow clear-pin exception

The strict post-map audit completed at 04:41:45 UTC. With all 36 legacy multicycles removed, final-stage CPU consumer estimates are setup +0.734 ns, hold +5.448 ns, recovery +2.859 ns and removal +5.318 ns. The asynchronous chain input recovery remains −2.729 ns before its dedicated exception. All 23 retrieved audit/tool report hashes match, and all 197 input hashes are unchanged except the reviewed QSF metadata.

Added a fail-closed SDC collection of exactly three `ic|cpu_functional_release|release_pipe*|clrn` pins. Only these asynchronous clear pins are false-pathed; no release-chain data path or final-stage CPU consumer is excluded. A generated strict diagnostic SDC containing the identical block completed at 04:55:58 UTC in 49 seconds total. All 16 output hashes match locally. Input recovery/removal now have nothing to report, as expected for excluded clear pins; two chain data paths remain timed at setup +8.185 ns and hold +0.049 ns. Consumer estimates remain unchanged. This establishes the exception's mapped scope, not physical closure. Frozen candidate SDC remains unchanged; the tracked source constraint revision awaits a future immutable candidate after remaining data-path and I/O gates.
