/* SPDX-License-Identifier: MIT
 * Hardware graphics driver for the 0x7000_0000 256 KB Async SRAM subsystem.
 * Hardware-independent via sd_gfx_ops so all logic runs unmodified on host & RV32.
 */
#ifndef SPECTRUMDECK_SD_GFX_H
#define SPECTRUMDECK_SD_GFX_H

#include <stdbool.h>
#include <stdint.h>

enum {
    SD_GFX_WIDTH = 320u,
    SD_GFX_HEIGHT = 288u,
    SD_GFX_OVERLAY_HEIGHT = 240u,
    SD_GFX_RING_CAP = 64u,
    SD_GFX_SIGNATURE = 0x53444731u, /* "SDG1" */
    SD_GFX_VERSION = 0x00010000u,
    SD_GFX_BUF_BACK = 0xFFu
};

enum {
    SD_GFX_REG_SIGNATURE = 0x00u,
    SD_GFX_REG_VERSION = 0x04u,
    SD_GFX_REG_STATUS = 0x08u,
    SD_GFX_REG_ERROR = 0x0Cu,
    SD_GFX_REG_RING_BASE = 0x10u,
    SD_GFX_REG_RING_COUNT = 0x14u,
    SD_GFX_REG_PRODUCER = 0x18u,
    SD_GFX_REG_CONSUMER = 0x1Cu,
    SD_GFX_REG_DOORBELL = 0x20u,
    SD_GFX_REG_PRESENT_REQ = 0x24u,
    SD_GFX_REG_COMPLETED_GEN = 0x28u,
    SD_GFX_REG_FRONT_SEL = 0x2Cu,
    SD_GFX_REG_UNDERFLOW = 0x30u,
    SD_GFX_REG_REQ_MODE = 0x34u,
    SD_GFX_REG_COMMITTED_MODE = 0x38u,
    SD_GFX_REG_SRAM_ADDR = 0x40u,
    SD_GFX_REG_SRAM_DATA16 = 0x44u,
    SD_GFX_REG_SRAM_DATA8 = 0x48u,
    SD_GFX_REG_FRAME_COUNTER = 0x4Cu,
    SD_GFX_REG_SCANOUT_STATUS = 0x50u
};

enum {
    SD_GFX_STATUS_BUSY = 1u << 0,
    SD_GFX_STATUS_RING_NONEMPTY = 1u << 1,
    SD_GFX_STATUS_FRONT_BUF = 1u << 2,
    SD_GFX_STATUS_FRONT_PAL = 1u << 3,
    SD_GFX_STATUS_VBL = 1u << 4,
    SD_GFX_STATUS_PRESENT_PEND = 1u << 5,
    SD_GFX_STATUS_ERR = 1u << 6,
    SD_GFX_STATUS_FRONT_FAULT = 1u << 7
};

enum {
    SD_GFX_OP_FILL_RECT = 1u,
    SD_GFX_OP_BLIT_INDEXED = 2u,
    SD_GFX_OP_EXPAND_MONO = 3u
};

enum {
    SD_GFX_MASK_RETAIN = 0u,
    SD_GFX_MASK_SET = 1u,
    SD_GFX_MASK_CLEAR = 2u
};

enum {
    SD_GFX_MODE_GUEST = 0u,
    SD_GFX_MODE_LIBRARY = 1u,
    SD_GFX_MODE_OVERLAY = 2u
};

enum {
    SD_SRAM_STAGE_BASE = 0x32A00u,
    SD_SRAM_STAGE_END = 0x40000u,
    SD_SRAM_WORDMARK_ADDR = 0x32A00u,
    SD_SRAM_FONTS_BASE = 0x32BC0u,
    SD_SRAM_FONTS_LIMIT = 0x3B200u, /* 34,368 B for 4 core Tamzen strikes (34,124 B actual) */
    SD_SRAM_COVER_ADDR = 0x3B200u,  /* 2 x 8,320 B cover cache slots up to 0x3F300 */
    SD_COVER_CACHE_SLOTS = 2u,
    SD_COVER_SLOT_STRIDE = 8320u,
    SD_SRAM_FALLBACK_ADDR = 0x3F300u, /* 768 B for 96x8 ASCII fallback glyphs */
    SD_SRAM_PROBE_ADDR = 0x3FFC0u   /* 64 B BLIT_READY probe scratch */
};

typedef struct {
    uint32_t (*reg_read)(void *ctx, uint32_t byte_off);
    void (*reg_write)(void *ctx, uint32_t byte_off, uint32_t val);
    void (*ring_write)(void *ctx, uint32_t word_off, uint32_t val);
    void (*pal_write)(void *ctx, uint32_t idx, uint32_t rgb24);
} sd_gfx_ops;

typedef struct {
    sd_gfx_ops ops;
    void *ctx;
    uint8_t prod_idx;
    uint32_t present_gen;
    bool blit_ready;
} sd_gfx;

/* Canonical UI palette indices 0..11 matching tools/renderer_reference.py. */
enum {
    SD_COL_INK = 0u,
    SD_COL_PAPER = 1u,
    SD_COL_MUTED_INK = 2u,
    SD_COL_RED = 3u,
    SD_COL_YELLOW = 4u,
    SD_COL_GREEN = 5u,
    SD_COL_CYAN = 6u,
    SD_COL_BLUE = 7u,
    SD_COL_DARK_CARD = 8u,
    SD_COL_DARK_LINE = 9u,
    SD_COL_LIGHT_LINE = 10u,
    SD_COL_MUTED_PAPER = 11u,
    SD_COL_SCRIM = 12u
};

void sd_gfx_init(sd_gfx *g, const sd_gfx_ops *ops, void *ctx);
bool sd_gfx_probe_blit_ready(sd_gfx *g);
bool sd_gfx_sram_write(sd_gfx *g, uint32_t sram_addr, const uint8_t *src, uint32_t len);
bool sd_gfx_sram_read(sd_gfx *g, uint32_t sram_addr, uint8_t *dst, uint32_t len);
void sd_gfx_set_ui_palette(sd_gfx *g);
void sd_gfx_set_cover_palette(sd_gfx *g, const uint8_t pal672[672]);
void sd_gfx_clear_cover_palette(sd_gfx *g);
bool sd_gfx_submit(sd_gfx *g, uint8_t op, uint8_t mask_op, uint8_t color,
                   uint16_t x, uint16_t y, uint16_t w, uint16_t h,
                   uint32_t src_addr, uint16_t stride, uint32_t src_bytes);
bool sd_gfx_fill_rect(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint8_t color);
bool sd_gfx_clear_mask(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h);
bool sd_gfx_blit_indexed(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h,
                         uint32_t src_addr, uint16_t stride, uint32_t src_bytes);
bool sd_gfx_expand_mono(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h,
                        uint32_t src_addr, uint16_t stride, uint32_t src_bytes, uint8_t color);
bool sd_gfx_drain(sd_gfx *g, uint32_t max_polls);
bool sd_gfx_present(sd_gfx *g, uint8_t mode, uint32_t max_polls);
bool sd_gfx_set_mode(sd_gfx *g, uint8_t mode, uint32_t max_polls);
uint32_t sd_gfx_frame_counter(const sd_gfx *g);

#endif
