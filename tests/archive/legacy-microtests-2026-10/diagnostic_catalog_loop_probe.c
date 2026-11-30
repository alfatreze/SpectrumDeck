/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "diagnostic_catalog_loop.h"
typedef struct {uint32_t flags,key,packet[3];uint8_t titles[190],visible[190];uint64_t coverage;unsigned calls,fail,publishes,writes,abi;} bank;
static bool rd(void *ctx,uint32_t at,uint32_t *out){bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at==SD_PRESENT_ABI)*out=b->abi;else if(at==SD_PRESENT_FLAGS)*out=b->flags;else if(at==SD_PRESENT_PAD)*out=b->key;else assert(0);return true;}
static bool wr(void *ctx,uint32_t at,uint32_t value){bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at>=32){unsigned word=(at-32)/4;assert(word<48);b->coverage|=1ull<<word;b->writes++;
  for(unsigned i=0;i<4;i++){unsigned n=word*4+i;if(n<190)b->titles[n]=(uint8_t)(value>>(i*8));else assert(!(value>>(i*8)));}}
 else if(at<12)b->packet[at/4]=value;
 else {assert(at==12 && value==1);if((b->packet[0]&255)==3 && ((b->packet[2]>>16)&255))assert(b->coverage==((1ull<<48)-1));
  memcpy(b->visible,b->titles,190);b->coverage=0;b->publishes++;}return true;}
typedef struct {unsigned stage,commands;bool owned,hold,acked;} backend;
static bool acquire(void *ctx){backend *b=ctx;assert(!b->owned);b->owned=true;return true;}
static bool issue(void *ctx,uint16_t slot,uint32_t off,uint32_t n){backend *b=ctx;assert(slot==0x345 && off==0 && n==64);b->commands++;b->stage=0;return true;}
static sd_transfer_status status(void *ctx){backend *b=ctx;return (sd_transfer_status){.state=b->hold?SD_TRANSFER_BUSY:b->acked?(++b->stage>=3?SD_TRANSFER_IDLE:SD_TRANSFER_BUSY):SD_TRANSFER_COMPLETE,.bytes=64};}
static bool copy(void *ctx,void *out,uint32_t n){(void)ctx;memset(out,0,n);return true;}
static void ack(void *ctx){backend *b=ctx;b->acked=true;b->stage=0;}
static void release(void *ctx){backend *b=ctx;assert(b->owned && b->acked);b->owned=false;b->acked=false;}
static uint32_t now(void *ctx){(void)ctx;return 0;}

