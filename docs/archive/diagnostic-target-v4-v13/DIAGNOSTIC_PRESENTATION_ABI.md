# Diagnostic presentation ABI v1

13 October 2026. A separate relative bank for the isolated diagnostic target.
The parent supplies `selected`; no production window is allocated. The actual
Pico assembly fixture uses **synthetic** CPU address `0x50000100`, alongside the
previous synthetic transport decode. That address is not a package/API promise.

| Offset | Access | Meaning |
|---|---|---|
| 00 | W | State bits7:0 (0–6), error bits15:8; remaining bits zero |
| 04 | W | Ticket32 |
| 08 | W | Bytes15:0, published row count23:16 (0–5), selected row31:24 |
| 0c | W | Value1 captures the complete staged snapshot and submits once |
| 10 | R | Complete coherent controller key word, including type31:28 |
| 14 | R | bit0 publication ready, bit1 sticky fault, bit2 display configured |
| 14 | W | Value2 clears sticky fault |
| 18 | R | ABI1 |

Selected row must be zero for zero rows, otherwise strictly below row count.
Delivered bytes are diagnostic information, not permission to read transport
RAM. Only the separate guarded transport interface authorizes payload copying.
Only aligned fullword writes are accepted. Wrong address/value, partial or
unaligned access, unconfigured display or busy publication reports bus_error
and sets the sticky CPU-visible fault. A rejected staging write has no effect.
There is one side effect per held valid assertion; valid/address/data/strobes
remain stable until ready and valid then drops before another request.

Staging is permitted while a previous display snapshot is held. Publish copies
the staging registers into its own 96-bit output and emits a one-cycle valid to
the exclusive display mailbox source. The previously accepted packet therefore
survives new staging. The bus must be the sole publication source. Ready includes
the local submission pulse, preventing another submission while that pulse is
still being consumed. CPU publication means mailbox admission, not that pixels
are already visible; ready returns after frame-boundary consumption and CDC
acknowledgement. There is no display-reset or transport-reset command here.

`companion_diagnostic_pad.sv` transfers the entire32-bit key word from a coherent
APF receiver register in the bridge domain through `cdc_mailbox` to the
supervisor. It coalesces changed levels while busy. Buttons and device type must
never cross separately; the input policy needs both to reject keyboard/mouse
or absent controllers. The producer contract requires stable coherent APF words
long enough for observation. Very short taps or changes while clocks are stopped
may be coalesced; this is not an event queue. The real APF pad receiver has not
been instantiated in this fixture. Both resets assert together and release on
their respective clocks; physical bundled-data max/min constraints are still
required. No blanket async group is adopted.

`test_companion_presentation_cpu.py` executes a minimal RV32I assembly probe on
actual PicoRV32 through unchanged synchronous `sprom`. It waits for an emulated
receiver's typed A-button word, stages ready/error results and publishes them
through the real register bank/mailbox/display/raster/glyph-ROM pipeline. It
observes and clears a partial-write fault; exactly two publications occur.
Every pixel of three complete idle/ready/error frames matches the independent
decoded-font oracle. Direct register tests also check bounds, busy/configuration,
decode/alignment, held requests, sticky fault and rejected-staging preservation.
Intentionally dropping controller type bits at the CDC destination causes the
CPU to emit the expected `deadbeef` failure marker. Joint reset clears display,
snapshot and pad state. The inherited descending ROM readmemh warning is retained;
actual instructions/results are checked and the ROM source is unchanged.

Evidence/source/tool/ELF/hex/font/frame hashes:
`research/companion/diagnostic-target/presentation-cpu-results.json` and
`presentation-cpu-negative-results.json`; fixtures/logs/PNGs are retained in
separate `build/companion-presentation-cpu-*` directories. This is binary
ideal-clock simulation with an assembly probe, not linked C application/APF
transport/raster integration, a real pad receiver, full top, physical timing,
PLL/phase/CDC/packing or Pocket qualification. Native firmware C presentation
callbacks and the application/input/display composition remain next.

## Linked C/application/APF/display continuation

`diagnostic_presentation.c/.h` now supplies explicit relative-bank C callbacks
through caller-provided serialized bounded read/write hooks. Initialization
checks ABI/configuration/fault in at most two reads; pad polling uses one read
and preserves the caller output on failure. Publication validates state/bytes/
row selection before touching the bus, returns PENDING after one busy read,
and needs at most five transactions for a ready submission. Per-operation
failed writes must have no side effect. OK means submission; a caller must not
mistake it for frame visibility. This callback API does not allocate addresses,
clear unrelated faults or retry an ambiguous low-level operation invisibly.

`test_companion_c_display_chain.py` verifies all hashes of the preserved native
application/APF base, then links a separate diagnostic display firmware probe
with unchanged CRT/linker/ROM/RAM and the actual application, input and C
presentation callbacks. No task performs CPU bus transactions. A modeled APF
receiver starts neutral with type1, then supplies B, neutral, and A through the
actual32-bit pad CDC in response to probe markers. B cancels an outstanding
mount; continued application stepping drains the late transfer; A retries the
unseeded CRC mount/page. The CPU publishes CANCELED and READY, including error6
and published row count0/1, through the actual presentation bus/mailbox/display.
Ticket and byte fields are deliberately zero in this profile; it does not
display measured live transfer diagnostics or catalog titles yet.

