/* SPDX-License-Identifier: MIT */
#include "catalog_transport.h"
enum { T_IDLE,T_ACQUIRE,T_WAIT,T_ACK,T_RESULT,T_DISABLED };
bool sd_catalog_transport_init(sd_catalog_transport *t,sd_catalog_transport_ops ops,void *context,
                               uint16_t slot,uint32_t timeout) {
 *t=(sd_catalog_transport){.ops=ops,.context=context,.slot=slot,.timeout_ms=timeout};
 bool valid=timeout && timeout<=0x7fffffffu && ops.acquire && ops.issue && ops.status &&
        ops.copy && ops.ack && ops.release && ops.now_ms;
 if(!valid)t->phase=T_DISABLED;return valid;
}
bool sd_catalog_transport_ready(const sd_catalog_transport *t) {return t->phase==T_IDLE;}
static void release(sd_catalog_transport *t) {
 if(t->owned) {t->ops.release(t->context);t->owned=false;}
 t->phase=t->abandoned?T_IDLE:T_RESULT;
}
void sd_catalog_transport_cancel(sd_catalog_transport *t) {
 if(t->phase==T_IDLE)return;
 t->abandoned=true;t->result=SD_CAT_CANCELED;
 if(t->phase==T_ACQUIRE || t->phase==T_RESULT)t->phase=T_IDLE;
}
void sd_catalog_transport_service(sd_catalog_transport *t) {
 if(t->phase==T_IDLE || t->phase==T_RESULT || t->phase==T_DISABLED)return;
 if(!t->abandoned && (uint32_t)(t->ops.now_ms(t->context)-t->started_ms)>=t->timeout_ms) {
  t->abandoned=true;t->result=SD_CAT_IO;
  if(t->phase==T_ACQUIRE) {t->phase=T_IDLE;return;}
 }
 if(t->phase==T_ACQUIRE) {
  if(!t->ops.acquire(t->context))return;
  t->owned=true;
  if(!t->ops.issue(t->context,t->slot,t->offset,t->bytes)) {
   t->result=SD_CAT_IO;release(t);return;
  }
  t->phase=T_WAIT;
 }
 sd_transfer_status status=t->ops.status(t->context);
 if(status.state!=SD_TRANSFER_BUSY && status.state!=SD_TRANSFER_COMPLETE && status.state!=SD_TRANSFER_IDLE) {
  t->abandoned=true;t->result=SD_CAT_IO;return;
 }
 if(t->phase==T_WAIT) {
  if(status.state==SD_TRANSFER_BUSY)return;
  if(status.state==SD_TRANSFER_IDLE) {t->result=SD_CAT_IO;release(t);return;}
  if(!t->abandoned)t->result=SD_CAT_IO;
  if(!t->abandoned && !status.error && status.bytes==t->bytes &&
     t->ops.copy(t->context,t->payload,t->bytes))t->result=SD_CAT_OK;
  t->ops.ack(t->context);t->phase=T_ACK;
 } else if(t->phase==T_ACK && status.state==SD_TRANSFER_IDLE)release(t);
}
sd_catalog_result sd_catalog_transport_poll(void *context,uint32_t offset,void *out,uint32_t bytes) {
 sd_catalog_transport *t=context;
 if(t->phase==T_DISABLED || !out || !bytes || bytes>sizeof(t->payload) || offset>UINT32_MAX-bytes)return SD_CAT_INVALID;
 if(t->phase==T_IDLE) {
  t->offset=offset;t->bytes=bytes;t->started_ms=t->ops.now_ms(t->context);
  t->abandoned=false;t->result=SD_CAT_PENDING;t->phase=T_ACQUIRE;
 } else if(t->offset!=offset || t->bytes!=bytes)return SD_CAT_IO;
 sd_catalog_transport_service(t);
 if(t->abandoned)return t->result;
 if(t->phase!=T_RESULT)return SD_CAT_PENDING;
 sd_catalog_result result=t->result;
 if(result==SD_CAT_OK)for(uint32_t i=0;i<bytes;i++)((uint8_t *)out)[i]=t->payload[i];
 t->phase=T_IDLE;return result;
}
