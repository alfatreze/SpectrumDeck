# Companion / Spectrum integration review

Reviewed 16 October 2026 after the V13 diagnostic Pocket smoke tests. This is
preparation for integration; the installed diagnostic remains unchanged.

## Findings

1. **The legacy loader owns more than an APF command.** In
   `src/fpga/core/core_top.sv`, IOCTL states 1–4 request/await a block, states
   5–9 consume its bytes and advance the file offset, and state 10 waits for
   firmware acknowledgement. A 1025-byte read performs two commands with a
   consumption interval between them. `target_dataslot_done_s`, a deasserted
   `bridge_wstrb`, or `ioctl_download` alone cannot establish a free lifetime.
   Filename lookup states 11–15 also belong to the owner. Idle `bridge_req`
   toggles are status polling, not new command offers.
2. **The payload address overlaps intentionally today.** The legacy producer
   requests up to 1024 bytes at `0x60000000`. The diagnostic companion uses
   that configured address for reads of at most 256 bytes. Moving a catalog
   slot or changing a command mux does not isolate the two consumers. Preserve
   the legacy BRAM until its last guest byte and completion acknowledgement;
   every real producer must participate in the same admission policy.
3. **The existing broker is preparation, not installed arbitration.**
   `companion_command_broker.sv` explicitly requires external `legacy_busy` to
   cover the whole lifetime. `companion_transport_control.sv` assumes legacy
   offers enter through its broker and that host-finished means no late writes
   for the accepted epoch. The production loader still connects directly to
   its APF interface. A passing modeled legacy offer in the diagnostic chain
   does not prove this path is integrated.
4. **Boot and input policy still need a real guest adapter.** Current guest
   reset release follows APF reset; the specification requires an independent
   guest hold until explicit launch succeeds. Current diagnostic A reloads
   the catalog; it is not Play. Up/Down covers five rows on page zero. Synthetic
   `Games/N.tap` paths have no bundled media and must never be treated as
   launchable releases. Do not wire the current A handler directly to IOCTL.
5. **Diagnostic timing is not guest timing.** The V13 measured build contains
   the diagnostic and SignalTap, not the full Spectrum hardware. Its reported
   positive timed paths do not close the prior full-core CPU handoffs, FDC RAM
   response/seek, RAM write hold, active I/O or CDC contracts. The historical
   full-core references and their failures remain the starting evidence.

## New executable evidence

Run `python3 tools/test_companion_legacy_exclusion.py`.

The test extracts the actual unchanged production IOCTL always block using the
existing extractor and drives a 1024+1-byte transfer. A pending companion offer
is excluded during nine stalled consumption cycles, the inter-block interval,
and eleven cycles awaiting firmware completion acknowledgement. It is admitted
only after the loader returns idle: 5149 blocked cycles in this finite test.
Replacing the test's conservative lifetime signal with command-strobe-only
busy produces the expected premature-admission failure.

The candidate test wiring includes pending request, nonzero IOCTL state,
download and completion. It is deliberately conservative; it is not yet a
production busy signal. This test does not route actual legacy commands through
the broker, emulate APF contention, measure host no-late-write behavior, or
qualify physical timing. Receipt/completion, BRAM contents and RAM readiness are
fixture inputs. Evidence and hashes:
`research/companion/diagnostic-target/legacy-exclusion-review.json`.

### Follow-on: real legacy command path composed

`python3 tools/test_companion_legacy_chain.py` now connects the unchanged,
extracted production IOCTL block and its actual template dual-port payload RAM
through `companion_legacy_command_adapter.sv`, the broker/tagged mailbox,
diagnostic-exported actual APF command FSM and result/release/drain path.
Production `core_top.sv` remains unmodified.

