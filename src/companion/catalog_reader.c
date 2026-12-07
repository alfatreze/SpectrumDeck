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
    if((art || bytes) &&
       !((bytes==8336u && art>=808u && (art-808u)%8336u==0u) ||
         (bytes==9008u && art>=808u && (art-808u)%9008u==0u))) return false;
    return true;
}
enum { M_HEADER, M_CRC, M_GAMES, M_RELEASES, M_NAV, M_CTL, M_RECHECK, M_FINISHED };
static bool nav_fields(sd_catalog *c, const uint8_t *n) {
    static const uint8_t nav_magic[4]={'N','A','V','1'};
    if(!equal(n,nav_magic,4) || !zero(n+240,8)) return false;
    for(unsigned i=0;i<27;i++) {
        uint32_t v=u32(n+4+i*4);
        if(v!=0xffffffffu && v>=c->games) return false;
        c->az_jump[i]=v;
    }
    for(unsigned i=0;i<32;i++) {
        uint32_t v=u32(n+112+i*4);
        if(v!=0xffffffffu && v>=c->string_bytes) return false;
        c->collection_names[i]=v;
    }
    return true;
}
static sd_catalog_result mount_header(sd_catalog *c) {
    uint8_t work[64];
    const uint8_t *h=c->header;
    static const uint8_t magic[8]={'S','D','E','K','I','D','X','1'};
    uint16_t minor=u16(h+10);uint32_t flags=u32(h+60);
    bool valid_flags=(flags==0u) || (minor==1u && flags==1u) || (minor>=2u && (flags & ~3u)==0u);
    if(!equal(h,magic,8) || u16(h+8)!=1 || u32(h+12)!=64 || u32(h+16)!=c->file_bytes || !valid_flags) return SD_CAT_INVALID;
    for(unsigned i=0;i<64;i++) work[i]=h[i];
    for(unsigned i=56;i<60;i++) work[i]=0;
    if((crc_update(0xffffffffu,work,64)^0xffffffffu)!=u32(h+56)) return SD_CAT_INVALID;
    c->minor=minor;c->has_nav=(flags & 1u)!=0u;c->has_ctl=(flags & 2u)!=0u;
    c->ctl_offset=0u;c->ctl_count=0u;c->ctl_stride=0u;
    for(unsigned i=0;i<27;i++) c->az_jump[i]=0xffffffffu;
    for(unsigned i=0;i<32;i++) c->collection_names[i]=0xffffffffu;
    c->generation=u32(h+20);c->games=u32(h+24);c->releases=u32(h+28);
    c->game_offset=u32(h+32);c->release_offset=u32(h+36);
    c->string_offset=u32(h+40);c->string_bytes=u32(h+44);
    c->game_stride=u16(h+48);c->release_stride=u16(h+50);
    uint32_t nav_bytes=c->has_nav?248u:0u;
    uint64_t trail_off=(uint64_t)c->string_offset+c->string_bytes+nav_bytes;
    if(c->games>100000 || c->releases>1600000 || c->game_stride<64 || c->release_stride<80 ||
       c->game_offset!=64 || (uint64_t)64+c->games*(uint64_t)c->game_stride!=c->release_offset ||
       (uint64_t)c->release_offset+c->releases*(uint64_t)c->release_stride!=c->string_offset) return SD_CAT_INVALID;
    if(c->has_ctl) {
        if(trail_off+16u>c->file_bytes) return SD_CAT_INVALID;
        c->ctl_offset=(uint32_t)trail_off;
    } else if(trail_off!=c->file_bytes) return SD_CAT_INVALID;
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
            } else m->phase=c->has_nav?M_NAV:(c->has_ctl?M_CTL:M_RECHECK);
            break;
        case M_NAV:
            read_budget--;
            result=mount_read(m,c->string_offset+c->string_bytes,work,248);
            if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
            if(result==SD_CAT_OK && !nav_fields(c,work))result=SD_CAT_INVALID;
            m->phase=c->has_ctl?M_CTL:M_RECHECK;
            break;
        case M_CTL:
            read_budget--;
            result=mount_read(m,c->ctl_offset,work,16);
            if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
            if(result==SD_CAT_OK) {
                static const uint8_t ctl_magic[4]={'C','T','L','1'};
                c->ctl_count=u32(work+4);c->ctl_stride=u16(work+8);
                uint16_t ver=u16(work+10);uint32_t res=u32(work+12);
                if(!equal(work,ctl_magic,4) || ver!=1u || res!=0u ||
                   c->ctl_stride<256u || c->ctl_count>c->games ||
                   (uint64_t)c->ctl_offset+16u+(uint64_t)c->ctl_count*(uint64_t)c->ctl_stride!=(uint64_t)c->file_bytes) {
                    result=SD_CAT_INVALID;
                }
            }
            m->phase=M_RECHECK;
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
        row->details_offset=u32(g+24);row->details_bytes=u32(g+52);
    }
    page->count=(uint8_t)count;return SD_CAT_OK;
}
static bool release_path(const char *path) {
    const char *start=path,*segment=start;
    for(const char *p=start;;p++) {
        unsigned char b=(unsigned char)*p;
        if(b && (b<32 || b==127 || b=='\\' || b==':'))return false;
        if(!b || b=='/') {
            size_t n=(size_t)(p-segment);
            if(!n || (n==1 && segment[0]=='.') || (n==2 && segment[0]=='.' && segment[1]=='.'))return false;
            if(!b)break;
            segment=p+1;
        }
    }
    return true;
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
    if(!release_path(release->path))return SD_CAT_INVALID;
    result=string_at(c,u32(record+68),4096,0,0,0);if(result!=SD_CAT_OK)return result;
    for(unsigned i=0;i<32;i++)release->sha256[i]=record[i];
    release->bytes=u32(record+36);release->format=u16(record+40);release->model=u16(record+42);
    release->label_offset=u32(record+68);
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

enum { R_HEADER, R_RECORD, R_PATH, R_INFO, R_RECHECK, R_FINISHED };
static sd_catalog_result release_finish(sd_catalog_release_read *r,sd_catalog_result result) {
    r->phase=R_FINISHED;r->result=result;
    if(result!=SD_CAT_OK && r->out)*r->out=(sd_catalog_release){0};
    return result;
}
void sd_catalog_release_begin(sd_catalog_release_read *r,sd_catalog *c,sd_catalog_poll_read_fn read,
                              uint32_t index,sd_catalog_release *out) {
    *r=(sd_catalog_release_read){.catalog=c,.poll_read=read,.out=out,.index=index,.result=SD_CAT_PENDING};
    if(out)*out=(sd_catalog_release){0};
    if(!c || !c->valid || !read || !out) {release_finish(r,SD_CAT_INVALID);return;}
    if(index>=c->releases) {release_finish(r,SD_CAT_RANGE);return;}
    uint64_t offset=(uint64_t)c->release_offset+(uint64_t)index*c->release_stride;
    if(c->release_stride<80 || offset>c->file_bytes || 80>c->file_bytes-offset) {
        release_finish(r,SD_CAT_INVALID);return;
    }
    r->context=c->context;r->file_bytes=c->file_bytes;r->release_offset=c->release_offset;
    r->release_stride=c->release_stride;r->releases=c->releases;
    r->string_offset=c->string_offset;r->string_bytes=c->string_bytes;
    for(unsigned i=0;i<64;i++)r->header[i]=c->header[i];
}
void sd_catalog_release_cancel(sd_catalog_release_read *r) {
    if(r->phase!=R_FINISHED) {sd_catalog_string_cancel(&r->string);release_finish(r,SD_CAT_CANCELED);}
}
static bool release_current(const sd_catalog_release_read *r) {
    const sd_catalog *c=r->catalog;
    return c->valid && c->context==r->context && c->file_bytes==r->file_bytes &&
           c->release_offset==r->release_offset && c->release_stride==r->release_stride &&
           c->releases==r->releases && c->string_offset==r->string_offset &&
           c->string_bytes==r->string_bytes && equal(c->header,r->header,64);
}
sd_catalog_result sd_catalog_release_step(sd_catalog_release_read *r,uint32_t budget) {
    uint8_t work[80];
    if(r->phase==R_FINISHED)return r->result;
    while(budget && r->phase!=R_FINISHED) {
        sd_catalog *c=r->catalog;
        if(!release_current(r))return release_finish(r,SD_CAT_CHANGED);
        budget--;
        sd_catalog_result result;
        if(r->phase==R_PATH || r->phase==R_INFO) {
            result=sd_catalog_string_step(&r->string,1);
            if(!release_current(r))return release_finish(r,SD_CAT_CHANGED);
            if(result==SD_CAT_PENDING)continue;
            if(result!=SD_CAT_OK)return release_finish(r,result);
            if(r->phase==R_PATH) {
                if(!release_path(r->out->path))return release_finish(r,SD_CAT_INVALID);
                sd_catalog_string_begin(&r->string,c,r->poll_read,u32(r->record+68),4096,0,0);
                r->phase=R_INFO;
            } else r->phase=R_RECHECK;
            continue;
        }
        uint32_t offset=r->phase==R_RECORD?r->release_offset+r->index*r->release_stride:0;
        uint32_t n=r->phase==R_RECORD?80:64;
        result=r->poll_read(r->context,offset,work,n);
        if(!release_current(r))return release_finish(r,SD_CAT_CHANGED);
        if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
        if(result!=SD_CAT_OK)return release_finish(r,SD_CAT_IO);
        if(r->phase==R_RECORD) {
            if(!release_fields(work))return release_finish(r,SD_CAT_INVALID);
            for(unsigned i=0;i<80;i++)r->record[i]=work[i];
            sd_catalog_string_begin(&r->string,c,r->poll_read,u32(work+32),255,r->out->path,sizeof(r->out->path));
            r->phase=R_PATH;
        } else {
            if(!equal(work,r->header,64)) {c->valid=false;return release_finish(r,SD_CAT_CHANGED);}
            if(r->phase==R_HEADER)r->phase=R_RECORD;
            else {
                for(unsigned i=0;i<32;i++)r->out->sha256[i]=r->record[i];
                r->out->bytes=u32(r->record+36);r->out->format=u16(r->record+40);r->out->model=u16(r->record+42);
                r->out->label_offset=u32(r->record+68);
                return release_finish(r,SD_CAT_OK);
            }
        }
    }
    return r->result;
}

enum { P_HEADER, P_RECORD, P_TITLE, P_ALTERNATE, P_DESCRIPTION, P_RECHECK, P_FINISHED };
static sd_catalog_result page_finish(sd_catalog_page_read *p,sd_catalog_result result) {
    p->phase=P_FINISHED;p->result=result;
    if(result!=SD_CAT_OK && p->out)*p->out=(sd_catalog_page){0};
    return result;
}
static bool page_current(const sd_catalog_page_read *p) {
    const sd_catalog *c=p->catalog,*s=&p->snapshot;
    return c->valid && c->context==s->context && c->file_bytes==s->file_bytes &&
           c->game_offset==s->game_offset && c->game_stride==s->game_stride &&
           c->games==s->games && c->releases==s->releases &&
           c->string_offset==s->string_offset && c->string_bytes==s->string_bytes &&
           equal(c->header,s->header,64);
}
void sd_catalog_page_begin(sd_catalog_page_read *p,sd_catalog *c,sd_catalog_poll_read_fn read,
                           uint32_t first,sd_catalog_page *out) {
    *p=(sd_catalog_page_read){.catalog=c,.poll_read=read,.out=out,.first=first,.result=SD_CAT_PENDING};
    if(out)*out=(sd_catalog_page){0};
    if(!c || !c->valid || !read || !out) {page_finish(p,SD_CAT_INVALID);return;}
    if(first>c->games || (first==c->games && c->games)) {page_finish(p,SD_CAT_RANGE);return;}
    p->snapshot=*c;p->total=c->games-first;
    if(p->total>SD_CATALOG_PAGE_ROWS)p->total=SD_CATALOG_PAGE_ROWS;
    if(p->total) {
        uint64_t last=(uint64_t)c->game_offset+(uint64_t)(first+p->total-1)*c->game_stride;
        if(c->game_stride<64 || last>c->file_bytes || 64>c->file_bytes-last) {
            page_finish(p,SD_CAT_INVALID);return;
        }
    }
}
void sd_catalog_page_cancel(sd_catalog_page_read *p) {
    if(p->phase!=P_FINISHED) {sd_catalog_string_cancel(&p->string);page_finish(p,SD_CAT_CANCELED);}
}
sd_catalog_result sd_catalog_page_step(sd_catalog_page_read *p,uint32_t budget) {
    uint8_t work[64];
    if(p->phase==P_FINISHED)return p->result;
    while(budget && p->phase!=P_FINISHED) {
        if(!page_current(p))return page_finish(p,SD_CAT_CHANGED);
        budget--;
        sd_catalog_result result;
        if(p->phase==P_TITLE || p->phase==P_ALTERNATE || p->phase==P_DESCRIPTION) {
            result=sd_catalog_string_step(&p->string,1);
            if(!page_current(p))return page_finish(p,SD_CAT_CHANGED);
            if(result==SD_CAT_PENDING)continue;
            if(result!=SD_CAT_OK)return page_finish(p,result);
            if(p->phase==P_TITLE) {
                if(!p->string.length)return page_finish(p,SD_CAT_INVALID);
                sd_catalog_string_begin(&p->string,p->catalog,p->poll_read,u32(p->record+20),4096,0,0);
                p->phase=P_ALTERNATE;
            } else if(p->phase==P_ALTERNATE) {
                sd_catalog_string_begin(&p->string,p->catalog,p->poll_read,u32(p->record+24),4096,0,0);
                p->phase=P_DESCRIPTION;
            } else {
                if(p->string.length!=u32(p->record+52))return page_finish(p,SD_CAT_INVALID);
                sd_catalog_game *row=&p->out->rows[p->row];
                row->first_release=u32(p->record+28);row->releases=u16(p->record+32);
                row->default_release=u16(p->record+44);row->art_offset=u32(p->record+36);
                row->art_bytes=u32(p->record+40);row->collection_mask=u32(p->record+48);
                row->details_offset=u32(p->record+24);row->details_bytes=u32(p->record+52);
                p->row++;p->phase=p->row<p->total?P_RECORD:P_RECHECK;
            }
            continue;
        }
        uint32_t offset=p->phase==P_RECORD?p->snapshot.game_offset+(p->first+p->row)*p->snapshot.game_stride:0;
        result=p->poll_read(p->snapshot.context,offset,work,64);
        if(!page_current(p))return page_finish(p,SD_CAT_CHANGED);
        if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
        if(result!=SD_CAT_OK)return page_finish(p,SD_CAT_IO);
        if(p->phase==P_RECORD) {
            if(!game_fields(&p->snapshot,work,0))return page_finish(p,SD_CAT_INVALID);
            for(unsigned i=0;i<64;i++)p->record[i]=work[i];
            for(unsigned i=0;i<16;i++)p->out->rows[p->row].id[i]=work[i];
            sd_catalog_string_begin(&p->string,p->catalog,p->poll_read,u32(work+16),255,
                                    p->out->rows[p->row].title,sizeof(p->out->rows[p->row].title));
            p->phase=P_TITLE;
        } else {
            if(!equal(work,p->snapshot.header,64)) {p->catalog->valid=false;return page_finish(p,SD_CAT_CHANGED);}
            if(p->phase==P_HEADER)p->phase=p->total?P_RECORD:P_RECHECK;
            else {p->out->first=p->first;p->out->count=(uint8_t)p->total;return page_finish(p,SD_CAT_OK);}
        }
    }
    return p->result;
}

static sd_catalog_result cached_finish(sd_catalog_cached_page_read *r,sd_catalog_result result) {
    r->result=result;
    if(result!=SD_CAT_OK) {
        if(r->cache)r->cache->valid=false;
        page_finish(&r->page,result);
    }
    return result;
}
void sd_catalog_cached_page_begin(sd_catalog_cached_page_read *r,sd_catalog *c,sd_catalog_poll_read_fn read,
                                  sd_catalog_page_cache *cache,uint32_t first,sd_catalog_page *out) {
    *r=(sd_catalog_cached_page_read){.cache=cache,.result=SD_CAT_PENDING};
    sd_catalog_page_begin(&r->page,c,read,first,out);
    if(!cache || out==&cache->page) {cached_finish(r,SD_CAT_INVALID);return;}
    if(r->page.result!=SD_CAT_PENDING) {cached_finish(r,r->page.result);return;}
    r->hit=cache->valid && cache->page.first==first && cache->page.count==r->page.total &&
           equal(cache->header,r->page.snapshot.header,64);
    if(!r->hit)cache->valid=false;
}
void sd_catalog_cached_page_cancel(sd_catalog_cached_page_read *r) {
    if(r->result==SD_CAT_PENDING) {
        sd_catalog_page_cancel(&r->page);cached_finish(r,SD_CAT_CANCELED);
    }
}
sd_catalog_result sd_catalog_cached_page_step(sd_catalog_cached_page_read *r,uint32_t budget) {
    if(r->result!=SD_CAT_PENDING)return r->result;
    if(!budget)return SD_CAT_PENDING;
    sd_catalog_page_read *p=&r->page;
    if(!r->hit) {
        sd_catalog_result result=sd_catalog_page_step(p,budget);
        if(result==SD_CAT_PENDING)return result;
        if(result!=SD_CAT_OK)return cached_finish(r,result);
        r->cache->page=*p->out;
        for(unsigned i=0;i<64;i++)r->cache->header[i]=p->snapshot.header[i];
        r->cache->valid=true;r->result=SD_CAT_OK;return SD_CAT_OK;
    }
    if(!page_current(p) || !r->cache->valid || r->cache->page.first!=p->first ||
       r->cache->page.count!=p->total || !equal(r->cache->header,p->snapshot.header,64))
        return cached_finish(r,SD_CAT_CHANGED);
    uint8_t header[64];
    sd_catalog_result result=p->poll_read(p->snapshot.context,0,header,64);
    if(!page_current(p) || !r->cache->valid || r->cache->page.first!=p->first ||
       r->cache->page.count!=p->total || !equal(r->cache->header,p->snapshot.header,64))
        return cached_finish(r,SD_CAT_CHANGED);
    if(result==SD_CAT_PENDING)return SD_CAT_PENDING;
    if(result!=SD_CAT_OK)return cached_finish(r,SD_CAT_IO);
    if(!equal(header,p->snapshot.header,64)) {p->catalog->valid=false;return cached_finish(r,SD_CAT_CHANGED);}
    *p->out=r->cache->page;p->result=SD_CAT_OK;p->phase=P_FINISHED;r->result=SD_CAT_OK;
    return SD_CAT_OK;
}
static bool decode_ctl_entry(const uint8_t *buf,uint32_t games,sd_ctl_entry *out) {
    uint32_t gidx=u32(buf);
    uint8_t sc_cnt=buf[4],def_sc=buf[5],rad_cnt=buf[6],mac_len=buf[7];
    if(gidx>=games || sc_cnt<1u || sc_cnt>2u || def_sc>=sc_cnt || rad_cnt>8u || mac_len>4u) return false;
    if(!zero(buf+240,16)) return false;
    *out=(sd_ctl_entry){0};
    out->game_index=gidx;out->scheme_count=sc_cnt;out->default_scheme=def_sc;
    out->radial_count=rad_cnt;out->macro_len=mac_len;
    for(unsigned s=0;s<sc_cnt;s++) {
        unsigned off=8u+s*52u;
        for(unsigned k=0;k<11u;k++) out->schemes[s].name[k]=(char)buf[off+k];
        out->schemes[s].name[11]='\0';
        for(unsigned b=0;b<10u;b++) {
            const uint8_t *bp=buf+off+12u+b*4u;
            out->schemes[s].bindings[b]=(sd_ctl_bind){bp[0],bp[1],bp[2],bp[3]};
        }
    }
    for(unsigned l=0;l<4u;l++) {
        const uint8_t *lp=buf+112u+l*4u;
        out->layer_binds[l]=(sd_ctl_bind){lp[0],lp[1],lp[2],lp[3]};
    }
    for(unsigned m=0;m<mac_len;m++) {
        const uint8_t *mp=buf+128u+m*4u;
        if(mp[0]>=40u) return false;
        out->macro[m]=(sd_ctl_macro_step){mp[0],(uint8_t)(mp[1]&3u),mp[2],mp[3]};
    }
    for(unsigned r=0;r<rad_cnt;r++) {
        const uint8_t *rp=buf+144u+r*12u;
        out->radial[r].bind=(sd_ctl_bind){rp[0],rp[1],rp[2],rp[3]};
        for(unsigned k=0;k<7u;k++) out->radial[r].label[k]=(char)rp[4u+k];
        out->radial[r].label[7]='\0';
    }
    return true;
}
sd_catalog_result sd_catalog_find_controls(sd_catalog *c,uint32_t game_index,sd_ctl_entry *out) {
    if(!c || !out || !c->valid || !c->read) return SD_CAT_INVALID;
    if(!c->has_ctl || c->ctl_count==0u || game_index>=c->games) return SD_CAT_RANGE;
    uint32_t lo=0u,hi=c->ctl_count;uint8_t buf[256];
    while(lo<hi) {
        uint32_t mid=lo+(hi-lo)/2u;
        uint32_t off=c->ctl_offset+16u+mid*(uint32_t)c->ctl_stride;
        if(!read_at(c,off,buf,256u)) return SD_CAT_IO;
        uint32_t cur=u32(buf);
        if(cur==game_index) {
            uint8_t h[64];
            if(!read_at(c,0,h,64u)) return SD_CAT_IO;
            if(!equal(h,c->header,64u)) {c->valid=false;return SD_CAT_CHANGED;}
            return decode_ctl_entry(buf,c->games,out)?SD_CAT_OK:SD_CAT_INVALID;
        }
        if(cur<game_index) lo=mid+1u;
        else hi=mid;
    }
    return SD_CAT_RANGE;
}
