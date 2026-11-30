# OSD supervisor-port timing and readback review

11 October 2026. RTL repair and functional simulation evidence; no new map, fit or physical qualification yet.

The remaining supervisor input path starts at the OSD RAM's registered byte output in112MHz and ends at PicoRV32 instruction decode in7MHz. The strict Slow85 post-map estimate is−4.456ns. The CPU owns port A's address, byte data and write-enable; the renderer independently owns port B in pix_clk. Clocking CPU-owned port A in clk_pico is a justified candidate, with ordinary timing preserved. Port B must retain its existing clock and bit layout.

Changing only clock_a is insufficient. The generated altsyncram wrapper registers q_a in CLOCK0 and captures memory-port inputs. Explicitly prove its address/output latency against the CPU ready edge before acknowledging a read. Native ROM/RAM tests do not prove this OSD path: their fixture currently routes only ROM, work RAM and MMIO.

The source also sets pico_address_byte and pico_data_byte to zero unless exactly one byte write strobe is asserted. Consequently an OSD read selects address zero rather than the requested byte. Correction to the initial review: native main.c lines144 and245 write OSD_RW_8; they do not read-modify-write. A synthetic CPU probe exercises readback and read-modify-write separately. Preserve the old behavior as a negative control; do not silently treat timing repair as proof of correct readback.

Implementation contract and remaining qualification:

- Define the byte-port transaction contract: supported byte lanes, read byte selection, low12-bit address, unsupported wide stores, held requests and ready publication.
- Move only CPU-owned port A to clk_pico in a separate candidate; preserve video port B and RAM geometry/initializer.
- Qualify reads with enough CPU edges for registered address/output latency; ensure repeated reads, changing addresses, reset/cancellation and back-to-back writes cannot acknowledge stale bytes.
- Exercise actual PicoRV32 firmware/probe instructions through extracted production ready/address/mux wiring and a model matching the generated RAM's registered ports. Verify each byte lane, repeated reads, glyph read-modify-write and independent video bit ordering. Include stale-address, premature-ready and wrong-clock negative controls.
- Run native startup and existing MMIO/bridge/control regressions. Export an immutable manifest, map inferred mixed-width RAM and inspect CPU-owned output→Pico setup/hold plus video behavior. Only then select a combined fit and report a measured time estimate.

Mixed-port reads overlapping a write require explicit handling of the RAM's collision semantics; an ideal dual-port model cannot establish analogue board timing or a tear-free frame policy. This review introduces no timing exception, RAM implementation replacement or device qualification.

## Implemented CPU port

`supervisor_osd_port.sv` holds address/data/strobes until consumption. PicoRV32 aligns mem_la_addr to a word (picorv32.v:382) and selects load byte/halfword internally (403–424). Therefore a single selected byte cannot implement its read bus: each read now collects four bytes into their original little-endian lanes. Stores serialize every asserted byte lane, including halfword and word stores. Requests outside the original 0x20xxxxxx decode are not acknowledged; low12-bit addresses retain the existing 4KiB alias. Each read lane waits address capture, registered output, then CPU capture; ready is published only after all four lanes. Top-level registered ready remains the consumer handshake. Writes occur once per selected lane; held ready does not repeat writes.

Reset disables writes and clears publication without clearing RAM. A changed/withdrawn request cancels its response; byte writes already performed cannot be rolled back. Firmware is required to hold bus fields while valid. Video port B, generated mixed-width geometry, initializer and source are unchanged. Word stores span multiple CPU edges and can be observed partially by video; neither atomic frame updates nor defined same-address mixed-port collision behavior is promised.

`tools/test_supervisor_osd.py` extracts production adapter/RAM wiring, ready block and read mux. The actual Pico probe fills/reads all4096 bytes, exercises every lane, synthetic read-modify-write, word/halfword accesses and last word:8196 CPU reads/8194 CPU stores. Independent protocol cases cover held requests, changed addresses, reset, boundary and pixel bit ordering. Stale-address and premature-ready mutations fail simulation. Wrong-clock mutation is rejected by the extracted connection guard, not an analogue clock simulation. The registered behavioral RAM model does not qualify vendor primitive implementation, initialization-file contents or collisions.

Native firmware reaches its startup marker with this wiring but performs zero OSD operations before that marker; it is startup regression evidence, not native glyph coverage. MMIO-only regression retains an explicit OSD acknowledgment stub; the separate OSD fixture provides real adapter coverage. Next map must verify retained mixed-width inference, CPU port clock ownership and ordinary output-to-Pico setup/hold, then remaining strict guest/sound/control paths before a combined fit.

## Subsequent map and native graphics evidence

All baseline/strict mapped OSD setup reports are positive (minimum132.463ns); Slow0 output hold−.052ns remains unplaced. Actual backward clock-pin inventory qualifies106adapter+48RAMportA keepers at7MHz and16RAMportB keepers atpix_clk; geometry/initializer unchanged. This is clock ownership, not fitted acceptance. Diagnostic fit started18:54UTC after measured3–6hour estimate, with ordinary constraints and all-corner endpoint reports.

The native fixture now also continues beyond its early startup marker through clearOSD, drawBorder, writeMenu and updateCursor:6608OSD stores, exact fourcorner glyph bytes compared with original charfont. Early startup still has zeroOSD operations; native code still writes rather than reads. The native test uses production16KiB image; the fit's separately manifested illustrative32KiB image is not fully emulated. No analogue primitive/collision/APF/device claim follows.
