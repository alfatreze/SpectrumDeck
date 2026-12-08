/* SPDX-License-Identifier: MIT
 * Zero-allocation M2 companion UI shell (Library, Details, Empty, Recovery).
 */
#include "sd_shell.h"
#include "sd_mem.h"
#include "wordmark_sprite.h"

static bool index_read_adapter(void *ctx, uint32_t offset, void *out, uint32_t n) {
    const sd_shell *sh = (const sd_shell *)ctx;
    if (!sh || !sh->plat.slot_read) {
        return false;
    }
    return sh->plat.slot_read(sh->plat.slot_ctx, SD_SLOT_INDEX, offset, out, n);
}

static void append_str(char *dst, uint32_t cap, const char *src) {
    if (!dst || !src || cap == 0u) {
        return;
    }
    uint32_t len = (uint32_t)sd_strlen(dst);
    uint32_t i = 0u;
    while (src[i] != '\0' && len + i + 1u < cap) {
        dst[len + i] = src[i];
        i++;
    }
    dst[len + i] = '\0';
}

static void fmt_u32_2(char *dst, uint32_t v) {
    dst[0] = (char)('0' + ((v / 10u) % 10u));
    dst[1] = (char)('0' + (v % 10u));
}

static void fmt_u32_dec(char *dst, uint32_t v) {
    char tmp[12];
    uint32_t n = 0u;
    if (v == 0u) {
        dst[0] = '0';
        dst[1] = '\0';
        return;
    }
    while (v > 0u && n < sizeof(tmp)) {
        tmp[n++] = (char)('0' + (v % 10u));
        v /= 10u;
    }
    for (uint32_t i = 0u; i < n; i++) {
        dst[i] = tmp[n - 1u - i];
    }
    dst[n] = '\0';
}

static void fmt_counter(char out[16], uint32_t cur_1based, uint32_t total) {
    if (total <= 99u && cur_1based <= 99u) {
        fmt_u32_2(out, cur_1based);
        out[2] = ' ';
        out[3] = '/';
        out[4] = ' ';
        fmt_u32_2(out + 5, total);
        out[7] = '\0';
        return;
    }
    char a[12], b[12];
    fmt_u32_dec(a, cur_1based);
    fmt_u32_dec(b, total);
    size_t al = sd_strlen(a);
    size_t bl = sd_strlen(b);
    if (al + bl + 4u >= 16u) {
        out[0] = '\0';
        return;
    }
    sd_memcpy(out, a, al);
    out[al] = ' ';
    out[al + 1u] = '/';
    out[al + 2u] = ' ';
    sd_memcpy(out + al + 3u, b, bl);
    out[al + 3u + bl] = '\0';
}

static const char *model_name(uint16_t model_id) {
    switch (model_id) {
    case 1u: return "48K";
    case 2u: return "128K";
    case 3u: return "Pentagon";
    default: return "Spectrum";
    }
}

static const sd_catalog_game *selected_game(const sd_shell *sh) {
    if (!sh->has_catalog || sh->page.count == 0u || sh->sel_index < sh->page.first) {
        return NULL;
    }
    uint32_t rel = sh->sel_index - sh->page.first;
    if (rel >= sh->page.count) {
        return NULL;
    }
    return &sh->page.rows[rel];
}

void sd_shell_read_cat_str(const sd_shell *sh, uint32_t off, char *dst, uint32_t cap) {
    if (dst && cap > 0u) {
        dst[0] = '\0';
    }
    if (!sh || !sh->has_catalog || !sh->cat.read || !dst || cap <= 1u || off >= sh->cat.string_bytes) {
        return;
    }
    uint32_t avail = sh->cat.string_bytes - off;
    if (avail > cap - 1u) {
        avail = cap - 1u;
    }
    if (avail > 256u) {
        avail = 256u;
    }
    if (avail == 0u || !sh->cat.read(sh->cat.context, sh->cat.string_offset + off, dst, avail)) {
        dst[0] = '\0';
        return;
    }
    uint32_t len = 0u;
    while (len < avail && dst[len] != '\0') {
        len++;
    }
    if (len == avail) {
        uint32_t end = len;
        uint32_t cont = 0u;
        while (end > 0u && (((uint8_t)dst[end - 1u] & 0xC0u) == 0x80u)) {
            end--;
            cont++;
        }
        if (end > 0u && (uint8_t)dst[end - 1u] >= 0xC0u) {
            uint8_t lead = (uint8_t)dst[end - 1u];
            uint32_t need = 0u;
            if ((lead & 0xE0u) == 0xC0u) {
                need = 1u;
            } else if ((lead & 0xF0u) == 0xE0u) {
                need = 2u;
            } else if ((lead & 0xF8u) == 0xF0u) {
                need = 3u;
            }
            if (cont < need || need == 0u) {
                len = end - 1u;
            }
        } else if (cont > 0u) {
            len = end;
        }
    }
    dst[len] = '\0';
}

static void load_collection_label(sd_shell *sh) {
    if (!sh->has_catalog || !sh->cat.has_nav || sh->active_collection == 0u) {
        sd_memcpy(sh->collection_label, "ALL GAMES", 10u);
        return;
    }
    uint8_t bit = (uint8_t)(sh->active_collection - 1u);
    uint32_t off = (bit < 32u) ? sh->cat.collection_names[bit] : 0xFFFFFFFFu;
    if (off == 0xFFFFFFFFu) {
        sd_memcpy(sh->collection_label, "ALL GAMES", 10u);
        return;
    }
    sd_shell_read_cat_str(sh, off, sh->collection_label, sizeof(sh->collection_label));
    if (sh->collection_label[0] != '\0') {
        return;
    }
    sd_memcpy(sh->collection_label, "COLLECTION", 11u);
}

static void load_selected_release(sd_shell *sh, const sd_catalog_game *g, uint16_t rel_off) {
    if (!g || g->releases == 0u) {
        sh->has_release = false;
        sh->sel_rel_label[0] = '\0';
        return;
    }
    if (rel_off >= g->releases) {
        rel_off = 0u;
    }
    sh->sel_rel_offset = rel_off;
    sh->has_release = (sd_catalog_get_release(&sh->cat, g->first_release + rel_off, &sh->sel_release) == SD_CAT_OK);
    if (sh->has_release) {
        sd_shell_read_cat_str(sh, sh->sel_release.label_offset, sh->sel_rel_label, sizeof(sh->sel_rel_label));
    } else {
        sh->sel_rel_label[0] = '\0';
    }
}

static bool game_matches_filter(const sd_shell *sh, const sd_catalog_game *g) {
    if (sh->active_collection == 0u) {
        return true;
    }
    uint32_t bit = (uint32_t)(sh->active_collection - 1u);
    return (g->collection_mask & (1u << bit)) != 0u;
}

static int32_t find_cover_cache(const sd_shell *sh, const uint8_t id[16]) {
    for (uint8_t i = 0u; i < SD_COVER_CACHE_SLOTS; i++) {
        if (sh->cover_cache[i].valid && sd_memcmp(sh->cover_cache[i].id, id, 16u) == 0) {
            return (int32_t)i;
        }
    }
    return -1;
}

