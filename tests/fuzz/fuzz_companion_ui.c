/* SPDX-License-Identifier: MIT
 * Host ASan+UBSan verification, contract tests, and fuzzing for Helios-lite companion C UI.
 */
#include "sd_shell.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    uint8_t sram[256u * 1024u];
    uint32_t ring[SD_GFX_RING_CAP * 8u];
    uint32_t pal[2][256u];
    uint8_t prod;
    uint8_t cons;
    uint32_t present_req;
    uint32_t completed_gen;
    uint32_t frame_counter;
    uint8_t req_mode;
    uint8_t committed_mode;
    uint8_t front_buf;
    uint8_t front_pal;
    uint32_t err;
    uint32_t front_write_fault;
    uint32_t sram_addr;
    bool bad_signature;
    bool corrupt_readback;
} mock_gfx_hw;

static void exec_ring_entry(mock_gfx_hw *hw, uint32_t idx) {
    const uint32_t *d = &hw->ring[idx * 8u];
    uint8_t op = (uint8_t)(d[0] & 0xFFu);
    uint8_t flags = (uint8_t)((d[0] >> 8) & 0xFFu);
    uint8_t color = (uint8_t)((d[0] >> 16) & 0xFFu);
    uint8_t buf_id = (uint8_t)((d[0] >> 24) & 0xFFu);
    uint16_t x = (uint16_t)(d[1] & 0xFFFFu);
    uint16_t y = (uint16_t)((d[1] >> 16) & 0xFFFFu);
    uint16_t w = (uint16_t)(d[2] & 0xFFFFu);
    uint16_t h = (uint16_t)((d[2] >> 16) & 0xFFFFu);
    uint32_t src_addr = d[3];
    uint16_t stride = (uint16_t)(d[4] & 0xFFFFu);
    uint32_t src_bytes = d[5];

    if (op < 1u || op > 3u) { hw->err = 1u; return; }
    if ((flags & ~3u) != 0u || (flags & 3u) == 3u) { hw->err = 3u; return; }
    if (buf_id != 0xFFu && buf_id != (uint8_t)(hw->front_buf ^ 1u)) { hw->err = 2u; return; }
    if (w == 0u || h == 0u) return;

    if (op == SD_GFX_OP_BLIT_INDEXED || op == SD_GFX_OP_EXPAND_MONO) {
        uint32_t min_row = (op == SD_GFX_OP_BLIT_INDEXED) ? w : ((uint32_t)w + 7u) / 8u;
        uint64_t need = (uint64_t)(h - 1u) * stride + min_row;
        if (src_addr < SD_SRAM_STAGE_BASE || src_addr >= SD_SRAM_STAGE_END ||
            src_bytes == 0u || (uint64_t)src_addr + src_bytes > SD_SRAM_STAGE_END ||
            stride < min_row || need > src_bytes) {
            hw->err = 4u;
            return;
        }
    }
    if (x >= SD_GFX_WIDTH || y >= SD_GFX_HEIGHT) return;
    uint16_t cw = (w > SD_GFX_WIDTH - x) ? (uint16_t)(SD_GFX_WIDTH - x) : w;
    uint16_t ch = (h > SD_GFX_HEIGHT - y) ? (uint16_t)(SD_GFX_HEIGHT - y) : h;
    uint32_t back_pix = hw->front_buf ? 0x00000u : 0x16800u;
    uint32_t back_mask = hw->front_buf ? 0x2D000u : 0x2FD00u;

    for (uint16_t row = 0u; row < ch; row++) {
        uint32_t py = (uint32_t)(y + row);
        for (uint16_t col = 0u; col < cw; col++) {
            uint32_t px = (uint32_t)(x + col);
            uint32_t dst_pix = back_pix + py * SD_GFX_WIDTH + px;
            if (op == SD_GFX_OP_FILL_RECT) {
                hw->sram[dst_pix] = color;
            } else if (op == SD_GFX_OP_BLIT_INDEXED) {
                hw->sram[dst_pix] = hw->sram[src_addr + (uint32_t)row * stride + col];
            } else {
                uint8_t b = hw->sram[src_addr + (uint32_t)row * stride + (col >> 3)];
                if (b & (1u << (col & 7u))) {
                    hw->sram[dst_pix] = color;
                }
            }
            if ((flags & 3u) != 0u) {
                uint32_t byte_off = back_mask + py * 40u + (px >> 3);
                uint8_t bit = (uint8_t)(1u << (px & 7u));
                if ((flags & 3u) == 1u) hw->sram[byte_off] |= bit;
                else hw->sram[byte_off] &= (uint8_t)~bit;
            }
        }
    }
}

static void drain_hw(mock_gfx_hw *hw) {
    while (hw->cons != hw->prod) {
        exec_ring_entry(hw, hw->cons);
        hw->cons = (uint8_t)((hw->cons + 1u) & (SD_GFX_RING_CAP - 1u));
    }
}

static uint32_t hw_reg_read(void *ctx, uint32_t off) {
    mock_gfx_hw *hw = (mock_gfx_hw *)ctx;
    drain_hw(hw);
    switch (off) {
    case SD_GFX_REG_SIGNATURE: return hw->bad_signature ? 0u : SD_GFX_SIGNATURE;
    case SD_GFX_REG_VERSION: return SD_GFX_VERSION;
    case SD_GFX_REG_STATUS:
        return ((hw->front_buf & 1u) << 2) | ((hw->front_pal & 1u) << 3) |
               ((hw->err != 0u) << 6) | ((hw->front_write_fault != 0u) << 7);
    case SD_GFX_REG_ERROR: return hw->err;
    case SD_GFX_REG_PRODUCER: return hw->prod;
    case SD_GFX_REG_CONSUMER: return hw->cons;
    case SD_GFX_REG_PRESENT_REQ: return hw->present_req;
    case SD_GFX_REG_COMPLETED_GEN: return hw->completed_gen;
    case SD_GFX_REG_COMMITTED_MODE: return hw->committed_mode;
    case SD_GFX_REG_SRAM_ADDR: return hw->sram_addr;
    case SD_GFX_REG_SRAM_DATA16: {
        uint32_t a = hw->sram_addr & ~1u;
        uint32_t v = (a + 1u < sizeof(hw->sram)) ?
                     ((uint32_t)hw->sram[a] | ((uint32_t)hw->sram[a + 1u] << 8)) : 0u;
        hw->sram_addr = (hw->sram_addr + 2u) & 0x3FFFFu;
        return hw->corrupt_readback ? (v ^ 0xFFu) : v;
    }
    case SD_GFX_REG_SRAM_DATA8: {
        uint32_t v = (hw->sram_addr < sizeof(hw->sram)) ? hw->sram[hw->sram_addr] : 0u;
        hw->sram_addr = (hw->sram_addr + 1u) & 0x3FFFFu;
        return hw->corrupt_readback ? (v ^ 0xFFu) : v;
    }
    case SD_GFX_REG_FRAME_COUNTER: return hw->frame_counter;
    default: return 0u;
    }
}

