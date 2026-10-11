# External I/O timing review in progress

The completed TAP map reports 28 missing input delays and 214 missing output delays, zero missing/multiple/generated-clock issues, no virtual clock and one output clock assignment (bridge_spiclk). Machine-readable inventory: research/baseline-repair/tape-seek-repair/io-coverage-inventory.json. Counts describe ports, not independent timing paths.

SDRAM DQ[15:0] is connected to the actual SDRAM controller. Lower cram0 DQ[7:0] is consumed by General Sound memory and connected to the PSRAM interface. These are active interfaces: do not classify them as unused or false-path them based on absent delays. Their correct constraints require device AC timing, controller launch/capture phases, board delays and bidirectional read/write turnaround. The Analogue Pocket skill identifies the memory parts and template interfaces, but those descriptions alone do not specify usable setup/hold budgets.

Bridge SPI/one-wire pins belong to the preserved APF interface; bridge_spiclk is created by inherited APF constraints. Keep APF files unchanged and inspect their real direction/serializer behavior before defining a core-local constraint. Unused cartridge/link/secondary-memory tie-offs must be checked against active RTL (comments are not tie-offs) and mapped fanout before removing them from active timing coverage. No guessed I/O delay or broad false path is introduced.

Next: classify each output group as active interface, static tie-off or unused tri-state from source and mapped endpoints; retrieve relevant official/vendor timing evidence; compute explicit minimum/maximum launch/capture budgets. Review source-synchronous clocks separately from asynchronous protocol controls. Physical memory and Pocket tests remain required after constraints and timing qualification.

## Vendor and actual-command review, 11 October 2026

Read Alliance Memory's [AS4C32M16MSA-6BIN Rev 1.0 datasheet](https://www.alliancememory.com/wp-content/uploads/20180115_AllianceMemory_512M_LPSDRAM_AS4C32M16MSA-6BINTR_rev1.0_Dec2017.pdf), especially printed pages 5 and 16–17. CAS 2 requires a minimum 12 ns period; CAS 3 requires 6 ns. The baseline controller used CAS 2 at 112 MHz (8.929 ns), outside the CAS 2 specification. Changing CAS alone is insufficient: read capture phase and data-valid window must be verified.

`python3 tools/review_sdram_command_timing.py` simulates the actual unmodified controller with an ideal inverted DDIO clock stub. Evidence: `research/baseline-repair/external-memory/sdram-command-observation.json`. ACTIVE-to-READ is two edges, 17.857 ns, below the 18 ns minimum; startup refresh-to-refresh is eight edges, 71.429 ns, below the 80 ns minimum. Required minimum cycle counts at 112 MHz are three and nine respectively. The startup precharge occurs approximately 107.777 us after reset release. The datasheet requires 200 us after physical power/clock stability; preceding APF boot time may contribute, so this observation alone does not establish a power-up violation.

This is a protocol compatibility gate independent of internal FPGA slack. Next correction must cover CAS/capture, tRCD, tRFC, auto-precharge/tRAS/tRP/tWR, initialization and read/write turnaround together, tested against a bounded memory model before mapping. At that observation point, no production controller change had been made. The DDIO stub does not model FPGA or board propagation or SDRAM data. Vendor tAC/tOH and setup/hold requirements must be converted to generated-clock I/O constraints with explicit board uncertainty, never hidden with false paths.

PSRAM source uses the asynchronous controller at 56 MHz, with clock held low and mutually selected CE outputs. Two parameters explicitly admit guessed data-enable/output-enable offsets and another adds an assumed 2 ns setup margin. Treat these as inherited hypotheses, requiring the actual part datasheet and pin-level turnaround tests. Do not infer validity from rounded cycle counts alone.

## SDRAM correction and model evidence

The fixed 112 MHz controller now programs CAS 3 and extended mode (full-array/full-drive), waits at least 200 us after init release before precharge, separates startup refresh commands by nine clocks, and uses three clocks from ACTIVE to READ/WRITE. Nine idle states defer the next operation/refresh by ten clocks after READ/WRITE/REFRESH. This exceeds tRFC (80 ns), and conservatively covers burst-one completion, tRAS (48 ns), tRP (18 ns) and write recovery (15 ns). It trades throughput for margin; the byte request/ready interface and same-word shortcut remain intact.

Periodic refresh now has priority in idle at 850 elapsed clocks, with headroom for a pending operation below the 875-clock refresh deadline. The old idle condition waited for twice the refresh threshold. The startup-to-periodic handoff retains the elapsed 46 clocks since its second refresh instead of resetting the timer to zero. Init withdraws ready, cancels pending requests and delayed capture, emits NOP and invalidates the cached-word shortcut.

