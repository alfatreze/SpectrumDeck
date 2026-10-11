/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
void *memcpy(void *restrict, const void *restrict, size_t);
int main(void)
{
    unsigned char input[520], output[520];
    unsigned cases = 0;
    for (size_t start = 0; start < 8; ++start) {
        for (size_t destination = 0; destination < 8; ++destination) {
            for (size_t bytes = 0; bytes <= 512; ++bytes) {
                for (size_t i = 0; i < sizeof input; ++i) {
                    input[i] = (unsigned char)(i * 37u + bytes);
                    output[i] = 0xa5;
                }
                assert(memcpy(output + destination, input + start, bytes) == output + destination);
                for (size_t i = 0; i < sizeof output; ++i) {
                    unsigned char expected = (i >= destination && i - destination < bytes)
                        ? input[start + i - destination] : 0xa5;
                    assert(output[i] == expected);
                }
                for (size_t i = 0; i < sizeof input; ++i)
                    assert(input[i] == (unsigned char)(i * 37u + bytes));
                ++cases;
            }
        }
    }
    printf("PASS %u non-overlapping copies, return pointer, source preservation and guards\n", cases);
    return 0;
}
