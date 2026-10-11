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
