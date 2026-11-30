/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <string.h>
#include <stdio.h>
#include "diagnostic_titles.h"
static void compare(const sd_catalog_page *page,unsigned budget){
 sd_diagnostic_titles expected,out;sd_diagnostic_title_cursor s;
 bool valid=sd_diagnostic_titles_pack(page,&expected);
 assert(sd_diagnostic_titles_begin(&s,page,&out));
 assert(out.count==0);
 sd_diagnostic_title_cursor before=s;
 assert(sd_diagnostic_titles_step(&s,0)==(page->count?SD_TITLES_PENDING:SD_TITLES_READY));
 if(page->count)assert(!memcmp(&before,&s,sizeof s));
 unsigned steps=0;sd_diagnostic_title_result r;
 do{
  unsigned old=s.row*256+s.position;
  r=sd_diagnostic_titles_step(&s,budget);assert(++steps<1400);
  /* Rows used here occupy256 bytes including NUL, so this is exact. */
  if(r==SD_TITLES_PENDING){assert(out.count==0);assert(s.row*256+s.position-old<=budget);}
 }while(r==SD_TITLES_PENDING);
 assert((r==SD_TITLES_READY)==valid);
 assert(!memcmp(&out,&expected,sizeof out));
 assert(sd_diagnostic_titles_step(&s,budget)==r);
}
int main(void){
 sd_catalog_page page={.count=5};
 for(unsigned row=0;row<5;row++){
  memset(page.rows[row].title,'A'+row,255);page.rows[row].title[255]=0;
  /* Three-byte and four-byte sequences span every tested chunk size. */
  memcpy(page.rows[row].title+29,"\xe2\x82\xac\xf0\x9f\x98\x80",7);
 }
 for(unsigned budget=1;budget<=33;budget++)compare(&page,budget);
 for(unsigned byte=0;byte<255;byte++){
  char save=page.rows[4].title[byte];page.rows[4].title[byte]=(char)0xff;
  compare(&page,7);page.rows[4].title[byte]=save;
 }
 memset(page.rows[0].title,'X',256);compare(&page,32);
 memset(&page,0,sizeof page);compare(&page,1);
 sd_diagnostic_titles out;sd_diagnostic_title_cursor s;
 assert(!sd_diagnostic_titles_begin(NULL,&page,&out));
 assert(!sd_diagnostic_titles_begin(&s,&page,(sd_diagnostic_titles*)&page));
 assert(!sd_diagnostic_titles_begin((sd_diagnostic_title_cursor*)&page,&page,&out));
 page.count=6;assert(!sd_diagnostic_titles_begin(&s,&page,&out));assert(out.count==0);
 assert(sd_diagnostic_titles_step(&s,32)==SD_TITLES_INVALID);
 puts("PASS incremental titles: budgets1..33/zero budget, five full rows, UTF8 splits, every malformed tail position, unterminated/empty/alias and final publication");
}
