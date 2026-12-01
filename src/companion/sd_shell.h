/* SPDX-License-Identifier: MIT
 * Zero-allocation M2 companion UI shell (Library, Details, Empty, Recovery).
 */
#ifndef SPECTRUMDECK_SD_SHELL_H
#define SPECTRUMDECK_SD_SHELL_H

#include "catalog_reader.h"
#include "sd_font_art.h"
#include "sd_gfx.h"
#include "view_core.h"

#include <stdbool.h>
#include <stdint.h>

enum {
    SD_SLOT_INDEX = 0x1000u,
    SD_SLOT_ROM = 0x0200u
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
} sd_shell_platform;

typedef struct {
    sd_shell_platform plat;
    sd_gfx gfx;
    sd_view_manager vm;
    sd_font_bank fonts;
    sd_art_bank art;
    sd_catalog cat;
    sd_catalog_page page;
    sd_catalog_release sel_release;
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
    char collection_label[24];
    uint32_t prev_pad;
    bool launch_requested;
    uint32_t art_load_count;
} sd_shell;

bool sd_shell_init(sd_shell *sh, const sd_gfx_ops *gfx_ops, void *gfx_ctx,
                   const sd_shell_platform *plat, uint32_t catalog_file_bytes);
bool sd_shell_poll_step(sd_shell *sh);
bool sd_shell_step_buttons(sd_shell *sh, uint32_t pad_now);

#endif
