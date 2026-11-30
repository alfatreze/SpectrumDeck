# Full-core timing repair plan — A2 physical baseline

16 October 2026. Planning only: no RTL/SDC changes or new fit launched.

The A2 fit succeeded, but all four physical corners contain violations. The
completed timing/clock/PAD/PLL evidence archive is
`build/native-fullcore-a2-fitted-evidence.tar.gz`, SHA256
`41eae51bd48af6848a210e2909b5903a2986b4b0d7e8d50ae8f05d7939503ea9`.
All 306 archived evidence-file hashes verified locally, including the frozen
223-input candidate. Raw evidence is in
`build/native-fullcore-a2-fitted-retrieved`. Preserve A2 as the physical reference.

## Findings and priorities

| Priority | Actual finding | Action | Acceptance evidence |
|---|---|---|---|
| 1 | Status mix bits cross from Pico14MHz directly into audio filtering; worst setup −22.608ns, Fast0 hold −0.892ns | Transfer the two-bit mix setting coherently, then use destination-owned controls in the audio domain. Review all other live controls and sample boundaries in the same chain. | Coherent control tests at adverse clock phases; no raw status-to-filter arithmetic path; all four physical setup/hold corners pass the local audio paths. |
| 1 | Audio mixer reset is omitted at its top-level instantiation; audio PLL reset is tied low and lock is not exported there | Define an audio-specific reset/lock lifecycle, asynchronous assertion and local synchronous release where required. Define FIFO behavior during start, lock loss and restart. Do not couple guest resets to companion transport ownership. | Startup, reset during samples/control transfer, stopped clocks and lock-loss/reacquisition tests; known output behavior; downstream recovery/removal passes. |
| 2 | Handshaked mailbox held_data→dst_data is being tested as an arbitrary near-coincident clock transfer; integration setup down to −7.902ns | Prove the existing request/settle/ack protocol, then constrain each actual instance with an explicit bundled-data max/min delay contract and narrowly scoped first-stage synchronizer treatment. Add RTL delay/capture changes only if the measured physical path cannot satisfy that derived contract. | Earliest capture and earliest overwrite bounds derived from real clocks/RTL, skew and uncertainty; held-data stability through ack; backpressure, reset, saturation and negative probes; exact scoped endpoint guards including fitted replicas; no unrelated path excluded. |
| 2 | Raw bridge reset→reset_release asynchronous chain recovery down to −4.590ns | Classify intentional asynchronous synchronizer pins separately from functional reset consumers. Apply an exact raw-reset-to-chain recovery/removal exception only after synchronizer structure, local release and reset coverage are proven. Keep chain stage timing and released-reset downstream timing checked. | All consumers use their proper local release; async assertion/local three-edge release and occupied-transport behavior tested; downstream recovery/removal remains ordinary and passes. |
| 3 | Main T80 F[6]→microcode→RegAddrA→register mux→Add25→Add8→F[0], −2.787ns, data11.450ns against8.928ns | Trace the actual flag-dependent decode/arithmetic cone and all consumers; simplify shared decode or parallelize serial arithmetic without changing first capture. Do not assume this is the old WZ cone or DAA merely from flag endpoints. | Actual CPU port/instruction traces including conditional paths, flags, WAIT, IRQ and restore; arithmetic/branch goldens; comparison of all CPU consumer groups; targeted mapped evidence before fitting. |
| 3 | FDC byte-count/sector-size→state and timeout→seek cones, worst −0.985ns | Identify the complete state-priority cone; factor zero/terminal predicates and arithmetic enables. A maintained predicate is allowed only if every load/decrement/reset path updates it atomically with the original value. | Native read/write/seek/timeout/results-drain traces, boundary lengths, LBA transitions, weak-sector behavior, both drives, reset/remount; exact branch-priority and first-consumption comparison. |
| 4 | SPI clock enters a non-dedicated REFCLK pin; 28 input and214 output delay gaps remain | Classify active versus tied-off pins; establish real host SPI/PAD and external-memory setup/hold budgets and generated/output-clock relationships. Review the fixed Pocket pin topology before any routing change. | Active-interface min/max budgets and coverage; no invented I/O delays or pin reassignment; inactive tie-offs justified individually. |

## Implementation order

