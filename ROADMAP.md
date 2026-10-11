# SpectrumDeck — implementation roadmap

Latest (11 October, audit review): the frozen combined 32 KiB / dedicated supervisor PLL / MMIO / SDRAM / OSD candidate is in diagnostic fit, started 18:54:37 UTC. Mapped clock ownership and functional OSD evidence pass their stated scopes; physical timing remains pending. Keep this fit unchanged and prepare a separate companion-only diagnostic target to validate APF boot/catalog/UI assumptions without inherited guest timing. See [audit review](docs/CLAUDE_AUDIT_REVIEW.md), [diagnostic target contract](docs/COMPANION_DIAGNOSTIC_TARGET.md) and `VM_CONTINUATION.md`. No assembly or deployment before the respective timing/safety gates.

Started 10 October 2026. Authoritative architecture: [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md). Interface/interaction contract: [UI_SPEC.md](design/UI_SPEC.md).

## Current gate and immediate sequence

Immediate sequence: finish and audit the current immutable PLL/OSD fit; prepare the bounded companion-only test target independently; distinguish companion transfers from guest CPU/audio/control issues; prove narrow enabled-data exceptions or repair ordinary timing; close active I/O coverage; map and freeze the next measured correction before fitting. The separate diagnostic target can reach a qualified hardware session before the full guest, but does not satisfy integrated M0/M2 or prove guest isolation. M2's full shipping spike still depends on M0/M1. Preserve related main-PLL timing, guest/video cadence and the persistence gate. The following earlier fitted results are historical evidence, not qualification of the current candidate.

The bridge/reset/disk-lookup candidate completed fit and all four reported STA corners: 14088 ALMs (76%), 170 RAM blocks (55%), worst setup −4.066 ns and hold −0.045 ns. Recovery/removal pass all reported corners, but timing still fails. Fitted Slow 85C endpoints identify raw guest reset, controller sampling and IOCTL→SDRAM address/control paths. The 38-line legacy multicycle comparison and Slow 0C/Fast 0C endpoint audits are complete. Both bridge payload mailboxes pass these two inspected corners; the remaining Fast 0C holds involve video output and PicoRV32 RAM reads. Strict comparison exposes −6.426 ns CPU, −3.382 ns tape and −2.295 ns SAA1099 setup paths requiring scoped enable/transfer proofs. M0 and M1 remain open.

Guest-domain reset release, coherent controller snapshots and the download tuple have passed synthesis and post-map clock/endpoint checks. Video/sync and supervisor RAM hold repair has passed synthesis/clock coverage; video timing estimates are positive, while the broad supervisor report exposes MMIO/status hold estimates (worst −4.250 ns), still requiring review. The SAA bus now captures write fields and reset together in the audio clock domain; its broad two-cycle exception is removed, and register-equivalence tests pass at three phases. Twelve RTL fixture types (fourteen executions) pass; earlier ROM/CPU/RAM and pause regressions remain applicable. SAA synthesis/post-map checks are running after the hold build. Download capture estimates are positive, but snapshot/header and SDRAM decode still show estimated setup failures (worst −2.743 ns). The snapshot header-length decode now passes 504,163 old/new cycle comparisons, including complete 48K Z80/SNA snapshots; its synthesis is queued after SAA. The remaining SDRAM trace traverses ROM selection and a saved-address enable. A matched ROM-route register now passes exhaustive identity/mux comparisons and is queued for synthesis after the header revision; both capture and consumer timing remain unqualified. A four-corner MMIO audit of the fitted predecessor is queued after ROM-route synthesis to distinguish clock estimates from actual failures; future candidate audits now report MMIO separately. Remaining holds need fitted evidence, and the 36 remaining multicycle lines need scoped review before the next full fit. See [input crossing repair](docs/INPUT_CROSSING_REPAIR.md), [download port repair](docs/DOWNLOAD_PORT_REPAIR.md), [hold repair](docs/HOLD_REPAIR.md) and [SAA bus repair](docs/SAA_BUS_REPAIR.md) and [snapshot header repair](docs/SNAPSHOT_HEADER_REPAIR.md) and [ROM route repair](docs/ROM_ROUTE_REPAIR.md) and [MMIO review](docs/MMIO_TIMING_REVIEW.md).

