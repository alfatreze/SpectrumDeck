#!/usr/bin/env python3
"""Generate a fixture around the actual IOCTL block; do not clone its FSM."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
s=(ROOT/'src/fpga/core/core_top.sv').read_text()
a=s.index('always @(posedge ce_7mp or negedge pico_reset_n)');b=s.index('\nendmodule',a)
block=s[a:b].rstrip()
header='''module ioctl_under_test(input clk, pico_reset_n, ioctl_download_req,
 input [31:0] ioctl_size_req, input [47:0] requested_offset,
 input ioctl_wait, pico_ioctl_complete_ack, o_ack_flag, target_dataslot_ack_s,
 target_dataslot_done_s, input [2:0] target_dataslot_err_s,
 output reg bridge_wstrb, ioctl_wr, ioctl_complete, ioctl_download,
 output reg [31:0] ioctl_addr, target_dataslot_length, target_dataslot_slotoffset,
 output reg [15:0] target_dataslot_slotoffset_48,
 output reg [2:0] ioctl_error, output reg [4:0] ioctl_state,
 output reg [7:0] ioctl_dout);
 wire ce_7mp=clk;
 wire [31:0] ioctl_addr_l_req=requested_offset[31:0];
 wire [15:0] ioctl_addr_h_req=requested_offset[47:32];
 wire [15:0] ioctl_id_req=16'h100;
 wire ioctl_upload_req=0,ram_ready=1;
 wire [31:0] bridgeram_rd_data_ioctl=32'h03020100;
 reg ioctl_old_download_req,ioctl_old_upload_req,bridge_req;
 reg [15:0] ioctl_id,target_dataslot_id;
 reg [31:0] ioctl_size,target_dataslot_bridgeaddr,target_buffer_param_struct,target_buffer_resp_struct;
 reg [47:0] ioctl_addr_offset;
 reg [9:0] ioctl_bytes_to_send;
 reg target_dataslot_read,target_dataslot_read_48,target_dataslot_write,target_dataslot_write_48,target_dataslot_getfile,target_dataslot_openfile;
'''
p=ROOT/'build/bridge-mailbox-test/ioctl-under-test.svh';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(header+block+'\nendmodule\n')
