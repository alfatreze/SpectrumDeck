// SPDX-License-Identifier: MIT
#include "Vpsg_compare.h"
#include "verilated.h"
#include <iostream>
#include <sstream>
#include <string>
int main(int argc,char **argv) {
    Verilated::commandArgs(argc,argv);
    Vpsg_compare model;
    unsigned phase=argc>1?std::stoul(argv[1]):0,reads=0,edges=0,writes=0;
    uint32_t read_mask=0,write_mask=0;
    model.clk=0;model.reset=1;model.pause=0;model.eval();
    std::string line;
    while(std::getline(std::cin,line)) {
        std::istringstream in(line);char kind;in>>kind;
        if(kind=='B') {
            unsigned reset,pause,b0,c0,d0,cap0,sel0,b1,c1,d1,cap1,sel1;
            if(!(in>>reset>>pause>>b0>>c0>>d0>>cap0>>sel0>>b1>>c1>>d1>>cap1>>sel1))return 2;
            model.reset=reset;model.pause=pause;
            model.b0=b0;model.c0=c0;model.d0=d0;model.b1=b1;model.c1=c1;model.d1=d1;
            model.eval();
            if(cap0 && sel0) {reads++;read_mask|=uint32_t(1)<<model.read_index;}
            std::cout<<unsigned(model.q0)<<' '<<unsigned(model.q1)<<std::endl;
        } else if(kind=='A') {
            unsigned edge;if(!(in>>edge))return 3;
            bool high=((edge+phase)%2)==0;
            if(high && model.write_active) {writes++;write_mask|=uint32_t(1)<<model.write_index;}
            model.clk=high;model.eval();edges++;
            std::cout<<0<<std::endl;
        } else return 4;
    }
    std::cerr<<"PSG_MODEL edges="<<edges<<" reads="<<reads<<" writes="<<writes<<" read_mask="<<read_mask<<" write_mask="<<write_mask<<" phase="<<phase<<'\n';
    model.final();return read_mask==0xffffffffu && write_mask==0xffffffffu?0:5;
}
