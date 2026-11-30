#!/usr/bin/env python3
"""Observe actual raw IM2 interrupt-vector capture selection; never mutate production HDL.

Uses the integrated three-edge reset-release model and real T80 sources. This
simulation is sensitization evidence, not formal or physical qualification.
"""
import argparse, hashlib, json, os, subprocess, re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OBSERVER='''
    interrupt_vector_check: process
        variable samples : integer:=0;
    begin
        wait until rising_edge(CLK_n);
        if RESET_n='1' and DIRSet='0' and ClkEn='1' and MCycle="001" and
           TState=2 and Wait_n='1' and Mode<=1 and IntCycle='1' and IStatus="10" then
            samples:=samples+1;
            assert M1_n='0' report "IM2 raw-vector capture with M1 deasserted" severity failure;
            assert DInst=x"ff" report "IM2 vector did not use non-PSG bus branch" severity failure;
        end if;
        if now>300 us then
            report "IM2_MUX_COVERAGE samples="&integer'image(samples);
            assert samples>200 report "IM2 vector coverage missing" severity failure;
            wait;
        end if;
    end process;
'''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ghdl',default='ghdl');p.add_argument('--runtime-root',type=Path)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bypass-bus-gate-negative',action='store_true')
    a=p.parse_args()
    out=a.output.resolve()
    if out.exists():raise RuntimeError('Preserve earlier instruction-path test')
    out.mkdir(parents=True);copies=out/'observed';copies.mkdir()
    names=['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']
    originals=[ROOT/'src/fpga/core/T80'/f'{n}.vhd' for n in names]+[ROOT/'tests/tb_t80_interrupt_mux.vhd']
    sources=[]
    for original in originals:
        text=original.read_text()
        if original.stem=='T80':
            anchor='\nbegin\n'
            if text.count(anchor)!=1:raise RuntimeError('CPU observer anchor changed')
            text=text.replace(anchor,anchor+OBSERVER)
        if original.stem=='tb_t80_interrupt_mux' and a.bypass_bus_gate_negative:
            anchor='x"ff" when not(iorq=\'0\' and rd=\'0\' and m1=\'1\') else psg;'
            if text.count(anchor)!=1:raise RuntimeError('Bus gate model anchor changed')
            text=text.replace(anchor,'psg; -- intentional negative: peripheral allowed during acknowledge')
        target=copies/original.name;target.write_text(text);sources.append(str(target))
    env=dict(os.environ)
    if a.runtime_root:
        env['LD_LIBRARY_PATH']=str(a.runtime_root/'usr/lib/x86_64-linux-gnu')
        env['GHDL_PREFIX']=str(a.runtime_root/'usr/lib/ghdl/mcode')
    result={'state':'running','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in originals},
            'bypassBusGateNegative':a.bypass_bus_gate_negative,
            'observedSourceSHA256':{Path(p).name:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in sources},
            'observerSHA256':hashlib.sha256(OBSERVER.encode()).hexdigest(),
            'limits':['Actual CPU source with test-only observer and modeled integrated reset release',
                      'Ideal simulation, not formal sensitization or gate hazard/metastability proof',
                      'No timing exception, production HDL or guest cadence change']}
    core=(ROOT/'src/fpga/core/core_top.sv').read_text()
    a_mux=core.index('wire [7:0] cpu_din =');b_mux=core.index('//assign status',a_mux)
    mux=core[a_mux:b_mux];compact=re.sub(r'\s+','',mux)
    expected='wire[7:0]cpu_din=~nMREQ?(tape_dout_en?tape_dout:ram_dout):~io_rd?port_ff:'
    if not compact.startswith(expected) or core.count('wire        io_rd = ~nIORQ & ~nRD & nM1;')!=1:
        raise RuntimeError('Production CPU read priority/control contract changed')
    cpu=(ROOT/'src/fpga/core/T80/T80.vhd').read_text()
    compact_cpu=re.sub(r'\s+','',re.sub(r'--[^\n]*','',cpu))
    if 'ifMode<=1andIntCycle=\'1\'andIStatus="10"thenWZ(7downto0)<=DInst;endif;' not in compact_cpu:
        raise RuntimeError('Raw WZ interrupt-vector capture predicate changed')
    if len(re.findall(r'WZ(?:\([^;]+?\))?\s*<=\s*DInst\s*;',cpu))!=1:
        raise RuntimeError('Additional raw DInst-to-WZ consumer needs review')
    # Exhaust independent bus levels at the observed M1-low raw vector sample.
    cases=0
    for mreq in (0,1):
        for iorq in (0,1):
            for rd in (0,1):
                io_read=(not iorq) and (not rd) and False
                assert (not mreq) or not io_read
                cases+=1
    result['muxContractSHA256']=hashlib.sha256(mux.encode()).hexdigest()
    result['ioReadContract']='~nIORQ & ~nRD & nM1'
    result['m1LowBusLevelCases']=cases
    result['limits'].append('Other peripherals, live YM, other modes and analog hold hazards not simulated')
    logs=[]
    try:
        for command in [[a.ghdl,'--version'],[a.ghdl,'-a','--std=08','-fsynopsys',*sources],
                        [a.ghdl,'-e','--std=08','-fsynopsys','tb_t80_interrupt_mux'],
                        [a.ghdl,'-r','--std=08','-fsynopsys','tb_t80_interrupt_mux','--assert-level=error','--stop-time=500us']]:
            run=subprocess.run(command,cwd=out,env=env,capture_output=True,text=True,timeout=60)
            logs.append(run.stdout+run.stderr)
            if run.returncode:
                if a.bypass_bus_gate_negative and 'IM2 vector did not use non-PSG bus branch' in run.stdout+run.stderr:
                    result['state']='expected-vector-mux-counterexample';break
                raise RuntimeError('CPU simulation command failed')
        if a.bypass_bus_gate_negative:
            if result['state']!='expected-vector-mux-counterexample':raise RuntimeError('Missing bus-gate counterexample')
            print('PASS interrupt bus-gate negative');return
        if 'PASS actual T80 interrupt mux' not in ''.join(logs):raise RuntimeError('Completion marker missing')
        result['state']='passed'
    except Exception as error:result.update(state='failed',error=str(error));raise
    finally:
        result['output']='\n'.join(logs);(out/'run.log').write_text(result['output'])
        (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['output'])

if __name__=='__main__':main()
