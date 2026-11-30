# Foundations implemented during the FPGA timing run

These modules can progress independently of the immutable Quartus candidate. The catalog reader is freestanding C; input, renderer and pack modules are host references/tooling. They do not establish hardware performance or complete a roadmap milestone.

## Presets and input ownership

`schemas/input-profile-v1.schema.json` defines authoring fields. `tools/input_profiles.py` enforces byte limits and semantic constraints that JSON Schema alone cannot cover. `fixtures/controls/qaop.json` is an editable, generic QAOP+Space fallback, not a claim that any particular game uses that layout. Spectrum key IDs follow the row/bit map in TECHNICAL_SPEC.md.

Limits: 32 actions, 32 physical bindings, 8 layers, 8 keys/action, 16 sequence steps, 600 frames/sequence, 64 concurrent sources. Joystick actions use separate named values. Every action has a name, targets and behavior. Empty targets, unknown references, duplicate bindings, invalid keys/durations, joystick targets with mode none and reserved escape conflicts fail validation. A more specific chord takes priority over its constituent bindings. Layer switching is explicit API state; no recursive layer actions are implemented.

Resolution is fallback → exact-release curated profile → user-selected copy → per-release override. A non-generic profile for another release is rejected. Duplication creates an independent copy and preserves the original. Full release SHA-256 identifies a profile's media target. JSON editing and these APIs are implemented. A [host A/B store and combined shell session](SHELL_SESSION.md) now provide verified save/restart behavior and controller/edit lifecycle tests; graphical editing, compact binary encoding and actual APF/SD persistence remain pending.

`InputRouter` combines per-source sets, so one source releasing a key cannot release another source's hold. It supports hold, configurable pulse, toggle and bounded sequence schedules. Ownership/profile/layer changes clear contributions and require neutral physical controls before forwarding them again. The matrix output is eight rows of five pressed bits; joystick output is a separate set. Electrical active-low conversion, port wiring and escape timing at the actual machine/UI cadence remain adapter work.

Default escape reserves Start+Select for 18 frames at a 60 Hz reference cadence (300 ms). Constituent single presses are delayed; a short released single press is forwarded as a one-frame tap. The escape trigger releases guest contributions and enters LIVE_TRAY. An alternate single-button hold is supported. The tray accepts explicit actions and closes with all transient/toggle contributions cleared; retained-toggle confirmation is not implemented yet. API callers must distinguish navigation, action triggering and physical source identities. This reference does not simulate a frozen guest.

Tests replay overlapping physical/tray holds, neutral handoff, escape from held input, short single presses, chord precedence, pulse/toggle/sequence timing, profile swaps, joystick/shift keys, alternate escape and prior-timer cancellation when a source is rebound.

## Rendering reference

`tools/renderer_reference.py` models two indexed 320×240 buffers with separate one-bit coverage, a bounded 32-command queue, clipping, fill, transparent clear, fixed-size blit, binary-atlas glyph expansion, palette updates and frame-boundary presentation. Admission copies mutable payloads and rejects malformed/out-of-range commands. It writes only the back buffer; a pending presentation blocks further drawing until vsync swaps ownership. The old front becomes the next back; callers must redraw/clear the needed region rather than assume automatic front copying.

Front/back indexed and coverage buffers total 172800 bytes; two palettes add 1536 bytes. This excludes line buffers, command descriptors, cover/glyph caches and arbitration. The host keeps full font assets and command payloads to serve as an oracle; firmware must stream/cache assets and use bounded descriptors. No SRAM pin timing, service bandwidth, FPGA resource inference or scanout-underflow behavior is modeled.

The golden library screen uses original cover art, Tamzen small type and Departure Mono 22 px wordmark. It is generated from decoded binary assets, uses integer coordinates and no runtime scaling. `design/renderer-reference/library-native.png` is 320×240; `library-preview.png` is an exact 3× inspection image. Its buffer digest is in `manifest.json`. The screen correctly labels its fabricated release as launch unavailable. It is an engineering fixture, not a replacement for the complete editable Figma design.

Tests compare glyph output with the independent atlas drawing helper, clip huge off-screen rectangles, verify edge blits/payload copies, coverage compositing, queue bounds and front-buffer protection.

## Offline pack ingestion and publication

`tools/pack_ingest.py` scans a local folder or unpacked pack. It recognizes catalog format extensions, streams SHA-256, rejects symlink files/directories and empty/>4 GB media, reports exclusions and deduplicates content while retaining alias paths in the report. Format recognition is extension-based; it does not parse or qualify gameplay compatibility. Reviewed ZIP/compressed-TAR extraction and additive import are now available through `tools/pack_import.py`; see [PACK_IMPORT.md](PACK_IMPORT.md). Duplicate hashes with different extensions are reported as format conflicts.

An optional sidecar mapping full hashes to game ID/title/details/model/source groups known releases into titles. Unknown files remain included with an explicit assumed model and native/manual-launch guidance. The model defaults to 48K or a caller choice; it is not inferred compatibility. Conflicting game metadata is reported rather than silently merged. The source field records user-supplied provenance and does not prove download permission. No network/provider lookup is performed.

Publishing copies media into a self-contained immutable generation using content-addressed paths, compiles/decodes the index, verifies copied digests, writes an import report and flushes files/directories. It replaces the older A/B publication slot only after the generation is ready, preserving the newest valid slot. Readers choose the highest sequence whose inventory, index and referenced media verify. A corrupt latest generation falls back to the previous valid one. Source changes during copying fail before publication. Interrupted incomplete generations are left for inspection; automatic garbage collection is absent.

An exclusive `.publish.lock` protects local single-writer sequencing. A process killed without cleanup can leave that lock; inspect the recorded PID and remove the stale lock only after confirming no publisher is active. These local filesystem checks are not Pocket power-loss qualification. A/B records currently serve host verification; the APF/core reader does not consume them yet.

Example using original non-playable fixtures:

```sh
python3 tools/pack_ingest.py fixtures/library-v1 build/pack-publication \
  --metadata fixtures/controls/pack-metadata.json --allow-fixtures
```

This publishes 20 games / 21 release fixtures without launching or downloading anything. Real imports omit `--allow-fixtures`. Output must be outside the import root. User controls are stored separately from these generated directories; the publisher does not write profile overrides.

Tests cover deterministic scanning, unknowns, duplicate aliases, symlinks, explicit metadata, changed source files, competing publisher locks, interruptions before commit and corrupted index/media fallback. Reviewed archive tests additionally cover profile preservation across additive imports. Next: Pocket Sync wrapper, optional artwork/metadata enrichment, per-file media validation and actual SD/APF publication behavior.

## Verification commands

```sh
python3 tools/test_catalog_reader.py
python3 -m unittest discover -s tests -p 'test_input_profiles.py'
python3 -m unittest discover -s tests -p 'test_pack_ingest.py'
python3 -m unittest discover -s tests -p 'test_renderer_reference.py'
python3 tools/renderer_reference.py
```

Renderer tests/generation need Pillow; the existing typography suite also needs FontTools. Use the configured bundled Python dependencies. No new tests or tools modify the running FPGA candidate.
