/* SPDX-License-Identifier: MIT */
#include "boot_session.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>

static sd_boot_ticket take(sd_boot_session *s, sd_boot_task task) {
    sd_boot_ticket t;
    assert(sd_boot_take_task(s, &t));
    assert(t.task == task);
    assert(!sd_boot_take_task(s, &t));
    return t;
}

int main(void) {
    sd_boot_session s;
    sd_boot_ticket t, old;
    assert(sd_boot_init(&s, 100));
    assert(sd_boot_guest_held(&s));
    assert(!sd_boot_take_task(&s, &t));
    assert(!sd_boot_launch(&s, true, 0));
    /* No catalog result or initial all-complete event gates supervisor exit. */
    assert(sd_boot_reset_exit(&s, 0));
    assert(!sd_boot_reset_exit(&s, 0));
    t = take(&s, SD_BOOT_FONT);
    old = t;
    old.task = SD_BOOT_GAME;
    assert(!sd_boot_complete(&s, old, true, true, 1));
    assert(sd_boot_guest_held(&s));
    assert(sd_boot_complete(&s, t, true, false, 1));
    assert(!sd_boot_complete(&s, t, true, false, 1));
    t = take(&s, SD_BOOT_PALETTE);
    assert(sd_boot_complete(&s, t, true, false, 2));
    t = take(&s, SD_BOOT_CATALOG);
    assert(sd_boot_complete(&s, t, false, false, 3));
    assert(s.state == SD_BOOT_RECOVERY && sd_boot_guest_held(&s));
    assert(!sd_boot_launch(&s, false, 4));
    assert(sd_boot_launch(&s, true, 4));
    old = take(&s, SD_BOOT_NATIVE);
    assert(sd_boot_complete(&s, old, true, false, 5));
    assert(sd_boot_guest_held(&s)); /* ROM/input qualification required. */
    assert(sd_boot_launch(&s, true, 6));
    t = take(&s, SD_BOOT_NATIVE);
    assert(!sd_boot_complete(&s, old, true, true, 7));
    assert(sd_boot_complete(&s, t, true, true, 8));
    assert(!sd_boot_guest_held(&s));
    sd_boot_reset_enter(&s);
    assert(sd_boot_guest_held(&s));
    assert(!sd_boot_complete(&s, t, true, true, 9));
    assert(sd_boot_reset_exit(&s, 10));
    old = take(&s, SD_BOOT_FONT);
    sd_boot_reset_enter(&s);
    assert(sd_boot_reset_exit(&s, 11));
    t = take(&s, SD_BOOT_FONT);
    assert(!sd_boot_complete(&s, old, true, false, 12));
    assert(sd_boot_complete(&s, t, true, false, 12));
    t = take(&s, SD_BOOT_PALETTE);
    assert(sd_boot_complete(&s, t, true, false, 13));
    t = take(&s, SD_BOOT_CATALOG);
    assert(sd_boot_complete(&s, t, true, false, 14));
    assert(s.state == SD_BOOT_LIBRARY && sd_boot_guest_held(&s));
    assert(sd_boot_launch(&s, false, 15));
    t = take(&s, SD_BOOT_GAME);
    assert(sd_boot_complete(&s, t, true, true, 16));
    assert(!sd_boot_guest_held(&s));
    /* Deadline equality fails closed, including uint32 clock rollover. */
    sd_boot_reset_enter(&s);
    assert(sd_boot_reset_exit(&s, UINT32_MAX - 49));
    t = take(&s, SD_BOOT_FONT);
    sd_boot_tick(&s, 49);
    assert(s.state == SD_BOOT_LOADING);
    assert(!sd_boot_complete(&s, t, true, false, 50));
    assert(s.state == SD_BOOT_RECOVERY && sd_boot_guest_held(&s));
    assert(sd_boot_retry(&s, 51));
    t = take(&s, SD_BOOT_FONT);
    assert(!sd_boot_complete(&s, old, true, false, 52));
    assert(sd_boot_complete(&s, t, true, false, 52));
    s.sequence = UINT32_MAX;
    t = take(&s, SD_BOOT_PALETTE);
    assert(!sd_boot_complete(&s, t, true, false, 53));
    assert(s.exhausted && sd_boot_guest_held(&s));
    assert(!sd_boot_launch(&s, true, 54));
    assert(sd_boot_init(&s, 100));
    s.epoch = UINT32_MAX;
    sd_boot_reset_enter(&s);
    assert(!sd_boot_reset_exit(&s, 0));
    assert(!sd_boot_init(&s, 0));
    assert(!sd_boot_init(&s, UINT32_MAX));
    puts("boot lifecycle checks passed");
    return 0;
}