static uint8_t pick_cover_cache_slot(const sd_shell *sh) {
    uint8_t best = 0u;
    uint32_t best_lru = 0xFFFFFFFFu;
    for (uint8_t i = 0u; i < SD_COVER_CACHE_SLOTS; i++) {
        if (!sh->cover_cache[i].valid) {
            return i;
        }
        if (sh->cover_cache[i].lru < best_lru) {
            best_lru = sh->cover_cache[i].lru;
            best = i;
        }
    }
    return best;
}

static void commit_cover_cache(sd_shell *sh, uint8_t slot_idx, const uint8_t id[16],
                               const uint8_t pal[672], uint16_t w, uint16_t h) {
    sd_cover_cache_entry *e = &sh->cover_cache[slot_idx];
    sd_memcpy(e->id, id, 16u);
    sd_memcpy(e->pal, pal, 672u);
    e->sram_addr = SD_SRAM_COVER_ADDR + (uint32_t)slot_idx * SD_COVER_SLOT_STRIDE;
    e->lru = ++sh->cover_lru_tick;
    e->w = w;
    e->h = h;
    e->valid = true;
    sh->active_cover_sram = e->sram_addr;
    sh->active_cover_slot = slot_idx;
}

static void apply_stream_result(sd_shell *sh, uint8_t reveal_start) {
    sh->cover_loading = false;
    if (sh->art_stream.ok) {
        commit_cover_cache(sh, sh->stream_slot, sh->stream_game_id, sh->stream_pal,
                           sh->art_stream.tw, sh->art_stream.th);
        sd_memcpy(sh->cover_pal, sh->stream_pal, 672u);
        sh->art_load_count++;
        sh->has_cover = true;
        sd_vw_set_cover_key(&sh->vm, sh->stream_game_id, sh->art_stream.tw, sh->art_stream.th);
        sd_gfx_set_cover_palette(&sh->gfx, sh->cover_pal);
        sh->cover_reveal = reveal_start;
        sh->cover_reveal_step = 1u;
    } else {
        sh->has_cover = false;
        sh->cover_reveal = 8u;
        sd_vw_clear_cover_key(&sh->vm);
        sd_gfx_clear_cover_palette(&sh->gfx);
    }
}

static void finish_pending_cover_sync(sd_shell *sh) {
    if (!sh->cover_loading) {
        sh->cover_reveal = 8u;
        return;
    }
    while (!sh->art_stream.done) {
        if (!sd_art_stream_step(&sh->art_stream, &sh->art, &sh->gfx, sh->plat.slot_read,
                                sh->plat.slot_ctx, sh->stream_pal, 64u)) {
            break;
        }
    }
    apply_stream_result(sh, 8u);
}

static void sync_selection_assets(sd_shell *sh, bool allow_defer, bool allow_cache) {
    const sd_catalog_game *g = selected_game(sh);
    if (!g) {
        sh->cover_loading = false;
        sh->has_cover = false;
        sh->has_release = false;
        sh->sel_rel_offset = 0u;
        sh->sel_details[0] = '\0';
        sh->sel_rel_label[0] = '\0';
        sh->cover_reveal = 8u;
        sd_vw_clear_cover_key(&sh->vm);
        sd_gfx_clear_cover_palette(&sh->gfx);
        return;
    }

    uint16_t def_off = (g->default_release < g->releases) ? g->default_release : 0u;
    sh->sel_rel_offset = def_off;
    if (g->details_bytes > 0u) {
        sd_shell_read_cat_str(sh, g->details_offset, sh->sel_details, sizeof(sh->sel_details));
    } else {
        sh->sel_details[0] = '\0';
    }

    uint32_t rel_row = sh->sel_index - sh->page.first;
    if (rel_row < SD_CATALOG_PAGE_ROWS && sh->page_rel_valid[rel_row]) {
        sh->sel_release = sh->page_releases[rel_row];
        sh->has_release = true;
    } else {
        uint32_t rel_idx = g->first_release + def_off;
        sh->has_release = (sd_catalog_get_release(&sh->cat, rel_idx, &sh->sel_release) == SD_CAT_OK);
        if (sh->has_release && rel_row < SD_CATALOG_PAGE_ROWS) {
            sh->page_releases[rel_row] = sh->sel_release;
            sh->page_rel_valid[rel_row] = true;
        }
    }
    if (sh->has_release) {
        sd_shell_read_cat_str(sh, sh->sel_release.label_offset, sh->sel_rel_label, sizeof(sh->sel_rel_label));
    } else {
        sh->sel_rel_label[0] = '\0';
    }

    sh->cover_loading = false;

    if (sd_vw_cover_matches(&sh->vm, g->id)) {
        sh->has_cover = true;
        sh->cover_reveal = 8u;
        if (sh->active_cover_sram < SD_SRAM_COVER_ADDR) {
            sh->active_cover_sram = SD_SRAM_COVER_ADDR;
        }
        sd_gfx_set_cover_palette(&sh->gfx, sh->cover_pal);
        return;
    }

    if (allow_cache) {
        int32_t ci = find_cover_cache(sh, g->id);
        if (ci >= 0) {
            sd_cover_cache_entry *e = &sh->cover_cache[ci];
            e->lru = ++sh->cover_lru_tick;
            sd_memcpy(sh->cover_pal, e->pal, 672u);
            sh->active_cover_sram = e->sram_addr;
            sh->active_cover_slot = (uint8_t)ci;
            sh->has_cover = true;
            sh->cover_reveal = 2u;
            sh->cover_reveal_step = 2u;
            sd_vw_set_cover_key(&sh->vm, g->id, e->w, e->h);
            sd_gfx_set_cover_palette(&sh->gfx, sh->cover_pal);
            return;
        }
    }

    if (sh->has_art && g->art_bytes > 0u) {
        uint8_t slot_idx = pick_cover_cache_slot(sh);
        uint32_t dst_addr = SD_SRAM_COVER_ADDR + (uint32_t)slot_idx * SD_COVER_SLOT_STRIDE;
        sh->cover_cache[slot_idx].valid = false;
        if (sd_art_stream_begin(&sh->art_stream, &sh->art, SD_SLOT_ARTWORK,
                                g->art_offset, g->art_bytes, dst_addr)) {
            sh->stream_slot = slot_idx;
            sd_memcpy(sh->stream_game_id, g->id, 16u);
            if (allow_defer) {
                sh->has_cover = false;
                sh->cover_loading = true;
                sh->cover_reveal = 0u;
                sh->cover_reveal_step = 1u;
                sd_vw_clear_cover_key(&sh->vm);
                sd_gfx_clear_cover_palette(&sh->gfx);
                return;
            }
            sh->cover_loading = true;
            finish_pending_cover_sync(sh);
            return;
        }
    }

    sh->has_cover = false;
    sh->cover_reveal = 8u;
    sd_vw_clear_cover_key(&sh->vm);
    sd_gfx_clear_cover_palette(&sh->gfx);
}

static void load_page_for_selection(sd_shell *sh, bool allow_defer, bool allow_cache) {
    if (!sh->has_catalog || sh->cat.games == 0u) {
        sh->page.count = 0u;
        sync_selection_assets(sh, allow_defer, allow_cache);
        return;
    }
    uint32_t new_first = (sh->sel_index / SD_CATALOG_PAGE_ROWS) * SD_CATALOG_PAGE_ROWS;
    if (sh->page.count == 0u || sh->page.first != new_first) {
        for (uint8_t i = 0u; i < SD_CATALOG_PAGE_ROWS; i++) {
            sh->page_rel_valid[i] = false;
        }
        if (sd_catalog_get_page(&sh->cat, new_first, &sh->page) != SD_CAT_OK) {
            sh->has_catalog = false;
            sh->page.count = 0u;
        } else {
            sh->page_first = new_first;
        }
    }
    sync_selection_assets(sh, allow_defer, allow_cache);
}

