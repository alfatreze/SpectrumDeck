# Coherent diagnostic catalog display

13 October 2026. Isolated ABI2 title presentation and Latin-1 rendering. The
original ABI1 status bus/display and frozen production inputs are unchanged.

`companion_catalog_bus.sv` retains the relative scalar register layout but
returns ABI2 at18. `diagnostic_catalog_registers.h` defines the new version and
title-word range. A parent still supplies the selected CPU window; the native
probe's50000100 decode is synthetic, not a production bank allocation.

| Offset | Contract |
|---|---|
| 00/04/08 | State-error/ticket/bytes-row-count-selection, as described in DIAGNOSTIC_PRESENTATION_ABI.md |
| 0c | Value1 captures the complete scalar/title image when publication is ready |
| 10/14/18 | Typed pad/ready-fault flags/ABI2 |
| 20..dc |48 aligned little-endian title words; word0 contains glyphs0..3 |

Words0..46 contain four printable ASCII/Latin-1 glyph IDs each. Word47 contains
glyphs188/189 in bits15:0 and must have zero upper padding. Partial/unaligned
access, nonprintable glyph or nonzero padding is rejected without updating
coverage. Every word must be freshly written before each nonempty READY
publication. Duplicate writes cannot replace a missing word. Publication clears
coverage; reset also clears it. Non-READY snapshots require row count0, hiding
stale titles. Selection/row-count bounds retain their earlier checks.

Staging can proceed while a previous image is held, but the admitted image is
copied to separate publication registers. `companion_catalog_display.sv` sends
titles1520 bits and scalar status96 bits through one1616-bit `cdc_mailbox`
bundle. It consumes both at one frame boundary. Staging/source changes after
admission cannot change that image; mailbox backpressure returns only after
frame consumption and acknowledgement. The producer is exclusive and must
drop valid after acceptance. Joint reset and bounded physical bundled-data
constraints remain required. There is no general event queue or independent
occupied-reset recovery.

The renderer uses a CRC-checked Tamzen initializer spanning all256×12 glyph
rows:3072 bytes, retaining the font license. Unsupported title scalars were
converted to `?` by the CPU codec. The font read remains registered and RGB/
control/highlight metadata move together. Five38-cell title rows occupy text
rows4..8. A selected row uses a blue background; diagnostic fields/hints follow
below. Row count/selection are range-checked before indexing title storage.
The product library artwork/layout and Pocket readability are not qualified.

This deliberately bounded snapshot is a register implementation. Nominal
declared payload storage is7984 bits across CPU staging/publication, mailbox
hold/capture and visible image, before other control/storage. That is neither
a mapped register count nor an ALM/packing estimate: constants may optimize
and mux/reset/control/routing cost needs measurement. The3072-byte font array's
actual ROM inference and packing likewise need map/physical review. An owned
BRAM-bank implementation may be preferable after that evidence; do not call
the current bundle physically qualified or assume it fits.

`test_companion_catalog_display.py` uses the sanitized actual C title codec to
generate two190-byte images. Every pixel of three full idle/five-row/one-row
frames matches an independent oracle drawn from original decoded glyphs and
Unicode source strings. Checks include Café/Jalapeño/Über, unsupported-script
fallback, clipping, selection, row shrink, source mutation after acceptance,
sync/blanking and joint reset. Removing the frame-boundary gate produces the
expected torn-snapshot failure. Separate register tests cover complete word
coverage, padding/lanes, rejected characters, busy/held requests, immutable
packet staging, publication/reset invalidation and nonready row exclusion.

`test_companion_c_display_chain.py --catalog-titles` adds a separate native
firmware probe. It validates ABI2, acquires the unseeded catalog through actual
Pico/synchronous ROM/poisoned byte RAM/APF transport, converts the acquired
page and stages all48 words before publishing READY. No test task drives CPU
transactions and no title or catalog acquisition is seeded. Complete canceled
and ready frames—including selected Café 00000—match the independent oracle.
The earlier bounded-loop profile remains separate: the title probe uses a
bounded full-image staging helper, not incremental text scheduling. Its
diagnostic ticket/byte fields are fixture zeros.