Implemented and simulation tested: acknowledged command/status mailboxes, local reset release, coherent metadata staging, IOCTL zero-length/immediate-completion/error handling, and an exact registered disk timing lookup. See [repair contract and exception ledger](docs/BRIDGE_MAILBOX_REPAIR.md). Remaining legacy exceptions, fitted slack, I/O timing and Pocket behavior are still qualification gates. No bitstream has been assembled or deployed.

Follow [the reviewed timing recovery plan](docs/TIMING_RECOVERY_PLAN.md): focused recovery/transfer evidence on the existing database -> acknowledged bridge command/status mailboxes -> reset release and proven narrow exceptions -> one corrected all-corner build -> Pocket baseline -> small independent-shell spike. Bounded catalog paging and host renderer fixtures can proceed during hardware runs.

## Outcome and working assumptions

Deliver a separately installable Spectrum core with a compact FPGA companion. It opens to an indexed, cover-rich library while the Spectrum is held; applies per-release controls; launches without user typing; offers controller-operated virtual actions; and can boot the actual Spectrum environment in Advanced mode. Pocket Sync tooling manages the index, metadata, packs and permitted provider downloads on desktop.

The original hardware machine and its compatibility remain the foundation. The first overlay is live: it does not imply coherent pause. No touchscreen, Pocket networking, full save states or sleep/resume is assumed. Ordinary files stay visible even if identification/artwork/automatic launch is unavailable.

Planning assumption: one engineering workstream, with an actual Pocket available for hardware gates. Effort ranges below are rough engineer-weeks, not promised dates; Quartus migration, resource congestion, APF persistence and hardware availability can dominate elapsed time. Re-estimate after the independent-shell spike. Do not spend weeks polishing new screens before that spike fits and works.

## Milestones and dependency order

| Milestone | Effort range | Depends on | Concrete exit gate |
|---|---:|---|---|
| M0 Reproducible, audited baseline | 1–3 | Recovered investigation | All required timing corners pass under reviewed constraints; known guest runs on Pocket; omissions/attribution documented |
| M1 Recover resources and stabilize supervisor | 1–2 | M0 evidence; ROM experiment may start during M0 | Embedded-ROM inference and bus equivalence verified; revised fit/clock-domain evidence; resources allocated from measurements |
| M2 Independent graphical library spike | 2–4 | M0/M1 | 20 original cover fixtures render at 320×240 with no guest instructions before launch; missing ROM/catalog recovery works |
| M3 Direct launch and native mode | 2–4 | M2 + media adapter | Snapshot and tested tape launch with correct profile; native boot; phase/error/cancel recovery; guest regression passes |
| M4 Controls, action tray and persistence | 2–4 | M3 + ownership contract | Preset copy/edit/add action; physical bindings and tray; verified restart durability and interruption recovery |
| M5 SD catalog and Pocket Sync pack integration | 2–3 | Stable catalog ABI; host compiler can start after M1 | Loose files + packs → verified generation → complete browsable library; unknown/ambiguous files preserved |
| M6 Live overlay and complete MVP validation | 2–4 | M3/M4/M5 | Qualified video modes, no UI guest-memory contention/input leakage, complete hardware/title matrix |
| M7 Provider search/download and desktop enrichment | 2–4 | M5 | Reputable-source lookup, title-specific permissions, user-selected retrieval, provenance/cache/offline behavior |
| M8 Release and maintenance handoff | 1–2 | M6; M7 for full requested release | Independently installable release, verified update/rollback, source/build docs and published compatibility/limits |

An MVP may ship after M6 with imported local packs; the full requested desktop discovery/download experience includes M7. Keep M7 in the roadmap rather than silently omit it. A larger runtime is a contingency requiring combined fit evidence, not a second product to build in parallel.