All pixels of those two complete frames match the independent font oracle.
The native trace has25 host commands,1002693 CPU cycles to the firmware finish
marker and1182646 to completion of the display observation; max application
step remains88173 cycles and observed SP high-water576 bytes. ROM12568 bytes;
initialized data/BSS total2608 bytes. This is a finite247-byte one-game probe.
The test's publication helper polls with a bounded guard; the library callback
itself is nonblocking. A production frame loop still needs measured scheduling,
larger catalogs, native256-byte copy/CRC/renderer/input cost and event handling.

The first composition fixture failed elaboration because presentation decode
signals were declared after use. Original fixture/tool/compiler log are
preserved; moving declarations before consumers repaired fixture order without
changing RTL. Host ASan/UBSan callback tests verify exact packet formation,
busy behavior, each failed read/write, invalid fields, ABI and preserved pad
output. The independent raster/display and assembly/type-negative profiles
remain preserved. Evidence is `c-display-chain-results.json` in the diagnostic
target research directory and `build/companion-c-display-chain-test`.

Pixel simulation uses ideal82ns cycles with a declared12.288MHz configuration;
that declaration does not measure or create an actual12.288MHz clock. Host and
receiver words are emulated, allocations synthetic and host-finished/legacy
exclusion external contracts. No physical CDC/timing/PLL phase/packing, real
APF pad receiver, reset/late-write/device or full buildable target qualification
is claimed. Next render catalog titles, integrate the nonblocking presentation
loop and resolve the actual target source/clock/reset/constraint manifest.

## Bounded nonblocking loop preparation

`diagnostic_loop.c/.h` now combines one coherent pad read, input policy, one
budgeted application step and at most one publication attempt. It keeps a copy
of the last admitted scalar status and compares fields explicitly, avoiding
padding-dependent comparisons. Unchanged admitted status causes no presentation
poll or publication; input is still polled. A busy display retains the latest
application state for a later attempt. Transient progress can be coalesced;
this is not an event log or a promise to display every intermediate state.

Each step performs at most six UI transactions (one pad read plus a maximum
five-transaction submission). Application parser reads and transport service
remain separately budgeted; they may copy up to256 bytes privately. These
counts do not establish a wall-clock or frame deadline. Read failures rearm
controls on neutral before accepting a new press. UI input or presentation
failure never suppresses application stepping or late transport drain. A failed
submission is not remembered as admitted and can retry under the existing
serialized/no-side-effect failure contract. There is no fault-clear, transport
reset or local reset hidden inside this loop.

Host ASan/UBSan fixtures use actual application/input/presentation/coordinator/
parser code with modeled register and transport backends. They check the UI
transaction bound, unchanged-state suppression, latest pending state, every
publication read/write failure, neutral input recovery, and real coordinator
ownership/drain during simultaneous UI faults. Terminal presentation states
are seeded policy fixtures; they are not catalog acquisition evidence. A
deliberate variant gating application stepping on successful input reads leaves
the occupied command undrained and fails the expected ownership assertion.
RV32I compilation shows init16/step48-byte frames before nested callees.

Evidence: `research/companion/diagnostic-target/loop-results.json` and
`loop-negative-results.json`, with preserved generated source/fixture/logs in
`build/diagnostic-loop-test` and `diagnostic-loop-negative`. This loop has not
yet replaced the bounded polling helper in the preserved native display probe.
Next integrate it on actual Pico/APF/raster and measure input/publication plus
parser/copy cost, then rendered catalog titles and actual target closure. No
production/frozen input or physical/Pocket qualification changes here.

## Native bounded-loop profile

`test_companion_c_display_chain.py --loop` links a separate
`firmware_diagnostic_loop_probe.c` with the bounded loop and the same actual
Pico/synchronous ROM/poisoned RAM/APF/pad/status/raster pipeline. Markers now
measure the complete loop step, including input and publication. The loop
services controls and transport while presentation is busy, coalesces loading
states, publishes cancellation and subsequently READY, and preserves the
unseeded catalog/CRC/page checks. Two complete canceled/ready frames match the
font oracle. Probe-only gates wait for terminal cancellation to be consumed
before injecting retry; this is not a general event queue or frame scheduler.
Diagnostic ticket/bytes remain zero in this fixture.

The measured trace has25 host commands,1242149 CPU cycles to the firmware
marker and1419175 to display observation. Maximum marked loop step88974 cycles
is approximately12.71ms only at an actual7MHz supervisor clock. Observed stack
high-water is640 bytes. These finite one-game measurements do not bound larger
catalogs,256-byte copying, controller taps, real host delays or every UI path.
The inherited log label "Application max step" now covers the whole loop in
this profile; the earlier profile's markers cover application-only work.

The first run exceeded the old120-second simulation wall limit; its fixture,
tool and failure metadata are preserved without inventing missing partial
output. Progress instrumentation first referenced counters declared later;
that compiler failure is retained and logging now uses already-declared signals.
The installed vvp rejected the guessed `-u` flag; its log is preserved and the
runner uses documented `-i -n` with a live log. The180-second bounded rerun
showed advancing CPU/host/frame state and completed successfully. This changes
test instrumentation and wall limits, not FPGA RTL or hardware deadlines.

Evidence is `research/companion/diagnostic-target/c-loop-display-chain-results.json`
and `build/companion-c-loop-display-chain-test`. The older display profile,
including its exact original runner hash in `tool-at-run.py`, is preserved.
Native loop integration is now proven for this fixture; rendered catalog titles,
broader budgets, actual source/clock/reset/constraint/top closure and physical/
Pocket qualification remain next. No new Quartus job or frozen input mutation.
