/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include "diagnostic_presentation.h"
typedef struct {unsigned calls,fail,publishes;uint32_t abi,flags,pad,state,ticket,geometry;} bank;
static bool read_reg(void *ctx,uint32_t at,uint32_t *out){bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at==SD_PRESENT_ABI)*out=b->abi;else if(at==SD_PRESENT_FLAGS)*out=b->flags;else if(at==SD_PRESENT_PAD)*out=b->pad;else assert(0);return true;}
static bool write_reg(void *ctx,uint32_t at,uint32_t value){bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at==0)b->state=value;else if(at==4)b->ticket=value;else if(at==8)b->geometry=value;else if(at==12){assert(value==1);b->publishes++;}else assert(0);return true;}
int main(void){
 sd_diagnostic_presentation p;bank b={.abi=1,.flags=5,.pad=0x30000033};sd_diagnostic_bus_ops ops={read_reg,write_reg};
 assert(sd_diagnostic_presentation_init(&p,ops,&b));uint32_t pad=123;
 assert(sd_diagnostic_presentation_pad(&p,&pad) && pad==b.pad);
 b.calls=0;b.fail=1;pad=123;assert(!sd_diagnostic_presentation_pad(&p,&pad) && pad==123);
 for(unsigned failure=0;failure<=5;failure++){
  b.calls=0;b.fail=failure;b.publishes=0;
  assert(sd_diagnostic_presentation_publish(&p,3,7,0x12345678,256,5,4)==(failure?SD_PRESENT_IO:SD_PRESENT_OK));
  assert(b.publishes==!failure && b.calls<=5);
 }
 b.fail=0;b.calls=0;b.flags=4;assert(sd_diagnostic_presentation_publish(&p,0,0,0,0,0,0)==SD_PRESENT_PENDING && b.calls==1);
 b.flags=7;assert(sd_diagnostic_presentation_publish(&p,0,0,0,0,0,0)==SD_PRESENT_IO);
 b.flags=5;b.calls=0;
 assert(sd_diagnostic_presentation_publish(&p,7,0,0,0,0,0)==SD_PRESENT_INVALID);
 assert(sd_diagnostic_presentation_publish(&p,0,0,0,65536,0,0)==SD_PRESENT_INVALID);
 assert(sd_diagnostic_presentation_publish(&p,0,0,0,0,6,0)==SD_PRESENT_INVALID);
 assert(sd_diagnostic_presentation_publish(&p,0,0,0,0,0,1)==SD_PRESENT_INVALID);
 assert(sd_diagnostic_presentation_publish(&p,0,0,0,0,5,5)==SD_PRESENT_INVALID && !b.calls);
 for(unsigned failure=1;failure<=2;failure++){b.calls=0;b.fail=failure;assert(!sd_diagnostic_presentation_init(&p,ops,&b));}
 b.fail=0;b.abi=2;assert(!sd_diagnostic_presentation_init(&p,ops,&b));
 puts("PASS presentation C callbacks: exact packet/bounded busy/no-publication per-operation failure/invalid fields/coherent pad/ABI");
}
