#!/usr/bin/env python3
"""Fail-closed source inventory of current native APF command writers."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def uncomment(text):
    return re.sub(r'/\*.*?\*/|//[^\n]*',lambda m:''.join('\n' if c=='\n' else ' ' for c in m[0]),text,flags=re.S)
def main():
    p=ROOT/'src/fpga/core/core_top.sv';raw=p.read_text();text=uncomment(raw)
    start=text.index('reg bridge_wstrb;')
    a=text.index('always @(posedge ce_7mp or negedge pico_reset_n)',start)
    b=text.index('\nendmodule',a)
    pattern=r'\b(bridge_wstrb|target_dataslot_(?:read|read_48|write|write_48|getfile|openfile))\s*<='
    writes=[]
    for m in re.finditer(pattern,text):
        assert a<=m.start()<b,'New command producer outside reviewed native FSM'
        writes.append({'signal':m[1],'line':text.count('\n',0,m.start())+1})
    assert writes and any(w['signal']=='target_dataslot_getfile' for w in writes)
    assert not any(w['signal']=='target_dataslot_openfile' and w['line']>3000 for w in writes),'Previously commented open-file path changed'
    names=['src/fpga/core/core_top.sv','src/fpga/core/sector_request_port.sv','src/firmware/main.c','src/firmware/host.h','tools/review_companion_native_producers.py']
    result={'state':'source-inventory-passed','activeCommandWriters':writes,
      'nativeInitiators':[
        {'name':'Startup ROM','source':'src/firmware/main.c','slot':'0x0200','behavior':'Blocking IOCTL download before main service loop; reset flag released afterward.'},
        {'name':'Deferload update handler','source':'src/firmware/main.c','behavior':'Filename lookup except slot3, then disk/VHD mount or default media download. Unknown slot is not ignored; catalog update must be filtered.'},
        {'name':'Disk/VHD sector service','source':'src/firmware/main.c readSector','slots':[1,3],'behavior':'Guest sector_request_port pending flags polled by firmware, then same IOCTL download registers/FSM.'}],
      'findings':['One reviewed native RTL command writer block, not one firmware transaction type.','Native blocking loops must be replaced/adapted before sharing the existing supervisor with the bounded companion loop.','Native update latch is one pending latest snapshot; a later unread native event overwrites it. Filter does not turn it into a queue.','Guest sector pending timing/service latency is not covered by command-path byte tests.'],
      'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in names},
      'limits':'Comment-stripped textual inventory with exact current anchors, not a Verilog/C parser, elaboration proof, firmware execution, all build configurations or physical/device qualification.'}
    (ROOT/'research/companion/diagnostic-target/native-producer-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS native source inventory:',len(writes),'active assignments within the reviewed IOCTL FSM; ROM/update/disk initiators share it')
if __name__=='__main__':main()
