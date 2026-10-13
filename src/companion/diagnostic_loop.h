/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_LOOP_H
#define SPECTRUMDECK_DIAGNOSTIC_LOOP_H
#include "diagnostic_input.h"
#include "diagnostic_presentation.h"
typedef struct {
 uint32_t ticket,bytes;uint8_t state,error,rows,selected;
} sd_diagnostic_status;
typedef struct {
 sd_diagnostic_application *application;
 sd_diagnostic_presentation *presentation;
 sd_diagnostic_input input;
 sd_diagnostic_status submitted;
 bool have_submitted;
} sd_diagnostic_loop;
typedef struct {sd_presentation_result presentation;bool input_ok;uint8_t events;} sd_diagnostic_loop_result;
/* Application and presentation already initialized. Does not reset either. */
bool sd_diagnostic_loop_init(sd_diagnostic_loop *,sd_diagnostic_application *,sd_diagnostic_presentation *);
/* One pad read, one budgeted application step, and at most one <=5-transaction
 * publication attempt. Explicitly supplied diagnostic ticket/bytes are not
 * payload read permission. Most recent pending status wins; transient progress
 * may coalesce. Unchanged admitted status is not submitted again. Input read
 * failure rearms on neutral. Transport continues draining through UI failures.
 * Caller owns all state and schedules steps; callback count is not a deadline. */
sd_diagnostic_loop_result sd_diagnostic_loop_step(sd_diagnostic_loop *,uint32_t catalog_bytes,
 uint32_t read_budget,uint32_t diagnostic_ticket,uint32_t diagnostic_bytes);
#endif