static void draw_wordmark_header(sd_shell *sh) {
    if (sh->fonts.has_wordmark) {
        sd_gfx_expand_mono(&sh->gfx, 12u, 10u, SD_WORDMARK_W, SD_WORDMARK_H,
                           SD_SRAM_WORDMARK_ADDR, SD_WORDMARK_STRIDE, SD_WORDMARK_BYTES, SD_COL_RED);
    } else {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 12, 24, 220u, SD_COL_RED, "SpectrumDeck");
    }
    for (uint16_t i = 0u; i < 4u; i++) {
        sd_gfx_fill_rect(&sh->gfx, (uint16_t)(12u + i * 16u), 34u, 16u, 3u, (uint8_t)(SD_COL_RED + i));
    }
}

static void draw_cover_card(sd_shell *sh, uint16_t card_x, uint16_t card_y, uint8_t card_bg) {
    sd_gfx_fill_rect(&sh->gfx, card_x, card_y, 80u, 104u, card_bg);
    if (sh->cover_loading) {
        sd_gfx_fill_rect(&sh->gfx, card_x, card_y, 80u, 1u, SD_COL_DARK_LINE);
        sd_gfx_fill_rect(&sh->gfx, card_x, (uint16_t)(card_y + 103u), 80u, 1u, SD_COL_DARK_LINE);
        sd_gfx_fill_rect(&sh->gfx, card_x, card_y, 1u, 104u, SD_COL_DARK_LINE);
        sd_gfx_fill_rect(&sh->gfx, (uint16_t)(card_x + 79u), card_y, 1u, 104u, SD_COL_DARK_LINE);
        for (uint16_t i = 0u; i < 4u; i++) {
            uint8_t top_col = (i & 1u) ? SD_COL_RED : SD_COL_CYAN;
            uint8_t bot_col = (i & 1u) ? SD_COL_CYAN : SD_COL_RED;
            sd_gfx_fill_rect(&sh->gfx, (uint16_t)(card_x + 2u + i * 19u), (uint16_t)(card_y + 2u), 19u, 4u, top_col);
            sd_gfx_fill_rect(&sh->gfx, (uint16_t)(card_x + 2u + i * 19u), (uint16_t)(card_y + 98u), 19u, 4u, bot_col);
        }
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R,
                          (int16_t)(card_x + 17u), (int16_t)(card_y + 52u), 60u, SD_COL_MUTED_INK, "LOAD \"\"");
        for (uint16_t i = 0u; i < 4u; i++) {
            sd_gfx_fill_rect(&sh->gfx, (uint16_t)(card_x + 16u + i * 12u), (uint16_t)(card_y + 58u),
                             12u, 2u, (uint8_t)(SD_COL_RED + i));
        }
        return;
    }
    if (sh->has_cover && sh->vm.cover_w > 0u && sh->vm.cover_h > 0u) {
        sd_gfx_set_cover_palette(&sh->gfx, sh->cover_pal);
        uint16_t cx = (uint16_t)(card_x + (80u - sh->vm.cover_w) / 2u);
        uint16_t cy = (uint16_t)(card_y + (104u - sh->vm.cover_h) / 2u);
        if (sh->cover_reveal < 8u && sh->vm.current == SD_VIEW_LIBRARY) {
            uint8_t flash_col = (sh->cover_reveal & 1u) ? SD_COL_CYAN : SD_COL_RED;
            sd_gfx_fill_rect(&sh->gfx, card_x, card_y, 80u, 2u, flash_col);
            sd_gfx_fill_rect(&sh->gfx, card_x, (uint16_t)(card_y + 102u), 80u, 2u, flash_col);
            for (uint16_t by = 0u; by < sh->vm.cover_h; by = (uint16_t)(by + 8u)) {
                uint16_t bh = sh->cover_reveal;
                if (by + bh > sh->vm.cover_h) {
                    bh = (uint16_t)(sh->vm.cover_h - by);
                }
                sd_gfx_blit_indexed(&sh->gfx, cx, (uint16_t)(cy + by), sh->vm.cover_w, bh,
                                    sh->active_cover_sram + (uint32_t)by * sh->vm.cover_w,
                                    sh->vm.cover_w, (uint32_t)sh->vm.cover_w * (uint32_t)bh);
            }
        } else {
            sd_gfx_blit_indexed(&sh->gfx, cx, cy, sh->vm.cover_w, sh->vm.cover_h,
                                sh->active_cover_sram, sh->vm.cover_w,
                                (uint32_t)sh->vm.cover_w * (uint32_t)sh->vm.cover_h);
        }
    } else {
        const sd_catalog_game *g = selected_game(sh);
        const char *label = g ? g->title : "NO COVER";
        sd_font_draw_wrapped(&sh->fonts, &sh->gfx, SD_FONT_12B,
                             (int16_t)(card_x + 6u), (int16_t)(card_y + 24u), 68u, 14u, 5u,
                             SD_COL_MUTED_INK, label);
    }
}

static void set_launch_status(sd_shell *sh, const char *msg) {
    size_t n = msg ? sd_strlen(msg) : 0u;
    if (n >= sizeof(sh->launch_status)) {
        n = sizeof(sh->launch_status) - 1u;
    }
    if (n > 0u) {
        sd_memcpy(sh->launch_status, msg, n);
    }
    sh->launch_status[n] = '\0';
    sd_vw_invalidate(&sh->vm, SD_DIRTY_FOOTER);
}

void sd_shell_draw_cover_card_at(sd_shell *sh, uint16_t card_x, uint16_t card_y, uint8_t card_bg) {
    draw_cover_card(sh, card_x, card_y, card_bg);
}

static void set_active_game_context(sd_shell *sh, const uint8_t game_id[16], const char *title) {
    if (game_id) {
        sd_memcpy(sh->active_game_id, game_id, 16u);
    } else {
        sd_memset(sh->active_game_id, 0u, 16u);
    }
    size_t n = title ? sd_strlen(title) : 0u;
    if (n >= sizeof(sh->loading_title)) n = sizeof(sh->loading_title) - 1u;
    if (n > 0u) sd_memcpy(sh->loading_title, title, n);
    sh->loading_title[n] = '\0';
}

