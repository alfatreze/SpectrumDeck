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
