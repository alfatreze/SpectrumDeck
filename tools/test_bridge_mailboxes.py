#!/usr/bin/env python3
"""Simulate the actual mailbox/reset/adapter RTL, with protocol scoreboards."""
from pathlib import Path
import json
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / 'build/bridge-mailbox-test'
    out.mkdir(parents=True, exist_ok=True)
    sources = [ROOT / 'src/fpga/core' / (name + '.sv')
               for name in ['reset_release', 'cdc_mailbox', 'bridge_mailboxes', 'track_time_rom', 'controller_snapshot', 'ioctl_guest_port', 'video_handoff', 'saa_bus_port']]
    results = []
    subprocess.run(['python3', str(ROOT / 'tools/extract_ioctl_test.py')], check=True)
    core = (ROOT / 'src/fpga/core/core_top.sv').read_text()
    start = core.index('reg [1:0] mmc_mode;')
    end = core.index('//wire       mmc_reset', start)
    mmc = core[start:end]
    if 'if(!guest_reset_n) vhd_en <= 0;' not in mmc:
        raise RuntimeError('MMC reset consumer is not using the local guest release')
    (out / 'guest-mmc-under-test.svh').write_text(mmc)
    start=core.index(' reg hs_prev;')
    end=core.index('/*reg new_vmode', start)
    formatter=core[start:end].replace("wire [23:0] video_slot_rgb = {10'b0, status[4], 10'b0, 3'b0};", '')
    (out / 'video-formatter-under-test.svh').write_text(formatter)
    saa=(ROOT/'src/fpga/core/saa1099.sv').read_text()
    start=saa.index('reg [7:0] amplit0');end=saa.index('wire [21:0] out0;',start)
    header='''module saa_registers(input clk_sys,rst_n,cs_n,a0,wr_n,
 input [7:0] din,output [172:0] state,output write_pulse);
'''
    footer='''assign state={amplit0,amplit1,amplit2,amplit3,amplit4,amplit5,
 freq0,freq1,freq2,freq3,freq4,freq5,oct10,oct32,oct54,
 freqenable,noiseenable,noisegen,envelope0,envelope1,ctrl,addr};
 assign write_pulse=wr;
 endmodule
'''
    (out/'saa-registers-under-test.svh').write_text(header+saa[start:end]+footer)
    start = core.index('reg  [24:0] ram_addr;')
    end = core.index('wire dram_cs;', start)
    memory = core[start:end]
    # Wrap the actual guest-memory mux; other machine masters stay idle.
    header = '''module ioctl_memory_mux(input clk_sys, ioctl_download_sys, ioctl_wr_sys,
 input [31:0] ioctl_addr_sys, input [7:0] ioctl_dout_sys,
 input [15:0] ioctl_id_sys, input [7:0] ioctl_index_sys,
 output reg [24:0] ram_addr, output reg [7:0] ram_din,
 output reg ram_we, ram_rd, input ioctl_rom_load_sys);
 wire reset=0, nBUSACK=0, nBUSRQ=~ioctl_download_sys;
 wire snap_reset=0,snap_wr=0,tape_req=0,mmc_ram_en=0,page_special=0;
 wire nMREQ=1,nRD=1,nWR=1,plusd_mem=0,mf128_mem=0;
 wire [24:0] snap_addr=0,tape_addr=0;
 wire [7:0] snap_data=0,cpu_dout=0;
 wire [3:0] mmc_ram_bank=0;
 wire [15:0] addr=0;
 wire [1:0] page_rom=0,page_reg_plus3=0;
 wire [7:0] page_ram=0;
'''
    start = memory.index('reg [24:0] load_addr;')
    (out / 'guest-memory-under-test.svh').write_text(header + memory[start:] + '\nendmodule\n')
    # Icarus rejects Quartus's procedural inout-reg extension. Keep the real
    # FSM, expose its write driver through an ordinary resolved bidirectional net.
    sdram = (ROOT / 'src/fpga/core/sdram.sv').read_text()
    sdram = sdram.replace('inout  reg [15:0] SDRAM_DQ', 'inout wire [15:0] SDRAM_DQ')
    sdram = sdram.replace('reg  [2:0] command;', '')
    sdram = sdram.replace('assign SDRAM_CKE', 'reg [2:0] command;\nreg [15:0] dq_driver;\nassign SDRAM_DQ = dq_driver;\nassign SDRAM_CKE', 1)
    sdram = sdram.replace('SDRAM_DQ <=', 'dq_driver <=').replace('SDRAM_DQ     <=', 'dq_driver     <=')
    (out / 'sdram-under-test.sv').write_text(sdram)
    # Icarus also needs explicit variable output type and declarations before
    # continuous assignments/always_comb; leave snapshot decoding unchanged.
    for relative, output in [('src/fpga/core/snap_loader.sv', 'snapshot-under-test.sv'),
                             ('tests/reference/snap_loader_original.sv', 'snapshot-original.sv')]:
        snap = (ROOT / relative).read_text()
        snap = snap.replace('output  [24:0] addr,', 'output reg [24:0] addr,')
        a=snap.index('assign REG =');b=snap.index('reg [211:0] snap_REG;')
        c=snap.index('always_comb begin');d=snap.index('reg        hdrv1;')
        e=snap.index('always_ff @(posedge clk_sys)')
        snap = snap[:a]+snap[b:c]+snap[d:e]+snap[a:b]+snap[c:d]+snap[e:]
        (out / output).write_text(snap)
    tops = ['tb_cdc_mailbox', 'tb_bridge_mailboxes', 'tb_core_bridge_cmd', 'tb_ioctl_transfer', 'tb_track_time_rom', 'tb_guest_reset', 'tb_controller_snapshot', 'tb_ioctl_guest_port', 'tb_video_handoff', 'tb_saa_bus_port', 'tb_snapshot_header', 'tb_ioctl_rom_route']
    cases = [(top, [], top) for top in tops] + [
        ('tb_saa_bus_port', [f'-Ptb_saa_bus_port.PHASE_NS={phase}'], f'tb_saa_bus_port-phase-{phase}') for phase in [5,9]]
    for top, flags, label in cases:
        exe = out / (label + '.vvp')
        subprocess.run([shutil.which('iverilog'), '-g2012', '-I', str(out), '-s', top, *flags, '-o', str(exe),
                        *map(str, sources), *([str(ROOT / 'src/fpga/core/core_bridge_cmd.v'), str(ROOT / 'src/fpga/apf/common.v')] if top == 'tb_core_bridge_cmd' else []), *([str(out / 'sdram-under-test.sv'), str(out / 'snapshot-under-test.sv')] if top == 'tb_ioctl_guest_port' else []), *([str(out / 'snapshot-under-test.sv'), str(out / 'snapshot-original.sv')] if top == 'tb_snapshot_header' else []), str(ROOT / 'tests' / (top + '.sv'))], check=True)
        run = subprocess.run([shutil.which('vvp'), str(exe)], capture_output=True, text=True, timeout=30)
        (out / (label + '.log')).write_text(run.stdout + run.stderr)
        if run.returncode or 'PASS ' not in run.stdout:
            raise SystemExit(run.stdout + run.stderr)
        results.append({'test': label, 'result': run.stdout.strip()})
        print(run.stdout.strip())
    (out / 'results.json').write_text(json.dumps({'tests': results,
        'limits': ['No analog metastability simulation', 'No fitted timing or Pocket validation',
                   'Both mailbox domains must assert reset together']}, indent=2) + '\n')


if __name__ == '__main__':
    main()