The first title link required `__udivsi3` from unnecessary row/column division
in the probe's staging loop. Exact old source/object and reproduced undefined
symbol log are preserved. Flat byte access over the title-array object removes
that division; no production CPU/runtime helper or original IP was changed.
Earlier native status and loop runners are preserved with exact original
tool-at-run hashes. Source/tool/generated/ELF/map/font/frame evidence is in
`research/companion/diagnostic-target/catalog-display-results.json`,
`catalog-display-negative-results.json`, and `c-catalog-display-chain-results.json`.

Limits remain synthetic allocations, ideal clocks, emulated host/receiver words
and external host-finished/no-late-write/native legacy exclusion contracts.
No real pad receiver/full diagnostic top, physical clock/phase/CDC/timing/
packing, device or card package is qualified. Next integrate incremental title
scheduling/selection into the bounded loop, then close the actual target source,
clock, reset and constraint manifest before mapping. Fit still requires reviewed
map/proofs/clocks/remaining paths and a reported measured runtime estimate.

## Incremental application loop

`diagnostic_catalog_loop.c/.h` is the separate ABI2 producer. Init validates ABI2
and configured/fault flags in at most two reads; it never resets transport or
clears hardware faults. The caller exclusively owns the register bank and
application. A published page must remain immutable for its READY lifetime;
page replacement goes through application mount/cancel/state transitions.

Each step reads pad once, applies neutral/edge input policy, services one
budgeted application step, then writes at most one title word or attempts one
scalar publication. The UI limit remains six bounded bus transactions per step,
excluding the parser/coordinator/backend work. Entering READY converts one
owned page into a private191-byte glyph image (at most5×256 source bytes).
That conversion is bounded, but is not split across steps. Callback counts and
finite cycle measurements do not establish a frame deadline.

All48 words are rewritten before every nonempty READY admission, including
selection-only changes. Failed writes retry the same word under the explicit
false-write-means-no-side-effect contract. Scalar failures/busy retain staging;
the most recent selection/ticket/byte count is used at admission. Successful
admission clears the producer word cursor to match hardware coverage clearing.
Unchanged admitted status causes no write or flags read. Abandoned staging is
never reused as a new page: cancellation publishes zero rows, and a subsequent
READY lifetime rewrites all48 words before publishing. UI failures do not gate
application service or late transport draining. Failed input reads require
neutral rearm. Transient selections/status may coalesce under backpressure;
submission success still does not mean frame visibility.

Host ASan/UBSan tests use the actual application/input/parser/coordinator with
modeled ABI2/transport. They cover five rows, changes during staging, every word
write failure, each scalar publication failure, busy, fresh selection coverage,
cancellation/page replacement, malformed titles, input rearm and late drain
through UI faults. Deliberately retaining the cursor after successful admission
fails the modeled hardware's fresh48-word coverage assertion.

The `--catalog-loop` native profile links a separate probe through actual Pico,
synchronous ROM, poisoned byte RAM, APF transport, typed pad crossing and ABI2
catalog display. Cancel/drain/A-retry/unseeded CRC mount/page produces complete
CANCELED/READY frames matching all153600 oracle pixels, including Café. Measured
25 commands,1319854 CPU cycles to firmware marker/1537440 to display observation,
13896 ROM bytes,2820 global bytes and640 observed stack bytes. Whole-loop maximum
89019 cycles is approximately12.72ms only at actual7MHz for this247-byte one-game
fixture. It is not a worst-case copy/catalog/frame deadline. Receiver words/host
are emulated, allocations synthetic, clocks ideal; fulltop/real PAD/occupied
reset/late-write/physical CDC/timing/packing/Pocket remain open. Source/generated
hashes are in c-catalog-loop-chain-results.json. Original three profiles and
their exact runner snapshots remain preserved.
