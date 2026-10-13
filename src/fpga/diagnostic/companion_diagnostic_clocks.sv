// SPDX-License-Identifier: MIT
// Vendor-generated PLLs; no behavioral clock substitutes in synthesis.
// Parent owns cold/reset recovery. PLL lock loss is not evidence of host drain.
module companion_diagnostic_clocks(
 input wire clk_74a,pll_reset,
 output wire supervisor_clk,pixel_clk,pixel_clk_90,
 output wire supervisor_locked,pixel_locked
);
 spectrumdeck_main_pll supervisor(
  .refclk(clk_74a),.rst(pll_reset),.outclk_0(),.outclk_1(),.outclk_2(supervisor_clk),.locked(supervisor_locked));
 spectrumdeck_diagnostic_pixel_pll pixel(
  .refclk(clk_74a),.rst(pll_reset),.outclk_0(pixel_clk),.outclk_1(pixel_clk_90),.locked(pixel_locked));
endmodule
