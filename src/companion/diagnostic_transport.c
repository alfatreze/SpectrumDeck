/* SPDX-License-Identifier: MIT */
#include "diagnostic_transport.h"
static bool read_reg(sd_diagnostic_transport *d,uint32_t reg,uint32_t *v) {
 return d->bus.read(d->context,reg,v);
}
static bool write_reg(sd_diagnostic_transport *d,uint32_t reg,uint32_t v) {
 return d->bus.write(d->context,reg,v);
}
bool sd_diagnostic_transport_init(sd_diagnostic_transport *d,sd_diagnostic_bus_ops bus,void *context) {
 if(!d || !bus.read || !bus.write)return false;
 *d=(sd_diagnostic_transport){.bus=bus,.context=context};
 uint32_t abi,flags;
 return read_reg(d,SD_DIAG_ABI_VERSION,&abi) && abi==SD_DIAG_ABI &&
  read_reg(d,SD_DIAG_STATUS,&flags) && (flags&SD_DIAG_IDLE) && (flags&SD_DIAG_CLOCK_CONFIGURED);
}
static bool acquire(void *context) {
 sd_diagnostic_transport *d=context;uint32_t flags;
 if(d->reserved || !read_reg(d,SD_DIAG_STATUS,&flags) || !(flags&SD_DIAG_IDLE) ||
    !(flags&SD_DIAG_READY) || !(flags&SD_DIAG_CLOCK_CONFIGURED))return false;
 if(flags&SD_DIAG_BUS_FAULT) {
  if(!write_reg(d,SD_DIAG_CONTROL,SD_DIAG_CLEAR_FAULT) || !read_reg(d,SD_DIAG_STATUS,&flags) ||
     (flags&SD_DIAG_BUS_FAULT) || !(flags&SD_DIAG_IDLE) || !(flags&SD_DIAG_READY))return false;
 }
 d->reserved=true;d->issued=false;d->idle_observed=true;d->ack_pending=false;d->ticket=0;return true;
}
static bool issue(void *context,uint16_t slot,uint32_t offset,uint32_t bytes) {
 sd_diagnostic_transport *d=context;uint32_t flags;
 if(!d->reserved || d->issued || !bytes || bytes>256 || offset>UINT32_MAX-bytes)return false;
 if(!write_reg(d,SD_DIAG_SLOT,slot) || !write_reg(d,SD_DIAG_OFFSET_LOW,offset) ||
    !write_reg(d,SD_DIAG_OFFSET_HIGH,0) || !write_reg(d,SD_DIAG_LENGTH,bytes) ||
    !read_reg(d,SD_DIAG_STATUS,&flags) || (flags&SD_DIAG_BUS_FAULT) || !(flags&SD_DIAG_READY))return false;
 if(!write_reg(d,SD_DIAG_CONTROL,SD_DIAG_SUBMIT))return false;
 // Once submit has executed, treat its lifetime as owned even if later status
 // fails or hardware rejects admission. Only observed idle permits release.
 d->issued=true;d->idle_observed=false;d->bytes=bytes;return true;
}
static sd_transfer_status status(void *context) {
 sd_diagnostic_transport *d=context;uint32_t flags,info,tag;
 sd_transfer_status invalid={.state=(sd_transfer_state)3,.error=1};
 d->idle_observed=false;
 if(d->clock_failed) {
  if(!read_reg(d,SD_DIAG_MILLISECONDS,&d->last_ms))return invalid;
  d->clock_failed=false;
 }
 if(!read_reg(d,SD_DIAG_STATUS,&flags))return invalid;
 d->idle_observed=(flags&SD_DIAG_IDLE)!=0;
 if(flags&SD_DIAG_IDLE)return (sd_transfer_status){.state=SD_TRANSFER_IDLE};
 if(!(flags&SD_DIAG_COMPLETE))return (sd_transfer_status){.state=SD_TRANSFER_BUSY};
 if(!read_reg(d,SD_DIAG_RESULT_TICKET,&tag) || !read_reg(d,SD_DIAG_RESULT_INFO,&info) || !tag)return invalid;
 if(d->ticket && d->ticket!=tag)return invalid;
 d->ticket=tag;
 if(d->ack_pending && write_reg(d,SD_DIAG_ACCESS_TICKET,tag) && write_reg(d,SD_DIAG_CONTROL,SD_DIAG_ACK))d->ack_pending=false;
 return (sd_transfer_status){.state=SD_TRANSFER_COMPLETE,.bytes=info&SD_DIAG_BYTES_MASK,
  .error=((info>>SD_DIAG_ERROR_SHIFT)&7u) || (flags&(SD_DIAG_BUS_FAULT|SD_DIAG_SUBMIT_FAILED))};
}
static bool copy(void *context,void *out,uint32_t bytes) {
 sd_diagnostic_transport *d=context;uint32_t value,flags;
 if(!d->reserved || !d->issued || !d->ticket || !out || bytes!=d->bytes || bytes>256 ||
    !write_reg(d,SD_DIAG_ACCESS_TICKET,d->ticket))return false;
 for(uint32_t i=0;i<bytes;i++) {
  if(!write_reg(d,SD_DIAG_COPY_OFFSET,i) || !read_reg(d,SD_DIAG_COPY_BYTE,&value) ||
     (value&SD_DIAG_COPY_ERROR))return false;
  ((uint8_t *)out)[i]=(uint8_t)value;
 }
 return read_reg(d,SD_DIAG_STATUS,&flags) && (flags&SD_DIAG_COMPLETE) && !(flags&SD_DIAG_BUS_FAULT);
}
static void ack(void *context) {
 sd_diagnostic_transport *d=context;
 d->ack_pending=true;
 if(d->ticket && write_reg(d,SD_DIAG_ACCESS_TICKET,d->ticket) && write_reg(d,SD_DIAG_CONTROL,SD_DIAG_ACK))d->ack_pending=false;
}
static void release(void *context) {
 sd_diagnostic_transport *d=context;
 // Coordinator calls release immediately after the authoritative idle status,
 // or after an issue that started no command. Avoid another fallible bus read.
 if(!d->issued || d->idle_observed) {
  d->reserved=false;d->issued=false;d->ack_pending=false;
 }
}
static uint32_t now_ms(void *context) {
 sd_diagnostic_transport *d=context;uint32_t value;
 d->clock_failed=!read_reg(d,SD_DIAG_MILLISECONDS,&value);
 if(!d->clock_failed)d->last_ms=value;
 return d->last_ms;
}
sd_catalog_transport_ops sd_diagnostic_transport_callbacks(void) {
 return (sd_catalog_transport_ops){acquire,issue,status,copy,ack,release,now_ms};
}
