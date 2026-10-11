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

## Completed map and diagnostic fit decision

The map/clock audit completed08:20:28UTC in16m43s. All88 report hashes and199 inputs are reviewed; QSF changes are version metadata and newline encoding only. The five memory rows retain8192-word depths and expected widths. ROM is M10K; all four RAM rows are AUTO. Registers15,021, memory1,575,008bits,14DSP/2PLL; the memory delta is262,144bits. All8192 generated MIF words match the source initializer. This proves synthesis shape and initializer conversion, not physical block count or packing.

Strict/proposed data audit completes with199 unchanged inputs and43 verified reports. Strict lookup/arithmetic estimates pass, while index−1.901ns, CPUflags−7.595ns, diskseek−1.789ns and global setup/hold−10.248/−12.076ns remain unplaced. Proposed narrowdata rules produceCPU+1.333/disk+7.139ns without changing reset recovery/removal, but no production rule is adopted. Baseline/strict constraints will both be retained in the next fitted comparison.

A diagnostic fit is needed to measure physical resource use and the combined repaired design. Prior fits1h41–4h41, STA~33min and two audits~45min give a3–6hour elapsed estimate, with placement variability. Preflight prepares every required helper and two balanced all-corner Tcl scripts before fitting; no assembly command exists in this workflow. VM free1476MiB exceeds measured prior database107+18MiB, but free space remains monitored. The existing heartbeat changes to30minutes before launch. No timing, I/O, stack or device gate is waived by this experiment.

## Fitted capacity and standard STA — 12:45 UTC

Fit completed in **3h13m03s**, zero errors/11 warnings. Verified seven retrieved reports and all199 source hashes against the reviewed mapped input vector; the original export QSF difference is the already reviewed tool metadata change. `research/companion/memory32k/fit-stage-review.json` records evidence. Actual fitted supervisor ROM uses32 M10Ks; each of four AUTO RAM byte banks uses8 M10Ks andzero MLABs, for64 total. Whole core:14,173/18,480ALMs,15,996registers,202/308RAMblocks,1,575,008blockmemorybits,14DSP/2PLL. Lite25.1std fitter reports154actual retimed registers with retiming/duplication/combinational physical synthesis enabled.

Standard STA setup worst: Slow85C **−8.239ns**, Slow0C **−7.768ns**, Fast85C **−0.414ns**, Fast0C **+0.867ns**. Hold/recovery/removal/pulse-width minima are positive in all four standard summaries. Detailed baseline/strict endpoint audits remain active; standard summaries do not establish complete coverage or explain the failing paths. This candidate passes physical capacity, **fails standard setup timing**, and is not adopted into production or assembled/deployed. Diagnose actual endpoints and constraints before choosing a correction; no guessed exceptions or fit rerun.
