/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_TRANSPORT_H
#define SPECTRUMDECK_DIAGNOSTIC_TRANSPORT_H
#include "catalog_transport.h"
#include "diagnostic_transport_registers.h"
/* Serialized, bounded transactions against the explicitly selected diagnostic
 * bank. False write MUST mean no side effect occurred. Reads complete or fail;
 * copy-byte reads include the hardware wait-state handshake. No base assumed. */
typedef struct {
 bool (*read)(void *,uint32_t relative,uint32_t *);
 bool (*write)(void *,uint32_t relative,uint32_t);
} sd_diagnostic_bus_ops;
typedef struct {
 sd_diagnostic_bus_ops bus;void *context;
 uint32_t ticket,bytes,last_ms;
 bool reserved,issued,ack_pending,clock_failed,idle_observed;
} sd_diagnostic_transport;
/* Initialize only on a known drained lifetime; never reinitialize to cancel. */
bool sd_diagnostic_transport_init(sd_diagnostic_transport *,sd_diagnostic_bus_ops,void *);
sd_catalog_transport_ops sd_diagnostic_transport_callbacks(void);
#endif
