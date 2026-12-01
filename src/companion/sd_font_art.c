/* SPDX-License-Identifier: MIT
 * Streaming SDEKFNT1 font & SDEKART1 v1.0/v1.1 artwork loader into 256 KB SRAM staging.
 */
#include "sd_font_art.h"
#include "sd_mem.h"
#include "text_fold.h"
#include "wordmark_sprite.h"

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

uint32_t sd_crc32_update(uint32_t crc, const uint8_t *p, uint32_t n) {
    for (uint32_t i = 0u; i < n; i++) {
        crc ^= p[i];
        for (uint32_t b = 0u; b < 8u; b++) {
            crc = (crc >> 1) ^ ((0u - (crc & 1u)) & 0xEDB88320u);
        }
    }
    return crc;
}

uint32_t sd_crc32(const uint8_t *p, uint32_t n) {
    return sd_crc32_update(0xFFFFFFFFu, p, n) ^ 0xFFFFFFFFu;
}

static void upload_fallback_glyphs(sd_gfx *g, const uint8_t *charfont) {
    uint8_t buf[96u * 8u];
    for (uint32_t i = 0u; i < sizeof(buf); i++) {
        /* charfontb.h is already LSB-first (bit 0 = leftmost pixel). */
        buf[i] = charfont ? charfont[i] : 0x55u;
    }
    sd_gfx_sram_write(g, SD_SRAM_FALLBACK_ADDR, buf, sizeof(buf));
}

static bool load_one_font(sd_font_slot *slot, sd_gfx *g, sd_slot_read_fn read_fn,
                          void *read_ctx, uint16_t apf_slot, uint32_t sram_cursor,
                          uint32_t sram_limit, uint32_t *next_cursor) {
    uint8_t hdr[48];
    uint8_t hdr_zeroed[48];
    uint8_t chunk[256];

    sd_memset(slot, 0u, sizeof(*slot));
    if (!read_fn || !read_fn(read_ctx, apf_slot, 0u, hdr, sizeof(hdr))) {
        return false;
    }
    if (sd_memcmp(hdr, "SDEKFNT1", 8u) != 0) {
        return false;
    }
    uint16_t major = rd_u16(hdr + 8);
    uint16_t minor = rd_u16(hdr + 10);
    uint16_t size = rd_u16(hdr + 12);
    uint16_t line_h = rd_u16(hdr + 14);
    uint16_t ascent = rd_u16(hdr + 16);
    uint16_t descent = rd_u16(hdr + 18);
    uint32_t count = rd_u32(hdr + 20);
    uint32_t rec_off = rd_u32(hdr + 24);
    uint32_t bmp_off = rd_u32(hdr + 28);
    uint32_t total = rd_u32(hdr + 32);
    uint32_t payload_crc = rd_u32(hdr + 36);
    uint32_t header_crc = rd_u32(hdr + 40);
    uint32_t flags = rd_u32(hdr + 44);

    if (major != 1u || minor != 0u || flags != 0u ||
        rec_off != 48u || count == 0u || count > 2048u ||
        bmp_off != rec_off + count * 24u || total < bmp_off ||
        (uint32_t)(ascent + descent) != (uint32_t)line_h) {
        return false;
    }
    if (total > sram_limit - sram_cursor) {
        return false;
    }
    sd_memcpy(hdr_zeroed, hdr, sizeof(hdr));
    sd_memset(hdr_zeroed + 40, 0u, 4u);
    if (sd_crc32(hdr_zeroed, sizeof(hdr_zeroed)) != header_crc) {
        return false;
    }

    if (!sd_gfx_sram_write(g, sram_cursor, hdr, sizeof(hdr))) {
        return false;
    }
    uint32_t crc = 0xFFFFFFFFu;
    uint32_t off = sizeof(hdr);
    while (off < total) {
        uint32_t n = total - off;
        if (n > sizeof(chunk)) {
            n = sizeof(chunk);
        }
        if (!read_fn(read_ctx, apf_slot, off, chunk, n)) {
            return false;
        }
        crc = sd_crc32_update(crc, chunk, n);
        if (!sd_gfx_sram_write(g, sram_cursor + off, chunk, n)) {
            return false;
        }
        off += n;
    }
    if ((crc ^ 0xFFFFFFFFu) != payload_crc) {
        return false;
    }

    slot->valid = true;
    slot->sram_base = sram_cursor;
    slot->record_off = rec_off;
    slot->bitmap_off = bmp_off;
    slot->total_bytes = total;
    slot->size = size;
    slot->line_height = line_h;
    slot->ascent = ascent;
    slot->descent = descent;
    slot->glyph_count = (uint16_t)count;
    *next_cursor = (sram_cursor + total + 3u) & ~3u;
    return true;
}

