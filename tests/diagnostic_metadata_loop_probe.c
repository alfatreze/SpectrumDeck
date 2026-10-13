/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "diagnostic_application.h"
#include "diagnostic_metadata_catalog_loop.h"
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
static uint8_t *load(const char *p,uint32_t *n){FILE *f=fopen(p,"rb");assert(f);fseek(f,0,SEEK_END);*n=(uint32_t)ftell(f);rewind(f);uint8_t *d=malloc(*n);assert(d);assert(fread(d,1,*n,f)==*n);fclose(f);return d;}

typedef struct {sd_diagnostic_metadata_snapshot live,latched;unsigned reads,fail;bool mutate;uint32_t abi;} bank;
static bool read_bank(void *p,uint32_t address,uint32_t *out){
 bank *b=p;b->reads++;if(b->fail==b->reads)return false;
 if(address==SD_METADATA_ABI){*out=b->abi;return true;}
 if(address==SD_METADATA_FLAGS){b->latched=b->live;*out=b->latched.flags;if(b->mutate)b->live.epoch++;return true;}
 if(address==SD_METADATA_EPOCH)*out=b->latched.epoch;
 else if(address==SD_METADATA_SIZE_LO)*out=(uint32_t)b->latched.bytes;
 else if(address==SD_METADATA_SIZE_HI)*out=(uint32_t)(b->latched.bytes>>32);
 else return false;return true;
}
static void tick(sd_diagnostic_metadata_recovery *r,backend *b,bank *m){
 b->now++;m->reads=0;sd_diagnostic_metadata_recovery_step(r,1);assert(m->reads<=4);
 if(r->application->state!=SD_APP_READY)assert(!r->application->page.count);
}
static void ready(sd_diagnostic_metadata_recovery *r,backend *b,bank *m){
 unsigned guard=0;while(r->application->state!=SD_APP_READY){tick(r,b,m);assert(++guard<10000);}
 assert(!b->owned && r->application->catalog.valid);
}
typedef struct {uint32_t flags,key,packet[3];uint8_t titles[190],visible[190];uint64_t coverage;unsigned calls,fail,publishes,writes,abi;} ui_bank;
static bool ui_read(void *ctx,uint32_t at,uint32_t *out){ui_bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at==SD_PRESENT_ABI)*out=b->abi;else if(at==SD_PRESENT_FLAGS)*out=b->flags;else if(at==SD_PRESENT_PAD)*out=b->key;else assert(0);return true;}
static bool ui_write(void *ctx,uint32_t at,uint32_t value){ui_bank *b=ctx;if(++b->calls==b->fail)return false;
 if(at>=32){unsigned word=(at-32)/4;assert(word<48);b->coverage|=1ull<<word;b->writes++;
  for(unsigned i=0;i<4;i++){unsigned n=word*4+i;if(n<190)b->titles[n]=(uint8_t)(value>>(i*8));else assert(!(value>>(i*8)));}}
 else if(at<12)b->packet[at/4]=value;
 else {assert(at==12 && value==1);if((b->packet[0]&255)==3 && ((b->packet[2]>>16)&255))assert(b->coverage==((1ull<<48)-1));
  memcpy(b->visible,b->titles,190);b->coverage=0;b->publishes++;}return true;}

