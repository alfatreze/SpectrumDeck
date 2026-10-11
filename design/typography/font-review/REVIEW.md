# SpectrumDeck pixel font investigation — 10 October 2026

Recommendation: use **Tamzen 20 px bold headings, 14 px bold title rows, 12 px body/footer text**, with 14 px regular body text in a larger-text layout. Keep 9 px for optional labels only. Departure Mono at 11/22 px is a clean alternative if a single font design and broader symbol coverage are preferred. The previous Geist 9/10/12/14/18 px atlas is rejected for the Pocket UI.

Open [the comparison](index.html), [three library screens](library-comparison.png), [glyph proof](font-comparison.png) or [Geist size ladder](geist-size-ladder.png). Images are host-generated proofs of packed glyphs; they are not device captures. All measurements are in [measurements.json](measurements.json).

## Why Geist looked wrong

The supplied Geist Pixel Square has a 1,000-unit em. Its 3,582 ASCII outline points all lie on a 38-unit grid. The most common outline step is 38 units (10,621 occurrences across mapped glyphs), followed by 76 units. `H` is 722 units high = 19 grid cells; a vertical stem is 76 units = two cells.

To preserve that grid, the dominant native em size is **1000/38 = 26.315789 px**. Its integer cell scale ladder is approximately 26.316, 52.632, 78.947 px, and so on. These fractional em sizes can be baked offline into integer pixel glyphs; they are not fractional positioning or runtime bitmap scaling. Integer font sizes 26/53 px are approximations and need their own proof.

At 9/10/12/14/18 px, one design cell becomes 0.342/0.380/0.456/0.532/0.684 screen pixels. Narrow features disappear or receive unequal widths. Rounding advances cannot recover the lost shapes. A half-size at ≈13.158 px preserves some two-cell stems but still loses one-cell details. There is no faithful 9–18 px ladder for this supplied design. 24–28 px looks substantially more stable in the sample, but the native 19 px capitals and roughly 15–18 px advances are too large for dense 320×240 body/title text.

This is the dominant grid rather than a universal guarantee. Across 18,472 mapped outline points, 234 are off the 38-unit grid. Some extended/accents include half-cell placements or small offsets. For example, Å includes an x coordinate of 323 = 8.5 cells. The exact-grid rasterizer rejects those rather than silently claiming every glyph is aligned. A faithful branded wordmark could be separately baked at the native ASCII scale, but that does not solve the library's small text needs.

Tested Geist em sizes: 9, 10, 12, 14, 18, 20, 24, 26, 26.315789, 27, 28 and 32 px, comparing antialiased references with direct monochrome output. The earlier atlas chose a visual type ramp before checking the actual font grid. That sizing decision was incorrect.

