/* SPDX-License-Identifier: MIT */
#include "catalog_transport.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {
 uint32_t now,offset,bytes,error,reported;unsigned issued,acked,released,copied;
 bool owned,done,idle,deny,fail_issue,fail_copy;
 uint8_t buffer[256];
} backend;
static bool acquire(void *v) {backend *b=v;assert(!b->owned);if(b->deny)return false;b->owned=true;return true;}
static bool issue(void *v,uint16_t slot,uint32_t offset,uint32_t n) {
 backend *b=v;assert(b->owned && slot==0x345);b->issued++;b->offset=offset;b->bytes=n;
 return !b->fail_issue;
}
static sd_transfer_status status(void *v) {
 backend *b=v;assert(b->owned);
 return (sd_transfer_status){.state=b->idle?SD_TRANSFER_IDLE:b->done?SD_TRANSFER_COMPLETE:SD_TRANSFER_BUSY,.bytes=b->reported,.error=b->error};
}
static bool copy(void *v,void *out,uint32_t n) {
 backend *b=v;assert(b->owned && b->done && !b->acked);b->copied++;
 memcpy(out,b->buffer,n);return !b->fail_copy;
}
static void ack(void *v) {backend *b=v;assert(b->owned && b->done && !b->acked);b->acked++;}
static void release(void *v) {backend *b=v;assert(b->owned && (b->idle || b->fail_issue));b->owned=false;b->released++;}
static uint32_t now(void *v) {return ((backend *)v)->now;}
static const sd_catalog_transport_ops ops={acquire,issue,status,copy,ack,release,now};
int main(void) {
 sd_catalog_transport t;backend b;uint8_t out[256];
 for(unsigned n=1;n<=256;n++) {
  b=(backend){0};memset(out,0xee,sizeof(out));for(unsigned i=0;i<n;i++)b.buffer[i]=(uint8_t)(i+n);
  assert(sd_catalog_transport_init(&t,ops,&b,0x345,100));
  assert(sd_catalog_transport_poll(&t,17,out,n)==SD_CAT_PENDING && b.issued==1);
  memset(out,0xdd,sizeof(out));assert(sd_catalog_transport_poll(&t,17,out,n)==SD_CAT_PENDING && b.issued==1);
  b.done=true;b.reported=n;assert(sd_catalog_transport_poll(&t,17,out,n)==SD_CAT_PENDING && b.acked==1 && !b.released);
  memset(b.buffer,0xbb,n);assert(sd_catalog_transport_poll(&t,17,out,n)==SD_CAT_PENDING && b.acked==1 && !b.released);
  b.idle=true;assert(sd_catalog_transport_poll(&t,17,out,n)==SD_CAT_OK);
  for(unsigned i=0;i<n;i++)assert(out[i]==(uint8_t)(i+n));
  assert(b.released==1 && sd_catalog_transport_ready(&t));
 }
 for(unsigned fault=0;fault<3;fault++) {
  b=(backend){0};memset(out,0xee,sizeof(out));assert(sd_catalog_transport_init(&t,ops,&b,0x345,100));
  assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);
  b.done=true;b.reported=fault==0?63:64;b.error=fault==1?7:0;b.fail_copy=fault==2;
  assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);
  b.idle=true;assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_IO && out[0]==0xee && b.released==1);
 }
 for(unsigned action=0;action<2;action++) {
  b=(backend){.now=UINT32_MAX-50};assert(sd_catalog_transport_init(&t,ops,&b,0x345,100));
  assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);
  if(action==0) {b.now=48;assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);b.now=49;assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_IO);}
  else sd_catalog_transport_cancel(&t);
  assert(!sd_catalog_transport_ready(&t) && !b.released);
  assert(sd_catalog_transport_poll(&t,1,out,64)==SD_CAT_IO && b.issued==1);
  b.done=true;b.reported=64;sd_catalog_transport_service(&t);assert(b.acked==1 && !b.copied && !b.released);
  b.idle=true;sd_catalog_transport_service(&t);assert(b.released==1 && sd_catalog_transport_ready(&t));
 }
 /* Cancellation and deadline after successful copy still cannot publish or
  * reuse the buffer before the acknowledgement drain reaches idle. */
 for(unsigned action=0;action<2;action++) {
  b=(backend){0};assert(sd_catalog_transport_init(&t,ops,&b,0x345,10));
  memset(out,0xee,sizeof(out));assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);
  b.done=true;b.reported=64;assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING && b.copied==1);
  if(action==0)sd_catalog_transport_cancel(&t);else {b.now=10;sd_catalog_transport_service(&t);}
  assert(!sd_catalog_transport_ready(&t) && out[0]==0xee && !b.released);
  b.idle=true;sd_catalog_transport_service(&t);assert(sd_catalog_transport_ready(&t) && b.released==1 && out[0]==0xee);
 }
 b=(backend){.deny=true};assert(sd_catalog_transport_init(&t,ops,&b,0x345,10));
 assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING);b.now=10;
 assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_IO && !b.issued && sd_catalog_transport_ready(&t));
 b=(backend){.deny=true};assert(sd_catalog_transport_init(&t,ops,&b,0x345,10));
 assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_PENDING && !b.issued);
 sd_catalog_transport_cancel(&t);assert(sd_catalog_transport_ready(&t) && !b.released);
 b=(backend){.fail_issue=true};assert(sd_catalog_transport_init(&t,ops,&b,0x345,10));
 assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_IO && b.released==1);
 assert(!sd_catalog_transport_init(&t,ops,&b,0x345,0));assert(sd_catalog_transport_poll(&t,0,out,64)==SD_CAT_INVALID);
 assert(sd_catalog_transport_init(&t,ops,&b,0x345,10));assert(sd_catalog_transport_poll(&t,UINT32_MAX,out,1)==SD_CAT_INVALID);
 puts("PASS transport: 256 payload sizes, owned buffer/one command, delayed ack/drain, error/short/copy failure, timeout rollover, cancel/late completion, contention and bounds");
}
