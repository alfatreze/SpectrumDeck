/* SPDX-License-Identifier: MIT
 * Streaming SDEKFNT1 font & SDEKART1 v1.0/v1.1 artwork loader into 256 KB SRAM staging.
 * Zero heap allocation; verifies CRC32 headers/tiles cleanly and degrades gracefully on fault.
 */
#ifndef SPECTRUMDECK_SD_FONT_ART_H
#define SPECTRUMDECK_SD_FONT_ART_H

#include "sd_gfx.h"

#include <stdbool.h>
#include <stdint.h>

enum {
    SD_SLOT_ARTWORK = 0x1001u,
    SD_SLOT_FONT_BASE = 0x1002u
};

typedef bool (*sd_slot_read_fn)(void *ctx, uint16_t slot, uint32_t offset, void *out, uint32_t len);

enum {
    SD_FONT_12R = 0u,
    SD_FONT_12B = 1u,
    SD_FONT_14B = 2u,
    SD_FONT_20B = 3u,
    SD_FONT_COUNT = 4u
};

typedef struct {
    uint32_t sram_addr;
    uint8_t width;
    uint8_t height;
    uint8_t advance;
    uint8_t stride;
    int8_t bx;
    int8_t by;
    uint8_t valid;
    uint8_t pad;
} sd_ascii_glyph;

typedef struct {
    bool valid;
    uint32_t sram_base;
    uint32_t record_off;
    uint32_t bitmap_off;
    uint32_t total_bytes;
    uint16_t size;
    uint16_t line_height;
    uint16_t ascent;
    uint16_t descent;
    uint16_t glyph_count;
    sd_ascii_glyph ascii[95];
} sd_font_slot;

typedef struct {
    sd_font_slot fonts[SD_FONT_COUNT];
    bool has_wordmark;
    bool has_fallback;
} sd_font_bank;

typedef struct {
    uint32_t codepoint;
    uint32_t sram_addr;
    uint16_t width;
    uint16_t height;
    uint16_t advance;
    int16_t bx;
    int16_t by;
    uint16_t stride;
} sd_glyph_info;

typedef struct {
    bool valid;
    uint16_t minor;
    uint32_t tile_count;
    uint32_t tile_stride;
    uint32_t total_bytes;
} sd_art_bank;

typedef struct {
    bool active;
    bool done;
    bool ok;
    uint8_t phase;
    uint16_t slot;
    uint16_t tw;
    uint16_t th;
    uint32_t art_offset;
    uint32_t art_bytes;
    uint32_t dst_sram_addr;
    uint32_t tile_crc;
    uint32_t crc;
    uint32_t cursor;
    uint32_t phase_off;
} sd_art_stream;

uint32_t sd_crc32_update(uint32_t crc, const uint8_t *p, uint32_t n);
uint32_t sd_crc32(const uint8_t *p, uint32_t n);

void sd_fonts_load_all(sd_font_bank *fb, sd_gfx *g, sd_slot_read_fn read_fn,
                       void *read_ctx, const uint8_t *fallback_charfont);
bool sd_font_lookup_glyph(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id,
                          uint32_t cp, sd_glyph_info *out);
uint16_t sd_font_measure_text(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id, const char *utf8);
void sd_font_draw_text(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id,
                       int16_t x, int16_t baseline, uint16_t max_w, uint8_t color, const char *utf8);
void sd_font_draw_wrapped(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id,
                          int16_t x, int16_t baseline, uint16_t max_w,
                          uint16_t line_step, uint8_t max_lines, uint8_t color, const char *utf8);

bool sd_art_mount(sd_art_bank *ab, sd_slot_read_fn read_fn, void *read_ctx, uint16_t slot);
bool sd_art_stream_begin(sd_art_stream *st, const sd_art_bank *ab, uint16_t slot,
                         uint32_t art_offset, uint32_t art_bytes, uint32_t dst_sram_addr);
bool sd_art_stream_step(sd_art_stream *st, const sd_art_bank *ab, sd_gfx *g,
                        sd_slot_read_fn read_fn, void *read_ctx,
                        uint8_t out_pal672[672], uint8_t max_chunks);
bool sd_art_load_cover(const sd_art_bank *ab, sd_gfx *g, sd_slot_read_fn read_fn,
                       void *read_ctx, uint16_t slot, uint32_t art_offset, uint32_t art_bytes,
                       uint8_t out_pal672[672], uint16_t *out_w, uint16_t *out_h);

#endif
