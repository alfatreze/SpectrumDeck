/* SPDX-License-Identifier: MIT
 * Native M4 SpectrumDeck companion views:
 *   - Seamless Loading Curtain (LIBRARY mode)
 *   - Live Action Tray (OVERLAY mode, 256x192 borderless-safe)
 *   - Native Virtual Keyboard (OVERLAY mode, 40 ZX Spectrum keys, 256x192-safe)
 *   - Controls & Binding Editor (LIBRARY mode, presets + escape + A/B CRC save)
 *   - Native Core Settings (LIBRARY mode, audio/video/tape/CPU/reset)
 *   - Confirmed Return to Library (LIBRARY mode)
 */
#include "sd_shell.h"
#include "sd_mem.h"
#include "wordmark_sprite.h"

static void copy_str(char *dst, uint32_t cap, const char *src) {
    if (!dst || cap == 0u) return;
    uint32_t i = 0u;
    if (src) {
        while (src[i] != '\0' && i + 1u < cap) {
            dst[i] = src[i];
            i++;
        }
    }
    dst[i] = '\0';
}

static void append_str(char *dst, uint32_t cap, const char *src) {
    if (!dst || !src || cap == 0u) return;
    uint32_t len = (uint32_t)sd_strlen(dst);
    uint32_t i = 0u;
    while (src[i] != '\0' && len + i + 1u < cap) {
        dst[len + i] = src[i];
        i++;
    }
    dst[len + i] = '\0';
}

static void append_u32(char *dst, uint32_t cap, uint32_t v) {
    char tmp[12];
    uint32_t n = 0u;
    if (v == 0u) {
        append_str(dst, cap, "0");
        return;
    }
    while (v > 0u && n < sizeof(tmp)) {
        tmp[n++] = (char)('0' + (v % 10u));
        v /= 10u;
    }
    char rev[12];
    for (uint32_t i = 0u; i < n; i++) {
        rev[i] = tmp[n - 1u - i];
    }
    rev[n] = '\0';
    append_str(dst, cap, rev);
}

static sd_release_profile *ensure_active_profile(sd_shell *sh) {
    bool had_existing = (sd_save_find_profile(&sh->save.data, sh->active_game_id) != NULL);
    sd_release_profile *prof = sd_save_find_or_create_profile(&sh->save.data, sh->active_game_id);
    if (!had_existing && prof && sh->has_game_ctl && sh->game_ctl.scheme_count > 0u) {
        uint8_t si = (sh->active_ctl_scheme < sh->game_ctl.scheme_count) ? sh->active_ctl_scheme : 0u;
        for (uint32_t i = 0u; i < SD_SAVE_MAX_BUTTONS; i++) {
            const sd_ctl_bind *cb = &sh->game_ctl.schemes[si].bindings[i];
            if (cb->kind != SD_BIND_NONE) {
                prof->bindings[i].kind = cb->kind;
                prof->bindings[i].behavior = cb->behavior;
                prof->bindings[i].code = cb->code;
                prof->bindings[i].flags = cb->flags;
            }
        }
        prof->preset_id = SD_PRESET_CUSTOM;
    }
    return prof;
}

static bool matches_ctl_scheme(const sd_release_profile *prof, const sd_ctl_scheme *sch) {
    if (!prof || !sch) return false;
    for (uint32_t i = 0u; i < SD_SAVE_MAX_BUTTONS; i++) {
        const sd_ctl_bind *cb = &sch->bindings[i];
        const sd_btn_binding *pb = &prof->bindings[i];
        if (cb->kind == SD_BIND_NONE) {
            if (i == 8u && pb->kind == SD_BIND_RADIAL) continue;
            if (i == 9u && pb->kind == SD_BIND_ZX_KEY && pb->code == 35u) continue;
            continue;
        }
        if (pb->kind != cb->kind || pb->behavior != cb->behavior ||
            pb->code != cb->code || pb->flags != cb->flags) {
            return false;
        }
    }
    return true;
}

static void sync_profile_to_router(sd_shell *sh, sd_release_profile *p) {
    if (!p) return;
    sd_router_apply_bindings(&sh->router, p->bindings);
    for (uint32_t i = 0u; i < SD_SAVE_MAX_ACTIONS; i++) {
        sh->router.action_binds[i] = p->actions[i].bind;
    }
}

static void commit_with_banner(sd_shell *sh) {
    sd_save_status rc = sd_save_commit(&sh->save);
    if (rc == SD_SAVE_OK) {
        copy_str(sh->save_banner, sizeof(sh->save_banner), "Saved");
    } else {
        copy_str(sh->save_banner, sizeof(sh->save_banner), "Session only (Y Retry)");
    }
}

static uint8_t cycle_u8(uint8_t cur, uint8_t max_count, int32_t dir) {
    int32_t next = (int32_t)cur + dir;
    if (next < 0) next = (int32_t)max_count - 1;
    if (next >= (int32_t)max_count) next = 0;
    return (uint8_t)next;
}

static const char *escape_mode_label(uint8_t mode) {
    switch (mode) {
    case SD_ESC_START_SELECT_ONLY: return "Start + Select";
    case SD_ESC_L_START_300: return "L + Start";
    default: return "Start (hold)";
    }
}

static const char *vkb_shortcut_label(uint8_t mode) {
    switch (mode) {
    case SD_VKB_L_SELECT: return "L + Select";
    case SD_VKB_OFF: return "Off";
    default: return "Select (hold)";
    }
}

static const char *wheel_shortcut_label(uint8_t mode) {
    switch (mode) {
    case SD_WHEEL_R_SELECT: return "R + Select";
    case SD_WHEEL_BUTTON_ONLY: return "Per-Button";
    default: return "L + R";
    }
}

static const char *audio_fx_label(uint8_t fx) {
    static const char *const k_fx[SD_AUDIO_FX_COUNT] = {
        "Off", "Warm", "Room", "Lounge", "Chorus", "Hall", "Wide",
        "Arcade", "48K Speaker", "CRT TV", "Tape Deck", "Slapback", "8-Bit Crush",
        "Pocket Spk"
    };
    return (fx < SD_AUDIO_FX_COUNT) ? k_fx[fx] : "Off";
}

static const char *audio_fx_level_label(uint8_t lvl) {
    static const char *const k_lvl[SD_AUDIO_FX_LVL_COUNT] = {"Normal", "Boost", "Ultra"};
    return (lvl < SD_AUDIO_FX_LVL_COUNT) ? k_lvl[lvl] : "Normal";
}

static const char *video_fx_label(uint8_t fx) {
    static const char *const k_video_fx[SD_VIDEO_FX_COUNT] = {
        "Off", "Soft CRT", "Calibrated PVM", "1980s PAL RF", "Smart Dedither",
        "GigaScreen", "Color Bloom", "P31 Green Glow", "P39 Motion", "P3 Amber Glow",
        "Vector Glow", "Handheld LCD", "Warm Sepia", "MMPX 2x", "SuperEagle 2x",
        "Adaptive CRT 2x"
    };
    return (fx < SD_VIDEO_FX_COUNT) ? k_video_fx[fx] : "Off";
}

static void fmt_binding_text(const sd_btn_binding *b, char *out, uint32_t cap) {
    if (!b || !out || cap == 0u) return;
    static const char *const k_kemp_names[6] = {
        "Kemp Right", "Kemp Left", "Kemp Down", "Kemp Up", "Kemp Fire 1", "Kemp Fire 2"
    };
    out[0] = '\0';
    if (b->kind == SD_BIND_NONE) {
        copy_str(out, cap, "Unbound");
        return;
    }
    if (b->kind == SD_BIND_KEMPSTON) {
        copy_str(out, cap, (b->code < 6u) ? k_kemp_names[b->code] : "Kempston");
    } else if (b->kind == SD_BIND_ZX_KEY) {
        copy_str(out, cap, "Key ");
        if (b->flags & SD_BIND_FLAG_CAPS) append_str(out, cap, "CS+");
        if (b->flags & SD_BIND_FLAG_SYM) append_str(out, cap, "SS+");
        append_str(out, cap, sd_zx_key_name(b->code));
    } else if (b->kind == SD_BIND_LAYER) {
        copy_str(out, cap, "Menu Layer");
    } else if (b->kind == SD_BIND_RADIAL) {
        copy_str(out, cap, "Quick Wheel");
    } else if (b->kind == SD_BIND_MACRO) {
        copy_str(out, cap, "Start Macro");
    } else if (b->kind == SD_BIND_VKB) {
        copy_str(out, cap, "Virtual Keyboard");
    } else {
        copy_str(out, cap, "Unbound");
        return;
    }
    if (b->kind == SD_BIND_ZX_KEY || b->kind == SD_BIND_KEMPSTON) {
        if (b->behavior == SD_BEHAV_PULSE) append_str(out, cap, " [Pulse]");
        else if (b->behavior == SD_BEHAV_TOGGLE) append_str(out, cap, " [Toggle]");
    }
}

static void draw_header_bar(sd_shell *sh) {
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

/* ---- 1. SEAMLESS LOADING CURTAIN ---- */
static void loading_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_INK);
    draw_header_bar(sh);

    sd_shell_draw_cover_card_at(sh, 12u, 76u, SD_COL_DARK_CARD);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 108, 92, 198u, SD_COL_CYAN, "LAUNCHING");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 108, 120, 198u, SD_COL_PAPER,
                      sh->loading_title[0] ? sh->loading_title : "ZX Spectrum 128K");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 108, 148, 198u, SD_COL_YELLOW,
                      sh->loading_stage[0] ? sh->loading_stage : "Preparing Spectrum...");

    for (uint16_t i = 0u; i < 4u; i++) {
        sd_gfx_fill_rect(&sh->gfx, (uint16_t)(108u + i * 36u), 166u, 32u, 4u, (uint8_t)(SD_COL_RED + i));
    }
    sd_gfx_fill_rect(&sh->gfx, 12u, 260u, 296u, 1u, SD_COL_DARK_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 276, 296u, SD_COL_MUTED_INK,
                      "Hold Start + Select for Action Tray in game");
}

static bool loading_input(void *ctx, uint32_t btn) {
    (void)ctx;
    (void)btn;
    return false;
}

/* ---- 1B. LOAD ERROR SCREEN ---- */
static void load_error_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_INK);
    draw_header_bar(sh);

    sd_shell_draw_cover_card_at(sh, 12u, 76u, SD_COL_DARK_CARD);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 108, 92, 198u, SD_COL_RED, "LOAD FAILED");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 108, 120, 198u, SD_COL_PAPER,
                      sh->loading_title[0] ? sh->loading_title : "ZX Spectrum");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 108, 148, 198u, SD_COL_YELLOW,
                      sh->load_error_reason[0] ? sh->load_error_reason : "Game failed to load");
    sd_font_draw_wrapped(&sh->fonts, &sh->gfx, SD_FONT_12R, 108, 172, 198u, 15u, 2u,
                         SD_COL_MUTED_INK,
                         sh->load_error_hint[0] ? sh->load_error_hint : "Check SD card or file format");
    sd_gfx_fill_rect(&sh->gfx, 108u, 216u, 140u, 3u, SD_COL_RED);
    sd_gfx_fill_rect(&sh->gfx, 12u, 260u, 296u, 1u, SD_COL_DARK_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 12, 276, 296u, SD_COL_PAPER,
                      sh->load_error_can_retry ? "A Retry   B Back to Library" : "B Back to Library");
}

static bool load_error_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (btn & SD_BTN_B) {
        sh->load_error_reason[0] = '\0';
        sh->load_error_hint[0] = '\0';
        sh->load_error_can_retry = false;
        sh->launch_status[0] = '\0';
        sd_vw_switch(&sh->vm, sh->has_catalog ? SD_VIEW_LIBRARY : SD_VIEW_EMPTY, sh, false);
        return true;
    }
    if ((btn & SD_BTN_A) && sh->load_error_can_retry) {
        sd_shell_retry_launch(sh);
        return true;
    }
    return false;
}

