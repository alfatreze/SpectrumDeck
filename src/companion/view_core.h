/* SPDX-License-Identifier: MIT
 * Zero-allocation Helios-lite view & dirty-region manager for M2 companion UI.
 */
#ifndef SPECTRUMDECK_VIEW_CORE_H
#define SPECTRUMDECK_VIEW_CORE_H

#include <stdbool.h>
#include <stdint.h>

typedef enum {
    SD_VIEW_NONE = 0,
    SD_VIEW_LIBRARY = 1,
    SD_VIEW_DETAILS = 2,
    SD_VIEW_EMPTY = 3,
    SD_VIEW_RECOVERY = 4,
    SD_VIEW_LOADING = 5,
    SD_VIEW_ACTION_TRAY = 6,
    SD_VIEW_CONTROLS = 7,
    SD_VIEW_BINDING = 8,
    SD_VIEW_VKB = 9,
    SD_VIEW_SETTINGS = 10,
    SD_VIEW_CONFIRM_STOP = 11,
    SD_VIEW_LOAD_ERROR = 12,
    SD_VIEW_RADIAL = 13,
    SD_VIEW_COUNT
} sd_view_id;

enum {
    SD_DIRTY_NONE = 0u,
    SD_DIRTY_HEADER = 1u << 0,
    SD_DIRTY_LIST = 1u << 1,
    SD_DIRTY_COVER = 1u << 2,
    SD_DIRTY_FOOTER = 1u << 3,
    SD_DIRTY_ALL = 0x0Fu
};

typedef struct {
    void (*enter)(void *ctx);
    void (*exit)(void *ctx);
    void (*render)(void *ctx, uint32_t dirty);
    bool (*handle_input)(void *ctx, uint32_t newly_pressed);
} sd_view_hooks;

typedef struct {
    sd_view_id current;
    sd_view_id return_view;
    uint32_t dirty_mask;
    uint32_t pending_dirty_mask;
    uint8_t cover_reuse_id[16];
    uint16_t cover_w;
    uint16_t cover_h;
    bool cover_reuse_valid;
    uint32_t transition_count;
    uint32_t frame_gen;
    sd_view_hooks views[SD_VIEW_COUNT];
} sd_view_manager;

void sd_vw_init(sd_view_manager *vm);
bool sd_vw_register(sd_view_manager *vm, sd_view_id id, const sd_view_hooks *hooks);
bool sd_vw_switch(sd_view_manager *vm, sd_view_id next, void *ctx, bool push_return);
bool sd_vw_back(sd_view_manager *vm, void *ctx);
void sd_vw_invalidate(sd_view_manager *vm, uint32_t dirty_bits);
bool sd_vw_cover_matches(const sd_view_manager *vm, const uint8_t id[16]);
void sd_vw_set_cover_key(sd_view_manager *vm, const uint8_t id[16], uint16_t w, uint16_t h);
void sd_vw_clear_cover_key(sd_view_manager *vm);
bool sd_vw_handle_input(sd_view_manager *vm, void *ctx, uint32_t newly_pressed);
bool sd_vw_step_frame(sd_view_manager *vm, void *ctx);

#endif
