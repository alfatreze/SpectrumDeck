# Spectrum core investigation

Date: 10 October 2026. Upstream commit: `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b`. This report distinguishes source evidence, build evidence and hardware validation. No Pocket has been flashed or tested during this investigation.

## Implementation-stage correction (10 October 2026)

The earlier locally generated firmware ELF has `_start` at `0x274c`, while PicoRV32 resets at zero. Its ELF entry is zero and points at `make_upper`, not startup. The GNU-linker substitution used absolute object paths that did not match the linker script's `start*(.text)` ordering. **This diagnostic firmware/bitstream cannot be treated as a runnable upstream reproduction.** Resource/timing reports still describe that exact compiled input, but a corrected firmware baseline must be measured and hardware-tested. This finding does not establish a defect in upstream's distributed releases or normal LLD build.

The working fork now gives startup an explicit `.text.start` section, places it first, declares `ENTRY(_start)`, asserts the reset address at link time, and independently checks the ELF/symbol address before export. Corrected firmware is built with LLD and initializes the complete ROM. ROM equivalence, PicoRV32 load/store/multiply with wait states, and actual firmware reaching its guest-reset write pass in simulation. See `baseline-repair/` and `../IMPLEMENTATION_LOG.md`; Pocket/APF/guest regressions remain open. The original archive and its hashes are unchanged.

## Build baseline

The original project selects Cyclone V `5CEBA4F23C8`, top level `apf_top`, and documents Quartus 18.1. An existing local Ubuntu 22.04 VM has Quartus Lite 25.1std.0 Build 1129 with Cyclone V support. An isolated copy was compiled with `quartus_sh --flow compile ap_core`. The newer tool version makes this a migration baseline, rather than a reproduction with the original compiler.

The upstream checkout does not include the generated firmware image needed by the FPGA memories. Firmware was compiled with Homebrew LLVM Clang using upstream RISC-V flags (`rv32imc`, no relaxation), linked with the available GNU RISC-V linker using `system.ld` and `--no-relax`, and converted with LLVM objcopy and the upstream hex layout. The GNU linker substitutes for the upstream Makefile's LLD. All HDL files are unchanged; the only added build input is the generated `firmware.hex`. The pre-flow script regenerates build identification data.

Assembler **Critical Warning 127003** reports another absent upstream input: `keyboard.mif`, referenced by `core/osdram.v:107`. Quartus substitutes zero initialization for the 4 KB OSD memory. The inspected repository contains no such file. Firmware has OSD clearing/drawing routines, but hardware testing is still needed to establish whether the omitted initializer affects startup or keyboard display. Preserve this warning; restore the intended asset or explicitly specify a reviewed deterministic initialization before treating this as a release build.

Firmware allocation in this build:

| Region | Used | Allocated | Meaning |
|---|---:|---:|---|
| Code ROM | 14,035 bytes | 16,384 bytes | Approximately 85.7% used; substantial UI expansion needs a larger code store or a new runtime. |
| Static RAM (`.bss`) | 6,924 bytes | 16,384 bytes | Remaining space must also hold the stack and transient data; it is not all free application RAM. |

Local artifacts: `spectrumdeck-firmware.elf`, `.bin`, `.map`, and `firmware.hex` in this directory. Firmware hex SHA-256: `4e76176df1e54fcaec9e0fa9e91b5919122926c79367847cb0f696b2fa5eebc9`.

**Quartus status:** full compilation completed with exit code 0, zero errors and 301 warnings reported by the shell (299 in the full-compilation message), in 1 hour 51 minutes 50 seconds. `.sof` and `.rbf` files were generated. Multi-corner timing analysis reports a setup violation. Quartus considers the flow successful despite that critical warning: this is a diagnostic baseline, not a release-ready or timing-closed build. A compile alone does not prove gameplay correctness, safe pause, SD persistence, or Pocket display behavior.