static bool has_tape_swap(const sd_shell *sh) {
    return sh->launch_game && sh->active_release_count > 1u &&
           (sh->launch_format == SD_FMT_TAP || sh->launch_format == SD_FMT_TZX);
}

void sd_shell_refresh_swap_label(sd_shell *sh) {
    if (!sh) return;
    sh->swap_rel_label[0] = '\0';
    if (sh->has_catalog && sh->active_release_count > 0u) {
        uint16_t idx = (sh->swap_target_idx < sh->active_release_count) ? sh->swap_target_idx : 0u;
        sd_catalog_release rel;
        if (sd_catalog_get_release(&sh->cat, sh->active_first_release + idx, &rel) == SD_CAT_OK) {
            sd_shell_read_cat_str(sh, rel.label_offset, sh->swap_rel_label, sizeof(sh->swap_rel_label));
        }
    }
    if (sh->swap_rel_label[0] == '\0') {
        copy_str(sh->swap_rel_label, sizeof(sh->swap_rel_label), "Tape");
    }
}

/* ---- 2. LIVE ACTION TRAY (2-TAB BOTTOM SHEET: 320x240 / 256x192 SAFE) ---- */
static uint8_t tray_row_count(const sd_shell *sh) {
    if (sh->tray_tab == 0u) {
        return (uint8_t)((has_tape_swap(sh) ? 3u : 2u) + 4u);
    }
    const bool has_macro = (sh->has_game_ctl && sh->game_ctl.macro_len > 0u);
    return has_macro ? 8u : 7u;
}

static void tray_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_clear_mask(&sh->gfx, 0u, 0u, 320u, 240u);

    const bool borderless = (sd_shell_effective_settings(sh, NULL).border_mode != 0u);
    const uint16_t vw = borderless ? 256u : 320u;
    const uint16_t vh = borderless ? 192u : 240u;
    const uint16_t ph = 162u;
    const uint16_t py = (uint16_t)(vh - ph);

    sd_gfx_fill_rect(&sh->gfx, 0u, py, vw, 2u, SD_COL_YELLOW);
    sd_gfx_fill_rect(&sh->gfx, 0u, (uint16_t)(py + 2u), vw, (uint16_t)(ph - 2u), SD_COL_SCRIM);

    if (sh->tray_tab == 0u) {
        sd_gfx_fill_rect(&sh->gfx, 8u, (uint16_t)(py + 5u), 44u, 14u, SD_COL_YELLOW);
    } else {
        sd_gfx_fill_rect(&sh->gfx, 56u, (uint16_t)(py + 5u), 48u, 14u, SD_COL_YELLOW);
    }
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 13, (int16_t)(py + 16u), 38u,
                      (sh->tray_tab == 0u) ? SD_COL_INK : SD_COL_MUTED_INK, "GAME");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 61, (int16_t)(py + 16u), 42u,
                      (sh->tray_tab == 1u) ? SD_COL_INK : SD_COL_MUTED_INK, "INPUT");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 108, (int16_t)(py + 16u), 24u,
                      SD_COL_MUTED_INK, "L/R");
    if (sh->save_banner[0] != '\0') {
        uint8_t bcol = (sh->save_banner[0] == 'S' && sh->save_banner[1] == 't')
                           ? SD_COL_GREEN : SD_COL_YELLOW;
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 136, (int16_t)(py + 16u),
                          (uint16_t)(vw - 144u), bcol, sh->save_banner);
    } else {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 136, (int16_t)(py + 16u),
                          (uint16_t)(vw - 144u), SD_COL_GREEN, "GAME RUNNING");
    }
    sd_gfx_fill_rect(&sh->gfx, 0u, (uint16_t)(py + 21u), vw, 1u, SD_COL_DARK_LINE);

    sd_release_profile *prof = ensure_active_profile(sh);
    const sd_global_settings *g = &sh->save.data.global;
    const bool has_swap = has_tape_swap(sh);
    const bool has_macro = (sh->has_game_ctl && sh->game_ctl.macro_len > 0u);
    const uint8_t fx_base = has_swap ? 3u : 2u;
    const uint8_t ctrl_row = has_macro ? 7u : 6u;
    const uint8_t total_rows = tray_row_count(sh);
    if (sh->tray_sel >= total_rows) {
        sh->tray_sel = (uint8_t)(total_rows - 1u);
    }

    for (uint8_t row = 0u; row < total_rows && row < 8u; row++) {
        uint16_t ry = (uint16_t)(py + 25u + row * 15u);
        bool sel = (row == sh->tray_sel);
        if (sel) {
            sd_gfx_fill_rect(&sh->gfx, 6u, ry, (uint16_t)(vw - 12u), 14u, SD_COL_PAPER);
        }
        char line[40];
        char rval[40];
        line[0] = sel ? '>' : ' ';
        line[1] = ' ';
        line[2] = '\0';
        rval[0] = '\0';
        bool is_quit = false;

        if (sh->tray_tab == 0u) {
            if (row == 0u) {
                append_str(line, sizeof(line), "Quick Save");
            } else if (row == 1u) {
                append_str(line, sizeof(line), "Quick Load");
            } else if (has_swap && row == 2u) {
                append_str(line, sizeof(line), "Swap Tape");
                copy_str(rval, sizeof(rval), "< ");
                append_u32(rval, sizeof(rval), (uint32_t)sh->swap_target_idx + 1u);
                append_str(rval, sizeof(rval), "/");
                append_u32(rval, sizeof(rval), (uint32_t)sh->active_release_count);
                append_str(rval, sizeof(rval), ": ");
                append_str(rval, sizeof(rval), sh->swap_rel_label[0] ? sh->swap_rel_label : "Tape");
                append_str(rval, sizeof(rval), " >");
            } else if (row == fx_base) {
                append_str(line, sizeof(line), "Screen FX");
                copy_str(rval, sizeof(rval), "< ");
                append_str(rval, sizeof(rval), video_fx_label(g->video_fx));
                append_str(rval, sizeof(rval), " >");
            } else if (row == (uint8_t)(fx_base + 1u)) {
                append_str(line, sizeof(line), "Audio FX");
                copy_str(rval, sizeof(rval), "< ");
                append_str(rval, sizeof(rval), audio_fx_label(g->audio_fx));
                uint8_t lvl = (g->audio_fx_level < SD_AUDIO_FX_LVL_COUNT)
                                  ? g->audio_fx_level : SD_AUDIO_FX_LVL_NORMAL;
                if (g->audio_fx != 0u && lvl != SD_AUDIO_FX_LVL_NORMAL) {
                    append_str(rval, sizeof(rval), " (");
                    append_str(rval, sizeof(rval), audio_fx_level_label(lvl));
                    append_str(rval, sizeof(rval), ")");
                }
                append_str(rval, sizeof(rval), " >");
            } else if (row == (uint8_t)(fx_base + 2u)) {
                append_str(line, sizeof(line), "Core Settings");
            } else {
                append_str(line, sizeof(line), "Return to Library");
                is_quit = true;
            }
        } else {
            if (row == 0u) {
                append_str(line, sizeof(line), "Virtual Keyboard");
            } else if (row == 1u) {
                append_str(line, sizeof(line), "Quick Wheel");
            } else if (row >= 2u && row < 6u) {
                uint8_t act_idx = (uint8_t)(row - 2u);
                append_str(line, sizeof(line), "Send: ");
                if (prof && prof->actions[act_idx].label[0]) {
                    append_str(line, sizeof(line), prof->actions[act_idx].label);
                } else {
                    append_str(line, sizeof(line), "Action");
                }
                if (sh->router.toggle_mask & (uint16_t)(1u << (SD_SAVE_MAX_BUTTONS + act_idx))) {
                    append_str(line, sizeof(line), " [ON]");
                }
            } else if (has_macro && row == 6u) {
                append_str(line, sizeof(line), "Start Macro");
            } else {
                (void)ctrl_row;
                append_str(line, sizeof(line), "Controls & Binding");
            }
        }

        uint8_t fg = sel ? SD_COL_INK : (is_quit ? SD_COL_RED : SD_COL_PAPER);
        sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                          12, (int16_t)(ry + 11u), rval[0] ? 92u : (uint16_t)(vw - 24u), fg, line);
        if (rval[0] != '\0') {
            sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                              108, (int16_t)(ry + 11u), (uint16_t)(vw - 120u),
                              sel ? SD_COL_INK : SD_COL_CYAN, rval);
        }
    }

    const char *hint = "A Select   L/R Tab   B Resume";
    if (sh->tray_tab == 0u) {
        if (has_swap && sh->tray_sel == 2u) {
            hint = "A Swap  X Play/Pause  L/R Tab";
        } else if (sh->tray_sel == fx_base) {
            hint = "Left/Right Change  L/R Tab  B Back";
        } else if (sh->tray_sel == (uint8_t)(fx_base + 1u)) {
            hint = "Left/Right FX  X Level  L/R Tab";
        }
    }
    sd_gfx_fill_rect(&sh->gfx, 0u, (uint16_t)(py + 146u), vw, 1u, SD_COL_DARK_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 10, (int16_t)(py + 158u),
                      (uint16_t)(vw - 20u), SD_COL_MUTED_INK, hint);
}

