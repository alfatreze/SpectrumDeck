# Companion assets v1 — host implementation

The first host implementation provides a catalog compiler, defensive reference decoders, a 20-title original fixture and selected Tamzen and Departure Mono pixel fonts. These assets prepare M2 and M5. They do not implement FPGA scanout, an APF filesystem, direct launch, a Pocket Sync plugin or on-card publication recovery.

## Build and inspect

Use Python 3.11 or later; font/fixture generation and tests additionally need Pillow. The catalog compiler uses only the standard library. This workspace's bundled Python is `/Users/abel.santos/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3`.

```sh
python3 tools/font_atlas.py
python3 tools/build_library_fixture.py
python3 -m unittest discover -s tests -p test_companion_assets.py -v
python3 tools/catalog.py inspect fixtures/library-v1/index.bin \
  --artwork fixtures/library-v1/artwork.bin
python3 tools/catalog.py compile fixtures/library-v1/catalog.json \
  --assets-root fixtures/library-v1 --allow-fixtures \
  --artwork fixtures/library-v1/artwork.bin --output /tmp/spectrumdeck-index.bin
```

Generators have fixed identities, ordering and generation numbers; no timestamps enter the binaries. Font output is deterministic for the same font and rasterizer build. `assets/fonts/geist-square-v1/manifest.json` records source SHA-256, Pillow version, integer metrics and binary digests. Re-qualify raster output when changing Pillow/FreeType or source fonts.

## Authoring and identity

The JSON schema is `schemas/catalog-v1.schema.json`; `tools/catalog.py` also enforces byte limits, cross-field constraints, path safety, source-file size/hash and artwork references. JSON Schema string limits count characters; the compiler's stricter UTF-8 byte limits govern the binary. Unknown authoring fields are rejected.

A game has a stable UUID, preserved title, details, ordered exact releases, default release and optional cover tile/collection bitmask. Each release names its media path, declared format/model, display label and lowercase SHA-256. Titles do not identify media. Game favourites can attach to the UUID; later bindings/recipes attach to the full release hash. The compiler checks that supplied media matches that hash and excludes empty files or files above 4 GB. Duplicate game IDs and release hashes fail rather than ambiguously resolving settings.

Paths are normalized relative to a caller-selected Assets root. Absolute paths, traversal, empty components, backslashes, colons, control characters, NUL and paths above 255 UTF-8 bytes fail. Resolved files must remain inside that root, including symlink targets. The desktop root must be controlled during compilation; this is not a sandbox for hostile concurrent filesystem mutation.

The first compiler intentionally emits no compatibility badges, launch recipes, dependencies, presets or volume sets. Their record fields are zero. A format declaration identifies a proposed parser; it does not prove a media file is valid or directly launchable. Format-specific parsing and hardware qualification belong to M3. Preset/recipe containers and adapters remain open work.

| Format ID | Declared format |
|---|---|
| 0 | Non-playable `.fixture` data; requires explicit fixture opt-in; guest adapters must reject launch |
| 1 / 2 | TAP / TZX |
| 3 / 4 | Z80 / SNA |
| 5 / 6 | DSK / TRD |
| 7 / 8 | VHD / SZX |

Model IDs: 1 = 48K; 2 = 128K; 3 = Pentagon. This table reserves catalog identifiers, not an automatic-loading support matrix.

## Index wire contract

`SDEKIDX1` follows the 64-byte header, 64-byte game and 80-byte release records in `TECHNICAL_SPEC.md`. Integer fields are little-endian. UUIDs use canonical UUID bytes, not little-endian GUID field swapping. SHA-256 is 32 raw bytes. String pointers are relative to the string section and must point to a UTF-8 string boundary with a terminating NUL. Artwork pointers are relative to the beginning of `artwork.bin` and include the tile header. All reserved fields/known flags are zero in this implementation.

Header byte offsets: magic 0; major/minor 8/10; header size 12; total size 16; generation 20; game/release counts 24/28; game/release/string offsets 32/36/40; string size 44; game/release strides 48/50; payload/header CRC32 52/56; flags 60. CRC32 is IEEE reflected, as specified; the header CRC covers all 64 bytes with bytes 56–59 zeroed.

