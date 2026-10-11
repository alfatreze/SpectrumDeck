/* SPDX-License-Identifier: MIT */
#include "boot_session.h"
#include <limits.h>

static bool start(sd_boot_session *s, sd_boot_state state, sd_boot_task task,
                  uint32_t now) {
    if (s->exhausted || s->sequence == UINT32_MAX) {
        s->exhausted = true;
        s->state = SD_BOOT_RECOVERY;
        s->task = SD_BOOT_NONE;
        s->issued = false;
        return false;
    }
    ++s->sequence;
    s->state = state;
    s->task = task;
    s->started_ms = now;
    s->issued = false;
    return true;
}

bool sd_boot_init(sd_boot_session *s, uint32_t timeout) {
    s->sequence = 0;
    s->started_ms = 0;
    s->task = SD_BOOT_NONE;
    s->issued = false;
    s->exhausted = false;
    s->state = SD_BOOT_WAIT_EXIT;
    s->epoch = 1;
    s->timeout_ms = timeout;
    if (!timeout || timeout > INT32_MAX) {
        s->exhausted = true;
        return false;
    }
    return true;
}

void sd_boot_reset_enter(sd_boot_session *s) {
    if (s->epoch == UINT32_MAX) s->exhausted = true;
    else ++s->epoch;
    s->state = SD_BOOT_WAIT_EXIT;
    s->task = SD_BOOT_NONE;
    s->issued = false;
}

bool sd_boot_reset_exit(sd_boot_session *s, uint32_t now) {
    if (s->state != SD_BOOT_WAIT_EXIT || s->exhausted) return false;
    return start(s, SD_BOOT_LOADING, SD_BOOT_FONT, now);
}

bool sd_boot_take_task(sd_boot_session *s, sd_boot_ticket *ticket) {
    if (s->exhausted || s->issued || s->task == SD_BOOT_NONE) return false;
    *ticket = (sd_boot_ticket){s->epoch, s->sequence, s->task};
    s->issued = true;
    return true;
}

void sd_boot_tick(sd_boot_session *s, uint32_t now) {
    if ((s->state == SD_BOOT_LOADING || s->state == SD_BOOT_PREPARING) &&
        (uint32_t)(now - s->started_ms) >= s->timeout_ms) {
        s->state = SD_BOOT_RECOVERY;
        s->task = SD_BOOT_NONE;
        s->issued = false;
    }
}

bool sd_boot_complete(sd_boot_session *s, sd_boot_ticket ticket, bool success,
                      bool verified, uint32_t now) {
    sd_boot_tick(s, now);
    if (!s->issued || s->exhausted || ticket.epoch != s->epoch ||
        ticket.sequence != s->sequence || ticket.task != s->task) return false;
    s->issued = false;
    if (!success || ((s->task == SD_BOOT_GAME || s->task == SD_BOOT_NATIVE) && !verified)) {
        s->state = SD_BOOT_RECOVERY;
        s->task = SD_BOOT_NONE;
        return true;
    }
    if (s->task == SD_BOOT_FONT) return start(s, SD_BOOT_LOADING, SD_BOOT_PALETTE, now);
    if (s->task == SD_BOOT_PALETTE) return start(s, SD_BOOT_LOADING, SD_BOOT_CATALOG, now);
    s->state = s->task == SD_BOOT_CATALOG ? SD_BOOT_LIBRARY : SD_BOOT_RUNNING;
    s->task = SD_BOOT_NONE;
    return true;
}

bool sd_boot_launch(sd_boot_session *s, bool native, uint32_t now) {
    if (s->exhausted || (s->state != SD_BOOT_LIBRARY &&
        !(native && s->state == SD_BOOT_RECOVERY))) return false;
    return start(s, SD_BOOT_PREPARING, native ? SD_BOOT_NATIVE : SD_BOOT_GAME, now);
}

bool sd_boot_retry(sd_boot_session *s, uint32_t now) {
    if (s->state != SD_BOOT_RECOVERY || s->exhausted) return false;
    return start(s, SD_BOOT_LOADING, SD_BOOT_FONT, now);
}

bool sd_boot_guest_held(const sd_boot_session *s) {
    return s->exhausted || s->state != SD_BOOT_RUNNING;
}
