/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
uint32_t __mulsi3(uint32_t,uint32_t);uint64_t __muldi3(uint64_t,uint64_t);
int main(void) {
 uint64_t state=0x9e3779b97f4a7c15ull;
 uint64_t edge[]={0,1,0xffffffffull,0x100000000ull,0x8000000000000000ull,0xffffffffffffffffull};
 for(unsigned i=0;i<6;i++)for(unsigned j=0;j<6;j++)assert(__muldi3(edge[i],edge[j])==edge[i]*edge[j]);
 for(unsigned i=0;i<10000;i++) {
  state^=state<<13;state^=state>>7;state^=state<<17;uint64_t a=state;
  state^=state<<13;state^=state>>7;state^=state<<17;uint64_t b=state;
  assert(__muldi3(a,b)==a*b);assert(__mulsi3((uint32_t)a,(uint32_t)b)==(uint32_t)a*(uint32_t)b);
 }
 puts("PASS RV32I helper semantics:36 edge/10000 uint64 +10000 uint32 native multiplication goldens");
}