Critical path: baseline clock/constraint integrity → resource recovery → SRAM/scanout → guest isolation → launch → input ownership/persistence → hardware regression. Host compiler/schema work can proceed when waiting on FPGA runs, but final file/persistence behavior is qualified on Pocket.

## M0 — reproducible baseline (active)

| Task | Deliverable / check | Initial status |
|---|---|---|
| M0.01 Working fork | Local Git checkout with upstream provenance, development branch, no research mutations | Public native fork published at alfatreze/SpectrumDeck; upstream ancestry preserved |
| M0.02 Inputs and omissions | Explicit deterministic OSD initialization; generated firmware; inspect missing legacy project references | In progress |
| M0.03 Constraint loading | One load path through APF, no duplicate user SDC application | Verified one APF user-SDC load in post-map audit |
| M0.04 Clock inventory | Actual parent/frequency/edge waveform/consumers; constrain supervisor pulse correctly | Map/fitted clock coverage passed; four-corner timing fails; recovery/transfer repair required |
| M0.05 Exception audit | Classify every asynchronous group, multicycle and false path; justify or fix using design behavior | Strict comparison completed; CPU/tape/SAA and disk paths require individual enable/exception proofs |
| M0.06 Pixel path | Detailed worst-path reports, physical output relationship, CDC and pin-delay review | Generated clocks verified fitted; active I/O delays and reset endpoints require review |
| M0.07 Build workflow | Scripted firmware/Quartus/simulation; tool versions; logs and checksum archive | Fit, STA and both audits complete and archived; timing failure retained |
| M0.08 Attribution inventory | File-level headers/third-party/generated IP; record unresolved distribution restrictions; retain notices | Source inventory, retained notices and MIT original-work scope published; unresolved inherited rights and noncommercial restrictions documented |
| M0.09 Pocket baseline | Test original behaviors/models/audio/media on actual device with known assets | Requires device session |

Do not call M0 done because warnings disappear. Declaring previously unconstrained clocks can expose more violations; that is useful evidence. Preserve a failing result rather than hide it with broad timing exceptions. A repaired build must include timing coverage and unconstrained-path classification as well as headline slack.

## M1 — measured supervisor/resource changes

1. Replace address-register/combinational firmware ROM with synchronous embedded-memory read while preserving observable enabled-read behavior. Keep the initial ROM size and bus wiring unchanged to isolate the experiment.
2. Simulate old/new ROM equivalence, enable stalls and reset/output-enable behavior; run real PicoRV32 instruction/data-fetch fixtures with random wait states and compare CPU-visible results.
3. Run synthesis and inspect the inferred memory, hierarchy and initialization. Record ALUT, ALM estimate, embedded-memory bits and M10K usage; never treat ALUT savings as fitted ALM savings.
4. Fit the combined unchanged machine + candidate ROM. Compare actual placement, LABs and all-corner slack. Review new critical paths caused by corrected clock relationships.
5. Only then increase firmware/RAM allocations and qualify a dedicated supervisor clock if the measured design warrants it. Guest timing enables remain unchanged. Establish CDC mailboxes for renderer/control services.

Exit: usable resource margin under a trustworthy timing model, verified CPU bus behavior and baseline guest regression. If memory inference fails, fix RTL/inference rather than disable checks. If congestion remains, simplify companion requirements before silently dropping Spectrum peripherals.

Combined firmware measurement (11 October): current supervisor+boot+catalog+controls requires21,395 ROM bytes after CRT correction; existing16KiB link fails. Illustrative native/state/max-profile allocation requires26,808 RAM bytes before stack. A32KiB ROM/RAM candidate needs inference/fit proof; CRT startup now passes actual CPU poisoned-RAM cold/warm/interrupted reset tests and native startup regression; the isolated larger-memory probe passed map/clock and initializer review (199 inputs, 88 reports, 8192 exact MIF words) and is now in diagnostic fit with four baseline/strict corners. See [measured allocation review](docs/FIRMWARE_BUDGET_REVIEW.md). Production allocation and call-path integration remain unchanged; physical AUTO RAM packing and full timing/stack/I/O/device gates remain open. See [memory resource experiment](docs/SUPERVISOR_MEMORY_CANDIDATE.md).

