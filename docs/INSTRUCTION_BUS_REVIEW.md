# Separate instruction/vector bus investigation

12 October 2026. Golden CPU tests passed; immutable map candidate started. No fit, assembly or device qualification.

## Measured issue and selected correction

The fitted strict PSG path is YM2149 address→T80WZ[7] with11.534ns data delay against8.928ns, failing-3.316ns. Source review found its raw DInst consumer: WZ's IM2 vector byte capture. This is not evidence that the peripheral-data latch was retimed away. T80pa supplies DInst from the live CPU input while ordinary data uses its existing DI_Reg latch.

Production cpu_din prioritizes memory (including tape replacement), then port_ff whenever io_rd is false. io_rd requires IORQ/RD asserted and M1 deasserted. Actual IM2 raw-vector captures have M1 low, so ordinary PSG reads cannot supply that raw byte. The source-guarded CPU test observes228 vector samples in256 reset/restore/WAIT scenarios; eight independent bus-level cases establish the priority implication. Deliberately bypassing the bus gate produces the expected incorrect-vector counterexample. Other modes, analog gate hazards and live YM transport are not thereby qualified.

The selected structural experiment gives the main CPU a separate raw instruction/vector bus: memory/tape while MREQ is asserted, otherwise port_ff. The full peripheral-data mux and DI_Reg latch are unchanged. T80pa's new integer InstructionBus option defaults to0, retaining the legacy DI input for other users (including GS); main core opts into1 with INSTRUCTION_DI. No added register, CPU cadence, reset or latency is introduced. The map must confirm cross-language generic/default elaboration and actual cones; a separate default/GS hardware regression remains a release check.

## Golden evidence and rejected experiment

Three comparisons use identical original T80 bodies and compare the full visible register image, address, write data and bus controls on every active edge. Production-compatible arithmetic/reset/restore/WAIT/BUSRQ comparison passes39770edges. Port/indexed-opcode fixture passes39770edges with600 actual port-read samples. Interrupt fixture passes28860edges and256 IM2 reset/restore sequences. Compiled wrapper hashes and all original CPU hashes are recorded in research/companion/instruction-bus/functional-review.json.

During the map, the same compiled experimental wrapper also passed comparisons with both its new generic and input omitted, exercising the legacy default. Port/indexed-opcode coverage is39770edges/600reads; interrupt coverage is28860edges/256sequences. All six original CPU hashes and the experimental wrapper hash match the preceding split-bus proof. Retrieved archive and every generated source hash are verified in research/companion/instruction-bus/default-compatibility-review.json. This qualifies the VHDL default behavior under these fixtures; actual GS integration and Quartus mixed-language binding remain separate checks.

Two fixture failures are retained. The first port simulation passed, but its driver checked an obsolete completion marker; the corrected driver passes separately. The legacy arithmetic fixture drove ROM on an inactive MREQ, unlike production; it mismatched during arbitrary restore activity. The production-compatible mux fixture then passes. Those are not hidden CPU compatibility claims.

A separate reset-gating experiment changed write-bus data at20016ns in a stricter golden comparison. Its earlier reserved-label compile failure and subsequent mismatch are preserved. That experiment is not adopted or copied into this candidate. The original T80 body hash remains unchanged.

## Candidate and next gate

Host candidate preparation verifies204 frozen base inputs and exactly three changes: T80pa.vhd, main core_top.sv, and core_constraints.sdc. The only added constraint is the already source/controller/cadence/four-corner qualified u765 byte-count→seek DATA pair. No CPU proposal or PSG false-path exception is loaded. All original licenses/headers remain; this is an isolated experiment, not a production change.

VM root `/tmp/spectrumdeck-instruction-bus-map-20261012.y303rxrv`, worker848873, started01:23:04UTC. Map/post-map estimate15–25minutes based on prior measured18minute maps. See preparation.json/map-worker.json. On completion verify report/source hashes, actual main/GS generic bindings, ROM/RAM/OSD resources and clocks, absence of PSG launch paths into raw instruction/vector consumers, ordinary PSG→DI_Reg and memory→CPU paths, and baseline/strict/qualified-data diagnostics. Successful map is not physical closure.

Read-only dependent worker849983, queued01:39:34UTC, waits for map/generic clock gate success before running tools/review_instruction_bus_map.py externally. It reports allfourcorners in baseline, strict and qualified-disk-data modes. CPU/GS/PSG collections must exist; exact DI/IR/WZ/MCycle/flags/disk sizes are guarded. Original QSF reference permits only one LAST_QUARTUS_VERSION metadata change; all other204inputs must match. Host prepare-only and unreviewed-QSF negative pass. Actual TimeQuest execution, node/cone interpretation and every-consumerclock audit remain pending. No CPU exception or fit is introduced.

The previous instruction-only data proposal passes its narrow scopes but leaves MCycle→F setup-6.034/-5.834ns in slow corners. Actual MCycle capture-age observation passes the same40001edge reset/restore/WAIT fixture. Do not widen a CPU hierarchy exception: classify producers and real capture predicates by group, preserving reset and ordinary peripheral-data timing. That proof work and active I/O delay coverage remain before another fit.

## Completed mapped evidence

Map completed01:42:43UTC in19m38s; three-mode four-corner instruction audit completed01:54:04UTC.457 selective report hashes and all204source hashes verified after retrieval. Actual parameter tables show main InstructionBus1 and GSdefault0.15157mapped registers;1575008memorybits/14DSP/2PLL and all six supervisorROM/RAM/OSD memory rows retained. All48PSG→IR/WZ setup/hold reports contain Nothing to report; ordinary PSG→DI_Reg remains timed with minimum setup+2.527ns and hold+.882ns. These observations support the intended split; they do not prove every combinational cone or fitted timing.

Strict unplaced Slow0 CPU IR→IncDecZ remains-11.030ns, MCycle→flags-8.809ns. Ordinary address→DI_Reg-1.649ns and latcheddata→CPU-.426ns also require physical/protocol review. Qualified diskdata setup+5.758ns/hold+.839ns atSlow0. Global unplaced mailbox hold-6.159ns is an asynchronous clk74a→7MHz bundled-data path, requiring its existing CDC contract review; no blanket clock exception follows. All12coverage sets have no_clock/multiple/generated0; external I/O delay gaps remain. Supplemental worker899973 now reviews retained supervisor/audio/OSD endpoints and every-register clock ownership. No newfit or assembly is queued.

Supplemental endpoint reports completed06:07:52UTC; clock stage initially failed on a missing exported driver. The original failure is preserved. External recovery901001 completed06:30:37UTC and all reports were hash verified.17767logicalregisters reconcile:3522supervisor at7MHz,367mainCPU at112MHz,361GSCPU at56MHz,852nonmailboxAPF atclk74a. OSD106adapter/48portA stay7MHz and16portB staypix_clk; two unresolved internal PLL nodes remain classified. No multiple clock ownership. Supplemental supervisor/OSD input timing remains positive; sound/SAA unplaced estimates still need physical review.

Worker901374 now diagnoses only IR→F/IncDecZ and MCycle→F DATA pairs, with two-cycle setup/one-cyclehold, in a separate analyzer session and allfourcorners. This uses the retained producer/capture age evidence to inspect residual paths; it does not adopt a CPU exception. Reset, restore payload and ordinary peripheral/memory timing stay separate. A passing diagnostic cannot substitute for sensitization review, fitted corners or active I/O coverage.