The [Geist repository](https://github.com/vercel/geist-font) describes Pixel as a display font. The [Vercel introduction](https://vercel.com/blog/introducing-geist-pixel) explains its grid construction; neither specifies this measured monochrome size ladder. The 26.315789 result is derived from the supplied font, not a quoted publisher recommendation. It applies to **Square**; Circle/Triangle/Grid/Line have different shapes and have not been qualified here.

## Alternative 1: Departure Mono 1.500

The [author's release](https://github.com/rektdeckard/departure-mono/releases/tag/v1.500) prescribes sizes in multiples of 11 px. The supplied OTF uses a 550-unit em and 50-unit outline cells: exactly one pixel per cell at 11 px. Native capitals are eight pixels high; advance is seven pixels; line metrics are 11 px ascent + 3 px descent. This gives useful 11 px small text and 22 px headings without inventing intermediate sizes.

The tested 196-codepoint repertoire includes all packaged Latin-1 characters and four arrows; U+FFFD uses the visible `?` fallback. In the proof, 0/O, 1/I and I/l have distinct bitmaps. These are useful properties for filenames, key mappings and ambiguous game titles, not a claim of universal readability.

There is a rasterizer issue as well as a sizing issue. Independently rasterizing this outline with default FreeType/Pillow hinting at 11/22 px gave exact double-size canvas/metrics/bitmaps for only 158 of 194 nonempty packaged glyphs. Hinting and bounds affected descenders and some symbols. The comparison therefore maps the original axis-aligned outline cells directly to pixels without hinting, and pre-bakes the heading as an exact 2× nearest-neighbour expansion of those cells. Firmware still reads distinct files and performs no scaling. Tests verify all 196 packaged glyphs preserve this doubling, including signed bearings and advances.

Grid-derived atlas sizes: 6,277 bytes at 11 px and 10,556 bytes at 22 px, total 16,833. SIL OFL font licence is retained with the source. The website's MIT licence is a separate licence for website code.

Tradeoff: the 11 px text has a six-pixel x-height and feels smaller than the original intended 14 px title treatment; its next faithful size is 22 px. Hierarchy must come from spacing, focus and colour or a reduced-row larger-text layout. Do not select 14/16/18 px in Figma and expect a faithful device raster of this font.

## Alternative 2: Tamzen 1.11.6 — preferred

The [font's source repository](https://github.com/sunaku/tamzen-font/tree/Tamzen-1.11.6) provides separately designed bitmap faces. Tested directly from BDF: 5×9 regular, 6×12 regular, 7×14 regular, 7×14 bold and 10×20 bold. The first number is the advance/cell width, the second is the native line height. Each glyph's source pixels, bearings and advance survive atlas encoding/decoding exactly; no outline hinting or thresholding is involved.

This gives a practical SpectrumDeck hierarchy:

| Role | Face | Native use |
|---|---|---|
| Wordmark / screen heading | 10×20 bold | 20 px line height; 10 px advance |
| Game title / selected action | 7×14 bold | 14 px line height; 7 px advance |
| Details / labels / footer | 6×12 regular | 12 px line height; 6 px advance |
| Larger-text body | 7×14 regular | 14 px line height; reduce content density |
| Nonessential micro labels | 5×9 regular | 9 px line height; do not put essential instructions here |

The selected regular body, bold title and bold heading files total **27,192 bytes** (7,104 + 7,496 + 12,592). Including the optional 14 px regular face gives 34,688 bytes. Each face also has integer-multiple enlargement available, but 9/12/14/20 are distinct designs rather than a scalable outline ladder.

Common accents é/ñ/ç and £ are present in the tested faces. Several less common Latin-1 symbols and all four arrows are absent; source fallback is explicit in the proof and measurements. A production Tamzen option should draw directional arrows as separate original UI icons and retain a visible fallback for unsupported text. It must not silently label missing symbols as supported. 0/O, 1/I and I/l are distinct in the tested 12 px regular and 14 px bold faces.

Tamzen is closer to the compact, rectangular screen typography associated with the Spectrum while retaining a usable lowercase body face. That visual assessment is an inference from the proofs, not a historical claim about the manuals' typeface. The source licence grants use/copy/modify/distribute and is retained verbatim; it is not labelled OFL or MIT.

## Reproduce and test

Requires Python 3.11+, Pillow, FontTools. This run used Pillow as recorded in the measurements and FontTools 4.66.1 installed in a temporary directory; no system font installation was needed.

```sh
PYTHONPATH=/tmp/spectrumdeck-font-research-deps python3 tools/review_pixel_fonts.py
PYTHONPATH=/tmp/spectrumdeck-font-research-deps python3 -m unittest discover \
  -s tests -p test_pixel_font_review.py -v
python3 -m unittest discover -s tests -p test_companion_assets.py
```

Five new tests pass: measured Geist ASCII grid/off-grid limits; every Tamzen source bitmap preserved; native Departure cells and exact double-size pixels/metrics; distinct ambiguous character pairs; rejection of off-grid outlines. All 13 existing asset tests also pass. Binary CRC/bounds checks are exercised through the existing atlas decoder. The regenerated specimens reserve enough vertical space for larger glyphs and descenders.

## Physical review still required

Method: native 320×240 host rendering plus integer enlargement, high-contrast cream/black and focus inversion; no new contrast/compliance claim is made. The scope is font legibility for a controller-operated embedded display, informed by the accessibility skill. Existing palette contrast evidence is in `design/contrast-report.json`. Host inspection cannot establish WCAG conformance or Pocket reading comfort.

On Pocket, compare 12 px versus 14 px body text at normal viewing distance, confirm accents/descenders are unclipped, test 0/O/1/I/l and long filenames, and confirm normal/selected/disabled treatments in every supported scaler mode. Essential text must remain available in a larger-text layout. Do not interpolate the canvas or glyphs to fit a screen; display accepted glyphs at integer positions and approved cell scales.

Figma shared styles and the existing historical fixture have not been rewritten. This work provides a concrete replacement proposal and binaries for review, rather than silently treating a candidate as the accepted design system.


## Accepted pairing

Accepted typography (10 October 2026): **Departure Mono 22 px for the SpectrumDeck wordmark**; **Tamzen 20 px bold headings, 14 px bold game titles, 12 px body/controls and 9 px nonessential micro labels**. Larger-text body uses Tamzen 14 px regular. Tamzen uses distinct native bitmap strikes; Departure Mono is baked from its exact 11 px outline grid at 2×. No runtime font rescaling. Seven selected atlases total 58,640 bytes and include original arrow icons, explicit metrics, source hashes and retained licences. The selected host assets and previews are implemented. Figma font application is pending font availability in its font service; the Moodboard records this choice. Physical Pocket legibility remains a hardware gate.

[Selected preview](index.html) · [Editable fonts and Figma application](../editable-fonts/README.md). The all-Tamzen and all-Departure samples remain historical comparisons. Three additional tests check selected roles, hashes and pixel parity between editable Tamzen outlines and native atlas glyphs.
