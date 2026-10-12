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
 backend *b=v;b->calls++;assert(n<=64 && offset+n<=sizeof(b->data));
 if(b->pending)assert(offset==b->offset && n==b->n);
 else {b->offset=offset;b->n=n;b->pending=true;}
 if(b->stalls++%3!=2)return SD_CAT_PENDING;
 b->pending=false;b->done++;
 if(b->fail==b->done)return SD_CAT_IO;
 if(b->change==b->done)b->data[20]^=1;
 if(b->mutate && b->done==1)b->mutate->game_stride++;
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
static sd_catalog_result run(sd_catalog_page_read *p,backend *b,unsigned budget) {
 sd_catalog_result result;unsigned guard=0;
 do {
  unsigned calls=b->calls;assert(sd_catalog_page_step(p,0)==SD_CAT_PENDING && calls==b->calls);
  assert(p->out->count==0);result=sd_catalog_page_step(p,budget);
  assert(b->calls-calls<=budget);assert(++guard<20000);
 } while(result==SD_CAT_PENDING);
 unsigned calls=b->calls;assert(sd_catalog_page_step(p,20)==result && b->calls==calls);return result;
}
int main(void) {
 backend b;sd_catalog c;sd_catalog_page out,golden;sd_catalog_page_read p;unsigned cases=0;
 for(unsigned stride=64;stride<=80;stride+=8)for(unsigned games=0;games<=8;games++)
  for(unsigned first=0;first<(games?games:1);first++)for(unsigned budget=1;budget<=4;budget++) {
   c=fixture(&b,games,stride);assert(sd_catalog_get_page(&c,first,&golden)==SD_CAT_OK);
   sd_catalog_page_begin(&p,&c,poll,first,&out);assert(run(&p,&b,budget)==SD_CAT_OK);
   assert(!memcmp(&golden,&out,sizeof(out)));cases++;
  }
 c=fixture(&b,8,64);sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,2)==SD_CAT_OK);
 unsigned reads=b.done;
 for(unsigned i=1;i<=reads;i++) {
  c=fixture(&b,8,64);b.fail=i;sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,2)==SD_CAT_IO && !out.count && !out.rows[0].title[0]);
  c=fixture(&b,8,64);b.change=i;sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,2)==SD_CAT_CHANGED && !out.count && !out.rows[0].title[0]);
 }
 for(unsigned i=0;i<reads;i++) {
  c=fixture(&b,8,64);sd_catalog_page_begin(&p,&c,poll,0,&out);
  do {assert(sd_catalog_page_step(&p,1)==SD_CAT_PENDING);} while(b.done<i || !b.pending);
  sd_catalog_page_cancel(&p);unsigned calls=b.calls;
  assert(sd_catalog_page_step(&p,20)==SD_CAT_CANCELED && calls==b.calls && !out.count && !out.rows[0].title[0]);
 }
 c=fixture(&b,8,64);b.mutate=&c;sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,1)==SD_CAT_CHANGED);
 c=fixture(&b,8,64);sd_catalog_page_begin(&p,&c,poll,8,&out);assert(sd_catalog_page_step(&p,1)==SD_CAT_RANGE && !b.calls);
 c=fixture(&b,8,64);put32(b.data+64+52,8);sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,1)==SD_CAT_INVALID && !out.count);
 c=fixture(&b,8,64);b.data[64+32]=0;sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,1)==SD_CAT_INVALID);
 c=fixture(&b,8,64);put32(b.data+64+16,0);sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,1)==SD_CAT_INVALID);
 c=fixture(&b,8,64);b.data[c.string_offset+1]=0xc0;sd_catalog_page_begin(&p,&c,poll,0,&out);assert(run(&p,&b,1)==SD_CAT_INVALID);
 c=fixture(&b,8,64);c.game_offset=UINT32_MAX;sd_catalog_page_begin(&p,&c,poll,0,&out);assert(sd_catalog_page_step(&p,1)==SD_CAT_INVALID && !b.calls);
 printf("PASS async pages: %u golden page/budget/stride cases, UTF8 transfer boundary, per-read IO/change/cancel, range/record/remount guards\n",cases);
}
