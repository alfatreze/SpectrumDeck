# Completed VM diagnostics — 11 October 2026

All four queued jobs completed. There is no active SpectrumDeck map, fit or timing-analysis process. The VM has approximately 2.1 GiB free (97% filesystem usage). Unrelated long-lived System Console sessions were left untouched.

SAA, snapshot-header and ROM-route synthesis/post-map clock-coverage gates completed successfully. These gates establish synthesis and clock coverage, not timing closure. Retrieved evidence is preserved under each repair’s `completed-audit-20261011` research directory; the structured check is `research/baseline-repair/vm-check-20261011.json`.

## Latest combined candidate: post-map estimates

| Scope | Setup slack, ns | Hold slack, ns |
| --- | ---: | ---: |
| Snapshot header | +1.471 | +0.819 |
| SAA capture | −0.353 | −0.099 |
| SAA receiver | +0.736 | +0.079 |
| ROM-route capture | −0.228 | +6.386 |
| ROM-route consumers | −0.949 | +3.208 |
| Download consumers | −1.136 | +0.139 |
| Supervisor inputs | +0.788 | −4.249 |
| Broad reported paths | −12.045 | −11.916 |

These are synthesis-stage estimates for the ROM-route revision. Placement, routing and clock insertion are not represented by a completed fit. In particular, the supervisor hold estimate must not be treated as a fitted hold failure. Snapshot-header scoped estimates are encouraging, but neither they nor successful synthesis qualify hardware behavior.

## Scoped fitted MMIO predecessor

The separate audit used the immutable fitted bridge/mailbox predecessor, not the latest combined source. It covered Fast/Slow × 0/85°C at 1100 mV. All 64 expected setup/hold endpoint reports exist. Worst slacks across corners:

| Peripheral → PicoRV32 | Setup slack, ns | Hold slack, ns |
| --- | ---: | ---: |
| u765 LBA | −1.126 | +0.361 |
| WD1793 backing registers | −1.907 | +0.555 |
| Virtual SD LBA | −1.185 | +0.454 |
| Speed request | +0.396 | +0.450 |

Baseline and strict (38 legacy multicycle lines removed) scoped results agree. The three disk/LBA interfaces have fitted setup failures in the predecessor; scoped holds pass there. This confirms a real MMIO setup problem in that implementation, while the large post-map hold estimate is not reproduced on these predecessor endpoints. Neither observation qualifies MMIO on the newer candidate. Retained false paths and external-I/O classification remain review limitations.

## Next engineering step

Prioritize a qualified MMIO response capture/handshake design, with coherent peripheral payloads and CPU address/data/ready alignment. Verify disk-request/LBA ordering, changing status, reset and cancellation with the actual CPU/firmware before fitting. Review the SAA capture, ROM route and download setup scopes alongside it. Do not mask these paths with broad multicycle or false-path exceptions.

After the revision and regressions, create a fresh immutable candidate and run a current-source fit with all four corners. Review the remaining CPU/tape/audio/disk constraints and active external I/O before assembly or deployment. No new fit, assembly or deployment was launched by this status check.
