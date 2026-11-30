#!/usr/bin/env python3
"""Review retrieved backward register-clock traces without changing constraints."""
import argparse,hashlib,json,re
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--raw',type=Path,default=ROOT/'build/register-clock-source-retrieved/build/register-clock-source-review')
 parser.add_argument('--output',type=Path,default=ROOT/'research/companion/supervisor-pll-qip-recovery/register-clock-review.json')
 parser.add_argument('--osd',action='store_true',help='Qualify the new 204-input OSD candidate against its actual inventory')
 parser.add_argument('--psg-read-return',action='store_true',help='Review exact PSG map delta against retrieved instruction-bus trace; includes actual renamed target length nodes')
 parser.add_argument('--wz-displacement',action='store_true',help='Reconcile exact arithmetic-candidate inventory delta; removed RAM proxy nodes remain a review limit')
 parser.add_argument('--nibble-carry',action='store_true',help='Reconcile actual nibble-carry inventory against the previous low9 WZ map')
 parser.add_argument('--pc-hybrid',action='store_true',help='Reconcile exact hybrid inventory against nibble map')
 args=parser.parse_args();raw=args.raw;status=json.loads((raw/'status.json').read_text())
 input_count=204 if args.osd else 203
 assert status['state']=='completed' and status['unchangedInputs']==input_count
 for n,h in status['reportSHA256'].items():assert hashlib.sha256((raw/Path(n).name).read_bytes()).hexdigest()==h
 items={}
 for line in (raw/'register-clock-sources.txt').read_text().splitlines():
  if line.startswith('REGISTER_CLOCK '):
   _,n,c=line.split(maxsplit=2);n=n.strip('{}');c=c.strip('{}');assert n not in items;items[n]=c
 total=re.search(r'TOTAL (\d+) UNRESOLVED (\d+) MULTIPLE (\d+)',(raw/'register-clock-sources.txt').read_text());assert total and int(total[1])==len(items) and int(total[3])==0
 missing=[n for n,c in items.items() if not c];assert len(missing)==2 and all(n.endswith('gpll~PLL_RECONFIGFMAX_CAP_FF') for n in missing)
 cpu='ic|mp1|altera_pll_i|general[2].gpll~PLL_OUTPUT_COUNTER|divclk';fast=cpu.replace('general[2]','general[0]');scopes={}
 def scope(label,select,expected,count=None):
  found={n:c for n,c in items.items() if select(n)};assert found and all(c==expected for c in found.values()),'Clock scope mismatch '+label
  if count is not None:assert len(found)==count
  scopes[label]={'count':len(found),'clock':expected}
 scope('Pico CPU',lambda n:'|picorv32:u_cpu|' in n,cpu,1565)
 scope('Pico ROM ports',lambda n:'|sprom:pico_rom|' in n,cpu,64)
 scope('Pico RAM banks',lambda n:'|spram:picoram[' in n,cpu,300)
 scope('Supervisor reset release',lambda n:'|reset_release:supervisor_release|' in n,cpu,3)
 scope('MMIO CPU response',lambda n:'|supervisor_mmio:mmio_response|response_data' in n,cpu,32)
 scope('Ready',lambda n:n=='core_top:ic|pico_mem_ready',cpu,1)
 scope('APF bridge excluding dual-domain mailboxes',lambda n:'|core_bridge_cmd:icb|' in n and '|bridge_mailboxes:transfer|' not in n,'clk_74a',852)
 scope('Controller sampled buttons',lambda n:'|controller_snapshot:controller_input|sampled_buttons[' in n,cpu,16)
 scope('Guest CPU reset release',lambda n:'|reset_release:guest_release|' in n,fast,3)
 if args.osd:
  scope('OSD adapter',lambda n:'|supervisor_osd_port:osd_cpu_port|' in n,cpu,106)
  def osd_b(n):return '|osdram:osdram|' in n and ('PORTBDATAOUT' in n or '~portb_' in n or '_reg_b[' in n)
  scope('OSD RAM port B',osd_b,'core_top:ic|pix_clk',16)
  scope('OSD RAM port A',lambda n:'|osdram:osdram|' in n and not osd_b(n),cpu,48)
 domain=Counter(items.values());assert domain[cpu]==(3522 if args.pc_hybrid else (3525 if args.nibble_carry else (3523 if args.wz_displacement else (3525 if args.psg_read_return else (3522 if args.osd else 3366))))) and domain['core_top:ic|ce_7mp']==32 and domain['core_top:ic|pix_clk']==75 and domain['core_top:ic|pix_clk_90']==2
 delta={}
 if args.psg_read_return or args.wz_displacement or args.nibble_carry or args.pc_hybrid:
  assert args.osd
  sound=fast.replace('general[0]','general[1]')
  scope('Main CPU',lambda n:'|T80pa:cpu|' in n and '|gs:' not in n,fast,367)
  scope('GS CPU',lambda n:'|T80pa:cpu|' in n and '|gs:' in n,sound,361)
  scope('PSG read returns',lambda n:'|psg_read_return[' in n,sound,16)
  prior=ROOT/'build/instruction-supplement-retrieved/build/register-clock-source-review/register-clock-sources.txt'
  if args.wz_displacement:prior=ROOT/'build/psg-supplement-retrieved/build/psg-register-clock-source-review/register-clock-sources.txt'
  if args.nibble_carry:prior=ROOT/'build/wz-supplement-retrieved/build/wz-register-clock-source-review/register-clock-sources.txt'
  if args.pc_hybrid:prior=ROOT/'build/nibble-map-retrieved/build/wz-register-clock-source-review/register-clock-sources.txt'
  old={}
  for l in prior.read_text().splitlines():
   if l.startswith('REGISTER_CLOCK '):
    _,n,c=l.split(maxsplit=2);old[n.strip('{}')]=c.strip('{}')
  added={n:c for n,c in items.items() if n not in old};removed={n:c for n,c in old.items() if n not in items}
  expected_returns={f'core_top:ic|turbosound:turbosound|jt03:ym2203_{chip}|jt12_top:u_jt12|psg_read_return[{bit}]':sound for chip in (0,1) for bit in range(8)}
  expected_added={**expected_returns,**{f'core_top:ic|target_dataslot_length[{bit}]':cpu for bit in (31,26,24,19,18,15)}}
  expected_removed={f'core_top:ic|target_dataslot_length[{bit}]':cpu for bit in (29,28,20)}
  if args.wz_displacement:
   expected_added={f'core_top:ic|target_dataslot_length[{bit}]':cpu for bit in (30,27)}
   expected_removed={f'core_top:ic|target_dataslot_length[{bit}]':cpu for bit in (31,24,21,18)}
   expected_removed['core_top:ic|u765:u765|i_srt[0]']=fast
   for bit in range(8):expected_removed[f'core_top:ic|gs:gs|dpram:mem|altsyncram:altsyncram_component|altsyncram_k7q2:auto_generated|ram_block1a{bit}~porta_we_reg']=sound
  if args.nibble_carry:
   expected_added={f'core_top:ic|target_dataslot_length[{bit}]':cpu for bit in (31,24,20,16,14,13)}
   expected_added['core_top:ic|u765:u765|i_srt[0]']=fast
   expected_removed={f'core_top:ic|target_dataslot_length[{bit}]':cpu for bit in (30,27,26,19)}
  if args.pc_hybrid:
   expected_added={'core_top:ic|target_dataslot_length[19]':cpu}
   expected_removed={f'core_top:ic|target_dataslot_length[{bit}]':cpu for bit in (25,24,20,16)}
   expected_removed['core_top:ic|u765:u765|i_srt[0]']=fast
  assert added==expected_added and removed==expected_removed
  assert all(items[n]==c for n,c in old.items() if n in items)
  delta={'added':added,'removed':removed,'unchangedConsumerClocks':len(set(old)&set(items)),'priorTraceSHA256':hashlib.sha256(prior.read_bytes()).hexdigest(),'qualification':'Exact mapped node delta:16 new PSG return bits and six added/three removed target_dataslot_length representative nodes, all7MHz. Target source unchanged; mapped inventory is not an equivalence proof.'}
 review={'state':'mapped-register-clock-sources-reviewed','totalTimingNetlistRegisters':len(items),'domainCounts':dict(domain),'qualifiedScopes':scopes,'unresolvedNodes':missing,'multipleClockNodes':0,'reportSHA256':status['reportSHA256'],'unchangedInputs':input_count,'actualInventoryDelta':delta,'qualification':'Nearest declared clock-target trace for mapped logical registers.All qualified supervisor scopes use thirdPLL output,32 retained ce_7mp keepers preserve guest/video cadence. Two unresolved nodes are internal PLL_RECONFIGFMAX_CAP_FF; global check_timing no_clock is0. This inventory adds no exception and does not prove physical timing or qualify external I/O. Timing-netlist logical register count differs from synthesis register resource count.'}
 if args.wz_displacement or args.nibble_carry or args.pc_hybrid:
  banks={}
  for line in (raw/'register-clock-sources.txt').read_text().splitlines():
   if line.startswith('PIN_TRACE ') and '|gs:gs|dpram:mem|' in line:
    match=re.search(r'ram_block1a(\d+)\|clk0',line)
    if match:
     assert 'general[1].gpll~PLL_OUTPUT_COUNTER|divclk' in line
     banks.setdefault(int(match[1]),line)
  assert set(banks)==set(range(64))
  review['GSPhysicalRAMClockPins']={'bankIds':sorted(banks),'clock':sound,'tracedPins':[banks[i] for i in sorted(banks)]}
  review['actualInventoryDelta']['qualification']='Exact common clocks unchanged; two new/four removed target-length representatives, i_srt0 lost fanout and eight removed GS WE proxy names. All64 current RAMclk0pins trace56MHz; clock ownership does not qualify all write/control/device semantics.'
  review['pendingRepresentationReview']='Current64GS RAMclocks qualified; removedWE timing proxy names are not missing RAMclock pins. Map reports i_srt0 lost fanout. Physicalwrite/control/device qualification remains.'

 if args.nibble_carry:
  review['actualInventoryDelta']['qualification']='Exact prior-low9 inventory delta: six added/four removed unchanged-source target-length representatives, i_srt0 returns to the inventory; all common clocks identical. Actual64GS RAMclockpins remain56MHz.'
  review['pendingRepresentationReview']='Register representatives depend on optimization; complete write/control and physical/device qualification remain. No clock or source mutation in this audit.'
 if args.pc_hybrid:
  review['actualInventoryDelta']['qualification']='Exact nibble-to-hybrid delta: one added/four removed target-length representatives and i_srt0 loses fanout. All common consumer clocks identical and64currentGS RAMclockpins56MHz. Mapping aliases do not prove full control or physical equivalence.'
 args.output.write_text(json.dumps(review,indent=2)+'\n');print(json.dumps({'scopes':scopes,'registers':len(items),'unresolved':missing},indent=2))
if __name__=='__main__':main()