static bool tray_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    const bool has_swap = has_tape_swap(sh);
    const bool has_macro = (sh->has_game_ctl && sh->game_ctl.macro_len > 0u);
    const uint8_t fx_base = has_swap ? 3u : 2u;
    const uint8_t total_rows = tray_row_count(sh);
    if (sh->tray_sel >= total_rows) {
        sh->tray_sel = (uint8_t)(total_rows - 1u);
    }
    if (btn & (SD_BTN_L | SD_BTN_R)) {
        sh->tray_tab = (sh->tray_tab == 0u) ? 1u : 0u;
        sh->tray_sel = 0u;
        sh->save_banner[0] = '\0';
        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        return true;
    }
    if (btn & SD_BTN_UP) {
        sh->tray_sel = (sh->tray_sel > 0u) ? (uint8_t)(sh->tray_sel - 1u) : (uint8_t)(total_rows - 1u);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST | SD_DIRTY_FOOTER);
        return true;
    }
    if (btn & SD_BTN_DOWN) {
        sh->tray_sel = (uint8_t)((sh->tray_sel + 1u) % total_rows);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST | SD_DIRTY_FOOTER);
        return true;
    }
    if (sh->tray_tab == 0u && (btn & (SD_BTN_LEFT | SD_BTN_RIGHT))) {
        int32_t dir = (btn & SD_BTN_RIGHT) ? 1 : -1;
        if (has_swap && sh->tray_sel == 2u) {
            if (btn & SD_BTN_LEFT) {
                sh->swap_target_idx = (uint16_t)((sh->swap_target_idx + sh->active_release_count - 1u) % sh->active_release_count);
            } else {
                sh->swap_target_idx = (uint16_t)((sh->swap_target_idx + 1u) % sh->active_release_count);
            }
            sd_shell_refresh_swap_label(sh);
            sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
            return true;
        }
        if (sh->tray_sel == fx_base) {
            sd_global_settings *g = &sh->save.data.global;
            g->video_fx = cycle_u8((g->video_fx < SD_VIDEO_FX_COUNT) ? g->video_fx : 0u, SD_VIDEO_FX_COUNT, dir);
            sh->pending_settings_apply = true;
            (void)sd_save_commit(&sh->save);
            sh->save_banner[0] = '\0';
            sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
            return true;
        }
        if (sh->tray_sel == (uint8_t)(fx_base + 1u)) {
            sd_global_settings *g = &sh->save.data.global;
            g->audio_fx = cycle_u8((g->audio_fx < SD_AUDIO_FX_COUNT) ? g->audio_fx : 0u, SD_AUDIO_FX_COUNT, dir);
            sh->pending_settings_apply = true;
            (void)sd_save_commit(&sh->save);
            sh->save_banner[0] = '\0';
            sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
            return true;
        }
    }
    if (btn & SD_BTN_B) {
        sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
        sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
        sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
        return true;
    }
    if (sh->tray_tab == 0u && has_swap && sh->tray_sel == 2u && (btn & SD_BTN_X)) {
        sh->pending_fkey = 0x00001u;
        sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
        sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
        sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
        return true;
    }
    if (sh->tray_tab == 0u && sh->tray_sel == (uint8_t)(fx_base + 1u) && (btn & SD_BTN_X)) {
        sd_global_settings *g = &sh->save.data.global;
        g->audio_fx_level = cycle_u8((g->audio_fx_level < SD_AUDIO_FX_LVL_COUNT) ? g->audio_fx_level : 0u,
                                     SD_AUDIO_FX_LVL_COUNT, 1);
        sh->pending_settings_apply = true;
        (void)sd_save_commit(&sh->save);
        sh->save_banner[0] = '\0';
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_A) {
        if (sh->tray_tab == 0u) {
            if (sh->tray_sel == 0u) {
                sh->save_banner[0] = '\0';
                sh->pending_savestate_op = 1u;
                sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
                return true;
            }
            if (sh->tray_sel == 1u) {
                sh->save_banner[0] = '\0';
                sh->pending_savestate_op = 2u;
                sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
                return true;
            }
            if (has_swap && sh->tray_sel == 2u) {
                sd_catalog_release rel;
                if (!sh->has_catalog ||
                    sd_catalog_get_release(&sh->cat, sh->active_first_release + sh->swap_target_idx, &rel) != SD_CAT_OK ||
                    rel.bytes == 0u ||
                    (rel.format != SD_FMT_TAP && rel.format != SD_FMT_TZX)) {
                    copy_str(sh->save_banner, sizeof(sh->save_banner), "Tape open failed");
                    sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
                    return true;
                }
                if (sh->plat.open_release_slot) {
                    int rc = sh->plat.open_release_slot(sh->plat.slot_ctx, SD_SLOT_TAPE, rel.path);
                    if (rc != 0 && rc != 1) {
                        copy_str(sh->save_banner, sizeof(sh->save_banner), "Tape open failed");
                        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
                        return true;
                    }
                }
                sh->pending_tape_swap = true;
                sh->swap_ioctl_index = (rel.format == SD_FMT_TZX) ? 0x82u : 0x02u;
                sh->swap_bytes = rel.bytes;
                sh->active_release_idx = sh->swap_target_idx;
                sh->save_banner[0] = '\0';
                return true;
            }
            if (sh->tray_sel == (uint8_t)(fx_base + 2u)) {
                const sd_release_profile *p =
                    sh->launch_game ? sd_save_find_profile(&sh->save.data, sh->active_game_id) : NULL;
                sd_shell_open_settings(sh, sd_save_profile_has_overrides(p) ? 1u : 0u, SD_VIEW_ACTION_TRAY);
                return true;
            }
            if (sh->tray_sel == (uint8_t)(fx_base + 3u)) {
                sd_vw_switch(&sh->vm, SD_VIEW_CONFIRM_STOP, sh, false);
                return true;
            }
            return true;
        }
        /* Tab 1: INPUT */
        if (sh->tray_sel == 0u) {
            sh->vkb_row = 1u;
            sh->vkb_col = 0u;
            sh->vkb_direct = false;
            sd_router_set_vkb_rows(&sh->router, NULL);
            sd_vw_switch(&sh->vm, SD_VIEW_VKB, sh, true);
            return true;
        }
        if (sh->tray_sel == 1u) {
            sh->repeat_btn = 0u;
            sh->save_banner[0] = '\0';
            sd_vw_switch(&sh->vm, SD_VIEW_RADIAL, sh, true);
            return true;
        }
        if (sh->tray_sel >= 2u && sh->tray_sel < 6u) {
            uint8_t act_idx = (uint8_t)(sh->tray_sel - 2u);
            sd_release_profile *prof = ensure_active_profile(sh);
            if (prof) {
                uint32_t now = sh->plat.now_ms ? sh->plat.now_ms(sh->plat.slot_ctx) : 0u;
                sd_router_trigger_action(&sh->router, act_idx, &prof->actions[act_idx].bind, now);
            }
            if (prof && prof->actions[act_idx].bind.behavior != SD_BEHAV_TOGGLE) {
                sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
                sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
                sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
            } else {
                sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
            }
            return true;
        }
        if (has_macro && sh->tray_sel == 6u) {
            uint32_t now = sh->plat.now_ms ? sh->plat.now_ms(sh->plat.slot_ctx) : 0u;
            sd_router_start_macro(&sh->router, now);
            sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
            sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
            sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
            return true;
        }
        sh->ctrl_sel = 0u;
        sh->ctrl_scroll = 0u;
        sh->ctrl_return_view = SD_VIEW_ACTION_TRAY;
        sh->save_banner[0] = '\0';
        sd_vw_switch(&sh->vm, SD_VIEW_CONTROLS, sh, false);
        return true;
    }
    return false;
}

/* ---- 3. NATIVE VIRTUAL KEYBOARD (4x10 OVERLAY, 256x192 SAFE) ---- */
static const uint8_t k_vkb_map[4][10] = {
    {15u, 16u, 17u, 18u, 19u, 24u, 23u, 22u, 21u, 20u}, /* 1 2 3 4 5 6 7 8 9 0 */
    {10u, 11u, 12u, 13u, 14u, 29u, 28u, 27u, 26u, 25u}, /* Q W E R T Y U I O P */
    {5u,  6u,  7u,  8u,  9u,  34u, 33u, 32u, 31u, 30u}, /* A S D F G H J K L ENTER */
    {0u,  1u,  2u,  3u,  4u,  39u, 38u, 37u, 36u, 35u}  /* CAPS Z X C V B N M SYM SPACE */
};

static const char *const k_vkb_row_lines_320[4] = {
    "  1    2    3    4    5    6    7    8    9    0  ",
    "  Q    W    E    R    T    Y    U    I    O    P  ",
    "  A    S    D    F    G    H    J    K    L   ENT ",
    " CS    Z    X    C    V    B    N    M   SS   SPC "
};

static const char *const k_vkb_cell_labels_320[4][10] = {
    {"  1  ", "  2  ", "  3  ", "  4  ", "  5  ", "  6  ", "  7  ", "  8  ", "  9  ", "  0  "},
    {"  Q  ", "  W  ", "  E  ", "  R  ", "  T  ", "  Y  ", "  U  ", "  I  ", "  O  ", "  P  "},
    {"  A  ", "  S  ", "  D  ", "  F  ", "  G  ", "  H  ", "  J  ", "  K  ", "  L  ", " ENT "},
    {" CS  ", "  Z  ", "  X  ", "  C  ", "  V  ", "  B  ", "  N  ", "  M  ", " SS  ", " SPC "}
};

static const char *const k_vkb_row_lines[4] = {
    " 1   2   3   4   5   6   7   8   9   0 ",
    " Q   W   E   R   T   Y   U   I   O   P ",
    " A   S   D   F   G   H   J   K   L  ENT",
    " CS  Z   X   C   V   B   N   M   SS SPC"
};

static const char *const k_vkb_cell_labels[4][10] = {
    {" 1 ", " 2 ", " 3 ", " 4 ", " 5 ", " 6 ", " 7 ", " 8 ", " 9 ", " 0 "},
    {" Q ", " W ", " E ", " R ", " T ", " Y ", " U ", " I ", " O ", " P "},
    {" A ", " S ", " D ", " F ", " G ", " H ", " J ", " K ", " L ", "ENT"},
    {"CS ", " Z ", " X ", " C ", " V ", " B ", " N ", " M ", "SS ", "SPC"}
};

static void update_vkb_matrix(sd_shell *sh, bool key_held) {
    uint8_t rows[8];
    for (uint32_t i = 0u; i < 8u; i++) rows[i] = 0xFFu;
    if (sh->vkb_caps) rows[0] &= (uint8_t)~1u;
    if (sh->vkb_sym) rows[7] &= (uint8_t)~2u;
    if (key_held) {
        uint8_t code = k_vkb_map[sh->vkb_row & 3u][sh->vkb_col % 10u];
        rows[code / 5u] &= (uint8_t)~(1u << (code % 5u));
    }
    sd_router_set_vkb_rows(&sh->router, rows);
}

static void vkb_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_clear_mask(&sh->gfx, 0u, 0u, 320u, 240u);

    const bool borderless = (sd_shell_effective_settings(sh, NULL).border_mode != 0u);
    const uint16_t vw = borderless ? 256u : 320u;
    const uint16_t vh = borderless ? 192u : 240u;
    const uint16_t ph = 96u;
    const uint16_t py = (uint16_t)(vh - ph);

    sd_gfx_fill_rect(&sh->gfx, 0u, py, vw, 2u, SD_COL_YELLOW);
    sd_gfx_fill_rect(&sh->gfx, 0u, (uint16_t)(py + 2u), vw, (uint16_t)(ph - 2u), SD_COL_SCRIM);

    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 10, (int16_t)(py + 15u), 96u,
                      SD_COL_YELLOW, "ZX KEYBOARD");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, borderless ? 108 : 136, (int16_t)(py + 15u), 36u,
                      sh->vkb_caps ? SD_COL_CYAN : SD_COL_DARK_LINE, "[CS]");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, borderless ? 142 : 174, (int16_t)(py + 15u), 36u,
                      sh->vkb_sym ? SD_COL_CYAN : SD_COL_DARK_LINE, "[SS]");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, (int16_t)(vw - 52u), (int16_t)(py + 15u), 46u,
                      SD_COL_MUTED_INK, "B Back");
    sd_gfx_fill_rect(&sh->gfx, 0u, (uint16_t)(py + 20u), vw, 1u, SD_COL_DARK_LINE);

    if (borderless) {
        for (uint8_t r = 0u; r < 4u; r++) {
            uint16_t ry = (uint16_t)(py + 24u + r * 14u);
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 8, (int16_t)(ry + 11u), 240u,
                              SD_COL_PAPER, k_vkb_row_lines[r]);
        }
        uint16_t cx = (uint16_t)(8u + (uint16_t)sh->vkb_col * 24u);
        uint16_t cy = (uint16_t)(py + 24u + (uint16_t)sh->vkb_row * 14u);
        sd_gfx_fill_rect(&sh->gfx, cx, cy, 20u, 13u, SD_COL_YELLOW);
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, (int16_t)cx, (int16_t)(cy + 11u), 24u,
                          SD_COL_INK, k_vkb_cell_labels[sh->vkb_row & 3u][sh->vkb_col % 10u]);
    } else {
        for (uint8_t r = 0u; r < 4u; r++) {
            uint16_t ry = (uint16_t)(py + 24u + r * 14u);
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 10, (int16_t)(ry + 11u), 300u,
                              SD_COL_PAPER, k_vkb_row_lines_320[r]);
        }
        uint16_t cx = (uint16_t)(10u + (uint16_t)sh->vkb_col * 30u);
        uint16_t cy = (uint16_t)(py + 24u + (uint16_t)sh->vkb_row * 14u);
        sd_gfx_fill_rect(&sh->gfx, (uint16_t)(cx + 1u), cy, 28u, 13u, SD_COL_YELLOW);
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, (int16_t)cx, (int16_t)(cy + 11u), 30u,
                          SD_COL_INK, k_vkb_cell_labels_320[sh->vkb_row & 3u][sh->vkb_col % 10u]);
    }

    sd_gfx_fill_rect(&sh->gfx, 0u, (uint16_t)(py + 81u), vw, 1u, SD_COL_DARK_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 10, (int16_t)(py + 92u), (uint16_t)(vw - 20u),
                      SD_COL_MUTED_INK,
                      sh->vkb_direct ? "A Key   X Caps   Y Sym   B Game" : "A Key   X Caps   Y Sym   B Tray");
}

