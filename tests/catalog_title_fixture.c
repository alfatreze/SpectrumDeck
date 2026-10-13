/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "diagnostic_titles.h"
int main(void){
 sd_catalog_page page={.count=5};sd_diagnostic_titles out;
 const char *titles[]={"Café 00000","Jalapeño","Über the border","Cœur and stars ★","ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789 clipped"};
 for(unsigned n=0;n<5;n++)strcpy(page.rows[n].title,titles[n]);
 assert(sd_diagnostic_titles_pack(&page,&out));assert(fwrite(out.glyph,1,190,stdout)==190);
 page.count=1;strcpy(page.rows[0].title,"Piñata retry");
 assert(sd_diagnostic_titles_pack(&page,&out));assert(fwrite(out.glyph,1,190,stdout)==190);
}
