/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_METADATA_CATALOG_LOOP_H
#define SPECTRUMDECK_DIAGNOSTIC_METADATA_CATALOG_LOOP_H
#include "diagnostic_metadata_recovery.h"
#include "diagnostic_catalog_loop.h"
/* Four snapshot reads plus existing <=6UI transactions, one application step.
 * New/unavailable/recovered metadata forces actual neutral input rearm. No load
 * action uses an unavailable extent. Metadata/UI errors never gate drain.
 * Caller initialized both objects against the same application; no hidden init. */
sd_diagnostic_loop_result sd_diagnostic_metadata_catalog_loop_step(sd_diagnostic_catalog_loop *,sd_diagnostic_metadata_recovery *,uint32_t,uint32_t,uint32_t,bool *);
#endif
