/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_APPLICATION_H
#define SPECTRUMDECK_DIAGNOSTIC_APPLICATION_H
#include "catalog_transport.h"
typedef enum {SD_APP_IDLE,SD_APP_MOUNTING,SD_APP_PAGING,SD_APP_READY,
 SD_APP_DRAINING,SD_APP_ERROR,SD_APP_CANCELED} sd_diagnostic_app_state;
typedef struct {
 sd_catalog_transport *transport;
 sd_catalog catalog;sd_catalog_mount mount;
 sd_catalog_page page;sd_catalog_page_read page_read;
 sd_diagnostic_app_state state,after_drain;
 sd_catalog_result result;
 uint32_t requested_bytes;
 bool restart_pending;
} sd_diagnostic_application;
/* Transport is already initialized on a drained hardware lifetime. This does
 * not reset/reinitialize it. Caller owns stable published file lifetime. */
bool sd_diagnostic_application_init(sd_diagnostic_application *,sd_catalog_transport *);
/* Latest remount supersedes previous request; never reuse occupied transport. */
void sd_diagnostic_application_mount(sd_diagnostic_application *,uint32_t file_bytes);
void sd_diagnostic_application_cancel(sd_diagnostic_application *);
/* Parser callback attempts <= read_budget; one additional bounded transport
 * service runs even while draining. Service may perform a <=256-byte private
 * copy; actual callback latency/frame deadline remains an integration gate. */
void sd_diagnostic_application_step(sd_diagnostic_application *,uint32_t read_budget);
#endif
