#include "catalog_reader.h"

static uint16_t u16(const uint8_t *p) { return (uint16_t)(p[0] | ((uint16_t)p[1] << 8)); }
static uint32_t u32(const uint8_t *p) {
    return p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static bool equal(const uint8_t *a, const uint8_t *b, size_t n) {
    while(n--) if(*a++ != *b++) return false;
    return true;
}
static bool zero(const uint8_t *p, size_t n) { while(n--) if(*p++) return false; return true; }
static uint32_t crc_update(uint32_t crc, const uint8_t *p, size_t n) {
    while(n--) {
        crc ^= *p++;
        for(unsigned i=0;i<8;i++) crc=(crc>>1)^((0u-(crc&1u))&0xedb88320u);
    }
    return crc;
}
static bool read_at(sd_catalog *c, uint32_t offset, void *out, uint32_t n) {
    return n<=256 && offset<=c->file_bytes && n<=c->file_bytes-offset && c->read && c->read(c->context,offset,out,n);
}
static sd_catalog_result unchanged(sd_catalog *c) {
    uint8_t header[64];
    if(!c->valid) return SD_CAT_INVALID;
    if(!read_at(c,0,header,64)) return SD_CAT_IO;
    if(!equal(header,c->header,64)) { c->valid=false;return SD_CAT_CHANGED; }
    return SD_CAT_OK;
}
/* Validate canonical UTF-8 while streaming. Output must fit completely; no
 * silent byte truncation that could cut a codepoint or a launch path. */
static sd_catalog_result string_at(sd_catalog *c,uint32_t relative,uint32_t maximum,
                                   char *out,uint32_t capacity,uint32_t *length) {
    uint8_t block[64],previous;
    if(relative>=c->string_bytes || (out && !capacity)) return SD_CAT_INVALID;
    if(relative) {
        if(!read_at(c,c->string_offset+relative-1,&previous,1)) return SD_CAT_IO;
        if(previous) return SD_CAT_INVALID;
    }
    uint32_t position=0,codepoint=0,minimum=0,remaining=0;
    while(position<=maximum && relative+position<c->string_bytes) {
        uint32_t n=c->string_bytes-relative-position;
        if(n>64) n=64;
        if(n>maximum+1-position) n=maximum+1-position;
        if(!read_at(c,c->string_offset+relative+position,block,n)) return SD_CAT_IO;
        for(uint32_t i=0;i<n;i++,position++) {
            uint8_t b=block[i];
            if(!b) {
                if(remaining || (out && position>=capacity)) return SD_CAT_INVALID;
                if(out) out[position]=0;
                if(length) *length=position;
                return SD_CAT_OK;
            }
            if(out) { if(position>=capacity-1) return SD_CAT_INVALID;out[position]=(char)b; }
            if(remaining) {
                if((b&0xc0)!=0x80) return SD_CAT_INVALID;
                codepoint=(codepoint<<6)|(b&0x3f);
                if(--remaining==0 && (codepoint<minimum || codepoint>0x10ffff || (codepoint>=0xd800 && codepoint<=0xdfff))) return SD_CAT_INVALID;
            } else if(b>=0x80) {
                if(b>=0xc2 && b<=0xdf) { codepoint=b&31;remaining=1;minimum=0x80; }
                else if(b>=0xe0 && b<=0xef) { codepoint=b&15;remaining=2;minimum=0x800; }
                else if(b>=0xf0 && b<=0xf4) { codepoint=b&7;remaining=3;minimum=0x10000; }
                else return SD_CAT_INVALID;
            }
        }
    }
    return SD_CAT_INVALID;
}
static bool game_fields(sd_catalog *c,const uint8_t *g,uint32_t *next) {
    uint32_t first=u32(g+28),art=u32(g+36),bytes=u32(g+40);
    uint16_t count=u16(g+32);
    if(!count || first>c->releases || count>c->releases-first || u16(g+44)>=count ||
       u16(g+34) || u16(g+46) || !zero(g+56,8) || u32(g+52)>4096) return false;
    if(next && first!=*next) return false;
    if(next) *next=first+count;
    if((art || bytes) && (bytes!=8336 || art<808 || (art-808)%8336)) return false;
    return true;
}
enum { M_HEADER, M_CRC, M_GAMES, M_RELEASES, M_RECHECK, M_FINISHED };
static sd_catalog_result mount_header(sd_catalog *c) {
    uint8_t work[64];
    const uint8_t *h=c->header;
    static const uint8_t magic[8]={'S','D','E','K','I','D','X','1'};
    if(!equal(h,magic,8) || u16(h+8)!=1 || u32(h+12)!=64 || u32(h+16)!=c->file_bytes || u32(h+60)) return SD_CAT_INVALID;
    for(unsigned i=0;i<64;i++) work[i]=h[i];
    for(unsigned i=56;i<60;i++) work[i]=0;
    if((crc_update(0xffffffffu,work,64)^0xffffffffu)!=u32(h+56)) return SD_CAT_INVALID;
    c->generation=u32(h+20);c->games=u32(h+24);c->releases=u32(h+28);
    c->game_offset=u32(h+32);c->release_offset=u32(h+36);
    c->string_offset=u32(h+40);c->string_bytes=u32(h+44);
    c->game_stride=u16(h+48);c->release_stride=u16(h+50);
    if(c->games>100000 || c->releases>1600000 || c->game_stride<64 || c->release_stride<80 ||
       c->game_offset!=64 || (uint64_t)64+c->games*(uint64_t)c->game_stride!=c->release_offset ||
       (uint64_t)c->release_offset+c->releases*(uint64_t)c->release_stride!=c->string_offset ||
       (uint64_t)c->string_offset+c->string_bytes!=c->file_bytes) return SD_CAT_INVALID;
    return SD_CAT_OK;
}
static bool release_fields(const uint8_t *r) {
    return u32(r+36) && u16(r+40)<=8 && u16(r+42)>=1 && u16(r+42)<=3 &&
           zero(r+44,24) && zero(r+72,8);
}
void sd_catalog_mount_begin(sd_catalog_mount *m,sd_catalog *c,sd_catalog_read_fn read,void *context,uint32_t size) {
    *c=(sd_catalog){0};c->read=read;c->context=context;c->file_bytes=size;
    *m=(sd_catalog_mount){.catalog=c,.offset=64,.crc=0xffffffffu,.phase=M_HEADER,.result=SD_CAT_PENDING};
    if(!read || size<64 || size>64u*1024u*1024u) {m->result=SD_CAT_INVALID;m->phase=M_FINISHED;}
}
void sd_catalog_mount_cancel(sd_catalog_mount *m) {
    m->catalog->valid=false;m->phase=M_FINISHED;m->result=SD_CAT_CANCELED;
}
void sd_catalog_mount_begin_async(sd_catalog_mount *m,sd_catalog *c,sd_catalog_poll_read_fn read,void *context,uint32_t size) {
    sd_catalog_mount_begin(m,c,0,context,size);
    m->poll_read=read;
    if(read && size>=64 && size<=64u*1024u*1024u) {
        m->phase=M_HEADER;m->result=SD_CAT_PENDING;
    }
}
static sd_catalog_result mount_read(sd_catalog_mount *m,uint32_t offset,void *out,uint32_t n) {
    sd_catalog *c=m->catalog;
    if(!m->poll_read)return read_at(c,offset,out,n)?SD_CAT_OK:SD_CAT_IO;
    if(n>256 || offset>c->file_bytes || n>c->file_bytes-offset)return SD_CAT_IO;
    sd_catalog_result result=m->poll_read(c->context,offset,out,n);
    return result==SD_CAT_OK || result==SD_CAT_PENDING?result:SD_CAT_IO;
}
sd_catalog_result sd_catalog_mount_step(sd_catalog_mount *m,uint32_t read_budget) {
    sd_catalog *c=m->catalog;uint8_t work[256];
    if(m->phase==M_FINISHED)return m->result;
    while(read_budget && m->phase!=M_FINISHED) {
        sd_catalog_result result=SD_CAT_OK;
        switch(m->phase) {
        case M_HEADER:
            read_budget--;
            result=mount_read(m,0,c->header,64);
            if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
            if(result==SD_CAT_OK)result=mount_header(c);
            m->phase=M_CRC;break;
        case M_CRC:
            if(m->offset<c->file_bytes) {
                uint32_t n=c->file_bytes-m->offset;if(n>256)n=256;
                read_budget--;
                result=mount_read(m,m->offset,work,n);
                if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
                if(result==SD_CAT_OK) {m->crc=crc_update(m->crc,work,n);m->offset+=n;}
            } else {
                if((m->crc^0xffffffffu)!=u32(c->header+52))result=SD_CAT_INVALID;
                m->phase=M_GAMES;m->record=0;
            }
            break;
        case M_GAMES:
            if(m->record<c->games) {
                read_budget--;
                result=mount_read(m,c->game_offset+m->record*c->game_stride,work,64);
                if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
                if(result==SD_CAT_OK && !game_fields(c,work,&m->next_release))result=SD_CAT_INVALID;
                m->record++;
            } else {
                if(m->next_release!=c->releases)result=SD_CAT_INVALID;
                m->phase=M_RELEASES;m->record=0;
            }
            break;
        case M_RELEASES:
            if(m->record<c->releases) {
                read_budget--;
                result=mount_read(m,c->release_offset+m->record*c->release_stride,work,80);
                if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
                if(result==SD_CAT_OK && !release_fields(work))result=SD_CAT_INVALID;
                m->record++;
            } else m->phase=M_RECHECK;
            break;
        case M_RECHECK:
            read_budget--;
            result=mount_read(m,0,work,64);
            if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
            if(result==SD_CAT_OK) {
                if(!equal(work,c->header,64))result=SD_CAT_CHANGED;
                else {c->valid=true;m->phase=M_FINISHED;m->result=SD_CAT_OK;}
            }
            break;
        default:result=SD_CAT_INVALID;break;
        }
        if(result!=SD_CAT_OK) {c->valid=false;m->phase=M_FINISHED;m->result=result;}
    }
    return m->result;
}
sd_catalog_result sd_catalog_open(sd_catalog *c,sd_catalog_read_fn read,void *context,uint32_t size) {
    sd_catalog_mount mount;sd_catalog_mount_begin(&mount,c,read,context,size);
    sd_catalog_result result;
    do { result=sd_catalog_mount_step(&mount,32); } while(result==SD_CAT_PENDING);
    return result;
}
enum { S_HEADER, S_PREVIOUS, S_BYTES, S_RECHECK, S_FINISHED };
static sd_catalog_result string_finish(sd_catalog_string_read *s,sd_catalog_result result) {
    s->phase=S_FINISHED;s->result=result;
    if(result!=SD_CAT_OK) {s->length=0;if(s->out && s->capacity)s->out[0]=0;}
    return result;
}
void sd_catalog_string_begin(sd_catalog_string_read *s,sd_catalog *c,sd_catalog_poll_read_fn read,
                             uint32_t relative,uint32_t maximum,char *out,uint32_t capacity) {
    *s=(sd_catalog_string_read){.catalog=c,.poll_read=read,.out=out,.capacity=capacity,
        .relative=relative,.maximum=maximum,.result=SD_CAT_PENDING};
    if(out && capacity)out[0]=0;
    if(!c || !c->valid || !read || maximum>4096 || relative>=c->string_bytes ||
       (out && !capacity) || c->string_offset>c->file_bytes || c->string_bytes>c->file_bytes-c->string_offset) {
        string_finish(s,SD_CAT_INVALID);return;
    }
    s->context=c->context;s->file_bytes=c->file_bytes;
    s->string_offset=c->string_offset;s->string_bytes=c->string_bytes;
    for(unsigned i=0;i<64;i++)s->header[i]=c->header[i];
}
void sd_catalog_string_cancel(sd_catalog_string_read *s) {
    if(s->phase!=S_FINISHED)string_finish(s,SD_CAT_CANCELED);
}
sd_catalog_result sd_catalog_string_step(sd_catalog_string_read *s,uint32_t budget) {
    uint8_t work[64];
    if(s->phase==S_FINISHED)return s->result;
    if(!s->catalog->valid || !equal(s->header,s->catalog->header,64))return string_finish(s,SD_CAT_CHANGED);
    while(budget && s->phase!=S_FINISHED) {
        uint32_t offset=0,n=64;
        if(s->phase==S_PREVIOUS) {offset=s->string_offset+s->relative-1;n=1;}
        if(s->phase==S_BYTES) {
            if(s->position>s->maximum || s->position>=s->string_bytes-s->relative)return string_finish(s,SD_CAT_INVALID);
            offset=s->string_offset+s->relative+s->position;
            n=s->string_bytes-s->relative-s->position;
            if(n>64)n=64;
            if(n>s->maximum+1-s->position)n=s->maximum+1-s->position;
        }
        if(offset>s->file_bytes || n>s->file_bytes-offset)return string_finish(s,SD_CAT_INVALID);
        budget--;
        sd_catalog_result result=s->poll_read(s->context,offset,work,n);
        if(!s->catalog->valid || !equal(s->header,s->catalog->header,64))return string_finish(s,SD_CAT_CHANGED);
        if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
        if(result!=SD_CAT_OK)return string_finish(s,SD_CAT_IO);
        if(s->phase==S_HEADER || s->phase==S_RECHECK) {
            if(!equal(work,s->header,64)) {s->catalog->valid=false;return string_finish(s,SD_CAT_CHANGED);}
            if(s->phase==S_RECHECK) {s->length=s->position;return string_finish(s,SD_CAT_OK);}
            s->phase=s->relative?S_PREVIOUS:S_BYTES;continue;
        }
        if(s->phase==S_PREVIOUS) {
            if(work[0])return string_finish(s,SD_CAT_INVALID);
            s->phase=S_BYTES;continue;
        }
        for(uint32_t i=0;i<n;i++,s->position++) {
            uint8_t b=work[i];
            if(!b) {
                if(s->remaining || (s->out && s->position>=s->capacity))return string_finish(s,SD_CAT_INVALID);
                if(s->out)s->out[s->position]=0;
                s->phase=S_RECHECK;break;
            }
            if(s->out) {
                if(s->position>=s->capacity-1)return string_finish(s,SD_CAT_INVALID);
                s->out[s->position]=(char)b;
            }
            if(s->remaining) {
                if((b&0xc0)!=0x80)return string_finish(s,SD_CAT_INVALID);
                s->codepoint=(s->codepoint<<6)|(b&63);
                if(--s->remaining==0 && (s->codepoint<s->minimum || s->codepoint>0x10ffff ||
                   (s->codepoint>=0xd800 && s->codepoint<=0xdfff)))return string_finish(s,SD_CAT_INVALID);
            } else if(b>=0x80) {
                if(b>=0xc2 && b<=0xdf) {s->codepoint=b&31;s->remaining=1;s->minimum=0x80;}
                else if(b>=0xe0 && b<=0xef) {s->codepoint=b&15;s->remaining=2;s->minimum=0x800;}
                else if(b>=0xf0 && b<=0xf4) {s->codepoint=b&7;s->remaining=3;s->minimum=0x10000;}
                else return string_finish(s,SD_CAT_INVALID);
            }
        }
    }
    return s->result;
}
sd_catalog_result sd_catalog_get_page(sd_catalog *c,uint32_t first,sd_catalog_page *page) {
    *page=(sd_catalog_page){0};
    sd_catalog_result result=unchanged(c);if(result!=SD_CAT_OK)return result;
    if(first>c->games || (first==c->games && c->games))return SD_CAT_RANGE;
    page->first=first;
    uint32_t count=c->games-first;if(count>SD_CATALOG_PAGE_ROWS)count=SD_CATALOG_PAGE_ROWS;
    for(uint32_t i=0;i<count;i++) {
        uint8_t g[64];sd_catalog_game *row=&page->rows[i];uint32_t bytes;
        if(!read_at(c,c->game_offset+(first+i)*c->game_stride,g,64))return SD_CAT_IO;
        if(!game_fields(c,g,0))return SD_CAT_INVALID;
        for(unsigned j=0;j<16;j++)row->id[j]=g[j];
        result=string_at(c,u32(g+16),255,row->title,sizeof(row->title),&bytes);
        if(result!=SD_CAT_OK || bytes==0)return result==SD_CAT_OK?SD_CAT_INVALID:result;
        result=string_at(c,u32(g+20),4096,0,0,0);if(result!=SD_CAT_OK)return result;
        result=string_at(c,u32(g+24),4096,0,0,&bytes);
        if(result!=SD_CAT_OK || bytes!=u32(g+52))return result==SD_CAT_OK?SD_CAT_INVALID:result;
        row->first_release=u32(g+28);row->releases=u16(g+32);row->default_release=u16(g+44);
        row->art_offset=u32(g+36);row->art_bytes=u32(g+40);row->collection_mask=u32(g+48);
    }
    page->count=(uint8_t)count;return SD_CAT_OK;
}
sd_catalog_result sd_catalog_get_release(sd_catalog *c,uint32_t index,sd_catalog_release *release) {
    *release=(sd_catalog_release){0};
    sd_catalog_result result=unchanged(c);if(result!=SD_CAT_OK)return result;
    if(index>=c->releases)return SD_CAT_RANGE;
    uint8_t record[80];
    if(!read_at(c,c->release_offset+index*c->release_stride,record,80))return SD_CAT_IO;
    if(!release_fields(record))return SD_CAT_INVALID;
    result=string_at(c,u32(record+32),255,release->path,sizeof(release->path),0);
    if(result!=SD_CAT_OK)return result;
    const char *start=release->path,*segment=start;
    for(const char *p=start;;p++) {
        unsigned char b=(unsigned char)*p;
        if(b && (b<32 || b==127 || b=='\\' || b==':'))return SD_CAT_INVALID;
        if(!b || b=='/') {
            size_t n=(size_t)(p-segment);
            if(!n || (n==1 && segment[0]=='.') || (n==2 && segment[0]=='.' && segment[1]=='.'))return SD_CAT_INVALID;
            if(!b)break;
            segment=p+1;
        }
    }
    result=string_at(c,u32(record+68),4096,0,0,0);if(result!=SD_CAT_OK)return result;
    for(unsigned i=0;i<32;i++)release->sha256[i]=record[i];
    release->bytes=u32(record+36);release->format=u16(record+40);release->model=u16(record+42);
    return SD_CAT_OK;
}
void sd_catalog_cache_clear(sd_catalog_page_cache *cache) {cache->valid=false;}
sd_catalog_result sd_catalog_cached_page(sd_catalog *c,sd_catalog_page_cache *cache,uint32_t first,sd_catalog_page *out) {
    *out=(sd_catalog_page){0};
    if(cache->valid && cache->page.first==first && equal(cache->header,c->header,64)) {
        sd_catalog_result result=unchanged(c);
        if(result!=SD_CAT_OK) {cache->valid=false;return result;}
        *out=cache->page;return SD_CAT_OK;
    }
    cache->valid=false;
    sd_catalog_result result=sd_catalog_get_page(c,first,out);
    if(result==SD_CAT_OK) {
        cache->page=*out;
        for(unsigned i=0;i<64;i++)cache->header[i]=c->header[i];
        cache->valid=true;
    }
    return result;
}
