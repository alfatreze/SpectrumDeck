/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_INPUT_H
#define SPECTRUMDECK_DIAGNOSTIC_INPUT_H
#include "diagnostic_application.h"
enum {SD_DIAG_INPUT_LOAD=1,SD_DIAG_INPUT_CANCEL=2,SD_DIAG_INPUT_MOVE=4};
typedef struct {uint8_t type,selected;uint16_t previous;bool armed;} sd_diagnostic_input;
void sd_diagnostic_input_init(sd_diagnostic_input *);
/* Complete coherent APF key word, type bits31:28. Only Pocket/Dock pads1..3.
 * Neutral Up/Down/A/B required after connect/type change. One action per press;
 * B wins over A, opposite directions cancel. Caller supplies actual file size.
 * No pad CDC, guest routing, key repeat, game launch or bus binding here. */
uint8_t sd_diagnostic_input_step(sd_diagnostic_input *,sd_diagnostic_application *,
                               uint32_t pad_key,uint32_t catalog_bytes);
#endif
