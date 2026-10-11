#include "controls_launch.h"
static bool equal(const uint8_t *a,const uint8_t *b,size_t n) { while(n--) if(*a++!=*b++) return false; return true; }
static uint16_t u16(const uint8_t *p) { return (uint16_t)(p[0] | (uint16_t)p[1]<<8); }
static uint32_t u32(const uint8_t *p) { return p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24; }
static uint64_t u64(const uint8_t *p) { return u32(p) | (uint64_t)u32(p+4)<<32; }
static unsigned pop(uint64_t v) { unsigned n=0; while(v) { v &= v-1; n++; } return n; }
static bool targets(uint64_t k, uint8_t j) { return !(k>>40) && pop(k)<=8 && j<32 && (k || j); }
static uint32_t crc(const uint8_t *p, uint32_t n) {
    uint32_t c=0xffffffff;
    for(uint32_t i=0;i<n;i++) {
        c ^= (i>=12 && i<16) ? 0 : p[i];
        for(unsigned b=0;b<8;b++) c=(c>>1)^((0u-(c&1))&0xedb88320u);
    }
    return c^0xffffffff;
}
static bool utf8(const uint8_t *p, unsigned n) {
    for(unsigned i=0;i<n;) {
        uint32_t c=p[i++]; unsigned continuation;
        if(!c) return false;
        if(c<128) continue;
        if(c>=0xc2 && c<=0xdf) { c &= 31; continuation=1; }
        else if(c>=0xe0 && c<=0xef) { c &= 15; continuation=2; }
        else if(c>=0xf0 && c<=0xf4) { c &= 7; continuation=3; }
        else return false;
        unsigned count=continuation;
        if(i+count>n) return false;
        while(continuation--) { uint8_t b=p[i++]; if((b&0xc0)!=0x80) return false; c=(c<<6)|(b&63); }
        if((count==1 && c<128)||(count==2 && c<2048)||(count==3 && c<65536)||c>0x10ffff||(c>=0xd800&&c<=0xdfff)) return false;
    }
    return true;
}
static bool text(const uint8_t *pool, uint16_t n, uint16_t off, unsigned limit, bool identifier) {
    if(off>=n || !pool[off] || pool[off]>limit || (uint32_t)off+1+pool[off]>n) return false;
    if(!utf8(pool+off+1,pool[off])) return false;
    if(identifier) for(unsigned i=1;i<=pool[off];i++) {
        uint8_t c=pool[off+i];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='-')) return false;
    }
    return true;
}
static bool equal_text(const uint8_t *pool, uint16_t a, uint16_t b) {
    return pool[a]==pool[b] && equal(pool+a+1,pool+b+1,pool[a]);
}
static bool interned(const uint8_t *pool, uint16_t n, uint16_t off, uint16_t *cursor) {
    /* Exactly the desktop compiler's first-occurrence string interning. */
    for(uint16_t i=0;i<*cursor;i=(uint16_t)(i+1+pool[i]))
        if(equal_text(pool,i,off)) return i==off;
    if(off!=*cursor || (uint32_t)off+1+pool[off]>n) return false;
    *cursor=(uint16_t)(off+1+pool[off]); return true;
}
bool sd_control_get_action(const sd_controls_launch *v,uint16_t i,sd_control_action *a) {
    if(!v || v->kind!=1 || !a || i>=v->actions) return false;
    const uint8_t *p=v->bytes+64+24u*i;
    a->behavior=p[4];a->joystick=p[5];a->frames=u16(p+6);a->first_step=u16(p+8);a->steps=u16(p+10);a->keys=u64(p+12); return true;
}
bool sd_control_get_binding(const sd_controls_launch *v,uint16_t i,sd_control_binding *b) {
    if(!v || v->kind!=1 || !b || i>=v->bindings) return false;
    const uint8_t *p=v->bytes+64+24u*v->actions+8u*i;
    b->buttons=u16(p);b->layer=p[2];b->action=p[3]; return true;
}
bool sd_control_get_step(const sd_controls_launch *v,uint16_t i,sd_control_step *s) {
    if(!v || v->kind!=1 || !s || i>=v->steps) return false;
    const uint8_t *p=v->bytes+64+24u*v->actions+8u*v->bindings+16u*i;
    s->keys=u64(p);s->joystick=p[8];s->frames=u16(p+10); return true;
}
bool sd_launch_get_op(const sd_controls_launch *v,uint16_t i,sd_launch_op *o) {
    if(!v || v->kind!=2 || !o || i>=v->steps) return false;
    const uint8_t *p=v->bytes+96+16u*i;
    o->opcode=p[0];o->argument=u16(p+2);o->timeout_frames=u32(p+4);o->keys=u64(p+8);return true;
}
static bool controls(sd_controls_launch *v) {
    const uint8_t *p=v->bytes; uint16_t flags=u16(p+48),escape=u16(p+60);
    v->actions=u16(p+50);v->bindings=u16(p+52);v->steps=u16(p+54);v->text_bytes=u16(p+62);
    if(flags>1 || !v->actions || v->actions>32 || v->bindings>32 || v->steps>512 || p[56]>3 || p[57]<1 || p[57]>8 || p[58]<18 || p[58]>120 || p[59]) return false;
    if(!escape || escape>=4096 || !(pop(escape)==1 || escape==3072)) return false;
    if(flags) for(unsigned i=16;i<48;i++) if(p[i]) return false;
    uint32_t base=64+24u*v->actions+8u*v->bindings+16u*v->steps;
    if(base+v->text_bytes!=v->length) return false;
    const uint8_t *pool=p+base;
    if(!text(pool,v->text_bytes,0,64,true)) return false;
    uint16_t name=(uint16_t)(1+pool[0]);
    if(!text(pool,v->text_bytes,name,64,false)) return false;
    uint16_t cursor=(uint16_t)(name+1+pool[name]),next=0;
    for(uint16_t i=0;i<v->actions;i++) {
        const uint8_t *r=p+64+24u*i;sd_control_action a;
        sd_control_get_action(v,i,&a);
        uint16_t id=u16(r),label=u16(r+2);
        if(!text(pool,v->text_bytes,id,32,true)||!text(pool,v->text_bytes,label,32,false)||!interned(pool,v->text_bytes,id,&cursor)||!interned(pool,v->text_bytes,label,&cursor)) return false;
        for(uint16_t j=0;j<i;j++) if(equal_text(pool,id,u16(p+64+24u*j))) return false;
        if(a.behavior>3 || !a.frames || a.frames>120 || !targets(a.keys,a.joystick) || (p[56]==0 && a.joystick) || a.first_step!=next || a.steps>16 || (uint32_t)next+a.steps>v->steps || (a.steps!=0)!=(a.behavior==3) || u32(r+20)) return false;
        unsigned duration=0;
        for(uint16_t j=next;j<next+a.steps;j++) {
            const uint8_t *rstep=p+64+24u*v->actions+8u*v->bindings+16u*j;sd_control_step step;
            sd_control_get_step(v,j,&step);
            if(!targets(step.keys,step.joystick)||(!p[56]&&step.joystick)||!step.frames||step.frames>120||rstep[9]||u32(rstep+12)) return false;
            duration+=step.frames;
        }
        if(duration>600) return false;
        next=(uint16_t)(next+a.steps);
    }
    if(next!=v->steps || cursor!=v->text_bytes) return false;
    for(uint16_t i=0;i<v->bindings;i++) {
        sd_control_binding b;sd_control_get_binding(v,i,&b);
        const uint8_t *r=p+64+24u*v->actions+8u*i;
        if(!b.buttons || b.buttons>=4096 || pop(b.buttons)>3 || b.layer>=p[57] || b.action>=v->actions || (b.buttons&escape)==escape || u32(r+4)) return false;
        for(uint16_t j=0;j<i;j++) {sd_control_binding previous;sd_control_get_binding(v,j,&previous);if(previous.buttons==b.buttons && previous.layer==b.layer) return false;}
    }
    return true;
}
static bool recipe(sd_controls_launch *v) {
    const uint8_t *p=v->bytes;v->steps=u16(p+82);uint32_t limit=u32(p+84);
    if(p[80]>2 || p[81]>6 || !v->steps || v->steps>64 || !limit || limit>36000 || u32(p+88) || u32(p+92) || 96+16u*v->steps!=v->length) return false;
    for(uint16_t i=0;i<v->steps;i++) {
        sd_launch_op o;sd_launch_get_op(v,i,&o);const uint8_t *r=p+96+16u*i;
        bool command=o.opcode<=3 || o.opcode==8 || o.opcode==9 || o.opcode==10;
        if(o.opcode>12 || r[1] || o.keys>>40 || pop(o.keys)>8 || (o.keys!=0)!=(o.opcode==4 || o.opcode==5)) return false;
        if(command || o.opcode==7) {if(!o.timeout_frames || o.timeout_frames>limit) return false;}
        else if(o.timeout_frames) return false;
        if(o.opcode==6) {if(!o.argument || o.argument>limit) return false;}
        else if(o.opcode==7) {if(o.argument>2) return false;}
        else if(o.opcode==10) {if(o.argument>15) return false;}
        else if(o.opcode==12) {if(!o.argument || o.argument>255) return false;}
        else if(o.argument) return false;
        if(o.opcode>=11 && i+1!=v->steps) return false;
        if(o.opcode==2 && p[81]!=2 && p[81]!=3) return false;
    }
    return p[96+16u*(v->steps-1)]>=11;
}
bool sd_controls_launch_open(sd_controls_launch *out,const void *buffer,size_t n) {
    if(!out) return false;
    *out=(sd_controls_launch){0};
    if(!buffer || n<64 || n>16384) return false;
    const uint8_t *p=buffer;sd_controls_launch v={0};v.bytes=p;v.length=(uint32_t)n;
    if(u16(p+4)!=1 || u32(p+8)!=n || u32(p+12)!=crc(p,(uint32_t)n)) return false;
    if(equal(p,(const uint8_t *)"SDCP",4) && u16(p+6)==64) {v.kind=1;if(!controls(&v)) return false;}
    else if(equal(p,(const uint8_t *)"SDLR",4) && n>=96 && n<=4096 && u16(p+6)==96) {v.kind=2;if(!recipe(&v)) return false;}
    else return false;
    *out=v;return true;
}
