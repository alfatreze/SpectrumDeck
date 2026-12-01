# SpectrumDeck — game UI review and proposal

Revision 0.1 • 10 October 2026 • reviewed after `TECHNICAL_SPEC.md`.

**A small, controller-first library with the clarity of a printed Spectrum guide.** Open to the games, use A to Play, keep control editing one step away, and place native Spectrum boot in an explicit Advanced menu. The product is a companion shell with honest hardware limits, rather than a recreation of SteamOS at Pocket scale.

## 1. Expert review of the technical specification

| Technical requirement | UX risk | Design resolution |
|---|---|---|
| R01 independent library, optional ROM | A boot failure could look like a broken core | Browse still works; Play explains the missing ROM and offers setup instructions and Back |
| R02 complete indexed library | Covers alone cannot distinguish revisions or unknown files | Default title list with selected cover; details exposes release and filename; unknown files remain named |
| R03 format-specific launching | “Instant play” would mislead tape users | A Play is consistent; loading explains Preparing / Loading tape / Starting; only show numerical progress when measurable |
| R04 release-specific controls | Editing a curated preset could lose a working configuration | Duplicate before edit; user copy and save status are explicit; add an action requires an assignment |
| R06 real native mode | A disguised emulator screen could blur expectations | Advanced → Boot Spectrum leads to the actual ROM; companion keyboard/media tray remains available |
| R07 ownership gating | Visible virtual buttons may imply touch or simultaneous game navigation | Tray is navigated by D-pad; A sends an action; the game continues and guest input is temporarily withheld |
| R08 interrupted publication/save | “Saved” too early creates false confidence | Confirm after verified persistence; failure says “Session only” with retry and retained changes |
| No coherent pause yet | A pause-shaped menu suggests safety | Heading “Actions” and visible “Game running”; closing says “Back to game”, never “Resume state” |
| 320×240 indexed rendering | Dense dashboard, blur and alpha effects would be expensive and unreadable | Fixed bitmap type, rectangular panels, pre-sized covers, no gradients/shadows/alpha in on-device screens |
| Destructive library return | B/back muscle memory could discard a game | B always backs out; Library from game requires a Stop game confirmation with Keep playing as default |

Design gate result: the technical approach supports the core library/controls/native-boot experience. Safe pause, background downloads, sleep/resume, seamless catalog hot-reload and rich web layouts remain outside the proposal. Hardware timings, typography and input arbitration still require Pocket validation.

## 2. Functional model and boundaries

Player goals: find a game, launch confidently, understand its controls, add a missing action, and optionally explore the original machine. Objects: game, exact release, cover/details, compatibility qualification, preset, action, current session and saved override generation. A title can have multiple releases; controls and recipes attach to the selected release hash. A favorite attaches to the game identity. A session is not a save state.

Desktop curator goals: import loose files/packs, resolve identification, choose sources, prepare covers/presets/recipes and publish a verified generation. These are a separate surface. Pocket contains no store/search-download flow. The plugin initially uses host prompts/progress. The [desktop pack-import prototype](pack-import/index.html) now demonstrates review and recovery using the same release hashes and preview choices; see [its UI specification](PACK_IMPORT_UI_SPEC.md). Publication remains simulated in the browser.

Routing ledger: product-design → functional model, IA and flows; states → lifecycle/recovery table; accessibility → readability, alternative physical interaction and validation; PDF → inspect manual pages visually. No gamification system is needed for the requested goal.

## 3. Information architecture and flows

```text
Library: All / Recent / Favourites / user collections
  A Play selected release → preparation → game
  X Details → release / description / controls / Play
  Y Controls → preset → duplicate / bindings / add action → save
  Start Menu → collections / settings / Advanced
    Advanced → Boot Spectrum / media / model / keyboard / diagnostics
Game: reserved escape → Actions (live)
  Send named action / Controls / keyboard / media / Back to game
  Library → Stop game? → confirmed stop → same library position
```

Five key flows:

