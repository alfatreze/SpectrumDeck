/* SPDX-License-Identifier: MIT */
#include "catalog_reader.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    uint8_t data[5000];
    unsigned calls, completed, stalls, fail_at, change_at;
    uint32_t offset, bytes;
    bool pending;
    sd_catalog *remount;
} backend;
static sd_catalog_result poll(void *context,uint32_t offset,void *out,uint32_t n) {
    backend *b=context;b->calls++;
    assert(n<=64 && offset+n<=sizeof(b->data));
    if(b->pending)assert(b->offset==offset && b->bytes==n);
    else {b->offset=offset;b->bytes=n;b->pending=true;}
    if(b->stalls++%3!=2)return SD_CAT_PENDING;
    b->pending=false;b->completed++;
    if(b->fail_at && b->completed==b->fail_at)return SD_CAT_IO;
    if(b->change_at && b->completed==b->change_at)b->data[20]^=1;
    if(b->remount && b->completed==1)b->remount->header[20]^=1;
    memcpy(out,b->data+offset,n);return SD_CAT_OK;
}
static sd_catalog catalog(backend *b,uint32_t bytes) {
    sd_catalog c={.context=b,.file_bytes=64+bytes,.string_offset=64,.string_bytes=bytes,.valid=true};
    memcpy(c.header,b->data,64);return c;
}
static sd_catalog_result run(sd_catalog_string_read *s,backend *b) {
    sd_catalog_result r;
    unsigned guard=0;
    do {
        unsigned before=b->calls;
        assert(sd_catalog_string_step(s,0)==SD_CAT_PENDING && before==b->calls);
        r=sd_catalog_string_step(s,2);
        assert(b->calls-before<=2);assert(++guard<10000);
    } while(r==SD_CAT_PENDING);
    unsigned before=b->calls;assert(sd_catalog_string_step(s,10)==r && b->calls==before);
    return r;
}
int main(void) {
    unsigned cases=0;
    for(unsigned length=0;length<=4096;length+= length<128?1:64) {
        backend b={0};memset(b.data+64,'x',length);
        sd_catalog c=catalog(&b,length+1);char out[4097];sd_catalog_string_read s;
        sd_catalog_string_begin(&s,&c,poll,0,4096,out,sizeof(out));assert(run(&s,&b)==SD_CAT_OK);
        assert(s.length==length && strlen(out)==length);cases++;
    }
    /* Multi-byte codepoint spans a 64-byte transfer boundary. */
    backend b={0};memset(b.data+64,'x',63);memcpy(b.data+127,"\xf0\x9f\x8e\xae",4);
    sd_catalog c=catalog(&b,68);char out[256];sd_catalog_string_read s;
    sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));assert(run(&s,&b)==SD_CAT_OK && s.length==67);
    unsigned reads=b.completed;
    for(unsigned stop=0;stop<reads;stop++) {
        backend e=b;e.calls=e.completed=e.stalls=0;e.pending=false;
        c=catalog(&e,68);sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));
        do {assert(sd_catalog_string_step(&s,1)==SD_CAT_PENDING);} while(e.completed<stop || !e.pending);
        sd_catalog_string_cancel(&s);unsigned calls=e.calls;
        assert(sd_catalog_string_step(&s,10)==SD_CAT_CANCELED && e.calls==calls && !out[0]);
    }
    for(unsigned i=1;i<=reads;i++) {
        backend e=b;e.calls=e.completed=e.stalls=0;e.pending=false;e.fail_at=i;
        c=catalog(&e,68);sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));assert(run(&s,&e)==SD_CAT_IO && out[0]==0 && s.length==0);
        e=b;e.calls=e.completed=e.stalls=0;e.pending=false;e.change_at=i;
        c=catalog(&e,68);sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));assert(run(&s,&e)==SD_CAT_CHANGED && !c.valid && out[0]==0);
    }
    const uint8_t bad[][5]={{0xc0,0x80,0},{0xed,0xa0,0x80,0},{0xf4,0x90,0x80,0x80,0},{0xe2,0x82,0},{0x80,0}};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++) {
        backend e={0};memcpy(e.data+64,bad[i],5);c=catalog(&e,5);
        sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));assert(run(&s,&e)==SD_CAT_INVALID && out[0]==0);
    }
    /* Boundary, length/capacity and cancellation/remount checks. */
    backend e={0};memcpy(e.data+64,"one\0two",8);c=catalog(&e,8);
    sd_catalog_string_begin(&s,&c,poll,4,3,out,sizeof(out));assert(run(&s,&e)==SD_CAT_OK && !strcmp(out,"two"));
    e=(backend){0};memcpy(e.data+64,"one\0two",8);c=catalog(&e,8);
    sd_catalog_string_begin(&s,&c,poll,5,255,out,sizeof(out));assert(run(&s,&e)==SD_CAT_INVALID);
    e=(backend){0};memcpy(e.data+64,"long",5);c=catalog(&e,5);
    sd_catalog_string_begin(&s,&c,poll,0,3,out,sizeof(out));assert(run(&s,&e)==SD_CAT_INVALID);
    e=(backend){0};memcpy(e.data+64,"long",5);c=catalog(&e,5);
    sd_catalog_string_begin(&s,&c,poll,0,255,out,4);assert(run(&s,&e)==SD_CAT_INVALID && !out[0]);
    e=(backend){0};c=catalog(&e,1);sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));
    assert(sd_catalog_string_step(&s,1)==SD_CAT_PENDING);sd_catalog_string_cancel(&s);
    unsigned calls=e.calls;assert(sd_catalog_string_step(&s,10)==SD_CAT_CANCELED && e.calls==calls && !out[0]);
    e=(backend){0};c=catalog(&e,1);sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));c.header[20]^=1;
    assert(sd_catalog_string_step(&s,1)==SD_CAT_CHANGED && c.valid && e.calls==0);
    e=(backend){0};c=catalog(&e,1);e.remount=&c;
    sd_catalog_string_begin(&s,&c,poll,0,255,out,sizeof(out));assert(run(&s,&e)==SD_CAT_CHANGED && c.valid);
    e=(backend){0};memcpy(e.data+64,"abc",4);c=catalog(&e,4);
    sd_catalog_string_begin(&s,&c,poll,0,255,0,0);assert(run(&s,&e)==SD_CAT_OK && s.length==3);
    sd_catalog_string_begin(&s,&c,poll,0,4097,out,sizeof(out));assert(sd_catalog_string_step(&s,1)==SD_CAT_INVALID && !out[0]);
    printf("PASS async strings: %u lengths, UTF8 boundary, per-read IO/change, budget, cancel/remount\n",cases);
    return 0;
}
