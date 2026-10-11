# Supervisor clock recovery options

11 October 2026. Historical options below; current selection is the dedicated PLL supervisor island in an isolated experimental candidate. Production defaults and frozen candidate inputs remain separate.

## Current decision after audit review

The 112/56/7 MHz PLL is generated, mapped and every functional supervisor clock scope reconciled. The combined OSD candidate is now in diagnostic fit (started 18:54:37 UTC), with 204 verified inputs. See [Claude audit review](CLAUDE_AUDIT_REVIEW.md) and `research/companion/supervisor-osd-port/`. Keep ordinary timing between related PLL clocks; do not introduce a whole-supervisor asynchronous group to remove skew. Retain guest/video divider cadence pending a separate justified equivalence experiment. OSD port A now uses the supervisor clock with an explicitly tested registered read/store protocol; port B remains on the pixel clock. Physical all-corner qualification is pending.

The option descriptions and earlier disk gate below record investigation history; they are not the current job state. Consult `VM_CONTINUATION.md` before launching work.

## Measured issue

The fitted 32 KiB candidate's Slow 85°C download capture has an 8.928 ns relationship, −6.255 ns skew and 3.692 ns data delay, yielding −1.149 ns setup. Sector service, ROM route and TAP seek-index captures share the supervisor→fast relationship. The source `ce_7mp` is already a global clock: its divider register routes 3.098 ns into CLKCTRL_G11, then drives 3,216 clock consumers. A global-clock assignment alone does not remove this observed routing cost. Reports and hashes are in `research/baseline-repair/sdram-capture-relay/related-clock-review.json`.

`ce_7mp` is a 112 MHz registered pulse, one parent period high, recurring every sixteen parent periods. It also acts as a guest enable. The existing generated clock models that 6.25% waveform rather than a square wave. Adding another receiver register retains the first short supervisor→fast setup relationship; moving the receiver to a falling edge changes its relationship and can make that first path worse. Neither is an established repair for these endpoints.

## Consumer separation required

Keep the original divider/enables, `ce_sys`, pixel clocks and video presentation in their current guest/video cadence. A proposed dedicated supervisor clock must migrate the complete supervisor island together:

- PicoRV32, registered ready, MMIO response CPU half and supervisor RAM.
- Supervisor reset-release chain, MMIO writes/status registers and IOCTL FSM.
- Bridge command/status mailbox supervisor side and bridge RAM supervisor read port.
- Controller mailbox destination and other explicit supervisor-domain instances.

The ROM remains on `clk_sys` under the existing tested read protocol. Fast guest-download tuple/sector/TAP consumers remain on their current clocks. Those related-clock handoffs still require ordinary setup/hold. Video at `always @(posedge ce_7mp)` and guest enables must not be accidentally migrated with a search-and-replace. Reset release must follow the migrated island clock, and APF bridge logic remains clocked by `clk_74a` as required by the Pocket skill.

## Alternatives and exit criteria

| Approach | Benefit | Risk and required evidence |
|---|---|---|
| Dedicated 7 MHz output from main PLL, supervisor island only | Removes fabric divider→global launch route while keeping supervisor cadence | Regenerate supported Cyclone V PLL IP with the actual device/tool; map must confirm output frequency, phase, waveform, locked/reset behavior, legal counters and related clocks. Moving the sample edge may change which fast-domain value is observed; actual CPU/MMIO/IOCTL/bridge tests and all fitted corners are required. Availability is a hypothesis until the installed tool maps it. |
| Clock supervisor island on fast parent with an explicit enable | Removes a second clock network and can give explicit scheduling | PicoRV32 has no exposed clock-enable port. A wrapper that freezes the CPU and every handshake safely would be a substantial audited change; masking only mem_valid/ready is insufficient. Lower priority than testing a dedicated PLL output. |
| Placement/routing control of existing divider/global feed | Retains functional phase/cadence | Need legal exact-node/device assignments and comparative mapping/fitting. Existing global routing is already selected; guessed locations may increase congestion or worsen other corners. |
| Acknowledged stable bundles with path-specific capture constraints | Can safely schedule payload capture after a proven source hold window | Requires explicit earliest-capture/acknowledgement/reset proof, correct bounds and independent control-path timing. Reintroducing a hierarchy-wide multicycle rule would conceal unqualified paths. |

