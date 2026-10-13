/* SPDX-License-Identifier: MIT */
#include "diagnostic_presentation.h"
bool sd_diagnostic_presentation_init(sd_diagnostic_presentation *p,sd_diagnostic_bus_ops ops,void *context){
 if(!p || !ops.read || !ops.write)return false;
 uint32_t abi,flags;
 if(!ops.read(context,SD_PRESENT_ABI,&abi) || abi!=SD_PRESENT_VERSION ||
    !ops.read(context,SD_PRESENT_FLAGS,&flags) || !(flags&SD_PRESENT_CONFIGURED) || (flags&SD_PRESENT_FAULT))return false;
 *p=(sd_diagnostic_presentation){ops,context};return true;
}
bool sd_diagnostic_presentation_pad(sd_diagnostic_presentation *p,uint32_t *out){
 if(!p || !out)return false;
 uint32_t value;if(!p->bus.read(p->context,SD_PRESENT_PAD,&value))return false;
 *out=value;return true;
}
sd_presentation_result sd_diagnostic_presentation_publish(sd_diagnostic_presentation *p,
 uint8_t state,uint8_t error,uint32_t ticket,uint32_t bytes,uint8_t rows,uint8_t selected){
 if(!p || state>6 || bytes>65535 || rows>5 || (rows?selected>=rows:selected!=0))return SD_PRESENT_INVALID;
 uint32_t flags;
 if(!p->bus.read(p->context,SD_PRESENT_FLAGS,&flags) || !(flags&SD_PRESENT_CONFIGURED) || (flags&SD_PRESENT_FAULT))return SD_PRESENT_IO;
 if(!(flags&SD_PRESENT_READY))return SD_PRESENT_PENDING;
 if(!p->bus.write(p->context,SD_PRESENT_STATE_ERROR,((uint32_t)error<<8)|state) ||
    !p->bus.write(p->context,SD_PRESENT_TICKET,ticket) ||
    !p->bus.write(p->context,SD_PRESENT_GEOMETRY,((uint32_t)selected<<24)|((uint32_t)rows<<16)|bytes) ||
    !p->bus.write(p->context,SD_PRESENT_PUBLISH,1))return SD_PRESENT_IO;
 return SD_PRESENT_OK;
}
