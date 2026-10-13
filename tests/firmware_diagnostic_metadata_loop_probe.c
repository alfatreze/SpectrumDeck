/* SPDX-License-Identifier: MIT */
#include "diagnostic_transport.h"
#include "diagnostic_application.h"
#include "diagnostic_input.h"
#include "diagnostic_presentation.h"
#include "diagnostic_metadata_catalog_loop.h"
#include "catalog_fixture.h"
/* Explicit synthetic test window; not a production address/slot allocation. */
#define BANK ((volatile uint32_t *)0x50000000u)
#define MARKER (*(volatile uint32_t *)0x60000000u)
static sd_diagnostic_transport diagnostic;
static sd_catalog_transport transport;
static uint8_t output[256];
static sd_diagnostic_application application;
static sd_diagnostic_catalog_loop loop;
static sd_diagnostic_metadata_recovery recovery;

static volatile uint32_t initialized=0x76543210u,zeroed;
static void fail(uint32_t n) {MARKER=0xbad00000u|n;for(;;){} }
static bool read_bus(void *context,uint32_t offset,uint32_t *out) {
 (void)context;*out=BANK[offset/4];return true;
}
static bool write_bus(void *context,uint32_t offset,uint32_t value) {
 (void)context;BANK[offset/4]=value;return true;
}
static bool read_present(void *context,uint32_t offset,uint32_t *out){
 (void)context;*out=*((volatile uint32_t *)(0x50000100u+offset));return true;
}
static bool write_present(void *context,uint32_t offset,uint32_t value){
 (void)context;*((volatile uint32_t *)(0x50000100u+offset))=value;return true;
}
static bool read_metadata(void *context,uint32_t offset,uint32_t *out){
 (void)context;*out=*((volatile uint32_t *)(0x50000200u+offset));return true;
}
static uint8_t value(unsigned n) {return (uint8_t)(n*43u+27u);}
static uint8_t application_step(uint32_t budget) {
 *(volatile uint32_t *)0x60000008u=1;
 sd_diagnostic_loop_result r=sd_diagnostic_metadata_catalog_loop_step(&loop,&recovery,budget,0,0,0);
 *(volatile uint32_t *)0x60000008u=0;
 if(!r.input_ok || r.presentation==SD_PRESENT_IO || r.presentation==SD_PRESENT_INVALID)fail(40);
 return r.events;
}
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
 if(!sd_diagnostic_application_init(&application,&transport))fail(24);
 if(!sd_diagnostic_catalog_loop_init(&loop,&application,(sd_diagnostic_bus_ops){read_present,write_present},0))fail(43);
 if(!sd_diagnostic_metadata_recovery_init(&recovery,&application,(sd_diagnostic_bus_ops){.read=read_metadata},0))fail(48);
 unsigned input_guard=0;
 while(!loop.input.armed){application_step(0);if(++input_guard>30000)fail(47);}
 *(volatile uint32_t *)0x60000004u=1;
 guard=0;
 while(!recovery.available || sd_catalog_transport_ready(&transport)){
  application_step(1);if(++guard>30000)fail(26);
 }
 *(volatile uint32_t *)0x60000010u=1;guard=0;
 while(application_step(0)!=SD_DIAG_INPUT_CANCEL)if(++guard>30000)fail(44);
 guard=0;
 while(application.state!=SD_APP_CANCELED){application_step(0);if(++guard>30000)fail(27);}
 if(application.page.count || diagnostic.reserved || !sd_catalog_transport_ready(&transport))fail(28);
 // Give the terminal cancellation state time to be admitted and consumed.
 // Each iteration remains a bounded loop step, with pad/drain service active.
 guard=0;
 while(!loop.have_submitted || loop.submitted.state!=SD_APP_CANCELED ||
       !(*((volatile uint32_t *)0x50000114u)&SD_PRESENT_READY)){
  application_step(0);if(++guard>30000)fail(41);
 }
 *(volatile uint32_t *)0x60000010u=2;guard=0;
 while(!loop.input.armed || loop.input.previous){application_step(0);if(++guard>30000)fail(45);}
 *(volatile uint32_t *)0x60000010u=3;guard=0;
 while(application_step(0)!=SD_DIAG_INPUT_LOAD)if(++guard>30000)fail(46);
 guard=0;
 while(application.state!=SD_APP_READY){
  application_step(1);if(++guard>30000)fail(29);
  if(application.state==SD_APP_ERROR)fail(25);
  if(application.state!=SD_APP_READY && application.page.count)fail(30);
 }
 static const char expected[]="Caf\xc3\xa9 00000";
 if(!application.catalog.valid || application.catalog.games!=1 || application.page.count!=1)fail(31);
 for(unsigned i=0;i<sizeof expected;i++)if(application.page.rows[0].title[i]!=expected[i])fail(32);
 if(diagnostic.reserved || !sd_catalog_transport_ready(&transport))fail(33);
 guard=0;
 while(!loop.have_submitted || loop.submitted.state!=SD_APP_READY){
  application_step(0);if(++guard>30000)fail(41);
 }
 // Actual host008A repeats the same size. Metadata epoch must remount.
 while(!(*((volatile uint32_t *)0x50000114u)&SD_PRESENT_READY))application_step(0);
 uint32_t old_epoch=recovery.epoch;
 *(volatile uint32_t *)0x60000014u=1;guard=0;
 while(recovery.epoch==old_epoch){application_step(1);if(++guard>30000)fail(49);}
 guard=0;
 while(application.state!=SD_APP_READY || !loop.have_submitted || loop.submitted.state!=SD_APP_READY){
  application_step(1);if(++guard>30000 || application.state==SD_APP_ERROR)fail(50);
 }
 if(!application.catalog.valid || application.page.count!=1 || diagnostic.reserved)fail(51);
 MARKER=0x1234abcdu;for(;;){}
}
