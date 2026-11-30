# Supervisor MMIO timing review

10 October 2026. The first step is a scoped fitted comparison, not an unverified read-bus pipeline. No MMIO hardware change or timing exception is introduced in this review.

## Current interface

PicoRV32 advances on the rising edge of `ce_7mp`. The core reads a combinational address mux containing ROM, local work RAM, OSD RAM and MMIO values. MMIO includes controller snapshots, machine/status fields, IOCTL state, disk/virtual-SD LBAs, pending sector requests, filename RAM and sector-buffer bytes. The existing supervisor-local ready equation toggles on valid transactions for mapped regions; read data must be correct at the accepted rising edge.

The completed hold revision's broad post-map supervisor report estimates −4.250 ns hold from u765 LBA into PicoRV32, with +5.940 ns estimated clock skew. Other reported paths include virtual-SD LBA and speed request. This is separate from the work-RAM clock repair. The earlier fitted candidate's worst Fast 0°C holds involved video and work RAM. Estimated skew alone is insufficient evidence for changing the MMIO interface; placement, routing and fitted clock insertion must be inspected on the scoped paths.

`ce_7mp` is high for one 112 MHz system interval and repeats every sixteen intervals. Its falling edge is approximately 8.93 ns after its rising edge, not 71.43 ns. A proposed “half-cycle” stage using its falling edge would therefore have the wrong capture window. `pix_clk` is the related 50% clock, but its edges coincide with system-clock edges; capturing live fast-domain MMIO there still requires real setup/hold review. Neither phase selection nor a generic synchronizer proves coherent multi-bit reads.

## Source contracts found in code

Firmware polls `DISK_BUFF_RD` and subsequently reads the corresponding disk/VHD LBA before starting `readSector`. The core latches sector-request bits from rising `sd_rd` and clears them when IOCTL download begins. u765 presents an LBA and sets its busy/request state together; virtual SD increments LBA after acknowledge release and can also replace it when parsing a new command. WD1793 exposes a combinational LBA selected from scan address or buffer address plus block offset; it has no `sd_lba` register to scope directly.

These observations guide the audit but do not prove a universal immutable payload until acknowledgement. Reset, cancellation, new commands and peripheral selection must be included in any eventual bundled-data proof. A timing exception cannot be justified by typical firmware polling speed.

## Queued fitted audit

`tools/run_mmio_timing_audit.py` reads the immutable fitted bridge/mailbox predecessor at `/tmp/spectrumdeck-bridge-repair-20261010.aBAr0R/attempt-3`. It writes only to a new, separate audit directory, hashes six source/constraint/firmware/fit-summary inputs and checks them again after execution. It does not rebuild, assemble or deploy the predecessor.

For each Fast/Slow × 0/85°C corner at 1100 mV, the audit reports setup and hold from u765 LBA, virtual-SD LBA, WD1793's actual backing registers and speed-request registers to PicoRV32. Required source/destination collections must be nonempty. Baseline and strict reports compare the original constraints with a separate SDC copy excluding all legacy multicycle lines; retained false paths and I/O gaps remain explicit limitations. Endpoint reports and clock coverage do not establish full timing sign-off.

The audit is serialized after the ROM-route synthesis/post-map job. Its separate output is `/tmp/spectrumdeck-mmio-audit-20261010.iwmeCD/reports`, driver 770496. The prepared WD1793 scope was corrected before execution to its combinational output's actual register drivers; script/Tcl identities and correction are recorded in `research/baseline-repair/mmio-review/vm-run.json`.

The predecessor has the original MMIO path and earlier work-RAM/controller wiring. Results can explain the estimate and expose constraint dependence; they do not qualify the latest source. The normal candidate audit now reports these MMIO scopes separately, so the next fitted candidate can be compared directly.

## Decision after results

If the scoped fitted paths pass with ordinary timing, preserve the interface and verify them again on the revised candidate. If fitted timing fails, design a qualified read-response capture with address/data/ready alignment and reset/cancellation behavior. Keep ROM/RAM handshake behavior explicit and independently verify changing status, sector requests, LBA selection, filenames and buffer bytes with the actual CPU. A stopped clock must not publish a stale response.

Do not add a broad MMIO multicycle or false-path exception, or infer coherence from individual bit synchronizers. Any repair needs measured timing and peripheral/firmware regressions. All-corner current-candidate timing, the remaining CPU/tape/audio/disk exception review, active external I/O classification and actual Pocket validation remain release gates.
