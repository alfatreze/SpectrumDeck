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
    p.add_argument('--capture-groups',action='store_true',help='Also inspect WZ normal updates and actual register-file writes, including reset-active edges')
    p.add_argument('--input-captures',action='store_true',help='Observe address age at the actual peripheral/memory DI_Reg capture predicate')
    a=p.parse_args()
    out=a.output.resolve()
    if out.exists():raise RuntimeError('Preserve earlier instruction-path test')
    out.mkdir(parents=True);copies=out/'observed';copies.mkdir()
    names=['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']
    observer = OBSERVER
    if a.capture_groups:
        body = (ROOT/'src/fpga/core/T80/T80.vhd').read_text()
        register_file = (ROOT/'src/fpga/core/T80/T80_Reg.vhd').read_text()
        for contract in ['CEN => ClkEn', 'WEH => RegWEH', 'WEL => RegWEL', 'DIRSet => DIRSet']:
            if contract.replace(' ', '') not in body.replace(' ', '').replace('\t', ''):
                raise RuntimeError('Register-file connection changed: '+contract)
        if "elsif CEN = '1' then" not in register_file or register_file.count("if DIRSet = '1' then") != 1:
            raise RuntimeError('Register-file capture priority changed')
        observer = observer.replace('variable flags_samples,', 'variable reg_writes, reset_reg_writes : integer:=0;\n        variable flags_samples,')
        anchor = "        if restoring then restores:=restores+1;end if;"
        observer = observer.replace(anchor, '''        -- WZ normal updates share the main reset/DIRSet/ClkEn branch.
        -- RegsH/L have their own DIRSet/CEN branch without a RESET_n port.
        if DIRSet='0' and ClkEn='1' and (RegWEH='1' or RegWEL='1') then
            reg_writes:=reg_writes+1;
            if RESET_n='0' then reset_reg_writes:=reset_reg_writes+1;end if;
            assert IR'last_event >= 19 ns report "IR too recent for actual register-file write" severity failure;
            assert MCycle'last_event >= 19 ns report "MCycle too recent for actual register-file write" severity failure;
        end if;
''' + anchor)
        observer = observer.replace('            report "IR_PATH_COVERAGE', '            report "CPU_CAPTURE_GROUPS register_writes="&integer\'image(reg_writes)&" reset_register_writes="&integer\'image(reset_reg_writes);\n            assert reg_writes>100 report "Register-file write coverage missing" severity failure;\n            report "IR_PATH_COVERAGE')
    originals=[ROOT/'src/fpga/core/T80'/f'{n}.vhd' for n in names]+[ROOT/'tests/tb_t80_instruction_paths.vhd']
    sources=[]
    for original in originals:
        text=original.read_text()
        if original.stem=='T80':
            anchor='\nbegin\n'
            if text.count(anchor)!=1:raise RuntimeError('CPU observer anchor changed')
            text=text.replace(anchor,anchor+observer)
        if original.stem=='T80pa' and a.input_captures:
            anchor='\nbegin\n'
            if text.count(anchor)!=1:raise RuntimeError('Wrapper input observer anchor changed')
            text=text.replace(anchor,anchor+'''
    input_capture_check: process
        variable ordinary, m1_samples, recent_m1 : integer:=0;
    begin
        wait until rising_edge(CLK);
        if RESET_n='1' and not (CEN_p='1' and CEN_pol='0') and
           CEN_n='1' and CEN_pol='1' and TState="011" and BUSAK='1' then
            if MCycle="001" then
                m1_samples:=m1_samples+1;
                if A'last_event<19 ns then recent_m1:=recent_m1+1;end if;
            else
                ordinary:=ordinary+1;
                assert A'last_event>=19 ns report "Address too recent for ordinary DI_Reg capture" severity failure;
            end if;
        end if;
        if now>399 us then
            report "CPU_INPUT_CAPTURES ordinary="&integer'image(ordinary)&" m1="&integer'image(m1_samples)&" recent_m1="&integer'image(recent_m1);
            assert ordinary>100 and m1_samples>100 report "Input-capture coverage missing" severity failure;
            wait;
        end if;
    end process;
''')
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
            'captureGroups':a.capture_groups,
            'inputCaptures':a.input_captures,
            'observedSourceSHA256':{Path(p).name:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in sources},
            'observerSHA256':hashlib.sha256(observer.encode()).hexdigest(),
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
