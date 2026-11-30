# Timing review and next implementation sequence

Current execution: the bridge/mailbox/lookup repair has completed all reported timing corners and still fails at −4.066 ns setup / −0.045 ns hold. Detailed fitted endpoints and the simulation-tested follow-on reset/controller changes are recorded in [INPUT_CROSSING_REPAIR.md](INPUT_CROSSING_REPAIR.md). The observations below describe the prior pause-repair candidate unless explicitly updated.

Reviewed 10 October 2026 against the recovered pause-repair candidate. Evidence root: `research/baseline-repair/pause-clock-repair/`. This is a baseline with ROM/pause/constraint repairs, not the graphical companion implementation.

## Decision

Keep the independent FPGA companion architecture. Repair the supervisor/APF bridge boundary before integrating a renderer or increasing firmware allocations. M0 timing and Pocket validation remain open; M1 has measured resource evidence but is not complete. Do not repeat the unchanged fit or assemble this candidate for deployment.

## Completed result

Map, clock gate, fit, standard STA, fitted audit and strict comparison completed. Fitting succeeded in 4h41m with 12 warnings. Successful tool exit does not mean timing closure.

| Resource | Fitted use | Remaining nominal capacity |
|---|---:|---:|
| ALMs | 14,028 / 18,480 (76%) | 4,452 |
| RAM blocks | 169 / 308 (55%) | 139 |
| Block-memory bits | 1,307,744 / 3,153,920 (41%) | 1,846,176 |
| DSP blocks | 14 / 66 (21%) | 52 |
| PLLs | 2 / 4 | 2 |

These are capacity counts, not a usable renderer budget. Routing congestion, memory geometry and clock routing can prevent use of the nominal remainder. A combined fit is mandatory. RAM-block occupancy is more useful than raw bit count when allocating small memories.

| Reported corner | Worst setup ns | Worst hold ns | Worst recovery ns |
|---|---:|---:|---:|
| Slow 1100mV 85C | -23.440 | -7.891 | -5.676 |
| Slow 1100mV 0C | -21.942 | -8.384 | -5.945 |
| Fast 1100mV 85C | -9.460 | -10.040 | -4.234 |
| Fast 1100mV 0C | -7.226 | -10.283 | -4.168 |

Fitted coverage reports zero missing, multiple or invalid generated clocks. It also reports 28 missing input-delay entries and 214 missing output-delay entries. Classify each by actual active interface before treating these counts as board defects; several ports are unused or permanently disabled. Active external interfaces still need requirements-based delays.

## What the paths establish

1. With existing exceptions, the worst setup path is `bridge_wstrb` from `ce_7mp` to `core_bridge_cmd.target_dataslot_length[8]` on `clk_74a`. It has 29.973 ns data delay, including 29.050 ns interconnect. The worst default-corner hold path carries the high file-offset word between those same clock domains. This is predominantly a transfer/physical-timing problem, rather than a deep datapath needing a faster algorithm.
2. `core_bridge_cmd.v` synchronizes `i_request_flag`, then captures raw `i_write_strobe` and a multibit command bundle. The reverse status bundle is updated in the bridge domain and consumed in the supervisor domain. A synchronized request alone does not demonstrate a safe bundled-data transfer; source stability, capture latency, return acknowledgement and reset behavior need an explicit contract.
3. `ce_7mp` is generated from `clk_sys`, whose PLL is driven by `clk_74a`. The clocks are related in the current model. Do not declare whole families asynchronous simply to remove these violations. The fitted report shows 2,623 consumers of the generated clock register output: investigate clock routing as well as transfer logic.
4. Removing 44 legacy multicycle lines yields -42.216 ns worst setup at the comparison's default corner. The path runs from u765 buffer RAM to `i_rpm_time`; RTL computes `TRACK_TIME / buff_data_in`. CPU scoped setup changes +1.798 to -7.130 ns, tape +4.081 to -4.847 ns, SAA1099 +13.163 to -4.693 ns. These are diagnostic results, not proof that every removed exception is invalid. Some enabled paths may legitimately have multiple cycles; broad hierarchy patterns can also include paths that do not.
5. Recovery fails in all four reported corners on `ce_7mp`. Detailed recovery endpoint reports are the next evidence required; the current detailed audit contains setup/hold paths, not recovery paths. Reset synchronization is a repair hypothesis until these endpoints are inspected.

## Ordered work packages

### 1. Focused evidence and protocol specification

Use the existing fitted database for detailed recovery/removal paths and per-domain transfer reports at each reported corner. No new fitter run is needed for this investigation. Inventory every supervisor/bridge request, command payload, completion/error/update response, reset and RAM crossing. Preserve the 48-bit file offset, byte order, block size, polling semantics and APF register behavior.

Deliverable: endpoint/path inventory and cycle-level protocol contract. Exit: each failing crossing has a named producer/consumer, stability window, capture event and reset owner; each recovery failure has an actual reset source and endpoint.

### 2. Replace raw bridge command/status transfers with acknowledged mailboxes

Use separate command and response/status transfers. A producer latches the complete payload, marks one request pending and holds it until the consumer acknowledges capture. Synchronize the request control in the receiving domain, wait the specified capture interval, capture the entire stable payload into local registers, then acknowledge. Synchronize acknowledgement before reusing the source storage. Never synchronize payload bits independently.

