#!/usr/bin/env python3
"""Exercise extracted production IOCTL/RAM/mux with actual SDRAM writes."""
import argparse,hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--14mhz',action='store_true');args=parser.parse_args()
    subprocess.run(['python3',str(ROOT/'tools/extract_ioctl_test.py')],check=True)
    core=(ROOT/'src/fpga/core/core_top.sv').read_text()
    if 'wire clk_pico=clk_supervisor;' in core:clock_high_cycles=8
    elif 'wire clk_pico=ce_7mp;' in core:clock_high_cycles=1
    else:raise RuntimeError('Unknown supervisor clock alias')
    source=(ROOT/'build/bridge-mailbox-test/ioctl-under-test.svh').read_text()
    source=source.replace('module ioctl_under_test(input clk,','module ioctl_sdram_under_test(input clk, clk_sys, clk_74a, bridge_wr, ram_ready, input [31:0] bridge_addr, bridge_wr_data, input [15:0] ioctl_id_req, input')
    source=source.replace(" wire [15:0] ioctl_id_req=16'h100;",'')
    source=source.replace('wire ioctl_upload_req=0,ram_ready=1;','wire ioctl_upload_req=0;')
    source=source.replace("wire [31:0] bridgeram_rd_data_ioctl=32'h03020100;",'wire [31:0] bridgeram_rd_data_ioctl;')
    a=core.index('bram_block_dp #(',core.index('wire [31:0] bridgeram_rd_data_ioctl;'));b=core.index('\n  );',a)+len('\n  );')
    source=source.replace('\nendmodule\n','\n'+core[a:b].replace('clk_pico','clk')+'\nendmodule\n')
    common=(ROOT/'src/fpga/apf/common.v').read_text();a=common.index('module bram_block_dp #(');b=common.index('endmodule',a)+len('endmodule')
    memory=core[core.index('reg [24:0] load_addr;'):core.index('wire dram_cs;')]
    mux='''module ioctl_memory_mux(input clk_sys, ioctl_download_sys, ioctl_wr_sys,
 input [31:0] ioctl_addr_sys, input [7:0] ioctl_dout_sys,
 input [15:0] ioctl_id_sys, input [7:0] ioctl_index_sys,
 output reg [24:0] ram_addr, output reg [7:0] ram_din,
 output reg ram_we, ram_rd, input ioctl_rom_load_sys);
 wire reset=0,nBUSACK=0,nBUSRQ=~ioctl_download_sys;
 wire snap_reset=0,snap_wr=0,tape_req=0,mmc_ram_en=0,page_special=0;
 wire nMREQ=1,nRD=1,nWR=1,plusd_mem=0,mf128_mem=0;
 wire [24:0] snap_addr=0,tape_addr=0;
 wire [7:0] snap_data=0,cpu_dout=0;
 wire [3:0] mmc_ram_bank=0;
 wire [15:0] addr=0;
 wire [1:0] page_rom=0,page_reg_plus3=0;
 wire [7:0] page_ram=0;
'''+memory+'\nendmodule\n'
    files=[ROOT/'src/fpga/core/sdram.sv',ROOT/'src/fpga/core/ioctl_guest_port.sv',ROOT/'tests/tb_sdram_command_timing.sv',ROOT/'tests/tb_ioctl_sdram.sv']
    if args.__dict__['14mhz']:clock_high_cycles=4
    out=ROOT/('build/ioctl-sdram-14mhz-test' if args.__dict__['14mhz'] else 'build/ioctl-sdram-test');out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-ioctl-sdram-') as temp:
        work=Path(temp)
        for p in files:shutil.copyfile(p,work/p.name)
        if args.__dict__['14mhz']:
            fixture=work/'tb_ioctl_sdram.sv';original=fixture.read_text();anchor='divide=(divide+1)%16;'
            assert original.count(anchor)==1;fixture.write_text(original.replace(anchor,'divide=(divide+1)%8;'))
        shutil.copyfile(work/'tb_ioctl_sdram.sv',out/'fixture-at-run.sv')
        (work/'extracted.sv').write_text(source+'\n'+common[a:b]+'\n'+mux)
        log=[]
        commands=[['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_ioctl_sdram','-GHIGH_CYCLES='+str(clock_high_cycles),'--Mdir',str(work/'obj'),str(work/'extracted.sv'),*[p.name for p in files]],[str(work/'obj/Vtb_ioctl_sdram')]]
        for cmd in commands:
            r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);log.append(r.stdout+r.stderr)
            (out/'run.log').write_text('\n'.join(log))
            if r.returncode:raise SystemExit(log[-1])
        positive=log[-1]
        if 'PASS IOCTL to SDRAM' not in positive:raise SystemExit('Missing pass marker')
        target='if (ram_ready) ioctl_state<=7;'
        if source.count(target)!=1:raise RuntimeError('Actual ready guard changed')
        (work/'extracted.sv').write_text(source.replace(target,'ioctl_state<=7;')+'\n'+common[a:b]+'\n'+mux)
        subprocess.run(commands[0],cwd=work,capture_output=True,text=True,timeout=120,check=True)
        negative=subprocess.run(commands[1],cwd=work,capture_output=True,text=True,timeout=30)
        if not negative.returncode or 'Physical write address mismatch' not in negative.stdout:raise RuntimeError('Removed-ready-guard regression not detected')
    r={'state':'passed','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*files,ROOT/'src/fpga/core/core_top.sv',ROOT/'src/fpga/apf/common.v']},'extractedSHA256':hashlib.sha256((source+'\n'+common[a:b]+'\n'+mux).encode()).hexdigest(),'output':positive,'negativeControl':{'removedRamReadyGuardDetected':True,'output':negative.stdout},'limits':['Actual extracted FSM/BRAM/mux and actual tuple/SDRAM RTL','Other guest memory masters tied idle; supplied APF completion/bridge-write stimuli','Physical WRITE scoreboard, not SDRAM readback/retention/electrical model','No fitted timing or actual Pocket qualification']}
    r['supervisorClockModel']={'highParentCycles':clock_high_cycles,'periodParentCycles':8 if args.__dict__['14mhz'] else 16,'qualification':'Ideal related events, not generated vendor PLL propagation'}
    r['fixtureSHA256']=hashlib.sha256((out/'fixture-at-run.sv').read_bytes()).hexdigest()
    (out/'results.json').write_text(json.dumps(r,indent=2)+'\n');print(positive);print('Detected removed ram_ready guard')
if __name__=='__main__':main()
