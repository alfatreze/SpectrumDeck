/* SPDX-License-Identifier: MIT */
#include <stddef.h>
void *memset(void *out,int value,size_t n) {unsigned char *p=out;for(size_t i=0;i<n;i++)p[i]=(unsigned char)value;return out;}
void *memcpy(void *out,const void *in,size_t n) {unsigned char *d=out;const unsigned char *s=in;for(size_t i=0;i<n;i++)d[i]=s[i];return out;}

#include <stdint.h>
void *memmove(void *out,const void *in,size_t n) {unsigned char *d=out;const unsigned char *s=in;
 if((uintptr_t)d<(uintptr_t)s)for(size_t i=0;i<n;i++)d[i]=s[i];
 else for(size_t i=n;i>0;i--)d[i-1]=s[i-1];return out;}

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
