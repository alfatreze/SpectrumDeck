/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_CATALOG_LOOP_H
#define SPECTRUMDECK_DIAGNOSTIC_CATALOG_LOOP_H
#include "diagnostic_loop.h"
#include "diagnostic_titles.h"
#include "diagnostic_catalog_registers.h"
typedef struct {
 sd_diagnostic_application *application;
 sd_diagnostic_presentation presentation;
 sd_diagnostic_input input;
 sd_diagnostic_titles titles;
 sd_diagnostic_title_cursor conversion;
 sd_diagnostic_status submitted;
 uint8_t next_word;
 bool have_titles,have_submitted,converting;
} sd_diagnostic_catalog_loop;
/* Validates ABI2/configuration in <=2 reads; never resets transport or bank.
 * Caller exclusively owns this bank and application. Published page is immutable
 * for its READY lifetime; all mutations must pass through application state. */
bool sd_diagnostic_catalog_loop_init(sd_diagnostic_catalog_loop *,sd_diagnostic_application *,sd_diagnostic_bus_ops,void *);
/* One input read, one application step, then at most one title-word write OR
 * one <=5-transaction scalar publication attempt. <=6 UI transactions; parser/
 * transport work is separate. Conversion reads <=32 source bytes per call;
 * up to190 cells are cleared at conversion begin/failure. Partial conversion
 * never stages title words or publishes READY.
 * Every new READY lifetime rewrites all48 words before admission. Selection and
 * diagnostics coalesce to latest status; cancellation abandons staged titles.
 * OK means admitted/unchanged, PENDING includes staging; no visibility guarantee.
 * False bus write means no side effect. No hidden reset/fault clear or spins. */
sd_diagnostic_loop_result sd_diagnostic_catalog_loop_step(sd_diagnostic_catalog_loop *,uint32_t,uint32_t,uint32_t,uint32_t);
#endif
