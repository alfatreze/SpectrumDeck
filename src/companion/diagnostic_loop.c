/* SPDX-License-Identifier: MIT */
#include "diagnostic_loop.h"
bool sd_diagnostic_loop_init(sd_diagnostic_loop *loop,sd_diagnostic_application *app,sd_diagnostic_presentation *presentation){
 if(!loop || !app || !app->transport || !presentation || !presentation->bus.read || !presentation->bus.write)return false;
 *loop=(sd_diagnostic_loop){.application=app,.presentation=presentation};
 sd_diagnostic_input_init(&loop->input);return true;
}
static bool same(sd_diagnostic_status a,sd_diagnostic_status b){
 return a.ticket==b.ticket && a.bytes==b.bytes && a.state==b.state &&
  a.error==b.error && a.rows==b.rows && a.selected==b.selected;
}
sd_diagnostic_loop_result sd_diagnostic_loop_step(sd_diagnostic_loop *loop,uint32_t bytes,uint32_t budget,
 uint32_t ticket,uint32_t delivered){
 sd_diagnostic_loop_result result={.presentation=SD_PRESENT_INVALID};
 if(!loop)return result;
 uint32_t key;
 result.input_ok=sd_diagnostic_presentation_pad(loop->presentation,&key);
 if(result.input_ok)result.events=sd_diagnostic_input_step(&loop->input,loop->application,key,bytes);
 else {loop->input.armed=false;loop->input.previous=0;}
 sd_diagnostic_application_step(loop->application,budget);
 sd_diagnostic_application *app=loop->application;
 uint8_t rows=app->state==SD_APP_READY ? app->page.count : 0;
 if(rows>SD_CATALOG_PAGE_ROWS)rows=0;
 if(!rows)loop->input.selected=0;
 else if(loop->input.selected>=rows)loop->input.selected=rows-1;
 sd_diagnostic_status status={.ticket=ticket,.bytes=delivered,.state=(uint8_t)app->state,
  .error=(uint8_t)app->result,.rows=rows,.selected=loop->input.selected};
 if(loop->have_submitted && same(status,loop->submitted)){result.presentation=SD_PRESENT_OK;return result;}
 result.presentation=sd_diagnostic_presentation_publish(loop->presentation,status.state,status.error,
  status.ticket,status.bytes,status.rows,status.selected);
 if(result.presentation==SD_PRESENT_OK){loop->submitted=status;loop->have_submitted=true;}
 return result;
}