void sd_shell_load_game_controls(sd_shell *sh, uint32_t game_index, const uint8_t game_id[16]) {
    if (!sh) return;
    sh->has_game_ctl = false;
    sh->active_ctl_scheme = 0u;
    sh->radial_sel = 0u;
    if (game_id && sh->has_catalog && sh->cat.has_ctl && game_index < sh->cat.games) {
        if (sd_catalog_find_controls(&sh->cat, game_index, &sh->game_ctl) == SD_CAT_OK) {
            sh->has_game_ctl = true;
            sh->active_ctl_scheme =
                (sh->game_ctl.default_scheme < sh->game_ctl.scheme_count)
                    ? sh->game_ctl.default_scheme
                    : 0u;
        }
    }
    if (sh->has_game_ctl) {
        sd_btn_binding lb[4];
        for (uint32_t i = 0u; i < 4u; i++) {
            lb[i].kind = sh->game_ctl.layer_binds[i].kind;
            lb[i].behavior = sh->game_ctl.layer_binds[i].behavior;
            lb[i].code = sh->game_ctl.layer_binds[i].code;
            lb[i].flags = sh->game_ctl.layer_binds[i].flags;
        }
        sd_router_set_layer_binds(&sh->router, lb);
        sd_router_set_macro(&sh->router, sh->game_ctl.macro, sh->game_ctl.macro_len);
    } else {
        sd_router_set_layer_binds(&sh->router, NULL);
        sd_router_set_macro(&sh->router, NULL, 0u);
    }
}

static void prepare_loading_curtain(sd_shell *sh, const uint8_t game_id[16], const char *title) {
    set_active_game_context(sh, game_id, title);
    sd_memcpy(sh->loading_stage, "Loading Spectrum ROM...", 24u);
    sh->loading_curtain_active = true;
    sd_vw_switch(&sh->vm, SD_VIEW_LOADING, sh, false);
    sd_shell_render_current(sh);
}

static void try_launch_guest(sd_shell *sh) {
    sh->launch_game = false;
    sh->launch_status[0] = '\0';
    sh->active_first_release = 0u;
    sh->active_release_count = 0u;
    sh->active_release_idx = 0u;
    sd_shell_load_game_controls(sh, 0xFFFFFFFFu, NULL);
    if (sh->plat.check_boot_rom) {
        sh->has_boot_rom = sh->plat.check_boot_rom(sh->plat.slot_ctx);
    }
    if (!sh->has_boot_rom) {
        sd_vw_switch(&sh->vm, SD_VIEW_RECOVERY, sh, true);
        return;
    }
    prepare_loading_curtain(sh, NULL, "ZX Spectrum 128K");
    sh->launch_requested = true;
}

static void try_launch_selected(sd_shell *sh) {
    if (!sh->has_catalog || sh->cat.games == 0u || !sh->has_release) {
        set_launch_status(sh, "Release unavailable (Start 128K)");
        return;
    }
    const sd_catalog_game *g = selected_game(sh);
    set_active_game_context(sh, g ? g->id : NULL, g ? g->title : "ZX Spectrum");
    sd_shell_load_game_controls(sh, g ? sh->sel_index : 0xFFFFFFFFu, g ? g->id : NULL);

    uint16_t slot = 0u;
    uint8_t idx = 0u;
    switch (sh->sel_release.format) {
    case SD_FMT_TAP: slot = SD_SLOT_TAPE; idx = 0x02u; break;
    case SD_FMT_TZX: slot = SD_SLOT_TAPE; idx = 0x82u; break;
    case SD_FMT_Z80: slot = SD_SLOT_SNAPSHOT; idx = 0x04u; break;
    case SD_FMT_SNA: slot = SD_SLOT_SNAPSHOT; idx = 0x44u; break;
    case SD_FMT_FIXTURE:
        set_launch_status(sh, "Fixture item (Start: 128K)");
        return;
    default:
        sd_shell_fail_launch(sh, "Unsupported release format",
                             "Use TAP, TZX, Z80, or SNA release", false);
        return;
    }

    if (sh->plat.check_boot_rom) {
        sh->has_boot_rom = sh->plat.check_boot_rom(sh->plat.slot_ctx);
    }
    if (!sh->has_boot_rom) {
        sh->launch_status[0] = '\0';
        sd_vw_switch(&sh->vm, SD_VIEW_RECOVERY, sh, true);
        return;
    }
    sh->launch_game = true;
    if (sh->sel_release.bytes == 0u) {
        sd_shell_fail_launch(sh, "Empty game file (0 bytes)",
                             "Replace file and re-sync library", false);
        return;
    }
    if (sh->plat.open_release_slot) {
        int rc = sh->plat.open_release_slot(sh->plat.slot_ctx, slot, sh->sel_release.path);
        if (rc != 0 && rc != 1) {
            if (rc == 3) {
                sd_shell_fail_launch(sh, "File not found on SD",
                                     "Check path or re-sync library", true);
            } else if (rc == 4) {
                sd_shell_fail_launch(sh, "Invalid file path",
                                     "Re-sync library with Tau Omega", false);
            } else {
                sd_shell_fail_launch(sh, "SD open failed",
                                     "Check SD card and try again", true);
            }
            return;
        }
    }
    sh->launch_status[0] = '\0';
    sh->launch_slot = slot;
    sh->launch_ioctl_index = idx;
    uint8_t model_ovr = 0u;
    (void)sd_save_resolve_settings(&sh->save.data, sh->active_game_id, &model_ovr);
    sh->launch_model = (model_ovr != 0u) ? (uint16_t)model_ovr : sh->sel_release.model;
    sh->launch_format = sh->sel_release.format;
    sh->launch_bytes = sh->sel_release.bytes;
    sh->active_first_release = g ? g->first_release : 0u;
    sh->active_release_count = g ? g->releases : 0u;
    sh->active_release_idx = sh->sel_rel_offset;
    prepare_loading_curtain(sh, g ? g->id : NULL, g ? g->title : "ZX Spectrum");
    sh->launch_requested = true;
}

void sd_shell_retry_launch(sd_shell *sh) {
    if (!sh) return;
    sh->load_error_reason[0] = '\0';
    sh->load_error_hint[0] = '\0';
    sh->launch_status[0] = '\0';
    if (sh->launch_game) {
        try_launch_selected(sh);
    } else {
        try_launch_guest(sh);
    }
}

static void cycle_collection(sd_shell *sh, int32_t dir) {
    if (!sh->has_catalog || !sh->cat.has_nav || sh->cat.games == 0u) {
        return;
    }
    uint8_t cur = sh->active_collection;
    for (uint32_t step = 0u; step < 33u; step++) {
        int32_t next = (int32_t)cur + dir;
        if (next < 0) {
            next = 32;
        } else if (next > 32) {
            next = 0;
        }
        cur = (uint8_t)next;
        if (cur == 0u || sh->cat.collection_names[cur - 1u] != 0xFFFFFFFFu) {
            break;
        }
    }
    sh->active_collection = cur;
    load_collection_label(sh);
    if (cur > 0u) {
        /* Jump to first matching game if current doesn't match. */
        const sd_catalog_game *g = selected_game(sh);
        if (!g || !game_matches_filter(sh, g)) {
            sd_catalog_page probe;
            for (uint32_t base = 0u; base < sh->cat.games; base += SD_CATALOG_PAGE_ROWS) {
                if (sd_catalog_get_page(&sh->cat, base, &probe) != SD_CAT_OK) {
                    break;
                }
                for (uint32_t r = 0u; r < probe.count; r++) {
                    if (game_matches_filter(sh, &probe.rows[r])) {
                        sh->sel_index = base + r;
                        load_page_for_selection(sh, true, true);
                        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
                        return;
                    }
                }
            }
        }
    }
    sd_vw_invalidate(&sh->vm, SD_DIRTY_HEADER | SD_DIRTY_LIST);
}

