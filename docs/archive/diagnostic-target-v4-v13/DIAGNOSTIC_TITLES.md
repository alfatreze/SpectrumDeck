# Diagnostic title rows

13 October 2026. Bounded CPU conversion preparation for the standalone
five-row diagnostic page. This does not change the status presentation ABI or
instantiate title display hardware.

`diagnostic_titles.c/.h` converts an exclusively owned published catalog page
into five rows of38 one-byte glyph IDs plus a published count:191 bytes total.
The future8×16 cell layout gives304 pixels per line, fitting x=8..311 of the
320-pixel diagnostic raster. Caller must supply the READY page and retain
ownership through conversion; this pure function does not know application
state or retain parser pointers. Output/source overlap and null pointers are
rejected without writes. Other invalid input clears output to spaces/count0.
Count is assigned only after every requested row validates; a malformed last
row cannot publish the preceding rows as a successful page.

All source strings must terminate within their256-byte arrays and have valid
UTF-8, including the portion beyond the visible prefix. Reject continuation
leads, overlong forms, surrogate values, values beyond U+10FFFF and truncation.
Printable ASCII and Latin-1 preserve their byte glyph ID, including Café's é.
Control scalars and unpackaged scripts become `?`, one cell per Unicode scalar.
No normalization, metadata rewrite or glyph rescaling is performed. Exactly38
scalars fit; longer titles show their first37 cells and `~`. This marker is a
diagnostic clipping indicator, not a product typography/ellipsis decision.
Unused rows/cells are spaces. The function scans at most5×256 source bytes and
clears/fills at most190 cells; it does not wait for storage or a renderer.

`test_diagnostic_titles.py` runs host ASan/UBSan goldens across every valid
nonzero Unicode scalar, all256 source prefix lengths, malformed UTF-8 after
the visible prefix, multibyte/NUL boundary cases, absent terminators, five-row
failure/publication, alias rejection and input immutability. The deliberate
`--tail-negative` variant accepts an invalid lead beyond the visible width;
the full-tail observer fails as expected. RV32I conversion frame48 bytes
includes inlined helpers, with no page-sized stack scratch buffer.

Evidence: `research/companion/diagnostic-target/titles-results.json` and
`titles-negative-results.json`; generated source/fixture/logs are preserved in
`build/diagnostic-titles-test` and `diagnostic-titles-negative`. This is a host
codec proof and RV32I compilation, not linked native conversion cost, actual
title pixels, text-bank ownership/CDC or device qualification.

The current status display has an ASCII-only1536-byte glyph-row ROM. A future
title renderer must explicitly provide the full256×12 row address space,
generated from the CRC-checked packaged Tamzen atlas and retaining its license.
Do not connect Latin-1 IDs to the existing ASCII-only memory. A coherent text
snapshot or owned bank must keep title content, row count and selection stable
through frame consumption and acknowledgement. That publication interface,
registered read latency, resource/clock/physical checks and native Pico/APF/
title-pixel oracle remain next. No production MMIO/slot allocation or frozen
source mutation is introduced by this converter.
