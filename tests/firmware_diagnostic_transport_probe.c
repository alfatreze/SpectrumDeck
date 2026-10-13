/* SPDX-License-Identifier: MIT */
#include "diagnostic_transport.h"
/* Explicit synthetic test window; not a production address/slot allocation. */
#define BANK ((volatile uint32_t *)0x50000000u)
#define MARKER (*(volatile uint32_t *)0x60000000u)
static sd_diagnostic_transport diagnostic;
static sd_catalog_transport transport;
static uint8_t output[256];
static sd_catalog catalog;
static sd_catalog_string_read string;
static char title[256];
static volatile uint32_t initialized=0x76543210u,zeroed;
static void fail(uint32_t n) {MARKER=0xbad00000u|n;for(;;){} }
static bool read_bus(void *context,uint32_t offset,uint32_t *out) {
 (void)context;*out=BANK[offset/4];return true;
}
static bool write_bus(void *context,uint32_t offset,uint32_t value) {
 (void)context;BANK[offset/4]=value;return true;
}
static uint8_t value(unsigned n) {return (uint8_t)(n*43u+27u);}
static sd_catalog_result transfer(uint32_t offset,uint32_t n) {
 sd_catalog_result result;unsigned guard=0;
 do {result=sd_catalog_transport_poll(&transport,offset,output,n);if(++guard>20000)fail(2);}while(result==SD_CAT_PENDING);
 return result;
}
int main(void) {
 if(initialized!=0x76543210u || zeroed!=0)fail(1);
 if(!sd_diagnostic_transport_init(&diagnostic,(sd_diagnostic_bus_ops){read_bus,write_bus},0) ||
    !sd_catalog_transport_init(&transport,sd_diagnostic_transport_callbacks(),&diagnostic,0x345,1000))fail(3);
 if(transfer(128,65)!=SD_CAT_OK)fail(4);
 for(unsigned i=0;i<65;i++)if(output[i]!=value(i))fail(5);
 for(unsigned i=0;i<256;i++)output[i]=0xa5;
 if(transfer(256,64)!=SD_CAT_IO || output[0]!=0xa5)fail(6);
 if(transfer(384,64)!=SD_CAT_IO || output[0]!=0xa5)fail(7);
 if(sd_catalog_transport_poll(&transport,512,output,64)!=SD_CAT_PENDING)fail(8);
 sd_catalog_transport_cancel(&transport);
 unsigned guard=0;
 while(!sd_catalog_transport_ready(&transport)){sd_catalog_transport_service(&transport);if(++guard>20000)fail(9);}
 if(output[0]!=0xa5 || diagnostic.reserved)fail(10);
 // Seeded immutable metadata, not a full catalog mount/header/CRC proof.
 catalog=(sd_catalog){.context=&transport,.file_bytes=73,.string_offset=64,.string_bytes=9,.valid=true};
 sd_catalog_string_begin(&string,&catalog,sd_catalog_transport_poll,0,255,title,sizeof title);
 sd_catalog_result result;guard=0;
 do {result=sd_catalog_string_step(&string,1);if(++guard>20000)fail(11);}while(result==SD_CAT_PENDING);
 static const char expected[]="game.z80";
 if(result!=SD_CAT_OK)fail(12);
 for(unsigned i=0;i<sizeof expected;i++)if(title[i]!=expected[i])fail(13);
 if(!sd_catalog_transport_ready(&transport) || diagnostic.reserved)fail(14);
 MARKER=0x1234abcdu;
 for(;;){}
}
