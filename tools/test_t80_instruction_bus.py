#!/usr/bin/env python3
"""Compare a separate raw instruction/vector bus against the actual T80.

Only a temporary wrapper is edited. CPU reset, clocks, enables and ordinary
peripheral-data latch are unchanged; the new wrapper feature defaults off.
"""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--ghdl',default='ghdl')
    p.add_argument('--runtime-root',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--fixture',choices=['instruction','ports','interrupt'],default='ports')
    p.add_argument('--legacy-default',action='store_true',help='Omit the new generic and input to compare legacy callers against the original wrapper')
    a=p.parse_args()
    out=a.output.resolve()
    if out.exists():raise RuntimeError('Preserve existing guard comparison')
    out.mkdir(parents=True);copies=out/'sources';copies.mkdir()
    original=[ROOT/'src/fpga/core/T80'/f'{n}.vhd' for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']]
    sources=[]
    for path in original:
        q=copies/path.name;q.write_bytes(path.read_bytes());sources.append(str(q))
    wrapper=(ROOT/'src/fpga/core/T80/T80pa.vhd').read_text()
    wrapper=re.sub(r'\bT80pa\b','T80pa_instruction_bus',wrapper)
    anchor='    generic(\n'
    if wrapper.count(anchor)!=1:raise RuntimeError('Wrapper generic changed')
    wrapper=wrapper.replace(anchor,anchor+'        InstructionBus : integer := 0;\n')
    anchor='        DI          : in  std_logic_vector(7 downto 0);'
    if wrapper.count(anchor)!=1:raise RuntimeError('Wrapper DI port changed')
    wrapper=wrapper.replace(anchor,anchor+'\n        INSTRUCTION_DI : in std_logic_vector(7 downto 0) := (others => \'0\');')
    anchor='    signal CEN              : std_logic;'
    if wrapper.count(anchor)!=1:raise RuntimeError('Wrapper declaration changed')
    wrapper=wrapper.replace(anchor,anchor+'\n    signal instruction_data : std_logic_vector(7 downto 0);')
    anchor='    CEN <= CEN_p and not CEN_pol;'
    wrapper=wrapper.replace(anchor,'    instruction_data <= INSTRUCTION_DI when InstructionBus = 1 else DI;\n'+anchor)
    anchor='DInst   => DI,'
    if wrapper.count(anchor)!=1:raise RuntimeError('Raw instruction port changed')
    wrapper=wrapper.replace(anchor,'DInst   => instruction_data,')
    q=copies/'T80pa_instruction_bus.vhd';q.write_text(wrapper);sources.append(str(q))
    fixture_path=ROOT/'tests'/('tb_t80_port_reads.vhd' if a.fixture=='ports' else 'tb_t80_interrupt_mux.vhd' if a.fixture=='interrupt' else 'tb_t80_instruction_paths.vhd')
    fixture=fixture_path.read_text()
    fixture=re.sub(r'tb_t80_(?:instruction_paths|port_reads|interrupt_mux)','tb_t80_instruction_bus',fixture)
    if a.fixture=='instruction':
        # The legacy arithmetic fixture drives ROM even when MREQ is inactive.
        # Compare with the actual production memory/port priority instead.
        fixture=fixture.replace(' signal di,dout :',' signal memory_data : std_logic_vector(7 downto 0);\n signal di,dout :')
        fixture=fixture.replace('with address(3 downto 0) select di<=','with address(3 downto 0) select memory_data<=')
        fixture=fixture.replace(' cpu: entity work.T80pa', ' di<=memory_data when mreq=\'0\' else x"ff";\n cpu: entity work.T80pa')
    anchor=' signal registers,restore :'
    fixture=fixture.replace(anchor," signal instruction_bus : std_logic_vector(7 downto 0);\n"+anchor)
    fixture=fixture.replace(' cpu: entity work.T80pa'," instruction_bus<=memory_data when mreq='0' else x\"ff\";\n cpu: entity work.T80pa" if a.fixture!='interrupt' else " instruction_bus<=x\"00\" when mreq='0' else x\"ff\";\n cpu: entity work.T80pa")
    fixture=fixture.replace(anchor," signal guarded_registers : std_logic_vector(211 downto 0);\n signal guarded_address : std_logic_vector(15 downto 0);\n signal guarded_dout : std_logic_vector(7 downto 0);\n signal guarded_bus : std_logic_vector(7 downto 0);\n"+anchor)
    start=fixture.index(' cpu: entity work.T80pa');end=fixture.index('\n stimulus:',start)
    guarded=fixture[start:end].replace('cpu: entity work.T80pa','comparison_cpu: entity work.T80pa_instruction_bus generic map(InstructionBus=>1)')
    guarded=guarded.replace('M1_n=>m1','M1_n=>guarded_bus(0)').replace('MREQ_n=>mreq','MREQ_n=>guarded_bus(1)').replace('IORQ_n=>iorq','IORQ_n=>guarded_bus(2)').replace('RD_n=>rd','RD_n=>guarded_bus(3)').replace('WR_n=>wr','WR_n=>guarded_bus(4)').replace('RFSH_n=>rfsh','RFSH_n=>guarded_bus(5)').replace('HALT_n=>halt','HALT_n=>guarded_bus(6)').replace('BUSAK_n=>busack','BUSAK_n=>guarded_bus(7)')
    guarded=guarded.replace('A=>address','A=>guarded_address').replace('DO=>dout','DO=>guarded_dout').replace('REG=>registers','REG=>guarded_registers')
    guarded=guarded.replace('DI=>di','DI=>di,INSTRUCTION_DI=>instruction_bus')
    if a.legacy_default:
        guarded=guarded.replace(' generic map(InstructionBus=>1)','').replace(',INSTRUCTION_DI=>instruction_bus','')
    checker='''
 comparison: process
  variable checked, port_reads : integer:=0;
 begin
  wait until rising_edge(clk);wait for 1 ns;
  if resetn='1' then
   checked:=checked+1;
   if iorq='0' and rd='0' and m1='1' then port_reads:=port_reads+1;end if;
   assert registers=guarded_registers report "Split bus changed visible register image" severity failure;
   assert address=guarded_address report "Split bus changed bus address" severity failure;
   assert dout=guarded_dout report "Split bus changed write data" severity failure;
   assert guarded_bus=(busack&halt&rfsh&wr&rd&iorq&mreq&m1) report "Split bus changed bus controls" severity failure;
  end if;
  if now>399 us then
   assert checked>30000 report "Guard comparison coverage missing" severity failure;
   report "INSTRUCTION_BUS_COMPARED edges="&integer'image(checked)&" port_reads="&integer'image(port_reads);wait;
  end if;
 end process;
'''
    if a.fixture=='interrupt':checker=checker.replace('399 us','300 us').replace('30000','25000')
    if a.fixture=='ports':checker=checker.replace('assert checked>30000', 'assert port_reads>100 report "Port-read coverage missing" severity failure;\n   assert checked>30000')
    fixture=fixture[:end]+guarded+checker+fixture[end:]
    fixture=re.sub(r'PASS actual T80 (?:instruction paths|port reads|interrupt mux)','PASS actual T80 instruction bus',fixture)
    q=copies/'tb_t80_instruction_bus.vhd';q.write_text(fixture);sources.append(str(q))
    env=dict(os.environ)
    if a.runtime_root:
        env['LD_LIBRARY_PATH']=str(a.runtime_root/'usr/lib/x86_64-linux-gnu');env['GHDL_PREFIX']=str(a.runtime_root/'usr/lib/ghdl/mcode')
    result={'state':'running','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in original},
            'fixture':a.fixture,'wrapperMode':'legacy-default-omitted-input' if a.legacy_default else 'separate-instruction-bus',
            'fixtureSHA256':hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
            'generatedSHA256':{Path(n).name:hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in sources},
            'qualification':'Temporary experimental CPU only; ideal edge-by-edge architecture/bus comparison, not complete title/interrupt/mode/hardware qualification'}
    logs=[]
    try:
        for command in [[a.ghdl,'-a','--std=08','-fsynopsys',*sources],[a.ghdl,'-e','--std=08','-fsynopsys','tb_t80_instruction_bus'],
                        [a.ghdl,'-r','--std=08','-fsynopsys','tb_t80_instruction_bus','--assert-level=error','--stop-time=500us']]:
            run=subprocess.run(command,cwd=out,env=env,capture_output=True,text=True,timeout=60);logs.append(run.stdout+run.stderr)
            if run.returncode:raise RuntimeError('Golden CPU comparison failed')
        if 'PASS actual T80 instruction bus' not in ''.join(logs):raise RuntimeError('Missing completion')
        result['state']='passed'
    except Exception as e:result.update(state='failed',error=str(e));raise
    finally:
        result['output']='\n'.join(logs);(out/'run.log').write_text(result['output']);(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['output'][-1000:])

if __name__=='__main__':main()
