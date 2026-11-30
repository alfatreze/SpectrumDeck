#!/usr/bin/env python3
"""Observe the actual block-I/O operand source; no CPU behavior transformation."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OBSERVER='''
    block_operand_observer: process
        variable address_check : std_logic_vector(2 downto 0);
        variable operand : std_logic_vector(15 downto 0);
        variable expected : signed(15 downto 0);
        variable samples, input_samples, output_samples, alternate_samples, indexed_samples : natural:=0;
    begin
        wait until rising_edge(CLK_n);
        if RESET_n='1' and DIRSet='0' and ClkEn='1' and
           ((TState=2 and I_BTR='1' and IR(0)='1') or
            (TState=1 and I_BTR='1' and IR(0)='0')) then
            if IR(0)='0' then
                address_check:=RegAddrA_r;
                input_samples:=input_samples+1;
            else
                if XY_State="00" then address_check:=Alternate & "10";
                else address_check:=XY_State(1) & "11";end if;
                output_samples:=output_samples+1;
            end if;
            operand:=DOR(to_integer(unsigned(address_check))*16+15 downto to_integer(unsigned(address_check))*16);
            assert RegAddrA=address_check and RegBusA=operand
                report "Block operand source differs from actual register port" severity failure;
            assert IncDec_16(3)=IR(3) report "Block direction differs from opcode" severity failure;
            if IR(3)='1' then expected:=signed(operand)-1;else expected:=signed(operand)+1;end if;
            assert ID16=expected report "Block operand ID16 differs" severity failure;
            samples:=samples+1;
            if Alternate='1' then alternate_samples:=alternate_samples+1;end if;
            if XY_State/="00" then indexed_samples:=indexed_samples+1;end if;
        end if;
        if now>399 us then
            report "BLOCK_SOURCE samples="&integer'image(samples)&" input="&integer'image(input_samples)&" output="&integer'image(output_samples)&" alternate="&integer'image(alternate_samples)&" indexed="&integer'image(indexed_samples);
            assert input_samples>100 and output_samples>100 report "Missing block source coverage" severity failure;
            wait;
        end if;
    end process;
'''
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--baseline',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--ghdl',required=True);p.add_argument('--runtime-root',type=Path,required=True);p.add_argument('--negative',action='store_true');p.add_argument('--minimum-captures',type=int,default=100);a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);sources=[]
 for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']:
  q=out/(n+'.vhd');q.write_bytes((a.baseline/(n+'.vhd')).read_bytes());sources.append(q)
 s=(a.baseline/'T80.vhd').read_text();assert s.count('\nbegin\n')==1
 obs=OBSERVER.replace('input_samples>100',f'input_samples>{a.minimum_captures}').replace('output_samples>100',f'output_samples>{a.minimum_captures}')
 if a.negative:obs=obs.replace('address_check:=RegAddrA_r;', 'address_check:=not RegAddrA_r;')
 s=s.replace('\nbegin\n','\nbegin\n'+obs);s=re.sub(r'\bT80\b','T80_block_io',s)
 q=out/'T80_block_io.vhd';q.write_text(s);sources.append(q)
 s=(a.baseline/'T80pa.vhd').read_text();s=re.sub(r'\bT80pa\b','T80pa_block_io',s).replace('u0 : T80','u0 : entity work.T80_block_io')
 q=out/'T80pa_block_io.vhd';q.write_text(s);sources.append(q)
 q=out/'tb_t80_block_io.vhd';q.write_bytes(a.fixture.read_bytes());sources.append(q)
 env=dict(os.environ,LD_LIBRARY_PATH=str(a.runtime_root/'usr/lib/x86_64-linux-gnu'),GHDL_PREFIX=str(a.runtime_root/'usr/lib/ghdl/mcode'))
 result={'state':'running','negative':a.negative,'sourceSHA256':{str(x):sha(x) for x in [*(a.baseline/(n+'.vhd') for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']),a.fixture]},'generatedSHA256':{x.name:sha(x) for x in sources},'runnerSHA256':sha(Path(__file__)),'observerSHA256':hashlib.sha256(obs.encode()).hexdigest(),'limits':'Observed finite actual CPU capture-source equality, default Z80/ideal clocks; no new operand routing implementation, all-state/mode/prefix proof or timing/physical claim.'};logs=[]
 try:
  for cmd in [[a.ghdl,'-a','--std=08','-fsynopsys',*map(str,sources)],[a.ghdl,'-e','--std=08','-fsynopsys','tb_t80_block_io'],[a.ghdl,'-r','--std=08','-fsynopsys','tb_t80_block_io','--assert-level=error','--ieee-asserts=disable-at-0','--stop-time=500us']]:
   r=subprocess.run(cmd,cwd=out,env=env,capture_output=True,text=True,timeout=90);logs.append(r.stdout+r.stderr);(out/'run.log').write_text('\n'.join(logs))
   if r.returncode:
    if a.negative and 'Block operand source differs' in logs[-1]:result['state']='expected-negative-detected';break
    raise RuntimeError('Actual CPU source observation failed')
  else:
   assert not a.negative and 'BLOCK_SOURCE samples=' in logs[-1];result['state']='passed-observed-actual-block-source'
 except Exception as e:result.update(state='failed',error=str(e));raise
 finally:result['output']='\n'.join(logs);(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
 print(result['state']);print(logs[-1][-1100:])
if __name__=='__main__':main()