The decoder validates length, both CRCs, bounded counts, strides, exact contiguous section extents, release ownership/defaults, identities, string boundaries, detail byte lengths, supported field values and artwork-reference alignment. Unknown major versions fail; larger minor-record strides are accepted while known fields remain valid. Current implementation limits an index to 64 MiB, 100,000 games and 1,600,000 releases. The byte-size limit can impose a lower practical count. Empty catalogs are permitted.

This Python decoder loads the whole index and is a host oracle. Its 10,000-record test verifies addressing and ownership, **not** the firmware memory ceiling. Firmware must read the header/record windows, retain bounded page state, incrementally verify CRCs and validate a requested string in a bounded buffer. It must not copy this host allocation strategy. A validated cached record cannot bypass checking a subsequently refreshed publication generation.

**M2 Locked Extension (`SDEKIDX1` v1.1, ADR-008, 2026-12-01):** Add a precomputed 27-entry A–Z letter jump table (`#`, `A`–`Z`) and a collection-name table mapping `collectionMask` bits `0–31`; enforce CP437-safe SD paths for any external loose files while preserving full UTF-8/Latin-1 metadata in the index.

## Shared indexed artwork

`SDEKART1` is a companion artwork container with a 40-byte header, one 768-byte RGB888 palette, then fixed-size tiles. It needs no Pocket image codec or scaling.

| Header offset | Field |
|---|---|
| 0 | Eight-byte magic `SDEKART1` |
| 8 / 10 | Major/minor u16 = 1/0 |
| 12 / 14 / 16 / 18 | Width/height/stride/colour count u16 = 80/104/80/256 |
| 20 / 24 / 28 | Palette version / tile count / total bytes u32 |
| 32 / 36 | Payload/header CRC32 u32 |

The header CRC is computed with its field zeroed. Payload includes palette and all tiles. Each tile has a 16-byte header: `TILE` (4 bytes), width/height/stride/reserved (four u16), pixel CRC32 (u32); followed by 8,320 row-major indexed bytes. Tile address = `40 + 768 + tileIndex × 8336`. Cover references point to that tile header, length 8,336. Selected artwork is checked before drawing; a missing reference is `(0,0)` and gets a typographic fallback. Corruption should trigger a fallback while leaving library navigation available.

Indices 0–31 are reserved for the UI. The `v1.0` fixture duplicates its six colours at 32–37 for artwork and uses no per-cover palettes. The first 20-cover file is 167,528 bytes; it cannot be read wholesale into the SRAM staging area. Stream one validated tile or bounded chunks; keep front buffers owned by scanout.

**M2 Locked Extension (`SDEKART1` v1.1, ADR-006, 2026-12-01):** Each cover `TILE` carries its own 672-byte RGB888 palette (224 entries for indices `32–255`, offline median-cut + Floyd-Steinberg quantized, ~9.0 KB total per cover), swapped atomically with the frame via the double-buffered hardware palette. Preserve original cover aspect ratios inside `80×104` (stored width/height <= 80×104, no crop/stretch) and retain a firmware cover reuse key across Library <-> Details switches. Any P1 multi-cover grid view will use separate shared-palette thumbnails.

## Packed fonts

Accepted typography (10 October 2026): **Departure Mono 22 px for the SpectrumDeck wordmark**; **Tamzen 20 px bold headings, 14 px bold game titles, 12 px body/controls and 9 px nonessential micro labels**. Larger-text body uses Tamzen 14 px regular. Tamzen uses distinct native bitmap strikes; Departure Mono is baked from its exact 11 px outline grid at 2×. No runtime font rescaling. Seven selected atlases total 58,640 bytes and include original arrow icons, explicit metrics, source hashes and retained licences. The selected host assets and previews are implemented. Figma font application is pending font availability in its font service; the Moodboard records this choice. Physical Pocket legibility remains a hardware gate. Regenerate with `python tools/build_ui_fonts.py`, then `python tools/build_library_fixture.py`; FontTools and Pillow are required. The original Geist package below remains a rejected historical experiment; the selected package uses the same wire format.

