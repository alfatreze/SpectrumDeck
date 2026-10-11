// Related-clock MMIO response pipeline. The CPU captures the completed fast
// response before publishing ready, so PicoRV32's combinational read path
// starts in its own clock domain. Every handoff retains ordinary setup/hold.
module supervisor_mmio #(
    parameter integer WORDS = 1,
    parameter [WORDS*32-1:0] ADDRESSES = 32'h30000000
)(
    input wire clk_sys, clk_cpu, reset_cpu_n,
    input wire request, consume,
    input wire [31:0] address,
    input wire [WORDS*32-1:0] live_words,
    output wire response_ready,
    output reg [31:0] response_data
);
    wire reset_fast_n;
    reset_release fast_release(clk_sys, reset_cpu_n, reset_fast_n);
    reg pending = 0, cancelled = 0, request_tag = 0;
    reg [31:0] request_address = 0;
    reg response_tag = 0;
    reg captured = 0;
    reg [31:0] fast_data;
    wire completed = response_tag == request_tag;
    assign response_ready = reset_cpu_n && pending && !cancelled && request &&
                            address == request_address && captured;

    always @(posedge clk_cpu or negedge reset_cpu_n) begin
        if (!reset_cpu_n) begin
            pending <= 0; cancelled <= 0; request_tag <= 0; request_address <= 0;
            captured <= 0; response_data <= 0;
        end else if (!pending) begin
            if (request) begin
                request_address <= address;
                request_tag <= ~request_tag;
                pending <= 1;
                cancelled <= 0;
                captured <= 0;
            end
        end else begin
            if (!request || address != request_address) cancelled <= 1;
            // The fast side holds data/tag until this request is consumed.
            // Publish captured data and permission together on a CPU edge.
            if (!captured && completed && !cancelled && request && address == request_address) begin
                response_data <= fast_data;
                captured <= 1;
            end
            // Drain a cancelled request before reusing the tag. Reset cancels
            // both halves immediately, even if the CPU clock has stopped.
            if (completed && (consume || cancelled || !request || address != request_address)) begin
                pending <= 0; cancelled <= 0; captured <= 0;
            end
        end
    end

    reg [WORDS*32-1:0] bank_words;
    reg [31:0] selected_address;
    reg active_tag;
    reg selecting;
    reg [31:0] selected_data;
    always @* begin
        selected_data = 0; // Preserve zero reads at unimplemented 3/4-region addresses.
        for (integer i=0; i<WORDS; i=i+1)
            if (selected_address == ADDRESSES[i*32+:32])
                selected_data = bank_words[i*32+:32];
    end
    always @(posedge clk_sys or negedge reset_fast_n) begin
        if (!reset_fast_n) begin
            bank_words <= 0; selected_address <= 0; selecting <= 0;
            active_tag <= 0; response_tag <= 0; fast_data <= 0;
        end else begin
            // All bits of each word are registered together. This does not
            // make separate CPU reads of independent peripherals atomic.
            bank_words <= live_words;
            if (selecting) begin
                fast_data <= selected_data;
                response_tag <= active_tag;
                selecting <= 0;
            end else if (request_tag != response_tag) begin
                selected_address <= request_address;
                active_tag <= request_tag;
                selecting <= 1;
            end
        end
    end
endmodule
