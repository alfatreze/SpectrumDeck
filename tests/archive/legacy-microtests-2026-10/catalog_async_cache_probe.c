/* SPDX-License-Identifier: MIT */
#include "catalog_reader.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {
 uint8_t data[5000];unsigned calls,done,stalls,fail,change;
 uint32_t offset,n;bool pending;sd_catalog *mutate;sd_catalog_page_cache *clear;
} backend;
static bool read_sync(void *v,uint32_t offset,void *out,uint32_t n) {
 backend *b=v;assert(n<=256 && offset+n<=sizeof(b->data));memcpy(out,b->data+offset,n);return true;
}
static sd_catalog_result poll(void *v,uint32_t offset,void *out,uint32_t n) {
 backend *b=v;b->calls++;assert(n<=64 && offset+n<=sizeof(b->data));
 if(b->pending)assert(offset==b->offset && n==b->n);
 else {b->offset=offset;b->n=n;b->pending=true;}
 if(b->stalls++%3!=2)return SD_CAT_PENDING;
 b->pending=false;b->done++;
 if(b->fail==b->done)return SD_CAT_IO;
 if(b->change==b->done)b->data[20]^=1;
 if(b->mutate && b->done==1)b->mutate->game_stride++;
 if(b->clear)sd_catalog_cache_clear(b->clear);
 memcpy(out,b->data+offset,n);return SD_CAT_OK;
}
static void put32(uint8_t *p,uint32_t x) {for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(x>>(8*i));}
static sd_catalog fixture(backend *b,unsigned games,unsigned stride) {
 *b=(backend){0};unsigned strings=64+games*stride,at=1;
 for(unsigned i=0;i<games;i++) {
  uint8_t *g=b->data+64+i*stride;g[0]=(uint8_t)i;
  put32(g+16,at);memset(b->data+strings+at,'a'+i,63);
  memcpy(b->data+strings+at+63,"\xf0\x9f\x8e\xae",4);at+=68;
  put32(g+24,at);memcpy(b->data+strings+at,"details",8);at+=8;put32(g+52,7);
  put32(g+28,i);g[32]=1;put32(g+48,1u<<i);
 }
 sd_catalog c={.read=read_sync,.context=b,.file_bytes=strings+at,.games=games,.releases=games,
 .game_offset=64,.game_stride=(uint16_t)stride,.string_offset=strings,.string_bytes=at,.valid=true};
 memcpy(c.header,b->data,64);return c;
}
static sd_catalog_result run(sd_catalog_cached_page_read *r,backend *b) {
 sd_catalog_result result;unsigned guard=0;
 do {
  unsigned calls=b->calls;assert(sd_catalog_cached_page_step(r,0)==SD_CAT_PENDING && calls==b->calls);
  assert(r->page.out->count==0);result=sd_catalog_cached_page_step(r,2);
  assert(b->calls-calls<=2);assert(++guard<20000);
 } while(result==SD_CAT_PENDING);
 unsigned calls=b->calls;assert(sd_catalog_cached_page_step(r,20)==result && calls==b->calls);return result;
}
static void counters(backend *b) {b->calls=b->done=b->stalls=0;b->pending=false;b->fail=b->change=0;b->mutate=0;b->clear=0;}
int main(void) {
 backend b;sd_catalog c;sd_catalog_page out,golden;sd_catalog_page_cache cache={0};sd_catalog_cached_page_read r;
 c=fixture(&b,8,64);assert(sd_catalog_get_page(&c,0,&golden)==SD_CAT_OK);
 sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);assert(!r.hit && !cache.valid);
 assert(run(&r,&b)==SD_CAT_OK && cache.valid && !memcmp(&out,&golden,sizeof(out)));
 unsigned miss_reads=b.done;
 counters(&b);sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);assert(r.hit);
 assert(run(&r,&b)==SD_CAT_OK && b.done==1 && b.offset==0 && !memcmp(&out,&golden,sizeof(out)));
 sd_catalog_cached_page_cancel(&r);assert(cache.valid && r.result==SD_CAT_OK);
 /* Error/change and cancel at every pending miss transfer. */
 for(unsigned i=1;i<=miss_reads;i++) {
  c=fixture(&b,8,64);cache.valid=false;b.fail=i;sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);
  assert(run(&r,&b)==SD_CAT_IO && !cache.valid && !out.count);
  c=fixture(&b,8,64);cache.valid=false;b.change=i;sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);
  assert(run(&r,&b)==SD_CAT_CHANGED && !cache.valid && !out.count);
 }
 for(unsigned i=0;i<miss_reads;i++) {
  c=fixture(&b,8,64);cache.valid=false;sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);
  do {assert(sd_catalog_cached_page_step(&r,1)==SD_CAT_PENDING);} while(b.done<i || !b.pending);
  sd_catalog_cached_page_cancel(&r);unsigned calls=b.calls;
  assert(sd_catalog_cached_page_step(&r,20)==SD_CAT_CANCELED && calls==b.calls && !cache.valid && !out.count);
 }
 for(unsigned action=0;action<5;action++) {
  c=fixture(&b,8,64);cache.valid=false;sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);assert(run(&r,&b)==SD_CAT_OK);
  counters(&b);sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);assert(r.hit);
  assert(sd_catalog_cached_page_step(&r,1)==SD_CAT_PENDING);
  if(action==0)b.fail=1;
  if(action==1)b.change=1;
  if(action==2)b.mutate=&c;
  if(action==3)b.clear=&cache;
  if(action==4)sd_catalog_cached_page_cancel(&r);
  sd_catalog_result expected=action==0?SD_CAT_IO:action==4?SD_CAT_CANCELED:SD_CAT_CHANGED;
  sd_catalog_result result;
  if(action==4)result=sd_catalog_cached_page_step(&r,2);else result=run(&r,&b);
  assert(result==expected && !cache.valid && !out.count);
 }
 c=fixture(&b,8,80);cache.valid=false;sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);assert(run(&r,&b)==SD_CAT_OK);
 counters(&b);assert(sd_catalog_get_page(&c,6,&golden)==SD_CAT_OK);
 sd_catalog_cached_page_begin(&r,&c,poll,&cache,6,&out);assert(!r.hit && !cache.valid);
 assert(run(&r,&b)==SD_CAT_OK && out.count==2 && !memcmp(&out,&golden,sizeof(out)));
 counters(&b);cache.page.count=5;sd_catalog_cached_page_begin(&r,&c,poll,&cache,6,&out);assert(!r.hit);assert(run(&r,&b)==SD_CAT_OK);
 counters(&b);sd_catalog_cached_page_begin(&r,&c,poll,&cache,6,&cache.page);assert(sd_catalog_cached_page_step(&r,1)==SD_CAT_INVALID && !b.calls && !cache.valid);
 c=fixture(&b,0,64);cache.valid=false;sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);assert(run(&r,&b)==SD_CAT_OK && !out.count && cache.valid);
 counters(&b);sd_catalog_cached_page_begin(&r,&c,poll,&cache,0,&out);assert(r.hit && run(&r,&b)==SD_CAT_OK && b.done==1);
 puts("PASS async page cache: one deferred header on hit, bounded misses, per-read IO/change/cancel, pending invalidation/remount, row-count/alias/empty guards");
}