/* ---- LIBRARY VIEW ---- */
static uint8_t az_bucket_for_title(const char *title) {
    if (!title || title[0] == '\0') return 0u;
    char ch = title[0];
    if (ch >= 'a' && ch <= 'z') ch = (char)(ch - 'a' + 'A');
    if (ch >= 'A' && ch <= 'Z') return (uint8_t)(1u + (uint8_t)(ch - 'A'));
    return 0u;
}

static uint8_t step_az_idx(const sd_shell *sh, uint8_t cur, int32_t dir) {
    for (uint32_t step = 0u; step < 27u; step++) {
        int32_t n = (int32_t)cur + dir;
        if (n < 0) n = 26;
        if (n > 26) n = 0;
        cur = (uint8_t)n;
        if (sh->cat.az_jump[cur] != 0xFFFFFFFFu && sh->cat.az_jump[cur] < sh->cat.games) {
            return cur;
        }
    }
    return cur;
}

static const char *fmt_short_name(uint16_t fmt) {
    switch (fmt) {
    case SD_FMT_TAP: return "TAP";
    case SD_FMT_TZX: return "TZX";
    case SD_FMT_Z80: return "Z80";
    case SD_FMT_SNA: return "SNA";
    default: return "";
    }
}

static void lib_enter(void *ctx) {
    sd_shell *sh = (sd_shell *)ctx;
    sh->az_open = false;
    load_page_for_selection(sh, false, false);
}

static void lib_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_INK);
    draw_wordmark_header(sh);

    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 56, 220u, SD_COL_MUTED_INK, sh->collection_label);
    char cnt[16];
    fmt_counter(cnt, sh->sel_index + 1u, sh->cat.games);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 256, 56, 56u, SD_COL_MUTED_INK, cnt);

    draw_cover_card(sh, 12u, 68u, SD_COL_DARK_CARD);

    const sd_catalog_game *g = selected_game(sh);
    if (g && sh->has_release) {
        sd_gfx_fill_rect(&sh->gfx, 12u, 180u, 80u, 1u, SD_COL_DARK_LINE);
        char tag[20];
        const char *m = model_name(sh->sel_release.model);
        const char *f = fmt_short_name(sh->sel_release.format);
        size_t ml = sd_strlen(m);
        if (ml >= sizeof(tag)) ml = sizeof(tag) - 1u;
        sd_memcpy(tag, m, ml);
        if (f[0] != '\0' && ml + 3u + sd_strlen(f) < sizeof(tag)) {
            sd_memcpy(tag + ml, " / ", 3u);
            ml += 3u;
            size_t fl = sd_strlen(f);
            sd_memcpy(tag + ml, f, fl);
            ml += fl;
        }
        tag[ml] = '\0';
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 198, 82u, SD_COL_MUTED_INK, tag);
    }

    for (uint8_t row = 0u; row < sh->page.count; row++) {
        uint16_t ry = (uint16_t)(68u + (uint16_t)row * 30u);
        uint32_t gi = sh->page.first + row;
        bool is_sel = (gi == sh->sel_index);
        if (is_sel) {
            sd_gfx_fill_rect(&sh->gfx, 104u, ry, 204u, 26u, SD_COL_PAPER);
        }
        char row_text[64];
        row_text[0] = is_sel ? '>' : ' ';
        row_text[1] = ' ';
        size_t tlen = sd_strlen(sh->page.rows[row].title);
        if (tlen > sizeof(row_text) - 3u) {
            tlen = sizeof(row_text) - 3u;
        }
        sd_memcpy(row_text + 2, sh->page.rows[row].title, tlen);
        row_text[2u + tlen] = '\0';
        sd_font_draw_text(&sh->fonts, &sh->gfx, is_sel ? SD_FONT_14B : SD_FONT_12B,
                          110, (int16_t)(ry + 18u), 192u,
                          is_sel ? SD_COL_INK : SD_COL_PAPER, row_text);
    }

    if (sh->az_open && sh->cat.has_nav) {
        sd_gfx_fill_rect(&sh->gfx, 12u, 222u, 296u, 32u, SD_COL_DARK_CARD);
        sd_gfx_fill_rect(&sh->gfx, 12u, 222u, 296u, 1u, SD_COL_CYAN);
        for (uint8_t i = 0u; i < 27u; i++) {
            uint16_t lx = (uint16_t)(19u + (uint16_t)i * 10u);
            char glyph[2];
            glyph[0] = (i == 0u) ? '#' : (char)('A' + i - 1u);
            glyph[1] = '\0';
            bool sel = (i == sh->az_idx);
            bool has = (sh->cat.az_jump[i] != 0xFFFFFFFFu && sh->cat.az_jump[i] < sh->cat.games);
            if (sel) {
                sd_gfx_fill_rect(&sh->gfx, lx, 231u, 10u, 14u, SD_COL_YELLOW);
            }
            sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                              (int16_t)(lx + 2u), 242, 10u,
                              sel ? SD_COL_INK : (has ? SD_COL_PAPER : SD_COL_DARK_LINE), glyph);
        }
    } else if (sh->launch_status[0] != '\0') {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 240, 296u, SD_COL_RED, sh->launch_status);
    } else if (g && sh->has_release) {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 240, 296u,
                          SD_COL_MUTED_INK, sh->sel_release.path);
    }
    sd_gfx_fill_rect(&sh->gfx, 12u, 260u, 296u, 1u, SD_COL_DARK_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 276, 296u, SD_COL_PAPER,
                      sh->az_open ? "Left/Right Letter   A Jump   B Cancel"
                                  : (sh->cat.has_nav ? "A Play  X Info  Y Settings  SEL A-Z"
                                                     : "A Play  X Info  Y Settings  Start 128K"));
}

