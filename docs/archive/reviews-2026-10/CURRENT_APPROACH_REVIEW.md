# Current approach review — 13 October 2026

Scope: installed `analogue-pocket-dev` skill, current diagnostic V6 export, actual RTL and recorded map/native evidence. This is a review, not a new build or hardware validation. Production guest/APF sources and frozen candidates remain unchanged.

The isolated diagnostic is a useful first hardware milestone. The main change to the plan should be to finish its physical contracts and obtain one meaningful fitted baseline, rather than keep expanding simulated functionality or arithmetic variants. Full Spectrum CPU/FDC closure is a separate milestone.

## Findings, in priority order

### 1. Startup and PLL fault behavior need an explicit hardware policy

Source-verified: `companion_diagnostic_core_body.svh:4–20` ties PLL reset low, releases the bridge after only 16 nominal 74.25MHz edges (about 0.22 microseconds), waits for sampled initial lock, and latches later lock loss. Waiting for lock does not establish a minimum reset duration. The pixel reset stays released after lock loss, and the forwarded pixel clocks/video remain connected (`:101`). The sticky stop policy preserves transport ownership, but does not establish safe clock phase or video output after relock.

Vendor documentation adds two requirements not covered by ideal-clock tests: Cyclone V handbook §7.3.6 recommends a startup reset strategy accounting for staggered fabric release and cites the 175–437 microsecond initialization interval; §4.2.7.1 requires PLL reset after lock loss to guarantee phase relationships. These are documented hardware concerns, not an observed Pocket failure. Do not infer the Pocket configuration timing origin from a local counter or treat APF's 100ms host wait as proof of internal initialization safety.

Before fit: define a conservative cold-start hold from an available reliable clock, qualify its initialization, and specify terminal fault behavior. A full core reload can be the supported recovery route for the first diagnostic. Any automatic PLL recovery must separately preserve or abandon occupied transport safely; resetting a PLL is not permission to reset an outstanding command. Review output behavior while a clock stops, not only after a sampled lock flag falls.

Skill evidence: KB-156 (docs-verified, medium confidence) and the underlying handbook sections; KB-149 (docs-verified, medium confidence) identifies an additional phase erratum whose applicability to this exact die is unresolved. Do not assert that every Pocket is affected.

### 2. The current SDC is an analysis baseline, not a physical build contract

Confirmed: V6 `diagnostic/analysis_constraints.sdc` defines primary/generated clocks but no bundled-data bounds, synchronizer exceptions, reset treatment or external I/O delays. `cdc_mailbox.sv:1–5` explicitly requires bounded data paths. Recorded default-corner setup −14.887ns on an acknowledgment first stage and hold −30.470ns on the display bundle are therefore unresolved classifications, not evidence that their functional mailbox protocol is broken or that they may simply be ignored.

Inventory every instantiated crossing. Apply narrowly checked treatment to asynchronous first-stage control captures; retain ordinary timing between synchronizer stages. Derive maximum/minimum bundle bounds from the earliest destination capture and source hold-until-ack protocol, with physical margin. Bind the inventory to mapped nodes and source hashes. Verify reset-release endpoints and actual RAM clock pins. A forced-synchronizer attribute does not constrain a bundle or prove metastability reliability.

Classify all four input and 214 output delay gaps for this standalone target. Separate active APF SPI/PAD/video/audio, forwarded DDIO clocks, and mapped static/high-impedance pins. Reuse source classification methods, not full-guest SDRAM constraints. Do not declare all PLL clocks asynchronous merely because their frequencies differ; use the actual clock topology and transfer contract, including uncertainty/phase limitations.

### 3. The payload timing proposal is plausible, but only selected unplaced evidence

V6 strict length→result setup still fails at −1.471ns. The exact nine-length-register to twelve-result-register 2-setup/1-hold proposal gives selected setup +1.994ns in default Slow85 unplaced analysis. It has a credible source argument: accepted start writes length, a later owned edge starts settling, and the following edge captures the result. The assignment-enable observer is stronger than observing value changes.

Keep this exception limited to that result group. Length→RAM-write and bitmap→result are genuinely one-edge consumers. Audit accepted-start/reset/settling branch priorities and all result assignment sites, then revalidate scopes and effective relationships against the fitted netlist in all four corners. The 1,283 scenarios and source argument are not exhaustive formal proof. Positive proposal slack is not strict closure or whole-core acceptance.

Stop further arithmetic-only count experiments unless fitted evidence identifies a remaining ordinary bottleneck. Preserve V4/V5/V6 as useful comparisons.

### 4. APF success is protocol completion; external lifetime behavior remains a test boundary

`companion_diagnostic_core_body.svh:57–66` explicitly assumes no writes after the ticket-bound terminal reply. Official target-read result zero means all requested bytes read successfully, so using the terminal result is well motivated; it does not independently observe host idle or protect against a faulty late write into a newly reused buffer.

