/* SPDX-License-Identifier: MIT
 * Zero-allocation M2/M3/M4 companion UI shell, live Action Tray, Controls, VKB, and Settings.
 */
#ifndef SPECTRUMDECK_SD_SHELL_H
#define SPECTRUMDECK_SD_SHELL_H

#include "catalog_reader.h"
#include "sd_font_art.h"
#include "sd_gfx.h"
#include "sd_input_router.h"
#include "sd_save_store.h"
#include "view_core.h"

#include <stdbool.h>
#include <stdint.h>

enum {
    SD_SLOT_TAPE = 2u,
    SD_SLOT_SNAPSHOT = 4u,
    SD_SLOT_INDEX = 0x1000u,
    SD_SLOT_SPLASH = 0x1007u,
    SD_SLOT_SAVESTATE = 0x1008u,
    SD_SLOT_ROM = 0x0200u
};

enum {
    SD_FMT_FIXTURE = 0u,
    SD_FMT_TAP = 1u,
    SD_FMT_TZX = 2u,
    SD_FMT_Z80 = 3u,
    SD_FMT_SNA = 4u
};

enum {
    SD_BTN_UP = 1u << 0,
    SD_BTN_DOWN = 1u << 1,
    SD_BTN_LEFT = 1u << 2,
    SD_BTN_RIGHT = 1u << 3,
    SD_BTN_A = 1u << 4,
    SD_BTN_B = 1u << 5,
    SD_BTN_X = 1u << 6,
    SD_BTN_Y = 1u << 7,
    SD_BTN_L = 1u << 8,
    SD_BTN_R = 1u << 9,
    SD_BTN_SELECT = 1u << 14,
    SD_BTN_START = 1u << 15
};

typedef struct {
    sd_slot_read_fn slot_read;
    void *slot_ctx;
    uint32_t (*read_pad)(void *ctx);
    bool (*check_boot_rom)(void *ctx);
    void (*yield_tick)(void *ctx);
    const uint8_t *fallback_font_8x8;
    int (*open_release_slot)(void *ctx, uint16_t slot_id, const char *rel_path);
    sd_save_ops save_ops;
    void *save_ctx;
    uint32_t (*now_ms)(void *ctx);
} sd_shell_platform;

typedef struct {
    uint8_t id[16];
    uint8_t pal[672];
    uint32_t sram_addr;
    uint32_t lru;
    uint16_t w;
    uint16_t h;
    bool valid;
} sd_cover_cache_entry;