static bool vkb_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (btn & SD_BTN_UP) {
        sh->vkb_row = (sh->vkb_row > 0u) ? (uint8_t)(sh->vkb_row - 1u) : 3u;
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_DOWN) {
        sh->vkb_row = (uint8_t)((sh->vkb_row + 1u) & 3u);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_LEFT) {
        sh->vkb_col = (sh->vkb_col > 0u) ? (uint8_t)(sh->vkb_col - 1u) : 9u;
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_RIGHT) {
        sh->vkb_col = (uint8_t)((sh->vkb_col + 1u) % 10u);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_X) {
        sh->vkb_caps = !sh->vkb_caps;
        update_vkb_matrix(sh, false);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_HEADER);
        return true;
    }
    if (btn & SD_BTN_Y) {
        sh->vkb_sym = !sh->vkb_sym;
        update_vkb_matrix(sh, false);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_HEADER);
        return true;
    }
    if (btn & SD_BTN_A) {
        uint8_t code = k_vkb_map[sh->vkb_row & 3u][sh->vkb_col % 10u];
        if (code == 0u) {
            sh->vkb_caps = !sh->vkb_caps;
            update_vkb_matrix(sh, false);
        } else if (code == 36u) {
            sh->vkb_sym = !sh->vkb_sym;
            update_vkb_matrix(sh, false);
        } else {
            sd_btn_binding pulse_k;
            pulse_k.kind = SD_BIND_ZX_KEY;
            pulse_k.behavior = SD_BEHAV_PULSE;
            pulse_k.code = code;
            pulse_k.flags = (uint8_t)((sh->vkb_caps ? SD_BIND_FLAG_CAPS : 0u) |
                                      (sh->vkb_sym ? SD_BIND_FLAG_SYM : 0u));
            uint32_t now = sh->plat.now_ms ? sh->plat.now_ms(sh->plat.slot_ctx) : 0u;
            sd_router_trigger_action(&sh->router, 3u, &pulse_k, now);
            sh->vkb_caps = false;
            sh->vkb_sym = false;
            update_vkb_matrix(sh, false);
        }
        sd_vw_invalidate(&sh->vm, SD_DIRTY_HEADER);
        return true;
    }
    if (btn & SD_BTN_B) {
        sh->vkb_caps = false;
        sh->vkb_sym = false;
        sd_router_set_vkb_rows(&sh->router, NULL);
        if (sh->vkb_direct) {
            sh->vkb_direct = false;
            sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
            sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
            sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
        } else {
            sd_vw_switch(&sh->vm, SD_VIEW_ACTION_TRAY, sh, false);
        }
        return true;
    }
    return false;
}

static void apply_ctl_scheme(sd_shell *sh, sd_release_profile *prof, uint8_t si) {
    if (!sh || !prof || !sh->has_game_ctl || sh->game_ctl.scheme_count == 0u) return;
    if (si >= sh->game_ctl.scheme_count) si = 0u;
    sd_save_fill_preset(0u, prof->bindings, prof->actions);
    for (uint32_t bi = 0u; bi < SD_SAVE_MAX_BUTTONS; bi++) {
        const sd_ctl_bind *cb = &sh->game_ctl.schemes[si].bindings[bi];
        if (cb->kind != SD_BIND_NONE) {
            prof->bindings[bi].kind = cb->kind;
            prof->bindings[bi].behavior = cb->behavior;
            prof->bindings[bi].code = cb->code;
            prof->bindings[bi].flags = cb->flags;
        }
    }
    for (uint32_t ri = 0u; ri < SD_SAVE_MAX_ACTIONS; ri++) {
        if (ri < sh->game_ctl.radial_count && sh->game_ctl.radial[ri].bind.kind != SD_BIND_NONE) {
            prof->actions[ri].bind.kind = sh->game_ctl.radial[ri].bind.kind;
            prof->actions[ri].bind.behavior = sh->game_ctl.radial[ri].bind.behavior;
            prof->actions[ri].bind.code = sh->game_ctl.radial[ri].bind.code;
            prof->actions[ri].bind.flags = sh->game_ctl.radial[ri].bind.flags;
            if (sh->game_ctl.radial[ri].label[0] != '\0') {
                copy_str(prof->actions[ri].label, sizeof(prof->actions[ri].label),
                         sh->game_ctl.radial[ri].label);
            } else {
                fmt_binding_text(&prof->actions[ri].bind, prof->actions[ri].label,
                                 sizeof(prof->actions[ri].label));
            }
        }
    }
    prof->preset_id = SD_PRESET_CUSTOM;
    sh->active_ctl_scheme = si;
}

/* ---- 4. CONTROLS & PRESETS VIEW ---- */
static void controls_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_release_profile *prof = ensure_active_profile(sh);
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_PAPER);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, 4u, SD_GFX_HEIGHT, SD_COL_YELLOW);

    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 14, 24, 150u, SD_COL_INK, "CONTROLS");
    if (sh->save_banner[0] != '\0') {
        bool ok = (sh->save.last_status == SD_SAVE_OK);
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 166, 24, 142u,
                          ok ? SD_COL_GREEN : SD_COL_RED, sh->save_banner);
    }

    const uint8_t visible = 10u;
    if (sh->ctrl_sel < sh->ctrl_scroll) sh->ctrl_scroll = sh->ctrl_sel;
    if (sh->ctrl_sel >= sh->ctrl_scroll + visible) sh->ctrl_scroll = (uint8_t)(sh->ctrl_sel - visible + 1u);

    for (uint8_t i = 0u; i < visible; i++) {
        uint8_t idx = (uint8_t)(sh->ctrl_scroll + i);
        if (idx >= 14u) break;
        uint16_t ry = (uint16_t)(40u + i * 21u);
        bool sel = (idx == sh->ctrl_sel);
        if (sel) {
            sd_gfx_fill_rect(&sh->gfx, 12u, ry, 296u, 19u, SD_COL_INK);
        }
        char left[20];
        char right[36];
        left[0] = '\0';
        right[0] = '\0';
        if (idx == 0u) {
            copy_str(left, sizeof(left), "Preset");
            copy_str(right, sizeof(right), "< ");
            if (sh->has_game_ctl && prof && prof->preset_id == SD_PRESET_CUSTOM &&
                sh->active_ctl_scheme < sh->game_ctl.scheme_count &&
                matches_ctl_scheme(prof, &sh->game_ctl.schemes[sh->active_ctl_scheme])) {
                append_str(right, sizeof(right), "Game: ");
                append_str(right, sizeof(right), sh->game_ctl.schemes[sh->active_ctl_scheme].name);
            } else {
                append_str(right, sizeof(right), sd_preset_name(prof ? prof->preset_id : 0u));
            }
            append_str(right, sizeof(right), " >");
        } else if (idx == 1u) {
            copy_str(left, sizeof(left), "Menu Shortcut");
            copy_str(right, sizeof(right), "< ");
            append_str(right, sizeof(right), escape_mode_label(sh->save.data.global.escape_mode));
            append_str(right, sizeof(right), " >");
        } else if (idx == 2u) {
            copy_str(left, sizeof(left), "Keyboard");
            copy_str(right, sizeof(right), "< ");
            append_str(right, sizeof(right), vkb_shortcut_label(sh->save.data.global.vkb_shortcut));
            append_str(right, sizeof(right), " >");
        } else if (idx == 3u) {
            copy_str(left, sizeof(left), "Quick Wheel");
            copy_str(right, sizeof(right), "< ");
            append_str(right, sizeof(right), wheel_shortcut_label(sh->save.data.global.wheel_shortcut));
            append_str(right, sizeof(right), " >");
        } else {
            uint8_t bidx = (uint8_t)(idx - 4u);
            copy_str(left, sizeof(left), sd_pocket_btn_name(bidx));
            if (prof) fmt_binding_text(&prof->bindings[bidx], right, sizeof(right));
        }

        sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                          18, (int16_t)(ry + 14u), 84u, sel ? SD_COL_PAPER : SD_COL_INK, left);
        sd_gfx_fill_rect(&sh->gfx, 102u, (uint16_t)(ry + 9u), 12u, 2u, SD_COL_CYAN);
        sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                          120, (int16_t)(ry + 14u), 182u, sel ? SD_COL_YELLOW : SD_COL_MUTED_PAPER, right);
    }

    sd_gfx_fill_rect(&sh->gfx, 14u, 260u, 292u, 1u, SD_COL_LIGHT_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 276, 292u, SD_COL_INK,
                      "A Edit  X Reset  Y Save  B Back");
}

