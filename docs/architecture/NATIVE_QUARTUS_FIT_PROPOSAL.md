# Native full-core Quartus fit proposal

**Decision: no-go for a new fit candidate at this review.** This is a readiness
proposal, not permission to launch Quartus. The latest explicit user direction
to hold new Quartus work remains in effect.

## Why no candidate is safe yet

- The latest R4 joint CPU-bank mux candidate is rejected. Its mapped F6→F0 path
  regresses from +0.126/+0.776 ns to −1.526/−0.889 ns in Slow0/Slow85; register
  file, WZ, and FDC consumers also exceed the established 0.8 ns regression
  limit. It adds about 740 estimated ALMs. Do not fit R4.
- The preceding R3 per-bank ID16 candidate is also rejected. It improves the
  F6→F0 target by more than 0.8 ns, but its address-selected bank result
  regresses WZ, IncDecZ and register-file by about 1.8–2.2 ns; count→state and
  timeout→seek regress about 1.8–2.3 ns. Its mapped critical cone shows late
  `RegAddrA` selection feeding the bank-selected arithmetic result. This is a
  useful investigation lead, not a justified RTL rewrite or fit candidate.
- Comparing the RTL topologies explains the tradeoff without claiming a fix:
  the current baseline selects `RegBusA` through `RegAddrA` and then uses one
  shared ID16 increment/decrement; R3 computes increment/decrement for each
  bank and reduces the selected 16-bit result; R4 uses indexed bank selection
  of those precomputed results. The two banked forms move work across the
  selector but both miss the all-consumer gate. A hybrid or extra pipeline is
  unsupported by current evidence and must not be proposed as a fit candidate.
- The current-source R19 CPU/FDC package was rejected before mapping. Its
  transformation preconditions do not match the current T80 and U765 RTL, so
  its separate selector oracle is not evidence for the changed controller.
- The earlier FDC byte-count predicate is not a replacement candidate: its
  isolated map improved the direct predicate path but made timeout→seek
  negative (−1.914/−1.258 ns) and exposed reset/control paths near −4.67 ns.
- The saved current-source gate report says 8 of 198 manifest entries are
  stale. It also lacks a current immutable candidate and paired current-source
  CPU/FDC proof. Its full-core clock, constraint, CDC, reset, I/O, memory, and
  PLL review is incomplete.
- The most recent saved VM snapshot (2026-10-28 07:08 UTC) reported no Quartus
  jobs and ample memory, but a fresh SSH check at 11:22 UTC was blocked before
  connecting. Current VM availability is therefore unknown and cannot be a
  launch gate pass.

## Proposed path to one fit

1. Keep the measured joint-R2 source/database and all failed candidates frozen.
   Do not transplant R4 or stale R19 edits into the working tree.
2. Rebase one narrowly scoped CPU **or** FDC optimization on the current source
   and the exact measured R2 integration base. Do not combine CPU and FDC
   changes until each has passed its own proof and a paired integration proof.
   For the CPU, first investigate the late `RegAddrA`/bank-result selection
   topology seen in R3 while preserving the baseline's F[0] decode behavior;
   R4's selector is specifically disqualified. For the FDC, re-read the
   current timeout/count/state priority cone; the old predicate is specifically
   disqualified. In either case prove the current RTL's priority, enable,
   reset/restore, WAIT, IRQ, and earliest-consumption behavior before coding.
3. Before any map, require source-to-candidate lineage and a fresh immutable
   manifest; internally consistent firmware, ROM width/depth and initialized
   image; bounded differential proofs against the actual current source for the
   affected block and relevant integrated CPU/FDC behavior; and a reviewed
   full-core clock, effective-SDC, CDC/reset, active-I/O, memory/RAM, PAD, PLL,
   and resource contract. Preserve all ordinary paths and the existing
   all-consumer regression threshold.
4. After the user's Quartus hold is lifted, perform one guarded isolated
   **map-only** run first. It must pass exact input/report hashes, all four
   mapped corners, target-path improvement, no CPU/FDC consumer regression
   over 0.8 ns, resource limits, actual memory/clock ownership, constraint
   coverage, and firmware/ROM identity. Any failed gate means stop; do not fit.
5. Only after that map review, refresh the VM no-job and >1 GiB memory checks,
   report the measured runtime estimate, freeze the fit inputs, and request or
   use explicit authorization for exactly one isolated fit. Review all four
   physical corners, effective timing coverage, RAM packing, PLL/clock
   ownership, CDC/reset, active I/O, and safety before describing it as closed.
   A completed fit alone does not authorize assembly or deployment.

## Runtime and launch constraints

The most recent comparable full-core fit reference is 3h04m39s; the recorded
historical range is 1h27m35s–4h41m, plus report audits and placement
variability. These are planning references, not a precise ETA. Do not use the
short companion or map-only runtimes as a full-fit estimate. No new Quartus
process should be started while the current user hold remains in force.

## Evidence

- `research/companion/diagnostic-target/continuation-20261028-current-source-gates.json`
- `research/companion/diagnostic-target/native-cpu-bank-grouped-r19-validation-rejected.json`
- `research/companion/diagnostic-target/native-joint-r4-bank-mux-map-rejected-20261028.json`
- `docs/U765_BYTE_PREDICATE_REPAIR.md`
- `docs/NATIVE_JOINT_R4_PATH_DIAGNOSIS.md`
