/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_METADATA_H
#define SPECTRUMDECK_DIAGNOSTIC_METADATA_H
#include "diagnostic_transport.h"
#define SD_METADATA_FLAGS 0u
#define SD_METADATA_EPOCH 4u
#define SD_METADATA_SIZE_LO 8u
#define SD_METADATA_SIZE_HI 12u
#define SD_METADATA_ABI 16u
#define SD_METADATA_VERSION 1u
#define SD_METADATA_RESOLVED 1u
#define SD_METADATA_PRESENT 2u
#define SD_METADATA_DUPLICATE 4u
#define SD_METADATA_CONFIGURED 8u
typedef struct {uint32_t epoch,flags;uint64_t bytes;} sd_diagnostic_metadata_snapshot;
typedef struct {sd_diagnostic_bus_ops bus;void *context;} sd_diagnostic_metadata;
/* Exclusive relative bank, bounded reads. No default absolute address. */
bool sd_diagnostic_metadata_init(sd_diagnostic_metadata *,sd_diagnostic_bus_ops,void *);
/* Four reads; FLAGS atomically latches all fields. Failure leaves output intact. */
bool sd_diagnostic_metadata_read(sd_diagnostic_metadata *,sd_diagnostic_metadata_snapshot *);
#endif