static bool controls_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    sd_release_profile *prof = ensure_active_profile(sh);
    if (btn & SD_BTN_UP) {
        sh->ctrl_sel = (sh->ctrl_sel > 0u) ? (uint8_t)(sh->ctrl_sel - 1u) : 13u;
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_DOWN) {
        sh->ctrl_sel = (uint8_t)((sh->ctrl_sel + 1u) % 14u);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if ((btn & (SD_BTN_LEFT | SD_BTN_RIGHT)) && prof) {
        int32_t dir = (btn & SD_BTN_RIGHT) ? 1 : -1;
        if (sh->ctrl_sel == 0u) {
            const int32_t total = 5 + (sh->has_game_ctl ? (int32_t)sh->game_ctl.scheme_count : 0);
            int32_t cur = (int32_t)prof->preset_id;
            if (prof->preset_id == SD_PRESET_CUSTOM) {
                if (sh->has_game_ctl && sh->active_ctl_scheme < sh->game_ctl.scheme_count &&
                    matches_ctl_scheme(prof, &sh->game_ctl.schemes[sh->active_ctl_scheme])) {
                    cur = 5 + (int32_t)sh->active_ctl_scheme;
                } else {
                    cur = (dir > 0) ? -1 : 0;
                }
            }
            cur += dir;
            if (cur < 0) cur = total - 1;
            if (cur >= total) cur = 0;
            if (cur < 5) {
                prof->preset_id = (uint8_t)cur;
                sd_save_fill_preset(prof->preset_id, prof->bindings, prof->actions);
            } else {
                apply_ctl_scheme(sh, prof, (uint8_t)(cur - 5));
            }
            sync_profile_to_router(sh, prof);
            sh->save_banner[0] = '\0';
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
        if (sh->ctrl_sel == 1u) {
            sh->save.data.global.escape_mode = cycle_u8(sh->save.data.global.escape_mode % 3u, 3u, dir);
            sd_router_set_shortcuts(&sh->router, sh->save.data.global.escape_mode,
                                    sh->save.data.global.vkb_shortcut,
                                    sh->save.data.global.wheel_shortcut);
            sh->save_banner[0] = '\0';
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
        if (sh->ctrl_sel == 2u) {
            sh->save.data.global.vkb_shortcut = cycle_u8(sh->save.data.global.vkb_shortcut % 3u, 3u, dir);
            sd_router_set_shortcuts(&sh->router, sh->save.data.global.escape_mode,
                                    sh->save.data.global.vkb_shortcut,
                                    sh->save.data.global.wheel_shortcut);
            sh->save_banner[0] = '\0';
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
        if (sh->ctrl_sel == 3u) {
            sh->save.data.global.wheel_shortcut = cycle_u8(sh->save.data.global.wheel_shortcut % 3u, 3u, dir);
            sd_router_set_shortcuts(&sh->router, sh->save.data.global.escape_mode,
                                    sh->save.data.global.vkb_shortcut,
                                    sh->save.data.global.wheel_shortcut);
            sh->save_banner[0] = '\0';
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            return true;
        }
    }
    if (btn & SD_BTN_X) {
        if (prof) {
            if (sh->has_game_ctl && sh->game_ctl.scheme_count > 0u) {
                uint8_t ds = (sh->game_ctl.default_scheme < sh->game_ctl.scheme_count)
                                 ? sh->game_ctl.default_scheme : 0u;
                apply_ctl_scheme(sh, prof, ds);
            } else {
                prof->preset_id = sh->save.data.global.default_preset;
                sd_save_fill_preset(prof->preset_id, prof->bindings, prof->actions);
            }
            sync_profile_to_router(sh, prof);
        }
        (void)sd_save_commit(&sh->save);
        copy_str(sh->save_banner, sizeof(sh->save_banner), "Reset to Default");
        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        return true;
    }
    if (btn & SD_BTN_Y) {
        commit_with_banner(sh);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_HEADER);
        return true;
    }
    if ((btn & SD_BTN_A) && prof && sh->ctrl_sel >= 4u) {
        sh->bind_btn_idx = (uint8_t)(sh->ctrl_sel - 4u);
        sh->bind_edit = prof->bindings[sh->bind_btn_idx];
        sh->bind_field = 0u;
        sd_vw_switch(&sh->vm, SD_VIEW_BINDING, sh, false);
        return true;
    }
    if (btn & SD_BTN_B) {
        commit_with_banner(sh);
        sd_vw_switch(&sh->vm, (sd_view_id)sh->ctrl_return_view, sh, false);
        return true;
    }
    return false;
}

/* ---- 5. SINGLE-BUTTON BINDING EDITOR ---- */
static void binding_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_PAPER);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, 4u, SD_GFX_HEIGHT, SD_COL_YELLOW);

    char hdr[32];
    copy_str(hdr, sizeof(hdr), "BIND POCKET: ");
    append_str(hdr, sizeof(hdr), sd_pocket_btn_name(sh->bind_btn_idx));
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 14, 26, 290u, SD_COL_INK, hdr);

    const char *labels[4] = {"Type", "Output", "Modifiers", "Behavior"};
    for (uint8_t f = 0u; f < 4u; f++) {
        uint16_t ry = (uint16_t)(58u + f * 32u);
        bool sel = (f == sh->bind_field);
        if (sel) sd_gfx_fill_rect(&sh->gfx, 12u, ry, 296u, 24u, SD_COL_INK);

        char val[28];
        val[0] = '\0';
        if (f == 0u) {
            if (sh->bind_edit.kind == SD_BIND_NONE) copy_str(val, sizeof(val), "< None >");
            else if (sh->bind_edit.kind == SD_BIND_ZX_KEY) copy_str(val, sizeof(val), "< ZX Key >");
            else if (sh->bind_edit.kind == SD_BIND_KEMPSTON) copy_str(val, sizeof(val), "< Kempston >");
            else if (sh->bind_edit.kind == SD_BIND_LAYER) copy_str(val, sizeof(val), "< Menu Layer >");
            else if (sh->bind_edit.kind == SD_BIND_RADIAL) copy_str(val, sizeof(val), "< Quick Wheel >");
            else if (sh->bind_edit.kind == SD_BIND_MACRO) copy_str(val, sizeof(val), "< Start Macro >");
            else if (sh->bind_edit.kind == SD_BIND_VKB) copy_str(val, sizeof(val), "< Virtual Keyboard >");
            else copy_str(val, sizeof(val), "< None >");
        } else if (f == 1u) {
            copy_str(val, sizeof(val), "< ");
            if (sh->bind_edit.kind == SD_BIND_KEMPSTON) {
                static const char *const k_kemp_short[6] = {"Right", "Left", "Down", "Up", "Fire1", "Fire2"};
                append_str(val, sizeof(val), (sh->bind_edit.code < 6u) ? k_kemp_short[sh->bind_edit.code] : "Right");
            } else if (sh->bind_edit.kind == SD_BIND_ZX_KEY) {
                append_str(val, sizeof(val), sd_zx_key_name(sh->bind_edit.code));
            } else {
                append_str(val, sizeof(val), "---");
            }
            append_str(val, sizeof(val), " >");
        } else if (f == 2u) {
            if (sh->bind_edit.kind != SD_BIND_ZX_KEY) copy_str(val, sizeof(val), "N/A");
            else if ((sh->bind_edit.flags & (SD_BIND_FLAG_CAPS | SD_BIND_FLAG_SYM)) == (SD_BIND_FLAG_CAPS | SD_BIND_FLAG_SYM))
                copy_str(val, sizeof(val), "< Caps + Sym >");
            else if (sh->bind_edit.flags & SD_BIND_FLAG_CAPS) copy_str(val, sizeof(val), "< Caps Shift >");
            else if (sh->bind_edit.flags & SD_BIND_FLAG_SYM) copy_str(val, sizeof(val), "< Sym Shift >");
            else copy_str(val, sizeof(val), "< None >");
        } else {
            if (sh->bind_edit.kind != SD_BIND_ZX_KEY && sh->bind_edit.kind != SD_BIND_KEMPSTON) {
                copy_str(val, sizeof(val), "N/A");
            } else if (sh->bind_edit.behavior == SD_BEHAV_PULSE) copy_str(val, sizeof(val), "< Pulse 100ms >");
            else if (sh->bind_edit.behavior == SD_BEHAV_TOGGLE) copy_str(val, sizeof(val), "< Toggle >");
            else copy_str(val, sizeof(val), "< Hold >");
        }

        sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                          18, (int16_t)(ry + 17u), 90u, sel ? SD_COL_PAPER : SD_COL_INK, labels[f]);
        sd_gfx_fill_rect(&sh->gfx, 110u, (uint16_t)(ry + 11u), 16u, 2u, SD_COL_CYAN);
        sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                          132, (int16_t)(ry + 17u), 170u, sel ? SD_COL_YELLOW : SD_COL_MUTED_PAPER, val);
    }

    char preview[40];
    fmt_binding_text(&sh->bind_edit, preview, sizeof(preview));
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 214, 292u, SD_COL_MUTED_PAPER, preview);
    sd_gfx_fill_rect(&sh->gfx, 14u, 260u, 292u, 1u, SD_COL_LIGHT_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 276, 292u, SD_COL_INK,
                      "A Apply   Left/Right Change   B Cancel");
}

static bool binding_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (btn & SD_BTN_UP) {
        sh->bind_field = (sh->bind_field > 0u) ? (uint8_t)(sh->bind_field - 1u) : 3u;
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_DOWN) {
        sh->bind_field = (uint8_t)((sh->bind_field + 1u) & 3u);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & (SD_BTN_LEFT | SD_BTN_RIGHT)) {
        int32_t dir = (btn & SD_BTN_RIGHT) ? 1 : -1;
        if (sh->bind_field == 0u) {
            int32_t cur = (int32_t)sh->bind_edit.kind + dir;
            if (cur < 0) cur = 6;
            if (cur > 6) cur = 0;
            sh->bind_edit.kind = (uint8_t)cur;
            sh->bind_edit.code = 0u;
            sh->bind_edit.flags = 0u;
            sh->bind_edit.behavior = SD_BEHAV_HOLD;
        } else if (sh->bind_field == 1u) {
            if (sh->bind_edit.kind == SD_BIND_KEMPSTON) {
                int32_t c = (int32_t)sh->bind_edit.code + dir;
                if (c < 0) c = 5;
                if (c > 5) c = 0;
                sh->bind_edit.code = (uint8_t)c;
            } else if (sh->bind_edit.kind == SD_BIND_ZX_KEY) {
                int32_t c = (int32_t)sh->bind_edit.code + dir;
                if (c < 0) c = (int32_t)SD_ZX_KEY_COUNT - 1;
                if (c >= (int32_t)SD_ZX_KEY_COUNT) c = 0;
                sh->bind_edit.code = (uint8_t)c;
            }
        } else if (sh->bind_field == 2u && sh->bind_edit.kind == SD_BIND_ZX_KEY) {
            uint8_t cur = (uint8_t)(sh->bind_edit.flags & 3u);
            int32_t n = (int32_t)cur + dir;
            if (n < 0) n = 3;
            if (n > 3) n = 0;
            sh->bind_edit.flags = (uint8_t)n;
        } else if (sh->bind_field == 3u &&
                   (sh->bind_edit.kind == SD_BIND_ZX_KEY || sh->bind_edit.kind == SD_BIND_KEMPSTON)) {
            int32_t b = (int32_t)sh->bind_edit.behavior + dir;
            if (b < 0) b = 2;
            if (b > 2) b = 0;
            sh->bind_edit.behavior = (uint8_t)b;
        }
        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        return true;
    }
    if (btn & SD_BTN_A) {
        sd_release_profile *prof = ensure_active_profile(sh);
        if (prof) {
            prof->bindings[sh->bind_btn_idx] = sh->bind_edit;
            prof->preset_id = SD_PRESET_CUSTOM;
            sync_profile_to_router(sh, prof);
            commit_with_banner(sh);
        }
        sd_vw_switch(&sh->vm, SD_VIEW_CONTROLS, sh, false);
        return true;
    }
    if (btn & SD_BTN_B) {
        sd_vw_switch(&sh->vm, SD_VIEW_CONTROLS, sh, false);
        return true;
    }
    return false;
}

/* ---- 6. NATIVE CORE SETTINGS (GLOBAL + PER-GAME OVERRIDES) ---- */
static void fmt_ovr_val(char *dst, uint32_t cap, bool overridden, const char *val) {
    dst[0] = '\0';
    if (overridden) {
        append_str(dst, cap, "< ");
        append_str(dst, cap, val);
        append_str(dst, cap, " >");
    } else {
        append_str(dst, cap, "Global (");
        append_str(dst, cap, val);
        append_str(dst, cap, ")");
    }
}

static uint8_t settings_row_count(const sd_shell *sh) {
    if (sh->guest_running) return 14u;
    return (sh->settings_scope != 0u) ? 9u : 13u;
}

static uint8_t global_setting_value(const sd_global_settings *g, uint8_t idx) {
    switch (idx) {
    case 0u: return g->border_mode & 1u;
    case 1u: return g->fast_tape & 1u;
    case 2u: return g->tape_sound & 1u;
    case 3u: return (g->cpu_speed < 5u) ? g->cpu_speed : 0u;
    case 4u: return g->psg_mode & 1u;
    case 5u: return g->psg_stereo & 1u;
    case 6u: return g->stereo_mix & 3u;
    case 7u: return (g->audio_fx < SD_AUDIO_FX_COUNT) ? g->audio_fx : 0u;
    case 8u: return (g->audio_fx_level < SD_AUDIO_FX_LVL_COUNT) ? g->audio_fx_level : 0u;
    case 9u: return g->ula_plus & 1u;
    default: return (g->video_fx < SD_VIDEO_FX_COUNT) ? g->video_fx : 0u;
    }
}

