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

## Extraction preparation (19:49 UTC check)

`tools/prepare_companion_diagnostic_inventory.py` verifies all204 local frozen-candidate hashes and records planned source groups without copying/editing the candidate or generating a QSF. Evidence: `research/companion/diagnostic-target/extraction-inventory.json`. This is not a resolved build manifest. APF `common.v` supplies both synch_3 and bram_block_dp; retain its inherited terms. The OSD initializer is `src/fpga/keyboard.mif`, referenced relative to the Quartus project, rather than a file beside osdram.v.

Two integration boundaries need implementation before calling the target buildable. First, catalog mount is incremental by callback count, but its callback is synchronous boolean: unavailable APF data currently becomes terminal SD_CAT_IO. Add an explicit pending-read continuation with preserved mount/record/CRC state and separately budgeted page/string reads; do not hide a blocking host operation inside the callback or treat pending as an error. Prove pending at header/payload/record/final-recheck, error after pending, timeout/cancel and immutable-generation changes. Second, native firmware uses guest MMIO and the filename RAM's portB is currently clk_sys; extraction needs a dedicated diagnostic entry point and a justified registered-memory/ownership contract, not a copy of the full firmware/core_top.

Next host work: nonblocking catalog mount/read interface and backend fixtures; then diagnostic boot/MMIO/transport wiring, independent raster and source/constraint closure. Current 256x128 one-bit OSD storage must be mapped deliberately into the fixed logical screen; it is not a full320x240 buffer. No extra Quartus job launched.

Deferred mount preparation now implemented and host tested: `sd_catalog_mount_begin_async` preserves parse state while storage reports PENDING. See CATALOG_READER.md and async-mount-results.json. Full page/string continuations, actual APF command buffer/deadline/drain adapter and diagnostic firmware remain next; no generated target or physical qualification yet. These local library changes are not copied into the active frozen Quartus candidate.

During the instruction-bus diagnostic fit, bounded deferred string reads were implemented and sanitized. They preserve UTF-8/read state across PENDING and recheck generation before publishing output. See CATALOG_READER.md and async-string-results.json. Next connect this primitive to deferred page/release state, then the real APF buffer/deadline/drain adapter. These host changes remain outside the frozen204-input fit.


12 October payload-interface preparation: `companion_payload_buffer.sv` provides an isolated256-byte bridge-owned capture buffer with observed unique-write coverage, registered CPU read port and explicit release/drain ownership. Actual template BRAM simulation passes256 lengths, byte order/latency, duplicate beat/start, short/error, late overwrite and same-edge final write/completion. It is not instantiated in the diagnostic target or production core. Control/status are in clk_74a; supervisor command/status CDC, real command arbitration, idle proof, MMIO, monotonic clock and complete source manifest remain required. See CATALOG_TRANSPORT.md.


13 October: transport, relative diagnostic bus, C callbacks, native unseeded mount/page/release probes and bounded application recovery/cancel loop now have linked Pico/APF simulation evidence; see DIAGNOSTIC_TRANSPORT_ABI.md. The application profile uses10868 ROM/2588 global RAM bytes and576 observed stack bytes, with a finite88173-cycle maximum step. These are separate diagnostic fixtures, not a buildable target or worst-case frame budget. Standalone raster/input/status publication, full source/clock/constraint manifest, real legacy/host-finished/reset contracts and physical/device qualification remain required before fitting or deployment.


13 October 08:15 Lisbon: isolated raster geometry/output staging now passes two complete frame simulations and sync-spacing counterexample; see DIAGNOSTIC_RASTER.md. Text/status/input publication and complete source/clock/constraint/top integration remain required. This has no physical/video-device qualification and does not change production/frozen inputs.


13 October08:30Lisbon: standalone status display/raster with registered glyph latency and coherent frame-boundary publication now passes three complete pixel-oracle frames; host input policy binds actual application mount/cancel. See DIAGNOSTIC_DISPLAY.md. CPU/pad/presentation/fulltop composition and rendered catalog rows remain next; no physical/device qualification.


