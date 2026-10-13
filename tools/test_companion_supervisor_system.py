#!/usr/bin/env python3
"""Replay a hash-verified native Pico/APF title proof through extracted RTL."""
import argparse,hashlib,json,subprocess,shutil
from pathlib import Path
from PIL import Image
from font_atlas import decode
from test_companion_catalog_display import catalog_frame
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--lifecycle',action='store_true');args=parser.parse_args()
 base=ROOT/'build/companion-c-catalog-loop-chain-test'
 evidence_path=ROOT/'research/companion/diagnostic-target/c-catalog-loop-chain-results.json'
 old=json.loads(evidence_path.read_text())
 for name,digest in old['sourceSHA256'].items():
  assert sha(ROOT/name)==digest,'Source drift: '+name
 for name,digest in old['generatedSHA256'].items():
  assert sha(base/name)==digest,'Artifact drift: '+name
 out=ROOT/'build'/('companion-supervisor-lifecycle-test' if args.lifecycle else 'companion-supervisor-system-test');out.mkdir(parents=True,exist_ok=True)
 for name in ['probe.hex','font.hex','catalog.hex','probe.elf','probe.bin','probe.map','companion_core_bridge_cmd.v','actual-common.v']:
  shutil.copyfile(base/name,out/name)
 text=(base/'fixture-at-run.sv').read_text()
 def remove(start,end,replacement=''):
  nonlocal text
  assert text.count(start)==1 and text.count(end)==1,(start,end)
  a=text.index(start);b=text.index(end,a);text=text[:a]+replacement+text[b:]
 remove('    wire [31:0] cpu_address,cpu_data;','    localparam [31:0] BSS_END', '''
    wire [31:0] cpu_address,cpu_data;wire cpu_valid,cpu_ready,cpu_trap;wire [3:0] cpu_strobes;
    wire [95:0] visible;wire [1519:0] visible_titles;
    wire [23:0] video_rgb;wire video_de,video_hs,video_vs,video_skip;
    wire configured,decode_fault;
''')
 remove('    companion_diagnostic_pad pad(', '    always @(posedge pico)if(sr && cpu_valid && cpu_ready && cpu_address==32\'h60000010', '''
    companion_diagnostic_supervisor #(.TRANSPORT_WINDOW(24'h500000),.CATALOG_WINDOW(24'h500001),
      .BUFFER_BASE(32'h60000000),.CLOCK_HZ(7000000),.PIXEL_HZ(12288000),.ROM_FILE("probe.hex"),.FONT_FILE("font.hex")) island(
      .pico(pico),.sr(sr),.bridge_clk(clk),.bridge_reset_n(actual_reset),.pixel_clk(pixel_clk),.pixel_reset_n(raw_reset),.pad_key(pad_key),
      .configured(configured),.front_offer(front_offer),.front_packet(front_packet),.grant(cg),.rejected(reject),.transport_busy(busy),
      .accepted(accepted),.accepted_ticket(accepted_ticket),.rvalid(rvalid),.rticket(rticket),.rbytes(rbytes),.rerror(rerror),
      .front_take(front_take),.front_release(front_release),.front_release_ticket(front_release_ticket),.release_received(release_received),
      .word_addr(word_addr),.word_data(word_data),.front_idle(front_idle),
      .extension_selected(cpu_address[31:8]==24'h600000),.extension_ready(1'b1),.extension_data(32'b0),
      .cpu_address(cpu_address),.cpu_data(cpu_data),.cpu_valid(cpu_valid),.cpu_ready(cpu_ready),.cpu_trap(cpu_trap),.cpu_strobes(cpu_strobes),
      .decode_fault(decode_fault),.visible(visible),.visible_titles(visible_titles),.video_rgb(video_rgb),
      .video_de(video_de),.video_hs(video_hs),.video_vs(video_vs),.video_skip(video_skip));
    for(genvar bank=0;bank<4;bank=bank+1)begin:poison
      initial for(integer n=0;n<4096;n=n+1)island.workram[bank].ram.mem[n]=8'ha5;
    end
    always @(posedge pico)if(sr && (!configured || decode_fault))$fatal(1,"supervisor configuration/decode fault");
''')
 remove('    companion_diagnostic_bus bus(', '    companion_transport_control #')
 if args.lifecycle:
  from prepare_companion_lifetime_bridge import lifetime_bridge
  text=text.replace('reset_release release_cpu(pico,raw_reset,sr);',"reg cold=0;initial begin repeat(5)@(negedge clk);cold=1;end\n    reset_release release_cpu(pico,cold,sr);")
  text=text.replace('companion_core_bridge_cmd dut(', 'companion_lifetime_bridge_cmd dut(.diagnostic_lifetime_reset_n(cold),')
  text=text.replace('.ROM_FILE("probe.hex"),.FONT_FILE("font.hex")) island(', '.ROM_FILE("probe.hex"),.FONT_FILE("font.hex"),.LIFECYCLE_CONTROL(1)) island(')
  text=text.replace('.configured(configured),.front_offer', '.request_run(raw_reset),.configured(configured),.front_offer')
  (out/'companion_core_bridge_cmd.v').write_text(lifetime_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 text=text.replace('cpu.reg_pc' ,'island.cpu.reg_pc').replace('cpu.cpuregs','island.cpu.cpuregs')
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 names=list(old['sourceSHA256'])+['src/fpga/core/companion_diagnostic_supervisor.sv','tools/test_companion_supervisor_system.py','src/fpga/core/companion_diagnostic_lifecycle.sv']
 if args.lifecycle:names+=['tools/prepare_companion_lifetime_bridge.py','tools/prepare_companion_bridge.py']
 rtl=[n for n in names if n.startswith('src/fpga/core/') and n!='src/fpga/core/core_bridge_cmd.v']
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(fixture),str(out/'companion_core_bridge_cmd.v'),str(out/'actual-common.v'),*rtl],cwd=ROOT,capture_output=True,text=True)
 (out/'compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 with (out/'run.log').open('w') as log:
  subprocess.run(['vvp','-i','-n',str(out/'test.vvp')],cwd=out,stdout=log,stderr=subprocess.STDOUT,text=True,timeout=180,check=True)
 result=(out/'run.log').read_text();assert 'PASS linked C/input/Pico/APF/display' in result,result
 pixels=(out/'pixels.hex').read_text().splitlines();assert len(pixels)==153600
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes())
 for i,state in enumerate([6,3]):
  actual=Image.new('RGB',(320,240));actual.putdata([tuple(bytes.fromhex(v)) for v in pixels[i*76800:(i+1)*76800]])
  expected=catalog_frame(atlas,state,6 if state==6 else 0,0,0,0,['Café 00000'] if state==3 else [])
  actual.save(out/f'frame-{state}.png');assert actual.tobytes()==expected.tobytes(),'Pixel oracle'
 record={'state':'passed','result':result,'baseEvidenceSHA256':sha(evidence_path),'sourceSHA256':{n:sha(ROOT/n) for n in names},
  'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.sv','.v','.elf','.hex','.bin','.map','.png']},
  'qualification':'Extracted supervisor RTL actual Pico/synchronousROM/poisoned byteRAM/ABI1 transport/ABI2 titles/frontend/time/pad/display, same frozen linked firmware and real exported APF/broker/BRAM/result/drain outside subsystem. Exact16KiB memory decode, explicit synthetic windows and marker extension. Ideal clocks, modeled host/receiver words. No APF physical top/PLL/pins/boot metadata/hostfinished/no-latewrite/occupiedreset/SDC/map/fit/Pocket qualification.'}
 if args.lifecycle:record['qualification']='Cold lifetime and real APF Reset Exit separately wired through actual lifetime bridge/lifecycle/CPU admission/cancel gates. Native profile has no occupied Reset Enter injection; policy/FSM tests cover that boundary separately. '+record['qualification']
 (ROOT/'research/companion/diagnostic-target'/('supervisor-lifecycle-system-results.json' if args.lifecycle else 'supervisor-system-results.json')).write_text(json.dumps(record,indent=2)+'\n')
 (out/'tool-at-run.py').write_bytes(Path(__file__).read_bytes());print(result)
if __name__=='__main__':main()
