#include "native_ioctl_service.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
_Static_assert(SD_NATIVE_SIZE==0x00 && SD_NATIVE_OFFSET_HI==0x04 && SD_NATIVE_OFFSET_LO==0x08 &&
 SD_NATIVE_SLOT==0x0c && SD_NATIVE_DOWNLOAD==0x10 && SD_NATIVE_COMPLETE==0x20 &&
 SD_NATIVE_ERROR_INDEX==0x24,"existing native IOCTL offsets drifted");
typedef struct {
 sd_native_ioctl_request expected;
 uint32_t regs[10],calls,fail_at,ticks,issued_at,acked_at,issues,releases,ui_steps;
 bool claimed,complete,download,ack_wait,allow_claim,allow_finish,allow_clear,allow_release,fail_hit,invalid_read,invalid_error;
 uint8_t remote_error;
} model;
static bool call(model *m){m->calls++;if(m->calls==m->fail_at){m->fail_hit=true;return false;}return true;}
static bool claim(void *ctx){
 model *m=ctx;if(!call(m) || !m->allow_claim)return false;
 assert(!m->claimed && !m->download && !m->complete && !m->ack_wait);
 m->claimed=true;return true;
}
static bool release(void *ctx){
 model *m=ctx;
 if(!call(m) || !m->allow_release)return false;
 assert(m->claimed);
 assert(!m->download && !m->complete && !m->ack_wait && "released before native completion drained");
 m->claimed=false;m->releases++;return true;
}
static bool read_reg(void *ctx,uint32_t at,uint32_t *value){
 model *m=ctx;assert(m->claimed);if(!call(m))return false;
 if(m->invalid_read){*value=UINT32_MAX;m->invalid_read=false;return true;}
 if(at==SD_NATIVE_ERROR_INDEX && m->invalid_error){*value=8;m->invalid_error=false;return true;}
 assert(at==SD_NATIVE_COMPLETE || at==SD_NATIVE_ERROR_INDEX);
 *value=at==SD_NATIVE_COMPLETE?m->complete:m->remote_error;return true;
}
static bool write_reg(void *ctx,uint32_t at,uint32_t value){
 model *m=ctx;assert(m->claimed);if(!call(m))return false;
 assert(!(at&3) && at<=SD_NATIVE_ERROR_INDEX);
 if(at==SD_NATIVE_DOWNLOAD){
  if(value){
   assert(!m->download && !m->complete && !m->ack_wait && m->issues==0);
   assert(m->regs[SD_NATIVE_COMPLETE/4]==0);
   assert(m->regs[SD_NATIVE_SIZE/4]==m->expected.bytes);
   assert(m->regs[SD_NATIVE_OFFSET_HI/4]==(uint32_t)(m->expected.offset>>32));
   assert(m->regs[SD_NATIVE_OFFSET_LO/4]==(m->expected.filename?UINT32_MAX:(uint32_t)m->expected.offset));
   assert(m->regs[SD_NATIVE_SLOT/4]==m->expected.slot);
   assert(m->regs[SD_NATIVE_ERROR_INDEX/4]==m->expected.index);
   m->download=true;m->issues++;m->issued_at=m->ticks;
  }else{assert(m->complete);m->download=false;}
 }else if(at==SD_NATIVE_COMPLETE && value){
  assert(!m->download && m->complete);m->ack_wait=true;m->acked_at=m->ticks;
 }
 m->regs[at/4]=value;return true;
}
static const sd_native_ioctl_ops ops={claim,release,read_reg,write_reg};
static void setup(sd_native_ioctl_service *s,model *m,sd_native_ioctl_request r){
 *m=(model){.expected=r,.allow_claim=true,.allow_finish=true,.allow_clear=true,.allow_release=true};
 assert(sd_native_ioctl_init(s,ops,m));
 assert(sd_native_ioctl_begin(s,r,0,10000));assert(m->calls==0);
 assert(!sd_native_ioctl_begin(s,r,0,10000));
}
static void tick(model *m){
 m->ticks++;
 if(m->download && m->allow_finish && m->ticks-m->issued_at>=5)m->complete=true;
 if(m->ack_wait && m->allow_clear && m->ticks-m->acked_at>=4){m->complete=false;m->ack_wait=false;}
}
static sd_native_ioctl_result step(sd_native_ioctl_service *s,model *m,uint32_t now,uint32_t budget){
 uint32_t calls=m->calls;sd_native_ioctl_result r=sd_native_ioctl_step(s,now,budget);
 assert(m->calls-calls<=(budget<8?budget:8));
 // Represents the scheduler regaining control, including failed/incomplete I/O.
 m->ui_steps++;tick(m);return r;
}
static unsigned finish(sd_native_ioctl_service *s,model *m,uint32_t budget){
 unsigned n=0;
 while(s->result==SD_NATIVE_PENDING){assert(n++<1000);step(s,m,m->ticks,budget);}
 assert(!s->owned && !m->claimed && !s->issued);
 unsigned calls=m->calls;step(s,m,m->ticks,8);assert(m->calls==calls);return n;
}
int main(void){
 sd_native_ioctl_request request={.offset=UINT64_C(0x1234fffffffa),.bytes=1025,.slot=1,.index=0x81};
 sd_native_ioctl_service s;model m;
 setup(&s,&m,request);unsigned baseline_steps=finish(&s,&m,1),baseline_calls=m.calls;
 assert(s.result==SD_NATIVE_OK && m.issues==1 && m.releases==1);
 for(unsigned budget=1;budget<=9;budget++){
  setup(&s,&m,request);finish(&s,&m,budget);assert(s.result==SD_NATIVE_OK && m.issues==1);
 }
 // Every fallible callback can fail once: same phase retries, no duplicate issue.
 for(unsigned failure=1;failure<=baseline_calls;failure++){
  setup(&s,&m,request);m.fail_at=failure;finish(&s,&m,1);
  assert(m.fail_hit && s.result==SD_NATIVE_OK && m.issues==1 && m.releases==1);
 }
 for(unsigned cancel_at=0;cancel_at<baseline_steps;cancel_at++){
  setup(&s,&m,request);
  for(unsigned i=0;i<cancel_at;i++)step(&s,&m,m.ticks,1);
  sd_native_ioctl_cancel(&s);finish(&s,&m,1);assert(s.result==SD_NATIVE_CANCELED && m.issues<=1);
 }
 setup(&s,&m,request);unsigned before=m.calls;
 sd_native_ioctl_cancel(&s);assert(step(&s,&m,0,0)==SD_NATIVE_PENDING && m.calls==before);
 finish(&s,&m,8);assert(s.result==SD_NATIVE_CANCELED && m.issues==0 && m.releases==0);
 // Cancel cannot free occupied hardware even while completion reads fail.
 setup(&s,&m,request);m.allow_finish=false;
 while(!s.issued)step(&s,&m,0,1);
 sd_native_ioctl_cancel(&s);
 for(unsigned i=0;i<40;i++){
  m.fail_at=m.calls+1;step(&s,&m,0,8);
  assert(s.owned && m.claimed && !m.releases && s.result==SD_NATIVE_PENDING);
 }
 m.fail_at=0;m.allow_finish=true;m.allow_clear=false;
 while(!m.ack_wait)step(&s,&m,0,1);
 for(unsigned i=0;i<30;i++){
  step(&s,&m,0,8);assert(s.owned && !m.releases);
 }
 m.allow_clear=true;finish(&s,&m,8);assert(s.result==SD_NATIVE_CANCELED);
 setup(&s,&m,request);m.allow_claim=false;
 for(unsigned i=0;i<20;i++)step(&s,&m,0,8);
 assert(m.issues==0 && m.releases==0 && !s.owned);sd_native_ioctl_cancel(&s);finish(&s,&m,1);
 setup(&s,&m,request);m.allow_release=false;
 for(unsigned i=0;i<100;i++)step(&s,&m,0,8);
 assert(s.owned && m.claimed && !m.releases && s.result==SD_NATIVE_PENDING);
 m.allow_release=true;finish(&s,&m,8);assert(s.result==SD_NATIVE_OK);
 // Wrap-safe timeout after issue requests drain, never synthetic hardware abort.
 setup(&s,&m,request);s.started_ms=UINT32_MAX-4;s.timeout_ms=10;m.allow_finish=false;
 while(!s.issued)step(&s,&m,UINT32_MAX-2,1);
 step(&s,&m,6,8);assert(s.abort_result==SD_NATIVE_TIMEOUT && s.owned && !m.releases);
 m.allow_finish=true;finish(&s,&m,1);assert(s.result==SD_NATIVE_TIMEOUT);
 setup(&s,&m,request);s.timeout_ms=1;step(&s,&m,1,8);
 assert(s.result==SD_NATIVE_TIMEOUT && !m.calls && !m.issues);
 setup(&s,&m,request);m.remote_error=3;finish(&s,&m,8);
 assert(s.result==SD_NATIVE_REMOTE_ERROR && s.remote_error==3);
 setup(&s,&m,request);m.remote_error=3;m.invalid_error=true;finish(&s,&m,8);
 assert(s.result==SD_NATIVE_REMOTE_ERROR && s.remote_error==3);
 setup(&s,&m,request);m.invalid_read=true;finish(&s,&m,8);assert(s.result==SD_NATIVE_OK);
 // Reuse terminal service without reinitialization; completion ACK register
 // remains high from the previous transaction until the new staging sequence.
 m.expected=request;m.issues=0;
 before=m.calls;assert(sd_native_ioctl_begin(&s,request,m.ticks,10000));assert(m.calls==before);
 finish(&s,&m,8);assert(s.result==SD_NATIVE_OK && m.issues==1 && m.releases==2);
 sd_native_ioctl_request zero={.slot=0x200,.bytes=0,.index=0};
 setup(&s,&m,zero);finish(&s,&m,8);assert(s.result==SD_NATIVE_OK);
 zero.filename=true;setup(&s,&m,zero);finish(&s,&m,8);assert(s.result==SD_NATIVE_OK);
 assert(sd_native_ioctl_init(&s,ops,&m));
 zero.filename=false;zero.offset=UINT32_MAX;assert(!sd_native_ioctl_begin(&s,zero,0,1));
 zero.offset=UINT64_C(1)<<48;assert(!sd_native_ioctl_begin(&s,zero,0,1));
 zero.offset=(UINT64_C(1)<<48)-1;zero.bytes=2;assert(!sd_native_ioctl_begin(&s,zero,0,1));
 zero=(sd_native_ioctl_request){.filename=true,.bytes=1};assert(!sd_native_ioctl_begin(&s,zero,0,1));
 zero=(sd_native_ioctl_request){0};assert(!sd_native_ioctl_begin(&s,zero,0,0));
 assert(!sd_native_ioctl_begin(&s,zero,0,UINT32_MAX));
 assert(!sd_native_ioctl_init(0,ops,&m));
 printf("PASS bounded native IOCTL: <=8 callbacks/step, %u fallible callback failures, %u cancel boundaries, request/descriptor/error/ACK/clear, blocked claim/release, delayed drain/read failures, rollover timeout, zero/filename/range guards; UI regains control\n",baseline_calls,baseline_steps);
}
