/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_BOOT_SESSION_H
#define SPECTRUMDECK_BOOT_SESSION_H
#include <stdbool.h>
#include <stdint.h>

typedef enum { SD_BOOT_WAIT_EXIT, SD_BOOT_LOADING, SD_BOOT_LIBRARY,
    SD_BOOT_RECOVERY, SD_BOOT_PREPARING, SD_BOOT_RUNNING } sd_boot_state;
typedef enum { SD_BOOT_NONE, SD_BOOT_FONT, SD_BOOT_PALETTE,
    SD_BOOT_CATALOG, SD_BOOT_GAME, SD_BOOT_NATIVE } sd_boot_task;
typedef struct { uint32_t epoch, sequence; sd_boot_task task; } sd_boot_ticket;
typedef struct {
    uint32_t epoch, sequence, started_ms, timeout_ms;
    sd_boot_state state;
    sd_boot_task task;
    bool issued, exhausted;
} sd_boot_session;

/* Initialize once per drained transport lifetime. Timeout is caller supplied,
 * measured by a wrapping monotonic millisecond clock; range 1..INT32_MAX.
 * These are firmware decisions, not APF Ready-to-Run/status outputs. */
bool sd_boot_init(sd_boot_session *, uint32_t timeout_ms);
void sd_boot_reset_enter(sd_boot_session *);
bool sd_boot_reset_exit(sd_boot_session *, uint32_t now_ms);
bool sd_boot_take_task(sd_boot_session *, sd_boot_ticket *);
bool sd_boot_complete(sd_boot_session *, sd_boot_ticket, bool success,
                      bool guest_prerequisites_verified, uint32_t now_ms);
void sd_boot_tick(sd_boot_session *, uint32_t now_ms);
bool sd_boot_launch(sd_boot_session *, bool native, uint32_t now_ms);
bool sd_boot_retry(sd_boot_session *, uint32_t now_ms);
bool sd_boot_guest_held(const sd_boot_session *);
#endif