Include operation kind/write intent in the payload; the receiving bridge FSM must use only local registered controls and data. Preserve completion/error/update events until consumed. Distinguish command receipt from APF command acknowledgement and final completion; one must not substitute for another. Preserve the current idle update-poll service with an explicit status query/event mechanism rather than blindly treating its toggling request flag as a new command.

Define reset assertion/deassertion per domain and reset all handshake state, including request/write-strobe state. Reset during a transaction cancels it predictably; no stale completion can authorize a later operation. Keep guest clocks/enables and the supervisor frequency unchanged for this first repair to limit behavioral change. A dedicated supervisor clock is a later measured option if fabric-clock routing remains a blocker.

Only add transfer-specific timing exceptions after source hold/capture behavior is proven. Bound bundled-data propagation against the earliest allowed capture, constrain synchronizer endpoints appropriately, and retain ordinary timing on local logic. Blanket ce_7mp/clk_74a false paths are not an acceptance route.

Deliverable: small standalone transfer module plus adapter edits. Exit tests: randomized clock phase and stalls; exactly-once capture; back-to-back commands; 48-bit offsets; zero/short/final blocks; data/response coherence; error propagation; resets at every handshake stage; no ghost command after reset. RTL simulation checks protocol, not analog metastability; fitted timing and synchronizer review remain required.

### 3. Repair reset release and narrow timing exceptions

Address actual recovery endpoints with domain-local synchronized release where appropriate. Keep Spectrum model/reset semantics distinct from APF/supervisor reset. Do not hide recovery failures with a core-wide reset false path.

Build an exception ledger: source/destination registers, enabled update cadence, minimum separation in every turbo mode, setup/hold edge relationship, proof and test. Keep only justified, narrowly scoped multicycles. Review false paths and related 112/56 MHz transfers separately. Pipeline or sequence paths without a valid timing exemption.

For the u765 division, first determine whether state progression and source stability justify its existing delay. If they do not, evaluate an iterative divider or exact lookup for the 8-bit divisor. Preserve integer truncation, zero-divisor fallback and all supported disk sector values; pause the relevant FSM until the result is valid. Test against the original arithmetic for all 256 input bytes before choosing the implementation. Removing disk support is not an acceptable shortcut.

### 4. One corrected baseline build

After protocol simulations, reset review and exception classification pass, run fresh map -> clock gate -> fit -> all-corner STA -> focused fitted audits. Compare resource use, routing time and timing against the archived failed candidate. A seed-only rerun does not fix the missing transfer contract.

Exit: nonnegative required setup/hold/recovery/removal/pulse-width results at all required corners under reviewed constraints; active I/O delays classified; no unexplained unconstrained endpoints; existing ROM/PicoRV32/pause regressions pass. Then assemble a labeled diagnostic build and run actual Pocket baseline tests before calling M0 complete.

### 5. Small independent-shell spike

Add functionality incrementally: guest-held boot -> solid background and text -> bounded catalog page -> selected 80x104 cover -> controller navigation -> guest release/native boot. Use Tamzen UI atlases and Departure Mono wordmark. Keep artwork/framebuffer in the planned external memory path with bounded internal line/cache buffers. Streaming fonts/catalog pages avoids assuming every asset must reside in block RAM.

Fit the shell combined with the complete machine. Measure selection latency, artwork time, scanout underflow and guest isolation. Guest execution must remain held until explicit launch; the companion and APF services must remain responsive without guest ROM. The 20-title fixture is the first proof, not direct launch of real games.

Exit: combined fit/timing pass and actual Pocket displays a usable independent library/recovery screen. Only then integrate per-format direct launch and controller mappings.

## Useful work during hardware runs

- Implement a bounded firmware catalog-page decoder matching the existing binary contract. Test fixed memory use on the 10,000-title fixture, malformed offsets, truncation and visible fallback. Do not claim APF SD integration from a host decoder.
- Prepare one authorized snapshot and one TAP launch fixture with exact ROM/model/format expectations, operation sequence and cancellation rules.
- Specify renderer commands, clipping, glyph metrics, buffer ownership and selected-cover cache budget; prototype them with host golden images before committing to FPGA resources.
- Apply the packaged editable fonts locally in Figma and verify layouts. Shared styles are still pending font availability in the connector.
- Develop pack ingestion/provenance on the host compiler. Pocket Sync persistence and provider downloads remain later gates.

Implementation progress: focused recovery/transfer reports are archived; mailboxes, local reset release, IOCTL edge/error handling and the disk lookup are implemented and simulation tested. See [repair contract and remaining exception ledger](BRIDGE_MAILBOX_REPAIR.md). An isolated corrected candidate is in synthesis. The [bounded catalog reader](CATALOG_READER.md) is host tested and RV32I compilable; its runtime storage adapter and incremental mount remain open. Next priority is the candidate's endpoint/clock gate, fitted timing and remaining exception proofs. Do not start full renderer integration before those repairs are measured.

## Evidence links

- [Completed fit summary](../research/baseline-repair/pause-clock-repair/fit-evidence/ap_core.fit.summary)
- [Completed STA summary](../research/baseline-repair/pause-clock-repair/sta-evidence/ap_core.sta.summary)
- [Parsed four-corner results](../research/baseline-repair/pause-clock-repair/timing-corner-results.json)
- [Strict comparison and endpoints](../research/baseline-repair/pause-clock-repair/strict-timing-comparison.json)
- [Detailed fitted coverage](../research/baseline-repair/pause-clock-repair/timing-audit/coverage.rpt)
