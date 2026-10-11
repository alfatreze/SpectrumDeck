# Review status

The engineering decision and implementable contracts are now in [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md), with the manual-derived design review in [design/UI_SPEC.md](design/UI_SPEC.md). This earlier plan is retained as the feature/research inventory; the technical specification takes precedence where choices were provisional.

# SpectrumDeck — Analogue Pocket fork plan

Research date: 10 October 2026. This is a product and engineering plan, not a completed fork or a hardware feasibility certification.

## 1. Product outcome and scope

SpectrumDeck is a companion subsystem around the Spectrum machine implementation. When its packaged core starts, the companion displays a graphical library while the Spectrum machine remains held in reset. The player chooses a game, presses Play, and the companion applies the correct machine settings, control profile, and launch procedure before releasing the machine. The player does not type `LOAD ""` or use a physical keyboard for supported, curated titles. Covers, instructions, favorites, collections, and controls work offline.

Two cooperating products deliver this:

- **Pocket FPGA package:** an independent SpectrumDeck supervisor handles browsing, launch orchestration, controller mapping, virtual actions and preferences; a separately maintained Spectrum machine block executes games. Both initially reside in one bitstream.
- **Desktop library manager:** indexes SD files, identifies releases, gathers metadata/artwork, edits launch recipes and presets, and publishes a compact library. Delivered first as a Pocket Sync/pupdate plugin plus a reusable library compiler.

The core cannot replace Analogue OS. Promise graphical startup **after selecting the core**, and separately test which existing Pocket startup/resume settings reduce the preceding OS steps. Do not promise power-on directly into this core without a verified firmware capability.

Advanced mode is a first-class alternative to library launching. Players can deliberately boot the actual Spectrum ROM environment, use BASIC or the native 128K loader/menu, mount media manually, and configure supported hardware. The graphical library remains the default, with an optional remembered startup preference for Advanced mode.

“Full library” means all supported Spectrum files in configured SD asset locations after an indexing pass. Unknown titles remain visible by filename. Multiple releases are grouped without discarding files. Games inside a DivMMC VHD require a later desktop image-inspection adapter; they are not ordinary loose SD files. Unsupported formats remain visible in the desktop report with an explanation.

## 2. Evidence from the actual repository

