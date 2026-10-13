/* SPDX-License-Identifier: MIT */
#include "diagnostic_metadata_catalog_loop.h"
sd_diagnostic_loop_result sd_diagnostic_metadata_catalog_loop_step(sd_diagnostic_catalog_loop *loop,sd_diagnostic_metadata_recovery *recovery,uint32_t budget,uint32_t ticket,uint32_t delivered,bool *metadata_ok){
 if(metadata_ok)*metadata_ok=false;
 if(!loop || !recovery || !recovery->application || loop->application!=recovery->application)
  return (sd_diagnostic_loop_result){.presentation=SD_PRESENT_INVALID};
 bool available=recovery->available;uint32_t epoch=recovery->epoch;
 bool ok=sd_diagnostic_metadata_recovery_observe(recovery);
 if(metadata_ok)*metadata_ok=ok;
 if(!ok || !recovery->available || !available || epoch!=recovery->epoch){
  loop->input.armed=false;loop->input.previous=0;
 }
 return sd_diagnostic_catalog_loop_step(loop,recovery->file_bytes,budget,ticket,delivered);
}
