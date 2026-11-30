#!/usr/bin/env python3
"""Sanitized bounded native service plus unsafe-cancel counterexample."""
import hashlib,json,subprocess,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'build/native-ioctl-service-test';out.mkdir(parents=True,exist_ok=True)
    names=['src/companion/native_ioctl_service.c','src/companion/native_ioctl_service.h','tests/native_ioctl_service_probe.c','tools/test_native_ioctl_service.py','src/firmware/host.h','src/fpga/core/core_top.sv']
    text=(ROOT/names[0]).read_text();(out/'service-at-run.c').write_text(text)
    fixture=out/'fixture-at-run.c';fixture.write_bytes((ROOT/names[2]).read_bytes())
    # Bind the native offsets to current host constants and hardware read/write
    # aliases; these are NOT diagnostic-bus constants or new base allocations.
    host=(ROOT/names[4]).read_text();core=(ROOT/names[5]).read_text()
    for n,v in {'SET_SIZE':0,'SET_ADDR_U':4,'SET_ADDR_L':8,'SET_ID':12,'DOWNLOAD':16,'COMPLETE_ACK':32,'SET_INDEX':36}.items():
        m=re.search(r'^#define\s+'+n+r'\s+(0x[0-9a-fA-F]+)',host,re.M);assert m and int(m[1],16)==v,n
    for binding in ["32'h4000_00_00: ioctl_size_req<=pico_mem_wr;",
                    "32'h4000_00_04: ioctl_addr_h_req<=pico_mem_wr[15:0];",
                    "32'h4000_00_08: ioctl_addr_l_req<=pico_mem_wr;",
                    "32'h4000_00_0c: ioctl_id_req<=pico_mem_wr[15:0];",
                    "32'h4000_00_10: ioctl_download_req<=pico_mem_wr[0];",
                    "32'h4000_00_20: pico_ioctl_complete_ack<=pico_mem_wr[0];",
                    "32'h4000_00_24: ioctl_index<=pico_mem_wr[7:0];",
                    "{29'h0,ioctl_error}","{31'h0,ioctl_complete}"]:
        assert binding in core,binding
    results={}
    for name in ['positive','unsafe-cancel-negative']:
        source=out/(name+'.c')
        if name=='positive':source.write_text(text)
        else:
            anchor='if(s->abort_result!=SD_NATIVE_IDLE && !s->issued)'
            assert text.count(anchor)==1;source.write_text(text.replace(anchor,'if(s->abort_result!=SD_NATIVE_IDLE)',1))
        exe=out/name
        c=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',str(source),str(fixture),'-o',str(exe)],cwd=ROOT,capture_output=True,text=True)
        (out/(name+'-compile.log')).write_text(c.stdout+c.stderr);c.check_returncode()
        run=subprocess.run([str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=30)
        (out/(name+'.log')).write_text(run.stdout+run.stderr)
        if name=='positive':assert run.returncode==0 and 'PASS bounded native IOCTL' in run.stdout,run.stdout+run.stderr
        else:assert run.returncode!=0 and 'released before native completion drained' in run.stderr,run.stdout+run.stderr
        results[name]={'exitCode':run.returncode,'output':(run.stdout+run.stderr).strip()}
    llvm='/opt/homebrew/opt/llvm/bin/clang'
    subprocess.run([llvm,'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-fno-builtin','-Os','-fstack-usage','-Wall','-Wextra','-Werror','-Isrc/companion','-c',names[0],'-o',str(out/'service.o')],cwd=ROOT,check=True)
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    report={'state':'passed-with-expected-negative','results':results,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{n:sha(out/n) for n in ['service-at-run.c','positive.c','unsafe-cancel-negative.c','fixture-at-run.c','service.o','service.su']},'rv32StackUsage':(out/'service.su').read_text(),
      'limits':'Host ASan/UBSan actual service with modeled serialized native registers/idle claim/completion/error/drain and scheduler calls; RV32I object only, not linked Pico/APF/guest or MMIO binding. claim must prove exclusive whole native lifetime/idle/request edge; false write means no effect. Native cancellation waits indefinitely for actual completion if host/clock/read path never recovers. No guest-safe abort, external latency deadline or production integration claim.'}
    report['tools']={}
    for n in [shutil.which('clang'),llvm]:
        p=Path(n);v=subprocess.run([str(p),'--version'],capture_output=True,text=True)
        report['tools'][str(p)]={'binarySHA256':sha(p),'version':v.stdout.strip()}
    (ROOT/'research/companion/diagnostic-target/native-ioctl-service-results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(results,indent=2));print(report['rv32StackUsage'])
if __name__=='__main__':main()
