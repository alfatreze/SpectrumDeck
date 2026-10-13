/* SPDX-License-Identifier: MIT */
#include "diagnostic_input.h"
void sd_diagnostic_input_init(sd_diagnostic_input *input){
 if(input){input->type=0;input->selected=0;input->previous=0;input->armed=false;}
}
uint8_t sd_diagnostic_input_step(sd_diagnostic_input *input,sd_diagnostic_application *app,
                               uint32_t pad_key,uint32_t catalog_bytes){
 if(!input || !app)return 0;
 uint8_t count=app->state==SD_APP_READY ? app->page.count : 0;
 if(count>SD_CATALOG_PAGE_ROWS)count=0;
 if(!count)input->selected=0;
 else if(input->selected>=count)input->selected=count-1;
 uint8_t type=(uint8_t)(pad_key>>28);
 uint16_t buttons=(uint16_t)pad_key & 0x33;
 if(type!=input->type){input->type=type;input->armed=false;input->previous=buttons;}
 if(type<1 || type>3){input->armed=false;input->previous=buttons;return 0;}
 if(!input->armed){input->previous=buttons;if(!buttons)input->armed=true;return 0;}
 uint16_t pressed=buttons & (uint16_t)~input->previous;input->previous=buttons;
 if(pressed & 0x20){sd_diagnostic_application_cancel(app);input->selected=0;return SD_DIAG_INPUT_CANCEL;}
 if(pressed & 0x10){sd_diagnostic_application_mount(app,catalog_bytes);input->selected=0;return SD_DIAG_INPUT_LOAD;}
 if(count && (buttons & 3)!=3){
  if((pressed & 1) && input->selected){input->selected--;return SD_DIAG_INPUT_MOVE;}
  if((pressed & 2) && input->selected+1<count){input->selected++;return SD_DIAG_INPUT_MOVE;}
 }
 return 0;
}