static void hw_reg_write(void *ctx, uint32_t off, uint32_t val) {
    mock_gfx_hw *hw = (mock_gfx_hw *)ctx;
    switch (off) {
    case SD_GFX_REG_ERROR: hw->err = 0u; hw->front_write_fault = 0u; break;
    case SD_GFX_REG_PRODUCER: hw->prod = (uint8_t)(val & 63u); break;
    case SD_GFX_REG_DOORBELL: drain_hw(hw); break;
    case SD_GFX_REG_REQ_MODE:
        hw->req_mode = (uint8_t)(val & 3u);
        drain_hw(hw);
        hw->committed_mode = hw->req_mode;
        break;
    case SD_GFX_REG_PRESENT_REQ:
        drain_hw(hw);
        hw->present_req = val;
        if (val != hw->completed_gen) {
            hw->front_buf ^= 1u;
            hw->front_pal ^= 1u;
            hw->completed_gen = val;
            hw->committed_mode = hw->req_mode;
            hw->frame_counter++;
        }
        break;
    case SD_GFX_REG_SRAM_ADDR: hw->sram_addr = val & 0x3FFFFu; break;
    case SD_GFX_REG_SRAM_DATA16:
        if (hw->sram_addr < SD_SRAM_STAGE_BASE || (hw->sram_addr & 1u)) hw->err = 6u;
        else {
            hw->sram[hw->sram_addr] = (uint8_t)(val & 0xFFu);
            hw->sram[hw->sram_addr + 1u] = (uint8_t)((val >> 8) & 0xFFu);
        }
        hw->sram_addr = (hw->sram_addr + 2u) & 0x3FFFFu;
        break;
    case SD_GFX_REG_SRAM_DATA8:
        if (hw->sram_addr < SD_SRAM_STAGE_BASE) hw->err = 6u;
        else hw->sram[hw->sram_addr] = (uint8_t)(val & 0xFFu);
        hw->sram_addr = (hw->sram_addr + 1u) & 0x3FFFFu;
        break;
    default: break;
    }
}

static void hw_ring_write(void *ctx, uint32_t word_off, uint32_t val) {
    mock_gfx_hw *hw = (mock_gfx_hw *)ctx;
    assert(word_off < SD_GFX_RING_CAP * 8u);
    hw->ring[word_off] = val;
}

static void hw_pal_write(void *ctx, uint32_t idx, uint32_t rgb24) {
    mock_gfx_hw *hw = (mock_gfx_hw *)ctx;
    hw->pal[hw->front_pal ^ 1u][idx & 0xFFu] = rgb24 & 0xFFFFFFu;
}

typedef struct {
    uint8_t *buf;
    size_t len;
} slot_blob;

typedef struct {
    slot_blob index;
    slot_blob artwork;
    slot_blob fonts[4];
    bool rom_present;
    int open_rc;
    uint16_t last_open_slot;
    char last_open_path[256];
    uint32_t open_calls;
} mock_sd_slots;

static slot_blob load_file(const char *path) {
    FILE *f = fopen(path, "rb");
    assert(f != NULL);
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    assert(sz > 0);
    fseek(f, 0, SEEK_SET);
    uint8_t *buf = malloc((size_t)sz);
    assert(buf != NULL);
    assert(fread(buf, 1, (size_t)sz, f) == (size_t)sz);
    fclose(f);
    return (slot_blob){buf, (size_t)sz};
}

static bool mock_slot_read(void *ctx, uint16_t slot, uint32_t offset, void *out, uint32_t len) {
    const mock_sd_slots *sd = (const mock_sd_slots *)ctx;
    const slot_blob *b = NULL;
    if (slot == SD_SLOT_INDEX) b = &sd->index;
    else if (slot == 0x1001u) b = &sd->artwork;
    else if (slot >= 0x1002u && slot <= 0x1005u) b = &sd->fonts[slot - 0x1002u];
    if (!b || !b->buf || offset > b->len || len > b->len - offset) return false;
    memcpy(out, b->buf + offset, len);
    return true;
}

static bool mock_check_rom(void *ctx) {
    return ((const mock_sd_slots *)ctx)->rom_present;
}

static int mock_open_release(void *ctx, uint16_t slot_id, const char *rel_path) {
    mock_sd_slots *sd = (mock_sd_slots *)ctx;
    sd->open_calls++;
    sd->last_open_slot = slot_id;
    snprintf(sd->last_open_path, sizeof(sd->last_open_path), "%s", rel_path ? rel_path : "");
    return sd->open_rc;
}

static uint8_t g_mock_bram[SD_SAVE_TOTAL_BYTES];
static bool g_mock_bram_ready = false;
static uint32_t g_mock_ms = 0u;

static bool mock_save_ready(void *ctx) {
    (void)ctx;
    return g_mock_bram_ready;
}

static bool mock_save_read(void *ctx, uint32_t off, uint8_t *dst, uint32_t len) {
    (void)ctx;
    if (!dst || off > SD_SAVE_TOTAL_BYTES || len > (SD_SAVE_TOTAL_BYTES - off)) return false;
    memcpy(dst, g_mock_bram + off, len);
    return true;
}

static bool mock_save_write(void *ctx, uint32_t off, const uint8_t *src, uint32_t len) {
    (void)ctx;
    if (!src || off > SD_SAVE_TOTAL_BYTES || len > (SD_SAVE_TOTAL_BYTES - off)) return false;
    memcpy(g_mock_bram + off, src, len);
    return true;
}