Seven commands pass: six legacy and one companion. The independent byte
scoreboard checks 1037 legacy bytes (1024+1, a queued seven-byte read, and a
five-byte ROM read) and all 64 companion private-buffer bytes. Tests include
48-bit offset carry, a final partial word, 60 stalled consumer cycles, delayed
host-finished, completion held awaiting firmware ACK, legacy queuing behind a
companion command without status leakage, host error 3, a zero-size no-command
case, GETFILE response-pointer preservation and ROM READ (`0180`). Descriptors
match at actual APF acceptance. Early lifetime release intentionally fails.

The new adapter holds a command until its own grant and actual acceptance,
returns only ticket-zero legacy results, and drains each APF command without
dropping the externally supplied whole-loader exclusion. A new request may
queue while a companion is owned. Poll toggles are not command offers.
Completion is pushed to the loader; early host busy-ACK timing and the
independent dataslot update stream are not reproduced by this adapter. It is
not a general replacement for the original APF status interface. The actual
loader's `ack || done` and then `done` branches are tested.

The reverse-contention fixture initially compared a registered grant against a
legacy request arriving after that grant's decision edge. Its failure, fixture
and runner are preserved. The corrected observer compares the lifetime at the
decision edge; no adapter/transport repair was needed.

Host transactions remain emulated; host-finished is an explicit current-epoch
no-late-write assumption. RAM readiness is tied high; IOCTL stalls are driven
separately. The filename response pointer/write is checked, not full filename
parsing. Six operation bits are transported, but write/open-file operations are
not exercised. Legacy short transfers still lack a verified byte-count path.
Other native initiators, status updates, occupied reset, firmware/guest
execution and physical integration remain gates. Evidence:
`research/companion/diagnostic-target/legacy-chain-results.json`.

## Next implementation order

### Status/update follow-on completed

`companion_slot_update_router.sv` filters only the explicitly configured catalog
slot after an already coherent supervisor-domain APF update crossing. Disabled
routing passes every native update through. It has no clock, queue, MMIO or
production slot allocation; target ACK/done/error flags are not inputs.

`python3 tools/test_companion_slot_updates.py` passes eight real `008A` messages
through the unchanged APF host decoder, actual status CDC and extracted native
pending latch. Catalog changes do not enter the native handler or replace an
unread disk update. Native disk/VHD/ROM/unknown slots retain full ID and 32-bit
size, including zero and high-bit values. Updates arrive during target busy ACK
and completion error 3 without becoming command completions. Idle request-flag
poll toggles issue no commands. Disabling the filter fails the catalog leakage
observer. This is a separate actual-APF status proof, not yet one combined
broker/firmware/metadata-remount test. Evidence: `slot-updates-results.json`.

The original native latch **overwrites an unread native event with the next
native event**; the test characterizes that behavior rather than labeling it
lossless. Source snapshots may also coalesce under load. Firmware reads the ID
and size in separate accesses, so software observation needs its own stable
snapshot/claim contract before concurrent update bursts can be qualified.
Catalog filtering alone does not solve these issues.

`python3 tools/review_companion_native_producers.py` inventories 20 active
command-strobe/operation assignments, all in the current IOCTL FSM. Startup ROM,
deferload update handling, and disk/VHD sector service share that producer.
The native firmware's update handler performs filename lookup for every slot
except VHD slot 3 and falls through to media download for unknown slots. This
is the concrete reason to keep catalog updates out of it. The open-file branch
is currently commented out. Evidence: `native-producer-review.json`.

Native startup and transfer helpers spin until IOCTL completion. Calling the
companion loop from the existing main loop would therefore starve navigation,
cancellation and transport service while those helpers run. A faster CPU does
not bound a wait for an external host. The next firmware prerequisite is a
cooperative native IOCTL service with bounded steps and explicit request /
completion acknowledgement, followed by the guest hold/native-boot adapter.

That service is now prepared and host-tested in
[NATIVE_IOCTL_SERVICE.md](NATIVE_IOCTL_SERVICE.md): at most eight callbacks per
step, retry without duplicate issue, real completion/ACK drain on cancel and
timeout, and no production base allocation. Its idle/reservation/MMIO binding
and linked Pico/legacy/APF scheduler composition remain the next prerequisite.

