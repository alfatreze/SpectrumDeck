#!/usr/bin/env python3
"""Real VHDL T80 and Verilog sound co-simulation over a bounded text protocol.

Edits only isolated copies. PSG return-register option defaults to legacy;
FM status bypasses the experiment. No FPGA candidate/constraints changed.
"""
import argparse,hashlib,json,os,re,subprocess,time
from threading import Event,Timer
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SSH=['ssh','-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-p','2222','-o','BatchMode=yes','taualpha@127.0.0.1']
SCP=['scp','-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-P','2222']
GHDL='/tmp/spectrumdeck-vhdl-tools/runtime/usr/bin/ghdl-mcode'
ENV=['env','LD_LIBRARY_PATH=/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/x86_64-linux-gnu','GHDL_PREFIX=/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/ghdl/mcode']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--vm-root',required=True)
    parser.add_argument('--stale-return-negative',action='store_true',help='Require a selected-read counterexample with the experimental return stuck at FF')
    a=parser.parse_args();out=a.output.resolve()
    if out.exists():raise RuntimeError('Preserve earlier co-simulation attempt')
    if not re.fullmatch(r'/tmp/spectrumdeck-[a-z0-9-]+',a.vm_root):raise RuntimeError('Isolated VM path required')
    out.mkdir(parents=True);cpu=out/'cpu';sound=out/'sound';cpu.mkdir();sound.mkdir()
    base=Path(json.loads((ROOT/'research/companion/instruction-bus/preparation.json').read_text())['candidate'])
    hashes=json.loads((ROOT/'research/companion/instruction-bus/map-review.json').read_text())['inputSHA256']
    originals=[]
    for name in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']:
        rel=f'src/fpga/core/T80/{name}.vhd';p=base/rel;assert sha(p)==hashes[rel];originals.append(p)
        text=p.read_text()
        if name=='T80pa':
            anchor='        DI          : in  std_logic_vector(7 downto 0);'
            assert text.count(anchor)==1;text=text.replace(anchor,anchor+'\n        TEST_CAPTURE : out std_logic;')
            anchor='\nbegin\n';assert text.count(anchor)==1
            text=text.replace(anchor,anchor+'''    TEST_CAPTURE <= '1' when RESET_n='1' and not (CEN_p='1' and CEN_pol='0') and
        CEN_n='1' and CEN_pol='1' and TState="011" and BUSAK='1' else '0';
''')
        (cpu/p.name).write_text(text)
    rom=[]
    for chip in (0,1):
        rom += [0x01,0xfd,0xff,0x3e,0xfe|chip,0xed,0x79]
        for reg in range(16):
            rom += [0x3e,reg,0xed,0x79,0x06,0xbf,0x3e,(reg*17+chip*23)&255,0xed,0x79,0x06,0xff,0xed,0x78]
    rom += [0xc3,0,0]
    fixture=(ROOT/'tests/tb_t80_psg_cosim.vhd').read_text().replace('ROM_BYTES',','.join(f'x"{b:02x}"' for b in rom))
    (cpu/'tb_t80_psg_cosim.vhd').write_text(fixture)
    qip=(base/'src/fpga/core/jt12/jt03.qip').read_text()
    names=re.findall(r'VERILOG_FILE\s+\[file join \$::quartus\(qip_path\) (\S+)\s*\]',qip)
    paths=[base/'src/fpga/core/jt12'/n for n in names]+[base/'src/fpga/core/ym2149.sv',base/'src/fpga/core/turbosound.sv']
    for p in paths:
        rel=str(p.relative_to(base));assert sha(p)==hashes[rel];originals.append(p);text=p.read_text()
        if p.name=='turbosound.sv':
            text=text.replace('module turbosound\n','module turbosound #(parameter PSG_READ_PIPELINE=0)\n')
            for i in (0,1):text=text.replace(f'jt03 ym2203_{i}',f'jt03 #(.PSG_READ_PIPELINE(PSG_READ_PIPELINE)) ym2203_{i}')
        if p.name=='jt03.v':
            text=text.replace('module jt03(', 'module jt03 #(parameter PSG_READ_PIPELINE=0)(')
            text=text.replace('jt12_top #(', 'jt12_top #(.PSG_READ_PIPELINE(PSG_READ_PIPELINE),')
        if p.name=='jt12_top.v':
            text=text.replace('parameter use_lfo=', 'parameter PSG_READ_PIPELINE=0;\nparameter use_lfo=')
            anchor='assign dout = addr[0] ? psg_dout : fm_dout;';assert text.count(anchor)==1
            text=text.replace(anchor,'''reg [7:0] psg_read_return;
        always @(posedge clk) if(rst) psg_read_return <= 8'hff; else psg_read_return <= psg_dout;
        assign dout = addr[0] ? (PSG_READ_PIPELINE ? psg_read_return : psg_dout) : fm_dout;''')
            text=text.replace('if( use_ssg==1 ) begin', 'if( use_ssg==1 ) begin : psg_read_probe')
            if a.stale_return_negative:
                text=text.replace('else psg_read_return <= psg_dout;', "else psg_read_return <= 8'hff; // intentional stale return")
        if p.name=='jt12_div.v':
            # Legacy non-ANSI required parameter is rejected by Verilator5.052.
            # Every tested divider receives num_ch explicitly from jt12_mmr.
            assert 'jt12_div #(.use_ssg(use_ssg),.num_ch(num_ch))' in (base/'src/fpga/core/jt12/jt12_mmr.v').read_text()
            assert text.count('parameter use_ssg=0, num_ch;')==1
            text=text.replace('parameter use_ssg=0, num_ch;', 'parameter use_ssg=0, num_ch=3; // simulation-only unused default; instance overrides')
        (sound/p.name).write_text(text)
    for p in (base/'src/fpga/core/jt12').glob('*.hex'):(out/p.name).write_bytes(p.read_bytes())
    top='''module psg_compare(input clk,reset,pause,b0,c0,b1,c1,input [7:0] d0,d1,output [7:0] q0,q1,output [4:0] read_index,write_index,output write_active);
reg [3:0] counter=0;reg p1=0,p2=0,p3=0,ce=0;
always @(posedge clk) begin p1<=pause;p2<=p1;p3<=p2;counter<=counter+1'b1;ce<=!counter & ~p3;end
turbosound #(.PSG_READ_PIPELINE(0)) original(.RESET(reset),.CLK(clk),.CE(ce),.ENABLE(1'b1),.PSG_MIX(1'b0),.PSG_TYPE(1'b0),.BDIR(b0),.BC(c0),.DI(d0),.DO(q0));
turbosound #(.PSG_READ_PIPELINE(1)) experiment(.RESET(reset),.CLK(clk),.CE(ce),.ENABLE(1'b1),.PSG_MIX(1'b0),.PSG_TYPE(1'b0),.BDIR(b1),.BC(c1),.DI(d1),.DO(q1));
wire [3:0] index0=original.ym2203_0.u_jt12.psg_read_probe.u_psg.addr[3:0];
wire [3:0] index1=original.ym2203_1.u_jt12.psg_read_probe.u_psg.addr[3:0];
assign read_index={original.ay_select,original.ay_select?index1:index0};
assign write_index=read_index;
assign write_active=original.ay_select ?
 (original.ym2203_1.u_jt12.psg_read_probe.u_psg.BDIR & ~original.ym2203_1.u_jt12.psg_read_probe.u_psg.BC) :
 (original.ym2203_0.u_jt12.psg_read_probe.u_psg.BDIR & ~original.ym2203_0.u_jt12.psg_read_probe.u_psg.BC);
endmodule
'''
    (out/'psg_compare.sv').write_text(top)
    (out/'psg_cosim.cpp').write_bytes((ROOT/'tests/psg_cosim.cpp').read_bytes())
    state={'state':'preparing','sourceSHA256':{str(p.relative_to(base)):sha(p) for p in originals},
           'staleReturnNegative':a.stale_return_negative,
           'qualification':'Actual RTL closed-loop ideal co-simulation, temporary PSG return-register option. CPU input phase is maximum simultaneous CEN with WAIT/pause/restore; not full production cadence, FM/IO port or device qualification.'}
    def save():(out/'results.json').write_text(json.dumps(state,indent=2)+'\n')
    save()
    try:
        with (out/'verilator-build.log').open('w') as log:
            subprocess.run(['verilator','--cc','--exe','--build','-j','2','-Wno-fatal','--top-module','psg_compare','--Mdir','obj','psg_compare.sv',*['sound/'+p.name for p in paths],'psg_cosim.cpp'],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
        subprocess.run([*SSH,'mkdir','-p',a.vm_root],check=True)
        subprocess.run([*SCP,'-r',str(cpu),f'taualpha@127.0.0.1:{a.vm_root}/'],check=True)
        sources=[a.vm_root+'/cpu/'+p.name for p in originals if p.suffix=='.vhd']+[a.vm_root+'/cpu/tb_t80_psg_cosim.vhd']
        for cmd in [[*ENV,GHDL,'-a','--std=08','-fsynopsys',*sources],[*ENV,GHDL,'-e','--std=08','-fsynopsys','tb_t80_psg_cosim']]:
            with (out/'ghdl-build.log').open('a') as log:subprocess.run([*SSH,'cd',a.vm_root,'&&',*cmd],stdout=log,stderr=subprocess.STDOUT,check=True)
        state['cases']=[];save()
        for phase in ((0,) if a.stale_return_negative else (0,1)):
            case={'phase':phase,'state':'running'};state['cases'].append(case);save()
            with (out/f'phase-{phase}-ghdl.stderr').open('w') as err,(out/f'phase-{phase}-model.stderr').open('w') as modelerr,(out/f'phase-{phase}.log').open('w') as log:
                sim=subprocess.Popen([*SSH,'cd',a.vm_root,'&&',*ENV,GHDL,'-r','--std=08','-fsynopsys','tb_t80_psg_cosim','--assert-level=error'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True,bufsize=1)
                model=subprocess.Popen([str(out/'obj/Vpsg_compare'),str(phase)],cwd=out,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=modelerr,text=True,bufsize=1)
                started=time.monotonic()
                expired=Event()
                def deadline(owned=(sim,model)):
                    expired.set()
                    for child in owned:
                        if child.poll() is None:child.terminate()
                timer=Timer(180,deadline);timer.start()
                try:
                    for line in sim.stdout:
                        if time.monotonic()-started>180:raise RuntimeError('Co-simulation deadline exceeded')
                        if line.startswith(('A ','B ')):
                            model.stdin.write(line);model.stdin.flush();reply=model.stdout.readline()
                            if not reply:raise RuntimeError('Sound model stopped')
                            sim.stdin.write(reply);sim.stdin.flush()
                        else:log.write(line);log.flush()
                    sim.stdin.close();model.stdin.close()
                    rc=sim.wait(timeout=10);mr=model.wait(timeout=10)
                    if expired.is_set():raise RuntimeError('Co-simulation deadline exceeded')
                    if rc or mr:
                        if not a.stale_return_negative:raise RuntimeError('CPU/sound comparison failed')
                finally:
                    timer.cancel()
                    for proc in (sim,model):
                        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
            text=(out/f'phase-{phase}.log').read_text()
            if a.stale_return_negative:
                if 'Registered PSG changed selected CPU read' not in text:raise RuntimeError('Missing stale-read counterexample')
                case.update(state='expected-stale-read-counterexample',elapsedSeconds=time.monotonic()-started);save();continue
            if 'PASS PSG_COSIM' not in text:raise RuntimeError('Missing complete CPU/read coverage')
            case.update(state='passed',elapsedSeconds=time.monotonic()-started);save()
        state['state']='expected-stale-read-counterexample' if a.stale_return_negative else 'passed'
    except Exception as e:state.update(state='failed',error=str(e));raise
    finally:
        state['generatedSHA256']={str(p.relative_to(out)):sha(p) for d in [cpu,sound] for p in d.iterdir()}
        state['driverSHA256']=sha(Path(__file__))
        state['fixtureSHA256']=sha(ROOT/'tests/tb_t80_psg_cosim.vhd')
        state['modelDriverSHA256']=sha(ROOT/'tests/psg_cosim.cpp')
        save()
    print(json.dumps(state['cases'],indent=2))
if __name__=='__main__':main()
