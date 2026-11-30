# SignalTap SPI measurement build

15 October 2026. The user explicitly authorized an isolated SignalTap fit and build. Programming and deployment are separate actions. The timer remains paused.

## Purpose and changed fit prerequisite

This experiment observes the inherited APF receiver and checks fitted implementation details. It does not require a physical SPI trace before compilation: that would prevent building the instrument intended to acquire one. Missing host pulse/byte-hold and external receiver limits remain explicit qualification gaps. A completed fit or assembled image does not establish production timing closure or electrical compatibility.

V13 clones the frozen 14 MHz V12 diagnostic. Functional RTL, firmware, vendor PLLs, fonts and pin assignments remain unchanged. Changes are limited to SignalTap settings/session, a fresh build ID, output-file settings and the already-reviewed narrow CDC/reset/payload constraint proposal. The strict reference remains preserved. No broad asynchronous clock groups, SPI false paths, guessed external I/O delays or guest-core exceptions are added.

Measured runtime references reported before launch: the latest full-core fit was1h38m06s; prior examples ranged1h27m35s–4h41m, plus review time and placement variability. These are references, not a prediction for this smaller instrumented target. A fresh no-active-Quartus/>1GiB-available guard is required before mapping/fitting.

The first attempt rejected an unsupported compression QSF assignment. Its input project, preparation tool and log remain preserved. Attempt2 removes the invalid setting; no RTL repair was made. Raw/JTAG file generation remains enabled, without claiming compressed output.

## Capture configuration

- Instance `spi_capture`, existing `clk_74a` acquisition clock,4096samples,104data/trigger nodes, center trigger position.
- Initial trigger: select low. Use Pause Core Boot/Pause Load Data or arm before a later catalog retry to capture the desired transaction. Runtime trigger changes require compatibility verification against the matched build.
- Raw select, serial clock and two data pins; all three8-bit receiver data stages; two-bit byte assembly index; source done, four synchronizer stages and two parser pulse stages; read/write strobes, transmit ownership state,32-bit address and32-bit write-data latch.
- Nominal sampling interval13.468ns, full window about55.165µs. This is a sampled state capture, not a pin-level timing instrument. Short events may be missed, asynchronous edges may be quantized or metastable, and observed ordering can be ambiguous within a sample.

A longer capture window or different acquisition frequency is a new configuration requiring resource/timing review. The current instrument keeps its global acquisition clock and functional clocks unchanged. Instrumentation changes placement/fanout, so its fitted timing is evidence for this build only.

## Actual mapped probe limitation

V13a4 maps 102 of the 104 requested data channels. The two `io_bridge_peripheral:ibs|rx_latch_idx[0..1]` binary counter probes are unavailable: Quartus extracts and recodes that counter as a four-state machine, and the requested names map to GND. Their trigger copies are also unavailable. Do not interpret these two displayed channels as the actual internal phase. All other requested channels and the acquisition clock are connected in the map connection table. The raw pins and byte/done/parser stages still support the intended receive trace. Inferring phase from sampled serial edges remains conditional on resolving every relevant edge.

The initial pre-fit guard checked requested QSF connections but missed the actual netlist connection warning. This gap is recorded in `signaltap-v13-probe-connections.json`; the frozen map and running fit are preserved. A complete binary-phase probe would require a separately reviewed instrument configuration and another build.

## Compile and review

Use Quartus Prime Lite25.1std Cyclone V tools. The isolated project targets5CEBA4F23C8. Preserve exact source/session/firmware/IP hashes.

1. Map and confirm all requested probes are present, with no disabled or unmatched instance. Inspect SignalTap memory/resource additions and unchanged functional clock/pin settings.
2. Fit once after the source/probe/resource review. Do not seed-grind or apply new exceptions to get a clean summary.
3. Report all four slow/fast,0/85°C corners, effective constraints, coverage, acquisition logic, ordinary bridge/CPU/parser paths and the retained asynchronous SPI diagnostic paths. Inspect physical RAM packing, PLL configuration, PAD startup and I/O/OE implementation. Preserve every failure.
4. Only after reviewing these reports, assemble the explicitly limited measurement image. Record `.sof` and raw-image hashes. No automatic device programming or SD copy is performed.

SignalTap might change I/O register packing; that possibility must be checked in this actual fit. The skill's KB-053 is only community-reported and is not treated as a confirmed current-tool defect.

## JTAG connection and software

The USB-Blaster must connect to the Pocket's documented JTAG header through a suitable adapter/breakout with correct orientation and target voltage reference. A USB-Blaster cable alone does not establish that connection. Do not guess a header pinout or attach it to a cartridge/link connector. Follow the official Pocket development instructions and the adapter documentation.

Quartus runs in the Linux VM. USB passthrough must expose the cable to that VM, unless a separately configured compatible JTAG server is used. The current read-only `jtagconfig` check reports **No JTAG hardware available**. This does not prevent compilation. No JTAG network server or USB routing changes were made.

Before any later programming, run `jtagconfig` and identify the Primary Core Cyclone V target explicitly. Never assume it is device1 or select the first chain entry automatically. Keep the `.sof` and `.stp` from the same build; a mismatched configuration must be rejected.

## Acquisition recipe

Once the reviewed matching image is loaded by an explicitly authorized programming action, open its `.stp` in SignalTap or use the kit's acquisition-only Tcl script. Pause asset loading if capturing initial transfers, arm the analyzer, then resume loading or press the diagnostic retry button. Use cancel/retry and buffered read traffic as additional capture cases. Export raw CSV and VCD and retain the session containing the data log.

The Tcl script requires an explicit hardware name, exact device name and a new output directory. It checks hardware/device membership, copies the session/image to preserve provenance, runs one60-second bounded acquisition, and exports CSV/VCD. It has no programming command and refuses to overwrite an existing capture. Vendor command help was checked on the installed tools. Mocked guard tests are software checks, not proof of real hardware/session compatibility.

Exported timestamps are display conventions derived from the acquisition clock. Record sample indices and actual export settings; do not interpret a default VCD time scale as a measured physical frequency. External scope-style setup/hold numbers cannot be recovered from one synchronous sample stream.

Build state and evidence are tracked in `VM_CONTINUATION.md` and `research/companion/diagnostic-target/signaltap-v13-*.json`. The previous uninstrumented references and all failed attempts remain intact.
