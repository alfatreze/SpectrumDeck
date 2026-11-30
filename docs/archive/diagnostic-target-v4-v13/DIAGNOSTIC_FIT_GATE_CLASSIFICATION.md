# Diagnostic fit gate classification

15 October 2026. This separates evidence needed to prepare a physical experiment from evidence that can only be collected after fitting. It does not waive the current readiness gates or authorize assembly or deployment.

| Item | Before fit | After fit / device |
|---|---|---|
| Source, firmware, constraints | Freeze exact manifest, startup policy, ABI allocations and reviewed endpoint scopes; retain strict reference | Verify effective scopes and source hashes again |
| PAD startup | V11 mapped LOW/dont-care=0 for86counter/key FFs; finite native serial proof | Confirm retained configuration behavior and reset release |
| SPI | Resolve last-relevant-sample contract and constraint treatment; preserve −4.341ns unplaced hold failure | Check actual routing, relevant capture margins and physical interface assumptions |
| Active I/O and DDIO | State external pulse/setup/hold/turnaround requirements or identify their absence; bind related launch/forwarded-clock endpoints; no invented delays | Measure/report fitted pin skew, OE/fan-in, uncertainty and all applicable corners; device verification |
| PLL frequency/phase | Preserve requested IP values and explicitly document the pre-fit TimeQuest ratio discrepancy | Inspect realized PLL counters and fitted clock reports; device measurement if necessary |
| Memory and CDC | Review clock ownership, collision/held-data/reset contracts and resource demand | Confirm physical packing, synchronizer placement, clock skew and timing |
| Firmware service | Bound or measure the intended whole-loop workload, including maximum copy/CRC/title/input work | Validate real-clock behavior and interaction with actual host |

The generic pre-fit PLL atom exposes requested values, not realized divider counters. Fitted packing, pin routing and actual PLL realization cannot be demanded as pre-fit measurements. They remain mandatory review items after an authorized fit. Conversely, this distinction does not supply missing external interface requirements or repair an unresolved capture contract.

Current outcome: no fit launch. The VM being free is only the resource condition. SPI timing treatment, external-interface contracts, full firmware service scope and a named candidate with reviewed effective constraints remain unresolved. Before launch, report the measured runtime references (latest full-core fit1h38m06; older1h27m35–4h41m, plus review/placement variability). These are references, not a measured standalone diagnostic-fit prediction. Require a fresh no-job/>1GiB guard immediately before launch, and launch exactly once.

## SignalTap measurement-fit authorization — 15 October

The user subsequently requested preparation of the SignalTap instrument **including fit and build**, using their Terasic USB-Blaster/JTAG cable. This authorizes a separate measurement candidate to gather implementation and sampled-capture evidence before the host electrical requirements are complete. It does not authorize a production timing-closure claim or silently adopt the template's broad asynchronous groups. Device programming is not performed by the build flow.

For this candidate, pre-fit requirements are exact source/firmware/IP/pin manifests, the reviewed scoped CDC/reset/payload constraints, validated SignalTap clock/node assignments, resource review and a fresh no-job/>1GiB guard. Missing SPI/receiver electrical bounds are recorded limitations rather than a circular prerequisite for compiling the measurement instrument. All physical corners, SignalTap acquisition timing, ordinary functional timing, packing, PLL and I/O implementation must be reviewed after fitting. Assembly is restricted to the explicitly labeled measurement image. Existing production/card-release requirements remain unchanged.

The measured full-core runtime references were reported before starting this work. The timer remains paused; this manual authorization does not recreate or resume an automation. See `DIAGNOSTIC_SIGNALTAP_BUILD.md` and the current continuation log.

## Full-core transport measurement — 16 October

The subsequent request to finish the prerequisites and launch the fit without
further prompts authorizes an isolated full-core physical measurement. The
reviewed choice is to retain the Spectrum CPU, GS CPU, FDC, memory controllers
and video hardware, and compose the tested shared native/companion transport.
The finite RV32I protocol exerciser keeps guest launch permission held. It is
not the product launcher firmware and this candidate is not for deployment.

The named export is recorded in
`research/companion/diagnostic-target/native-fullcore-preparation.json`.
Pre-fit checks cover immutable sources/firmware/IP/pins, linked Pico transport
and guest-interlock guards, actual T80 reset replay, the 14MHz supervisor SDRAM
write composition, retained mapped hardware, effective clock/constraint scope,
RAM clock ownership, resource demand and fresh VM resource/job guards. The
first map retains ordinary timing for every functional and CDC path: no blanket
clock groups, CPU hierarchy multicycle paths, or PSG false paths. Negative
ordinary-path slack is a measurement result, not permission to invent an
exception. The mapped review must identify the failures before fitting.

External SPI/memory/PAD electrical bounds, physical CDC placement and all
physical corners remain explicit limits of the measurement. They prohibit a
release/closure claim, assembly and deployment in this task. Missing product
native boot, metadata claims, media validation, renderer and full firmware
workload are also retained as product gates. A successful map or fit cannot
qualify these. This authorization does not restart the paused timer.

Runtime references reported before map: 15–25 minutes for mapping; prior
full-core fits 1h27m35–4h41m, most recently 1h38m06, plus reviews and placement
variability. The 27m55 companion-only SignalTap fit is not a full-core estimate.
