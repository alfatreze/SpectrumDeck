# OSD supervisor-port timing and readback review

11 October 2026. Source and post-map evidence only; no repair or physical qualification yet.

The remaining supervisor input path starts at the OSD RAM's registered byte output in112MHz and ends at PicoRV32 instruction decode in7MHz. The strict Slow85 post-map estimate is−4.456ns. The CPU owns port A's address, byte data and write-enable; the renderer independently owns port B in pix_clk. Clocking CPU-owned port A in clk_pico is a justified candidate, with ordinary timing preserved. Port B must retain its existing clock and bit layout.

Changing only clock_a is insufficient. The generated altsyncram wrapper registers q_a in CLOCK0 and captures memory-port inputs. Explicitly prove its address/output latency against the CPU ready edge before acknowledging a read. Native ROM/RAM tests do not prove this OSD path: their fixture currently routes only ROM, work RAM and MMIO.

The source also sets pico_address_byte and pico_data_byte to zero unless exactly one byte write strobe is asserted. Consequently an OSD read selects address zero rather than the requested byte. Native firmware uses OSD_RW_8(address) for character and graphics read-modify-write operations, so this needs functional verification alongside clock ownership. Preserve the old behavior as a negative control; do not silently treat timing repair as proof of correct readback.

Next implementation scope:

- Define the byte-port transaction contract: supported byte lanes, read byte selection, low12-bit address, unsupported wide stores, held requests and ready publication.
- Move only CPU-owned port A to clk_pico in a separate candidate; preserve video port B and RAM geometry/initializer.
- Qualify reads with enough CPU edges for registered address/output latency; ensure repeated reads, changing addresses, reset/cancellation and back-to-back writes cannot acknowledge stale bytes.
- Exercise actual PicoRV32 firmware/probe instructions through extracted production ready/address/mux wiring and a model matching the generated RAM's registered ports. Verify each byte lane, repeated reads, glyph read-modify-write and independent video bit ordering. Include stale-address, premature-ready and wrong-clock negative controls.
- Run native startup and existing MMIO/bridge/control regressions. Export an immutable manifest, map inferred mixed-width RAM and inspect CPU-owned output→Pico setup/hold plus video behavior. Only then select a combined fit and report a measured time estimate.

Mixed-port reads overlapping a write require explicit handling of the RAM's collision semantics; an ideal dual-port model cannot establish analogue board timing or a tear-free frame policy. This review introduces no timing exception, RAM implementation replacement or device qualification.
