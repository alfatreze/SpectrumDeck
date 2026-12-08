// SPDX-License-Identifier: MIT
// Post-mix stereo Audio FX processor running on audio_mclk (12.288 MHz) at 48.000 kHz.
//
// Microcoded single 27x27 signed MAC DSP engine + 1 M10K shared parameter ROM +
// 8 M10K circular delay buffer (~43 audio_mclk cycles per 48 kHz sample).
//
// Design lessons applied:
//   - B-649: Clocked strictly from exact sample_ce (48.000 kHz) and commits (out_l, out_r)
//            atomically on the same clock edge so I2S never sees a split stereo pair.
//   - B-627: Shared 4096x16 M10K circular delay buffer uses pure simple-dual-port RAM with no
//            reset clearing loop (0 MLABs) plus warmup muting until filled.
//   - KB-147: Single 27x27 signed MAC block has no reset branch so Quartus packs input and
//             accumulator registers into 1 Cyclone V hard Variable Precision DSP block.
//   - Saturation clamp / piecewise soft-clip on every processed stage (never wraps) and
//     true bit-exact Off / reserved bypass.
//
// Modes (fx_mode):
//   4'd0:  Off         - Bit-exact bypass
//   4'd1:  Warm        - Dual-shelf low-end body + smooth treble roll-off
//   4'd2:  Room        - Damped early-reflection Haas stereo space (~9 ms L / ~16 ms R)
//   4'd3:  Lounge      - Warm + Room combined
//   4'd4:  Chorus      - Fractional-delay linear-interpolated LFO stereo detune shimmer
//   4'd5:  Hall        - 4-tap damped concert hall reverb (~85 ms window)
//   4'd6:  Wide        - Mid/Side stereo widener + subtle Haas air
//   4'd7:  Arcade      - Punchy low-shelf boost + piecewise soft-clip saturation
//   4'd8:  48K Speaker - Resonant ~1.5 kHz internal 48K speaker band-pass (zero DC)
//   4'd9:  CRT TV      - 1980s RF television ~250 Hz-3.6 kHz band-pass + stereo narrowing
//   4'd10: Tape Deck   - Fractional wow/flutter LFO modulation + warm HF roll-off + soft-clip
//   4'd11: Slapback    - Rhythmic stereo ping-pong echo (~50 ms L / ~80 ms R)
//   4'd12: 8-Bit Crush - 12/6/3 kHz sample-and-hold + 8/6/5-bit quantization
//   4'd13: Pocket Spk  - 240 Hz bass extractor + MAC harmonic exciter + DC blocker + soft-clip
//   4'd14..15: Reserved (bit-exact bypass)
//
// Strength levels (fx_strength):
//   2'd0: Normal
//   2'd1: Boost
//   2'd2: Ultra (2'd3 also maps to Ultra)
`timescale 1ns/1ps
`default_nettype none

