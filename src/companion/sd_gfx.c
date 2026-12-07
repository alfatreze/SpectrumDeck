/* SPDX-License-Identifier: MIT
 * Hardware graphics driver for the 0x7000_0000 256 KB Async SRAM subsystem.
 */
#include "sd_gfx.h"
#include "sd_mem.h"

static const uint32_t k_ui_palette[12] = {
    0x101010u, /* 0: Ink black background */
    0xF5F3E8u, /* 1: Cream paper */
    0xB7B7AAu, /* 2: Muted label on ink */
    0xFF514Bu, /* 3: SpectrumDeck red accent / rail */
    0xEFD347u, /* 4: Yellow chapter accent */
    0x57B879u, /* 5: Green chapter accent */
    0x48BBCEu, /* 6: Cyan connector accent */
    0x5D8FDBu, /* 7: Blue chapter rail */
    0x1C1C1Eu, /* 8: Elevated dark card fill */
    0x3A3A3Cu, /* 9: Dark hairline divider */
    0xD2CEC2u, /* 10: Light divider / card on paper */
    0x5C5C56u  /* 11: Secondary dark text on paper */
};

static uint32_t rreg(const sd_gfx *g, uint32_t off) {
    return g->ops.reg_read(g->ctx, off);
}

static void wreg(const sd_gfx *g, uint32_t off, uint32_t val) {
    g->ops.reg_write(g->ctx, off, val);
}

void sd_gfx_init(sd_gfx *g, const sd_gfx_ops *ops, void *ctx) {
    sd_memset(g, 0u, sizeof(*g));
    if (ops) {
        g->ops = *ops;
    }
    g->ctx = ctx;
}

bool sd_gfx_sram_write(sd_gfx *g, uint32_t sram_addr, const uint8_t *src, uint32_t len) {
    if (!g || !g->ops.reg_write || (!src && len > 0u)) {
        return false;
    }
    if (len == 0u) {
        return sram_addr >= SD_SRAM_STAGE_BASE && sram_addr <= SD_SRAM_STAGE_END;
    }
    if (sram_addr < SD_SRAM_STAGE_BASE || sram_addr >= SD_SRAM_STAGE_END ||
        len > SD_SRAM_STAGE_END - sram_addr) {
        return false;
    }
    wreg(g, SD_GFX_REG_SRAM_ADDR, sram_addr);
    uint32_t pos = 0u;
    if ((sram_addr & 1u) != 0u) {
        wreg(g, SD_GFX_REG_SRAM_DATA8, src[pos++]);
    }
    while (pos + 2u <= len) {
        uint16_t hw = (uint16_t)src[pos] | ((uint16_t)src[pos + 1u] << 8);
        wreg(g, SD_GFX_REG_SRAM_DATA16, hw);
        pos += 2u;
    }
    if (pos < len) {
        wreg(g, SD_GFX_REG_SRAM_DATA8, src[pos]);
    }
    return true;
}

bool sd_gfx_sram_read(sd_gfx *g, uint32_t sram_addr, uint8_t *dst, uint32_t len) {
    if (!g || !g->ops.reg_read || !g->ops.reg_write || (!dst && len > 0u)) {
        return false;
    }
    if (len == 0u) {
        return sram_addr < SD_SRAM_STAGE_END;
    }
    if (sram_addr >= SD_SRAM_STAGE_END || len > SD_SRAM_STAGE_END - sram_addr) {
        return false;
    }
    wreg(g, SD_GFX_REG_SRAM_ADDR, sram_addr);
    uint32_t pos = 0u;
    if ((sram_addr & 1u) != 0u) {
        dst[pos++] = (uint8_t)rreg(g, SD_GFX_REG_SRAM_DATA8);
    }
    while (pos + 2u <= len) {
        uint32_t hw = rreg(g, SD_GFX_REG_SRAM_DATA16);
        dst[pos] = (uint8_t)(hw & 0xFFu);
        dst[pos + 1u] = (uint8_t)((hw >> 8) & 0xFFu);
        pos += 2u;
    }
    if (pos < len) {
        dst[pos] = (uint8_t)rreg(g, SD_GFX_REG_SRAM_DATA8);
    }
    return true;
}

void sd_gfx_set_ui_palette(sd_gfx *g) {
    if (!g || !g->ops.pal_write) {
        return;
    }
    for (uint32_t i = 0u; i < 12u; i++) {
        g->ops.pal_write(g->ctx, i, k_ui_palette[i]);
    }
    for (uint32_t i = 12u; i < 32u; i++) {
        g->ops.pal_write(g->ctx, i, 0u);
    }
}

