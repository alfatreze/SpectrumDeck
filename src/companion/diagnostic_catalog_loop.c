/* SPDX-License-Identifier: MIT */
#include "diagnostic_catalog_loop.h"
bool sd_diagnostic_catalog_loop_init(sd_diagnostic_catalog_loop *loop,sd_diagnostic_application *app,sd_diagnostic_bus_ops bus,void *context){
 if(!loop || !app || !app->transport || !bus.read || !bus.write)return false;
 uint32_t abi,flags;
 if(!bus.read(context,SD_PRESENT_ABI,&abi) || abi!=SD_CATALOG_PRESENT_VERSION ||
    !bus.read(context,SD_PRESENT_FLAGS,&flags) || !(flags&SD_PRESENT_CONFIGURED) || (flags&SD_PRESENT_FAULT))return false;
 *loop=(sd_diagnostic_catalog_loop){.application=app,.presentation={bus,context}};
 sd_diagnostic_input_init(&loop->input);return true;
}
static bool same(sd_diagnostic_status a,sd_diagnostic_status b){
 return a.ticket==b.ticket && a.bytes==b.bytes && a.state==b.state && a.error==b.error && a.rows==b.rows && a.selected==b.selected;
}
sd_diagnostic_loop_result sd_diagnostic_catalog_loop_step(sd_diagnostic_catalog_loop *loop,uint32_t bytes,uint32_t budget,uint32_t ticket,uint32_t delivered){
 sd_diagnostic_loop_result result={.presentation=SD_PRESENT_INVALID};
 if(!loop)return result;
 sd_diagnostic_application *app=loop->application;
 uint32_t key;
 result.input_ok=sd_diagnostic_presentation_pad(&loop->presentation,&key);
 if(result.input_ok)result.events=sd_diagnostic_input_step(&loop->input,app,key,bytes);
 else {loop->input.armed=false;loop->input.previous=0;}
 /* Observe invalidation before stepping too: cancel/remount can complete a
  * transition in this call, but can never retain an old owned title image. */
 if(app->state!=SD_APP_READY){loop->have_titles=false;loop->converting=false;loop->next_word=0;}
 sd_diagnostic_application_step(app,budget);
 if(app->state!=SD_APP_READY){loop->have_titles=false;loop->converting=false;loop->next_word=0;}
 else if(!loop->have_titles){
  if(!loop->converting){
   if(!sd_diagnostic_titles_begin(&loop->conversion,&app->page,&loop->titles))return result;
   loop->converting=true;loop->have_submitted=false;
  }
  sd_diagnostic_title_result conversion=sd_diagnostic_titles_step(&loop->conversion,32);
  if(conversion==SD_TITLES_INVALID){loop->converting=false;return result;}
  if(conversion==SD_TITLES_PENDING){result.presentation=SD_PRESENT_PENDING;return result;}
  loop->converting=false;loop->have_titles=true;loop->next_word=0;loop->have_submitted=false;
 }
 uint8_t rows=loop->have_titles?loop->titles.count:0;
 if(!rows)loop->input.selected=0;
 else if(loop->input.selected>=rows)loop->input.selected=rows-1;
 sd_diagnostic_status status={.ticket=ticket,.bytes=delivered,.state=(uint8_t)app->state,
  .error=(uint8_t)app->result,.rows=rows,.selected=loop->input.selected};
 if(loop->have_submitted && same(status,loop->submitted)){result.presentation=SD_PRESENT_OK;return result;}
 /* ABI2 clears coverage after every publication, including selection changes.
  * One write per step; a failed write retries exactly this word. All48 writes
  * replace any partial abandoned image before a new nonempty READY admission. */
 if(rows && loop->next_word<SD_CATALOG_TITLE_WORDS){
  const uint8_t *cells=(const uint8_t *)&loop->titles.glyph;
  unsigned at=(unsigned)loop->next_word*4;uint32_t word=0;
  for(unsigned i=0;i<4 && at+i<SD_CATALOG_TITLE_BYTES;i++)word|=(uint32_t)cells[at+i]<<(i*8);
  if(!loop->presentation.bus.write(loop->presentation.context,SD_CATALOG_TITLE_WORD_BASE+at,word))result.presentation=SD_PRESENT_IO;
  else {loop->next_word++;result.presentation=SD_PRESENT_PENDING;}
  return result;
 }
 result.presentation=sd_diagnostic_presentation_publish(&loop->presentation,status.state,status.error,status.ticket,status.bytes,status.rows,status.selected);
 if(result.presentation==SD_PRESENT_OK){loop->submitted=status;loop->have_submitted=true;loop->next_word=0;}
 return result;
}
