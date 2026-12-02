//
// sdram.v
//
// Static RAM controller implementation using SDRAM MT48LC16M16A2
//
// Copyright (c) 2015-2019 Sorgelig
//
// Some parts of SDRAM code used from project:
// http://hamsterworks.co.nz/mediawiki/index.php/Simple_SDRAM_Controller
//
// This source file is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published
// by the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version. 
//
// This source file is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of 
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the 
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License 
// along with this program.  If not, see <http://www.gnu.org/licenses/>.
//
// ------------------------------------------
//
// v2.1 - Add universal 8/16 bit mode.

// 20250311 - Timings relaxed for compatability with Pocker SDRAM - dave18
//

module sdram
(
   input             init,        // reset to initialize RAM
   input             clk,         // clock ~100MHz
                                  //
                                  // SDRAM_* - signals to the MT48LC16M16 chip
   inout  reg [15:0] SDRAM_DQ,    // 16 bit bidirectional data bus
   output reg [12:0] SDRAM_A,     // 13 bit multiplexed address bus
   output reg        SDRAM_DQML,  // two byte masks
   output reg        SDRAM_DQMH,  // 
   output reg  [1:0] SDRAM_BA,    // two banks
   output            SDRAM_nCS,   // a single chip select
   output            SDRAM_nWE,   // write enable
   output            SDRAM_nRAS,  // row address select
   output            SDRAM_nCAS,  // columns address select
   output            SDRAM_CKE,   // clock enable
	output            SDRAM_CLK,
                                  //
   input      [24:0] addr,        // 25 bit address for 8bit mode. addr[0] = 0 for 16bit mode for correct operations.
   output      [7:0] dout,        // data output to cpu
   input       [7:0] din,         // data input from cpu
   input             we,          // cpu requests write
   input             rd,          // cpu requests read
   output reg        ready        // dout is valid. Ready to accept new read/write.
);

assign SDRAM_CKE  = 1;
assign SDRAM_nCS  = 0;
assign SDRAM_nRAS = command[2];
assign SDRAM_nCAS = command[1];
assign SDRAM_nWE  = command[0];
assign {SDRAM_DQMH,SDRAM_DQML} = SDRAM_A[12:11];


