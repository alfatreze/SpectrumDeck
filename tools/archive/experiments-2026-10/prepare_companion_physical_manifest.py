#!/usr/bin/env python3
"""Resolve isolated physical-source/IP inputs; refuse to claim build readiness."""
import hashlib,json,re,shutil
from pathlib import Path
from prepare_companion_top_bridge import top_bridge
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 supplementary={}
 for kind,name,source_dir in [
 ('pixel_pll','spectrumdeck_diagnostic_pixel_pll','build/diagnostic-pixel-pll/interpreter-generation/generated'),
 ('supervisor_pll','spectrumdeck_main_pll','build/spectrumdeck-supervisor-qip-recovery-b_q477wn/src/fpga/core/spectrumdeck_main_pll')]:
  for extension in ['sopcinfo','cmp']:
   source=ROOT/source_dir/(name+'.'+extension);dest=ROOT/'src/fpga/diagnostic/ip'/kind/source.name
   assert source.is_file()
   if dest.exists():assert sha(source)==sha(dest),'Supplementary IP drift'
   else:shutil.copyfile(source,dest)
   assert sha(source)==sha(dest);supplementary[str(dest.relative_to(ROOT))]={'source':str(source.relative_to(ROOT)),'sha256':sha(dest)}
 record=json.loads((ROOT/'research/companion/diagnostic-target/physical-core-results.json').read_text())
 core=[n for n in record['sourceSHA256'] if n.startswith('src/fpga/core/') and n.endswith(('.v','.sv')) and n!='src/fpga/core/core_bridge_cmd.v']
 diagnostic=[str(p.relative_to(ROOT)) for p in (ROOT/'src/fpga/diagnostic').glob('*') if p.suffix in ['.sv','.v','.svh']]
 apf=['src/fpga/apf/'+n for n in ['common.v','io_bridge_peripheral.v','io_pad_controller.v','mf_datatable.v','mf_ddio_bidir_12.v']]
 groups={'synthesisRTL':{n:sha(ROOT/n) for n in dict.fromkeys(core+diagnostic+apf)},
 'IP':{str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'src/fpga/diagnostic/ip').rglob('*') if p.is_file()},
 'apfMemoryIP':{n:sha(ROOT/n) for n in ['src/fpga/apf/mf_datatable.qip','src/fpga/apf/mf_ddio_bidir_12.qip','src/fpga/apf/build_id.mif']},
 'derivationAndLicenseReferences':{n:sha(ROOT/n) for n in ['src/fpga/core/core_bridge_cmd.v','src/fpga/apf/apf_top.v','NOTICE.md','SOURCE_PROJECTS.md','src/fpga/ap_core.qsf','src/fpga/apf/apf_constraints.sdc','tools/prepare_companion_top_bridge.py','tools/prepare_companion_metadata_bridge.py','tools/prepare_companion_lifetime_bridge.py','tools/prepare_companion_bridge.py','tools/prepare_companion_physical_core.py','tools/prepare_companion_apf_top.py','tools/prepare_companion_physical_manifest.py']}}
 out=ROOT/'build/companion-physical-manifest';out.mkdir(parents=True,exist_ok=True)
 derived=out/'companion_top_bridge_cmd.v';text=top_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text())
 if derived.exists():assert derived.read_text()==text,'Preserve changed bridge version'
 else:derived.write_text(text)
 references=[];unresolved=[]
 for group in ['IP','apfMemoryIP']:
  for n in groups[group]:
   if not n.endswith('.qip'):continue
   qip=ROOT/n
   for relative in re.findall(r'\[file join \$::quartus\(qip_path\) "([^"]+)"\]',qip.read_text()):
    target=qip.parent/relative
    if not target.is_file():
     unresolved.append({'qip':n,'target':str(target.relative_to(ROOT))});continue
    references.append({'qip':n,'target':str(target.relative_to(ROOT)),'sha256':sha(target)})
 forbidden=['T80','u765','wd1793','tape.sv','sdram.sv','gs.v','jt12','core_top.sv']
 for n in groups['synthesisRTL']:
  assert not any(part in n for part in forbidden[:-1]) and Path(n).name!='core_top.sv','Guest source in target '+n
 manifest={'state':'physical-source-inventory-unresolved-IP-config-firmware-constraints-gates','topModule':'companion_diagnostic_apf_top','groups':groups,
 'derivedBridge':{'path':str(derived.relative_to(ROOT)),'sha256':sha(derived),'source':'src/fpga/core/core_bridge_cmd.v'},
 'supplementaryIP':supplementary,'resolvedQipReferences':references,'unresolvedQipReferences':unresolved,
 'configuration':{'default':'disabled','required':['SLOT_CONFIGURED','CATALOG_SLOT','TRANSPORT_WINDOW','CATALOG_WINDOW','METADATA_WINDOW','BUFFER_BASE','ROM_FILE','FONT_FILE'],'shippingValuesAllocated':False},
 'clockContracts':[{'source':'clk_74a','consumer':'APF SPI/PAD/command/table/payload write','nominalMHz':74.25},{'source':'supervisor PLL outclk2','consumer':'Pico/ROM/workRAM/frontends/timebase','nominalMHz':7},{'source':'pixel PLL outclk0/1','consumer':'raster/audio/DDIO data and phase90 clock','nominalMHz':12.288,'phasePs':[0,20345]}],
 'gates':['Explicit diagnostic configuration/JSON/slot/payload map matching firmware relative banks; no production allocation inferred',
 'Real diagnostic firmware entrypoint without synthetic marker writes, linked ROM and fullfont initializer exports/budget/recovery',
 'Resolve inherited missing DDIO .ppf reference with reviewed IP/project treatment',
 'Dedicated project/pin assignments and diagnostic SDC; inherited APF SDC reads production core constraints and must not be blindly reused',
 'Effective generated PLL clocks/reset/CDC bounded max-min path and active/static I/O contracts; no broad exceptions',
 'Initial FPGA powerup/startup and lock-loss/occupied-reset behavior; sticky fault retaining state is not recovery qualification',
 'Ordered current accepted-epoch host terminal response assumes no later payload writes; real host/device proof remains',
 'Map memory/packing/resource/register clocks and remaining ordinary paths before reported measured-estimate physical fit',
 'Allfour fittedcorners/DDIO phase/pin output-enables/coverage/safety before assembly/card/device deployment'],
 'qualification':'Explicit source inventory and resolved/unresolved QIP references. Simulation adapters/models excluded from synthesisRTL. No QSF/SDC/exported shipping firmware/map/fit/assembly/deployment generated.'}
 dest=ROOT/'research/companion/diagnostic-target/physical-source-manifest-v1.json'
 if dest.exists():raise ValueError('Preserve existing manifest version')
 dest.write_text(json.dumps(manifest,indent=2)+'\n');print('Verified',sum(len(g) for g in groups.values()),'physical boundary inputs and',len(references),'resolved QIP references;',len(unresolved),'unresolved; configuration/firmware/constraints gates remain')
if __name__=='__main__':main()
