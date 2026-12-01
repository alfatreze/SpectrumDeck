# SpectrumDeck — companion hardware specification

Revision 0.1 • 10 October 2026 • architecture selected for implementation, subject to the gates below.

This specification supersedes architectural ambiguities in `SPECTRUMDECK_PLAN.md`. It specifies a fork and integration plan; it does not claim that the new hardware or firmware has been implemented. The upstream Spectrum remains a hardware machine, with a companion subsystem instantiated alongside it in the same FPGA bitstream. No library application runs on its Z80.

## 1. Engineering review and decision

**Select a small companion based on the existing PicoRV32 supervisor, dedicated UI memory, and a bounded Spectrum adapter. Ship startup takeover first; add a live action overlay through the same renderer.** Do not add a second CPU or a general-purpose GPU/runtime for the initial release. Desktop tools do expensive indexing, matching, image conversion and online retrieval.

Implementation correction: the earlier generated diagnostic firmware has a reset-vector ordering error; its bitstream is not a runnable upstream reproduction. Corrected startup/link guards and CPU simulations are now part of M0, before comparing new fits. The preserved placement/timing figures describe the original diagnostic input.

The recovered [Quartus investigation](research/CORE_INVESTIGATION.md) covers upstream commit `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b`. Quartus Lite 25.1 produced programming files with no compilation errors, but **setup timing fails by 0.250 ns**, a supervisor clock is unconstrained, actual placement occupies **17,147/18,480 ALMs (93%)**, and **96% of LABs** are touched. The firmware occupies 14,035 bytes of a 16 KB ROM. These measurements make a small companion the most defensible starting point; they do not prove that it fits.

| Review finding | Consequence | Required disposition |
|---|---|---|
| Spare ALMs are not a reliable integration budget | Routing/timing may fail before arithmetic capacity is exhausted | Recover ROM logic, close baseline timing, then fit the smallest renderer |
| Existing 16 KB firmware ROM uses 2,210 combinational ALUTs and no embedded memory | Expanding its present implementation may worsen congestion | Implement synchronous M10K ROM with verified wait-state behavior; measure actual savings |
| Existing OSD is 256×128 monochrome | It cannot provide the requested cover library | Replace shell graphics with indexed-colour scanout; preserve legacy keyboard functionality through the adapter |
| Mandatory ROM loading blocks current firmware startup | Missing ROM could prevent the library | Defer guest ROM initialization until Play/Boot Spectrum; make its APF slot optional and test platform behavior |
| Existing file loops block and omit completion-error checks | A bad card can leave the shell waiting indefinitely | One asynchronous transfer owner, bounded operations, explicit error recovery |
| Keyboard and Kempston suppression use different flags | UI navigation can leak into a game | One input ownership gate across all guest routes |
| Existing pause gates only parts of the machine | A menu is not proof of a coherent freeze | Label the first overlay “Game running”; withhold pause/suspend/state promises |
| Persistence scaffolding is commented out | A custom profile may not survive restart | Implement and power-interruption-test generation storage before release |
| Video coordinates derive from wrapped ULA counters | Drawing at raw ULA coordinates will misplace graphics | Define logical x/y from the actual active video window and delay all signals together |

The earlier plan's feature list remains useful. Tighten its promises: “full library” means all indexed supported files, including unidentified releases; “direct play” means no user typing, not universally instantaneous tape loading; “resume” initially means dismiss the live overlay, not restore a frozen machine. Do not advertise seamless sleep, rewind or universal loading until separately implemented.

### Architecture alternatives

| Route | Capabilities and advantages | Costs, risks and decision |
|---|---|---|
| Selected: existing supervisor + compact renderer | Covers, library, presets, action tray, native boot, controlled launch; retains one soft CPU and existing media services | New graphics/file scheduling must be written; keep this bounded rather than grow a miniature OS |
| Stripped openfpgaOS-derived runtime | More reusable application tooling and richer UI infrastructure | Needs a combined fit, memory integration and toolchain reconciliation. Existing Spectrum placement leaves little safe margin. Reconsider only if measured results beat the compact design or a multi-machine app platform becomes a requirement |
| Menu running inside the Spectrum | Small hardware additions and existing video | Consumes guest state, couples UI to ROM/model/keyboard behavior, misses the requested independent companion lifecycle |
| Separate launcher bitstream | Excellent isolation and potentially richer graphics | Cross-core handoff and persistent selection transport are not established APF services. Not the foundation for this product |
| Software Spectrum emulator under a runtime | Potentially simpler application integration | Changes the defining hardware-emulation goal and compatibility/timing model; a separate product alternative |