void sd_fonts_load_all(sd_font_bank *fb, sd_gfx *g, sd_slot_read_fn read_fn,
                       void *read_ctx, const uint8_t *fallback_charfont) {
    if (!fb || !g) {
        return;
    }
    sd_memset(fb, 0u, sizeof(*fb));
    if (sd_gfx_sram_write(g, SD_SRAM_WORDMARK_ADDR, sd_wordmark_bitmap, SD_WORDMARK_BYTES)) {
        fb->has_wordmark = true;
    }
    upload_fallback_glyphs(g, fallback_charfont);
    fb->has_fallback = true;

    uint32_t cursor = SD_SRAM_FONTS_BASE;
    for (uint32_t i = 0u; i < SD_FONT_COUNT; i++) {
        uint32_t next = cursor;
        if (load_one_font(&fb->fonts[i], g, read_fn, read_ctx,
                          (uint16_t)(SD_SLOT_FONT_BASE + i),
                          cursor, SD_SRAM_FONTS_LIMIT, &next)) {
            cursor = next;
        }
    }
}

static bool read_glyph_record(sd_gfx *g, const sd_font_slot *slot, uint16_t idx,
                              uint8_t rec[24]) {
    uint32_t addr = slot->sram_base + slot->record_off + (uint32_t)idx * 24u;
    return sd_gfx_sram_read(g, addr, rec, 24u);
}

static void fill_glyph_from_rec(const sd_font_slot *slot, const uint8_t rec[24], sd_glyph_info *out) {
    out->codepoint = rd_u32(rec + 0);
    out->sram_addr = slot->sram_base + slot->bitmap_off + rd_u32(rec + 4);
    out->width = rd_u16(rec + 12);
    out->height = rd_u16(rec + 14);
    out->advance = rd_u16(rec + 16);
    out->bx = (int16_t)rd_u16(rec + 18);
    out->by = (int16_t)rd_u16(rec + 20);
    out->stride = rd_u16(rec + 22);
}

bool sd_font_lookup_glyph(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id,
                          uint32_t cp, sd_glyph_info *out) {
    if (!fb || !g || !out || font_id >= SD_FONT_COUNT) {
        return false;
    }
    const sd_font_slot *slot = &fb->fonts[font_id];
    if (!slot->valid) {
        uint32_t ch = (cp >= 0x20u && cp <= 0x7Fu) ? cp : (uint32_t)'?';
        out->codepoint = ch;
        out->sram_addr = SD_SRAM_FALLBACK_ADDR + (ch - 0x20u) * 8u;
        out->width = 8u;
        out->height = 8u;
        out->advance = 8u;
        out->bx = 0;
        out->by = -7;
        out->stride = 1u;
        return fb->has_fallback;
    }

    uint8_t rec[24];
    if (cp >= 0x20u && cp <= 0x7Eu) {
        uint16_t direct = (uint16_t)(cp - 0x20u);
        if (direct < slot->glyph_count && read_glyph_record(g, slot, direct, rec) && rd_u32(rec) == cp) {
            fill_glyph_from_rec(slot, rec, out);
            return true;
        }
    }

    uint32_t lo = 0u;
    uint32_t hi = slot->glyph_count;
    while (lo < hi) {
        uint32_t mid = lo + (hi - lo) / 2u;
        if (!read_glyph_record(g, slot, (uint16_t)mid, rec)) {
            return false;
        }
        uint32_t mcp = rd_u32(rec);
        if (mcp == cp) {
            fill_glyph_from_rec(slot, rec, out);
            return true;
        }
        if (mcp < cp) {
            lo = mid + 1u;
        } else {
            hi = mid;
        }
    }

    /* Fall back to U+FFFD (stored last in SDEKFNT1), or '?' */
    if (cp != 0xFFFDu) {
        return sd_font_lookup_glyph(fb, g, font_id, 0xFFFDu, out);
    }
    if (cp != (uint32_t)'?') {
        return sd_font_lookup_glyph(fb, g, font_id, (uint32_t)'?', out);
    }
    return false;
}

uint16_t sd_font_measure_text(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id, const char *utf8) {
    if (!utf8) {
        return 0u;
    }
    sd_text_cursor cur;
    sd_text_cursor_init(&cur, utf8);
    uint32_t total = 0u;
    uint32_t cp = 0u;
    sd_glyph_info gi;
    while (sd_text_cursor_next(&cur, &cp)) {
        if (sd_font_lookup_glyph(fb, g, font_id, cp, &gi)) {
            total += gi.advance;
        }
    }
    return total > 65535u ? 65535u : (uint16_t)total;
}

