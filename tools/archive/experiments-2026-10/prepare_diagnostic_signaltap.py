#!/usr/bin/env python3
"""Create an isolated V13 SignalTap measurement project from frozen V12."""
import copy,hashlib,json,re,shutil,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target'
 parent_path=evidence/'project-export-v12-results.json';parent=json.loads(parent_path.read_text())
 base=ROOT/'build/diagnostic-export-v12'
 for n,h in parent['exportSHA256'].items():assert sha(base/n)==h,n
 proposal_path=evidence/'v12-combined-timing-preparation.json';proposal=json.loads(proposal_path.read_text())
 assert json.loads((evidence/'v12-combined-timing-results.json').read_text())['state']=='verified-V12-scoped-mapped-proposal-not-adopted'
 out=ROOT/'build/diagnostic-export-v13-signaltap-a2';assert not out.exists();shutil.copytree(base,out)
 project=out/'project'
 # Use the existing APF acquisition clock. No new PLL output, domain or RTL.
 names=['bridge_spiss','bridge_spiclk','bridge_spimosi','bridge_spimiso']
 prefix='io_bridge_peripheral:ibs|'
 for stem,width in [('rx_byte',8),('rx_byte_1',8),('rx_byte_2',8),('rx_latch_idx',2),('pmp_addr',32),('pmp_wr_data_latch',32)]:
  names.extend(prefix+f'{stem}[{i}]' for i in range(width))
 names.extend(prefix+s for s in ['rx_byte_done','rx_byte_done_r_1','rx_byte_done_r_2','pmp_wr','pmp_rd','spis_tx'])
 names.extend(prefix+'synch_3:s03|'+s+'[0]' for s in ['stage_1','stage_2','o','stage_3'])
 assert len(names)==104 and len(names)==len(set(names))
 original=ET.parse(ROOT/'src/fpga/core/stp1.stp').getroot()
 root=ET.Element('session',{'jtag_chain':'','jtag_device':'','sof_file':'output_files/diagnostic.sof'})
 display=ET.SubElement(root,'display_tree',{'gui_logging_enabled':'0'})
 ET.SubElement(display,'display_branch',{'instance':'spi_capture','log':'USE_GLOBAL_TEMP','signal_set':'USE_GLOBAL_TEMP','trigger':'USE_GLOBAL_TEMP'})
 ET.SubElement(root,'mnemonics');ET.SubElement(root,'static_plugin_mnemonics')
 instance=ET.SubElement(root,'instance',{'enabled':'true','entity_name':'sld_signaltap','is_auto_node':'yes','is_expanded':'true','name':'spi_capture','source_file':'sld_signaltap.vhd'})
 ET.SubElement(instance,'node_ip_info',{'instance_id':'0','mfg_id':'110','node_id':'0','version':'6'})
 signals=ET.SubElement(instance,'signal_set',{'global_temp':'1','is_expanded':'true','name':'SPI receive and parser'})
 ET.SubElement(signals,'clock',{'name':'clk_74a','polarity':'posedge','tap_mode':'classic'})
 config=copy.deepcopy(original.find('instance/signal_set/config'));config.set('sample_depth','4096');signals.append(config)
 ET.SubElement(signals,'top_entity')
 vector=ET.SubElement(signals,'signal_vec')
 for tag in ('trigger_input_vec','data_input_vec'):
  vec=ET.SubElement(vector,tag)
  for name in names:ET.SubElement(vec,'wire',{'name':name,'tap_mode':'classic'})
 ET.SubElement(vector,'storage_qualifier_input_vec')
 presentation=ET.SubElement(signals,'presentation')
 for tag,node_tag in [('unified_setup_data_view','node'),('data_view','net'),('setup_view','net')]:
  view=ET.SubElement(presentation,tag)
  for i,name in enumerate(names):
   ET.SubElement(view,node_tag,{'name':name,'data_index':str(i),'trigger_index':str(i),'is_data_input':'true','is_trigger_input':'true','is_storage_input':'false','is_node_valid':'true','is_selected':'false','duplicate_name_allowed':'false','tap_mode':'classic','type':'unknown','level-0':'low' if name=='bridge_spiss' else 'dont_care','pwr_level-0':'dont_care'})
 for tag in ('trigger_in_editor','trigger_out_editor'):ET.SubElement(presentation,tag)
 trigger=ET.SubElement(signals,'trigger',{'global_temp':'1','is_expanded':'true','name':'Select asserted','position':'center','power_up_trigger_mode':'false','trigger_type':'circular','segment_size':'4096','storage_mode':'off','storage_qualifier_disabled':'yes','attribute_mem_mode':'false','gap_record':'true','record_data_gap':'true','storage_qualifier_port_is_pin':'false','storage_qualifier_port_name':'auto_stp_external_storage_qualifier','storage_qualifier_port_tap_mode':'classic'})
 ET.SubElement(trigger,'power_up_trigger',{'position':'center','storage_qualifier_disabled':'yes'})
 events=ET.SubElement(trigger,'events',{'use_custom_flow_control':'no'})
 level=ET.SubElement(events,'level',{'enabled':'yes','name':'condition1','type':'basic'})
 # Runtime condition text drives acquisition; presentation attributes only label the UI.
 level.text="'bridge_spiss' == low"
 ET.SubElement(level,'power_up',{'enabled':'yes'});ET.SubElement(level,'op_node')
 ET.SubElement(trigger,'storage_qualifier_events');ET.SubElement(trigger,'log')
 ET.SubElement(instance,'position_info');ET.SubElement(root,'global_info')
 ET.indent(root);stp=project/'diagnostic/spi_capture.stp';ET.ElementTree(root).write(stp,encoding='UTF-8',xml_declaration=True)
 # Adopt only the already-reviewed exact protocol proposal in this new candidate.
 sdc=project/'diagnostic/measurement_constraints.sdc'
 lines=['# Measurement-only candidate. Original strict reference is preserved.', 'source diagnostic/analysis_constraints.sdc',
        'proc checked {pattern expected} {', ' set regs [get_registers $pattern]',
        ' if {[get_collection_size $regs] != $expected} {error "Changed scoped endpoint $pattern"}', ' return $regs', '}']
 for item in proposal['mailboxes']:
  scope=item['scope'];bits=item['bits']
  lines.extend([f'set scope {{{scope}}}',f'set held [checked "${{scope}}|held_data*" {bits}]',f'set capture [checked "${{scope}}|dst_data*" {bits}]',
   'set request [checked "${scope}|request_toggle" 1]','set ack [checked "${scope}|acknowledge_toggle" 1]',
   'set req0 [checked "${scope}|request_sync?0?" 1]','set ack0 [checked "${scope}|acknowledge_sync?0?" 1]',
   'set_false_path -from $request -to $req0','set_false_path -from $ack -to $ack0',
   f'set_max_delay {item["clockAwareMaxNs"]:.3f} -from $held -to $capture','set_false_path -hold -from $held -to $capture'])
 lines.extend(['foreach domain {cpu pixel} {',' set pins [get_pins "ic|${domain}_release|release_pipe?*?|clrn"]',
   ' if {[get_collection_size $pins] != 3} {error "Changed reset-clear scope"}',' set_false_path -to $pins','}',
   'set lengths [checked {*payload*|length*} 9]','set results [checked {*payload*|received_bytes* *payload*|result_error*} 12]',
   'set_multicycle_path 2 -setup -from $lengths -to $results','set_multicycle_path 1 -hold -from $lengths -to $results',
   '# No SPI, raw SignalTap capture, ordinary parser or external-I/O exception.'])
 sdc.write_text('\n'.join(lines)+'\n')
 qsf=project/'diagnostic.qsf';q=qsf.read_text();old='set_global_assignment -name SDC_FILE diagnostic/analysis_constraints.sdc';assert q.count(old)==1
 q=q.replace(old,'set_global_assignment -name SDC_FILE diagnostic/measurement_constraints.sdc')
 q+='\nset_global_assignment -name ENABLE_SIGNALTAP ON\nset_global_assignment -name USE_SIGNALTAP_FILE diagnostic/spi_capture.stp\nset_global_assignment -name GENERATE_RBF_FILE ON\nset_global_assignment -name NUM_PARALLEL_PROCESSORS 2\n';qsf.write_text(q)
 now=datetime.now(timezone.utc);mif=project/'apf/build_id.mif';text=mif.read_text()
 signature=sha(stp)[:8]
 for address,value in [('0E0',now.strftime('%Y%m%d')),('0E1',now.strftime('%H%M%S').zfill(8)),('0E2',signature)]:
  text,count=re.subn(r'('+address+r'\s*:\s*)[0-9a-fA-F]+',lambda m:m[1]+value,text);assert count==1
 mif.write_text(text)
 manifest={str(p.relative_to(project)):sha(p) for p in project.rglob('*') if p.is_file()}
 (out/'inputs.json').write_text(json.dumps(manifest,indent=2)+'\n')
 record={'state':'prepared-isolated-SignalTap-measurement-candidate-not-compiled','configuration':'V13 SignalTap; V12 functional RTL/firmware/IP unchanged',
  'parentEvidenceSHA256':sha(parent_path),'reviewedTimingProposalSHA256':sha(proposal_path),'inputSHA256':manifest,
  'capture':{'clock':'clk_74a','nominalPeriodNs':13.468,'depth':4096,'dataBits':len(names),'nominalWindowUs':4096*13.468/1000,'trigger':'Select low; runtime-editable trigger setup, center buffer','signals':names},
  'buildIdUTC':now.isoformat(),'buildSignature':signature,'toolSHA256':sha(Path(__file__)),
  'authorization':'User explicitly requested SignalTap preparation including fit and build. Measurement-specific compilation is allowed with unresolved SPI/external I/O; no deployment/programming inferred.',
  'limits':'Sampled asynchronous pin values, not electrical setup/hold or guaranteed pulse bounds. Capture sampler itself may observe metastability/quantization. Fit/timing/packing/PLL/pin review still required; not a production closure or card release.'}
 (evidence/'signaltap-v13-preparation-a2.json').write_text(json.dumps(record,indent=2)+'\n')
 print('Prepared',out,'with',len(manifest),'inputs and',len(names),'capture bits')
if __name__=='__main__':main()