static void settings_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    const bool in_game = sh->guest_running;
    const bool game_scope = (sh->settings_scope != 0u);
    const uint8_t count = settings_row_count(sh);

    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_PAPER);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, 4u, SD_GFX_HEIGHT, game_scope ? SD_COL_BLUE : SD_COL_GREEN);

    if (game_scope) {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 14, 22, 144u, SD_COL_BLUE, "GAME SETTINGS");
        if (sh->save_banner[0] != '\0') {
            bool ok = (sh->save.last_status == SD_SAVE_OK);
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 162, 22, 146u,
                              ok ? SD_COL_GREEN : SD_COL_RED, sh->save_banner);
        } else if (sh->loading_title[0] != '\0') {
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 162, 22, 146u, SD_COL_MUTED_PAPER,
                              sh->loading_title);
        }
    } else {
        sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_14B, 14, 22, 160u, SD_COL_INK, "CORE SETTINGS");
        if (sh->save_banner[0] != '\0') {
            bool ok = (sh->save.last_status == SD_SAVE_OK);
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 174, 22, 134u,
                              ok ? SD_COL_GREEN : SD_COL_RED, sh->save_banner);
        } else {
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 174, 22, 134u, SD_COL_MUTED_PAPER, "Global Defaults");
        }
    }

    const sd_global_settings *g = &sh->save.data.global;
    const sd_release_profile *prof =
        game_scope ? sd_save_find_profile(&sh->save.data, sh->active_game_id) : NULL;

    static const char *const k_cpu[5] = {"Original", "7 MHz", "14 MHz", "28 MHz", "56 MHz"};
    static const char *const k_mix[4] = {"None", "25%", "50%", "100%"};
    static const char *const k_mdl[4] = {"Auto", "48K", "128K", "Pentagon"};
    static const char *const k_tape_act[3] = {"Pause / Resume", "Prev Block", "Next Block"};
    static const char *const k_rst_act[3] = {"Warm Reset", "Cold Reset", "Issue NMI"};
    static const char *const k_core_rows[11] = {
        "Border Mode", "Fast Tape Load", "Tape Sound", "CPU Speed",
        "PSG Chip", "PSG Stereo", "Stereo Mix", "Audio FX", "Audio FX Level",
        "ULA+ Palette", "Screen FX"
    };
    const uint8_t visible = 12u;
    uint8_t sel_idx = (sh->settings_sel < count) ? sh->settings_sel : (uint8_t)(count - 1u);
    if (count <= visible) {
        sh->settings_scroll = 0u;
    } else {
        if (sel_idx < sh->settings_scroll) sh->settings_scroll = sel_idx;
        if (sel_idx >= (uint8_t)(sh->settings_scroll + visible)) {
            sh->settings_scroll = (uint8_t)(sel_idx - visible + 1u);
        }
        if (sh->settings_scroll > (uint8_t)(count - visible)) {
            sh->settings_scroll = (uint8_t)(count - visible);
        }
    }
    const uint8_t shown = (count < visible) ? count : visible;
    const uint16_t row_step = (shown > 11u) ? 18u : 20u;
    const uint16_t row_h = (shown > 11u) ? 16u : 18u;

    for (uint8_t vi = 0u; vi < shown; vi++) {
        uint8_t i = (uint8_t)(sh->settings_scroll + vi);
        if (i >= count) break;
        uint16_t ry = (uint16_t)(36u + vi * row_step);
        bool sel = (i == sh->settings_sel);
        if (sel) sd_gfx_fill_rect(&sh->gfx, 12u, ry, 296u, row_h, SD_COL_INK);

        const char *label = "";
        char val_buf[32];
        val_buf[0] = '\0';
        bool row_ovr = false;

        if (i < 8u || (i <= 10u && (!game_scope || in_game))) {
            label = k_core_rows[i];
            uint8_t raw = global_setting_value(g, i);
            if (game_scope && prof && i < 8u) {
                if (i < 7u) {
                    uint8_t ovr_bit = (uint8_t)(1u << i);
                    row_ovr = ((prof->ovr_mask & ovr_bit) != 0u);
                    if (row_ovr) raw = sd_save_get_ovr_value(prof, ovr_bit);
                } else {
                    uint8_t fx_val = 0u;
                    row_ovr = sd_save_get_audio_fx_ovr(prof, &fx_val);
                    if (row_ovr) raw = fx_val;
                }
            }
            const char *vtext = "";
            switch (i) {
            case 0u: vtext = raw ? "Borderless" : "Bordered"; break;
            case 1u: vtext = raw ? "Off" : "On"; break;
            case 2u: vtext = raw ? "Off" : "On"; break;
            case 3u: vtext = (raw < 5u) ? k_cpu[raw] : "Original"; break;
            case 4u: vtext = raw ? "AY8910" : "YM2149"; break;
            case 5u: vtext = raw ? "ACB" : "ABC"; break;
            case 6u: vtext = (raw < 4u) ? k_mix[raw] : "None"; break;
            case 7u: vtext = audio_fx_label(raw); break;
            case 8u: vtext = audio_fx_level_label(raw); break;
            case 9u: vtext = raw ? "Off" : "On"; break;
            default: vtext = video_fx_label(raw); break;
            }
            if (game_scope && i < 8u) {
                fmt_ovr_val(val_buf, sizeof(val_buf), row_ovr, vtext);
            } else {
                append_str(val_buf, sizeof(val_buf), "< ");
                append_str(val_buf, sizeof(val_buf), vtext);
                append_str(val_buf, sizeof(val_buf), " >");
            }
        } else if (in_game) {
            if (i == 11u) {
                label = "Edit Scope";
                copy_str(val_buf, sizeof(val_buf), game_scope ? "< This Game >" : "< Global >");
            } else if (i == 12u) {
                label = "Tape Action";
                copy_str(val_buf, sizeof(val_buf), k_tape_act[sh->tape_action_idx % 3u]);
            } else {
                label = "Reset Core";
                copy_str(val_buf, sizeof(val_buf), k_rst_act[sh->reset_action_idx % 3u]);
            }
        } else if (game_scope) {
            label = "Machine Model";
            row_ovr = (prof && (prof->ovr_mask & SD_OVR_MODEL) != 0u);
            uint8_t mdl = row_ovr ? sd_save_get_ovr_value(prof, SD_OVR_MODEL) : 0u;
            append_str(val_buf, sizeof(val_buf), "< ");
            append_str(val_buf, sizeof(val_buf), k_mdl[mdl & 3u]);
            append_str(val_buf, sizeof(val_buf), " >");
        } else if (i == 11u) {
            label = "Menu Shortcut";
            append_str(val_buf, sizeof(val_buf), "< ");
            append_str(val_buf, sizeof(val_buf), escape_mode_label(g->escape_mode));
            append_str(val_buf, sizeof(val_buf), " >");
        } else {
            label = "Default Preset";
            append_str(val_buf, sizeof(val_buf), "< ");
            append_str(val_buf, sizeof(val_buf), sd_preset_name(g->default_preset));
            append_str(val_buf, sizeof(val_buf), " >");
        }

        uint8_t val_col = sel ? SD_COL_YELLOW : (row_ovr ? SD_COL_BLUE : SD_COL_MUTED_PAPER);
        int16_t baseline = (int16_t)(ry + (row_h == 16u ? 12u : 13u));
        sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                          18, baseline, 124u, sel ? SD_COL_PAPER : SD_COL_INK, label);
        sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                          150, baseline, 152u, val_col, val_buf);
    }

    sd_gfx_fill_rect(&sh->gfx, 14u, 260u, 292u, 1u, SD_COL_LIGHT_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 14, 276, 292u, SD_COL_INK,
                      in_game ? "Left/Right Edit  A Trigger  B Back"
                              : (game_scope ? "Left/Right Edit  X Reset  B Back"
                                            : "Left/Right Edit  B Back"));
}

static bool settings_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    sd_global_settings *g = &sh->save.data.global;
    const bool in_game = sh->guest_running;
    const uint8_t count = settings_row_count(sh);

    if (sh->settings_sel >= count) sh->settings_sel = (uint8_t)(count - 1u);

    if (btn & SD_BTN_UP) {
        sh->settings_sel = (sh->settings_sel > 0u) ? (uint8_t)(sh->settings_sel - 1u) : (uint8_t)(count - 1u);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if (btn & SD_BTN_DOWN) {
        sh->settings_sel = (uint8_t)((sh->settings_sel + 1u) % count);
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        return true;
    }
    if ((btn & SD_BTN_X) && sh->settings_scope != 0u && !in_game) {
        sd_release_profile *prof = ensure_active_profile(sh);
        if (prof) {
            prof->ovr_mask = 0u;
            prof->ovr_bits1 = 0u;
            prof->ovr_bits2 = 0u;
            copy_str(sh->save_banner, sizeof(sh->save_banner), "Reset to Global");
        }
        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        return true;
    }
    if (btn & (SD_BTN_LEFT | SD_BTN_RIGHT)) {
        int32_t dir = (btn & SD_BTN_RIGHT) ? 1 : -1;
        static const uint8_t k_max_vals[8] = {2u, 2u, 2u, 5u, 2u, 2u, 4u, 3u};
        const bool game_scope = (sh->settings_scope != 0u);

        if (sh->settings_sel < 8u || (sh->settings_sel <= 10u && (!game_scope || in_game))) {
            if (game_scope && sh->settings_sel < 8u) {
                sd_release_profile *prof = ensure_active_profile(sh);
                if (prof) {
                    if (sh->settings_sel < 7u) {
                        uint8_t bit = (uint8_t)(1u << sh->settings_sel);
                        uint8_t maxv = k_max_vals[sh->settings_sel];
                        uint8_t state = (prof->ovr_mask & bit)
                                            ? (uint8_t)(1u + sd_save_get_ovr_value(prof, bit))
                                            : 0u;
                        state = cycle_u8(state, (uint8_t)(maxv + 1u), dir);
                        if (state == 0u) {
                            sd_save_set_ovr_value(prof, bit, false, 0u);
                        } else {
                            sd_save_set_ovr_value(prof, bit, true, (uint8_t)(state - 1u));
                        }
                    } else {
                        uint8_t cur_fx = 0u;
                        bool has_fx = sd_save_get_audio_fx_ovr(prof, &cur_fx);
                        uint8_t state = has_fx ? (uint8_t)(1u + cur_fx) : 0u;
                        state = cycle_u8(state, (uint8_t)(SD_AUDIO_FX_COUNT + 1u), dir);
                        if (state == 0u) {
                            sd_save_set_audio_fx_ovr(prof, false, 0u);
                        } else {
                            sd_save_set_audio_fx_ovr(prof, true, (uint8_t)(state - 1u));
                        }
                    }
                }
            } else {
                switch (sh->settings_sel) {
                case 0u: g->border_mode ^= 1u; break;
                case 1u: g->fast_tape ^= 1u; break;
                case 2u: g->tape_sound ^= 1u; break;
                case 3u: g->cpu_speed = cycle_u8(g->cpu_speed & 7u, 5u, dir); break;
                case 4u: g->psg_mode ^= 1u; break;
                case 5u: g->psg_stereo ^= 1u; break;
                case 6u: g->stereo_mix = cycle_u8(g->stereo_mix & 3u, 4u, dir); break;
                case 7u: g->audio_fx = cycle_u8((g->audio_fx < SD_AUDIO_FX_COUNT) ? g->audio_fx : 0u, SD_AUDIO_FX_COUNT, dir); break;
                case 8u: g->audio_fx_level = cycle_u8((g->audio_fx_level < SD_AUDIO_FX_LVL_COUNT) ? g->audio_fx_level : 0u, SD_AUDIO_FX_LVL_COUNT, dir); break;
                case 9u: g->ula_plus ^= 1u; break;
                default: g->video_fx = cycle_u8((g->video_fx < SD_VIDEO_FX_COUNT) ? g->video_fx : 0u, SD_VIDEO_FX_COUNT, dir); break;
                }
            }
        } else if (in_game) {
            if (sh->settings_sel == 11u) {
                if (sh->launch_game) {
                    sh->settings_scope ^= 1u;
                }
                sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
                return true;
            }
            if (sh->settings_sel == 12u) {
                sh->tape_action_idx = cycle_u8(sh->tape_action_idx % 3u, 3u, dir);
                sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
                return true;
            }
            sh->reset_action_idx = cycle_u8(sh->reset_action_idx % 3u, 3u, dir);
            sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
            return true;
        } else if (game_scope) {
            sd_release_profile *prof = ensure_active_profile(sh);
            if (prof) {
                uint8_t mdl = (prof->ovr_mask & SD_OVR_MODEL)
                                  ? sd_save_get_ovr_value(prof, SD_OVR_MODEL)
                                  : 0u;
                mdl = cycle_u8(mdl & 3u, 4u, dir);
                sd_save_set_ovr_value(prof, SD_OVR_MODEL, mdl != 0u, mdl);
            }
        } else if (sh->settings_sel == 11u) {
            g->escape_mode = cycle_u8(g->escape_mode % 3u, 3u, dir);
            sd_router_set_shortcuts(&sh->router, g->escape_mode, g->vkb_shortcut, g->wheel_shortcut);
        } else {
            g->default_preset = cycle_u8(g->default_preset % 5u, 5u, dir);
        }

        sh->pending_settings_apply = true;
        sh->save_banner[0] = '\0';
        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        return true;
    }
    if (btn & SD_BTN_A) {
        if (in_game && sh->settings_sel == 12u) {
            static const uint32_t k_tape_fkeys[3] = {0x00001u, 0x00002u, 0x00004u};
            sh->pending_fkey = k_tape_fkeys[sh->tape_action_idx % 3u];
            sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
            sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
            sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
            return true;
        }
        if (in_game && sh->settings_sel == 13u) {
            static const uint32_t k_rst_fkeys[3] = {0x40400u, 0x20400u, 0x00400u};
            sh->pending_fkey = k_rst_fkeys[sh->reset_action_idx % 3u];
            sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
            sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
            sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
            return true;
        }
        return settings_input(ctx, SD_BTN_RIGHT);
    }
    if (btn & SD_BTN_B) {
        commit_with_banner(sh);
        sd_vw_switch(&sh->vm, (sd_view_id)sh->settings_return_view, sh, false);
        return true;
    }
    return false;
}