// no burst configured
localparam BURST_LENGTH        = 3'b000;   // 000=1, 001=2, 010=4, 011=8
localparam ACCESS_TYPE         = 1'b0;     // 0=sequential, 1=interleaved
localparam CAS_LATENCY         = 3'd3;     // AS4C32M16MSA-6BIN: CL3 at 112 MHz
localparam OP_MODE             = 2'b00;    // only 00 (standard operation) allowed
localparam NO_WRITE_BURST      = 1'b1;     // 0= write burst enabled, 1=only single access write
localparam MODE                = {3'b000, NO_WRITE_BURST, OP_MODE, CAS_LATENCY, ACCESS_TYPE, BURST_LENGTH};

// Fixed 112 MHz controller: wait >=200 us before PRECHARGE, independently of APF.
localparam sdram_startup_cycles= 16'd22564;
// 850 cycles plus <=14 cycles of operation/command latency stays below
// the 875-cycle (64 ms /8192 rows) refresh deadline, even when idle.
localparam cycles_per_refresh  = 16'd850;
localparam startup_refresh_max = 16'hffff;

// SDRAM commands
wire [2:0] CMD_NOP             = 3'b111;
wire [2:0] CMD_ACTIVE          = 3'b011;
wire [2:0] CMD_READ            = 3'b101;
wire [2:0] CMD_WRITE           = 3'b100;
wire [2:0] CMD_PRECHARGE       = 3'b010;
wire [2:0] CMD_AUTO_REFRESH    = 3'b001;
wire [2:0] CMD_LOAD_MODE       = 3'b000;

reg [15:0] refresh_count = startup_refresh_max - sdram_startup_cycles;
reg        refresh_due   = 1'b0;
reg        refresh_over  = 1'b0;
reg        st_precharge  = 1'b0;
reg        st_ref1       = 1'b0;
reg        st_ref2       = 1'b0;
reg        st_mode       = 1'b0;
reg        st_ext        = 1'b0;
reg        st_done       = 1'b0;
reg [24:0] new_addr      = 25'd0;
reg  [2:0] command;
reg [24:0] save_addr;

// SDRAM clock rises on clk's falling edge. Capture there, when CL3 data
// from the previous SDRAM edge is guaranteed valid. Relay the captured word
// one full falling-edge cycle later before the rising-edge publication stage.
// This separates the input-register route from the half-cycle fabric transfer;
// both stages retain ordinary setup/hold checks (no timing exception).
// Physical I/O setup/hold and board delay still require fitted qualification.
reg [15:0] read_data;
reg [15:0] read_transfer;
always @(negedge clk) begin
   read_data <= SDRAM_DQ;
   read_transfer <= read_data;
end
reg [15:0] data;
assign dout = save_addr[0] ? data[15:8] : data[7:0];

typedef enum
{
	STATE_STARTUP,
	STATE_OPEN_1, STATE_OPEN_2, STATE_OPEN_3,
	STATE_IDLE,	  STATE_IDLE_1, STATE_IDLE_2, STATE_IDLE_3,
	STATE_IDLE_4, STATE_IDLE_5, STATE_IDLE_6, STATE_IDLE_7,
	STATE_IDLE_8, STATE_IDLE_9
} state_t;

always @(posedge clk) begin
	reg old_we, old_rd;
	reg [CAS_LATENCY+1:0] data_ready_delay;

	reg  [7:0] new_data;
	reg        new_we;
	reg        new_rd;
	reg        save_we = 1;

	state_t state = STATE_STARTUP;

	SDRAM_DQ <= 16'bZ;
	command  <= CMD_NOP;
	refresh_count  <= refresh_count+1'b1;
	refresh_due  <= (state != STATE_STARTUP) && (refresh_count >= cycles_per_refresh - 16'd1);
	refresh_over <= (state != STATE_STARTUP) && (refresh_count >= cycles_per_refresh);
	st_precharge <= (state == STATE_STARTUP) && (refresh_count == startup_refresh_max - 16'd64);
	st_ref1      <= (state == STATE_STARTUP) && (refresh_count == startup_refresh_max - 16'd55);
	st_ref2      <= (state == STATE_STARTUP) && (refresh_count == startup_refresh_max - 16'd46);
	st_mode      <= (state == STATE_STARTUP) && (refresh_count == startup_refresh_max - 16'd37);
	st_ext       <= (state == STATE_STARTUP) && (refresh_count == startup_refresh_max - 16'd28);
	st_done      <= (state == STATE_STARTUP) && (refresh_count == startup_refresh_max);

	data_ready_delay <= {1'b0, data_ready_delay[CAS_LATENCY+1:1]};

	if(data_ready_delay[0]) {ready, data}  <= {1'b1, read_transfer};

	case(state)
		STATE_STARTUP: begin
			SDRAM_A    <= 0;
			SDRAM_BA   <= 0;

			if (st_precharge) begin
				command     <= CMD_PRECHARGE;
				SDRAM_A[10] <= 1;  // all banks
				SDRAM_BA    <= 2'b00;
			end
			if (st_ref1) begin
				command     <= CMD_AUTO_REFRESH;
			end
			if (st_ref2) begin
				command     <= CMD_AUTO_REFRESH;
			end
			if (st_mode) begin
				command     <= CMD_LOAD_MODE;
				SDRAM_A     <= MODE;
			end

			if (st_ext) begin
				command     <= CMD_LOAD_MODE;
				SDRAM_BA    <= 2'b10; // extended mode: full array, full drive
				SDRAM_A     <= 0;
			end

			if(st_done) begin
				state   <= STATE_IDLE;
				ready   <= 1;
				refresh_count <= 46; // elapsed since second startup refresh
				refresh_due   <= 1'b0;
				refresh_over  <= 1'b0;
				st_done       <= 1'b0;
			end
		end

		STATE_IDLE_9: state <= STATE_IDLE_8;
		STATE_IDLE_8: state <= STATE_IDLE_7;
		STATE_IDLE_7: state <= STATE_IDLE_6;
		STATE_IDLE_6: state <= STATE_IDLE_5;
		STATE_IDLE_5: state <= STATE_IDLE_4;
		STATE_IDLE_4: state <= STATE_IDLE_3;
		STATE_IDLE_3: state <= STATE_IDLE_2;
		STATE_IDLE_2: state <= STATE_IDLE_1;
		STATE_IDLE_1: begin
			state      <= STATE_IDLE;
			// mask possible refresh to reduce colliding.
			if(refresh_over) begin
				state    <= STATE_IDLE_9;
				command  <= CMD_AUTO_REFRESH;
				refresh_count <= 0;
				refresh_due   <= 1'b0;
				refresh_over  <= 1'b0;
			end
		end

		STATE_IDLE: begin
			// Priority is to issue a refresh if one is outstanding
			if(refresh_due) begin
				state <= STATE_IDLE_9;
				command <= CMD_AUTO_REFRESH;
				refresh_count <= 0;
				refresh_due   <= 1'b0;
				refresh_over  <= 1'b0;
			end
			else if(new_rd | new_we) begin	//three cycles exceed the 18 ns tRCD limit
				new_we   <= 0;
				new_rd   <= 0;
				save_addr<= new_addr;
				save_we  <= new_we;
				state    <= STATE_OPEN_1;
				command  <= CMD_ACTIVE;
				SDRAM_A  <= new_addr[13:1];
				SDRAM_BA <= new_addr[24:23];
			end
		end

		STATE_OPEN_1: state <= STATE_OPEN_2;  //cycle 1

		STATE_OPEN_2: state <= STATE_OPEN_3;

		STATE_OPEN_3: begin						  //cycle 3
			SDRAM_A     <= {save_we & ~save_addr[0], save_we & save_addr[0], 2'b10, save_addr[22:14]};
			if(save_we) begin				
				command  <= CMD_WRITE;
				SDRAM_DQ <= {new_data[7:0], new_data[7:0]};
				ready    <= 1;
				state    <= STATE_IDLE_9; 
			end
			else begin				
				command  <= CMD_READ;
				data_ready_delay[CAS_LATENCY+1] <= 1;
			state    <= STATE_IDLE_9;
			end
		end
		
		
	endcase


	old_we <= we;
	if(we & ~old_we) {ready, new_we, new_data, new_addr} <= {1'b0, 1'b1, din, addr};

	old_rd <= rd;
	if(rd & ~old_rd) begin
		if(ready & ~save_we & (save_addr[24:1] == addr[24:1])) save_addr[0] <= addr[0];
			else {ready, new_rd, new_addr} <= {1'b0, 1'b1, addr};
	end
	if(init) begin
		state <= STATE_STARTUP;
		refresh_count <= startup_refresh_max - sdram_startup_cycles;
		refresh_due <= 1'b0;
		refresh_over <= 1'b0;
		st_precharge <= 1'b0;
		st_ref1 <= 1'b0;
		st_ref2 <= 1'b0;
		st_mode <= 1'b0;
		st_ext <= 1'b0;
		st_done <= 1'b0;
		command <= CMD_NOP;
		SDRAM_DQ <= 16'bZ;
		data_ready_delay <= 0;
		ready <= 0;
		new_rd <= 0;
		new_we <= 0;
		save_we <= 1; // invalidate same-word read shortcut
	end
end

altddio_out
#(
	.extend_oe_disable("OFF"),
	.intended_device_family("Cyclone V"),
	.invert_output("OFF"),
	.lpm_hint("UNUSED"),
	.lpm_type("altddio_out"),
	.oe_reg("UNREGISTERED"),
	.power_up_high("OFF"),
	.width(1)
)
sdramclk_ddr
(
	.datain_h(1'b0),
	.datain_l(1'b1),
	.outclock(clk),
	.dataout(SDRAM_CLK),
	.aclr(1'b0),
	.aset(1'b0),
	.oe(1'b1),
	.outclocken(1'b1),
	.sclr(1'b0),
	.sset(1'b0)
);

endmodule