void sd_gfx_set_cover_palette(sd_gfx *g, const uint8_t pal672[672]) {
    if (!g || !g->ops.pal_write || !pal672) {
        return;
    }
    for (uint32_t i = 0u; i < 224u; i++) {
        uint32_t rgb = ((uint32_t)pal672[i * 3u] << 16) |
                       ((uint32_t)pal672[i * 3u + 1u] << 8) |
                       (uint32_t)pal672[i * 3u + 2u];
        g->ops.pal_write(g->ctx, 32u + i, rgb);
    }
}

void sd_gfx_clear_cover_palette(sd_gfx *g) {
    if (!g || !g->ops.pal_write) {
        return;
    }
    for (uint32_t i = 32u; i < 256u; i++) {
        g->ops.pal_write(g->ctx, i, 0u);
    }
}

bool sd_gfx_submit(sd_gfx *g, uint8_t op, uint8_t mask_op, uint8_t color,
                   uint16_t x, uint16_t y, uint16_t w, uint16_t h,
                   uint32_t src_addr, uint16_t stride, uint32_t src_bytes) {
    if (!g || !g->ops.reg_read || !g->ops.reg_write || !g->ops.ring_write) {
        return false;
    }
    uint8_t next_prod = (uint8_t)((g->prod_idx + 1u) & (SD_GFX_RING_CAP - 1u));
    for (uint32_t spins = 0u; spins < 200000u; spins++) {
        if ((uint8_t)rreg(g, SD_GFX_REG_CONSUMER) != next_prod) {
            break;
        }
        if (spins + 1u == 200000u) {
            return false;
        }
    }
    uint32_t base_word = (uint32_t)g->prod_idx * 8u;
    uint32_t w0 = ((uint32_t)SD_GFX_BUF_BACK << 24) |
                  ((uint32_t)color << 16) |
                  ((uint32_t)(mask_op & 3u) << 8) |
                  (uint32_t)op;
    uint32_t w1 = ((uint32_t)y << 16) | (uint32_t)x;
    uint32_t w2 = ((uint32_t)h << 16) | (uint32_t)w;
    g->ops.ring_write(g->ctx, base_word + 0u, w0);
    g->ops.ring_write(g->ctx, base_word + 1u, w1);
    g->ops.ring_write(g->ctx, base_word + 2u, w2);
    g->ops.ring_write(g->ctx, base_word + 3u, src_addr);
    g->ops.ring_write(g->ctx, base_word + 4u, (uint32_t)stride);
    g->ops.ring_write(g->ctx, base_word + 5u, src_bytes);
    g->ops.ring_write(g->ctx, base_word + 6u, 0u);
    g->ops.ring_write(g->ctx, base_word + 7u, 0u);
    g->prod_idx = next_prod;
    wreg(g, SD_GFX_REG_PRODUCER, g->prod_idx);
    wreg(g, SD_GFX_REG_DOORBELL, 1u);
    return true;
}

bool sd_gfx_fill_rect(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint8_t color) {
    return sd_gfx_submit(g, SD_GFX_OP_FILL_RECT, SD_GFX_MASK_SET, color, x, y, w, h, 0u, 0u, 0u);
}

bool sd_gfx_clear_mask(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h) {
    return sd_gfx_submit(g, SD_GFX_OP_FILL_RECT, SD_GFX_MASK_CLEAR, 0u, x, y, w, h, 0u, 0u, 0u);
}

bool sd_gfx_blit_indexed(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h,
                         uint32_t src_addr, uint16_t stride, uint32_t src_bytes) {
    return sd_gfx_submit(g, SD_GFX_OP_BLIT_INDEXED, SD_GFX_MASK_SET, 0u,
                         x, y, w, h, src_addr, stride, src_bytes);
}

bool sd_gfx_expand_mono(sd_gfx *g, uint16_t x, uint16_t y, uint16_t w, uint16_t h,
                        uint32_t src_addr, uint16_t stride, uint32_t src_bytes, uint8_t color) {
    return sd_gfx_submit(g, SD_GFX_OP_EXPAND_MONO, SD_GFX_MASK_SET, color,
                         x, y, w, h, src_addr, stride, src_bytes);
}

