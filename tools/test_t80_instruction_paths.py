#!/usr/bin/env python3
"""Observe actual IR-to-flags/IncDecZ capture ages; never mutate production HDL.

Uses the integrated three-edge reset-release model and real T80 sources. This
simulation is sensitization evidence, not formal or physical qualification.
"""
import argparse, hashlib, json, os, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OBSERVER='''
    instruction_path_check: process
        variable flags_samples, incdec_samples, restores, reset_edges : integer:=0;
        variable old_ir, old_flags : std_logic_vector(7 downto 0);
        variable normal_flags, restoring, capture_incdec : boolean;
    begin
        wait until rising_edge(CLK_n);
        old_ir:=IR; old_flags:=F;
        restoring:=RESET_n='1' and DIRSet='1';
        normal_flags:=RESET_n='1' and DIRSet='0' and ClkEn='1';
        capture_incdec:=ClkEn='1' and ((I_DJNZ='1' and Save_ALU_r='1' and Mode<2) or
            ((TState=2 or (TState=3 and MCycle="001")) and IncDec_16(2 downto 0)="100"));
        if RESET_n='0' then reset_edges:=reset_edges+1;end if;
        if normal_flags then
            flags_samples:=flags_samples+1;
            assert IR'last_event >= 19 ns report "IR too recent for normal flags capture" severity failure;
            assert MCycle'last_event >= 19 ns report "MCycle too recent for normal flags capture" severity failure;
        end if;
        if capture_incdec then
            incdec_samples:=incdec_samples+1;
            assert IR'last_event >= 19 ns report "IR too recent for IncDecZ capture (including reset)" severity failure;
        end if;
        if restoring then restores:=restores+1;end if;
        wait for 1 ns;
        if RESET_n='1' and not restoring and not normal_flags then
            assert F=old_flags report "Flags changed outside normal/restore capture" severity failure;
        end if;
        if restoring then
            assert IR=old_ir report "Restore unexpectedly changed IR" severity failure;
            assert F=DIR(15 downto 8) report "Restore flags did not select DIR" severity failure;
        end if;
        if now>399 us then
            report "IR_PATH_COVERAGE flags="&integer'image(flags_samples)&" incdec="&integer'image(incdec_samples)&
                " restores="&integer'image(restores)&" reset="&integer'image(reset_edges);
            assert flags_samples>100 and incdec_samples>100 and restores>100 and reset_edges>20
                report "Instruction-path coverage missing" severity failure;
            wait;
        end if;
    end process;
'''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ghdl',default='ghdl');p.add_argument('--runtime-root',type=Path)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--direct-reset-negative',action='store_true',help='Require a capture-age counterexample when the integrated reset release is bypassed')
    a=p.parse_args()
    out=a.output.resolve()
    if out.exists():raise RuntimeError('Preserve earlier instruction-path test')
    out.mkdir(parents=True);copies=out/'observed';copies.mkdir()
    names=['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']
    originals=[ROOT/'src/fpga/core/T80'/f'{n}.vhd' for n in names]+[ROOT/'tests/tb_t80_instruction_paths.vhd']
    sources=[]
    for original in originals:
        text=original.read_text()
        if original.stem=='T80':
            anchor='\nbegin\n'
            if text.count(anchor)!=1:raise RuntimeError('CPU observer anchor changed')
            text=text.replace(anchor,anchor+OBSERVER)
        if original.stem=='tb_t80_instruction_paths' and a.direct_reset_negative:
            anchor='resetn<=release_pipe(2);'
            if text.count(anchor)!=1:raise RuntimeError('Reset-model anchor changed')
            text=text.replace(anchor,'resetn<=request_resetn; -- intentional negative fixture')
        target=copies/original.name;target.write_text(text);sources.append(str(target))
    env=dict(os.environ)
    if a.runtime_root:
        env['LD_LIBRARY_PATH']=str(a.runtime_root/'usr/lib/x86_64-linux-gnu')
        env['GHDL_PREFIX']=str(a.runtime_root/'usr/lib/ghdl/mcode')
    result={'state':'running','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in originals},
            'directResetNegative':a.direct_reset_negative,
            'observedSourceSHA256':{Path(p).name:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in sources},
            'observerSHA256':hashlib.sha256(OBSERVER.encode()).hexdigest(),
            'limits':['Actual CPU source with test-only observer and modeled integrated reset release',
                      'Ideal simulation, not formal sensitization or gate hazard/metastability proof',
                      'No timing exception, production HDL or guest cadence change']}
    logs=[]
    try:
        for command in [[a.ghdl,'--version'],[a.ghdl,'-a','--std=08','-fsynopsys',*sources],
                        [a.ghdl,'-e','--std=08','-fsynopsys','tb_t80_instruction_paths'],
                        [a.ghdl,'-r','--std=08','-fsynopsys','tb_t80_instruction_paths','--assert-level=error','--stop-time=500us']]:
            run=subprocess.run(command,cwd=out,env=env,capture_output=True,text=True,timeout=60)
            logs.append(run.stdout+run.stderr)
            if run.returncode:
                if a.direct_reset_negative and 'IR too recent for normal flags capture' in run.stdout+run.stderr:
                    result['state']='expected-reset-age-counterexample';break
                raise RuntimeError('CPU simulation command failed')
        if a.direct_reset_negative:
            if result['state']!='expected-reset-age-counterexample':raise RuntimeError('Missing expected reset-age counterexample')
            print('PASS direct-reset negative: normal flags capture observes recent asynchronous IR reset')
            return
        if 'PASS actual T80 instruction paths' not in ''.join(logs):raise RuntimeError('Completion marker missing')
        result['state']='passed'
    except Exception as error:result.update(state='failed',error=str(error));raise
    finally:
        result['output']='\n'.join(logs);(out/'run.log').write_text(result['output'])
        (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['output'])

if __name__=='__main__':main()
