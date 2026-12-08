//============================================================================
//  Turbosound-FM
// 
//  Copyright (C) 2018 Ilia Sharin
//  Copyright (C) 2018 Sorgelig
//
//  This program is free software; you can redistribute it and/or modify it
//  under the terms of the GNU General Public License as published by the Free
//  Software Foundation; either version 2 of the License, or (at your option)
//  any later version.
//
//  This program is distributed in the hope that it will be useful, but WITHOUT
//  ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
//  FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License for
//  more details.
//
//  You should have received a copy of the GNU General Public License along
//  with this program; if not, write to the Free Software Foundation, Inc.,
//  51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.
//============================================================================


module turbosound
(
	input         RESET,	    // Chip RESET (set all Registers to '0', active high)
	input         CLK,		 // Global clock
	input         CE,        // YM2203 Master Clock enable

	input         ENABLE,
	input         PSG_MIX,
	input         PSG_TYPE,

	input         BDIR,	    // Bus Direction (0 - read , 1 - write)
	input         BC,		    // Bus control
	input   [7:0] DI,	       // Data In
	output  [7:0] DO,	       // Data Out

	output [11:0] CHANNEL_L, // Output channel L
	output [11:0] CHANNEL_R  // Output channel R
);


reg       RESET_s;
reg       BDIR_s;
reg       BC_s;
reg [7:0] DI_s;

always_ff @(posedge CLK) begin
	reg       RESET_d;
	reg       BDIR_d;
	reg       BC_d;
	reg [7:0] DI_d;

	RESET_d <= RESET;
	BDIR_d <= BDIR;
	BC_d <= BC;
	DI_d <= DI;
	
	RESET_s <= RESET_d;
	BDIR_s <= BDIR_d;
	BC_s <= BC_d;
	DI_s <= DI_d;
end


reg ce_div = 1'b0;
wire ce_psg = CE & ce_div;
always_ff @(posedge CLK) begin
	if (RESET_s)
		ce_div <= 1'b0;
	else if (CE)
		ce_div <= ~ce_div;
end

// AY1 selected by default (standard dual-AY/YM2149 TurboSound; 2x YM2149 @ CE/2 = 1.75 MHz)
reg ay_select = 1;
reg ym_wr     = 0;
reg ym_bc     = 0;
reg [7:0] ym_di;

always_ff @(posedge CLK or posedge RESET_s) begin
	reg old_BDIR = 0;
	reg ym_acc = 0;

	if (RESET_s) begin
		ay_select <= 1;
		ym_acc    <= 0;
		ym_wr     <= 0;
		ym_bc     <= 0;
		old_BDIR  <= 0;
	end
	else begin
		ym_wr <= 0;
		old_BDIR <= BDIR_s;
		if (~old_BDIR & BDIR_s) begin
			if (BC_s & &DI_s[7:3]) begin
				ay_select <= DI_s[0];
				ym_acc    <= 0;
			end
			else if (BC_s) begin
				ym_acc <= !DI_s[7:4];
				ym_wr  <= !DI_s[7:4];
			end
			else begin
				ym_wr <= ym_acc;
			end
			ym_bc <= BC_s;
			ym_di <= DI_s;
		end
	end
end

wire [7:0] psg_ch_a_0;
wire [7:0] psg_ch_b_0;
wire [7:0] psg_ch_c_0;
wire [7:0] DO_0;

YM2149 ym2149_0
(
	.CLK(CLK),
	.CE(ce_psg),
	.RESET(RESET_s),
	.BDIR(ym_wr & ~ay_select),
	.BC(ym_wr ? ym_bc : 1'b1),
	.DI(ym_di),
	.DO(DO_0),
	.CHANNEL_A(psg_ch_a_0),
	.CHANNEL_B(psg_ch_b_0),
	.CHANNEL_C(psg_ch_c_0),
	.SEL(1'b0),
	.MODE(PSG_TYPE),
	.ACTIVE(),
	.IOA_in(8'hFF),
	.IOA_out(),
	.IOB_in(8'hFF),
	.IOB_out()
);

wire [7:0] psg_ch_a_1;
wire [7:0] psg_ch_b_1;
wire [7:0] psg_ch_c_1;
wire [7:0] DO_1;

YM2149 ym2149_1
(
	.CLK(CLK),
	.CE(ce_psg),
	.RESET(RESET_s),
	.BDIR(ym_wr & ay_select),
	.BC(ym_wr ? ym_bc : 1'b1),
	.DI(ym_di),
	.DO(DO_1),
	.CHANNEL_A(psg_ch_a_1),
	.CHANNEL_B(psg_ch_b_1),
	.CHANNEL_C(psg_ch_c_1),
	.SEL(1'b0),
	.MODE(PSG_TYPE),
	.ACTIVE(),
	.IOA_in(8'hFF),
	.IOA_out(),
	.IOB_in(8'hFF),
	.IOB_out()
);

assign DO = ay_select ? DO_1 : DO_0;

reg  [8:0] sum_ch_a,sum_ch_b,sum_ch_c;
reg [10:0] psg_l,psg_r;
reg [11:0] ch_l, ch_r;

wire signed [12:0] mix_l = $signed({2'b00, psg_l});
wire signed [12:0] mix_r = $signed({2'b00, psg_r});

always @(posedge CLK) begin

	sum_ch_a <= { 1'b0, psg_ch_a_1 } + { 1'b0, psg_ch_a_0 };
	sum_ch_b <= { 1'b0, psg_ch_b_1 } + { 1'b0, psg_ch_b_0 };
	sum_ch_c <= { 1'b0, psg_ch_c_1 } + { 1'b0, psg_ch_c_0 };

	psg_l <= {1'b0, sum_ch_a, 1'd0} + {2'b00, PSG_MIX ? sum_ch_c : sum_ch_b};
	psg_r <= {1'b0, PSG_MIX ? sum_ch_b : sum_ch_c, 1'd0} + {2'b00, PSG_MIX ? sum_ch_c : sum_ch_b};

	ch_l <= ~ENABLE ? 12'd0 :
	        (!mix_l[12] & mix_l[11])  ? 12'h7FF :
	        (mix_l[12] & ~mix_l[11])  ? 12'h800 : mix_l[11:0];
	ch_r <= ~ENABLE ? 12'd0 :
	        (!mix_r[12] & mix_r[11])  ? 12'h7FF :
	        (mix_r[12] & ~mix_r[11])  ? 12'h800 : mix_r[11:0];
end

assign CHANNEL_L = ch_l;
assign CHANNEL_R = ch_r;

endmodule
