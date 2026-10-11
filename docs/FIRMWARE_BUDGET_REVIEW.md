# Combined launcher firmware allocation review

11 October 2026. The Analogue Pocket skill's configuration-load guidance (KB-067, docs-verified, as applied in `ANALOGUE_POCKET_SKILL_REVIEW.md`) requires actual firmware call paths. Before adding those calls, an isolated RV32IMC link probe measures the existing supervisor plus the prepared companion modules. `tools/review_firmware_budget.py` does not change firmware.hex, the production linker, FPGA RAM depths or frozen candidates. The target matches the existing compressed ISA, multiplier and divider configuration.

All code in the selected objects is retained, without linker garbage collection. Baseline compilation matches the existing -Os/-fno-inline settings. A diagnostic 128KiB ROM region permits measuring excess code, while a second link using the unchanged 16KiB production region checks actual acceptance/rejection. These larger diagnostic executables are never packaged or executed.

| Included code | ROM load bytes | 16KiB ROM headroom | Production link |
|---|---:|---:|---|
| Existing supervisor | 14,069 | 2,315 | Pass |
| + boot coordinator | 14,581 | 1,803 | Pass |
| + catalog reader and copy runtime | 18,053 | −1,669 | Reject: ROM overflow |
| + controls/recipe reader | 21,327 | −4,943 | Reject: ROM overflow |

The initial catalog/control combinations failed on missing memcpy. Those results are preserved in `research/companion/firmware-budget/pre-runtime-review.json`. Added an original MIT freestanding non-overlapping byte-copy implementation; it is compiled with -ffreestanding/-fno-builtin to prevent recursive compiler lowering. The real implementation passes 32,832 sanitizer cases across unaligned offsets and lengths 0–512, return-pointer checks, source preservation and surrounding destination guards. Its RV32IMC object has no undefined symbols. This source is available for the future firmware build; production firmware does not yet link it.

## Working RAM and stack

Baseline static RAM is 6,924 bytes, leaving 9,460 bytes before stack. Merely linking functions does not allocate their future instances. Measured target structure sizes are boot session28, ticket12, catalog112, mount28, page1468, page cache1536, selected release296 and controls view20 bytes. One of each totals 3,500 bytes. The current cached-page API requires distinct output/cache storage; do not eliminate the second page by assuming safe aliasing.

Together with one maximum 16KiB contiguous profile/recipe input buffer, this illustrative allocation is 26,808 bytes before stack, transport buffers, UI assets and other integration state. That cannot fit the current 16KiB RAM. The decoder currently expects an immutable contiguous buffer; compiling the view object alone does not pay for it. A smaller measured profile bound, a separately accessible memory window or a redesigned streaming decoder must be explicit alternatives rather than silent feature truncation.

Per-function stack reports are retained. Largest observed frame in these builds is 320 bytes for catalog mount_step, which calls helpers with their own frames (e.g. string_at144 bytes). These individual figures are not a whole-program high-water proof. Callback/transport stacks and recursion must be accounted for separately. All source hashes, tool commands, ELF hashes, capacity-link diagnostics and target layouts are in `research/companion/firmware-budget/review.json`.

## Next implementation decisions

1. A 32KiB ROM and 32KiB RAM probe is a reasonable **measured candidate**, not an approved resource allocation: current combined code would leave 11,441 ROM bytes and illustrative state would leave 5,960 RAM bytes before stack/other work. Map the actual synchronous ROM and byte-bank RAM inference and compare the combined fit before adopting the increase. Existing FPGA depths remain aw=12/16KiB. Do not enlarge the older combinational ROM implementation or assume raw bit counts predict M10K packing.
2. Preserve native Advanced functionality while reviewing duplicate legacy menu storage/code. Any memory reduction must retain behavior and be measured against this baseline; optional dead-code collection needs real integrated call roots, otherwise it creates misleading savings.
3. Add a guarded C runtime startup and prove it with actual PicoRV32 execution before launcher integration. Source review finds start.S currently sets sp and calls main without copying .data or clearing .bss. The current build has empty .data and 6,924 bytes of .bss; spram's reset input does not clear its memory. Some globals are initialized in main, but that is not a C-runtime guarantee and warm APF reset cannot assume power-up RAM contents. Record/test poisoned-RAM startup and reset, .data copy and .bss clearing, stack/data separation, exact reset vector and read/write acknowledgements. This is an explicit remaining gate, not a claim of observed Pocket failure.
4. Link the actual adapter and state objects only after those proofs; test configuration-load calls, transfer-error reads, cancellation/drain and independent guest hold. No APF Setup/Ready-to-Run wait on firmware assets. Font/palette/catalog failure must still allow recovery/native preparation.

No feature execution, memory expansion, timing closure or Pocket qualification follows from the successful diagnostic links. No new Quartus fit is started by this probe.

## Startup correction follow-up

The source-identified CRT gap is now corrected/tested; see [startup repair](FIRMWARE_STARTUP_REPAIR.md). Current native code14,137B, +boot14,649B, +catalog18,125B, +controls21,395B. The last two still fail production ROM link by1,741/5,011B. Original measured values above remain historical evidence. The32KiB ROM candidate would now leave11,373B before further adapter/render code. Static/state RAM figures remain unchanged; at least1KiB stack is now protected by the linker, while actual callback high-water remains open.

## Larger-memory experiment follow-up

A tested isolated32KiB ROM/RAM candidate is now being mapped; see [memory experiment](SUPERVISOR_MEMORY_CANDIDATE.md). Actual target typed allocations reproduce26,808B staticRAM and21,395B combined code. Upper-memory startup/alias negative controls pass, while inference/resource acceptance and integrated call paths remain pending. Production allocations stay16KiB.