Completed evidence is preserved under `quartus-baseline/`: synthesis/fitter/timing summaries and reports, assembler/EDA/flow reports, the full log, and diagnostic programming files. No programming file was deployed to a Pocket. The flow also warns about missing legacy references `sdram.tcl` and `core/diskram.qip`; review/clean those project references during reproducible-build work rather than treating a zero exit code as a warning-free baseline.

| Fitted resource | Used / available | Utilization |
|---|---:|---:|
| ALMs needed (Quartus metric) | 16,288 / 18,480 | 88% |
| ALMs occupied in actual placement | 17,147 / 18,480 | 93% |
| Partially/completely used LABs | 1,765 / 1,848 | 96% |
| Registers | 14,078 | — |
| Block-memory bits | 1,177,118 / 3,153,920 | 37% |
| RAM blocks | 160 / 308 | 52% |
| DSP blocks | 14 / 66 | 21% |
| PLLs | 2 / 4 | 50% |

Quartus's reported **ALMs needed** metric leaves **2,192 ALMs** before any companion additions. It includes estimates of recoverable packing; actual placement occupies 17,147 ALMs (93%), leaving only 1,333 physically unoccupied in this run, and touches 96% of LABs. Neither figure is a safe design budget or timing guarantee. RAM-block occupancy is higher than the raw bit percentage because allocations have granularity/packing costs. All 224 package user pins are assigned, but existing unused memory pins can be repurposed through their declared interfaces; 100% pin occupancy does not mean all attached memories are active. The synthesis estimate was 16,591 ALMs; use the fitted figures for planning.

### Final reported timing

Across the four reported process/temperature corners:

| Check | Worst slack (ns) | Result under the existing constraints |
|---|---:|---|
| Setup | **−0.250** | Violation: `pix_clk`, Slow 1100 mV 0°C; endpoint TNS −0.250 ns. |
| Hold | +0.065 | Positive reported slack. |
| Recovery | +11.606 | Positive reported slack. |
| Removal | +0.471 | Positive reported slack. |
| Minimum pulse width | +0.744 | Positive reported slack. |

The slow 85°C setup result was +0.036 ns, but the cold corner fails; do not use the earlier warm-corner result as the overall pass/fail assessment. TimeQuest emits **Critical Warning 332148: Timing requirements not met**. Its coverage summary also lists one unconstrained clock (`ce_7mp`), 28 unconstrained input ports and 87 unconstrained output ports. Some unused/external ports may warrant intentional exceptions, but each needs review rather than assuming every listed path is a functional failure or irrelevant.

Before integrating either companion, repair/justify the constraint set and missing OSD initializer, inspect the failing pixel-clock path, and obtain a baseline that meets timing across the required corners. Then compare the combined design with the same reviewed constraints. The observed build does not establish that upstream releases made with Quartus 18.1 have the same placement or violation.

## Source findings and implementation consequences

Line references below refer to the preserved source under `upstream-source/`.

### Supervisor startup and reset

`fpga/core/core_top.sv:1291` connects PicoRV32 reset to APF `reset_n`. Spectrum reset at line 464 is controlled separately by status/reset inputs. Firmware `main.c` asserts the machine reset status bit during initialization and later releases it after loading the ROM. This provides a practical seam for a supervisor that starts independently and keeps the Spectrum stopped.

The existing firmware still requires ROM loading before entering its main interaction loop. Move that requirement to the launch/native-boot adapter, so the library can render and explain missing ROMs without depending on them. Holding the complete APF package in reset would stop the supervisor too.

PicoRV32 uses `ce_7mp` as a clock (`core_top.sv:1296`), rather than a separate independent PLL output. The explicit `ce_7mp` clock declaration in `core_constraints.sdc:16` is commented out; other pixel/ULA clocks are declared, and the file contains extensive multicycle/false-path exceptions. A replacement CPU clock/reset arrangement needs a clock-domain and timing-constraint audit; connecting a larger runtime to that wire without review is insufficient. Inspect TimeQuest clock coverage and exceptions before treating a timing pass as complete evidence.

