#!/usr/bin/env python3
"""Actual APF host updates/status CDC plus extracted native pending latch."""
import argparse,hashlib,json,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--event-channel',action='store_true');args=parser.parse_args()
    suffix='-events' if args.event_channel else ''
    out=ROOT/('build/companion-slot-updates'+suffix+'-test');out.mkdir(parents=True,exist_ok=True)
    core=(ROOT/'src/fpga/core/core_top.sv').read_text()
    a=core.index('always @(posedge clk_pico',core.index('reg old_dataslot_update;'))
    b=core.index('\ninitial begin',a)
    header='''module native_update_under_test(input clk_pico,pico_reset_n,dataslot_update_s,
 input [15:0] dataslot_update_id_s,input [31:0] dataslot_update_size_s,input dataslot_ack,
 output reg pico_dataslot_update,output reg [15:0] pico_dataslot_id,
 output reg [31:0] pico_dataslot_size_l,output reg [15:0] pico_dataslot_size_u);
 reg old_dataslot_update;
'''
    native=out/'native-latch-at-run.sv';native.write_text(header+core[a:b]+'\nendmodule\n')
    common=(ROOT/'src/fpga/apf/common.v').read_text();a=common.index('module synch_3 #');b=common.index('endmodule',a)+len('endmodule')
    sync=out/'sync-at-run.v';sync.write_text(common[a:b]+'\n')
    names=['src/fpga/core/'+n for n in ['core_bridge_cmd.v','bridge_mailboxes.sv','cdc_mailbox.sv','reset_release.sv','companion_slot_update_router.sv']]
    fixture=ROOT/'tests/tb_companion_slot_updates.sv';fixture_text=fixture.read_text()
    if args.event_channel:
        names.append('src/fpga/core/companion_update_event_channel.sv')
        fixture_text=fixture_text.replace('.dataslot_update_s(update),.dataslot_update_id_s(slot),.dataslot_update_size_s(size),','.dataslot_update_s(),.dataslot_update_id_s(),.dataslot_update_size_s(),')
        anchor=' wire nv,cv;'
        assert fixture_text.count(anchor)==1
        fixture_text=fixture_text.replace(anchor,""" wire event_overflow;
 companion_update_event_channel channel(bridge,reset_n,
  dut.hstate==dut.ST_PARSE && dut.host_cmd==16'h008a,dut.host_20[15:0],dut.host_24,
  cpu,sr,1'b1,update,slot,size,event_overflow);
 always @(posedge cpu)if(sr && event_overflow)$fatal(1,"unexpected serialized update overflow");
"""+anchor)
    (out/'fixture-at-run.sv').write_text(fixture_text)
    (out/'runner-at-run.py').write_bytes(Path(__file__).read_bytes())
    results={}
    for name,defines in [('positive',[]),('disabled-filter-negative',['-DNO_FILTER'])]:
        exe=out/(name+'.vvp')
        c=subprocess.run(['iverilog','-g2012',*defines,'-s','tb_companion_slot_updates','-o',str(exe),str(out/'fixture-at-run.sv'),str(native),str(sync),*names],cwd=ROOT,capture_output=True,text=True)
        (out/(name+'-compile.log')).write_text(c.stdout+c.stderr);c.check_returncode()
        run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=30)
        (out/(name+'.log')).write_text(run.stdout+run.stderr)
        if name=='positive':assert run.returncode==0 and 'PASS actual APF slot update isolation' in run.stdout,run.stdout+run.stderr
        else:assert run.returncode!=0 and 'catalog update leaked to native loader' in run.stdout,run.stdout+run.stderr
        results[name]={'exitCode':run.returncode,'output':run.stdout.strip()}
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    files=[ROOT/n for n in names]+[fixture,Path(__file__).resolve(),ROOT/'src/fpga/core/core_top.sv',ROOT/'src/fpga/apf/common.v',ROOT/'src/firmware/main.c']
    report={'state':'passed-with-expected-negative','results':results,'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in files},'generatedSHA256':{p.name:sha(p) for p in [native,sync,out/'fixture-at-run.sv']},
        'limits':'Actual unchanged APF host decoder/status mailbox and extracted native latch; isolated combinational slot policy, configured test slot0345. One emulated target command, serialized emulated host updates, ideal 14ns/142ns clocks. Not composed with broker ownership/firmware/diagnostic metadata remount or all media producers. Original native pending latch overwrites unread native events; APF status snapshots may coalesce under load, no queue/lossless-event guarantee. No production allocation/wiring, physical CDC/timing/packing/reset/device qualification.'}
    report['tools']={}
    for n in ['iverilog','vvp']:
        p=Path(shutil.which(n));v=subprocess.run([str(p),'-V'],capture_output=True,text=True)
        log=out/(n+'-version.log');log.write_text(v.stdout+v.stderr)
        report['tools'][n]={'binarySHA256':sha(p),'versionLogSHA256':sha(log)}
    if args.event_channel:report['limits']='Actual APF raw 008A execution event through bounded event channel and catalog filter/native latch; serialized ideal clocks. Separate saturation/overflow proof required. Native unread latch still latest snapshot; no stable software claim or physical CDC qualification.'
    (ROOT/('research/companion/diagnostic-target/slot-updates'+suffix+'-results.json')).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()