1. First start: catalog valid → All; absent catalog → “No library yet” + desktop setup guidance + Advanced. Missing ROM is surfaced only when launch/native boot needs it.
2. Direct Play: choose title → use remembered or recommended release → prepare profile/model/media → phase feedback → game. If a title has no default compatible release, choose a release before launching.
3. Custom controls: Y → choose preset → duplicate → choose action → capture binding → choose Spectrum key(s)/joystick → behavior → preview → Save. Cancel returns without replacing the original.
4. Add a virtual action: Controls → Add action → name from compact keyboard or desktop-provided label → assignment → pulse/hold/toggle/sequence → save → Actions tray. A drawn action without assignment cannot be saved.
5. Native use: Start → Advanced → model + ROM readiness → Boot Spectrum → actual BASIC/loader → escape keyboard/media. Return to Library is a confirmed stop.

## 4. Physical-control contract

Library: D-pad up/down selects; left/right changes a selected collection; L/R pages longer lists. A Play, X Details, Y Controls, Start Menu. Favorite/unfavorite is a labelled Details action rather than an invisible alternate shortcut. Select shows current button help. B backs out of nested screens; at library root it has no destructive action.

All menus: D-pad moves focus, A activates, B returns, visible selected row. Lists use wrap only when the full list is visible; paged lists stop at ends. Preserve selection, scroll, collection and release when returning. Long titles wrap in Details; avoid forced moving text. Optional explicit title scroll is user-triggered.

In game, Start+Select hold opens the companion after the adapter's arbitration delay. Alternative single-button hold is configurable with its delay and binding conflict shown. This is a supervisor escape, not a guest binding. A tray action visibly states pulse, toggle or Hold/Release. No touchscreen assumptions. Require neutral input after closing an overlay.

## 5. Manual-derived art direction and moodboard

