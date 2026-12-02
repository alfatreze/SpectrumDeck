/* SPDX-License-Identifier: MIT
 * Zero-allocation Helios-lite view & dirty-region manager for M2 companion UI.
 */
#include "view_core.h"
#include "sd_mem.h"

static bool valid_view(sd_view_id id) {
    return id > SD_VIEW_NONE && id < SD_VIEW_COUNT;
}

void sd_vw_init(sd_view_manager *vm) {
    sd_memset(vm, 0u, sizeof(*vm));
    vm->current = SD_VIEW_NONE;
    vm->return_view = SD_VIEW_NONE;
}

bool sd_vw_register(sd_view_manager *vm, sd_view_id id, const sd_view_hooks *hooks) {
    if (!vm || !hooks || !valid_view(id)) {
        return false;
    }
    vm->views[id] = *hooks;
    return true;
}

bool sd_vw_switch(sd_view_manager *vm, sd_view_id next, void *ctx, bool push_return) {
    if (!vm || (next != SD_VIEW_NONE && !valid_view(next))) {
        return false;
    }
    if (push_return && valid_view(vm->current) && vm->current != next) {
        vm->return_view = vm->current;
    }
    if (valid_view(vm->current) && vm->views[vm->current].exit) {
        vm->views[vm->current].exit(ctx);
    }
    vm->current = next;
    if (next == SD_VIEW_NONE) {
        vm->dirty_mask = SD_DIRTY_NONE;
        vm->pending_dirty_mask = SD_DIRTY_NONE;
        vm->transition_count++;
        return true;
    }
    vm->dirty_mask = SD_DIRTY_ALL;
    vm->pending_dirty_mask = SD_DIRTY_ALL;
    vm->transition_count++;
    if (vm->views[next].enter) {
        vm->views[next].enter(ctx);
    }
    return true;
}

bool sd_vw_back(sd_view_manager *vm, void *ctx) {
    if (!vm || !valid_view(vm->return_view)) {
        return false;
    }
    sd_view_id target = vm->return_view;
    vm->return_view = SD_VIEW_NONE;
    return sd_vw_switch(vm, target, ctx, false);
}

void sd_vw_invalidate(sd_view_manager *vm, uint32_t dirty_bits) {
    if (!vm) {
        return;
    }
    vm->dirty_mask |= (dirty_bits & SD_DIRTY_ALL);
}

bool sd_vw_cover_matches(const sd_view_manager *vm, const uint8_t id[16]) {
    if (!vm || !id || !vm->cover_reuse_valid) {
        return false;
    }
    return sd_memcmp(vm->cover_reuse_id, id, 16u) == 0;
}

void sd_vw_set_cover_key(sd_view_manager *vm, const uint8_t id[16], uint16_t w, uint16_t h) {
    if (!vm || !id) {
        return;
    }
    sd_memcpy(vm->cover_reuse_id, id, 16u);
    vm->cover_w = w;
    vm->cover_h = h;
    vm->cover_reuse_valid = true;
}

void sd_vw_clear_cover_key(sd_view_manager *vm) {
    if (!vm) {
        return;
    }
    sd_memset(vm->cover_reuse_id, 0u, 16u);
    vm->cover_w = 0u;
    vm->cover_h = 0u;
    vm->cover_reuse_valid = false;
}

bool sd_vw_handle_input(sd_view_manager *vm, void *ctx, uint32_t newly_pressed) {
    if (!vm || !valid_view(vm->current) || !vm->views[vm->current].handle_input) {
        return false;
    }
    return vm->views[vm->current].handle_input(ctx, newly_pressed);
}

bool sd_vw_step_frame(sd_view_manager *vm, void *ctx) {
    if (!vm || !valid_view(vm->current) || vm->dirty_mask == SD_DIRTY_NONE) {
        return false;
    }
    /* Double-buffered presentation requires carrying dirty bits across swap if only a sub-region redrew.
     * View hooks currently draw cleanly within SD_DIRTY_ALL or subregions; we pass union with pending_dirty_mask. */
    uint32_t render_bits = vm->dirty_mask | vm->pending_dirty_mask;
    uint32_t next_pending = vm->dirty_mask;
    if (vm->views[vm->current].render) {
        vm->views[vm->current].render(ctx, render_bits);
    }
    vm->dirty_mask = SD_DIRTY_NONE;
    vm->pending_dirty_mask = (render_bits == SD_DIRTY_ALL) ? SD_DIRTY_NONE : next_pending;
    vm->frame_gen++;
    return true;
}
