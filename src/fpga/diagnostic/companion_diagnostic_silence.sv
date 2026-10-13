// SPDX-License-Identifier: MIT
// 12.288MHz master clock /256 =48kHz stereo I2S LRCK, all samples zero.
// Reset releases locally; only constant-zero data, never an unqualified sample.
module companion_diagnostic_silence(
 input wire audio_mclk,reset_n,output wire audio_lrck,audio_dac
);
 reg [7:0] phase;
 always @(posedge audio_mclk or negedge reset_n)
  if(!reset_n)phase<=0;else phase<=phase+1'b1;
 assign audio_lrck=phase[7];assign audio_dac=1'b0;
endmodule
