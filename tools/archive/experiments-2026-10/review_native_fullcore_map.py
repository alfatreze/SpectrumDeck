#!/usr/bin/env python3
"""Review retrieved map/audits for measurement fit, never timing acceptance."""
import argparse,hashlib,json,re,fnmatch
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);a=p.parse_args();raw=a.raw
 ev=ROOT/'research/companion/diagnostic-target';prep=json.loads((ev/'native-fullcore-preparation.json').read_text())
 mapstatus=json.loads((raw/'stage-map/status.json').read_text())
 metadata=None
 if mapstatus['state']!='completed':
  assert mapstatus['state']=='failed' and mapstatus.get('error')=='Frozen drift: src/fpga/ap_core.qsf',mapstatus
  metadata=json.loads((raw/'map-input-metadata-review.json').read_text())
  assert metadata['state']=='reviewed-version-label-only-restored-original' and metadata['unchangedInputs']==223
 auditfolder='map-audit-recovery-worker' if metadata else 'map-audit-worker'
 audit=json.loads((raw/auditfolder/'status.json').read_text());assert audit['state']=='completed',audit
 for n,h in audit['reportSHA256'].items():assert sha(raw/n)==h,n
 for n,h in prep['sourceSHA256'].items():assert sha(raw/n)==h,n
 source_review=json.loads((ev/'native-fullcore-source-review.json').read_text())
 assert source_review['state']=='source-reviewed-for-map'
 assert sha(raw/'build/quartus-input-manifest.json')==source_review['sourceManifestSHA256']
 log=(raw/'stage-map/tool.log').read_text();assert 'Analysis & Synthesis was successful' in log
 assert not re.search(r'(?m)^Error ',log)
 assert 'Ignored assignment POWER_UP' not in log
 rpt=(raw/'src/fpga/output_files/ap_core.map.rpt').read_text();resources={}
 for key in ['Total registers','Total block memory bits','Total DSP Blocks','Total PLLs']:
  m=re.search(r'; '+re.escape(key)+r'\s*;\s*([^;]+);',rpt);assert m,key;resources[key]=m[1].strip()
 assert int(resources['Total PLLs'])==2
 assert 1000000<int(resources['Total block memory bits'].replace(',',''))<2500000
 rows=[]
 for line in rpt[rpt.index('; Analysis & Synthesis RAM Summary'):].splitlines():
  cells=[c.strip() for c in line.split(';')[1:-1]]
  if len(cells)==9 and cells[3].isdigit() and cells[4].isdigit() and cells[7].isdigit():rows.append(cells)
  if rows and line.startswith('; Analysis & Synthesis DSP Block Usage Summary'):break
 assert len(rows)==29 and sum(int(c[7]) for c in rows)==int(resources['Total block memory bits'].replace(',',''))
 constraints=(raw/'map-audit/constraints.rpt').read_text()
 counts={cmd:sum(line.lstrip().startswith('; '+cmd+' ') for line in constraints.splitlines()) for cmd in ['set_false_path','set_max_delay','set_min_delay','set_multicycle_path','set_clock_groups']}
 assert counts=={'set_false_path':2,'set_max_delay':0,'set_min_delay':0,'set_multicycle_path':0,'set_clock_groups':0},counts
 vendor_rows=[line for line in constraints.splitlines() if line.lstrip().startswith('; set_false_path ')]
 expected_vendor=[('*rdptr_g*','*ws_dgrp|dffpipe_tu8:dffpipe13|dffe14a*'),('*delayed_wrptr_g*','*rs_dgwp|dffpipe_su8:dffpipe10|dffe11a*')]
 assert len(vendor_rows)==2 and all('HDL-embedded SDC_STATEMENT' in line for line in vendor_rows)
 for line,(source,target) in zip(vendor_rows,expected_vendor):assert '[get_keepers {'+source+'}]' in line and '[get_keepers {'+target+'}]' in line,line
 clocks={}
 for line in (raw/'map-clock-review/register-clock-sources.txt').read_text().splitlines():
  if line.startswith('REGISTER_CLOCK '):
   _,n,c=line.split(maxsplit=2);n=n.strip('{}');assert n not in clocks;clocks[n]=c.strip('{}')
 vendor_scopes=[]
 for source,target in expected_vendor:
  src=[n for n in clocks if fnmatch.fnmatchcase(n,source)];dst=[n for n in clocks if fnmatch.fnmatchcase(n,target)]
  assert src and dst and all('|audio_mixer:audio_mixer|sync_fifo:sync_fifo|dcfifo:dcfifo_component|' in n for n in src+dst),(src,dst)
  vendor_scopes.append({'sourcePattern':source,'targetPattern':target,'sourceRegisters':src,'targetRegisters':dst,'origin':'Inherited Intel dcfifo HDL-embedded pointer synchronizer SDC; no user exception added'})
 total=re.search(r'TOTAL (\d+) UNRESOLVED (\d+) MULTIPLE (\d+)',(raw/'map-clock-review/register-clock-sources.txt').read_text());assert total and int(total[1])==len(clocks) and int(total[3])==0
 missing=[n for n,c in clocks.items() if not c];assert len(missing)==2 and all(n.endswith('gpll~PLL_RECONFIGFMAX_CAP_FF') for n in missing),missing
 cpu='ic|mp1|altera_pll_i|general[2].gpll~PLL_OUTPUT_COUNTER|divclk';fast=cpu.replace('general[2]','general[0]');sound=cpu.replace('general[2]','general[1]')
 scopes={}
 def scope(label,token,clock,min_count=1,exclude=None):
  entries={n:c for n,c in clocks.items() if token in n and (exclude is None or exclude not in n)}
  assert len(entries)>=min_count and all(c==clock for c in entries.values()),(label,len(entries),Counter(entries.values()))
  scopes[label]={'count':len(entries),'clock':clock}
 scope('Pico','|picorv32:u_cpu|',cpu,500)
 scope('Main T80','|T80pa:cpu|',fast,350,'|gs:gs|')
 scope('GS T80','|gs:gs|T80pa:cpu|',sound,350)
 scope('FDC','|u765:u765|',fast,700)
 scope('SDRAM','|sdram:ram|',fast,50)
 scope('PSG returns','|psg_read_return[',sound,16)
 scope('Native register bank','|companion_native_ioctl_bus:native_bus|',cpu,50)
 scope('Guest launch control','|companion_guest_launch_control:control|',cpu,20,'|reset_release:guest_release|')
 scope('Update bridge pending','|companion_update_event_channel:integration_updates|packet[','clk_74a',40)
 scope('Update overflow synchronization','|companion_update_event_channel:integration_updates|overflow_sync[',cpu,3)
 pad=(raw/'map-pad-powerup-review/parameters.txt').read_text();blocks=re.split(r'(?=^ATOM )',pad,flags=re.M)[1:];assert len(blocks)==87
 padcounts=Counter()
 for block in blocks:
  m=re.search(r'NAME \{(io_pad_controller:ipm\|(rx_timeout|auto_poll_cnt|heartbeat_cnt|cont1_key)\[\d+\])\} TYPE FF',block);assert m,block
  assert 'PARAM BOOL_POWERS_UP 0' in block and 'PARAM BOOL_POWER_UP_DONT_CARE 0' in block
  assert clocks[m[1]]=='clk_74a';padcounts[m[2]]+=1
 assert dict(padcounts)=={'rx_timeout':21,'auto_poll_cnt':15,'heartbeat_cnt':19,'cont1_key':32}
 coverage=(raw/'map-audit/coverage.rpt').read_text();coverage_counts={}
 for name in ['no_clock','multiple_clock','generated_clock','loops','latches','pll_cross_check','uncertainty','no_input_delay','no_output_delay']:
  m=re.search(r'; '+name+r'\s*;\s*(\d+)\s*;',coverage);assert m,name;coverage_counts[name]=int(m[1])
 assert coverage_counts=={'no_clock':0,'multiple_clock':0,'generated_clock':0,'loops':0,'latches':0,'pll_cross_check':0,'uncertainty':0,'no_input_delay':28,'no_output_delay':214},coverage_counts
 ram=[]
 for line in (raw/'map-clock-review/ram-pins.txt').read_text().splitlines():
  if line.startswith('RAM_CLOCK_PIN '):
   _,name,clock=line.split(maxsplit=2);ram.append((name.strip('{}'),clock.strip('{}')))
 assert ram and all(clock for _,clock in ram),'Missing RAM clock'
 for token,clock in [('|picoram[',cpu),('|pico_rom|',cpu),('|gs|',sound)]:
  entries=[n for n,c in ram if token in n];assert entries,token
  assert all(c==clock for n,c in ram if token in n),token
 ram_contract=json.loads((ev/'native-fullcore-RAM-clock-contract.json').read_text())
 groups=defaultdict(Counter)
 for n,c in ram:groups[n.split('|auto_generated|')[0]][c]+=1
 assert {g:dict(c) for g,c in groups.items()}==ram_contract['RAMGroups'],'Changed mapped RAM ownership/scope'
 payload=(raw/'src/fpga/core/companion_payload_buffer.sv').read_text()
 outside=re.sub(r'    function automatic \[8:0\] delivered\(.*?    endfunction','',payload,flags=re.S)
 assert hashlib.sha256(outside.encode()).hexdigest()==ram_contract['outsidePayloadFunctionSHA256']
 rom_row=next(c for c in rows if '|sprom:pico_rom|' in c[0]);mif=raw/'src/fpga'/rom_row[8]
 words={int(a):int(b,2) for a,b in re.findall(r'^\s*(\d+)\s*:\s*([01]{32});',mif.read_text(),re.M)}
 expected_words=[int(w,16) for w in (raw/'src/firmware/firmware.hex').read_text().split()]
 assert set(words)==set(range(4096)) and [words[i] for i in range(4096)]==expected_words
 corners={};scope_corners={};worst_endpoints={}
 for model in ['slow','fast']:
  for temp in [0,85]:
   label=f'{model}-{temp}C';corners[label]={}
   for check in ['setup','hold','recovery','removal']:
    text=(raw/f'map-audit/{label}/global-{check}.rpt').read_text()
    values=re.findall(r';\s*Slack\s*;\s*(-?\d+\.\d+)(?:\s+\(VIOLATED\))?\s*;',text);assert values,(label,check)
    corners[label][check]=min(map(float,values))
    for line in text.splitlines():
     cells=[c.strip() for c in line.split(';')[1:-1]]
     if len(cells)>=8 and re.fullmatch(r'-?\d+\.\d+',cells[0]):
      worst_endpoints[label+'/'+check]={'slackNs':float(cells[0]),'source':cells[1],'destination':cells[2],'launchClock':cells[3],'captureClock':cells[4],'relationshipNs':cells[5],'skewNs':cells[6],'dataDelayNs':cells[7]};break
   scope_corners[label]={}
   for scope_name in ['pico','spectrum','fdc','integration']:
    scope_corners[label][scope_name]={}
    for check in ['setup','hold']:
     text=(raw/f'map-audit/{label}/{scope_name}-{check}.rpt').read_text()
     values=re.findall(r';\s*Slack\s*;\s*(-?\d+\.\d+)(?:\s+\(VIOLATED\))?\s*;',text);assert values,(label,scope_name,check)
     scope_corners[label][scope_name][check]=min(map(float,values))
 result={'state':('reviewed-for-measurement-fit-not-timing-acceptance' if prep['sourceSHA256']['src/fpga/core/companion_payload_buffer.sv']=='c11cca4f270a031ec702ad8f0871602256108179d4969f78af0e100520b852d4' else 'rejected-linear-payload-export-regression'),'mappedResources':resources,'inputCount':len(prep['sourceSHA256']),'sourceManifestSHA256':sha(raw/'build/quartus-input-manifest.json'),'effectiveConstraintCounts':counts,'inheritedVendorFIFOScope':vendor_scopes,'registerClockDomains':dict(Counter(clocks.values())),'clockScopes':scopes,'unresolvedPLLInternalNodes':missing,'RAMClockPins':len(ram),'RAMClockDomains':dict(Counter(c for _,c in ram)),'padPowerUpFields':dict(padcounts),'ordinaryMappedCornerSlackNs':corners,'toolSHA256':sha(Path(__file__)),'mapInputMetadataRecovery':metadata,'runtimeReferenceReported':'Full-core latest1h38m06, older1h27m35–4h41m plus review/placement variability.','authorization':'User requested completion of prerequisites and exactly one isolated full-core measurement fit without further prompts.','limits':'Strict mapped ordinary timing, including CDC, is characterized, not accepted. Fitted all corners, packing, physical clock/reset/CDC/I/O review remain mandatory. Finite exerciser never grants guest permission. No assembly, deployment or product/native boot qualification.'}
 result['memoryRows']=[{'name':c[0],'mode':c[2],'portADepth':c[3],'portAWidth':c[4],'portBDepth':c[5],'portBWidth':c[6],'bits':int(c[7])} for c in rows]
 result['coverage']=coverage_counts
 result['RAMClockGroups']={g:dict(c) for g,c in groups.items()}
 result['mappedROM']={'all4096WordsMatch':True,'MIFSHA256':sha(mif),'MIFRelativePath':str(mif.relative_to(raw))}
 result['mappedScopeSlackNs']=scope_corners
 result['worstMappedEndpoints']=worst_endpoints
 (ev/'native-fullcore-map-review.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
