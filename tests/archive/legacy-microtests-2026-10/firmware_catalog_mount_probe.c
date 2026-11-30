/* SPDX-License-Identifier: MIT */
#include "diagnostic_transport.h"
#include "catalog_fixture.h"
/* Explicit synthetic test window; not a production address/slot allocation. */
#define BANK ((volatile uint32_t *)0x50000000u)
#define MARKER (*(volatile uint32_t *)0x60000000u)
static sd_diagnostic_transport diagnostic;
static sd_catalog_transport transport;
static uint8_t output[256];
static sd_catalog catalog;
static sd_catalog_mount mount;
static sd_catalog_page_read page_read;static sd_catalog_page page;
static sd_catalog_release_read release_read;static sd_catalog_release release;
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
 // Host switches to the generated catalog after this explicit fixture marker.
 *(volatile uint32_t *)0x60000004u=1;
 sd_catalog_mount_begin_async(&mount,&catalog,sd_catalog_transport_poll,&transport,CATALOG_FIXTURE_BYTES);
 sd_catalog_result result;guard=0;
 do {result=sd_catalog_mount_step(&mount,1);if(++guard>30000)fail(15);}while(result==SD_CAT_PENDING);
 if(result!=SD_CAT_OK || !catalog.valid || catalog.games!=1 || catalog.releases!=1 || catalog.generation!=42)fail(16);
 sd_catalog_page_begin(&page_read,&catalog,sd_catalog_transport_poll,0,&page);guard=0;
 do {result=sd_catalog_page_step(&page_read,1);if(++guard>30000)fail(17);}while(result==SD_CAT_PENDING);
 static const char expected[]="Caf\xc3\xa9 00000";
 if(result!=SD_CAT_OK || page.count!=1 || page.rows[0].first_release!=0 || page.rows[0].releases!=1)fail(18);
 for(unsigned i=0;i<sizeof expected;i++)if(page.rows[0].title[i]!=expected[i])fail(19);
 sd_catalog_release_begin(&release_read,&catalog,sd_catalog_transport_poll,0,&release);guard=0;
 do {result=sd_catalog_release_step(&release_read,1);if(++guard>30000)fail(20);}while(result==SD_CAT_PENDING);
 static const char path[]="Games/0.tap";
 if(result!=SD_CAT_OK || release.bytes!=1 || release.format!=1 || release.model!=1)fail(21);
 for(unsigned i=0;i<sizeof path;i++)if(release.path[i]!=path[i])fail(22);
 if(!sd_catalog_transport_ready(&transport) || diagnostic.reserved)fail(23);
 MARKER=0x1234abcdu;
 for(;;){}
}
