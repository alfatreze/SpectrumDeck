/*  This file is part of JT12.

    JT12 is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    JT12 is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with JT12.  If not, see <http://www.gnu.org/licenses/>.

    Author: Jose Tejada Gomez. Twitter: @topapate
    Version: 1.0
    Date: 14-2-2017
    */

`timescale 1ns / 1ps

module jt12_div(
    input           rst,
    input           clk,
    input           cen,
    input   [1:0]   div_setting,
    output  reg     clk_en,
    output  reg     clk_en_ssg
);

parameter use_ssg=0, num_ch;

reg [3:0] opn_pres, opn_cnt;
reg [2:0] ssg_pres, ssg_cnt;
reg cen_int, cen_ssg_int;

always @(*)
    if( num_ch==6 ) begin
        opn_pres = 4'd5;
        ssg_pres = 3'd3; // unused, really
    end
    else
    casez( div_setting )
        2'b0?: { opn_pres, ssg_pres } = { 4'd2-4'd1, 3'd0 }; // 2
        2'b10: { opn_pres, ssg_pres } = { 4'd6-4'd1, 3'd3 }; // 6 - Default for YM2608
        2'b11: { opn_pres, ssg_pres } = { 4'd3-4'd1, 3'd1 }; // 3 - Default for YM2203
    endcase // div_setting


always @(posedge clk) begin
    if (rst) begin
        opn_cnt    <= 4'd0;
        ssg_cnt    <= 3'd0;
        clk_en     <= 1'b0;
        clk_en_ssg <= 1'b0;
    end else begin
        `ifdef FASTDIV
        // always enabled for fast sims (use with GYM output, timer will not work well)
        clk_en     <= 1'b1;
        clk_en_ssg <= 1'b1;
        `else
        clk_en     <= cen && (opn_cnt == 4'd0);
        clk_en_ssg <= use_ssg ? (cen && (ssg_cnt == 3'd0)) : 1'b0;
        `endif
        if (cen) begin
            opn_cnt <= (opn_cnt == opn_pres) ? 4'd0 : (opn_cnt + 4'd1);
            ssg_cnt <= (ssg_cnt == ssg_pres) ? 3'd0 : (ssg_cnt + 3'd1);
        end
    end
end

endmodule // jt12_div
