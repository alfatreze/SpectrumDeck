/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_TITLES_H
#define SPECTRUMDECK_DIAGNOSTIC_TITLES_H
#include "catalog_reader.h"
#define SD_DIAGNOSTIC_TITLE_COLUMNS 38
typedef struct {
 uint8_t glyph[SD_CATALOG_PAGE_ROWS][SD_DIAGNOSTIC_TITLE_COLUMNS];
 uint8_t count;
} sd_diagnostic_titles;
/* Bounded conversion of a published, exclusively owned page. Full source
 * strings must terminate within256 bytes and be valid UTF-8, including beyond
 * the visible prefix. Printable ASCII/Latin-1 retain one-byte glyph IDs;
 * unsupported/control scalars use '?'. More than38 scalars ends with '~'.
 * Unused cells are spaces; count publishes after all rows validate. Failure
 * clears output, except null/overlapping buffers are rejected without writes.
 * No renderer MMIO/CDC, Unicode normalization or metadata mutation. */
bool sd_diagnostic_titles_pack(const sd_catalog_page *,sd_diagnostic_titles *);
/* Incremental conversion reads at most byte_budget source bytes per step.
 * Caller owns an immutable page and disjoint output for the conversion lifetime.
 * Output count stays zero until all rows validate; cancel by discarding cursor.
 * Begin/failure clearing touches at most190 glyph cells. */
typedef struct {
 const sd_catalog_page *page;
 sd_diagnostic_titles *out;
 uint32_t codepoint,minimum;
 uint16_t position,columns;
 uint8_t row,rows,remaining;
 bool active,failed;
} sd_diagnostic_title_cursor;
typedef enum {SD_TITLES_INVALID,SD_TITLES_PENDING,SD_TITLES_READY} sd_diagnostic_title_result;
bool sd_diagnostic_titles_begin(sd_diagnostic_title_cursor *,const sd_catalog_page *,sd_diagnostic_titles *);
sd_diagnostic_title_result sd_diagnostic_titles_step(sd_diagnostic_title_cursor *,uint32_t byte_budget);
#endif