13 October08:40Lisbon: CPU presentation/status and full typed pad CDC now run with actual Pico/synchronousROM/display; three full frames match the glyph oracle. See DIAGNOSTIC_PRESENTATION_ABI.md. This assembly profile remains separate from native C/application/APF transport; combining them and rendering catalog rows are next. No physical/Pocket qualification.


13 October09:05Lisbon: actual linked C application/input/APF transport/status publication/raster now composes on Pico with synchronous ROM/poisoned RAM, showing canceled and ready frames after typed B/A control recovery. See DIAGNOSTIC_PRESENTATION_ABI.md. This finite fixture retains synthetic allocations/modeled host/pad, no fulltop/physical/device qualification. Rendered catalog titles, nonblocking presentation scheduling and target manifest remain next.


13 October11:14Lisbon: nonblocking diagnostic loop now has host sanitizer/bounded-transaction/drain-through-UI-fault evidence and expected failure variant. It remains separate from the preserved native display profile; native scheduling/cost integration, catalog titles and full target closure remain next.


13 October11:52Lisbon: bounded loop now runs in the native C/Pico/APF/display profile, including whole-step measurement88974cycles and640-byte observedSP. See DIAGNOSTIC_PRESENTATION_ABI.md. Rendered catalog titles/broader budgets and actual target/clock/constraint closure remain next; no physical/Pocket qualification.


13 October12:17Lisbon: bounded UTF8-to-glyph title rows have host sanitizer/full-scalar/tail-failure evidence and RV32I compilation. See DIAGNOSTIC_TITLES.md. They remain separate from ASCII status ROM; coherent title publication and full Latin1 glyph memory/native pixel proof are next.


13 October13:03Lisbon: ABI2 title/status frame publication, fullLatin1 glyphROM and five-row selection now have complete pixel-oracle simulations, including native unseeded APF-acquired Café through actual C/Pico. See DIAGNOSTIC_CATALOG_DISPLAY.md. Incremental title scheduling/selection integration and standalone target/clock/constraint closure are next; register-bundle resources and physical/device qualification remain open. The recurring prompt is canceled; do not recreate it without user authorization.


13 October13:17Lisbon: title staging now runs one word per bounded loop step with
input/application/drain service active; actual C/Pico/APF/title frames pass.
See DIAGNOSTIC_CATALOG_DISPLAY.md and c-catalog-loop-chain-results.json. The
finite maximum whole-step89019cycles is not a deadline guarantee. Standalone
top/source/IP/clock/reset/constraint manifest and physical/device gates remain
before a card package. Recurring prompt remains canceled.


13 October13:26Lisbon: reusable supervisor RTL extracted and native C/Pico/APF
replay/pixel oracle passes. Exact memory decode/configuration guards have an
alias counterexample. See DIAGNOSTIC_SUPERVISOR_EXTRACTION.md and
supervisor-source-manifest.json. This is a resolved subsystem, not a physical
APF top; pixelPLL90/real PAD/boot/reset/hostfinished/safe pins/runtime entrypoint/
full source-QIP-constraint closure remain before mapping.


13 October14:14Lisbon: pixelPLL12.288MHz0/20345ps generated/legal settings reviewed,
QIP self-reference corrected; unchanged reviewed7MHz IP exported. Ordered APF
Run/Stop crossing and diagnostic-only transfer reset separation now pass short
Enter/early Exit/drain policy, actual APF Ready-to-Run-before-Exit and managed
native C/Pico/APF/title replay. See DIAGNOSTIC_CLOCK_LIFECYCLE.md and versioned
64-input manifest. Physical top/read mux/parameter structures/runtime firmware/
real PAD/safe pins/hostfinished/constraints/map/fit/device gates remain; no
bitstream or automation created.


13 October14:53Lisbon: host-facing logical read mux and declaration-adapted actual
APF serial FSM now pass command/48bit parameter/pointer/buffered-prior-word/error/
reset tests, with current-address mux negatives. See DIAGNOSTIC_BRIDGE_READS.md.
Read-only0181 uses existing APF registers; no external filename/open structures
are needed for this scope. Physical top/PAD/runtime/payload/hostfinished/SDC/
map/fit/device gates remain.