static bool lib_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (!sh->has_catalog || sh->cat.games == 0u) {
        return false;
    }
    if (sh->az_open && sh->cat.has_nav) {
        if (btn & (SD_BTN_SELECT | SD_BTN_B)) {
            sh->az_open = false;
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
        if (btn & (SD_BTN_LEFT | SD_BTN_L)) {
            sh->az_idx = step_az_idx(sh, sh->az_idx, -1);
            sd_vw_invalidate(&sh->vm, SD_DIRTY_FOOTER | SD_DIRTY_LIST);
            return true;
        }
        if (btn & (SD_BTN_RIGHT | SD_BTN_R)) {
            sh->az_idx = step_az_idx(sh, sh->az_idx, 1);
            sd_vw_invalidate(&sh->vm, SD_DIRTY_FOOTER | SD_DIRTY_LIST);
            return true;
        }
        if (btn & SD_BTN_A) {
            uint32_t target = sh->cat.az_jump[sh->az_idx];
            sh->az_open = false;
            if (target != 0xFFFFFFFFu && target < sh->cat.games) {
                sh->launch_status[0] = '\0';
                sh->sel_index = target;
                load_page_for_selection(sh, true, true);
            }
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
        return false;
    }
    if ((btn & SD_BTN_SELECT) && sh->cat.has_nav) {
        const sd_catalog_game *g = selected_game(sh);
        uint8_t cur = g ? az_bucket_for_title(g->title) : 0u;
        if (sh->cat.az_jump[cur] == 0xFFFFFFFFu || sh->cat.az_jump[cur] >= sh->cat.games) {
            cur = step_az_idx(sh, cur, 1);
        }
        if (sh->cat.az_jump[cur] != 0xFFFFFFFFu && sh->cat.az_jump[cur] < sh->cat.games) {
            sh->az_idx = cur;
            sh->az_open = true;
            sh->launch_status[0] = '\0';
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
    }
    uint32_t next = sh->sel_index;
    if (btn & SD_BTN_DOWN) {
        next = (sh->sel_index + 1u < sh->cat.games) ? (sh->sel_index + 1u) : 0u;
    } else if (btn & SD_BTN_UP) {
        next = (sh->sel_index > 0u) ? (sh->sel_index - 1u) : (sh->cat.games - 1u);
    } else if (btn & SD_BTN_R) {
        next = (sh->sel_index + SD_CATALOG_PAGE_ROWS < sh->cat.games) ?
               (sh->sel_index + SD_CATALOG_PAGE_ROWS) : (sh->cat.games - 1u);
    } else if (btn & SD_BTN_L) {
        next = (sh->sel_index >= SD_CATALOG_PAGE_ROWS) ? (sh->sel_index - SD_CATALOG_PAGE_ROWS) : 0u;
    } else if (btn & SD_BTN_LEFT) {
        sh->launch_status[0] = '\0';
        cycle_collection(sh, -1);
        return true;
    } else if (btn & SD_BTN_RIGHT) {
        sh->launch_status[0] = '\0';
        cycle_collection(sh, 1);
        return true;
    } else if (btn & SD_BTN_X) {
        sh->launch_status[0] = '\0';
        finish_pending_cover_sync(sh);
        sd_vw_switch(&sh->vm, SD_VIEW_DETAILS, sh, true);
        return true;
    } else if (btn & SD_BTN_Y) {
        sh->launch_status[0] = '\0';
        finish_pending_cover_sync(sh);
        sd_shell_open_settings(sh, 0u, SD_VIEW_LIBRARY);
        return true;
    } else if (btn & SD_BTN_A) {
        sh->cover_loading = false;
        try_launch_selected(sh);
        return true;
    } else if (btn & SD_BTN_START) {
        sh->cover_loading = false;
        try_launch_guest(sh);
        return true;
    }

    if (next != sh->sel_index) {
        sh->launch_status[0] = '\0';
        sh->sel_index = next;
        load_page_for_selection(sh, true, true);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        return true;
    }
    return false;
}

/* ---- DETAILS VIEW ---- */
static void details_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    const sd_catalog_game *g = selected_game(sh);
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_PAPER);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, 4u, SD_GFX_HEIGHT, SD_COL_BLUE);

    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 14, 22, 160u, SD_COL_BLUE, "GAME DETAILS");
    if (g) {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_20B, 14, 48, 294u, SD_COL_INK, g->title);
    }
    draw_cover_card(sh, 14u, 62u, SD_COL_LIGHT_LINE);

    if (sh->has_release) {
        uint8_t model_ovr = 0u;
        const sd_release_profile *prof = g ? sd_save_find_profile(&sh->save.data, g->id) : NULL;
        if (g) (void)sd_save_resolve_settings(&sh->save.data, g->id, &model_ovr);
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 106, 78, 110u, SD_COL_INK,
                          model_name(model_ovr != 0u ? (uint16_t)model_ovr : sh->sel_release.model));
        if (sd_save_profile_has_overrides(prof)) {
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 212, 78, 96u, SD_COL_BLUE, "[Custom]");
        }
        const char *desc = (sh->sel_details[0] != '\0') ? sh->sel_details : sh->sel_release.path;
        if (g && g->releases > 1u) {
            char sel_row[64];
            char num[12];
            sel_row[0] = '\0';
            append_str(sel_row, sizeof(sel_row), "< ");
            fmt_u32_dec(num, (uint32_t)sh->sel_rel_offset + 1u);
            append_str(sel_row, sizeof(sel_row), num);
            append_str(sel_row, sizeof(sel_row), "/");
            fmt_u32_dec(num, (uint32_t)g->releases);
            append_str(sel_row, sizeof(sel_row), num);
            append_str(sel_row, sizeof(sel_row), " ");
            append_str(sel_row, sizeof(sel_row), sh->sel_rel_label[0] ? sh->sel_rel_label : "Side");
            append_str(sel_row, sizeof(sel_row), " >");
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 106, 98, 198u, SD_COL_BLUE, sel_row);
            sd_font_draw_wrapped(&sh->fonts, &sh->gfx, SD_FONT_12R, 106, 118, 198u, 15u, 5u,
                                 SD_COL_MUTED_PAPER, desc);
        } else {
            sd_font_draw_wrapped(&sh->fonts, &sh->gfx, SD_FONT_12R, 106, 102, 198u, 15u, 6u,
                                 SD_COL_MUTED_PAPER, desc);
        }
        if (sh->sel_details[0] != '\0') {
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 214, 292u,
                              SD_COL_MUTED_PAPER, sh->sel_release.path);
        }
    } else {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 106, 102, 198u, SD_COL_MUTED_PAPER,
                          "Release file info unavailable");
    }
    if (sh->launch_status[0] != '\0') {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 236, 292u, SD_COL_RED, sh->launch_status);
    } else if (g && g->releases > 1u) {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 236, 292u, SD_COL_MUTED_PAPER,
                          "Left/Right Side  X Settings  Y Controls");
    } else {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 236, 292u, SD_COL_MUTED_PAPER,
                          "X customizes game, Y maps controls.");
    }
    sd_gfx_fill_rect(&sh->gfx, 14u, 260u, 292u, 1u, SD_COL_LIGHT_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 276, 292u, SD_COL_INK,
                      "A Play  X Settings  Y Controls  B Back");
}

static bool details_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (btn & (SD_BTN_LEFT | SD_BTN_RIGHT)) {
        const sd_catalog_game *g = selected_game(sh);
        if (g && g->releases > 1u) {
            uint16_t cur = (sh->sel_rel_offset < g->releases) ? sh->sel_rel_offset : 0u;
            uint16_t next_off = (btn & SD_BTN_LEFT)
                ? (uint16_t)((cur + g->releases - 1u) % g->releases)
                : (uint16_t)((cur + 1u) % g->releases);
            sh->launch_status[0] = '\0';
            load_selected_release(sh, g, next_off);
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
    }
    if (btn & SD_BTN_B) {
        sh->launch_status[0] = '\0';
        sd_vw_back(&sh->vm, sh);
        return true;
    }
    if (btn & SD_BTN_X) {
        const sd_catalog_game *g = selected_game(sh);
        set_active_game_context(sh, g ? g->id : NULL, g ? g->title : "ZX Spectrum");
        sd_shell_open_settings(sh, 1u, SD_VIEW_DETAILS);
        return true;
    }
    if (btn & SD_BTN_Y) {
        const sd_catalog_game *g = selected_game(sh);
        if (g) sd_memcpy(sh->active_game_id, g->id, 16u);
        sd_shell_load_game_controls(sh, g ? sh->sel_index : 0xFFFFFFFFu, g ? g->id : NULL);
        sh->ctrl_sel = 0u;
        sh->ctrl_scroll = 0u;
        sh->ctrl_return_view = SD_VIEW_DETAILS;
        sh->save_banner[0] = '\0';
        sd_vw_switch(&sh->vm, SD_VIEW_CONTROLS, sh, false);
        return true;
    }
    if (btn & SD_BTN_A) {
        try_launch_selected(sh);
        return true;
    }
    if (btn & SD_BTN_START) {
        try_launch_guest(sh);
        return true;
    }
    return false;
}