module sd_audio_fx (
    input  wire               clk,         // audio_mclk (12.288 MHz)
    input  wire               reset,       // active-high reset
    input  wire        [3:0]  fx_mode,
    input  wire        [1:0]  fx_strength,
    input  wire signed [15:0] in_l,
    input  wire signed [15:0] in_r,
    output reg  signed [15:0] out_l,
    output reg  signed [15:0] out_r
);
    // Exact 12.288 MHz / 256 = 48.000 kHz sample tick
    reg [7:0] div_cnt;
    wire sample_ce = (div_cnt == 8'd255);

    // -------------------------------------------------------------------------
    // Shared 4096x16 M10K circular delay buffer (simple dual-port, 8 M10Ks)
    // -------------------------------------------------------------------------
    (* ramstyle = "M10K, no_rw_check" *) reg signed [15:0] delay_ram [0:4095];
    reg               ram_we;
    reg        [11:0] ram_waddr;
    reg        [11:0] ram_raddr;
    reg signed [15:0] ram_wdata;
    reg signed [15:0] ram_rdata;

`ifndef SYNTHESIS
// synthesis translate_off
    integer init_i;
    initial begin
        for (init_i = 0; init_i < 4096; init_i = init_i + 1) begin
            delay_ram[init_i] = 16'sd0;
        end
    end
// synthesis translate_on
`endif

    always @(posedge clk) begin
        if (ram_we) begin
            delay_ram[ram_waddr] <= ram_wdata;
        end
        ram_rdata <= delay_ram[ram_raddr];
    end

    // -------------------------------------------------------------------------
    // Shared 512x16 M10K parameter ROM (39 slots x 12 words, 1 M10K)
    // Slot layout: [b0, b1, b2, -a1, -a2, dry_g, wet_g, fb_g, side_g, air_g, damp_g, flags]
    //   b0..neg_a2 in Q1.14 (16384 = 1.0)
    //   gains      in Q2.13 ( 8192 = 1.0)
    //   flags: [0]=soft_clip, [1]=mid_side, [2]=interp, [3]=hall, [4]=exciter
    // -------------------------------------------------------------------------
    (* ramstyle = "M10K" *) reg signed [15:0] param_rom [0:511];
    reg        [8:0]  rom_raddr;
    reg signed [15:0] rom_rdata;

    integer rom_i;
    initial begin
        for (rom_i = 0; rom_i < 512; rom_i = rom_i + 1) begin
            param_rom[rom_i] = 16'sd0;
        end

        // Mode 1: Warm [Normal] (base 0)
        param_rom[  0] =  16'sd10628; param_rom[  1] = -16'sd13442; param_rom[  2] =   16'sd3100;
        param_rom[  3] =  16'sd24267; param_rom[  4] =  -16'sd8111; param_rom[  5] =   16'sd8602;
        param_rom[  6] =      16'sd0; param_rom[  7] =   16'sd1024; param_rom[  8] =      16'sd0;
        param_rom[  9] =      16'sd0; param_rom[ 10] =   16'sd2048; param_rom[ 11] =      16'sd0;
        // Mode 1: Warm [Boost] (base 12)
        param_rom[ 12] =   16'sd9180; param_rom[ 13] = -16'sd11370; param_rom[ 14] =   16'sd2476;
        param_rom[ 15] =  16'sd24815; param_rom[ 16] =  -16'sd8643; param_rom[ 17] =   16'sd9421;
        param_rom[ 18] =      16'sd0; param_rom[ 19] =   16'sd1024; param_rom[ 20] =      16'sd0;
        param_rom[ 21] =      16'sd0; param_rom[ 22] =   16'sd2048; param_rom[ 23] =      16'sd0;
        // Mode 1: Warm [Ultra] (base 24)
        param_rom[ 24] =   16'sd7871; param_rom[ 25] =  -16'sd9488; param_rom[ 26] =   16'sd1902;
        param_rom[ 27] =  16'sd25378; param_rom[ 28] =  -16'sd9191; param_rom[ 29] =  16'sd10650;
        param_rom[ 30] =      16'sd0; param_rom[ 31] =   16'sd1024; param_rom[ 32] =      16'sd0;
        param_rom[ 33] =      16'sd0; param_rom[ 34] =   16'sd2048; param_rom[ 35] =      16'sd1;

        // Mode 2: Room [Normal] (base 36)
        param_rom[ 36] =  16'sd16384; param_rom[ 37] =      16'sd0; param_rom[ 38] =      16'sd0;
        param_rom[ 39] =      16'sd0; param_rom[ 40] =      16'sd0; param_rom[ 41] =   16'sd7168;
        param_rom[ 42] =   16'sd2048; param_rom[ 43] =   16'sd1024; param_rom[ 44] =      16'sd0;
        param_rom[ 45] =      16'sd0; param_rom[ 46] =   16'sd2048; param_rom[ 47] =      16'sd0;
        // Mode 2: Room [Boost] (base 48)
        param_rom[ 48] =  16'sd16384; param_rom[ 49] =      16'sd0; param_rom[ 50] =      16'sd0;
        param_rom[ 51] =      16'sd0; param_rom[ 52] =      16'sd0; param_rom[ 53] =   16'sd6144;
        param_rom[ 54] =   16'sd4096; param_rom[ 55] =   16'sd2048; param_rom[ 56] =      16'sd0;
        param_rom[ 57] =      16'sd0; param_rom[ 58] =   16'sd2048; param_rom[ 59] =      16'sd0;
        // Mode 2: Room [Ultra] (base 60)
        param_rom[ 60] =  16'sd16384; param_rom[ 61] =      16'sd0; param_rom[ 62] =      16'sd0;
        param_rom[ 63] =      16'sd0; param_rom[ 64] =      16'sd0; param_rom[ 65] =   16'sd5120;
        param_rom[ 66] =   16'sd6144; param_rom[ 67] =   16'sd2560; param_rom[ 68] =      16'sd0;
        param_rom[ 69] =      16'sd0; param_rom[ 70] =   16'sd2048; param_rom[ 71] =      16'sd0;

        // Mode 3: Lounge [Normal] (base 72)
        param_rom[ 72] =  16'sd10628; param_rom[ 73] = -16'sd13442; param_rom[ 74] =   16'sd3100;
        param_rom[ 75] =  16'sd24267; param_rom[ 76] =  -16'sd8111; param_rom[ 77] =   16'sd8192;
        param_rom[ 78] =   16'sd1024; param_rom[ 79] =   16'sd1024; param_rom[ 80] =      16'sd0;
        param_rom[ 81] =      16'sd0; param_rom[ 82] =   16'sd2048; param_rom[ 83] =      16'sd0;
        // Mode 3: Lounge [Boost] (base 84)
        param_rom[ 84] =   16'sd9180; param_rom[ 85] = -16'sd11370; param_rom[ 86] =   16'sd2476;
        param_rom[ 87] =  16'sd24815; param_rom[ 88] =  -16'sd8643; param_rom[ 89] =   16'sd9011;
        param_rom[ 90] =   16'sd2048; param_rom[ 91] =   16'sd2048; param_rom[ 92] =      16'sd0;
        param_rom[ 93] =      16'sd0; param_rom[ 94] =   16'sd2048; param_rom[ 95] =      16'sd0;
        // Mode 3: Lounge [Ultra] (base 96)
        param_rom[ 96] =   16'sd7871; param_rom[ 97] =  -16'sd9488; param_rom[ 98] =   16'sd1902;
        param_rom[ 99] =  16'sd25378; param_rom[100] =  -16'sd9191; param_rom[101] =   16'sd9830;
        param_rom[102] =   16'sd4096; param_rom[103] =   16'sd2560; param_rom[104] =      16'sd0;
        param_rom[105] =      16'sd0; param_rom[106] =   16'sd2048; param_rom[107] =      16'sd1;

        // Mode 4: Chorus [Normal] (base 108)
        param_rom[108] =  16'sd16384; param_rom[109] =      16'sd0; param_rom[110] =      16'sd0;
        param_rom[111] =      16'sd0; param_rom[112] =      16'sd0; param_rom[113] =   16'sd6144;
        param_rom[114] =   16'sd2048; param_rom[115] =      16'sd0; param_rom[116] =      16'sd0;
        param_rom[117] =      16'sd0; param_rom[118] =   16'sd8192; param_rom[119] =      16'sd4;
        // Mode 4: Chorus [Boost] (base 120)
        param_rom[120] =  16'sd16384; param_rom[121] =      16'sd0; param_rom[122] =      16'sd0;
        param_rom[123] =      16'sd0; param_rom[124] =      16'sd0; param_rom[125] =   16'sd5120;
        param_rom[126] =   16'sd4096; param_rom[127] =      16'sd0; param_rom[128] =      16'sd0;
        param_rom[129] =      16'sd0; param_rom[130] =   16'sd8192; param_rom[131] =      16'sd4;
        // Mode 4: Chorus [Ultra] (base 132)
        param_rom[132] =  16'sd16384; param_rom[133] =      16'sd0; param_rom[134] =      16'sd0;
        param_rom[135] =      16'sd0; param_rom[136] =      16'sd0; param_rom[137] =   16'sd4096;
        param_rom[138] =   16'sd6144; param_rom[139] =      16'sd0; param_rom[140] =      16'sd0;
        param_rom[141] =      16'sd0; param_rom[142] =   16'sd8192; param_rom[143] =      16'sd4;

        // Mode 5: Hall [Normal] (base 144)
        param_rom[144] =  16'sd16384; param_rom[145] =      16'sd0; param_rom[146] =      16'sd0;
        param_rom[147] =      16'sd0; param_rom[148] =      16'sd0; param_rom[149] =   16'sd6144;
        param_rom[150] =   16'sd2048; param_rom[151] =   16'sd1024; param_rom[152] =      16'sd0;
        param_rom[153] =      16'sd0; param_rom[154] =   16'sd2048; param_rom[155] =      16'sd8;
        // Mode 5: Hall [Boost] (base 156)
        param_rom[156] =  16'sd16384; param_rom[157] =      16'sd0; param_rom[158] =      16'sd0;
        param_rom[159] =      16'sd0; param_rom[160] =      16'sd0; param_rom[161] =   16'sd5120;
        param_rom[162] =   16'sd4096; param_rom[163] =   16'sd1638; param_rom[164] =      16'sd0;
        param_rom[165] =      16'sd0; param_rom[166] =   16'sd2048; param_rom[167] =      16'sd8;
        // Mode 5: Hall [Ultra] (base 168)
        param_rom[168] =  16'sd16384; param_rom[169] =      16'sd0; param_rom[170] =      16'sd0;
        param_rom[171] =      16'sd0; param_rom[172] =      16'sd0; param_rom[173] =   16'sd4096;
        param_rom[174] =   16'sd8192; param_rom[175] =   16'sd2048; param_rom[176] =      16'sd0;
        param_rom[177] =      16'sd0; param_rom[178] =   16'sd2048; param_rom[179] =      16'sd9;

        // Mode 6: Wide [Normal] (base 180)
        param_rom[180] =  16'sd16384; param_rom[181] =      16'sd0; param_rom[182] =      16'sd0;
        param_rom[183] =      16'sd0; param_rom[184] =      16'sd0; param_rom[185] =   16'sd8192;
        param_rom[186] =      16'sd0; param_rom[187] =      16'sd0; param_rom[188] =  16'sd12288;
        param_rom[189] =    16'sd512; param_rom[190] =   16'sd8192; param_rom[191] =      16'sd2;
        // Mode 6: Wide [Boost] (base 192)
        param_rom[192] =  16'sd16384; param_rom[193] =      16'sd0; param_rom[194] =      16'sd0;
        param_rom[195] =      16'sd0; param_rom[196] =      16'sd0; param_rom[197] =   16'sd8192;
        param_rom[198] =   16'sd1024; param_rom[199] =      16'sd0; param_rom[200] =  16'sd16384;
        param_rom[201] =   16'sd1024; param_rom[202] =   16'sd8192; param_rom[203] =      16'sd2;
        // Mode 6: Wide [Ultra] (base 204)
        param_rom[204] =  16'sd16384; param_rom[205] =      16'sd0; param_rom[206] =      16'sd0;
        param_rom[207] =      16'sd0; param_rom[208] =      16'sd0; param_rom[209] =   16'sd8192;
        param_rom[210] =   16'sd2048; param_rom[211] =      16'sd0; param_rom[212] =  16'sd20480;
        param_rom[213] =   16'sd2048; param_rom[214] =   16'sd8192; param_rom[215] =      16'sd2;

        // Mode 7: Arcade [Normal] (base 216)
        param_rom[216] =  16'sd16448; param_rom[217] = -16'sd32083; param_rom[218] =  16'sd15651;
        param_rom[219] =  16'sd32086; param_rom[220] = -16'sd15713; param_rom[221] =   16'sd7373;
        param_rom[222] =      16'sd0; param_rom[223] =   16'sd1024; param_rom[224] =      16'sd0;
        param_rom[225] =      16'sd0; param_rom[226] =   16'sd2048; param_rom[227] =      16'sd1;
        // Mode 7: Arcade [Boost] (base 228)
        param_rom[228] =  16'sd16481; param_rom[229] = -16'sd32110; param_rom[230] =  16'sd15646;
        param_rom[231] =  16'sd32113; param_rom[232] = -16'sd15739; param_rom[233] =   16'sd9011;
        param_rom[234] =      16'sd0; param_rom[235] =   16'sd1024; param_rom[236] =      16'sd0;
        param_rom[237] =      16'sd0; param_rom[238] =   16'sd2048; param_rom[239] =      16'sd1;
        // Mode 7: Arcade [Ultra] (base 240)
        param_rom[240] =  16'sd16503; param_rom[241] = -16'sd32126; param_rom[242] =  16'sd15642;
        param_rom[243] =  16'sd32131; param_rom[244] = -16'sd15756; param_rom[245] =  16'sd11059;
        param_rom[246] =      16'sd0; param_rom[247] =   16'sd1024; param_rom[248] =      16'sd0;
        param_rom[249] =      16'sd0; param_rom[250] =   16'sd2048; param_rom[251] =      16'sd1;

        // Mode 8: 48K Speaker [Normal] (base 252)
        param_rom[252] =   16'sd1842; param_rom[253] =      16'sd0; param_rom[254] =  -16'sd1842;
        param_rom[255] =  16'sd28996; param_rom[256] = -16'sd13180; param_rom[257] =  16'sd10240;
        param_rom[258] =      16'sd0; param_rom[259] =   16'sd1024; param_rom[260] =      16'sd0;
        param_rom[261] =      16'sd0; param_rom[262] =   16'sd2048; param_rom[263] =      16'sd0;
        // Mode 8: 48K Speaker [Boost] (base 264)
        param_rom[264] =   16'sd1802; param_rom[265] =      16'sd0; param_rom[266] =  -16'sd1802;
        param_rom[267] =  16'sd29521; param_rom[268] = -16'sd13715; param_rom[269] =  16'sd12288;
        param_rom[270] =      16'sd0; param_rom[271] =   16'sd1024; param_rom[272] =      16'sd0;
        param_rom[273] =      16'sd0; param_rom[274] =   16'sd2048; param_rom[275] =      16'sd1;
        // Mode 8: 48K Speaker [Ultra] (base 276)
        param_rom[276] =   16'sd1773; param_rom[277] =      16'sd0; param_rom[278] =  -16'sd1773;
        param_rom[279] =  16'sd29895; param_rom[280] = -16'sd14097; param_rom[281] =  16'sd15155;
        param_rom[282] =      16'sd0; param_rom[283] =   16'sd1024; param_rom[284] =      16'sd0;
        param_rom[285] =      16'sd0; param_rom[286] =   16'sd2048; param_rom[287] =      16'sd1;

        // Mode 9: CRT TV [Normal] (base 288)
        param_rom[288] =   16'sd1984; param_rom[289] =      16'sd0; param_rom[290] =  -16'sd1984;
        param_rom[291] =  16'sd28577; param_rom[292] = -16'sd12415; param_rom[293] =   16'sd8192;
        param_rom[294] =      16'sd0; param_rom[295] =   16'sd1024; param_rom[296] =   16'sd6144;
        param_rom[297] =      16'sd0; param_rom[298] =   16'sd2048; param_rom[299] =      16'sd2;
        // Mode 9: CRT TV [Boost] (base 300)
        param_rom[300] =   16'sd1912; param_rom[301] =      16'sd0; param_rom[302] =  -16'sd1912;
        param_rom[303] =  16'sd29042; param_rom[304] = -16'sd12908; param_rom[305] =   16'sd9216;
        param_rom[306] =   16'sd1024; param_rom[307] =   16'sd1024; param_rom[308] =   16'sd4096;
        param_rom[309] =      16'sd0; param_rom[310] =   16'sd2048; param_rom[311] =      16'sd2;
        // Mode 9: CRT TV [Ultra] (base 312)
        param_rom[312] =   16'sd1875; param_rom[313] =      16'sd0; param_rom[314] =  -16'sd1875;
        param_rom[315] =  16'sd29364; param_rom[316] = -16'sd13260; param_rom[317] =  16'sd10240;
        param_rom[318] =   16'sd2048; param_rom[319] =   16'sd1024; param_rom[320] =   16'sd2048;
        param_rom[321] =      16'sd0; param_rom[322] =   16'sd2048; param_rom[323] =      16'sd3;

        // Mode 10: Tape Deck [Normal] (base 324)
        param_rom[324] =  16'sd10923; param_rom[325] = -16'sd11299; param_rom[326] =   16'sd3436;
        param_rom[327] =  16'sd20008; param_rom[328] =  -16'sd6683; param_rom[329] =   16'sd4096;
        param_rom[330] =   16'sd4096; param_rom[331] =      16'sd0; param_rom[332] =      16'sd0;
        param_rom[333] =      16'sd0; param_rom[334] =   16'sd4096; param_rom[335] =      16'sd5;
        // Mode 10: Tape Deck [Boost] (base 336)
        param_rom[336] =   16'sd9349; param_rom[337] = -16'sd10600; param_rom[338] =   16'sd3376;
        param_rom[339] =  16'sd22206; param_rom[340] =  -16'sd7948; param_rom[341] =   16'sd3277;
        param_rom[342] =   16'sd5325; param_rom[343] =      16'sd0; param_rom[344] =      16'sd0;
        param_rom[345] =      16'sd0; param_rom[346] =   16'sd4096; param_rom[347] =      16'sd5;
        // Mode 10: Tape Deck [Ultra] (base 348)
        param_rom[348] =   16'sd7508; param_rom[349] =  -16'sd9443; param_rom[350] =   16'sd3198;
        param_rom[351] =  16'sd24674; param_rom[352] =  -16'sd9554; param_rom[353] =   16'sd2867;
        param_rom[354] =   16'sd6554; param_rom[355] =      16'sd0; param_rom[356] =      16'sd0;
        param_rom[357] =      16'sd0; param_rom[358] =   16'sd4096; param_rom[359] =      16'sd5;

        // Mode 11: Slapback [Normal] (base 360)
        param_rom[360] =  16'sd16384; param_rom[361] =      16'sd0; param_rom[362] =      16'sd0;
        param_rom[363] =      16'sd0; param_rom[364] =      16'sd0; param_rom[365] =   16'sd6144;
        param_rom[366] =   16'sd4096; param_rom[367] =   16'sd1024; param_rom[368] =      16'sd0;
        param_rom[369] =      16'sd0; param_rom[370] =   16'sd2048; param_rom[371] =      16'sd0;
        // Mode 11: Slapback [Boost] (base 372)
        param_rom[372] =  16'sd16384; param_rom[373] =      16'sd0; param_rom[374] =      16'sd0;
        param_rom[375] =      16'sd0; param_rom[376] =      16'sd0; param_rom[377] =   16'sd5120;
        param_rom[378] =   16'sd6144; param_rom[379] =   16'sd2048; param_rom[380] =      16'sd0;
        param_rom[381] =      16'sd0; param_rom[382] =   16'sd2048; param_rom[383] =      16'sd0;
        // Mode 11: Slapback [Ultra] (base 384)
        param_rom[384] =  16'sd16384; param_rom[385] =      16'sd0; param_rom[386] =      16'sd0;
        param_rom[387] =      16'sd0; param_rom[388] =      16'sd0; param_rom[389] =   16'sd4096;
        param_rom[390] =   16'sd8192; param_rom[391] =   16'sd2560; param_rom[392] =      16'sd0;
        param_rom[393] =      16'sd0; param_rom[394] =   16'sd2048; param_rom[395] =      16'sd0;

        // Mode 12: 8-Bit Crush (base 396/408/420)
        param_rom[396] =  16'sd16384; param_rom[401] =   16'sd8192; param_rom[406] =   16'sd2048;
        param_rom[408] =  16'sd16384; param_rom[413] =   16'sd8192; param_rom[418] =   16'sd2048;
        param_rom[420] =  16'sd16384; param_rom[425] =   16'sd8192; param_rom[430] =   16'sd2048;

        // Mode 13: Pocket Spk [Normal] (base 432)
        param_rom[432] =      16'sd4; param_rom[433] =      16'sd8; param_rom[434] =      16'sd4;
        param_rom[435] =  16'sd32040; param_rom[436] = -16'sd15672; param_rom[437] =   16'sd7373;
        param_rom[438] =   16'sd2867; param_rom[439] =      16'sd0; param_rom[440] =      16'sd0;
        param_rom[441] =      16'sd0; param_rom[442] =   16'sd2048; param_rom[443] =     16'sd17;
        // Mode 13: Pocket Spk [Boost] (base 444)
        param_rom[444] =      16'sd4; param_rom[445] =      16'sd8; param_rom[446] =      16'sd4;
        param_rom[447] =  16'sd32040; param_rom[448] = -16'sd15672; param_rom[449] =   16'sd7373;
        param_rom[450] =   16'sd4915; param_rom[451] =      16'sd0; param_rom[452] =      16'sd0;
        param_rom[453] =      16'sd0; param_rom[454] =   16'sd2048; param_rom[455] =     16'sd17;
        // Mode 13: Pocket Spk [Ultra] (base 456)
        param_rom[456] =      16'sd4; param_rom[457] =      16'sd8; param_rom[458] =      16'sd4;
        param_rom[459] =  16'sd32040; param_rom[460] = -16'sd15672; param_rom[461] =   16'sd7373;
        param_rom[462] =   16'sd6963; param_rom[463] =      16'sd0; param_rom[464] =      16'sd0;
        param_rom[465] =      16'sd0; param_rom[466] =   16'sd2048; param_rom[467] =     16'sd17;
    end

    always @(posedge clk) begin
        rom_rdata <= param_rom[rom_raddr];
    end

    // -------------------------------------------------------------------------
    // Single 27x27 signed MAC DSP block (KB-147: dedicated always @(posedge clk)
    // with NO reset branch so input/accumulator registers pack inside DSP)
    // -------------------------------------------------------------------------
    reg               mac_ce;
    reg               mac_clr;
    reg signed [26:0] mac_next_a;
    reg signed [26:0] mac_next_b;

    (* multstyle = "dsp" *) reg signed [26:0] mac_a;
    (* multstyle = "dsp" *) reg signed [26:0] mac_b;
    (* multstyle = "dsp" *) reg signed [53:0] mac_acc;

    always @(posedge clk) begin
        mac_a <= mac_next_a;
        mac_b <= mac_next_b;
        if (mac_clr) begin
            mac_acc <= 54'sd0;
        end else if (mac_ce) begin
            mac_acc <= mac_acc + (mac_a * mac_b);
        end
    end

    // -------------------------------------------------------------------------
    // Microcode state & DSP filter history
    // -------------------------------------------------------------------------
    reg [5:0]  mc_step;
    reg [11:0] wr_ptr;
    reg [12:0] warmup_cnt;
    wire       warm_ready = (warmup_cnt == 13'd4096);

    reg [3:0]         mode_r;
    reg [1:0]         str_r;
    reg [8:0]         base_addr_r;
    reg [4:0]         flags_r;
    reg signed [15:0] cur_l, cur_r;
    reg signed [15:0] tap1, tap2, tap3, tap4;
    reg signed [15:0] coeff_tmp, air_g_r, dry_g_r, wet_g_r, side_g_r;

    // 48 kHz LFO accumulator + 14-bit Chorus / 12-bit Tape triangle waves
    reg [15:0] lfo_acc;
    wire [13:0] tri14     = lfo_acc[15] ? ~lfo_acc[14:1] : lfo_acc[14:1];
    wire [13:0] inv_tri14 = ~tri14;
    wire [11:0] wow12     = lfo_acc[12] ? ~lfo_acc[11:0] : lfo_acc[11:0];
    wire [11:0] inv_wow12 = ~wow12;

    // 8-Bit Crush sample-and-hold state (4:1 Normal, 8:1 Boost, 16:1 Ultra)
    reg [3:0]         crush_cnt;
    reg signed [15:0] crush_l, crush_r;

    // Effective strength: map reserved 2'd3 cleanly to Ultra (2'd2)
    wire [1:0] eff_str = (fx_strength == 2'd3) ? 2'd2 : fx_strength;

    // 2nd-order Biquad state (Q17.8 output history for zero low-freq limit cycles)
    reg signed [15:0] bq_x1_l, bq_x2_l, bq_x1_r, bq_x2_r;
    reg signed [24:0] bq_y1_l, bq_y2_l, bq_y1_r, bq_y2_r;

    // 1-pole air absorption (Q16.2) + Pocket Spk exciter DC blocker
    reg signed [18:0] damp_l, damp_r;
    reg signed [19:0] exc_dc_l, exc_dc_r;
    reg signed [19:0] mac_tmp, mac_tmp_r, mix_l_tmp;

    // -------------------------------------------------------------------------
    // Saturation & fixed-point helper functions
    // -------------------------------------------------------------------------
    function automatic signed [15:0] clamp16(input signed [19:0] val);
        begin
            if (val > 20'sd32767)
                clamp16 = 16'sd32767;
            else if (val < -20'sd32768)
                clamp16 = -16'sd32768;
            else
                clamp16 = val[15:0];
        end
    endfunction

    function automatic signed [15:0] soft_clip(input signed [19:0] val);
        reg signed [19:0] shaped;
        begin
            if (val > 20'sd24576)
                shaped = 20'sd20480 + ((val - 20'sd24576) >>> 2);
            else if (val > 20'sd16384)
                shaped = 20'sd16384 + ((val - 20'sd16384) >>> 1);
            else if (val < -20'sd24576)
                shaped = -20'sd20480 + ((val + 20'sd24576) >>> 2);
            else if (val < -20'sd16384)
                shaped = -20'sd16384 + ((val + 20'sd16384) >>> 1);
            else
                shaped = val;
            soft_clip = clamp16(shaped);
        end
    endfunction

    function automatic signed [18:0] clamp19(input signed [20:0] val);
        begin
            if (val > 21'sd262143)
                clamp19 = 19'sd262143;
            else if (val < -21'sd262144)
                clamp19 = -19'sd262144;
            else
                clamp19 = val[18:0];
        end
    endfunction

    function automatic signed [19:0] clamp20(input signed [20:0] val);
        begin
            if (val > 21'sd524287)
                clamp20 = 20'sd524287;
            else if (val < -21'sd524288)
                clamp20 = -20'sd524288;
            else
                clamp20 = val[19:0];
        end
    endfunction

    function automatic signed [24:0] bq_sat(input signed [53:0] acc);
        reg signed [53:0] rounded;
        begin
            rounded = (acc + 54'sd8192) >>> 14;
            if (rounded > 54'sd16777215)
                bq_sat = 25'sd16777215;
            else if (rounded < -54'sd16777216)
                bq_sat = -25'sd16777216;
            else
                bq_sat = rounded[24:0];
        end
    endfunction

    function automatic signed [19:0] mac_s13_to_20(input signed [53:0] acc);
        reg signed [53:0] shifted;
        begin
            shifted = acc >>> 13;
            if (shifted > 54'sd524287)
                mac_s13_to_20 = 20'sd524287;
            else if (shifted < -54'sd524288)
                mac_s13_to_20 = -20'sd524288;
            else
                mac_s13_to_20 = shifted[19:0];
        end
    endfunction

    function automatic signed [19:0] mac_s15_to_20(input signed [53:0] acc);
        reg signed [53:0] shifted;
        begin
            shifted = acc >>> 15;
            if (shifted > 54'sd524287)
                mac_s15_to_20 = 20'sd524287;
            else if (shifted < -54'sd524288)
                mac_s15_to_20 = -20'sd524288;
            else
                mac_s15_to_20 = shifted[19:0];
        end
    endfunction

    function automatic signed [26:0] sx27_16(input signed [15:0] val);
        sx27_16 = $signed({{11{val[15]}}, val});
    endfunction

    function automatic signed [26:0] sx27_17(input signed [16:0] val);
        sx27_17 = $signed({{10{val[16]}}, val});
    endfunction

    function automatic signed [26:0] sx27_20(input signed [19:0] val);
        sx27_20 = $signed({{7{val[19]}}, val});
    endfunction

    // -------------------------------------------------------------------------
    // Combinational delay-address, LFO-fraction, and MAC operand muxes
    // -------------------------------------------------------------------------
    reg [11:0] mod_l, mod_r;
    reg [5:0]  frac_l, frac_r;
    reg [15:0] tri_l_3x, tri_r_3x;
    reg [11:0] k_l, k_r;
    reg [11:0] tap_addr_0, tap_addr_1, tap_addr_2, tap_addr_3;

    always @(*) begin
        tri_l_3x = {2'd0, tri14} + {1'd0, tri14, 1'b0};
        tri_r_3x = {2'd0, inv_tri14} + {1'd0, inv_tri14, 1'b0};

        if (mode_r == 4'd4) begin
            case (str_r)
                2'd1: begin
                    mod_l  = {3'd0, tri14[13:5]};
                    frac_l = {tri14[4:0], 1'b0};
                    mod_r  = {3'd0, inv_tri14[13:5]};
                    frac_r = {inv_tri14[4:0], 1'b0};
                end
                2'd2: begin
                    mod_l  = {2'd0, tri_l_3x[15:6]};
                    frac_l = tri_l_3x[5:0];
                    mod_r  = {2'd0, tri_r_3x[15:6]};
                    frac_r = tri_r_3x[5:0];
                end
                default: begin
                    mod_l  = {4'd0, tri14[13:6]};
                    frac_l = tri14[5:0];
                    mod_r  = {4'd0, inv_tri14[13:6]};
                    frac_r = inv_tri14[5:0];
                end
            endcase
            k_l = 12'd700 + mod_l;
            k_r = 12'd700 + mod_r;
        end else begin
            case (str_r)
                2'd1: begin
                    mod_l  = {5'd0, wow12[11:5]};
                    frac_l = {wow12[4:0], 1'b0};
                    mod_r  = {5'd0, inv_wow12[11:5]};
                    frac_r = {inv_wow12[4:0], 1'b0};
                end
                2'd2: begin
                    mod_l  = {4'd0, wow12[11:4]};
                    frac_l = {wow12[3:0], 2'b00};
                    mod_r  = {4'd0, inv_wow12[11:4]};
                    frac_r = {inv_wow12[3:0], 2'b00};
                end
                default: begin
                    mod_l  = {6'd0, wow12[11:6]};
                    frac_l = wow12[5:0];
                    mod_r  = {6'd0, inv_wow12[11:6]};
                    frac_r = inv_wow12[5:0];
                end
            endcase
            k_l = 12'd280 + mod_l;
            k_r = 12'd280 + mod_r;
        end

        case (mode_r)
            4'd4,
            4'd10: begin
                tap_addr_0 = wr_ptr - k_l;
                tap_addr_1 = wr_ptr - (k_l + 12'd1);
                tap_addr_2 = wr_ptr - k_r;
                tap_addr_3 = wr_ptr - (k_r + 12'd1);
            end
            4'd5: begin
                tap_addr_0 = wr_ptr - 12'd755;
                tap_addr_1 = wr_ptr - 12'd1583;
                tap_addr_2 = wr_ptr - 12'd2689;
                tap_addr_3 = wr_ptr - 12'd3877;
            end
            4'd11: begin
                tap_addr_0 = wr_ptr - 12'd2400;
                tap_addr_1 = wr_ptr - 12'd3840;
                tap_addr_2 = wr_ptr - 12'd2689;
                tap_addr_3 = wr_ptr - 12'd3877;
            end
            default: begin
                tap_addr_0 = wr_ptr - 12'd431;
                tap_addr_1 = wr_ptr - 12'd755;
                tap_addr_2 = wr_ptr - 12'd2689;
                tap_addr_3 = wr_ptr - 12'd3877;
            end
        endcase
    end

    // Derived datapath views
    wire signed [19:0] cur_l_ext  = $signed({{4{cur_l[15]}}, cur_l});
    wire signed [19:0] cur_r_ext  = $signed({{4{cur_r[15]}}, cur_r});
    wire signed [19:0] mid_ext    = (cur_l_ext + cur_r_ext) >>> 1;
    wire signed [19:0] tap3_ext   = $signed({{4{tap3[15]}}, tap3});
    wire signed [19:0] tap4_ext   = $signed({{4{tap4[15]}}, tap4});
    wire signed [19:0] damp_l_i   = $signed({{3{damp_l[18]}}, damp_l[18:2]});
    wire signed [19:0] damp_r_i   = $signed({{3{damp_r[18]}}, damp_r[18:2]});
    wire signed [19:0] fb_base    = damp_l_i + damp_r_i +
                                    (flags_r[3] ? ((tap3_ext >>> 1) + (tap4_ext >>> 1)) : 20'sd0);

    wire signed [16:0] bq_l       = bq_y1_l[24:8];
    wire signed [16:0] bq_r       = bq_y1_r[24:8];
    wire signed [19:0] bq_l_ext   = $signed({{3{bq_l[16]}}, bq_l});
    wire signed [19:0] bq_r_ext   = $signed({{3{bq_r[16]}}, bq_r});
    wire signed [19:0] mid_bq     = (bq_l_ext + bq_r_ext) >>> 1;
    wire signed [19:0] side_bq    = (bq_l_ext - bq_r_ext) >>> 1;

    wire signed [26:0] bq_l_27    = sx27_17(bq_l);
    wire signed [26:0] bq_r_27    = sx27_17(bq_r);
    wire signed [26:0] abs_bq_l   = (bq_l < 17'sd0) ? -bq_l_27 : bq_l_27;
    wire signed [26:0] abs_bq_r   = (bq_r < 17'sd0) ? -bq_r_27 : bq_r_27;

    wire signed [19:0] hall_wet_l = damp_l_i + (tap3_ext >>> 1) + (tap4_ext >>> 1);
    wire signed [19:0] hall_wet_r = damp_r_i + (tap4_ext >>> 1) + (tap3_ext >>> 1);
    wire signed [19:0] wet_in_l   = flags_r[4] ? mac_tmp   : (flags_r[3] ? hall_wet_l : damp_l_i);
    wire signed [19:0] wet_in_r   = flags_r[4] ? mac_tmp_r : (flags_r[3] ? hall_wet_r : damp_r_i);

    wire signed [19:0] mac_s13    = mac_s13_to_20(mac_acc);
    wire signed [19:0] exc_raw    = mac_s15_to_20(mac_acc);

    // Combinational MAC control & operand mux driven strictly by mc_step
    always @(*) begin
        mac_ce     = 1'b0;
        mac_clr    = 1'b0;
        mac_next_a = 27'sd0;
        mac_next_b = 27'sd0;

        case (mc_step)
            6'd0: begin
                mac_clr = 1'b1;
            end

            // Tap L fractional interpolation
            6'd5: begin
                mac_clr    = 1'b1;
                mac_next_a = sx27_16(tap1);
                mac_next_b = flags_r[2] ? (27'sd64 - $signed({21'd0, frac_l})) : 27'sd64;
            end
            6'd6: begin
                mac_ce     = 1'b1;
                mac_next_a = sx27_16(tap2);
                mac_next_b = flags_r[2] ? $signed({21'd0, frac_l}) : 27'sd0;
            end
            6'd7: begin
                mac_ce = 1'b1;
            end

            // Tap R fractional interpolation
            6'd8: begin
                mac_clr    = 1'b1;
                mac_next_a = sx27_16(tap3);
                mac_next_b = flags_r[2] ? (27'sd64 - $signed({21'd0, frac_r})) : 27'sd64;
            end
            6'd9: begin
                mac_ce     = 1'b1;
                mac_next_a = sx27_16(tap4);
                mac_next_b = flags_r[2] ? $signed({21'd0, frac_r}) : 27'sd0;
            end
            6'd10: begin
                mac_ce = 1'b1;
            end

            // Air-damping L & R 1-pole updates
            6'd11: begin
                mac_clr    = 1'b1;
                mac_next_a = $signed({{9{tap1[15]}}, tap1, 2'd0}) - $signed({{8{damp_l[18]}}, damp_l});
                mac_next_b = sx27_16(coeff_tmp);
            end
            6'd12: begin
                mac_ce = 1'b1;
            end
            6'd13: begin
                mac_clr    = 1'b1;
                mac_next_a = $signed({{9{tap2[15]}}, tap2, 2'd0}) - $signed({{8{damp_r[18]}}, damp_r});
                mac_next_b = sx27_16(coeff_tmp);
            end
            6'd14: begin
                mac_ce = 1'b1;
            end

            // 2nd-order Biquad L: b0, b1, b2, -a1, -a2
            6'd15: begin
                mac_clr    = 1'b1;
                mac_next_a = $signed({{3{cur_l[15]}}, cur_l, 8'd0});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd16: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{3{bq_x1_l[15]}}, bq_x1_l, 8'd0});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd17: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{3{bq_x2_l[15]}}, bq_x2_l, 8'd0});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd18: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{2{bq_y1_l[24]}}, bq_y1_l});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd19: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{2{bq_y2_l[24]}}, bq_y2_l});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd20: begin
                mac_ce = 1'b1;
            end

            // 2nd-order Biquad R: b0, b1, b2, -a1, -a2
            6'd21: begin
                mac_clr    = 1'b1;
                mac_next_a = $signed({{3{cur_r[15]}}, cur_r, 8'd0});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd22: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{3{bq_x1_r[15]}}, bq_x1_r, 8'd0});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd23: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{3{bq_x2_r[15]}}, bq_x2_r, 8'd0});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd24: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{2{bq_y1_r[24]}}, bq_y1_r});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd25: begin
                mac_ce     = 1'b1;
                mac_next_a = $signed({{2{bq_y2_r[24]}}, bq_y2_r});
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd26: begin
                mac_ce = 1'b1;
            end

            // Delay feedback product
            6'd27: begin
                mac_clr    = 1'b1;
                mac_next_a = sx27_20(fb_base);
                mac_next_b = sx27_16(rom_rdata);
            end
            6'd28: begin
                mac_ce = 1'b1;
            end

            // Pocket Spk harmonic exciter L (or Haas air) & R
            6'd29: begin
                mac_clr    = 1'b1;
                mac_next_a = flags_r[4] ? bq_l_27 : sx27_20(damp_l_i - damp_r_i);
                mac_next_b = flags_r[4] ? ((bq_l_27 >>> 1) + abs_bq_l) : sx27_16(air_g_r);
            end
            6'd30: begin
                mac_ce = 1'b1;
            end
            6'd31: begin
                mac_clr    = 1'b1;
                mac_next_a = flags_r[4] ? bq_r_27 : 27'sd0;
                mac_next_b = flags_r[4] ? ((bq_r_27 >>> 1) + abs_bq_r) : 27'sd0;
            end
            6'd32: begin
                mac_ce = 1'b1;
            end

            // Final Mix L
            6'd33: begin
                mac_clr    = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(mid_bq) : (flags_r[4] ? sx27_20(cur_l_ext) : bq_l_27);
                mac_next_b = sx27_16(dry_g_r);
            end
            6'd34: begin
                mac_ce     = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(side_bq) : sx27_20(wet_in_l);
                mac_next_b = sx27_16(flags_r[1] ? side_g_r : wet_g_r);
            end
            6'd35: begin
                mac_ce     = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(mac_tmp) : 27'sd0;
                mac_next_b = flags_r[1] ? 27'sd8192 : 27'sd0;
            end
            6'd36: begin
                mac_ce     = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(damp_l_i) : 27'sd0;
                mac_next_b = flags_r[1] ? sx27_16(wet_g_r) : 27'sd0;
            end
            6'd37: begin
                mac_ce = 1'b1;
            end

            // Final Mix R
            6'd38: begin
                mac_clr    = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(mid_bq) : (flags_r[4] ? sx27_20(cur_r_ext) : bq_r_27);
                mac_next_b = sx27_16(dry_g_r);
            end
            6'd39: begin
                mac_ce     = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(-side_bq) : sx27_20(wet_in_r);
                mac_next_b = sx27_16(flags_r[1] ? side_g_r : wet_g_r);
            end
            6'd40: begin
                mac_ce     = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(-mac_tmp) : 27'sd0;
                mac_next_b = flags_r[1] ? 27'sd8192 : 27'sd0;
            end
            6'd41: begin
                mac_ce     = 1'b1;
                mac_next_a = flags_r[1] ? sx27_20(damp_r_i) : 27'sd0;
                mac_next_b = flags_r[1] ? sx27_16(wet_g_r) : 27'sd0;
            end
            6'd42: begin
                mac_ce = 1'b1;
            end

            default: begin
                mac_clr = 1'b0;
            end
        endcase
    end

    // -------------------------------------------------------------------------
    // Main FSM & atomic stereo commit
    // -------------------------------------------------------------------------
    always @(posedge clk or posedge reset) begin
        if (reset) begin
            div_cnt     <= 8'd0;
            mc_step     <= 6'd0;
            wr_ptr      <= 12'd0;
            warmup_cnt  <= 13'd0;
            ram_we      <= 1'b0;
            ram_waddr   <= 12'd0;
            ram_raddr   <= 12'd0;
            ram_wdata   <= 16'sd0;
            rom_raddr   <= 9'd0;
            mode_r      <= 4'd0;
            str_r       <= 2'd0;
            base_addr_r <= 9'd0;
            flags_r     <= 5'd0;
            cur_l       <= 16'sd0;
            cur_r       <= 16'sd0;
            tap1        <= 16'sd0;
            tap2        <= 16'sd0;
            tap3        <= 16'sd0;
            tap4        <= 16'sd0;
            coeff_tmp   <= 16'sd0;
            air_g_r     <= 16'sd0;
            dry_g_r     <= 16'sd0;
            wet_g_r     <= 16'sd0;
            side_g_r    <= 16'sd0;
            lfo_acc     <= 16'd0;
            crush_cnt   <= 4'd0;
            crush_l     <= 16'sd0;
            crush_r     <= 16'sd0;
            bq_x1_l     <= 16'sd0;
            bq_x2_l     <= 16'sd0;
            bq_x1_r     <= 16'sd0;
            bq_x2_r     <= 16'sd0;
            bq_y1_l     <= 25'sd0;
            bq_y2_l     <= 25'sd0;
            bq_y1_r     <= 25'sd0;
            bq_y2_r     <= 25'sd0;
            damp_l      <= 19'sd0;
            damp_r      <= 19'sd0;
            exc_dc_l    <= 20'sd0;
            exc_dc_r    <= 20'sd0;
            mac_tmp     <= 20'sd0;
            mac_tmp_r   <= 20'sd0;
            mix_l_tmp   <= 20'sd0;
            out_l       <= 16'sd0;
            out_r       <= 16'sd0;
        end else begin
            div_cnt <= div_cnt + 8'd1;
            ram_we  <= 1'b0;

            case (mc_step)
                6'd0: begin
                    if (sample_ce) begin
                        cur_l   <= in_l;
                        cur_r   <= in_r;
                        mode_r  <= fx_mode;
                        str_r   <= eff_str;
                        lfo_acc <= lfo_acc + 16'd2;
                        mc_step <= 6'd1;
                    end
                end

                6'd1: begin : blk_addr
                    reg [3:0] mode_m1;
                    reg [5:0] slot_idx;
                    mode_m1     = (mode_r >= 4'd1 && mode_r <= 4'd13) ? (mode_r - 4'd1) : 4'd0;
                    slot_idx    = {2'd0, mode_m1} + {1'd0, mode_m1, 1'b0} + {4'd0, str_r};
                    base_addr_r <= {slot_idx, 3'd0} + {1'd0, slot_idx, 2'd0};
                    ram_raddr   <= tap_addr_0;
                    mc_step     <= 6'd2;
                end

                6'd2: begin
                    rom_raddr <= base_addr_r + 9'd11; // flags
                    ram_raddr <= tap_addr_1;
                    mc_step   <= 6'd3;
                end

                6'd3: begin
                    tap1      <= warm_ready ? ram_rdata : 16'sd0;
                    rom_raddr <= base_addr_r + 9'd10; // damp_g
                    ram_raddr <= tap_addr_2;
                    mc_step   <= 6'd4;
                end

                6'd4: begin
                    flags_r   <= rom_rdata[4:0];
                    tap2      <= warm_ready ? ram_rdata : 16'sd0;
                    ram_raddr <= tap_addr_3;
                    mc_step   <= 6'd5;
                end

                6'd5: begin
                    coeff_tmp <= rom_rdata; // damp_g
                    tap3      <= warm_ready ? ram_rdata : 16'sd0;
                    mc_step   <= 6'd6;
                end

                6'd6: begin
                    tap4    <= warm_ready ? ram_rdata : 16'sd0;
                    mc_step <= 6'd7;
                end

                6'd7: mc_step <= 6'd8;

                6'd8: begin
                    tap1    <= mac_acc[21:6];
                    mc_step <= 6'd9;
                end

                6'd9:  mc_step <= 6'd10;
                6'd10: mc_step <= 6'd11;

                6'd11: begin
                    if (flags_r[2]) begin
                        tap2 <= mac_acc[21:6];
                    end
                    mc_step <= 6'd12;
                end

                6'd12: mc_step <= 6'd13;

                6'd13: begin : blk_damp_l
                    reg signed [20:0] next_dl;
                    next_dl    = $signed({{2{damp_l[18]}}, damp_l}) + $signed({mac_s13[19], mac_s13});
                    damp_l    <= clamp19(next_dl);
                    rom_raddr <= base_addr_r + 9'd0; // b0
                    mc_step   <= 6'd14;
                end

                6'd14: begin
                    rom_raddr <= base_addr_r + 9'd1; // b1
                    mc_step   <= 6'd15;
                end

                6'd15: begin : blk_damp_r
                    reg signed [20:0] next_dr;
                    next_dr    = $signed({{2{damp_r[18]}}, damp_r}) + $signed({mac_s13[19], mac_s13});
                    damp_r    <= clamp19(next_dr);
                    rom_raddr <= base_addr_r + 9'd2; // b2
                    mc_step   <= 6'd16;
                end

                6'd16: begin
                    rom_raddr <= base_addr_r + 9'd3; // -a1
                    mc_step   <= 6'd17;
                end

                6'd17: begin
                    rom_raddr <= base_addr_r + 9'd4; // -a2
                    mc_step   <= 6'd18;
                end

                6'd18: mc_step <= 6'd19;

                6'd19: begin
                    rom_raddr <= base_addr_r + 9'd0; // b0 (R)
                    mc_step   <= 6'd20;
                end

                6'd20: begin
                    rom_raddr <= base_addr_r + 9'd1; // b1 (R)
                    mc_step   <= 6'd21;
                end

                6'd21: begin
                    if (mode_r == 4'd0 || mode_r >= 4'd14) begin
                        bq_x1_l <= 16'sd0;
                        bq_x2_l <= 16'sd0;
                        bq_y1_l <= 25'sd0;
                        bq_y2_l <= 25'sd0;
                    end else begin
                        bq_x2_l <= bq_x1_l;
                        bq_x1_l <= cur_l;
                        bq_y2_l <= bq_y1_l;
                        bq_y1_l <= bq_sat(mac_acc);
                    end
                    rom_raddr <= base_addr_r + 9'd2; // b2 (R)
                    mc_step   <= 6'd22;
                end

                6'd22: begin
                    rom_raddr <= base_addr_r + 9'd3; // -a1 (R)
                    mc_step   <= 6'd23;
                end

                6'd23: begin
                    rom_raddr <= base_addr_r + 9'd4; // -a2 (R)
                    mc_step   <= 6'd24;
                end

                6'd24: mc_step <= 6'd25;

                6'd25: begin
                    rom_raddr <= base_addr_r + 9'd7; // fb_g
                    mc_step   <= 6'd26;
                end

                6'd26: begin
                    rom_raddr <= base_addr_r + 9'd9; // air_g
                    mc_step   <= 6'd27;
                end

                6'd27: begin
                    if (mode_r == 4'd0 || mode_r >= 4'd14) begin
                        bq_x1_r <= 16'sd0;
                        bq_x2_r <= 16'sd0;
                        bq_y1_r <= 25'sd0;
                        bq_y2_r <= 25'sd0;
                    end else begin
                        bq_x2_r <= bq_x1_r;
                        bq_x1_r <= cur_r;
                        bq_y2_r <= bq_y1_r;
                        bq_y1_r <= bq_sat(mac_acc);
                    end
                    rom_raddr <= base_addr_r + 9'd5; // dry_g
                    mc_step   <= 6'd28;
                end

                6'd28: begin
                    air_g_r   <= rom_rdata;
                    rom_raddr <= base_addr_r + 9'd6; // wet_g
                    mc_step   <= 6'd29;
                end

                6'd29: begin : blk_ram_wr
                    reg signed [20:0] fb_sum;
                    fb_sum     = $signed({mid_ext[19], mid_ext}) + $signed({mac_s13[19], mac_s13});
                    ram_we    <= 1'b1;
                    ram_waddr <= wr_ptr;
                    ram_wdata <= clamp16(clamp20(fb_sum));
                    wr_ptr    <= wr_ptr + 12'd1;
                    if (!warm_ready) begin
                        warmup_cnt <= warmup_cnt + 13'd1;
                    end
                    dry_g_r   <= rom_rdata;
                    rom_raddr <= base_addr_r + 9'd8; // side_g
                    mc_step   <= 6'd30;
                end

                6'd30: begin
                    wet_g_r <= rom_rdata;
                    mc_step <= 6'd31;
                end

                6'd31: begin : blk_exc_l
                    reg signed [20:0] hp_l, dc_step_l;
                    side_g_r <= rom_rdata;
                    if (flags_r[4]) begin
                        dc_step_l = $signed({exc_dc_l[19], exc_dc_l}) +
                                    (($signed({exc_raw[19], exc_raw}) - $signed({exc_dc_l[19], exc_dc_l})) >>> 6);
                        hp_l      = $signed({exc_raw[19], exc_raw}) - $signed({exc_dc_l[19], exc_dc_l});
                        exc_dc_l <= clamp20(dc_step_l);
                        mac_tmp  <= clamp20(hp_l);
                    end else begin
                        mac_tmp  <= mac_s13;
                    end
                    mc_step <= 6'd32;
                end

                6'd32: mc_step <= 6'd33;

                6'd33: begin : blk_exc_r
                    reg signed [20:0] hp_r, dc_step_r;
                    if (flags_r[4]) begin
                        dc_step_r = $signed({exc_dc_r[19], exc_dc_r}) +
                                    (($signed({exc_raw[19], exc_raw}) - $signed({exc_dc_r[19], exc_dc_r})) >>> 6);
                        hp_r      = $signed({exc_raw[19], exc_raw}) - $signed({exc_dc_r[19], exc_dc_r});
                        exc_dc_r <= clamp20(dc_step_r);
                        mac_tmp_r <= clamp20(hp_r);
                    end
                    mc_step <= 6'd34;
                end

                6'd34: mc_step <= 6'd35;
                6'd35: mc_step <= 6'd36;
                6'd36: mc_step <= 6'd37;
                6'd37: mc_step <= 6'd38;

                6'd38: begin
                    mix_l_tmp <= mac_s13;
                    mc_step   <= 6'd39;
                end

                6'd39: mc_step <= 6'd40;
                6'd40: mc_step <= 6'd41;
                6'd41: mc_step <= 6'd42;
                6'd42: mc_step <= 6'd43;

                6'd43: begin : blk_commit
                    reg signed [19:0] mix_r_val;
                    reg signed [15:0] next_crush_l, next_crush_r;
                    reg signed [15:0] next_out_l, next_out_r;

                    mix_r_val = mac_s13;

                    // Sample-and-hold + bit-depth quantization per str_r
                    case (str_r)
                        2'd1: begin
                            if (crush_cnt[2:0] == 3'd0) begin
                                next_crush_l = $signed({cur_l[15:10], 10'h000});
                                next_crush_r = $signed({cur_r[15:10], 10'h000});
                            end else begin
                                next_crush_l = crush_l;
                                next_crush_r = crush_r;
                            end
                        end
                        2'd2: begin
                            if (crush_cnt[3:0] == 4'd0) begin
                                next_crush_l = $signed({cur_l[15:11], 11'h000});
                                next_crush_r = $signed({cur_r[15:11], 11'h000});
                            end else begin
                                next_crush_l = crush_l;
                                next_crush_r = crush_r;
                            end
                        end
                        default: begin
                            if (crush_cnt[1:0] == 2'd0) begin
                                next_crush_l = $signed({cur_l[15:8], 8'h00});
                                next_crush_r = $signed({cur_r[15:8], 8'h00});
                            end else begin
                                next_crush_l = crush_l;
                                next_crush_r = crush_r;
                            end
                        end
                    endcase
                    crush_l   <= next_crush_l;
                    crush_r   <= next_crush_r;
                    crush_cnt <= crush_cnt + 4'd1;

                    if (mode_r == 4'd0 || mode_r >= 4'd14) begin
                        next_out_l = cur_l;
                        next_out_r = cur_r;
                    end else if (mode_r == 4'd12) begin
                        next_out_l = next_crush_l;
                        next_out_r = next_crush_r;
                    end else if (flags_r[0]) begin
                        next_out_l = soft_clip(mix_l_tmp);
                        next_out_r = soft_clip(mix_r_val);
                    end else begin
                        next_out_l = clamp16(mix_l_tmp);
                        next_out_r = clamp16(mix_r_val);
                    end

                    // Atomic stereo commit
                    out_l   <= next_out_l;
                    out_r   <= next_out_r;
                    mc_step <= 6'd0;
                end

                default: mc_step <= 6'd0;
            endcase
        end
    end
endmodule
