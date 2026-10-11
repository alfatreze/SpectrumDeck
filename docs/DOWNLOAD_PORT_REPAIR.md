# Registered guest download port

10 October 2026. Implemented and simulation tested; synthesis/post-map analysis is running. Fitted timing and Pocket regression remain open.

## Problem and change

The prior fitted candidate routes supervisor `ioctl_addr` through the ROM address offset/memory mux into SDRAM bank/address registers. Slow 85°C setup is −3.141 ns on one such path. Raw download and write controls also cross into fast-domain consumers, while only the snapshot write pulse was locally registered.

`ioctl_guest_port` captures download level, write level, 32-bit address, byte data, 16-bit dataslot ID and 8-bit index on one `clk_sys` edge. It produces the held write level plus a pulse on the captured source write's rising edge. The payload and pulse agree on the same transfer. Reset clears all outputs and suppresses stale writes.

This is a related-clock pipeline, not an asynchronous mailbox. `ce_7mp` derives from `clk_sys` with a 16:1 relationship. Every source-to-capture path remains subject to ordinary setup/hold timing. There are no new download exceptions. The source prepares data before raising the write level, holds the write for two supervisor edges and advances the address after lowering it; wait stalls may extend that interval.

## Consumer wiring

| Consumer | Registered values used |
|---|---|
| Guest bus request | Download level, keeping the original bus ownership mechanism |
| ROM SDRAM write path | ID/download selection, address offset, data and held write level |
| Tape SDRAM write path | Address, data, held write level and download-derived ownership |
| Snapshot loader | Download/index routing, address/data, single-cycle pulse and SNA mode |
| Tape loader | Download/index routing, final address as size and format mode |
| DivMMC, WD1793 and u765 buffers | Address/data, held write level and index selection |
| Fast-domain disk configuration/ack routing | Registered index |

Supervisor MMIO and the IOCTL source FSM retain their original source signals. Bridge RAM byte addressing remains unchanged. The existing snapshot wait feeds the source FSM; it is not redefined as mailbox acknowledgement. `load_addr` retains its fast-domain address-offset stage, which settles well before the held write begins in tested sequences.

## Verification

`python3 tools/test_bridge_mailboxes.py` passes eight fixtures. The added test uses the actual extracted IOCTL FSM at the 16:1 clock relationship, the actual guest-memory mux and the real SDRAM controller FSM. Independent byte/address counters verify both original and pipelined SDRAM command traces, ROM/tape destination offsets, block/word boundaries, held-write stalls, APF errors, final download/size propagation and reset cancellation of port outputs.

The real snapshot decoders also receive original and pipelined streams. Synthetic partial Z80 and SNA images produce equal final register values and memory-write traces, with a simulated 24-fast-edge memory wait. These fixtures are regression evidence for the handoff; they do not qualify complete playable snapshots, compressed images, every machine model or physical memory timing. The SDRAM mux fixture holds other guest masters idle, while snapshot decoding is checked separately.

Icarus compatibility wrappers reorder declarations, declare procedural output variables explicitly and expose SDRAM's procedural bidirectional driver through a resolved net. The original controller/decoder state machines are retained. The vendor SDRAM clock-output primitive is stubbed; physical I/O timing is not simulated. No synthesized SDRAM or snapshot source was changed by these wrappers.

The existing pause regression passes 50,000 guest-enable comparisons across five modes. Firmware and guest frequency/enables are unchanged. Verification hashes and limitations are archived under `research/baseline-repair/download-port-repair/`.

## Build and remaining work

The immutable combined source snapshot has 187 verified inputs. VM root: `/tmp/spectrumdeck-download-repair-20261010.RkUaFz`, driver PID 767626, started 19:54:09 UTC. It runs synthesis and post-map checks only. The audit now separately reports setup/hold into the port and from the port to guest consumers, while checking controller/bridge mailbox and clock coverage.

Review capture/downstream paths before the next full fit. Remaining fitted Fast 0°C hold offenders in the previous candidate are video output DDIO (−0.045 ns) and Pico RAM bypass→CPU read capture (−0.029 ns). The completed strict comparison exposes CPU/tape/audio setup paths needing scoped enable/transfer proofs. External I/O classification, reviewed all-corner timing and actual Pocket compatibility remain release gates.

## Completed synthesis review — 10 October 2026

Map and post-map clock coverage completed at 20:11:17 UTC. The design has 14,556 synthesized registers, 1,312,864 block-memory bits, 14 DSPs and two PLLs; ALM utilization is unavailable at this stage. Clock checks report zero missing, multiple or invalid generated clocks.

The registered download capture's reported setup estimate is +1.407 ns. Downstream paths still fail estimated setup: worst −2.743 ns into snapshot `snap_hdrlen[7]`, with −2.117 ns also reported into SDRAM saved-address logic. Registering the incoming tuple removes the original direct crossing but does not shorten all downstream decode/mux logic. These are post-map estimates, not fitted results; snapshot/header and guest memory decode require further review before a full fit.

Reports and machine-readable review are archived in `research/baseline-repair/download-port-repair/`. The passing clock-coverage gate does not assert timing closure.
