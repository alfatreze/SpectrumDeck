/* SPDX-License-Identifier: MIT */
#include "catalog_reader.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uint32_t offset, bytes; } span;
typedef struct {
    const uint8_t *data;
    uint32_t size, calls, completed, waits, pending_offset, pending_bytes;
    int fail_at, cancel_at;
    bool change_header, waiting;
    span log[1024];
} backend;

static bool sync_read(void *context,uint32_t offset,void *out,uint32_t n) {
    backend *b=context;
    assert(offset<=b->size && n<=b->size-offset && b->completed<1024);
    b->log[b->completed++]=(span){offset,n};
    memcpy(out,b->data+offset,n);return true;
}
static sd_catalog_result poll_read(void *context,uint32_t offset,void *out,uint32_t n) {
    backend *b=context;b->calls++;
    assert(offset<=b->size && n<=b->size-offset && n<=256);
    if(!b->waiting) {
        b->waiting=true;b->pending_offset=offset;b->pending_bytes=n;b->waits=2;
    }
    assert(offset==b->pending_offset && n==b->pending_bytes);
    if(b->waits) { b->waits--;memset(out,0xa5,n);return SD_CAT_PENDING; }
    if((int)b->completed==b->fail_at)return SD_CAT_IO;
    assert(b->completed<1024);
    b->log[b->completed++]=(span){offset,n};
    memcpy(out,b->data+offset,n);
    if(b->change_header && offset==0 && b->completed>1)((uint8_t *)out)[20]^=1;
    b->waiting=false;return SD_CAT_OK;
}
static sd_catalog_result drive(sd_catalog_mount *m,backend *b) {
    sd_catalog_result result=SD_CAT_PENDING;
    for(unsigned steps=0;steps<10000 && result==SD_CAT_PENDING;steps++) {
        uint32_t calls=b->calls;
        assert(sd_catalog_mount_step(m,0)==SD_CAT_PENDING && b->calls==calls);
        result=sd_catalog_mount_step(m,3);
        assert(b->calls-calls<=3);
        if(result==SD_CAT_PENDING && b->waiting) {
            uint32_t offset=m->offset,crc=m->crc,record=m->record,next=m->next_release;
            uint8_t phase=m->phase;
            if((int)b->completed==b->cancel_at) {
                sd_catalog_mount_cancel(m);
                calls=b->calls;
                assert(sd_catalog_mount_step(m,3)==SD_CAT_CANCELED && b->calls==calls);
                return SD_CAT_CANCELED;
            }
            /* Force another wait on this request and verify no parser state
             * advances while the backend has not completed the bytes. */
            b->waits=1;
            assert(sd_catalog_mount_step(m,3)==SD_CAT_PENDING);
            assert(m->offset==offset && m->crc==crc && m->record==record &&
                   m->next_release==next && m->phase==phase);
            b->waits=0;
        }
    }
    assert(result!=SD_CAT_PENDING);return result;
}
int main(int argc,char **argv) {
    assert(argc==2);FILE *file=fopen(argv[1],"rb");assert(file);
    assert(!fseek(file,0,SEEK_END));long size=ftell(file);assert(size>=64);
    rewind(file);uint8_t *data=malloc((size_t)size);assert(data);
    assert(fread(data,1,(size_t)size,file)==(size_t)size);fclose(file);
    backend reference={.data=data,.size=(uint32_t)size};sd_catalog expected;
    assert(sd_catalog_open(&expected,sync_read,&reference,(uint32_t)size)==SD_CAT_OK);
    backend b={.data=data,.size=(uint32_t)size,.fail_at=-1,.cancel_at=-1};
    sd_catalog c;sd_catalog_mount m;
    sd_catalog_mount_begin_async(&m,&c,poll_read,&b,(uint32_t)size);
    assert(drive(&m,&b)==SD_CAT_OK && c.valid);
    assert(c.games==expected.games && c.releases==expected.releases && c.generation==expected.generation);
    assert(b.completed==reference.completed && !memcmp(b.log,reference.log,b.completed*sizeof(span)));
    sd_catalog_page page;assert(sd_catalog_get_page(&c,0,&page)==SD_CAT_IO);
    for(unsigned i=0;i<reference.completed;i++) {
        b=(backend){.data=data,.size=(uint32_t)size,.fail_at=(int)i,.cancel_at=-1};
        sd_catalog_mount_begin_async(&m,&c,poll_read,&b,(uint32_t)size);
        assert(drive(&m,&b)==SD_CAT_IO && !c.valid);
        unsigned calls=b.calls;assert(sd_catalog_mount_step(&m,3)==SD_CAT_IO && b.calls==calls);
        b=(backend){.data=data,.size=(uint32_t)size,.fail_at=-1,.cancel_at=(int)i};
        sd_catalog_mount_begin_async(&m,&c,poll_read,&b,(uint32_t)size);
        assert(drive(&m,&b)==SD_CAT_CANCELED && !c.valid);
    }
    b=(backend){.data=data,.size=(uint32_t)size,.fail_at=-1,.cancel_at=-1,.change_header=true};
    sd_catalog_mount_begin_async(&m,&c,poll_read,&b,(uint32_t)size);
    assert(drive(&m,&b)==SD_CAT_CHANGED && !c.valid);
    sd_catalog_mount_begin_async(&m,&c,0,&b,(uint32_t)size);
    assert(sd_catalog_mount_step(&m,1)==SD_CAT_INVALID);
    sd_catalog_mount_begin_async(&m,&c,poll_read,&b,63);
    assert(sd_catalog_mount_step(&m,1)==SD_CAT_INVALID);
    printf("PASS %u deferred reads; every read error/cancel; generation recheck\n",reference.completed);
    free(data);return 0;
}
