/* SPDX-License-Identifier: MIT
 * Freestanding C99 memory & string helpers (no <string.h> dependency on RV32).
 */
#ifndef SPECTRUMDECK_SD_MEM_H
#define SPECTRUMDECK_SD_MEM_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

static inline void sd_memset(void *dst, uint8_t val, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    for (size_t i = 0u; i < n; i++) {
        d[i] = val;
    }
}

static inline void sd_memcpy(void *dst, const void *src, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    for (size_t i = 0u; i < n; i++) {
        d[i] = s[i];
    }
}

static inline int sd_memcmp(const void *a, const void *b, size_t n) {
    const uint8_t *pa = (const uint8_t *)a;
    const uint8_t *pb = (const uint8_t *)b;
    for (size_t i = 0u; i < n; i++) {
        if (pa[i] != pb[i]) {
            return (int)pa[i] - (int)pb[i];
        }
    }
    return 0;
}

static inline size_t sd_strlen(const char *s) {
    size_t n = 0u;
    if (!s) {
        return 0u;
    }
    while (s[n] != '\0') {
        n++;
    }
    return n;
}

#endif