The [openfpgaOS SDK](https://github.com/openfpgaOS/openfpgaSDK) is a reuse candidate, not evidence that its hardware coexists with this core. Borrow small compatible utilities after reviewing their licences and memory assumptions.

### Startup takeover and overlay are complementary modes

Startup takeover owns the entire image and all controls while guest reset is asserted. It can index/display data, choose a profile and recover a failed launch without a working Spectrum ROM. A live overlay intercepts controls and composites graphics over a running guest; the game and media continue until coherent pause is qualified. Returning from gameplay to the full library is initially a **destructive stop**, requiring confirmation. Both modes share graphics and input services, but have different safety rules.

## 2. Requirements and invariants

| ID | Requirement / release acceptance |
|---|---|
| R01 | On core selection, the first usable screen is the library or a useful recovery screen; no Z80 execution before Play or native Boot |
| R02 | Every indexed supported file is reachable with physical controls; unknown titles and absent artwork remain usable |
| R03 | Selecting Play applies a release-specific profile and launches without user keyboard entry |
| R04 | Users can select, duplicate and edit presets; add named virtual actions; persist overrides across power cycles |
| R05 | Guest reset, loader failure and native boot cannot erase shell state or strand control ownership |
| R06 | Native mode reaches actual Spectrum BASIC/loader and exposes a controller-operated keyboard and media controls |
| R07 | Overlay input cannot reach keyboard, joystick or guest hotkey routes accidentally |
| R08 | SD/metadata errors have explicit recovery; incomplete desktop publications do not replace a working catalog |
| R09 | No UI memory traffic competes with the guest SDRAM in the first implementation |
| R10 | Gameplay timing and audio remain equivalent to the reviewed upstream baseline across supported models/peripherals |

Invariant: APF package reset is distinct from guest reset. APF reports running once the supervisor can service commands; that does not mean the Z80 is running. Only the adapter releases the guest. No UI screen writes arbitrary guest registers or RAM directly.

### Boot sequencing correction — 11 October 2026

The companion's catalog-ready condition must never block the APF transition that releases its firmware CPU. The current PicoRV32 reset depends on APF `reset_n`, released by host Reset Exit (`0011`); firmware therefore cannot initialize the catalog before that event. This replaces any interpretation that APF Ready-to-Run waits for the launcher firmware to load the library.

| Phase | Required behavior |
|---|---|
| Booting / Setup | Hardware clocks, bridge buffers and memory interfaces become ready. Advertise Setup when host writes can be accepted, without waiting for firmware or library files. Keep guest execution held. |
| Initial host asset delivery | Accept boot slots and latch `008F` all-complete in the bridge domain. Preserve transferred data across supervisor reset release. A deferred catalog slot is metadata for later reads, not a fully loaded catalog. |
| Ready-to-Run / Reset Exit | Complete the APF handshake using hardware readiness, independently of catalog parsing. If changing the bridge FSM, separate Setup reporting from the target `0140` issuance condition; the current template-derived queue couples them. Test command ordering explicitly. |
| Launcher starting | Release the supervisor after Reset Exit. Display an embedded loading/recovery screen, initialize renderer/font/palette, then open and validate the catalog through APF target services. Guest remains held. |
| Library / recovery | Show the library or actionable missing/corrupt-data recovery. Asset failure cannot prevent APF command servicing or strand the boot handshake. Native Spectrum boot remains a deliberate Advanced action. |
| Play / native boot | Validate the selected model, ROM/media and controls; complete required transfers and acknowledge ownership; then release the guest. Failed launch returns to recovery with guest held. |

Guest reset assertion must not reset the supervisor, APF bridge, library state or presentation service. APF Reset Enter must stop/cancel the relevant transactions and reassert guest hold; Reset Exit must not reuse stale launch permission. Optional-slot user reload may send `008A` without `008F`, so runtime reload handling must not wait for a new cold-boot all-complete event. Exact timeouts require measured APF/media behavior; use visible recovery rather than an arbitrary delay that releases the guest.

Acceptance tests must prove that Reset Exit can arrive while the catalog is absent, that firmware reaches the actual font/palette/catalog/control load calls, and that no guest instruction executes before an explicit successful launch. The existing startup-marker test and MMIO injected-value tests do not establish these properties.

## 3. Hardware decomposition and integration seams

```mermaid
flowchart LR
  Host[APF host / SD services] --> IO[Single file-transfer owner]
  IO --> CPU[Existing PicoRV32 supervisor]
  CPU --> Draw[Indexed renderer]
  Draw <--> SRAM[Dedicated 256 KB SRAM]
  CPU --> Adapter[Versioned Spectrum adapter]
  Pads[Physical controls] --> Router[Input ownership / action router]
  Router --> CPU
  Router --> Adapter
  Adapter --> ZX[Z80 / ULA / media / sound]
  ZX --> Mix[Frame-boundary compositor]
  SRAM --> Mix
  Mix --> Video[Existing APF video output]
```

Proposed modules: `sd_supervisor_bus`, `sd_machine_adapter`, `sd_input_router`, `sd_sram_ctrl`, `sd_draw_engine`, `sd_scanout`, `sd_compositor`. Prefix refers to SpectrumDeck, not an SD-card electrical controller. Continue using APF storage services; do not implement raw FAT or SD pins.

Preserve Spectrum modules and their memory owners wherever possible. Replace scattered supervisor accesses with a small adapter façade around existing reset, status, ROM/media, matrix and joystick signals. Upstream merge points remain in `core_top.sv`; avoid editing CPU, ULA and sound internals merely to add UI features.

### Clock and reset contract

The source PLL supplies **112 MHz `clk_sys` and 56 MHz `clk_56`**. `ce_7mp` is a one-cycle pulse every sixteen `clk_sys` cycles and is used as a 7 MHz clock by PicoRV32 and some services. It is not a 28 MHz parent or an ordinary CPU clock-enable input.

First repair the baseline generated-clock definitions, duplicated SDC loading, failing pixel path and unjustified exceptions. For the companion integration, prefer a **dedicated 7 MHz PLL output on a global clock network** for the supervisor domain, leaving Spectrum enables unchanged. This can be an additional output of the existing PLL; confirm legal divider/phase settings and routing in Quartus. Move supervisor CPU, bus and APF target-transfer synchronization coherently. Do not replace every occurrence of `ce_7mp` blindly: classify guest vs supervisor consumers first.

The current MMIO fit deliberately retains the constrained `ce_7mp` clock to measure that baseline. Its post-map approximately 5.94 ns clock skew is an estimate with unassigned placement, not evidence of routed skew. Keep this diagnostic fit; if fitted paths confirm problematic clock routing, make a dedicated supervisor-clock revision as a separate measured change. Do not false-path related-clock request/response buses or add per-bit synchronizers to their data. If a replacement domain is genuinely asynchronous, redesign the transaction boundary as a held-data mailbox or FIFO with a proven capture window.

The renderer/controller runs at 56 MHz. Cross-domain commands use an asynchronous FIFO or stable mailbox with request/acknowledge toggles; multi-bit values stay fixed until acknowledged. Status/counters are latched snapshots. Resets assert safely and deassert synchronously in each domain. Do not use unconstrained combinational clock gating. If the PLL route cannot be made safe, retain a properly constrained/routed generated clock as a documented measured fallback.

A synchronous ROM changes fetch latency. Require CPU `mem_valid`/`mem_ready` regression, instruction execution comparisons and APF/media tests before accepting the conversion. Start with 32 KB embedded code ROM and 32 KB working RAM as **provisional allocation**, including stack watermarking; fit actual M10K packing before committing these sizes. Do not require external executable firmware for boot recovery. External firmware loading is a later development convenience with a stable embedded rescue loader.

### Video contract

The library owns pixels independently of the guest, but the first design reuses the running ULA timing service while holding the guest CPU/machine in reset. ULA counters continue in the inspected source. Explicitly fix library timing/model to the reviewed 48K bordered 320×240 mode. This preserves an established output path without an unnecessary second raster generator.

Define `ui_x=0..319`, `ui_y=0..239` relative to the asserted active-output window, not raw ULA HC/VC. The active window wraps; derive origin and line/frame boundaries from the existing scanout. Pre-fetch SRAM lines, then align RGB, DE, HS and VS with identical pipeline latency. Source selection and palette/buffer changes take effect only at a qualified frame boundary. Multiplex pixel values, **not clocks**.

In gameplay, preserve the user's border/model selection. Normalize overlay coordinates for the selected scaler window; certify 320×240 and 256×192 separately. Timex/512-pixel modes and alternate model timings require explicit overlay validation. If a mode lacks validated overlays, expose the action tray after a confirmed stop or a supported temporary display transition; do not silently corrupt video. Changing timing must not change the guest model merely to accommodate UI.

If stable library video cannot be obtained under all guest reset paths, add an independent compatible raster generator as a separately measured fallback. This is a defined contingency, not an assumption that arbitrary pixel clocks are accepted by Pocket.

## 4. Graphics, memory and bandwidth specification

The [official external-hardware documentation](https://www.analogue.co/developer/docs/openfpga/external-hardware) specifies 256 KB asynchronous SRAM, separate PSRAM banks and SDRAM. The inspected core leaves SRAM and CRAM1 inactive; CRAM0 belongs to General Sound. Use SRAM for UI, leave guest SDRAM and CRAM0 ownership unchanged.

Use 8-bit indexed pixels and a separate 1-bit coverage mask. Mask 0 selects guest pixels; mask 1 selects the indexed UI pixel. Index 0 is a valid opaque black. Two palettes of 256 RGB888 entries reside in embedded memory; swap palette, pixel buffer and mask as one presentation transaction. Reserve indices 0–31 for interface colours; desktop conversion quantizes artwork into the remaining 224 entries (`32–255`). Under **ADR-006 (2026-12-01)**, M2 Library/Details screens display a single cover at a time and attach a **per-cover 224-color palette** (swapped atomically with the frame via the existing double-buffered hardware palette, zero extra RTL), avoiding cross-library posterization; a future P1 multi-cover grid uses separate shared-palette thumbnails.

| SRAM byte range | Allocation |
|---|---|
| `0x00000–0x12BFF` | Pixel A: 320×240 = 76,800 bytes |
| `0x14000–0x26BFF` | Pixel B: 76,800 bytes |
| `0x28000–0x2A57F` | Mask A: 9,600 bytes |
| `0x2B000–0x2D57F` | Mask B: 9,600 bytes |
| `0x2E000–0x3FFFF` | 73,728-byte staging/cache region |
| Inter-region gaps | Reserved, never used implicitly |

Pixels are row-major, one byte per pixel. Mask row stride is 40 bytes; bit 0 covers the leftmost pixel in each byte. The controller translates byte requests to the physical 16-bit SRAM interface and obeys byte enables and bus turnarounds. Front buffers are scanout-only. Draw commands target back buffers. Presentation acknowledges the exact completed generation. With double buffering, do not modify the next frame while it is still being scanned out; redraw the full logical screen or synchronize dirty regions after a swap.

Implement only rectangle fill, indexed blit and 1-bit glyph expansion initially. No alpha blending, scaling, vector paths, JPEG decoding or shader effects on Pocket. A clipped 32-byte command descriptor and at most 64 queued commands bound firmware RAM use. Coordinates, stride, source length and destination extent are checked before DMA. Invalid commands return an error and cannot write outside their allocation. All text is rasterized through a packaged 1-bit glyph atlas; desktop conversion generates artwork at final size. Under **ADR-007 & ADR-008 (2026-12-01)**, M2 firmware pre-renders the `Departure Mono 22 px` wordmark as a ~400 B 1-bit sprite, pins the 4 core `Tamzen` strikes (`12R`, `12B`, `14B`, `20B` ≈ `34 KB`) in SRAM staging (`9R`/`14R` optional later, minimal 1-bit rescue font in ROM), drives screens via a pure-C **Helios-lite** view/dirty-region engine (`vw_switch()` + `frame_begin()/frame_end()`), and probes the SRAM blitter in an off-screen scratch cell before leaving the rescue UI.

Two scanout line buffers hold 320 indexed pixels plus 40 mask bytes each (720 bytes total). Add a line-ready flag and underflow counter. An underflow produces a deterministic fallback line and a diagnostic, never stale SRAM/guest data.

**Budget, not measured performance:** a six-cycle SRAM transaction at 56 MHz is approximately 107 ns, conservatively longer than the nominal 55 ns access specification but not a substitute for pin-level timing analysis. Full-frame reading at an assumed 50 frames/s consumes 4.32 MB/s including masks. At 7 MHz active pixel rate, packed pixels require 3.5 million 16-bit reads/s and masks another 0.4375 million reads/s, approximately 42% of that simplified transaction capacity. Actual guest raster modes, turnaround, FIFO filling and writes must be scheduled and measured. Give scanout deadlines priority; throttle drawing rather than perturb guest timing. Target responsive selection feedback within 100 ms and artwork within 250 ms; these are acceptance targets, not baseline results. Use dirty updates/static screens, without claiming 30 full redraws/s.

CRAM1 is optional for a later larger artwork/catalog cache. A PSRAM controller must follow its device initialization and turnaround rules, never assert both die selects and avoid treating the highest reserved configuration address as ordinary RAM. Do not clone the existing General Sound controller without checking its clock-dependent parameters. The first 20-title spike can stream selected artwork through SRAM staging and does not depend on PSRAM.

## 5. Supervisor-to-machine ABI

Keep existing firmware address windows during the first refactor: ROM `0x00000000`, RAM `0x10000000`, legacy OSD `0x20000000`, I/O `0x30000000`, media `0x40000000`, bridge `0x50000000`, transfer buffer `0x60000000`, guest-memory window `0x90000000`. Add renderer registers at **`0x70000000`** and adapter registers at **`0x80000000`**, after verifying decode collisions. These are CPU addresses, not APF bridge command addresses.

Adapter header registers: ABI major/minor, capability flags, guest lifecycle, current operation sequence, progress phase, result/error, and ownership state. Commands contain a monotonically advancing 32-bit sequence and validated parameters. Only one mutating operation runs at a time. Repeat reads are harmless; duplicated command sequences return the prior result. Never accept a second launch midway through a first.

| Command | Contract |
|---|---|
| `HOLD_GUEST` | Assert guest reset, revoke guest input, clear virtual holds; supervisor stays alive |
| `CONFIGURE` | Apply a validated model/peripheral profile while held; reject unsupported combinations |
| `LOAD_ROM` | Validate expected ROM layout/size/digest, load through existing adapter, report missing/invalid ROM |
| `LOAD_SNAPSHOT` | Parse supported SNA/Z80 variants, load machine state through reviewed upstream mechanisms; format-specific completion |
| `MOUNT_MEDIA` | Open the selected tape/disk/VHD release and attach required volumes; no automatic loader promise |
| `RUN_RECIPE` | Execute a bounded, release-specific input/media recipe; expose phase and safe cancellation points |
| `RELEASE_GUEST` | Require successful preparation, committed profile and input neutrality; release at the reviewed boundary |
| `SET_INPUT_PROFILE` | Replace bindings atomically after releasing prior ownership; never leave keys stuck |
| `SHOW_OVERLAY` / `HIDE_OVERLAY` | Change pixel/input ownership together; no pause implication |
| `STOP_TO_LIBRARY` | Destructive guest reset after UI confirmation; remember library position |
| `BOOT_NATIVE` | Configure/load ROM and release into actual BASIC/loader, without injecting a game recipe |

Error codes include missing prerequisite, invalid file, incompatible model, unsupported loader, transfer timeout, host error, canceled, profile invalid and persistence unavailable. Each exposes retry safety. UI code cannot call arbitrary guest-memory writes; the adapter owns any necessary snapshot or ROM initialization.

## 6. Files, catalog and desktop publication

The [documented APF commands](https://www.analogue.co/developer/docs/openfpga/host-target-commands) provide named-file opens and offset reads/writes, a 32-entry slot table, transfer results and flush. No directory-enumeration command is documented. Therefore desktop enumeration is the product contract: new loose files become visible after an index refresh, not magically when copied onto SD.

Retain upstream slots Disk 1, Tape 2, DivMMC 3, Snapshot 4, ROM `0x200`, CFG `0x400`. Proposed companion slots `0x1000–0x1007` cover manifest, index, artwork, recipes, presets, two override generations and settings. Declare their actual APF definitions only after checking parameters/path behavior against the current firmware. Total remains below 32 entries. Namespace the fork's core ID and assets to coexist with upstream; do not overwrite its data or claims of compatibility.

All transfer clients share one owner FSM: queued → issued → acknowledged → completed → verified. Check result codes at completion and verify requested range. Stage chunks through the existing 1 KB bridge RAM; reject zero-byte chunks before subtracting 1 from a length. Bounds-check arithmetic in a wider type. Model timeout separately from safe cancellation: an in-flight APF request must be drained or recovered through a documented transport reset before reusing its buffer. A late completion cannot satisfy a newer request. During a timed-out transfer, the shell remains usable from local graphics/state and reports recovery options.

Use relative, normalized paths under allowed platform Assets/Saves roots. Reject traversal, embedded NUL, overlong paths and arithmetic wrap. Never infer write success from enqueueing a command.

### Catalog v1 wire format

Use a desktop-readable JSON authoring manifest and a bounded little-endian binary on Pocket. Binary format version is independent of adapter ABI and core release. Stream records; do not allocate a whole catalog or artwork file in supervisor RAM.

Index header is 64 bytes: magic `SDEKIDX1` (8), major/minor `u16/u16`, header bytes `u32`, total bytes `u32`, publication generation `u32`, game count `u32`, release count `u32`, game/release/string section offsets `u32` each, string bytes `u32`, game/release strides `u16/u16`, payload CRC32 `u32`, header CRC32 `u32`, flags `u32`. CRC32 uses IEEE reflected polynomial `0xEDB88320`, init/final XOR `0xFFFFFFFF`; header CRC is computed with its own field zeroed. Payload is bytes after the header. Counts and strides must agree with non-overlapping sections and file length. Reject unknown major versions; accept larger minor records only via declared strides and known flags.

Game records are 64 bytes: game UUID (16), title string offset (4), sort string offset (4), detail string offset (4), first release index (4), release count (2), flags (2), artwork offset/length (4 each), default release-relative index (2), reserved (2), collection mask (4), detail length (4), reserved (8). All offsets are section-relative as explicitly named; reserved fields are zero. Strings are UTF-8, terminated within the string section; displayed text falls back safely for unavailable glyphs. Sorting/search aliases are generated on desktop. Keep original accented titles in metadata rather than silently changing identity.

Release records are 80 bytes: release SHA-256 (32), media-path string offset (4), file bytes (4), format/model IDs (2 each), recipe offset/length (4 each), preset ID (4), dependency ID (4), compatibility flags (4), volume-set ID (4), display-label string offset (4), reserved (8). Unknown or ambiguous identification never borrows a confident compatibility badge. A game groups releases; bindings and recipes resolve against the full release hash, not filename alone. Files >4 GB are excluded by v1's compiler with an explicit report; they are unnecessary for ordinary Spectrum media.

Artwork contains fixed-size indexed tiles, explicit dimensions/stride/palette version and CRC; per-game selected cover is 80×104 pixels, grid cover 80×104 or separately prepared smaller tiles. The small renderer does not rescale. Missing/corrupt covers use an original typographic fallback. Recipes and presets have independent bounded containers and record CRCs. Canonical schema, encoders and decoder fixture tests are implementation deliverables; this specification is not an already-shipped ABI.

Initial host implementation: [COMPANION_ASSETS.md](docs/COMPANION_ASSETS.md) defines the authoring schema, exact artwork/font containers, format/model identifiers and compiler/decoder checks. It implements the index and artwork subset with zero recipe/preset/dependency/compatibility fields, original non-playable fixtures and five font sizes. This is a reference contract for subsequent firmware integration, not a deployed ABI. Body-text atlas metrics conservatively require 17 px line spacing at 12 px size; qualify any tighter Figma spacing on the device. Under **ADR-006 & ADR-008 (2026-12-01)**, M2 (`v1.1`) extends `SDEKART1` tiles with a per-cover 672 B RGB888 palette (`32–255`), aspect-ratio preservation inside `80×104`, and a cover reuse key, and extends `SDEKIDX1` with a 27-entry A–Z letter jump table (`#`, `A`–`Z`), a collection-name table for `collectionMask` bits, and CP437-safe path enforcement for any external SD media files.

Publication writes a new generation into its own directory, verifies digests and references, then publishes the manifest last. Keep the previous verified generation. On-card FAT behavior is not assumed atomic; a torn manifest is detected and can fall back to its previous valid copy. Catalog and overrides carry distinct generations so refreshing artwork cannot erase bindings.

### Pocket Sync and provider integration

Use a shared host library/compiler with an Extism/WASM wrapper for Pocket Sync/pupdate. The [existing plugin API](https://github.com/openfpga-library/pocket-plugin) exposes filesystem/HTTP and prompt/log interactions; a rich visual curator needs a separate desktop surface or a host extension. First plugin flow: choose folders/packs → enumerate → hash/identify → review ambiguous matches → enrich optional artwork/details → compile → verify → publish → summarize unresolved files.

Import packs without rewriting game content. Preserve pack provenance and map existing relative paths to stable release IDs. Incremental refresh hashes changed files, keeps user overrides, and reports deletions. Use bounded parallel desktop retrieval, provider rate limits, cache/ETags and offline rebuilds. Separate metadata identity from downloadable-file permission.

Provider adapters should start with ZXDB-backed identification and link to the original release page. Verify current APIs/terms and title-specific download availability before implementation; do not treat a database entry as permission to mirror a file. Where permitted, offer explicit user-selected downloads from the original publisher/author or documented archive, validate type/hash, record source URL and access date, then index. Where absent, offer a source link/import. No network/search/download promise on Pocket itself. Candidate sources and policy are in the original plan; this specification deliberately does not invent a universal download endpoint.

## 7. Launch recipes and hardware compatibility

One-button launch has separate paths:

1. **Snapshots:** validate format/version/model, apply hardware profile, prepare ROM/dependencies, restore supported machine state and release. Successful snapshot load can bypass BASIC typing. It is a launch image, not full save-state support.
2. **Tapes:** select model and reviewed ROM, attach tape, wait for the native environment, inject the appropriate ROM-specific loader input, start playback, and run any verified menu-selection steps. Loading still takes the time required by the implemented tape path; turbo modes are compatibility-specific.
3. **Disks/VHD/multi-volume:** retain existing media engines and native/manual access first. Automatically boot only releases with a tested recipe and dependency set. Custom/protected loaders remain visible with an honest manual route.

Bound recipes to at most 64 operations and explicit timeouts. Initial operations: wait frames, wait for a validated adapter condition, press/release matrix keys, joystick event, tape play/stop, choose volume, and finish/fail. No arbitrary Z80 code execution or unchecked memory-patch bytecode. Recipe effects are named and inspectable on desktop. If an adapter condition requires a ROM-specific screen/memory signature, whitelist the ROM/release pair and read it through the adapter. Do not claim universal detection from a fixed delay.

Spectrum 48K token entry for LOAD and 128K menu/editor behavior differ. A generic ASCII typing macro is inadequate: CAPS/SYMBOL shifts, token mode and simultaneous matrix keys matter. Each automated recipe is tied to known ROM/model and release hashes. Launch failure offers Retry, Native loader with selected media, or Library. Cancellation during RAM loading holds/reset-clears the partially loaded guest before another launch; cancellation after guest release is a confirmed stop. Never let a half-loaded guest run.

## 8. Input presets, virtual actions and persistence

Input ownership states: LIBRARY, RECIPE, GAME, LIVE_TRAY, BINDING_EDITOR, NATIVE_KEYBOARD. One hardware gate applies to matrix, Kempston/Sinclair/Cursor routes and guest hotkeys. Source contributions combine in an adapter-owned logical pressed-key representation, then translate to the core's active-low row conventions. Maintain reference counts/source bitsets so releasing a macro does not release a physical binding holding the same key. Keyboard rows follow the actual upstream wiring; test CAPS SHIFT/SYMBOL SHIFT and multi-key combinations.

Preset resolution: built-in fallback → curated release preset → user-selected duplicate → per-release override. A profile names logical actions, joystick mode and physical sources. Maximum initial limits: 32 actions, 32 bindings, 8 layers, 8 keys per action, 16 steps per bounded macro. Prevent cyclic layers and reserved escape binding conflicts. Support hold, pulse, toggle and bounded sequence semantics; pulse duration is configurable in frames. D-pad can map to keys or joystick; A/B/X/Y/L/R/Start/Select are source identities, without hardcoding their guest meaning.

Default shell escape is Start+Select held for 300 ms. Delay forwarding the chord's constituent presses until arbitration resolves; when triggered, suppress both and release guest input. If one button was already held, release its guest contribution before taking ownership. Provide a configurable single-button hold alternative, with explicit tradeoff/delay feedback. Escape arbitration is always active even when a custom game preset changes. Neither the Pocket system button nor touch input is available for this contract.

Virtual buttons are a **controller-operated action tray**, not touch targets: select a named action, A sends a pulse/toggle/sequence, B closes, holdable actions use an explicit “Hold/Release” state. Display active holds; closing releases transient tray contributions unless the user explicitly chose a retained toggle. Before resuming guest control, require neutral physical buttons to avoid an accidental jump/fire. Configure overlays so games needing uninterrupted real-time input can favor physical bindings; the tray takes navigation ownership.

Per-title editor flow: select preset → duplicate if curated → select action → capture physical button/chord/layer → choose Spectrum keys or joystick → choose behavior → test in a matrix preview → save. Adding an action requires a name, assignment and behavior; labels alone are not bindings. Preserve cancel/undo. Do not overwrite the curated original.

Use two preallocated override files in Saves, each with magic/version, generation, payload length, full release hashes, bounded action records and CRCs. Write the inactive generation, await completion, flush, reread and verify, then make it the preferred valid generation. At boot choose the newest valid generation with defined wrap-aware comparison. A torn write loses only the newest change. Whole-file A/B protects against many interruptions, but is not a promise of atomic FAT updates or immunity to card corruption: preallocate both files and test platform behavior.

Hardware qualification must include actual media durability, not only successful write completion or reread. The skill's KB-032 flush timeout and KB-035 Quit-time interact record are single-device community observations with unrecorded firmware; neither proves a general failure nor a replacement storage guarantee. Evaluate small interact preferences/diagnostics separately; do not truncate arbitrary per-title presets to the observed 64-byte record. Until writes/flush/restart and interruption tests pass, retain desktop-managed presets and session edits and leave verified-persistence capability unset. See [audit review](docs/CLAUDE_AUDIT_REVIEW.md).

Display “Saved” only after verification. If writes fail, keep edits in RAM, show “Session only”, retain the previous disk generation, and permit retry/export through desktop recovery. Core/desktop edits use generation conflict detection rather than last-writer silence. Persist favorites/recent/settings separately or as versioned sections; keep their frequent updates batched. Save profile edits explicitly rather than on every input event.

## 9. Advanced mode and Steam Deck-inspired scope

Advanced starts with Boot Spectrum, model selection, controller keyboard, mounted-media selection/playback, reset and guest video/audio options. Validate model/ROM/peripheral dependencies before applying. A running-game model change is a confirmed restart. Keep a read-only diagnostics page for core/catalog/adapter versions, media status, transfer result and underflow count. The ordinary library hides these implementation details.

Adopt controller-first library, recent/favorites/collections, per-game mappings, clearly qualified compatibility, helpful loading phases and local controls/help. Optional P1 features: random choice, play-session duration (not lifetime accuracy without durable recording), manuals converted to readable text or paginated low-resolution images, screenshot capture after a separate storage path is tested, and profile sharing through desktop. The [Steam Deck software page](https://www.steamdeck.com/en/software) supplies the usability inspiration; Pocket implementation remains deliberately smaller.

Defer full pause, save states, sleep/resume, rewind, achievements, cloud synchronization, on-device store and unsupported accessibility automation. Full state work must enumerate CPU registers, RAM/banks, ULA phase, interrupts, audio, tape position, disk controllers, General Sound and pending transfers; snapshots alone cannot satisfy it.

## 10. Implementation and verification gates

| Gate | Deliverable and pass criteria | Failure response |
|---|---|---|
| G0 Reproducible baseline | Audit file-level licences; restore/review `keyboard.mif`; clean missing references; constrain real clocks/I/O; close all required-corner timing; hardware-test unchanged guest | Do not stack UI onto an unexplained failing baseline |
| G1 Resource recovery | Synchronous firmware ROM, verified fetch/bus semantics, reviewed 7 MHz domain; before/after fit and timing | Retain known-good interface; investigate packing before removing peripherals |
| G2 Minimal independent shell | SRAM controller, deterministic 320×240 colour screen and 20-cover fixture; no guest instructions before Play; no-ROM recovery visible | Prove APF optional-slot startup, then independent raster fallback if required |
| G3 Complete launch | One authorized snapshot and one tested tape release, correct model/profile, native boot, error/cancel recovery, no stuck keys | Keep manual/native route and expose truthful compatibility |
| G4 Controls and durability | Preset duplicate/edit/add action, tray semantics, neutral transitions, A/B storage; restart/power-cut tests preserve previous valid edits | No persistent-presets release until durable path passes |
| G5 Catalog/plugin | Loose-file + pack import, ambiguity review, unknown fallback, indexed paging, safe publication and offline refresh | Keep previous generation; report partial import |
| G6 Live overlay/regression | No guest SDRAM contention, every supported video/model overlay tested, input suppression and gameplay/audio traces equivalent | Restrict unsupported overlay modes explicitly; never imply pause |
| G7 Release | 20 curated representative end-to-end titles plus broad malformed/unidentified fixtures; published compatibility and reproducible sources | Release as a clearly bounded preview until gates pass |

Meaningful automated checks: binary decoder fuzzing (counts/offsets/UTF-8/CRC/version), media format fixtures, overflow/zero-length transfer assertions, input ownership and reference-count sequences, recipe bounds/timeouts, renderer clipping/front-buffer write assertions, CDC analysis, pin timing and line underflow stress. Use shared host-buildable shell logic to replay controller sequences and error states.

Hardware matrix includes 48K/128K/Pentagon and enabled peripherals; bordered/borderless/alternate video; cold start with missing ROM/catalog/card; corrupt artwork; 20 curated releases with different loader behavior; neutral/stuck/chord input; timed-out host commands; repeated resets; and power removal during each persistence phase. Test a catalog of at least 10,000 entries with a fixed memory ceiling, preserving selection while paging. Record latency and bandwidth measurements rather than infer them from capacities.

Do not rerun a multi-hour Quartus build for screen-copy changes. Separate UI/catalog logic from HDL, simulate firmware on host, then synthesize at hardware gate changes. Once the integration fits, rerun all timing corners and audit coverage/exceptions, not just the headline slack. Maintain the original Spectrum feature set unless an explicitly named lean variant is chosen later.

## 11. Evidence, open decisions and handoff

All useful VM build outputs are local: reports/log, `.rbf`/`.sof`, generated simulation netlist/settings, project inputs, build ID and firmware initializer in `research/quartus-baseline/`. `SHA256SUMS` covers the archive. Scratch compiler databases are not needed for the review. Diagnostic programming files are **not release binaries** and have not been deployed.

Open measurements: actual SRAM pin timing/bandwidth; optional-ROM APF startup; new supervisor clock/ROM cost; combined renderer fit; active-window origin in every guest mode; APF write/flush durability; gameplay regressions; safe coherent pause. These are engineering gates, not reasons to leave the architecture undecided.

Recommended next implementation task: complete G0–G2 with a fixed 20-title fixture and no network/UI richness. The selected approach best matches the intended independent companion while respecting the observed FPGA congestion. Revisit a larger runtime only with combined measured evidence. Routine compiler/plugin/UI implementation can use the project's lower-cost Sol/Terra defaults; reserve stronger reasoning for unresolved timing, CDC or whole-machine-state problems.

Design handoff: 320×240 indexed canvas, fixed glyph atlas, pre-sized covers, rectangular graphics, 1-bit coverage, no transparency effects beyond the mask, physical-control navigation, explicit live-game state, and honest loading/error/persistence copy. The following UI proposal must meet these constraints.

Accepted typography (10 October 2026): **Departure Mono 22 px for the SpectrumDeck wordmark**; **Tamzen 20 px bold headings, 14 px bold game titles, 12 px body/controls and 9 px nonessential micro labels**. Larger-text body uses Tamzen 14 px regular. Tamzen uses distinct native bitmap strikes; Departure Mono is baked from its exact 11 px outline grid at 2×. No runtime font rescaling. Seven selected atlases total 58,640 bytes and include original arrow icons, explicit metrics, source hashes and retained licences. The selected host assets and previews are implemented. Figma font application is pending font availability in its font service; the Moodboard records this choice. Physical Pocket legibility remains a hardware gate. See `assets/fonts/spectrumdeck-v1/manifest.json` and `tools/build_ui_fonts.py`. Editable Tamzen outline conversions have separate family names per strike to prevent font substitution.

## Appendix A. Register and command layouts for the first spike

These layouts are proposed v1 interfaces, to be frozen after G2 simulation. All CPU MMIO registers are aligned 32-bit little-endian words. Unsupported writes return a bus response and set an error; they never hang PicoRV32 indefinitely. Reserved bits read zero and must be written zero. Hardware publishes completed results before raising acknowledgement/interrupt.

### Adapter at `0x80000000`

| Offset | Access | Definition |
|---|---|---|
| `0x00` | R | Signature `0x53444131` (numeric constant, not endian-sensitive ASCII comparison) |
| `0x04` | R | ABI: major in bits 31:16, minor in 15:0 |
| `0x08` | R | Capabilities: bit 0 native boot, 1 snapshot, 2 tape, 3 disk, 4 DivMMC, 5 overlay, 6 verified persistence, 7 coherent pause; only qualified features set |
| `0x0C` | R | Lifecycle enumeration: HELD=0, PREPARING=1, RUNNING=2, NATIVE=3, FAULT_HELD=4 |
| `0x10` | RW | Next sequence; writable only while command interface idle |
| `0x14` | RW | Opcode, unsigned 16-bit value; upper bits zero |
| `0x18–0x24` | RW | Four argument words; meanings fixed per opcode |
| `0x28` | W | Submit doorbell: write 1 after arguments/sequence; busy submissions rejected |
| `0x2C` | R | Operation: idle/busy/completed/error plus safe-cancel flag and phase ID |
| `0x30` | R | Completed sequence |
| `0x34` | R | Result/error code |
| `0x38`, `0x3C` | R | Progress done/total; total=0 means indeterminate, never divide by zero |
| `0x40` | W | Cancel sequence; mark requested, acknowledge only at a safe boundary |
| `0x44` | RW | Input owner enumeration; transition goes through router release/neutral handshake |
| `0x48` | R | Latched diagnostic flags, including unsupported mode and transport recovery |

Assign command IDs 1–12 in the table order of section 5. `CONFIGURE` takes an enumerated configuration ID, not an arbitrary status-register mask. Media/ROM commands refer to a validated descriptor in supervisor RAM; argument 0 is its address, argument 1 its byte length, and remaining arguments zero. The adapter checks that descriptor memory lies wholly in an allowed supervisor region before copying it. Input profiles use the same bounded-descriptor rule. Hardware-supported and firmware-orchestrated commands share one logical queue; avoid implementing redundant parallel command engines.

### Renderer at `0x70000000`

Offsets `0x00/04` signature/version; `0x08` status; `0x0C` error; `0x10` command-ring base; `0x14` ring entry count (power of two, maximum 64); `0x18` producer index; `0x1C` consumer index; `0x20` doorbell; `0x24` present request generation; `0x28` completed presentation generation; `0x2C` front buffer/palette selection; `0x30` scanout underflow counter; `0x34` requested output mode (guest/library/overlay); `0x38` committed output mode. Ring addresses refer to a dedicated dual-clock embedded-RAM window, not guest RAM or unarbitrated CPU working RAM. Firmware cannot update an entry until the consumer has released it. The bridge from CPU MMIO copies command entries into the renderer domain; do not asynchronously DMA ordinary Pico RAM.

The command-ring window is `0x70001000–0x700017FF` (2 KB); the inactive-palette upload window is `0x70002000–0x700025FF` (768 RGB888 bytes). CPU accesses pass through the reviewed domain bridge, with explicit acknowledgement; these windows are not directly visible as asynchronous RAM.

A command is exactly 32 bytes: opcode `u8`, flags `u8`, colour index `u8`, buffer ID `u8`; x/y/w/h `u16` each; source byte address `u32`; source stride `u16`; reserved `u16`; source bytes `u32`; command sequence `u32`; reserved `u32`. Initial opcodes: 1 FILL_RECT, 2 BLIT_INDEXED, 3 EXPAND_MONO. Zero-area rectangles complete without accessing memory. Positive extents clip to canvas bounds; source extents are validated before clipping and all arithmetic uses widened intermediates. Flag bits 1:0 select mask policy: 0 retain, 1 set, 2 clear, 3 invalid. Remaining bits are reserved zero in v1. EXPAND_MONO modifies only source bits equal to 1 (bit 0 is the leftmost pixel); zero bits retain destination pixel/mask. Firmware fills a text background before glyph expansion when opacity is required. Unsupported combinations are rejected. A palette load uses a bounded block-RAM transfer window and cannot edit the front palette.

SRAM staging sources are restricted to `0x2E000–0x3FFFF`; command source addresses are **SRAM byte offsets**, not CPU pointers. Indexed row stride must cover width, and expanded monochrome stride must cover `ceil(width/8)`. Blits cannot alias a front pixel/mask allocation. Firmware splits assets bigger than staging into bounded tiles. Presentation waits for all commands belonging to its generation and commits only in vertical blank; newer submissions do not make an incomplete generation visible.

### Logical keyboard representation

Each row is five pressed bits in the order below (bit 0 first). The adapter converts to the existing electrical/active-low format rather than expose that format to profiles. Row 0: CAPS SHIFT, Z, X, C, V. Row 1: A, S, D, F, G. Row 2: Q, W, E, R, T. Row 3: 1, 2, 3, 4, 5. Row 4: 0, 9, 8, 7, 6. Row 5: P, O, I, U, Y. Row 6: ENTER, L, K, J, H. Row 7: SPACE, SYMBOL SHIFT, M, N, B. Key IDs are `row*5+bit`, 0–39; joystick actions occupy a separate enum and cannot masquerade as matrix indices.

Validate mappings against upstream `main.c` and guest port-read behavior, including simultaneous shifts. A layer transition releases contributions from the previous layer before acquiring new ones. Persist action names and logical key IDs rather than rendered label positions, so larger-text/layout changes cannot alter a preset.
