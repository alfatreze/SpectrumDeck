# SDRAM input capture relay

11 October 2026. Functional candidate; physical timing remains unqualified.

The completed 32 KiB fit has six failing falling-to-rising SDRAM data paths at Slow 85°C. The worst `read_data[1]` → `data[1]` path has −1.500 ns setup slack: 4.464 ns relationship, −0.988 ns skew and 4.846 ns data delay. It has zero combinational logic levels; 3.948 ns is the route from the input DDIO capture cell to the fabric publication register. Removing arithmetic or simplifying a mux would not explain a repair here. The predecessor report hash and physical node identities are recorded in `research/baseline-repair/sdram-capture-relay/predecessor-path.json`.

## RTL contract

Preserve the existing physical falling-edge `read_data` capture and the forwarded SDRAM clock waveform. Add a sixteen-bit falling-edge `read_transfer` register which receives the previous capture one full controller cycle later. The rising-edge `data` publication receives that relay. Extend the read completion shift register by one cycle, so the same captured word is published with `ready` one controller cycle later. CAS3, command timing, write completion and refresh policy are unchanged.

The relay samples continuously. Only the qualified publication updates `data`, preserving the cached word for the opposite-byte shortcut even after the external bus becomes idle. Reset clears the completion pipeline and pending requests and invalidates the shortcut; it need not reset physical capture data to prevent stale publication. Consumers still receive stable data before acknowledging ready. The added cycle is approximately 8.928 ns under the actual generated clock.

The new full-cycle route moves the input-cell routing cost out of the previous half-cycle path. A fabric relay-to-publication half-cycle path remains. This is a placement hypothesis requiring measurement, not a timing-closure claim. No PLL phase, I/O delay, false path or multicycle exception was changed.

## Verification

`python3 tools/test_sdram_vendor.py` passes 165 physical reads, 176 writes and 89 refreshes against the original bounded timing model. Coverage includes four banks, byte masks, row/column boundaries, sustained requests, idle refresh, held published data and opposite-byte shortcut, reset before capture and reset with relay/publication pending. Five deliberate regressions fail: CAS2, sampling the released bus at publication, omitting the relay completion delay, two-cycle activation and deferred idle refresh.

`python3 tools/test_ioctl_sdram.py` passes 3,589 physical byte writes through the actual extracted production IOCTL FSM, bridge RAM, memory mux and SDRAM controller. It covers initial readiness, ROM/media routing, block tails and completion drain; removing the readiness guard is detected. These are behavioral/ideal-pin tests, not vendor IP simulation or physical Pocket qualification. Source/tool hashes and outputs are preserved in `research/baseline-repair/sdram-capture-relay/`.

## Next gates

The ordinary timing audit requires three sixteen-bit banks and reports capture→relay and relay→publication setup and hold separately. A fresh map must confirm the actual retained register banks, clocks and input capture placement; fit must prove both stages at all four baseline and strict corners. Review completion latency through guest readers as well as IOCTL writes before deployment. External SDRAM I/O/board-delay qualification remains open. The frozen failed candidate stays intact, and production memory allocation remains 16 KiB.