1. Finish the baseline review before edits: reconcile the 27,776 TimeQuest logical
   registers with 18,495 fitted resource registers, retiming/replication and RAM
   registers; inspect all 29 memory groups and their real clock pins, PAD power-up
   fields, and PLL atoms. The two unresolved clock-trace nodes are internal PLL
   capture nodes, not permission to ignore any functional register. Confirm the
   two inherited audio FIFO exceptions remain audio-only.
2. Explain TimeQuest's stored-versus-current placement/router effort notice from
   the fitted settings and frozen QSF. All source hashes match, but the notice
   must be documented before comparing QoR or choosing future settings. Do not
   rewrite the frozen reference or claim that a declared setting necessarily ran.
3. Make one focused audio/control/reset change with its tests. Preserve the
   existing sample FIFO interface unless inspection proves a separate defect.
   Multi-bit mix changes must not be crossed using independent bit synchronizers.
   A coherent mailbox may coalesce intermediate settings if latest-value semantics
   are explicit; it must not silently discard event-type controls.
4. Add a separately reviewed CDC/reset constraint contract. Use the proven
   standalone diagnostic contract only as a starting reference: full-core clocks,
   hierarchy, widths and reset ownership differ. Check every full-core mailbox,
   not just the currently worst release mailbox. A false path across all clock
   groups or the entire held payload is not an acceptable substitute for a
   bounded physical transfer. Evaluate both directions and the source overwrite
   boundary, not only the destination settling delay.
5. Repair the CPU and FDC ordinary cones as distinct candidates, with source,
   generated-code and fixture hashes. First prove behavior, then run targeted
   map/endpoint/resource/clock checks. Promote only candidates that improve the
   combined consumer picture. Do not continue arithmetic variants based only on
   helper equivalence or one positive path.
6. Combine the qualified changes into a fresh isolated full-core candidate.
   Review source manifest, effective constraints, clock scopes, RAM inference and
   firmware identity, then perform one fit and all four physical-corner audits.
   Keep I/O/CDC/reset exclusions visible in the acceptance report.

## Why these choices

Audio setup and Fast0 hold share the same unsynchronized status-control boundary.
A coherent destination-owned control can remove that unsafe boundary and both
reported path classes; it does not by itself establish timing for audio's local
filter arithmetic. Reset synchronizer violations and held-bus mailbox violations
need explicit physical contracts; tightening logic or adding broad exceptions
would address the wrong problem.

The ordinary CPU and disk paths still require real repairs. The existing
112MHz Spectrum fabric clock is the failing clock here. The companion Pico is
14MHz with more than50ns of setup margin on the measured incoming Pico paths.
Increasing Pico frequency cannot repair the audio CDC, reset protocol, T80 cone
or FDC state logic. Keep Pico14MHz for this closure effort. Revisit throughput
only after end-to-end application measurements justify it; a faster Pico changes
CDC ratios and requires fresh clock, firmware deadline and physical review.

Do not lower the Spectrum fabric clock as a quick fix: SDRAM, video, sound,
clock enables and guest cycle timing depend on the current clock plan. That is a
separate architecture change requiring a system-wide timing/cadence review.

No CPU-wide multicycle, PSG false path, blanket asynchronous clock groups,
first-capture pipeline without proven latency, seed grinding or unrelated
physical-synthesis changes. Resource occupancy is already80%ALMs; preserve RAM
inference and monitor routing/replication costs for every candidate. Correct
bounded CDC contracts may reduce unnecessary fitting work, but shorter runtime
and improved CPU placement are hypotheses, not acceptance evidence.

## Build and release gates

Before a heavy job: fresh no-active-Quartus and >1GiB available-memory checks,
immutable inputs and a reported measured estimate. A2 itself took3h04m39 inside
Quartus (3h04m52 runner); it included an internal routing retry. Earlier full-core
references span1h27m35–4h41m. Report that range plus audit time; do not use the
standalone diagnostic runtime as a full-core promise.

No new fit is started by this plan. After fixes, require all-four-corner timing,
effective constraint coverage, memory packing, actual clock/PLL ownership,
CDC/reset and active I/O review before assembly or device use. This finite
protocol exerciser still holds the guest and is not the completed Spectrum
launcher. The earlier standalone on-card tests do not qualify this full-core
candidate.