Each `SDEKFNT1` file has its own direct 1-bit rasterization at 9, 10, 12, 14 or 18 logical pixels. No atlas scaling, fractional positioning or antialiasing is needed on-device. It contains 196 sorted codepoints: printable ASCII, printable Latin-1, four arrows and U+FFFD. Missing source glyphs visibly use `?`; U+FFFD is the only missing source glyph in this font. Unpackaged scripts also render that fallback. Preserved metadata remains available for desktop display.

Header is 48 bytes: magic (8), major/minor (u16 each); pixel size/line height/ascent/descent (u16 each); glyph count, record offset, bitmap offset, total bytes, payload CRC, header CRC, flags (seven u32). Header CRC field is at byte 40 and is zeroed for computation. Version 1.0 flags are zero.

Each glyph record is 24 bytes: codepoint/bitmap-relative offset/byte length (three u32), width/height/advance (three u16), bearing X/Y (two i16), row stride (u16). Bearing Y is the top relative to the baseline and is usually negative. Place glyph top-left at `(penX + bearingX, baselineY + bearingY)`, then advance pen X by the integer advance. Bitmap offset is relative to the bitmap section. Rows are `ceil(width/8)` bytes; bit 0 is leftmost; unused high bits in the final byte are zero. A space can have zero bitmap height but retains an advance. Binary search codepoints and use U+FFFD when missing. Clip the drawing destination even after validating source glyph bounds.

| Pixel size | Conservative line height | Binary bytes |
|---|---|---|
| 9 | 13 | 6,081 |
| 10 | 14 | 6,343 |
| 12 | 17 | 6,663 |
| 14 | 20 | 7,684 |
| 18 | 25 | 9,388 |

Total is 36,159 bytes, including record/header overhead. This is a packaged SD asset budget, not an allocation of supervisor RAM or M10K. Cache only needed glyphs/sizes under a measured RAM budget. The conservative font metrics reveal a layout difference from the Figma 12 px/16 px line treatment; use 17 px while qualifying body text, or explicitly validate tighter spacing with accents/descenders. Figma styles have not been changed by this work.

`atlas-proof.png` renders **decoded binary glyphs**, enlarged 2× with nearest-neighbour sampling for inspection. `library-native.png` renders a 320×240 fixture with the same glyph decoder; `library-preview.png` is its 3× inspection image. These are host output proofs, not FPGA screen captures. Inspect on the physical Pocket before approving sizes. Keep the supplied `OFL.txt` alongside distributed font binaries.

**M2 Locked Delivery Plan (ADR-007 & ADR-008, 2026-12-01):** Bake the static `Departure Mono 22 px` wordmark as a ~400 B 1-bit sprite instead of staging its 196-glyph atlas on-device, pin the 4 core `Tamzen` strikes (`12R`, `12B`, `14B`, `20B` ≈ `34 KB`) in SRAM staging (`9R`/`14R` optional later, minimal 1-bit rescue font in ROM), and add a build-time UI string-fit test, single-source UTF-8/Latin-1 folding (`?` fallback), and hardware pixel read-back verification.

## Publication and next integration

`fixtures/library-v1/publication.json` records generation, fixture status, file sizes and SHA-256. It is a host fixture inventory, not a completed publication protocol. It contains no third-party programs, ROMs, commercial cover scans, downloads or compatibility claims. The 20 fabricated titles include accents, a long title and a two-release game. Tests additionally exercise missing artwork.

Next: port bounded header/record/string reads to the supervisor and test against this oracle; implement SRAM indexed scanout/glyph expansion and guest-held startup; map catalog/art/font files to reviewed APF slots; add strict media parsers and exact-release launch qualification; then implement generation-directory publication, verified A/B manifests, overrides and Pocket Sync pack import. Preserve the last valid catalog on interrupted publication. CRC and SHA detect corruption, not publisher authenticity; provider/provenance validation is a separate desktop concern.
