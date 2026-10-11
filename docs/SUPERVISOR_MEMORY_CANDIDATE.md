# Supervisor memory resource experiment

The current 16 KiB ROM cannot contain the measured 21,395-byte native supervisor plus boot, catalog and controls modules. Native static RAM plus one of each working-state structure and the current 16 KiB contiguous controls buffer requires 26,808 bytes. This experiment measures a 32 KiB ROM and 32 KiB RAM implementation before adoption. Production FPGA depths and linker regions remain 16 KiB.

`tools/prepare_memory_candidate.py` copies hash-verified build inputs into a separate directory under `build/`, changes only the supervisor ROM and four byte RAM banks from address width 12 to 13, and changes the copied linker regions to 32 KiB. Core source CRLF is preserved. The existing 32-bit address connections already supply bit 14; this must still be exercised in simulation and inspected in synthesis rather than assumed sufficient.

All measured module code is retained without section garbage collection. An additional candidate-only C source allocates actual target working-state types and a 16 KiB controls buffer. Native main does not consume those objects or call the companion modules: this is a resource experiment, not launcher integration. The reset vector remains zero, unresolved symbols are rejected, and all 8,192 ROM words are initialized, including zero padding. The copied linker rejects globals that invade the minimum 1 KiB stack reservation. Actual whole-program stack and further adapter/render allocations remain open.

The actual PicoRV32, synchronous ROM and four RAM byte banks execute test main above 16 KiB. Initialized data is also stored in the upper ROM half. Two scenarios pass four complete cold/warm boots and two reset interruptions, checking data, BSS, stack location and untouched poisoned-RAM guards. A 26,808-byte BSS scenario crosses the old RAM boundary. A deliberately truncated RAM address, with full ROM addressing preserved, must fail the storage check; a ROM initializer-size rejection alone does not prove RAM alias detection. The unchanged 16 KiB scenarios are rerun separately. These fixtures supply reset and acknowledgement timing and do not qualify APF boot, production launcher behavior or Pocket hardware.

The candidate code leaves 11,373 bytes in ROM; the illustrative globals leave 5,960 bytes in RAM before stack and further work. Evidence, source hashes, fixture hashes, rejected-link diagnostics and the frozen archive digest are in `research/companion/memory32k/preparation.json`.

## Map review and acceptance

Use skill KB-073 (docs-verified) to distinguish device memory architecture from compiler inference. Read actual Quartus RAM Summary for `pico_rom` and every `picoram` bank: require 8,192 words, 32-bit ROM and four 8-bit banks, preserved initialization, synchronous clock connections, and the actual inferred memory/block counts. Compare against the prior 16 KiB SDRAM-repair map (14,992 registers, 1,312,864 memory bits, 14 DSP and 2 PLL). Source and report hashes must be verified; Quartus version metadata changes are reviewed explicitly.

Prior map/audit runs took approximately 16m13s, 16m33s, 16m38s and 16m45s. The elapsed-time estimate is 15–25 minutes for synthesis plus post-map clock auditing. Keep the existing 15-minute heartbeat. No fit is authorized by this experiment's successful map exit; any later fit requires a documented measured estimate and the same heartbeat changed to 30-minute checks.

Post-map estimates do not prove placement feasibility, M10K packing after fit, four-corner timing closure, external I/O timing or hardware safety. No assembly or deployment follows from this resource probe. On completion inspect map resource/width results and clock coverage first, then decide whether the larger allocation supports the actual adapter integration or requires a smaller/streamed profile design.

## Launch guard recovery

The first launch stopped before Quartus because the old runner required exactly4,096 words. Its immutable root and failure record are preserved. The corrected runner verifies supported16/32KiB metadata against actual RTL depths and initializer syntax/count; both real images pass and five unsafe cases are rejected. Recovery starts a new frozen199-input candidate after repeating CPU tests, not editing the failed candidate. Current job identities are recorded in VM_CONTINUATION.md.
