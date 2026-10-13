# Isolated diagnostic transport register ABI

Version1 is implemented by `companion_diagnostic_bus.sv`; C offsets/flags are in `diagnostic_transport_registers.h`. The parent diagnostic target supplies a selected window. This document allocates no absolute production address, APF slot ID or payload window and does not modify the existing IOCTL bank. The Pico fixture's0x50000000 is synthetic.

All signals share the supervisor clock. Hold valid/address/data/strobes until ready, then deassert valid before another request. One held request has one side effect. Writes are aligned full32-bit words; partial, unaligned and unknown accesses complete with bus_error and latch the CPU-visible fault bit. Firmware must serialize access and check that fault bit. Clearing it does not cancel, reset or release transport ownership.

| Relative offset | Access | Implemented meaning |
|---|---|---|
|00 |W |Stage16-bit caller-supplied slot; only while idle |
|04 |W |Stage low32 offset bits; only while idle |
|08 |W |Stage high16 offset bits; only while idle |
|0c |W |Stage length1..256; only while idle |
|10 |W |Exactly1 submits;2 acknowledges the matching held result;4 cancels in-flight;8 clears bus fault |
|14 |R |Flags: bit0 idle,1 submit-ready,2 complete,3 in-flight,4 submit-failed,5 clock-configured,6 sticky bus fault |
|18 |R |Held result ticket when complete; otherwise0 |
|1c |R |Held result byte count bits8:0 and error bits18:16; otherwise0 |
|20 |W |Ticket used by copy and acknowledgement |
|24 |W |Copy byte offset0..511; guarded reader rejects offsets outside actual count |
|28 |R |Waits for guarded reader response; byte bits7:0, error bit8; error returns zero byte and sets sticky fault |
|2c |R |Coherent32-bit milliseconds in supervisor domain; disabled clock produces fault |
|30 |R |ABI version1 |

Submit requires staged nonzero length, submit-ready and configured timebase. Descriptor values are captured by the frontend and held through actual grant/acceptance. Result ticket/count/error remain coherent while the frontend holds its result; consume only after copy. ACK requires the staged access ticket to match the held result. Cancel uses the frontend's safe late-result discard and drain protocol. Completion, release receipt or timeout alone cannot authorize reuse: wait for idle after actual transport drain. Check current-epoch host-finished and native legacy exclusion contracts separately during integration.

The direct bus fixture passes staging/status/control, waiting copy, error-byte suppression, sticky fault/read/clear, alignment/strobe/decode guards and held-request deduplication. Removing the held-request guard causes the expected duplicate-submission failure. The actual PicoRV32 executes a208-byte RV32I assembly probe through the synthetic decode, with ideal combinational test ROM and modeled frontend/copy/time inputs. It checks submit/status/copy/ACK/cancel/time/version, partial-write fault observation/clear and one side effect per held request. The first Apple-clang and parameter-name failures are preserved; recovered with installed Homebrew LLVM and the source-defined COMPRESSED_ISA parameter.

These are separate from the passing actual supervisor/APF chain tests. This bus has not yet been composed into that chain or bound to C transport callbacks. The probe is not production firmware, synchronous-ROM boot, full APF/Pico integration, a measured memory/stack budget, physical timing/CDC/packing or Pocket qualification. Next: compose the bus with the frontend and actual APF chain, implement callbacks against this ABI, then run the actual Pico with linked coordinator/parser code before diagnostic raster/top extraction.
