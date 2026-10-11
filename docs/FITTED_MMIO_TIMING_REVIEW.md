# Fitted MMIO response audit — 11 October 2026

The diagnostic is complete, but the core fails qualification. All four baseline and four strict corners were reviewed using the fitted database in `/tmp/spectrumdeck-mmio-response-20261011.owmmw6g6`. Recovery worker 782403 completed at 03:21:04 UTC, reusing the completed fit and standard STA. Its final verification of 188 frozen source inputs and three audit tools passed. The original missing-helper failure remains preserved in its original status file.

Machine-readable scope results, endpoint identities, coverage and report hashes are in `research/baseline-repair/mmio-response-repair/fitted-all-corner-review.json`. Bulk reports are archived locally under `completed-audit-20261011-recovery/` and are not committed. Strict analysis removes 36 legacy multicycle lines while retaining existing false paths. It is an exception-dependence diagnostic, not exception-free sign-off.

| Mode / corner | Setup ns | Hold ns | Recovery ns | Removal ns |
|---|---:|---:|---:|---:|
| Baseline Slow 0C | −0.249 | +0.281 | +3.335 | +0.717 |
| Baseline Slow 85C | −0.306 | −0.004 | +3.013 | +0.788 |
| Baseline Fast 0C | +4.848 | +0.062 | +6.113 | +0.233 |
| Baseline Fast 85C | +4.423 | +0.081 | +5.747 | +0.268 |
| Strict Slow 0C | −6.193 | +0.281 | +0.404 | +0.717 |
| Strict Slow 85C | −6.058 | −0.004 | −0.068 | +0.788 |
| Strict Fast 0C | +2.590 | +0.062 | +4.937 | +0.233 |
| Strict Fast 85C | +1.846 | +0.081 | +4.457 | +0.268 |

Standard STA minimum pulse width is positive at every corner (minimum +0.744 ns). Every corner has zero missing/multiple/generated-clock issues, but 28 missing input delays and 214 missing output delays still require active-pin classification and appropriate constraints. Other coverage findings include no virtual clock and one clock assignment on an output port; these are recorded rather than silently ignored.

## Accepted scope evidence

All requested MMIO bank, request, selection, response, completion and ready paths have positive reported setup and hold in baseline and strict runs. Across those reported scopes, the minima are +0.570 ns setup and +0.211 ns hold. Removed multicycle lines do not change those results. Direct disk-status-to-CPU scopes correctly have no paths because the registered response separates those endpoints; their zero path count alone does not establish correctness. Functional production-wiring and CPU tests remain part of the evidence.

Turbosound and SAA reported strict setup scopes are positive. This supports removing unjustified broad exceptions during a separately reviewed constraints revision; it does not justify their current exceptions or qualify every path in those hierarchies.

## Remaining critical endpoints

- u765 weak-sector `i_bytes_to_read` to `i_seek_pos`: −0.306 ns baseline setup. Investigate a narrowly proven enable cadence or a behavior-preserving arithmetic stage; see `ENABLE_TIMING_PROOFS.md`.
- Supervisor ROM to PicoRV32: −0.128 ns setup at Slow 0C. Both clocks are related; move the read port into its actual consuming clock domain after transaction-equivalence tests.
- Bridge-buffer RAM to `ioctl_dout[4]`: −0.004 ns hold at Slow 85C. Move its registered read port into the IOCTL clock domain after actual RAM/FSM byte tests.
- T80 `MCycle[1]` to `F[4]`: −6.193 ns strict setup. Prove exact producer/consumer enable separation or repair the logic; a broad CPU hierarchy exception is insufficient.
- Tape `blk_num[0]~DUPLICATE` to `addr[22]`: −5.079 ns strict setup. Classify address updates, including ungated TZX branches, before any enable exception.
- Guest reset from `Fn[11]~DUPLICATE` to T80 reset pins: −0.068 ns strict recovery, ten reported violations at Slow 85C. Review asynchronous assertion and synchronized deassertion in the destination clock domain. This reset path cannot inherit a data-enable exception.

The newer sector-ownership revision has map/post-map evidence only and cannot inherit this fitted result. No assembly, deployment or hardware qualification is authorized by these results.