The actual fitter emits **Warning 332060**: `core_top:ic|ce_7mp` was determined to be a clock but has no associated clock assignment (with `ioctl_wr` given as an affected register). It also reports overwritten pixel/CPU clock definitions. `ap_core.qsf:846` loads `core_constraints.sdc`, while `apf_constraints.sdc:20` also reads that file; this explains the duplicate definitions when both are included. This confirms a constraint-coverage issue in the newer-toolchain baseline; fixing it and rerunning timing is an implementation prerequisite.

TimeQuest also reports a 0.860 fraction of recognized synchronizer chains for which MTBF could not be calculated. This does not demonstrate that those chains fail; it limits what the analysis establishes. Review actual crossings, clock definitions, synchronizer recognition and any missing timing/activity inputs before expanding the supervisor.

### Video independence

The OSD is 256×128 and one bit per pixel, with approximately 4 KB of bitmap storage. Its addressing/placement depends on ULA scan coordinates, and the output blends white UI pixels with a dimmed Spectrum image (`core_top.sv:1183` onwards). It cannot display the proposed color cover library as written.

The ULA's horizontal/vertical counter updates (`ula.sv:121` onwards) are not gated by its reset input; this supports a smaller first spike that retains ULA timing while holding the CPU/machine reset. It does not mean the Spectrum executes library software. Machine-model changes can change those timings, so the supervisor still needs an explicit stable startup mode and frame-boundary transitions.

Either retain that scanout timing generator while the Z80 is stopped, or add independent UI scanout and a boundary-safe output mux/compositor. Explicitly test startup with the machine held in reset: source inspection does not establish valid video through every guest reset/configuration condition. Library scanout and live overlay can share a renderer, but have different lifecycle requirements.

### Memory route with lower contention

