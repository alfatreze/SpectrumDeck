/* SPDX-License-Identifier: MIT */
#include "diagnostic_metadata_recovery.h"
bool sd_diagnostic_metadata_recovery_init(sd_diagnostic_metadata_recovery *r,sd_diagnostic_application *a,sd_diagnostic_bus_ops bus,void *context){
 sd_diagnostic_metadata m;
 if(!r || !a || !a->transport || !sd_diagnostic_metadata_init(&m,bus,context))return false;
 *r=(sd_diagnostic_metadata_recovery){.application=a,.metadata=m};return true;
}
bool sd_diagnostic_metadata_recovery_observe(sd_diagnostic_metadata_recovery *r){
 if(!r || !r->application)return false;
 sd_diagnostic_metadata_snapshot s;
 bool ok=sd_diagnostic_metadata_read(&r->metadata,&s);
 if(!ok){
  if(!r->read_failed)sd_diagnostic_application_cancel(r->application);
  r->read_failed=true;r->have_epoch=false;r->available=false;r->file_bytes=0;
 }else{
  bool usable=(s.flags & (SD_METADATA_CONFIGURED|SD_METADATA_RESOLVED|SD_METADATA_PRESENT|SD_METADATA_DUPLICATE))==
              (SD_METADATA_CONFIGURED|SD_METADATA_RESOLVED|SD_METADATA_PRESENT) && s.bytes>=64 && s.bytes<=UINT32_MAX;
  if(!r->have_epoch || r->epoch!=s.epoch){
   if(usable)sd_diagnostic_application_mount(r->application,(uint32_t)s.bytes);
   else sd_diagnostic_application_cancel(r->application);
  }
  r->have_epoch=true;r->epoch=s.epoch;r->available=usable;r->file_bytes=usable?(uint32_t)s.bytes:0;r->read_failed=false;
 }
 return ok;
}
bool sd_diagnostic_metadata_recovery_step(sd_diagnostic_metadata_recovery *r,uint32_t budget){
 if(!r || !r->application)return false;
 bool ok=sd_diagnostic_metadata_recovery_observe(r);
 sd_diagnostic_application_step(r->application,budget);return ok;
}
