/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "diagnostic_application.h"
#include "diagnostic_input.h"
typedef struct {
 const uint8_t *file,*active;uint32_t size,offset,n,now;
 unsigned commands,statuses,stage,drain;bool owned,ack,hold;int error;
} backend;
static bool acquire(void *p){backend *b=p;if(b->owned)return false;b->owned=true;return true;}
static bool issue(void *p,uint16_t slot,uint32_t off,uint32_t n){backend *b=p;assert(slot==0x345 && b->owned && !b->ack);assert(off<=b->size && n<=b->size-off);
 b->offset=off;b->n=n;b->active=b->file;b->stage=0;b->commands++;return true;}
static sd_transfer_status status(void *p){backend *b=p;b->statuses++;
 if(b->ack){if(++b->drain>=6)return (sd_transfer_status){.state=SD_TRANSFER_IDLE};return (sd_transfer_status){.state=SD_TRANSFER_BUSY};}
 return (sd_transfer_status){.state=b->hold || ++b->stage<3?SD_TRANSFER_BUSY:SD_TRANSFER_COMPLETE,.bytes=b->n,.error=(uint32_t)b->error};}
static bool copy(void *p,void *out,uint32_t n){backend *b=p;assert(b->owned && !b->ack && n==b->n);memcpy(out,b->active+b->offset,n);return true;}
static void ack(void *p){backend *b=p;assert(b->owned);b->ack=true;b->drain=0;}
static void release(void *p){backend *b=p;assert(b->owned && b->ack && b->drain>=6);b->owned=false;b->ack=false;}
static uint32_t now(void *p){return ((backend *)p)->now;}
static void step(sd_diagnostic_application *a,backend *b,unsigned budget){b->now++;sd_diagnostic_application_step(a,budget);}
static void finish(sd_diagnostic_application *a,backend *b,sd_diagnostic_app_state state){unsigned guard=0;
 while(a->state!=state){step(a,b,1);assert(++guard<10000);if(a->state!=SD_APP_READY)assert(a->page.count==0);}
 assert(!b->owned && sd_catalog_transport_ready(a->transport));}