bool sd_gfx_drain(sd_gfx *g, uint32_t max_polls) {
    if (!g || !g->ops.reg_read) {
        return false;
    }
    for (uint32_t i = 0u; i < max_polls; i++) {
        uint32_t st = rreg(g, SD_GFX_REG_STATUS);
        if ((st & (SD_GFX_STATUS_BUSY | SD_GFX_STATUS_RING_NONEMPTY)) == 0u &&
            (uint8_t)rreg(g, SD_GFX_REG_CONSUMER) == g->prod_idx) {
            return true;
        }
    }
    return false;
}

bool sd_gfx_present(sd_gfx *g, uint8_t mode, uint32_t max_polls) {
    if (!sd_gfx_drain(g, max_polls)) {
        return false;
    }
    wreg(g, SD_GFX_REG_REQ_MODE, (uint32_t)(mode & 3u));
    g->present_gen++;
    wreg(g, SD_GFX_REG_PRESENT_REQ, g->present_gen);
    for (uint32_t i = 0u; i < max_polls; i++) {
        if (rreg(g, SD_GFX_REG_COMPLETED_GEN) == g->present_gen &&
            (rreg(g, SD_GFX_REG_COMMITTED_MODE) & 3u) == (uint32_t)(mode & 3u)) {
            return true;
        }
    }
    return false;
}

bool sd_gfx_set_mode(sd_gfx *g, uint8_t mode, uint32_t max_polls) {
    if (!sd_gfx_drain(g, max_polls)) {
        return false;
    }
    wreg(g, SD_GFX_REG_REQ_MODE, (uint32_t)(mode & 3u));
    for (uint32_t i = 0u; i < max_polls; i++) {
        if ((rreg(g, SD_GFX_REG_COMMITTED_MODE) & 3u) == (uint32_t)(mode & 3u)) {
            return true;
        }
    }
    return false;
}

uint32_t sd_gfx_frame_counter(const sd_gfx *g) {
    if (!g || !g->ops.reg_read) {
        return 0u;
    }
    return rreg(g, SD_GFX_REG_FRAME_COUNTER);
}

bool sd_gfx_probe_blit_ready(sd_gfx *g) {
    static const uint8_t k_probe[4] = {0xA5u, 0x5Au, 0x3Cu, 0xC3u};
    uint8_t readback[4] = {0u, 0u, 0u, 0u};

    if (!g || !g->ops.reg_read || !g->ops.reg_write || !g->ops.ring_write || !g->ops.pal_write) {
        return false;
    }
    if (rreg(g, SD_GFX_REG_SIGNATURE) != SD_GFX_SIGNATURE ||
        rreg(g, SD_GFX_REG_VERSION) != SD_GFX_VERSION) {
        return false;
    }

    wreg(g, SD_GFX_REG_ERROR, 0u);
    wreg(g, SD_GFX_REG_REQ_MODE, SD_GFX_MODE_GUEST);
    g->prod_idx = (uint8_t)(rreg(g, SD_GFX_REG_PRODUCER) & (SD_GFX_RING_CAP - 1u));
    g->present_gen = rreg(g, SD_GFX_REG_COMPLETED_GEN);

    if (!sd_gfx_sram_write(g, SD_SRAM_PROBE_ADDR, k_probe, sizeof(k_probe))) {
        return false;
    }

    uint32_t st_before = rreg(g, SD_GFX_REG_STATUS);
    uint32_t front_sel = (st_before & SD_GFX_STATUS_FRONT_BUF) ? 1u : 0u;
    uint32_t back_base = front_sel ? 0x00000u : 0x16800u;
    uint32_t dst_addr = back_base + ((SD_GFX_HEIGHT - 1u) * SD_GFX_WIDTH);

    if (!sd_gfx_blit_indexed(g, 0u, (uint16_t)(SD_GFX_HEIGHT - 1u), 4u, 1u, SD_SRAM_PROBE_ADDR, 4u, 4u)) {
        return false;
    }
    if (!sd_gfx_drain(g, 50000u)) {
        return false;
    }
    if (!sd_gfx_sram_read(g, dst_addr, readback, sizeof(readback))) {
        return false;
    }
    if (sd_memcmp(readback, k_probe, sizeof(k_probe)) != 0) {
        return false;
    }
    uint32_t st_after = rreg(g, SD_GFX_REG_STATUS);
    if ((st_after & (SD_GFX_STATUS_ERR | SD_GFX_STATUS_FRONT_FAULT)) != 0u ||
        rreg(g, SD_GFX_REG_ERROR) != 0u) {
        return false;
    }

    g->blit_ready = true;
    return true;
}
