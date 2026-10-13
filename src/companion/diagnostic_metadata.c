/* SPDX-License-Identifier: MIT */
#include "diagnostic_metadata.h"
bool sd_diagnostic_metadata_init(sd_diagnostic_metadata *m,sd_diagnostic_bus_ops bus,void *context){
 uint32_t version;
 if(!m || !bus.read || !bus.read(context,SD_METADATA_ABI,&version) || version!=SD_METADATA_VERSION)return false;
 *m=(sd_diagnostic_metadata){bus,context};return true;
}
bool sd_diagnostic_metadata_read(sd_diagnostic_metadata *m,sd_diagnostic_metadata_snapshot *out){
 uint32_t flags,epoch,lo,hi;
 if(!m || !out || !m->bus.read ||
    !m->bus.read(m->context,SD_METADATA_FLAGS,&flags) ||
    !m->bus.read(m->context,SD_METADATA_EPOCH,&epoch) ||
    !m->bus.read(m->context,SD_METADATA_SIZE_LO,&lo) ||
    !m->bus.read(m->context,SD_METADATA_SIZE_HI,&hi) || flags>15 || hi>65535)return false;
 *out=(sd_diagnostic_metadata_snapshot){epoch,flags,((uint64_t)hi<<32)|lo};return true;
}
