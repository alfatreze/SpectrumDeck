#!/usr/bin/env python3
"""Prepare an immutable analysis project and visibly incomplete SD skeleton."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put_json(p,value):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,indent=2)+'\n')
def ports(source):
 start=source.index('module spectrumdeck_diagnostic_configured_top (');end=source.index(');',start)
 result=set()
 for _,width,name in re.findall(r'^(input|output|inout)\s+(?:wire|reg)\s*(\[[^\]]+\])?\s*(\w+)',source[start:end],re.M):
  if width:
   a,b=map(int,re.findall(r'\d+',width));result.update(f'{name}[{i}]' for i in range(min(a,b),max(a,b)+1))
  else:result.add(name)
 return result

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=ROOT/'build/diagnostic-export-v2');parser.add_argument('--evidence',type=Path,default=ROOT/'research/companion/diagnostic-target/project-export-v2-results.json');parser.add_argument('--explicit-generate',action='store_true',help='Diagnostic export-only RAM bank generate compatibility; preserve original source');parser.add_argument('--separate-file-parameters',action='store_true',help='Declare each filename parameter independently to retain its inferred string width');args=parser.parse_args()
 out=args.out.resolve();assert not out.exists(),'Preserve existing export; choose a new output'
 manifest_path=ROOT/'research/companion/diagnostic-target/physical-source-manifest-v2.json';manifest=json.loads(manifest_path.read_text())
 for group in manifest['groups'].values():
  for n,h in group.items():assert sha(ROOT/n)==h,'Manifest input drift '+n
 assert not manifest['unresolvedQipReferences']
 fw=ROOT/'build/diagnostic-firmware';build=json.loads((ROOT/'research/companion/diagnostic-target/diagnostic-firmware-build-results.json').read_text())
 for n,h in build['generatedSHA256'].items():assert sha(fw/n)==h,'Firmware artifact drift '+n
 project=out/'project';project.mkdir(parents=True)
 selected=set(manifest['groups']['synthesisRTL'])|set(manifest['groups']['IP'])|set(manifest['groups']['apfMemoryIP'])
 # Generic wrapper is a preparation reference; configured wrapper is the top.
 selected.discard('src/fpga/diagnostic/companion_diagnostic_apf_top.v')
 for n in sorted(selected):
  source=ROOT/n;relative=Path(n).relative_to('src/fpga');dest=project/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
 derived=manifest['derivedBridge'];assert sha(ROOT/derived['path'])==derived['sha256']
 shutil.copyfile(ROOT/derived['path'],project/'diagnostic/companion_top_bridge_cmd.v')
 for n in ['configured_top.v','firmware.hex','font.hex','Tamzen-LICENSE.txt']:shutil.copyfile(fw/n,project/'diagnostic'/n)
 compatibility=None
 if args.explicit_generate:
  source=project/'core/companion_diagnostic_supervisor.sv';original=source.read_text()
  old='    for(genvar bank=0;bank<4;bank=bank+1)begin:workram'
  new='    genvar bank;\n    generate for(bank=0;bank<4;bank=bank+1)begin:workram'
  end='    end\n    picorv32 #'
  assert original.count(old)==1 and original.count(end)==1,'Unexpected generate source shape'
  changed=original.replace(old,new).replace(end,'    end endgenerate\n    picorv32 #')
  assert changed.replace(new,old).replace('    end endgenerate\n    picorv32 #',end)==original
  source.write_text(changed)
  compatibility={'path':'core/companion_diagnostic_supervisor.sv','originalSHA256':hashlib.sha256(original.encode()).hexdigest(),'exportSHA256':sha(source),'change':'Explicit generate/endgenerate and separately declared genvar; bank bounds/body/ports unchanged','scope':'Diagnostic export only; original FPGA source and earlier frozen trees preserved'}
 initializer_compatibility=[]
 if args.separate_file_parameters:
  for name in ['core/companion_diagnostic_supervisor.sv','diagnostic/companion_diagnostic_core_top.sv']:
   source=project/name;original=source.read_text();old='parameter ROM_FILE="",FONT_FILE=""';new='parameter ROM_FILE="", parameter FONT_FILE=""'
   assert original.count(old)==1,'Unexpected filename parameter declaration '+name
   changed=original.replace(old,new);assert changed.replace(new,old)==original
   source.write_text(changed)
   initializer_compatibility.append({'path':name,'originalSHA256':hashlib.sha256(original.encode()).hexdigest(),'exportSHA256':sha(source),'change':'Independent untyped ROM_FILE and FONT_FILE declarations; no fixed width or initializer/path change'})
 interface=ports((fw/'configured_top.v').read_text());qsf=(ROOT/'src/fpga/ap_core.qsf').read_text()
 pin_lines=[];locations={};standards={};skipped=[]
 keep={'IO_STANDARD','CURRENT_STRENGTH_NEW','FAST_OUTPUT_REGISTER','FAST_OUTPUT_ENABLE_REGISTER','FAST_INPUT_REGISTER','OUTPUT_TERMINATION','WEAK_PULL_UP_RESISTOR'}
 for line in qsf.splitlines():
  m=re.fullmatch(r'set_location_assignment (\S+) -to (\S+)',line)
  if m:
   pin,target=m.groups();target=target.strip('{}"');assert target in interface,'Pin outside configured APF interface '+target
   assert target not in locations and pin not in locations.values(),'Duplicate pin'
   locations[target]=pin;pin_lines.append(f'set_location_assignment {pin} -to {target}');continue
  m=re.fullmatch(r'set_instance_assignment -name (\S+) (.+) -to (\S+)',line)
  if m:
   name,value,target=m.groups();target=target.strip('{}"')
   if name not in keep:skipped.append(line);continue
   assert target in interface,'I/O setting outside interface '+target
   if name=='IO_STANDARD':assert target not in standards;standards[target]=value.strip('"')
   pin_lines.append(f'set_instance_assignment -name {name} {value} -to {target}')
 assert set(locations)==interface,('Missing physical location',sorted(interface-set(locations)))
 assert set(standards)==interface,('Missing I/O standard',sorted(interface-set(standards)))
 (project/'diagnostic/pins.qsf').write_text('# Exact inherited physical assignments, Quartus QSF targets (inherited bare names). No hierarchy/guest settings.\n'+'\n'.join(pin_lines)+'\n')
 sdc='''# Strict diagnostic analysis baseline, not physical timing closure.
# Inherited APF primary-clock periods; bridge_spiclk is a nominal external
# reference, not an observed serial frequency or bidirectional timing contract.
foreach name {clk_74a clk_74b bridge_spiclk} {
 set port [get_ports $name]
 if {[get_collection_size $port] != 1} { error "Missing diagnostic primary clock port $name" }
 create_clock -name $name -period 13.468 $port
}
derive_pll_clocks
derive_clock_uncertainty
# Deliberately no multicycle/false-path/async-clock-group or invented I/O delay.
# Actual post-map clock/register/CDC/I/O/forwarded-DDIO endpoint review required.
'''
 (project/'diagnostic/analysis_constraints.sdc').write_text(sdc)
 qips=[Path(n).relative_to('src/fpga').as_posix() for n in selected if n.endswith('.qip')]
 ip_rtl=set()
 for qip in qips:
  for ref in re.findall(r'\[file join \$::quartus\(qip_path\) "([^"]+\.v)"\]',(project/qip).read_text()):ip_rtl.add((Path(qip).parent/ref).as_posix())
 rtl=[Path(n).relative_to('src/fpga').as_posix() for n in selected if n.endswith(('.sv','.v')) and Path(n).relative_to('src/fpga').as_posix() not in ip_rtl]
 rtl += ['diagnostic/companion_top_bridge_cmd.v','diagnostic/configured_top.v']
 assignments=['set_global_assignment -name FAMILY "Cyclone V"','set_global_assignment -name DEVICE 5CEBA4F23C8','set_global_assignment -name TOP_LEVEL_ENTITY spectrumdeck_diagnostic_configured_top','set_global_assignment -name PROJECT_OUTPUT_DIRECTORY output_files','set_global_assignment -name SEARCH_PATH diagnostic','set_global_assignment -name SDC_FILE diagnostic/analysis_constraints.sdc']
 assignments += [f'set_global_assignment -name QIP_FILE "{n}"' for n in sorted(qips)]
 assignments += [f'set_global_assignment -name {"SYSTEMVERILOG_FILE" if n.endswith(".sv") else "VERILOG_FILE"} "{n}"' for n in sorted(set(rtl))]
 # Inline pins so no production-QSF or arbitrary Tcl include can add guest RTL.
 (project/'diagnostic.qsf').write_text('\n'.join(assignments)+'\n'+(project/'diagnostic/pins.qsf').read_text())
 (project/'diagnostic.qpf').write_text('PROJECT_REVISION = "diagnostic"\n')
 namespace='SpectrumDeck.Diagnostic';package=out/'sd-skeleton';core=package/'Cores'/namespace
 common={'magic':'APF_VER_1'};slot=build['configuration']['slot']
 documents={
 'core':{'magic':'APF_VER_1','metadata':{'platform_ids':[],'shortname':'Diagnostic','description':'Companion catalog diagnostic; hardware qualification pending','author':'SpectrumDeck','url':'','version':'0.1.0-dev','date_release':'2026-10-13'},'framework':{'target_product':'Analogue Pocket','version_required':'2.1','sleep_supported':False,'dock':{'supported':True,'analog_output':False},'hardware':{'link_port':False,'cartridge_adapter':-1}},'cores':[{'name':'default','id':0,'filename':'bitstream.rbf_r'}]},
 'data':{'magic':'APF_VER_1','data_slots':[{'name':'Catalog','id':f'0x{slot:04X}','required':False,'deferload':True,'parameters':11,'filename':'catalog.bin','extensions':['bin']}]},
 'video':{'magic':'APF_VER_1','scaler_modes':[{'width':320,'height':240,'aspect_w':4,'aspect_h':3,'rotation':0,'mirror':0}]},
 'input':{'magic':'APF_VER_1','controllers':[{'type':'default','mappings':[{'id':0,'name':'Retry catalog','key':'pad_btn_a'},{'id':1,'name':'Cancel','key':'pad_btn_b'}]}]},
 'interact':{'magic':'APF_VER_1','variables':[]},'audio':common,'variants':{'magic':'APF_VER_1','variant_list':[]}}
 for name,value in documents.items():put_json(core/(name+'.json'),{name:value})
 assets=package/'Assets/_none'/namespace;assets.mkdir(parents=True)
 (assets/'README.txt').write_text('Place a generated SpectrumDeck catalog binary here as catalog.bin. No catalog/media fixture is bundled.\n')
 put_json(package/'NOT_DEPLOYABLE.json',{'state':'incomplete-diagnostic-skeleton','missing':['timing-qualified bitstream.rbf_r'],'do_not_install':True,'namespace':namespace,'no_card_copy_performed':True})
 evidence={'state':'exported-strict-analysis-project-and-incomplete-sd-skeleton','manifestSHA256':sha(manifest_path),'firmwareBuildEvidenceSHA256':sha(ROOT/'research/companion/diagnostic-target/diagnostic-firmware-build-results.json'),'toolSHA256':sha(Path(__file__)),'physicalPortBits':len(interface),'locationCount':len(locations),'ioStandardCount':len(standards),'pinAssignmentsSHA256':sha(project/'diagnostic/pins.qsf'),'skippedNonPinAssignments':skipped,'rtl':sorted(set(rtl)),'qips':sorted(qips),'exportSHA256':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()},'gates':['No Quartus job launched','Strict baseline has no timing exceptions or I/O delay claims','Mapped clocks/CDC/I/O/forwarded DDIO/reset review required before selecting physical fit','Physical allcorners/packing/output enables/safety before assembly','SD skeleton missing bitstream; no deployable zip/card copy'],'configuration':build['configuration']}
 evidence['diagnosticCompatibility']=compatibility
 evidence['initializerCompatibility']=initializer_compatibility
 put_json(args.evidence,evidence)
 print('Exported strict analysis project:',project);print('Verified physical locations/standards:',len(interface));print('SD skeleton explicitly incomplete; no Quartus job or card copy')
if __name__=='__main__':main()
