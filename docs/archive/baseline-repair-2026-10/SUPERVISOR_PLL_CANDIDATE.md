# Integrated supervisor PLL diagnostic candidate

11 October 2026. Prepared and functionally tested; first map failed on generated QIP recursion; separate recovery map launched15:44UTC, not fitted.

The new203-input export combines the verified32KiB resource experiment, CPU-domain MMIO capture, SDRAM relay and officially generated112/56/7MHz main PLL. The full supervisor island uses the third output; the guest enable divider and video presentation retain `ce_7mp`. Its QSF uses the generated PLL QIP and removes the old main-PLL simulation SIP. Core-local SDC remains byte-identical to the base. The former PLL source files remain unused export inputs for provenance; their QIP is no longer selected. Generated IP remains subject to Altera terms.

`tools/prepare_memory_candidate.py --label supervisor-pll-base` creates separate archive/evidence paths and refuses reuse of an existing non-default evidence label. It compiled the21395-byte combined image, verified26808-byte static RAM allocation/stack-overlap rejection, and reran actual PicoRV32 cold/warm/interrupt CRT checks plus the truncated-RAM negative. This still allocates illustrative companion state; native main does not call the companion modules. Production remains16KiB.

`tools/prepare_supervisor_pll_candidate.py` verifies every base input and generated PLL output before copying into a new directory. It applies guarded clock migration and QIP changes, writes a new archive/manifest and verifies the base again. Exact directories, archive/tool/source hashes are in `research/companion/supervisor-pll/preparation.json`; the earlier frozen VM candidates and memory preparation/archive are preserved.

## Functional preflight

Tests run against the candidate's actual extracted top-level IOCTL/memory/video adapters and candidate RTL. Fourteen mailbox/adapter/reset/controller/video/SAA/snapshot/ROM-route cases pass, including301coherent mailbox transfers,16reset cancellation points,100bridge commands and20actual APF read48 commands with short/final blocks and errors. Real dual-clock bridge RAM/buffer ordering passes. The integrated actual IOCTL→SDRAM fixture passes3589physical byte writes with the proposed50%supervisor waveform, startup readiness, ROM/media routing, tails and completion drain; removing its RAM-ready guard is detected.

The runner initially exposed two fixture issues. After migration, the generic clk_pico anchor matched other supervisor write blocks, so extraction now requires one matching clock block after the bridge_wstrb declaration. A legacy SDRAM fixture's fixed13000-clock startup wait was shorter than the corrected controller's startup pause; it now waits for both actual controller-ready outputs. Earlier failures are preserved by log hash in `functional-preflight.json`. Neither was concealed by a timing exception or a production-controller change.

The test inputs/fixtures are copied outside the immutable synthesis manifest and separately hashed. All203 synthesis inputs were verified unchanged after testing. These simulations inject clocks and APF responses; they do not execute the generated vendor PLL or simulate a placed top-level clock tree. Their timing, analog/metastability, physical board and actual Pocket limits remain explicit.

## Remaining gates

Review actual PLL clock names, frequency/phase/duty and all migrated consumer clock pins after mapping. Keep APF bridge on clk_74a and guest/video clocks in their existing cadence; verify local reset release and all ordinary related-clock handoffs. Revisit strict SAA/CPU and SDRAM consumer endpoints before selecting a combined fit. No hierarchy-wide timing exception was added.

Older completed MMIO and bridge candidates have now been completely preserved on the host under ignored `build/vm-preserved`: every file hash/size, directory/file/link type, permission mode and symlink target was verified before recovering their VM copies. The current fitted database remains available. See `research/companion/supervisor-pll/vm-preservation-review.json` for archive hashes and restoration locations. VM free space rose from949MiB to1331MiB, passing the unchanged1GiB guard.

The immutable203-input map/post-map worker813446 launched15:20:13UTC in `/tmp/spectrumdeck-supervisor-pll-map-20261011.qum7mdu_`; job identity is `research/companion/supervisor-pll/map-worker.json`. Its pre-launch estimate remains15–25minutes from prior measured maps. Review the new third PLL output and every migrated consumer separately from the generic legacy-clock gate. Fit requires a new estimate after map/preflights, including latest3h13m fit plus about21m STA/audits and prior placement variability. No assembly or deployment until timing/safety/device gates pass.

## Generated QIP packaging recovery

The first map stopped after11.21seconds with Error125093: the officially generated QIP contains a self-include. Its203 inputs and retrieved failure logs remain preserved and hash-verified. A separate immutable export removes precisely that one QIP assignment. Missing/duplicate self-include guards pass; all RTL, firmware and SDC bytes remain unchanged, so the earlier functional preflight applies to those same inputs. Generated IP remains subject to its vendor license.

Recovery map worker814524 started15:44:21UTC in `/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf`, with the same pre-launch15–25minute map estimate. See `research/companion/supervisor-pll-qip-recovery/` and `tools/prepare_supervisor_qip_recovery.py`. Continue the full clock/endpoint gates above; this packaging repair provides no timing qualification.

## Completed map review

Recovery map and standard clock gate completed16:02:36UTC,18m15s total. All96 retrieved report hashes and203 inputs verified; the QSF has only a reviewed LAST_QUARTUS_VERSION update. The three main PLL outputs have the requested112/56/7MHz, zero-phase50% waveforms. Inferred resources:15049 registers,1575008 memory bits,14 DSP,2 PLL; ROM/work-RAM shapes remain8192×32 andfour8192×8. Physical block packing is not measured until fit.

The repaired MMIO response path estimates+130.793ns setup and fast→CPU capture+7.891ns; the new SDRAM relay estimates+7.812ns. Remaining negative global/supervisor/consumer setup and several hold estimates mean this is not closure. A separate strict/proposed CPU/disk/TAP post-map audit started16:17:23UTC. Every migrated consumer's actual clock identity, strict SAA/supervisor/memory endpoints and all-corner fitted timing remain gates. See `research/companion/supervisor-pll-qip-recovery/map-review.json` and `enabled-review-worker.json`.
