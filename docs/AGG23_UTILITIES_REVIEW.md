# agg23 utilities: applicability to SpectrumDeck

Reviewed 11 October 2026 against the Analogue Pocket development skill, its Chip32 and packaging references, `ANALOGUE_POCKET_SKILL_REVIEW.md`, and current project RTL. These tools are useful infrastructure and debugging references. They do not change the choice of an FPGA companion supervisor with its own renderer, guest hold and indexed SD library.

## Evidence and scope

- [analogue-pocket-utils](https://github.com/agg23/analogue-pocket-utils/tree/78482d1b363606336f4535aa0adc2e957bc20558), commit `78482d1b363606336f4535aa0adc2e957bc20558`: source, test benches and MIT headers inspected in a temporary checkout.
- [openfpga-chip32-sim](https://github.com/agg23/openfpga-chip32-sim/tree/c358d70263383a133fcd303b19c3e559caf33c8b), commit `c358d70263383a133fcd303b19c3e559caf33c8b`: README, Rust manifest, APF parser and relevant opcode implementation inspected. MIT.
- [Analogue-Pocket-Image-Process](https://github.com/agg23/Analogue-Pocket-Image-Process): linked project README reviewed online; source implementation not qualified or incorporated.
- Wiki Clocks and Quartus pages inspected as community guidance, not substitute timing constraints.
- Local source hashes and exact comparisons: `research/agg23-utils/source-review.json`.

No new third-party RTL was imported, no upstream bench was executed, and no physical Pocket behavior was validated by this review. The running immutable memory32k fit remains unchanged.

## What to use

| Utility | SpectrumDeck use | Decision and limitation |
|---|---|---|
| `mem/psram.sv` | External memory controller already instantiated in `core_top.sv` | Already used: byte-for-byte identical upstream source. Retain current vendor/pin/turnaround audit; an upstream copy would not fix the remaining physical timing gates. |
| `sync_fifo.sv` | Audio clock crossing, through `audio_mixer.sv` | Already used: byte-for-byte identical. Four entries, no producer-facing full/ready port; do not assume it is a lossless generic bulk asset queue. |
| `sound_i2s.sv` | Pocket audio serialization | Already derived from this utility, but substantially adapted: our version accepts PLL-derived `audio_sclk`; upstream generates clocks and crosses samples internally. Avoid replacing it wholesale. Test any audio changes with actual sample/clock paths. |
| `data_loader.sv` | Reference for APF word splitting, endian handling and memory-clock crossing | Useful for future catalog/cover transport review. Four-entry vendor FIFO, fixed output pacing, no memory acknowledgement/backpressure or exposed FIFO full, and no reset input. Not a drop-in replacement for our ownership, completion and cancellation transport. |
| `data_unloader.sv` | Reference for memory-to-APF readout, potentially future persistence | Useful later. Uses fixed memory-read latency and shallow FIFOs. Must prove return timing and back-to-back bridge behavior with our actual mux, address windows and variable memory service time. It does not implement save flush semantics. |
| `debug_key.v` | LED/UART/button diagnostics on a real developer debug cartridge | Optional bring-up aid only if that hardware is available. Requires cart power, translator pin ownership and `synch_3`; do not enable it in a normal release configuration. Eric Lewis MIT notice, distinct from Adam Gastineau's other files. |
| `hex_loader.v` | ASCII hex input parsing | Low value for binary catalog, covers and Spectrum media. At this pinned revision it instantiates `data_loader_8`, absent from the checkout, rather than the present parameterized `data_loader`; integration would require repair and validation. |
| Included test benches | Examples for endian/word-size and controller exercises | Useful starting material, not acceptance evidence for our hardware. Loader benches depend on Intel `dcfifo`; the PSRAM bench is not a substitute for the vendor timing and contention checks we added. |

### Transport requirements before adopting loader code

The loader's comment estimates an APF word every approximately 75 cycles of the 74 MHz clock. That is an implementation assumption, not a universal documented host-rate guarantee. Skill KB-028 is **community-reported, low confidence**, and refers to a different core's eight-clock byte path; neither number establishes our operating bound.

For SpectrumDeck, first measure or bound the actual ingress path and memory stalls, including refresh and arbitration. Then size buffering and prove no overwrite, correct endian/address handling, range checks, ownership isolation, completion after writes have drained, error propagation, reset during queued traffic and cancellation before buffer reuse. Exercise back-to-back transfers and both clocks with varying phase. Keep our existing slot-specific ownership and drain tests; the upstream wrappers do not supply those contracts.

## Linked tools

### Platform image converter

The linked image processor converts a 521 × 165 PNG into the rotated, inverted grayscale binary for a Pocket OS platform image under `/Platforms/_images/`. It can help create SpectrumDeck packaging artwork and reverse existing platform images for inspection.

This is separate from all three other asset targets: the 36 × 36 core icon, Pocket Sync's plugin cover image, and SpectrumDeck's in-core game covers/fonts. Do not feed its platform output to our renderer. Our companion should keep explicit target formats and dimensions in its own asset pipeline. Before shipping converter output, compare a known image with official format documentation and verify rotation, dimensions, byte order and grayscale on Pocket. Preserve its MIT notice if code is incorporated.

### Chip32 simulator

The linked simulator is a Rust CLI/TUI for stepping loader instructions and inspecting registers/memory/logs. It is useful if we introduce a Chip32 preprocessor for selected media or conditional slot loading. It is **not** a simulator for our PicoRV32 supervisor firmware, Spectrum CPU, renderer, APF electrical timing or Quartus placement.

Source limitations are decisive: `COPY` sets success and advances an offset without implementing the FPGA transfer; `CORE` records the chosen bitstream; `HOST` logs the command; `QUERYSLOT` always reports success. The APF JSON parser consumes slot ID and filename, ignoring other slot fields. A successful simulation therefore cannot qualify missing-file handling, actual transfer completion, reset/run sequencing or deferload safety. Use only for the implemented instruction semantics; qualify required opcodes against current official documentation and the real Pocket execution log before relying on it.

Chip32 is an initial/reload loader, not a continuously running graphical companion. No architecture change to Chip32 is recommended.

## Wiki guidance: use selectively

SignalTap and Pause Core Boot/Pause Load Data are useful for capturing early native APF activity. Skill KB-018 marks the associated debug-cart/SignalTap tips **community-reported**; validate availability against the actual device and firmware. Chip32 loading has a different debug flow; native boot pause settings do not apply unchanged.

The wiki's example puts individual PLL outputs into asynchronous clock groups. That must not be copied into SpectrumDeck: clock relationships must follow our actual PLL configuration, generated clocks and transfers. Related clocks still require setup/hold analysis; dividing a clock does not make every transfer automatically safe. Keep current four-corner baseline/strict audits and source-derived exception review. The wiki is a useful learning reference, not justification for blanket false paths or timing closure.

The PSRAM controller itself labels two offsets as guesses and adds a guessed setup margin. This directly reinforces `EXTERNAL_IO_TIMING_REVIEW.md`: our positive ideal-pin simulation does not establish board/translator timing, initialization safety or physical closure. Upstream identity provides provenance, not hardware qualification for this build.

## Recommended order

1. Retain the current fit and its frozen inputs. Complete timing/resource review and external-I/O safety gates first.
2. At catalog/cover transport integration, compare our tested bridge adapter with the loader/unloader mechanisms. Reuse only mechanisms that pass the above contract, rather than adding a second competing transport.
3. Add a separate Pocket platform-banner export when release packaging is ready; keep it distinct from cover and font generation.
4. Use SignalTap/native APF debug logging for actual boot/transfer observations; add debug-cart UART only with known hardware and explicit safe pin configuration.
5. Consider Chip32 simulation only when a concrete loader program warrants it. Maintain the existing supervisor UI architecture.

## Licensing and attribution

The utils repository is MIT, with file-specific authors including Eric Lewis for `debug_key.v`. Existing PSRAM/FIFO/audio attribution is already in `SOURCE_PROJECTS.md`. The simulator and linked image processor have their own MIT licenses. Prospective tools are not current dependencies; this review does not introduce or relicense third-party code. Any future copied implementation must preserve the relevant notice and enter the file-level inventory. SpectrumDeck's inherited GPL/LGPL, APF, vendor and font terms remain separate from the MIT license on original project work.
