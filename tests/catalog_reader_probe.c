#include "catalog_reader.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { unsigned char *bytes; uint32_t size, calls, maximum; bool fail; } memory;
static bool read_memory(void *context,uint32_t offset,void *out,uint32_t n) {
    memory *m=context;m->calls++;if(n>m->maximum)m->maximum=n;
    if(m->fail || n>256 || offset>m->size || n>m->size-offset)return false;
    memcpy(out,m->bytes+offset,n);return true;
}
int main(int argc,char **argv) {
    if(argc!=2)return 2;
    FILE *f=fopen(argv[1],"rb");if(!f)return 2;
    if(fseek(f,0,SEEK_END))return 2;
    long size=ftell(f);if(size<0 || size>67108864)return 2;
    rewind(f);memory m={.size=(uint32_t)size};m.bytes=malloc(size?size:1);
    if(!m.bytes || fread(m.bytes,1,size,f)!=(size_t)size)return 2;
    fclose(f);sd_catalog c;sd_catalog_page page;sd_catalog_release release;
    sd_catalog_result result=sd_catalog_open(&c,read_memory,&m,m.size);
    if(result!=SD_CAT_OK){printf("REJECT open %d\n",result);free(m.bytes);return 0;}
    printf("HEADER %u %u %u\n",c.generation,c.games,c.releases);
    sd_catalog_mount mount;sd_catalog_mount_begin(&mount,&c,read_memory,&m,m.size);
    uint32_t before=m.calls;
    if(sd_catalog_mount_step(&mount,0)!=SD_CAT_PENDING || m.calls!=before || c.valid)abort();
    do {
        before=m.calls;result=sd_catalog_mount_step(&mount,3);
        if(m.calls-before>3 || (result==SD_CAT_PENDING && c.valid))abort();
    } while(result==SD_CAT_PENDING);
    if(result!=SD_CAT_OK || !c.valid)abort();
    for(uint32_t first=0;first<c.games;first+=SD_CATALOG_PAGE_ROWS) {
        result=sd_catalog_get_page(&c,first,&page);
        if(result!=SD_CAT_OK){printf("REJECT page %d\n",result);free(m.bytes);return 0;}
        for(unsigned i=0;i<page.count;i++)printf("GAME %u %s\n",first+i,page.rows[i].title);
    }
    if(!c.games && (sd_catalog_get_page(&c,0,&page)!=SD_CAT_OK || page.count))abort();
    for(uint32_t i=0;i<c.releases;i++) {
        result=sd_catalog_get_release(&c,i,&release);
        if(result!=SD_CAT_OK){printf("REJECT release %d\n",result);free(m.bytes);return 0;}
        printf("RELEASE %u %u %u %u %s\n",i,release.bytes,release.format,release.model,release.path);
    }
    if(sd_catalog_get_page(&c,c.games+1,&page)!=SD_CAT_RANGE || sd_catalog_get_release(&c,c.releases,&release)!=SD_CAT_RANGE)abort();
    sd_catalog_page_cache cache={0};
    if(sd_catalog_cached_page(&c,&cache,0,&page)!=SD_CAT_OK)abort();
    before=m.calls;
    if(sd_catalog_cached_page(&c,&cache,0,&page)!=SD_CAT_OK || m.calls-before!=1)abort();
    m.fail=true;if(sd_catalog_get_page(&c,0,&page)!=SD_CAT_IO || page.count)abort();m.fail=false;
    m.bytes[20]^=1;
    if(sd_catalog_cached_page(&c,&cache,0,&page)!=SD_CAT_CHANGED || page.count || c.valid || cache.valid)abort();
    m.bytes[20]^=1;
    sd_catalog_mount_begin(&mount,&c,read_memory,&m,m.size);
    if(sd_catalog_mount_step(&mount,1)!=SD_CAT_PENDING)abort();
    sd_catalog_mount_cancel(&mount);
    if(c.valid || sd_catalog_mount_step(&mount,10)!=SD_CAT_CANCELED)abort();
    sd_catalog_mount_begin(&mount,&c,read_memory,&m,m.size);
    if(sd_catalog_mount_step(&mount,1)!=SD_CAT_PENDING)abort();
    m.fail=true;
    if(sd_catalog_mount_step(&mount,1)!=SD_CAT_IO || c.valid)abort();
    m.fail=false;
    sd_catalog_mount_begin(&mount,&c,read_memory,&m,m.size);
    if(sd_catalog_mount_step(&mount,1)!=SD_CAT_PENDING)abort();
    m.bytes[20]^=1;
    do {result=sd_catalog_mount_step(&mount,7);} while(result==SD_CAT_PENDING);
    if(result!=SD_CAT_CHANGED || c.valid)abort();
    m.bytes[20]^=1;
    printf("PASS bounded reads=%u maximum=%u context=%zu page=%zu release=%zu mount=%zu cache=%zu\n",m.calls,m.maximum,sizeof(c),sizeof(page),sizeof(release),sizeof(mount),sizeof(cache));
    free(m.bytes);return 0;
}
