/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_CATALOG_TRANSPORT_H
#define SPECTRUMDECK_CATALOG_TRANSPORT_H
#include "catalog_reader.h"
typedef enum { SD_TRANSFER_BUSY, SD_TRANSFER_COMPLETE, SD_TRANSFER_IDLE } sd_transfer_state;
typedef struct {sd_transfer_state state;uint32_t bytes,error;} sd_transfer_status;
/* Hardware adapter hooks: acquire exclusively reserves command+buffer; false
 * issue means no command started. Completion retains payload until ack.
 * idle after ack proves mailbox/host/buffer are drained; release only then.
 * Callbacks are bounded. copy reads owned payload, not a guest media buffer.
 * These hooks are NOT bound to the current IOCTL MMIO hardware. */
typedef struct {
 bool (*acquire)(void *);
 bool (*issue)(void *,uint16_t slot,uint32_t offset,uint32_t bytes);
 sd_transfer_status (*status)(void *);
 bool (*copy)(void *,void *,uint32_t);
 void (*ack)(void *);
 void (*release)(void *);
 uint32_t (*now_ms)(void *);
} sd_catalog_transport_ops;
typedef struct {
 sd_catalog_transport_ops ops;void *context;
 uint32_t offset,bytes,started_ms,timeout_ms;
 uint16_t slot;uint8_t phase;
 bool abandoned,owned;
 sd_catalog_result result;
 uint8_t payload[256];
} sd_catalog_transport;
/* Initialize once per proven drained hardware lifetime; never reinitialize
 * an occupied transport to cancel/reset it. Cancel then service until ready. */
bool sd_catalog_transport_init(sd_catalog_transport *,sd_catalog_transport_ops,void *,uint16_t,uint32_t);
bool sd_catalog_transport_ready(const sd_catalog_transport *);
/* Call service even after parser cancel/error: late completion must drain. */
void sd_catalog_transport_service(sd_catalog_transport *);
void sd_catalog_transport_cancel(sd_catalog_transport *);
sd_catalog_result sd_catalog_transport_poll(void *,uint32_t,void *,uint32_t);
#endif
