# Claude audit review and revised fit strategy

11 October 2026. Review of the supplied audit against source, the pinned Analogue Pocket skill, verified mapped reports and the live VM. This changes the investigation plan, not frozen FPGA inputs or timing constraints. No Pocket behavior has been qualified.

## Decision

Keep the current combined PLL/OSD diagnostic fit running. Make the dedicated 7 MHz PLL supervisor island the selected experimental architecture, with ordinary timing on remaining related-clock interfaces. Prepare a separate companion-only diagnostic target so APF/runtime assumptions can reach hardware independently of inherited Spectrum timing recovery. Do not add the proposed whole-supervisor asynchronous group, migrate video incidentally, or use a negative-slack board experiment as a release qualification.

Claude correctly identifies the fabric-derived supervisor clock as a structural problem and the long feedback loop as a project risk. Its source snapshot misses work already in the frozen fit. It also conflates several independent endpoint classes and overstates the persistence evidence.

## Current evidence, rather than the source snapshot alone

| Candidate | Identity / evidence | Meaning |
|---|---|---|
| Previous physically fitted 32 KiB candidate | `/tmp/spectrumdeck-memory32k-20261011.sfj5h898`; retained VM database | Failed setup timing; useful physical reference, not the current design |
| Mapped PLL supervisor candidate | `/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf`; 203 verified inputs | Generated and mapped 112/56/7 MHz, zero-phase, 50% duty outputs; actual supervisor consumers traced |
| Current frozen PLL plus OSD candidate | `/tmp/spectrumdeck-supervisor-osd-map-20261011.03zlfgns`; 204 verified inputs; worker 822556, fitter 822579 | Fit started 18:54:37 UTC; healthy at approximately 50 minutes, 99.9% CPU. No physical result yet |

The current fit already contains the dedicated supervisor PLL output, CPU-domain MMIO capture, SDRAM relay and CPU-owned OSD port. Production source defaults remain separate from this isolated experiment. The 3–6 hour estimate includes STA and four-corner audits; it is a range based on earlier measured runs, not a completion deadline. VM free space was 1066 MiB at this check. Retain the 1 GiB launch guard before another job.

Verified mapped evidence lives in `research/companion/supervisor-osd-port/`: `map-review.json`, `supplement-review.json`, `register-clock-review.json`, `functional-review.json`, `native-graphics-review.json` and `fit-readiness.json`. The inventory reconciles 17,787 logical timing registers, including 3,522 supervisor-clock keepers, 106 OSD adapter registers and 48 RAM port-A registers on 7 MHz; 16 RAM port-B registers retain the pixel clock. APF non-mailbox logic retains clk_74a. Logical inventory counts are not fitted resource counts.

## Claim-by-claim assessment

| Audit recommendation | Assessment and correction |
|---|---|
| Independent companion; guest held until Play; catalog cannot gate APF Ready-to-Run | Agree. Preserve Reset Exit, runtime deferred-load completion and separate guest permission. See BOOT_SESSION.md. |
| Select a dedicated PLL supervisor output | Agree; already generated, mapped, functionally exercised and included in the active fit. Do not restart the same experiment. Physical benefit remains unproved. |
| Most remaining failures share the fabric-clock root cause | Only partly. Supervisor-to-fast skew is structural, but the strict T80 IR→IncDecZ path is entirely 112 MHz; sound control crosses falling to rising 56 MHz; SAA mixer logic is also separate. The OSD port additionally had an address/read-latency defect. |
| Remove every posedge ce_7mp user, including video | Defer video to an isolated experiment. Keeping 32 video staging registers on the original generated waveform preserves guest cadence and capture ordering. A pixel-clock or enable rewrite needs reset, edge-order, sync and frame-equivalence tests and fitted timing evidence. |
| Put the supervisor into an asynchronous group after migration | Do not adopt now. Outputs share the main PLL and deterministic phase. Some ordinary MMIO/memory/control handoffs still depend on that relationship. A deliberately phase-independent protocol is possible, but must be proved for every crossing, including reset and stalled clocks. Clock grouping is not a skew repair. |
| Keep 20 ns held-payload max-delay constraints alongside the async group | Requires exception-interaction proof. Clock groups cut inter-group paths like false paths; merely retaining a max-delay line does not show it remains effective. Verify installed Lite/Standard precedence, effective exceptions and bounded paths before any change. Do not transplant Pro-version behavior. |
| Freeze inputs and use cheap map gates | Agree. Maintain one manifest per physical candidate, continue independent host work, and avoid changing that candidate while fitting. All-corner map estimates filter topology, not physical hold closure. |
| Change fitter effort or sweep seeds | Defer. Runtime cannot be attributed solely to negative slack; resources, routing and VM performance also contribute. Other projects' runtime/seed spread is context, not a SpectrumDeck threshold. Consider a bounded seed experiment only after structural issues, constraints and coverage are trustworthy. |
| Companion-only diagnostic core | Best addition to the plan. Specify a bounded target first; closure and area savings are hypotheses until mapped/fitted. It isolates APF/UI services but cannot by itself prove integrated guest isolation. |
| Test a small negative-slack bitstream to calibrate margin | Reject as an acceptance strategy. A boot observation cannot establish worst-corner timing, voltage/temperature tolerance or gameplay reliability. Maintain timing/safety gates before assembly or deployment. |
| Treat flush as unproven | Agree. Current skill KB-032 is community-reported, low-confidence, one core/unit, unknown firmware/framework; it does not prove general command failure. Test the actual bridge FSM and slot configuration. |
| Replace presets with a validated 64-byte persist record | Too strong. KB-035 is a single-device community observation, not a product guarantee or documented 64-byte capacity limit. A 16-variable encoding appeared on Quit, with signed-value handling and visible sliders. It cannot carry arbitrary per-title overrides and is not power-loss durability. |
| Renderer memory/port discipline | Agree in principle. Prefer explicit registered memory accesses, bounded buffers and pipelined arithmetic if needed. Physical memory packing and per-entity ALMs must come from the current fit; older headroom and another design's 6500-ALM incident are not current budgets. |

