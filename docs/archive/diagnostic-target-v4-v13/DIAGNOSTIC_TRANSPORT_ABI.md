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

The callback unit-test bank remains modeled; the separate linked C/Pico/APF proof below now uses an explicit synthetic volatile-MMIO mapping. Next run the linked callbacks/coordinator/parser on actual PicoRV32 through this bus and APF chain, with explicit diagnostic decode and reviewed ROM/reset-vector/work-RAM/stack. Preserve production inputs and qualify firmware/raster/physical constraints/device behavior independently.


## Linked C on actual Pico/APF chain

`test_companion_c_cpu_chain.py` now links the production CRT/linker, diagnostic callbacks, coordinator and existing string continuation with a small isolated C probe and freestanding runtime. Actual PicoRV32 executes RV32I through the unchanged synchronous ROM and poisoned byte-banked work RAM, diagnostic register bus, actual frontend/broker/tagged CDC/exported APF FSM/template payload RAM/result/release/drain/timebase. Seven emulated-host commands pass: exact65-byte copy, short/error rejection without output publication, cancellation before delayed host completion with late drain, and a three-command string read/header recheck yielding game.z80. CPU bus accesses are generated by linked C, not bus-master tasks. Startup verifies initialized data and BSS zeroing against poisoned RAM.

This probe uses5580 ROM bytes and1112 global RAM bytes (4 initialized,1108 BSS), with272 bytes observed stack high-water over156453 supervisor cycles. Those figures cover this finite probe only, not the final UI firmware or all paths. Corrupting the first delivered byte fails the C observer with bad00005. The first freestanding link's missing memmove and a failed generic-linker-driver replay are preserved; the isolated runtime supplies correct overlapping-copy semantics. The inherited descending-array readmemh warning remains in logs; ROM source is unchanged, and actual reset-vector/data/payload checks pass. Evidence includes source/generated/ELF/map/hex/fixture and LLVM binary/version hashes in c-cpu-chain-results.json and c-cpu-chain-negative-results.json.

The CPU decode0x50000000, slot0x345 and payload0x60000000 are synthetic fixture allocations. Host and host-finished/no-late-write are emulated contracts; this run has no native legacy contention. Clocks are ideal. The catalog's valid metadata and zero header are seeded solely for string continuation, so full catalog mount/CRC/filesystem remains unqualified. There is no production top integration, standalone raster, physical CDC/timing/packing, arbitrary occupied-reset/late-host-write or Pocket claim. Next run an unseeded native catalog mount/read/CRC path and bounded diagnostic firmware loop before source-manifest/clock/raster/top extraction.


## Unseeded catalog mount/page/release on Pico/APF

The catalog profile now begins with an invalid catalog and acquires all header/offset/record state through actual APF reads. An independently generated and Python-decoded247-byte canonical one-game catalog passes native header and payload CRC, table extents/fields, bounded page reading, UTF-8 title Café 00000 and release/path Games/0.tap. The previous exact-copy/short/error/cancel tests remain before mounting. The linked RV32I program runs through unchanged production CRT/linker, synchronous ROM, poisoned byte-banked RAM and the complete diagnostic bus/Pico/APF transport chain. Nothing seeds the catalog valid bit, header, table offsets or records.

The actual run observes34 commands and1350859 CPU cycles, with560 bytes stack high-water. This profile uses12040 ROM bytes and3184 global RAM bytes (4 initialized,3180 BSS); these are finite-probe figures, not the final application's all-path budget. Corrupting a payload CRC-stream read with the generated header unchanged rejects the mount in native C (bad00010). The first fullcatalog RV32I link's missing __mulsi3/__muldi3 log is retained; test-only shift/add modulo helpers pass36 boundary and10000 uint64 plus10000 uint32 native multiplication goldens under ASan/UBSan, and their emitted RV32I bodies have no recursive calls. Production CPU/runtime/parser source remains untouched.

Evidence: c-catalog-chain-results.json and c-catalog-crc-negative-results.json, including generated catalog/header, source/ELF/map/hex/fixture, LLVM binary/version and helper-golden hashes. The original seeded seven-command proof is preserved separately. This run still uses an emulated host/current-epoch host-finished contract, no legacy contention, ideal clocks and synthetic decode/slot/payload allocations. It validates one canonical catalog, not a general filesystem/media/device/physical CDC/timing/packing/reset/raster contract. Next implement the bounded diagnostic application/recovery loop and standalone raster/source-manifest/top extraction, expanding native empty/malformed/remount cases as needed before a diagnostic build.


## Bounded diagnostic application and recovery

`diagnostic_application.c/.h` now owns the mount/page/publication lifecycle around the initialized transport. Initialization refuses occupied/unready transport and never resets it. Each step budgets parser callback attempts and performs one additional explicit bounded transport service, which may copy up to256 private bytes. Mount/page cancellation clears publication, drains any late operation and allows only the latest requested remount after readiness. Header/I/O errors enter recovery state; retry uses the existing transport lifetime. READY and terminal states do not keep polling the parser/backend.

Host ASan/UBSan tests cover valid/empty catalogs, header and I/O recovery/retry, mount/page cancellation, queued remount before late drain, latest-request replacement, publication and no idle polling. RV32I application frames are0–16bytes before nesting. The native application profile passes25 APF commands through actual Pico/ROM/byte RAM/bus/frontend/APF: cancel an outstanding mount, drain its delayed result, retry an unseeded catalog mount/CRC and publish its UTF-8 page only at READY. Corrupting the payload CRC produces an unpublished ERROR and the expected native observer failure bad00019.

This application probe uses10868 ROM bytes and2588 global RAM bytes (4 initialized,2584 BSS), with576 bytes observed stack high-water over998833 CPU cycles. Its longest instrumented application step is88173 supervisor cycles, approximately12.6ms if the actual clock is the configured7MHz. That is a finite247-byte catalog measurement, not a worst-case frame deadline. Measure a256-byte native copy/CRC, renderer/input work and actual generated clock before freezing the frame budget. Source/generated/ELF/map/tool/fixture evidence is in diagnostic-application-results.json, c-application-chain-results.json and c-application-crc-negative-results.json.

No standalone raster or production top/physical/device qualification follows. Next add diagnostic raster/input/status publication and resolve the actual source/clock/reset/host-finished/legacy/CDC contracts for top extraction, preserving existing production/frozen inputs.
