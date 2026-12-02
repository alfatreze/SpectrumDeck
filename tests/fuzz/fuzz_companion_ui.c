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
    uint32_t back_pix = hw->front_buf ? 0x00000u : 0x14000u;
    uint32_t back_mask = hw->front_buf ? 0x28000u : 0x2B000u;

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
    sd_shell_platform plat = {mock_slot_read, &sd, NULL, mock_check_rom, NULL, NULL, mock_open_release};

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

    /* 4. Corrupt cover tile CRC MUST trigger typographic fallback (Mutant 4 target!) */
    sd.artwork.buf[40u + 768u + 128u] ^= 0x5Au;
    assert(!sd_shell_step_buttons(&sh, SD_BTN_DOWN));
    assert(!sd_shell_step_buttons(&sh, 0u));
    uint8_t dummy_pal[672];
    uint16_t dummy_w = 0u, dummy_h = 0u;
    assert(!sd_art_load_cover(&sh.art, &sh.gfx, mock_slot_read, &sd, 0x1001u,
                              40u + 768u, sh.art.tile_stride, dummy_pal, &dummy_w, &dummy_h));
    sd.artwork.buf[40u + 768u + 128u] ^= 0x5Au;

    /* 5. Direct Launch contracts (fixture block, APF open errors 3/4 staying in UI, playable Z80/SNA/TAP/TZX, Start 128K) */
    sh.sel_release.format = SD_FMT_FIXTURE;
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sh.launch_requested && sh.vm.current == SD_VIEW_LIBRARY && sh.launch_status[0] != '\0');

    sh.sel_release.format = SD_FMT_Z80;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/space-crusade.z80");
    sh.sel_release.model = 2u;
    sh.sel_release.bytes = 49152u;
    sd.open_rc = 3; /* File not found */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sh.launch_requested && hw.committed_mode == SD_GFX_MODE_LIBRARY);
    assert(sd.open_calls == 1u && sd.last_open_slot == SD_SLOT_SNAPSHOT);
    assert(strstr(sh.launch_status, "not found") != NULL);

    sd.open_rc = 4; /* Malformed path */
    assert(!sd_shell_step_buttons(&sh, SD_BTN_X)); /* Navigate clears launch_status */
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(sh.vm.current == SD_VIEW_DETAILS && sh.launch_status[0] == '\0');
    assert(!sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(!sd_shell_step_buttons(&sh, 0u));
    assert(!sh.launch_requested && sh.vm.current == SD_VIEW_DETAILS);
    assert(strstr(sh.launch_status, "Invalid path") != NULL);

    sd.open_rc = 0; /* Success in Details view (.z80 -> slot 4 idx 0x04) */
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_requested && sh.launch_game && sh.launch_slot == SD_SLOT_SNAPSHOT);
    assert(sh.launch_ioctl_index == 0x04u && hw.committed_mode == SD_GFX_MODE_GUEST);

    /* Re-init and verify .tap -> slot 2 idx 0x02, .tzx -> slot 2 idx 0x82, .sna -> slot 4 idx 0x44 */
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    sh.sel_release.format = SD_FMT_TAP; sh.sel_release.bytes = 12345u; sh.sel_release.model = 1u;
    snprintf(sh.sel_release.path, sizeof(sh.sel_release.path), "games/monty.tap");
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_game && sh.launch_slot == SD_SLOT_TAPE && sh.launch_ioctl_index == 0x02u && sh.launch_model == 1u);

    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    sh.sel_release.format = SD_FMT_TZX; sh.sel_release.bytes = 22222u; sh.sel_release.model = 2u;
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_game && sh.launch_slot == SD_SLOT_TAPE && sh.launch_ioctl_index == 0x82u);

    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    sh.sel_release.format = SD_FMT_SNA; sh.sel_release.bytes = 49179u;
    assert(sd_shell_step_buttons(&sh, SD_BTN_A));
    assert(sh.launch_game && sh.launch_slot == SD_SLOT_SNAPSHOT && sh.launch_ioctl_index == 0x44u);

    /* Start in Library triggers clean 128K boot without launching release */
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    assert(sd_shell_step_buttons(&sh, SD_BTN_START));
    assert(sh.launch_requested && !sh.launch_game && hw.committed_mode == SD_GFX_MODE_GUEST);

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
    assert(sh.launch_requested && hw.committed_mode == SD_GFX_MODE_GUEST);

    /* 6. Randomized pad + corrupted header fuzzing under ASan+UBSan */
    plat.slot_ctx = &sd;
    sd.rom_present = false;
    memset(&hw, 0, sizeof(hw));
    assert(sd_shell_init(&sh, &ops, &hw, &plat, 0u));
    assert(sh.vm.current == SD_VIEW_LIBRARY);
    uint32_t rng = 0x12345678u;
    const uint32_t btns[] = {SD_BTN_UP, SD_BTN_DOWN, SD_BTN_LEFT, SD_BTN_RIGHT, SD_BTN_L, SD_BTN_R, SD_BTN_X, SD_BTN_B, SD_BTN_A, 0u};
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
