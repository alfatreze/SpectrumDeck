`timescale 1ns/1ps
module tb_firmware_startup #(parameter INTERRUPT=0, DATA_START=0, DATA_END=0, BSS_START=0, BSS_END=0, AW=12, ROM_AW=AW, MAX_CYCLES=500000);
    reg clk_sys=0;always #5 clk_sys=~clk_sys;
    reg [3:0] divider=0;reg clk_pico=0,resetn=0;
    always @(posedge clk_sys)begin divider<=divider+1;clk_pico<=divider==0;end
    wire valid,trap;wire [31:0] address,wdata,rom_data,ram_data;wire [3:0] strobes;
    reg ready=0;reg [31:0] cycles=0;
    wire [31:0] rdata=address[31:28]==0?rom_data:address[31:28]==1?ram_data:0;
    sprom #(.aw(ROM_AW),.dw(32),.MEM_INIT_FILE("startup.hex")) rom(clk_pico,~resetn,valid&&address[31:28]==0,1'b1,address[ROM_AW+1:2],rom_data);
    for(genvar b=0;b<4;b=b+1)begin:ram
        spram #(.aw(AW),.dw(8)) memory(clk_pico,~resetn,valid&&address[31:28]==1,strobes[b],1'b1,address[AW+1:2],wdata[b*8+:8],ram_data[b*8+:8]);
    end
    picorv32 #(.COMPRESSED_ISA(1),.ENABLE_IRQ(1),.ENABLE_MUL(1),.ENABLE_DIV(1)) cpu(
        .clk(clk_pico),.resetn(resetn),.trap(trap),.mem_valid(valid),.mem_instr(),.mem_ready(ready),
        .mem_addr(address),.mem_wdata(wdata),.mem_wstrb(strobes),.mem_rdata(rdata),.irq(32'b0));
    integer seed=0, writes=0, completed=0;reg signature=0;
    always @(posedge clk_pico)begin
        if(!resetn)begin ready<=0;cycles<=0;writes<=0;signature<=0;end
        else begin
            cycles<=cycles+1;
            ready<=!ready && valid && cycles[1:0]!=0;
            if(cycles>MAX_CYCLES)$fatal(1,"Startup timeout");
            if(valid&&ready&&|strobes)begin
                if(address[31:28]==1)writes<=writes+1;
                if(address==32'h30000000)begin
                    if(wdata!=32'h600d600d)$fatal(1,"C runtime storage check failed: %h",wdata);
                    signature<=1;
                end
            end
            if(trap&&!signature)$fatal(1,"Unexpected startup trap");
        end
    end
    task poison;
        for(integer i=0;i<(1<<AW);i=i+1)begin
            ram[0].memory.mem[i]=8'ha5^seed;
            ram[1].memory.mem[i]=8'ha5^seed;
            ram[2].memory.mem[i]=8'ha5^seed;
            ram[3].memory.mem[i]=8'ha5^seed;
        end
    endtask
    task untouched_guards;
        // Exclude legitimate data/BSS and the top 64-byte test main frame.
        for(integer a=0;a<((1<<(AW+2))-64);a=a+1)begin
            if(!((a>=DATA_START&&a<DATA_END)||(a>=BSS_START&&a<BSS_END)))begin
                case(a%4)
                    0:if(ram[0].memory.mem[a/4]!=(8'ha5^seed))$fatal(1,"Guard overwritten %0d",a);
                    1:if(ram[1].memory.mem[a/4]!=(8'ha5^seed))$fatal(1,"Guard overwritten %0d",a);
                    2:if(ram[2].memory.mem[a/4]!=(8'ha5^seed))$fatal(1,"Guard overwritten %0d",a);
                    3:if(ram[3].memory.mem[a/4]!=(8'ha5^seed))$fatal(1,"Guard overwritten %0d",a);
                endcase
            end
        end
    endtask
    initial begin
        poison();repeat(5)@(negedge clk_pico);resetn=1;
        if(INTERRUPT)begin
            wait(writes>=9);@(negedge clk_pico);resetn=0;
            repeat(5)@(negedge clk_pico);seed=8'h3c;poison();resetn=1;
        end
        wait(signature);@(negedge clk_pico);untouched_guards();completed=completed+1;resetn=0;
        repeat(5)@(negedge clk_pico);seed=8'h69;poison();resetn=1;
        wait(signature);@(negedge clk_pico);untouched_guards();completed=completed+1;
        $display("PASS actual PicoRV32 CRT: %0d boots, interrupt=%0d, poisoned byte RAM and guards",completed,INTERRUPT);$finish;
    end
endmodule
