/* SPDX-License-Identifier: MIT */
#include <stdint.h>
/* Freestanding RV32I compiler helpers, modulo word width. No hardware MUL
 * assumption and no changes to production runtime/CPU configuration. */
uint32_t __mulsi3(uint32_t a,uint32_t b) {
 uint32_t result=0;while(b){if(b&1u)result+=a;a<<=1;b>>=1;}return result;
}
uint64_t __muldi3(uint64_t a,uint64_t b) {
 uint64_t result=0;while(b){if(b&1u)result+=a;a<<=1;b>>=1;}return result;
}
