# Native/audio mailbox contract proposal

16 October 2026. Protocol evidence and scope inventory only. No SDC adopted.

## Protocol bounds

The unchanged `cdc_mailbox.sv` launches held data and its request toggle on one
source edge. The destination has three request synchronizer stages followed by
settle counts0,1,2. Capture occurs on the sixth destination edge after launch:
with an arbitrarily close first edge, the minimum age approaches five destination
periods. Consumption is no earlier than the next destination edge. Returned
acknowledgement passes three source stages; the earliest subsequent source
assignment is at least one destination plus three source periods after capture.
The consumer may extend either bound through backpressure. Joint reset discards
this mailbox epoch; it does not establish that external APF writes can be aborted.

A fresh derivative of the existing age observer exercised the unchanged mailbox
at ideal periods approximating14MHz→12.288MHz,14MHz→74.25MHz and74.25MHz→14MHz.
301 coherent transfers passed, including random backpressure,16 reset-cancellation
points and a stopped destination. Minimum observed capture age was5.006451
receiver periods.297 source-reuse observations passed the held-through-ack lower
bound; minimum extra margin above that bound was0.171ns. Early-capture and early
source-reuse mutants fail their respective observers. This is finite protocol
simulation, not metastability, exhaustive phase or physical skew qualification.

Evidence `audio-native-mailbox-a2-age-test-results.json`, `-age-negative-results.json`
and `-reuse-negative-results.json` is under `research/companion/diagnostic-target`;
raw scripts/fixtures/logs are in `build/audio-native-mailbox-contract-tools` and
`build/audio-native-mailbox-a2-*`. The first attempt changed the simulation time
unit to1ps and rounded the observer's post-NBA0.001 delay to zero, producing a
false early-reuse report. Original script/fixtures/logs are preserved. The
corrected fixture retains1ns/1ps and uses real half-periods; no mailbox RTL change.

## Exact physical scopes

`native-fullcore-mailbox-contract-inventory.json` classifies all nine A2 fitted
mailboxes: eight asynchronous and one synchronous APF command mailbox. Each
held/captured canonical bit set matches; physical replicas are retained and
recorded individually, accepting only exact `~DUPLICATE` suffixes with optional
numeric indices. A2's synchronous bridge-to-bridge command mailbox keeps ordinary
timing on its data and control stages. There are no CPU-wide or clock-group cuts.

The new audio settings mailbox will add an asynchronous group, but its realized
bits, replicas and clock owners must be discovered in the audio-r1 map. Some
sign/volume bits are constants in the top-level binding and may be optimized;
seven RTL bits must not be confused with seven mapped physical registers.
Reject unexpected/missing scopes rather than widening wildcard patterns.

## Proposed constrained comparison

For each proven asynchronous mailbox, compare an instance-specific maximum of
four actual destination periods, leaving one protocol period before the earliest
capture. Use fastest realized clocks, not just requested IP frequencies. The
installed Quartus Lite25.1 `set_max_delay` is clock-aware and retains clock
latencies; it has no `-datapath_only` option. This value must not be described as
a pure data-route limit. Inspect the resulting arrival/required paths and ensure
clock skew, uncertainty and endpoint setup do not consume the protocol reserve.
Reduce the chosen bound if that comparison cannot prove the reserve. Do not
change the production constraints merely to make reported slack positive.

Exclude only request/acknowledge toggle arrivals at their exact first
synchronizer stages. Keep stage-to-stage and destination-consumer timing ordinary.
For held-data hold classification, the protocol prevents a source overwrite
through the capture/consume/returned-ack interval; ordinary arbitrary-clock
same-edge hold relationships do not describe that event sequence. Compare a
scoped hold-only exclusion only after the lower-bound proof and physical
setup/capture/overwrite analysis pass. Report excluded hold as a protocol check,
not measured positive physical hold slack. Do not false-path payload setup.

Every proposal must enumerate source/destination clocks, canonical and physical
bit counts, control-first-stage endpoints, source hashes, effective commands and
all-four-corner margins. The new FIFO clear synchronizers may introduce vendor
HDL-embedded constraints; inspect their actual scope, rather than retaining the
old assumption that only two vendor exceptions exist.

For reset, isolate intentional raw-reset asynchronous clear arrivals at exact
local release chains only after verifying their structure. Downstream released
resets, chain data paths and unrelated functional clear pins remain checked.
The audio FIFO now explicitly enables vendor read/write clear synchronization;
its installed behavioral model passes reset and backpressure tests, but fitted
structure and recovery/removal timing still need review.

