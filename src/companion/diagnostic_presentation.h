/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_PRESENTATION_H
#define SPECTRUMDECK_DIAGNOSTIC_PRESENTATION_H
#include "diagnostic_transport.h"
#include "diagnostic_presentation_registers.h"
typedef struct {sd_diagnostic_bus_ops bus;void *context;} sd_diagnostic_presentation;
typedef enum {SD_PRESENT_OK,SD_PRESENT_PENDING,SD_PRESENT_IO,SD_PRESENT_INVALID} sd_presentation_result;
bool sd_diagnostic_presentation_init(sd_diagnostic_presentation *,sd_diagnostic_bus_ops,void *);
bool sd_diagnostic_presentation_pad(sd_diagnostic_presentation *,uint32_t *);
/* One bounded submission attempt, five bus transactions maximum. Caller
 * serializes this bank exclusively. False write means no side effect; OK is
 * submission, not visible-frame acknowledgement. No assumed address. */
sd_presentation_result sd_diagnostic_presentation_publish(sd_diagnostic_presentation *,
 uint8_t state,uint8_t error,uint32_t ticket,uint32_t bytes,uint8_t rows,uint8_t selected);
#endif
