# V9 scoped timing and RAM-clock review

14 October 2026. These are diagnostic experiments on the existing V9 mapped database. No fit, assembly, card copy or frozen SDC change occurred.

## What the comparison establishes

The V9 mapped-clock review identified nine asynchronous mailboxes and one synchronous internal APF command mailbox. The new proposal retains the prior four-destination-period clock-aware setup bounds and held-through-ack hold treatment for the nine asynchronous groups. Only their 18 exact toggle-to-first-stage paths are excluded. No constraint touches the synchronous APF mailbox, its first stages, or its data paths.

The internal APF command group has ordinary reported setup **+0.574ns** and hold **+0.049ns**. Its held-data→capture subset has setup **+12.725ns** and hold **+0.049ns**. This supports the domain correction without hiding it behind asynchronous exceptions. These are default Slow85 unplaced reports, not fitted all-corner margins.

All nine asynchronous bundle setup groups are positive, with minimum reported slack **+46.952ns**. Their hold checks are explicitly excluded under the held-through-consumption/returned-ack contract; absent hold paths are not measured positive physical hold slack. The installed Lite clock-aware maximum-delay commands retain clock latencies. These bounds must not be described as pure routing limits.

A separate comparison excludes only the six `clrn` pins of `cpu_release.release_pipe[0..2]` and `pixel_release.release_pipe[0..2]`. The actual reset synchronizer's prior phase/stopped-clock test binds to the unchanged V9 source. The chain data paths remain ordinary: CPU setup/hold **+142.119/+0.049ns**, pixel **+80.616/+0.049ns**. No downstream reset consumer is excluded.

| Default Slow85 unplaced check | Nine-mailbox proposal | Plus six reset-clear pins |
|---|---:|---:|
| Setup | −1.471ns | −1.471ns |
| Hold | −4.341ns | −4.341ns |
| Recovery | +1.279ns | +7.399ns |
| Removal | −4.032ns | +1.578ns |

Remaining worst setup is payload `length[6]`→`result_error[2]`. The prior independently proven two-edge length→result proposal remains separate; it has not been silently folded into this comparison. Remaining worst hold is original APF `rx_byte[7]`→`rx_byte_1[7]`. The serial-pin first-consumption proof distinguishes irrelevant early samples from the last relevant sample; it does not yet establish a physical SPI routing/pulse/external timing contract. No SPI exception is introduced here.

Both comparisons completed successfully: 66.41s for mailboxes, 51.28s with the reset-clear comparison. Reports, scripts and statuses are hash-bound in `v9-timing-results.json`. Archive SHA256: `dde0cba2e380a72cd0e31fb96931eb60de9fd3852d2472fea7e79771f712dddc`.

## Actual mapped RAM clock pins

The recursive pin query and backward clock trace find **320 RAM atom clock pins** in all nine mapped memory groups:

| Memory | Clock pins | Verified ownership |
|---|---:|---|
| Two CPU register-file copies | 128 | Both ports supervisor |
| Four work-RAM byte banks | 64 | Both ports supervisor |
| Firmware ROM | 32 | Supervisor |
| APF datatable | 32 | `clk_74a` |
| Payload buffer | 64 | 32 write-side `clk_74a`, 32 read-side supervisor |

Totals are 256 supervisor and 64 bridge clock pins. Every discovered pin is classified; unexpected names, counts or clocks fail the reviewer. This is actual mapped atom-pin connectivity, not proof of fitted RAM packing, collision behavior, clock skew or silicon memory timing. The font still has no RAM Summary row.

The first query used a nonrecursive wildcard and correctly failed on an empty collection. Installed `get_pins -long_help` documents that default wildcards do not cross hierarchy; `-hierarchical` fixes the query. The original script/log are preserved. The failed Tcl exit also bypassed normal project close, allowing Quartus to append its known `LAST_QUARTUS_VERSION` suffix. An exact byte comparison accepted only that suffix; all other 56 inputs matched. Both observed and original QSF bytes are retained. After archiving the observation, the exact original QSF was restored on the VM and all 57 original input hashes reverified, with no active Quartus job.

RAM archive SHA256: `05a7c8d376b4e9210fd17bb5a13aa600bffa5c66e10977f2c26d826ca1e6e7e2`. Evidence: `v9-ram-clock-results.json` and preserved raw files under `build/diagnostic-map-v9-retrieved`.

## I/O and remaining fit gates

The V9 delay-gap port set exactly matches the prior source-classified set: four input and 214 output entries. There are 190 source-constant/high-impedance entries and 28 active entries: eight SPI/PAD, 17 video/DDIO, three audio. Source constants still require fitted fan-in/output-enable confirmation. Active interfaces require actual external setup/hold/turnaround and forwarded-clock contracts. No guessed I/O delays or static-pin exclusions were emitted. Evidence: `v9-io-inventory-results.json`.

Next work is the bounded SPI/PAD and video/audio/DDIO contract, followed by an explicit combined proposal retaining the narrow payload length→result qualification and all other ordinary paths. Review effective scopes and margins before creating a named physical candidate. Worst-case firmware/input service intervals remain a separate gate. Report a measured-reference runtime estimate before any fit; inspect all physical corners, packing, synchronizer placement and electrical safety before assembly/card testing. Passing this mapped experiment alone does not authorize a card-ready claim.

## Native maximum-copy cost probe — 15 October

An isolated linked RV32I/Pico/APF profile now verifies an exact256-byte private copy, retaining short/error/cancel/drain and seeded-string cases. Instrumented callback polls reach48359CPUcycles (about6.908ms only if the real supervisor clock is7MHz), with208852totalcycles and272-byte observed SP high-water across seven host commands. The preserved earlier profile is unchanged. This finite callback measurement excludes full application/input/presentation/CRC worst-case composition and does not close the firmware deadline gate. Two runner-generation failures were preserved and corrected without production-source changes. Evidence: max-copy-native-results.json and max-copy-native-chain-results.json.

## SPI relevant data-delay probe — 15 October

`docs/DIAGNOSTIC_SPI_DATA_CAPTURE_CONTRACT.md` records the original control/data schedule and finite delay experiment: added0/28/41ns data delay passes the existing workload;56ns fails. The measured last-relevant sample age is44ns under ideal14ns bridge clocks. This advances the digital contract but supplies neither real host pulse minima nor a physical max-delay recommendation. Existing−4.341ns unplaced hold remains retained; no SPI exception is adopted.
