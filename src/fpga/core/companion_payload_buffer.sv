// SPDX-License-Identifier: MIT
// Preparation component, not instantiated by core_top. All control/status
// signals below are in clk_74a. Supervisor crossings/arbitration remain work.
// transfer_done/error must be qualified to the newly owned command epoch.
// Reset only for a proven drained APF lifetime; cancel must use release_request
// and wait for command_drained, never reset an occupied command locally.
module companion_payload_buffer #(
    parameter [31:0] BUFFER_BASE = 32'h00000000
)(
    input wire clk_74a, reset_n,
    input wire start, input wire [8:0] requested_bytes,
    output wire ready, output reg owned, complete,
    input wire transfer_done, input wire [2:0] transfer_error,
    input wire release_request, command_drained,
    input wire bridge_wr, input wire [31:0] bridge_addr, bridge_wr_data,
    input wire cpu_clk, input wire [5:0] cpu_word_addr,
    output wire [31:0] cpu_word_data,
    output reg [8:0] received_bytes,
    output reg [2:0] result_error,
    output reg rejected_start
);
    localparam CONFIGURED = BUFFER_BASE!=0 && BUFFER_BASE[1:0]==0 && BUFFER_BASE<=32'hffffff00;
    reg [63:0] written;
    reg [8:0] length;
    reg settling, release_pending;
    reg [2:0] pending_error;
    wire [31:0] relative = bridge_addr-BUFFER_BASE;
    wire in_window = bridge_addr>=BUFFER_BASE && relative<256 && bridge_addr[1:0]==0;
    wire capture = owned && !complete && bridge_wr && in_window && relative<length;
    assign ready = !owned;
    function automatic [8:0] delivered(input [63:0] bitmap,input [8:0] bytes);
        integer i;
        reg [6:0] words,index;
        reg [63:0] full;
        reg [1:0] pairs [0:31];
        reg [2:0] fours [0:15];
        reg [3:0] eights [0:7];
        reg [4:0] sixteens [0:3];
        reg [5:0] thirtytwos [0:1];
        reg [6:0] count;
        reg [1:0] partial;
        begin
            words=bytes[8:2];
            // Full words carry weight four. Count only words inside bytes.
            for(i=0;i<64;i=i+1)begin
                index=i;
                full[i]=1'b0;
                if(bitmap[i] && index<words)full[i]=1'b1;
            end
            for(i=0;i<32;i=i+1)pairs[i]={1'b0,full[2*i]}+{1'b0,full[2*i+1]};
            for(i=0;i<16;i=i+1)fours[i]={1'b0,pairs[2*i]}+{1'b0,pairs[2*i+1]};
            for(i=0;i<8;i=i+1)eights[i]={1'b0,fours[2*i]}+{1'b0,fours[2*i+1]};
            for(i=0;i<4;i=i+1)sixteens[i]={1'b0,eights[2*i]}+{1'b0,eights[2*i+1]};
            for(i=0;i<2;i=i+1)thirtytwos[i]={1'b0,sixteens[2*i]}+{1'b0,sixteens[2*i+1]};
            count={1'b0,thirtytwos[0]}+{1'b0,thirtytwos[1]};
            // At most one partial word. Counts >=256 exhaust the buffer.
            partial=2'b0;
            if(!bytes[8] && bitmap[bytes[7:2]])partial=bytes[1:0];
            // No final carry chain: full-word bytes have two zero low bits.
            delivered={count,partial};
        end
    endfunction
    // Actual template RAM, two registered ports. Its stored word has the same
    // byte order as the existing IOCTL bridge RAM; CPU lane0 is lowest byte.
    bram_block_dp #(.DATA(32),.ADDR(6)) payload (
        .a_clk(clk_74a),.a_wr(capture),.a_addr(relative[7:2]),
        .a_din({bridge_wr_data[7:0],bridge_wr_data[15:8],bridge_wr_data[23:16],bridge_wr_data[31:24]}),.a_dout(),
        .b_clk(cpu_clk),.b_wr(1'b0),.b_addr(cpu_word_addr),.b_din(32'b0),.b_dout(cpu_word_data)
    );
    always @(posedge clk_74a or negedge reset_n)begin
        if(!reset_n)begin
            owned<=0;complete<=0;written<=0;length<=0;settling<=0;
            release_pending<=0;pending_error<=0;received_bytes<=0;result_error<=0;rejected_start<=0;
        end else begin
            rejected_start<=0;
            if(start)begin
                if(!owned && requested_bytes!=0 && requested_bytes<=256 && CONFIGURED)begin
                    owned<=1;complete<=0;written<=0;length<=requested_bytes;
                    settling<=0;release_pending<=0;received_bytes<=0;result_error<=0;
                end else rejected_start<=1;
            end
            if(capture)written[relative[7:2]]<=1;
            if(owned && transfer_done && !complete && !settling)begin
                settling<=1;pending_error<=transfer_error;
            end
            if(settling)begin
                received_bytes<=delivered(written,length);
                result_error<=pending_error!=0?pending_error:(delivered(written,length)!=length?3'd7:3'd0);
                complete<=1;settling<=0;
            end
            if(owned && release_request)release_pending<=1;
            if(owned && complete && command_drained && (release_pending || release_request))begin
                owned<=0;complete<=0;release_pending<=0;
            end
        end
    end
endmodule
