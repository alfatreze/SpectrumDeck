/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "diagnostic_transport.h"
typedef struct {uint32_t flags,slot,offset,high,length,ticket,access,at,info,ms,abi;unsigned submits,acks;int fail_copy,fail_ack,fail_write;bool fail_read;uint8_t payload[256];} bank;
static bool rd(void *ctx,uint32_t reg,uint32_t *v) {
 bank *b=ctx;if(b->fail_read)return false;
 switch(reg) {
 case SD_DIAG_STATUS:*v=b->flags;break;
 case SD_DIAG_ABI_VERSION:*v=b->abi;break;
 case SD_DIAG_RESULT_TICKET:*v=b->ticket;break;
 case SD_DIAG_RESULT_INFO:*v=b->info;break;
 case SD_DIAG_MILLISECONDS:*v=b->ms;break;
 case SD_DIAG_COPY_BYTE:
  *v=(b->access!=b->ticket || b->at>=b->length || (int)b->at==b->fail_copy)?SD_DIAG_COPY_ERROR:b->payload[b->at];break;
 default:return false;
 }return true;
}
static bool wr(void *ctx,uint32_t reg,uint32_t v) {
 bank *b=ctx;if((int)reg==b->fail_write){b->fail_write=-1;return false;}
 switch(reg) {
 case SD_DIAG_SLOT:b->slot=v;break;
 case SD_DIAG_OFFSET_LOW:b->offset=v;break;
 case SD_DIAG_OFFSET_HIGH:b->high=v;break;
 case SD_DIAG_LENGTH:b->length=v;break;
 case SD_DIAG_ACCESS_TICKET:b->access=v;break;
 case SD_DIAG_COPY_OFFSET:b->at=v;break;
 case SD_DIAG_CONTROL:
  if(v==SD_DIAG_CLEAR_FAULT)b->flags&=~SD_DIAG_BUS_FAULT;
  else if(v==SD_DIAG_SUBMIT){b->submits++;b->flags=SD_DIAG_IN_FLIGHT|SD_DIAG_CLOCK_CONFIGURED;}
  else if(v==SD_DIAG_ACK){if(b->fail_ack){b->fail_ack--;return false;}assert(b->access==b->ticket);b->acks++;b->flags=SD_DIAG_IN_FLIGHT|SD_DIAG_CLOCK_CONFIGURED;}
  else return false;
  break;
 default:return false;
 }return true;
}
static void init(bank *b,sd_diagnostic_transport *d,sd_catalog_transport *t) {
 *b=(bank){.flags=SD_DIAG_IDLE|SD_DIAG_READY|SD_DIAG_CLOCK_CONFIGURED,.abi=1,.ticket=77,.fail_copy=-1,.fail_write=-1};
 for(unsigned i=0;i<256;i++)b->payload[i]=(uint8_t)(i*53+17);
 assert(sd_diagnostic_transport_init(d,(sd_diagnostic_bus_ops){rd,wr},b));
 assert(sd_catalog_transport_init(t,sd_diagnostic_transport_callbacks(),d,0x345,100));
}
static void completed(bank *b,unsigned bytes,unsigned error) {b->info=bytes|(error<<16);b->flags=SD_DIAG_COMPLETE|SD_DIAG_IN_FLIGHT|SD_DIAG_CLOCK_CONFIGURED;}
static void idle(bank *b) {b->flags=SD_DIAG_IDLE|SD_DIAG_READY|SD_DIAG_CLOCK_CONFIGURED;}
int main(void) {
 bank b;sd_diagnostic_transport d;sd_catalog_transport t;uint8_t out[256];
 for(unsigned n=1;n<=256;n++) {
  init(&b,&d,&t);memset(out,0xa5,sizeof out);
  assert(sd_catalog_transport_poll(&t,1234,out,n)==SD_CAT_PENDING);
  assert(b.slot==0x345 && b.offset==1234 && b.high==0 && b.length==n && b.submits==1 && d.reserved);
  completed(&b,n,0);assert(sd_catalog_transport_poll(&t,1234,out,n)==SD_CAT_PENDING);assert(b.acks==1 && out[0]==0xa5);
  assert(!sd_catalog_transport_ready(&t));idle(&b);
  assert(sd_catalog_transport_poll(&t,1234,out,n)==SD_CAT_OK && !d.reserved && !memcmp(out,b.payload,n));
 }
 for(unsigned mode=0;mode<4;mode++) {
  init(&b,&d,&t);memset(out,0xa5,sizeof out);assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);
  if(mode==0)b.fail_copy=31;
  if(mode==3)b.fail_ack=1;
  completed(&b,mode==1?60:64,mode==2?3:0);
  assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);
  if(mode==3){assert(!b.acks);sd_catalog_transport_service(&t);assert(b.acks==1);}
  assert(out[0]==0xa5 && d.reserved);idle(&b);
  assert(sd_catalog_transport_poll(&t,0,out,64)==(mode==3?SD_CAT_OK:SD_CAT_IO));
 }
 init(&b,&d,&t);assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);sd_catalog_transport_cancel(&t);
 completed(&b,64,0);sd_catalog_transport_service(&t);assert(d.reserved && b.acks==1);idle(&b);sd_catalog_transport_service(&t);assert(!d.reserved && sd_catalog_transport_ready(&t));
 init(&b,&d,&t);memset(out,0xa5,sizeof out);assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);
 completed(&b,64,0);assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);sd_catalog_transport_cancel(&t);
 assert(d.reserved && out[0]==0xa5);idle(&b);sd_catalog_transport_service(&t);assert(!d.reserved && out[0]==0xa5);
 for(unsigned i=0;i<2;i++){init(&b,&d,&t);b.fail_write=i?SD_DIAG_CONTROL:SD_DIAG_LENGTH;
  assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_IO && !d.reserved && !b.submits);}
 init(&b,&d,&t);b.ms=0xfffffff0;assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);b.ms=0x60;sd_catalog_transport_service(&t);assert(t.abandoned && d.reserved);completed(&b,64,0);sd_catalog_transport_service(&t);idle(&b);sd_catalog_transport_service(&t);assert(sd_catalog_transport_ready(&t));
 init(&b,&d,&t);b.flags|=SD_DIAG_BUS_FAULT;assert(sd_catalog_transport_poll(&t,0,out,1)==SD_CAT_PENDING && !(b.flags&SD_DIAG_BUS_FAULT));
 b.fail_read=true;sd_catalog_transport_service(&t);assert(d.reserved && t.abandoned);b.fail_read=false;completed(&b,1,0);sd_catalog_transport_service(&t);idle(&b);sd_catalog_transport_service(&t);assert(!d.reserved);
 init(&b,&d,&t);b.abi=2;assert(!sd_diagnostic_transport_init(&d,(sd_diagnostic_bus_ops){rd,wr},&b));
 puts("PASS diagnostic C callbacks:256 lengths/exact descriptor/private copy/error-short-copy/ack retry/cancel before-after-copy/no-side-effect issue failure/deadline rollover/bus failure ownership/ABI");
}
