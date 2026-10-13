/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "diagnostic_loop.h"
typedef struct {uint32_t flags,key,packet[3];unsigned calls,fail,publishes;} bank;
static bool rd(void *ctx,uint32_t at,uint32_t *out){bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at==SD_PRESENT_ABI)*out=1;else if(at==SD_PRESENT_FLAGS)*out=b->flags;else if(at==SD_PRESENT_PAD)*out=b->key;else assert(0);return true;}
static bool wr(void *ctx,uint32_t at,uint32_t value){bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at<12)b->packet[at/4]=value;else {assert(at==12 && value==1);b->publishes++;}return true;}
typedef struct {unsigned stage,commands;bool owned,hold,acked;} backend;
static bool acquire(void *ctx){backend *b=ctx;assert(!b->owned);b->owned=true;return true;}
static bool issue(void *ctx,uint16_t slot,uint32_t off,uint32_t n){backend *b=ctx;assert(slot==0x345 && off==0 && n==64);b->commands++;b->stage=0;return true;}
static sd_transfer_status status(void *ctx){backend *b=ctx;return (sd_transfer_status){.state=b->hold?SD_TRANSFER_BUSY:b->acked?(++b->stage>=3?SD_TRANSFER_IDLE:SD_TRANSFER_BUSY):SD_TRANSFER_COMPLETE,.bytes=64};}
static bool copy(void *ctx,void *out,uint32_t n){(void)ctx;memset(out,0,n);return true;}
static void ack(void *ctx){backend *b=ctx;b->acked=true;b->stage=0;}
static void release(void *ctx){backend *b=ctx;assert(b->owned && b->acked);b->owned=false;b->acked=false;}
static uint32_t now(void *ctx){(void)ctx;return 0;}
static sd_diagnostic_loop_result step(sd_diagnostic_loop *loop,bank *b){b->calls=0;sd_diagnostic_loop_result r=sd_diagnostic_loop_step(loop,64,0,12,64);assert(b->calls<=6);return r;}
int main(void){
 backend backend={0};sd_catalog_transport t;assert(sd_catalog_transport_init(&t,(sd_catalog_transport_ops){acquire,issue,status,copy,ack,release,now},&backend,0x345,1000));
 sd_diagnostic_application app;assert(sd_diagnostic_application_init(&app,&t));
 bank b={.flags=5,.key=0x10000000};sd_diagnostic_presentation p;assert(sd_diagnostic_presentation_init(&p,(sd_diagnostic_bus_ops){rd,wr},&b));
 sd_diagnostic_loop loop;assert(sd_diagnostic_loop_init(&loop,&app,&p));
 assert(step(&loop,&b).presentation==SD_PRESENT_OK && b.publishes==1);
 for(unsigned i=0;i<50;i++){assert(step(&loop,&b).presentation==SD_PRESENT_OK && b.calls==1);assert(b.publishes==1);}
 // Latest pending state wins, immutable submitted snapshot stays unchanged.
 b.flags=4;app.state=SD_APP_ERROR;app.result=SD_CAT_IO;
 assert(step(&loop,&b).presentation==SD_PRESENT_PENDING && b.calls==2);
 app.state=SD_APP_CANCELED;app.result=SD_CAT_CANCELED;
 assert(step(&loop,&b).presentation==SD_PRESENT_PENDING && b.publishes==1);
 b.flags=5;assert(step(&loop,&b).presentation==SD_PRESENT_OK && b.packet[0]==0x606 && b.publishes==2);
 // Failed publication never becomes admitted; retry needs no transport reset.
 app.state=SD_APP_ERROR;
 for(unsigned failure=2;failure<=6;failure++){
  app.result=(sd_catalog_result)failure;b.fail=failure;
  assert(step(&loop,&b).presentation==SD_PRESENT_IO && b.publishes==2);
 }
 app.result=SD_CAT_IO;
 b.fail=0;assert(step(&loop,&b).presentation==SD_PRESENT_OK && b.publishes==3);
 // Input read failure forces neutral rearm; a held new A cannot mount.
 b.fail=1;assert(!step(&loop,&b).input_ok && !loop.input.armed);
 b.fail=0;b.key=0x10000010;assert(!step(&loop,&b).events && app.state==SD_APP_ERROR);
 b.key=0x10000000;assert(!step(&loop,&b).events && loop.input.armed);
 b.key=0x10000010;assert(step(&loop,&b).events==SD_DIAG_INPUT_LOAD && app.state==SD_APP_MOUNTING);
 // Start real coordinator ownership, then cancel while both UI interfaces fail.
 uint8_t output[64];backend.hold=true;assert(sd_catalog_transport_poll(&t,0,output,64)==SD_CAT_PENDING && backend.owned);
 b.key=0x10000000;step(&loop,&b);b.key=0x10000020;
 assert(step(&loop,&b).events==SD_DIAG_INPUT_CANCEL && app.state==SD_APP_DRAINING);
 b.flags=7;b.fail=1;
 for(unsigned i=0;i<10;i++){step(&loop,&b);assert(backend.owned && app.state==SD_APP_DRAINING);}
 backend.hold=false;
 for(unsigned i=0;i<10;i++)step(&loop,&b);
 assert(!backend.owned && app.state==SD_APP_CANCELED && sd_catalog_transport_ready(&t));
 b.fail=0;b.flags=5;b.key=0x10000000;assert(step(&loop,&b).input_ok);
 assert(!sd_diagnostic_loop_init(NULL,&app,&p));assert(sd_diagnostic_loop_step(NULL,0,0,0,0).presentation==SD_PRESENT_INVALID);
 puts("PASS diagnostic loop: <=6 UI transactions/step, no-spin busy/latest-state coalescing/unchanged no-publication/per-operation failure/neutral recovery/late drain through UI faults");
}