## Audio-r2 mapped comparison results

The source-bound, in-memory comparison completed all four corners on16 October.
All224 input hashes and all archived report hashes verified. The clock-aware
maximum is325.436ns, four reported destination periods of81.359ns. This is not a
pure routing allowance and does not assert that the rounded TimeQuest period is
the exact physical PLL frequency.

| Check (minimum over four corners) | Result |
|---|---:|
| Audio incoming setup, after narrow mailbox treatment | +10.008ns |
| Audio same-clock setup | +45.484ns |
| Audio same-clock hold | +0.049ns |
| Settings bundled-data setup under clock-aware maximum | +319.108ns |
| Direct raw status[3:2]→filter paths | none reported |
| Ordinary sample-buffer→FIFO RAM hold | −0.134ns |
| Vendor FIFO read-clear synchronizer recovery | −3.571ns |
| Vendor FIFO write-clear synchronizer removal | −2.767ns |

The hold-only bundled-data exclusion is deliberate protocol treatment, not a
reported positive physical hold margin. The18 exact audio release-chain clear
pins were excluded only in the second comparison; downstream reset consumers,
chain data paths and vendor FIFO clear synchronizers remain timed. The surviving
reset endpoints are the vendor-generated `rdaclr`/`wraclr` dffpipe registers, not
a justification for excluding functional FIFO resets indiscriminately. Their
vendor implementation/reset protocol and physical endpoints need separate
classification. Leave the small ordinary input-to-RAM hold failure intact for
physical fitting review; do not add RTL delay based on an unplaced estimate.

The initial hierarchical reset pin query matched zero pins and stopped after the
mailbox-only reports. Its script/log/archive is preserved:
`11343edd11e9ff8b34a1170b3cc606fe8337126f53c1236f0320a4c422dfec75`.
The recovery uses individual fully qualified pin queries with exactly the same18
expected names and exception command; no scope expansion. It completed180.4s.
Archive `d90407a296afa0ff590e45556caa2ad5b428396cc653f9e96286cb4826e1b3b8`,
raw `build/native-audio-r2-contract-a2-retrieved`, evidence
`native-audio-r2-contract-review.json`. The first mailbox-only results are also
retained in `native-audio-r2-mailbox-comparison.json`.

Effective commands in the second comparison: six false-path commands (two
inherited vendor pointer scopes, two exact settings first-stage scopes, one
payload hold-only scope and one18-pin clear scope), one clock-aware maximum,
zero minimum/multicycle/clock-group commands. No source SDC was changed. Global
ordinary/other-mailbox/reset/I/O failures remain; no fit, assembly or deployment
was launched.

Clock/startup review also verifies all19,078 common A2 registers retain their
clock owners, all926 actual RAM clock pins in29 groups match A2 exactly, all
seven destination control registers belong to audio MCLK, and all87 mapped PAD
startup atoms are known-low/don't-care-disabled. Two unresolved clock graph
nodes are the pre-existing internal PLL capture nodes. Both inherited vendor
pointer exceptions have audio-only source/target scopes(7→3 and3→3). These mapped
checks do not qualify physical packing, reset MTBF or external I/O timing.

## Vendor clear synchronizers classified

The installed Intel model selects its LOWLATENCY branch for this exact CycloneV
FIFO configuration. Its read and write clear paths each assert asynchronously
and release after two local clock edges. The actual model passes64 reset phases
with stopped read/write/both clocks and2087 edge observations. A mutant releasing
the read clear on its first edge fails. Test runner:
`tools/test_audio_vendor_reset.py`; evidence `audio-vendor-reset-results.json`;
raw `build/audio-vendor-reset-proof-a3`. Library SHA256 matches the installed VM
copy. An initial UTF-8 decode failure occurred before simulation; the preserved
runner was corrected to byte-preserving Latin-1 for the local mutant only.

The map contains exactly two `rdaclr` and two `wraclr` registers in the expected
audio-MCLK and56MHz domains. The third read-only comparison adds only these four
exact asynchronous clear pins to the earlier18 local release clear pins. It
checks both actual stage pairs (`dffe10a[0]`→`dffe11a[0]`) normally and retains
all functional downstream recovery/removal paths.

