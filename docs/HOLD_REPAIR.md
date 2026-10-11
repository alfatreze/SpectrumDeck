# Video and supervisor work-RAM hold repair

10 October 2026. Both changes are simulation tested; the combined source is queued for synthesis after the preceding download revision. Fitted timing and Pocket behavior remain unqualified.

## Evidence

The earlier fitted Fast 1100 mV 0°C report has three video hold failures and one supervisor RAM hold failure. Worst video slack is −0.045 ns from `video_rgb_reg[9]` on `ce_7mp` to APF's DDIO low-input register on `pix_clk`. Clock skew is +0.705 ns with 0.940 ns data delay and a coincident-edge hold relationship. Work RAM bypass→PicoRV32 `mem_rdata_q[1]` is −0.029 ns from `clk_sys` to `ce_7mp`.

These are separate from the repaired bridge mailbox paths. They require clock-domain/phase review and new fitted evidence, not a broad hold exception.

## Complete video-word handoff

The existing formatter still updates RGB/DE/HS/VS on `ce_7mp`. Pixel and quadrature output clocks remain unchanged. New `video_handoff` captures the complete 27-bit word on the falling edge of `pix_clk` and drives APF's original DDIO inputs.

The formatter and DDIO input captures previously shared the pixel rising edge. The falling-edge stage samples the formatter halfway through its stable interval. At the next DDIO rising edge, it contains the same previous formatter word that the old DDIO input capture observed, while giving both sides a half-cycle timing window. All control signals move with RGB; moving RGB alone could misalign blanking and sync.

The fitted path explicitly reports a rising-edge low-input capture. The installed Quartus `cyclonev_ddio_out` atom also uses `clk` for both high/low input DFFs in its default clocking model. Its module checksum and location are in `research/baseline-repair/hold-repair/verification.json`; vendor source is not redistributed.

The test extracts the actual formatter from `core_top.sv`, reproduces the divider's edge relationship and varies upstream color, blanking and sync throughout 160,000 system edges. It compares all 27 bits at 10,000 pixel captures, representing 19,998 checked DDR halves after initial pipeline warm-up. This establishes logical capture equivalence under the inspected edge model. It does not simulate physical DDIO/pin delays or establish hardware timing.

No reset or frame-length behavior is added to the formatter. Initial unknown pipeline values are excluded from comparison; startup behavior still needs device validation. The audit requires 27 preserved staging registers and reports setup/hold into the stage and from it to consumers.

## Work RAM shares the supervisor clock

The four `spram` byte banks now use `clk_pico`, the same `ce_7mp` clock as PicoRV32. Previously they advanced at `clk_sys`, creating the fitted bypass-to-CPU crossing. RAM implementation, byte strobes, address decode, data wiring and CPU ready logic are retained. ROM remains on `clk_sys`; other OSD, filename and bridge RAM ports are unchanged.

The existing handshake leaves a read pending for at least one supervisor edge before acceptance. The local synchronous address capture uses that interval. Tests instantiate the actual PicoRV32 and original four `spram` banks in both clock configurations and compare every accepted address, byte strobe and read/write data value, plus cycle-by-cycle CPU-visible address/valid/trap/result/count.

The instruction probe checks word, byte and halfword stores/loads and multiplication. Real firmware startup reaches its first APF update request after 12,748 identical accepted transactions in both configurations: 54,400 cycles with varied waits and 51,185 with the production ready equation. These are startup checks, not a full library/guest run. RAM starts at zero in the harness; no hardware initialization change is implied.

## Verification and next gate

Nine mailbox/reset/download/video RTL fixtures, seven ROM/CPU/RAM cases, the archived-invalid-startup guard and the existing 50,000-comparison pause regression pass. The firmware initializer hash is unchanged. No new false path or multicycle constraint was added.

The immutable combined snapshot has 188 verified inputs. VM root `/tmp/spectrumdeck-hold-repair-20261010.5hKEvP`, driver PID 768341, queued 20:01:33 UTC. It waits for download synthesis/post-map validation, then runs synthesis and clock/video/supervisor/download endpoint checks only. No fit, assembly or deployment is queued.

Inspect inference and capture clocks, then close remaining scoped CPU/tape/audio/disk exception proofs before the next all-corner fit. Fitted results must show the repaired holds and all required internal setup/recovery/removal paths pass under reviewed constraints. External I/O classification and actual Pocket regression remain release gates.

## Completed synthesis review — 10 October 2026

Map/post-map clock coverage completed at 20:28:42 UTC: 14583 registers, 1312864 block-memory bits, 14 DSPs, two PLLs; ALMs unavailable. Required video staging and supervisor endpoints are present. Clock coverage has zero missing/multiple/invalid generated clocks. The reported video setup/hold estimates are positive (capture +67.964/+73.423 ns; output +70.138/+71.796 ns). These are post-map estimates rather than physical hold closure.

The broad supervisor input report has setup +0.482 ns and hold −4.250 ns. Worst estimated hold is u765 `sd_lba[1]` into PicoRV32 `reg_out[1]`, with +5.940 ns estimated clock skew; other paths include SD-card LBA and speed status. These are MMIO/status paths, separate from the repaired work-RAM clocking. Review their transfer contract and eventual fitted timing. Passing clock coverage does not clear timing or qualify the earlier work-RAM hold physically. Evidence and reviewed results are archived under the hold-repair folder.
