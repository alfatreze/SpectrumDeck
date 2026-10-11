/* SPDX-License-Identifier: MIT */
#include <stddef.h>

/* Freestanding compiler runtime for non-overlapping aggregate copies.
 * Compile with -ffreestanding -fno-builtin to prevent recursive lowering.
 * This is memcpy, not memmove; callers must provide valid disjoint spans. */
void *memcpy(void *restrict destination, const void *restrict source, size_t bytes)
{
    unsigned char *out = destination;
    const unsigned char *in = source;
    void *result = destination;
    while (bytes--) *out++ = *in++;
    return result;
}