1. Extend the isolated composition to remaining native producers and the
   status/update service. Preserve status polls, six operation bits, 48-bit
   offsets, filename response buffer, 1024-byte legacy transfers, byte order,
   IOCTL backpressure and firmware completion ACK. Reserve the legacy lifetime
   before its first command; retain it across blocks and response consumption.
   Test simultaneous offers, pending requests, errors, short blocks and stalls
   against an independent byte scoreboard. A companion cancel must not cancel
   a legacy owner. Keep occupied reset and host-finished epoch requirements
   explicit; no local timeout may invent drain.
2. Add a separate guest launch/hold and input ownership adapter. Start with
   deliberate native Spectrum boot with existing ROM/media services; prove
   missing catalog/ROM and APF Reset Exit cannot deadlock the supervisor or
   release a partially loaded guest. Keep the one-supervisor architecture.
3. Bind validated selected-release metadata and real authorized media to the
   adapter. Start one supported launch format with explicit model/ROM checks;
   retain visible failure and reset-held cancellation. Catalog parsing is not
   media validation or launch permission.
4. Freeze a named combined candidate only after those proofs. Reconcile actual
   source/firmware allocations, clocks, memory packing, guest timing endpoints,
   video handoff, reset and active I/O contracts. Report a measured-reference
   runtime estimate before any new fit. Do not assemble/deploy an integration
   build merely because diagnostic smoke tests or a fitter exit pass.

No new fit, assembly, SD modification, timer or hardware button action is
required for this review and admission proof.

## Linked integration and measurement candidate — 16 October

The reservation/native MMIO binding and bounded native service now run on the
actual linked Pico with the companion parser/application/input in one test.
The reusable `companion_native_integration_island.sv` test passes four native
and 72 companion commands, 1094 native bytes, an unseeded two-game CRC mount
with a full 256-byte private copy, cancellation of occupied native work,
late drain and retry. The finite complete service iteration peaks at 123108
supervisor cycles (about 8.79ms only at nominal 14MHz), before renderer and
worst-case product work. ROM is 12748 bytes, globals 2420 bytes and observed
stack 624 bytes. This supersedes the earlier "next binding" status above.

This combined test exposed and repaired a real foreign-acceptance bug:
`companion_supervisor_adapter.sv` must observe its own grant before accepting
an APF command or activating its payload reader. The deliberate global-accept
mutant fails the independent observer. Native release is now a bounded bool
retry, retaining ownership until shared transport drain, rather than assuming
release is infallible.

The guest launch control/register bus remains default held. Unit guards cover
stale epochs, incomplete validation, busy commit, hard failure, fullword and
alignment requirements, held requests and joint reset. Actual T80 replay
checks 839 samples, two qualified starts from address zero and 151 fetches.
These are separate finite tests, not mixed-language full-core simulation or
media validation. Probe firmware never commits guest permission.

The isolated full-core export changes the APF internal command source domain
to bridge clock as in the tested transport. A separate bounded event channel
therefore carries raw APF 008A execution events to the supervisor; it cannot
reuse a bridge-domain status level as a CPU-domain pulse. Actual APF serialized
updates and queue saturation tests pass. One held CDC record plus one pending
record are preserved on overflow, and a sticky overflow forces the guest held.
The original native pending latch still overwrites unread native events, so
this is not a lossless product metadata queue or stable software claim.

The frozen APF derivative and exact tagged terminal-receipt binding also pass
replay on the linked Pico/island fixture. Host writes precede its terminal
response in that fixture; no-late-write remains an external host contract.
The full-core export is for physical characterization only, retaining all
Spectrum hardware and strict ordinary timing. Product native boot, validated
media launch and firmware/UI completion remain outstanding. No assembly,
card update, JTAG programming or timer restart follows from this fit task.
