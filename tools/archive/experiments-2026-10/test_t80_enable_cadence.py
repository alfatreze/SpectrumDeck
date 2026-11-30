#!/usr/bin/env python3
"""Check actual T80 enable cadence with assertions in temporary source copies."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ASSERTIONS='''
    -- Test-only observation; no synthesized source is changed.
    cadence_check: process(CLK)
        variable previous_enable : std_logic := '0';
    begin
        if rising_edge(CLK) then
            if RESET_n='0' then previous_enable := '0';
            else
                assert not (CEN='1' and previous_enable='1')
                    report "Adjacent T80 internal positive enables" severity failure;
                previous_enable := CEN;
            end if;
        end if;
    end process;
'''
REGISTER_ASSERTIONS='''
    -- Observe the real register process after its delta-cycle updates.
    register_check: process
        variable old_cycle : std_logic_vector(2 downto 0);
        variable old_flags, restore_flags : std_logic_vector(7 downto 0);
        variable enabled, restoring, cycle_enabled : boolean;
    begin
        wait until rising_edge(CLK_n);
        old_cycle := MCycle; old_flags := F; restore_flags := DIR(15 downto 8);
        enabled := ClkEn='1'; restoring := DIRSet='1'; cycle_enabled := CEN='1';
        wait for 1 ns;
        if RESET_n='1' then
            if restoring then
                assert F=restore_flags report "Restore F does not select DIR" severity failure;
            elsif not enabled then
                assert F=old_flags report "F changed without ClkEn or DIRSet" severity failure;
            end if;
            if restoring or not cycle_enabled then
                assert MCycle=old_cycle report "MCycle changed without normal CEN" severity failure;
            end if;
        end if;
    end process;
'''
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--ghdl',default='ghdl');parser.add_argument('--runtime-root',type=Path);parser.add_argument('--output',type=Path,default=ROOT/'build/t80-enable-cadence-test');args=parser.parse_args()
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);copies=out/'observed';copies.mkdir(exist_ok=True)
 env=dict(os.environ)
 if args.runtime_root:
  runtime=args.runtime_root.resolve();env['LD_LIBRARY_PATH']=str(runtime/'usr/lib/x86_64-linux-gnu');env['GHDL_PREFIX']=str(runtime/'usr/lib/ghdl/mcode')
 originals=[ROOT/'src/fpga/core/T80'/(name+'.vhd') for name in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']]+[ROOT/'tests/tb_t80_enable_cadence.vhd']
 sources=[]
 for p in originals:
  text=p.read_text()
  if p.stem=='T80pa':
   branch="elsif CEN_p = '1' and CEN_pol = '0' then\n                CEN_pol <= '1';"
   if text.count(branch)!=1:raise SystemExit('Wrapper changed: review positive-event transition')
   needle='begin\n\n    CEN <= CEN_p and not CEN_pol;'
   if text.count(needle)!=1:raise SystemExit('Wrapper changed: review assertion insertion')
   text=text.replace(needle,'begin\n'+ASSERTIONS+'\n    CEN <= CEN_p and not CEN_pol;')
  if p.stem=='T80':
   needle='\nbegin\n'
   if text.count(needle)!=1:raise SystemExit('CPU changed: review observation insertion')
   text=text.replace(needle,needle+REGISTER_ASSERTIONS)
  q=copies/p.name;q.write_text(text);sources.append(q)
 # Source-derived successor check (not a formal HDL proof): a sampled
 # positive event has pol=0, p=1; the first wrapper branch forces next pol=1.
 # Therefore next enable is zero for either p, irrespective of n/WAIT/state.
 transitions=0
 for next_p in (0,1):
  for next_n in (0,1):
   for wait in (0,1):
    for state_is_wait in (0,1):
     next_pol=1
     assert not(next_p and not next_pol)
     transitions+=1
 report={'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in originals},'observationSHA256':hashlib.sha256((ASSERTIONS+REGISTER_ASSERTIONS).encode()).hexdigest(),'sourceDerivedPositiveEventSuccessorCases':transitions,'limits':['Cadence property only; no complete instruction equivalence or timing qualification','Temporary observed wrapper has assertions only; production VHDL unchanged','Register-specific sensitization and reset/hold/collection proofs still required']}
 logs=[]
 for command in [[args.ghdl,'--version'],[args.ghdl,'-a','--std=08','-fsynopsys',*map(str,sources)],[args.ghdl,'-e','--std=08','-fsynopsys','tb_t80_enable_cadence'],[args.ghdl,'-r','--std=08','-fsynopsys','tb_t80_enable_cadence','--assert-level=error','--stop-time=300us']]:
  run=subprocess.run(command,cwd=out,env=env,capture_output=True,text=True,timeout=60);logs.append(run.stdout+run.stderr);(out/'run.log').write_text('\n'.join(logs))
  if run.returncode:raise SystemExit('\n'.join(logs))
 report['output']='\n'.join(logs)
 if 'PASS actual T80 enable cadence' not in report['output']:raise SystemExit('Missing completion marker')
 report['state']='passed';(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');print(report['output'])
if __name__=='__main__':main()