## M2 — prove the companion is independent

Tasks: SRAM timing controller; scanout line buffers; indexed pixels + 1-bit coverage; palette/front-back presentation; clipped rectangle/blit/glyph renderer; bounded command queue; logical 320×240 coordinates; fixed library timing while guest held; APF optional-ROM startup; compiled 20-title fixture; startup/recovery screen.

Host preparation implemented: 20 original indexed cover tiles and 21 non-playable release fixtures; deterministic catalog compiler/reference decoder; seven selected Tamzen / Departure Mono atlases; binary-derived native preview. Contracts and commands are in [COMPANION_ASSETS.md](docs/COMPANION_ASSETS.md). A [freestanding five-row catalog reader](docs/CATALOG_READER.md) now supports budgeted mount, cancellation and one-page cache; sanitizer/oracle tests and RV32I compilation pass. A host rendering oracle implements clipping, indexed/coverage buffers, glyph/blit commands and frame-boundary ownership, with native golden output. APF transport, runtime integration, renderer hardware, fit/timing and Pocket validation remain open; M2 is not complete.

Acceptance:

- Cold selection opens a usable library or recovery screen with the Z80 held.
- APF Reset Exit releases the supervisor even with a missing catalog; catalog/font/profile initialization occurs afterward while a separate guest hold remains asserted. Runtime deferred-slot reload handles `008A` without waiting for a new `008F`. Follow the corrected boot-phase contract in [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md).
- A title/cover change is responsive; measured latency is recorded against 100 ms selection / 250 ms artwork targets.
- Library survives guest reset and missing ROM; system clocks and APF services stay alive.
- No SRAM front-buffer writes, out-of-range commands or scanout underflow under the stress fixture.
- Actual SRAM pin timings and per-line service budget pass; UI uses no guest SDRAM cycles.
- Combined fit and all-corner timing pass; actual Pocket scaler/rendering is verified.

If ULA timing cannot provide reliable startup video under guest reset, measure the specified independent-raster fallback. This is the architecture decision point before larger UI work.

## M3 — direct Play and Advanced/native boot

Host launch foundation implemented: bounded recipe schema and CRC container, exact release/ROM/model/format admission, epoch/sequence-matched commands and conditions, exclusive matrix input, timeout/cancel/held recovery, and unqualified 48K tape/snapshot templates. A no-heap C reader compiles for RV32I. Actual firmware execution, APF/core commands and ROM-specific conditions, catalog record linkage and real-title/Pocket qualification remain open. See [controls and launch](docs/CONTROLS_LAUNCH.md).

Build the versioned machine adapter and one transfer owner. Harden zero-length/overflow/error/timeout handling. Prepare model/ROM/media while held; release only after valid setup and neutral input. Match asynchronous results to operation sequence.

Start with one authorized SNA/Z80 snapshot and one tested TAP release. Add supported format/version/model cases incrementally. Bind tape recipes to exact ROM/model/release identities; handle token entry and menu selection rather than generic ASCII typing. Keep untested/custom/multi-load releases visible with native/manual fallback. Disks/VHD retain existing media engines; automatic boot is qualified per release.

Advanced provides actual Boot Spectrum, ROM/model readiness, controller keyboard, mounted-media transport, guest video/audio settings and read-only diagnostics. Changing a running model restarts only after confirmation.

Acceptance: no physical keyboard for supported direct launch; honest tape phases; safe partial-load cancellation; failed media cannot strand the shell; native ROM boots as expected; destructive library return restores selection. Trace reset ownership and guest execution rather than infer independence from the displayed screen.

## M4 — presets, virtual actions and durable settings

