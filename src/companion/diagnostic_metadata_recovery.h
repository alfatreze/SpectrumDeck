/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_METADATA_RECOVERY_H
#define SPECTRUMDECK_DIAGNOSTIC_METADATA_RECOVERY_H
#include "diagnostic_metadata.h"
#include "diagnostic_application.h"
typedef struct {
 sd_diagnostic_application *application;sd_diagnostic_metadata metadata;
 uint32_t epoch,file_bytes;bool have_epoch,available,read_failed;
} sd_diagnostic_metadata_recovery;
bool sd_diagnostic_metadata_recovery_init(sd_diagnostic_metadata_recovery *,sd_diagnostic_application *,sd_diagnostic_bus_ops,void *);
/* Four metadata reads, then one existing budgeted app service/step even on I/O
 * failure. Each new usable epoch schedules remount after drain. Invalid/missing/
 * duplicate/zero/>32-bit metadata revokes publication, never resets transport.
 * Repeated I/O failure cancels once; recovery retries even the same epoch.
 * Call instead of a second application step; UI integration must respect
 * available/file_bytes and explicitly rearm controls on unavailable metadata. */
/* Observe/schedule only; caller must service application once in the same loop. */
bool sd_diagnostic_metadata_recovery_observe(sd_diagnostic_metadata_recovery *);
bool sd_diagnostic_metadata_recovery_step(sd_diagnostic_metadata_recovery *,uint32_t read_budget);
#endif
