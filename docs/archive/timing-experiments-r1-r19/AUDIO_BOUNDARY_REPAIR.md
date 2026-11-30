# Audio control and reset repair candidate

16 October 2026. Source candidate, not mapped/fitted or device-qualified.
The immutable A2 physical baseline and its failures remain preserved.

## Changes

`audio_control_cdc.sv` transfers the complete seven-bit sign/attenuation/mix
setting through the existing acknowledged mailbox. The producer is `clk_pico`;
only destination-owned controls feed the audio filter. One transfer may be
outstanding. Intermediate settings can coalesce; the latest stable setting is
resent after acknowledgement. This is a settings channel, not an event queue.
Initial settings are transmitted even if zero. Loss of lock or host reset resets
both mailbox ends, discards the previous epoch and forces an initial resend.

The core now connects the mixer's reset explicitly to host `reset_n`, rather
than leaving the input unconnected. It is independent of guest warm reset and
does not reset companion APF ownership. The existing audio PLL receives that
host reset, and its existing lock output holds the local audio domains reset
while unlocked. Local release uses three clock edges. This guarantees neither
PLL reacquisition nor automatic recovery from a persistent PLL fault; a host
reset can explicitly restart the PLL. Generated PLL sources are unchanged.

The FIFO receives asynchronous clear and local read/write release guards. Its
wrapper clears published sample/read state on reset. The sample change detector
uses local release too, ensuring a stationary nonzero first sample is retried
after reset instead of being dropped during the write release guard. The FIFO and producer sample data/valid/ready on the same source edge. The
producer records the last accepted sample, so full-FIFO backpressure coalesces
intermediate values and retries the latest stable sample. This replaces the
previous registered-write-enable/sample misalignment. The vendor model also
exposed overlapping reads in the old reader: four queued samples skipped entries.
The repaired reader allows one standard-latency read at a time, then publishes
its result before requesting another.
The I2S shifter, channel counter, DAC and LRCK now reset deterministically even
with its clock stopped. Audio samples are gated to zero until an initial coherent
control word is published. Existing FIFO capacity, sample rate, filter arithmetic
and PLL frequencies are unchanged; the explicit full-FIFO policy is now latest-value coalescing. It is not a
lossless PCM event stream; spectral fidelity and device audio remain unqualified.

## Evidence

Run `python3 tools/test_audio_boundary.py` with a fresh `--build` directory.
Latest evidence: `research/companion/diagnostic-target/audio-boundary-results.json`;
raw logs: `build/audio-boundary-proof-a2`. Source, top-level/QIP bindings, tools,
staged fixtures, binaries and runner hashes are recorded.

- Actual mailbox/reset/control logic passes all128 control words, rapid changes
  with stopped destination clock, latest-value coalescing, reset with both clocks
  stopped and reset while a transfer is in flight. One interrupted transfer is
  intentionally discarded by joint reset; submissions need not equal deliveries
  across resets.
- A payload-bit corruption mutant fails the coherent-word observer.
- Actual mixer, filter arithmetic, FIFO wrapper and I2S source pass composed
  startup/control tests, adjacent one-cycle sample ordering, stopped-clock lock
  loss, stationary-sample restart and explicit host reset.
- Removing lock loss from the local reset predicate fails the reset observer.

The unit simulation uses Icarus. The integrated simulation uses Verilator with
ideal PLL/lock clocks and a simplified unbounded FIFO model. The model is not a
Cyclone V vendor FIFO/PLL proof; Verilator's two-state run does not establish
four-state initialization of all filter numerical history. Initial Icarus
composition failed on existing forward declarations in the filter sources;
Verilator's first build failed because GNU Make rejects workspace paths with
spaces. Both logs/fixtures remain in `build/audio-boundary-test`; successful
runs stage exact copies in a fresh path without spaces. No filter or generated
PLL source was changed to accommodate the simulator.

## Remaining gates

1. Review/reset-test the actual vendor FIFO clear and release behavior, bounded
   queue/rate handling, filter-history restart, and sample/serializer cadence.
2. Derive scoped physical contracts for the settings mailbox and reset chains.
   No new exception has been added. Do not mask raw status-to-filter paths: the
   repaired destination control register must be observed in the actual netlist.
3. Export a fresh isolated candidate that deliberately includes all changed
   audio sources and the new QIP dependency. The existing frozen full-core
   exporter must not silently mix old audio sources with the new top-level ports.
   Reconcile source/manifest, clock/reset ownership and resource differences
   before any new map/fit.
4. Check all four physical setup/hold/recovery/removal corners, RAM packing,
   PLL realization, control coherent capture bounds, and active audio output I/O
   budgets. Source simulation is not evidence that the −22.608ns setup or
   −0.892ns hold failures are physically closed.
5. Continue the separate CPU/FDC and broader CDC/I/O repairs in
   `docs/NATIVE_FULLCORE_TIMING_FIX_PLAN.md`. Pico remains14MHz. No build,
   assembly, card update or deployment was performed for this candidate.

## Vendor-model continuation

`tools/test_audio_vendor_fifo.py --library <installed altera_mf.v> --build <fresh>`
passes the actual Intel dcfifo behavioral model from Quartus Lite25.1std.
The direct wrapper test checks16 isolated samples, four resident entries,
stopped-clock queued reset and a new epoch. The actual mixer source test uses
the real vendor FIFO, ideal PLL and pass-through filter model; burst overload
produced105 blocked source attempts while accepted samples retained order and
the latest stationary sample eventually arrived. Restoring overlapping reads
or advancing the source snapshot while full fails the corresponding observer.

Vendor read/write asynchronous-clear synchronization is explicitly ON.
Evidence `audio-vendor-fifo-results.json` and raw `build/audio-vendor-fifo-proof`
record library/source/fixture/tool logs. The original failing wrapper and fixture
are retained in `build/audio-vendor-fifo-review`. The full real-filter composition
regression also passes after this change (`build/audio-boundary-proof-a5`).
These are complementary simulations, not one full vendor PLL/filter/I2S timing
proof. See `docs/NATIVE_AUDIO_CDC_CONTRACT.md` for the unadopted timing proposal.

A fresh strict map-only audio-r2 candidate is exported over A2 with224 inputs:
five changed existing inputs and one new source. APF/firmware/CPU/FDC/generated
PLL sources/SDC match A2. The original A2 and its reports are unchanged.
No fit, assembly or deployment is queued.

The first audio-r1 map stopped at top-level elaboration after86s because the
new reset binding lacked a comma. This escaped module-only tests. The original
root, archive and compiler log remain preserved. The corrected top-level binding
now has its own extracted-instance syntax test, and the exporter requires that
the complete audio instance exactly match that tested checkout instance. Fresh
audio-r2 map runs independently; the failed root is not repaired in place.