Host foundation implemented: validated authoring schema, editable generic QAOP preset, exact-release resolution/copying and ownership/action reference with neutral handoff, escape arbitration, overlapping source holds and bounded sequences. A host A/B override store and edit session now provide verified readback, generation conflicts, undo/cancel and session-only fallback, integrated into the controller/library reference. Compact control binary compilation/defensive decoding and no-heap C views are now implemented, preserving layers, chords, virtual actions and sequences. Graphical editor, firmware input scheduler/adapter, binary override storage and actual APF/SD persistence remain open. See [controls and launch](docs/CONTROLS_LAUNCH.md). See [parallel foundations](docs/PARALLEL_FOUNDATIONS.md) and [shell session](docs/SHELL_SESSION.md).

Tasks: single input owner across keyboard/joystick/hotkeys; logical matrix translation; per-source pressed-key accounting; reserved escape arbitration; neutral handoff; bounded action behavior; profile resolution; curated-copy editing; physical capture/layers; key/joystick picker; add-action naming; preview without guest injection; live action tray; verified A/B override persistence.

Acceptance:

- Physical controls and custom pulse/hold/toggle actions behave correctly per exact release.
- Triggering the shell suppresses all guest routes and releases prior contributions without stuck keys.
- Multiple sources holding the same key release independently; layer transitions are deterministic.
- Start+Select and a configurable accessible alternative work; conflicts and arbitration delay are visible.
- Edits survive restart; power interruption during each write/flush/readback stage preserves a prior valid generation.
- Failed saves keep in-RAM edits and say Session only; desktop/core generation conflicts are detected.
- UI says Game running throughout live tray/editing; Back is non-destructive, Library requires stop confirmation.

## M5 — compiler, packs and Pocket Sync

Host foundation implemented: offline folder/unpacked-pack scanner, explicit metadata grouping, unknown-title preservation, hash deduplication/reporting, self-contained generation compiler and verified A/B publication/fallback. Original fixture publication succeeds for 20 games/21 releases. Reviewed ZIP/compressed-TAR import, hash-bound previews, explicit format resolution/skipping and additive publication are implemented in `tools/pack_import.py` (see `docs/PACK_IMPORT.md`). A Rust Pocket Sync WASI plugin now verifies/publishes reviewed Python-prepared bundles (see `docs/POCKET_SYNC_INTEGRATION.md`); real WASI validation passes. Full in-plugin Rust ingestion, release distribution/installed-host loading, media qualification, artwork enrichment and actual SD/APF generation selection remain open. These tools do not modify user control overrides.

Implement a shared host library first: path normalization, supported-file enumeration, SHA-256 release identity, deterministic catalog binary, strict schema/bounds/CRC validation, pre-sized indexed artwork/glyphs, profile/recipe containers, incremental indexing and verified generation publication.

Then add the Extism/WASM host wrapper: choose import roots/packs, resolve ambiguous identification, enrich optional details/artwork, compile, validate, publish, report unresolved entries. Existing prompt/log APIs are the initial UI contract; a rich cover curator is a separate host surface if needed.

Acceptance: all supported indexed files remain reachable, including unknown titles and multiple revisions; broken covers have fallback; user profiles survive refresh/deletion/renaming; interrupted publication retains the previous generation; offline rebuild works. Test 10,000 records with a fixed supervisor RAM ceiling and streamed paging. Loose files copied after publication become visible after a desktop refresh; communicate this clearly.

## M6 — live overlay and MVP verification

Integrate the compositor with frame-boundary commits and consistent RGB/DE/sync latency. Qualify bordered/borderless and alternate machine video modes individually. A non-qualified mode gets an explicit supported route; do not change machine timing silently.

Run the complete matrix: models/peripherals; 20 representative curated releases; unknown/corrupt files; missing prerequisites; stuck/chord/toggle inputs; transfer failures/late completions; catalog/persistence interruptions; guest resets; native keyboard; sustained audio/gameplay with overlay drawing. Publish compatibility as tested combinations, not title-name-only claims. Compare guest traces/audio before and after UI integration.

Exit: the end-to-end local-library MVP passes, including configuration durability, pack refresh and original native access. Coherent pause remains separately scoped.

