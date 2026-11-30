#!/usr/bin/env python3
"""Test an isolated omission of MCycle1 ordinary input captures.

Compare frozen T80 sources against a temporary split-bus wrapper. No production
source/SDC changes. Capture-age failures are preserved as counterexamples.
"""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--ghdl',default='ghdl')
    p.add_argument('--timeout-seconds',type=int,default=60)
    p.add_argument('--runtime-root',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--fixture',choices=['instruction','ports','interrupt'],default='ports')
    p.add_argument('--legacy-default',action='store_true',help='Omit the new generic and input to compare legacy callers against the original wrapper')
    p.add_argument('--source-root',type=Path,required=True)
    p.add_argument('--stale-data-negative',action='store_true')
    p.add_argument('--capture-age',action='store_true')
    p.add_argument('--capture-history',action='store_true')
    p.add_argument('--input-consumer-age',action='store_true')
    p.add_argument('--byte-displacement',action='store_true',help='Compare only the combinational displacement decomposition, retaining M1 captures')
    p.add_argument('--nibble-carry',action='store_true',help='Test experimental low-byte carry select with --byte-displacement')
    p.add_argument('--pc-low9',action='store_true',help='Keep previous PC low9 helper while testing nibble WZ arithmetic')
    p.add_argument('--wz-program',action='store_true',help='Exercise direct LDZ/LDW with alternating jump high bytes and ordinary port reads')
    p.add_argument('--qualified-restore',action='store_true',help='Model restore held through reset and four receiving edges; not full loader co-simulation')
    a=p.parse_args()
    if a.nibble_carry and not a.byte_displacement:raise RuntimeError("Nibble variant requires displacement-only comparison")
    if a.pc_low9 and not a.nibble_carry:raise RuntimeError("PC low9 requires nibble comparison")
    out=a.output.resolve()
    if out.exists():raise RuntimeError('Preserve existing guard comparison')
    out.mkdir(parents=True);copies=out/'sources';copies.mkdir()
    original=[a.source_root/'src/fpga/core/T80'/f'{n}.vhd' for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']]
    sources=[]
    for path in original:
        q=copies/path.name
        text=path.read_text()
        if path.stem=='T80' and a.input_consumer_age:
            observer="""
    input_consumer_observer: process
        variable captures, young : integer:=0;
        variable minimum : time:=1 sec;
        variable age : time;
    begin
        wait until rising_edge(CLK_n);
        if RESET_n='1' and DIRSet='0' and ClkEn='1' and TState=3 and (LDZ='1' or LDW='1') then
            captures:=captures+1;age:=DI'last_event;
            if age<minimum then minimum:=age;end if;
            if age<19 ns then young:=young+1;end if;
        end if;
        if now>399 us then
            assert captures>100 report "Missing direct WZ input consumer coverage" severity failure;
            report "DI_WZ_CONSUMER_AGE captures="&integer'image(captures)&" young="&integer'image(young)&" minimum="&time'image(minimum);
            wait;
        end if;
    end process;
"""
            if text.count('\nbegin\n')!=1:raise RuntimeError('CPU architecture anchor changed')
            text=text.replace('\nbegin\n','\nbegin\n'+observer)
        q.write_text(text);sources.append(str(q))
    wrapper=(a.source_root/'src/fpga/core/T80/T80pa.vhd').read_text()
    wrapper=re.sub(r'\bT80pa\b','T80pa_instruction_bus',wrapper)
    if a.byte_displacement:
        from prepare_t80_displacement import transform
        body=transform((copies/'T80.vhd').read_text(),nibble_carry=a.nibble_carry,pc_low9=a.pc_low9)
        q=copies/'T80_wz_adder.vhd';q.write_text(body);sources.append(str(q))
        if wrapper.count('u0 : T80')!=1:raise RuntimeError('CPU instance changed')
        wrapper=wrapper.replace('u0 : T80','u0 : entity work.T80_wz_adder')

    anchor="if TState = \"011\" and BUSAK = '1' then"
    if wrapper.count(anchor)!=1:raise RuntimeError('Input capture predicate changed')
    if not a.byte_displacement:
        wrapper=wrapper.replace(anchor,anchor.replace(' then',' and MCycle /= "001" then'))
    if a.stale_data_negative:
        wrapper=wrapper.replace('DI_Reg <= DI;', 'DI_Reg <= x"00";')
    if a.capture_age:
        observer="""
    capture_age_observer: process
        variable ordinary, skipped_m1, young_m1 : integer:=0;
    begin
        wait until rising_edge(CLK);
        if RESET_n='1' and not(CEN_p='1' and CEN_pol='0') and
           CEN_n='1' and CEN_pol='1' and TState="011" and BUSAK='1' then
            if MCycle="001" then
                skipped_m1:=skipped_m1+1;
                if A'last_event<19 ns then young_m1:=young_m1+1;end if;
            else
                ordinary:=ordinary+1;
                assert A'last_event>=19 ns report "Ordinary captured address younger than two fast edges age="&time'image(A'last_event)&" MCycle="&integer'image(to_integer(unsigned(MCycle)))&" TState="&integer'image(to_integer(unsigned(TState)))&" DIRSet="&std_logic'image(DIRSet)&" WAIT="&std_logic'image(WAIT_n)&" A="&to_hstring(A) severity failure;
            end if;
        end if;
        if now>399 us then
            assert ordinary>100 and skipped_m1>100 and young_m1>100 report "Capture age coverage missing" severity failure;
            report "M1_CAPTURE_AGE ordinary="&integer'image(ordinary)&" skipped="&integer'image(skipped_m1)&" young="&integer'image(young_m1);
            wait;
        end if;
    end process;
"""
        if a.capture_history:
            observer=observer.replace("        if RESET_n='1'", """        if now>=351500 ns and now<=351680 ns then
            report "CAPTURE_HISTORY time="&time'image(now)&" RESET="&std_logic'image(RESET_n)&" DIR="&std_logic'image(DIRSet)&" P="&std_logic'image(CEN_p)&" N="&std_logic'image(CEN_n)&" POL="&std_logic'image(CEN_pol)&" MC="&integer'image(to_integer(unsigned(MCycle)))&" TS="&integer'image(to_integer(unsigned(TState)))&" A="&to_hstring(A)&" age="&time'image(A'last_event);
        end if;
        if RESET_n='1'""")
        if wrapper.count('\nbegin\n')!=1:raise RuntimeError('Wrapper architecture anchor changed')
        wrapper=wrapper.replace('\nbegin\n','\nbegin\n'+observer)
    q=copies/'T80pa_instruction_bus.vhd';q.write_text(wrapper);sources.append(str(q))
    fixture_path=ROOT/'tests'/('tb_t80_port_reads.vhd' if a.fixture=='ports' else 'tb_t80_interrupt_mux.vhd' if a.fixture=='interrupt' else 'tb_t80_instruction_paths.vhd')
    fixture=fixture_path.read_text()
    if a.wz_program:
        if a.fixture!='ports':raise RuntimeError('WZ program requires port fixture')
        fixture,count=re.subn(r' constant rom :[^\n]+;', ' constant rom : mem_image(0 to 260):=(0=>x"01",1=>x"fd",2=>x"ff",3=>x"ed",4=>x"78",5=>x"c3",6=>x"00",7=>x"01",256=>x"ed",257=>x"78",258=>x"c3",259=>x"00",260=>x"00",others=>x"00");',fixture)
        if count!=1:raise RuntimeError('ROM fixture anchor changed')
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
    if a.qualified_restore:
        if a.fixture!='ports':raise RuntimeError('Qualified restore currently uses the extended port stimulus')
        fixture=re.sub(r"dirset<=([^;]+);", "", fixture)
        fixture=fixture.replace(' stimulus: process', """
 qualified_restore: process(clk)
  variable hold : integer range 0 to 3:=3;
 begin
  if rising_edge(clk) then
   if resetn='0' then hold:=3;dirset<='1';
   elsif hold>0 then hold:=hold-1;dirset<='1';
   else dirset<='0';end if;
  end if;
 end process;
 stimulus: process""")
    fixture=re.sub(r'PASS actual T80 (?:instruction paths|port reads|interrupt mux)','PASS actual T80 instruction bus',fixture)
    q=copies/'tb_t80_instruction_bus.vhd';q.write_text(fixture);sources.append(str(q))
    env=dict(os.environ)
    if a.runtime_root:
        env['LD_LIBRARY_PATH']=str(a.runtime_root/'usr/lib/x86_64-linux-gnu');env['GHDL_PREFIX']=str(a.runtime_root/'usr/lib/ghdl/mcode')
    result={'state':'running','sourceSHA256':{str(p.relative_to(a.source_root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in original},
            'pcLow9':a.pc_low9,'nibbleCarry':a.nibble_carry,'fixture':a.fixture,'wrapperMode':'byte-displacement-only' if a.byte_displacement else 'omit-M1-input-capture','staleDataNegative':a.stale_data_negative,'captureAge':a.capture_age,'captureHistory':a.capture_history,'qualifiedRestoreModel':a.qualified_restore,'inputConsumerAge':a.input_consumer_age,'WZProgram':a.wz_program,
            'fixtureSHA256':hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
            'generatedSHA256':{Path(n).name:hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in sources},
            'qualification':'Temporary experimental CPU only; ideal edge-by-edge architecture/bus comparison, not complete title/interrupt/mode/hardware qualification'}
    logs=[]
    try:
        for command in [[a.ghdl,'-a','--std=08','-fsynopsys',*sources],[a.ghdl,'-e','--std=08','-fsynopsys','tb_t80_instruction_bus'],
                        [a.ghdl,'-r','--std=08','-fsynopsys','tb_t80_instruction_bus','--assert-level=error','--stop-time=500us']]:
            run=subprocess.run(command,cwd=out,env=env,capture_output=True,text=True,timeout=a.timeout_seconds);logs.append(run.stdout+run.stderr)
            if run.returncode:
                if a.stale_data_negative and 'Split bus changed' in run.stdout+run.stderr:
                    result['state']='expected-stale-data-counterexample';break
                raise RuntimeError('Golden CPU comparison failed')
        if a.stale_data_negative:
            if result['state']!='expected-stale-data-counterexample':raise RuntimeError('Missing stale-data counterexample')
            return
        if 'PASS actual T80 instruction bus' not in ''.join(logs):raise RuntimeError('Missing completion')
        result['state']='passed'
    except subprocess.TimeoutExpired as e:
        logs.append((e.stdout or b'').decode(errors='replace') if isinstance(e.stdout,bytes) else (e.stdout or ''))
        result.update(state='failed',error=str(e),failureType='owned-simulation-timeout');raise
    except Exception as e:result.update(state='failed',error=str(e));raise
    finally:
        result['output']='\n'.join(logs);(out/'run.log').write_text(result['output']);(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['output'][-1000:])

if __name__=='__main__':main()