Inspected [dave18/OpenFPGA_ZX-Spectrum](https://github.com/dave18/OpenFPGA_ZX-Spectrum) at commit `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b`. The working project folder was empty; upstream was inspected in a temporary clone.

| Area | Observed implementation | Implication |
|---|---|---|
| UI controller | PicoRV32 soft CPU; C firmware in `src/firmware/main.c` | Reuse proven low-level services where useful; move product UI ownership into a distinct companion subsystem rather than expand the legacy menu into the architecture. |
| UI memory | `system.ld` allocates 16 KB ROM and 16 KB RAM; matching FPGA memories | Large JSON parsers, image decoders, and full-library RAM loading are unsuitable without redesign. |
| Overlay | `core_top.sv`: 256×128, one bit per pixel, 4 KB OSD | Color covers require a new rendering path. |
| Video modes | `video.json`: 320×240 and 256×192 | Start with the existing timings and scaler; physical LCD resolution is not a free framebuffer. |
| Media | `data.json`: TAP/TZX/CSW, Z80/SNA, TRD/IMG/DSK/MGT, VHD | These are declared formats, not proof that every variant works. Test a format/machine matrix. |
| Controls | Firmware initializes QAOP and extra keys; existing virtual keyboard and joystick mapping | Preserve working matrix injection and improve authoring/persistence. |
| Per-file configuration | CFG slot exists; filename derivation and a commented configuration-write block appear in firmware | This is groundwork, not completed per-game persistence. |
| State support | Save states remain on the README TODO list; `core.json` sets `sleep_supported: false` | Snapshot loading does not imply capturing a complete running machine. |
| Dock | Core metadata declares Dock support; README lists Dock mode as an aspiration | Metadata alone is insufficient evidence of a polished Dock experience. |
| Build | RISC-V Clang/LLD firmware; Quartus FPGA project | Establish reproducible toolchains and hardware baselines first. |

The follow-up [core investigation](research/CORE_INVESTIGATION.md) records the source seams and an isolated Quartus 25.1 baseline build. The rebuilt firmware uses 14,035 of 16,384 code bytes; static RAM uses 6,924 bytes before stack/transient needs. CRAM1 and SRAM are tied inactive in the current core, while CRAM0 serves General Sound. These unused interfaces make dedicated companion memory worth testing before introducing UI traffic into Spectrum SDRAM. An indexed 320×240 double framebuffer needs 153,600 bytes, nominally within the documented 256 KB SRAM; bandwidth and controller correctness still need hardware validation.

The baseline fits at **16,288 / 18,480 ALMs needed (88%)**, leaving 2,192 in that Quartus metric before companion additions. Actual placement occupies 17,147 ALMs (93%) and touches 96% of LABs, so treat the design as tightly occupied. It uses 160 / 308 RAM blocks (52%) and 14 / 66 DSP blocks (21%). Spare resource counts are not timing guarantees. Synthesis maps the firmware ROM to 2,210 logic ALUTs rather than embedded memory, giving a concrete optimization candidate. Quartus also confirms that `ce_7mp`, the companion CPU/loader clock, lacks an associated clock constraint. Measure an improved ROM implementation and audit clock constraints before adding hardware; these findings increase the capacity risk of importing a large runtime. Full build results and qualifications belong in the investigation report.

The generated baseline bitstream **does not meet all reported timing requirements**: `pix_clk` has −0.250 ns setup slack at the slow 0°C corner. Quartus also substitutes zeros for an absent upstream `keyboard.mif`. Resolve these baseline build/constraint issues before adding the companion, then measure both alternatives with the same reviewed constraints. These results come from Quartus 25.1 and do not establish an identical failure in upstream 18.1-built releases.

The upstream README already documents key remapping, virtual keyboard shortcuts, and an auto-typing fix for `LOAD ""`. Its existing pause shortcut carries a game-crash warning. [Upstream README](https://github.com/dave18/OpenFPGA_ZX-Spectrum/blob/main/README.md).

## 3. Feasibility boundaries and architectural decisions

### Architecture correction: companion hardware, instantiated in FPGA

The desired separation is structural: a virtual companion board owns the user experience and supervises the Spectrum computer. The Spectrum Z80 does not execute the library software, and the library does not depend on BASIC, a patched ROM, or the Spectrum having already booted. The supervisor and Spectrum machine share a packaged openFPGA bitstream because that is the practical deployment boundary on Pocket, while remaining distinct hardware/firmware modules.

Pocket's developer FPGA is available for the combined design; the smaller System FPGA is reserved for Analogue OS. It is not an available second device on which to place the companion. [Analogue architecture overview](https://www.analogue.co/developer/docs/openfpga/overview).

Recommended conceptual blocks:

```text
                        Pocket / APF
                  file services + controller
                              |
                 SpectrumDeck supervisor
              soft CPU + UI memory + renderer
                    |                  |
          machine-control adapter      UI pixels
                    |                  |
            Spectrum machine ------ video compositor ---- Pocket scaler
            Z80 / ULA / sound             |
                    |                audio routing
              game memory

       Shared/exclusive memory regions managed by explicit arbitration
```

On APF Reset Exit the package starts its supervisor, not automatically its Spectrum Z80. A separate machine reset/run control keeps guest execution stopped until a launch or native boot request. APF heartbeat, file commands, controller polling, video scanout and supervisor execution continue normally while the Spectrum is held. The APF core is therefore running while the guest machine is not. This separation must be implemented explicitly; keeping the entire package in APF reset would also prevent the UI from working. [APF boot lifecycle](https://www.analogue.co/developer/docs/openfpga/core-boot-process).

### Alternatives and recommendation

| Architecture | How it works | Fit and tradeoff |
|---|---|---|
| **A. FPGA companion supervisor — recommended** | Independent controller/renderer surrounds the Spectrum engine; controls startup, media, input and video composition | Matches the requested companion concept, keeps hardware Spectrum execution, and supports startup UI plus overlays. Requires wrapper hooks and synthesis/resource validation. |
| **B. Lightweight hardware overlay/controller** | Small soft CPU or state machine renders tiles/sprites and controls an adapter around the existing engine | A resource-conscious implementation of A; likely the best first spike. Less UI flexibility than a large OS, but separation is preserved. |
| **C. openfpgaOS-derived supervisor** | Reuse selected RISC-V/framebuffer/UI infrastructure alongside the Spectrum engine | Worth a comparison spike. Existing software infrastructure may help, but two hardware designs cannot simply be loaded simultaneously: they must be integrated into one design with resource and bus planning. |
| **D. Separate launcher core with handoff** | Launcher renders library, persists selection, then switches to the Spectrum bitstream | Strong deployment separation, but no documented arbitrary cross-core launch target command was found. Automatic handoff is an unresolved dependency; manual OS selection is a possible reduced-convenience fallback. An unloaded launcher cannot provide live overlays. |
| **E. Physical companion cartridge/link device** | External MCU/SBC stores catalog, downloads files and sends control/data commands to an adapted FPGA wrapper | Useful if connectivity or extra physical controls are desired. Requires custom electronics/protocol and a cooperating core. It cannot automatically control an unchanged core or draw on the Pocket LCD through an assumed API. |
| **F. Software Spectrum emulator under a Pocket runtime** | Library and software emulator run as applications on a soft CPU/runtime | Another route to integrated UI and software-level state tooling, but replaces the original hardware engine and requires performance/compatibility measurements. A deliberate alternative, not the recommended fork architecture. |
| **G. Z80 launcher ROM / DivMMC menu** | Spectrum executes a replacement launcher or disk menu | Potentially small and authentic, but runs on the Spectrum itself and does not meet the requested independence. Keep only as an optional Advanced-mode destination. |

The [openfpgaOS SDK](https://github.com/openfpgaOS/openfpgaSDK) documents a RISC-V runtime, framebuffer and C/C++ development tools. Its existence supports investigating C and F, not assuming available spare FPGA capacity or automatic integration with this repository. Prefer borrowing small compatible components over adopting the full runtime without a resource report.

The external route can use documented cartridge/link interfaces, but the device does not inherit APF SD access or the internal video path. Any SD file access must be mediated by the companion wrapper, or use the peripheral's own storage. Its protocol should request catalog/media operations and receive acknowledgments; local game/UI operation should remain usable when it is disconnected. An external HDMI overlay could affect Dock output with suitable hardware, but would not solve the handheld display experience. [Pocket external hardware interfaces](https://www.analogue.co/developer/docs/openfpga/external-hardware).

Do not assume partial FPGA reconfiguration, access to the System FPGA, an independently loadable second core, or an arbitrary bitstream-switch command. These require demonstrated platform support before becoming dependencies.

### Startup takeover versus live overlay

There are two independent choices: the companion implementation (small supervisor or runtime-derived supervisor), and when it owns the display (startup/library takeover or gameplay overlay). Neither display mode requires library software to execute on the Spectrum Z80.

| Dimension | Startup/library takeover | Live overlay above the running Spectrum |
|---|---|---|
| Guest lifecycle | Hold guest reset until Play or Advanced boot | Guest continues running, or enters a separately verified pause |
| Main benefit | Predictable library-first launch without BASIC/loader interaction | Controls help, virtual actions and quick settings during play |
| Display | UI replaces guest pixels; stable scanout still required | Compose UI with game pixels, preserving synchronization and game visibility |
| Input | UI owns controls; transfer and release keys on launch | Suppress game controls consistently while navigating; release keys on open/close |
| Memory traffic | Guest is inactive, simplifying initial arbitration | Guarantee guest access even while rendering/streaming UI data |
| Pause risk | No pause needed for initial browsing | Stopping only the CPU may disturb peripherals; live overlay avoids that freeze but the game keeps progressing |
| Return to library | Reset/end the game, with a clear progress-loss warning | Preserving the session while browsing needs verified pause/state handling |
| Validation burden | Startup, missing prerequisites, launch and native boot | Adds long gameplay sessions, held inputs, peripherals, audio and repeated overlay transitions |
| Recommended sequencing | Required first milestone | Add a minimal help/action overlay next; advertise safe pause only after validation |

These modes are complementary. Build startup takeover first and retain Advanced native boot, then reuse the renderer for a live action tray/quick menu. Do not make safe suspend or save-state support a prerequisite for the initial library.

### Companion implementation comparison

Both approaches mean a companion alongside the existing hardware Spectrum engine in one bitstream. The openfpgaOS option here is not the separate software-emulator alternative. Both require the same guest isolation and media/control hooks. Architectural separation is available in either approach; the difference is how much general-purpose infrastructure the companion brings.

**Approach 1 — purpose-built companion.** Use a small soft CPU, compact firmware, independent UI renderer, and explicit machine adapter. Evaluate reuse of the existing PicoRV32 and low-level media services, but put supervisor ownership above the Spectrum lifecycle. A purpose-built design need not be an HDL-only menu: it can have modular C code, a framebuffer or tile renderer, streamed artwork and rich controls within a measured budget.

**Approach 2 — openfpgaOS-derived companion.** Integrate a chosen subset or stripped runtime with the hardware Spectrum block, then develop the shell as a runtime application. The existing runtime is a platform to adapt, not a companion already wired to this Spectrum engine. The [SDK](https://github.com/openfpgaOS/openfpgaSDK) documents graphics/software infrastructure, but also describes Pocket GPU features split across bitstream variants because they cannot all fit together. The [core project](https://github.com/openfpgaOS/openfpgaCore) currently specifies a different Quartus generation from the Spectrum project's documented setup. These are concrete reasons to gate adoption on integration measurements.

| Dimension | Purpose-built companion | openfpgaOS-derived companion |
|---|---|---|
| Core user outcome | Covers, direct launch, presets, actions and Advanced boot are achievable | Same outcome; richer software infrastructure may simplify implementation |
| Rich UI ceiling | Depends on chosen renderer/firmware budget; desktop precompilation reduces demand | Potentially easier rich text, flexible screens and software libraries, subject to retained components and budget |
| FPGA footprint | Expected to be smaller when scoped tightly; must measure | Expected to be larger for a broad runtime; stripping unused CPU/GPU/audio features may be essential |
| Gameplay timing | Smaller, explicit traffic surface makes arbitration easier to reason about | More request sources, caching and graphics traffic complicate integration; still controllable with proper arbitration |
| UI development | Build the necessary widgets/rendering services; more initial bespoke work | Reuse can accelerate UI iteration after the runtime and hardware engine coexist |
| Initial integration | Extract lifecycle and build small renderer/adapter | Reconcile top levels, reset, clocks, APF, memory controllers, address maps and build tools before reuse pays off |
| Library scale | Stream index/visible covers; little soft-CPU RAM required | More software working memory can help filtering and details; not a guarantee of faster SD access |
| SD discovery | Indexed paths through APF | Runtime file abstractions do not establish arbitrary Pocket SD directory enumeration; verify Pocket-specific behavior |
| Pause/save states | Must implement guest capture/quiescence | Same requirement: a runtime cannot automatically serialize hardware Z80/ULA/peripheral state |
| Missing-ROM recovery | Supervisor boots independently if slots/lifecycle are revised | Same; runtime bootstrap must remain independent of guest prerequisites |
| Software updates | Can separate UI firmware/assets from engine if designed for external loading | Runtime app updates may offer a useful separation; integrated hardware/runtime compatibility still needs versioning |
| Spectrum upstream merges | Narrow adapter can limit conflict surface | Adapter can still be narrow, but outer platform changes and toolchain migration add maintenance |
| Other machines later | Reuse shell/protocol by writing another adapter; each combined core may need its own build | General runtime may make shared UI applications easier; every hardware machine still needs fit/timing/adapter work |
| Debugging | Fewer layers, but diagnostics/test harnesses must be built | Existing tools may help software work; failures can span runtime, caches, drivers, bridge and guest |
| Battery/startup | Lower activity/shorter bootstrap is a plausible advantage, not measured | Larger runtime can be idle/throttled; power and startup must be measured rather than inferred from CPU clock |
| Long-term ownership | Own a focused subsystem and its tests | Own integration plus compatibility with upstream runtime evolution |

#### Risks and challenges

For the purpose-built route, the main risk is rebuilding too much infrastructure. Adding image decoders, elaborate text layout, plugin execution and complex asynchronous storage can turn a small supervisor into an inadequately tested operating system. Keep network access, matching, artwork conversion and pack validation in the desktop manager. Use a bounded binary index and a simple renderer. Invest early in firmware loading, diagnostics and recovery so every UI tweak does not require a full FPGA synthesis cycle.

For the runtime route, the main risk is assuming an attractive standalone UI demo proves coexistence. It does not. There must be one authoritative APF interface and one owner/controller per physical memory bus. Integrating independently working designs can create address collisions, incompatible resets, shared-bus contention or timing failures. A runtime that fits alone may leave inadequate logic, block RAM or routing capacity for the Spectrum. Fitter success alone is insufficient: demonstrate timing margin and correct worst-case gameplay while the companion is active.

In both designs, snapshot loaders, tape/disk streaming and memory initialization are the hardest adapter boundaries. The guest may need controlled execution during tape loading even though it was held during library browsing. Preserve exact machine settings and original-speed fallback. Keep power-loss recovery and user preferences outside guest reset scope. Runtime isolation alone does not guarantee protection against bad DMA or HDL address decoding.

#### Capability boundaries shared by both

Neither route automatically provides network hardware, touchscreen interaction, native Analogue OS replacement, arbitrary simultaneous core loading, or complete save/resume. Both can draw an overlay and intercept controller input with an appropriate compositor/router. Both can boot the original Spectrum environment on request. Both can use Pocket Sync packs and the same desktop plugin. Download/search capability on the desktop is independent of this hardware choice.

A larger runtime is valuable primarily for software development convenience and UI breadth. It does not by itself improve Spectrum compatibility or instant-loading behavior. A small supervisor can deliver the requested Steam Deck-like convenience if the companion/guest contract and curated data are well designed.

#### Tradeoffs and decision gates

Start with the purpose-built supervisor as the baseline and run a bounded runtime feasibility spike before final commitment. Use the same catalog, cover assets, game fixture and adapter contract so results compare architectural choices rather than different products.

Measure:

1. Logic/register/block-RAM/DSP use and timing slack after place-and-route, including both supervisor and Spectrum.
2. Memory map, reserved regions, refresh/scanout requirements and worst-case guest service latency.
3. Cold core-start-to-library time, cover/navigation latency and input-to-overlay latency.
4. Guest execution traces or equivalent timing checks during active overlay rendering and media I/O.
5. UI survival through guest reset/failed launch, corrupt catalog recovery and persistence interruption.
6. Change-to-test cycle: a screen change, a profile change and a hardware adapter change.
7. Measured active/idle power if suitable equipment exists; otherwise record this as unknown.
8. Dependency/toolchain changes and ability to preserve an upstream Spectrum engine update.

Select the purpose-built route if it reaches the desired library/controls UX with resource margin and substantially simpler integration. Select the stripped runtime route if it demonstrably coexists, preserves guest timing, and the saved UI/tooling effort outweighs platform maintenance. Reject a design that requires reducing Spectrum machine compatibility just to accommodate unnecessary UI/GPU services unless the product scope explicitly changes.

A practical middle option is a small custom supervisor using selected proven graphics/file/input utilities, with a host-buildable UI abstraction. It captures useful reuse without inheriting the entire hardware runtime. Any reused utility's memory assumptions and license must be checked. Keep a backend-neutral shell model, catalog format and adapter protocol so choosing one prototype does not lock the product into it permanently.

Reviewed decision (10 October 2026): select the small companion based on the existing supervisor. The recovered baseline shows 93% actual ALM placement and a setup timing violation, making resource recovery and timing closure prerequisites. A combined companion fit and hardware validation remain necessary. The detailed implementation contract and revised gates are in [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md); a larger runtime remains a measured fallback, not a parallel requirement. Replace provisional effort estimates after those gates.

### Companion-to-machine contract (implementation boundary)

Use a narrow, versioned adapter rather than let the UI manipulate undocumented machine internals:

- Lifecycle: capabilities, reset/boot, run state, model/configuration and error status.
- Media: mount/eject/readiness, transport status and supported load/restore operations.
- Input: joystick state and keyboard matrix injection, including deterministic release of all inputs.
- Display/audio: guest pixels and timing, compositor mode, sound mute/routing and notifications.
- Memory/loading: bounded access for ROM/media/snapshot transfer with acknowledged ownership; exact restore operations may need hooks inside the existing machine.
- Optional later capabilities: coherent pause and state capture/restore, advertised only when implemented.

This cannot be completely zero-touch around the current repository: reset separation, loading paths and input/video exports must be exposed. Keep those changes in an adapter and small upstreamable hooks, while keeping library screens, pack formats and product policies out of Spectrum CPU/ULA logic. The current PicoRV32 can remain a private media-service processor if useful; avoid adding a redundant second processor until the resource spike establishes a need. Logical module separation does not require duplicated CPUs.

Controller input has a single owner. The companion receives physical events first, consumes UI controls when appropriate, and forwards mapped input to the guest. Media I/O is serialized or arbitrated; the UI must not steal memory cycles from time-critical Spectrum operation. Separate address regions and clock domains, with tested synchronization, keep UI work from changing guest timing.

### Display and lifecycle modes

| Mode | Spectrum execution | Display/input behavior |
|---|---|---|
| Library | Held in machine reset; no ROM instructions executed | Companion owns screen/input and independent UI pixels; first implementation reuses a fixed, validated ULA timing service while guest execution is held. |
| Preparing launch | Held/reset or bounded loader-controlled execution according to format | Companion displays loading phase while adapter prepares model/media/state. |
| Gameplay | Normal machine execution | Guest image displayed; companion applies control mapping and remains available. |
| Live overlay | Machine continues normally | Compositor draws UI/help over guest video; selected UI input is withheld from guest. |
| Paused overlay | Only after complete, coherent pause is implemented | Freeze the required guest clock enables/state domains while video scanout, refresh and supervisor remain active. |
| Advanced/native boot | Explicitly reset and release selected machine into original ROM | Guest owns base image; companion still supplies keyboard/menu/configuration. |

“Overlay” and “pause” are separate capabilities. Do not gate only the Z80 clock and claim a stable paused machine: ULA timing, sound, tape, disk and interrupt state must be handled consistently. Likewise, a suspended guest image may need a framebuffer or scanout path that continues while guest logic is frozen. Use clock enables and acknowledged quiescence rather than casually switching/gating physical clocks.

Library boot must be possible even with missing Spectrum ROMs: load them on launch/native boot, or make prerequisites optional to APF startup and validate inside the companion. The existing required ROM slot currently prevents that and must change. A failed game launch returns to a functioning companion library without resetting the supervisor. Hardware proof must show no guest instruction execution before launch, UI survival across guest resets, and no timing regression during live overlays.

### Boot and library access

APF documents named-file opening and offset-based slot reads/writes, restricted to supported platform Assets/Saves directories. Its documented target-command list does not expose directory enumeration. Therefore the initial architecture uses a desktop-generated index containing paths. This is an inference from the current documented API, to be rechecked during the first prototype. [APF host/target commands](https://www.analogue.co/developer/docs/openfpga/host-target-commands).

Add an optional fixed-name library slot so normal startup avoids a game-file chooser. A missing index must lead to a useful empty screen, not a dead core. Retain native file selection as an advanced fallback. New loose files become available after “Rebuild library”; do not imply live automatic discovery on the Pocket.

### Renderer and memory

Prototype a palette-based color UI at 320×240 using existing video timing. An 8-bit framebuffer is 76,800 bytes; two buffers require 153,600 bytes, before artwork cache or firmware memory. Those are sizing calculations, not evidence that current memory arbitration can sustain the traffic.

Evaluate external RAM access, DMA/burst transfers, tile rendering, palette RAM, and a video multiplexer. Prefer a small cached/tiled renderer if it fits more reliably than a complete framebuffer. Convert covers on the desktop into fixed-size palette assets; do not decode JPEG/PNG on the present tiny soft CPU. Stream visible entries and cache neighboring covers. Measure synthesis resources, timing closure, bandwidth, and input latency before committing to resolution or animation.

The library is rendered by the companion subsystem with its own pixel source; it does not draw through Spectrum screen memory. During gameplay its compositor combines that UI source with guest video for quick actions/help. UI crop and scaler selection must remain correct when the game uses borderless mode, and source transitions must preserve valid timing.

### Controls and connectivity

Pocket has no touchscreen, so added on-screen buttons must be operated by the D-pad, buttons, a shortcut, or an action layer. They cannot add more simultaneously reachable physical controls. Search/download requests run on the desktop connection; the plan does not depend on native Pocket Wi-Fi.

### Launch speed and reliability

Separate **no typing** from **instant loading**. Snapshot files can start directly through the existing loader. Tapes can be mounted and auto-started without typing but may still take time. Fast loading and prepared launch snapshots are later optimizations, subject to loader and machine compatibility.

## 4. Functional model and information architecture

Actors: player, library curator (usually the same person on a computer), preset contributor, and core maintainer.

Shared objects:

| Object | Identity and rule |
|---|---|
| Game | Local stable ID, optional ZXDB ID, title and metadata; one game may have multiple releases. |
| Release | Hash of exact imported file, edition/language/machine, media path and format. Renaming does not change identity. |
| Media set | Ordered parts/disks with explicit relationships; never inferred solely from adjacent filenames. |
| Launch recipe | Machine, ROM requirements, media sequence, loading method and bounded startup actions. |
| Control preset | Versioned buttons, key chords, joystick mode, action layers and labels, tied to compatible releases. |
| User override | Player-owned preference/profile; survives curated pack updates. |
| Compatibility record | Tested core version, release hash, date, launch result and limitations. |
| Library generation | Versioned index, asset hashes, compiler version and publication status. |

Pocket navigation: Home → Library/Recent/Favorites/Collections → Game → Play/Details/Controls/Versions. Home → Advanced → Boot Spectrum/Media/Machine/Inputs/Audio & Video. Gameplay → Quick menu → Resume/Actions/Controls/Tape/Library/Advanced. Settings holds appearance, startup preference and default input behavior.

Desktop navigation: Connected library → Import/Identify/Artwork/Controls/Launch recipes → Build/Validate/Publish. Online discovery is a separate search/import flow. Editing metadata must not silently change which release launches.

## 5. Feature list and priorities

P0 is needed for the first useful release. P1 follows after the basic experience is reliable. P2 requires further research or substantial hardware work.

| Feature | Priority | Behavior and acceptance condition |
|---|---|---|
| Graphical core startup | P0 | Library appears without showing the Spectrum BASIC/128K menu. Missing prerequisites have recovery screens. |
| Advanced mode / native Spectrum boot | P0 | Boot BASIC or the native loader/menu for the selected supported model; manual media access, virtual keyboard and return to library remain available. |
| Advanced configuration profiles | P1 | Save named machine/media/input configurations; choose Library or Advanced as the startup destination and explicitly choose settings scope. |
| Library with covers | P0 | Cover + title, list fallback, cached navigation, placeholder art, deterministic alphabetical ordering. |
| Complete indexed library | P0 | Supported loose files appear even when unmatched to metadata; subfolders and duplicate filenames are handled. |
| One-action Play | P0 | Applies recipe/profile and loads media; no physical keyboard for validated titles. |
| Per-title/release profiles | P0 | Save locally, select preset, duplicate/edit, restore preset, detect conflicts. |
| Virtual action menu | P0 | Add labeled actions such as Start, Inventory, Pause or numbered menu choices; assign actual keys/chords. |
| Pocket Sync plugin | P0 | Import existing files, build index/covers/profiles, publish and verify installed generation. |
| Details and controls help | P0 | Optional publisher/year/model and concise instructions; missing fields never prevent play. |
| Favorites and recent | P0 | Persist locally; returning to the library restores scroll position and selection. |
| Safe library return | P0 | Explicitly warn when leaving loses progress; no claim of saved state. |
| Search/filter/collections | P1 | A–Z jump first; optional controller keyboard, genre/year/model/control-readiness filters. |
| Advanced action layers | P1 | Momentary and toggle layers; multi-key chords; toggle hold with visible indicator; optional bounded autofire. |
| Community presets | P1 | Versioned packs with author, exact release compatibility, preview, install and rollback. |
| Desktop online search/import | P1 | Provider adapters, edition selection, source link, rights/availability handling and validated downloads. |
| Disk and multipart recipes | P1 | Select/swap part without typing; retain safe authentic loading fallback. |
| Playtime and activity | P1 | Count active play rather than library/menu time; allow reset and opt out. |
| Artwork/manual manager | P1 | User covers, inlays/screenshots, offline instructions; full PDFs remain desktop assets initially. |
| Compatibility labels | P1 | “Ready”, “Needs setup”, “Untested”, “Unsupported”, with explanations and evidence. |
| Dock polish | P1 | Navigate/launch/actions on tested external controllers; no assumption that all analog axes are exposed. |
| Save states and resume | P2 | Full capture/restore design and test gate before enabling Pocket Memories/sleep. |
| Rewind | P2 | Requires reliable state capture, bandwidth and buffer budget; evaluate only after states. |
| Fast tape loading | P2 | Compatible loader acceleration with normal-speed fallback; test custom/protected/multiload tapes. |
| Prepared launch snapshots | P2 | Optional locally generated caches, keyed by ROM/core/media/recipe versions; invalidate on change. |
| POK cheats | P2 | Release-specific addresses, explicit enable/disable, and model/bank validation. |

## 6. Launch orchestration

Implement one bounded supervisor state machine through the machine adapter: validate → hold/reset guest → apply model → open media → apply profile → load/restore → run startup actions → gameplay. The supervisor itself remains active across guest resets. Snapshot model overrides and recipe settings need an explicit precedence rule; never allow conflicting machine selections to silently corrupt loading.

| Launch type | Initial strategy | Recovery |
|---|---|---|
| Z80/SNA | Load existing snapshot format, apply tested model/profile, release machine | Reject malformed/unsupported variant and retain library selection. |
| TAP | Reset to recipe model, mount, inject model-appropriate loader command, start tape | Retry at normal speed; expose tape controls and manual keyboard. |
| TZX/CSW | Same workflow through existing playback path | Unsupported blocks/custom loaders remain unverified; no blanket instant-load promise. |
| Disk | Select appropriate interface/model, mount, use verified boot recipe | Advanced mount/boot controls; retain legacy mode. |
| VHD/DivMMC | Advanced support first; later enumerate contents in desktop adapter | Preserve user image, avoid unexplained writes and auto-extraction. |

Recipes must have bounded waits, cancellation, released keys on exit, and a startup-action preview. Use machine/tape conditions when observable; fixed delays alone are fragile. Starting a title and choosing a keyboard/joystick option can be automated per release, but universal game-menu recognition is outside the MVP.

Loading failure must not overwrite a player's existing preferences. When switching titles, clear all keyboard holds, joystick state, pending macros and model-specific peripherals before loading the next recipe.

## 7. Input and on-screen action design

Use the existing keyboard matrix and joystick paths as the backend. Preset precedence: explicit user release override → user title override → selected curated release preset → system default. Show the active source and preserve it across restarts.

Bindings store physical control, activation type, Spectrum key/chord or joystick action, human label, layer and optional timing. P0 supports direct mappings, simultaneous key chords and on-screen single actions. Add timing sequences/action layers only with deterministic press/release tests.

The profile editor offers: choose control → choose key/action → test input visualization → save. Preview conflicts, reserve UI shortcuts, and provide an always-reachable menu escape. Share a preset without including game files or personal usage data.

Suggested interaction, subject to hardware conflict testing:

- Library: D-pad moves focus; A opens/plays; B goes back; X favorites; Y details; L/R changes library section; Start settings.
- Gameplay: Start opens SpectrumDeck quick menu, preserving the upstream menu expectation; Select opens the virtual action tray; full keyboard remains reachable from the tray/menu.
- A held modifier may expose a secondary layer later; always provide a single-button/menu alternative for users who cannot perform chords.

If a game needs Start/Select as mapped keys, provide an alternate reserved menu shortcut with a recoverable configuration rule. Never intercept the Analogue system button. Define button-down ownership, release-before-game-resume, repeat timing, and macro cancellation so opening UI cannot leave a movement key stuck.

Virtual buttons are customizable items with label, assignment and ordering. A tray with six large choices is preferable to many tiny controls over the playfield. Selecting an item injects its action and closes or stays open according to a setting. Gameplay may continue unless the core implements a safe pause; state this clearly. Text adventures remain usable with the controller keyboard, but cannot honestly be called keyboard-free gameplay.

## 8. Advanced mode and Steam Deck adaptations

### Advanced mode: explore the Spectrum itself

Advanced mode is a companion command that explicitly boots the guest computer. “Boot Spectrum” resets only the Spectrum machine into the original ROM environment for the selected model with launch automation disabled; the supervisor remains available. For 48K this is the BASIC startup screen; for applicable 128K-family models it is their native startup menu/loader. This is execution of the supplied ROM, not a graphical imitation of that menu.

Offer these controller-operable pages:

| Page | Options and behavior | Delivery |
|---|---|---|
| Boot Spectrum | Choose a supported model, then boot its ROM environment; optionally start with no mounted media or explicitly retained media | P0 |
| Media | Manually choose tape/snapshot/disk/VHD using the existing file chooser; mount/eject supported media; toggle automatic loader typing | P0 |
| Tape deck | Play, pause, previous/next supported block, tape sound, current media name and transport status | P0, constrained by actual transport capabilities |
| Machine | Expose validated existing model/memory/timing/interface choices; group related settings into coherent machine presets | P0 basic selection; P1 detailed controls |
| Inputs | Full virtual keyboard, shift holds, joystick type and custom mappings; optional Dock keyboard where verified | P0 |
| Audio & video | Border/crop choices and supported sound configuration; native Pocket display-mode settings stay in Analogue OS where required | P0 existing options; P1 scoped profiles |
| Expansion hardware | DivMMC/ESXDOS, disk interface, supported sound expansions and other implemented options, with prerequisite status | P1 |
| Reset and tools | Warm/cold reset according to implemented semantics, NMI with a compatible interface, bounded paste/type sequence, input viewer and diagnostics | P0 reset/NMI where supported; P1 other tools |
| Named setups | Save configurations such as “48K BASIC”, “128K tape”, or “DivMMC workspace”; export/import configuration without ROMs or games | P1 |

Treat inherited options as candidates until verified in active firmware/HDL and on hardware; commented menu definitions do not establish functioning features. Do not imply Spectrum Next support, general internet access, or every MiSTer peripheral merely because Advanced mode exists.

Advanced flow: Library → Advanced → choose setup → review required ROM/media and settings → Boot Spectrum → native screen. Select opens controller keyboard/actions; Start opens the SpectrumDeck quick menu. “Return to library” restores the same library selection. Entering the Advanced settings page alone must not reset a running game; “Boot Spectrum”, model changes requiring reset, and return from a live session explain any loss of progress before execution.

Every configurable option shows its scope: “This session”, “This game/release”, or “Advanced default”. Advanced defaults must not silently override curated game launch recipes. Store named setups separately from game profiles; preserve both on pack updates. Opening configuration shows the effective machine state, including model changes made by snapshot loading. Clear held keys and pending startup actions when switching modes.

Startup preference: Library (default) or Advanced setup. A documented controller gesture during core startup temporarily opens the library/recovery screen if a saved Advanced setup is unusable. Changing startup destination does not enable sleep or save-state support. Unsupported settings show a reason; missing expansion ROMs offer a usable base-machine boot.

Acceptance: boot a validated 48K BASIC environment and a validated 128K menu, load a tape manually through the controller keyboard, change a supported setting with explicit scope, return to the library, and verify the next curated game still receives its own recipe/profile. Test the remembered Advanced startup destination and its recovery gesture.

### Adaptation priorities

Steam Deck demonstrates a controller-first library, favorites/collections, compatibility guidance, per-game input configuration and fast suspend/resume. The project should adopt the convenience patterns at Pocket scale. [Steam Deck software](https://www.steamdeck.com/en/software), [Steam Deck hardware/features](https://www.steamdeck.com/en/oled).

| Idea | SpectrumDeck adaptation | Stage |
|---|---|---|
| Console-like library | Fast startup, recent games, cover browsing, immediate Play | P0 |
| Per-game Steam Input | Profiles, action labels/layers, locally chosen community mappings | P0/P1 |
| Quick access | Controls help, tape actions, model/video preferences | P0/P1 |
| Deck Verified | Release-specific readiness labels with reproducible tests; avoid borrowing Valve's certification branding | P1 |
| Collections/favorites | Player tags, genre collections, homebrew and controller-ready shelves | P0/P1 |
| Suspend/resume | Native Pocket integration only after complete state serialization | P2 |
| Cloud saves | Optional desktop backup/export and conflict handling after states work; no account required | P2 |
| Screenshots | Prefer existing Pocket capture workflow; associate imports with titles on desktop where identifiable | P1 |
| Store/discovery | Desktop search with source links and supported import formats | P1 |
| Performance settings | Per-title border, model, audio and tested turbo options; omit fictitious GPU/TDP controls | P1 |

Remote streaming, social chat, a native online store and achievement tracking are low-value or unsupported distractions for this scope. Keep the Pocket experience offline and immediate.

## 9. Pocket Sync, packs and online providers

### Existing plugin route

Pocket Sync added plugin support in its v6 series. The shared [pocket-plugin specification/example](https://github.com/openfpga-library/pocket-plugin) uses Extism/WASM and supports SD filesystem operations, HTTP, a host cache, log output, multiple-choice and text prompts. It can be used across Pocket Sync and pupdate. Releases supply `plugin.wasm` and `plugin.json`. [Pocket Sync release history](https://github.com/neil-morrison44/pocket-sync/releases).

Its documented UI is prompt/log based. Do not promise an embedded rich cover editor using that API alone. First implement a menu-driven import/index/enrich/build plugin. If richer browsing is needed, reuse the same compiler in a companion desktop UI or propose an explicit Pocket Sync host UI extension. Test image processing dependencies under WASM before choosing native-only libraries.

Plugin commands: scan existing games; identify unmatched files; refresh metadata; choose artwork; install/update preset pack; search/import games; validate recipes; build/publish library; backup/export user data; repair index; display installed versions.

Existing Pocket Sync image packs principally address platform/core presentation; treat SpectrumDeck title covers as a separate typed pack unless a tested format adapter exists. Support standard core ZIP installation and existing `Assets/zxspectrum/common` games. Retain the platform ID where appropriate and give the fork a distinct core author/name so installing/updating upstream does not overwrite it.

### Proposed SpectrumDeck pack

A versioned manifest describes minimum core/compiler version, game/release IDs, file hashes, relative paths, covers, metadata, controls, launch recipes, attribution and source provenance. Metadata-only packs are valid. Imported archives retain their original media files; game binaries are included only when the pack has a documented basis to distribute them.

The desktop presents an import preview: matches, duplicates, changed metadata, required files, total size and affected user overrides. It stages writes, validates hashes and index integrity, then publishes the new generation. Keep the previous complete generation for rollback; user overrides live outside generated pack data.

### Provider strategy

Use [ZXDB](https://github.com/zxdb/ZXDB) IDs as a primary metadata reference and investigate its documented [ZXInfo API](https://api.zxinfo.dk/) for search. ZXDB identifies Spectrum Computing, ZXInfo and World of Spectrum as associated archives and asks for attribution/open derived databases. That metadata reuse does not establish permission to redistribute each linked binary or cover.

Candidate adapters:

| Provider | Intended role | Integration gate |
|---|---|---|
| ZXDB / ZXInfo | Identification, metadata and canonical links | Verify actual endpoints, schema, usage limits and provenance fields. |
| Spectrum Computing | Edition/files/artwork/manual source | Source site returned 502 during this research; verify current API/access policy and each asset's availability. |
| World of Spectrum | Secondary archive lookup | Site exposes API navigation; verify quotas, authentication and permission status before automating downloads. |
| Publisher/author sites | Homebrew/free authorized releases and purchase links | Prefer official distribution pages; import paid purchases supplied by the user. |

Do not use generic web scraping as the primary catalog. A provider adapter returns metadata, candidate files, format, checksum where available, origin page and availability/permission status. Automatic download is enabled only for sources/releases meeting the supported policy; otherwise offer the source page or local import. Preserve the provider's current restrictions, and keep metadata matching useful when downloads are unavailable.

Desktop flow: search → choose title → choose exact release/model/format → show source and status → download/import → safely extract → validate/hash → select controls/recipe → rebuild/publish. Add retry/backoff, cache, cancel, redirects restricted to approved sources, bounded archive extraction and duplicate detection. ZIP-slip/path traversal and oversized archives must be rejected. These are implementation requirements for a downloader, not reasons to block local play.

## 10. Data format and SD layout

Keep human-editable authoring JSON on the desktop; compile to a compact, explicitly versioned binary index with bounds-checked offsets, counts and checksums. Stable IDs associate mutable player data with games independently of filenames. Metadata mismatches never hide an imported local file.

Proposed layout, subject to APF path/slot validation:

```text
Cores/<author>.SpectrumDeck/       bitstream and APF JSON definitions
Assets/zxspectrum/common/          existing loose media, preserved
Assets/zxspectrum/<author>.SpectrumDeck/
  boot.rom                        user-supplied prerequisite
  library.bin                     validated published catalog
  covers.bin                      compiled artwork atlas
  details.bin                     optional streamed details
  profiles.bin                    compiled curated presets/recipes
Saves/zxspectrum/<author>.SpectrumDeck/
  userdata-a.bin                  preferences/favorites/custom profiles
  userdata-b.bin                  alternate committed generation
```

Do not assume APF implements rename or atomic replacement on the core. For Pocket writes, use preallocated A/B data blobs with sequence numbers, checksums and committed markers; select the newest valid generation at startup. Verify write/flush behavior and interruption recovery on hardware. The desktop can use staged files/rename with host filesystem support, but must verify behavior over USB SD access too.

Set explicit maximum title length, path length, preset size and record count from the API and resource budget. APF path structs use a 256-byte field; reject overlong paths cleanly. Slot planning must remain within APF's declared-slot limit. Reserve separate slots for index/artwork/details/media/player data rather than one per title.

## 11. Screens, flows, states and accessibility

Screen inventory: library home; all-games list/cover view; game detail/version selector; loading status; gameplay quick menu; virtual action tray; profile selector/editor/input test; full virtual keyboard; Advanced hub/boot setup/media/machine configuration; settings; prerequisite/recovery screen. Desktop inventory: scan report; match review; source search/release review; pack preview; compiler validation; publish result/rollback.

Main flows: first install/ROM check; existing SD import; browse and launch; native Spectrum boot/manual loading in Advanced mode; save/select an Advanced setup; change startup destination/recover invalid setup; choose alternative release; change controls and persist; virtual action during play; return to library; search/download on desktop; pack update preserving overrides; recover failed publication. Each ends in a usable library/game/native environment or a specific recoverable error.

| Condition | User-facing behavior | Recovery / invariant |
|---|---|---|
| No catalog | “Build a library in Pocket Sync, or choose a file.” | Legacy browser available. |
| Missing ROM | Name required file/location and provide desktop check | Never present a blank screen or automatic unknown ROM download. |
| Missing cover/details | Filename/title placeholder, optional fields omitted | Play remains enabled. |
| Stale media path | Mark affected release unavailable | Reindex/relocate via hash on desktop. |
| Malformed/newer index | Explain version problem | Last valid generation or file browser. |
| Loading | Show known phase and cancel when safe | No invented progress percentage. |
| Unsupported tape/recipe | Explain exact limitation | Authentic playback/manual setup. |
| Conflicting bindings | Preview conflict before save | Reserved escape always remains usable. |
| Profile write failed | Keep applied in-memory profile, mark unsaved | Retry/export; retain old committed data. |
| Interrupted pack update | Ignore incomplete generation | Previous generation stays valid. |
| Online provider offline | Cached data/local import remain usable | Retry later on desktop. |
| Exit with unsaved progress | Explicit loss-of-progress message | Resume or confirm return. |
| Invalid Advanced startup setup | Explain missing prerequisite or unsupported configuration | Boot a base machine or return to library; recovery gesture bypasses saved startup. |
| Unsupported save/resume | Hide/disable with reason | Do not imply Pocket power button is safe for this core. |

Controller focus must be visible independently of color; every action has a label and consistent Back behavior. Provide large-text list mode, high contrast, adjustable key repeat, reduced/no motion, and alternatives to held chords. Measure text readability on the physical 3.5-inch screen, not only a desktop preview. Target WCAG 2.2 AA for a rich desktop UI; use contrast/navigation principles and hardware usability testing for the core without claiming general WCAG conformance. If APCA is used, report it separately from WCAG contrast. Test desktop keyboard/screen reader/zoom where applicable. Preset authors should include plain-language action names rather than just Spectrum key names.

## 12. Implementation sequence and gates

| Phase | Work | Exit gate | Rough effort* |
|---|---|---|---|
| 0 — baseline/fork preparation | Audit file licenses/attribution and omitted ROMs; reproduce firmware/FPGA build; establish timing/resource report; define distinct core identity and upstream remote | Original core runs reproducibly on test hardware; distribution prerequisites recorded | 1–2 engineer-weeks |
| 1 — feasibility spikes | Compare lightweight companion with selected runtime reuse; separate supervisor/guest reset; render before any guest instruction; prove adapter file loading and compositor; test external memory and persistent A/B writes | Guest held at startup; UI survives guest reset/missing ROM; launches work without native picker; timing closes; writes recover after interruption | 2–4, re-estimate after architecture selection |
| 2 — minimal vertical slice | Compiler, 20-title fixture catalog, covers, game details, snapshot launch, initial tape recipes, per-release presets, virtual actions, basic Advanced/native boot | Boot → select → play → controls → return and Advanced native boot work on Pocket without a physical keyboard | 3–5 |
| 3 — usable MVP | Full loose-file indexing, unknown-title fallback, favorites/recent, profile editing, plugin publishing, format-specific errors | Large catalog remains responsive; no lost profiles; release test matrix passes | 3–5 |
| 4 — discovery/packs | Provider adapters, metadata matching, artwork packs, community profiles, richer recipes, Dock polish | Imports are attributable/validated; interrupted updates recover; supported hosts tested | 3–6 |
| 5 — states/resume research | Complete machine state capture, restore, APF integration and versioning | State round trips across representative hardware/media pass before advertising resume | Separate estimate after spike |

*Planning ranges, not commitments. The earlier 9–16 engineer-week MVP range was based on extending the existing UI. With an independent companion architecture, treat it only as a historical sizing reference and re-estimate after Phase 1. Adapter extraction, reset separation, compositor integration and runtime choice can materially change the cost. Provider/polish work was provisionally sized at roughly 3–6 additional engineer-weeks. Estimates assume experienced FPGA/firmware work, desktop support and real Pocket access.

Phase 1 must be allowed to reject or simplify a renderer architecture. If color rendering exceeds resources, retain cover browsing as a requirement and evaluate lower resolution/palette/tile cache before expanding scope. Do not replace the whole Spectrum engine just to gain a new UI.

Suggested implementation workstreams and seams:

- `src/companion/firmware`: independent library navigation, bounded catalog reader, input/profile engine, APF file services, launch recipes, persistence and UI rendering.
- `src/companion/rtl`: supervisor lifecycle/reset control, renderer/compositor, memory arbitration and input ownership.
- `src/adapters/spectrum`: versioned companion-to-machine interface; bridge existing loader/controller services and expose narrow guest hooks.
- `src/fpga/core` and existing low-level firmware: retain Spectrum engine and media services; make only the isolation/integration changes required by the adapter and preserve guest timing.
- `dist/Cores/<author>.SpectrumDeck`: revised slots/metadata/input/video/interact definitions, safe recovery/advanced controls.
- `tools/library-builder`: reusable metadata/media normalizer, artwork compiler, index compiler and validator.
- `plugins/pocket-sync`: WASM wrapper around shared processing code, host prompts, progress and publishing.
- `schemas`, `fixtures`, `docs`: pack/preset authoring contracts, legal test assets, compatibility ledger and release instructions.

## 13. Validation and release criteria

Proposed performance targets to measure, not existing capabilities: library interactive within 3 seconds after required assets are available; visible input feedback within 100 ms; cached navigation at least 30 fps; 10,000-entry catalog without holding all details/covers in soft-CPU RAM. Treat media load time separately; report snapshot/tape results instead of imposing a universal instant-launch target.

Test a mix of 48K/128K/+2/+3 and any explicitly supported clone models; Z80/SNA variants; basic TAP; custom/multiload TZX; disk sets; spaces/nested/duplicate/long filenames; large catalogs; missing/truncated assets; portrait/wide inlays; unknown metadata; held simultaneous keys; action cancellation; remapping while held; controller disconnect; repeated game switching; Dock attach/detach; slow SD cards and multiple Pocket units when available.

Compiler tests verify offsets/bounds, schema migrations, duplicate identification, hash matching, extraction limits and deterministic builds. Firmware/HDL tests verify key matrix press/release, slot handshakes, timed launch transitions and renderer arbitration. Hardware tests verify actual responsiveness, timing stability, audio/video regression, safe writes and gameplay compatibility. Keep regression fixtures redistributable and record exact release/ROM hashes.

The baseline release must demonstrate at least 20 representative curated titles end to end, retain unknown supported files in the library, survive corrupted metadata, and preserve custom controls across updates. Verify that the Spectrum executes no instructions before launch/native boot, the companion works without guest ROMs, guest reset cannot erase companion state, live overlay does not alter machine timing, and all input ownership transitions release held keys. Publish source, build instructions, compatibility results and known limitations with the bitstream. The source contains mixed license headers and lacks a top-level license file in the inspected checkout; perform a file-level distribution review and preserve upstream notices rather than assume one blanket license. Do not bundle the omitted `boot.rom` without resolving its provenance.

## 14. Recommended first milestone

Prove a single complete workflow on hardware: select core → show 20 covers → choose title → apply profile → load a snapshot or verified tape recipe → invoke a custom virtual action → return to the same library position → restart and recover the profile. Also demonstrate Library → Advanced → Boot Spectrum → actual BASIC/native loader → controller keyboard/manual tape loading → Library. Include a Pocket Sync plugin that regenerates that catalog from an existing SD folder.

This milestone answers the major feasibility questions before committing to online discovery, broad disk/VHD coverage, save states or a larger desktop UI. Routine compiler/plugin/UI work can use the cost-aware Sol/Terra defaults from the project agreement; increase reasoning/model cost only for demonstrated FPGA timing, state-capture or architecture problems.

## Research limits

An isolated baseline FPGA build completed as a follow-up investigation, using Quartus 25.1 rather than the original 18.1 toolchain. It generated a bitstream and exited successfully, but reported a cold-corner setup violation and incomplete constraint coverage; see the [build evidence and limitations](research/CORE_INVESTIGATION.md). No hardware benchmark or game compatibility run was performed. Provider search/download endpoints, availability policies, Pocket Sync host-version behavior, and startup shortcuts still need implementation-stage validation. Findings distinguish observed source/configuration and measured build results from design proposals; product performance and effort numbers are estimates or targets.
