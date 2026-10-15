/* SPDX-License-Identifier: MIT */
#include "diagnostic_titles.h"
static void clear(sd_diagnostic_titles *out){
 out->count=0;
 for(unsigned row=0;row<SD_CATALOG_PAGE_ROWS;row++)
  for(unsigned column=0;column<SD_DIAGNOSTIC_TITLE_COLUMNS;column++)out->glyph[row][column]=' ';
}
static bool line(const char title[256],uint8_t glyph[SD_DIAGNOSTIC_TITLE_COLUMNS]){
 unsigned at=0,columns=0;
 while(at<256){
  uint32_t cp=(uint8_t)title[at++],minimum=0;unsigned extra=0;
  if(!cp)return true;
  if(cp<0x80){}
  else if(cp>=0xc2 && cp<=0xdf){cp&=31;extra=1;minimum=0x80;}
  else if(cp>=0xe0 && cp<=0xef){cp&=15;extra=2;minimum=0x800;}
  else if(cp>=0xf0 && cp<=0xf4){cp&=7;extra=3;minimum=0x10000;}
  else return false;
  if(extra>256-at)return false;
  for(unsigned n=0;n<extra;n++){
   uint32_t next=(uint8_t)title[at++];if((next&0xc0)!=0x80)return false;
   cp=(cp<<6)|(next&63);
  }
  if(cp<minimum || cp>0x10ffff || (cp>=0xd800 && cp<=0xdfff))return false;
  uint8_t id=(cp>=32 && cp<=126)||(cp>=160 && cp<=255)?(uint8_t)cp:'?';
  if(columns<SD_DIAGNOSTIC_TITLE_COLUMNS)glyph[columns]=id;
  else glyph[SD_DIAGNOSTIC_TITLE_COLUMNS-1]='~';
  columns++;
 }
 return false;
}
bool sd_diagnostic_titles_pack(const sd_catalog_page *page,sd_diagnostic_titles *out){
 if(!page || !out)return false;
 uintptr_t source=(uintptr_t)page,destination=(uintptr_t)out;
 if(source>UINTPTR_MAX-sizeof(*page) || destination>UINTPTR_MAX-sizeof(*out) ||
    (source<destination+sizeof(*out) && destination<source+sizeof(*page)))return false;
 clear(out);
 if(page->count>SD_CATALOG_PAGE_ROWS)return false;
 for(unsigned row=0;row<page->count;row++)if(!line(page->rows[row].title,out->glyph[row])){clear(out);return false;}
 out->count=page->count;return true;
}

bool sd_diagnostic_titles_begin(sd_diagnostic_title_cursor *s,const sd_catalog_page *page,sd_diagnostic_titles *out){
 if(!s || !page || !out)return false;
 uintptr_t source=(uintptr_t)page,destination=(uintptr_t)out,cursor=(uintptr_t)s;
 if(source>UINTPTR_MAX-sizeof(*page) || destination>UINTPTR_MAX-sizeof(*out) || cursor>UINTPTR_MAX-sizeof(*s) ||
    (source<destination+sizeof(*out) && destination<source+sizeof(*page)) ||
    (cursor<source+sizeof(*page) && source<cursor+sizeof(*s)) ||
    (cursor<destination+sizeof(*out) && destination<cursor+sizeof(*s)))return false;
 *s=(sd_diagnostic_title_cursor){.page=page,.out=out,.rows=page->count,.active=true};
 clear(out);
 if(s->rows>SD_CATALOG_PAGE_ROWS){s->active=false;s->failed=true;return false;}
 return true;
}
static sd_diagnostic_title_result invalid(sd_diagnostic_title_cursor *s){
 clear(s->out);s->active=false;s->failed=true;return SD_TITLES_INVALID;
}
sd_diagnostic_title_result sd_diagnostic_titles_step(sd_diagnostic_title_cursor *s,uint32_t budget){
 if(!s || !s->out || !s->page || s->failed)return SD_TITLES_INVALID;
 if(!s->active)return SD_TITLES_READY;
 while(budget && s->row<s->rows){
  if(s->position>=256)return invalid(s);
  uint32_t b=(uint8_t)s->page->rows[s->row].title[s->position++];budget--;
  if(!b){
   if(s->remaining)return invalid(s);
   s->row++;s->position=0;s->columns=0;continue;
  }
  if(s->remaining){
   if((b&0xc0)!=0x80)return invalid(s);
   s->codepoint=(s->codepoint<<6)|(b&63);
   if(--s->remaining)continue;
   if(s->codepoint<s->minimum || s->codepoint>0x10ffff ||
      (s->codepoint>=0xd800 && s->codepoint<=0xdfff))return invalid(s);
  }else{
   if(b<0x80)s->codepoint=b;
   else if(b>=0xc2 && b<=0xdf){s->codepoint=b&31;s->minimum=0x80;s->remaining=1;continue;}
   else if(b>=0xe0 && b<=0xef){s->codepoint=b&15;s->minimum=0x800;s->remaining=2;continue;}
   else if(b>=0xf0 && b<=0xf4){s->codepoint=b&7;s->minimum=0x10000;s->remaining=3;continue;}
   else return invalid(s);
  }
  uint32_t cp=s->codepoint;
  uint8_t id=(cp>=32 && cp<=126)||(cp>=160 && cp<=255)?(uint8_t)cp:'?';
  if(s->columns<SD_DIAGNOSTIC_TITLE_COLUMNS)s->out->glyph[s->row][s->columns]=id;
  else s->out->glyph[s->row][SD_DIAGNOSTIC_TITLE_COLUMNS-1]='~';
  s->columns++;
 }
 if(s->row==s->rows){s->out->count=s->rows;s->active=false;return SD_TITLES_READY;}
 return SD_TITLES_PENDING;
}