/* ---- 7. CONFIRM STOP GAME -> RETURN TO LIBRARY ---- */
static void confirm_stop_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_clear_cover_palette(&sh->gfx);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, SD_GFX_WIDTH, SD_GFX_HEIGHT, SD_COL_PAPER);
    sd_gfx_fill_rect(&sh->gfx, 0u, 0u, 4u, SD_GFX_HEIGHT, SD_COL_RED);

    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 16, 26, 160u, SD_COL_RED, "END SESSION");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_20B, 16, 74, 288u, SD_COL_INK, "Return to Library?");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 16, 108, 288u, SD_COL_MUTED_PAPER,
                      "Current ZX Spectrum session will end.");
    sd_gfx_fill_rect(&sh->gfx, 16u, 152u, 252u, 26u, SD_COL_INK);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, 24, 169, 236u, SD_COL_PAPER,
                      "A  Stop Game & Open Library");
    sd_gfx_fill_rect(&sh->gfx, 16u, 260u, 288u, 1u, SD_COL_LIGHT_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, 16, 276, 288u, SD_COL_INK,
                      "B  Keep Playing");
}

static bool confirm_stop_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    if (btn & SD_BTN_A) {
        sh->pending_stop_to_library = true;
        sd_shell_stop_to_library(sh);
        return true;
    }
    if (btn & SD_BTN_B) {
        sd_vw_switch(&sh->vm, SD_VIEW_ACTION_TRAY, sh, false);
        return true;
    }
    return false;
}

/* ---- 8. 8-WAY QUICK-KEY RADIAL OVERLAY (3x3 COMPASS, 256x192 SAFE) ---- */
static const int8_t k_radial_rc_to_slot[3][3] = {
    {7, 0, 1},
    {6, -1, 2},
    {5, 4, 3}
};
static const uint8_t k_radial_slot_rc[8][2] = {
    {0u, 1u}, {0u, 2u}, {1u, 2u}, {2u, 2u},
    {2u, 1u}, {2u, 0u}, {1u, 0u}, {0u, 0u}
};
static const char *const k_radial_dir[8] = {"N", "NE", "E", "SE", "S", "SW", "W", "NW"};

static void radial_slot_info(const sd_shell *sh, uint8_t slot, sd_btn_binding *out_bind, char *out_label, uint32_t cap) {
    static const struct { const char *lbl; uint8_t code; } k_def[8] = {
        {"1", 15u}, {"2", 16u}, {"3", 17u}, {"4", 18u},
        {"SPACE", 35u}, {"ENTER", 30u}, {"CAPS", 0u}, {"SYM", 36u}
    };
    sd_memset(out_bind, 0u, sizeof(*out_bind));
    out_label[0] = '\0';
    if (slot >= 8u) return;
    if (sh->has_game_ctl && sh->game_ctl.radial_count > 0u) {
        if (slot < sh->game_ctl.radial_count && sh->game_ctl.radial[slot].bind.kind != SD_BIND_NONE) {
            out_bind->kind = sh->game_ctl.radial[slot].bind.kind;
            out_bind->behavior = sh->game_ctl.radial[slot].bind.behavior;
            out_bind->code = sh->game_ctl.radial[slot].bind.code;
            out_bind->flags = sh->game_ctl.radial[slot].bind.flags;
            if (sh->game_ctl.radial[slot].label[0]) {
                copy_str(out_label, cap, sh->game_ctl.radial[slot].label);
            } else {
                fmt_binding_text(out_bind, out_label, cap);
            }
        } else {
            copy_str(out_label, cap, "---");
        }
        return;
    }
    out_bind->kind = SD_BIND_ZX_KEY;
    out_bind->behavior = SD_BEHAV_PULSE;
    out_bind->code = k_def[slot].code;
    copy_str(out_label, cap, k_def[slot].lbl);
}

static void radial_render(void *ctx, uint32_t dirty) {
    sd_shell *sh = (sd_shell *)ctx;
    (void)dirty;
    sd_gfx_set_ui_palette(&sh->gfx);
    sd_gfx_clear_mask(&sh->gfx, 0u, 0u, 320u, 240u);

    const bool borderless = (sd_shell_effective_settings(sh, NULL).border_mode != 0u);
    const uint16_t vw = borderless ? 256u : 320u;
    const uint16_t vh = borderless ? 192u : 240u;
    const uint16_t pw = borderless ? 244u : 276u;
    const uint16_t ph = borderless ? 166u : 174u;
    const uint16_t px = (uint16_t)((vw - pw) / 2u);
    const uint16_t py = (uint16_t)((vh - ph) / 2u);

    sd_gfx_fill_rect(&sh->gfx, px, py, pw, 2u, SD_COL_YELLOW);
    sd_gfx_fill_rect(&sh->gfx, px, (uint16_t)(py + 2u), pw, (uint16_t)(ph - 2u), SD_COL_SCRIM);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B, (int16_t)(px + 8u), (int16_t)(py + 16u),
                      92u, SD_COL_CYAN, "QUICK WHEEL");
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, (int16_t)(px + 102u), (int16_t)(py + 16u),
                      (uint16_t)(pw - 110u), SD_COL_MUTED_INK,
                      sh->loading_title[0] ? sh->loading_title : "8-Way Keys");
    sd_gfx_fill_rect(&sh->gfx, px, (uint16_t)(py + 21u), pw, 1u, SD_COL_DARK_LINE);

    const uint16_t gap = 4u;
    const uint16_t col_w = (uint16_t)((pw - 24u) / 3u);
    const uint16_t cell_h = 36u;
    const uint16_t gx0 = (uint16_t)(px + 8u);
    const uint16_t gy0 = (uint16_t)(py + 26u);

    sd_btn_binding sel_b;
    char sel_lbl[16];
    radial_slot_info(sh, sh->radial_sel, &sel_b, sel_lbl, sizeof(sel_lbl));
    char hub_info[24];
    if (sel_b.kind == SD_BIND_NONE) {
        copy_str(hub_info, sizeof(hub_info), "Empty");
    } else if (sel_b.kind == SD_BIND_ZX_KEY) {
        hub_info[0] = '\0';
        if (sel_b.flags & SD_BIND_FLAG_CAPS) append_str(hub_info, sizeof(hub_info), "CS+");
        if (sel_b.flags & SD_BIND_FLAG_SYM) append_str(hub_info, sizeof(hub_info), "SS+");
        append_str(hub_info, sizeof(hub_info), sd_zx_key_name(sel_b.code));
    } else {
        fmt_binding_text(&sel_b, hub_info, sizeof(hub_info));
    }

    for (uint8_t r = 0u; r < 3u; r++) {
        for (uint8_t c = 0u; c < 3u; c++) {
            uint16_t cx = (uint16_t)(gx0 + c * (col_w + gap));
            uint16_t cy = (uint16_t)(gy0 + r * (cell_h + gap));
            int8_t s = k_radial_rc_to_slot[r][c];
            if (s < 0) {
                sd_gfx_fill_rect(&sh->gfx, cx, cy, col_w, cell_h, SD_COL_INK);
                sd_gfx_fill_rect(&sh->gfx, cx, cy, col_w, 2u, SD_COL_CYAN);
                sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B,
                                  (int16_t)(cx + 6u), (int16_t)(cy + 15u),
                                  (uint16_t)(col_w - 12u), SD_COL_MUTED_INK,
                                  k_radial_dir[sh->radial_sel]);
                sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12B,
                                  (int16_t)(cx + 6u), (int16_t)(cy + 30u),
                                  (uint16_t)(col_w - 12u), SD_COL_YELLOW, hub_info);
                continue;
            }
            sd_btn_binding sb;
            char lbl[16];
            radial_slot_info(sh, (uint8_t)s, &sb, lbl, sizeof(lbl));
            bool sel = ((uint8_t)s == sh->radial_sel);
            if (sel) {
                sd_gfx_fill_rect(&sh->gfx, cx, cy, col_w, cell_h, SD_COL_PAPER);
            } else {
                sd_gfx_fill_rect(&sh->gfx, cx, cy, col_w, cell_h, SD_COL_DARK_CARD);
                sd_gfx_fill_rect(&sh->gfx, cx, cy, col_w, 1u, SD_COL_DARK_LINE);
            }
            sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R,
                              (int16_t)(cx + 5u), (int16_t)(cy + 13u),
                              24u, sel ? SD_COL_BLUE : SD_COL_MUTED_INK, k_radial_dir[(uint8_t)s]);
            uint8_t lcol = sel ? SD_COL_INK : ((sb.kind == SD_BIND_NONE) ? SD_COL_MUTED_INK : SD_COL_PAPER);
            sd_font_draw_text(&sh->fonts, &sh->gfx, sel ? SD_FONT_12B : SD_FONT_12R,
                              (int16_t)(cx + 5u), (int16_t)(cy + 29u),
                              (uint16_t)(col_w - 10u), lcol, lbl);
        }
    }

    sd_gfx_fill_rect(&sh->gfx, px, (uint16_t)(py + ph - 19u), pw, 1u, SD_COL_DARK_LINE);
    sd_font_draw_text(&sh->fonts, &sh->gfx, SD_FONT_12R, (int16_t)(px + 8u), (int16_t)(py + ph - 6u),
                      (uint16_t)(pw - 16u), SD_COL_MUTED_INK, "A Send   D-Pad Aim   B/L Close");
}

static bool radial_input(void *ctx, uint32_t btn) {
    sd_shell *sh = (sd_shell *)ctx;
    uint32_t close_mask = SD_BTN_B | SD_BTN_L;
    const sd_release_profile *prof = ensure_active_profile(sh);
    if (prof) {
        static const uint32_t k_btn_bits[SD_SAVE_MAX_BUTTONS] = {
            SD_BTN_UP, SD_BTN_DOWN, SD_BTN_LEFT, SD_BTN_RIGHT,
            SD_BTN_A, SD_BTN_B, SD_BTN_X, SD_BTN_Y, SD_BTN_L, SD_BTN_R
        };
        for (uint32_t i = 0u; i < SD_SAVE_MAX_BUTTONS; i++) {
            if (prof->bindings[i].kind == SD_BIND_RADIAL) {
                close_mask |= k_btn_bits[i];
            }
        }
    }
    if (btn & close_mask) {
        if (!sd_vw_back(&sh->vm, sh)) {
            sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
            sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
            sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
        }
        return true;
    }
    int8_t dx = 0;
    int8_t dy = 0;
    if (btn & SD_BTN_LEFT) dx -= 1;
    if (btn & SD_BTN_RIGHT) dx += 1;
    if (btn & SD_BTN_UP) dy -= 1;
    if (btn & SD_BTN_DOWN) dy += 1;
    if (dx != 0 || dy != 0) {
        int8_t r = (int8_t)k_radial_slot_rc[sh->radial_sel & 7u][0];
        int8_t c = (int8_t)k_radial_slot_rc[sh->radial_sel & 7u][1];
        if (dx != 0 && dy != 0) {
            r = (int8_t)(1 + dy);
            c = (int8_t)(1 + dx);
        } else {
            int8_t nr = (int8_t)(r + dy);
            int8_t nc = (int8_t)(c + dx);
            if (nr == 1 && nc == 1) {
                nr = (int8_t)(nr + dy);
                nc = (int8_t)(nc + dx);
            }
            if (nr >= 0 && nr <= 2) r = nr;
            if (nc >= 0 && nc <= 2) c = nc;
        }
        int8_t ns = k_radial_rc_to_slot[r][c];
        if (ns >= 0 && (uint8_t)ns != sh->radial_sel) {
            sh->radial_sel = (uint8_t)ns;
            sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        }
        return true;
    }
    if (btn & SD_BTN_A) {
        sd_btn_binding sb;
        char lbl[16];
        radial_slot_info(sh, sh->radial_sel, &sb, lbl, sizeof(lbl));
        if (sb.kind != SD_BIND_NONE) {
            uint32_t now = sh->plat.now_ms ? sh->plat.now_ms(sh->plat.slot_ctx) : 0u;
            sd_router_trigger_action(&sh->router, (uint8_t)(sh->radial_sel & 3u), &sb, now);
            if (sb.behavior != SD_BEHAV_TOGGLE) {
                sh->vm.return_view = SD_VIEW_NONE;
                sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
                sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
                sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
            } else {
                sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
            }
        }
        return true;
    }
    return false;
}

