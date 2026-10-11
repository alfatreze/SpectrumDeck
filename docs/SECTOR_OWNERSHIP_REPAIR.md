# Sector request ownership repair

11 October 2026. Functional fixtures pass; the new revision is queued for isolated synthesis after the MMIO baseline fit/audits. No fitted timing or Pocket qualification is claimed.

## Finding

The extracted production sector block acknowledges both pending disk channels whenever `ioctl_download_req` is high. It does not check the selected slot and does not require a new download edge. `python3 tools/audit_sector_handshake.py` reproduces three defects against the preserved pre-repair block: a slot-1 download acknowledges simultaneous slot-1/slot-3 requests; a ROM-slot download acknowledges a pending disk request; and an already held download acknowledges a later request from another channel.

The two single-channel start/completion cases passed before repair. Controller read requests are injected: these are reproducible integration-logic defects, not complete u765/WD1793/virtual-SD simulations or hardware observations.

## Repair

`sector_request_port.sv` replaces that inline block in `core_top.sv`, with the actual production connections tested by extraction. It preserves rising-edge disk request capture, but accepts service only on a new supervisor download edge while no disk acknowledgement is active. Slot 1 services pending channel 0; slot 3 services pending channel 1. Other slots leave disk requests untouched. Servicing one channel preserves the other pending request. Completion remains indexed to the channel and requires an acknowledgement edge. APF local reset clears pending requests, acknowledgements and history through `guest_reset_n` in the system-clock domain.

No MMIO address or firmware register definition changed. LBA selection and the original firmware request-before-LBA-before-download ordering remain unchanged. Multi-bit related-clock inputs remain normally timed; no data-path timing exception was added. The audit now requires the ownership register collection and reports capture and consumer setup/hold paths for the next candidate.

## Verification and remaining limits

- Preserved pre-repair production logic reproduces all three ownership defects.
- Repaired production wiring passes delayed service, simultaneous channels, unrelated slots, held download, wrong-channel completion, 20 repeated sectors and reset with active/pending ownership.
- Verilator lint of the ownership module passes.
- Existing bridge/reset/controller/download/video/SAA/header/ROM-route fixture suite passes all 14 executions.

The first integrated fixture had a wrapper port-order mismatch, producing width warnings and a failed normal-download case. The wrapper was corrected to match the DUT port order; the final run passes without those warnings.

Full controller models, byte-buffer contents, APF transfer errors and Pocket hardware remain unqualified. The service requires a request to be pending before firmware starts its download, matching the existing polling sequence. Slot identity cannot distinguish two operations using the same slot: the single file-transfer owner must serialize mounting/reloading and disk service. Changing disk model or resetting a controller during an active transfer requires an explicit cancellation/ownership policy; this repair only establishes APF-reset clearing. Disk write servicing is outside this change.

## Build sequence

The running MMIO fit remains an unchanged timing baseline. Its constraints and RTL are not replaced mid-build, and its results cannot qualify this new revision. The new 193-input export is queued at `/tmp/spectrumdeck-sector-ownership-20261011.04gd1c4f`. It waits for the baseline fit/audit worker to exit, then runs map and post-map diagnostics only. A failed baseline worker permits this independent map to proceed after it has released resources; that outcome is recorded in queue status. The first queue wrapper had a nested-string escaping error and exited before synthesis; its corrected source was syntax-checked, restarted, and confirmed in `waiting-for-baseline-fit-audits` state.

Provenance, fixture results and input hashes are under `research/baseline-repair/sector-ownership-repair/`. Review the new mapped ownership/MMIO paths before selecting its fitted build. No assembly or deployment is queued.
