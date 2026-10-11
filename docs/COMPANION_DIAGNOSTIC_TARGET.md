# Companion-only diagnostic target

11 October 2026. Preparation specification following CLAUDE_AUDIT_REVIEW.md. Not implemented or hardware qualified. This target removes inherited guest timing from the first APF/UI validation loop; the shipping architecture remains one integrated bitstream.

## Scope

Retain the real APF wrapper and bridge at clk_74a, supported generated main PLL, 7 MHz supervisor reset/CPU/ROM/RAM island, acknowledged transport/control mailboxes and the CPU-owned OSD adapter. Build an independent, explicitly timed video source using reviewed APF output requirements. Remove Spectrum CPU, guest RAM, tape/disk, audio synthesis and guest-derived video dependencies from this target's source manifest. Drive unused external interfaces to documented safe inactive values; do not leave bidirectional outputs enabled without a controller.

First display: boot/recovery status, bounded five-row catalog page, selection and transport diagnostics. Use embedded glyph/text storage; no external framebuffer, alpha blending, artwork pipeline or generic graphics accelerator in the first build. Catalog data uses the existing bounded reader and real APF transfer path. Optional diagnostic artwork can follow after measured resource/bandwidth evidence.

This target tests supervisor independence from guest hardware by construction. It does not prove that the integrated core actually holds the Z80, blocks input leakage or survives guest reset; those remain integrated-core tests.

## Implementation and review gates

| Stage | Required evidence |
|---|---|
| Extraction | Explicit source/IP/initializer/license manifest; no stub presented as the real APF command FSM; safe unused pins; exact target build configuration |
| Boot adapter | APF readiness independent of catalog mount; Reset Exit starts supervisor; completion/error distinctions; cold versus deferred runtime loading; bounded memory/stack allocation |
| Transport | One outstanding host operation; immediate/delayed completion; short/error/zero-length reads; local cancel distinguishes abandoned request from host-idle state; reset/timeout cannot blindly reuse an occupied bridge |
| Video | Standalone raster/output contract derived from APF references and actual constraints; clock/frequency/phase and pixel placement checked; explicit reset behavior; fixed status screen works before catalog access |
| CPU/OSD | Actual Pico plus registered-memory fixtures; byte lanes/aligned reads, held ready, reset/cancel, ROM init and port-A/B ownership; production native graphics regression retained |
| Map | All consumers traced to intended clocks; per-entity logic and memory inference; legal PLL settings; no unexplained no-clock nodes; active/static I/O classification |
| Physical qualification | Four fitted corners with reviewed effective exceptions; actual memory blocks/packing; ordinary setup/hold/recovery/removal/pulse-width and payload bounds pass |
| Device | Exact candidate, firmware/framework/card recorded; real cold/warm/reset/deferred load, missing/corrupt catalog, controls and repeated commands observed |

Timing exceptions are protocol-specific. Shared PLL outputs remain related unless a separately proved phase-independent interface and effective bounded-path policy justify another treatment. No hierarchy-wide asynchronous group or enabled-logic multicycle is inherited merely to make the diagnostic fit pass.

## Hardware matrix and result log

Capture build/manifest hash, Pocket firmware/framework, card, boot sequence and command timestamp/result codes. Cover: valid catalog; missing slot; missing/corrupt catalog; short read; repeated selection/page requests; reset during request/read/display; stopped-clock simulation; Quit/reopen; recovery after host error. Display a persistent-in-session error code and operation identifier, with a bounded RAM event ring that can be inspected through the diagnostic interface. Do not rely on unqualified SD writes to obtain the only failure record.

Persistence is a later diagnostic option: distinguish 0184 completion/readback, 0188 result/timeout and actual durability across restart/power interruption. The interact-word alternative tests small records and Quit semantics separately. Successful text/catalog display does not qualify persistence, full covers, game launch or per-title control editing.

## Scheduling

Prepare and simulate while the full PLL/OSD fit runs; do not compete for VM disk or start another Quartus process by default. Before mapping, recheck the existing 1 GiB capacity guard and preserve all current evidence. Full-core map measurements (roughly 18 minutes) are context, not a guaranteed runtime for a different target. Estimate diagnostic fit duration from its own map/resource results and prior VM measurements before launch. Assembly/deployment require its timing and safety gates; the hardware session requires an actual Pocket.