| Check, minimum across four unplaced corners | Result |
|---|---:|
| Audio recovery after exact intentional-clear classification | +15.647ns |
| Audio removal | +0.687ns |
| Vendor clear stage-to-stage setup / hold | +17.095ns / +0.049ns |
| Vendor clear downstream recovery / removal | +16.097ns / +0.807ns |
| Ordinary sample-buffer→FIFO RAM hold (still retained) | −0.134ns |

The comparison completed188.63s; all224 input and report hashes verified.
Archive SHA256 `8067c99a812a54227dcb40409d63c580fd9910cb76dc9bc57bd4e3ec15ab2227`,
raw `build/native-audio-r2-contract-a3-retrieved`, review
`native-audio-r2-vendor-clear-review.json`. Effective commands: seven false-path
commands (previous six plus the exact four vendor clear pins), one clock-aware
maximum, zero minimum/multicycle/clock-group commands. No functional FIFO reset,
chain D path or downstream reset endpoint is excluded.

This establishes an implementation-backed reset classification and mapped
comparison, not physical timing closure/MTBF. The small ordinary hold failure
needs fitted routing review; CPU/FDC and other mailbox/reset/I/O gates remain.
No source SDC change or fit was performed.

Terminology correction for broader inventories: different clock names do not
alone establish physical asynchrony. Main112/56/14MHz and `clk_74a` share a clock
ancestry; audio originates from separate `clk_74b`. The proposed mailbox
first-stage treatment depends on each explicit synchronizer/handshake contract,
not on declaring whole clock groups asynchronous. Same-clock internal APF
mailboxes retain ordinary timing.

## Joint-r2 fitted audio comparison — 17 October

The exact source-bound audio comparison now passes on the routed joint-r2
database at all four corners. The seven held/captured settings bits, six local
three-stage release chains and four Intel clear-synchronizer registers match
the prior tested implementation. No production SDC file changed. The in-memory
comparison adds only the two first-stage arrivals, bundled-data maximum and
hold-only protocol treatment, and the exact18+4 intentional-clear pins.

The chosen clock-aware maximum is325.432ns, four destination periods reduced
by1ps per period for report rounding. The fitted PLL atom reports12.288MHz;
the slightly shorter TimeQuest period is used conservatively. All28 payload
paths (seven bits × four corners) report that exact relationship. Longest
physical data delay is29.957ns and minimum clock-aware bundle setup slack is
299.551ns; the earlier five-period minimum capture age remains separate from
this maximum. TimeQuest's legal-time-range warnings retain the stated
relationship and are preserved in the log; they are not interpreted as a pure
routing bound or as proof of analog behavior.

Minimum margins across four fitted corners:

| Check | Margin(ns) |
|---|---:|
| Incoming audio setup | +8.687 |
| Ordinary audio hold | +0.160 |
| Audio recovery/removal after exact clear classification | +15.811/+0.234 |
| Vendor synchronizer stage setup/hold | +16.513/+0.231 |
| Vendor downstream recovery/removal | +15.819/+0.234 |

Bundled-data hold is a protocol exclusion and has no reported positive physical
hold slack. The strict unmodified baseline remains archived. The comparison
verified all224 frozen inputs and72 report hashes; archive
d93a60fca9825c5e93606ae1eb08d95d89ce83cce82f7cf453560cb853591deb,
raw `build/native-joint-r2-audio-contract-retrieved`, machine review
`native-joint-r2-audio-physical-contract-review.json`. Whole-core constraints,
other mailboxes, CPU/FDC, electrical I/O, occupied reset and device/MTBF
qualification remain open. This is no whole-core timing-closure or deployment
claim. A separate ordinary-constraint audit explicitly covers all32 FIFO RAM
data input endpoints and37 producer representatives (32 bits plus five fitter
duplicates). Its first32-source assumption stopped before any Tcl ran and is
preserved; canonical bit completeness and exact duplicate names are now checked.

The ordinary FIFO supplement completed85.53s with minimum setup+15.128ns and
hold+0.237ns across four corners. All37 physical producers and32 RAM data
endpoints match the derived scope. Only the two inherited vendor exceptions
were active; no new FIFO exception was used. Evidence
`native-joint-r2-audio-fifo-physical-review.json`, archive
`b3b5a10cd4ec1bfeb08be2f7ee08668a1339ff097209c599a2d8a2cf12123e55`.
