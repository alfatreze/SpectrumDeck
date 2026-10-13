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
