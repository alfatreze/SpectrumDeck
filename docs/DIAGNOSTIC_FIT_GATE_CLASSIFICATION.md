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