typedef struct {
    sd_shell_platform plat;
    sd_gfx gfx;
    sd_view_manager vm;
    sd_font_bank fonts;
    sd_art_bank art;
    sd_catalog cat;
    sd_catalog_page page;
    sd_catalog_release page_releases[SD_CATALOG_PAGE_ROWS];
    bool page_rel_valid[SD_CATALOG_PAGE_ROWS];
    sd_catalog_release sel_release;
    sd_cover_cache_entry cover_cache[SD_COVER_CACHE_SLOTS];
    uint32_t cover_lru_tick;
    uint32_t active_cover_sram;
    uint8_t active_cover_slot;
    sd_art_stream art_stream;
    uint8_t stream_slot;
    uint8_t stream_pal[672];
    uint8_t stream_game_id[16];
    bool cover_loading;
    uint8_t cover_reveal;
    uint8_t cover_reveal_step;
    uint32_t repeat_btn;
    uint32_t repeat_next_frame;
    uint8_t cover_pal[672];
    bool has_catalog;
    bool has_art;
    bool has_cover;
    bool has_release;
    bool has_boot_rom;
    uint32_t catalog_file_bytes;
    uint32_t sel_index;
    uint32_t page_first;
    uint8_t active_collection;
    bool az_open;
    uint8_t az_idx;
    char collection_label[24];
    uint32_t prev_pad;
    bool launch_requested;
    bool launch_game;
    uint16_t launch_slot;
    uint8_t launch_ioctl_index;
    uint16_t launch_model;
    uint16_t launch_format;
    uint32_t launch_bytes;
    char launch_status[48];
    uint32_t art_load_count;

    /* M4 runtime: durable A/B saves, single-owner router, loading curtain, overlay views */
    sd_save_store save;
    sd_input_router router;
    bool guest_running;
    bool loading_curtain_active;
    uint8_t active_game_id[16];
    char loading_title[48];
    char loading_stage[32];
    char save_banner[32];
    uint8_t tray_sel;
    uint8_t tray_tab;
    uint8_t ctrl_sel;
    uint8_t ctrl_scroll;
    uint8_t ctrl_return_view;
    uint8_t bind_btn_idx;
    uint8_t bind_field;
    sd_btn_binding bind_edit;
    uint8_t vkb_row;
    uint8_t vkb_col;
    bool vkb_caps;
    bool vkb_sym;
    bool vkb_direct;
    uint8_t settings_sel;
    uint8_t settings_scroll;
    uint8_t settings_return_view;
    uint8_t settings_scope; /* 0 = Global, 1 = Per-Game */
    uint8_t tape_action_idx;
    uint8_t reset_action_idx;
    bool pending_settings_apply;
    bool pending_stop_to_library;
    uint32_t pending_fkey;
    char load_error_reason[48];
    char load_error_hint[48];
    bool load_error_can_retry;
    bool has_game_ctl;
    sd_ctl_entry game_ctl;
    uint8_t active_ctl_scheme;
    uint8_t radial_sel;
    uint8_t pending_savestate_op;
    uint16_t sel_rel_offset;
    char sel_details[224];
    char sel_rel_label[40];
    uint32_t active_first_release;
    uint16_t active_release_count;
    uint16_t active_release_idx;
    uint16_t swap_target_idx;
    char swap_rel_label[32];
    bool pending_tape_swap;
    uint8_t swap_ioctl_index;
    uint32_t swap_bytes;
} sd_shell;

void sd_shell_load_game_controls(sd_shell *sh, uint32_t game_index, const uint8_t game_id[16]);

bool sd_shell_init(sd_shell *sh, const sd_gfx_ops *gfx_ops, void *gfx_ctx,
                   const sd_shell_platform *plat, uint32_t catalog_file_bytes);
bool sd_shell_poll_step(sd_shell *sh);
bool sd_shell_step_buttons(sd_shell *sh, uint32_t pad_now);

void sd_shell_register_m4_views(sd_shell *sh);
void sd_shell_draw_cover_card_at(sd_shell *sh, uint16_t card_x, uint16_t card_y, uint8_t card_bg);
bool sd_shell_step_cover_reveal(sd_shell *sh);
void sd_shell_render_current(sd_shell *sh);
void sd_shell_set_loading_stage(sd_shell *sh, const char *stage);
void sd_shell_fail_launch(sd_shell *sh, const char *reason, const char *hint, bool can_retry);
void sd_shell_retry_launch(sd_shell *sh);
void sd_shell_finish_launch(sd_shell *sh, bool has_autokey, bool is_48k, uint32_t now_ms);
void sd_shell_enter_action_tray(sd_shell *sh);
void sd_shell_notify_savestate(sd_shell *sh, uint8_t op, bool ok);
void sd_shell_open_settings(sd_shell *sh, uint8_t scope, uint8_t return_view);
sd_global_settings sd_shell_effective_settings(const sd_shell *sh, uint8_t *out_model_override);
void sd_shell_stop_to_library(sd_shell *sh);
bool sd_shell_step_live(sd_shell *sh, uint32_t pad_now, uint32_t now_ms, sd_guest_input_out *out_guest);
void sd_shell_read_cat_str(const sd_shell *sh, uint32_t off, char *dst, uint32_t cap);
void sd_shell_refresh_swap_label(sd_shell *sh);
void sd_shell_notify_tape_swap(sd_shell *sh, bool ok);

#endif
