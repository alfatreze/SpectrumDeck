/* SPDX-License-Identifier: MIT */
#include "diagnostic_application.h"
bool sd_diagnostic_application_init(sd_diagnostic_application *a,sd_catalog_transport *transport) {
 if(!a || !transport || !sd_catalog_transport_ready(transport))return false;
 *a=(sd_diagnostic_application){.transport=transport,.state=SD_APP_IDLE,.result=SD_CAT_PENDING};return true;
}
static void abandon(sd_diagnostic_application *a,sd_diagnostic_app_state terminal) {
 if(a->state==SD_APP_MOUNTING)sd_catalog_mount_cancel(&a->mount);
 if(a->state==SD_APP_PAGING)sd_catalog_page_cancel(&a->page_read);
 a->catalog.valid=false;a->page.count=0;
 sd_catalog_transport_cancel(a->transport);
 a->after_drain=terminal;a->state=SD_APP_DRAINING;
}
void sd_diagnostic_application_mount(sd_diagnostic_application *a,uint32_t bytes) {
 a->requested_bytes=bytes;a->restart_pending=true;
 a->result=SD_CAT_PENDING;abandon(a,SD_APP_IDLE);
}
void sd_diagnostic_application_cancel(sd_diagnostic_application *a) {
 a->restart_pending=false;a->result=SD_CAT_CANCELED;abandon(a,SD_APP_CANCELED);
}
void sd_diagnostic_application_step(sd_diagnostic_application *a,uint32_t budget) {
 sd_catalog_transport_service(a->transport);
 if(a->state==SD_APP_DRAINING) {
  if(!sd_catalog_transport_ready(a->transport))return;
  a->state=a->after_drain;
  if(a->restart_pending) {
   a->restart_pending=false;
   sd_catalog_mount_begin_async(&a->mount,&a->catalog,sd_catalog_transport_poll,a->transport,a->requested_bytes);
   a->state=SD_APP_MOUNTING;
  }
 }
 sd_catalog_result r=SD_CAT_PENDING;
 if(a->state==SD_APP_MOUNTING) {
  r=sd_catalog_mount_step(&a->mount,budget);
  if(r==SD_CAT_OK) {
   sd_catalog_page_begin(&a->page_read,&a->catalog,sd_catalog_transport_poll,0,&a->page);
   a->state=SD_APP_PAGING;return;
  }
 } else if(a->state==SD_APP_PAGING) {
  r=sd_catalog_page_step(&a->page_read,budget);
  if(r==SD_CAT_OK){a->result=r;a->state=SD_APP_READY;return;}
 } else return;
 if(r!=SD_CAT_PENDING) {a->result=r;abandon(a,SD_APP_ERROR);}
}
