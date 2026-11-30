# Guest reset and controller crossing repair

10 October 2026. This source revision follows the completed bridge/mailbox/lookup candidate. Its simulation, synthesis and post-map clock/endpoint gate pass. This source revision has not been fitted.

## Evidence driving the changes

The archived attempt-3 completed all four standard timing corners. Worst setup is −4.066 ns at Slow 1100 mV 0°C; worst hold is −0.045 ns at Fast 1100 mV 0°C. Recovery and removal are positive in every reported corner. It remains a failing diagnostic build.

The Slow 85°C detailed setup report identifies:

| Path | Slack | Action |
|---|---:|---|
| APF `reset_n` → `vhd_en` on `clk_sys` | −3.766 ns | Use a local guest-domain reset release |
| Controller key → first `cont1_s` synchronizer stage | −3.713 ns worst | Transfer coherent button snapshots through a bounded mailbox |
| Supervisor IOCTL address/control → SDRAM address/bank | −3.141 ns and other failures | Review matched payload/control/strobe staging before next fit |

Command mailbox setup/hold is +12.678/+1.967 ns and status mailbox +14.776/+0.567 ns at Slow 85°C. Focused Slow 0°C/Fast 0°C reports are queued after the strict exception comparison. These positive default-corner values do not establish all-corner closure.

## Guest reset

`guest_release` uses the existing asynchronous-assert, three-local-edge-release module on `clk_sys`. The MMC `vhd_en` consumer uses its output rather than raw APF reset. Clearing this synchronous consumer requires a running guest clock, as before; reset release cannot escape a stopped clock. Existing Spectrum reset and clock-enable behavior are retained.

The test extracts the actual MMC block from `core_top.sv` and checks three-edge release, mount detection, MMC mode selection through a guest reset, and 20 stopped-clock reset/remount sequences. The SDC now requires four preserved reset-release chains, including the controller source chain: 12 registers exactly. Only raw reset → release-chain endpoints receive the asynchronous exception.

## Coherent controller snapshot

`controller_snapshot` replaces the 16 independent bit synchronizers. It sends a changed controller word through `cdc_mailbox`, remembers the accepted source level, and publishes the complete destination word together. Existing guest and supervisor button consumers use this registered word. No second-controller support is added by this repair; the upstream core only consumes the first controller here.

The APF `io_pad_controller.v` receive engine has `BITLEN=60`. Each bit passes through at least 51 source-clock edges before waiting for the next edge; a 32-bit word therefore takes at least 1,632 edges. The normal poll interval is 65,536 source edges. At the supported 74.25 MHz source / 7 MHz receiving clocks, a handoff has a conservative bound below 120 source edges, including request synchronization, settling, consumption and returned acknowledgement. This is well inside even one received-word interval, without relying solely on the nominal poll interval. The simulation uses a conservative clock ratio and tests 300 words, chords and one-word press/release sequences.

With running clocks, each source word is held long enough to be delivered without coalescing a received tap. If the receiving clock stops, the in-flight word remains stable and later changes converge to the latest level after restart; intervening taps cannot be reconstructed. SpectrumDeck pauses guest enables rather than stopping this supervisor clock. Reset neutralizes the published buttons, then restores still-held source buttons through a new transfer.

The controller mailbox uses the existing 20 ns maximum / 0 ns minimum held-payload bounds. Only request/acknowledgement toggles to first synchronizer stages are excepted. All other local logic and related clocks remain normally timed. Synthesis must prove these endpoints survive and fitted reports must verify the bounds.

## Next download repair

Keep the supervisor IOCTL state machine and bridge RAM address in their current domain. Inventory every fast-domain consumer: ROM/tape SDRAM mux, snapshot loader, tape end-size/mode, DivMMC and disk buffers. Register the complete related-clock payload and controls together, with write strobes aligned to their address/data; retain explicit backpressure where a consumer requires it. A payload-only register could shift the address relative to the write, and a byte-only mailbox could miss final download-level/size changes.

Acceptance requires the actual IOCTL FSM connected to the proposed adapter and memory/snapshot consumers: first/last byte, address rollover, 1/1023/1024/1025-byte blocks, ROM versus tape destination, snapshot waits, reset, error and completion ordering. Inspect related-clock capture and downstream path timing without introducing broad false paths. Review guest bus ownership and final SDRAM write completion before releasing download state.

## Current execution and remaining gates

`research/baseline-repair/input-crossing-repair/` records the source hashes, seven fixture results and VM identity. The isolated VM revision is `/tmp/spectrumdeck-input-repair-20261010.rWA8gR`, driver PID 765680. It waits for the existing strict/corner audits, then performs synthesis and the post-map clock/mailbox endpoint gate only. A full fit is intentionally not queued while the known download repair remains open.

Still required: worst-corner hold endpoints, CPU/tape/audio/disk exception proofs, download repair, active external I/O timing classification, revised all-corner fit, and actual Pocket regression. No release bitstream has been assembled or deployed.

## Subsequent execution update

The strict and worst-corner audits completed, and PID 765680 completed map/post-map/clock coverage on the reset/controller revision at 19:29:09 UTC. Reports are archived under `research/baseline-repair/input-crossing-repair/map-evidence/`. No fitted resource claim follows from that synthesis result.

The download repair is now implemented and simulation tested; see [DOWNLOAD_PORT_REPAIR.md](DOWNLOAD_PORT_REPAIR.md). The combined new revision is running synthesis, not a full fit. Fast 0°C hold endpoints are video RGB→APF DDIO (−0.045 ns worst) and Pico RAM bypass→CPU read latch (−0.029 ns). The completed strict comparison exposes −6.426 ns CPU, −3.382 ns tape and −2.295 ns SAA1099 paths; individual enable/transfer proofs remain required.