static uint8_t *load(const char *p,uint32_t *n){FILE *f=fopen(p,"rb");assert(f);fseek(f,0,SEEK_END);*n=(uint32_t)ftell(f);rewind(f);uint8_t *d=malloc(*n);assert(d);assert(fread(d,1,*n,f)==*n);fclose(f);return d;}
int main(int argc,char **argv){assert(argc==3);uint32_t n,empty_n;uint8_t *file=load(argv[1],&n),*empty=load(argv[2],&empty_n);
 backend b={.file=file,.size=n};sd_catalog_transport t;assert(sd_catalog_transport_init(&t,(sd_catalog_transport_ops){acquire,issue,status,copy,ack,release,now},&b,0x345,10000));
 sd_diagnostic_application a;assert(sd_diagnostic_application_init(&a,&t));sd_diagnostic_application_mount(&a,n);finish(&a,&b,SD_APP_READY);
 assert(a.page.count==1 && !strcmp(a.page.rows[0].title,"Caf\xc3\xa9 00000"));unsigned calls=b.statuses;
 for(unsigned i=0;i<20;i++)step(&a,&b,1);assert(b.statuses==calls);
 // Occupied cancel/remount: old transfer keeps old bytes until late drain.
 sd_diagnostic_application_mount(&a,n);b.hold=true;while(!b.owned)step(&a,&b,1);
 unsigned commands=b.commands;assert(!sd_diagnostic_application_init(&a,&t));sd_diagnostic_application_cancel(&a);
 for(unsigned i=0;i<20;i++){step(&a,&b,0);assert(a.state==SD_APP_DRAINING && b.commands==commands && b.owned && !a.page.count);}
 sd_diagnostic_application_mount(&a,n);sd_diagnostic_application_mount(&a,empty_n);b.file=empty;b.size=empty_n;
 for(unsigned i=0;i<10;i++){step(&a,&b,1);assert(b.commands==commands && b.owned);}
 b.hold=false;finish(&a,&b,SD_APP_READY);assert(a.catalog.valid && !a.catalog.games && !a.page.count);
 // Bad header -> recovery screen -> valid retry. No transport reset.
 uint8_t *bad=malloc(n);assert(bad);memcpy(bad,file,n);bad[0]^=1;b.file=bad;b.size=n;
 sd_diagnostic_application_mount(&a,n);finish(&a,&b,SD_APP_ERROR);assert(a.result==SD_CAT_INVALID && !a.catalog.valid && !a.page.count);
 b.file=file;sd_diagnostic_application_mount(&a,n);finish(&a,&b,SD_APP_READY);assert(a.page.count==1);
 // Backend error and subsequent retry; no partially published page.
 b.error=3;sd_diagnostic_application_mount(&a,n);finish(&a,&b,SD_APP_ERROR);assert(a.result==SD_CAT_IO && !a.page.count);
 b.error=0;sd_diagnostic_application_mount(&a,n);finish(&a,&b,SD_APP_READY);assert(a.page.count==1);
 // Cancel during page acquisition as well as during mount acquisition.
 sd_diagnostic_application_mount(&a,n);unsigned guard=0;
 while(!(a.state==SD_APP_PAGING && b.owned)){step(&a,&b,1);assert(++guard<10000);}
 b.hold=true;commands=b.commands;sd_diagnostic_application_cancel(&a);
 for(unsigned i=0;i<20;i++){step(&a,&b,0);assert(a.state==SD_APP_DRAINING && b.owned && b.commands==commands && !a.page.count);}
 b.hold=false;finish(&a,&b,SD_APP_CANCELED);
 sd_diagnostic_application_mount(&a,n);finish(&a,&b,SD_APP_READY);assert(a.page.count==1);
 sd_diagnostic_application_cancel(&a);finish(&a,&b,SD_APP_CANCELED);assert(a.result==SD_CAT_CANCELED && !a.page.count);
 // Real application binding: no action on a held button at connect, one load
 // per edge, cancellation priority, keyboard/mouse exclusion and neutral rearm.
 sd_diagnostic_input input;sd_diagnostic_input_init(&input);
 assert(!sd_diagnostic_input_step(&input,&a,0x10000010,n));
 assert(!sd_diagnostic_input_step(&input,&a,0x10000010,n));
 assert(!sd_diagnostic_input_step(&input,&a,0x10000000,n));
 assert(sd_diagnostic_input_step(&input,&a,0x10000010,n)==SD_DIAG_INPUT_LOAD);
 finish(&a,&b,SD_APP_READY);commands=b.commands;
 for(unsigned j=0;j<100;j++)assert(!sd_diagnostic_input_step(&input,&a,0x10000010,n));
 assert(b.commands==commands && a.state==SD_APP_READY);
 assert(!sd_diagnostic_input_step(&input,&a,0x10000000,n));
 assert(sd_diagnostic_input_step(&input,&a,0x10000030,n)==SD_DIAG_INPUT_CANCEL);
 finish(&a,&b,SD_APP_CANCELED);
 for(unsigned type=0;type<16;type++)if(type<1 || type>3)
  for(unsigned buttons=0;buttons<64;buttons++)assert(!sd_diagnostic_input_step(&input,&a,(type<<28)|buttons,n));
 assert(a.state==SD_APP_CANCELED);
 assert(!sd_diagnostic_input_step(&input,&a,0x20000010,n));
 assert(!sd_diagnostic_input_step(&input,&a,0x20000000,n));
 assert(sd_diagnostic_input_step(&input,&a,0x20000010,n)==SD_DIAG_INPUT_LOAD);
 finish(&a,&b,SD_APP_READY);
 // Seeded five-row navigation policy fixture, separate from native acquisition.
 a.page.count=5;assert(!sd_diagnostic_input_step(&input,&a,0x20000000,n));
 for(unsigned j=0;j<6;j++){
  unsigned event=sd_diagnostic_input_step(&input,&a,0x20000002,n);
  assert(event==(j<4?SD_DIAG_INPUT_MOVE:0));
  assert(!sd_diagnostic_input_step(&input,&a,0x20000002,n));
  assert(!sd_diagnostic_input_step(&input,&a,0x20000000,n));
 }
 assert(input.selected==4 && !sd_diagnostic_input_step(&input,&a,0x20000003,n));
 assert(!sd_diagnostic_input_step(&input,&a,0x20000000,n));
 assert(sd_diagnostic_input_step(&input,&a,0x20000001,n)==SD_DIAG_INPUT_MOVE && input.selected==3);
 a.page.count=1;assert(!sd_diagnostic_input_step(&input,&a,0x20000000,n) && !input.selected);
 assert(!sd_diagnostic_input_step(NULL,&a,0,n));
 assert(!sd_diagnostic_input_step(&input,NULL,0,n));
 free(bad);free(file);free(empty);puts("PASS diagnostic application:unseeded page/empty/retry/header-error/IO/mount-page cancel/latest remount before late drain/publication/idle no-poll; input held/connect/type/priority/bounds/rearm binding");
}