static sd_diagnostic_loop_result step(sd_diagnostic_catalog_loop *loop,bank *b){b->calls=0;sd_diagnostic_loop_result r=sd_diagnostic_catalog_loop_step(loop,64,0,12,64);assert(b->calls<=6);return r;}
static void ready(sd_diagnostic_application *a,const char *title,unsigned count){
 a->state=SD_APP_READY;a->result=SD_CAT_OK;a->page.count=(uint8_t)count;
 for(unsigned i=0;i<count;i++)strcpy(a->page.rows[i].title,title);
}
int main(void){
 backend backend={0};sd_catalog_transport t;assert(sd_catalog_transport_init(&t,(sd_catalog_transport_ops){acquire,issue,status,copy,ack,release,now},&backend,0x345,1000));
 sd_diagnostic_application app;assert(sd_diagnostic_application_init(&app,&t));
 bank b={.flags=5,.key=0x10000000,.abi=1};sd_diagnostic_catalog_loop loop;
 assert(!sd_diagnostic_catalog_loop_init(&loop,&app,(sd_diagnostic_bus_ops){rd,wr},&b));b.abi=2;
 assert(sd_diagnostic_catalog_loop_init(&loop,&app,(sd_diagnostic_bus_ops){rd,wr},&b));
 assert(step(&loop,&b).presentation==SD_PRESENT_OK && b.publishes==1);
 ready(&app,"Caf\xc3\xa9",5);
 // Fail every title write, then retry exactly one word. Selection changes
 // during staging coalesce without restarting or publishing incomplete text.
 for(unsigned i=0;i<48;i++){
  b.fail=2;unsigned writes=b.writes;assert(step(&loop,&b).presentation==SD_PRESENT_IO && loop.next_word==i && b.writes==writes);
  b.fail=0;b.key=i==10?0x10000002:0x10000000;
  assert(step(&loop,&b).presentation==SD_PRESENT_PENDING && b.calls==2 && loop.next_word==i+1);
 }
 assert(b.publishes==1 && loop.input.selected==1);
 // Busy and every scalar transaction failure retain the full staging image.
 b.flags=4;assert(step(&loop,&b).presentation==SD_PRESENT_PENDING && b.calls==2);b.flags=5;
 for(unsigned i=2;i<=6;i++){b.fail=i;assert(step(&loop,&b).presentation==SD_PRESENT_IO && b.publishes==1 && loop.next_word==48);}
 b.fail=0;assert(step(&loop,&b).presentation==SD_PRESENT_OK && b.publishes==2 && (b.packet[2]>>24)==1);
 assert(b.visible[3]==0xe9 && b.visible[38+3]==0xe9);
 for(unsigned i=0;i<20;i++){assert(step(&loop,&b).presentation==SD_PRESENT_OK && b.calls==1 && b.publishes==2);}
 // Selection-only update still writes a complete fresh image.
 b.key=0x10000002;assert(step(&loop,&b).events==SD_DIAG_INPUT_MOVE);b.key=0x10000000;
 for(unsigned i=1;i<48;i++)assert(step(&loop,&b).presentation==SD_PRESENT_PENDING);
 assert(step(&loop,&b).presentation==SD_PRESENT_OK && (b.packet[2]>>24)==2);
 // Abandon a partially staged old page; replacement must rewrite all words.
 b.key=0x10000002;step(&loop,&b);b.key=0x10000000;for(unsigned i=0;i<8;i++)step(&loop,&b);
 b.key=0x10000020;assert(step(&loop,&b).events==SD_DIAG_INPUT_CANCEL && app.state==SD_APP_CANCELED && !loop.have_titles);
 b.key=0x10000000;ready(&app,"New",1);unsigned writes=b.writes;
 for(unsigned i=0;i<48;i++)assert(step(&loop,&b).presentation==SD_PRESENT_PENDING);
 assert(b.writes==writes+48);assert(step(&loop,&b).presentation==SD_PRESENT_OK && !memcmp(b.visible,"New",3) && b.visible[38]==' ' && (b.packet[2]>>24)==0);
 // Malformed title cannot publish READY. Draining is never gated by UI errors.
 sd_diagnostic_application_cancel(&app);step(&loop,&b);ready(&app,"\xc0",1);
 unsigned publishes=b.publishes;assert(step(&loop,&b).presentation==SD_PRESENT_INVALID && b.publishes==publishes);
 sd_diagnostic_application_mount(&app,64);step(&loop,&b);
 uint8_t output[64];backend.hold=true;assert(sd_catalog_transport_poll(&t,0,output,64)==SD_CAT_PENDING && backend.owned);
 sd_diagnostic_application_cancel(&app);b.flags=7;b.fail=1;
 for(unsigned i=0;i<10;i++)step(&loop,&b);assert(backend.owned);
 backend.hold=false;for(unsigned i=0;i<10;i++)step(&loop,&b);
 assert(!backend.owned && app.state==SD_APP_CANCELED);
 b.fail=0;b.flags=5;b.key=0x10000010;assert(!step(&loop,&b).events);
 b.key=0x10000000;step(&loop,&b);b.key=0x10000010;assert(step(&loop,&b).events==SD_DIAG_INPUT_LOAD);
 assert(sd_diagnostic_catalog_loop_step(NULL,0,0,0,0).presentation==SD_PRESENT_INVALID);
 puts("PASS catalog loop: one word/step, <=6 UI transactions, all48 word failures/retries, fresh selection coverage, latest selection, cancellation/replacement, scalar failures/busy, malformed title, neutral rearm and drain through UI faults");
}
