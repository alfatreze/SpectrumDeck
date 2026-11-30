/* SPDX-License-Identifier: MIT */
#include "diagnostic_titles.h"
static bool incremental_pack(const sd_catalog_page *page,sd_diagnostic_titles *out){
 sd_diagnostic_title_cursor s;
 if(!sd_diagnostic_titles_begin(&s,page,out))return false;
 sd_diagnostic_title_result r;
 do{r=sd_diagnostic_titles_step(&s,7);}while(r==SD_TITLES_PENDING);
 return r==SD_TITLES_READY;
}
#define sd_diagnostic_titles_pack incremental_pack
#include "diagnostic_titles_probe.c"