/* ---- EMPTY LIBRARY VIEW ---- */
static void empty_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_clear_cover_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_INK);
    draw_wordmark_header(sh);

    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_20B, 12, 104, 296u, SD_COL_PAPER, "No library found");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 134, 296u, SD_COL_MUTED_INK,
                      "Copy index & artwork onto SD card");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 152, 296u, SD_COL_MUTED_INK,
                      "or press Start to boot ZX Spectrum 128K.");
    sd_gfx_fill_rect(&sh->gfx, 12u, 180u, 236u, 26u, SD_COL_PAPER);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 20, 197, 220u, SD_COL_INK,
                      "Start  Boot ZX Spectrum 128K");
    sd_gfx_fill_rect(&sh->gfx, 12u, 260u, 296u, 1u, SD_COL_DARK_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 276, 296u, SD_COL_MUTED_INK,
                      "Y Settings   B Rescan SD   Guest: Held");
}

static void mount_catalog_and_art(sd_shell *sh) {
    sh->has_catalog = false;
    sh->has_art = false;
    sh->has_cover = false;
    sh->has_release = false;
    sh->cover_loading = false;
    sh->cover_reveal = 8u;
    sh->page.count = 0u;
    for (uint8_t i = 0u; i < SD_CATALOG_PAGE_ROWS; i++) {
        sh->page_rel_valid[i] = false;
    }
    for (uint8_t i = 0u; i < SD_COVER_CACHE_SLOTS; i++) {
        sh->cover_cache[i].valid = false;
    }
    sd_vw_clear_cover_key(&sh->vm);

    if (sh->catalog_file_bytes >= 64u) {
        if (sd_catalog_open(&sh->cat, index_read_adapter, sh, sh->catalog_file_bytes) == SD_CAT_OK &&
            sh->cat.games > 0u) {
            sh->has_catalog = true;
            sh->sel_index = 0u;
            sh->active_collection = 0u;
            load_collection_label(sh);
        }
    } else if (sh->plat.slot_read) {
        /* Infer catalog byte size from SDEKIDX1 header bytes 16..19 (file_bytes) when host doesn't pass size. */
        uint8_t hdr[64];
        if (sh->plat.slot_read(sh->plat.slot_ctx, SD_SLOT_INDEX, 0u, hdr, sizeof(hdr)) &&
            sd_memcmp(hdr, "SDEKIDX1", 8u) == 0) {
            uint32_t total = (uint32_t)hdr[16] | ((uint32_t)hdr[17] << 8) |
                             ((uint32_t)hdr[18] << 16) | ((uint32_t)hdr[19] << 24);
            if (total >= 64u &&
                sd_catalog_open(&sh->cat, index_read_adapter, sh, total) == SD_CAT_OK &&
                sh->cat.games > 0u) {
                sh->has_catalog = true;
                sh->sel_index = 0u;
                sh->active_collection = 0u;
                load_collection_label(sh);
            }
        }
    }
    sh->has_art = sd_art_mount(&sh->art, sh->plat.slot_read, sh->plat.slot_ctx, SD_SLOT_ARTWORK);
}

static bool empty_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (btn & (SD_BTN_A | SD_BTN_START)) {
        try_launch_guest(sh);
        return true;
    }
    if (btn & SD_BTN_Y) {
        sd_shell_open_settings(sh, 0u, SD_VIEW_EMPTY);
        return true;
    }
    if (btn & SD_BTN_B) {
        mount_catalog_and_art(sh);
        if (sh->has_catalog) {
            sd_vw_switch(&sh->vm, SD_VIEW_LIBRARY, sh, false);
        } else {
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        }
        return true;
    }
    return false;
}

/* ---- RECOVERY VIEW ---- */
static void recovery_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_clear_cover_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_PAPER);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, 4u, SD_GFX_HEIGHT, SD_COL_RED);

    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 16, 26, 160u, SD_COL_RED, "RECOVERY");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_20B, 16, 74, 288u, SD_COL_INK, "Missing Spectrum ROM");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 16, 108, 288u, SD_COL_MUTED_PAPER,
                      "Place valid 48K/128K boot.rom in");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 16, 126, 288u, SD_COL_MUTED_PAPER,
                      "Assets/spectrumdeck/alfatreze.SpectrumDeck");
    sd_gfx_fill_rect(&sh->gfx, 16u, 164u, 232u, 26u, SD_COL_INK);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 24, 181, 216u, SD_COL_PAPER,
                      "A Retry   B Back to Library");
    sd_gfx_fill_rect(&sh->gfx, 16u, 260u, 288u, 1u, SD_COL_LIGHT_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 16, 276, 288u, SD_COL_MUTED_PAPER,
                      "B Back   Guest: Held");
}

static bool recovery_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (btn & (SD_BTN_A | SD_BTN_START)) {
        try_launch_guest(sh);
        return true;
    }
    if (btn & SD_BTN_B) {
        if (!sd_vw_back(&sh->vm, sh)) {
            sd_vw_switch(&sh->vm, sh->has_catalog ? SD_VIEW_LIBRARY : SD_VIEW_EMPTY, sh, false);
        }
        return true;
    }
    return false;
}

static uint8_t present_mode_for_view(const sd_shell *sh) {
    if (sh->vm.current == SD_VIEW_ACTION_TRAY ||
        sh->vm.current == SD_VIEW_VKB ||
        sh->vm.current == SD_VIEW_RADIAL) {
        return SD_GFX_MODE_OVERLAY;
    }
    return SD_GFX_MODE_LIBRARY;
}

void sd_shell_render_current(sd_shell *sh) {
    if (!sh || sh->vm.current == SD_VIEW_NONE) {
        return;
    }
    if (sd_vw_step_frame(&sh->vm, sh)) {
        sd_gfx_present(&sh->gfx, present_mode_for_view(sh), 50000u);
    }
}

static void render_and_present(sd_shell *sh) {
    sd_shell_render_current(sh);
}

