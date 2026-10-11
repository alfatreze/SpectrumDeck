`timescale 1ns/1ps
module tb_supervisor_mmio #(parameter integer CLOCK_DELAY_NS=0, CLOCK_HIGH_CYCLES=1);
    reg clk_sys=0,clk_pico=0,run_cpu=1,pico_reset_n=0;
    always #5 clk_sys=~clk_sys;
    reg [3:0] divider=0;
    always @(posedge clk_sys) divider<=divider+1;
    generate if(CLOCK_DELAY_NS==0) begin
        always @(posedge clk_sys) if(run_cpu)clk_pico<=divider<CLOCK_HIGH_CYCLES;
    end else begin
        always @(posedge clk_sys) if(run_cpu)clk_pico<=#(CLOCK_DELAY_NS)(divider<CLOCK_HIGH_CYCLES);
    end endgenerate
    reg valid=0,consume=0;reg [31:0] address=0;
    reg [575:0] fields=0,previous_fields=0;
    reg [31:0] cycle=0;
    always @(posedge clk_sys) begin
        cycle<=cycle+1;previous_fields<=fields;
        for(integer i=0;i<18;i=i+1) fields[i*32+:32]<={cycle[15:0],~cycle[15:0]}^(32'h7351ab20+i*32'h107001);
    end
    wire [31:0] data,sample_address,reference_data;wire ready,sampling;
    mmio_wiring dut(clk_sys,clk_pico,pico_reset_n,valid,consume,address,4'b0,fields,data,ready,sample_address,sampling);
    mmio_reference reference(sample_address,previous_fields,reference_data);
    reg [31:0] expected;integer sampled=0,reads=0;
    time last_cpu_edge=0;
    always @(posedge clk_pico) last_cpu_edge=$time;
    // The response must be published by the CPU clock, not by a fast-clock
    // edge feeding PicoRV32's combinational memory/decoder path directly.
    always @(dut.mmio_response.response_data)
        if(pico_reset_n && $time!=last_cpu_edge)
            $fatal(1,"Response changed outside CPU capture edge");
    always @(posedge clk_sys) if(pico_reset_n && sampling) begin expected<=reference_data;sampled<=sampled+1;end
    always @(negedge clk_sys) if(ready && data!==expected)$fatal(1,"Coherent word mismatch address=%h got=%h expected=%h",address,data,expected);
    task transaction(input [31:0] addr,input integer hold_cycles);
        reg [31:0] held;integer timeout;
        begin
            @(negedge clk_pico);address=addr;valid=1;consume=0;timeout=0;
            while(!ready)begin @(negedge clk_pico);timeout=timeout+1;if(timeout>8)$fatal(1,"MMIO response timeout");end
            held=data;
            repeat(hold_cycles)begin @(negedge clk_pico);if(!ready||data!==held)$fatal(1,"Response changed while waiting for CPU");end
            consume=1;@(negedge clk_pico);consume=0;valid=0;reads=reads+1;
            if(ready)$fatal(1,"Ready without request");
        end
    endtask
    reg [31:0] addresses[0:18];
    initial begin
        addresses[0]=32'h300000f0;addresses[1]=32'h30000200;addresses[2]=32'h30000204;addresses[3]=32'h30000208;
        addresses[4]=32'h40000004;addresses[5]=32'h40000008;addresses[6]=32'h4000000c;addresses[7]=32'h40000010;
        addresses[8]=32'h4000001c;addresses[9]=32'h40000020;addresses[10]=32'h40000024;addresses[11]=32'h40000100;
        addresses[12]=32'h40000104;addresses[13]=32'h40000110;addresses[14]=32'h4000011c;addresses[15]=32'h40000204;
        addresses[16]=32'h40000400;addresses[17]=32'h40000404;addresses[18]=32'h4000ffff;
        repeat(3)@(negedge clk_pico);pico_reset_n=1;
        for(integer n=0;n<200;n=n+1)transaction(addresses[n%19],n%4);
        // Cancellation/address replacement never acknowledges the prior response.
        @(negedge clk_pico);valid=1;address=32'h40000100;
        @(negedge clk_pico);address=32'h4000011c;
        #1;if(ready)$fatal(1,"Old response accepted for new address");
        repeat(5)@(negedge clk_pico);
        if(!ready)$fatal(1,"Cancelled transaction did not drain/restart");
        consume=1;@(negedge clk_pico);valid=0;consume=0;
        // Same-address transactions with valid held high require a fresh tag.
        transaction(32'h40000100,0);
        @(negedge clk_pico);valid=1;address=32'h40000100;
        while(!ready)@(negedge clk_pico);
        consume=1;@(negedge clk_pico);consume=0;
        #1;if(ready)$fatal(1,"Acknowledged response was reused");
        while(!ready)@(negedge clk_pico);
        consume=1;@(negedge clk_pico);valid=0;consume=0;
        // Stop the CPU while a response is held, then reset both halves.
        @(negedge clk_pico);valid=1;address=32'h40000100;
        while(!ready)@(negedge clk_pico);
        run_cpu=0;repeat(20)@(negedge clk_sys);pico_reset_n=0;valid=0;
        repeat(8)@(negedge clk_sys);if(ready)$fatal(1,"Reset published a stale response");
        run_cpu=1;repeat(3)@(negedge clk_pico);pico_reset_n=1;
        transaction(32'h4000011c,2);
        $display("PASS supervisor MMIO: %0d accepted reads, %0d coherent reference samples; hold, cancellation, repeated-address, stopped-clock reset",reads,sampled);$finish;
    end
    initial begin #2000000;$fatal(1,"MMIO fixture timeout");end
endmodule