The first investigation candidate is a dedicated PLL supervisor output in an isolated export, retaining the existing video/guest divider. It is not yet adopted in production. The present main PLL exposes two configured outputs (112 and 56 MHz); the generated IP contains unused frequency parameters, but these alone are not proof that adding an output is legal or that a favorable phase is attainable. Do not hand-edit wizard metadata and treat it as tool validation.

## Functional phase review

The production MMIO fixtures now accept an ideal delayed supervisor clock within their ten-nanosecond parent period. They preserve the one-parent-period high pulse and sixteen-period cadence. Compare zero delay and delays spanning the parent period, using the actual PicoRV32, extracted ready block, ROM/RAM and changing MMIO values. The protocol fixture also covers held/cancelled requests, repeated addresses and stopped-clock reset. The 0/3/6/9 ns sweep passes at each phase: 202 accepted peripheral reads/207 coherent samples and actual PicoRV32 1,900 changing reads/1,900 writes with ROM fetch/byte-banked RAM readback. Results and source hashes are in `research/baseline-repair/supervisor-clock-review/functional-phase-*.json`. Native startup was intentionally omitted from this adapter sweep; its earlier evidence remains separate. This checks selected simulator edge orderings; it does not establish analog metastability, a PLL waveform or physical timing closure. Keep each phase result and its source hashes separately.

## Build gate

VM free space is 955 MiB at the latest check, below the existing 1 GiB map preflight. No map/fit is launched and the guard is retained. Continue local protocol and consumer preparation while planning measured, project-owned space recovery or VM expansion. Preserve all frozen source inputs, failed candidates and fitted reports. A fresh map takes an estimated 15–25 minutes; fit estimation must be updated after map/preflights, with the latest 3h13m fit plus about 21m STA/audits and prior placement variability considered.

## Installed generator experiment (14:49 UTC)

The installed Lite 25.1 build1129 `ip-generate` successfully generates three outputs for device **5CEBA4F23C8**, speed grade8, from a74.25MHz reference: requested112/56/7MHz, zero phase,50% duty, Fractional-N mode and normal/global compensation. It explicitly reports “Able to implement PLL with user settings.” This is component-validation evidence, not mapped/fitted timing. The generated SOPCINFO records output divide factors6/12/96; its actual-frequency display fields remain0MHz placeholders and must not be read as measured output frequencies. The generated RTL exposes `outclk_0`, `outclk_1`, `outclk_2` and locked as expected. Five generated report/log files were retrieved and hash-verified. Raw vendor IP stays under ignored `build/supervisor-pll-generated/`; record `research/baseline-repair/supervisor-clock-review/pll-generation-review.json` includes command, input component hash, actual device and output hashes.

`tools/prepare_supervisor_clock_wiring.py` prepares a separate CRLF-preserving top-level wiring draft. It migrates the supervisor alias/reset/controller/bridge/IOCTL clocks, adds the third PLL connection and preserves the guest divider, enable and video capture. Missing/duplicate alias guards fail closed. Production files and SDC are unchanged. The draft is incomplete for synthesis until the generated QIP and fresh immutable export are integrated, mapped clock names/consumers reviewed, and bridge/IOCTL reset/stall behavior tested. Its directory/source/tool hashes are in `wiring-draft-review.json`.

The functional fixture also permits50% duty (eight high parent cycles out of sixteen), matching the requested supervisor output rather than the original narrow pulse. Both phase0 and6ns are exercised with actual MMIO/PicoRV32 and production memory/ready wiring. These are ideal waveforms; they do not simulate the generated vendor PLL or qualify the clock route. Retain the original narrow-pulse run as a control.
