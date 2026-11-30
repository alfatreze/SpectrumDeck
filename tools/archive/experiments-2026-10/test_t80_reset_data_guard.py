#!/usr/bin/env python3
"""Compare experimental reset-aware data captures against the actual T80.

Only temporary copies are edited. Three non-reset data processes and the
normal register-file enable are gated; snapshot DIR data selection is retained.
"""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--ghdl',default='ghdl')
    p.add_argument('--runtime-root',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if out.exists():raise RuntimeError('Preserve existing guard comparison')
    out.mkdir(parents=True);copies=out/'sources';copies.mkdir()
    original=[ROOT/'src/fpga/core/T80'/f'{n}.vhd' for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']]
    sources=[]
    for path in original:
        q=copies/path.name;q.write_bytes(path.read_bytes());sources.append(str(q))
    cpu=(ROOT/'src/fpga/core/T80/T80.vhd').read_text()
    anchor="\t\t\tif ClkEn = '1' then"
    if cpu.count(anchor)!=3:raise RuntimeError('Non-reset capture processes changed; re-review')
    cpu=cpu.replace(anchor,"\t\t\tif ClkEn = '1' and RESET_n = '1' then")
    anchor='CEN => ClkEn,'
    if cpu.count(anchor)!=1:raise RuntimeError('Register-file enable anchor changed')
    cpu=cpu.replace(anchor,"CEN => ClkEn and RESET_n,")
    cpu=re.sub(r'\bT80\b','T80_reset_data_guard',cpu)
    q=copies/'T80_reset_data_guard.vhd';q.write_text(cpu);sources.append(str(q))
    wrapper=(ROOT/'src/fpga/core/T80/T80pa.vhd').read_text()
    wrapper=re.sub(r'\bT80pa\b','T80pa_reset_data_guard',wrapper)
    if wrapper.count('u0 : T80')!=1:raise RuntimeError('Wrapper binding anchor changed')
    wrapper=wrapper.replace('u0 : T80','u0 : entity work.T80_reset_data_guard')
    q=copies/'T80pa_reset_data_guard.vhd';q.write_text(wrapper);sources.append(str(q))
    fixture=(ROOT/'tests/tb_t80_instruction_paths.vhd').read_text()
    fixture=fixture.replace('tb_t80_instruction_paths','tb_t80_reset_data_guard')
    anchor=' signal registers,restore :'
    fixture=fixture.replace(anchor," signal guarded_registers : std_logic_vector(211 downto 0);\n signal guarded_address : std_logic_vector(15 downto 0);\n signal guarded_dout : std_logic_vector(7 downto 0);\n signal guarded_bus : std_logic_vector(7 downto 0);\n"+anchor)
    start=fixture.index(' cpu: entity work.T80pa');end=fixture.index('\n stimulus:',start)
    guarded=fixture[start:end].replace('cpu: entity work.T80pa','comparison_cpu: entity work.T80pa_reset_data_guard')
    guarded=guarded.replace('M1_n=>m1','M1_n=>guarded_bus(0)').replace('MREQ_n=>mreq','MREQ_n=>guarded_bus(1)').replace('IORQ_n=>iorq','IORQ_n=>guarded_bus(2)').replace('RD_n=>rd','RD_n=>guarded_bus(3)').replace('WR_n=>wr','WR_n=>guarded_bus(4)').replace('RFSH_n=>rfsh','RFSH_n=>guarded_bus(5)').replace('HALT_n=>halt','HALT_n=>guarded_bus(6)').replace('BUSAK_n=>busack','BUSAK_n=>guarded_bus(7)')
    guarded=guarded.replace('A=>address','A=>guarded_address').replace('DO=>dout','DO=>guarded_dout').replace('REG=>registers','REG=>guarded_registers')
    checker='''
 comparison: process
  variable checked : integer:=0;
 begin
  wait until rising_edge(clk);wait for 1 ns;
  if resetn='1' then
   checked:=checked+1;
   assert registers=guarded_registers report "Guard changed visible register image" severity failure;
   assert address=guarded_address report "Guard changed bus address" severity failure;
   assert dout=guarded_dout report "Guard changed write data" severity failure;
   assert guarded_bus=(busack&halt&rfsh&wr&rd&iorq&mreq&m1) report "Guard changed bus controls" severity failure;
  end if;
  if now>399 us then
   assert checked>30000 report "Guard comparison coverage missing" severity failure;
   report "RESET_DATA_GUARD_COMPARED edges="&integer'image(checked);wait;
  end if;
 end process;
'''
    fixture=fixture[:end]+guarded+checker+fixture[end:]
    fixture=fixture.replace('PASS actual T80 instruction paths','PASS actual T80 reset data guard')
    q=copies/'tb_t80_reset_data_guard.vhd';q.write_text(fixture);sources.append(str(q))
    env=dict(os.environ)
    if a.runtime_root:
        env['LD_LIBRARY_PATH']=str(a.runtime_root/'usr/lib/x86_64-linux-gnu');env['GHDL_PREFIX']=str(a.runtime_root/'usr/lib/ghdl/mcode')
    result={'state':'running','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in original},
            'fixtureSHA256':hashlib.sha256((ROOT/'tests/tb_t80_instruction_paths.vhd').read_bytes()).hexdigest(),
            'generatedSHA256':{Path(n).name:hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in sources},
            'qualification':'Temporary experimental CPU only; ideal edge-by-edge architecture/bus comparison, not complete title/interrupt/mode/hardware qualification'}
    logs=[]
    try:
        for command in [[a.ghdl,'-a','--std=08','-fsynopsys',*sources],[a.ghdl,'-e','--std=08','-fsynopsys','tb_t80_reset_data_guard'],
                        [a.ghdl,'-r','--std=08','-fsynopsys','tb_t80_reset_data_guard','--assert-level=error','--stop-time=500us']]:
            run=subprocess.run(command,cwd=out,env=env,capture_output=True,text=True,timeout=60);logs.append(run.stdout+run.stderr)
            if run.returncode:raise RuntimeError('Golden CPU comparison failed')
        if 'PASS actual T80 reset data guard' not in ''.join(logs):raise RuntimeError('Missing completion')
        result['state']='passed'
    except Exception as e:result.update(state='failed',error=str(e));raise
    finally:
        result['output']='\n'.join(logs);(out/'run.log').write_text(result['output']);(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['output'][-1000:])

if __name__=='__main__':main()
