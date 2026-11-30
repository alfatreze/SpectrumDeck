# Diagnostic status display and input

13 October 2026. Isolated presentation preparation, separate from the library
product UI and from the existing native C/Pico/APF application probe.

`companion_diagnostic_display.sv` composes the tested raster, an actual
96-bit `cdc_mailbox` status crossing, embedded Tamzen 6×12 glyphs in 8×16 cells,
and a registered glyph ROM read. It shows a diagnostic heading, application
state, hexadecimal error/ticket/byte count, and A/B control hints. The hints
describe the input handler below; the display is not yet wired to that handler
or the native firmware. Catalog titles/selection are not rendered yet.

The status packet is, high to low:

| Bits | Field |
|---|---|
| 95:80 | Reserved, zero |
| 79:72 | Selected row (reserved for subsequent page rendering) |
| 71:64 | Published row count (reserved for subsequent page rendering) |
| 63:48 | Delivered bytes |
| 47:16 | Transfer ticket |
| 15:8 | Error |
| 7:0 | Application state, matching `sd_diagnostic_app_state` values 0–6 |

The supervisor asserts publish_valid with stable data until a rising edge with
publish_ready. It must then drop valid; it must not hold a submitted request
through the next ready interval. There is one outstanding packet and no queue
or automatic coalescing. Pixel-domain mailbox consumption and visible status
change occur only at the raster frame boundary. Backpressure lasts until that
boundary and the acknowledgement returns. Source fields may change after
acceptance without changing the held snapshot. Joint reset assertion and
bounded physical mailbox data-path constraints remain mandatory. No broad
asynchronous clock group has been introduced.

The raster's complete pixel word first encodes active x/y. The display reads a
glyph row on the next rising edge while staging that pixel's glyph-column and
DE/HS/VS metadata, then outputs all of them together on the falling edge. This
adds one complete pixel of latency to the raster, including VS/HS/blanking.
The future top must analyze both rising-to-falling paths and the APF output
clock/90-degree phase. No PLL or constraints are supplied by this module.
Empty FONT_FILE disables display output. A nonempty initializer must be
generated and verified by the build; it is not a runtime verified asset.
RAM inference/resource/physical packing remain unmeasured.

The test runner decodes the CRC-checked packaged `tamzen-12-regular.bin`, emits
1536 glyph-row bytes as hex, and retains `Tamzen-LICENSE.txt` beside it. It
compares every active pixel of idle, ready and error frames with an independent
oracle drawn directly from decoded glyph bitmaps and bearings. It also checks
all output sync/blanking, empty-font suppression, source mutation after
acceptance, joint reset and coherent asynchronous publication. Deliberately
removing the frame boundary guard fails on a mid-frame status change.
PNG frames and logs are in `build/companion-diagnostic-display-test`; source,
glyph/fixture/tool/image hashes are in `research/companion/diagnostic-target/`.
The font's retained license applies to the glyphs; the new RTL is MIT.

`diagnostic_input.c/.h` accepts a coherent full APF controller key word in the
supervisor domain. Types 1–3 (Pocket/Dock controllers) are supported; absent,
keyboard, mouse and unknown types generate no diagnostic action. New or changed
controller types must release Up/Down/A/B before arming. A press calls the
existing mount/remount application path with an explicitly supplied catalog
size; B calls cancellation and wins over simultaneous A. Up/Down move within
the current ready page only, with bounded five-row selection. Opposite
directions cancel, held controls do not repeat, and publication changes clamp
selection. There is no gameplay input routing, launch operation or key repeat.

Host ASan/UBSan tests bind load/cancel to the real application/parser/coordinator
with modeled transport, including held-button suppression, reconnect rearm,
all unsupported type/control combinations, cancellation priority and selection
bounds. Five-row navigation is a separately seeded policy fixture, not acquired
catalog evidence. RV32I input compilation has 0/16-byte frames before application
nesting. Actual pad CDC, CPU bus/register binding, firmware status publication,
rendered page titles and combined native firmware/raster execution remain next.
This does not qualify physical timing, CDC, scaler behavior or Pocket controls.