static void show_boot_splash(sd_shell *sh) {
    sd_gfx_set_ui_palette(&sh->gfx);
    bool loaded = false;
    if (sh->plat.slot_read) {
        uint8_t hdr[16];
        static const uint8_t k_magic[8] = {'S', 'D', 'K', 'S', 'P', 'L', '1', '\0'};
        if (sh->plat.slot_read(sh->plat.slot_ctx, SD_SLOT_SPLASH, 0u, hdr, 16u) &&
            sd_memcmp(hdr, k_magic, 8u) == 0 &&
            ((uint16_t)hdr[8] | ((uint16_t)hdr[9] << 8)) == SD_GFX_WIDTH &&
            ((uint16_t)hdr[10] | ((uint16_t)hdr[11] << 8)) == SD_GFX_HEIGHT &&
            sh->plat.slot_read(sh->plat.slot_ctx, SD_SLOT_SPLASH, 16u, sh->cover_pal, 672u)) {
            sd_gfx_set_cover_palette(&sh->gfx, sh->cover_pal);
            loaded = true;
            uint8_t chunk[512];
            uint32_t sd_off = 16u + 672u;
            for (uint16_t strip = 0u; strip < 18u && loaded; strip++) {
                uint32_t sram_off = 0u;
                for (uint8_t blk = 0u; blk < 10u; blk++) {
                    if (!sh->plat.slot_read(sh->plat.slot_ctx, SD_SLOT_SPLASH, sd_off, chunk, 512u) ||
                        !sd_gfx_sram_write(&sh->gfx, SD_SRAM_COVER_ADDR + sram_off, chunk, 512u)) {
                        loaded = false;
                        break;
                    }
                    sd_off += 512u;
                    sram_off += 512u;
                }
                if (loaded) {
                    sd_gfx_blit_indexed(&sh->gfx, 0u, (uint16_t)(strip * 16u),
                                        SD_GFX_WIDTH, 16u, SD_SRAM_COVER_ADDR, SD_GFX_WIDTH, 5120u);
                    sd_gfx_drain(&sh->gfx, 50000u);
                }
            }
        }
    }
    if (!loaded) {
        sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_INK);
        sd_gfx_sram_write(&sh->gfx, SD_SRAM_WORDMARK_ADDR, sd_wordmark_bitmap, SD_WORDMARK_BYTES);
        sd_gfx_expand_mono(&sh->gfx, 78u, 120u, SD_WORDMARK_W, SD_WORDMARK_H,
                           SD_SRAM_WORDMARK_ADDR, SD_WORDMARK_STRIDE, SD_WORDMARK_BYTES, SD_COL_PAPER);
        for (uint16_t i = 0u; i < 4u; i++) {
            sd_gfx_fill_rect(&sh->gfx, (uint16_t)(78u + i * 41u), 148u, 41u, 4u,
                             (uint8_t)(SD_COL_RED + i));
        }
    }
    sd_gfx_present(&sh->gfx, SD_GFX_MODE_LIBRARY, 50000u);
}

bool sd_shell_init(sd_shell *sh, const sd_gfx_ops *gfx_ops, void *gfx_ctx,
                   const sd_shell_platform *plat, uint32_t catalog_file_bytes) {
    if (!sh || !gfx_ops || !plat) {
        return false;
    }
    sd_gfx probe_gfx;
    sd_gfx_init(&probe_gfx, gfx_ops, gfx_ctx);
    if (!sd_gfx_probe_blit_ready(&probe_gfx)) {
        return false;
    }
    sd_memset(sh, 0u, sizeof(*sh));
    sh->plat = *plat;
    sh->catalog_file_bytes = catalog_file_bytes;
    sh->gfx = probe_gfx;

    show_boot_splash(sh);

    sd_save_load(&sh->save, plat->save_ops.read_bytes ? &plat->save_ops : NULL, plat->save_ctx);
    sd_router_init(&sh->router, sh->save.data.global.escape_mode);
    sd_router_set_shortcuts(&sh->router, sh->save.data.global.escape_mode,
                            sh->save.data.global.vkb_shortcut,
                            sh->save.data.global.wheel_shortcut);

    sd_vw_init(&sh->vm);
    static const sd_view_hooks k_lib = {lib_enter, NULL, lib_render, lib_input};
    static const sd_view_hooks k_det = {NULL, NULL, details_render, details_input};
    static const sd_view_hooks k_emp = {NULL, NULL, empty_render, empty_input};
    static const sd_view_hooks k_rec = {NULL, NULL, recovery_render, recovery_input};
    sd_vw_register(&sh->vm, SD_VIEW_LIBRARY, &k_lib);
    sd_vw_register(&sh->vm, SD_VIEW_DETAILS, &k_det);
    sd_vw_register(&sh->vm, SD_VIEW_EMPTY, &k_emp);
    sd_vw_register(&sh->vm, SD_VIEW_RECOVERY, &k_rec);
    sd_shell_register_m4_views(sh);

    sd_fonts_load_all(&sh->fonts, &sh->gfx, sh->plat.slot_read, sh->plat.slot_ctx,
                      sh->plat.fallback_font_8x8);
    mount_catalog_and_art(sh);

    if (sh->plat.check_boot_rom) {
        sh->has_boot_rom = sh->plat.check_boot_rom(sh->plat.slot_ctx);
    }
    sh->prev_pad = sh->plat.read_pad ? sh->plat.read_pad(sh->plat.slot_ctx) : 0u;
    sh->active_cover_sram = SD_SRAM_COVER_ADDR;
    sh->cover_reveal = 8u;

    sd_vw_switch(&sh->vm, sh->has_catalog ? SD_VIEW_LIBRARY : SD_VIEW_EMPTY, sh, false);
    render_and_present(sh);
    return true;
}

bool sd_shell_step_cover_reveal(sd_shell *sh) {
    if (!sh || sh->launch_requested) {
        return false;
    }
    if (sh->cover_loading) {
        sd_art_stream_step(&sh->art_stream, &sh->art, &sh->gfx, sh->plat.slot_read,
                           sh->plat.slot_ctx, sh->stream_pal, 2u);
        if (sh->art_stream.done) {
            apply_stream_result(sh, 1u);
            sd_vw_invalidate(&sh->vm, SD_DIRTY_COVER);
        }
        return true;
    }
    if (sh->has_cover && sh->cover_reveal < 8u && sh->vm.current == SD_VIEW_LIBRARY) {
        uint8_t next_rev = (uint8_t)(sh->cover_reveal + sh->cover_reveal_step);
        sh->cover_reveal = (next_rev >= 8u) ? 8u : next_rev;
        sd_vw_invalidate(&sh->vm, SD_DIRTY_COVER);
        return true;
    }
    return false;
}

bool sd_shell_step_buttons(sd_shell *sh, uint32_t pad_now) {
    if (!sh) {
        return false;
    }
    static const uint32_t k_nav_mask = SD_BTN_UP | SD_BTN_DOWN | SD_BTN_L | SD_BTN_R;
    uint32_t newly_pressed = pad_now & ~sh->prev_pad;
    sh->prev_pad = pad_now;

    uint32_t action_btn = newly_pressed;
    uint32_t frame_now = sd_gfx_frame_counter(&sh->gfx);
    uint32_t nav_hit = newly_pressed & k_nav_mask;
    if (nav_hit != 0u) {
        sh->repeat_btn = nav_hit;
        sh->repeat_next_frame = frame_now + 18u;
    } else if (sh->repeat_btn != 0u) {
        if ((pad_now & sh->repeat_btn) == 0u) {
            sh->repeat_btn = 0u;
        } else if ((int32_t)(frame_now - sh->repeat_next_frame) >= 0) {
            action_btn |= sh->repeat_btn;
            sh->repeat_next_frame = frame_now + 5u;
        }
    }

    if (action_btn != 0u) {
        sd_vw_handle_input(&sh->vm, sh, action_btn);
        if (!sh->launch_requested) {
            render_and_present(sh);
        }
        return sh->launch_requested;
    }

    (void)sd_shell_step_cover_reveal(sh);
    if (!sh->launch_requested) {
        render_and_present(sh);
    }
    return sh->launch_requested;
}

bool sd_shell_poll_step(sd_shell *sh) {
    if (!sh) {
        return false;
    }
    if (sh->plat.yield_tick) {
        sh->plat.yield_tick(sh->plat.slot_ctx);
    }
    uint32_t pad_now = sh->plat.read_pad ? sh->plat.read_pad(sh->plat.slot_ctx) : 0u;
    return sd_shell_step_buttons(sh, pad_now);
}
