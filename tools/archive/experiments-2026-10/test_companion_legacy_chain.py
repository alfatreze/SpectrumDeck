#!/usr/bin/env python3
"""Actual production loader/BRAM through adapter, broker and exported APF FSM."""
import hashlib,json,subprocess,shutil
from pathlib import Path
from prepare_companion_bridge import derive
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'build/companion-legacy-chain-test';out.mkdir(parents=True,exist_ok=True)
    subprocess.run(['python3','tools/extract_ioctl_test.py'],cwd=ROOT,check=True)
    core=(ROOT/'src/fpga/core/core_top.sv').read_text()
    source=(ROOT/'build/bridge-mailbox-test/ioctl-under-test.svh').read_text()
    source=source.replace('module ioctl_under_test(input clk,','module ioctl_under_test(input clk, clk_74a, bridge_wr, input [31:0] bridge_addr, bridge_wr_data, input [15:0] ioctl_id_req, input')
    source=source.replace(" wire [15:0] ioctl_id_req=16'h100;",'')
    anchor=" wire [31:0] bridgeram_rd_data_ioctl=32'h03020100;"
    assert source.count(anchor)==1
    source=source.replace(anchor,'wire [31:0] bridgeram_rd_data_ioctl;wire clk_pico_ram=clk;')
    a=core.index('bram_block_dp #(',core.index('wire [31:0] bridgeram_rd_data_ioctl;'));b=core.index('\n  );',a)+len('\n  );')
    source=source.replace('\nendmodule\n','\n'+core[a:b].replace('clk_pico','clk_pico_ram')+'\nendmodule\n')
    (out/'loader-at-run.sv').write_text(source)
    (out/'companion_core_bridge_cmd.v').write_text(derive((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
    common=(ROOT/'src/fpga/apf/common.v').read_text();pieces=[]
    for marker in ('module bram_block_dp #(','module synch_3 #'):
        a=common.index(marker);b=common.index('endmodule',a)+len('endmodule');pieces.append(common[a:b])
    (out/'common-at-run.v').write_text('\n'.join(pieces)+'\n')
    names=['src/fpga/core/'+n for n in ['companion_legacy_command_adapter.sv','companion_transport_control.sv',
        'companion_command_broker.sv','companion_command_mailbox.sv','companion_payload_mailbox.sv',
        'companion_payload_buffer.sv','cdc_mailbox.sv','reset_release.sv','bridge_mailboxes.sv']]
    fixture=ROOT/'tests/tb_companion_legacy_chain.sv'
    (out/'fixture-at-run.sv').write_bytes(fixture.read_bytes())
    results={}
    for case,defines in [('positive',[]),('early-release-negative',['-DEARLY_RELEASE'])]:
        exe=out/(case+'.vvp')
        cmd=['iverilog','-g2012',*defines,'-s','tb_companion_legacy_chain','-o',str(exe),
             str(out/'fixture-at-run.sv'),str(out/'loader-at-run.sv'),str(out/'companion_core_bridge_cmd.v'),str(out/'common-at-run.v'),*names]
        c=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
        (out/(case+'-compile.log')).write_text(c.stdout+c.stderr)
        c.check_returncode()
        run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=60)
        (out/(case+'.log')).write_text(run.stdout+run.stderr)
        if case=='positive':assert run.returncode==0 and 'PASS actual legacy/APF broker chain' in run.stdout,run.stdout+run.stderr
        else:assert run.returncode!=0 and 'companion admitted before legacy consumption/CPU ACK' in run.stdout,run.stdout+run.stderr
        results[case]={'exitCode':run.returncode,'output':run.stdout.strip()}
    files=[ROOT/n for n in names]+[fixture,Path(__file__).resolve(),ROOT/'tools/extract_ioctl_test.py',ROOT/'tools/prepare_companion_bridge.py',ROOT/'src/fpga/core/core_top.sv',ROOT/'src/fpga/core/core_bridge_cmd.v',ROOT/'src/fpga/apf/common.v']
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    report={'state':'passed-with-expected-negative','results':results,'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in files},
        'generatedSHA256':{n:sha(out/n) for n in ['loader-at-run.sv','companion_core_bridge_cmd.v','common-at-run.v','fixture-at-run.sv']},
        'limits':'Actual extracted legacy IOCTL/BRAM, new isolated adapter, existing broker/tagged CDC/exported actual APF/result/release/drain. Emulated host/current epoch host_finished/no-late-write; ram_ready tied high, other memory producers absent, zero-size and filename offsets finite fixtures. Six operation bits transported but only READ/READ48/GETFILE exercised. No legacy short-transfer byte-count assurance, native status-update delivery, all-producer contention, joint occupied-reset, C firmware, guest memory execution, physical CDC/timing/packing or device integration qualification. Production core/APF/frozen inputs unchanged.'}
    report['tools']={}
    for name in ['iverilog','vvp']:
        p=Path(shutil.which(name));v=subprocess.run([str(p),'-V'],capture_output=True,text=True)
        (out/(name+'-version.log')).write_text(v.stdout+v.stderr)
        report['tools'][name]={'path':str(p),'binarySHA256':sha(p),'versionLogSHA256':sha(out/(name+'-version.log'))}
    failure=out/'reverse-contention-initial-observer-failure'
    if failure.exists():
        report['preservedFixtureFailure']={'reason':'Registered grant observer compared a new legacy request against a companion grant decided one edge earlier. Corrected observer compares lifetime sampled at the decision edge; adapter/transport RTL unchanged.',
            'SHA256':{p.name:sha(p) for p in sorted(failure.iterdir()) if p.is_file()}}
    (ROOT/'research/companion/diagnostic-target/legacy-chain-results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()