int main(int argc,char **argv){
 assert(argc==3);uint32_t n,empty_n;uint8_t *file=load(argv[1],&n),*empty=load(argv[2],&empty_n);
 bank m={.live={1,11,n},.abi=1};sd_diagnostic_bus_ops ops={.read=read_bank};
 sd_diagnostic_metadata metadata;assert(sd_diagnostic_metadata_init(&metadata,ops,&m));
 sd_diagnostic_metadata_snapshot snapshot={77,9,123},saved=snapshot;
 for(unsigned i=1;i<=4;i++){m.reads=0;m.fail=i;assert(!sd_diagnostic_metadata_read(&metadata,&snapshot));assert(!memcmp(&snapshot,&saved,sizeof saved));}
 m.fail=0;m.reads=0;m.mutate=true;assert(sd_diagnostic_metadata_read(&metadata,&snapshot));assert(snapshot.epoch==1 && m.live.epoch==2);m.mutate=false;
 m.live.flags=16;m.reads=0;assert(!sd_diagnostic_metadata_read(&metadata,&snapshot));m.live.flags=11;
 m.live.bytes=UINT64_C(1)<<48;m.reads=0;assert(!sd_diagnostic_metadata_read(&metadata,&snapshot));m.live.bytes=n;
 m.abi=2;assert(!sd_diagnostic_metadata_init(&metadata,ops,&m));m.abi=1;
 backend b={.file=file,.size=n};sd_catalog_transport t;
 assert(sd_catalog_transport_init(&t,(sd_catalog_transport_ops){acquire,issue,status,copy,ack,release,now},&b,0x345,10000));
 sd_diagnostic_application a;assert(sd_diagnostic_application_init(&a,&t));
 sd_diagnostic_metadata_recovery r;assert(sd_diagnostic_metadata_recovery_init(&r,&a,ops,&m));
 tick(&r,&b,&m);ready(&r,&b,&m);assert(a.page.count==1 && r.available);
 unsigned commands=b.commands;for(unsigned i=0;i<30;i++)tick(&r,&b,&m);assert(b.commands==commands);
 // Same size, new epoch causes real remount.
 m.live.epoch++;tick(&r,&b,&m);ready(&r,&b,&m);assert(b.commands>commands);
 // New epochs while occupied coalesce to newest file, with old payload owned.
 m.live.epoch++;b.hold=true;tick(&r,&b,&m);while(!b.owned)tick(&r,&b,&m);commands=b.commands;
 m.live.epoch++;m.live.bytes=empty_n;b.file=empty;b.size=empty_n;tick(&r,&b,&m);
 for(unsigned i=0;i<20;i++){tick(&r,&b,&m);assert(b.owned && b.commands==commands && !a.page.count);}
 b.hold=false;ready(&r,&b,&m);assert(!a.page.count && !a.catalog.games);
 // Missing, duplicate, unresolved, disabled, zero, >32bit and short metadata revoke.
 uint32_t flags[]={9,15,10,3,11,11,11};uint64_t sizes[]={n,n,n,n,0,UINT64_C(1)<<32,63};
 for(unsigned i=0;i<7;i++){m.live.epoch++;m.live.flags=flags[i];m.live.bytes=sizes[i];tick(&r,&b,&m);assert(!r.available && !a.catalog.valid && !a.page.count);}
 m.live.flags=11;m.live.bytes=n;m.live.epoch++;b.file=file;b.size=n;tick(&r,&b,&m);ready(&r,&b,&m);
 // Metadata read failure cannot gate late transfer drain. Retry same epoch.
 m.live.epoch++;b.hold=true;tick(&r,&b,&m);while(!b.owned)tick(&r,&b,&m);
 m.fail=1;tick(&r,&b,&m);assert(!r.available && !a.page.count);b.hold=false;
 for(unsigned i=0;i<60;i++)tick(&r,&b,&m);
 assert(!b.owned && "late drain blocked by metadata read failure");
 m.fail=0;tick(&r,&b,&m);ready(&r,&b,&m);assert(r.available && a.page.count==1);
 // Each individual failed snapshot read revokes; same epoch retry recovers.
 for(unsigned i=1;i<=4;i++){m.fail=i;tick(&r,&b,&m);assert(!r.available && !a.catalog.valid);m.fail=0;tick(&r,&b,&m);ready(&r,&b,&m);}
 // A user cancel remains terminal while metadata epoch is unchanged.
 sd_diagnostic_application_cancel(&a);for(unsigned i=0;i<20;i++)tick(&r,&b,&m);assert(a.state==SD_APP_CANCELED);

 // Metadata-aware title loop: unavailable input cannot request a load.
 ui_bank ui={.flags=5,.key=0x10000010,.abi=2};sd_diagnostic_catalog_loop loop;
 assert(sd_diagnostic_catalog_loop_init(&loop,&a,(sd_diagnostic_bus_ops){ui_read,ui_write},&ui));
 m.live.flags=9;m.live.epoch++;commands=b.commands;
 ui.key=0x10000000;m.reads=0;ui.calls=0;
 sd_diagnostic_metadata_catalog_loop_step(&loop,&r,0,0,0,0);ui.key=0x10000010;
 for(unsigned i=0;i<10;i++){
  m.reads=0;ui.calls=0;bool ok=false;
  sd_diagnostic_loop_result result=sd_diagnostic_metadata_catalog_loop_step(&loop,&r,0,0,0,&ok);
  assert(ok && !(result.events&SD_DIAG_INPUT_LOAD) && !loop.input.armed && b.commands==commands);
  assert(m.reads<=4 && ui.calls<=6);
 }
 // A still held after valid metadata recovery cannot issue a second remount.
 m.live.flags=11;m.live.epoch++;
 for(unsigned i=0;i<10000;i++){
  m.reads=0;ui.calls=0;bool ok=false;
  sd_diagnostic_loop_result result=sd_diagnostic_metadata_catalog_loop_step(&loop,&r,1,0,0,&ok);
  assert(ok && !(result.events&SD_DIAG_INPUT_LOAD));assert(m.reads<=4 && ui.calls<=6);
  if(a.state==SD_APP_READY && loop.have_submitted && loop.submitted.state==SD_APP_READY)break;
  assert(i<9999);
 }
 assert(a.state==SD_APP_READY && ui.visible[3]==0xe9);
 ui.key=0x10000000;sd_diagnostic_metadata_catalog_loop_step(&loop,&r,0,0,0,0);
 ui.key=0x10000010;
 assert(sd_diagnostic_metadata_catalog_loop_step(&loop,&r,0,0,0,0).events==SD_DIAG_INPUT_LOAD);
 // One application service per wrapper step while both metadata/UI fail.
 b.hold=true;while(!b.owned)sd_diagnostic_metadata_catalog_loop_step(&loop,&r,1,0,0,0);
 m.fail=1;ui.fail=1;m.reads=0;ui.calls=0;
 sd_diagnostic_metadata_catalog_loop_step(&loop,&r,0,0,0,0);
 unsigned status_before=b.statuses;m.reads=0;ui.calls=0;
 sd_diagnostic_metadata_catalog_loop_step(&loop,&r,0,0,0,0);
 assert(b.statuses==status_before+1 && b.owned && !loop.have_titles && !a.page.count);
 b.hold=false;
 for(unsigned i=0;i<60;i++){m.reads=0;ui.calls=0;sd_diagnostic_metadata_catalog_loop_step(&loop,&r,0,0,0,0);}
 assert(!b.owned && a.state==SD_APP_CANCELED);
 m.fail=0;ui.fail=0;

 free(file);free(empty);puts("PASS metadata-aware catalog loop: unavailable/held-A/rearm, coherent title admission, exactly one service, simultaneous UI/metadata failure drain; recovery: coherent bounded callbacks/failure guards, real CRC mount, same-size epoch/remount, latest-after-drain, invalid extent revocation, failed-read late drain/same-epoch recovery, user cancel");
}
