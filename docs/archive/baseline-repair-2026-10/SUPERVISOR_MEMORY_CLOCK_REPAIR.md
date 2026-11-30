# Supervisor memory read-clock repair

11 October 2026. This local candidate changes two consuming read ports to `clk_pico` (the existing `ce_7mp` supervisor clock). The host bridge write port stays on `clk_74a`; APF sources and timing constraints are untouched. It includes the previously tested sector-ownership repair and therefore requires its own map and fit evidence.

## Measured reason

The fitted predecessor reports supervisor-ROM-to-PicoRV32 setup of −0.128 ns at Slow 0C, and bridge-RAM-to-IOCTL hold of −0.004 ns at Slow 85C. These are ordinary related-clock paths from registered system-clock memory outputs into the divided supervisor domain. Moving each read port into the domain that consumes its data removes those particular inter-domain RAM response boundaries. It does not predict placed slack or qualify timing.

## ROM contract

`sprom` registers its output when the ROM address is selected. PicoRV32 holds its address and valid request until registered `pico_mem_ready`; the existing ready register leaves one ROM sampling edge before CPU acceptance. The change preserves that register and protocol. Four comparison cases use actual PicoRV32 with old system-clock and new CPU-clock synchronous ROMs, checking cycle-by-cycle request/address/trap/accepted transaction tuples. They cover synthetic fetch/data code and real firmware startup with deterministic varied waits and the production-style ready cadence. All pass, alongside the previous ROM/RAM regression cases.

`tools/test_supervisor_mmio.py` also extracts the actual production ROM clock and ready block, preventing its real-CPU fixture from silently retaining the old clock. Peripheral values remain injected, so startup success is not a complete APF boot or guest launch test.

## Bridge-buffer contract

`tools/test_bridge_buffer.py` extracts both the actual IOCTL FSM and bridge RAM instantiation from `core_top.sv`, and the unmodified `bram_block_dp` implementation from APF `common.v`. The fixture writes words through the real asynchronous host port, preserving production byte swapping and address truncation. It checks every first asserted byte strobe against expected byte/address values, plus completion/error and 48-bit file offsets.

The existing FSM has a stabilization state before data selection, and another before writing. Its address changes in state 9; state 5 gives the synchronous port a sampling edge before state 6 consumes it. This remains true across the last word of each 1024-byte block and during `ioctl_wait` stalls.

Both predecessor and corrected read clocks pass sizes 0, 1, 3, 4, 1024, 1027 and 2049, injected transfer failure, and active-transfer reset cancellation. Tests include file offsets that cross the low 32-bit boundary and stalls while a write strobe is held. The 30-bit address to 8-bit RAM-port width warnings reflect the existing production truncation, not a new interface change.

This assumes host writes finish before successful transfer completion and the host does not overwrite a buffer being consumed. The fixture does not establish the end-to-end APF ordering or simultaneous-port collision behavior; that remains a transport and hardware validation gate.

## Build gate

Archive the new source manifest separately from the immutable fitted predecessor. Run map/post-map clock coverage and endpoint audits first. Review the CPU/tape enable proofs, strict reset recovery and active I/O constraints before paying for another full fit. Neither functional equivalence nor map success permits assembly or deployment.

Evidence: `research/baseline-repair/supervisor-memory-clock-repair/`, `tools/test_baseline.py`, `tools/test_supervisor_mmio.py`, `tools/test_bridge_buffer.py`.

## Completed map evidence (03:54 UTC check)

Candidate map/post-map/clock gate completed at 03:47:15 UTC, total 16m33s, with synthesis itself taking 15m07s. All 197 exported inputs were compared after mapping: 196 unchanged, QSF only updated LAST_QUARTUS_VERSION and normalized line endings. Retrieved report hashes match the VM. `post-map-review.json` records these changes explicitly.

Resources remain 14,914 registers, 1,312,864 block-memory bits, 14 DSPs and two PLLs; ALM use is unavailable before fitting. Broad supervisor-input estimated setup is +1.297 ns (now led by OSD RAM), but broad hold remains −4.478 ns on the previously fitted-positive MMIO response crossing. Global estimates are −10.178 ns setup and −11.916 ns hold. These unplaced estimates are not a fitted pass or a fitted regression. Sector ownership capture remains −0.892 ns estimated setup and consumers +4.747 ns, identical to its preceding map. Clock coverage has zero missing/multiple/generated-clock issues; the same active I/O delay classification remains open.

No fitter is queued. Review the qualified CPU reset/restore interface and exact CPU/tape/u765 exception scopes before creating the next fit input. A subsequent fit must re-check ordinary ROM and bridge-buffer paths at all four corners, not inherit the predecessor's timing results.