void sd_font_draw_text(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id,
                       int16_t x, int16_t baseline, uint16_t max_w, uint8_t color, const char *utf8) {
    if (!fb || !g || !utf8) {
        return;
    }
    uint16_t full_w = sd_font_measure_text(fb, g, font_id, utf8);
    bool ellipsize = (max_w > 0u && full_w > max_w);
    uint16_t dot_w = 0u;
    sd_glyph_info dot_gi;
    if (ellipsize && sd_font_lookup_glyph(fb, g, font_id, (uint32_t)'.', &dot_gi)) {
        dot_w = (uint16_t)(dot_gi.advance * 3u);
    }
    uint16_t limit_w = ellipsize ? (max_w > dot_w ? (uint16_t)(max_w - dot_w) : 0u) : max_w;

    sd_text_cursor cur;
    sd_text_cursor_init(&cur, utf8);
    int32_t pen_x = x;
    uint16_t used_w = 0u;
    uint32_t cp = 0u;
    while (sd_text_cursor_next(&cur, &cp)) {
        sd_glyph_info gi;
        if (!sd_font_lookup_glyph(fb, g, font_id, cp, &gi)) {
            continue;
        }
        if (max_w > 0u && used_w + gi.advance > limit_w) {
            break;
        }
        if (gi.width > 0u && gi.height > 0u) {
            int32_t gx = pen_x + gi.bx;
            int32_t gy = (int32_t)baseline + gi.by;
            if (gx >= 0 && gy >= 0 && gx < (int32_t)SD_GFX_WIDTH && gy < (int32_t)SD_GFX_HEIGHT) {
                sd_gfx_expand_mono(g, (uint16_t)gx, (uint16_t)gy, gi.width, gi.height,
                                   gi.sram_addr, gi.stride, (uint32_t)gi.stride * gi.height, color);
            }
        }
        pen_x += gi.advance;
        used_w = (uint16_t)(used_w + gi.advance);
    }
    if (ellipsize && max_w >= dot_w) {
        for (uint32_t i = 0u; i < 3u; i++) {
            if (dot_gi.width > 0u && dot_gi.height > 0u) {
                int32_t gx = pen_x + dot_gi.bx;
                int32_t gy = (int32_t)baseline + dot_gi.by;
                if (gx >= 0 && gy >= 0 && gx < (int32_t)SD_GFX_WIDTH && gy < (int32_t)SD_GFX_HEIGHT) {
                    sd_gfx_expand_mono(g, (uint16_t)gx, (uint16_t)gy, dot_gi.width, dot_gi.height,
                                       dot_gi.sram_addr, dot_gi.stride,
                                       (uint32_t)dot_gi.stride * dot_gi.height, color);
                }
            }
            pen_x += dot_gi.advance;
        }
    }
}

void sd_font_draw_wrapped(const sd_font_bank *fb, sd_gfx *g, uint8_t font_id,
                          int16_t x, int16_t baseline, uint16_t max_w,
                          uint16_t line_step, uint8_t max_lines, uint8_t color, const char *utf8) {
    if (!fb || !g || !utf8 || max_lines == 0u || max_w == 0u) {
        return;
    }
    char line_buf[96];
    const char *p = utf8;
    for (uint8_t li = 0u; li < max_lines && *p != '\0'; li++) {
        while (*p == ' ') {
            p++;
        }
        if (*p == '\0') {
            break;
        }
        if (li + 1u == max_lines) {
            sd_font_draw_text(fb, g, font_id, x, (int16_t)(baseline + li * line_step), max_w, color, p);
            break;
        }
        const char *best_end = p;
        const char *scan = p;
        while (*scan != '\0') {
            while (*scan != '\0' && *scan != ' ') {
                scan++;
            }
            size_t seg_len = (size_t)(scan - p);
            if (seg_len >= sizeof(line_buf)) {
                break;
            }
            sd_memcpy(line_buf, p, seg_len);
            line_buf[seg_len] = '\0';
            if (sd_font_measure_text(fb, g, font_id, line_buf) <= max_w || best_end == p) {
                best_end = scan;
            } else {
                break;
            }
            if (*scan == ' ') {
                scan++;
            }
        }
        size_t out_len = (size_t)(best_end - p);
        if (out_len >= sizeof(line_buf)) {
            out_len = sizeof(line_buf) - 1u;
        }
        sd_memcpy(line_buf, p, out_len);
        line_buf[out_len] = '\0';
        sd_font_draw_text(fb, g, font_id, x, (int16_t)(baseline + li * line_step), max_w, color, line_buf);
        p = best_end;
    }
}

