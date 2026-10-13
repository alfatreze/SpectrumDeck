// Bridge-domain metadata observer. Exclusive read-only datatable port required.
// Parent supplies configured slot ID, real APF allcomplete/write/update signals.
// Joint transport lifetime reset only; local cancel/Reset Enter must not clear it.
module companion_catalog_metadata (
 input wire clk, reset_n, configured,
 input wire [15:0] catalog_slot,
 input wire allcomplete, table_write, slot_update,
 input wire [15:0] update_id,
 input wire [31:0] update_size,
 output reg [9:0] table_address,
 input wire [31:0] table_q,
 output reg changed, resolved, present, duplicate,
 output reg [47:0] size_bytes,
 output reg [31:0] epoch
);
 reg complete_previous;
 reg [2:0] state;
 reg [4:0] row;
 reg found, clash;
 reg [47:0] found_size;
 reg [31:0] id_word;
 localparam STOP=0, WAIT_ID1=1, WAIT_ID2=2, ID=3,
            WAIT_SIZE1=4, WAIT_SIZE2=5, SIZE=6;
 always @(posedge clk or negedge reset_n) begin
  if (!reset_n) begin
   complete_previous<=0;state<=STOP;row<=0;table_address<=0;
   found<=0;clash<=0;found_size<=0;id_word<=0;
   changed<=0;resolved<=0;present<=0;duplicate<=0;size_bytes<=0;epoch<=0;
  end else begin
   changed<=0;complete_previous<=allcomplete;
   if (!configured) begin
    state<=STOP;resolved<=0;present<=0;duplicate<=0;size_bytes<=0;
    if(resolved || present || duplicate)begin changed<=1;epoch<=epoch+1'b1;end
   end else if (slot_update && update_id==catalog_slot) begin
    // Each actual 008A execution is a new epoch, even for identical size.
    state<=STOP;resolved<=1;present<=1;duplicate<=0;
    size_bytes<={16'b0,update_size};changed<=1;epoch<=epoch+1'b1;
   end else if (table_write || (allcomplete != complete_previous)) begin
    // Every write aborts the old scan; two wait edges precede sampling.
    state<=allcomplete ? WAIT_ID1 : STOP;row<=0;table_address<=0;
    found<=0;clash<=0;found_size<=0;
    resolved<=0;present<=0;duplicate<=0;size_bytes<=0;
    changed<=1;epoch<=epoch+1'b1;
   end else if (!allcomplete && state!=STOP) begin
    state<=STOP;resolved<=0;present<=0;duplicate<=0;size_bytes<=0;
    changed<=1;epoch<=epoch+1'b1;
   end else begin
    case(state)
     WAIT_ID1:state<=WAIT_ID2;
     WAIT_ID2:state<=ID;
     ID:begin id_word<=table_q;table_address<={4'b0,row,1'b1};state<=WAIT_SIZE1;end
     WAIT_SIZE1:state<=WAIT_SIZE2;
     WAIT_SIZE2:state<=SIZE;
     SIZE:begin
      if (id_word[15:0]==catalog_slot) begin
       if(found)clash<=1;
       found<=1;found_size<={id_word[31:16],table_q};
      end
      if(row==31)begin
       resolved<=1;present<=found || id_word[15:0]==catalog_slot;
       duplicate<=clash || (found && id_word[15:0]==catalog_slot);
       size_bytes<=(clash || (found && id_word[15:0]==catalog_slot)) ? 48'b0 :
                   (id_word[15:0]==catalog_slot ? {id_word[31:16],table_q} : found_size);
       changed<=1;epoch<=epoch+1'b1;state<=STOP;
      end else begin row<=row+1'b1;table_address<={4'b0,(row+5'd1),1'b0};state<=WAIT_ID1;end
     end
     default:state<=STOP;
    endcase
   end
  end
 end
endmodule
