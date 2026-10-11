#!/usr/bin/env python3
"""Review retrieved backward register-clock traces without changing constraints."""
import hashlib,json,re
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]

def main():
 raw=ROOT/'build/register-clock-source-retrieved/build/register-clock-source-review';status=json.loads((raw/'status.json').read_text())
 assert status['state']=='completed' and status['unchangedInputs']==203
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
 domain=Counter(items.values());assert domain[cpu]==3366 and domain['core_top:ic|ce_7mp']==32 and domain['core_top:ic|pix_clk']==75 and domain['core_top:ic|pix_clk_90']==2
 review={'state':'mapped-register-clock-sources-reviewed','totalTimingNetlistRegisters':len(items),'domainCounts':dict(domain),'qualifiedScopes':scopes,'unresolvedNodes':missing,'multipleClockNodes':0,'reportSHA256':status['reportSHA256'],'unchangedInputs':203,'qualification':'Nearest declared clock-target trace for mapped logical registers.3366 supervisor keepers use thirdPLL output,32 retained ce_7mp keepers preserve guest/video cadence. Two unresolved nodes are internal PLL_RECONFIGFMAX_CAP_FF; global check_timing no_clock is0. This inventory adds no exception and does not prove physical timing or qualify external I/O. Timing-netlist logical register count differs from synthesis register resource count.'}
 (ROOT/'research/companion/supervisor-pll-qip-recovery/register-clock-review.json').write_text(json.dumps(review,indent=2)+'\n');print(json.dumps({'scopes':scopes,'registers':len(items),'unresolved':missing},indent=2))
if __name__=='__main__':main()