static uint32_t mock_now_ms(void *ctx) {
    (void)ctx;
    return g_mock_ms;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s <fixture_dir> <font_dir>\n", argv[0]);
        return 2;
    }
    char path[512];
    mock_sd_slots sd;
    memset(&sd, 0, sizeof(sd));
    snprintf(path, sizeof(path), "%s/index.bin", argv[1]); sd.index = load_file(path);
    snprintf(path, sizeof(path), "%s/artwork.bin", argv[1]); sd.artwork = load_file(path);
    const char *fnames[4] = {"tamzen-12-regular.bin", "tamzen-12-bold.bin", "tamzen-14-bold.bin", "tamzen-20-bold.bin"};
    for (int i = 0; i < 4; i++) {
        snprintf(path, sizeof(path), "%s/%s", argv[2], fnames[i]);
        sd.fonts[i] = load_file(path);
    }
    sd.rom_present = true;

    static const sd_gfx_ops ops = {hw_reg_read, hw_reg_write, hw_ring_write, hw_pal_write};
    mock_gfx_hw hw;
    sd_shell sh;
    sd_shell_platform plat;
    memset(&plat, 0, sizeof(plat));
    plat.slot_read = mock_slot_read;
    plat.slot_ctx = &sd;
    plat.check_boot_rom = mock_check_rom;
    plat.open_release_slot = mock_open_release;
    plat.save_ops.read_bytes = mock_save_read;
    plat.save_ops.write_bytes = mock_save_write;
    plat.save_ops.is_ready = mock_save_ready;
    plat.now_ms = mock_now_ms;

    /* 1. BLIT_READY must fail cleanly on wrong signature or corrupted SRAM readback */
    memset(&hw, 0, sizeof(hw)); hw.bad_signature = true;
    assert(!sd_shell_init(&sh, &ops, &hw, &plat, (uint32_t)sd.index.len));
    assert(hw.committed_mode == SD_GFX_MODE_GUEST);
    memset(&hw, 0, sizeof(hw)); hw.corrupt_readback = true;
    assert(!sd_shell_init(&sh, &ops, &hw, &plat, (uint32_t)sd.index.len));
    assert(hw.committed_mode == SD_GFX_MODE_GUEST);

    /* 2. Full fixture boot using hardware auto-size path (0u -> reads file_bytes from SDEKIDX1[16..19]) */
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    assert(sh.vm.current == SD_VIEW_LIBRARY && sh.has_catalog && sh.cat.games == 20u);
    assert(hw.committed_mode == SD_GFX_MODE_LIBRARY);
    assert(hw.err == 0u && hw.front_write_fault == 0u);
    for (int i = 0; i < 4; i++) assert(sh.fonts.fonts[i].valid);
    assert(sh.has_cover && sh.art_load_count == 1u);

    /* 3. Two-phase selection, placeholder/Spectrum reveal, Details reuse & interruptible cancellation */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_DOWN));
    assert(sh.sel_index == 1u && sh.cover_loading && !sh.has_cover);
    for (int step = 0; step < 64 && (sh.cover_loading || sh.cover_reveal < 8u); step++) {
        assert(!sd_shell_step_buttons(&sh, 0u));
    }
    assert(!sh.cover_loading && sh.cover_reveal >= 8u && sh.has_cover && sh.art_load_count == 2u);
    assert(!sd_shell_step_buttons(&sh, SD_BTN_X)); /* Details pushes overlay, MUST reuse staged cover */
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_DETAILS && sh.art_load_count == 2u && sh.has_cover);
    assert(!sd_shell_step_buttons(&sh, SD_BTN_B)); /* Back to Library, MUST reuse staged cover */
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_LIBRARY && sh.art_load_count == 2u && sh.has_cover);

    /* Interruptible cancellation + 3-slot SRAM cache hit */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_DOWN)); /* start game 2 stream */
    assert(sh.sel_index == 2u && sh.cover_loading);
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sd_shell_step_buttons(&sh, SD_BTN_UP)); /* abort stream and hit cache for game 1 */
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.sel_index == 1u && !sh.cover_loading && sh.has_cover && sh.art_load_count == 2u);
    for (int step = 0; step < 16 && sh.cover_reveal < 8u; step++) {
        assert(!sd_shell_step_buttons(&sh, 0u));
    }
    assert(sh.cover_reveal >= 8u && hw.err == 0u);

    /* Collection filter cycle via LEFT/RIGHT uses NAV1 */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_RIGHT));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.active_collection != 0u && strcmp(sh.collection_label, "ALL GAMES") != 0);

    /* Select opens inline A-Z Quick Jump bar and jumps via az_jump[] */
    if (sh.cat.has_nav) {
        assert(!sd_shell_step_buttons(&sh, SD_BTN_SELECT));
        assert(!sd_shell_step_buttons(&sh, 0u));
        assert(sh.az_open);
        uint8_t init_az = sh.az_idx;
        assert(!sd_shell_step_buttons(&sh, SD_BTN_RIGHT));
        assert(!sd_shell_step_buttons(&sh, 0u));
        assert(sh.az_open && sh.az_idx != init_az);
        uint32_t expect_sel = sh.cat.az_jump[sh.az_idx];
        assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
        assert(!sd_shell_step_buttons(&sh, 0u));
        assert(!sh.az_open && sh.sel_index == expect_sel);
    }

    /* 4. Corrupt cover tile CRC MUST trigger typographic fallback (Mutant 4 target!) */
    sd.artwork.buf[40u + 768u + 128u] ^= 0x5Au;
    assert(!sd_shell_step_buttons(&sh, SD_BTN_DOWN));
    assert(!sd_shell_step_buttons(&sh, 0u));
    uint8_t dummy_pal[672];
    uint16_t dummy_w = 0u, dummy_h = 0u;
    assert(!sd_art_load_cover(&sh.art, &sh.gfx, mock_slot_read, &sd, 0x1001u,
                              40u + 768u, sh.art.tile_stride, dummy_pal, &dummy_w, &dummy_h));
    sd.artwork.buf[40u + 768u + 128u] ^= 0x5Au;

    /* 5. Direct Launch contracts (fixture block, APF open errors -> SD_VIEW_LOAD_ERROR + B/A Retry, post-stream fail, Start 128K) */
    sh.sel_release.format = SD_FMT_FIXTURE;
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sh.launch_requested && sh.vm.current == SD_VIEW_LIBRARY && sh.launch_status[0] != '\0');

    sh.sel_release.format = SD_FMT_Z80;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/space-crusade.z80");
    sh.sel_release.model = 2u;
    sh.sel_release.bytes = 49152u;
    sd.open_rc = 3; /* File not found -> dedicated SD_VIEW_LOAD_ERROR (retryable) */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sh.launch_requested && sh.vm.current == SD_VIEW_LOAD_ERROR && hw.committed_mode == SD_GFX_MODE_LIBRARY);
    assert(sd.open_calls == 1u && sd.last_open_slot == SD_SLOT_SNAPSHOT);
    assert(sh.load_error_can_retry && strstr(sh.load_error_reason, "not found") != NULL);
    /* Pressing B exits back to Library cleanly */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_B));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_LIBRARY && sh.launch_status[0] == '\0');

    sd.open_rc = 4; /* Malformed path from Details -> SD_VIEW_LOAD_ERROR (non-retryable) */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_X));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_DETAILS && sh.launch_status[0] == '\0');
    sh.sel_release.format = SD_FMT_Z80;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/space-crusade.z80");
    sh.sel_release.model = 2u;
    sh.sel_release.bytes = 49152u;
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sh.launch_requested && sh.vm.current == SD_VIEW_LOAD_ERROR);
    assert(!sh.load_error_can_retry && strstr(sh.load_error_reason, "Invalid") != NULL);
    /* A is ignored when non-retryable; B returns cleanly to Library */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_LOAD_ERROR);
    assert(!sd_shell_step_buttons(&sh, SD_BTN_B));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_LIBRARY);

    /* Retryable error -> A retries once SD file is repaired */
    sh.sel_release.format = SD_FMT_Z80;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/space-crusade.z80");
    sh.sel_release.model = 2u;
    sh.sel_release.bytes = 49152u;
    sd.open_rc = 3;
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_LOAD_ERROR && sh.load_error_can_retry);
    sd.open_rc = 0;
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_requested && sh.launch_game && sh.launch_slot == SD_SLOT_SNAPSHOT);
    assert(sh.launch_ioctl_index == 0x04u);
    assert(sh.vm.current == SD_VIEW_LOADING && hw.committed_mode == SD_GFX_MODE_LIBRARY);
    /* Simulate mid-stream IOCTL error returning to SD_VIEW_LOAD_ERROR and B back to Library */
    sd_shell_fail_launch(&sh, "SD media read failed", "Check SD card or re-sync title", true);
    assert(!sh.launch_requested && !sh.guest_running && !sh.loading_curtain_active);
    assert(sh.vm.current == SD_VIEW_LOAD_ERROR && hw.committed_mode == SD_GFX_MODE_LIBRARY);
    assert(!sd_shell_step_buttons(&sh, SD_BTN_B));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_LIBRARY);

    /* Launch Z80 from Library cleanly -> finish_launch */
    sh.sel_release.format = SD_FMT_Z80;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/space-crusade.z80");
    sh.sel_release.model = 2u;
    sh.sel_release.bytes = 49152u;
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_requested && sh.launch_game && sh.launch_slot == SD_SLOT_SNAPSHOT);
    assert(sh.launch_ioctl_index == 0x04u);
    assert(sh.vm.current == SD_VIEW_LOADING && hw.committed_mode == SD_GFX_MODE_LIBRARY);
    sd_shell_finish_launch(&sh, false, false, 100u);
    assert(hw.committed_mode == SD_GFX_MODE_GUEST && sh.vm.current == SD_VIEW_NONE && !sh.launch_requested);

    /* Re-init and verify .tap -> slot 2 idx 0x02, .tzx -> slot 2 idx 0x82, .sna -> slot 4 idx 0x44 */
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    sh.sel_release.format = SD_FMT_TAP; sh.sel_release.bytes = 12345u; sh.sel_release.model = 1u;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/monty.tap");
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_game && sh.launch_slot == SD_SLOT_TAPE && sh.launch_ioctl_index == 0x02u && sh.launch_model == 1u);
    assert(sh.vm.current == SD_VIEW_LOADING && hw.committed_mode == SD_GFX_MODE_LIBRARY);

    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    sh.sel_release.format = SD_FMT_TZX; sh.sel_release.bytes = 22222u; sh.sel_release.model = 2u;
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_game && sh.launch_slot == SD_SLOT_TAPE && sh.launch_ioctl_index == 0x82u);
    assert(sh.vm.current == SD_VIEW_LOADING && hw.committed_mode == SD_GFX_MODE_LIBRARY);

    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    sh.sel_release.format = SD_FMT_SNA; sh.sel_release.bytes = 49179u;
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_game && sh.launch_slot == SD_SLOT_SNAPSHOT && sh.launch_ioctl_index == 0x44u);
    assert(sh.vm.current == SD_VIEW_LOADING && hw.committed_mode == SD_GFX_MODE_LIBRARY);

    /* Start in Library triggers clean 128K boot without launching release */
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    assert(sd_shell_step_buttons(&sh, SD_BTN_START));
    assert(sh.launch_requested && !sh.launch_game && sh.vm.current == SD_VIEW_LOADING);
    sd_shell_finish_launch(&sh, false, false, 200u);
    assert(hw.committed_mode == SD_GFX_MODE_GUEST && sh.vm.current == SD_VIEW_NONE);

    /* 6. Missing catalog -> Empty -> missing ROM -> Recovery -> ROM present -> Boot Spectrum */
    mock_sd_slots empty_sd = sd;
    empty_sd.index.buf = NULL; empty_sd.index.len = 0u; empty_sd.rom_present = false;
    plat.slot_ctx = &empty_sd;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    assert(sh.vm.current == SD_VIEW_EMPTY);
    assert(!sd_shell_step_buttons(&sh, SD_BTN_START));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_RECOVERY && !sh.launch_requested);
    empty_sd.rom_present = true;
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_requested && sh.vm.current == SD_VIEW_LOADING);
    sd_shell_finish_launch(&sh, false, false, 300u);
    assert(hw.committed_mode == SD_GFX_MODE_GUEST && sh.vm.current == SD_VIEW_NONE);

    /* 7. M4 live lifecycle: Loading Curtain + autokey -> Guest -> Start+Select 300ms -> Tray/VKB/Controls/Binding/Settings/Save -> Stop */
    plat.slot_ctx = &sd;
    sd.rom_present = true;
    memset(g_mock_bram, 0, sizeof(g_mock_bram));
    g_mock_bram_ready = true;
    g_mock_ms = 1000u;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    assert(sh.save.last_status == SD_SAVE_DEFAULTED);
    sh.sel_release.format = SD_FMT_TAP; sh.sel_release.bytes = 12345u; sh.sel_release.model = 2u;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/monty.tap");
    sd_guest_input_out gout;
    assert(!sd_shell_step_live(&sh, 0u, 990u, &gout));
    assert(sd_shell_step_live(&sh, SD_BTN_A, 1000u, &gout));
    assert(sh.vm.current == SD_VIEW_LOADING && hw.committed_mode == SD_GFX_MODE_LIBRARY);
    sd_shell_set_loading_stage(&sh, "Streaming media...");
    sd_shell_finish_launch(&sh, true, false, 1000u);
    assert(sh.vm.current == SD_VIEW_LOADING && sh.loading_curtain_active);
    /* Curtain stays active over Spectrum 128K menu while autokey sends ENTER */
    for (uint32_t t = 1500u; t <= 3600u; t += 100u) {
        g_mock_ms = t;
        assert(!sd_shell_step_live(&sh, 0u, t, &gout));
    }
    g_mock_ms = 3700u;
    assert(!sd_shell_step_live(&sh, 0u, 3700u, &gout));
    assert(!sh.loading_curtain_active && sh.vm.current == SD_VIEW_NONE && hw.committed_mode == SD_GFX_MODE_GUEST);

    /* Start + Select held 300ms opens Action Tray (GAME tab) in SD_GFX_MODE_OVERLAY */
    assert(!sd_shell_step_live(&sh, SD_BTN_START | SD_BTN_SELECT, 4000u, &gout));
    assert(sh.vm.current == SD_VIEW_NONE);
    assert(!sd_shell_step_live(&sh, SD_BTN_START | SD_BTN_SELECT, 4350u, &gout));
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && hw.committed_mode == SD_GFX_MODE_OVERLAY);
    assert(sh.tray_tab == 0u && sh.tray_sel == 0u);
    assert(gout.kempston_bits == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4400u, &gout));

    /* GAME tab: Quick Save (0), Quick Load (1), Swap Tape (2), Screen FX (3), Audio FX (4), Core Settings (5) */
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 4410u, &gout));
    assert(sh.pending_savestate_op == 1u);
    sh.pending_savestate_op = 0u;
    sd_shell_notify_savestate(&sh, 1u, true);
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && strcmp(sh.save_banner, "State Saved") == 0);
    assert(!sd_shell_step_live(&sh, 0u, 4415u, &gout));

    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 4420u, &gout));
    assert(sh.tray_sel == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 4425u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 4430u, &gout));
    assert(sh.pending_savestate_op == 2u);
    sh.pending_savestate_op = 0u;
    sd_shell_notify_savestate(&sh, 2u, false);
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && strcmp(sh.save_banner, "No Save Found") == 0);
    assert(!sd_shell_step_live(&sh, 0u, 4435u, &gout));

    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 4440u, &gout));
    assert(sh.tray_sel == 2u && sh.swap_target_idx == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 4445u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 4450u, &gout));
    assert(sh.swap_target_idx == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4455u, &gout));

    /* Live Screen FX cycling from GAME tab (row 3) */
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 4460u, &gout));
    assert(sh.tray_sel == 3u);
    assert(!sd_shell_step_live(&sh, 0u, 4465u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 4470u, &gout));
    assert(sh.save.data.global.video_fx == 1u && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4475u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_LEFT, 4480u, &gout));
    assert(sh.save.data.global.video_fx == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4482u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_LEFT, 4483u, &gout));
    assert(sh.save.data.global.video_fx == 15u && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4484u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 4484u, &gout));
    assert(sh.save.data.global.video_fx == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4485u, &gout));

    /* Live Audio FX cycling from GAME tab (row 4) + X cycles Audio FX Level (Boost -> Ultra -> Normal -> Boost) */
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 4490u, &gout));
    assert(sh.tray_sel == 4u);
    assert(sh.save.data.global.audio_fx_level == SD_AUDIO_FX_LVL_BOOST);
    assert(!sd_shell_step_live(&sh, 0u, 4495u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 4500u, &gout));
    assert(sh.save.data.global.audio_fx == 1u && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4502u, &gout));
    sh.pending_settings_apply = false;
    assert(!sd_shell_step_live(&sh, SD_BTN_X, 4504u, &gout));
    assert(sh.save.data.global.audio_fx_level == SD_AUDIO_FX_LVL_ULTRA && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4506u, &gout));
    sh.pending_settings_apply = false;
    assert(!sd_shell_step_live(&sh, SD_BTN_X, 4508u, &gout));
    assert(sh.save.data.global.audio_fx_level == SD_AUDIO_FX_LVL_NORMAL && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4510u, &gout));
    sh.pending_settings_apply = false;
    assert(!sd_shell_step_live(&sh, SD_BTN_X, 4512u, &gout));
    assert(sh.save.data.global.audio_fx_level == SD_AUDIO_FX_LVL_BOOST && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4514u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_LEFT, 4516u, &gout));
    assert(sh.save.data.global.audio_fx == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4517u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_LEFT, 4517u, &gout));
    assert(sh.save.data.global.audio_fx == 13u && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4518u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 4518u, &gout));
    assert(sh.save.data.global.audio_fx == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4519u, &gout));

    /* Open Core Settings (row 5) -> toggle Border Mode -> verify pending_settings_apply -> Return to Tray */
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 4520u, &gout));
    assert(sh.tray_sel == 5u);
    assert(!sd_shell_step_live(&sh, 0u, 4525u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 4530u, &gout));
    assert(sh.vm.current == SD_VIEW_SETTINGS);
    assert(!sd_shell_step_live(&sh, 0u, 4535u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 4540u, &gout));
    assert(sh.save.data.global.border_mode == 1u && sh.pending_settings_apply);
    assert(!sd_shell_step_live(&sh, 0u, 4545u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_B, 4550u, &gout));
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && sh.save.last_status == SD_SAVE_OK && sh.tray_tab == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4555u, &gout));

    /* L/R tab switching between GAME (0) and INPUT (1) */
    assert(!sd_shell_step_live(&sh, SD_BTN_R, 4560u, &gout));
    assert(sh.tray_tab == 1u && sh.tray_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4565u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_L, 4570u, &gout));
    assert(sh.tray_tab == 0u && sh.tray_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4575u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_L, 4580u, &gout));
    assert(sh.tray_tab == 1u && sh.tray_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 4585u, &gout));

    /* INPUT tab: Virtual Keyboard (0), Quick Wheel (1), Send (2..5), Controls & Binding (6) */
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 4590u, &gout));
    assert(sh.vm.current == SD_VIEW_VKB && hw.committed_mode == SD_GFX_MODE_OVERLAY);
    assert(!sd_shell_step_live(&sh, 0u, 4595u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 4600u, &gout));
    assert(!sd_shell_step_live(&sh, 0u, 4605u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_B, 4610u, &gout));
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && sh.tray_tab == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 4615u, &gout));

    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 4620u, &gout));
    assert(sh.tray_sel == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 4625u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 4630u, &gout));
    assert(sh.vm.current == SD_VIEW_RADIAL && hw.committed_mode == SD_GFX_MODE_OVERLAY);
    assert(!sd_shell_step_live(&sh, 0u, 4635u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_B, 4640u, &gout));
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && sh.tray_tab == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 4645u, &gout));

    /* Trigger Send (row 2) pulse -> returns to Guest; re-open Action Tray -> INPUT -> Controls (row 6) */
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 4650u, &gout));
    assert(sh.tray_sel == 2u);
    assert(!sd_shell_step_live(&sh, 0u, 4655u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 4660u, &gout));
    assert(sh.vm.current == SD_VIEW_NONE && hw.committed_mode == SD_GFX_MODE_GUEST);
    assert(!sd_shell_step_live(&sh, 0u, 4665u, &gout));

    assert(!sd_shell_step_live(&sh, SD_BTN_START | SD_BTN_SELECT, 4670u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_START | SD_BTN_SELECT, 4990u, &gout));
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && sh.tray_tab == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5000u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_R, 5010u, &gout));
    assert(sh.tray_tab == 1u && sh.tray_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5015u, &gout));
    for (int i = 0; i < 6; i++) {
        assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5020u + (uint32_t)(i * 20), &gout));
        assert(!sd_shell_step_live(&sh, 0u, 5030u + (uint32_t)(i * 20), &gout));
    }
    assert(sh.tray_sel == 6u);
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 5150u, &gout));
    assert(sh.vm.current == SD_VIEW_CONTROLS && hw.committed_mode == SD_GFX_MODE_LIBRARY);
    assert(sh.ctrl_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5155u, &gout));

    /* Controls rows 0..13: verify wrap 0 <-> 13, Menu/Keyboard/Quick Wheel shortcuts, and pocket A (row 8) */
    assert(!sd_shell_step_live(&sh, SD_BTN_UP, 5160u, &gout));
    assert(sh.ctrl_sel == 13u);
    assert(!sd_shell_step_live(&sh, 0u, 5165u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5170u, &gout));
    assert(sh.ctrl_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5175u, &gout));

    /* Row 1: Menu Shortcut */
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5180u, &gout));
    assert(sh.ctrl_sel == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 5185u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 5190u, &gout));
    assert(sh.save.data.global.escape_mode == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 5195u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_LEFT, 5200u, &gout));
    assert(sh.save.data.global.escape_mode == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5205u, &gout));

    /* Row 2: Keyboard shortcut */
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5210u, &gout));
    assert(sh.ctrl_sel == 2u);
    assert(!sd_shell_step_live(&sh, 0u, 5215u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 5220u, &gout));
    assert(sh.save.data.global.vkb_shortcut == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 5225u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_LEFT, 5230u, &gout));
    assert(sh.save.data.global.vkb_shortcut == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5235u, &gout));

    /* Row 3: Quick Wheel shortcut */
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5240u, &gout));
    assert(sh.ctrl_sel == 3u);
    assert(!sd_shell_step_live(&sh, 0u, 5245u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 5250u, &gout));
    assert(sh.save.data.global.wheel_shortcut == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 5255u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_LEFT, 5260u, &gout));
    assert(sh.save.data.global.wheel_shortcut == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5265u, &gout));

    /* Row 8 (A) -> Binding editor -> Customize -> Apply -> X Reset to Default -> Return to Tray */
    for (int i = 0; i < 5; i++) {
        assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5270u + (uint32_t)(i * 20), &gout));
        assert(!sd_shell_step_live(&sh, 0u, 5280u + (uint32_t)(i * 20), &gout));
    }
    assert(sh.ctrl_sel == 8u);
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 5370u, &gout));
    assert(sh.vm.current == SD_VIEW_BINDING && sh.bind_btn_idx == 4u);
    assert(!sd_shell_step_live(&sh, 0u, 5375u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5376u, &gout));
    assert(!sd_shell_step_live(&sh, 0u, 5377u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_RIGHT, 5378u, &gout));
    assert(!sd_shell_step_live(&sh, 0u, 5379u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 5380u, &gout));
    assert(sh.vm.current == SD_VIEW_CONTROLS && sh.save.last_status == SD_SAVE_OK);
    const sd_release_profile *p_custom = sd_save_find_profile(&sh.save.data, sh.active_game_id);
    assert(p_custom != NULL && p_custom->preset_id == SD_PRESET_CUSTOM && p_custom->bindings[4].code == 5u);
    assert(!sd_shell_step_live(&sh, 0u, 5385u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_X, 5387u, &gout));
    assert(sh.vm.current == SD_VIEW_CONTROLS && sh.save.last_status == SD_SAVE_OK);
    assert(strcmp(sh.save_banner, "Reset to Default") == 0);
    const sd_release_profile *p_reset = sd_save_find_profile(&sh.save.data, sh.active_game_id);
    assert(p_reset != NULL && p_reset->preset_id == sh.save.data.global.default_preset &&
           p_reset->bindings[4].kind == SD_BIND_KEMPSTON && p_reset->bindings[4].code == 4u);
    assert(!sd_shell_step_live(&sh, 0u, 5388u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_B, 5390u, &gout));
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && sh.tray_tab == 1u);
    assert(!sd_shell_step_live(&sh, 0u, 5395u, &gout));

    /* Switch back to GAME tab -> X on Swap Tape (row 2) sends Play/Pause -> re-open -> Return to Library (row 6) */
    assert(!sd_shell_step_live(&sh, SD_BTN_R, 5400u, &gout));
    assert(sh.tray_tab == 0u && sh.tray_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5405u, &gout));
    for (int i = 0; i < 2; i++) {
        assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5410u + (uint32_t)(i * 20), &gout));
        assert(!sd_shell_step_live(&sh, 0u, 5420u + (uint32_t)(i * 20), &gout));
    }
    assert(sh.tray_sel == 2u);
    assert(!sd_shell_step_live(&sh, SD_BTN_X, 5450u, &gout));
    assert(sh.pending_fkey == 0x00001u && sh.vm.current == SD_VIEW_NONE &&
           sh.router.owner == SD_OWNER_GUEST && hw.committed_mode == SD_GFX_MODE_GUEST);
    sh.pending_fkey = 0u;
    assert(!sd_shell_step_live(&sh, 0u, 5455u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_START | SD_BTN_SELECT, 5460u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_START | SD_BTN_SELECT, 5780u, &gout));
    assert(sh.vm.current == SD_VIEW_ACTION_TRAY && sh.tray_tab == 0u && sh.tray_sel == 0u);
    assert(!sd_shell_step_live(&sh, 0u, 5790u, &gout));
    for (int i = 0; i < 6; i++) {
        assert(!sd_shell_step_live(&sh, SD_BTN_DOWN, 5800u + (uint32_t)(i * 20), &gout));
        assert(!sd_shell_step_live(&sh, 0u, 5810u + (uint32_t)(i * 20), &gout));
    }
    assert(sh.tray_sel == 6u);
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 5920u, &gout));
    assert(sh.vm.current == SD_VIEW_CONFIRM_STOP);
    assert(!sd_shell_step_live(&sh, 0u, 5925u, &gout));
    assert(!sd_shell_step_live(&sh, SD_BTN_A, 5930u, &gout));
    assert(sh.pending_stop_to_library && !sh.guest_running && sh.vm.current == SD_VIEW_LIBRARY);
    assert(hw.err == 0u && hw.front_write_fault == 0u);

    /* Fresh sd_shell boot recovers persisted Border Mode and Custom profile from 16 KiB BRAM */
    sd_shell sh2;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh2, &ops, &hw, &plat, 0u));
    assert(sh2.save.last_status == SD_SAVE_OK && sh2.save.data.global.border_mode == 1u);

    /* 7b. Pre-launch Global Core Settings (Library -> Y) & Per-Game Settings (Details -> X) persistence (incl. Audio FX) */
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_Y));
    assert(sh2.vm.current == SD_VIEW_SETTINGS && sh2.settings_scope == 0u);
    assert(!sd_shell_step_buttons(&sh2, 0u));
    for (int i = 0; i < 7; i++) {
        assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN));
        assert(!sd_shell_step_buttons(&sh2, 0u));
    }
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_LEFT)); /* Row 7: Audio FX wraps 0 -> Pocket Spk (13) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.audio_fx == 13u);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Row 7: Audio FX wraps 13 -> Off (0) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.audio_fx == 0u);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Row 7: Audio FX -> Warm (1) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.audio_fx == 1u);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN)); /* Row 8: Audio FX Level */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.audio_fx_level == SD_AUDIO_FX_LVL_BOOST);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Row 8: Audio FX Level -> Ultra (2) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.audio_fx_level == SD_AUDIO_FX_LVL_ULTRA);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN)); /* Row 9: ULA+ Palette */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Row 9: ULA+ Palette -> Off (1) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.ula_plus == 1u);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN)); /* Row 10: Screen FX */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_LEFT)); /* Row 10: Screen FX wraps 0 -> Adaptive CRT 2x (15) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.video_fx == 15u);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Row 10: Screen FX wraps 15 -> Off (0) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.video_fx == 0u);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Row 10: Screen FX -> Soft CRT (1) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.video_fx == 1u);
    for (int i = 0; i < 2; i++) {
        assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN));
        assert(!sd_shell_step_buttons(&sh2, 0u));
    }
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Row 12: default_preset -> Sinclair 1 */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.save.data.global.default_preset == SD_PRESET_SINCLAIR_1);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_B));
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.vm.current == SD_VIEW_LIBRARY && sh2.save.last_status == SD_SAVE_OK);

    assert(!sd_shell_step_buttons(&sh2, SD_BTN_X)); /* Enter Details */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.vm.current == SD_VIEW_DETAILS);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_X)); /* Details -> Per-Game Settings */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.vm.current == SD_VIEW_SETTINGS && sh2.settings_scope == 1u);
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN)); /* Row 1: Fast Tape Load */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Override = 0 (On) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Override = 1 (Off) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    for (int i = 0; i < 6; i++) {
        assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN));
        assert(!sd_shell_step_buttons(&sh2, 0u));
    }
    /* Row 7: Audio FX override -> Off (1), Warm (2), Room (3 -> audio_fx=2) */
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT));
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT));
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT));
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_DOWN)); /* Row 8: Machine Model */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_RIGHT)); /* Machine Model -> 48K (1) */
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(!sd_shell_step_buttons(&sh2, SD_BTN_B));
    assert(!sd_shell_step_buttons(&sh2, 0u));
    assert(sh2.vm.current == SD_VIEW_DETAILS && sh2.save.last_status == SD_SAVE_OK);

    /* Reboot cleanly and launch with per-game overrides applied automatically */
    sd_shell sh3;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh3, &ops, &hw, &plat, 0u));
    assert(sh3.save.last_status == SD_SAVE_OK && sh3.save.data.global.default_preset == SD_PRESET_SINCLAIR_1);
    assert(sh3.save.data.global.audio_fx == 1u);
    assert(sh3.save.data.global.audio_fx_level == 2u);
    assert(sh3.save.data.global.ula_plus == 1u);
    assert(sh3.save.data.global.video_fx == 1u);
    assert(sd_shell_effective_settings(&sh3, NULL).fast_tape == 0u);
    assert(sd_shell_effective_settings(&sh3, NULL).audio_fx == 1u);
    assert(sd_shell_effective_settings(&sh3, NULL).audio_fx_level == 2u);
    assert(sd_shell_effective_settings(&sh3, NULL).ula_plus == 1u);
    assert(sd_shell_effective_settings(&sh3, NULL).video_fx == 1u);
    sh3.sel_release.format = SD_FMT_TZX;
    sh3.sel_release.bytes = 22222u;
    sh3.sel_release.model = 2u; /* Catalog says 128K, per-game override says 48K */
    snprintf(sh3.sel_release.path, sizeof(sh3.sel_release.path), "games/monty.tzx");
    assert(sd_shell_step_buttons(&sh3, SD_BTN_A));
    assert(sh3.launch_requested && sh3.launch_model == 1u);
    assert(sd_shell_effective_settings(&sh3, NULL).fast_tape == 1u);
    assert(sd_shell_effective_settings(&sh3, NULL).audio_fx == 2u);
    assert(sh3.save.data.global.fast_tape == 0u);
    assert(sh3.save.data.global.audio_fx == 1u);

    /* 7c. Universal Controls: Default L opens Quick Wheel (SD_VIEW_RADIAL), aim + fire + L close */
    memset(g_mock_bram, 0, sizeof(g_mock_bram));
    g_mock_bram_ready = true;
    sd_shell sh4;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh4, &ops, &hw, &plat, 0u));
    sh4.sel_release.format = SD_FMT_TAP; sh4.sel_release.bytes = 12345u; sh4.sel_release.model = 2u;
    snprintf(sh4.sel_release.path, sizeof(sh4.sel_release.path), "games/monty.tap");
    assert(!sd_shell_step_live(&sh4, 0u, 7990u, &gout));
    assert(sd_shell_step_live(&sh4, SD_BTN_A, 8000u, &gout));
    sd_shell_finish_launch(&sh4, false, false, 8000u);
    assert(sh4.guest_running && sh4.vm.current == SD_VIEW_NONE);
    assert(!sd_shell_step_live(&sh4, 0u, 8016u, &gout));
    /* Default L opens SD_VIEW_RADIAL in OVERLAY mode */
    assert(!sd_shell_step_live(&sh4, SD_BTN_L, 8032u, &gout));
    assert(sh4.vm.current == SD_VIEW_RADIAL && hw.committed_mode == SD_GFX_MODE_OVERLAY);
    assert(!sd_shell_step_live(&sh4, 0u, 8048u, &gout));
    assert(sh4.radial_sel == 0u); /* N */
    /* Aim Right -> NE (1), Down -> E (2), A sends pulse & returns to guest */
    assert(!sd_shell_step_live(&sh4, SD_BTN_RIGHT, 8064u, &gout));
    assert(sh4.radial_sel == 1u);
    assert(!sd_shell_step_live(&sh4, 0u, 8080u, &gout));
    assert(!sd_shell_step_live(&sh4, SD_BTN_DOWN, 8096u, &gout));
    assert(sh4.radial_sel == 2u);
    assert(!sd_shell_step_live(&sh4, 0u, 8112u, &gout));
    assert(!sd_shell_step_live(&sh4, SD_BTN_A, 8128u, &gout));
    assert(sh4.vm.current == SD_VIEW_NONE && hw.committed_mode == SD_GFX_MODE_GUEST);
    assert(!sd_shell_step_live(&sh4, 0u, 8144u, &gout));
    /* Re-open via L and close via L */
    assert(!sd_shell_step_live(&sh4, SD_BTN_L, 8160u, &gout));
    assert(sh4.vm.current == SD_VIEW_RADIAL);
    assert(!sd_shell_step_live(&sh4, 0u, 8176u, &gout));
    assert(!sd_shell_step_live(&sh4, SD_BTN_L, 8192u, &gout));
    assert(sh4.vm.current == SD_VIEW_NONE && hw.committed_mode == SD_GFX_MODE_GUEST);

    /* Verify max audio_fx (13 = Pocket Spk) & max video_fx (15 = Adaptive CRT 2x) persist in global & ovr_bits2[7:4] */
    sd_shell sh5;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh5, &ops, &hw, &plat, 0u));
    sh5.save.data.global.audio_fx = 13u; /* Pocket Spk */
    sh5.save.data.global.video_fx = 15u; /* Adaptive CRT 2x */
    sd_release_profile *p5 = sd_save_find_or_create_profile(&sh5.save.data, sh5.active_game_id);
    assert(p5 != NULL);
    sd_save_set_audio_fx_ovr(p5, true, 13u); /* Pocket Spk */
    assert(sd_save_commit(&sh5.save) == SD_SAVE_OK);
    sd_shell sh6;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh6, &ops, &hw, &plat, 0u));
    assert(sh6.save.data.global.audio_fx == 13u);
    assert(sh6.save.data.global.video_fx == 15u);
    assert(sd_shell_effective_settings(&sh6, NULL).audio_fx == 13u);
    assert(sd_shell_effective_settings(&sh6, NULL).video_fx == 15u);
    uint8_t ovr_fx = 0u;
    assert(sd_save_get_audio_fx_ovr(sd_save_find_profile(&sh6.save.data, sh5.active_game_id), &ovr_fx));
    assert(ovr_fx == 13u);

    /* Controls X Reset to Default with per-game CTL1 scheme & radial actions */
    memset(g_mock_bram, 0, sizeof(g_mock_bram));
    g_mock_bram_ready = true;
    sd_shell sh7;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh7, &ops, &hw, &plat, 0u));
    assert(!sd_shell_step_buttons(&sh7, SD_BTN_X)); /* Enter Details */
    assert(!sd_shell_step_buttons(&sh7, 0u));
    assert(sh7.vm.current == SD_VIEW_DETAILS);
    assert(!sd_shell_step_buttons(&sh7, SD_BTN_Y)); /* Details -> Controls */
    assert(!sd_shell_step_buttons(&sh7, 0u));
    assert(sh7.vm.current == SD_VIEW_CONTROLS);
    sh7.has_game_ctl = true;
    memset(&sh7.game_ctl, 0, sizeof(sh7.game_ctl));
    sh7.game_ctl.scheme_count = 2u;
    sh7.game_ctl.default_scheme = 1u;
    sh7.game_ctl.radial_count = 2u;
    snprintf(sh7.game_ctl.schemes[0].name, sizeof(sh7.game_ctl.schemes[0].name), "Alt");
    snprintf(sh7.game_ctl.schemes[1].name, sizeof(sh7.game_ctl.schemes[1].name), "Default");
    sh7.game_ctl.schemes[1].bindings[4] = (sd_ctl_bind){SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 35u, 0u}; /* SPACE */
    sh7.game_ctl.radial[0].bind = (sd_ctl_bind){SD_BIND_ZX_KEY, SD_BEHAV_PULSE, 18u, 0u};
    snprintf(sh7.game_ctl.radial[0].label, sizeof(sh7.game_ctl.radial[0].label), "FIRE");
    sh7.active_ctl_scheme = 0u;
    sd_release_profile *p7 = sd_save_find_or_create_profile(&sh7.save.data, sh7.active_game_id);
    assert(p7 != NULL);
    p7->bindings[4] = (sd_btn_binding){SD_BIND_NONE, 0u, 0u, 0u};
    p7->preset_id = SD_PRESET_CUSTOM;
    assert(!sd_shell_step_buttons(&sh7, SD_BTN_X));
    assert(sh7.vm.current == SD_VIEW_CONTROLS && sh7.active_ctl_scheme == 1u);
    assert(strcmp(sh7.save_banner, "Reset to Default") == 0);
    assert(p7->preset_id == SD_PRESET_CUSTOM && p7->bindings[4].kind == SD_BIND_ZX_KEY &&
           p7->bindings[4].code == 35u);
    assert(p7->actions[0].bind.kind == SD_BIND_ZX_KEY && p7->actions[0].bind.code == 18u &&
           strcmp(p7->actions[0].label, "FIRE") == 0);

    /* 8. Randomized pad fuzzing under ASan+UBSan */
    plat.slot_ctx = &sd;
    sd.rom_present = false;
    g_mock_bram_ready = false;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    assert(sh.vm.current == SD_VIEW_LIBRARY);
    uint32_t rng = 0x12345678u;
    const uint32_t btns[] = {SD_BTN_UP, SD_BTN_DOWN, SD_BTN_LEFT, SD_BTN_RIGHT, SD_BTN_L, SD_BTN_R, SD_BTN_X, SD_BTN_Y, SD_BTN_SELECT, SD_BTN_B, SD_BTN_A, 0u};
    for (int i = 0; i < 2000; i++) {
        rng = rng * 1664525u + 1013904223u;
        sd_shell_step_buttons(&sh, btns[rng % (sizeof(btns) / sizeof(btns[0]))]);
        assert(hw.err == 0u && hw.front_write_fault == 0u);
    }

    free(sd.index.buf);
    free(sd.artwork.buf);
    for (int i = 0; i < 4; i++) free(sd.fonts[i].buf);
    printf("OK: companion_ui contracts, cover reuse, CRC fallback & 2000 fuzz steps passed\n");
    return 0;
}
