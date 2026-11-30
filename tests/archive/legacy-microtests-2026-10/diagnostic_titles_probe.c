/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "diagnostic_titles.h"
static void blank(sd_diagnostic_titles *out){assert(!out->count);for(unsigned r=0;r<5;r++)for(unsigned c=0;c<38;c++)assert(out->glyph[r][c]==' ');}
int main(void){
 sd_catalog_page page={0};sd_diagnostic_titles out;
 assert(sd_diagnostic_titles_pack(&page,&out));blank(&out);
 page.count=1;strcpy(page.rows[0].title,"Caf\xc3\xa9 00000");
 sd_catalog_page original=page;
 assert(sd_diagnostic_titles_pack(&page,&out) && out.count==1 && out.glyph[0][3]==0xe9);
 assert(!memcmp(&original,&page,sizeof(page)));
 for(unsigned r=1;r<5;r++)for(unsigned c=0;c<38;c++)assert(out.glyph[r][c]==' ');
 // All valid Unicode scalars: each becomes exactly one bounded glyph cell.
 for(uint32_t cp=1;cp<=0x10ffff;cp++){
  if(cp>=0xd800 && cp<=0xdfff)continue;
  char *p=page.rows[0].title;
  if(cp<128){p[0]=(char)cp;p[1]=0;}
  else if(cp<2048){p[0]=(char)(0xc0|(cp>>6));p[1]=(char)(0x80|(cp&63));p[2]=0;}
  else if(cp<65536){p[0]=(char)(0xe0|(cp>>12));p[1]=(char)(0x80|((cp>>6)&63));p[2]=(char)(0x80|(cp&63));p[3]=0;}
  else {p[0]=(char)(0xf0|(cp>>18));p[1]=(char)(0x80|((cp>>12)&63));p[2]=(char)(0x80|((cp>>6)&63));p[3]=(char)(0x80|(cp&63));p[4]=0;}
  assert(sd_diagnostic_titles_pack(&page,&out));
  assert(out.glyph[0][0]==(((cp>=32 && cp<=126)||(cp>=160 && cp<=255))?cp:'?') && out.glyph[0][1]==' ');
 }
 for(unsigned n=0;n<256;n++){
  memset(page.rows[0].title,'A',n);page.rows[0].title[n]=0;
  assert(sd_diagnostic_titles_pack(&page,&out));
  assert(out.glyph[0][37]==(n>38?'~':n==38?'A':' '));
 }
 const char *bad[]={"\x80","\xc0\x80","\xc1\xbf","\xe0\x80\xaf","\xed\xa0\x80","\xf0\x80\x80\xaf","\xf4\x90\x80\x80","\xf5\x80\x80\x80","\xc2","\xe2\x82","\xf0\x90\x80"};
 for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++){
  memset(page.rows[0].title,'A',40);strcpy(page.rows[0].title+40,bad[i]);
  assert(!sd_diagnostic_titles_pack(&page,&out));blank(&out);
 }
 memset(page.rows[0].title,'A',256);assert(!sd_diagnostic_titles_pack(&page,&out));blank(&out);
 memset(page.rows[0].title,'A',251);memcpy(page.rows[0].title+251,"\xf0\x90\x80\x80",4);page.rows[0].title[255]=0;
 assert(sd_diagnostic_titles_pack(&page,&out) && out.glyph[0][37]=='~');
 memset(page.rows[0].title,'A',252);memcpy(page.rows[0].title+252,"\xf0\x90\x80\x80",4);
 assert(!sd_diagnostic_titles_pack(&page,&out));blank(&out);
 page.count=6;assert(!sd_diagnostic_titles_pack(&page,&out));blank(&out);
 page.count=5;for(unsigned r=0;r<5;r++)strcpy(page.rows[r].title,"Five rows");
 assert(sd_diagnostic_titles_pack(&page,&out) && out.count==5);
 strcpy(page.rows[4].title,"\xf5\x80\x80\x80");
 assert(!sd_diagnostic_titles_pack(&page,&out));blank(&out);
 strcpy(page.rows[4].title,"Five rows");
 original=page;assert(!sd_diagnostic_titles_pack(&page,(sd_diagnostic_titles *)&page));assert(!memcmp(&original,&page,sizeof(page)));
 assert(!sd_diagnostic_titles_pack(NULL,&out));assert(!sd_diagnostic_titles_pack(&page,NULL));
 puts("PASS diagnostic titles: all Unicode scalars/256 prefix lengths/ASCII-Latin1/fallback/full-tail UTF8 rejection/5rows/blank unpublished failure/alias/immutability");
}
