# Pixel font comparison sources

These are research/implementation candidates, not installed system fonts or an applied Figma font decision.

- Departure Mono 1.500: official [release](https://github.com/rektdeckard/departure-mono/releases/tag/v1.500), archive `DepartureMono-1.500.zip`. Font by Helena Zhang, SIL OFL; retained font `LICENSE` is authoritative. The website repository's MIT licence concerns website source, not the font.
- Tamzen 1.11.6: official [tag](https://github.com/sunaku/tamzen-font/tree/Tamzen-1.11.6), archive from GitHub codeload. Font by Scott Fial/Suraj N. Kurapati; retain supplied `LICENSE`. Selected BDF bitmaps and matching TTFs are included; atlas comparison uses BDF pixels directly.
- Existing supplied Geist Pixel remains in `../geist-font/`, with its OFL notice.

Per-source file hashes, glyph coverage and candidate binary hashes are recorded in `design/typography/font-review/measurements.json`. Reproduction instructions and the decision rationale are in that folder's `REVIEW.md`.
