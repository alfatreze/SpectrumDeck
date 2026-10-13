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


## Bus/APF composition and C callbacks

The relative bus now drives the actual supervisor/APF chain through bus-master tasks. Sixteen commands pass1926 copied bytes and28 rejected reads, with bus-visible ticket/count/error, stale ACK/fault clear, short/error responses, postaccept cancellation/late-result discard and withheld host-finished ownership. The first timebase declaration-order elaboration failure is preserved; only fixture ordering changed. Evidence: bus-chain-results.json. This is separate from the actual Pico bus probe and the17-command supervisor signal chain, whose pregrant cancellation coverage remains valid. Legacy offers/busy and host-finished remain modeled contracts.

`diagnostic_transport.c/.h` exposes coordinator callbacks using caller-supplied serialized relative-register read/write hooks. No absolute address is assumed. Hooks must finish bounded transactions, including guarded-copy wait states; a false write must guarantee that no side effect happened. After executed submit, callbacks retain ownership until authoritative idle. Failed staging/submit with no side effect may release the software reservation. Result ticket/count/error qualify the private copy. ACK failure retries through status service; release uses the immediately cached authoritative idle status without another fallible bus read. A256-byte copy makes at most514 low-level transactions; hardware callback latency remains unmeasured.

ASan/UBSan tests cover all256 lengths, exact descriptors/private output, short/error/copy failures, ACK retry, cancellation before and after private copy, no-side-effect issue failures, timeout rollover, failed reads/recovered drain and ABI mismatch. Failed clock reads retain cached time and ownership; recovered status retries the clock read. A permanently broken clock/read path cannot guarantee deadline progress, so integration must qualify that path. RV32I callbacks compile with static frames0–32bytes, excluding low-level backend and coordinator/parser nesting. Evidence: diagnostic-callback-results.json.

The C test bank is modeled; there is no supplied volatile-MMIO target mapping or linked C/Pico/APF proof yet. Next run the linked callbacks/coordinator/parser on actual PicoRV32 through this bus and APF chain, with explicit diagnostic decode and reviewed ROM/reset-vector/work-RAM/stack. Preserve production inputs and qualify firmware/raster/physical constraints/device behavior independently.