static void sd_shell_enter_vkb_direct(sd_shell *sh) {
    if (!sh) return;
    sh->repeat_btn = 0u;
    sh->save_banner[0] = '\0';
    sh->vkb_row = 1u;
    sh->vkb_col = 0u;
    sh->vkb_caps = false;
    sh->vkb_sym = false;
    sh->vkb_direct = true;
    sd_router_set_vkb_rows(&sh->router, NULL);
    sd_router_set_owner(&sh->router, SD_OWNER_ACTIONS);
    sd_vw_switch(&sh->vm, SD_VIEW_VKB, sh, false);
    sd_shell_render_current(sh);
}

static void sd_shell_enter_radial(sd_shell *sh) {
    if (!sh) return;
    sh->repeat_btn = 0u;
    sh->save_banner[0] = '\0';
    sh->vm.return_view = SD_VIEW_NONE;
    sd_router_set_owner(&sh->router, SD_OWNER_UI);
    sd_vw_switch(&sh->vm, SD_VIEW_RADIAL, sh, false);
    sd_shell_render_current(sh);
}

void sd_shell_register_m4_views(sd_shell *sh) {
    if (!sh) return;
    static const sd_view_hooks k_loading = {NULL, NULL, loading_render, loading_input};
    static const sd_view_hooks k_load_err = {NULL, NULL, load_error_render, load_error_input};
    static const sd_view_hooks k_tray = {NULL, NULL, tray_render, tray_input};
    static const sd_view_hooks k_ctrl = {NULL, NULL, controls_render, controls_input};
    static const sd_view_hooks k_bind = {NULL, NULL, binding_render, binding_input};
    static const sd_view_hooks k_vkb = {NULL, NULL, vkb_render, vkb_input};
    static const sd_view_hooks k_set = {NULL, NULL, settings_render, settings_input};
    static const sd_view_hooks k_stop = {NULL, NULL, confirm_stop_render, confirm_stop_input};
    static const sd_view_hooks k_radial = {NULL, NULL, radial_render, radial_input};

    sd_vw_register(&sh->vm, SD_VIEW_LOADING, &k_loading);
    sd_vw_register(&sh->vm, SD_VIEW_LOAD_ERROR, &k_load_err);
    sd_vw_register(&sh->vm, SD_VIEW_ACTION_TRAY, &k_tray);
    sd_vw_register(&sh->vm, SD_VIEW_CONTROLS, &k_ctrl);
    sd_vw_register(&sh->vm, SD_VIEW_BINDING, &k_bind);
    sd_vw_register(&sh->vm, SD_VIEW_VKB, &k_vkb);
    sd_vw_register(&sh->vm, SD_VIEW_SETTINGS, &k_set);
    sd_vw_register(&sh->vm, SD_VIEW_CONFIRM_STOP, &k_stop);
    sd_vw_register(&sh->vm, SD_VIEW_RADIAL, &k_radial);
}

void sd_shell_set_loading_stage(sd_shell *sh, const char *stage) {
    if (!sh) return;
    copy_str(sh->loading_stage, sizeof(sh->loading_stage), stage);
    if (sh->vm.current == SD_VIEW_LOADING) {
        sd_vw_invalidate(&sh->vm, SD_DIRTY_FOOTER);
        sd_shell_render_current(sh);
    }
}

void sd_shell_fail_launch(sd_shell *sh, const char *reason, const char *hint, bool can_retry) {
    if (!sh) return;
    sh->guest_running = false;
    sh->loading_curtain_active = false;
    sh->launch_requested = false;
    sh->cover_loading = false;
    copy_str(sh->load_error_reason, sizeof(sh->load_error_reason),
             reason ? reason : "Game failed to load");
    copy_str(sh->load_error_hint, sizeof(sh->load_error_hint),
             hint ? hint : "Check SD card or file format");
    copy_str(sh->launch_status, sizeof(sh->launch_status), sh->load_error_reason);
    sh->load_error_can_retry = can_retry;
    sd_router_stop_autokey(&sh->router);
    sd_router_clear_toggles_and_pulses(&sh->router);
    sd_router_set_owner(&sh->router, SD_OWNER_UI);
    sd_vw_switch(&sh->vm, SD_VIEW_LOAD_ERROR, sh, false);
    sd_shell_render_current(sh);
}

void sd_shell_finish_launch(sd_shell *sh, bool has_autokey, bool is_48k, uint32_t now_ms) {
    if (!sh) return;
    sh->launch_requested = false;
    sh->guest_running = true;
    sd_router_clear_toggles_and_pulses(&sh->router);
    sd_release_profile *prof = ensure_active_profile(sh);
    if (prof) sync_profile_to_router(sh, prof);

    if (has_autokey) {
        copy_str(sh->loading_stage, sizeof(sh->loading_stage), "Auto-loading tape...");
        if (sh->vm.current == SD_VIEW_LOADING) {
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            sd_shell_render_current(sh);
        }
        sh->loading_curtain_active = true;
        sd_router_start_autokey(&sh->router, is_48k, now_ms);
        sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
        return;
    }

    sh->loading_curtain_active = false;
    sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
    sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
    sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
}

void sd_shell_enter_action_tray(sd_shell *sh) {
    if (!sh) return;
    sh->repeat_btn = 0u;
    sh->tray_tab = 0u;
    sh->tray_sel = 0u;
    sh->save_banner[0] = '\0';
    sh->vm.return_view = SD_VIEW_NONE;
    if (has_tape_swap(sh)) {
        sh->swap_target_idx = (uint16_t)((sh->active_release_idx + 1u) % sh->active_release_count);
        sd_shell_refresh_swap_label(sh);
    }
    sd_router_set_owner(&sh->router, SD_OWNER_ACTIONS);
    sd_vw_switch(&sh->vm, SD_VIEW_ACTION_TRAY, sh, false);
    sd_shell_render_current(sh);
}

void sd_shell_notify_tape_swap(sd_shell *sh, bool ok) {
    if (!sh) return;
    if (ok) {
        sh->save_banner[0] = '\0';
        sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
        sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
        sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
    } else {
        copy_str(sh->save_banner, sizeof(sh->save_banner), "Tape read failed");
        sd_vw_invalidate(&sh->vm, SD_DIRTY_LIST);
        sd_shell_render_current(sh);
    }
}

void sd_shell_notify_savestate(sd_shell *sh, uint8_t op, bool ok) {
    if (!sh) return;
    if (op == 1u) {
        copy_str(sh->save_banner, sizeof(sh->save_banner), ok ? "State Saved" : "Save Failed");
        sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
        sd_shell_render_current(sh);
    } else if (op == 2u) {
        if (ok) {
            sh->save_banner[0] = '\0';
            sd_router_clear_toggles_and_pulses(&sh->router);
            sd_router_set_owner(&sh->router, SD_OWNER_GUEST);
            sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
            sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
        } else {
            copy_str(sh->save_banner, sizeof(sh->save_banner), "No Save Found");
            sd_vw_invalidate(&sh->vm, SD_DIRTY_ALL);
            sd_shell_render_current(sh);
        }
    }
}

void sd_shell_open_settings(sd_shell *sh, uint8_t scope, uint8_t return_view) {
    if (!sh) return;
    sh->settings_sel = 0u;
    sh->settings_scroll = 0u;
    sh->settings_scope = (scope != 0u) ? 1u : 0u;
    sh->settings_return_view = return_view;
    sh->save_banner[0] = '\0';
    sd_vw_switch(&sh->vm, SD_VIEW_SETTINGS, sh, false);
}

sd_global_settings sd_shell_effective_settings(const sd_shell *sh, uint8_t *out_model_override) {
    sd_global_settings empty;
    sd_memset(&empty, 0u, sizeof(empty));
    if (out_model_override) *out_model_override = 0u;
    if (!sh) return empty;
    if (((sh->guest_running || sh->launch_requested) && sh->launch_game) ||
        (sh->vm.current == SD_VIEW_SETTINGS && sh->settings_scope != 0u)) {
        return sd_save_resolve_settings(&sh->save.data, sh->active_game_id, out_model_override);
    }
    return sh->save.data.global;
}

void sd_shell_stop_to_library(sd_shell *sh) {
    if (!sh) return;
    sh->guest_running = false;
    sh->loading_curtain_active = false;
    sh->launch_requested = false;
    sh->launch_game = false;
    sh->pending_tape_swap = false;
    sh->active_first_release = 0u;
    sh->active_release_count = 0u;
    sh->active_release_idx = 0u;
    sh->vkb_caps = false;
    sh->vkb_sym = false;
    sh->vkb_direct = false;
    sh->pending_settings_apply = true;
    sd_router_stop_autokey(&sh->router);
    sd_router_clear_toggles_and_pulses(&sh->router);
    sd_router_set_owner(&sh->router, SD_OWNER_UI);
    sd_vw_switch(&sh->vm, sh->has_catalog ? SD_VIEW_LIBRARY : SD_VIEW_EMPTY, sh, false);
    sd_shell_render_current(sh);
}

bool sd_shell_step_live(sd_shell *sh, uint32_t pad_now, uint32_t now_ms, sd_guest_input_out *out_guest) {
    if (!sh || !out_guest) return false;
    sd_router_events ev = sd_router_step(&sh->router, pad_now, now_ms, out_guest);

    if (ev.autokey_finished && sh->loading_curtain_active) {
        sh->loading_curtain_active = false;
        if (sh->guest_running && sh->vm.current == SD_VIEW_LOADING) {
            sd_vw_switch(&sh->vm, SD_VIEW_NONE, sh, false);
            sd_gfx_set_mode(&sh->gfx, SD_GFX_MODE_GUEST, 50000u);
        }
    }

    if (ev.open_actions && sh->guest_running) {
        sh->loading_curtain_active = false;
        sd_shell_enter_action_tray(sh);
        return sh->launch_requested;
    }
    if (ev.open_vkb && sh->guest_running) {
        sh->loading_curtain_active = false;
        sd_shell_enter_vkb_direct(sh);
        return sh->launch_requested;
    }
    if (ev.open_radial && sh->guest_running) {
        sh->loading_curtain_active = false;
        sd_shell_enter_radial(sh);
        return sh->launch_requested;
    }

    /* When in a full-screen/overlay companion view, handle repeat + UI input cleanly. */
    if (!sh->guest_running || sh->vm.current != SD_VIEW_NONE) {
        uint32_t action_btn = ev.ui_newly_pressed;
        static const uint32_t k_nav = SD_BTN_UP | SD_BTN_DOWN | SD_BTN_L | SD_BTN_R | SD_BTN_LEFT | SD_BTN_RIGHT;
        uint32_t frame_now = sd_gfx_frame_counter(&sh->gfx);
        uint32_t nav_hit = ev.ui_newly_pressed & k_nav;
        if (nav_hit != 0u) {
            sh->repeat_btn = nav_hit;
            sh->repeat_next_frame = frame_now + 18u;
        } else if (sh->repeat_btn != 0u) {
            if ((pad_now & sh->repeat_btn) == 0u || sh->router.neutral_required) {
                sh->repeat_btn = 0u;
            } else if ((int32_t)(frame_now - sh->repeat_next_frame) >= 0) {
                action_btn |= sh->repeat_btn;
                sh->repeat_next_frame = frame_now + 5u;
            }
        }
        if (action_btn != 0u && sh->vm.current != SD_VIEW_NONE) {
            sd_vw_handle_input(&sh->vm, sh, action_btn);
        } else if (!sh->launch_requested && sh->vm.current != SD_VIEW_NONE) {
            (void)sd_shell_step_cover_reveal(sh);
        }
        if (!sh->launch_requested && sh->vm.current != SD_VIEW_NONE) {
            sd_shell_render_current(sh);
        }
    }
    return sh->launch_requested;
}
