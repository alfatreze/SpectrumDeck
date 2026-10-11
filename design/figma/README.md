# Editable SpectrumDeck design

Target: https://www.figma.com/design/njYHKgyDwo4Hn0u7H8WiF3/SpectrumDeck

Scope: ten existing 320×240 proposal screens, supporting lifecycle/editor/native states from UI_SPEC.md, reusable components with editable text properties, bound colour/spacing tokens, and an attributed Moodboard page. Desktop Pocket Sync curator screens remain a future surface.

Discovery: no Code Connect files, existing screens or linked libraries. Search found no SpectrumDeck assets. Generic phone/material kits do not match this fixed-canvas design, so the existing local palette and geometry are authoritative.

Typography: Geist Pixel is the confirmed user choice. The full family and OFL notice are available in `moodboard/geist-font/`; the initial Arimo/Archivo Narrow proposal is historical. Shared Figma styles are authoritative for design edits. The Figma automation renderer reports Geist Pixel unavailable, but local Pillow can render the supplied static font without installation. `design/typography/geist-pixel-proof.png` compares antialiased and direct 1-bit rendering at the candidate sizes. The Square TTF contains outline glyphs and no embedded bitmap strikes; each device size needs separate atlas qualification. Final bitmap glyph packaging and Pocket legibility remain engineering gates.

The official read connection was read-only. The installed Figma app connection supports editing this file and is used for all writes. Research images on Moodboard are attributed reference thumbnails, never on-device artwork.

## Completed implementation

- Design: 40 native, editable 320×240 screens covering library, details, preset/action editors, launch and recovery, live actions, native keyboard/media, settings and diagnostics.
- Components: 31 reusable components, including six variant sets, editable text properties, cover vectors and focused/default states.
- Foundations: 22 variables in two collections and ten text styles. Shared style edits propagate to the UI.
- Moodboard: six manual reference thumbnails, palette, typography history, interaction rationale, hardware/readability constraints and six linked sources.
- Prototype: four starting points (Library, Controls, Advanced, Live actions), with 152 click/keyboard reactions. Enter selects, Escape returns, X/Y access secondary actions, Space demonstrates Start, and H opens library help.

Canonical device screens are top-level frames so Figma NAVIGATE actions work. Transparent slots in the annotation boards retain their visual placement. Edit the actual named device frame, or the main component on Components, rather than a layout slot. Keep the annotation boards in place when moving screens.

Prototype links illustrate navigation; they do not execute file loading, key injection, text input or SD writes. Loading and saving outcomes advance through explicit inspection clicks/Enter rather than invented hardware timing. The virtual keyboard remains an editable design specimen.

Validation: all 40 frames have correct geometry, zero raster UI layers, zero out-of-frame text bounds, and valid reaction destinations. Native layer counts: 531 text nodes, 337 instances and 151 vectors. Moodboard has exactly six research image fills; the original five source hyperlinks and the added Geist Pixel reference point to their recorded URLs. Visual review covered core screens, supporting states, component specimens and Moodboard. Concurrent font customization limits the automation renderer's final typography fidelity.

Links: [Design](https://www.figma.com/design/njYHKgyDwo4Hn0u7H8WiF3/SpectrumDeck?node-id=10-8), [Moodboard](https://www.figma.com/design/njYHKgyDwo4Hn0u7H8WiF3/SpectrumDeck?node-id=13-768), [Components](https://www.figma.com/design/njYHKgyDwo4Hn0u7H8WiF3/SpectrumDeck?node-id=9-2).

The build scripts and state.json ledger record the native construction and node IDs. They are incremental authoring records, not a destructive rebuild command. Reconcile the live file before re-running a mutation script, especially after user changes.