Primary source: [ZX Spectrum+ User Guide](https://z00m.speccy.cz/files/ZXSpectrumPlusUserGuide.pdf). Page references below are PDF page numbers, with printed numbers where present. These observations come from rendered pages, not from the OCR alone.

| Manual evidence | Interpretation for SpectrumDeck |
|---|---|
| PDF p1: black cover, red product title, white subtitle, restrained diagonal colour signature | Black library canvas, red wordmark, cream content, tiny four-stripe mark |
| PDF p3: condensed contents headings and coloured chapter rules | Short condensed section headings; thin rules organize information without dashboard boxes |
| PDF p5: pink chapter field and large chapter number | Colour as orientation; use the large chapter numeral on the moodboard only, not inside scarce UI space |
| PDF p20 / printed p18: yellow chapter edge, black text on white, cyan keyboard annotation leaders | Paper-coloured control editor, yellow chapter rail, cyan connectors from physical bindings to assigned keys |
| PDF p43 / printed p41: green chapter divider | Advanced section uses a green rail and text label, not a warning-like wall of options |
| PDF p51 / printed p49: blue chapter divider | Details uses a blue rail and reading-oriented paper layout |

This is a translation of the manual's typographic hierarchy, spacing, diagram language and chapter system. It does not copy the Sinclair logo or turn every screen into a scanned page. Covers retain their own identity. The moodboard includes a few attributed reference thumbnails for private research; do not distribute the source manual or its scans as product assets.

Proposed palette (interpretations, not historically measured inks): ink `#101010`, paper `#F5F3E8`, muted `#B7B7AA`, red `#FF514B`, yellow `#EFD347`, green `#57B879`, cyan `#48BBCE`, blue `#5D8FDB`. Black/cream carries essential reading. Red is the brand cue, yellow Controls, blue Details, green Advanced. Colour never carries selection or status alone. The diagonal signature uses solid geometric bands without a gradient.

Accepted typography (10 October 2026): **Departure Mono 22 px for the SpectrumDeck wordmark**; **Tamzen 20 px bold headings, 14 px bold game titles, 12 px body/controls and 9 px nonessential micro labels**. Larger-text body uses Tamzen 14 px regular. Tamzen uses distinct native bitmap strikes; Departure Mono is baked from its exact 11 px outline grid at 2×. No runtime font rescaling. Seven selected atlases total 58,640 bytes and include original arrow icons, explicit metrics, source hashes and retained licences. The selected host assets and previews are implemented. Figma font application is pending font availability in its font service; the Moodboard records this choice. Physical Pocket legibility remains a hardware gate.

**M2 delivery update (1 December 2026, ADR-006..008):** On-device firmware renders the static **Departure Mono 22 px** wordmark as a ~400 B 1-bit sprite (saving ~10 KB of staging RAM), pins the **4 core Tamzen strikes** (`12R`, `12B`, `14B`, `20B` ≈ `34 KB`) in SRAM staging (`9R` and `14R` remain optional/streamed later, with a minimal 1-bit rescue font in ROM), and adds a build-time fixed-string pixel-fit gate plus unified UTF-8/Latin-1 text folding (`?` fallback).

## 6. Screen specification

Canvas is 320×240 logical pixels. Outer inset 12 pixels; footer begins at y=212. Header baseline around y=24. Touch target guidelines do not map directly to D-pad selection; focus rows are 26–30 pixels high for legibility and stable navigation. Artwork fits proportionally within an 80×104 tile (preserving non-square box aspect ratio per ADR-006, using a per-cover 224-color palette + cover reuse key on Library/Details). All graphics can be reduced to indexed pixels and a 1-bit coverage mask, with screen transitions managed by a Helios-lite view/dirty-region engine (`vw_switch()` + vblank double-buffer swap, ADR-008).

| Screen | Layout / purpose | Primary action and recovery |
|---|---|---|
| Library | Black canvas; selected cover left, five title rows right, collection and position; selected row is cream with black text + marker | A Play; X Details; Y Controls. Missing covers use a typographic fallback. Large-text variant drops cover for a wider four-row list |
| Details | Paper canvas, blue edge, title/release above 80×104 cover and concise metadata; independent labelled compatibility | A Play; Y Controls; Favorite menu action; B Back. Page long description; always expose filename/release |
| Controls | Paper, yellow edge; selected preset, mapping rows, cyan binding leaders, explicit Add action and save status | A Edit binding; X Add action; Start Save. Curated preset edit prompts Create copy |
| Binding | Action name; physical source capture or selection; guest key(s); behavior; clear focus/step label | A Choose/apply, B Cancel step; reserve escape conflict is explained; preview shows matrix without sending to game |
| Actions live | Opaque small black panel with white text over guest; yellow section marker; “Game running”; focused named action and behavior | A Send; B Back to game; X Controls. No translucent text over unpredictable video |
| Advanced | Paper, green rail; Boot Spectrum first, selected model/ROM readiness, keyboard/media/config below | A Open; B Back. Mutating running configurations require restart confirmation |
| Loading | Dark, game/title, textual stage and one bounded indicator; avoid a false estimated total | B Cancel only when adapter reports safe; otherwise explain wait/recovery. No endless spinner without timeout |
| Recovery | Paper, title + short cause + one recommended next action + Back | Missing ROM: explain desktop setup. Bad catalog: keep last valid generation or Advanced. Media error: retry/native/library |
| Stop confirmation | Opaque modal over known background; “Stop this game?” and “Current progress will be lost” | Default Keep playing; explicit Stop and open library. No press-through from opener |
| Save result | Persistent inline status, not a vanishing toast | Saved after verification; failure “Session only — edits kept here” + Retry. Preserve edits |

The visual proposal illustrates Library, Details, Controls, Binding, live Actions, Advanced, Loading, missing-ROM recovery, an original gameplay placeholder and the destructive-stop confirmation. Its demo entries and original geometric covers are illustrative; compatibility/metadata labels are examples, not hardware-tested titles.

## 7. State and transition review

| State / trigger | Guard / side effect | Visible treatment / recovery |
|---|---|---|
| Boot → library | Valid publication; guest held | All games, remembered position; no multi-second decorative splash |
| Boot → no catalog | No verified generation | “No library yet”; setup instructions and Advanced; guest still held |
| Filter → no results | Valid index, zero matching items | “No games in this collection”; Clear filter, never imply missing files |
| Selected → Play | Release and prerequisites usable | Preparing phase, single launch request; disable duplicate activation |
| Play → missing ROM | Required ROM absent/invalid | Browse remains valid; setup explanation + Back |
| Preparing → error | Adapter result/failure | Preserve title/profile; retry only after safe drain/reset |
| Game → Actions | Escape arbitration complete | Revoke guest inputs; show Game running; closing waits for neutral input |
| Actions → Controls | Live game still executes | Persistent live status; editor preview does not inject keys |
| Preset → edit | User copy selected or duplicated | Mark unsaved, preserve original; changing release re-resolves override |
| Edit → saving → saved | Write/flush/readback passes | “Saved”; do not show success before disk result |
| Saving → failure | Error/timeout/conflict | “Session only”; Retry or cancel persistence, retained in-RAM edits |
| Game → library | Confirmed destructive stop | Reset guest, release inputs, restore selection |
| Native boot → game | ROM/model ready | Actual native screen; same escape and keyboard tray |

Delayed results are matched to operation/generation; closing a screen does not authorize a late result to replace a newer selection. Disabled actions remain discoverable with a reason. No modal traps: every menu has Back; safe cancellation availability comes from the adapter, not a visual assumption.

## 8. Accessibility and implementation review

Desktop/prototype target is WCAG 2.2 AA, subject to implementation testing. Pocket is a physical-control raster interface: use the same contrast/focus principles, but do not claim web-standard conformance or screen-reader support on the FPGA. Required checks: actual Pocket legibility/glare, larger text, colour-vision differences, slower navigation, remappable escape, one-hand alternative and docked display.

Contrast is assessed separately with WCAG sRGB ratios and APCA-W3 signed Lc as supplementary guidance. APCA does not establish WCAG compliance; its web-font sizing tables cannot certify a 12-pixel bitmap on a scaled handheld panel. Essential paper/ink text measures 17.10:1 (APCA Lc +98.1 / −99.3 by polarity). Secondary text on ink measures 9.39:1 / Lc −62.5 and is restricted to nonessential short labels. The brand red on ink measures 5.92:1 / Lc −43.1 and is a wordmark, not body text. Red and cyan on paper fail normal-text AA, so they remain decorative rails/connectors with high-contrast textual meaning. See `contrast-report.json` for all calculated pairs and method/version; no universal APCA pass is inferred. Use near-maximal contrast for small essential text, and keep chapter colours decorative on paper when their text contrast is inadequate. Red on paper is not body text.

Selected rows use shape, high-contrast inversion and a marker; status has words as well as colour. Motion is optional; instant screen changes are the default. No timed reading, flashing or auto-scrolling essential text. D-pad auto-repeat is adjustable; action macros are bounded and previewable. Destructive confirmation never defaults to destructive action. Focus survives error and return.

The HTML proposal has semantic heading/navigation, keyboard controls and labelled buttons around the visual canvas. The canvas/SVG has a text summary of the current state; this is a demonstration, not a completed desktop accessibility implementation. Final desktop manager additionally needs screen-reader forms, keyboard-only operation, 200–400% zoom/reflow and focus/state announcements. The FPGA glyph atlas and physical controller timing require separate tests.

## 9. Minimal release feature list and priorities

MVP: controller library with covers and unknown-file fallback; All/Recent/Favourites; readable Details; release-specific Play; profile selection/duplicate/edit/add virtual action; verified persistence; live action tray; native keyboard/boot; useful error recovery; Pocket Sync index/import/publish. Larger collections/search are paged and memory-bounded rather than loading everything into RAM.

P1: optional cover-grid view, custom collections, larger-text refinements, manual/help pages, desktop preset sharing and curated compatibility data. Grid view is secondary because cover-only discovery is weaker at 320×240. A random-game choice can be a menu action without a promotional carousel.

Separate research: coherent pause/sleep/save/rewind, screenshots and deeper cross-machine runtime reuse. The UI must not include disabled placeholders for features with no implementation plan.

## 10. Proposal artifacts and review checks

Open `proposal.html` for the interactive screen proposal and `moodboard.html` for the manual reference/translation board. `screens/*.svg` are editable original concepts at native 320×240; PNG previews are rendered browser artifacts. HTML/vector fonts are concept approximations, not a directly reusable FPGA renderer. Screens intentionally omit gradients and alpha effects; the surrounding desktop presentation is not part of the Pocket UI.

Before implementation: confirm glyph atlas readability at Pocket scale; verify 80×104 cover conversion against the shared palette; simulate 30-character titles and unidentified filenames; replay Play/failure/Back, edit/save failure and destructive return; validate library and tray focus with the real controller; review safe cancellation and no-ROM behavior on hardware. Do not equate a browser walkthrough with those hardware gates.

## Render review outcome

Browser walkthrough checks pass for selection retention through Details, live-game labelling, stop confirmation, return-to-library selection, demo save feedback, local image loading, 390-pixel desktop reflow and text bounds on all ten 320×240 SVG screens. The moodboard and screen overview were visually inspected. The example loading bar is illustrative, and live editor screens preserve a running-game label. These checks validate the proposal artifacts, not hardware capabilities or a complete control-editor implementation.
