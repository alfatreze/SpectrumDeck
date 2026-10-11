`timescale 1ns/1ps
module pico_rom_probe #(parameter NEW_ROM=1, REAL_FIRMWARE=0, RAM_DOMAIN=0, ROM_DOMAIN=0, VARIED_WAITS=1, parameter HEX_FILE="probe.hex")
(
    input wire clk_sys, input wire cpu_clk, input wire resetn,
    output reg passed=0, output wire trap,
    output wire [31:0] address, output wire valid,
    output reg [31:0] accepted_transactions=0, output reg [67:0] accepted_tuple=0
);
    wire [31:0] write_data, rom_data;
    wire [3:0] strobes;
    reg ready=0;
    reg [31:0] ram[0:4095];
    integer i;
    initial for(i=0;i<4096;i=i+1) ram[i]=0;
    wire [31:0] actual_ram_data;
    generate if(RAM_DOMAIN!=0) begin : physical_ram
        for(genvar bank=0;bank<4;bank=bank+1) begin : bytes
            spram #(.aw(12),.dw(8)) memory(
                .clk(RAM_DOMAIN==1 ? clk_sys : cpu_clk),.rst(~resetn),
                .ce(valid && address[31:28]==1),.we(strobes[bank]),.oe(1'b1),
                .addr(address[13:2]),.di(write_data[bank*8+:8]),.dout(actual_ram_data[bank*8+:8])
            );
            integer k;
            initial for(k=0;k<4096;k=k+1) memory.mem[k]=0;
        end
    end endgenerate
    wire [31:0] read_data=address[31:28]==0 ? rom_data : address[31:28]==1 ?
        (RAM_DOMAIN==0 ? ram[address[13:2]] : actual_ram_data) : 0;
    generate if(NEW_ROM) begin
        sprom #(.aw(12),.dw(32),.MEM_INIT_FILE(HEX_FILE)) rom(ROM_DOMAIN ? cpu_clk : clk_sys,~resetn,valid&&address[31:28]==0,1'b1,address[13:2],rom_data);
    end else begin
        sprom_legacy #(.aw(12),.dw(32),.MEM_INIT_FILE(HEX_FILE)) rom(ROM_DOMAIN ? cpu_clk : clk_sys,~resetn,valid&&address[31:28]==0,1'b1,address[13:2],rom_data);
    end endgenerate
    picorv32 #(.COMPRESSED_ISA(1),.ENABLE_IRQ(1),.ENABLE_MUL(1),.ENABLE_DIV(1)) cpu(
        .clk(cpu_clk),.resetn(resetn),.trap(trap),.mem_valid(valid),.mem_instr(),
        .mem_ready(ready),.mem_addr(address),.mem_wdata(write_data),.mem_wstrb(strobes),
        .mem_rdata(read_data),.irq(32'b0)
    );
    reg [31:0] cycle=0;
    always @(posedge cpu_clk) begin
        if(!resetn) begin ready<=0;cycle<=0;passed<=0;accepted_transactions<=0;accepted_tuple<=0;end
        else begin
            cycle<=cycle+1;
            // Deterministic varied wait states; data stays stable until accepted.
            ready <= !ready && valid && (!VARIED_WAITS || cycle[1:0]!=0);
            if(valid && ready) begin
                accepted_transactions<=accepted_transactions+1;
                accepted_tuple<={address,strobes,(|strobes ? write_data : read_data)};
                if(address[31:28]==1) begin
                    if(strobes[0]) ram[address[13:2]][7:0]<=write_data[7:0];
                    if(strobes[1]) ram[address[13:2]][15:8]<=write_data[15:8];
                    if(strobes[2]) ram[address[13:2]][23:16]<=write_data[23:16];
                    if(strobes[3]) ram[address[13:2]][31:24]<=write_data[31:24];
                end
                if(!REAL_FIRMWARE && address==32'h30000000 && |strobes) begin
                    if(write_data!=32'h600d600d) $fatal(1,"CPU probe failed: %h",write_data);
                    passed<=1;
                end
                if(REAL_FIRMWARE && address==32'h30000200 && strobes==4'hf && write_data[0]) passed<=1;
            end
        end
    end
endmodule

module tb_pico_rom #(parameter REAL_FIRMWARE=0, COMPARE_RAM=0, COMPARE_ROM_CLOCK=0, VARIED_WAITS=1);
    reg clk_sys=0;
    always #5 clk_sys=~clk_sys;
    reg [3:0] divider=0;
    reg cpu_clk=0,resetn=0;
    always @(posedge clk_sys) begin divider<=divider+1;cpu_clk<=divider==0;end
    wire old_pass,new_pass,old_trap,new_trap,old_valid,new_valid;
    wire [31:0] old_address,new_address,old_count,new_count;
    wire [67:0] old_tuple,new_tuple;
    localparam FILE=REAL_FIRMWARE?"firmware.hex":"probe.hex";
    pico_rom_probe #(.NEW_ROM((COMPARE_RAM || COMPARE_ROM_CLOCK)?1:0),.RAM_DOMAIN(COMPARE_RAM?1:0),.VARIED_WAITS(VARIED_WAITS),.REAL_FIRMWARE(REAL_FIRMWARE),.HEX_FILE(FILE)) old_cpu(clk_sys,cpu_clk,resetn,old_pass,old_trap,old_address,old_valid,old_count,old_tuple);
    pico_rom_probe #(.NEW_ROM(1),.RAM_DOMAIN(COMPARE_RAM?2:0),.ROM_DOMAIN(COMPARE_ROM_CLOCK),.VARIED_WAITS(VARIED_WAITS),.REAL_FIRMWARE(REAL_FIRMWARE),.HEX_FILE(FILE)) new_cpu(clk_sys,cpu_clk,resetn,new_pass,new_trap,new_address,new_valid,new_count,new_tuple);
    initial begin repeat(8) @(negedge cpu_clk);resetn=1;end
    integer cycles=0;
    always @(negedge cpu_clk) if(resetn) begin
        cycles=cycles+1;
        if({old_address,old_valid,old_trap,old_pass,old_count,old_tuple} !== {new_address,new_valid,new_trap,new_pass,new_count,new_tuple})
            $fatal(1,"CPU-visible ROM behavior diverged at cycle %0d",cycles);
        if(old_trap && !old_pass) $fatal(1,"CPU trapped before expected boot/probe result");
        if(old_pass && new_pass) begin
            $display("PASS PicoRV32: real_firmware=%0d actual_ram_clock_comparison=%0d rom_clock_comparison=%0d varied_waits=%0d cycles=%0d accepted_transactions=%0d",REAL_FIRMWARE,COMPARE_RAM,COMPARE_ROM_CLOCK,VARIED_WAITS,cycles,old_count);
            $finish;
        end
        if(cycles>2000000) $fatal(1,"CPU startup/probe timed out");
    end
endmodule