bool sd_art_mount(sd_art_bank *ab, sd_slot_read_fn read_fn, void *read_ctx, uint16_t slot) {
    uint8_t hdr[40];
    uint8_t hdr_zeroed[40];

    if (!ab) {
        return false;
    }
    sd_memset(ab, 0u, sizeof(*ab));
    if (!read_fn || !read_fn(read_ctx, slot, 0u, hdr, sizeof(hdr))) {
        return false;
    }
    if (sd_memcmp(hdr, "SDEKART1", 8u) != 0) {
        return false;
    }
    uint16_t major = rd_u16(hdr + 8);
    uint16_t minor = rd_u16(hdr + 10);
    uint16_t w = rd_u16(hdr + 12);
    uint16_t h = rd_u16(hdr + 14);
    uint16_t stride = rd_u16(hdr + 16);
    uint16_t colors = rd_u16(hdr + 18);
    uint32_t pv = rd_u32(hdr + 20);
    uint32_t count = rd_u32(hdr + 24);
    uint32_t total = rd_u32(hdr + 28);
    uint32_t header_crc = rd_u32(hdr + 36);

    if (major != 1u || w != 80u || h != 104u || stride != 80u || colors != 256u) {
        return false;
    }
    if (!((minor == 0u && pv == 1u) || (minor == 1u && pv == 2u))) {
        return false;
    }
    uint32_t tile_stride = (minor == 1u) ? (16u + 672u + 8320u) : (16u + 8320u);
    if (count > 100000u || total != 40u + 768u + count * tile_stride) {
        return false;
    }
    sd_memcpy(hdr_zeroed, hdr, sizeof(hdr));
    sd_memset(hdr_zeroed + 36, 0u, 4u);
    if (sd_crc32(hdr_zeroed, sizeof(hdr_zeroed)) != header_crc) {
        return false;
    }

    ab->valid = true;
    ab->minor = minor;
    ab->tile_count = count;
    ab->tile_stride = tile_stride;
    ab->total_bytes = total;
    return true;
}

bool sd_art_load_cover(const sd_art_bank *ab, sd_gfx *g, sd_slot_read_fn read_fn,
                       void *read_ctx, uint16_t slot, uint32_t art_offset, uint32_t art_bytes,
                       uint8_t out_pal672[672], uint16_t *out_w, uint16_t *out_h) {
    uint8_t thdr[16];
    uint8_t chunk[256];

    if (!ab || !ab->valid || !g || !read_fn || !out_pal672 || !out_w || !out_h) {
        return false;
    }
    if (art_bytes != ab->tile_stride || art_offset < 40u + 768u ||
        art_bytes > ab->total_bytes || art_offset > ab->total_bytes - art_bytes ||
        ((art_offset - (40u + 768u)) % ab->tile_stride) != 0u) {
        return false;
    }
    if (!read_fn(read_ctx, slot, art_offset, thdr, sizeof(thdr))) {
        return false;
    }
    if (sd_memcmp(thdr, "TILE", 4u) != 0) {
        return false;
    }
    uint16_t tw = rd_u16(thdr + 4);
    uint16_t th = rd_u16(thdr + 6);
    uint16_t ts = rd_u16(thdr + 8);
    uint16_t flags = rd_u16(thdr + 10);
    uint32_t tile_crc = rd_u32(thdr + 12);

    if (ab->minor == 0u) {
        if (tw != 80u || th != 104u || ts != 80u || flags != 0u) {
            return false;
        }
        sd_memset(out_pal672, 0u, 672u);
    } else {
        if (tw < 1u || tw > 80u || th < 1u || th > 104u || ts != tw || flags != 1u) {
            return false;
        }
    }

    uint32_t crc = 0xFFFFFFFFu;
    uint32_t cursor = art_offset + sizeof(thdr);

    if (ab->minor == 1u) {
        uint32_t got = 0u;
        while (got < 672u) {
            uint32_t n = 672u - got;
            if (n > sizeof(chunk)) {
                n = sizeof(chunk);
            }
            if (!read_fn(read_ctx, slot, cursor + got, out_pal672 + got, n)) {
                return false;
            }
            crc = sd_crc32_update(crc, out_pal672 + got, n);
            got += n;
        }
        cursor += 672u;
    }

    uint32_t pix_bytes = (uint32_t)tw * (uint32_t)th;
    uint32_t off = 0u;
    while (off < 8320u) {
        uint32_t n = 8320u - off;
        if (n > sizeof(chunk)) {
            n = sizeof(chunk);
        }
        if (!read_fn(read_ctx, slot, cursor + off, chunk, n)) {
            return false;
        }
        crc = sd_crc32_update(crc, chunk, n);
        if (off < pix_bytes) {
            uint32_t active = pix_bytes - off;
            if (active > n) {
                active = n;
            }
            if (ab->minor == 1u) {
                for (uint32_t i = 0u; i < active; i++) {
                    if (chunk[i] < 32u) {
                        return false;
                    }
                }
            }
            if (!sd_gfx_sram_write(g, SD_SRAM_COVER_ADDR + off, chunk, active)) {
                return false;
            }
        }
        off += n;
    }

    if ((crc ^ 0xFFFFFFFFu) != tile_crc) {
        return false;
    }
    *out_w = tw;
    *out_h = th;
    return true;
}
