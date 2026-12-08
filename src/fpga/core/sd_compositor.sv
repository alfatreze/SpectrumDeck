// SPDX-License-Identifier: MIT
// Double-buffered 256-entry RGB888 M10K palette and pixel/mask compositor on clk_56.
// CPU writes exclusively to the inactive palette bank (~front_pal_sel); swaps happen atomically at vblank.
module sd_compositor (
    input  wire        clk_pico,
    input  wire        pal_we,
    input  wire [7:0]  pal_waddr,
    input  wire [23:0] pal_wdata,
    input  wire        front_pal_sel_pico,

    input  wire        clk_56,
    input  wire        reset_n,
    input  wire        front_pal_sel,
    input  wire [1:0]  committed_mode,
    input  wire        de,
    input  wire [7:0]  scan_pix_idx,
    input  wire        scan_mask,
    input  wire        scan_valid,
    input  wire [23:0] guest_rgb,
    output reg  [23:0] comp_rgb
);
    // Two 256-entry RGB888 banks (512 x 24b M10K simple dual-port).
    (* ramstyle = "M10K, no_rw_check" *) reg [23:0] pal_ram [0:511];

    always @(posedge clk_pico) begin
        if (pal_we) begin
            pal_ram[{~front_pal_sel_pico, pal_waddr}] <= pal_wdata;
        end
    end

    reg [23:0] pal_rgb_r;
    always @(posedge clk_56) begin
        pal_rgb_r <= pal_ram[{front_pal_sel, scan_pix_idx}];
    end

    localparam [7:0] SCRIM_IDX = 8'd12;

    reg        scan_mask_d1, scan_valid_d1;
    reg [7:0]  scan_pix_idx_d1;
    reg [1:0]  mode_d1;
    reg        de_pre, de_d1;
    reg [23:0] guest_rgb_pre, guest_rgb_d1;

    wire [7:0]  scrim_r   = {2'b00, guest_rgb_d1[23:18]} + {4'b0000, guest_rgb_d1[23:20]};
    wire [7:0]  scrim_g   = {2'b00, guest_rgb_d1[15:10]} + {4'b0000, guest_rgb_d1[15:12]};
    wire [7:0]  scrim_b   = {2'b00, guest_rgb_d1[7:2]}   + {4'b0000, guest_rgb_d1[7:4]};
    wire [23:0] scrim_rgb = {scrim_r, scrim_g, scrim_b};

    always @(posedge clk_56 or negedge reset_n) begin
        if (!reset_n) begin
            scan_mask_d1    <= 1'b0;
            scan_valid_d1   <= 1'b0;
            scan_pix_idx_d1 <= 8'd0;
            mode_d1         <= 2'd0;
            de_pre          <= 1'b0;
            de_d1           <= 1'b0;
            guest_rgb_pre   <= 24'd0;
            guest_rgb_d1    <= 24'd0;
            comp_rgb        <= 24'd0;
        end else begin
            // Match the 2-cycle latency of scanout (1 cycle) + pal_rgb_r M10K lookup (1 cycle)
            scan_mask_d1    <= scan_mask;
            scan_valid_d1   <= scan_valid;
            scan_pix_idx_d1 <= scan_pix_idx;
            mode_d1         <= committed_mode;
            de_pre          <= de;
            de_d1           <= de_pre;
            guest_rgb_pre   <= guest_rgb;
            guest_rgb_d1    <= guest_rgb_pre;

            if (!de_d1) begin
                comp_rgb <= 24'd0;
            end else if (mode_d1 == 2'd0) begin
                comp_rgb <= guest_rgb_d1;
            end else if (mode_d1 == 2'd1) begin
                comp_rgb <= scan_valid_d1 ? pal_rgb_r : 24'd0;
            end else begin
                comp_rgb <= (scan_valid_d1 && scan_mask_d1)
                            ? ((scan_pix_idx_d1 == SCRIM_IDX) ? scrim_rgb : pal_rgb_r)
                            : guest_rgb_d1;
            end
        end
    end
endmodule