Intel's [TimeQuest clock-group documentation](https://resources.altera.com/quartushelp/17.0/analyze/sta/sta_db_set_clock_groups.htm) describes asynchronous groups as unrelated ideal sources and inter-group cuts as equivalent to false paths. The decision here also rests on actual PLL clock ownership and source-level handoffs, not just that general description.

## Better sequence for convergence

1. **Finish the active physical experiment.** Retrieve and hash selective reports and all 204 inputs. Compare predecessor versus current physical clock skew, supervisor transfers, OSD read/write paths and real RAM packing. Inspect four baseline and strict corners: setup, hold, recovery, removal and pulse width, plus coverage. No assembly follows a successful fit exit alone.
2. **Prepare the companion-only target in parallel with waiting.** Use the bounded contract in COMPANION_DIAGNOSTIC_TARGET.md. Keep it a separate build configuration with an explicit module/resource manifest. It is a hardware test vehicle, not a second shipping core or cross-core game launcher.
3. **Separate inherited guest issues from companion issues.** For T80, prove earliest sensitized IR→IncDecZ capture through reset and snapshot restore; normal CEN alternation alone is insufficient. For JT12, treat falling→rising control as a real half-cycle transfer and preserve audio sequencing. For SAA, inspect mixer arithmetic and reset capture independently. For TAP/u765, retain cancellation/control timing while evaluating narrowly proved data paths.
4. **Choose the next change from physical evidence.** Repair logic or interfaces where ordinary timing is required. Admit a data-pin-only multicycle only after source stability, earliest capture, reset behavior, exact node scope and hold pairing are demonstrated. The strict audit is a diagnostic removal of legacy multicycles, not a requirement to pretend legitimate enabled logic captures every 112 MHz edge. Retained false paths and I/O gaps mean strict success alone would still not be signoff.
5. **Close external I/O requirements.** Classify the 28 input and 214 output delay gaps as inactive/static or provide defensible active timing requirements. Preserve APF constraints. Do not close the headline setup number while leaving functional interfaces unreviewed.
6. **Fit one frozen corrective candidate.** Map/clock/endpoint/resource review and functional regressions first; recheck disk capacity, report a measured estimate and retain the same 30-minute monitor. No seed-only retry while architectural or constraint defects remain.
7. **Qualify hardware in two scopes.** First the independently timing-qualified diagnostic target, then the timing-qualified integrated core with the required guest/title/video/audio matrix. Record Pocket firmware, core framework, SD card and input hashes. Actual device access is still needed.

## Persistence experiment and product behavior

Keep the A/B override-file design as the intended durable product path, explicitly gated on real writes/flush/restart and interruption testing. Readback verifies contents, not necessarily media durability. Test 0184 completion/error and 0188 acknowledgment with a correctly configured nonvolatile slot, a nonzero size-table entry and the actual bridge ownership FSM. Log command acceptance, result, timeout and subsequent command availability; an unanswered command must not let software blindly issue another command onto an occupied bridge.

Evaluate interact persistence separately for small preferences or a diagnostic record. Validate signed-word encoding, visible settings behavior, Quit versus power removal, firmware-specific file location and restore timing. Do not silently truncate full control presets to 64 bytes. A shutdown nonvolatile path likewise needs its own test; it is not automatically a proven substitute.

Until a durable path passes, retain session edits and desktop-managed SD presets, show “Session only”, keep verified-persistence capability unset and never report “Saved” from command completion or readback alone. The original R04 persistence requirement remains a release gate.

## What stays unchanged

Frozen fit inputs, ordinary SDC handoffs, guest/video cadence, APF clk_74a, failed evidence, generated-IP provenance and all archived databases. No new fit, blanket clock cut, assembly or deployment is authorized by this review alone. Faster supervisor clocks and rich renderer expansion remain measured follow-on experiments, after this 7 MHz equivalence pass.
