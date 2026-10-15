# SPI host requirements and measurement handoff

15 October 2026. Review using the analogue-pocket-dev skill. No production APF, frozen export, SDC, timer or deployment changed.

## What the official sources establish

The following official repositories were retrieved at fixed revisions:

| Repository | Revision |
|---|---|
| core-template | `da3a021b1eaf742604d86d8dc9b33a6666263e6a` |
| core-example-basicassets | `e5f9c0a6bb92b50a47e8be597b7910cb2670ae3c` |
| core-example-interact | `dc9cddf5ec1a29edfc897898560459db21743b28` |

In all three, `io_bridge_peripheral.v`, `common.v` and `apf_constraints.sdc` match this project's APF files after universal-newline decoding. Original raw-byte hashes are retained, including line-ending differences. This directly binds our SPI source analysis to the official implementation; it does not establish a new physical guarantee.

The [official template core constraints](https://github.com/open-fpga/core-template/blob/da3a021b1eaf742604d86d8dc9b33a6666263e6a/src/fpga/core/core_constraints.sdc) put `bridge_spiclk` and `clk_74a` in separate asynchronous groups. The reviewed examples do likewise. Thus the strict audit's same-edge SPI hold check is a deliberately exposed asynchronous relationship that the template normally excludes. It is not evidence that the new supervisor CPU broke a formerly synchronous SPI connection. We have not imported those broad groups: our data-arrival/byte-hold obligations remain visible.

The [official APF clock constraints](https://github.com/open-fpga/core-template/blob/da3a021b1eaf742604d86d8dc9b33a6666263e6a/src/fpga/apf/apf_constraints.sdc) give the timing model a 13.468 ns SPI period. That declaration alone supplies neither a host waveform guarantee nor input setup/hold or turnaround limits. The source's aggregate 88-cycle word-service comment cannot be divided into an assumed uniform intraframe bit rate. The [official BRIDGE documentation](https://www.analogue.co/developer/docs/openfpga/bus-communication) describes the adapter abstraction and buffered read deadline without establishing the pin-level bounds needed here.

No minimum host SPI high/low pulse width or byte-hold requirement was established in this bounded review. This is a statement about the reviewed material, not a claim that Analogue has no such specification elsewhere. A community loader-byte cadence is not promoted to an official physical SPI specification.

## Required observations or manufacturer requirements

Use a known-working, unchanged core for initial host-waveform collection where suitable documented probe access exists. This does not require deploying the unqualified diagnostic candidate. Physical equipment and Pocket access are required; neither is available through the VM. A signal-integrity or pin-level electrical claim cannot be established by a digital RTL simulation.

Record the Pocket model, Analogue OS version, core/bitstream hashes, acquisition method, channel thresholds, time resolution, probe loading and trace hashes. Retain raw traces and the acquisition settings. Observed extrema characterize those captures; they are not guaranteed bounds across devices, OS versions or operating conditions.

| Required quantity | Capture or source needed | Why it matters |
|---|---|---|
| Host-driven SPI high/low and rising-edge spacing | Continuous clock/select trace covering complete transactions | Done is high for one serial-edge interval; the bridge must observe both high and low |
| Minimum gap between fourth-edge byte publications | Decode serial edges only while host owns the bus and select is asserted | Establishes minimum source byte-hold before the next publication |
| MOSI/MISO data setup/hold relative to receive rising edges | Simultaneous data/clock trace with stated resolution and thresholds | Qualifies source-register capture at the physical pins |
| Select assertion/deassertion and first/last edge spacing | Include idle, start and end of each transaction | Receiver reset and bridge parser select synchronization have distinct paths |
| Read turnaround and output-enable overlap | Capture host-to-core ownership transition and FPGA-driven return | Avoids treating transmit clocks or contention as host receive timing |
| Physical internal control/data arrival and relevant capture | Fitted path reports plus synchronizer placement/reliability review | Evaluates both inequalities in `DIAGNOSTIC_SPI_DATA_CAPTURE_CONTRACT.md` |

Exercise boot asset transfer, long consecutive bridge writes, short register transactions, buffered reads, target-initiated slot transfers and reset/reload transitions. Cover Pocket/Dock variants only when those configurations are actually available; do not claim untested configurations. Preserve fastest bursts and unusually short select/pulse intervals, not just average transfer rates.

Keep directions separate. During incoming address/write traffic the host drives the serial bus. During the read response the APF transmitter drives it from its bridge-domain FSM. A measured return clock therefore cannot establish a host-driven receive clock limit. The existing native test already exercises buffered read responses, but does not measure physical ownership or OE timing.

A bridge-domain edge counter or toggle monitor can help characterize traffic and service latency. It cannot alone resolve sub-cycle input setup/hold or recover a pulse it never sampled; sampled interval counts require quantization/error bounds. The skill's KB-082 is hardware-validated for its stated counter-based CDC measurement technique, not a substitute for SPI electrical qualification in this target. No new monitor is integrated here.

## Decision after acquisition

1. Compare the observations with any manufacturer requirements and define the intended supported configuration. Keep observed bounds distinct from guaranteed specifications.
2. Evaluate latest data arrival and earliest next-byte arrival against the earliest/latest relevant control capture, including setup/hold, route/clock uncertainty and an explicit synchronizer reliability assumption.
3. Prepare only the justified endpoint constraints in a new named candidate. Keep byte1→byte2, parser, enable, RAM and unrelated clock domains ordinary. Retain the current strict failure reference.
4. Review effective constraints and all remaining I/O gates before an authorized fit. Fitting gathers physical routing/packing/clock evidence; it does not convert missing host requirements into specifications. Assembly and deployment remain separate steps.

The resource-free VM and positive CPU estimates do not clear this contract gate. If no manufacturer bounds can be obtained, the next external dependency is access to an actual Pocket and suitable measurement equipment. Other independent software/source reviews can continue, but further ideal SPI delay sweeps cannot supply the missing physical limits.

Evidence: `research/companion/diagnostic-target/official-spi-contract-review.json`; 16 hash-verified downloads under `build/official-spi-contract-review`; offline verifier `tools/review_official_spi_contract.py`. The first Python HTTPS attempt failed due to its local CA chain; the preserved recovery uses curl's normal TLS verification, with no certificate-check bypass. No Quartus job was launched.
