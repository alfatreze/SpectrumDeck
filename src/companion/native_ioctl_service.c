/* SPDX-License-Identifier: MIT */
#include "native_ioctl_service.h"
enum { N_IDLE,N_CLAIM,N_CLEAR_ACK,N_SIZE,N_HI,N_LO,N_SLOT,N_INDEX,N_CHECK_CLEAR,
 N_ISSUE,N_WAIT,N_ERROR,N_LOWER,N_ACK,N_DRAIN,N_RELEASE,N_DONE };
bool sd_native_ioctl_init(sd_native_ioctl_service *s,sd_native_ioctl_ops ops,void *context){
 if(!s || !ops.claim || !ops.release || !ops.read || !ops.write)return false;
 *s=(sd_native_ioctl_service){.ops=ops,.context=context,.result=SD_NATIVE_IDLE};return true;
}
bool sd_native_ioctl_begin(sd_native_ioctl_service *s,sd_native_ioctl_request r,uint32_t now,uint32_t timeout){
 const uint64_t limit=UINT64_C(1)<<48;
 if(!s || !s->ops.claim || s->owned || (s->phase!=N_IDLE && s->phase!=N_DONE) ||
    !timeout || timeout>INT32_MAX || r.offset>=limit || r.bytes>limit-r.offset ||
    (r.filename?(r.offset!=0 || r.bytes!=0):(uint32_t)r.offset==UINT32_MAX))return false;
 s->request=r;s->started_ms=now;s->timeout_ms=timeout;s->result=SD_NATIVE_PENDING;
 s->abort_result=SD_NATIVE_IDLE;s->phase=N_CLAIM;s->remote_error=0;s->issued=false;s->io_failed=false;return true;
}
void sd_native_ioctl_cancel(sd_native_ioctl_service *s){
 if(s && s->result==SD_NATIVE_PENDING && s->abort_result==SD_NATIVE_IDLE)s->abort_result=SD_NATIVE_CANCELED;
}
static bool write_reg(sd_native_ioctl_service *s,uint32_t at,uint32_t value){
 bool ok=s->ops.write(s->context,at,value);s->io_failed=!ok;return ok;
}
static bool read_reg(sd_native_ioctl_service *s,uint32_t at,uint32_t *value){
 bool ok=s->ops.read(s->context,at,value);s->io_failed=!ok;return ok;
}
sd_native_ioctl_result sd_native_ioctl_step(sd_native_ioctl_service *s,uint32_t now,uint32_t budget){
 if(!s)return SD_NATIVE_IDLE;
 if(s->result!=SD_NATIVE_PENDING || !budget)return s->result;
 if(s->abort_result==SD_NATIVE_IDLE && (uint32_t)(now-s->started_ms)>=s->timeout_ms)
  s->abort_result=SD_NATIVE_TIMEOUT;
 if(budget>SD_NATIVE_STEP_MAX)budget=SD_NATIVE_STEP_MAX;
 for(uint32_t i=0;i<budget;i++){
  if(s->abort_result!=SD_NATIVE_IDLE && !s->issued){
   if(!s->owned){s->result=s->abort_result;s->phase=N_DONE;break;}
   s->phase=N_RELEASE;
  }
  uint32_t v=0;
  switch(s->phase){
   case N_CLAIM:
    if(!s->ops.claim(s->context))return s->result;
    s->owned=true;s->phase=N_CLEAR_ACK;break;
   case N_CLEAR_ACK:if(!write_reg(s,SD_NATIVE_COMPLETE,0))return s->result;s->phase=N_SIZE;break;
   case N_SIZE:if(!write_reg(s,SD_NATIVE_SIZE,s->request.bytes))return s->result;s->phase=N_HI;break;
   case N_HI:if(!write_reg(s,SD_NATIVE_OFFSET_HI,(uint32_t)(s->request.offset>>32)))return s->result;s->phase=N_LO;break;
   case N_LO:if(!write_reg(s,SD_NATIVE_OFFSET_LO,s->request.filename?UINT32_MAX:(uint32_t)s->request.offset))return s->result;s->phase=N_SLOT;break;
   case N_SLOT:if(!write_reg(s,SD_NATIVE_SLOT,s->request.slot))return s->result;s->phase=N_INDEX;break;
   case N_INDEX:if(!write_reg(s,SD_NATIVE_ERROR_INDEX,s->request.index))return s->result;s->phase=N_CHECK_CLEAR;break;
   case N_CHECK_CLEAR:
    if(!read_reg(s,SD_NATIVE_COMPLETE,&v))return s->result;
    if(v>1){s->io_failed=true;return s->result;}
    if(v)return s->result;
    s->phase=N_ISSUE;break;
   case N_ISSUE:
    if(!write_reg(s,SD_NATIVE_DOWNLOAD,1))return s->result;
    s->issued=true;s->phase=N_WAIT;break;
   case N_WAIT:
    if(!read_reg(s,SD_NATIVE_COMPLETE,&v))return s->result;
    if(v>1){s->io_failed=true;return s->result;}
    if(!v)return s->result;
    s->phase=N_ERROR;break;
   case N_ERROR:
    if(!read_reg(s,SD_NATIVE_ERROR_INDEX,&v))return s->result;
    if(v>7){s->io_failed=true;return s->result;}
    s->remote_error=(uint8_t)v;s->phase=N_LOWER;break;
   case N_LOWER:if(!write_reg(s,SD_NATIVE_DOWNLOAD,0))return s->result;s->phase=N_ACK;break;
   case N_ACK:if(!write_reg(s,SD_NATIVE_COMPLETE,1))return s->result;s->phase=N_DRAIN;break;
   case N_DRAIN:
    if(!read_reg(s,SD_NATIVE_COMPLETE,&v))return s->result;
    if(v>1){s->io_failed=true;return s->result;}
    if(v)return s->result;
    s->phase=N_RELEASE;break;
   case N_RELEASE:
    if(!s->ops.release(s->context))return s->result;
    s->owned=false;s->issued=false;
    s->result=s->abort_result!=SD_NATIVE_IDLE?s->abort_result:s->remote_error?SD_NATIVE_REMOTE_ERROR:SD_NATIVE_OK;
    s->phase=N_DONE;return s->result;
   default:return s->result;
  }
 }
 return s->result;
}
