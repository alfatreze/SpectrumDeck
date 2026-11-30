/* SPDX-License-Identifier: MIT */
#include "native_ioctl_service.h"
#include "diagnostic_transport.h"
#include "diagnostic_input.h"
#include "catalog_fixture.h"
/* Explicit simulation target only. Existing native bank is separate from the
 * configured diagnostic reservation/transport and observer windows. */
#define NATIVE ((volatile uint32_t *)0x40000000u)
#define OWNER ((volatile uint32_t *)0x53000000u)
#define COMPANION ((volatile uint32_t *)0x50000000u)
#define MARKER (*(volatile uint32_t *)0x60000000u)
#define PHASE (*(volatile uint32_t *)0x60000004u)
#define STEP (*(volatile uint32_t *)0x6000000cu)
#define PAD (*(volatile uint32_t *)0x60000010u)
#define CANCEL_MARK (*(volatile uint32_t *)0x60000014u)
static sd_native_ioctl_service native;
static sd_diagnostic_transport diagnostic;
static sd_catalog_transport transport;
static sd_diagnostic_application app;
static sd_diagnostic_input input;
static volatile uint32_t initialized=0x76543210u,zeroed;
static uint32_t iterations,cancels;
static void fail(uint32_t n){MARKER=0xbad00000u|n;for(;;){}}
static bool claim(void *context){
 (void)context;if(!(OWNER[1]&1))return false;
 OWNER[0]=1;return (OWNER[1]&2)!=0;
}
static bool release(void *context){
 (void)context;if(!(OWNER[1]&4))return false;
 OWNER[0]=2;return (OWNER[1]&2)==0;
}
static bool native_read(void *context,uint32_t offset,uint32_t *value){(void)context;*value=NATIVE[offset/4];return true;}
static bool native_write(void *context,uint32_t offset,uint32_t value){(void)context;NATIVE[offset/4]=value;return true;}
static bool companion_read(void *context,uint32_t offset,uint32_t *value){(void)context;*value=COMPANION[offset/4];return true;}
static bool companion_write(void *context,uint32_t offset,uint32_t value){(void)context;COMPANION[offset/4]=value;return true;}
static uint32_t now(void){return COMPANION[0x2c/4];}
static void service(void){
 STEP=1;
 uint8_t event=sd_diagnostic_input_step(&input,&app,PAD,CATALOG_FIXTURE_BYTES);
 if(event&SD_DIAG_INPUT_CANCEL){sd_native_ioctl_cancel(&native);cancels++;CANCEL_MARK=cancels;}
 sd_native_ioctl_step(&native,now(),1);
 sd_diagnostic_application_step(&app,1);
 STEP=0;
 if(++iterations>100000)fail(1);
 if(app.state==SD_APP_ERROR)fail(2);
}
static void check_title(void){
 static const char title[]="Caf\xc3\xa9 00000";
 if(!app.catalog.valid || app.page.count!=CATALOG_FIXTURE_GAMES || app.state!=SD_APP_READY)fail(3);
 for(unsigned i=0;i<sizeof title;i++)if(app.page.rows[0].title[i]!=title[i])fail(4);
}
int main(void){
 if(initialized!=0x76543210u || zeroed || OWNER[2]!=1)fail(5);
 if(!sd_native_ioctl_init(&native,(sd_native_ioctl_ops){claim,release,native_read,native_write},0) ||
    !sd_diagnostic_transport_init(&diagnostic,(sd_diagnostic_bus_ops){companion_read,companion_write},0) ||
    !sd_catalog_transport_init(&transport,sd_diagnostic_transport_callbacks(),&diagnostic,0x345,10000) ||
    !sd_diagnostic_application_init(&app,&transport))fail(6);
 sd_diagnostic_input_init(&input);
 sd_native_ioctl_request request={.offset=UINT64_C(0x1234fffffffa),.bytes=1025,.slot=1,.index=0x81};
 if(!sd_native_ioctl_begin(&native,request,now(),10000))fail(7);
 // Reserve first, then let the real companion frontend queue while legacy runs.
 while(!native.owned)sd_native_ioctl_step(&native,now(),1);
 PHASE=1;sd_diagnostic_application_mount(&app,CATALOG_FIXTURE_BYTES);
 while(native.result==SD_NATIVE_PENDING || app.state!=SD_APP_READY)service();
 if(native.result!=SD_NATIVE_OK || native.owned || (OWNER[1]&2))fail(8);
 check_title();
 request.offset=0x100;request.bytes=64;
 PHASE=2;if(!sd_native_ioctl_begin(&native,request,now(),10000))fail(9);
 while(native.result==SD_NATIVE_PENDING || app.state!=SD_APP_CANCELED)service();
 if(native.result!=SD_NATIVE_CANCELED || native.owned || (OWNER[1]&2) || app.page.count || cancels!=1)fail(10);
 PHASE=3;request=(sd_native_ioctl_request){.bytes=5,.slot=0x200};
 if(!sd_native_ioctl_begin(&native,request,now(),10000))fail(11);
 sd_diagnostic_application_mount(&app,CATALOG_FIXTURE_BYTES);
 while(native.result==SD_NATIVE_PENDING || app.state!=SD_APP_READY)service();
 if(native.result!=SD_NATIVE_OK || native.owned || (OWNER[1]&10) || diagnostic.reserved)fail(12);
 check_title();MARKER=0x1234abcdu;for(;;){}
}
