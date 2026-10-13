/* SPDX-License-Identifier: MIT */
/* Isolated diagnostic entry point. No probe markers or guest register access. */
#include "diagnostic_config.h"
#include "diagnostic_metadata_catalog_loop.h"
static sd_diagnostic_transport diagnostic;
static sd_catalog_transport transport;
static sd_diagnostic_application application;
static sd_diagnostic_catalog_loop loop;
static sd_diagnostic_metadata_recovery recovery;
static bool read_bank(void *context,uint32_t offset,uint32_t *out){
 if(!out || (offset&3) || offset>252)return false;
 *out=*(volatile uint32_t *)((uintptr_t)context+offset);return true;
}
static bool write_bank(void *context,uint32_t offset,uint32_t value){
 if((offset&3) || offset>252)return false;
 *(volatile uint32_t *)((uintptr_t)context+offset)=value;return true;
}
int main(void){
 sd_diagnostic_bus_ops ops={read_bank,write_bank};
 /* Establish only stable object bindings before validating the UI bank. */
 application.transport=&transport;
 bool ui=sd_diagnostic_catalog_loop_init(&loop,&application,ops,(void *)(uintptr_t)SD_CONFIG_CATALOG_BASE);
 bool ready=sd_diagnostic_transport_init(&diagnostic,ops,(void *)(uintptr_t)SD_CONFIG_TRANSPORT_BASE) &&
  sd_catalog_transport_init(&transport,sd_diagnostic_transport_callbacks(),&diagnostic,SD_CONFIG_SLOT,SD_CONFIG_TIMEOUT_MS) &&
  sd_diagnostic_application_init(&application,&transport) &&
  sd_diagnostic_metadata_recovery_init(&recovery,&application,ops,(void *)(uintptr_t)SD_CONFIG_METADATA_BASE);
 if(!ready || !ui){
  /* No command has been submitted. Leave existing hardware ownership untouched.
   * Publish failure when the presentation bank is usable; no hidden reset. */
  for(;;)if(ui)sd_diagnostic_presentation_publish(&loop.presentation,SD_APP_ERROR,SD_CAT_IO,0,0,0,0);
 }
 for(;;){
  uint32_t delivered=transport.result==SD_CAT_OK?transport.bytes:0;
  sd_diagnostic_metadata_catalog_loop_step(&loop,&recovery,SD_CONFIG_READ_BUDGET,diagnostic.ticket,delivered,0);
 }
}
