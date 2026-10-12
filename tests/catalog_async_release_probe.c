/* SPDX-License-Identifier: MIT */
#include "catalog_reader.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {
 uint8_t data[5000];unsigned calls,done,stalls,fail,change;
 uint32_t offset,n;bool pending;sd_catalog *mutate;
} backend;
static bool read_sync(void *v,uint32_t offset,void *out,uint32_t n) {
 backend *b=v;assert(n<=256 && offset+n<=sizeof(b->data));memcpy(out,b->data+offset,n);return true;
}
static sd_catalog_result poll(void *v,uint32_t offset,void *out,uint32_t n) {
 backend *b=v;b->calls++;assert(n<=80 && offset+n<=sizeof(b->data));
 if(b->pending)assert(offset==b->offset && n==b->n);
 else {b->offset=offset;b->n=n;b->pending=true;}
 if(b->stalls++%3!=2)return SD_CAT_PENDING;
 b->pending=false;b->done++;
 if(b->fail==b->done)return SD_CAT_IO;
 if(b->change==b->done)b->data[20]^=1;
 if(b->mutate && b->done==1)b->mutate->string_offset++;
 memcpy(out,b->data+offset,n);return SD_CAT_OK;
}
static void put32(uint8_t *p,uint32_t x) {for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(x>>(8*i));}
static sd_catalog fixture(backend *b,const char *path) {
 *b=(backend){0};memcpy(b->data+144,path,strlen(path)+1);
 uint32_t info=(uint32_t)strlen(path)+1;memcpy(b->data+144+info,"release info",13);
 for(unsigned i=0;i<32;i++)b->data[64+i]=(uint8_t)i;
 put32(b->data+64+36,12345);b->data[64+40]=1;b->data[64+42]=2;put32(b->data+64+68,info);
 sd_catalog c={.read=read_sync,.context=b,.file_bytes=144+info+13,.releases=1,
 .release_offset=64,.release_stride=80,.string_offset=144,.string_bytes=info+13,.valid=true};
 memcpy(c.header,b->data,64);return c;
}
static sd_catalog_result run(sd_catalog_release_read *r,backend *b) {
 sd_catalog_result result;unsigned guard=0;
 do {
  unsigned calls=b->calls;assert(sd_catalog_release_step(r,0)==SD_CAT_PENDING && calls==b->calls);
  result=sd_catalog_release_step(r,2);assert(b->calls-calls<=2);assert(++guard<10000);
 } while(result==SD_CAT_PENDING);
 unsigned calls=b->calls;assert(sd_catalog_release_step(r,20)==result && b->calls==calls);return result;
}
int main(void) {
 backend b;sd_catalog c;sd_catalog_release out,golden;sd_catalog_release_read r;
 for(unsigned n=1;n<=255;n++) {
  char path[256];memset(path,'x',n);path[n]=0;c=fixture(&b,path);
  assert(sd_catalog_get_release(&c,0,&golden)==SD_CAT_OK);
  sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_OK);
  assert(!memcmp(&golden,&out,sizeof(out)));
 }
 c=fixture(&b,"folder/game.z80");sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_OK);
 unsigned reads=b.done;
 c=fixture(&b,"folder/🎮.z80");assert(sd_catalog_get_release(&c,0,&golden)==SD_CAT_OK);
 sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_OK && !memcmp(&out,&golden,sizeof(out)));
 c=fixture(&b,"x");memset(b.data+146,'i',4096);b.data[146+4096]=0;
 c.file_bytes=146+4097;c.string_bytes=4099;
 sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_OK);

 for(unsigned i=1;i<=reads;i++) {
  c=fixture(&b,"folder/game.z80");b.fail=i;sd_catalog_release_begin(&r,&c,poll,0,&out);
  assert(run(&r,&b)==SD_CAT_IO && !out.path[0] && !out.bytes);
  c=fixture(&b,"folder/game.z80");b.change=i;sd_catalog_release_begin(&r,&c,poll,0,&out);
  assert(run(&r,&b)==SD_CAT_CHANGED && !out.path[0] && !out.bytes);
 }
 for(unsigned i=0;i<reads;i++) {
  c=fixture(&b,"folder/game.z80");sd_catalog_release_begin(&r,&c,poll,0,&out);
  do {assert(sd_catalog_release_step(&r,1)==SD_CAT_PENDING);} while(b.done<i || !b.pending);
  sd_catalog_release_cancel(&r);unsigned calls=b.calls;
  assert(sd_catalog_release_step(&r,20)==SD_CAT_CANCELED && calls==b.calls && !out.path[0]);
 }
 const char *bad[]={"","/absolute","x/","x//y","../x","a/./b","a/../b","x\\y","x:y","x\x01y"};
 for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++) {
  c=fixture(&b,bad[i]);sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_INVALID && !out.path[0]);
 }
 c=fixture(&b,"x");b.mutate=&c;sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_CHANGED);
 c=fixture(&b,"x");sd_catalog_release_begin(&r,&c,poll,1,&out);assert(sd_catalog_release_step(&r,1)==SD_CAT_RANGE && !b.calls);
 c=fixture(&b,"x");b.data[64+44]=1;sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_INVALID);
 c=fixture(&b,"x");b.data[144]=0xc0;b.data[145]=0;sd_catalog_release_begin(&r,&c,poll,0,&out);assert(run(&r,&b)==SD_CAT_INVALID);
 printf("PASS async releases: 255 golden paths, delayed reads, per-read IO/change/cancel, unsafe paths, UTF8, range/remount, bounded calls\n");
}