Read data is captured on the falling system edge (the SDRAM clock's rising edge), then transferred to the rising-edge data bank. For READ at memory edge r and CL3, the vendor specifies latest-valid data at r+2 plus 5.5 ns and minimum hold until r+3 plus 2.5 ns. Capture at r+3 is inside that ideal-pin window. A rising-edge capture halfway after r+3 is later than the minimum guaranteed hold. Input/clock board skew and FPGA setup/hold must still be included in fitted constraints; no I/O delay has been invented here.

`python3 tools/test_sdram_vendor.py` passes an original bounded behavioral model: 176 byte writes, 163 reads, four banks, row/column boundaries, byte masks, paired-byte shortcut, sustained requests, idle refresh beyond a counter wrap, and reset after READ issue before data capture. Four deliberate regressions (CAS2, rising-edge capture, two-edge activation, deferred idle refresh) are detected by distinct assertions. Evidence is `research/baseline-repair/external-memory/sdram-repair-functional-results.json`. The model uses ideal DDIO/pins and a worst-case vendor data window; it is neither vendor simulation IP nor electrical/full-capacity/Pocket qualification. No request-overrun or arbitrary clock-loss retention claim is made. Baseline command observation is pinned to commit 4c6df3b so it remains reproducible after the correction.

Next map must preserve sixteen falling-edge read_data registers and sixteen rising-edge data registers, report their ordinary half-cycle setup/hold paths, and identify actual DDIO clock pins before defining the SDRAM output clock/I/O delays. Read capture failure must never be hidden with a multicycle or false path. Complete PSRAM/APF/static-output classification and exact pin constraints before any qualified fit or device test.


## PSRAM observed schedule, 11 October 2026

Retrieved and read the actual [AS1C8M16PL-70BIN Rev1.0 datasheet](https://www.alliancememory.com/wp-content/uploads/AS1C8M16PL-70BIN_AllianceMemory_128M_LP-PSRAM-CellularRAM_x2stack_AS1C8M16PL-70BIN_August2018-v1.0.pdf), pages 5, 7, 30, 32 and 35. The vendor explicitly permits a static clock and ignoring WAIT during asynchronous access. The 150us physical power-up interval remains a separate readiness gate, not demonstrated by observing steady-state transactions.

`python3 tools/review_psram_schedule.py` exercises actual unmodified PSRAM RTL at the top-level's 56MHz parameter, both die selects and all four write-byte masks. Sixteen operations pass mutual-CE exclusion and a forced timed read pattern. Measured ideal-pin schedule: ADV/CE setup and address hold 17.857ns, CE/WE-low operation 89.286ns, data setup and OE-to-capture 35.714ns, CE-high turnaround 17.857ns. These exceed the corresponding async table minima/access limits (7/2/70/45/20/5ns). The read-pattern model conservatively waits 70ns after ADV rising plus OE access; the exact Figure24 access-reference arrows still need visual review before deriving physical constraints. Results/part-PDF hash are in `research/baseline-repair/external-memory/psram-pin-schedule-review.json`.

This tests the controller's schedule, not memory write/readback, capacity, retention or pin propagation. No production PSRAM change or timing exception is justified by this result. The inherited guessed offsets remain unqualified against physical skew, particularly multiplexed address release and output-drive turnaround. Top-level currently fixes bank_sel=0 and prefixes the 21-bit General Sound address with zero, excluding the special 3FFFFF config-sequence address; changing that map needs explicit review.

The skill's KB-028 (community-reported, low confidence) warns about non-stallable loader traffic in another core. Our actual IOCTL FSM has a buffered block transfer and checks ram_ready before emitting each byte, so that community rate cannot be assumed here. Nevertheless, integrate this actual FSM, tuple register/memory mux and corrected SDRAM in a test with delayed initialization and refresh, rather than treating separate passing fixtures as end-to-end load proof. Host/APF delivery and real Pocket behavior remain unqualified.

## Mapped capture and integrated loader evidence

SDRAM map/clock audit completed 06:47:22 in 16m32s. All 82 retrieved report hashes match; 197 input comparisons show only the previously observed tool QSF metadata change. Sixteen falling-edge read_data and sixteen rising-edge data registers are present. Their ordinary half-cycle path estimates setup +3.493ns (4.464ns relationship), hold +4.368ns (−4.464ns relationship). These are unplaced/default-corner estimates, not four-corner fitted closure. The DDIO-specific discovery query did not match a mapped pin, producing one explicitly retained warning. An external read-only clock probe validates the actual capture clock pins and the forwarded-clock waveform without changing frozen inputs; no guessed hierarchy is used in production SDC.

`python3 tools/test_ioctl_sdram.py` connects the extracted production IOCTL FSM and actual dual-clock bridge RAM, tuple register, extracted production memory mux, and corrected SDRAM. Actual divider cadence is retained (one high system cycle every sixteen rising edges); host bridge writes are supplied separately. The test begins before SDRAM initialization finishes. It checks 3,589 physical WRITE bytes and decoded row/column/bank/mask addresses across media (2,049 and 3 bytes) and ROM (1,537 bytes), 1,024-byte block boundaries, tails, 340 refreshes and completion after writes drain. Deliberately removing the actual state6 ram_ready guard causes the physical-address scoreboard to fail, establishing that the initial stall is exercised. Evidence: `research/baseline-repair/external-memory/ioctl-sdram-functional-results.json`.

This is stronger than independent fixtures, but host/APF command completion is still supplied by the test, competing Spectrum/snapshot/tape masters are tied idle, and the memory scoreboard observes writes without full readback/retention/electrical behavior. No device or load-provider compatibility is inferred. The half-cycle/input/output clock checks and external I/O budget remain release gates.

Qualified SDC recovery completed 07:02:04: nine report hashes verified, 197 candidate inputs unchanged, supplied SDC SHA256 equals the local source, all existing divider/video clock rows unchanged, SDRAM forwarded phase correct, capture setup/hold estimates unchanged. Initial mistaken copied proposal is retained separately and rejected; the guarded recovery is the acceptance evidence. This qualifies the clock definition against the mapped netlist only, not external memory timing or a release.

## Coverage classification and constraint budget contract

The qualified-clock report still lists 28 input and 214 output missing-delay entries. `tools/review_io_coverage.py` removes line/block comments while preserving string literals and source line positions. It classifies every reported port with source hashes and evidence: `research/baseline-repair/external-memory/io-source-classification.json`. In particular, commented cram0 and SDRAM tie-offs do **not** count as static assignments; the commented cartridge debug alternative does not count as active hardware.

| Missing-delay entries | Input | Output | Required treatment |
|---|---:|---:|---|
| Active SDRAM data/commands | 16 | 36 | Vendor timing plus clock/data board propagation |
| Forwarded SDRAM clock | 0 | 1 | Qualified generated clock; separately inspect physical waveform |
| Active asynchronous PSRAM | 8 | 29 | Multiplexed address/data, OE/WE/ADV/CE schedule and turnaround |
| Active APF SPI/one-wire | 4 | 4 | Preserve APF; distinguish external receive clock from locally driven transmit clock |
| Active APF video/audio | 0 | 20 | DDR video and shifted forwarded clock, I2S receiver requirements |
| Direct source constants/high impedance | 0 | 120 | Confirm mapped fan-in before any exact-port exclusion |
| Constants through memory controller | 0 | 3 | SDRAM CKE=1; PSRAM CLK=0/CRE=0; confirm mapped realization |
| Unresolved aux_sda | 0 | 1 | Declared/pass-through but no core assignment; retain unresolved until mapped/template review |

Bidirectional ports appear in both directions: these 242 entries represent 215 distinct physical ports, not 242 independent signals. Static output status does not remove an active input requirement on an inout. The eight upper PSRAM DQ bits remain active outputs for multiplexed addresses even though only the lower eight bits have consumed input paths. Bank1 CE is conservatively retained in the active PSRAM group despite the current fixed bank selection.

A read-only TimeQuest `get_fanins` probe enumerates all 215 exact port names and fails if any mapped port is absent or duplicated. This traverses netlist connectivity rather than relying on `get_timing_paths` returning no paths on unconstrained outputs. The installed Lite 25.1std help was consulted for this API. Fan-in counts/samples complement source evidence; neither zero fan-in nor a missing timing path proves an active interface safe. No exception is emitted by either tool.

### SDRAM budget derivation for review

Use the forwarded clock at FPGA port dram_clk as the reference. Let Cmin/Cmax be bounded clock flight time from that FPGA port to the SDRAM clock pin, Rmin/Rmax the data return flight from SDRAM DQ to FPGA DQ, and Wmin/Wmax the output data/control flight from FPGA to SDRAM. Include package effects consistently in those endpoints; record whether the fitted device timing model already includes them. Require explicit measured or published bounds and their provenance. No numeric board bound is supplied here.

For CAS3 reads, external input delay bounds are:

- maximum = Cmax + 5.5 ns (vendor tAC maximum) + Rmax;
- minimum = Cmin + 2.5 ns (vendor tOH minimum) + Rmin.

The normal one-period setup relationship must remain between the corresponding launch/capture edges. With ideal board pins only, the available interval is 8.928 − 5.5 = 3.428 ns before FPGA input setup and uncertainty. This is a budget illustration, not fitted slack. Minimum tOH preserves the hold check; do not replace it with zero or omit the minimum delay. Confirm the modeled edges against the CAS3 command/data pipeline, not merely the register clock name.

For SDRAM data, mask and command/address outputs with vendor 2 ns setup and 1 ns hold:

- maximum output delay = 2 ns + Wmax − Cmin;
- minimum output delay = −1 ns + Wmin − Cmax.

The negative hold term is intentional: the external receiver requires data to remain valid after its clock edge. Confirm these bounds separately for data/control groups if routing differs. Keep the FPGA-generated clock insertion delay in TimeQuest and avoid counting it again as board flight. Clock uncertainty must cover documented residual jitter/skew, without duplicating an uncertainty already included in C/R/W bounds. Both bidirectional directions and output enable/release timing require review.

Do not generate production I/O SDC until those physical bounds and APF receiver contracts are available. A diagnostic fit can expose internal timing while external qualification remains open, but it cannot satisfy the release gate. PSRAM is asynchronous and must not be forced into this synchronous SDRAM formula. Its ADV address latch, read access, output-drive release and write strobes need explicit phase-specific min/max checks. Power-up intervals remain separate from steady-state pin timing.

Mapped recovery completed 07:14:56 (49s): all 215 collections present, 197 source inputs unchanged, both selective report hashes verified. Every one of the 123 source-static output candidates has zero mapped fan-in. Upper PSRAM DQ explicitly has both cram_data and data_out_en drivers. Bridge SPI outputs retain APF data/enable drivers. aux_sda also has no mapped driver, while source classification remains conservative. bridge_spiss has no upstream driver because it is an input; that is not an exemption. cram0_a[21] and cram0_ce1_n are mapped constant under this core's fixed bank/address map, retained in the active-interface class so a later map change cannot silently inherit an exemption. Original invalid single-item get_fanins result was rejected and preserved; recovery uses guarded single-port collections. Summary: `research/baseline-repair/external-memory/io-mapped-classification-review.json`. No constraint changed.

## PSRAM Figure24 visual and turnaround review

Rendered vendor printedpage35 (PDFindex34) and visually inspected Figure24. The tAADV arrow begins at ADV falling, while tAVS/tAVH bracket the rising address-latch edge. tAA begins with the valid address; tCO begins with CE falling, tBA with byte enable, and tOE with OE falling. The access-valid deadline is the latest applicable address/ADV/CE/byte/OE deadline, not just one enable. tOLZ permits earliest device drive3ns afterOE falling, including undefined data before access completes. Maximum output disable is7ns after qualifying CE/OE deassertion (tHZ/tOHZ; byte disables have their own tBHZ). WAIT waveform timing is separate from data-bus drive.

The observer still deliberately delays valid data until70ns afterADV **rises**, later than the visually verified falling-edge access reference; this conservative test does not derive physical capture slack. It now models earliest read drive independently of valid data, and retains drive for7ns after disable. All16 real-controller operations pass the continuous sampled contention check and access-valid capture guard; deliberately forcing FPGA drive while the device drives fails. Historical valid-window-only evidence remains psram-valid-window-only-review.json; current psram-pin-schedule-review.json includes the negative and actual source hashes. Ideal simulation uses0.5ns monitor resolution and no propagation/skew; this is not vendor simulation IP or physical signoff.

At ideal pins, address release precedes OE falling by17.857ns; earliest device drive adds3ns. After read disable, the next address phase starts17.857ns later, exceeding the7ns latest device release by10.857ns. These are schedule intervals before FPGA/translators/board uncertainty. Physical constraints must prove FPGA address-driver release reaches the shared bus before the earliest device-drive window, and new FPGA drive begins after the latest device-release window. Read capture must exceed the latest applicable access-valid deadline plus return propagation and FPGA setup. Do not convert these ideal margins into guessed SDC delays.150us physical power-up, full capacity/readback/retention and actual Pocket tests remain separate gates. No productionPSRAMRTL or active-fit input changed.
