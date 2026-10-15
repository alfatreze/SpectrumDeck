/* SPDX-License-Identifier: MIT */
#include "loop-regression-at-run.c"
int main(void){
 regression_main();
 for(unsigned cancel_at=1;cancel_at<40;cancel_at++){
  backend backend={0};sd_catalog_transport t;
  assert(sd_catalog_transport_init(&t,(sd_catalog_transport_ops){acquire,issue,status,copy,ack,release,now},&backend,0x345,1000));
  sd_diagnostic_application app;assert(sd_diagnostic_application_init(&app,&t));
  bank b={.flags=5,.key=0x10000000,.abi=2};sd_diagnostic_catalog_loop loop;
  assert(sd_diagnostic_catalog_loop_init(&loop,&app,(sd_diagnostic_bus_ops){rd,wr},&b));
  ready(&app,"X",5);
  for(unsigned row=0;row<5;row++){memset(app.page.rows[row].title,'A'+row,255);app.page.rows[row].title[255]=0;}
  for(unsigned i=0;i<cancel_at;i++){
   b.fail=0;sd_diagnostic_loop_result r=step(&loop,&b);
   assert(r.presentation==SD_PRESENT_PENDING && !loop.have_titles && loop.titles.count==0);
   assert(loop.converting && b.writes==0 && b.publishes==0);
   assert(loop.conversion.row*256+loop.conversion.position==32*(i+1));
  }
  b.fail=0;b.key=0x10000020;
  assert(step(&loop,&b).events==SD_DIAG_INPUT_CANCEL && !loop.converting && !loop.have_titles);
  assert(app.state==SD_APP_CANCELED && b.writes==0);
  b.key=0x10000000;ready(&app,"New",1);
  unsigned guard=0;
  do{step(&loop,&b);assert(++guard<100);}while(!loop.have_submitted || loop.submitted.state!=SD_APP_READY);
  assert(b.writes==48 && !memcmp(b.visible,"New",3) && b.visible[38]==' ');
  if(cancel_at==1){
   sd_diagnostic_application_cancel(&app);step(&loop,&b);ready(&app,"X",5);
   for(unsigned row=0;row<5;row++){memset(app.page.rows[row].title,'Z',255);app.page.rows[row].title[255]=0;}
   b.fail=1;assert(!step(&loop,&b).input_ok && loop.conversion.position==32);
   b.fail=0;assert(step(&loop,&b).input_ok && loop.conversion.position==64 && loop.input.armed);
  }
 }
 puts("PASS incremental catalog loop: cancel at all39 partial chunks, input failure does not gate conversion/service, no partial READY/staging, clean replacement/all48 words");
}