## M7 — online search, metadata and permitted downloads

Provider discovery/terms review precedes implementing adapters. Start with ZXDB-backed identity and verified provider/publisher pages. Use exact title/release evidence, provenance and current availability. Search results separate metadata matches from downloadable files. Offer user-selected downloads only where the provider/release permits them; otherwise provide a source link/import route.

Tasks: provider abstraction; query/cache/rate limits; ambiguous-result selection; original-source links; file validation/hash; permission/provenance records; optional metadata/artwork preferences; retry/offline behavior; compiler refresh after retrieval. No executable provider code or network stack on Pocket.

Acceptance: permitted file retrieved and indexed end-to-end; refusal/unavailable/rate-limit/timeout cases preserve the library; metadata source and exact release are reviewable; no bundling unknown-provenance ROMs. Rich desktop UX can use the shared compiler without imposing a larger FPGA runtime.

## M8 — release, updates and maintenance

Give SpectrumDeck its own core identity and Assets/Saves namespace. Package definitions, bitstream, glyphs, default schemas/profiles and documentation; keep upstream installation intact. Audit applicable notices/restrictions before distributing third-party content. Document user-supplied ROM setup and format-specific limits.

Acceptance: clean install, update, rollback and corrupt-catalog recovery are tested; custom controls remain intact; build inputs/tool versions and release checksums are reproducible/documented; timing/resource/compatibility evidence is archived. Maintain a small upstream adapter diff and regression fixtures for future merges.

## Follow-on features, with explicit prerequisites

| Feature | Priority | Prerequisite / boundary |
|---|---|---|
| Cover grid, custom collections, larger-text refinements | P1 | Library paging/render/glyph budget established |
| Desktop community presets, converted manuals/help | P1 | Stable identities/schemas/provenance and safe import validation |
| Random title choice, session timer | P1 | Basic library; durable lifetime statistics not implied |
| Screenshot capture | Research | Measured capture/write path without guest timing disruption |
| Coherent pause and save states | Research | Full CPU/ULA/audio/media/General Sound state and quiescence inventory |
| Sleep/resume and rewind | Later | Qualified full-state capture/restore, media positions and platform behavior |
| General-purpose runtime/multi-machine reuse | Contingency | Combined fit and concrete reuse requirement |

## Delivery discipline and task ownership

Hardware work owns clocks/reset, controller/render/CDC and timing evidence. Firmware owns adapter/file/input/profile lifecycle. Host tooling owns catalog/media identity/artwork/provider/publication. UI work uses the fixed technical contracts and physical-control flows. These are work categories, not invented team members; a single engineer can deliver them sequentially.

Keep an execution log with change → purpose → evidence → remaining gate. Simulate and run host checks before sending a candidate to Quartus. Save synthesis results before a multi-hour fitter run. Do not repeatedly synthesize for UI copy/assets. A failed gate returns work to the responsible module, preserves the last known-good artifact and updates scope/estimates.

Use the project's economical model defaults for established HDL edits, build scripts, compiler/plugin and UI work. Escalate reasoning only for demonstrated CDC/timing/state-capture problems; cross-file scope alone is not a reason for a more expensive model.

## Current execution

The recovered diagnostic archive and design specifications are complete, with the later-discovered firmware startup error explicitly recorded. Corrected baseline validation remains open. Implementation now starts with M0.01–M0.04 and the isolated M1 ROM experiment. Track exact changes and results in [IMPLEMENTATION_LOG.md](IMPLEMENTATION_LOG.md). M0 remains open until reviewed timing **and actual Pocket validation** pass.

Progress 10 October: corrected ROM synthesis completed; 4,096 synthesized initializer words match firmware. Map estimate is 14,353 ALMs, not a fitted budget. TimeQuest revealed a surviving pause clock through ULA contention logic, now replaced with a parent-clock enable and checked across five modes. A new isolated build automatically validates clock coverage before fitting. Detailed evidence and remaining audit are in the execution log.
