#include "controls_launch.h"
#include <stdio.h>
int main(int argc,char **argv) {
    static unsigned char bytes[16385];sd_controls_launch view;
    if(argc!=2) return 2;
    FILE *f=fopen(argv[1],"rb");if(!f) return 2;
    size_t n=fread(bytes,1,sizeof(bytes),f);fclose(f);
    if(!sd_controls_launch_open(&view,bytes,n)) return 1;
    printf("%u %u %u %u\n",view.kind,view.actions,view.bindings,view.steps);
    return 0;
}
