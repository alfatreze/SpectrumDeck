#!/usr/bin/env python3
"""Extract and test the exact candidate terminal predicate against original ID16."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--cpu',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--ghdl',required=True);p.add_argument('--runtime-root',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 matches=re.findall(r'if (\(IncDec_16\(3\).*?) then',a.cpu.read_text(),re.S);assert len(matches)==1
 expression=matches[0];assert 'RegBusA=x"ffff"' in expression
 s='''library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.std_logic_unsigned.all;
use std.env.all;
entity tb_terminal_actual is end;
architecture test of tb_terminal_actual is
begin
 process
  variable RegBusA : std_logic_vector(15 downto 0);
  variable IncDec_16 : std_logic_vector(3 downto 0):=(others=>'0');
  variable id : signed(15 downto 0);
  variable actual : boolean;
 begin
  for r in 0 to 65535 loop
   for dec in 0 to 1 loop
    RegBusA:=std_logic_vector(to_unsigned(r,16));
    if dec=1 then IncDec_16(3):='1';id:=signed(RegBusA)-1;
    else IncDec_16(3):='0';id:=signed(RegBusA)+1;end if;
    actual:=EXPRESSION;
    assert actual=(id=0) report "Actual terminal expression differs" severity failure;
   end loop;
  end loop;
  report "PASS actual extracted terminal predicate 131072 cases";stop;wait;
 end process;
end;
'''.replace('EXPRESSION',expression)
 q=out/'tb_terminal_actual.vhd';q.write_text(s)
 env=dict(os.environ,LD_LIBRARY_PATH=str(a.runtime_root/'usr/lib/x86_64-linux-gnu'),GHDL_PREFIX=str(a.runtime_root/'usr/lib/ghdl/mcode'))
 logs=[];v={'state':'running','CPUsha256':sha(a.cpu),'generatedSHA256':sha(q),'runnerSHA256':sha(Path(__file__)),'expression':expression}
 try:
  for cmd in [[a.ghdl,'-a','--std=08','-fsynopsys',str(q)],[a.ghdl,'-e','--std=08','-fsynopsys','tb_terminal_actual'],[a.ghdl,'-r','--std=08','-fsynopsys','tb_terminal_actual','--assert-level=error']]:
   r=subprocess.run(cmd,cwd=out,env=env,capture_output=True,text=True,timeout=120);logs.append(r.stdout+r.stderr)
   (out/'run.log').write_text('\n'.join(logs));assert r.returncode==0
  assert 'PASS actual extracted' in logs[-1];v['state']='passed-extracted-expression-131072-binary-cases'
 finally:v['output']='\n'.join(logs);(out/'results.json').write_text(json.dumps(v,indent=2)+'\n')
 print(v['state'])
if __name__=='__main__':main()
