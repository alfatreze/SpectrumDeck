`timescale 1ns/1ps
module tb_supervisor_mmio_cpu #(parameter REAL_FIRMWARE=0, parameter integer CLOCK_DELAY_NS=0, CLOCK_HIGH_CYCLES=1);
    reg clk_sys=0;always #5 clk_sys=~clk_sys;
    reg [3:0] divider=0;reg clk_pico=0,pico_reset_n=0;
    always @(posedge clk_sys) divider<=divider+1;
    generate if(CLOCK_DELAY_NS==0) begin
        always @(posedge clk_sys)clk_pico<=divider<CLOCK_HIGH_CYCLES;
    end else begin
        always @(posedge clk_sys)clk_pico<=#(CLOCK_DELAY_NS)(divider<CLOCK_HIGH_CYCLES);
    end endgenerate
    wire pico_mem_valid,trap;wire [31:0] pico_address,pico_mem_wr;wire [3:0] pico_mem_wstrb;
    reg pico_mem_ready=0;
    // MMIO-only fixture: OSD stores are acknowledged without modeling pixels.
    wire osd_request=pico_mem_valid && pico_address[31:24]==8'h20,osd_response_ready=1;
    wire mmio_read=pico_mem_valid && pico_mem_wstrb==0 && (pico_address[31:28]==3 || pico_address[31:28]==4);
    wire mmio_response_ready;wire [31:0] mmio_data,sample_address,reference_data;wire sampling;
    reg [575:0] fields=0,previous_fields=0;reg [31:0] cycle=0;
    always @(posedge clk_sys)begin
        cycle<=cycle+1;previous_fields<=fields;
        for(integer i=0;i<18;i=i+1)fields[i*32+:32]<={cycle[15:0],~cycle[15:0]}^(32'h34165210+i*32'h70031);
    end
    mmio_wiring wiring(clk_sys,clk_pico,pico_reset_n,pico_mem_valid,pico_mem_ready,pico_address,pico_mem_wstrb,fields,mmio_data,mmio_response_ready,sample_address,sampling);
    mmio_reference reference(sample_address,previous_fields,reference_data);
    reg [31:0] expected;
    always @(posedge clk_sys)if(pico_reset_n && sampling)expected<=reference_data;
    `include "ready-under-test.svh"
    wire [31:0] rom_data,ram_data;
    wire [31:0] read_data=pico_address[31:28]==0?rom_data:pico_address[31:28]==1?ram_data:mmio_data;
    `include "rom-clock-under-test.svh"
    sprom #(.aw(12),.dw(32),.MEM_INIT_FILE(REAL_FIRMWARE?"firmware.hex":"probe.hex")) rom(`SUPERVISOR_ROM_CLOCK,~pico_reset_n,pico_mem_valid&&pico_address[31:28]==0,1'b1,pico_address[13:2],rom_data);
    for(genvar bank=0;bank<4;bank=bank+1)begin:ram
        spram #(.aw(12),.dw(8)) memory(clk_pico,~pico_reset_n,pico_mem_valid&&pico_address[31:28]==1,pico_mem_wstrb[bank],1'b1,pico_address[13:2],pico_mem_wr[bank*8+:8],ram_data[bank*8+:8]);
        initial for(integer i=0;i<4096;i=i+1)memory.mem[i]=0;
    end
    picorv32 #(.COMPRESSED_ISA(1),.ENABLE_IRQ(1),.ENABLE_MUL(1),.ENABLE_DIV(1)) cpu(
        .clk(clk_pico),.resetn(pico_reset_n),.trap(trap),.mem_valid(pico_mem_valid),.mem_instr(),.mem_ready(pico_mem_ready),
        .mem_addr(pico_address),.mem_wdata(pico_mem_wr),.mem_wstrb(pico_mem_wstrb),.mem_rdata(read_data),.irq(32'b0)
    );
    integer reads=0,writes=0,cycles=0;
    always @(posedge clk_pico)if(pico_reset_n)begin
        cycles<=cycles+1;
        if(trap)$fatal(1,"CPU trap pc=%h reads=%0d writes=%0d address=%h",cpu.reg_pc,reads,writes,pico_address);
        // Explicit CRT byte loops initialize 6,924 RAM bytes before native main.
        if(cycles>(REAL_FIRMWARE?700000:150000))$fatal(1,"CPU timeout");
        if(pico_mem_valid && pico_mem_ready)begin
            if(mmio_read)begin
                if(!mmio_response_ready || read_data!==expected)$fatal(1,"Actual CPU consumed wrong MMIO response %h %h %h",pico_address,read_data,expected);
                reads<=reads+1;
            end
            if(pico_mem_wstrb!=0)writes<=writes+1;
            if(REAL_FIRMWARE && pico_address==32'h30000200 && pico_mem_wstrb==15 && pico_mem_wr[0])begin
                $display("PASS actual firmware startup with MMIO pipeline: %0d reads, %0d writes",reads,writes);$finish;
            end
            if(!REAL_FIRMWARE && pico_address==32'h30000000 && pico_mem_wstrb!=0)begin
                if(pico_mem_wr!=32'h600d600d || reads!=1900)$fatal(1,"CPU probe failed %h reads=%0d",pico_mem_wr,reads);
                $display("PASS actual PicoRV32: %0d changing MMIO reads, %0d writes, ROM fetch and byte-banked RAM readback",reads,writes);$finish;
            end
        end
    end
    initial begin repeat(5)@(negedge clk_pico);pico_reset_n=1;end
endmodule