`core_top.sv:276–286` ties CRAM1 inactive; lines 298–303 tie SRAM inactive. CRAM0 is already used by General Sound through `core/psram.sv`. The official [Pocket external-hardware documentation](https://www.analogue.co/developer/docs/openfpga/external-hardware) specifies two 16 MB PSRAM banks, 256 KB SRAM and 64 MB SDRAM. The existing source comment describing SRAM capacity should not override the documented hardware capacity.

The unused SRAM/CRAM1 interfaces are promising dedicated companion memory candidates. The QSF assigns their address/data signals to distinct pins from Spectrum SDRAM; this is not merely a spare address region on the same data bus. At 320×240, an 8-bit indexed framebuffer is 76,800 bytes; two such buffers occupy 153,600 bytes before palette, queues and other data. This nominally fits 256 KB SRAM. A 16-bit framebuffer is 153,600 bytes and double buffering would exceed SRAM. CRAM1 could store artwork, catalog pages or software, subject to a measured controller and bandwidth budget. These calculations establish capacity only, not usable performance.

The existing SDRAM path serves the Spectrum and loader through a single requester interface. Its controller uses single-word bursts. Runtime framebuffer DMA cannot simply be attached to it: it needs arbitration/controller changes with guaranteed guest service. Prefer evaluating dedicated companion memory before sharing the game SDRAM. Retain General Sound's existing memory ownership.

### Input ownership and controls

The existing matrix injection supports simultaneous mapped keys and is a useful adapter seam. Keyboard-controller input is suppressed by `osd_active` (`core_top.sv:1968`), while Kempston input is suppressed by `vkb_state` (`:1931`). A new UI must apply one consistent ownership policy to every input route and release held keys on transitions. This is a source-level observation, not a reproduced gameplay failure.

Use a reserved escape action, controller-visible virtual action tray, toggle/hold/pulse semantics and per-release presets. Pocket has no touchscreen: additional on-screen controls must be selected with physical controls or mapped to chords/layers; drawing a button does not create another independently pressable physical input.

### Pause and save states

There are distinct pause mechanisms. The function-key pause path gates CPU and some tape/disk enables (`core_top.sv:408` onwards); firmware's `0xE8` register drives a separate Z80 pause request (`:1555`). Neither is evidence of a complete synchronized machine freeze. Review ULA, audio, timers, disk/tape and General Sound interactions before advertising a safe pause menu.

APF save-state wires exist near line 2606, but their presence does not implement capture/restore. Upstream declares sleep unsupported and documents save states as future work. Resume/rewind require a separate full-state design, including peripheral state and media position; snapshot loading alone is not that design.

### File services and persistent data

Existing firmware provides useful APF file/media loading services, but its blocking waits need timeout/error/cancel handling for a consumer-facing launcher. Per-file CFG groundwork includes commented write code, so persistent presets still need implementation and interruption testing.

APF target file operations must use the documented slots and paths. Do not assume arbitrary SD directory enumeration, network access on Pocket, filesystem rename, or automatic cross-core handoff. The desktop compiler/Pocket Sync plugin should enumerate and publish the full catalog; the core streams bounded records and precompiled artwork. Persist user overrides through validated A/B generations after testing actual write/flush behavior.

## Architecture decision after baseline review

The synthesis hierarchy reveals a useful optimization candidate: the 16 KB firmware ROM maps to **2,210 combinational ALUTs and zero block-memory bits** in this build. `sprom.v` registers the address and reads the array combinationally. Evaluate an explicitly synchronous embedded-ROM implementation with verified CPU handshake/latency; do not assume a style annotation alone will change inference or preserve behavior. Recovering this logic could benefit either companion route without removing Spectrum features.

Other substantial pre-fit contributors include the existing PicoRV32 (2,651 ALUTs), smart tape subsystem (2,520), TurboSound (4,006), and General Sound (1,992 ALUTs plus 524,288 embedded-memory bits). These are hierarchical ALUT counts, not fitted ALM counts; they must not be summed with descendant rows or treated as direct savings estimates. Optional lean hardware variants may be considered after measuring, with explicit compatibility differences rather than silently dropping peripherals.

Start with a purpose-built companion spike using an independent supervisor lifecycle and dedicated UI memory. The firmware size and available memory interfaces strengthen this direction, but a fitted resource report and actual memory/video tests are still required.

Evaluate an openfpgaOS-derived companion as a separate measured configuration with the same Spectrum adapter. Compare post-fit ALMs, registers, embedded RAM, timing, external-memory bandwidth and launch latency. A baseline Spectrum compilation cannot establish the cost of the runtime. Do not infer that two separately fitting cores will fit together, or that spare logic guarantees timing closure.

Required hardware gates: independent library without ROM; no guest instructions before launch; valid UI video through guest reset; reliable snapshot/tape launch; consistent input suppression; safe profile persistence; gameplay/audio regression. The detailed product plan is in `../SPECTRUMDECK_PLAN.md`.

## First integration experiment

Expose the same bounded machine adapter to either companion implementation:

1. Hold/release guest reset, with supervisor reset separate.
2. Select machine configuration and load the required ROM/media through existing services.
3. Report phase, success/error and whether cancellation is safe.
4. Transfer controller ownership and inject/release the complete keyboard/joystick state.
5. Choose library/game/composited pixels at a frame boundary.
6. Request a qualified pause, or explicitly report that only live overlay is available.

The smallest experiment should retain the existing soft CPU/media services, add a simple indexed-color renderer with a dedicated external-memory controller, and display a precompiled 20-title catalog while the Spectrum reset remains asserted. Launch one redistributable snapshot and one verified tape recipe, then exercise native Advanced boot and return to the library. This tests the architecture without first importing a general-purpose runtime. Measure this fitted configuration before comparing it with an openfpgaOS-derived variant.

## Review handoff

The recovered evidence now supports selecting the compact existing-supervisor companion for implementation, subject to timing/resource/hardware gates; see [TECHNICAL_SPEC.md](../TECHNICAL_SPEC.md). The archive also contains the generated simulation netlist/settings and final project/build inputs; its recursive SHA256SUMS covers 18 files. This is evidence recovery, not a new successful timing-closed build.
