/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_DIAGNOSTIC_CATALOG_REGISTERS_H
#define SPECTRUMDECK_DIAGNOSTIC_CATALOG_REGISTERS_H
#include "diagnostic_presentation_registers.h"
/* Distinct relative ABI2 bank. Scalar offsets retain ABI1 meanings; titles
 * occupy48 aligned words, with only two low bytes in the last word. All48
 * must be freshly staged before each nonempty READY publication. */
enum {SD_CATALOG_PRESENT_VERSION=2,SD_CATALOG_TITLE_WORD_BASE=0x20,
 SD_CATALOG_TITLE_WORDS=48,SD_CATALOG_TITLE_BYTES=190};
#endif
