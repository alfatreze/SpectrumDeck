/* SPDX-License-Identifier: MIT */
#include "catalog_transport.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {uint8_t data[128];uint32_t offset,n,time;unsigned calls,issued,stage;bool owned,ack;} backend;
static bool acquire(void *v) {backend *b=v;assert(!b->owned);b->owned=true;return true;}
static bool issue(void *v,uint16_t slot,uint32_t offset,uint32_t n) {
 backend *b=v;assert(slot==0x345 && b->owned && offset+n<=sizeof(b->data));
 b->offset=offset;b->n=n;b->issued++;b->stage=0;b->ack=false;return true;
}
static sd_transfer_status status(void *v) {
 backend *b=v;assert(b->owned);b->calls++;
 return (sd_transfer_status){.state=b->ack?SD_TRANSFER_IDLE:b->stage++<2?SD_TRANSFER_BUSY:SD_TRANSFER_COMPLETE,.bytes=b->n};
}
static bool copy(void *v,void *out,uint32_t n) {backend *b=v;assert(b->owned && !b->ack);memcpy(out,b->data+b->offset,n);return true;}
static void ack(void *v) {backend *b=v;assert(b->owned && !b->ack);b->ack=true;}
static void release(void *v) {backend *b=v;assert(b->owned && b->ack);b->owned=false;}
static uint32_t now(void *v) {return ((backend *)v)->time;}
int main(void) {
 backend b={0};memcpy(b.data+64,"game.z80",9);sd_catalog_transport t;
 sd_catalog_transport_ops ops={acquire,issue,status,copy,ack,release,now};assert(sd_catalog_transport_init(&t,ops,&b,0x345,1000));
 sd_catalog c={.context=&t,.file_bytes=73,.string_offset=64,.string_bytes=9,.valid=true};
 sd_catalog_string_read r;char out[256];sd_catalog_result result;
 sd_catalog_string_begin(&r,&c,sd_catalog_transport_poll,0,255,out,sizeof(out));
 unsigned guard=0;
 do {b.time++;result=sd_catalog_string_step(&r,1);assert(++guard<1000);} while(result==SD_CAT_PENDING);
 assert(result==SD_CAT_OK && !strcmp(out,"game.z80") && b.issued==3 && sd_catalog_transport_ready(&t));
 sd_catalog_string_begin(&r,&c,sd_catalog_transport_poll,0,255,out,sizeof(out));
 assert(sd_catalog_string_step(&r,1)==SD_CAT_PENDING);sd_catalog_string_cancel(&r);sd_catalog_transport_cancel(&t);
 unsigned issued=b.issued;assert(!sd_catalog_transport_ready(&t) && !out[0]);
 assert(sd_catalog_string_step(&r,1)==SD_CAT_CANCELED && b.issued==issued);
 do {b.time++;sd_catalog_transport_service(&t);assert(++guard<1000);} while(!sd_catalog_transport_ready(&t));
 assert(!b.owned && b.issued==issued);
 puts("PASS actual catalog string continuation over modeled owned transport: exact payload, 3 commands, cancellation then late drain");
}