For standalone bring-up, document the conforming-host assumption and test real deferred-slot boot, reload/008A metadata updates, short/error results, cancellation followed by late completion, Reset Enter/Exit, and repeat commands. Test bridge reads at the minimum legal spacing through the actual APF return path; do not invent a one-cycle SPI requirement from an abstract BRIDGE strobe fixture. Integrated native legacy arbitration remains deferred, since this target deliberately has no legacy producer.

Packaging assumptions checked against official snapshots are sound: an empty `platform_ids` array denotes a standalone core; `/Assets/_none/<core identity>/` is documented; `parameters:11` selects user reload, core-specific file and read-only; `deferload` publishes ID/size without initial payload loading. Missing optional catalog and reload are still hardware test cases, not schema failures.

### 5. Input responsiveness and firmware budgets are not yet qualified

The finite native V6 replay observes a maximum loop interval of 90,875 supervisor cycles, about 12.98ms only at an actual 7MHz. It does not bound maximum-length copy/CRC, long titles, all parser transitions or large-catalog total mount time. One read-budget unit can include substantial synchronous work.

The pad CDC coalesces states (`companion_diagnostic_pad.sv:9–17`), while C derives button edges from sampled levels. A press and release entirely between observations can disappear. This is a limitation of the chosen input policy, not a coherent-word CDC failure. Measure worst-case service intervals first; use sticky edge events or a bounded event mechanism if the required tap duration cannot be met. Define responsiveness separately from raster frame correctness. Large catalogs may also need progress and cancel tests over long CRC scans.

### 6. Memory inference and export complexity are optimization opportunities

Confirmed map evidence: the 3,072-byte font has a generated MIF but no RAM Summary row. The renderer resets and conditionally masks `glyph_row` in the ROM-read process (`companion_catalog_display.sv:89–104`), which is a plausible inference obstacle, not a proven compiler root cause. A separate unreset synchronous ROM read plus a delayed valid mask is a candidate; preserve exact pixel/sync latency and reset behavior, then verify an actual block-memory row and fitted cost. Do not force MLAB without checking its supported mode (KB-143/144/145, docs-verified).

The wide display mailbox and destination publication registers warrant a fitted area/routing review. A small tile/title RAM with frame-boundary bank ownership may reduce registers later, but would introduce another ownership protocol. Avoid rewriting it before a baseline establishes whether area is actually limiting.

V6 fixes live only in generated exports. That separation preserves references, but means the generic source tree is not the measured candidate. Before release, make one named, reproducible diagnostic source/configuration pipeline and prove regeneration gives the reviewed bytes. Fix the repeated known `LAST_QUARTUS_VERSION` guard failure through a verified tool/API or narrowly expected metadata policy; retain strict guards for all other changes.

## Shorter execution plan

1. Freeze diagnostic scope: catalog mount/page/title display, cancel/retry/reload, safe pins and silent audio. Keep guest integration out of this milestone.
2. Resolve startup/fault policy; produce exact CDC/reset/RAM-clock/I/O/DDIO contracts and guarded constraints. Review the length exception separately.
3. Run targeted controller/reset/crossing and worst-case firmware-cost checks. Use one full native replay for the final frozen candidate, rather than repeating it for every unrelated report-script change.
4. Launch one isolated diagnostic fit after reviewing those inputs and reporting an estimate. The measured full-core 1h38m06 reference is not a measured diagnostic fit duration. Review all four physical corners, effective exceptions, packing, synchronizer placement and electrical safety before assembly.
5. Package a fresh hash-bound `.rbf_r`, ROM/font/build identity and a tiny catalog plus explicit negative fixtures. Then test actual SD/APF boot, screen/pad, reload/cancel/reset and long-run stability on Pocket. Card copy and hardware results remain pending.
6. Return to full Spectrum integration using its own CPU/FDC/RAM/legacy budgets. A passing standalone diagnostic does not close those paths, but those unrelated paths need not block the standalone milestone.

## Evidence and freshness limits

Read installed skill, public/local KB indexes, official APF boot/bus/JSON/target-command snapshots, Cyclone V handbook/datasheet snapshots, actual source/export and V6 map/capture evidence. Machine evidence: `map-review-v6.json`, `payload-count-comparison-v4-v6.json`, `payload-capture-age-results.json`, `payload-capture-age-proposal-results.json` under `research/companion/diagnostic-target`.

Skill report-only docs/repository drift checks were attempted. Network access returned HTTP000/unreachable, so freshness could not be established. The script labels the docs “GONE”; that output does not establish deletion. No snapshots, knowledge claims, RTL, SDC, frozen inputs, jobs or deployment were changed by this review.
